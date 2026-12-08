# Spec: Local coding model (Tier 0B)

Status: draft, not yet published to a tracker. Triage label on publish: `ready-for-agent`.
Source: `PLAN.md` in this folder (2026-12-08), which follows `Hermes_OS_Local_AI_Workstation_Specification_EN.md` §4–§10.

## Problem Statement

I want to integrate the Jarvis prototype into `agentic-os`, but doing all of it with Claude uses up scarce quota. The workstation has a capable GPU (Radeon AI PRO R9700, 32 GB VRAM) that is doing nothing for coding work. No local model runtime is installed, no model weights are downloaded, and OpenCode, which is installed, has no local provider. So I cannot hand routine, well-specified coding issues to a local model. Setting one up carelessly could also break the system: kernel or driver changes, a server exposed on the LAN, unpinned downloads, or an agent writing into the real repo.

## Solution

A single local model server owns the GPU. It is llama.cpp `llama-server` on the Vulkan backend, using a pinned official prebuilt release, so nothing is installed into the kernel. It runs as a user systemd service, listens only on `127.0.0.1` behind an API key, and serves one coding model: Qwen3-Coder-30B-A3B-Instruct Q4_K_M, with a 32K context and concurrency 1. OpenCode connects to it as an OpenAI-compatible provider. The setup is qualified in stages, each with a gate: GPU visibility, then the runtime, then a smoke test with a small model (Qwen3-8B), then the coding baseline with benchmarks, then the service, then OpenCode on a throwaway clone. After that, Claude writes small, precise issue files for the Jarvis integration and the local coder carries them out one at a time. Every artifact is pinned, hashed and recorded, and the whole setup can be rolled back by deleting folders and one unit file.

## User Stories

