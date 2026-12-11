# Ticket 08 Scenario E: Qwen3.8 KV cache in system RAM for 256K: REJECT

Date 2026-12-11 · llama.cpp b13070 (Vulkan), Qwen3.8-27B UD-Q4_K_M · R9700 32 GB (**`Vulkan1` since the 12:53 boot**, see below) · Ryzen 9 9950X, 16 threads · other llama servers stopped

**Verdict: reject KV in RAM.** With `--no-kv-offload` the f16 KV for 256K (16 GiB) sits in system RAM, and attention over it runs on the CPU. Generation drops to 13.7 t/s with an empty cache (GPU: 32.1–32.4). In the AFK per-step metric it falls to 6.0 t/s, so a step takes **88.2 s against 21.6 s** with 8-bit KV on the GPU (4.1x slower). It also costs 17–20 GiB of RAM. 8-bit KV on the GPU fits 256K inside the budget: the launcher needs 25,524 MiB of 28,403 available, and the peak was 25,902 MiB whole-card during a 251.7K-token prompt. It is as fast as f16 at shallow depth and found the needle at 251.7K tokens. The expected outcome holds.

**Not adopted here:** moving `local-qwen38` to 256K with q8_0 KV. That changes a live GPU profile, and this scenario's gate covers only the RAM placement. Before adopting it, the user should decide whether an 8-bit KV quality check beyond one needle is needed. If adopted, `GTT_GROWTH_LIMIT_MIB` needs a look first (see Caveats). The arm's profile is kept here as the template.

Nothing runs afterwards. Both profiles stay in this folder as evidence. No model files were added. `profiles/` and the services are unchanged.

## Launcher change (`tools/llama-launch.sh`, tests in `tools/tests/test_llama_launch.py`)

- `KV_CACHE` from the profile now sets `-ctk`/`-ctv` (it was hard-coded f16). Allowed: `f16`, `q8_0`; anything else is refused (exit 2). Unset means f16, as before. `KV_BYTES_PER_TOKEN` must match: q8_0 stores 32 values in 34 bytes, so 65,536 × 17/32 = 34,816 for Qwen3.8.
- `KV_IN_RAM=1` passes `--no-kv-offload` and leaves the KV out of the VRAM budget; any value other than 0 or 1 is refused (exit 2). `-nkvo`/`--no-kv-offload` and `-ctk`/`-ctv` were already refused on the command line.
- 6 new tests (q8_0 passed through, f16 default, unknown type refused, KV_IN_RAM budget + flag, no flag by default, invalid KV_IN_RAM refused ×3 values). Full tools suite: 69 passed.

## Device order changed: `Vulkan0` is now the iGPU

After today's boot (12:53, kernel 7.0.0-44), `llama-server --list-devices` shows `Vulkan0` = Ryzen iGPU (RADV RAPHAEL_MENDOCINO) and `Vulkan1` = R9700 (RADV GFX1201). Ticket 02's run log (2026-12-08) recorded the reverse. The first runs of this scenario used `-dev Vulkan0` and landed on the iGPU (pp512 10.5, tg128 1.3 t/s, whole-card R9700 VRAM unchanged). They were discarded and are not reported. `run-kv.sh` now picks the device whose name contains GFX1201, and refuses a profile whose `DEVICE` is anything else.

**This affects the live profiles.** `profiles/local-coder.env`, `local-coder-hybrid.env` and `local-qwen38.env` say `DEVICE=Vulkan0`. Started now, they would load onto the iGPU, and the launcher's checks would not notice: the VRAM budget and the GTT check read the R9700's sysfs. Fixed after this scenario (same day): the launcher resolves `DEVICE=auto` by `GPU_NAME` and checks a pinned `DEVICE`; all GPU profiles, these two included, use `DEVICE=auto`, `GPU_NAME=GFX1201`.

## llama-bench (`bench/`, `-r 3`, `-fa 1`, `-t 16`, depth 0, R9700)

