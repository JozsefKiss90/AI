# Ticket 07 gate: local-qwen38 (Qwen3.8 27B Q4_K_M): PASS

Date 2026-12-09 · runtime llama.cpp b13070 (Vulkan0, R9700) · profile `~/AI/profiles/local-qwen38.env`

| Criterion | Evidence |
|---|---|
| Pinned GGUF, sha256 matches HF LFS, manifest row | `hf-verify.txt`: unsloth/Qwen3.8-27B-GGUF @ 4af51b35, sha256 1bce504d…c529, 16,564,259,744 B. Row added to `models/MANIFEST.md`. No official Qwen GGUF repo exists. Text only (mmproj not downloaded). |
| KV sizing | Upstream config: 64 layers, of which 16 are full attention (4 KV heads x 256 dim) and 48 are linear attention. f16 KV = 65,536 B/token, 8 GiB at 128K. |
| Loads fully on GPU, budget passes, no spill | `server.log`: budget ok (need 25,012 of 27,162 MiB). Loaded whole-card VRAM 24,778 MiB; GTT growth 168 MiB. |
| Smoke checks + 5 tool-call rounds | `smoke-result.txt`: 7/7 (plain, auth, stream, stop, tool_call, overflow, multi_turn). |
| Long context, peak VRAM within reserve | `long-context.json`: 117,723-token needle prompt, correct answer, 170.6 s (prompt 707 t/s, decode 22.9 t/s). `vram-samples.txt` peak **24,887 MiB** whole card (7.7 GiB free). A 137K prompt returns HTTP 400 and the server stays up. |
| llama-bench | `llama-bench.md` (r=3): pp2048 **1027 t/s**, pp8192 **997 t/s**, tg256 **32.0 t/s**. Compared with local-coder: about 3.5x slower prompt, 5.5x slower decode. |
| Fail closed | `fail-closed.txt`: missing model file exits 3. `oversubscribe.txt`: launching local-coder while qwen38 holds the card exits 4 after the 15 s budget wait; qwen38 keeps serving. |
| Service + switch | `service-switch.txt`: `llama-qwen38` with `Conflicts=`/`After=llama-coder.service`. Starting either unit stops the other and comes up healthy in ~2 s, both directions. |
| OpenCode end to end | `opencode-run.txt`: `opencode run -m local-qwen38/qwen38-27b` read a file via a tool call and gave a correct fix in 38 s. |

## Fixes found on the way (shared tools)

1. **Switch race.** First switch attempt: the new unit's budget check ran 23 ms after the old server exited, while amdgpu was still freeing its VRAM (14.9 → 13.1 GiB in use over a few ms), so the check refused (exit 4). `After=` alone did not help, because the process has exited before the memory is returned. Fix: `llama-launch.sh` re-checks the budget for up to `BUDGET_WAIT_S` (default 15 s) before refusing.
2. **Health check waited out its timeout after a failed launch** (300 s here, 180 s for llama-coder). Fix: `llama-health.sh` exits as soon as systemd's `$MAINPID` is gone. Failed starts now report in ~0–2 s (plus the 15 s budget wait for exit 4).

## Not done here

- Quality comparison with local-coder on the ticket 06 task (the reason this profile exists). Next step.
- Vision input (needs the mmproj file and `--mmproj`; the launcher does not pass it).
