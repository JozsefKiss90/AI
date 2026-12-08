# Gate 01: GPU visibility (2026-12-08): PASS

- `vulkan-tools 1.3.275.0+dfsg1-1` installed by the user via apt. Nothing else changed (no driver, kernel, firmware or ROCm packages).
- Vulkan GPU0 = **AMD Radeon Graphics (RADV GFX1201)**, `1002:7551`, `PHYSICAL_DEVICE_TYPE_DISCRETE_GPU`, Mesa RADV 25.2.8, Vulkan 1.4.318.
  - Heap 1: **31.86 GiB, DEVICE_LOCAL** (budget 30.43 GiB). Heap 0: 61.46 GiB host-visible system memory.
- Vulkan GPU1 = iGPU (Ryzen 9 9950X, RADV RAPHAEL_MENDOCINO, `1002:13c0`, INTEGRATED). **Avoid it.**
- Vulkan GPU2 = llvmpipe (CPU). Present, as always, but not the only device. **Avoid it.**
- Note for 02: llama.cpp's device names (`Vulkan0`…) may not follow this order. Confirm with `--list-devices` by name/GFX1201.

Evidence: `vulkaninfo-summary.txt`, `r9700-heaps.txt`, `memory-heaps.txt`.
