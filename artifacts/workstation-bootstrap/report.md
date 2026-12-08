# Workstation bootstrap report

Date: 2026-11-30. Scope: development environment for the Agentic OS observability increment. Tier 0B (local models) is deferred.

Status: provisioned and qualified for user-scope work. Three operator steps remain open (section 8).

## 1. Hardware and operating system

| Item | Verified value | How |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS (noble), kernel 6.17.0-14-generic, x86_64, GNOME on Wayland | `/etc/os-release`, `uname` |
| CPU | AMD Ryzen 9 9950X, 16 cores / 32 threads, 1 socket | `lscpu` |
| RAM | 122 GiB visible, 8 GiB swap file. DIMM count and speed not yet read | `free -h`; see section 8 |
| GPU | Radeon AI PRO R9700, PCI `1002:7551`, 32,624 MiB VRAM, in-kernel `amdgpu` (6.17.0-14) | `lspci -nnk`, sysfs `mem_info_vram_total` |
| iGPU | AMD `1002:13c0`, 2,048 MiB, `amdgpu` | same |
| Storage | Samsung SSD 9100 PRO 2TB. p1 EFI 200M, p2 MSR 16M, p3 NTFS 500G (Windows, unmounted), p4 NTFS 918M (recovery), p5 ext4 1.3T mounted at `/`, 1.3T free | `lsblk`, `df` |
| Mesa / Vulkan userspace | Not read (`glxinfo`, `vulkaninfo` absent) | Deferred to Tier 0B |

No driver, kernel, firmware, bootloader or partition change was made.

## 2. Installed software

| Component | Version | Source | Scope | State |
|---|---|---|---|---|
| Git | 2.43.0 | Ubuntu archive (pre-existing) | system | verified |
| GitHub CLI | 2.45.0 | Ubuntu archive (pre-existing) | system | verified, authenticated via keyring |
| VS Code | 1.148.0, extension `anthropic.claude-code` | pre-existing | system | verified |
| Claude Code | 2.1.332 | pre-existing native install | `~/.local/bin` | verified, runs as uid 1000 |
| Python | 3.12.3 | Ubuntu archive (pre-existing) | system | verified as `python3`; `python` pending (section 8) |
| gcc / g++ / make | 13.3.0 / 13.3.0 / 4.3 | build-essential 12.10 (pre-existing) | system | verified |
| jq, ripgrep, curl | 1.7, 14.1.0, 8.5.0 | pre-existing | system | verified |
| **fnm** | 1.39.0 | GitHub release `Schniz/fnm` v1.39.0, `fnm-linux.zip`, sha256 `7807664f…440a224` | `~/.local/bin/fnm` | new, verified |
| **Node.js** | 22.23.5 (npm 10.9.9, npx 10.9.9) | `fnm install 22` (nodejs.org dist) | `~/.local/share/fnm` | new, verified |
| **uv** | 0.13.10 | GitHub release `astral-sh/uv` 0.13.10, tarball checked against its published `.sha256` | `~/.local/bin/uv`, `uvx` | new, verified |
| **Playwright Chromium** | chromium 1255 / headless shell 159.0.8154.6 | `npx playwright install chromium` with locked Playwright 1.65.1 | `~/.cache/ms-playwright` | new, verified by browser checks |
| **Chromium for the MCP server** | chromium 1254 / headless shell 158.0.8127.18 | `npx @playwright/mcp@0.0.85 install-browser chrome-for-testing` | `~/.cache/ms-playwright` | new, verified by page snapshot |
| **frontend-design plugin** | 1.1.1-0fbfda5a91f4 | `frontend-design@anthropic-plugin-directory` (built-in Anthropic Directory) | Claude Code user scope | new, enabled; loads on next session |
| Obsidian | 1.15.1 `.deb` downloaded, **not installed** | GitHub release `obsidianmd/obsidian-releases` v1.15.1, sha256 matches the release digest `f77b6dfc…79b8fcec` | pending sudo | section 8 |

Project dependencies were installed with `npm ci` only, so lockfiles are unchanged:

