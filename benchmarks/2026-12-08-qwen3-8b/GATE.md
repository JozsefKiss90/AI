# Gate 03: Smoke check + Qwen3-8B tracer bullet (2026-12-08): PASS

| Criterion | Evidence |
|---|---|
| `hf` CLI in user scope; model in publisher/repo layout | `hf-verify.txt` (hf 2.6.0 at `~/.local/bin/hf`); `~/AI/models/Qwen/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf` |
| MANIFEST row; sha256 = HF LFS digest | `~/AI/models/MANIFEST.md`; `hf-verify.txt` (revision `7c41481f…`, sha256 `d98cdcbd…5785`, 5,027,783,488 bytes, Apache-2.0) |
| GGUF only | the repo download held only the one `.gguf` file |
| API key, mode 600, outside any repo | `~/.config/llama/api-key` (600, folder 700); key absent from every saved file (scanned) |
| Explicit R9700, full offload, VRAM in use | `launch.sh` (`-dev Vulkan0 -ngl 99`); `offload.txt`: **37/37 layers** on Vulkan0, 4455 MiB weights + 1152 MiB KV + 112 MiB compute; `vram-loaded.txt`: R9700 1426 → 7175 MiB, iGPU unchanged |
| Smoke checks (plain, stream, stop, tool_call, 401 ×2, overflow + still alive) | `smoke-result.txt` 6/6; rerun with the post-review checker `smoke-rerun-result.txt` 7/7 (incl. multi_turn); transcripts in `smoke/`, `smoke-rerun/` |
| Not reachable off loopback | `listen.txt` (bound `127.0.0.1:8080` only); `lan-check.txt` (LAN address refused) |
| Clean shutdown, VRAM freed | SIGINT → exit 0, "cleaning up before exit"; R9700 back to 1420 MiB (`vram-after.txt`) |

Notes
- VRAM readings come from `amdgpu` sysfs (`/sys/class/drm/card1/device/mem_info_vram_used`), not `amdgpu_top`/`radeontop`, which are not installed. card1 = R9700 (0000:03:00.0), card2 = iGPU.
- Default log verbosity in b13070 omits the offload lines; `-lv 4` shows them (`server-verbose.log`).
- The checker sends `chat_template_kwargs.enable_thinking=false` so that Qwen3's hybrid thinking cannot swallow stop sequences or tokens; non-thinking models ignore it.
- For ticket 04: b13070 has `--fit on` by default, which adjusts *unset* arguments to fit memory. The coder profile should pass `-fit off` so a misfit fails closed rather than being adjusted.
- Peak VRAM in this run: ~7.2 GiB (8K ctx).

Tool: `~/AI/tools/smoke_check.py` (stdlib; 17 unit tests against a fault-injecting fake in `~/AI/tools/tests/`).
