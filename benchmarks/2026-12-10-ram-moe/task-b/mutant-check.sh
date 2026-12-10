#!/usr/bin/env bash
# Mutant check for the multi-file task (ticket 08 C). Runs a model's
# tests/help.test.ts against the reference engine (base engine/ + reference
# cli.ts, M0) and five broken variants (M1-M5), scored per test by
# mutant-score.py: a mutant is killed when a test that passes on M0 fails on it.
# Tests that fail on M0 check behaviour the task leaves open (or the model's own
# code) and do not count. Prints e.g. `mutants=4/5 m0_pass=12/14 killed=M1,M2,...`
# Tests may import HELP_USAGE from engine/commands/help (its value is fixed by
# the task), so a shim module provides it; any other new import makes M0 fail.
# Usage: mutant-check.sh <clone> <out-dir>; the clone's engine/ is restored.
set -uo pipefail
clone=${1:?clone}; out=${2:?out dir}
here=$(cd "$(dirname "$0")" && pwd)
base=533a25c
cd "$clone" || exit 1
[[ -f tests/help.test.ts ]] || { echo "mutants=no-test-file"; exit 0; }
saved=$(mktemp -d); muts=$(mktemp -d)
cp -a engine "$saved/engine" || { echo "mutant-check: could not save engine/" >&2; exit 1; }
# Put the model's engine back however the loop ends (error, Ctrl-C, timeout).
restore() { rm -rf engine && cp -a "$saved/engine" engine && rm -rf "$saved" "$muts"; }
trap restore EXIT
python3 -I "$here/mutants.py" "$muts" > /dev/null || { echo "mutant-check: mutants.py failed" >&2; exit 1; }
for m in "$muts"/M*.ts; do
  rm -rf engine && git checkout -q "$base" -- engine && cp "$m" engine/cli.ts
  echo "export const HELP_USAGE = 'Usage: help [<command>]';" > engine/commands/help.ts
  npx vitest run tests/help.test.ts --reporter=json --outputFile="$out/mutant-$(basename "$m" .ts).json" \
    > "$out/mutant-$(basename "$m" .ts).txt" 2>&1
done
python3 -I "$here/mutant-score.py" "$out"
