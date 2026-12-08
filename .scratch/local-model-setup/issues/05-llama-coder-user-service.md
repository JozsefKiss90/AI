# 05: `llama-coder` user service

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** Make the coder profile the single owner of the model: a systemd user service that starts the server from the `local-coder` profile, restarts it on failure, and can be turned off with one command to free the GPU. Also finish the full rollback write-up for the setup.

**Blocked by:** 04 Coder baseline profile

**Status:** done

- [x] User unit `llama-coder` reads its launch settings from the `local-coder` profile (no second copy of the flags)
- [x] `Restart=on-failure`; killing the process brings it back
- [x] After `systemctl --user enable --now llama-coder`, the smoke-check script passes
- [x] After `systemctl --user disable --now llama-coder`, port 8080 is closed and VRAM is freed
- [x] Still bound to loopback only and still needs the key
- [x] Full rollback documented in the run log: delete runtimes and models, disable and remove the unit, remove the OpenCode provider block, `apt remove vulkan-tools`

Evidence: `benchmarks/2026-12-08-llama-coder-service/GATE.md`.