| Folder | Key locked versions |
|---|---|
| repository root | three 0.187.0, React 19.3.1 |
| `framework-map/` | Vite 8.3.8, Vitest 5.1.0, TypeScript 7.0.2, Playwright 1.65.1 |
| `framework-map/prototypes/obelisk-r3f/` | React 19.3.1 |
| `.scratch/ai-roadmap-redesign/infographics/` | Vite 8.4.0, TypeScript 7.0.2, Playwright 1.65.1 |

Not installed, by decision: pnpm, yarn, Docker, SQLite, pkg-config, cmake, fd, Google Chrome, and everything in section 9.

## 3. Installation commands

```
# fnm and uv: release archives downloaded with curl, checked, then
install -m 755 fnm ~/.local/bin/fnm
install -m 755 uv uvx ~/.local/bin/

fnm install 22 && fnm default 22

# in each of the four project folders
npm ci --no-audit --no-fund

# in framework-map/
npx playwright install chromium

npx -y @playwright/mcp@0.0.85 install-browser chrome-for-testing
claude plugin install frontend-design@anthropic-plugin-directory
```

Rollback: delete `~/.local/bin/{fnm,uv,uvx}`, `~/.local/share/fnm`, `~/.cache/ms-playwright` and the `node_modules` folders; `claude plugin uninstall frontend-design@anthropic-plugin-directory`; restore the two shell files from `backups/`.

## 4. Configuration changes

| File | Change | Undo |
|---|---|---|
| `~/.profile` | Appended a guarded block that puts `~/.local/share/fnm/aliases/default/bin` on PATH | `backups/profile.orig` |
| `~/.bashrc` | Same block, inserted above the interactive guard | `backups/bashrc.orig` |
| `~/.claude.json` (local scope for this project) | Added a `playwright` MCP server that overrides the tracked one on this machine | `claude mcp remove playwright -s local` |
| `~/.claude/settings.json` | `enabledPlugins` gained `frontend-design@anthropic-plugin-directory` (written by the plugin installer) | `claude plugin uninstall …` |

No tracked repository file was changed. `git status` is clean. Two builds rewrote tracked output during testing; `framework-map.html` was restored with `git checkout` (see section 5).

### Playwright MCP

The tracked `.mcp.json` starts the server with `cmd /c npx`, which only works on Windows. A plain `npx` command would work on Linux but not on native Windows, so no single stdio entry serves both. The tracked file is left as it is and a local-scope server of the same name takes precedence here:

```
<fnm default bin>/npx -y @playwright/mcp@0.0.85 --headless --browser chromium \
  --allow-unrestricted-file-access --output-dir .playwright-mcp
env PATH=<fnm default bin>:/usr/local/bin:/usr/bin:/bin
```

- Version stays pinned at `@playwright/mcp@0.0.85`, the same as the tracked file. The server reports itself as Playwright `1.66.0-alpha-2026-11-09`.
- `--browser chromium` is added because the default Chrome channel is not installed.
- `claude mcp list` warns that `playwright` is defined in two scopes. That is expected.
- A cross-platform tracked entry is possible later by adding `@playwright/mcp` as a dev dependency and launching it with `node`. That changes a lockfile and needs approval.

The claude.ai `playwright-mcp` connector points at a GitHub page and returns HTTP 422. It was left alone.

## 5. Smoke tests

### Runtime contexts

Tested with a clean environment (`env -i`, system PATH only):

| Context | node / npm / npx | python3 | uv | Result |
|---|---|---|---|---|
| Login shell (`bash -lc`, `sh -lc`) | v22.23.5 / 10.9.9 / 10.9.9 | 3.12.3 | 0.13.10 | pass |
| Interactive shell (`bash -ic`) | same | 3.12.3 | 0.13.10 | pass |
| Non-interactive shell (`bash -c`) | inherits the parent's PATH; not found from a bare environment | 3.12.3 | inherits | by design |
| MCP launcher | absolute `npx` plus explicit PATH; server connected and took a snapshot | n/a | n/a | pass |
| Claude Code subprocess | not found in the session that was already running; needs a restart | 3.12.3 | found | **pending re-login** |
| VS Code terminal | not tested from here | | | **pending re-login** |
| `python` (bare) | n/a | not found in any context | | **pending** `python-is-python3` |

After logging out and back in, run this in a VS Code terminal and in a new Claude Code session:

