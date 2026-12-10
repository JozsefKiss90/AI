# Local model services: operations manual

How to run, check, change and fix the local coding model setup. Background and gate evidence are in `run-log.md` and `~/AI/benchmarks/2026-12-08-*/GATE.md`.

## 1. What runs

| Piece | Where | Notes |
|---|---|---|
| `llama-coder` user service | `~/.config/systemd/user/llama-coder.service` (installed copy of `~/AI/systemd/llama-coder.service`) | The only process that loads the model. User service: no sudo. |
| Launcher | `~/AI/tools/llama-launch.sh <profile>` | Checks the profile, model file, runtime and VRAM budget, then starts `llama-server`. Refuses rather than falls back. |
| Health check | `~/AI/tools/llama-health.sh <profile> [wait-s]` | Waits for `/health`; fails if the model spilled into system RAM (GTT). Runs after every service start. |
| Profile | `~/AI/profiles/local-coder.env` | Every setting the service uses: model, runtime, device, context, port, key file, budget numbers. |
| Runtime | `~/AI/runtimes/llama.cpp/b13070/llama-server` | Pinned llama.cpp build, Vulkan backend. |
| Model | Qwen3-Coder-30B-A3B-Instruct Q4_K_M, 17.3 GiB | Pinned in `~/AI/models/MANIFEST.md`. |
| Endpoint | `http://127.0.0.1:8080/v1` (OpenAI-compatible) | Loopback only. Every request needs `Authorization: Bearer <key>`. |
| API key | `~/.config/llama/api-key` (mode 600) | Never copy it into a config, repo or log. |
| OpenCode | `~/.config/opencode/opencode.jsonc` | Provider `local`, model `local/local-coder`; shell and edit ask first. |

Normal running state: about 22.2 GiB of the R9700's 31.9 GiB VRAM used (about 1.4 GiB of that is the desktop), and GTT barely above its idle level.

## 1b. Second model: Qwen3.8 27B (`llama-qwen38`)

A slower, stronger dense model for harder tasks (ticket 07). It cannot share the card with the coder: **starting either service stops the other** (`Conflicts=`), and the switch takes about 2 s.

| | `llama-coder` (default) | `llama-qwen38` |
|---|---|---|
| Model | Qwen3-Coder-30B-A3B, MoE | Qwen3.8 27B, dense |
| Port | 8080 | 8081 |
| Context | 64K | 128K |
| Speed (decode / prompt) | ~175 / ~3700 t/s | ~32 / ~1000 t/s (23 / 700 at 118K) |
| VRAM, whole card | ~22 GiB | ~24.3 GiB |
| OpenCode model | `local/local-coder` | `local-qwen38/qwen38-27b` |

```bash
systemctl --user start llama-qwen38                 # switch to Qwen3.8 (stops llama-coder)
opencode run -m local-qwen38/qwen38-27b "<task>"    # one-shot; interactive: run opencode, then /models (or Ctrl+X M)
systemctl --user start llama-coder                  # switch back (stops llama-qwen38)
~/AI/tools/llama-health.sh ~/AI/profiles/local-qwen38.env 5   # check it
python3 ~/AI/tools/smoke_check.py --base-url http://127.0.0.1:8081 --ctx 131072 --out /tmp/smoke-qwen38
journalctl --user -u llama-qwen38 -f                # logs
```

- **Login start:** neither service is enabled right now; start the one you want. Enable at most one (`systemctl --user enable llama-coder` or `... enable llama-qwen38`); if both are enabled they conflict at login and only one survives.
- **Using the model of a stopped service** gives a connection error to its port in OpenCode; start that service first.
- **Long prompts are slow:** a 118K-token prompt takes about 3 minutes to read. Prefer it for hard single tasks, not for long agent loops.
- **Unit file:** `~/AI/systemd/llama-qwen38.service`, copy-installed like `llama-coder` (see §6.2); profile `~/AI/profiles/local-qwen38.env`.

## 2. Everyday commands

```bash
systemctl --user status llama-coder              # state, PID, last log lines
systemctl --user start llama-coder               # start now (does not change boot behaviour)
systemctl --user stop llama-coder                # stop now, frees VRAM; still starts at next login
systemctl --user restart llama-coder             # e.g. after changing the profile
systemctl --user enable --now llama-coder        # start now and at every login
systemctl --user disable --now llama-coder       # stop and don't start at login (frees the GPU)
systemctl --user is-active llama-coder; systemctl --user is-enabled llama-coder
```

- **Free the GPU** for a game, a render or another model: `systemctl --user stop llama-coder`. VRAM drops back to about 1.4 GiB within a few seconds. Use `disable --now` if it should stay off after you log in again.
- **Start time:** about 2 s when the model file is in the page cache; longer from a cold disk. `start` returns only when the health check has passed. It gives up after 240 s.
- **Login only:** systemd linger is off, so the service runs while you are logged in and stops at logout. To keep it running without a login session: `loginctl enable-linger $USER` (undo: `disable-linger`).

