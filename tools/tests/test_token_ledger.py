"""Tests for token-ledger.py against a captured llama-server log (2026-12-09)."""
import importlib.util
import io
import os

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("token_ledger", os.path.join(HERE, "..", "token-ledger.py"))
tl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tl)
FIXTURE = os.path.join(HERE, "fixtures", "llama-qwen38-2026-12-09.log")


def rows():
    with open(FIXTURE) as f:
        return tl.parse(f.read().splitlines(), "llama-qwen38")


def test_cold_baseline_request():
    r = {x["task"]: x for x in rows()}["810"]
    assert r["evaluated"] == 13391
    assert r["generated"] == 20
    assert r["prompt_total"] == 13401
    assert r["reused"] == 10
    assert r["prefill_s"] == 13.58


def test_cached_repeat_reuses_prefix():
    r = {x["task"]: x for x in rows()}["1040"]
    assert r["evaluated"] == 4
    assert r["reused"] > 13000


def test_cancelled_task_is_skipped():
    lines = ["x | task 5 | stop processing: n_tokens = 100, truncated = 0"]
    assert tl.parse(lines, "s") == []


def test_append_and_summary(tmp_path):
    path = tmp_path / "ledger.csv"
    rs = rows()
    for r in rs:
        r["label"] = "t"
    tl.append(rs, str(path))
    out = io.StringIO()
    tl.summary(str(path), "t", out)
    text = out.getvalue()
    assert "t " in text and str(len(rs)) in text
