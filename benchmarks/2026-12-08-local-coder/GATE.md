# Ticket 04 gate: local-coder baseline profile: PASS

Profile: `~/AI/profiles/local-coder.env`, launched by `~/AI/tools/llama-launch.sh profiles/local-coder.env`.
Model: Qwen3-Coder-30B-A3B-Instruct Q4_K_M (unsloth GGUF; Qwen ships no official GGUF repo for this model). Runtime: llama.cpp b13070 (Vulkan).

| Criterion | Evidence |
|---|---|
| GGUF pinned, manifest row | `hf-verify.txt`: sha256 `fadc3e5f…088ad` = HF LFS oid at `b17cb02d`, size 18556689568. Row in `models/MANIFEST.md`. Apache-2.0. |
| 32K, KV f16, 1 slot, explicit device, full offload | `offload.txt` / `server-verbose.log`: n_ctx_slot 32768, n_slots 1, **49/49 layers** on Vulkan0, model 17524 MiB + KV 3072 MiB + compute 116 MiB. `-ctk f16 -ctv f16 -dev Vulkan0 -ngl 99 -fit off`. Loopback only (`listen.txt`). |
| Smoke checks pass | `smoke-result.txt`: 7/7 (plain, auth, stream, stop, tool_call, overflow, multi_turn). Rerun on the final guarded launcher: `smoke-guarded-result.txt` 7/7. |
| 5 multi-turn tool-call rounds | `smoke/multi_turn.json`: 5 rounds, IDs present, arguments parse, tool results accepted. |
| Peak VRAM ≤ ~28 GB | `long-context.json`: 25,591-token prompt, correct answer. `vram-samples.txt` peak **22,234 MiB** whole card (≈1.4 GiB of it is the desktop); server's own breakdown 20,712 MiB. |
| llama-bench | `llama-bench.md` (r=3): pp2048 **3765 t/s**, pp8192 **3217 t/s**, tg256 **175.5 t/s**. Live at 25.6K context: pp 2333 t/s, decode 96 t/s. |
| Profile written | `profiles/local-coder.env`: path, sha256, size, build, device, ctx and reason, KV/VRAM budget inputs, measured values, tested limits. |
| Fail closed | `fail-closed.txt`: missing model → exit 3; wrong-size model → exit 3; oversized ctx → exit 4; ctx override on CLI → exit 2; no server process left in any case. |
| Clean shutdown | SIGINT → VRAM back to ~1.44 GiB (`vram-after.txt`). |

## Finding: `-fit off` does not stop host-memory spill
With `-c 262144` (needs ~42 GiB on a 31.9 GiB card) the server **loaded and listened**. llama.cpp reported all buffers on Vulkan0 (−9816 MiB "unaccounted"), while the amdgpu driver moved ~12 GiB into GTT/system RAM (`oversubscribe.txt`: VRAM 32299 MiB, GTT 148 → 12022 MiB). That is a quiet fallback, the thing the profile forbids.
Fix: before launch, `llama-launch.sh` now requires weights + `KV_BYTES_PER_TOKEN`×ctx + `COMPUTE_MARGIN_MIB` ≤ free VRAM − `VRAM_RESERVE_MIB` (4 GiB), and refuses memory-shaping flags on the command line. On the real profile, GTT grows only 60 MiB at load (host compute buffer).
Carry to 05: the service health check should also check that GTT has not grown after load, which catches spills caused by other VRAM users.

## Notes
- `CPU_Mapped model buffer 167 MiB` is the token-embedding table, which llama.cpp keeps on the host; it does not count as CPU offload (49/49 layers are on the GPU).
- Warning at load: token 128247 `</s>` not marked as control type; llama.cpp corrects it. Harmless.
- `shellcheck` is not installed; `bash -n` passes.
