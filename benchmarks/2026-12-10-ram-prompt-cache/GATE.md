# Ticket 08 Scenario A gate: host-RAM prompt cache: KEEP 32768 MiB

Tool: `tools/cache-bench.py` (tests: `tools/tests/test_cache_bench.py`). Driver: `run-all.sh` (each server started by hand through `llama-launch.sh` with a profile copy whose `CACHE_RAM_MIB` was overridden; the real profiles and services were untouched). Run 2026-12-10 01:10–01:52, llama.cpp b13070, nothing else on the GPU.

## Protocol
- **Switch:** session X (Qwen3.8 60K tokens, coder 50K), an unrelated 10K-token session Y, X again (same prompt), Y, then X continued (X + its reply + a new question). "Read s" is the server's own `prompt_ms`.
- **Rotation:** 5 distinct sessions of 40K tokens, visited in order twice. A round-2 visit is a hit if ≥ 90% of its tokens came from cache. 5 × 40K is ~12.5 GiB of cache on Qwen3.8 and ~19 GiB on the coder: above 8 GiB, below 32 GiB.
- Peak RSS of llama-server sampled every 0.5 s; `MemAvailable` read at the end of each run (`*.mem.txt`), with the cache still full.

## Results (`summary.md`)
| model | --cache-ram MiB | X cold read s | X return read s | X return cached tokens | X continue read s | rotation round-2 hits | peak RSS MiB |
|---|---|---|---|---|---|---|---|
| qwen38 | 0 | 68.7 | 69.84 | 42 | 70.45 | 0/5 | 1721 |
| qwen38 | 8192 | 71.1 | 0.10 | 59253 | 1.12 | 0/5 | 9372 |
| qwen38 | 32768 | 70.8 | 0.10 | 59253 | 0.32 | 5/5 | 21846 |
| coder | 0 | 33.4 | 33.30 | 4 | 33.28 | 0/5 | 595 |
| coder | 8192 | 33.5 | 0.03 | 50010 | 0.15 | 0/5 | 8065 |
| coder | 32768 | 33.3 | 0.02 | 50010 | 0.15 | 5/5 | 24890 |

Round-2 misses re-read the whole session: 45 s per 40K session on Qwen3.8, 23 s on the coder.

| Criterion | Result |
|---|---|
| Switching back costs nothing with the cache on | Qwen3.8 70 s → 0.10 s; coder 33 s → 0.02 s. Works on Qwen3.8's hybrid (linear + full attention) layers too. |
| Continuing a cached session reads only the new turn | 0.15–1.1 s instead of 33–70 s. |
| 8 GiB is enough for an agent's working set | **No.** It holds 1–2 large sessions; with 5 in rotation every visit missed (LRU thrash). |
| 32 GiB holds 5 large sessions | Yes, 5/5 on both models. |
| The limit holds | At 8 GiB it was reached and held: peak RSS = server (~0.6–1.7 GiB) + ≤ 8 GiB. At 32 GiB peak was 21.8 / 24.9 GiB, so the cap was not reached by this test. |
| RAM headroom | `MemAvailable` ≥ 92 GiB at the end of every run. Worst case with a full cache: ~34 GiB per server; only one runs at a time. |

## Verdict
Keep `CACHE_RAM_MIB=32768` in both profiles. 8192 (llama.cpp's default) is too small for parallel or subagent sessions at these sizes. Raising it is not justified by this data: 5 × 40K sessions fit with room to spare; revisit only if real use keeps more than ~5 large sessions in flight.

## Caveats
- Synthetic prompts, distinct from the first token. Real OpenCode sessions share a ~10K system-prompt prefix, which the slot already reuses without the cache; the cache matters for everything after it.
- The cache lives in the server process: it is empty after every restart or service switch.
- Qwen3.8 thinks before answering; `max_tokens` was 8, so replies were cut short. Read times are unaffected.
