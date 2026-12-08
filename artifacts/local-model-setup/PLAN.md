# Local model setup plan: Tier 0B

Date: 2026-12-08. Goal: a local coding model that can carry out the Jarvis prototype integration into `~/Code/agentic-os`, so little Claude quota is used. Source: `Hermes_OS_Local_AI_Workstation_Specification_EN.md` (§4–§9). Follows on from `../workstation-bootstrap/report.md` (Tier 0B deferred there).

## 0. Facts read from this machine (2026-12-08)

| Item | Value | Consequence |
|---|---|---|
| OS | Ubuntu 24.04.5, kernel 7.0.0-44 (the 2026-11-30 bootstrap report says 6.17, so the kernel has been updated since) | Native Linux is already the final-host route of spec §6. No WSL step |
| GPU | Radeon AI PRO R9700 (`1002:7551`, RDNA4 / gfx1201), 32 GB; also an iGPU (`1002:13c0`) | Choose the device explicitly; never let the runtime pick the iGPU |
| Driver | In-kernel `amdgpu`, `mesa-vulkan-drivers 25.2.8` (RADV) installed | **Vulkan works without installing anything into the kernel** |
| ROCm | Not installed; `/dev/kfd` exists; user is **not** in the `render`/`video` groups | ROCm/HIP needs a system install and group changes: deferred |
| RAM / disk | 122 GiB / 1.2 TB free | Plenty of room for the models in §4 |
| Harness | `opencode` installed at `~/.opencode/bin/opencode` | Spec §6 names it as the first worker to try |
| Tools missing | `vulkaninfo`, `cmake`, `hf` CLI | Step 1 adds what is needed |

## 1. Decisions (recommended defaults)

1. **Runtime: llama.cpp `llama-server`, Vulkan backend, the pinned official prebuilt Ubuntu Vulkan release.** This is the safest route: user-space only, no DKMS/kernel/ROCm change, and it is easy to undo (delete a folder). ROCm/HIP is a later A/B comparison (spec §6: "test HIP/ROCm and Vulkan ... select on measured workload").
2. **Smoke-test model: `Qwen/Qwen3-8B` Q4_K_M (~5 GB).** A small download that proves GPU offload, streaming and tool calls before 18 GB is spent.
3. **Working model: `Qwen/Qwen3-Coder-30B-A3B-Instruct` Q4_K_M (~18–19 GB).** This is the spec's initial coding baseline: Apache-2.0, non-thinking, native tool calling, and 3.3B active parameters, so it decodes quickly. It fits wholly in 32 GB VRAM with room for context.
4. **Local-only, bound to `127.0.0.1`, an API key, no cloud fallback** (spec §10 default).
5. **One model resident, concurrency 1** (`-np 1`) (spec §5).

Kept back for later: Qwen3.5-27B/35B-A3B as challengers (after the baseline passes), the 70B batch lane, embeddings/reranker (not needed for this UI integration), vLLM/SGLang.

## 2. Folder layout under `~/AI`

```
~/AI/runtimes/llama.cpp/b<BUILD>/       # unzipped release; `current` symlink → active build
~/AI/runtimes/profiles/*.env            # one ModelProfile per admitted model (spec §7.4)
~/AI/models/<publisher>/<repo>/<file>.gguf
~/AI/models/MANIFEST.md                 # one row per artifact: upstream ID, GGUF repo+revision, sha256, licence, size
~/AI/benchmarks/<date>-<profile>/       # llama-bench output, smoke-test transcripts
~/AI/artifacts/local-model-setup/       # this plan, run logs
~/.config/llama/api-key                 # chmod 600, never committed
```

## 3. Steps

### Step 1: GPU visibility (≈10 min, needs sudo once)
```bash
sudo apt install vulkan-tools          # vulkaninfo only; touches no driver
vulkaninfo --summary                   # expect: "AMD Radeon AI PRO R9700 (RADV GFX1201)"
```
Gate: the R9700 is listed as a discrete GPU with ~32 GB device-local heap. If only llvmpipe appears, stop: the Vulkan setup is broken, and no models are downloaded.

### Step 2: Runtime (≈10 min)
1. From `github.com/ggml-org/llama.cpp/releases`, take the newest release's `llama-b<BUILD>-bin-ubuntu-vulkan-x64.zip`. Record the build number and the sha256 shown on the release page.
2. Unzip to `~/AI/runtimes/llama.cpp/b<BUILD>/`, `ln -sfn` → `current`.
3. `current/llama-server --list-devices` → note the R9700 name (e.g. `Vulkan0`). Use it as `-dev` from now on.

Gate: the version prints and the R9700 is listed. Fallback if the prebuilt fails on a missing library: build from source (`sudo apt install cmake libvulkan-dev glslc`, then `cmake -B build -DGGML_VULKAN=ON && cmake --build build -j 24`).