```
bash -c 'node -v; npm -v; npx -v; python --version; uv --version'
systemctl --user show-environment | grep ^PATH
```

If VS Code launched from the dock still lacks Node, the fix is one line in `~/.config/environment.d/` setting the same PATH entry.

### Repository checks

| Check | Result | Classification |
|---|---|---|
| `framework-map`: `tsc --noEmit` | pass | |
| `framework-map`: `vitest run` | 25 files, 523 tests pass | |
| `tool-discovery`: `python3 -m unittest discover` | 23 tests pass | |
| `framework-map`: `npm test` | fails, `python: not found` | environment; fixed by `python-is-python3` |
| `framework-map`: validate, contrast | pass, no faults, no findings | |
| `framework-map`: build (tsc, validate, contrast, vite, publish) | pass, 3.01 MB | |
| `framework-map`: `npm run touch` | every check passed | |
| `framework-map`: `npm run accessibility` | every check passed | |
| `framework-map`: `npm run screenshots` | all screenshots saved; 4 failures, each a role-lens `label.segment` control of 99 by 32 px, under the 44 px minimum | repository; a CSS size, not a launch or rendering fault |
| `obelisk-r3f`: typecheck, build | pass | |
| `obelisk-r3f`: `npm run verify` | 53 failures, led by "832 tools drawn, the graph holds 805" | repository; the reference predates the matrix update in `c28533e` |
| infographics: typecheck, build | pass; build output is byte-identical to the committed file | |
| infographics: `check` (browser), `check:ledger`, `check:tokens` | pass: 26 pages, 180 cross-references, 336 ledger rows | |
| Playwright MCP | navigate to `framework-map.html`, title "Agentic OS tool framework map", accessibility snapshot returned, 0 console errors | pass |

One further repository finding: the committed `framework-map.html` is stale. It was built from `5b03a65` with uncommitted changes and data of 23 Nov; a fresh build from `main` differs in 2,218 lines (plate width 836 to 875). The rebuilt file was not kept.

No application code was changed to make a check pass. Full output of every check is in `logs/`.

## 6. Claude Code skills, plugins and MCP

### Skills

All 53 project skills in `skills-lock.json` are on disk and were compared to their sources by git tree:

| Source | Skills | Result |
|---|---|---|
| `mattpocock/skills` at `5863806` | 38 | identical to the locked commit |
| `CloudAI-X/threejs-skills` | 13 | identical to upstream `0e18186` (2026-10-19) |
| `pbakaus/impeccable` | 1 | identical to upstream `d41d9860b` (2026-11-16); upstream has moved on since |
| `nextlevelbuilder/ui-ux-pro-max-skill` | 1 | identical to upstream `b6a7900` (2026-11-15); upstream has moved on since |

Nothing was reinstalled or upgraded. The lockfile's `computedHash` values could not be reproduced (the algorithm of the `skills` CLI is not recorded), so the tree comparison is the evidence.

| Priority skill | State |
|---|---|
| grilling, domain-modeling, tdd, prototype, code-review, research | load in the session and can be invoked by the model |
| impeccable, ui-ux-pro-max, the 13 threejs skills | load in the session |
| wayfinder, to-spec, to-tickets, implement, implement-spec, triage, grill-with-docs, grill-me, handoff | present and identical to source; marked `disable-model-invocation`, so an operator starts them with a slash command. Not yet run on this machine |
| frontend-design (plugin) | installed and enabled; first load is on the next session |

### Plugins

`frontend-design@anthropic-plugin-directory` is the exact id that `.claude/settings.json` enables. That marketplace is built into Claude Code as the Anthropic Directory. The copy in `claude-plugins-official` has the same name, author (Anthropic), description and version 1.1.1. The built-in id was installed, so the project setting applies without change.

Synced from the account: `cowork-plugin-management`, `design`, `diagram-design`. No hooks, user agents or user commands exist.

### MCP servers

| Server | State |
|---|---|
| `playwright` (local override, pinned 0.0.85) | connected; snapshot verified |
| `playwright` (tracked, `cmd /c`) | Windows only; shadowed here |
| claude.ai Claude Docs, Figma, Google Drive, Google Calendar, Gmail | connected |
| claude.ai Canva | needs authentication |
| claude.ai playwright-mcp | misconfigured at account level; unused |

