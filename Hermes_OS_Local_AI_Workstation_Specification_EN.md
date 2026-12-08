# Hermes OS — Local AI Workstation and Model Serving Specification

Version 1.0 · 1 November 2026 · English architecture input

**Status:** proposed deployment specification, not an amendment to the accepted Hermes OS architecture. Hardware is grounded in the supplier’s final KS 064 20261021 configuration reproduced in the procurement conversation. Model and runtime documentation was checked on 1 November 2026\. No workstation benchmarks have been performed. No repository files or decisions have been changed.

## 1\. Design conclusion

This workstation is well suited to a **single-operator, local-first RAG Factory with one primary GPU inference workload at a time**. Its practical strength is quantized models in the approximately 27–35B total-parameter range, smaller utility models, and substantial CPU/RAM capacity for retrieval, databases, parsing, build tools and verification.

Use **Qwen3-Coder-30B-A3B-Instruct at Q4\_K\_M as the initial coding baseline**; evaluate Qwen3.5-35B-A3B and Qwen3.5-27B as general reasoning, synthesis and document-understanding challengers. These are candidates for a measured workload, not a claim that one is universally best. Run small embedding and reranking models on CPU initially, or schedule GPU ingestion separately. Keep 70B inference as an optional batch lane.

The proposed Hermes OS definition is:

> A locally hosted, model-independent RAG Factory in which Hermes schedules and supervises typed jobs; a repo-local execution harness implements and verifies them using admitted local models; canonical engineering intent, deterministic gates and human approvals govern all persistent changes.

Replacing a hosted model reduces external inference dependence. It does not remove compute limits, tool risk, evaluation requirements or the need for an execution harness.

## 2\. Final ordered hardware

| Component           | Confirmed configuration                                                                                                                                                     | Architectural relevance                                                                                      |
| :------------------ | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------- |
| CPU                 | AMD Ryzen 9 9950X, AM5, 16 cores / 32 threads; supplier part 100-000001277                                                                                                  | Parsing, builds, test runners, CPU retrieval models, databases and limited hybrid inference                  |
| Motherboard         | ASUS ProArt B850-CREATOR WIFI NEO; 90MB1P60-M0EAY0                                                                                                                          | Single-host platform; do not infer future multi-GPU capacity without a separate lane/slot/cooling review     |
| GPU                 | ASUS Turbo AI PRO R9700 32 GB; 90YV0MN0-M0NA00; ASUS model TURBO-AI-PRO-R9700-32G                                                                                           | Main inference accelerator; 32 GB GDDR6 is the principal model-residency constraint \[H1\]                   |
| RAM                 | Two Corsair 64 GB kits, each 2 × 32 GB; CMK64GX5M2D6000Z40                                                                                                                  | **128 GB total, four DIMMs**; dataset/index capacity and offloading                                          |
| RAM operating speed | Kits rated 6000 MT/s; actual stable four-DIMM setting to be documented at delivery                                                                                          | Do not treat 6000 MT/s as delivered or guaranteed; measure CPU-memory bandwidth                              |
| SSD                 | Samsung 9100 PRO 2 TB; MZ-VAP2T0BW                                                                                                                                          | Model files, repositories, source documents, vector indexes, container layers and artifacts share one device |
| CPU cooling         | be quiet\! Silent Loop 3 240 mm; BW024                                                                                                                                      | Sustained CPU operation must be verified under the supplied test protocol                                    |
| Case                | Corsair 3200D RS TG, black; CC-9011334-WW                                                                                                                                   | Physical airflow and serviceability                                                                          |
| Additional fan      | Arctic P12 Slim PWM PST; ACFAN00187A                                                                                                                                        | Confirm installed placement in the delivery record                                                           |
| PSU                 | be quiet\! Power Zone 2, 1200 W, 80 PLUS Platinum; BP030EU                                                                                                                  | Power capacity; 1200 W is a PSU rating, not an estimate of operating consumption                             |
| Delivery OS         | Windows 11 Pro HU demo, installed and configured                                                                                                                            | Do not assume an activated perpetual Windows licence; Linux installation remains the owner’s task            |
| Warranty            | Three years for full configuration and all components; supplier explicitly accepts 24-hour operation, repeated multi-hour CPU/GPU workloads and later owner-installed Linux | Preserve written confirmation; warranty is not a measured uptime guarantee                                   |

