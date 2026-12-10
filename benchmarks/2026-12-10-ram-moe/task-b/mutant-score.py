#!/usr/bin/env python3
"""Score a model's tests against the mutants (ticket 08 C). Standard library only.

Reads <dir>/mutant-M*.json (vitest JSON reports). A test counts if it passes on
M0, the reference; a mutant is killed when at least one counted test fails on it.
Prints: mutants=<killed>/5 m0_pass=<passed>/<total> killed=<names> survived=<names>
"""
import json
import pathlib
import sys


def outcomes(path):
    """Test name -> passed?; {} when the file did not load (no tests ran)."""
    try:
        report = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return {a["fullName"]: a["status"] == "passed"
            for f in report.get("testResults", []) for a in f.get("assertionResults", [])}


def main():
    d = pathlib.Path(sys.argv[1])
    ref = outcomes(d / "mutant-M0-reference.json")
    good = {name for name, ok in ref.items() if ok}
    killed, survived = [], []
    for path in sorted(d.glob("mutant-M[1-9]*.json")):
        name = path.stem.removeprefix("mutant-")
        res = outcomes(path)
        # A test missing from a mutant's report (file failed to load) counts as failed.
        (killed if any(not res.get(t, False) for t in good) else survived).append(name)
    if not good:
        killed, survived = [], [p.stem.removeprefix("mutant-") for p in sorted(d.glob("mutant-M[1-9]*.json"))]
    print(f"mutants={len(killed)}/{len(killed) + len(survived)} m0_pass={len(good)}/{len(ref)} "
          f"killed={','.join(killed) or '-'} survived={','.join(survived) or '-'}")


if __name__ == "__main__":
    main()
