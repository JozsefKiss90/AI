# 08: Put the idle system RAM to work (prompt cache, helper model, expert offload, embeddings)

Spec: `artifacts/local-model-setup/SPEC.md` · Related: ticket 04 (VRAM budget, "no quiet host spill"), 07 (local-qwen38), `benchmarks/2026-12-09-model-compare/` (ticket 06 task harness)

**What to build:** Measure, and adopt where it pays off, several ways to use the ~110 GiB of RAM that sits free while a model runs on the 32 GB card. Each scenario gets its own evidence folder and a keep/reject verdict. Nothing here changes the default model or the two existing GPU profiles unless its gate passes.

Machine: Ryzen 9 9950X (16C/32T), 123 GiB usable RAM (dual-channel DDR5, speed not yet read: needs `sudo dmidecode -t memory`), Radeon AI PRO R9700 32 GB, llama.cpp b13070 (Vulkan).

**Blocked by:** none (07 done; the host-RAM prompt cache shipped in b38308e)

**Status:** scenarios done (A, B, C 2026-12-10; D, E 2026-12-11); one Done-when item open (B leftovers, below). Found during E: after the 2026-12-11 boot the R9700 is `Vulkan1` and the iGPU `Vulkan0`. Fixed: profiles use `DEVICE=auto` + `GPU_NAME=GFX1201`, resolved by the launcher (run log 2026-12-11).

## Why
- At rest, programs use ~11 GiB and the file cache ~47 GiB; ~112 GiB is available.
- The GPU models cannot get faster from RAM, but RAM can (a) save re-reading prompts, (b) host a second model so Qwen3.8 isn't interrupted, (c) hold experts of models too large for VRAM, (d) host a CPU embedding model for code search.
- Target use: long unattended (AFK) agent sessions on Qwen3.8, where per-step time and an undisturbed main session matter over hours.

## Preliminary numbers (2026-12-09, scratch runs, to be redone under the protocol below)
| Setup | pp512 | pp4096 | tg128 | VRAM |
|---|---|---|---|---|
| Coder, full GPU (ticket 04, pp2048/pp8192/tg256) | 3765 | 3217 | 175.5 | ~19 GB |
| Coder, all experts in RAM (`-ncmoe 48`, 16 threads) | 431 | 437 | 32.9 | ~1.5 GB |
| Qwen3-8B Q4_K_M, CPU only (`-dev none`, 16 threads) | 266 | 231 | 13.5 | 0 |
| Qwen3.8 27B, full GPU (ticket 07, pp2048/pp8192/tg256) | 1027 | 997 | 32.0 | ~23 GB |

Takeaway so far: a CPU-only dense 8B writes slower than Qwen3.8 on the GPU; an MoE with experts in RAM is the faster helper.

## Ground rules (all scenarios)
- **RAM-resident weights are explicit.** A profile that keeps weights in RAM declares it (e.g. `N_CPU_MOE=`, `DEVICE=none`); the launcher passes it, and still refuses the same flags on the command line. Profiles without it keep today's "no host spill" rule and GTT check.
- **VRAM budget covers the GPU part.** For offload profiles, the launcher's budget is computed from the GPU-resident share (attention/shared weights + KV + margin), measured at load and recorded. A helper running beside Qwen3.8 must fit in what Qwen3.8 leaves above the 4 GiB reserve (~3.7 GB today).
- **RAM budget.** Sum of all servers' RSS + every `--cache-ram` limit stays ≤ 96 GiB, leaving ≥ 25 GiB for the desktop and builds. Record peak RSS and `MemAvailable` during each test.
- **Benchmarks:** `llama-bench -r 3`, other servers stopped unless the test is about contention. Agent runs use `benchmarks/2026-12-09-model-compare/run-one.sh` with `OC_EXTRA=--standalone` in throwaway clones, 3 runs per arm, with the same guard config as ticket 06.
- **Per-step metric** for AFK comparisons: wall time of one agent step with ~3K new prompt tokens and ~500 output tokens, warm cache, measured live (not computed from llama-bench).

