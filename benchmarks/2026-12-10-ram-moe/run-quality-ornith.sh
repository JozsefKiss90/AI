#!/usr/bin/env bash
# Ticket 08 C quality runs for Ornith: the ticket 06 task 3x (evidence in
# ../2026-12-09-model-compare/runs/c-ornith-r*) and the multi-file task 3x
# (./runs/ornith-b-r*). Precondition: local-ornith loaded on 8085 and nothing
# else on the GPU. No -e: one failed run must not stop the others.
here=$(cd "$(dirname "$0")" && pwd)
# CLONES_ROOT: a scratch folder for the throwaway clones (first run: the session scratchpad).
scratch=${CLONES_ROOT:?set CLONES_ROOT}
for r in 1 2 3; do
  echo "== c-ornith-r$r (ticket 06 task)"
  OC_EXTRA=--standalone GUARD=$here/opencode-ornith.jsonc CLONES_DIR=$scratch/clones-c6 \
    "$here/../2026-12-09-model-compare/run-one.sh" local-ornith/ornith-122b "c-ornith-r$r"
done
for r in 1 2 3; do
  echo "== ornith-b-r$r (multi-file task)"
  OC_EXTRA=--standalone GUARD=$here/opencode-ornith.jsonc CLONES_DIR=$scratch/clones-c \
    "$here/run-task-b.sh" local-ornith/ornith-122b "ornith-b-r$r"
done
