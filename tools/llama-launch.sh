#!/usr/bin/env bash
# Launch llama-server from a ModelProfile env file. Fails closed: no fallback
# to another model, quantization, device or the CPU.
# Usage: llama-launch.sh <profile.env> [extra llama-server args...]
set -euo pipefail

profile=${1:?usage: llama-launch.sh <profile.env> [extra args]}
shift
[[ -r $profile ]] || { echo "llama-launch: profile not readable: $profile" >&2; exit 2; }
# shellcheck source=/dev/null
source "$profile"

for v in MODEL_PATH MODEL_SIZE RUNTIME DEVICE CTX_SIZE PORT API_KEY_FILE; do
  [[ -n ${!v:-} ]] || { echo "llama-launch: $v missing in $profile" >&2; exit 2; }
done
[[ -f $MODEL_PATH ]] || { echo "llama-launch: model missing: $MODEL_PATH" >&2; exit 3; }
actual=$(stat -c %s "$MODEL_PATH")
[[ $actual == "$MODEL_SIZE" ]] || {
  echo "llama-launch: size mismatch for $MODEL_PATH ($actual != $MODEL_SIZE)" >&2; exit 3; }
[[ -x $RUNTIME ]] || { echo "llama-launch: runtime not executable: $RUNTIME" >&2; exit 3; }

# Which card. Vulkan device numbers are not stable across boots (2026-12-11: the
# iGPU became Vulkan0 and the R9700 Vulkan1), while the VRAM and GTT checks read
# GPU_SYSFS by PCI address. DEVICE=auto picks the device whose name contains
# GPU_NAME, so the model lands on the card those checks watch. DEVICE=VulkanN is
# the stricter form: the launcher only checks that N is that card, and refuses if not.
if [[ $DEVICE != none ]]; then
  [[ -n ${GPU_NAME:-} ]] || {
    echo "llama-launch: GPU_NAME missing in $profile (part of the card's name in --list-devices, e.g. GFX1201)" >&2; exit 2; }
  mapfile -t matches < <("$RUNTIME" --list-devices 2>/dev/null |
    awk -v n="$GPU_NAME" '/^ *[A-Za-z]+[0-9]+: / && index($0, n) { sub(/^ */, ""); sub(/:.*/, ""); print }')
  case ${#matches[@]} in
    1) card=${matches[0]} ;;
    0) echo "llama-launch: no Vulkan device matches GPU_NAME=$GPU_NAME ($RUNTIME --list-devices)" >&2; exit 3 ;;
    *) echo "llama-launch: more than one Vulkan device matches GPU_NAME=$GPU_NAME (${matches[*]})" >&2; exit 3 ;;
  esac
  if [[ $DEVICE == auto ]]; then
    DEVICE=$card
  elif [[ $DEVICE != "$card" ]]; then
    echo "llama-launch: DEVICE=$DEVICE in $profile, but GPU_NAME=$GPU_NAME is $card; set DEVICE=$card or auto" >&2; exit 2
  fi
fi

# Memory-shaping flags come only from the profile, so the budget check below holds.
# Weight and KV placement too (ticket 08): a profile declares RAM-resident weights.
# "${a%%=*}" also catches the --flag=value form.
for a in "$@"; do
  case ${a%%=*} in
    -c|--ctx-size|-ngl|--n-gpu-layers|--gpu-layers|-dev|--device|-fit|--fit|-ctk|-ctv|--cache-type-*|-np|--parallel|-m|--model|\
    -ncmoe|--n-cpu-moe|-cmoe|--cpu-moe|-ot|--override-tensor|-ncffn|--n-cpu-ffn|-nkvo|--no-kv-offload|-kvo|--kv-offload|\
    -b|--batch-size|-ub|--ubatch-size)
      echo "llama-launch: '$a' must be set in the profile, not on the command line" >&2; exit 2 ;;
  esac
done

# VRAM budget. With -fit off, llama.cpp still "loads" an oversized config: the
# amdgpu driver silently spills buffers to system RAM (GTT). Refuse instead.
for v in GPU_SYSFS KV_BYTES_PER_TOKEN COMPUTE_MARGIN_MIB VRAM_RESERVE_MIB; do
  [[ -n ${!v:-} ]] || { echo "llama-launch: $v missing in $profile" >&2; exit 2; }
