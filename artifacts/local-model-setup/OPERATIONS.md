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

## 1c. Helper beside Qwen3.8 (tested, not in use)

Ticket 08 Scenario B measured a second, small server next to `llama-qwen38` for OpenCode's `title` and `explore` agents. **Verdict: not worth running** (the title saves ~5 s once per session; the ticket 06 task never starts an explore subagent). Removed 2026-12-11: the profiles and the unit now live only in the evidence folder, and the Qwen3-8B GGUF is deleted. Evidence: `benchmarks/2026-12-10-ram-helper/GATE.md`.

| | `llama-coder-hybrid` (unit + profile, evidence only) | `local-qwen3-8b-cpu` (profile, evidence only; GGUF deleted) |
|---|---|---|
| Model | Qwen3-Coder-30B-A3B, experts of all 48 layers in RAM | Qwen3-8B, CPU only |
| Port / context | 8082 / 24K (32K does not fit beside Qwen3.8) | 8083 / 32K |
| VRAM / RSS | 3.3 GiB measured, 4.1 GiB budget (0.8 weights + 2.3 KV + margin) / 17.2 GiB | 0 / 12.7 GiB |
| Speed (decode) | 33 t/s alone, 25 t/s while Qwen3.8 decodes | 12.7 t/s |
| Cost to Qwen3.8 while the helper is busy | +9.6 % per agent step | +5.3 % |

To bring the hybrid helper back (it uses the coder GGUF, which is still installed):

```bash
cp ~/AI/benchmarks/2026-12-10-ram-helper/profile-local-coder-hybrid.env ~/AI/profiles/local-coder-hybrid.env
cp ~/AI/benchmarks/2026-12-10-ram-helper/llama-coder-hybrid.service ~/AI/systemd/   # its ExecStart expects the profile at ~/AI/profiles/
install -m 644 ~/AI/systemd/llama-coder-hybrid.service ~/.config/systemd/user/ && systemctl --user daemon-reload
systemctl --user start llama-qwen38 llama-coder-hybrid   # Qwen3.8 first (After=); stops llama-coder (Conflicts=)
```

- The 8B CPU helper also needs its GGUF again: download `Qwen/Qwen3-8B-GGUF` @ `7c41481f` `Qwen3-8B-Q4_K_M.gguf`, check the sha256 in MANIFEST, then copy `profile-local-qwen3-8b-cpu.env` back as above.
- Start order matters: the helper fits only in what Qwen3.8 leaves, and Qwen3.8 does not fit if the helper loaded first.
- To route OpenCode agents to it, add a provider for port 8082 and `"agents": { "title": { "model": "<provider>/<model>" } }` in a project or test config, as in `benchmarks/2026-12-10-ram-helper/opencode-routed.jsonc`. Leave the default config alone.

## 1d. Code search with a CPU embedding model (tested, not in use)

Ticket 08 Scenario D measured meaning-based search over agentic-os with an embedding model on the CPU. **Verdict: not worth running**: EmbeddingGemma 2 found the answer file for 9 of 10 questions, a plain BM25 keyword search 8 of 10, so it adds little over the grep the agent already uses. Nothing is installed or running. Evidence: `benchmarks/2026-12-11-ram-embed/GATE.md`.

- Cost if started: port 8084, no VRAM, peak RSS 822 MiB, a full index of agentic-os in ~3 min.
- To repeat the check: `~/AI/benchmarks/2026-12-11-ram-embed/run-embed.sh gemma` (starts and stops its own server; the GGUF is kept, see MANIFEST).
- By hand: `~/AI/tools/llama-launch.sh ~/AI/benchmarks/2026-12-11-ram-embed/profile-local-embed-gemma.env --embedding`, then `~/AI/tools/code-search.py --api-key-file ~/.config/llama/api-key --preset gemma index --repo <repo> --out <index.json>` and `… query --index <index.json> "question"`.

## 1e. 256K context on Qwen3.8 (tested, not in use)

Ticket 08 Scenario E measured Qwen3.8 at its full 262,144-token context. **KV cache in system RAM (`KV_IN_RAM=1`): rejected.** Attention then runs on the CPU, and an AFK agent step takes 88 s instead of 22 s. **8-bit KV on the GPU (`KV_CACHE=q8_0`) works:** 25.3 GiB (25,902 MiB) peak VRAM whole-card, the same per-step time as today's 128K f16, and it found a needle at 251.7K tokens. It is not adopted: `local-qwen38` stays at 128K f16. The switch, its trigger and the checks before it are in ticket 09 (`.scratch/local-model-setup/issues/09-qwen38-256k.md`). Evidence: `benchmarks/2026-12-11-ram-kv/GATE.md`.

- To try it: `~/AI/tools/llama-launch.sh ~/AI/benchmarks/2026-12-11-ram-kv/profile-qwen38-256k-q8.env` (port 8086; stop `llama-qwen38` first).
- To adopt it: in `profiles/local-qwen38.env` set `CTX_SIZE=262144`, `KV_CACHE=q8_0` and `KV_BYTES_PER_TOKEN=34816`. Raise `GTT_GROWTH_LIMIT_MIB` only after checking what pinned ~1 GiB of GTT during the 251.7K prompt. Update the OpenCode model's context limit and `TESTED_LIMITS`. To roll back, restore the three keys.

