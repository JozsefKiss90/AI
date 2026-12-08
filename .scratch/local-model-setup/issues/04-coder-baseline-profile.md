# 04: Coder baseline profile (Qwen3-Coder-30B-A3B, 32K context)

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** Admit the working coding model as a recorded, repeatable ModelProfile: Qwen3-Coder-30B-A3B-Instruct Q4_K_M, served the same way as in 03 but at 32K context. This departs on purpose from the spec's 8K default, because OpenCode's system prompt plus tool schemas take about 10K tokens. The model must pass the smoke checks, keep tool calls working across five rounds, fit in VRAM with a reserve, and have a measured performance baseline.

**Blocked by:** 03 Smoke-check script plus the Qwen3-8B tracer bullet

**Status:** ready-for-agent

- [ ] GGUF taken from the official Qwen GGUF repo if one exists, otherwise from unsloth or bartowski pinned to a revision; manifest row added (ID, repo, revision, sha256, licence, size)
- [ ] Server runs at 32K context, KV cache f16, one slot, explicit R9700 device, full offload
- [ ] The smoke-check script from 03 passes against the coder
- [ ] Five multi-turn tool-call rounds, each well-formed (IDs present, arguments parse, tool results accepted)
- [ ] Peak VRAM measured during a long-context request and is ≤ ~28 GB (4 GB reserve); the figure is recorded
- [ ] `llama-bench` at prompt sizes 2048 and 8192, 256 generated tokens; prompt-processing and decode t/s saved
- [ ] `local-coder` profile written: model path, sha256, runtime build, context size, measured peak VRAM, tested limits, and the reason for 32K
- [ ] Fail closed: if the profile's model is missing or won't load, the launch fails and does not fall back to another quantization or the CPU (check by pointing at a missing file)
- [ ] Transcripts and bench output saved under a dated `local-coder` benchmark folder
