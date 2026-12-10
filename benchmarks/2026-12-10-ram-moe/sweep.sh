#!/usr/bin/env bash
# N_CPU_MOE sweep for ticket 08 C: llama-bench pp512, pp4096, tg128 (-r 3) at
# each point, with whole-card VRAM, GTT and llama-bench RSS sampled every 0.5 s.
# A point whose GTT grows by more than 1 GiB spilled to system RAM: invalid.
# Precondition: no other llama server running (the card and CPU are idle).
# Usage: sweep.sh <model.gguf> <n_cpu_moe>... ; results in ./sweep/
set -uo pipefail
model=${1:?model}; shift
here=$(cd "$(dirname "$0")" && pwd)
bench=/home/jozsef/AI/runtimes/llama.cpp/b13070/llama-bench
gpu=/sys/bus/pci/devices/0000:03:00.0
mib=1048576
mkdir -p "$here/sweep"
for n in "$@"; do
  out=$here/sweep/ncmoe-$n
  vram0=$(( $(cat $gpu/mem_info_vram_used) / mib )); gtt0=$(( $(cat $gpu/mem_info_gtt_used) / mib ))
  "$bench" -m "$model" -dev Vulkan0 -ngl 99 -ncmoe "$n" -fa 1 -t 16 \
    -p 512,4096 -n 128 -r 3 -o md > "$out.md" 2> "$out.stderr" &
  pid=$!
  peak_vram=0; peak_gtt=0; peak_rss=0; min_avail=999999999
  while kill -0 $pid 2>/dev/null; do
    vram=$(( $(cat $gpu/mem_info_vram_used) / mib )); gtt=$(( $(cat $gpu/mem_info_gtt_used) / mib ))
    rss=$(( $(awk '/VmRSS/{print $2}' /proc/$pid/status 2>/dev/null || echo 0) / 1024 ))
    avail=$(( $(awk '/MemAvailable/{print $2}' /proc/meminfo) / 1024 )); (( avail < min_avail )) && min_avail=$avail
    (( vram > peak_vram )) && peak_vram=$vram; (( gtt > peak_gtt )) && peak_gtt=$gtt; (( rss > peak_rss )) && peak_rss=$rss
    sleep 0.5
  done
  wait $pid; rc=$?
  spill=$(( peak_gtt - gtt0 ))
  valid=yes; (( spill > 1024 || rc != 0 )) && valid=no
  echo "ncmoe=$n rc=$rc vram_before=$vram0 peak_vram=$peak_vram vram_delta=$(( peak_vram - vram0 )) gtt_growth=$spill peak_rss_mib=$peak_rss min_memavail_mib=$min_avail valid=$valid" | tee "$out.txt"
done
