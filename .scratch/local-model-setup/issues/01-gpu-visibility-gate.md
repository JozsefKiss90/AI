# 01: GPU visibility gate

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** Show that Vulkan sees the Radeon AI PRO R9700 as a usable discrete GPU before anything is downloaded. This is the only step that needs sudo, and it touches no driver: install `vulkan-tools` for `vulkaninfo`. If only llvmpipe (software rendering) shows up, the whole setup stops here.

**Blocked by:** None (can start immediately)

**Status:** done (2026-12-08)

- [x] `vulkan-tools` installed; no driver, kernel, firmware or ROCm package changed
- [x] `vulkaninfo --summary` lists the R9700 (RADV GFX1201) as a discrete GPU with ~32 GB device-local heap
- [x] The iGPU's presence and Vulkan index are noted, so later steps can avoid it
- [x] Summary output saved under a dated folder in `~/AI/benchmarks/`
- [x] If only llvmpipe appears: stop (n/a: R9700 present, gate passed)
