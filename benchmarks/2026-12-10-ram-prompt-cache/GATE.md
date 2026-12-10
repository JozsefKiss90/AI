# Ticket 08 Scenario A gate: host-RAM prompt cache: KEEP 32768 MiB

Tool: `tools/cache-bench.py` (tests: `tools/tests/test_cache_bench.py`). Driver: `run-all.sh` (each server started by hand through `llama-launch.sh` with a profile copy whose `CACHE_RAM_MIB` was overridden; the real profiles and services were untouched). Run 2026-12-10 01:10–01:52 (main) and 01:53–02:05 (cap check), llama.cpp b13070, nothing else on the GPU.

## Protocol
- **Switch:** session X (Qwen3.8 60K tokens, coder 50K), an unrelated 10K-token session Y, X again (same prompt), Y, then X continued (X + its reply + a new question). "Read s" is the server's own `prompt_ms`; "wall s" is the client-side request time, which also includes saving the old slot to RAM and restoring the cached one (~0.8–0.9 s). Wall time is the user-visible cost.
- **Rotation:** 5 distinct sessions of 40K tokens, visited in order twice. A round-2 visit is a hit if ≥ 90% of its tokens came from cache. A cached 40K session measured 3,092 MiB on Qwen3.8 and 3,734 MiB on the coder (eviction lines in `server-*-8192.log`), so 5 of them are ~15 / ~18 GiB: above 8 GiB, below 32 GiB.
- **Cap check:** the coder at 32768 with 10 × 40K sessions (~37 GiB, above the cap), `run-all.sh <dir> cap` → `coder-32768-10sessions.json`.
- Peak RSS of llama-server sampled every 0.5 s. Main runs: `MemAvailable` read once at the end of each run (`*.mem.txt`), with the cache still full. Cap run: lowest `MemAvailable` sampled every 0.5 s during the run (`min_mem_available_mib` in its JSON).

## Results (`summary.md`)
| model | --cache-ram MiB | X cold read s | X return read s | X return wall s | X return cached tokens | X continue read s | rotation round-2 hits | peak RSS MiB |
|---|---|---|---|---|---|---|---|---|
| qwen38 | 0 | 68.7 | 69.84 | 70.13 | 42 | 70.45 | 0/5 | 1721 |
| qwen38 | 8192 | 71.1 | 0.10 | 1.04 | 59253 | 1.12 | 0/5 | 9372 |
| qwen38 | 32768 | 70.8 | 0.10 | 1.04 | 59253 | 0.32 | 5/5 | 21846 |
| coder | 0 | 33.4 | 33.30 | 33.35 | 4 | 33.28 | 0/5 | 595 |
| coder | 8192 | 33.5 | 0.03 | 0.86 | 50010 | 0.15 | 0/5 | 8065 |
| coder | 32768 | 33.3 | 0.02 | 0.85 | 50010 | 0.15 | 5/5 | 24890 |
| coder (10 sessions) | 32768 | 32.2 | 0.03 | 0.84 | 50010 | 0.11 | 0/10 | 32365 |

Round-2 misses re-read the whole session: 45 s per 40K session on Qwen3.8, 23 s on the coder.

| Criterion | Result |
|---|---|
| Switching back is near-instant with the cache on | Wall time: Qwen3.8 70 s → 1.04 s; coder 33 s → 0.85 s (of which reading the 4–5 uncached tokens is 0.02–0.10 s; the rest is cache save/restore). Works on Qwen3.8's hybrid (linear + full attention) layers too. |
| Continuing a cached session reads only the new turn | Read 0.15–1.1 s, wall 0.7–1.8 s, instead of 33–70 s. |
| 8 GiB is enough for an agent's working set | **No.** It holds 1–2 large sessions; with 5 in rotation every visit missed (LRU thrash). |
| 32 GiB holds 5 large sessions | Yes, 5/5 on both models. |
| The limit holds | Yes at both values. 8 GiB: peak RSS = server (~0.6–1.7 GiB) + ≤ 8 GiB. 32 GiB (cap check, 10 × 40K ≈ 37 GiB requested): peak RSS 32,365 MiB, 13 evictions. Round-2 hits 0/10 there: a rotation larger than the cache misses every time (oldest-first eviction). |
| RAM headroom | `MemAvailable` ≥ 92 GiB at the end of every main run; lowest during the cap run (cache full) 82 GiB. Worst case: ~33 GiB per server; only one runs at a time. |

## Verdict
Keep `CACHE_RAM_MIB=32768` in both profiles. 8192 (llama.cpp's default) is too small for parallel or subagent sessions at these sizes. 32 GiB holds ~8 sessions of 40K tokens; raise it only if real use keeps more than that in rotation (RAM allows it: ≥ 82 GiB stayed available with the cache full).

## Caveats
- Synthetic prompts, distinct from the first token. Real OpenCode sessions share a ~10K system-prompt prefix, which the slot already reuses without the cache; the cache matters for everything after it.
- The cache lives in the server process: it is empty after every restart or service switch.
- Qwen3.8 thinks before answering; `max_tokens` was 8, so its replies were empty and "X continue" appended an empty assistant turn, not a real reply. Read times are unaffected. Its continue read was 1.12 s at 8192 vs 0.32 s at 32768 with the same 25 new tokens; not explained, and small next to the 70 s it replaces.
