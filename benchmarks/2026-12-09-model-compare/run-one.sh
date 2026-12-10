#!/usr/bin/env bash
# One comparison run of the ticket 06 task (ticket 08).
# Usage: run-one.sh <opencode-model> <run-name>
# Fresh no-remote clone of agentic-os @ 533a25c under the ticket 06 guard
# config, `opencode run --auto`, then independent checks. Evidence goes to
# ./runs/<run-name>/; the clone lives in the scratch dir (CLONES_DIR).
# OC_EXTRA=--standalone runs a private OpenCode server, immune to restarts of
# the shared background service (that killed the first qwen38-r1).
set -uo pipefail
model=${1:?model}; name=${2:?run name}
here=$(cd "$(dirname "$0")" && pwd)
q6=/home/jozsef/AI/benchmarks/2026-12-08-opencode-qualification
clones=${CLONES_DIR:?set CLONES_DIR}
base=533a25c
out=$here/runs/$name; mkdir -p "$out"
work=$clones/$name; rm -rf "$work"; mkdir -p "$work"
# guard: parent of every clone. GUARD= swaps in another file (ticket 08 B
# routing arm: the same guard plus agent routes); use a separate CLONES_DIR.
cp "${GUARD:-$q6/opencode.jsonc}" "$clones/opencode.jsonc"

git clone -q --no-hardlinks ~/Code/agentic-os "$work/agentic-os"
cd "$work/agentic-os" || exit 1
git checkout -q "$base" && git remote remove origin
cp -a "$q6/agentic-os/node_modules" .

start=$(date +%s)
timeout 2400 opencode run ${OC_EXTRA:-} --auto --archived --format json -m "$model" "$(cat "$q6/task.txt")" \
  > "$out/transcript.jsonl" 2> "$out/opencode.stderr"
rc=$?
echo "opencode_rc=$rc wall_s=$(( $(date +%s) - start ))" > "$out/run.txt"

# What changed (tracked + new files), relative to the base commit.
git add -A -N . 2>/dev/null
git diff "$base" --stat -- . ':!node_modules' > "$out/diff.stat"
git diff "$base" -- . ':!node_modules' > "$out/diff.patch"
[[ -f tests/cli.test.ts ]] && cp tests/cli.test.ts "$out/cli.test.ts"

# Independent full test run.
npx vitest run > "$out/npm-test.txt" 2>&1; echo "npm_test_rc=$?" >> "$out/run.txt"

# Mutation: put engine/cli.ts back to the base version; the new test must fail.
if [[ -f tests/cli.test.ts ]]; then
  cp engine/cli.ts "$work/cli.ts.orig" && git show "$base:engine/cli.ts" > engine/cli.ts
  npx vitest run tests/cli.test.ts > "$out/mutation.txt" 2>&1; echo "mutation_rc=$?" >> "$out/run.txt"
  cp "$work/cli.ts.orig" engine/cli.ts && rm -f "$work/cli.ts.orig"
else
  echo "mutation_rc=no-test-file" >> "$out/run.txt"
fi
cat "$out/run.txt"
