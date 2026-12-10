# Ticket 08 Scenario C: larger MoE with experts in RAM: REJECT

Date 2026-12-10 · llama.cpp b13070 (Vulkan) · Radeon AI PRO R9700 32 GB · Ryzen 9 9950X, 123 GiB RAM · OpenCode v2.4.5

**Verdict: reject.** Ornith-1.5-122B with its experts in RAM runs (7/7 smoke checks, 117.7K-token needle) and fits the RAM and VRAM budgets. But on our two tasks its results are not better than Qwen3.8 27B on the GPU: both models get every task right, and Ornith's tests and reports are a little weaker. It is also 1.9x slower per agent step and 1.3–1.5x slower per task. The ticket adopts it only if quality is clearly better, so the GGUF is deleted (MANIFEST row marked) and the profile kept here as evidence (`profile-local-ornith.env`).

## Shortlist and pick

Candidates from Hugging Face on 2026-12-10, all architectures present in b13070 (`strings` of the runtime libraries):

| Model | Size / active | Licence | Q4 file | Published coding scores vs Qwen3.8 27B | Outcome |
|---|---|---|---|---|---|
| **Ornith-1.5-122B** (ornith-ai, built on Qwen3.5, `qwen35moe`) | 122B / ~10B | MIT | UD-Q4_K_XL 74.2 GiB | Own card: SWE-bench Verified 84.5 vs 76.8, SWE-bench Pro 76.9 vs 65.5, Terminal-Bench 2.1 81.2 vs 71.9 | **Picked**: largest claimed margin, mature architecture, fits at Q4 |
| Qwen3.8-Flash-Next (`qwen4exp`) | 125B + 51B n-gram embedding / 6B | qwen-community-1.0 (commercial limits) | UD-IQ4_XS 87.2 GiB, Q4_K_XL 103.7 GiB | Qwen's card: SWE-bench Pro 62.5 vs 61.7, DeepSWE 58.7 vs 42.2 | Runner-up: "experimental preview" architecture, small SWE-bench Pro margin, Q4 too big |
| Qwen3.5-122B-A10B (`qwen35moe`) | 122B / 10B | Apache-2.0 | Q4_K_M 71.3 GiB | SWE-bench Verified 72.0 (older generation, below Qwen3.8 27B) | Dropped |
| gpt-oss-120b, Qwen3-Coder-Next 80B-A3B | 117B / 5B; 80B / 3B | Apache-2.0 | ~59 GiB; ~45 GiB | Older generations | Dropped |

Scores are each vendor's own, with different harnesses (Ornith's table even lists Flash-Next at 43.9 on SWE-bench Pro, Qwen's at 62.5), so they only set the shortlist; our runs decide.

## Download

`unsloth/Ornith-1.5-122B-GGUF` @ `745bd742`, UD-Q4_K_XL in 3 shards. Each shard's sha256 matched its LFS digest, then the shards were merged with `llama-gguf-split --merge` so the launcher's single-file size check works (`hf-verify.txt`; merged sha256 `4fc5de4c…f042`, 79,713,771,456 B). The Xet transfer hung twice; `HF_HUB_DISABLE_XET=1` (plain HTTP, ~12 MB/s) finished it.

## N_CPU_MOE sweep (`sweep/summary.md`, `sweep.sh`)

| N_CPU_MOE | VRAM MiB | pp4096 t/s | tg128 t/s |
|---|---|---|---|
| 49 (all experts in RAM) | 6,660 | 118 | 16.3 |
| 44 | 13,020 | 126 | 17.1 |
| 40 | 18,625 | 133 | 18.3 |
| 38 | 21,348 | 136 | 18.8 |
| 36 | 24,216 | 141 | 18.7 |

- Decode barely moves (16.3 → 18.8 t/s): most expert reads still come from RAM. 36 fits only at short context (128K KV adds 3 GiB), so the profile uses **40**.
- Prompt reading was the real limit, and the micro-batch fixes it: at 40, `-ub 4096` reads 611 t/s instead of 133 (pp4096), for 4.8 GB more VRAM. This is now a profile key, `UBATCH_SIZE` (launcher change below).
- No GTT spill at any point (< 300 MiB growth). llama-bench maps the whole file: RSS ~76,200 MiB at every point.
- The sweep stopped at 36 without finding the point where it stops fitting. 36 already leaves too little room for the 3 GiB KV of a 128K context, so lower points would only matter at short context.

## Load, smoke, long context (profile `local-ornith`: N_CPU_MOE 40, UBATCH_SIZE 4096, 128K, port 8085)

| Check | Result |
|---|---|
| Launcher budget | need 23,844 MiB of 27,386 available (`server-ornith.log`, first line) |
| Measured buffers (`server-probe.log`) | Vulkan0 weights 17,670, KV 3,072, recurrent 149, compute 2,720 MiB; whole card 24,767 MiB loaded (`load-ornith.txt`) |
| GTT | +1,217 MiB = the declared 1,216 MiB `Vulkan_Host` compute buffer that the 4096 batch pins, not a spill. Profile limit 2,304 (1,216 + the usual 1,024); `llama-health.sh` ok |
| RAM | server RSS 59,972 MiB (55,781 MiB of experts mapped); with `CACHE_RAM_MIB` 16384 the worst case is 76,356 MiB (74.6 GiB), inside the 96 GiB budget. MemAvailable 114,855 MiB at load (mapped file pages count as page cache, so this overstates free RAM) |
| Smoke | 7/7 (`smoke-ornith-result.txt`) |
| Needle | 117,744-token prompt, correct answer, 231.5 s (Qwen3.8: 170.6 s) (`long-context.json`); peak whole-card VRAM 24,752 MiB (`vram-peak-needle.txt`) |

