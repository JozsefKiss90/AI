# Local model setup: run log

## 2026-12-08: Ticket 01 GPU visibility gate: PASS
- Installed `vulkan-tools` (the only sudo step). R9700 visible as a discrete GPU with a 31.86 GiB device-local heap.
- Evidence: `~/AI/benchmarks/2026-12-08-gpu-visibility/GATE.md`.
- Rollback: `sudo apt remove vulkan-tools`.

## 2026-12-08: Ticket 02 Pinned Vulkan runtime: PASS
- llama.cpp **b13070** (commit b40e0def7) Ubuntu Vulkan x64 prebuilt; sha256 matches the GitHub digest. `current -> b13070`.
- R9700 = **`Vulkan0`**; use `-dev Vulkan0` from now on. iGPU = `Vulkan1`.
- Evidence: `~/AI/benchmarks/2026-12-08-runtime-b13070/GATE.md`. The downloaded archive is kept in `runtimes/llama.cpp/downloads/`.
- Rollback: delete `~/AI/runtimes/llama.cpp/b13070`, `current` and `downloads/`.

## 2026-12-08: Ticket 03 Smoke check + Qwen3-8B: PASS
- Qwen3-8B Q4_K_M pinned to revision 7c41481f and hashed into `models/MANIFEST.md`. API key at `~/.config/llama/api-key` (600).
- `tools/smoke_check.py`: checks plain/auth/stream/stop/tool_call/overflow (default) plus multi_turn, writes JSON transcripts. 17 unit tests against a fake server that misbehaves on purpose.
- Real run: 37/37 layers on Vulkan0, 6/6 then 7/7 checks passed, loopback only, SIGINT frees VRAM.
- After code review: fixed a traceback on garbled replies, a missing key file now exits 2, overflow must be exactly HTTP 400, stream checks Content-Type and finish_reason.
- Carry to 04: use `-fit off` in the coder profile (fail closed).
- Evidence: `~/AI/benchmarks/2026-12-08-qwen3-8b/GATE.md`.
- Rollback: delete `models/Qwen/Qwen3-8B-GGUF/` and its MANIFEST row, `~/.config/llama/api-key`, and `tools/`; `uv tool uninstall huggingface_hub`.

## 2026-12-08: Ticket 04 local-coder baseline profile: PASS
- Qwen3-Coder-30B-A3B-Instruct Q4_K_M from `unsloth/...-GGUF` @ `b17cb02d` (Qwen has no official GGUF repo for it); sha256 verified and added to the manifest.
- `profiles/local-coder.env` + `tools/llama-launch.sh` (one launcher for manual runs and the 05 service). 32K ctx, f16 KV, 1 slot, Vulkan0, `-fit off`, 49/49 layers.
- Smoke check 7/7 (twice), 5/5 multi-turn tool rounds; peak VRAM 22.2 GiB whole card; bench pp2048 3765, pp8192 3217, tg256 175.5 t/s.
- Finding: with `-fit off`, an oversized ctx still loads because amdgpu spills ~12 GiB to GTT without saying so. The launcher now checks a VRAM budget before launch (exit 4) and rejects CLI memory overrides (exit 2).
- Carry to 05: health check should fail if GTT grows after load.
- Evidence: `~/AI/benchmarks/2026-12-08-local-coder/GATE.md`.
- Rollback: delete `models/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/` and its MANIFEST row, `profiles/local-coder.env`, `tools/llama-launch.sh`.