## 7. Mapping to tool matrix ids

Ids, tiers and clusters are quoted from `tool-discovery/tool-matrix.csv` as they stand. Nothing was added to the matrix and no status was set. "Usable" is a partner's attestation, so no tool here is implemented; the table is evidence for a later promotion. The evidence column is not a probe schema.

| Matrix id | Tier / cluster | Findable | Available | Invokable | Evidence collected |
|---|---|---|---|---|---|
| `ubuntu-24-04-lts` | T0 / 0E | yes | yes | yes | `/etc/os-release` |
| `uv` | T0 / 0G | yes | yes | yes | `uv --version` → 0.13.10 |
| `vitest` | T0 / 0G | yes | yes | yes | lockfile 5.1.0; 523 tests ran |
| `npm-audit` | T0 / 0G | yes | yes | not run | ships with npm 10.9.9 |
| `github` | T0 / 0G | yes | yes | yes | `git ls-remote origin` |
| `claude-code` | T2 / 2A | yes | yes | yes | `claude --version` → 2.1.332 |
| `claude-code-skills`, `skills-skill-md` | T1 / 1A | yes | yes | yes | 53 skills in `.claude/skills/` |
| `mattpocock-skills-library` | T1 / 1A | yes | yes | yes | 38 skills at `5863806` |
| `grill-me-mattpocock-skills`, `grill-with-docs` | T5 / 5C | yes | yes | not run | slash-command skills |
| `threejs-skills`, `ui-ux-pro-max` | T1 / 1A | yes | yes | yes | source comparison |
| `claude-code-plugins` | T1 / 1B | yes | yes | yes | `claude plugin list` |
| `frontend-design-plugin` | T3 / 3E | yes | yes | next session | plugin 1.1.1 enabled |
| `playwright` | T3 / 3D | yes | yes | yes | lockfile 1.65.1; browser checks ran |
| `playwright-mcp-microsoft-playwright-mcp` | T3 / 3D | yes | yes | yes | local MCP config; page snapshot |
| `figma-mcp-official` | T3 / 3E | yes | yes | not run | connector reports connected |
| `three-js`, `react-three-fiber` | T3 / 3G | yes | yes | yes | lockfiles; prototype build |
| `obsidian`, `obsidian-vault-as-git-repo` | T4 / 4G | no | no | no | package downloaded, not installed; no vault yet |
| `claude-code-hooks` | T1 / 1D | no | n/a | n/a | none configured |
| `skills-cli-npx-skills` | T1 / 1B | no | n/a | n/a | not installed; only its lockfile is present |
| `docker`, `docker-compose`, `sqlite`, `llama-cpp`, `ollama` | T0–T4 | no | no | no | deferred |

Present on the workstation with no matrix row: Node.js, npm, fnm, Git, GitHub CLI, VS Code, Python, impeccable, and the planned stack libraries (Next.js, React, Tailwind, Zod, TypeScript). They are listed here only; adding rows is a matrix decision.

Decision-class notes for the lint of ticket 04, should these be promoted: `frontend-design-plugin`, `figma-mcp-official`, `three-js` and `claude-code-plugins` are "Core later"; `grill-with-docs`, `threejs-skills`, `ui-ux-pro-max` and `react-three-fiber` are "Optional / benchmark". None is in a class that lint reports as a finding.

## 8. Remaining blockers

### Operator steps (privileged)

```
# 1. bare `python` for the existing npm scripts
sudo apt install python-is-python3

# 2. Obsidian
sudo apt install ~/AI/artifacts/workstation-bootstrap/downloads/obsidian_1.15.1_amd64.deb

# 3. memory qualification (read-only)
sudo dmidecode -t memory | grep -E 'Number Of Devices|Locator:|Size:|Speed:|Part Number:'
```

Expected from step 3: four populated slots of 32 GB, part `CMK64GX5M2D6000Z40`. "Configured Memory Speed" is the operating speed; "Speed" is the rated one.

Then log out and in, and run the context check in section 5.

### Windows asset recovery (proposed, nothing done yet)

The Windows volume is `/dev/nvme0n1p3`: NTFS, 500 GB, not BitLocker, not mounted, not in `/etc/fstab`. Reading it needs root, so its contents were not inspected.