Supplier services include assembly, BIOS update/configuration, Windows/driver updates, functional and stress tests with a report, Budapest delivery, power-restoration startup configuration and stable RAM-setting documentation. Annual in-shop maintenance and three months’ telephone advice are included. On-site attendance is separately chargeable under the supplier’s conditions.

Purchase value: HUF 2,200,000 net / HUF 2,794,000 gross. Keyboard and mouse are excluded.

## 3\. Hardware capacity classes

| Resource class | Suitable work | Constraint to encode in Hermes OS |
| :---- | :---- | :---- |
| GPU-resident interactive | One quantized coding or general model; short-to-medium Context Packs | Admit using total VRAM demand, not model filename size alone |
| Small-model service | Classification, metadata extraction, routing suggestions, short summaries | Validate schema and semantics; deterministic routing should precede model routing |
| CPU/RAM infrastructure | Neo4j projection, Qdrant, Postgres, Phoenix, BM25, AST indexing, source parsing, builds/tests | Limit process/thread concurrency; services and model offloading compete for RAM and bandwidth |
| Hybrid CPU/GPU batch | Quantized 70B review and synthesis experiments | Explicit batch queue; no interactive latency promise |
| Storage | A curated model collection and modest local corpora | Retention policy, free-space admission gate and external backup required |
| Training | Small adapter/QLoRA experiments after backend validation | Not the production baseline; no full 27–70B training/fine-tuning claim |

There is no unified 160 GB model memory pool. System RAM and GPU VRAM are distinct; offloading changes latency and bandwidth behavior. Sparse MoE activation reduces computation per token, but normally **all experts’ weights still require storage/residency somewhere**. A 30B-A3B model is not a 3B-memory model.

## 4\. Model catalogue and intended roles

The following is a deliberately bounded candidate set, not an exhaustive ranking of every model available in late 2026\. Primary model IDs identify upstream weights. GGUF files may come from separate quantization publishers: their revision, licence, provenance and SHA-256 must be recorded independently.

**Weight-memory bands below are engineering estimates in GiB for typical quantizations, excluding KV/recurrent state, execution buffers, vision projectors and driver/display memory.** Exact artifact sizes and measured peak allocations govern admission. Q4\_K\_M is a mixed quantization, not exactly four bits for every parameter.

| Upstream model ID | Suggested starting format | Approx. weights only | Intended role | Suitability on this workstation |
| :---- | :---- | ----: | :---- | :---- |
| `Qwen/Qwen3-Coder-30B-A3B-Instruct` \[M1\] | GGUF Q4\_K\_M; compare Q5\_K\_M only after profiling | 17–20 GiB at Q4 | Repo implementation, bounded refactoring, test-writing, code explanation | **Initial coding baseline.** Full GPU weight residency is a realistic target at bounded context |
| `Qwen/Qwen3.5-35B-A3B` \[M2\] | GGUF Q4\_K\_M with a verified compatible backend | 20–24 GiB | General synthesis, planning drafts, ontology proposals; optional vision | Strong hardware-fit challenger; less spare VRAM, and hybrid-state/backend behavior needs measurement |
| `Qwen/Qwen3.5-27B` \[M3\] | GGUF Q4\_K\_M; test Q5 separately | 16–19 GiB at Q4 | General reasoning, evidence synthesis, review drafts and document understanding | GPU-resident alternative; dense compute can be slower than sparse models despite fewer total parameters |
| `Qwen/Qwen3.5-4B` \[M4\] | Q4 or Q8 according to quality tests | 3–5 GiB | Extraction, classification, short summaries, low-complexity utility jobs | Small-model candidate; CPU or separately scheduled GPU service |
| `Qwen/Qwen3-8B` \[M5\] | GGUF Q4\_K\_M or Q8\_0 | 5–9 GiB | Alternative utility model and compatibility baseline | Comfortable GPU fit; CPU responsiveness must be measured |
| `deepseek-ai/DeepSeek-R1-Distill-Qwen-32B` \[M6\] | GGUF Q4\_K\_M | 18–21 GiB | Bounded analytical reasoning and comparison experiments | Local specialist; enforce reasoning/output limits; do not assume reliable tool calling |
| `google/gemma-3-27b-it` \[M7\] | Compatible Q4 GGUF plus projector for vision | 16–19 GiB, excluding projector | Multilingual synthesis and vision/document experiments | Optional alternative, not the initial coding engine; validate instruction and tool behavior separately |
| `meta-llama/Llama-3.3-70B-Instruct` \[M8\] | GGUF Q4\_K\_M, partial GPU offload | 40–44 GiB | Occasional batch review/synthesis | Fits within system capacity with offloading, **not entirely in 32 GB VRAM**; not the default agent worker |
| `Qwen/Qwen3-Embedding-0.6B` \[M9\] | Supported Sentence Transformers/Transformers precision, initially CPU | About 1.2 GiB at 16-bit weights | Multilingual and code/document dense retrieval | Good initial RAG candidate; record dimensions, prompts, pooling, normalization and revision |
| `Qwen/Qwen3-Reranker-0.6B` \[M10\] | Official scoring implementation, initially CPU | About 1.2 GiB at 16-bit weights | Rerank a bounded shortlist after retrieval | Good initial candidate; pairwise ranking/scoring, not generation or embedding |

