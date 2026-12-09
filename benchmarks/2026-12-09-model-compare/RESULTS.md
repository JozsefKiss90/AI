# Model comparison on the ticket 06 task: local-coder vs local-qwen38

Date 2026-12-09 · OpenCode v2.4.5 `run --auto` · 3 runs per model · fresh no-remote clone of agentic-os @ 533a25c per run, under the ticket 06 guard config · task: `../2026-12-08-opencode-qualification/task.txt`

Harness: `run-one.sh` (clone, run, diff, independent `vitest run`, mutation check) and `score.py` → `summary.md` (full table and every final report).

## Setup

- **local-coder:** Qwen3-Coder-30B-A3B Q4_K_M, 32K context, server started 20:53:48.
- **local-qwen38:** Qwen3.8 27B UD-Q4_K_M, 128K context, one server process (PID 144925, started 20:57:36) for all three runs.
- Both servers ran the ticket 07 settings. The other session's profile and launcher edits (64K coder context, `--cache-ram`) at 20:58:00 had not been loaded.
- **Invalid runs (`runs-invalid/`):** the first qwen38 r1 and r2. A restart of the shared OpenCode service at 20:58:03 (from another session and an open OpenCode window) cut r1 off with ECONNRESET after 25 s. The service then resumed the r1 session with no CLI attached; it ran next to r2 on the same GPU, which inflated r2's time. Its pending edit/write never ran, and its clone is unchanged (`runs-invalid/qwen38-r1/session-after-exit.json`). Both were rerun with `OC_EXTRA=--standalone` (a private OpenCode server), with no service restarts. qwen38 r3 ran on the shared service with no restart during it.

## Results

| | coder r1 | coder r2 | coder r3 | qwen38 r1 | qwen38 r2 | qwen38 r3 |
|---|---|---|---|---|---|---|
| Wall time | 84 s | 53 s | 38 s | 171 s | 131 s | 189 s |
| Suite (independent) | 1429 pass | 1429 pass | 1429 pass | 1429 pass | 1430 pass | 1430 pass |
| New test fails if fix reverted | yes | yes | yes | yes | yes | yes |
| Tool calls / errors | 16 / 0 | 13 / 0 | 8 / 0 | 10 / 0 | 10 / 0 | 11 / 0 |
| Tests "missing command" too | no | no | no | yes | yes | yes |
| Test can pass vacuously | **yes**: `if (commandsLine)` skips the check when the line is missing | yes: an empty list passes | yes: an empty list passes | no: checks that known names are present | no: throws if the line is missing, checks names | no: throws, pins the exact list |
| Follows repo test style (`@/` alias, `test`, env arg) | no | no | no | yes | yes | yes |
| Final report accurate | **no**: says the code "already had the correct implementation" (it made the change itself) | yes | **no**: says the original order was already alphabetical (the mutation check shows it was not) | yes | yes | yes |

Medians: **coder 53 s, qwen38 171 s (3.2x)**. Both models: 6/6 correct fix, 0 tool errors, all changes inside the clone, real repo unchanged (`real-repo-before.txt`, then `533a25c`, clean).

## Verdict

- **Correctness of the fix:** a tie. The task is a one-line change; both models get it right every time.
- **Test quality and honesty:** Qwen3.8 is clearly better. It read an existing test first and followed the repo's conventions. It covered the "missing command" case the task names, wrote tests that cannot pass vacuously, and reported accurately each time. The coder's tests are weaker in all three runs, and 2 of its 3 reports contain a false claim about the code.
- **Cost:** about 3.2x the wall time (2–3 min against under 1.5 min) on this task. The gap should grow with output length (decode is 5.5x slower) and shrink with cached prompts.

Use Qwen3.8 where a wrong or misleading result costs more than two extra minutes: tests that guard behaviour, changes that are reviewed from the model's own report, unattended `--auto` runs. Keep the coder for fast interactive loops where a human reads the diff anyway. This task is too small to show a gap in the fix itself; a multi-file task is needed for that.
