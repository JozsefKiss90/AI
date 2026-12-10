#!/usr/bin/env python3
"""Summarise the multi-file task runs in ./runs/* (ticket 08 C). Standard library only.

Reuses score() from ../2026-12-09-model-compare/score.py for wall time, suite,
tool calls and the final report; adds typecheck, acceptance and mutant results.
Writes runs-summary.md next to this script and prints it.
"""
import importlib.util
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("score", HERE.parent / "2026-12-09-model-compare" / "score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def row(run):
    r = score.score(run)
    meta = score.kv(run / "run.txt")
    r["typecheck"] = "pass" if meta.get("typecheck_rc") == "0" else "FAIL"
    r["acceptance"] = meta.get("acceptance", "?")
    r["mutants"] = meta.get("mutants", "?")
    r["m0_pass"] = meta.get("m0_pass", "?")
    r["survived"] = meta.get("survived", "?")
    return r


def main():
    rows = [row(r) for r in sorted((HERE / "runs").iterdir()) if (r / "run.txt").exists()]
    cols = ["run", "wall_s", "suite", "tests", "typecheck", "acceptance", "mutants", "m0_pass",
            "survived", "tool_calls", "tool_errors", "edits", "out_tok", "diff"]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    lines.append("")
    for r in rows:
        lines += [f"## Final report: {r['run']}", "", "```", r["report"].strip()[:3000], "```", ""]
    text = "\n".join(lines)
    (HERE / "runs-summary.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