1. As the workstation owner, I want to confirm that Vulkan sees the R9700 as a discrete GPU with about 32 GB of device-local memory, so that I don't download models onto a broken GPU stack.
2. As the workstation owner, I want the setup to stop if only llvmpipe (software rendering) is visible, so that I never run models on the CPU by accident.
3. As the workstation owner, I want the runtime installed in user space only, with no DKMS, kernel, firmware or ROCm change, so that system stability is not put at risk.
4. As the workstation owner, I want the llama.cpp build number and release checksum recorded, so that I can reproduce the exact runtime later.
5. As the workstation owner, I want several runtime builds side by side behind a `current` pointer, so that I can upgrade or roll back by switching one link.
6. As the workstation owner, I want the server pinned to the R9700 device explicitly, so that it never picks the integrated GPU.
7. As the workstation owner, I want a documented fallback (build from source with the Vulkan flag on) if the prebuilt binary is missing a library, so that one packaging problem does not block the work.
8. As the workstation owner, I want a small smoke-test model downloaded first, so that offload, streaming and tool calls are proven before 18 GB is downloaded.
9. As the workstation owner, I want every model file's sha256, upstream ID, GGUF repo, revision, licence and size recorded in a manifest, so that I know exactly what is running and can check its integrity.
10. As the workstation owner, I want only GGUF weights accepted, never `trust_remote_code` or pickle files, so that a download cannot run code.
11. As the workstation owner, I want the server bound to `127.0.0.1` only, so that nothing on the LAN can reach the model.
12. As the workstation owner, I want an API key stored in a file only I can read, never committed, so that other local processes cannot use the server without the key.
13. As the workstation owner, I want a request without the key rejected with 401, so that I know authentication is really enforced.
14. As the workstation owner, I want the log to show that all layers are offloaded to the R9700 and that VRAM is in use, so that I know inference really runs on the GPU.
15. As an API client, I want plain chat completions on an OpenAI-compatible endpoint, so that standard tools work unchanged.
16. As an API client, I want streaming responses, so that agent harnesses can show progress as tokens arrive.
17. As an API client, I want stop sequences honoured, so that generation ends where the harness expects.
18. As an API client, I want a request with a `tools` entry to return well-formed `tool_calls` with IDs, so that agentic harnesses can drive tools.
19. As an API client, I want a request longer than the context window to fail with a clean error rather than crash the server, so that one oversized prompt does not take the service down.
20. As the workstation owner, I want Ctrl-C or a service stop to shut down cleanly and free VRAM, so that the GPU is left usable.
21. As the workstation owner, I want the coding model served with a 32K context, so that OpenCode's system prompt and tool schemas (roughly 10K tokens) fit alongside real work.
22. As the workstation owner, I want the departure from the spec's 8K context default written down with its reason, so that later readers understand the choice.
23. As the workstation owner, I want peak VRAM measured and kept at or below about 28 GB, so that 4 GB stays in reserve.
24. As the workstation owner, I want prompt-processing and decode speeds measured at 2K and 8K prompts, so that I have a performance baseline for later comparisons (ROCm, other quantizations, other models).
25. As the workstation owner, I want tool calls to keep working across five multi-turn rounds with the coding model, so that I know it can sustain an agent session.
26. As the workstation owner, I want a ModelProfile file for the coder (model path, sha256, build, context size, measured peak VRAM, tested limits), so that the configuration is recorded and repeatable.
27. As the workstation owner, I want the server to fail closed if the profile's model does not load, so that it never quietly falls back to a different quantization or to the CPU.
28. As the workstation owner, I want exactly one model resident with concurrency 1, so that VRAM use is predictable.
29. As the workstation owner, I want the model server to run as a user systemd service that restarts on failure, so that one process owns the model and no app loads its own copy.
30. As the workstation owner, I want to disable the service with one command, so that I can free the GPU when I need it.
31. As an OpenCode user, I want a custom OpenAI-compatible provider pointing at the local endpoint, with the key read from a file or environment variable, so that OpenCode can use the local coder without the key sitting in the config.
32. As an OpenCode user, I want the provider's context limit set to 32768, so that OpenCode trims context correctly.
33. As an OpenCode user, I want `bash` and `edit` to ask for approval at first, so that I can watch the local agent before trusting it.
34. As the workstation owner, I want OpenCode qualified on a throwaway clone of `agentic-os`, so that a misbehaving agent cannot damage the real repo.
35. As the workstation owner, I want the qualification run to show the agent reading files, editing, running `npm test` and reporting back, so that I know it can complete a real coding loop.
36. As the workstation owner, I want proof that the agent did not write outside the clone and did not push, so that the sandboxing rules hold.
37. As the workstation owner, I want benchmark output and smoke-test transcripts saved in a dated folder per profile, so that results can be audited and compared.
38. As the integration lead, I want Claude to spend one short session writing the Jarvis integration as 5–10 small issue files with exact files, acceptance checks and test commands, so that Claude quota goes only to design.
39. As the integration lead, I want the local coder to carry out one issue at a time on a branch or worktree, with tests and the build passing before the next starts, so that mistakes do not pile up.
40. As the integration lead, I want an issue passed up to Claude after two failed repair attempts, so that the local model does not retry in a loop.
41. As the integration lead, I want Claude to review the final PR, so that cross-file design problems the local model misses are caught.
42. As the workstation owner, I want a documented rollback that removes runtimes, models, the service, the OpenCode provider block and `vulkan-tools`, so that the machine can go back to its pre-setup state.
43. As the workstation owner, I want the only sudo use to be installing `vulkan-tools` (plus build deps if the fallback is used), so that privileged changes are kept to a minimum and easy to review.

## Implementation Decisions

- **Runtime**: llama.cpp `llama-server`, Vulkan backend, official prebuilt Ubuntu Vulkan release pinned by build number. ROCm/HIP is not installed in this spec (the user is not in the `render`/`video` groups, and that change is deliberately put off).
- **Host facts this relies on**: Ubuntu 24.04.5, in-kernel `amdgpu`, Mesa RADV 25.2.8 already present, R9700 (gfx1201, 32 GB) plus an iGPU. Native Linux, no WSL.
- **Device selection**: always pass the R9700's runtime device name (found with the server's device list, expected `Vulkan0`) together with full GPU offload.
- **Models**:
  - Smoke test: `Qwen/Qwen3-8B` GGUF, Q4_K_M (~5 GB).
  - Coding baseline: `Qwen/Qwen3-Coder-30B-A3B-Instruct` GGUF, Q4_K_M (~18–19 GB). Use the official Qwen GGUF repo if one exists, otherwise a well-known quantizer (unsloth/bartowski) pinned to a revision.
