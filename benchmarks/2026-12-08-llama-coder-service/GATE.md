# Ticket 05 gate: `llama-coder` user service — PASS

Date: 2026-12-08. Runtime llama.cpp b13070 (Vulkan), profile `profiles/local-coder.env`, GPU R9700 (`Vulkan0`, PCI 0000:03:00.0).

## Files

| File | Role |
|---|---|
| `systemd/llama-coder.service` | Unit source (installed by copy to `~/.config/systemd/user/`). |
| `tools/llama-launch.sh` | `ExecStart`. Now also writes the pre-load GTT reading to `$RUNTIME_DIRECTORY/gtt-before`. |
| `tools/llama-health.sh` | `ExecStartPost`. Waits for `/health` 200, then fails (exit 5) if GTT grew more than `GTT_GROWTH_LIMIT_MIB`. |
| `profiles/local-coder.env` | Adds `GTT_GROWTH_LIMIT_MIB=1024`. |

## Criteria

| Criterion | Result | Evidence |
|---|---|---|
| Unit reads launch settings from the profile, no second copy of flags | PASS. `ExecStart` is `llama-launch.sh <profile>`; the only flags live in the launcher/profile. `systemd-analyze --user verify` clean. | `verify.txt`, `status-enabled.txt` |
| `Restart=on-failure`; killing the process brings it back | PASS. SIGKILL of MainPID 208972 → restart counter 1, new PID 210242 active and healthy after 8 s (5 s `RestartSec` + load); plain+auth checks pass afterwards. | `kill-restart.txt`, `smoke-after-kill/` |
| After `enable --now`, smoke check passes | PASS. 7/7 incl. overflow and 5 multi-turn tool rounds. | `smoke-result.txt`, `smoke/` |
| After `disable --now`, port 8080 closed and VRAM freed | PASS. No listener, curl exit 7, no llama-server process, VRAM 22.2 GiB → 1469 MiB (desktop baseline), GTT 132 MiB. Two further enable/disable cycles identical. | `disable.txt`, `enable-disable-cycles.txt` |
| Loopback only, key required | PASS. `127.0.0.1:8080` only; no key / wrong key → 401. | `listen-vram.txt`, `smoke-result.txt` |
| Full rollback documented | PASS. In `artifacts/local-model-setup/run-log.md`. | — |

## Extra checks

- **Health check after load:** GTT growth was +50 MiB on first start and +46 MiB after the restart. The limit is 1024 MiB; the 262K spill in ticket 04 grew it by about 11.6 GiB.
- **Second loader refused, no restart loop:** a transient unit running the same launcher, with `Restart=on-failure` and `RestartPreventExitStatus=2 3 4`, started while the service held the GPU. It exited 4 ("need 21793 MiB, available 6327 MiB") with `NRestarts=0`. The service stayed active. Evidence: `second-loader-refused.txt`.
- **Start timing:** the GGUF was in the page cache, so the model loaded in about 1.8 s and the unit went active about 2 s after `enable --now`. A cold load from disk is slower, and `ExecStartPost` waits up to 180 s (`TimeoutStartSec=240`).

## Findings

- **Don't use `systemctl --user link` for this unit.** `disable` deletes a linked unit's symlink, so the next `enable` fails with "unit not found" (`disable.txt` shows `enabled=not-found`). Install it by copy instead; the repo file stays the source of truth (see the unit header).
- **Linger is off.** The user manager, and so the service, starts at login and stops at logout. That's fine for an interactive workstation. Turning on `loginctl enable-linger` would need a decision from the owner.
- **The spill check runs only at start.** Another process filling VRAM later could push the server's buffers into GTT. To catch that, run `tools/llama-health.sh profiles/local-coder.env` by hand or from a timer.