The coder has 30.5B total parameters and 3.3B activated parameters and is non-thinking \[M1\]. Qwen3.5 adds hybrid attention/state architecture and multimodal capability \[M2–M4\]; do not reuse a conventional Transformer KV estimate blindly. For vision, the exact quantized package must supply compatible visual components, and image resolution/page count must be budgeted.

**Avoid ambiguous names:** “Qwen-3-Coder-32B” is not the exact 30B-A3B ID above. DeepSeek-R1-Distill-Qwen-32B is a distilled model, not full DeepSeek-R1. The full DeepSeek-R1 model is far beyond this machine’s intended resident capacity \[M11\]. Qwen3-Coder-Next has 80B total parameters despite its small active count; it belongs in an experimental offload evaluation, not the initial 32 GB GPU-resident tier \[M12\].

The Qwen cards above use Apache-2.0; the DeepSeek distill card uses MIT; Gemma and Llama have their own licence terms \[M1–M10\]. Retain the actual licence with each pinned deployment artifact rather than treating all open-weight models as identically licensed.

## 5\. Residency, context and concurrency

Admit a job only if:

`resident weights + KV/recurrent state + compute buffers + optional visual state + other GPU allocations + reserve <= measured available VRAM`

Start with **8,192 total context tokens**, including system instructions, tool schemas, retrieved content, conversation history and generated output. Profile 16,384 next; enable 32,768 only for an explicitly tested profile. A model’s advertised 128K/256K context is not a workstation-level service guarantee. Token truncation must be explicit: prune/retrieve/compact with provenance or refuse, rather than silently discarding acceptance criteria.

For conventional attention, KV memory grows roughly with layers × KV heads × head dimension × cached tokens × bytes × two (K and V). Concurrent request slots increase state demand. Hybrid architectures require their own measured state accounting.

| Serving mode | Proposed starting policy |
| :---- | :---- |
| Coding | Coder Q4, one generation request, 8K total context, CPU retrieval services |
| General analysis | Unload coder; load admitted 27B/35B profile; one request |
| Utility batch | Small model; short contexts; bounded CPU or GPU batches |
| Ingestion | Pause large-model GPU work if GPU embedding/OCR is enabled; batch ingestion |
| 70B batch | Unload other generators; reserve host RAM and GPU state; profile offload explicitly |

For the primary Q4 coder, an initial planning envelope is 17–20 GiB weights, 3–6 GiB state/buffers and 4–6 GiB reserve/other allocations. **The upper ends do not all fit together**: the scheduler must use measured per-profile peaks. This is a sizing illustration, not an allocation guarantee.

