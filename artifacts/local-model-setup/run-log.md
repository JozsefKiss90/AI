# Local model setup: run log

Day-to-day operation (start/stop, checks, changes, troubleshooting): see `OPERATIONS.md`.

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

## 2026-12-08: Ticket 05 `llama-coder` user service: PASS
- `systemd/llama-coder.service` runs `tools/llama-launch.sh profiles/local-coder.env`, so the flags live only in the launcher and profile. `Restart=on-failure`, except for launcher exits 2/3/4, which fail closed instead of looping. Stops with SIGINT.
- `ExecStartPost=tools/llama-health.sh`: the unit becomes active only after `/health` returns 200 and GTT has grown by ≤ `GTT_GROWTH_LIMIT_MIB` (1024) since before load. Measured growth: +50 MiB.
- Smoke check 7/7 under the service. SIGKILL → restarted and healthy in 8 s. `disable --now` → port closed, VRAM back to 1469 MiB. Two enable/disable cycles were clean. A second loader started while the service ran was refused (exit 4, no restart).
- Install the unit by **copy**, not `systemctl link`: `disable` deletes a linked unit's symlink, which breaks the next `enable`.
- Linger is off, so the service runs only while the user is logged in.
- Evidence: `~/AI/benchmarks/2026-12-08-llama-coder-service/GATE.md`.
- Rollback for this ticket: `systemctl --user disable --now llama-coder && rm ~/.config/systemd/user/llama-coder.service && systemctl --user daemon-reload`.

## Full rollback (whole local-model setup)
Run these in order; each step is independent of the ones after it.
1. Stop and remove the service:
   `systemctl --user disable --now llama-coder; rm -f ~/.config/systemd/user/llama-coder.service; systemctl --user daemon-reload; systemctl --user reset-failed`
2. Remove the OpenCode provider: `rm ~/.config/opencode/opencode.jsonc`. The whole file was created in ticket 06; if you have added other settings to it since, delete only the `local` provider block and the `model` line instead. Leave `~/.config/opencode/service.json` alone; it predates this setup (2026-12-06).
3. Delete runtimes: `rm -rf ~/AI/runtimes/llama.cpp` (b13070, the `current` symlink, `downloads/`).
4. Delete models: `rm -rf ~/AI/models/Qwen ~/AI/models/unsloth`, then clear the rows in `~/AI/models/MANIFEST.md`.
5. Delete the API key: `rm ~/.config/llama/api-key` (and `rmdir ~/.config/llama`).
6. Optional, to remove the tooling and records too: `~/AI/profiles/`, `~/AI/tools/`, `~/AI/systemd/`, and `~/AI/benchmarks/2026-12-08-*`. All of these are in git (except models and runtimes), so `git` history keeps a copy.
7. Remove the HF CLI: `uv tool uninstall huggingface_hub`.
8. The only privileged step: `sudo apt remove vulkan-tools`.
Check: `systemctl --user status llama-coder` says the unit is not found; nothing is listening on 8080 (`ss -ltn | grep 8080` prints nothing); `du -sh ~/AI` is back to a few MB.

## 2026-12-08: Ticket 06 OpenCode provider + qualification: PASS
- `~/.config/opencode/opencode.jsonc` (new; OpenCode v2.4.5 schema checked against the current docs). Provider `local` uses `@opencode/ai/providers/openai-compatible` with `baseURL` `http://127.0.0.1:8080/v1`, model `local/local-coder` (ctx 32768) as the default, key via `{file:~/.config/llama/api-key}`. Permissions: `shell` (v2 name for bash), `edit` and `external_directory` ask; `git push` denied.
- `opencode run` without `--auto` auto-rejects every `ask` (8/8 rejected, nothing changed). The unattended qualification run used `--auto` plus a run-scoped guard config that denies `external_directory`, `git push`, `git remote` and `sudo`.
- On a no-remote clone of `agentic-os` @ 533a25c, OpenCode read files, edited `engine/cli.ts`, added `tests/cli.test.ts`, ran `npm test` and reported 1429 passed. Rerunning by hand confirmed the count, and the new test fails when the fix is reverted. The real repo is unchanged and nothing was pushed.
- Evidence: `~/AI/benchmarks/2026-12-08-opencode-qualification/GATE.md`.
- Rollback for this ticket: delete `~/.config/opencode/opencode.jsonc` (the whole file was created by this setup) and the clone folder `~/AI/benchmarks/2026-12-08-opencode-qualification/agentic-os/`.

