#!/usr/bin/env bash
# Ticket 08 B contention runs. Preconditions: llama-qwen38 (8081),
# llama-coder-hybrid (8082) and local-qwen3-8b-cpu (8083) loaded; nothing else
# using the GPU or CPU. Arms interleave so drift shows up as spread, not bias.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p contention
for rep in 1 2; do
  ./contention.py --label "alone-$rep"  --out "contention/alone-$rep.json"
  ./contention.py --label "hybrid-$rep" --out "contention/hybrid-$rep.json" --helper-url http://127.0.0.1:8082
  ./contention.py --label "cpu8b-$rep"  --out "contention/cpu8b-$rep.json"  --helper-url http://127.0.0.1:8083
done
# Helper speed with Qwen3.8 idle, for comparison with its speed under contention.
./contention.py --label hybrid-only --out contention/hybrid-only.json --helper-url http://127.0.0.1:8082 --no-main
./contention.py --label cpu8b-only  --out contention/cpu8b-only.json  --helper-url http://127.0.0.1:8083 --no-main
