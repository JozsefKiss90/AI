#!/usr/bin/env bash
# Ticket 08 Scenario D driver: for one embedding profile, start llama-server on the
# CPU (port 8084), index agentic-os, run the 10 questions, record RSS, VRAM and
# GTT, then stop the server. Usage: run-embed.sh <gemma|qwen> [repo]
set -euo pipefail
m=${1:?usage: run-embed.sh <gemma|qwen> [repo]}
repo=${2:-$HOME/Code/agentic-os}
here=$(cd "$(dirname "$0")" && pwd)
ai=$(cd "$here/../.." && pwd)
profile=$here/profile-local-embed-$m.env   # moved here after the reject
out=$here/$m
mkdir -p "$out"
# shellcheck source=/dev/null
source "$profile"
gpu=$GPU_SYSFS
extra=(--embedding)
[[ $m == qwen ]] && extra+=(--pooling last)

git -C "$repo" rev-parse HEAD > "$out/repo-commit.txt"
git -C "$repo" status --porcelain > "$out/repo-status.txt"   # empty = clean
cat "$gpu/mem_info_vram_used" "$gpu/mem_info_gtt_used" > "$out/gpu-before.txt"

"$ai/tools/llama-launch.sh" "$profile" "${extra[@]}" > "$out/server.log" 2>&1 &
pid=$!
trap 'kill -INT "$pid" 2>/dev/null; wait "$pid" 2>/dev/null || true' EXIT
ready=0
for _ in $(seq 120); do
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && { ready=1; break; }
  kill -0 "$pid" || { echo "server died; see $out/server.log" >&2; exit 1; }
  sleep 0.5
done
(( ready )) || { echo "server not healthy after 60 s; see $out/server.log" >&2; exit 1; }
grep VmRSS "/proc/$pid/status" > "$out/rss-loaded.txt"
cat "$gpu/mem_info_vram_used" "$gpu/mem_info_gtt_used" > "$out/gpu-loaded.txt"

cs=("$ai/tools/code-search.py" --api-key-file "$API_KEY_FILE" --preset "$m" --base-url "http://127.0.0.1:$PORT")
"${cs[@]}" index --repo "$repo" --out "$out/index.json" --pid $pid | tee "$out/index-stats.json"
"${cs[@]}" eval --index "$out/index.json" --questions "$here/questions.json" --out "$out/eval.json" | tee "$out/eval.txt"
grep -E 'VmRSS|VmHWM' "/proc/$pid/status" > "$out/rss-end.txt"
cat "$gpu/mem_info_vram_used" "$gpu/mem_info_gtt_used" > "$out/gpu-end.txt"