done
mib=1048576
vram_total=$(( $(cat "$GPU_SYSFS/mem_info_vram_total") / mib ))
# RAM-resident weights are explicit: N_CPU_MOE keeps that many layers' experts
# in system RAM, and GPU_WEIGHTS_MIB (measured at load) is what stays on the GPU.
offload=()
gpu_weights_mib=$(( MODEL_SIZE / mib ))
if [[ -n ${N_CPU_MOE:-} ]]; then
  [[ -n ${GPU_WEIGHTS_MIB:-} ]] || {
    echo "llama-launch: N_CPU_MOE needs GPU_WEIGHTS_MIB (GPU-resident weights, measured at load) in $profile" >&2; exit 2; }
  offload=(--n-cpu-moe "$N_CPU_MOE")
  gpu_weights_mib=$GPU_WEIGHTS_MIB
fi
# KV_CACHE (ticket 08 E): K and V cache type. KV_BYTES_PER_TOKEN must match it
# (q8_0 stores 32 values in 34 bytes: 17/32 of f16).
kv=${KV_CACHE:-f16}
case $kv in
  f16|q8_0) ;;
  *) echo "llama-launch: KV_CACHE '$kv' not supported (f16, q8_0) in $profile" >&2; exit 2 ;;
esac
# KV_IN_RAM=1 (ticket 08 E): the KV cache lives in system RAM (--no-kv-offload)
# and attention over it runs on the CPU, so it is left out of the VRAM budget.
kv_mib=$(( KV_BYTES_PER_TOKEN * CTX_SIZE / mib ))
kv_place=()
case ${KV_IN_RAM:-0} in
  0) ;;
  1) kv_place=(--no-kv-offload); kv_mib=0 ;;
  *) echo "llama-launch: KV_IN_RAM must be 0 or 1, not '$KV_IN_RAM', in $profile" >&2; exit 2 ;;
esac
# UBATCH_SIZE (ticket 08 C): one micro-batch size for -b and -ub. Bigger batches
# read prompts faster when experts sit in RAM; COMPUTE_MARGIN_MIB must cover the
# larger compute buffer, and GTT_GROWTH_LIMIT_MIB its pinned host staging buffer.
batch=()
[[ -n ${UBATCH_SIZE:-} ]] && batch=(-b "$UBATCH_SIZE" -ub "$UBATCH_SIZE")
need=$(( gpu_weights_mib + kv_mib + COMPUTE_MARGIN_MIB ))
if [[ $DEVICE == none ]]; then
  # CPU only: weights and KV live in system RAM; nothing to budget on the card.
  ngl=0
  echo "llama-launch: DEVICE=none, VRAM budget skipped (CPU only)" >&2
else
  ngl=99
  # amdgpu frees a stopped server's VRAM over a few hundred ms after it exits, so
  # a switch via Conflicts= (llama-coder <-> llama-qwen38) can start us while the
  # old model is still draining. Re-check for up to BUDGET_WAIT_S before refusing.
  budget_deadline=$(( SECONDS + ${BUDGET_WAIT_S:-15} ))
  while :; do
    vram_used=$(( $(cat "$GPU_SYSFS/mem_info_vram_used") / mib ))
    avail=$(( vram_total - vram_used - VRAM_RESERVE_MIB ))
    (( need > avail && SECONDS < budget_deadline )) || break
    sleep 0.5
  done
  if (( need > avail )); then
    echo "llama-launch: VRAM budget exceeded: need ${need} MiB, available ${avail} MiB" \
         "(total ${vram_total} - in use ${vram_used} - reserve ${VRAM_RESERVE_MIB})" >&2
    exit 4
  fi
  echo "llama-launch: VRAM budget ok: need ${need} MiB of ${avail} MiB available" >&2
fi

# Record GTT (system RAM used by the GPU) before load, so llama-health.sh can
# detect a spill afterwards. Only under systemd, which sets RUNTIME_DIRECTORY.
if [[ -n ${RUNTIME_DIRECTORY:-} ]]; then
  cat "$GPU_SYSFS/mem_info_gtt_used" > "$RUNTIME_DIRECTORY/gtt-before"
fi

# -fit off: never shrink ctx/offload to make the model fit; fail instead.
# -ngl 99 on an explicit device: full offload or load failure, never CPU layers
# beyond what the profile declares (N_CPU_MOE); DEVICE=none runs -ngl 0.
exec "$RUNTIME" \
  -m "$MODEL_PATH" -dev "$DEVICE" -ngl "$ngl" -fit off "${offload[@]}" "${batch[@]}" \
  -c "$CTX_SIZE" -np 1 -ctk "$kv" -ctv "$kv" "${kv_place[@]}" -fa on --jinja \
  --cache-ram "${CACHE_RAM_MIB:-8192}" \
  --host 127.0.0.1 --port "$PORT" --api-key-file "$API_KEY_FILE" \
  "$@"
