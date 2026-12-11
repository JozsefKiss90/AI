"""Tests for code-search.py (ticket 08 Scenario D) against the fake server."""
import importlib.util
import os
import subprocess

import pytest
from fake_openai import KEY, FakeServer

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("code_search", os.path.join(HERE, "..", "code-search.py"))
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def make_repo(tmp_path, files):
    """A git repo whose tracked files are `files` (path -> text); an untracked file is added too."""
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    (tmp_path / "untracked.ts").write_text("export const ignored = 1;\n")
    return str(tmp_path)


def embedder(srv):
    return cs.Embedder(srv.base_url, KEY)


def test_index_covers_tracked_text_files_in_line_windows(tmp_path):
    body = "\n".join(f"line {i}" for i in range(1, 131))   # 130 lines
    root = make_repo(tmp_path, {
        "engine/cli.ts": body,
        "docs/notes.md": "short note\n",
        "assets/logo.png": "not really a png\n",
    })
    with FakeServer(ctx=10_000) as srv:
        idx = cs.build_index(root, embedder(srv), max_lines=60, overlap=10)
    spans = sorted((c["path"], c["start"], c["end"]) for c in idx.chunks)
    assert spans == [
        ("docs/notes.md", 1, 1),
        ("engine/cli.ts", 1, 60),
        ("engine/cli.ts", 51, 110),
        ("engine/cli.ts", 101, 130),
    ]
    assert len(idx.vectors) == len(idx.chunks)


def test_index_fails_loudly_when_a_chunk_is_too_large_for_the_server(tmp_path):
    root = make_repo(tmp_path, {"big.md": " ".join(["word"] * 500) + "\n"})
    with FakeServer(ctx=100) as srv, pytest.raises(cs.EmbedError, match="too large"):
        cs.build_index(root, embedder(srv))


def test_search_ranks_distinct_files_by_meaning_after_save_and_load(tmp_path):
    vault = "\n".join(["read the vault head commit through git"] * 70)   # 2 chunks, both on topic
    root = make_repo(tmp_path / "repo", {
        "engine/vault.ts": vault,
        "engine/cli.ts": "parse command line flags and print help\n",
        "docs/style.md": "colours and fonts for the dashboard\n",
    })
    with FakeServer(ctx=10_000) as srv:
        cs.build_index(root, embedder(srv)).save(tmp_path / "index.json")
        idx = cs.Index.load(tmp_path / "index.json")
        hits = cs.search(idx, embedder(srv), "where do we read the git head of the vault", k=3)
    paths = [h["path"] for h in hits]
    assert paths[0] == "engine/vault.ts"
    assert sorted(paths) == ["docs/style.md", "engine/cli.ts", "engine/vault.ts"]   # one hit per file
    assert hits[0]["score"] > hits[1]["score"] >= hits[2]["score"]
    assert (hits[0]["start"], hits[0]["end"]) in {(1, 60), (51, 70)}


def test_evaluate_reports_hit_at_k_for_embeddings_and_bm25(tmp_path):
    files = {f"docs/filler{i}.md": f"unrelated filler topic number {i}\n" for i in range(8)}
    files |= {"engine/vault.ts": "read the vault head commit through git\n",
              "engine/ledger.ts": "append token usage rows\n"}
    root = make_repo(tmp_path, files)
    questions = [
        {"q": "vault head commit", "answers": ["engine/vault.ts"]},
        {"q": "how much did the session spend", "answers": ["engine/ledger.ts"]},  # no shared word
    ]
    with FakeServer(ctx=10_000) as srv:
        idx = cs.build_index(root, embedder(srv))
        result = cs.evaluate(idx, embedder(srv), questions, k=5)
    for method in ("embed", "bm25"):
        r = result[method]
        assert (r["hits"], r["n"]) == (1, 2), method
        assert [p["rank"] for p in r["per_question"]] == [1, None], method
        assert len(r["per_question"][0]["top"]) == 5


def test_index_caps_chunk_size_in_characters_and_skips_oversize_files(tmp_path):
    long_line = "x" * 250
    root = make_repo(tmp_path, {
        "engine/min.ts": f"{long_line}\nshort two\nshort three\n",
        "report.html": "<p>generated</p>\n" * 200,                        # 3400 bytes
    })
    with FakeServer(ctx=10_000) as srv:
        idx = cs.build_index(root, embedder(srv), max_chars=100, max_file_bytes=1000)
    spans = [(c["path"], c["start"], c["end"]) for c in idx.chunks]
    assert spans == [("engine/min.ts", 1, 1)] * 3 + [("engine/min.ts", 2, 3)]
    assert all(len(c["text"]) <= 100 for c in idx.chunks)
    assert "".join(c["text"] for c in idx.chunks[:3]) == long_line
    assert idx.skipped == [{"path": "report.html", "bytes": 3400}]


def test_index_passes_over_a_tracked_file_deleted_from_the_working_tree(tmp_path):
    root = make_repo(tmp_path, {"engine/cli.ts": "parse flags\n", "engine/gone.ts": "old code\n"})
    (tmp_path / "engine/gone.ts").unlink()
    with FakeServer(ctx=10_000) as srv:
        idx = cs.build_index(root, embedder(srv))
    assert [c["path"] for c in idx.chunks] == ["engine/cli.ts"]