- **Server contract** (the one seam everything is checked against): an OpenAI-compatible HTTP API on `127.0.0.1:8080`, with `/v1/chat/completions` supporting streaming, stop sequences and tool calls via the Jinja chat template; bearer API key required; one slot; flash attention on.
- **Context**: 8K for the smoke test; 32K for the coder. The 32K choice departs on purpose from spec §5 (8K), because OpenCode's overhead is about 10K tokens. KV cache stays f16. Estimated ≈3 GiB KV plus ≈18.6 GiB weights; the real peak must be measured.
- **ModelProfile**: one env-style file per admitted model, holding model path, sha256, runtime build, context size, measured peak VRAM and tested limits (spec §7.4). The service and any manual launch read the same values.
- **Model manifest**: one Markdown table, one row per artifact: upstream ID, GGUF repo and revision, sha256, licence, size.
- **Folder layout under `~/AI`**: versioned runtime folders with a `current` symlink; profiles beside the runtimes; models by publisher/repo; benchmarks by date and profile; plans and run logs under `artifacts/local-model-setup/`. The API key lives under the user's config folder with mode 600.
- **Process ownership**: a user systemd unit (`llama-coder`) runs the coder profile with restart-on-failure. It is the only process that loads the model.
- **OpenCode integration**: a custom provider using the OpenAI-compatible AI SDK adapter, base URL of the local `/v1`, key taken from a file or environment variable, model id `local-coder`, context limit 32768. The exact provider schema must be checked against current OpenCode docs before the config is written. Permissions: `bash` and `edit` ask for approval until there have been clean runs.
- **Fail-closed policy**: if the profile's model will not load, the service fails. There is no automatic fallback to another quantization, another model or the CPU.
- **Work split for Jarvis**: Claude writes the issue files under `agentic-os/.scratch/jarvis-integration/` and reviews the final PR. The local coder carries out issues one at a time on a branch/worktree, never pushes to `main`, and gets two repair attempts before passing an issue up.
- **Privilege budget**: sudo only for `apt install vulkan-tools` (and `cmake libvulkan-dev glslc` if the source-build fallback is used).

## Testing Decisions

- **What a good test is here**: it checks behaviour seen from outside: what the HTTP endpoint returns, what the GPU reports, what OpenCode does to a repo. It never relies on llama.cpp internals or log wording beyond the offload line. Every check leaves a saved transcript under the dated benchmark folder.
- **Primary seam: the local OpenAI-compatible endpoint.** One reusable smoke-check script runs the same checks against whichever profile is loaded (Qwen3-8B, then the coder):
  - plain completion returns content;
  - a streamed completion arrives as SSE chunks and ends cleanly;
  - a stop sequence cuts the output;
  - a single-tool request returns `tool_calls` with an ID and arguments that parse as JSON;
  - a request with no key or a wrong key gets 401;
  - an over-context request gets a clean error, and the server still answers the next request;
  - (coder only) five multi-turn tool-call rounds, each well-formed.
- **Hardware gates, checked by hand and recorded**: `vulkaninfo --summary` shows the R9700 as discrete with ~32 GB; the server log shows all layers offloaded; `amdgpu_top`/`radeontop` shows VRAM in use, peak ≤ ~28 GB for the coder, and VRAM freed after shutdown.
- **Performance baseline**: `llama-bench` at prompt sizes 2048 and 8192 with 256 generated tokens; the output is saved and its numbers copied into the profile.
- **Service check**: after `enable --now`, the endpoint smoke check passes; after `disable --now`, the port is closed and VRAM is freed.
- **Agent qualification (second, higher seam: OpenCode on a throwaway clone)**: ask for one small edit plus `npm test` in a clone of `agentic-os` under the benchmarks folder. Pass means files were read and edited, tests ran, the result was reported, nothing changed outside the clone (check with `git status` in the real repo and a file-time scan), and nothing was pushed.
- **Prior art**: none in `~/AI` yet; this is the first workload. The bootstrap report in `../workstation-bootstrap/` is the model for recording each gate's evidence.

## Out of Scope

- ROCm/HIP install, group membership changes, and the ROCm-vs-Vulkan A/B comparison.
- Challenger models (Qwen3.5-27B, Qwen3.5-35B-A3B "Athena" profile), the 70B batch lane, embeddings and rerankers.
- vLLM, SGLang or any second runtime.
- Q5_K_M quality comparison and q8_0 KV cache for 64K context.
- Cloud fallback of any kind.
- Exposing the server beyond loopback, or multi-user access.
- Writing the Jarvis integration issues themselves (that is a separate Claude session that follows this spec).

## Further Notes

- The kernel has moved from 6.17 (bootstrap report, 2026-11-30) to 7.0.0-44. Vulkan through in-kernel `amdgpu` is not affected, but note this if GPU visibility fails.
- Expect the 30B-A3B coder to be clearly weaker than Claude on cross-file design. The plan depends on issues being small, precise and testable.
- Rollback: delete the runtime and model folders, disable and remove the user unit, remove the OpenCode provider block, and `apt remove vulkan-tools`.
