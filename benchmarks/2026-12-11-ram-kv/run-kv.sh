#!/usr/bin/env bash
# Ticket 08 Scenario E driver: Qwen3.8 KV cache in system RAM (--no-kv-offload)
# vs 8-bit KV on the GPU. Precondition: no other llama server running.
#
#   run-kv.sh bench <gpu-f16|gpu-q8|ram-f16>   llama-bench pp512/tg128 -r 3
#   run-kv.sh server <q8|kvram>                server at 262144 from the profile here:
#                                              load VRAM/GTT/RSS, short live request,
#                                              AFK per-step metric; q8 also a ~250K needle
# Every phase samples whole-card VRAM, GTT, process RSS and MemAvailable every
# 0.5 s into a peaks file. Results go to ./bench/ and ./server-<arm>/.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
ai=$(cd "$here/../.." && pwd)
gpu=/sys/bus/pci/devices/0000:03:00.0
mib=1048576
model=$ai/models/unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q4_K_M.gguf
bench=$ai/runtimes/llama.cpp/b13070/llama-bench
driver=$here/../2026-12-10-ram-helper/contention.py
needle=$here/../2026-12-10-ram-moe/needle.py

# The Vulkan device order is not stable across boots (2026-12-11: the iGPU became
# Vulkan0, the R9700 Vulkan1). Resolve the R9700 (RADV GFX1201) by name.
dev=$("$ai/runtimes/llama.cpp/b13070/llama-server" --list-devices 2>/dev/null |
      awk -F: '/GFX1201/{gsub(/ /,"",$1); print $1; exit}')
[[ -n $dev ]] || { echo "R9700 (GFX1201) not among the Vulkan devices" >&2; exit 1; }

if pgrep -x llama-server >/dev/null || pgrep -x llama-bench >/dev/null; then
  echo "another llama server/bench is running; stop it first" >&2; exit 1
fi

# sample <pid> <out>: peaks of VRAM, GTT, RSS and the lowest MemAvailable until <pid> exits
# or the sampler is killed (it rewrites <out> each tick, so the file is always current).
sample() {
  local pid=$1 out=$2 vram gtt rss avail
  local vram0 gtt0 pv=0 pg=0 pr=0 ma=999999999
  vram0=$(( $(cat $gpu/mem_info_vram_used) / mib )); gtt0=$(( $(cat $gpu/mem_info_gtt_used) / mib ))
  while kill -0 "$pid" 2>/dev/null; do
    vram=$(( $(cat $gpu/mem_info_vram_used) / mib )); gtt=$(( $(cat $gpu/mem_info_gtt_used) / mib ))
    rss=$(( $(awk '/VmRSS/{print $2}' "/proc/$pid/status" 2>/dev/null || echo 0) / 1024 ))
    avail=$(( $(awk '/MemAvailable/{print $2}' /proc/meminfo) / 1024 ))
    (( vram > pv )) && pv=$vram; (( gtt > pg )) && pg=$gtt; (( rss > pr )) && pr=$rss
    (( avail < ma )) && ma=$avail
    echo "vram_before_mib=$vram0 peak_vram_mib=$pv gtt_before_mib=$gtt0 peak_gtt_mib=$pg peak_rss_mib=$pr min_memavail_mib=$ma" > "$out"
    sleep 0.5
  done
}

case ${1:-} in
bench)
  arm=${2:?arm}
  case $arm in
    gpu-f16) flags=(-ctk f16 -ctv f16) ;;
    gpu-q8)  flags=(-ctk q8_0 -ctv q8_0) ;;
    ram-f16) flags=(-ctk f16 -ctv f16 -nkvo 1) ;;
    *) echo "unknown arm $arm" >&2; exit 2 ;;
  esac
  mkdir -p "$here/bench"; out=$here/bench/$arm
  "$bench" -m "$model" -dev "$dev" -ngl 99 -fa 1 -t 16 "${flags[@]}" \
    -p 512 -n 128 -r 3 -o md > "$out.md" 2> "$out.stderr" &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  sample $pid "$out.peaks.txt"
  rc=0; wait $pid || rc=$?
  echo "rc=$rc" >> "$out.peaks.txt"
  cat "$out.md" "$out.peaks.txt"
  ;;
server)
  arm=${2:?arm}
  [[ $arm == q8 || $arm == kvram ]] || { echo "unknown arm $arm (q8, kvram)" >&2; exit 2; }
  profile=$here/profile-qwen38-256k-$arm.env
  # shellcheck source=/dev/null
  source "$profile"
  [[ $DEVICE == "$dev" ]] || { echo "profile DEVICE=$DEVICE but the R9700 is $dev" >&2; exit 1; }
  out=$here/server-$arm; mkdir -p "$out"
  url=http://127.0.0.1:$PORT
  "$ai/tools/llama-launch.sh" "$profile" > "$out/server.log" 2>&1 &
  pid=$!
  spid=
  trap '[[ -n $spid ]] && kill "$spid" 2>/dev/null; kill -INT "$pid" 2>/dev/null; wait "$pid" 2>/dev/null || true' EXIT
  sample $pid "$out/peaks.txt" & spid=$!
  ready=0
  for _ in $(seq 240); do
    curl -sf "$url/health" >/dev/null && { ready=1; break; }
    kill -0 "$pid" || { echo "server died; see $out/server.log" >&2; exit 1; }
    sleep 0.5
  done
  (( ready )) || { echo "server not healthy after 120 s" >&2; exit 1; }
  { grep VmRSS "/proc/$pid/status"; echo "vram_used_mib=$(( $(cat $gpu/mem_info_vram_used) / mib ))"
    echo "gtt_used_mib=$(( $(cat $gpu/mem_info_gtt_used) / mib ))"
    echo "memavailable_mib=$(( $(awk '/MemAvailable/{print $2}' /proc/meminfo) / 1024 ))"; } > "$out/load.txt"
  cat "$out/load.txt"
  # Short live request, same size for both arms: 2K warm prefix, 3 steps of +500 / 128 out.
  python3 "$driver" --label "$arm-short" --main-url "$url" --api-key-file "$API_KEY_FILE" \
    --prefix-tokens 2000 --step-tokens 500 --out-tokens 128 --steps 3 --out "$out/short.json"
  # AFK per-step metric as in Scenarios B/C (20K warm prefix, 5 x +3K / 500 out).
  python3 "$driver" --label "$arm-perstep" --main-url "$url" --api-key-file "$API_KEY_FILE" \
    --out "$out/per-step.json"
  # A needle near the full 256K, on the GPU arm only (the RAM arm is too slow to fill it).
  [[ $arm == q8 ]] && python3 "$needle" "$url" "$out/needle-250k.json" 250000
  grep -E 'VmRSS|VmHWM' "/proc/$pid/status" > "$out/rss-end.txt"
  cat "$out/peaks.txt"
  ;;
*) echo "usage: run-kv.sh bench <gpu-f16|gpu-q8|ram-f16> | server <q8|kvram>" >&2; exit 2 ;;
esac