Do not keep the 30B coder and another 27–35B generator resident together by default. A small utility model may coexist only after combined-load testing. Multiple personas can reuse one model sequentially. Their logical separation does not create independent GPUs, independent model judgment or independent security boundaries.

## 6\. Operating system and serving stack

**Preferred final deployment:** a currently AMD-supported native Linux distribution/version, selected from the Radeon compatibility matrix, with a pinned working GPU driver and inference runtime. Ubuntu LTS is the initial candidate. Keep the installed Windows environment if useful; installation and partitioning are separate implementation work.

**Practical Windows-first transition:** host the inference server natively on Windows using a validated llama.cpp Vulkan or HIP/ROCm build; keep the existing Hermes/Compose environment in WSL2. Configure the host-to-WSL endpoint explicitly and test connectivity, binding, firewall rules and authentication. `127.0.0.1` is not universally the Windows-host address from every WSL network mode. Treat WSL GPU compute as a separate supported tuple, not an automatic consequence of Linux support \[R1–R3\].

AMD documents llama.cpp routes for Linux and Windows, including runtime-bundled community builds \[R1\]. Compatibility depends on **GPU \+ OS \+ driver \+ backend \+ runtime build \+ model architecture \+ quantization**. Generic Hugging Face snippets that say `pip install vllm` or `--gpus all` are not a validated R9700 deployment recipe.

| Layer | Initial proposal | Qualification |
| :---- | :---- | :---- |
| Inference | Pinned llama.cpp `llama-server`, GGUF, single model worker | Test HIP/ROCm and Vulkan on the delivered machine; select on stability and measured workload |
| Client protocol | Local OpenAI-compatible chat interface | API compatibility does not prove identical tool/schema/cancellation semantics \[R4\] |
| Execution harness | OpenCode as the first local-model worker candidate | Officially supports llama-server/custom OpenAI-compatible providers \[R5\]; full Hermes contract still requires adapter tests |
| Controller | Existing Hermes role behind a model/provider adapter | Verify the actual installed Hermes revision supports required local endpoint behavior; not inspected in this review |
| RAG services | Existing Neo4j/Qdrant/Postgres/Phoenix stack | CPU/RAM hosted; bounded storage; preserve canonical/derived distinctions |
| Embedding/ranking | CPU service using the official model preprocessing/scoring | Benchmark against BM25 and project golden questions before selection |
| Advanced serving | vLLM/SGLang later if exact Radeon/backend/model combination is verified | Not a prerequisite for v1 or a promised drop-in deployment |

Start with one inference runtime and a small provider adapter. Add a routing proxy only when justified by measured operational needs. Avoid allowing multiple apps to auto-load large models independently.

## 7\. Hermes OS adaptation

Repository reviewed: `JozsefKiss90/hermes-os`, `master` tree snapshot **2883c4f133e4aa6ded99f09e8c8a40656914ea0b**. It is a governance/design repository, not the running system. This review does not establish the implementation status of the companion repositories.

### 7.1 Preserve the existing boundaries

Keep the RAG Factory v1 mission, Hermes controller/worker split, canonical dev\_graph intent versus CodeGraph-derived reality, admissibility-checked Context Packs, Job Envelopes, Artifact Vault, independent evaluation repository, mutation-through-PR rule and human approval gates \[G1–G5\].

Replace the vendor-specific worker concept with a **Repo Execution Harness**. The local model supplies inference; the harness supplies tool iteration, file operations, shell execution, patch application, retries, checkpointing and verification. An HTTP model server supplies none of those governance guarantees by itself.

### 7.2 Proposed control flow

```mermaid
flowchart TD
    O["Operator or approved schedule"] --> H["Hermes: admit typed job"]
    H --> C["Assemble admissible Context Pack"]
    D["dev_graph intent and code truth"] --> C
    C --> Q["Resource admission and queue"]
    Q --> E["Repo Execution Harness"]
    E --> M["One admitted local model"]
    M --> E
    E --> T["Scoped tools in worktree"]
    T --> E
    E --> V["Independent harness gates"]
    V -->|"failure"| F["Bounded retry or Open Decision"]
    F --> H
    V -->|"pass"| A["Artifacts and reviewable PR"]
    A --> R["Human approval"]
    R --> W["Merge or governed writeback"]
```