## 2026-12-09: Ticket 07 second profile `local-qwen38` (Qwen3.8 27B): PASS
- Model: `unsloth/Qwen3.8-27B-GGUF` @ 4af51b35, UD-Q4_K_M, sha256 verified, manifest row added. Text only.
- Profile `~/AI/profiles/local-qwen38.env`: 128K context, port **8081**. Peak 24.3 GiB whole card at a 117.7K prompt. Bench pp2048 1027 t/s, tg256 32 t/s (local-coder: 3765 / 175).
- Service `llama-qwen38` (`~/AI/systemd/llama-qwen38.service`, copy-installed) with `Conflicts=`/`After=llama-coder.service`: starting one stops the other. Neither unit is enabled at login (`llama-coder` was already disabled); start the one you need. Enable at most one.
- OpenCode: provider `local-qwen38`, model `local-qwen38/qwen38-27b`; default model unchanged.
- Shared-tool fixes: `llama-launch.sh` waits up to 15 s (`BUDGET_WAIT_S`) for VRAM freed by a just-stopped server; `llama-health.sh` stops waiting when `$MAINPID` exits.
- Evidence: `~/AI/benchmarks/2026-12-09-local-qwen38/GATE.md`.
- Rollback for this ticket: `systemctl --user disable --now llama-qwen38; rm ~/.config/systemd/user/llama-qwen38.service; systemctl --user daemon-reload`; delete the `local-qwen38` provider block from `~/.config/opencode/opencode.jsonc`; `rm -rf ~/AI/models/unsloth/Qwen3.8-27B-GGUF` and its manifest row; `rm ~/AI/profiles/local-qwen38.env ~/AI/systemd/llama-qwen38.service`.

## 2026-12-09: Model comparison on the ticket 06 task (local-coder vs local-qwen38)
- 3 runs each, fresh clones @ 533a25c. Both models fixed it 6/6, with the suite green and the new test catching a revert. Median wall time: coder 53 s, qwen38 171 s (3.2x).
- Qwen3.8 wrote stronger tests (covered the missing-command case, not vacuous, repo conventions) and reported accurately 3/3. Coder: weaker tests 3/3, false claims in 2/3 final reports.
- Two first qwen38 runs invalidated by a shared OpenCode service restart (another session plus an open OpenCode window); rerun with `opencode run --standalone`. Use `--standalone` for benchmark runs.
- Evidence: `~/AI/benchmarks/2026-12-09-model-compare/RESULTS.md`.

## 2026-12-09: local-coder context 32K → 64K, host-RAM prompt cache
- Another session raised `CTX_SIZE` to 65536 and added `CACHE_RAM_MIB=32768` (`--cache-ram`) to both profiles; this entry validates the coder change.
- Smoke 7/7 (incl. 5 multi-turn tool rounds). 59.4K-token needle answered correctly in 43 s (prompt 1380 t/s, decode 64 t/s). 69.3K tokens → HTTP 400, server stays up. Peak 25,316 MiB whole card; GTT growth 80 MiB.
- OpenCode `local/local-coder` limit raised to 65536. Profile `TESTED_LIMITS`/`PEAK_VRAM_GIB` updated; OPERATIONS.md 32K references updated.
- Rollback: `CTX_SIZE=32768` in the profile and `"context": 32768` in `~/.config/opencode/opencode.jsonc`, then restart llama-coder.
- Evidence: `~/AI/benchmarks/2026-12-09-local-coder-64k/`.