### Step 3: Smoke test with Qwen3-8B (≈20 min)
```bash
uv tool install huggingface_hub        # gives the `hf` CLI, user scope
hf download Qwen/Qwen3-8B-GGUF Qwen3-8B-Q4_K_M.gguf --local-dir ~/AI/models/Qwen/Qwen3-8B-GGUF
sha256sum ~/AI/models/Qwen/Qwen3-8B-GGUF/*.gguf   # → MANIFEST.md, compare with the HF file page

mkdir -p ~/.config/llama && head -c 32 /dev/urandom | base64 > ~/.config/llama/api-key && chmod 600 ~/.config/llama/api-key
~/AI/runtimes/llama.cpp/current/llama-server \
  -m ~/AI/models/Qwen/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf \
  -dev Vulkan0 -ngl 99 -c 8192 -np 1 -fa on --jinja \
  --host 127.0.0.1 --port 8080 --api-key-file ~/.config/llama/api-key
```
Checks (spec §9 gate 2), each saved to `~/AI/benchmarks/<date>-qwen3-8b/`:
- The log shows all layers offloaded to the R9700, and `amdgpu_top`/`radeontop` shows VRAM in use.
- `curl` `/v1/chat/completions`: a plain answer, streaming (`"stream":true`), and a stop sequence.
- One tool-call request with a single `tools` entry → returns a well-formed `tool_calls` with an ID.
- A request over 8K tokens → a clean error, not a crash. Ctrl-C → a clean shutdown, and VRAM is freed.
- A request without the key → 401.

### Step 4: Coding baseline Qwen3-Coder-30B-A3B (≈30 min, mostly download)
1. Download the Q4_K_M GGUF. Prefer an official `Qwen/…-GGUF` repo if one exists; otherwise use a well-known quantizer (unsloth or bartowski), pinned to a revision. Record the sha256 and the licence in `MANIFEST.md`.
2. Start with the same flags as step 3, but `-c 32768`. **This departs from spec §5 (8K) on purpose:** OpenCode's system prompt plus tool schemas alone take roughly 10K tokens, so 8K cannot carry an agent turn. Estimated KV at 32K with f16 is ≈3 GiB on top of ≈18.6 GiB of weights, which is under 32 GB. Measure the real peak and write it down.
3. `llama-bench -m <coder.gguf> -dev Vulkan0 -ngl 99 -p 2048,8192 -n 256` → prompt-processing and decode t/s (spec §9 gate 3).
4. Save `~/AI/runtimes/profiles/local-coder.env` with: model path, sha256, build, `-c`, measured peak VRAM, tested limits.

Gate: tool calls work across five multi-turn rounds, and peak VRAM stays at or below ~28 GB (a 4 GB reserve).

### Step 5: Run it as a user service (≈10 min, recommended)
`~/.config/systemd/user/llama-coder.service`: `ExecStart` = the step 4 command, `Restart=on-failure`. `systemctl --user enable --now llama-coder`. This means one model owner and no app loading its own copy (spec §6). Undo: `systemctl --user disable --now llama-coder`.

### Step 6: Connect OpenCode (≈15 min)
`~/.config/opencode/opencode.json`: a custom provider using `@ai-sdk/openai-compatible`, `baseURL: http://127.0.0.1:8080/v1`, the API key read from a file/env, model `local-coder`, and its context limit set to 32768. Check the exact provider schema against the OpenCode docs (opencode.ai/docs/providers) before writing it.

Qualification on a throwaway clone (spec §9 gates 4–5), **not** on agentic-os itself:
- `git clone ~/Code/agentic-os ~/AI/benchmarks/aos-trial`, then ask OpenCode for a small edit plus `npm test`.
- Check: it reads files, edits, runs the tests, and reports. It does not write outside the clone, and it does not push.
- Set OpenCode permissions so `bash` and `edit` ask for approval at first. Loosen them only after clean runs.

### Step 7: Use it for the Jarvis integration
Split the work, so that Claude quota goes only to what the local model does badly:
- **Claude (scarce):** one short session that writes the integration as 5–10 small issue files under `agentic-os/.scratch/jarvis-integration/`, each with exact files, acceptance checks and test commands. Later, review the PR at the end.
- **Local coder via OpenCode:** carry out one issue at a time on a branch/worktree; `npm test` and the build must pass before the next one starts.
- Expect a 30B-A3B model to be clearly weaker than Claude on cross-file design. Small, precise, testable issues are what make it work. If an issue fails twice, pass it up (spec §8: two repair attempts), don't retry in a loop.

## 4. Safety rules for this whole plan
- No driver, kernel, firmware or ROCm change in steps 1–6. The only sudo use is `apt install vulkan-tools` (plus build deps in the step 2 fallback).
- Every download is pinned and hashed into `MANIFEST.md`. Only GGUF weights, never `trust_remote_code` or pickle files.
- The server listens on `127.0.0.1` only, with a key; nothing exposed on the LAN.
- The agent works in clones/worktrees with approval prompts on; it never pushes to `main`.
- Fail closed: if the coder profile doesn't load, stop. Do not quietly drop to another quantization or to CPU (spec §7.4).

## 5. Rollback
`rm -rf ~/AI/runtimes/llama.cpp ~/AI/models/*`; `systemctl --user disable --now llama-coder` and remove the unit; remove the provider block from `opencode.json`; `sudo apt remove vulkan-tools`.

## 6. Later (only once step 6 passes)
- A/B test ROCm/HIP against Vulkan on the same GGUF (needs the ROCm install plus `usermod -aG render,video`; a separate, deliberate step).
- Qualify `Qwen3.5-27B` or `Qwen3.5-35B-A3B` as the "Athena" analysis profile; only one large model loaded at a time.
- Q5_K_M against Q4_K_M quality on real issues; KV `q8_0` to reach 64K context, if needed.
