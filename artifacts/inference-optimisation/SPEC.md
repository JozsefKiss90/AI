# Spec: Inference optimisation for the token-efficiency programme (speculative decoding, cache behaviour, secondary serving)

Status: draft for the programme's specification-readiness review (2026-12-12). Not yet published to a tracker.
Requirement prefix: **INF**. Programme master spec: roadmap `.scratch/token-optimisation/spec.md` (prefix TOK). Repository allocation: roadmap `docs/adr/0006-token-optimisation-programme-repository-allocation.md`. This repo owns everything the model server decides. It depends on nothing in roadmap or Agentic OS (TOK-ARC-03).
Pinned at authoring: AI `a6883a8`, runtime b13070 (`b40e0def70e2…`), Qwen3.8-27B UD-Q4_K_M `1bce504d…c529`.

## Problem Statement

Generation is the slow side of the qualified Qwen3.8 service:

| Context depth | Decode | Prefill |
|---|---|---|
| ~20K | 29.1 t/s | 830 t/s |
| 118K | 22.9 t/s | 707 t/s |

(Source: ram-helper and ram-kv GATEs, `long-context.json`.) The token-efficiency programme can cut tokens, but it cannot make each generated token cheaper. Speculative decoding can, and it was never tested here.

Two facts make it worth testing now:

1. The pinned b13070 `llama-server` exposes `--spec-type` with `draft-mtp`, `ngram-simple`, `ngram-map-k`, `ngram-map-k4v`, `ngram-mod`, `ngram-cache`, several draft-model types, and the `--spec-draft-*` family.
2. The Qwen3.8 GGUF already contains a multi-token-prediction head (`qwen35.nextn_predict_layers`, `blk.64.nextn.*`). The server currently logs it as "unused tensor … ignoring".

The risk is architectural. `qwen35` has 48 linear-attention (recurrent-state) layers of 64. Rejecting draft tokens needs a state rollback, which ordinary attention gets for free from the KV cache but recurrent layers do not. Whether b13070 handles this on Vulkan is unknown.

The programme also needs from this repo:

- machine-readable server-side token data (the roadmap `/ledger` command currently calls `tools/token-ledger.py` by a hard-coded path);
- secondary-model serving profiles for its delegation experiment (Profile J).

## Solution

This repo runs its own, independent track:

1. Give `token-ledger.py` a versioned JSON output.
2. Probe speculative-decoding compatibility on **test units only**.
3. Measure E9a.0–E9a.4 with recorded prompts at representative depths.
4. Hand the winning test profile to roadmap for the end-to-end Jarvis run E9b.

The production profile `profiles/local-qwen38.env` and the `llama-qwen38` unit are not changed before a KEEP. If one is changed after a KEEP, that happens through the usual ticket, run-log entry and rollback.

Secondary serving profiles for Profile J are defined here as test units, started and stopped per run.

## User Stories

1. As the workstation owner, I want speculative decoding tested on a separate test unit, so that the qualified production profile never changes before evidence exists.
2. As the workstation owner, I want the native MTP head tried before any separate draft model, so that no extra weights are downloaded unless the built-in route fails.
3. As the workstation owner, I want greedy outputs checked for token identity against the baseline, so that a "faster" mode that changes answers is caught.
4. As the workstation owner, I want speedups reported per context-depth bucket, so that a gain at 2K context is not mistaken for a gain at 60K.
5. As the programme, I want `token-ledger.py --json` with a versioned format, so that roadmap's run recorder consumes it through a contract instead of a path.
6. As the programme, I want secondary-model test units with measured contention, so that the delegation experiment uses real numbers.
7. As the workstation owner, I want E9a to run only while the GPU is otherwise idle, so that it never competes with a Jarvis run.

## Requirements