## 2026-12-09: Ticket 08 opened (RAM utilisation)
- `.scratch/local-model-setup/issues/08-ram-utilisation.md`: prompt cache, helper model beside Qwen3.8 with OpenCode routing, larger MoE with experts in RAM, CPU embeddings, KV in RAM for 256K.
- Scratch numbers so far: coder with all experts in RAM pp512 431 / tg128 32.9 t/s at ~1.5 GB VRAM; Qwen3-8B CPU-only pp512 266 / tg128 13.5 t/s.

## 2026-12-10: Ticket 08 Scenario A: host-RAM prompt cache, keep 32768 MiB
- New tool `tools/cache-bench.py` (switch and rotation tests; 7 tests against the fake server).
- Switching back to a cached 60K/50K-token session (wall time): Qwen3.8 70 s → 1.04 s, coder 33 s → 0.85 s. 5 × 40K sessions in rotation: 5/5 hits at 32768, 0/5 at 8192.
- Cap check (coder, 10 × 40K ≈ 37 GiB at 32768): peak RSS 32,365 MiB, so the limit holds; lowest MemAvailable 82 GiB.
- Review fixes: report wall time (prompt_ms omits cache save/restore), corrected session sizes, sampler and driver hardening.
- Both profiles keep `CACHE_RAM_MIB=32768`; OPERATIONS.md §6.1b added. llama-qwen38 restored afterwards.
- Evidence: `~/AI/benchmarks/2026-12-10-ram-prompt-cache/GATE.md`.

## 2026-12-10: Ticket 08 Scenario B: helper beside Qwen3.8, reject both routes
- Launcher: profile keys `N_CPU_MOE` + `GPU_WEIGHTS_MIB` (budget the GPU-resident share) and `DEVICE=none` (CPU only, no VRAM budget); offload flags refused on the command line, `--flag=value` too. 6 new tests, 18 cases (`tools/tests/test_llama_launch.py`).
- New: `profiles/local-coder-hybrid.env` + `systemd/llama-coder-hybrid.service` (port 8082, 24K; installed copy removed after the runs); `profiles/local-qwen3-8b-cpu.env` (port 8083). Both smoke 7/7.
- Hybrid beside Qwen3.8: 784 MiB weights on the GPU, 17.2 GiB RSS, card 27.5 / 32.6 GiB. Contention: Qwen3.8 agent step +9.6 % (hybrid busy), +5.3 % (8B busy).
- Ticket 06 task 3x base vs 3x with title + explore routed to the hybrid: all pass, mutation caught, reports accurate; median 149 vs 154 s. Title on Qwen3.8 costs 2.7–8.3 s per session; explore never called (0/6), so not measurable. Both routes rejected; default OpenCode config unchanged.
- `run-one.sh` gains `GUARD=` (alternative guard/routing config). llama-coder-hybrid stopped and uninstalled; llama-qwen38 left running.
- Evidence: `~/AI/benchmarks/2026-12-10-ram-helper/GATE.md`.

## 2026-12-10: Ticket 08 Scenario C: larger MoE with experts in RAM, reject
- Shortlist (HF, 2026-12-10): Ornith-1.5-122B (MIT, qwen35moe, ~10B active) picked over Qwen3.8-Flash-Next (custom licence, experimental architecture, Q4 104 GiB) and older 80–120B MoEs. Pinned `unsloth/Ornith-1.5-122B-GGUF@745bd742` UD-Q4_K_XL: 3 shards sha256-checked against LFS, merged (79.7 GB).
- Sweep N_CPU_MOE 49→36: tg128 16.3→18.8 t/s; chose 40 (18,625 MiB VRAM). Prompt reading was 133 t/s; `-ub 4096` gives 611 t/s.
- Launcher: profile key `UBATCH_SIZE` (`-b`/`-ub`), and `-b`/`-ub` refused on the command line. 2 new tests + 4 refusal cases; full suite 55 passed.
- Profile at 128K: 23,634 MiB VRAM, GTT +1,217 MiB (pinned batch buffer, declared), RSS 59,972 MiB. Smoke 7/7, 117.7K needle correct (231 s). Per step 41.5 s vs Qwen3.8 21.4 s.
- Quality, 3 runs each: ticket 06 task all pass (257 vs 171 s median), but no missing-command tests and 1 false report. New multi-file task (`help` + `--help`, hidden acceptance test, mutants): both models 26/26 every run; Ornith's tests caught 14/15 mutants vs Qwen3.8's 15/15; 2668 vs 2006 s median.
- Verdict: reject (not clearly better). The GGUF is deleted and its MANIFEST row marked; the profile moved to the evidence folder. llama-qwen38 restarted.
- Evidence: `~/AI/benchmarks/2026-12-10-ram-moe/GATE.md`.