## 3. Checking it works

```bash
# Is it serving, and has nothing spilled to system RAM?
~/AI/tools/llama-health.sh ~/AI/profiles/local-coder.env 10 && echo healthy

# Full endpoint check (answer, auth, streaming, stop, tool call, over-long prompt, multi-turn)
python3 ~/AI/tools/smoke_check.py --ctx 65536 --out /tmp/smoke \
  --checks plain,auth,stream,stop,tool_call,overflow,multi_turn

# GPU memory, in MiB
G=/sys/bus/pci/devices/0000:03:00.0
echo "VRAM $(( $(cat $G/mem_info_vram_used)/1048576 )) / $(( $(cat $G/mem_info_vram_total)/1048576 ))  GTT $(( $(cat $G/mem_info_gtt_used)/1048576 ))"

# Who is listening on 8080 (must be 127.0.0.1 only)
ss -ltnp | grep 8080
```

`/health` needs no key; everything under `/v1` does. A quick manual request:

```bash
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H "Authorization: Bearer $(cat ~/.config/llama/api-key)" -H 'Content-Type: application/json' \
  -d '{"model":"local-coder","messages":[{"role":"user","content":"Say hi"}],"max_tokens":20}'
```

**Spill check:** the health check runs once per start. If you have been running other GPU-heavy programs alongside the service, run the health command above. Exit 5 means the model has partly moved into system RAM, which makes it much slower; restart the service once the other program is closed.

## 4. Logs

```bash
journalctl --user -u llama-coder -f                    # follow live
journalctl --user -u llama-coder -b --no-pager | tail -50   # this boot
journalctl --user -u llama-coder -o cat | grep -E 'llama-launch|llama-health'   # launcher and health verdicts
```

Lines starting with `llama-launch:` or `llama-health:` come from our scripts; everything else is llama-server. A warning about token 128247 `</s>` at load is harmless (llama.cpp corrects it).

## 5. Using OpenCode with it

- **Interactive:** `opencode` in a project folder. It uses `local/local-coder` by default and asks before every shell command and edit, and before touching files outside the project. `git push` is blocked.
- **One-shot, attended:** `opencode run "<task>"`. Every "ask" is rejected, because nobody can answer it, so the model can only read and describe.
- **One-shot, unattended:** `opencode run --auto "<task>"` approves everything that isn't explicitly denied. Only do this in a throwaway clone or worktree. Put a guard `opencode.jsonc` in the folder above it that denies `external_directory`, `git push*`, `git remote*` and `sudo*`; see `~/AI/benchmarks/2026-12-08-opencode-qualification/opencode.jsonc`. Afterwards, check `git status` in the real repo.
- **The service must be running.** If it isn't, OpenCode reports a connection error to `127.0.0.1:8080`.
- **Context:** OpenCode's own prompt and tools take about 10K of the 64K tokens. For long tasks, split the work rather than raising the limit (see §6.1).
- **Config changes:** run `opencode service restart` after editing `opencode.jsonc` or rotating the key, so the background server reloads them.

## 6. Making changes

The rule: **settings live in the profile, nowhere else.** The launcher refuses `-c`, `-ngl`, `-dev`, `-fit`, `-ctk/-ctv`, `-np` and `-m` on the command line (exit 2). Edit the profile, then `systemctl --user restart llama-coder`, then run the smoke check (§3).

### 6.1 Context size

1. Each token of context costs 96 KiB of VRAM (`KV_BYTES_PER_TOKEN`), so 64K uses 6 GiB.
2. The launcher's budget check is model 17,697 MiB + KV + 1,024 MiB margin ≤ free VRAM − 4,096 MiB reserve. With only the desktop running, the largest context that passes is roughly 88K tokens.
3. Change `CTX_SIZE`, restart the service, and run the smoke check with `--ctx <new>`.
4. Then update `limit.context` in `~/.config/opencode/opencode.jsonc` to the same number.
5. 32K and 64K have been measured (peak VRAM, long-prompt answer). Re-measure before you rely on a bigger value, and record the result in the profile's `TESTED_LIMITS`.

### 6.1b Prompt cache in system RAM (`CACHE_RAM_MIB`)