## Scenario A: host-RAM prompt cache: done, KEEP 32768 (`benchmarks/2026-12-10-ram-prompt-cache/GATE.md`)
Use case: switching between OpenCode sessions or subagents without re-reading a long prompt.
- [x] Session-switch test on Qwen3.8: session X at ~60K tokens, a different 10K-token request, then X again. Time to first token for the return to X with `--cache-ram` 0, 8192, 32768.
- [x] Same on the coder at ~50K tokens.
- [x] Peak llama-server RSS vs `CACHE_RAM_MIB` after 5 alternating sessions; confirm the limit holds.
- [x] Verdict: keep 32768, lower it, or raise it. Record in both profiles and OPERATIONS.md.

## Scenario B: helper model beside Qwen3.8, with OpenCode routing: done, REJECT both routes (`benchmarks/2026-12-10-ram-helper/GATE.md`)
Use case: titles and read-only exploration run on a second server, so Qwen3.8's single slot keeps its state and subagents can overlap.
OpenCode keys: `agents.title.model`, `agents.<subagent>.model` (e.g. `explore`); an unset subagent inherits the session model. Keep `agents.compaction.model` on Qwen3.8 (long input; summary quality matters).
- [x] B1 profile `local-coder-hybrid`: coder with experts in RAM, port 8082, systemd unit that does **not** conflict with `llama-qwen38` but does conflict with `llama-coder`. Load VRAM, GTT and RSS recorded.
- [x] B2 profile `local-qwen3-8b-cpu`: Qwen3-8B, `-dev none`, port 8083 (fallback if B1 doesn't fit beside Qwen3.8).
- [x] Smoke checks 7/7 on each helper.
- [x] Contention: llama-bench / live per-step on Qwen3.8 alone vs while the helper runs a steady load. Record the slowdown of each.
- [x] Route `title` and `explore` to the helper in a separate OpenCode config (not the default config) and run the ticket 06 task 3x: wall time, suite pass, mutation catch, report accuracy, vs Qwen3.8 alone (`benchmarks/2026-12-09-model-compare/` numbers or a fresh baseline).
- [x] Verdict per route (title, explore): adopt, or reject with the number that decided it. Title: reject (routed 154 s vs 149 s median, inside the 131–173 s spread; saves only 2.7–8.3 s once per session while the helper holds 17.2 GiB RAM). Explore: not measurable, never called (0 subagent calls in 9 Qwen3.8 runs).

## Scenario C: larger MoE with experts in RAM: done, REJECT (`benchmarks/2026-12-10-ram-moe/GATE.md`)
Use case: higher-quality model for AFK runs, where 3x slower is fine if results are clearly better.
- [x] Shortlist 2–3 MoE models that fit 123 GiB RAM + 32 GB VRAM with ≥ 25 GiB RAM left (e.g. ~100B total / ~10–12B active at Q4; 235B-class only at ≤ Q3). Check licence, llama.cpp b13070 architecture support, published scores. Pick one; record why. Picked Ornith-1.5-122B UD-Q4_K_XL (MIT, largest claimed margin, mature arch); runner-up Qwen3.8-Flash-Next.
- [x] Pinned download, sha256 vs HF LFS digest, MANIFEST row.
- [x] Sweep `N_CPU_MOE` (all experts in RAM down to the most that fits beside the 4 GiB reserve): llama-bench pp512, pp4096, tg128 at each point; record VRAM and RSS. Chose 40; `UBATCH_SIZE=4096` added (prompt 133 → 611 t/s).
- [x] Smoke 7/7 and a long-context needle at the chosen context.
- [x] Live per-step metric vs Qwen3.8 on GPU: 41.5 s vs 21.4 s.
- [x] Quality: ticket 06 task 3x vs Qwen3.8's 3 runs (fix, test strength, report accuracy), and one harder multi-file task on both, because ticket 06 doesn't separate strong models. Both 26/26 acceptance on the multi-file task; Ornith's tests and reports slightly weaker.
- [x] Verdict: adopt as an AFK profile only if quality is clearly better than Qwen3.8; otherwise delete the GGUF and record the result. Rejected; GGUF deleted, profile kept as evidence.

## Scenario D: CPU embedding model for code search (stretch): done, REJECT, no follow-up ticket (`benchmarks/2026-12-11-ram-embed/GATE.md`)
Use case: meaning-based search over `~/AI` and agentic-os for OpenCode, without touching the GPU.
- [x] Pick a small open embedding model with GGUF and llama.cpp support; serve with `--embedding` on CPU, port 8084. Picked EmbeddingGemma 2 Q8_0 (Apache-2.0, MTEB-Code 78.7, 296 MiB); runner-up Qwen3-Embedding-0.6B measured too.
- [x] Index time and RSS for agentic-os; query latency. Gemma: 1,784 chunks in 193 s, peak RSS 822 MiB, no VRAM/GTT, query 42 ms (Qwen: 300 s, 1,854 MiB, 70 ms).
- [x] Find how OpenCode can consume it (MCP server or plugin); check docs via Context7 first. Local MCP server (`mcp.servers.<name>`, `type: local`) or a plugin tool (`plugins`, `ctx.tool.transform`); neither built.
- [x] Retrieval check: 10 hand-written questions about agentic-os with known answer files; hit@5. Gemma 9/10, Qwen 7/10, BM25 baseline on the same chunks 8/10 (rank 1: 5, 5, 6).
- [x] Verdict, and whether it's worth a follow-up ticket for the OpenCode integration. Reject: one question better than keyword search is not worth a service + plugin; no follow-up ticket. Qwen GGUF deleted, Gemma GGUF kept for later (MANIFEST), profiles moved to the evidence folder, `tools/code-search.py` kept.

## Scenario E: KV cache in RAM for 256K: done, REJECT (`benchmarks/2026-12-11-ram-kv/GATE.md`)
- [x] Qwen3.8 with `--no-kv-offload` at 262144: llama-bench tg128 and a short live request, vs 8-bit KV on GPU (`-ctk q8_0 -ctv q8_0`, needs the launcher to honour `KV_CACHE`).
- [x] Record both; expected outcome is that q8_0 on GPU wins and RAM KV is rejected. RAM KV: tg128 13.7 vs 32.1 t/s, AFK per step 88.2 s vs 21.6 s, 17–20 GiB RSS. q8_0 at 262144 fits (25,902 MiB peak) and found a 251.7K needle. Launcher honours `KV_CACHE` and `KV_IN_RAM`. q8_0 256K not adopted into `local-qwen38` (GPU profile change); deferred to ticket 09.

## Done when
- [x] Each scenario has `benchmarks/2026-12-??-ram-<scenario>/` with a `GATE.md` stating keep or reject and the numbers behind it.
- [x] Adopted profiles, units and OpenCode routes are in OPERATIONS.md (start, stop, which may run together, RAM budget) and the run log, with rollback steps.
- [ ] Rejected options leave no running services, profiles or model files behind (or the files are listed in MANIFEST as kept for later, with a reason). Open: Scenario B's `profiles/local-coder-hybrid.env`, `profiles/local-qwen3-8b-cpu.env`, `systemd/llama-coder-hybrid.service` (not installed) and `models/Qwen/Qwen3-8B-GGUF` (MANIFEST row from 2026-12-08, no "kept for later" reason) remain; B's GATE kept them on purpose. Copies of the two profiles and the unit are in `benchmarks/2026-12-10-ram-helper/` since 2026-12-11; the originals are still in place. Remaining: remove the originals, and delete the GGUF or give it a MANIFEST reason. C, D, E leave nothing behind.
- [x] RAM budget table in OPERATIONS.md: each server's peak RSS, cache limits, and the worst-case total when the adopted ones run together.
