#!/usr/bin/env bash
# Health check for a llama-server started by llama-launch.sh.
# Waits for /health to answer 200, then fails if GPU memory spilled into
# system RAM (GTT grew by more than GTT_GROWTH_LIMIT_MIB since before load).
# Used as ExecStartPost of the llama-coder unit; also runnable by hand.
# Usage: llama-health.sh <profile.env> [wait-seconds]
set -euo pipefail
profile=${1:?usage: llama-health.sh <profile.env> [wait-seconds]}
wait_s=${2:-180}
source "$profile"
: "${PORT:?}" "${GPU_SYSFS:?}" "${GTT_GROWTH_LIMIT_MIB:?missing in profile}"

deadline=$(( SECONDS + wait_s ))
until [[ $(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/health") == 200 ]]; do
  (( SECONDS < deadline )) || { echo "llama-health: /health not ready after ${wait_s}s" >&2; exit 1; }
  # Under systemd, stop waiting once the launcher/server has exited (e.g. the
  # VRAM budget refused the load): its own exit code is the real failure.
  if [[ -n ${MAINPID:-} ]] && ! kill -0 "$MAINPID" 2>/dev/null; then
    echo "llama-health: server process $MAINPID exited before /health was ready" >&2; exit 1
  fi
  sleep 1
done

mib=1048576
gtt_now=$(( $(cat "$GPU_SYSFS/mem_info_gtt_used") / mib ))
base_file=${RUNTIME_DIRECTORY:-/run/user/$(id -u)/llama-coder}/gtt-before
if [[ -r $base_file ]]; then
  gtt_before=$(( $(cat "$base_file") / mib ))
  growth=$(( gtt_now - gtt_before ))
  if (( growth > GTT_GROWTH_LIMIT_MIB )); then
    echo "llama-health: GTT grew ${growth} MiB (${gtt_before} -> ${gtt_now}); model spilled to system RAM" >&2
    exit 5
  fi
  echo "llama-health: ok, GTT growth ${growth} MiB (limit ${GTT_GROWTH_LIMIT_MIB})" >&2
else
  echo "llama-health: ok (/health 200; no GTT baseline, spill check skipped)" >&2
fi
