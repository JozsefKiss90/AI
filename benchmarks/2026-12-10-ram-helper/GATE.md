# Ticket 08 Scenario B: helper model beside Qwen3.8: REJECT both routes (keep the profiles)

Date 2026-12-10. R9700 32 GB, llama.cpp b13070 (Vulkan), Ryzen 9 9950X, 123 GiB RAM.
Main: `llama-qwen38` (Qwen3.8 27B, 128K, port 8081), 24139 MiB VRAM in use once loaded.

## Verdict
| Route | Verdict | Deciding number |
|---|---|---|
| `title` → helper | **reject** as a standing setup | No measurable gain: routed median 154 s vs 149 s alone, inside the task's run-to-run spread (131–173 s). The title request it moves off Qwen3.8 costs 2.7 / 5.0 / 8.3 s once per session (median 5.0 s, ~3 % of a run), while the helper holds 17.2 GiB RAM and 3.3 GiB VRAM the whole time. (The +9.6 % contention cost below applies only under steady helper load; a title keeps the helper busy < 3 s per session.) |
| `explore` → helper | **reject: not measurable** on this task | 0 `task` (subagent) calls in the 6 runs here and in the 3 Qwen3.8 runs of 2026-12-09 (also 0 in its 3 coder runs): there is nothing to route. Re-test only with a task that spawns subagents. |

The profiles, the unit and the launcher support stay: they are tested, cost nothing while stopped, and Scenario C needs the expert-offload launcher path. `llama-coder-hybrid` is installed but **not enabled** was stopped after this run, and its installed copy was removed (the repo file stays).

## B1: `local-coder-hybrid` (Qwen3-Coder-30B-A3B, all 48 layers' experts in RAM, port 8082)
- Launcher: `N_CPU_MOE=48` → `--n-cpu-moe 48`; budget from `GPU_WEIGHTS_MIB=800` (measured Vulkan0 model buffer 784 MiB) + KV + margin, not the 17.3 GiB file.
- Fits beside Qwen3.8 at 24K f16 only: 4389 MiB left above the 4 GiB reserve; 800 + 2304 KV + 1024 = 4128 MiB. 32K (4896 MiB) does not fit. `load-hybrid.txt`: card 27482 / 32624 MiB with both loaded, i.e. the helper's measured cost is 3343 MiB (under its 4128 MiB budget).
- Load (`-lv 4` probe, 8K ctx): Vulkan0 weights 784 MiB, KV 768 MiB, compute 226 MiB; CPU_Mapped experts 16907 MiB. RSS 17613 MiB (17.2 GiB). GTT growth 45 MiB (health check ok).
- Smoke 7/7 at 24K (`smoke-hybrid-result.txt`), incl. 5 multi-turn tool rounds and overflow → HTTP 400.
- llama.cpp warns "tensor overrides to CPU are used with mmap enabled - consider using --load-mode none"; not tried (Scenario C sweep).

## B2: `local-qwen3-8b-cpu` (Qwen3-8B Q4_K_M, `DEVICE=none`, port 8083)
- Launcher skips the VRAM budget and runs `-dev none -ngl 0`. VRAM delta 0, GTT delta 2 MiB, RSS 12718 MiB at 32K (`load-8b-cpu.txt`).
- Smoke 7/7 at 32K (`smoke-8b-cpu-result.txt`). Started by hand with the launcher (no unit: fallback only).

## Contention (`contention/summary.md`, driver `contention.py`, `run-contention.sh`)
Per-step metric on Qwen3.8: 20K warm prefix, then 5 steps of ~3.5K new prompt tokens + 500 forced output tokens. Load: back-to-back helper requests of ~1.5K fresh tokens + 200 forced output. Two interleaved repeats per arm (2 not 3: the spread between repeats is ≤ 0.1 s). "vs alone" uses the median of all 10 steps per arm (21.415 / 23.47 / 22.55 s):

| Arm | Qwen3.8 step s | vs alone | Qwen3.8 prompt / gen t/s | Helper gen t/s (alone → beside busy Qwen3.8) |
|---|---|---|---|---|
| Qwen3.8 alone (helpers loaded, idle) | 21.36 / 21.47 | – | 830 / 29.1 | – |
| + hybrid coder under load | 23.45 / 23.49 | **+9.6 %** | 788 / 26.3 | 33.3 → 24.7 (−26 %) |
| + CPU 8B under load | 22.50 / 22.60 | **+5.3 %** | 768 / 27.8 | 12.8 → 12.6 |

The hybrid coder is the better helper (2x the 8B's decode, 1.8x its prompt speed) but costs Qwen3.8 more: both share the GPU and the memory bus. The 8B costs less, and a 12.6 t/s helper is too slow for anything but titles.
Qwen3.8's hybrid layers restore the prompt cache from checkpoints, so a step reuses ~19.5K of the prefix, not all of it; the same holds in real agent steps.

## Routing (`routing.md`, `title-requests.txt`, driver `run-routing.sh`, config `opencode-routed.jsonc`)
Ticket 06 task, `run-one.sh` with `OC_EXTRA=--standalone`, fresh clones @ 533a25c, 3 runs per arm, interleaved. Routed config = the ticket 06 guard + `agents.title.model` and `agents.explore.model` = `local-helper/coder-hybrid`; default `~/.config/opencode/opencode.jsonc` untouched.

| Arm | Wall s (runs) | Median | Suite | Mutation caught | Report accurate | Helper requests / run |
|---|---|---|---|---|---|---|
| base (Qwen3.8 alone) | 136, 149, 173 | 149 | 3/3 | 3/3 | 3/3 | 0 |
| routed | 170, 154, 131 | 154 | 3/3 | 3/3 | 3/3 | 1 (the title) |

- Title on Qwen3.8 (base): 726 / 86 / 266 tokens in 5.0 / 2.7 / 8.3 s, serial before the first agent step (Qwen3.8 reasons before writing a title). On the helper: 552-token prompt, 6 output tokens, 2.8 s cold, 0.3 s when cached, in parallel with the main session.
- Report accuracy: each run's last claimed test count equals the independent `npm-test.txt` count (6/6).
- Memory: peak RSS and MemAvailable were snapshotted at load only (`load-*.txt`; lowest MemAvailable 113.6 GB with Qwen3.8, the hybrid and the 8B all loaded), not sampled during the contention or routing runs. Gap against the ground rule; RAM is far from the 96 GiB budget (RSS sum ~31 GiB plus caches capped at 48 GiB).
- Anomaly, unrelated to routing: 3 transcripts (base-r3, routed-r1, routed-r2) quote a claude-mem notice ("paused saving memories ... weekly limit") injected into the OpenCode session by the plugin. It did not change the work.

## Rollback / cleanup
- `llama-coder-hybrid` stopped and its installed copy removed (`rm ~/.config/systemd/user/llama-coder-hybrid.service && systemctl --user daemon-reload`). Reinstall from `systemd/llama-coder-hybrid.service` (OPERATIONS.md §1c). The two profiles stay as tested configs (reason above).
- The 8B helper was a hand-started process, stopped after the contention runs.
- No model files added (Qwen3-8B was already in `models/MANIFEST.md`, 2026-12-08).
