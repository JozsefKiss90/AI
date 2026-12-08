# Gate 02: Pinned Vulkan runtime (2026-12-08): PASS

| Item | Value |
|---|---|
| Release | `b13070` (GitHub prerelease, published 2026-12-08T08:29Z by github-actions) |
| Commit | `b40e0def70e260e59b1e065c9877db04197a2b08` |
| Asset | `llama-b13070-bin-ubuntu-vulkan-x64.tar.gz`, 36,641,397 bytes |
| sha256 (GitHub digest = local) | `eb2142731986c3fcc9b3225e52cf173b3118f12423e783af07dc40a3cdbbfee8` |
| Installed at | `~/AI/runtimes/llama.cpp/b13070/`, `current -> b13070` |
| Version string | `1.1.1-dev (build 13070, commit b40e0def7)`, GNU 11.4.0 |
| **R9700 device name** | **`Vulkan0`**: AMD Radeon Graphics (RADV GFX1201), 32624 MiB (31184 MiB free) |
| iGPU | `Vulkan1`: never use |
| Missing shared libs | none (`ldd`) |

Notes
- The plan expected a `.zip`; upstream now ships `.tar.gz`, and every `bNNNNN` build is marked *prerelease*. The repo's "latest" release `v1.1.1` has no binaries. The runtime's own version string is `1.1.1-dev`.
- The server prints `WARNING: radv is not a conformant Vulkan implementation, testing use only.` This is a llama.cpp startup notice; it is not a failure.
- Source-build fallback (not needed): `sudo apt install cmake libvulkan-dev glslc`, then at tag b13070: `cmake -B build -DGGML_VULKAN=ON && cmake --build build -j 24`.

Evidence: `version.txt`, `list-devices.txt`.
