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

# -fit off: never shrink ctx/offload to make the model fit; fail instead.
# -ngl 99 on an explicit device: full offload or load failure, never CPU layers.
exec "$RUNTIME" \
  -m "$MODEL_PATH" -dev "$DEVICE" -ngl 99 -fit off \
  -c "$CTX_SIZE" -np 1 -ctk f16 -ctv f16 -fa on --jinja \
  --host 127.0.0.1 --port "$PORT" --api-key-file "$API_KEY_FILE" \
  "$@"