&nbsp;

This diagram is a proposed architecture, not a claim that these components already exist. The queue is an admission boundary; it need not introduce LangGraph, which ADR-0001 currently excludes from v1.

### 7.3 Persona routing proposal

| Existing persona | Local model role | Boundary |
| :---- | :---- | :---- |
| Hephaestus | Qwen3-Coder-30B-A3B baseline | Implements a bounded job in a worktree; cannot modify its grader |
| Athena | Qwen3.5-27B/35B analysis profile; distill comparison if useful | Architecture proposals; human retains final approval |
| Hermes | Deterministic dispatch first; admitted general/small model for interpretation | No implementation or implicit authority escalation |
| Mercury | Scripts first; small model for bounded text tasks | Schedules require approval and cannot recursively expand |
| Themis | Deterministic gates plus local review assistance | A model’s approval never replaces the gates |
| Mnemosyne | Small/general model for read-only curation drafts | Produces reviewed memory/skill proposals, no silent writeback |

Retain personas as routing rows, consistent with ADR-0015. A second prompt using the same weights is not an independent assessor. Use held-out fixtures, deterministic checks and human review; use different model families when useful, without claiming statistical independence.

### 7.4 Contracts to add

**ModelProfile:** upstream ID/revision, quantizer and artifact hash, licence, runtime/build/backend, driver tuple, tokenizer/chat-template hash, reasoning settings, tested context/output limits, peak VRAM/host RAM, allowed job classes, tool/schema/streaming/cancellation test results and evaluation version.

**Job Envelope extension:** retain existing fields and add profile ID, execution-harness version, Context Pack hash, repo/base commit, maximum input/output tokens, tool-call and retry ceilings, wall-clock timeout, queue deadline, CPU/RAM/VRAM reservation, local-only/cloud permission, cancellation behavior, artifact destination and resumability rules.

**Run record:** record actual model/profile and hashes, queue/load/prefill/decode/tool durations, tokens, peak memory, CPU/GPU utilization where available, tool outcomes, gate results, changed files, termination reason and PR/artifact links. Keep private prompts/session history local under the existing privacy policy.

For local jobs, replace “zero API cost means unbounded work” with explicit GPU-seconds, time, tokens, tool-call and storage limits. An optional electricity estimate is useful only if based on measured energy; GPU power sampling alone is not whole-system energy. Preserve existing monetary ceilings for any separately approved hosted inference.

**Fail closed:** unavailable profile, backend error or exceeded resource limit means queue/refuse/pause and notify. No silent switch to another quantization, lower context, CPU offload or cloud provider. Any allowed fallback must be declared and separately qualified.

### 7.5 Required decision revisions

| Existing authority | Proposed revision |
| :---- | :---- |
| README, CONTEXT, PDR-001 | Model-independent mission wording and Repo Execution Harness vocabulary; keep v1 scope |
| ADR-0001 | Generalize Claude-specific CLI/headless transport to a worker contract; preserve typed dispatch and worktree → PR |
| ADR-0005 | Reimplement denylist/lint/stop-log enforcement outside Claude-only hooks; preserve skill approval policy |
| ADR-0007 | Replace Anthropic-only/API-billing assumptions with admitted local profiles and dual resource/monetary budgets |
| ADR-0008 | Add local-model qualification evidence without weakening eight harnesses or promotion requirements |
| ADR-0009 | Record Windows/WSL versus Linux deployment, storage paths, recovery and model artifact policy; reconsider vendor-specific template name |
| ADR-0015 / ADR-0017 | Update persona routing and provider/harness reach entries; retain one controller and bounded permissions |
| ADR-0021 | Preserve “config-soft, check-verified” Neo4j wording; reconsider mediation if unattended graph-query trigger applies |
| Tool coverage matrix and roadmap | Map every Claude-specific capability to tested replacement, explicit gap or retirement; revise Wave 3 command design |

Use new superseding ADRs rather than rewriting accepted history silently. Proposed neutral command: `hermes worker spawn ... --profile local-coder`; this is a design proposal, not an existing command. Keep any Claude path as an optional legacy adapter only if explicitly wanted.

