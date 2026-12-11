#!/usr/bin/env python3
"""Meaning-based code search over a git repo with a llama-server embedding model
(ticket 08 Scenario D). Standard library only.

  code-search.py index --repo DIR --out index.json [--pid N]   embed tracked text files in line windows
  code-search.py query --index index.json "question"
  code-search.py eval  --index index.json --questions q.json   hit@k: embeddings vs a BM25 baseline

Every command takes --base-url, --api-key-file and --preset (the model's query and
document prompt formats; the index and its queries must use the same preset).
"""
import json
import math
import os
import re
import statistics
import subprocess
import time
import urllib.error
import urllib.request

TEXT_EXTS = {".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", ".md", ".json", ".yml", ".yaml",
             ".html", ".css", ".sh", ".py", ".txt", ".toml"}


# Query and document formats each model was trained with (model cards, 2026-12-11).
PRESETS = {
    "gemma": {"query": "task: code retrieval | query: {query}", "doc": "title: {path} | text: {text}"},
    "qwen": {"query": "Instruct: Given a question about a code repository, retrieve the files "
                      "that answer it\nQuery:{query}",
             "doc": "{path}\n{text}"},
}


class EmbedError(RuntimeError):
    """The server refused an embedding request (never truncated or skipped)."""


class Embedder:
    def __init__(self, base_url, key, batch=16, timeout=600):
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.batch = batch
        self.timeout = timeout

    def embed(self, texts):
        """One vector per text, in order."""
        out = []
        for i in range(0, len(texts), self.batch):
            batch = texts[i:i + self.batch]
            req = urllib.request.Request(
                self.base_url + "/v1/embeddings",
                data=json.dumps({"input": batch}).encode(),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    data = json.load(r)["data"]
            except urllib.error.HTTPError as e:
                raise EmbedError(f"embedding inputs {i}..{i + len(batch) - 1}: HTTP {e.code}: "
                                 f"{e.read().decode(errors='replace')[:300]}") from e
            out.extend(d["embedding"] for d in sorted(data, key=lambda d: d["index"]))
        return out


class Index:
    def __init__(self, chunks, vectors, skipped=()):
        self.chunks = chunks      # [{"path", "start", "end", "text"}], lines 1-based inclusive
        self.vectors = vectors
        self.skipped = list(skipped)   # [{"path", "bytes"}] files over the size limit

    def save(self, path):
        with open(path, "w") as f:
            json.dump({"chunks": self.chunks, "vectors": self.vectors, "skipped": self.skipped}, f)

    @classmethod
    def load(cls, path):
        with open(path) as f:
            d = json.load(f)
        return cls(d["chunks"], d["vectors"], d.get("skipped", ()))


def tracked_text_files(root):
    names = subprocess.run(["git", "-C", root, "ls-files", "-z"], check=True,
                           capture_output=True, text=True).stdout.split("\0")
    return sorted(n for n in names if n and ("." + n.rsplit(".", 1)[-1]) in TEXT_EXTS)


def chunks_of(lines, max_lines, overlap, max_chars):
    """(start, end, text) windows, lines 1-based inclusive: at most max_lines lines and
    max_chars characters, overlapping by up to `overlap` lines (at most half a window).
    A line longer than max_chars is cut into pieces of its own, each spanning that line."""
    if max_lines < 1 or max_chars < 1 or overlap < 0:
        raise ValueError("need max_lines >= 1, max_chars >= 1 and overlap >= 0")
    i, n = 0, len(lines)
    while i < n:
        if len(lines[i]) > max_chars:
            for k in range(0, len(lines[i]), max_chars):
                yield i + 1, i + 1, lines[i][k:k + max_chars]
            i += 1
            continue
        j, size = i, 0
        while j < n and j - i < max_lines and size + len(lines[j]) + (j > i) <= max_chars:
            size += len(lines[j]) + (j > i)
            j += 1
        yield i + 1, j, "\n".join(lines[i:j])
        if j == n:
            return
        i = j if len(lines[j]) > max_chars else j - min(overlap, (j - i) // 2)


def build_index(root, embedder, max_lines=60, overlap=10, doc_format="{path}\n{text}",
                max_chars=6000, max_file_bytes=262144):
    """Embed every tracked text file; files over max_file_bytes (generated reports,
    lock files) are left out and listed in Index.skipped. A tracked file missing from
    the working tree (deleted, not yet staged) is passed over."""
    chunks, skipped = [], []
    for rel in tracked_text_files(root):
        if not os.path.isfile(os.path.join(root, rel)):
            continue
        size = os.path.getsize(os.path.join(root, rel))
        if size > max_file_bytes:
            skipped.append({"path": rel, "bytes": size})
            continue
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        for start, end, text in chunks_of(lines, max_lines, overlap, max_chars):
            chunks.append({"path": rel, "start": start, "end": end, "text": text})
    vectors = embedder.embed([doc_format.format(path=c["path"], text=c["text"]) for c in chunks])
    return Index(chunks, vectors, skipped)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _top_files(index, scores, k):
    """Top k distinct files, each with its best-scoring chunk."""
    best = {}
    for c, s in zip(index.chunks, scores):
        if c["path"] not in best or s > best[c["path"]]["score"]:
            best[c["path"]] = {"path": c["path"], "start": c["start"], "end": c["end"], "score": s}
    return sorted(best.values(), key=lambda h: -h["score"])[:k]


def search(index, embedder, query, k=5, query_format="{query}"):
    """Vectors are unit length (llama-server --embd-normalize 2), so dot = cosine."""
    q = embedder.embed([query_format.format(query=query)])[0]
    return _top_files(index, [_dot(q, v) for v in index.vectors], k)


def _words(text):
    """Lower-case words, with camelCase and snake_case identifiers split into parts."""
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", text)]


class BM25:
    """Okapi BM25 over the same chunks: the lexical baseline embeddings have to beat."""

    def __init__(self, index, k1=1.2, b=0.75):
        self.index, self.k1, self.b = index, k1, b
        self.tf = [_count(_words(c["path"] + "\n" + c["text"])) for c in index.chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = {}
        for t in self.tf:
            for w in t:
                df[w] = df.get(w, 0) + 1
        n = len(self.tf)
        self.idf = {w: math.log((n - d + 0.5) / (d + 0.5) + 1) for w, d in df.items()}

    def search(self, query, k=5):
        terms = set(_words(query))
        scores = []
        for tf, length in zip(self.tf, self.len):
            s = 0.0
            for w in terms:
                f = tf.get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            scores.append(s)
        return _top_files(self.index, scores, k)


def _count(words):
    d = {}
    for w in words:
        d[w] = d.get(w, 0) + 1
    return d


def evaluate(index, embedder, questions, k=5, query_format="{query}"):
    """hit@k per method: a question hits if any of its answer files is among the top k files."""
    bm25 = BM25(index)
    methods = {"embed": lambda q: search(index, embedder, q, k, query_format),
               "bm25": lambda q: bm25.search(q, k)}
    result = {}
    for name, run in methods.items():
        per = []
        for item in questions:
            t0 = time.perf_counter()
            top = [h["path"] for h in run(item["q"])]
            seconds = time.perf_counter() - t0
            rank = next((i + 1 for i, p in enumerate(top) if p in item["answers"]), None)
            per.append({"q": item["q"], "answers": item["answers"], "rank": rank, "top": top,
                        "seconds": round(seconds, 4)})
        result[name] = {"hits": sum(p["rank"] is not None for p in per), "n": len(per), "k": k,
                        "per_question": per}
    return result


def _load_cache_bench():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "cache_bench", os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache-bench.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--base-url", default="http://127.0.0.1:8084")
    p.add_argument("--api-key-file", required=True)
    p.add_argument("--preset", choices=sorted(PRESETS), required=True)
    sub = p.add_subparsers(dest="cmd", required=True)
    ix = sub.add_parser("index")
    ix.add_argument("--repo", required=True)
    ix.add_argument("--out", required=True)
    ix.add_argument("--max-lines", type=int, default=60)
    ix.add_argument("--overlap", type=int, default=10)
    ix.add_argument("--max-chars", type=int, default=6000)
    ix.add_argument("--max-file-bytes", type=int, default=262144)
    ix.add_argument("--batch", type=int, default=16)
    ix.add_argument("--pid", type=int, help="llama-server PID: records its peak RSS and the lowest MemAvailable")
    q = sub.add_parser("query")
    q.add_argument("--index", required=True)
    q.add_argument("-k", type=int, default=5)
    q.add_argument("question")
    ev = sub.add_parser("eval")
    ev.add_argument("--index", required=True)
    ev.add_argument("--questions", required=True)
    ev.add_argument("-k", type=int, default=5)
    ev.add_argument("--out", required=True)
    a = p.parse_args(argv)
    with open(a.api_key_file) as f:
        key = f.read().strip()
    preset = PRESETS[a.preset]

    if a.cmd == "index":
        emb = Embedder(a.base_url, key, batch=a.batch)
        t0 = time.perf_counter()
        if a.pid:
            with _load_cache_bench().RssSampler(f"/proc/{a.pid}/status", meminfo_path="/proc/meminfo") as rss:
                idx = build_index(a.repo, emb, a.max_lines, a.overlap, preset["doc"],
                                  a.max_chars, a.max_file_bytes)
        else:
            idx = build_index(a.repo, emb, a.max_lines, a.overlap, preset["doc"],
                              a.max_chars, a.max_file_bytes)
        seconds = time.perf_counter() - t0
        idx.save(a.out)
        stats = {"preset": a.preset, "repo": a.repo, "files": len({c["path"] for c in idx.chunks}),
                 "skipped": idx.skipped,
                 "chunks": len(idx.chunks), "chars": sum(len(c["text"]) for c in idx.chunks),
                 "dim": len(idx.vectors[0]) if idx.vectors else 0, "seconds": round(seconds, 1),
                 "chunks_per_s": round(len(idx.chunks) / seconds, 2)}
        if a.pid:
            stats |= {"peak_rss_mib": round(rss.peak_mib),
                      "min_mem_available_mib": round(rss.min_available_mib or 0)}
        print(json.dumps(stats))
        return 0

    idx = Index.load(a.index)
    emb = Embedder(a.base_url, key)
    if a.cmd == "query":
        t0 = time.perf_counter()
        hits = search(idx, emb, a.question, a.k, preset["query"])
        for h in hits:
            print(f"{h['score']:.3f}  {h['path']}:{h['start']}-{h['end']}")
        print(f"({time.perf_counter() - t0:.3f} s)")
        return 0
    with open(a.questions) as f:
        questions = json.load(f)
    result = evaluate(idx, emb, questions, a.k, preset["query"])
    result["preset"] = a.preset
    with open(a.out, "w") as f:
        json.dump(result, f, indent=1)
    for name in ("embed", "bm25"):
        r = result[name]
        secs = [x["seconds"] for x in r["per_question"]]
        median = f"{statistics.median(secs):.3f} s" if secs else "n/a"
        print(f"{name}: hit@{r['k']} {r['hits']}/{r['n']}  median query {median}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