1. Each server keeps up to `CACHE_RAM_MIB` (both profiles: 32768) of past prompt state in system RAM. Switching back to a cached OpenCode session or subagent then takes about 1 s instead of re-reading it (70 s for 60K tokens on Qwen3.8, 33 s for 50K on the coder).
2. One 40K-token session takes ~3.0 GiB on Qwen3.8 and ~3.65 GiB on the coder. 32 GiB holds ~8 such sessions; 8 GiB (llama.cpp's default) holds 1–2. Rotating between more sessions than fit misses every time (oldest entry is evicted first).
3. It is a cap, not a reservation: RSS grows as prompts are cached, to at most ~33 GiB per server (measured: 32,365 MiB with the cache full). The cache is empty after a restart or a service switch.
4. To change it, edit `CACHE_RAM_MIB` in the profile and restart the service. `0` disables it. Evidence: `benchmarks/2026-12-10-ram-prompt-cache/GATE.md`.

### 6.2 Service unit

Edit `~/AI/systemd/llama-coder.service` (the repo copy is the source of truth), then:

```bash
install -m 644 ~/AI/systemd/llama-coder.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user restart llama-coder
```

Don't use `systemctl --user link` instead. `disable` deletes a linked unit, and the next `enable` then fails with "unit not found".

### 6.3 Upgrading llama.cpp

1. Download and verify the new release into `~/AI/runtimes/llama.cpp/<build>/`, the same way as ticket 02 (sha256 against the GitHub digest).
2. Set `RUNTIME=` and `RUNTIME_BUILD=` in the profile.
3. Run `systemctl --user restart llama-coder`, then the full smoke check, and re-run the `llama-bench` comparison from `benchmarks/2026-12-08-local-coder/`.
4. Keep the old build folder until the new one has been in use for a while. To roll back, point `RUNTIME=` at the old build and restart.

### 6.4 Changing the model or quantization

1. Download the file from a pinned revision and check its sha256 against Hugging Face.
2. Add a row to `MANIFEST.md`.
3. Make a new profile, or update this one: `MODEL_PATH`, `MODEL_SHA256`, `MODEL_SIZE` (exact bytes: `stat -c %s`), `MODEL_SOURCE`, and `KV_BYTES_PER_TOKEN` (layers × KV heads × head dim × 2 × 2 bytes for f16).
4. Restart and re-run the smoke check, a long-context test and the benchmark.
5. If the launcher reports a size mismatch (exit 3), the file is wrong or incomplete. Never edit `MODEL_SIZE` just to make it pass.

### 6.5 Rotating the API key

```bash
( umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > ~/.config/llama/api-key )
systemctl --user restart llama-coder
opencode service restart
```

Any other client that reads the key file picks up the new key on its next start.

## 7. Troubleshooting

`systemctl --user status llama-coder` shows the exit code. The launcher and health-check codes:

| Code | Meaning | What to do |
|---|---|---|
| 2 | Profile missing or incomplete, or a forbidden flag was given | Read the `llama-launch:` line; fix the profile. The service does not retry. |
| 3 | Model file missing or wrong size, or runtime not executable | Check `MODEL_PATH` and `RUNTIME`; re-download or re-verify. No retry. |
| 4 | VRAM budget exceeded: not enough free VRAM | Something else is using the GPU (`ss`, `nvtop` or `radeontop`, or compare the VRAM reading with the 1.4 GiB idle level). Close it, then `systemctl --user start llama-coder`. No retry. |
| 5 | Health check: GTT grew by more than `GTT_GROWTH_LIMIT_MIB` after load (the model spilled to system RAM) | Free VRAM and start again. The service retries, up to 3 starts in 5 minutes. |
| 1 (health) | `/health` didn't answer 200 within 180 s | `journalctl` shows why llama-server stalled (load error, Vulkan device problem). |

Other symptoms:

- **"start request repeated too quickly" / `start-limit-hit`:** it failed 3 times in 5 minutes. Fix the cause, then run `systemctl --user reset-failed llama-coder && systemctl --user start llama-coder`.
- **"Unit llama-coder.service not found":** the installed copy is missing. Re-run the install line in §6.2, then `enable --now`.
- **Port 8080 already in use:** `ss -ltnp | grep 8080` shows the culprit. A leftover manual `llama-launch.sh` run is the usual one; stop it with Ctrl-C or `kill -INT <pid>`.
- **401 from the endpoint:** the client sent no key or a stale one. Check that it reads `~/.config/llama/api-key`; after a rotation, restart the client.
- **HTTP 400 "exceeds the available context size":** the prompt is longer than the context (64K tokens for the coder, 128K for Qwen3.8). This is expected; the server keeps running. Shorten the input or start a new OpenCode session.
- **Slow replies:** normal decode speed is about 175 tokens/s on a short context and about 96 tokens/s at 25K. Much slower usually means a spill (run the health check) or another program using the GPU.
- **Not running after a reboot:** it starts only once you log in (linger is off). Check `systemctl --user is-enabled llama-coder` says `enabled`.

## 8. Running by hand (debugging)

Stop the service first, so two loaders don't compete for the GPU (the second would be refused with exit 4 anyway):

```bash
systemctl --user stop llama-coder
~/AI/tools/llama-launch.sh ~/AI/profiles/local-coder.env -lv 4     # verbose; Ctrl-C to stop
systemctl --user start llama-coder
```

Extra arguments are passed to llama-server, apart from the memory-shaping flags listed in §6.

## 9. Removing everything

Follow "Full rollback" in `run-log.md`. In short: disable and delete the unit, delete `~/.config/opencode/opencode.jsonc`, the runtimes, the models and the key, then `sudo apt remove vulkan-tools`.
