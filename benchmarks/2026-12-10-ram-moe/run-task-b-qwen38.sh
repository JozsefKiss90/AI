#!/usr/bin/env bash
# Ticket 08 C: Qwen3.8 arm of the multi-file task, 3 runs. Precondition:
# llama-qwen38 loaded (8081). No -e: one failed run must not stop the others.
here=$(cd "$(dirname "$0")" && pwd)
for r in 1 2 3; do
  echo "== qwen38-b-r$r"
  OC_EXTRA=--standalone CLONES_DIR=/tmp/claude-1000/s/496219610242/scratchpad/clones-c \
    "$here/run-task-b.sh" local-qwen38/qwen38-27b "qwen38-b-r$r"
done
