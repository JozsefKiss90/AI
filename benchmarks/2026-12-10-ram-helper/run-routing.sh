#!/usr/bin/env bash
# Ticket 08 B routing runs: the ticket 06 task 3x on Qwen3.8 alone (base) and
# 3x with title + explore routed to llama-coder-hybrid (routed), interleaved.
# Preconditions: llama-qwen38 and llama-coder-hybrid active, nothing else busy.
# Runs land in ../2026-12-09-model-compare/runs/b-*; helper and main request
# counts per run (from the unit journals) go to routing-requests.txt.
# No -e, like run-one.sh: one failed run must not stop the others; run.txt records it.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mc=$here/../2026-12-09-model-compare
scratch=${SCRATCH:?set SCRATCH}
export OC_EXTRA=--standalone
slots() { journalctl --user -u "$1" --no-pager --since "$2" | grep -c "launch_slot_"; }
for r in 1 2 3; do
  for arm in base routed; do
    since=$(date '+%Y-%m-%d %H:%M:%S')
    guard=""; [[ $arm == routed ]] && guard=$here/opencode-routed.jsonc   # empty: run-one.sh's default guard
    GUARD=$guard CLONES_DIR=$scratch/clones-$arm "$mc/run-one.sh" local-qwen38/qwen38-27b "b-$arm-r$r"
    sleep 2
    echo "b-$arm-r$r main_requests=$(slots llama-qwen38 "$since") helper_requests=$(slots llama-coder-hybrid "$since")" | tee -a "$here/routing-requests.txt"
  done
done