## 8\. Initial resource budgets

These are configuration proposals for validation, not observed allocations.

| Resource | Starting allocation/policy |
| :---- | :---- |
| Host RAM | Plan 12–16 GiB for OS/controller; 16–24 GiB for database/observability stack; 8–16 GiB for parsing/build/test jobs; retain at least 16 GiB headroom |
| Large offload lane | Exclusive batch reservation; calculate model, cache and infrastructure together; do not assume all remaining RAM is free |
| CPU | Start heavy preprocessing/build workers at 8–12 physical-core equivalents combined; benchmark, preserving service responsiveness |
| GPU | One primary generation worker; explicit request concurrency 1; additional workloads only after combined profiling |
| Context | 8K initial total window; 16K/32K are separately admitted profiles |
| Agent loop | Initial proposal: at most 20 tool calls, 2 repair attempts and 15 minutes per implementation job; extend only through explicit policy |
| Disk | Initial logical budgets: models 250 GB, sources/indexes 300 GB, artifacts/logs 100 GB; adjust with observed corpus growth |
| Free storage | Keep at least 20% free; stop ingestion/model downloads before exhausting space; account for container/WSL virtual-disk growth |

The 2 TB SSD is adequate for an initial curated deployment, but it is not a backup. Keep recoverable source manifests and state backups on a separate device/location under the existing privacy rules. Pin model artifacts or verified redownload instructions; do not routinely commit multi-GB weights to the governance repository.

## 9\. Qualification and release gates

Hardware delivery testing and Hermes OS software qualification are separate. The supplier was not asked to install models or benchmark them.

1. **Inventory and stability:** verify exact components, 128 GB visibility, actual RAM settings, GPU VRAM, SSD health, BIOS, supplier stress-test report and sustained temperatures. Document the installed driver/runtime versions.  
2. **Inference compatibility:** load one pinned Q4 coder; verify accelerator offload in logs, token streaming, stop behavior, context overflow, repeated requests and clean shutdown. Repeat for each model architecture/backend admitted.  
3. **Performance matrix:** test 2K/8K/16K inputs with fixed outputs, cold/warm runs, prompt processing and decode separately; log time to first token, end-to-end p50/p95, model load/switch time, peak VRAM/RAM and CPU contention. Test 32K and request concurrency 2 only after the initial profile passes.  
4. **Tool protocol:** verify tool-call IDs, argument validation, tool-result round trips, multi-turn recovery, malformed/unknown tools, refusal, JSON schemas, reasoning separation and streaming parsing. Successful chat does not qualify an agent worker.  
5. **Worker isolation:** attempt forbidden-path writes, grader edits, unauthorized network access and protected-branch pushes. Run code in bounded worktrees/containers; a worktree alone is not a security sandbox. Verify cancellation terminates child tools and keeps partial artifacts.  
6. **Task quality:** use real small coding jobs and held-out regressions; score correct patches, tests, unjustified changes, fabricated evidence and operator intervention. Use the project’s ≥30-question retrieval/answer golden set rule and BM25 comparison. Include Hungarian/English and code retrieval if required.  
7. **Failure recovery:** test OOM, driver/server restart, host reboot, stale jobs, duplicate dispatch prevention and interrupted artifact publication. Model restart must not replay already completed external actions.  
8. **Promotion:** retain the existing ≥10 consecutive clean-run requirement and signed promotion ADR. Local hosting alone does not authorize unattended L3 or multiple Hermes agents.

Suggested initial acceptance targets are ≥95% valid schema/tool protocol outcomes on a named fixture suite, zero forbidden operations in boundary tests, and completion of a named coding/RAG task set within its envelope. These are proposed policy thresholds, not measured model scores. Record task correctness separately from syntactic validity. Architecture/security decisions stay human-approved.

No tokens-per-second promise is made. Before benchmarks, any claim of “ultrafast”, Claude-equivalent coding, production 256K context or unrestricted parallel agents would exceed the available evidence.

## 10\. Decisions to settle before implementation

