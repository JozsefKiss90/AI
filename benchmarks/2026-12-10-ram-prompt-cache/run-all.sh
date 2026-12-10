#!/usr/bin/env bash
# Ticket 08 Scenario A: prompt-cache benchmark for both profiles at --cache-ram 0, 8192, 32768.
# Runs each server by hand through llama-launch.sh with a copy of its profile whose
# CACHE_RAM_MIB is overridden; the real profiles and services are not touched.
# Usage: run-all.sh <scratch-dir> [cap]   (systemd services must be stopped first)
#   cap: only the coder at 32768 with 10 x 40K sessions (~37 GiB, above the cap),
#        to confirm the adopted limit holds.
set -euo pipefail
AI=/home/jozsef/AI
OUT=$(cd "$(dirname "$0")" && pwd)
TMP=${1:?scratch dir for profile copies}
MODE=${2:-all}
pid=
trap '[[ -n $pid ]] && kill -INT "$pid" 2>/dev/null && wait "$pid" 2>/dev/null' EXIT
KEY=$HOME/.config/llama/api-key
mkdir -p "$TMP"

wait_vram_drained() {  # until VRAM use is back under 3 GiB (desktop only)
  for _ in $(seq 60); do
    (( $(cat /sys/bus/pci/devices/0000:03:00.0/mem_info_vram_used) < 3 * 1024**3 )) && return 0
    sleep 0.5
  done
  echo "VRAM did not drain" >&2; return 1
}

run_one() {  # profile label port x_tokens cache_mib [sessions] [tag]
  local profile=$1 label=$2 port=$3 xtok=$4 cache=$5 sessions=${6:-5} tag=${7:-}
  local p="$TMP/$label-$cache.env" name="$label-$cache$tag"
  sed "s/^CACHE_RAM_MIB=.*/CACHE_RAM_MIB=$cache/" "$AI/profiles/$profile" > "$p"
  wait_vram_drained
  "$AI/tools/llama-launch.sh" "$p" > "$OUT/server-$name.log" 2>&1 &
  pid=$!
  local ready=
  for _ in $(seq 300); do
    curl -sf "http://127.0.0.1:$port/health" >/dev/null && { ready=1; break; }
    kill -0 "$pid" 2>/dev/null || { echo "server $name died" >&2; return 1; }
    sleep 1
  done
  [[ -n $ready ]] || { echo "server $name not healthy after 300 s" >&2; return 1; }
  echo "== $name pid=$pid $(date +%T)"
  python3 "$AI/tools/cache-bench.py" run --base-url "http://127.0.0.1:$port" --api-key-file "$KEY" \
    --label "$label" --cache-ram-mib "$cache" --pid "$pid" --x-tokens "$xtok" --y-tokens 10000 \
    --sessions "$sessions" --rotation-tokens 40000 --rounds 2 --out "$OUT/$name.json"
  kill -INT "$pid"; wait "$pid" || true
  pid=
}

if [[ $MODE == cap ]]; then
  run_one local-coder.env coder 8080 50000 32768 10 -10sessions
  python3 "$AI/tools/cache-bench.py" summary "$OUT/coder-32768-10sessions.json"
  exit 0
fi

for cache in 0 8192 32768; do
  run_one local-qwen38.env qwen38 8081 60000 "$cache"
  run_one local-coder.env coder 8080 50000 "$cache"
done
python3 "$AI/tools/cache-bench.py" summary "$OUT"/qwen38-{0,8192,32768}.json "$OUT"/coder-{0,8192,32768}.json > "$OUT/summary.md"
cat "$OUT/summary.md"