| ID | Requirement |
|---|---|
| INF-10 | `tools/token-ledger.py --json` emits one object per request: `ledger_format` (version), `time`, `service`, `session` (when known), `prompt_total`, `evaluated`, `reused`, `prefill_s`, `generated`, `decode_tps`, `decode_s`, and, when speculative decoding is active, `draft_n`, `draft_accepted`. It is add-only and has tests in `tools/tests/`. The CSV output is unchanged. |
| INF-11 | Consumers (roadmap agentkit) invoke it through a configured path and record this repo's commit. This repo documents the CLI contract in `tools/README` (or the existing docs). |
| INF-20 | **Compatibility probes (pre-gate for E9a).** On a test unit (`llama-qwen38-spec@.service` or a direct launcher call with a test profile under `profiles/test/`), for each of `draft-mtp`, `ngram-simple`, `ngram-map-k`, `ngram-mod` and `ngram-cache`, record: whether the server starts; whether it reports the mode active; whether `draft-mtp` uses the in-GGUF `nextn` tensors without `-md` (log evidence); `smoke_check.py` 7/7; greedy token identity against the baseline on 20 fixed prompts; and VRAM and RSS deltas. A mode that fails identity or crashes is recorded INCOMPATIBLE, with logs. |
| INF-21 | Probes run only when the production service is stopped (`Conflicts=` respected) and record the device index (the R9700 is now `Vulkan1`). |
| INF-30 | **E9a.0 baseline.** The current serving config on the recorded prompt set at depth buckets 0–16K, 16–48K, 48–96K and > 96K (targets ~8K, ~20K, ~60K, ~118K). Prefill and decode t/s, step latency, VRAM and RSS. Reuses `contention.py` and `needle.py` patterns. 5 repetitions. |
| INF-31 | **E9a.1 native MTP.** `--spec-type draft-mtp`, with `--spec-draft-n-max` ∈ {1, 2, 3} (default 3; also `n-min` and `p-min` as the probes indicate). Metrics: acceptance rate, mean accepted length, effective decode t/s per bucket, prefill t/s (to check it is not degraded), verification overhead (step time minus baseline at equal accepted tokens), VRAM and RSS delta, greedy identity. |
| INF-32 | **E9a.2 n-gram speculation** (cross-request statistics): `ngram-mod` and `ngram-cache` at their defaults, plus one tuned setting each. Same metrics. Hypothesis: gains concentrate on code-editing turns that repeat source text. |
| INF-33 | **E9a.3 prompt-lookup speculation** (matching against the current context): `ngram-simple` and `ngram-map-k` (`size-n` / `size-m` defaults 12 / 48, plus one shorter setting). Same metrics. Hypothesis: gains on edit turns that copy long spans from the prompt. |
| INF-34 | **E9a.4 separate draft model.** Conditional: run only if INF-31…33 all give < 15% effective decode gain at the 16–48K bucket, or are INCOMPATIBLE. Candidates must share the Qwen3.8 tokenizer exactly (vocabulary check before download), with the manifest entry, sha256 and licence recorded. Placement: GPU (VRAM within the 4 GiB reserve rule) or CPU (`--spec-draft-*` threads and affinity). Ticket 08's CPU speeds (8B at 12.7 t/s) mean a CPU draft must be ≤ ~1.5B to plausibly help (HYPOTHESIS). Contention with the target is recorded. |
| INF-35 | **Prompt set.** The primary set is built in this repo: the `contention.py` AFK pattern, `needle.py` depths, and prompts recorded from this repo's own ticket-06 qualification task (an OpenCode run on a throwaway clone), covering planning, code edit, tool-call emission and test-log reading. It is stored as raw evidence outside git, with hashes committed. E9a therefore depends on nothing in roadmap (TOK-ARC-03, AM-3). Prompts recorded during roadmap's E0 may be *added* as a supplementary set, handed over as hashed files; they are never required for an E9a outcome. Greedy (temperature 0) for identity checks; pinned sampling for speed figures. |
| INF-36 | **E9a outcome rules.** KEEP if all hold: (a) greedy token identity 100% on the prompt set; (b) effective decode gain ≥ 15% (median) in the 16–48K bucket, with no bucket slower by > 3%; (c) prefill not degraded by > 5%; (d) memory within the admission policy (RSS + caps ≤ 96 GiB; VRAM reserve); (e) `smoke_check` 7/7; (f) no crash in a 2-hour soak at the AFK step pattern. Otherwise REJECT, INCOMPATIBLE (→ DEFER until a runtime update) or INCONCLUSIVE, using the programme's MET outcome definitions. Thresholds are PROPOSED. |
| INF-37 | E9a runs independently of the Jarvis sequence after spec and ticket approval, only in GPU-exclusive windows. No roadmap run may be in progress (the runner's lock or the operator's confirmation). |
| INF-40 | **Handoff to E9b.** The best KEEP mode becomes `profiles/test/local-qwen38-spec.env` (hash recorded). roadmap runs E9b (the end-to-end Jarvis qualification suite) against it. Production adoption is a separate AI ticket after E9b's KEEP, with a run-log entry and rollback. |
| INF-50 | **Profile J serving (§J).** Test units for secondary models: (a) Qwen3-8B CPU-only (weights deleted in ticket 08 Scenario B cleanup, so a re-download needs a manifest entry); (b) Qwen3-Coder-30B-A3B hybrid with `-ncmoe 48` beside Qwen3.8 (measured in ticket 08). Each with: port, `--cache-ram` cap counted in the RAM budget, thread count and affinity, and a start/stop helper. No unit is enabled at boot. |
| INF-51 | **Thread pinning test (for roadmap RES-I-12).** A test profile variant of Qwen3.8 with explicit `--threads` and CPU affinity, measured against the default (16 threads, unpinned) at the AFK step pattern. Production is unchanged unless a later ticket adopts it. |
| INF-60 | **Cache behaviour.** No new cache experiment (ticket 08 A stands). E9a reports the prompt-cache hit behaviour (`reused`) per mode, because a speculative mode might affect checkpoint reuse on linear-attention layers. |