1. **Check that it is safe.** `sudo ntfs-3g.probe --readonly /dev/nvme0n1p3; echo $?`. Exit 0 means it can be mounted read-only. Exit 14 means Windows is hibernated or Fast Startup left it locked: stop, boot Windows, run `powercfg /h off`, shut down fully, and start again. Never use `ntfsfix`, `-o force` or `remove_hiberfile`.
2. **Mount read-only.** `sudo mkdir -p /mnt/win && sudo mount -t ntfs3 -o ro,noatime,uid=1000,gid=1000 /dev/nvme0n1p3 /mnt/win`.
3. **List before copying.** `ls /mnt/win/Code /mnt/win/Kierkegaard`, and for each repository `git -C <path> log -1 --oneline`, `git -C <path> status --short | wc -l`, `git -C <path> branch -vv`, `git -C <path> stash list`.
4. **Copy.** `rsync -a --exclude node_modules --exclude .next --exclude dist --exclude '.env' --exclude '.env.*' --exclude '*.pem' <source>/ <target>/` for:
   - `/mnt/win/Code/FounderOS` → `~/Code/FounderOS`, then `git -C ~/Code/FounderOS cat-file -t e26392c` and `git fsck`
   - `/mnt/win/Code/el_nino` → `~/Code/reference/el_nino` (also public on GitHub)
   - `/mnt/win/Kierkegaard` → `~/Code/reference/Kierkegaard`
   - `/mnt/win/Code/roadmap/.scratch/handout/` → `~/Code/roadmap/.scratch/handout/` (gitignored, so no tracked change)
5. **Check the Windows roadmap clone** for unpushed branches, stashes and other ignored folders (`.scratch/rm-ai-adoption/`). The handoff note names a branch `trader_role` that is not on the remote.
6. **User-level Claude Code assets**, only if wanted: `Users/<name>/.claude/CLAUDE.md` and `projects/*/memory/`. Not `.credentials.json`, not `.claude.json`, nothing else from the profile.
7. **Unmount.** `sudo umount /mnt/win`.

Files copied from a Windows checkout may show as modified because of line endings and file modes. Compare with `git status` before trusting a working tree; the `.git` history is unaffected.

### Blocked work

| Blocker | Blocks |
|---|---|
| FounderOS not on this machine | re-reading the audit against `e26392c`; later extraction |
| `.scratch/handout/` (Jarvis prototype) absent | ticket 08, the only open ticket |
| Obsidian not installed | the open check in ticket 05 on how Obsidian writes lists |
| Research findings live on three unmerged remote branches | readable with `git show origin/research/…`; no action needed |

## 9. Deferred Tier 0B backlog

Not installed, configured or downloaded:

- Mesa / Vulkan userspace readout and the pinned GPU driver tuple
- ROCm / HIP compute stack
- llama.cpp `llama-server` and any other inference runtime (`llama-cpp`, `ollama` rows)
- Model weights and the offline kit
- PyTorch GPU environments and fine-tuning frameworks
- Vector, graph and relational databases (Qdrant, Neo4j, Postgres), Phoenix
- Docker and Compose (`docker`, `docker-compose` rows); no current ticket needs them
- SQLite and `better-sqlite3`; the derived index belongs to the next increment
- The qualification gates of section 9 of the workstation specification (inventory and stability, inference compatibility, performance matrix, and the rest)

## 10. Recommended next actions

1. Run the three privileged steps and the re-login check in section 8.
2. Approve and run the Windows recovery procedure; confirm FounderOS at `e26392c`.
3. Start a fresh Claude Code session and run `/wayfinder` once to qualify the slash-command skills and the frontend-design plugin.
4. Update the paths in `map.md` and tickets 02 and 03 from `C:\…` to their Linux locations (tracked change, needs approval).
5. Close the Obsidian list-style check in ticket 05.
6. Work ticket 08 with the recovered Jarvis prototype.
7. Open the health-check ticket named under "Not yet specified", using section 7 as input, then assemble the spec.
8. Separately, decide on the three repository findings in section 5: the role-lens control size, the stale obelisk reference, and the stale `framework-map.html`.
