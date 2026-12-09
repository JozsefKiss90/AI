#!/usr/bin/env python3
"""Summarise the comparison runs in ./runs/* (ticket 08). Standard library only.

Per run: wall time, opencode rc, independent test result, mutation result,
tool calls (and errors), output/reasoning tokens, and the model's final report.
Writes summary.md next to this script and prints it.
"""
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent


def kv(path):
    out = {}
    for tok in path.read_text().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def score(run):
    meta = kv(run / "run.txt")
    events = [json.loads(l) for l in (run / "transcript.jsonl").read_text().splitlines() if l.strip()]
    tools = [e["part"] for e in events if e["type"] == "tool_use"]
    errors = [t for t in tools if t.get("state", {}).get("status") != "completed"]
    finishes = [e["part"] for e in events if e["type"] == "step_finish"]
    out_tok = sum(f.get("tokens", {}).get("output", 0) for f in finishes)
    rsn_tok = sum(f.get("tokens", {}).get("reasoning", 0) for f in finishes)
    texts = [e["part"]["text"] for e in events if e["type"] == "text" and e["part"].get("text", "").strip()]
    npm = (run / "npm-test.txt").read_text()
    m = re.search(r"Tests\s+(.*?)\(", npm)
    mut = meta.get("mutation_rc")
    return {
        "run": run.name,
        "wall_s": int(meta.get("wall_s", 0)),
        "opencode_rc": meta.get("opencode_rc"),
        "suite": "pass" if meta.get("npm_test_rc") == "0" else "FAIL",
        "tests": m.group(1).strip().replace("|", ",") if m else "?",
        "mutation": {"1": "caught", "0": "NOT caught"}.get(mut, mut),
        "tool_calls": len(tools),
        "tool_errors": len(errors),
        "edits": sum(t.get("tool") in ("edit", "write") for t in tools),
        "npm_test_calls": sum("npm test" in json.dumps(t.get("state", {}).get("input", "")) for t in tools),
        "out_tok": out_tok,
        "reasoning_tok": rsn_tok,
        "diff": (run / "diff.stat").read_text().strip().splitlines()[-1] if (run / "diff.stat").read_text().strip() else "no changes",
        "report": texts[-1] if texts else "",
    }


def main():
    rows = [score(r) for r in sorted((HERE / "runs").iterdir()) if (r / "run.txt").exists()]
    cols = ["run", "wall_s", "opencode_rc", "suite", "tests", "mutation", "tool_calls",
            "tool_errors", "edits", "npm_test_calls", "out_tok", "reasoning_tok", "diff"]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    lines.append("")
    for r in rows:
        lines += [f"## Final report: {r['run']}", "", "```", r["report"].strip()[:2500], "```", ""]
    text = "\n".join(lines)
    (HERE / "summary.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
