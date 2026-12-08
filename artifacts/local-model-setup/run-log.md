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