## 1f. RAM budget

Rule (ticket 08): all servers' RSS plus every `--cache-ram` cap stays ≤ 96 GiB, leaving ≥ 25 GiB of the 123 GiB for the desktop and builds. Only the prompt cache (Scenario A) was adopted. `llama-coder` and `llama-qwen38` never run together (`Conflicts=`).

| Server | Server alone | `CACHE_RAM_MIB` | Peak RSS measured | Worst case |
|---|---|---|---|---|
| `llama-coder` | ~0.6 GiB | 32768 | 32,365 MiB (cache full, ticket 08 A) | ~33 GiB (measured full) |
| `llama-qwen38` | ~0.9–1.7 GiB | 32768 | 21,846 MiB (5 sessions, cache not full, ticket 08 A) | ~34 GiB (computed: server + cap; not measured full) |
| **Worst case, adopted setup** | | | | **~34 GiB** (one server at a time), ~62 GiB below the 96 GiB limit |

Tested, not in use (do not add without re-checking this table): helper `llama-coder-hybrid` 17.2 GiB RSS (§1c); embedding server 0.8 GiB (§1d); Qwen3.8 KV in RAM at 256K, 17–20 GiB (§1e).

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

### 6.1c Weights and KV placement (`N_CPU_MOE`, `DEVICE=none`, `UBATCH_SIZE`, `KV_CACHE`, `KV_IN_RAM`)

1. A profile that keeps weights in RAM says so; the launcher refuses the same flags (`--n-cpu-moe`, `--cpu-moe`, `-ot`, `--n-cpu-ffn`, `--no-kv-offload`, also as `--flag=value`) on the command line.
2. `N_CPU_MOE=<layers>` keeps those layers' MoE experts in RAM. It needs `GPU_WEIGHTS_MIB`: the weights that stay on the GPU, read from the load log (`VulkanN model buffer size`, start once with `-lv 4`). The VRAM budget uses it instead of the file size.
3. `DEVICE=none` runs on the CPU only (`-ngl 0`) and skips the VRAM budget.
   GPU profiles name the card with `GPU_NAME=GFX1201` (part of its name in `llama-server --list-devices`). Vulkan device numbers change across boots, so:
   - `DEVICE=auto` (all GPU profiles): the launcher starts on the one device whose name contains `GPU_NAME`, whatever its number today.
   - `DEVICE=VulkanN` (stricter): the launcher only checks that N is that card, and refuses with exit 2 if not.
   - No match, or more than one, refuses with exit 3. The VRAM and GTT checks read the R9700's sysfs (`GPU_SYSFS`), so this is what keeps the model on the card they watch.
4. Profiles without these keys behave as before: whole model on the GPU, whole file budgeted.
5. `UBATCH_SIZE=<tokens>` sets `-b` and `-ub` (refused on the command line). With experts in RAM, prompt reading is the bottleneck. A 4096 micro-batch read ~4.6x faster in ticket 08 C (611 t/s instead of 133), but it costs more VRAM. Two other keys must cover the change, both measured from the load log:
   - `COMPUTE_MARGIN_MIB` must cover the larger `VulkanN compute buffer`;
   - `GTT_GROWTH_LIMIT_MIB` must cover the pinned `Vulkan_Host compute buffer`, which shows as GTT growth and is not a spill.
6. `KV_CACHE` sets the K and V cache type (`f16` default, or `q8_0`; anything else is refused). `KV_BYTES_PER_TOKEN` must match it: q8_0 takes 17/32 of f16's bytes. `-ctk`/`-ctv` are refused on the command line.
7. `KV_IN_RAM=1` keeps the KV cache in system RAM (`--no-kv-offload`) and leaves it out of the VRAM budget (`0` or unset: on the card; anything else is refused). Measured on Qwen3.8 and rejected: it is 2–4x slower per step (§1e).
8. Larger models with experts in RAM were tested and rejected (Ornith-1.5-122B: not better than Qwen3.8, 1.9x slower per step; `benchmarks/2026-12-10-ram-moe/GATE.md`). Its profile is kept there as a template.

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
| 2 | Profile missing or incomplete, a forbidden flag was given, or a pinned `DEVICE` is not the card `GPU_NAME` names | Read the `llama-launch:` line; fix the profile. The service does not retry. |
| 3 | Model file missing or wrong size, runtime not executable, or no single Vulkan device matches `GPU_NAME` | Check `MODEL_PATH` and `RUNTIME`; re-download or re-verify. For the device: `llama-server --list-devices` (card missing after a driver or BIOS change?). No retry. |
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
- **Wrong GPU (very slow, R9700 VRAM unchanged):** the Vulkan device numbers can change across boots. On 2026-12-11 the iGPU became `Vulkan0` and the R9700 `Vulkan1`, the reverse of ticket 02. The profiles now use `DEVICE=auto` with `GPU_NAME=GFX1201`, so the launcher finds the card by name (§6.1c). If a profile pins `DEVICE=VulkanN`, a reorder makes it refuse with exit 2 and a message naming the right number. Run `~/AI/runtimes/llama.cpp/b13070/llama-server --list-devices` to see the order.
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
