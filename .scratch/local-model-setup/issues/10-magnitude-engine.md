# 10: Measure the Magnitude inference engine against llama.cpp (one-off evaluation)

Spec: `artifacts/local-model-setup/SPEC.md` · Related: ticket 02 (pinned runtime), 06 (task harness), 08 Scenario C (`benchmarks/2026-12-10-ram-moe/GATE.md`, experts in RAM), 08 Scenario E (device order) · Upstream: `github.com/magnitudedev/magnitude` (Apache-2.0)

**What to build:** Install Magnitude once, pinned and isolated, and measure it on this machine against the llama.cpp numbers we already have. Answer two questions:
1. Is Qwen3.8 faster per agent step with Magnitude's speculative-decoding drafter?
2. Does a large MoE with experts streamed from RAM do better than Scenario C did with llama.cpp?

Evidence goes in `benchmarks/<date>-magnitude/` with a `GATE.md` stating keep or reject. The llama.cpp services, profiles and launcher are not changed. Magnitude does not replace them unless the gate passes, and even then only through a follow-up ticket.

**Blocked by:** none (no llama service may run during the measurements)

**Status:** open (written 2026-12-11)

## Why
- Magnitude is a separate engine (Rust, its own Vulkan kernels; AMD through Vulkan, not ROCm), not a llama.cpp wrapper.
  - It streams MoE experts across VRAM, RAM and SSD with predictive prefetch.
  - It tunes kernels for the exact GPU when a model is downloaded.
  - It pairs each model with a drafter for speculative decoding.
- Scenario C rejected Ornith-1.5-122B with experts in RAM under llama.cpp: 41.5 s per step against Qwen3.8's 21.4 s (1.9x slower), and the quality was not clearly better. Better prefetch might close that gap.
- Qwen3.8 27B decodes at 32 t/s on the GPU, and decoding is most of a ~21 s step. A drafter that is accepted often would shorten every AFK step.
- Its device selection prefers a usable discrete GPU over an integrated one listed first. Upstream tests this exact case (`inference/engine/executor/src/platform/selection.rs`), which matters since the iGPU became `Vulkan0` (2026-12-11).

## Known conflicts with the setup (record how each was handled)
| Setup rule | Magnitude default | Handling in this ticket |
|---|---|---|
| Pinned, sha256-checked runtime (ticket 02) | Updates itself, even while `magnitude serve` runs. Releases come almost daily (0.3.17 → 0.3.26 between 2026-12-04 and 2026-12-11). | Install a pinned CLI release from the GitHub release tarball, checked against its digest. Set `autoDownloadUpdates: false` and `pinnedVersion`. Record the version. |
| Fail closed; no shrink-to-fit (`-fit off`) | Picks the quant itself. Cuts the context to the largest power of two that fits (≥ 32K). Shrinks KV when idle. Unloads after 1 h without requests. | Record the context, quant and drafter it chose for every run. Compare only runs at the same context. Note every automatic change seen in its logs. |
| VRAM budget, GTT spill check, RAM budget ≤ 96 GiB | Manages memory itself; invisible to `llama-launch.sh` and `llama-health.sh`. | Sample whole-card VRAM, GTT, RSS and MemAvailable every 0.5 s (as in `benchmarks/2026-12-11-ram-kv/run-kv.sh`). Also record SSD reads if it streams from disk. |
| API key on every request | No key needed from localhost. | Keep `network.enabled` off. Note it in GATE. |
| One model on the card (`Conflicts=`) | Separate service, unaware of `llama-coder` and `llama-qwen38`. | Run only with both llama services stopped. Do not install a unit. |

## Not verified yet (check first, stop if it fails)
- The R9700 (RDNA4, gfx1201) works at all. Upstream benchmarks show no AMD card.
- Which of our models it runs. `qwen35` / `qwen35moe` have an engine family. `qwen3moe` (Qwen3-Coder-30B-A3B) appears only in its model-listing code and may show as "doesn't run yet".
- What the installer and the service contact on the network beyond Hugging Face and magnitude.dev. The service's tracing goes to `127.0.0.1:27686`.

## Steps
- [ ] **Install, pinned and isolated.**
  - Download the CLI tarball for the latest release (`magnitude-cli-linux-x64-gnu.tar.gz` from `gh release view @magnitudedev/cli@<ver> --repo magnitudedev/magnitude`). Check its sha256 against the release asset digest. Install in user scope, without `curl | sh`, or read the script first.
  - `~/.magnitude/config.json`: `autoDownloadUpdates: false`, `pinnedVersion: <ver>`, network off, `modelsDirectory` on the NVMe.
  - Record the version, the sha256, and every file and folder it creates.
- [ ] **Hardware probe:** `magnitude hardware` must show the R9700 as the chosen GPU, not the iGPU. Record its output. Watch the network during install, first start and the first model load (`ss -tnp`, or a `tcpdump` summary); record the hosts.
- [ ] **Qwen3.8 27B, the existing GGUF in place** (`models/unsloth/Qwen3.8-27B-GGUF/…UD-Q4_K_M.gguf`):
  - Record the context, KV type and drafter Magnitude picks.
  - Smoke 7/7 (`tools/smoke_check.py` against `http://127.0.0.1:10100/inference/v1`).
  - AFK per step with `benchmarks/2026-12-10-ram-helper/contention.py` (20K warm prefix, 5 × +3K / 500 out), with the drafter and with `None`.
  - Compare with llama.cpp at 128K f16: 21.4 s (Scenario B) / 21.6 s (Scenario E, q8_0 256K).
- [ ] **Large MoE with experts in RAM:** Ornith-1.5-122B UD-Q4_K_XL, so the comparison with Scenario C is like for like.
  - Re-download the same revision (`unsloth/Ornith-1.5-122B-GGUF@745bd742`) and check its sha256 against MANIFEST.
  - Record the VRAM/RAM/SSD split Magnitude chooses.
  - AFK per step vs C's 41.5 s, and decode / prompt t/s vs C's 17.7 / 537.
  - Keep RSS + cache ≤ 96 GiB, or record by how much it goes over.
  - Optional, only if Magnitude lists it as runnable and the licence is acceptable: Qwen3.8-Flash-Next (C's runner-up).
- [ ] **Quality, only if a speed check is clearly better:** the ticket 06 task 3x through OpenCode (Magnitude's OpenCode config in a separate config, not the default), with suite pass, mutation catch, test strength and report accuracy, vs the 2026-12-09 Qwen3.8 runs.
- [ ] **Stability:** one 30-minute AFK-style loop on the winning setup. Count errors, automatic context or quant changes, unloads, and memory growth.

## Gate
- **Keep (as a follow-up ticket, not here)** only if all of these hold:
  - (a) AFK per step is clearly faster than llama.cpp: ≥ 20% below 21.4 s for Qwen3.8, or a large MoE at ≤ 1.2x Qwen3.8's step with quality not worse.
  - (b) It runs pinned, with no self-update.
  - (c) It ran on the R9700 with memory inside the RAM budget.
  - (d) No unexplained network traffic.
- **Otherwise reject:**
  - Uninstall (CLI, `~/.magnitude/`, any desktop entry).
  - Delete the Ornith GGUF again (MANIFEST).
  - Record the decisive number in GATE.md.

## Done when
- [ ] `benchmarks/<date>-magnitude/GATE.md` with keep or reject, the version and its sha256, the numbers above next to the llama.cpp baselines, and how each conflict in the table was handled.
- [ ] Rejected: nothing installed, running or downloaded remains (or MANIFEST lists it as kept, with a reason). Kept: a follow-up ticket for running it under the setup's rules.
- [ ] Run log entry.
