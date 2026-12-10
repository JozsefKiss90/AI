#!/usr/bin/env bash
# One run of the harder multi-file task (ticket 08 C): add a `help` command and
# `--help` to every command of agentic-os. Same clone, guard and OpenCode call
# as ../2026-12-09-model-compare/run-one.sh; the checks differ.
# Usage: CLONES_DIR=<scratch> run-task-b.sh <opencode-model> <run-name>
# Evidence goes to ./runs/<run-name>/.
#   suite       independent `vitest run` of the whole repo
#   typecheck   `tsc --noEmit` (strict, noUncheckedIndexedAccess)
#   acceptance  task-b/acceptance.test.ts (hidden from the model), passed/total
#   mutants     the model's tests/help.test.ts against task-b/reference-cli.ts
#               (M0) and five broken variants (M1-M5); killed/5, per test
set -uo pipefail
model=${1:?model}; name=${2:?run name}
here=$(cd "$(dirname "$0")" && pwd)
q6=/home/jozsef/AI/benchmarks/2026-12-08-opencode-qualification
clones=${CLONES_DIR:?set CLONES_DIR}
base=533a25c
out=$here/runs/$name
# A fresh name per run: stale files from an earlier run would be scored.
[[ -e $out ]] && { echo "run-task-b: $out exists; pick a new run name" >&2; exit 1; }
mkdir -p "$out"
work=$clones/$name; rm -rf "$work"; mkdir -p "$work"
# GUARD= swaps in another guard file (e.g. one that adds a provider).
cp "${GUARD:-$q6/opencode.jsonc}" "$clones/opencode.jsonc"

git clone -q --no-hardlinks ~/Code/agentic-os "$work/agentic-os"
cd "$work/agentic-os" || exit 1
git checkout -q "$base" && git remote remove origin
cp -a "$q6/agentic-os/node_modules" .

start=$(date +%s)
timeout 3600 opencode run ${OC_EXTRA:-} --auto --archived --format json -m "$model" "$(cat "$here/task-b/task.txt")" \
  > "$out/transcript.jsonl" 2> "$out/opencode.stderr"
rc=$?
echo "opencode_rc=$rc wall_s=$(( $(date +%s) - start ))" > "$out/run.txt"

git add -A -N . 2>/dev/null
git diff "$base" --stat -- . ':!node_modules' > "$out/diff.stat"
git diff "$base" -- . ':!node_modules' > "$out/diff.patch"
[[ -f tests/help.test.ts ]] && cp tests/help.test.ts "$out/help.test.ts"

npx vitest run > "$out/npm-test.txt" 2>&1; echo "npm_test_rc=$?" >> "$out/run.txt"
npx tsc --noEmit > "$out/typecheck.txt" 2>&1; echo "typecheck_rc=$?" >> "$out/run.txt"

cp "$here/task-b/acceptance.test.ts" tests/zz-acceptance.test.ts
npx vitest run tests/zz-acceptance.test.ts > "$out/acceptance.txt" 2>&1
# "Tests  25 passed | 1 failed (26)": passed count over the total in brackets.
tests=$(grep -E '^\s+Tests' "$out/acceptance.txt")
passed=$(grep -oE '[0-9]+ passed' <<< "$tests" | grep -oE '[0-9]+')
total=$(grep -oE '\([0-9]+\)' <<< "$tests" | tr -d '()')
echo "acceptance=${passed:-0}/${total:-?}" >> "$out/run.txt"
rm -f tests/zz-acceptance.test.ts

# Mutants (task-b/mutant-check.sh): the model's tests against the reference
# engine and five broken variants, scored per test.
"$here/task-b/mutant-check.sh" "$work/agentic-os" "$out" >> "$out/run.txt"
cat "$out/run.txt"
