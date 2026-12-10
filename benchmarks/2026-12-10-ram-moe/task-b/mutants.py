#!/usr/bin/env python3
"""Write the reference engine/cli.ts and five broken variants (ticket 08 C).

Usage: mutants.py <out-dir>. A model's tests/help.test.ts is run against each:
it should pass on M0 (the reference) and fail on M1-M5. Standard library only.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REF = (HERE / "reference-cli.ts").read_text()

# name -> (what is broken, old text, new text); old must occur exactly once.
MUTANTS = {
    "M1-separator": ("--help after -- is taken as help",
                     "const own = args.indexOf('--') === -1 ? args : args.slice(0, args.indexOf('--'));",
                     "const own = args;"),
    "M2-unsorted": ("help lists commands unsorted",
                    "Object.keys(USAGES).sort().map", "Object.keys(USAGES).map"),
    "M3-no-self": ("help leaves itself out of the list",
                   "Object.keys(USAGES).sort().map", "Object.keys(USAGES).filter((n) => n !== 'help').sort().map"),
    "M4-unknown-exit": ("help <unknown> exits 1",
                        "return usage === undefined ? unknown(wanted)",
                        "return usage === undefined ? { ...unknown(wanted), exitCode: 1 }"),
    "M5-first-only": ("--help is honoured only as the first argument",
                      "if (own.includes('--help'))", "if (own[0] === '--help')"),
}


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "M0-reference.ts").write_text(REF)
    for name, (_, old, new) in MUTANTS.items():
        if REF.count(old) != 1:
            sys.exit(f"{name}: anchor must occur exactly once in reference-cli.ts")
        (out / f"{name}.ts").write_text(REF.replace(old, new))
    print(" ".join(sorted(p.stem for p in out.glob("M*.ts"))))


if __name__ == "__main__":
    main()
