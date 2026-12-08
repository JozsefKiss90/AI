# 02: Pinned Vulkan runtime on the R9700

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** Install a user-space llama.cpp runtime that can see the R9700. Use the newest official Ubuntu Vulkan prebuilt release, pinned by build number, unpacked into its own versioned folder under `~/AI/runtimes/llama.cpp/`, with a `current` link pointing at it. Builds can then be switched or deleted without touching the system.

**Blocked by:** 01 GPU visibility gate

**Status:** done (2026-12-08)

- [x] Release build number and its published sha256 recorded; the downloaded archive's sha256 matches
- [x] Unpacked into a versioned folder; `current` points at it
- [x] `llama-server --version` runs
- [x] The server's device list shows the R9700; its device name (expected `Vulkan0`) is recorded for every later step
- [x] If the prebuilt fails on a missing library, use the source build (n/a: no missing libs; fallback recorded in GATE.md)
- [x] Rollback for this step (delete the runtime folder) is noted in the run log