| KV | pp512 t/s | tg128 t/s | Peak VRAM (whole card) | GTT growth |
|---|---|---|---|---|
| f16 on GPU | 1059.7 ± 0.7 | 32.39 ± 0.01 | 15,639 MiB | +1 MiB |
| q8_0 on GPU | 1048.9 ± 0.4 | 32.07 ± 0.02 | 15,630 MiB | +1 MiB |
| f16 in RAM (`-nkvo 1`) | 812.3 ± 42.0 | **13.73 ± 0.05** | 15,455 MiB | +21 MiB |

llama-bench sizes its context to the test (here ~640 tokens), so these figures show the placement cost at an almost empty cache. The cost at depth shows in the live runs below. llama-bench RSS of 16,001 MiB is the memory-mapped GGUF in all three arms.

## Server at 262,144 context (`server-q8/`, `server-kvram/`, profiles in this folder)

| | q8_0 KV on GPU | f16 KV in RAM |
|---|---|---|
| Launcher budget | need 25,524 of 28,403 MiB | need 16,820 of 24,560 MiB* |
| VRAM at load / peak (whole card) | 24,177 / **25,902** MiB (peak during the 251.7K needle) | 16,260 / 16,299 MiB |
| GTT growth, peak | +1,025 MiB (during the needle) | +21 MiB |
| RSS at load / peak | 925 / 16,008 MiB (prompt cache holding the 251.7K state; `CACHE_RAM_MIB` 32768) | 17,442 / 19,967 MiB (16 GiB KV) |
| Lowest MemAvailable | 99,083 MiB | 85,398 MiB |
| Short request (2K warm prefix, 3 × +500 / 128 out; 963 prompt tokens read per step, the previous reply included): median step | **5.11 s** (31.5 t/s decode, 889 t/s prompt) | 11.69 s (12.3 t/s, 722 t/s) |
| AFK per-step (20K warm prefix, 5 × +3K / 500 out; 3,511 prompt tokens read per step): median step | **21.64 s** (21.06–22.19) | **88.17 s** (78.32–96.83) |
| Decode across the 5 steps (19K → 31K cached) | 29.6 → 28.5 t/s | 6.84 → 5.49 t/s |
| Prompt t/s across the 5 steps | 838 → 758 | 658 → 589 |
| Needle at 251,752 tokens | correct, 520 s (prompt 490 t/s, decode 17.0 t/s) | not run (at ≤ 6 t/s and falling, a 250K fill is not worth it) |

\* The RAM arm started right after the q8_0 server exited, while amdgpu was still freeing its VRAM (3,968 MiB in use at the budget check; 108 MiB once done). That lowered "available" but not the measurement: VRAM at load and peak were read after the drain.

For reference, Qwen3.8 at 128K with f16 KV took 21.4 s per step in Scenario B (same driver). So 8-bit KV at 256K costs nothing per step at this depth.

## Caveats

- llama-bench sizes its context to the test (~640 tokens), not 262144: the ticket's "llama-bench tg128 at 262144" is covered by the live server runs at 262144, not by llama-bench.
- One run per arm for the server tests (the AFK per-step metric has 5 steps each); llama-bench `-r 3`.
- During the needle, GTT grew by 1,025 MiB, 1 MiB over the profile's `GTT_GROWTH_LIMIT_MIB` (1024). `llama-health.sh` checks GTT after load, where it was +1 MiB. Before a 256K q8_0 profile goes live, find out what pins this memory (likely a host staging buffer for a prompt that size) and set the limit from that.
- The q8_0 quality check is one needle. A long agent run on 8-bit KV was not measured.
- Only f16 was measured in RAM. q8_0 in RAM would halve its RAM use, but attention would still run on the CPU, which is the bottleneck here.

## Files

- `run-kv.sh`: driver (`bench <gpu-f16|gpu-q8|ram-f16>`, `server <q8|kvram>`). It uses `../2026-12-10-ram-helper/contention.py` for the live steps and `../2026-12-10-ram-moe/needle.py` for the needle.
- `profile-qwen38-256k-q8.env`, `profile-qwen38-256k-kvram.env`: the two arms (port 8086, `DEVICE=Vulkan1`), with their own measured values and `TESTED_LIMITS`.
- `bench/*.md|.peaks.txt|.stderr`, `server-*/load.txt|peaks.txt|short.json|per-step.json|rss-end.txt|server.log`, `server-q8/needle-250k.json`, `driver-*.log`.
