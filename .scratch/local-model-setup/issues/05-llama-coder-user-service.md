# 05: `llama-coder` user service

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** Make the coder profile the single owner of the model: a systemd user service that starts the server from the `local-coder` profile, restarts it on failure, and can be turned off with one command to free the GPU. Also finish the full rollback write-up for the setup.

**Blocked by:** 04 Coder baseline profile

**Status:** ready-for-agent

- [ ] User unit `llama-coder` reads its launch settings from the `local-coder` profile (no second copy of the flags)
- [ ] `Restart=on-failure`; killing the process brings it back
- [ ] After `systemctl --user enable --now llama-coder`, the smoke-check script passes
- [ ] After `systemctl --user disable --now llama-coder`, port 8080 is closed and VRAM is freed
- [ ] Still bound to loopback only and still needs the key
- [ ] Full rollback documented in the run log: delete runtimes and models, disable and remove the unit, remove the OpenCode provider block, `apt remove vulkan-tools`
