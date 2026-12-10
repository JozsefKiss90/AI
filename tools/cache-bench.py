#!/usr/bin/env python3
"""Prompt-cache benchmark for llama-server (ticket 08, Scenario A).

Measures what the host-RAM prompt cache (--cache-ram) saves when an agent
switches between sessions on a single-slot server.
"""
import json
import threading
import time
import urllib.request


class Client:
    def __init__(self, base_url, key, timeout=1800):
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.timeout = timeout

    def post(self, path, body):
        req = urllib.request.Request(
            self.base_url + path, json.dumps(body).encode(),
            {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as f:
            return json.load(f)

    def count_tokens(self, text):
        return len(self.post("/tokenize", {"content": text})["tokens"])


def _paragraph(session, i):
    return (f"Session {session} note {i}: the build log for module {session}-{i % 89} "
            f"recorded step {i} as finished without warnings. ")


def build_prompt(client, session, target_tokens):
    """Text unique to `session` from its first token, sized to just under target_tokens."""
    sample = "".join(_paragraph(session, i) for i in range(20))
    per = client.count_tokens(sample) / 20
    n = int(target_tokens * 0.97 / per)
    text = "".join(_paragraph(session, i) for i in range(n))
    while client.count_tokens(text) > target_tokens:
        n = int(n * 0.98)
        text = "".join(_paragraph(session, i) for i in range(n))
    return text


def ask(client, messages, label, max_tokens=8):
    """One chat request; returns the server's own prompt-cache accounting."""
    t0 = time.monotonic()
    r = client.post("/v1/chat/completions",
                    {"messages": messages, "max_tokens": max_tokens, "temperature": 0})
    wall = time.monotonic() - t0
    t = r.get("timings", {})
    return {"label": label,
            "prompt_tokens": r.get("usage", {}).get("prompt_tokens"),
            "cache_n": t.get("cache_n"), "prompt_n": t.get("prompt_n"),
            "prompt_ms": t.get("prompt_ms"), "wall_s": round(wall, 2),
            "reply": r["choices"][0]["message"].get("content") or ""}


QUESTION = "Which module number appears in the last note? Answer briefly."


def switch_test(client, x_tokens, y_tokens, max_tokens=8):
    """Session X, an unrelated session Y, back to X (same prompt), Y, then X continued."""
    x = [{"role": "user", "content": build_prompt(client, "X", x_tokens) + "\n" + QUESTION}]
    y = [{"role": "user", "content": build_prompt(client, "Y", y_tokens) + "\n" + QUESTION}]
    steps = [ask(client, x, "X cold", max_tokens), ask(client, y, "Y 1", max_tokens),
             ask(client, x, "X return", max_tokens), ask(client, y, "Y 2", max_tokens)]
    cont = x + [{"role": "assistant", "content": steps[0]["reply"]},
                {"role": "user", "content": "Repeat that answer in one word."}]
    steps.append(ask(client, cont, "X continue", max_tokens))
    return steps


class RssSampler:
    """Polls VmRSS from a /proc/<pid>/status file in a background thread."""

    def __init__(self, status_path, interval=0.5, meminfo_path=None):
        self.path = status_path
        self.meminfo_path = meminfo_path
        self.interval = interval
        self.peak_mib = 0.0
        self.last_mib = 0.0
        self.min_available_mib = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    @staticmethod
    def _field_mib(path, name):
        """`name:` from a /proc-style file in MiB, or None if the file or field is gone."""
        try:
            with open(path) as f:
                for line in f:
                    if line.startswith(name + ":"):
                        return int(line.split()[1]) / 1024
        except OSError:
            pass
        return None

    def sample(self):
        """Record one reading; returns RSS in MiB, or None once the process has exited."""
        if self.meminfo_path:
            avail = self._field_mib(self.meminfo_path, "MemAvailable")
            if avail is not None:
                self.min_available_mib = avail if self.min_available_mib is None else min(self.min_available_mib, avail)
        rss = self._field_mib(self.path, "VmRSS")
        if rss is not None:
            self.last_mib = rss
            self.peak_mib = max(self.peak_mib, rss)
        return rss

    def _run(self):
        while not self._stop.wait(self.interval):
            self.sample()

    def __enter__(self):
        self.sample()
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        self.sample()


def rotation_test(client, sessions, tokens, rounds, max_tokens=8):
    """Cycle through `sessions` distinct prompts `rounds` times (the same prompt each visit)."""
    prompts = [[{"role": "user", "content": build_prompt(client, f"S{i}", tokens) + "\n" + QUESTION}]
               for i in range(1, sessions + 1)]
    return [ask(client, prompts[i], f"S{i + 1} r{r}", max_tokens)
            for r in range(1, rounds + 1) for i in range(sessions)]


HEADER = ("| model | --cache-ram MiB | X cold read s | X return read s | X return wall s "
          "| X return cached tokens | X continue read s | rotation round-2 hits | peak RSS MiB |\n"
          "|---|---|---|---|---|---|---|---|---|\n")


def _round(step):
    """Rotation round number from a label like 'S3 r2'."""
    return int(step["label"].split()[-1][1:])


def summarize(runs):
    """Markdown table: read s is the server's prompt_ms; wall s also includes cache save/restore."""
    rows = []
    for run in runs:
        s = {x["label"]: x for x in run["switch"]}
        r2 = [x for x in run["rotation"] if _round(x) == 2]
        hits = sum(1 for x in r2 if (x["cache_n"] or 0) >= 0.9 * run["rotation_tokens"])
        rows.append(f"| {run['label']} | {run['cache_ram_mib']} | {s['X cold']['prompt_ms'] / 1000:.1f} "
                    f"| {s['X return']['prompt_ms'] / 1000:.2f} | {s['X return']['wall_s']:.2f} "
                    f"| {s['X return']['cache_n']} "
                    f"| {s['X continue']['prompt_ms'] / 1000:.2f} | {hits}/{len(r2)} "
                    f"| {run['peak_rss_mib']:.0f} |")
    return HEADER + "\n".join(rows) + "\n"


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="run the switch and rotation tests against one server")
    run.add_argument("--base-url", required=True)
    run.add_argument("--api-key-file", required=True)
    run.add_argument("--label", required=True, help="model name for the report")
    run.add_argument("--cache-ram-mib", type=int, required=True, help="the server's --cache-ram (recorded only)")
    run.add_argument("--pid", type=int, required=True, help="llama-server PID, for peak RSS")
    run.add_argument("--x-tokens", type=int, default=60000)
    run.add_argument("--y-tokens", type=int, default=10000)
    run.add_argument("--sessions", type=int, default=5)
    run.add_argument("--rotation-tokens", type=int, default=20000)
    run.add_argument("--rounds", type=int, default=2)
    run.add_argument("--out", required=True, help="JSON results file")
    summ = sub.add_parser("summary", help="markdown table from result files")
    summ.add_argument("files", nargs="+")
    a = p.parse_args(argv)
    if a.cmd == "summary":
        runs = []
        for path in a.files:
            with open(path) as f:
                runs.append(json.load(f))
        print(summarize(runs), end="")
        return 0
    with open(a.api_key_file) as f:
        client = Client(a.base_url, f.read().strip())
    with RssSampler(f"/proc/{a.pid}/status", meminfo_path="/proc/meminfo") as rss:
        switch = switch_test(client, a.x_tokens, a.y_tokens)
        rotation = rotation_test(client, a.sessions, a.rotation_tokens, a.rounds)
    result = {"label": a.label, "cache_ram_mib": a.cache_ram_mib, "peak_rss_mib": rss.peak_mib,
              "min_mem_available_mib": rss.min_available_mib,
              "x_tokens": a.x_tokens, "y_tokens": a.y_tokens, "rotation_tokens": a.rotation_tokens,
              "switch": switch, "rotation": rotation}
    with open(a.out, "w") as f:
        json.dump(result, f, indent=1)
    print(summarize([result]), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