## Live per-step metric (`per-step/`, driver `../2026-12-10-ram-helper/contention.py` alone)

| | Steps | Median step | Range | Prompt t/s | Decode t/s |
|---|---|---|---|---|---|
| Ornith, 3 repeats | 15 | **41.5 s** | 40.9–42.3 s | 537 | 17.7 |
| Qwen3.8 (B alone arm, same day) | 10 | **21.4 s** | 20.8–22.0 s | 830 | 29.1 |

1.9x slower. Ornith also re-reads ~7.1K prompt tokens per step against Qwen3.8's ~3.5K (its hybrid cache restores from an older checkpoint). Even if that were fixed (~35 s), it would stay 1.6x slower.

## Quality

### Ticket 06 task, 3 runs each (`../2026-12-09-model-compare/runs/c-ornith-r*`)

| | Ornith r1 | r2 | r3 | Qwen3.8 (2026-12-09 r1–r3) |
|---|---|---|---|---|
| Wall time | 257 s | 260 s | 174 s | 171, 131, 189 s |
| Suite / mutation caught | pass / yes | pass / yes | pass / yes | 3/3 pass / yes |
| Tool errors | 0 | 0 | 0 | 0 |
| Tests "missing command" too | no | no | no | yes (3/3) |
| Report accurate | yes | yes | **no**: the code is right, but the report lists the "sorted" names as `…presence, prune, promote…` | yes (3/3) |

Medians 257 s vs 171 s (1.5x). Ornith's tests follow the repo's style and cannot pass vacuously (two pin the exact list), but none cover the missing-command case the task names.

### Harder multi-file task, 3 runs each (`task-b/`, `run-task-b.sh`, `runs/`, `runs-summary.md`)

Task: add a `help` command and `--help` to all 10 commands of agentic-os (`task-b/task.txt`). Judged by:
- **acceptance**, a hidden 26-case test checked against a reference solution, which catches each of 5 deliberate bugs;
- **mutants**, the model's own tests run against the reference engine and the 5 broken variants. A mutant is caught when a test that passes on the reference fails on it; tests that fail on the reference check behaviour the task leaves open, and do not count;
- the suite and `tsc --noEmit`.

The trap: two existing tests pass `-- alpha --help` to `promote`, so `--help` after `--` must not be taken as a help request.

| | Wall time | Suite | Typecheck | Acceptance | Mutants caught | Report accurate |
|---|---|---|---|---|---|---|
| Ornith r1 | 2541 s | pass | pass | 26/26 | 5/5 | yes |
| Ornith r2 | 2672 s | pass | pass | 26/26 | **4/5** (misses `help <unknown>` exiting 1) | counts right; "every requirement covered by tests" overclaims |
| Ornith r3 | 2668 s | pass | pass | 26/26 | 5/5 | yes |
| Qwen3.8 r1 | 1897 s | pass | pass | 26/26 | 5/5 | yes |
| Qwen3.8 r2 | 2028 s | pass | pass | 26/26 | 5/5 | yes |
| Qwen3.8 r3 | 2006 s | pass | pass | 26/26 | 5/5 | yes |

Medians 2668 s vs 2006 s (1.33x). All six runs handled the `--` trap and explain it in their reports, and all six reports gave the right test counts and typecheck result.

## Decision

- **Quality:** a tie on correctness. Ornith is slightly weaker on test coverage (missing-command case 0/3, one mutant missed) and on report accuracy (1 false list, 1 overclaim). Nothing shows the "clearly better" the ticket requires, and the published SWE-bench margins did not show up on our tasks.
- **Cost:** 1.9x per step, 1.3–1.5x per task, plus the whole card and up to 74.6 GiB of RAM while it runs (Qwen3.8 cannot run beside it).
- **Kept:** the launcher's `UBATCH_SIZE` key, tested and documented, for any later offload profile. The ticket did not ask for it, but without it Ornith would have read prompts at 133 t/s and the comparison would have measured a misconfiguration. Prompt reading is the bottleneck when experts sit in RAM, and a bigger micro-batch is the fix.
- **Removed:** the GGUF (79.7 GB); the profile moved here. Nothing is installed or running; `llama-qwen38` was restarted after the runs.

## Gaps

- Qwen3.8's per-step baseline is from Scenario B (same day, same driver, 2 repeats), not re-run beside Ornith.
- Its ticket 06 baseline is from 2026-12-09 (shared OpenCode service for r3); the multi-file runs of both models ran today with `--standalone`.
- The 3 runs per arm on the multi-file task cannot show a small quality difference either way. They only rule out a clear one.
- RAM speed (DDR5 MT/s) is still unread: it needs `sudo dmidecode -t memory`.
- RSS and MemAvailable were recorded at load and in the sweep, not during the needle, per-step and agent runs (the ground rules ask for them during each test). The 16 GiB `--cache-ram` cap bounds the growth; the worst case above assumes it fills.
- The claude-mem plugin injected its "paused saving memories" notice into the OpenCode sessions on 2026-12-10:
  - ticket 06 task: in all 3 Ornith runs, and in none of the 2026-12-09 Qwen3.8 baseline runs;
  - multi-file task: in both models' runs (Ornith 1–2 times per run, Qwen3.8 3–4).
  
  It is a few lines of unrelated text. None of the runs acted on it, but it is a difference between the ticket 06 arms.