## Implementation Decisions

- **Test units, not profile edits.** All E9 and J work uses `profiles/test/*.env` and test units with `Conflicts=` to the production units. The launcher's memory-flag refusal (exit 2) and VRAM budget check (exit 4) still apply. If the launcher needs to pass `--spec-*` flags, that is an additive change to `tools/llama-launch.sh` (profile keys `SPEC_TYPE`, `SPEC_DRAFT_N_MAX` and so on), with tests, and is absent from the production profile.
- **MTP first.** It needs no new weights and no tokenizer check, and it is the mode the model was trained for.
- **Identity as the correctness gate.** For greedy decoding, speculative decoding must be lossless. Any mismatch is a defect, not noise.
- **Depth-bucketed reporting**, matching the programme's MET-STA-05.
- **Evidence** goes in `benchmarks/YYYY-MM-DD-spec-<mode>/` with GATE.md (verdict, criterion/evidence table, caveats, files). The repository is public: committed evidence is limited to GATE, summary JSON and hashes. Raw prompts and logs stay out of git.

## Testing Decisions

- `tools/tests/` covers `--json` (format, add-only fields, CSV unchanged) and any launcher profile-key additions (refused on the production profile, passed on test profiles).
- Each mode's probe includes `smoke_check.py` and the 20-prompt greedy identity check.
- The soak test (INF-36f) reuses the AFK step harness.

## Out of Scope

- Changing `profiles/local-qwen38.env`, the `llama-qwen38` unit or the runtime pin before KEEP.
- 256K context (ticket 09 stays deferred).
- Repeating ticket 08 scenarios.
- Magnitude (ticket 10 is separate. If Magnitude is adopted, E9 is rerun on it, because speculative support differs per engine).
- Cloud models of any kind (SPEC.md:102).

## Further Notes

- **Failure modes:** server crash with a speculative mode → INCOMPATIBLE plus a log excerpt; silent output change → caught by identity; VRAM spill to GTT → caught by `llama-health.sh`; RAM breach → refused by the launcher budget check.
- **Rollback:** stop the test unit and delete the test profile. Production is untouched.
- **Resource budget:** a GPU-exclusive window; total RSS + caps ≤ 96 GiB; a draft model on the GPU must keep the 4 GiB VRAM reserve.
- **Upstream:** a KEEP mode becomes a tool-matrix row (speculative decoding / MTP: roadmap OCO-02) and, through roadmap, an Agentic OS evidence link to this repo's GATE file.
- **Open questions:**
  - INF-Q1: Does `draft-mtp` in b13070 support `qwen35`'s recurrent layers on Vulkan? Answered by INF-20.
  - INF-Q2: Which draft-model candidates share the Qwen3.8 tokenizer? Only needed for INF-34.
  - INF-Q3: Should the launcher gain spec profile keys, or should test units call `llama-server` directly? The recommendation is profile keys, for uniform budget checks.

## Proposed tickets (continuing this repo's series)

| Ticket | Requirements | Depends on | Done when |
|---|---|---|---|
| 11 Token-ledger JSON output | INF-10, 11 | — | tests pass; roadmap consumer reads it |
| 12 Speculative-decoding compatibility probes | INF-20, 21 | 11 | GATE per mode: COMPATIBLE or INCOMPATIBLE |
| 13 E9a.0–E9a.3 measurements | INF-30…33, 35, 36, 37, 60 | 12 | GATE with outcome per mode |
| 14 E9a.4 draft model (conditional) | INF-34 | 13 outcome | GATE, or recorded "not triggered" |
| 15 Spec test profile handoff for E9b | INF-40 | 13 or 14 KEEP | test profile hash given to roadmap |
| 16 Secondary serving test units for Profile J | INF-50 | 11 | units start and stop; contention measured |
| 17 Thread-pinning test profile | INF-51 | — | AFK step comparison GATE |

## Definition of Done

- Every E9a mode has a GATE file with an outcome.
- The production profile is unchanged, or changed only by a separate post-E9b ticket.
- INF-10 is consumed by roadmap.
- INF-50 units are available for E10.