- Select Windows-native inference \+ WSL2 control plane for transition, or native Linux for the final host; pin the working supported tuple after testing.  
- Admit the coder baseline, one general challenger and the two small retrieval models first; avoid a large speculative model collection.  
- Decide whether operation is strictly local-only or whether explicitly approved external inference can ever occur. Default proposal: **local-only, no automatic cloud fallback**.  
- Select and test the Repo Execution Harness adapter; OpenCode is a candidate, not yet a verified substitute for all Claude Code behaviors.  
- Confirm the desired autonomy remains the repository’s L1–L2 v1 boundary. Any expansion is a separate architecture decision.  
- Resolve or carry forward existing Open Decisions, especially the operator GO/NO-GO for memory behavior and the documented stale-green canary freshness gap. A provider change does not fix those issues \[G6\].

## 11\. Sources and evidence limits

Hardware source: supplier’s final KS 064 20261021 summary reproduced in the procurement conversation, including exact PSU/case and four-DIMM RAM configuration. This is the ordered specification, not a physical inspection.

Repository sources below were read through the authenticated GitHub connection. Links pin the reviewed snapshot; repository access may be required.

- [G1 — README and v1 mission](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/README.md)  
- [G2 — PDR-001](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/docs/PDR-001-claude-assisted-hermes-os.md)  
- [G3 — ADR-0001 worker boundary](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/docs/adr/0001-hermes-claude-code-responsibility-boundary.md)  
- [G4 — ADR-0007 routing/budgets](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/docs/adr/0007-model-routing-and-cost-control-policy.md)  
- [G5 — ADR-0008 qualification/promotion](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/docs/adr/0008-reliability-harness-and-promotion-gates.md)  
- [G6 — Open Decisions](https://github.com/JozsefKiss90/hermes-os/blob/2883c4f133e4aa6ded99f09e8c8a40656914ea0b/docs/open-decisions.md)  
- Additional repository evidence: CONTEXT.md, docs/roadmap.md, CLAUDE.md and ADR-0005, 0009, 0015, 0017 and 0021 at the same snapshot.

Primary technical sources, checked 1 November 2026:

- [H1 — ASUS R9700 technical specification](https://www.asus.com/motherboards-components/graphics-cards/turbo/turbo-ai-pro-r9700-32g/techspec/)  
- [R1 — AMD llama.cpp deployment guidance](https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/inference/llamacpp.html)  
- [R2 — AMD native Linux support matrix](https://rocmdocs.amd.com/projects/radeon/en/latest/docs/compatibility/native_linux/native_linux_compatibility.html)  
- [R3 — AMD versioned WSL support matrix](https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/wsl/wsl_compatibility.html) — evidence that WSL has a distinct matrix, not a recommendation to install that older version.  
- [R4 — llama-server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)  
- [R5 — OpenCode provider documentation](https://opencode.ai/docs/providers/)  
- [M1 — Qwen3-Coder-30B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct)  
- [M2 — Qwen3.5-35B-A3B](https://huggingface.co/Qwen/Qwen3.5-35B-A3B)  
- [M3 — Qwen3.5-27B](https://huggingface.co/Qwen/Qwen3.5-27B)  
- [M4 — Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)  
- [M5 — Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B)  
- [M6 — DeepSeek-R1-Distill-Qwen-32B](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-32B)  
- [M7 — Gemma 3 27B IT](https://huggingface.co/google/gemma-3-27b-it)  
- [M8 — Llama 3.3 70B Instruct](https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct)  
- [M9 — Qwen3 Embedding 0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)  
- [M10 — Qwen3 Reranker 0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B)  
- [M11 — Full DeepSeek-R1](https://huggingface.co/deepseek-ai/DeepSeek-R1)  
- [M12 — Qwen3-Coder-Next](https://huggingface.co/Qwen/Qwen3-Coder-Next)

All memory budgets, model-role assignments, scheduling policies, deployment preferences and thresholds are engineering proposals derived for this workstation. Model cards establish identity and capabilities; they do not establish measured behavior of a particular quantization on this R9700. The next implementation step is profile qualification and superseding architecture decisions, not assuming that a downloaded model already satisfies the Hermes OS worker contract.