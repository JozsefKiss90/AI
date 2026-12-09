# 07: Second coder profile (Qwen3.8 27B dense) alongside local-coder

Spec: `artifacts/local-model-setup/SPEC.md` · Roadmap: `artifacts/ts-qwen-roadmap/PLAN.md` D4 ("Qwen3.8-27B as the second profile for the ceiling check")

**What to build:** Admit Qwen3.8 27B (dense, Apache-2.0, released 2026-08) as a second ModelProfile, `local-qwen38`. It does not replace `local-coder`: the two are compared on the ticket 06 task before any default changes. The two models cannot share the 32 GB card, so the new service must stop `llama-coder` when it starts. Text only: the vision projector (mmproj) is not downloaded.

Why this model: llmrun ranks it #2 of the 36 models that fit 24 GB (composite 120.6), it fits Q4_K_M with room for a long context, and llama.cpp b13070 already supports its architecture (`qwen35`, which mixes linear and full attention). Rejected for now: Qwen4 35B A3B. At Q4_0 it leaves 2.6 GB free, which is under the 4 GB reserve; it has no published scores; and runtime support for its architecture is new.

**Blocked by:** 06 OpenCode qualification

**Status:** done (gate: `benchmarks/2026-12-09-local-qwen38/GATE.md`). Follow-up: compare quality with local-coder on the ticket 06 task.

- [x] GGUF from unsloth (no official Qwen GGUF repo) pinned to a revision; sha256 matches the HF LFS digest; manifest row added
- [x] KV sizing from the upstream config: 16 full-attention layers x 4 KV heads x 256 dim x 2 (K,V) x 2 bytes = 65536 B/token; the 48 linear-attention layers hold a fixed state
- [x] Server loads with full offload on Vulkan0 at the chosen context; launcher VRAM budget passes; no GTT spill
- [x] Smoke checks pass, including 5 multi-turn tool-call rounds
- [x] Peak VRAM measured during a long-context request leaves the 4 GB reserve; the figure is recorded
- [x] `llama-bench` pp2048, pp8192, tg256 saved
- [x] `local-qwen38` profile written (path, sha256, runtime build, context and why, peak VRAM, bench, tested limits)
- [x] `llama-qwen38` user unit on port 8081 with `Conflicts=llama-coder.service`; starting either one stops the other
- [x] OpenCode model `local-qwen38/qwen38-27b` added; `local-coder` stays the default
- [x] A short OpenCode run against the new model works end to end
- [x] Evidence under `benchmarks/2026-12-09-local-qwen38/`