## 2026-12-11: Ticket 08 Scenario D: CPU embedding model for code search, reject
- New tool `tools/code-search.py` (index git-tracked text files in 60-line / 6,000-char windows, skip files > 256 KiB, cosine search, BM25 baseline, hit@k eval); 5 tests against the fake server, which gains `/v1/embeddings`.
- Candidates (HF, 2026-12-11): EmbeddingGemma 2 Q8_0 (`ggml-org/embeddinggemma-2-GGUF@6ea3e3a3`, Apache-2.0) and Qwen3-Embedding-0.6B Q8_0 (`Qwen/Qwen3-Embedding-0.6B-GGUF@370f27d7`, Apache-2.0); sha256 matched LFS.
- agentic-os @ 533a25c, 1,784 chunks, CPU only on port 8084: Gemma 193 s, peak RSS 822 MiB, query 42 ms; Qwen 300 s, 1,854 MiB, 70 ms; lowest MemAvailable ~116 GiB. No VRAM or GTT use. Only agentic-os measured, not `~/AI`.
- 10 questions, hit@5: Gemma 9/10, Qwen 7/10, BM25 8/10 (first place 5, 5, 6).
- OpenCode could use it through a local MCP server or a plugin tool (Context7); neither built. Verdict: reject, no follow-up ticket. Qwen GGUF deleted, Gemma GGUF kept for later (MANIFEST), profiles moved to the evidence folder. No service started or stopped besides the benchmark's own server.
- Review fixes: request timeout, skip tracked files missing from the working tree, argument checks, true median, driver fails when the server is not healthy; GATE reports MemAvailable and corrects two per-question statements.
- Evidence: `~/AI/benchmarks/2026-12-11-ram-embed/GATE.md`.

## 2026-12-11: Ticket 08 Scenario E: Qwen3.8 KV cache in RAM for 256K, reject; ticket 08 done
- Launcher: profile keys `KV_CACHE` (`-ctk`/`-ctv`; f16 or q8_0; default f16, as before) and `KV_IN_RAM` (0/1; 1 = `--no-kv-offload`, KV left out of the VRAM budget). 6 new tests; tools suite 69 passed.
- **Device order changed:** since today's 12:53 boot, `Vulkan0` is the iGPU and the R9700 is `Vulkan1`, the reverse of ticket 02. The first bench runs landed on the iGPU (tg128 1.3 t/s) and were discarded. The driver now picks the GFX1201 device by name. The live profiles still say `DEVICE=Vulkan0` and were not changed; raised with the user. OPERATIONS §7 "Wrong GPU".
- llama-bench, depth 0, `-r 3`: tg128 f16 GPU 32.39, q8_0 GPU 32.07, f16 in RAM 13.73 t/s; pp512 1060 / 1049 / 812.
- Server at 262144: q8_0 on GPU fits (launcher need 25,524 MiB; peak 25,902 MiB whole-card), AFK per step 21.6 s, needle at 251,752 tokens correct in 520 s. KV in RAM: per step 88.2 s (decode 6.8 → 5.5 t/s as the cache grows), RSS 17–20 GiB.
- Verdict: reject KV in RAM. q8_0 at 256K not adopted into `local-qwen38` (a GPU profile change; GTT reached +1,025 MiB during the 251.7K prompt). Profiles kept in the evidence folder; nothing installed or left running.
- RAM budget table in OPERATIONS §1f (adopted worst case ~34 GiB, one server at a time). Ticket 08 stays open on one item: Scenario B's rejected helper profiles, unit and the Qwen3-8B GGUF are still in place without a "kept for later" reason.
- Review fixes: `KV_IN_RAM` values other than 0/1 refused, `bf16` dropped, evidence profiles carry their own measured values, driver validates the arm and cleans up llama-bench on exit; GATE and OPERATIONS corrections (25.3 GiB, computed vs measured worst case, prompt tokens per step).
- Evidence: `~/AI/benchmarks/2026-12-11-ram-kv/GATE.md`.

