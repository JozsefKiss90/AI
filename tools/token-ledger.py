#!/usr/bin/env python3
"""Token ledger: one CSV row per llama-server request, read from the journal.

Usage:
  token-ledger.py --since "10 min ago" --label baseline   # append rows
  token-ledger.py --summary [--label baseline]            # per-label totals

Parses llama.cpp (b13070) slot timing lines:
  ... | task 810 | prompt eval time =  13575.57 ms / 13391 tokens (...)
  ... | task 810 |        eval time =    624.10 ms /    20 tokens (...)
  ... | task 810 | stop processing: n_tokens = 13421, truncated = 0
prompt_total = n_tokens at release - generated; reused = prompt_total - evaluated.
Standard library only.
"""
import argparse
import csv
import os
import re
import statistics
import subprocess
import sys

LEDGER = os.path.expanduser("~/AI/benchmarks/token-ledger.csv")
UNITS = ("llama-coder", "llama-qwen38")
FIELDS = ["time", "service", "task", "prompt_total", "evaluated", "reused",
          "prefill_s", "generated", "decode_tps", "label"]

RE_PROMPT = re.compile(r"task (\d+) \| prompt eval time =\s*([\d.]+) ms /\s*(\d+) tokens")
RE_EVAL = re.compile(r"task (\d+) \|\s+eval time =\s*([\d.]+) ms /\s*(\d+) tokens")
RE_STOP = re.compile(r"task (\d+) \| stop processing: n_tokens = (\d+)")
RE_TIME = re.compile(r"^(\w{3} \d{2} \d{2}:\d{2}:\d{2})")


def parse(lines, service):
    """Turn journal lines into ledger rows (label left empty)."""
    tasks, rows = {}, []
    for line in lines:
        m = RE_PROMPT.search(line)
        if m:
            t = tasks.setdefault(m.group(1), {})
            t["prefill_ms"], t["evaluated"] = float(m.group(2)), int(m.group(3))
            continue
        m = RE_EVAL.search(line)
        if m:
            t = tasks.setdefault(m.group(1), {})
            t["decode_ms"], t["generated"] = float(m.group(2)), int(m.group(3))
            continue
        m = RE_STOP.search(line)
        if m:
            t = tasks.pop(m.group(1), {})
            if "evaluated" not in t:
                continue  # cancelled before prompt processing finished
            gen = t.get("generated", 0)
            total = max(int(m.group(2)) - gen, t["evaluated"])
            ts = RE_TIME.match(line)
            rows.append({
                "time": ts.group(1) if ts else "",
                "service": service,
                "task": m.group(1),
                "prompt_total": total,
                "evaluated": t["evaluated"],
                "reused": total - t["evaluated"],
                "prefill_s": round(t["prefill_ms"] / 1000, 2),
                "generated": gen,
                "decode_tps": round(gen / (t["decode_ms"] / 1000), 1) if t.get("decode_ms") else "",
                "label": "",
            })
    return rows


def read_journal(unit, since):
    out = subprocess.run(
        ["journalctl", "--user", "-u", unit, "--since", since, "--no-pager", "-o", "short"],
        capture_output=True, text=True, check=False)
    return out.stdout.splitlines()


def append(rows, path):
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)


def summary(path, label=None, out=sys.stdout):
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f) if label is None or r["label"] == label]
    groups = {}
    for r in rows:
        groups.setdefault(r["label"], []).append(r)
    print(f"{'label':28} {'reqs':>5} {'prompt_sum':>11} {'median':>7} {'max':>7} {'reuse%':>7} {'prefill_s':>9}", file=out)
    for lab, rs in groups.items():
        p = [int(r["prompt_total"]) for r in rs]
        reused = sum(int(r["reused"]) for r in rs)
        pre = sum(float(r["prefill_s"]) for r in rs)
        share = 100 * reused / sum(p) if sum(p) else 0
        print(f"{lab or '-':28} {len(rs):5} {sum(p):11} {int(statistics.median(p)):7} {max(p):7} {share:6.1f}% {pre:9.1f}", file=out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", help='journalctl --since value, e.g. "10 min ago"')
    ap.add_argument("--label", help="label written on new rows, or filter for --summary")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--ledger", default=LEDGER)
    ap.add_argument("--from-file", help="parse this log file instead of the journal (tests)")
    ap.add_argument("--service", default="file", help="service name for --from-file")
    a = ap.parse_args(argv)
    if a.summary:
        if not os.path.exists(a.ledger):
            print("no ledger yet", file=sys.stderr)
            return 1
        summary(a.ledger, a.label)
        return 0
    if not (a.since or a.from_file):
        ap.error("give --since (or --from-file)")
    rows = []
    if a.from_file:
        with open(a.from_file) as f:
            rows = parse(f.read().splitlines(), a.service)
    else:
        for unit in UNITS:
            rows += parse(read_journal(unit, a.since), unit)
    for r in rows:
        r["label"] = a.label or ""
    append(rows, a.ledger)
    for r in rows:
        print(f"{r['service']:13} task {r['task']:>6}  prompt {r['prompt_total']:>6}  "
              f"evaluated {r['evaluated']:>6}  reused {r['reused']:>6}  prefill {r['prefill_s']:>6}s  gen {r['generated']}")
    print(f"{len(rows)} row(s) -> {a.ledger}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
