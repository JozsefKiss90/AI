# 03: Smoke-check script plus the Qwen3-8B tracer bullet

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** The whole path working once with a small model: a pinned, hashed Qwen3-8B Q4_K_M GGUF, served by `llama-server` on the R9700, on `127.0.0.1:8080` only, behind an API key, at 8K context, one slot. Also build one reusable smoke-check script that checks the OpenAI-compatible endpoint from outside. Ticket 04 and later reuse the same script for the coder model.

**Blocked by:** 02 Pinned Vulkan runtime on the R9700

**Status:** done (2026-12-08)

- [x] `hf` CLI installed in user scope; model downloaded into the publisher/repo folder layout
- [x] `~/AI/models/MANIFEST.md` exists, with a row for the model: upstream ID, GGUF repo and revision, sha256 (checked against the HF file page), licence, size
- [x] Only GGUF weights downloaded; no pickle files, no `trust_remote_code`
- [x] API key generated in the user config folder with mode 600, outside any repo
- [x] Server started with the explicit R9700 device and full offload; the log shows all layers on the R9700; VRAM in use (read from amdgpu sysfs, as no GPU monitor is installed)
- [x] Smoke-check script passes, against whichever endpoint it is pointed at:
  - plain completion returns content
  - streamed completion arrives as SSE chunks and ends cleanly
  - stop sequence cuts the output
  - a request with one `tools` entry returns `tool_calls` with an ID and arguments that parse as JSON
  - no key or a wrong key → 401
  - over-context request → clean error, and the server still answers the next request
- [x] Server not reachable on any non-loopback address
- [x] Ctrl-C shuts down cleanly and VRAM is freed
- [x] All transcripts saved under a dated `qwen3-8b` benchmark folder