## 2026-12-11: GPU chosen by name, not Vulkan number
- Since today's boot the iGPU is `Vulkan0` and the R9700 `Vulkan1`; the live profiles said `DEVICE=Vulkan0`, which would have loaded onto the iGPU past the VRAM/GTT checks (they read the R9700's sysfs).
- Launcher: new profile key `GPU_NAME` (required unless `DEVICE=none`). `DEVICE=auto` starts on the one device in `llama-server --list-devices` whose name contains it; `DEVICE=VulkanN` is checked against it (exit 2 if it is another card). No match or several: exit 3. 7 new tests (both device orders, missing, duplicate, pinned wrong/right, GPU_NAME missing, CPU-only without it).
- Profiles `local-coder`, `local-qwen38`, `local-coder-hybrid` and the GPU evidence profiles (Ornith, the two 256K arms): `DEVICE=auto`, `GPU_NAME=GFX1201`.
- Checked on the machine: `local-qwen38` by hand started with `-dev Vulkan1`, R9700 VRAM 108 → 23,516 MiB, then stopped; a copy pinned to `DEVICE=Vulkan0` refused with exit 2 before loading. Services not started or installed; their units are unchanged (they call the launcher).

## 2026-12-11: Ticket 09 opened (Qwen3.8 at 256K, deferred); Scenario B files copied
- Ticket 09: switch `local-qwen38` to 262144 with q8_0 KV, deferred until real prompts regularly pass ~110K (journal so far: median 21K, max 92K tokens, none over 100K). Before the switch: q8_0 quality at 128K (ticket 06 task 3x), a long-session check, the GTT growth, smoke and the over-limit refusal at 262144, and the prompt-cache fit.
- Scenario B: `profile-local-coder-hybrid.env`, `profile-local-qwen3-8b-cpu.env` and `llama-coder-hybrid.service` copied into `benchmarks/2026-12-10-ram-helper/` (byte-identical). The originals in `profiles/` and `systemd/` and the Qwen3-8B GGUF are unchanged; ticket 08's Done-when item stays open.

## 2026-12-11: Scenario B leftovers removed; ticket 08 done
- Removed `profiles/local-coder-hybrid.env`, `profiles/local-qwen3-8b-cpu.env` and `systemd/llama-coder-hybrid.service` (copies in `benchmarks/2026-12-10-ram-helper/`), and deleted `models/Qwen/Qwen3-8B-GGUF/` (4.7 GiB; MANIFEST row marked). The unit was not installed and nothing was running.
- OPERATIONS §1c now says how to restore the helper from the evidence folder.
- Ticket 08 closed; follow-up ticket 09.

## 2026-12-11: Ticket 10 opened (Magnitude engine, one-off evaluation)
- Read `github.com/magnitudedev/magnitude` (Apache-2.0, 0.3.26): a separate Rust/Vulkan engine with MoE experts streamed across VRAM, RAM and SSD, per-GPU kernel tuning and speculative-decoding drafters. Its device selection prefers a discrete GPU over an iGPU listed first. It runs `qwen35`; `qwen3moe` support is unclear.
- It conflicts with the setup's rules: it updates itself, shrinks the context or quant to fit, manages its own memory outside the launcher and health checks, and needs no key from localhost. Ticket 10 measures it pinned and isolated: Qwen3.8 per step with a drafter (vs 21.4 s), and Ornith-122B with experts in RAM (vs Scenario C's 41.5 s). Gate and uninstall steps are in the ticket.
