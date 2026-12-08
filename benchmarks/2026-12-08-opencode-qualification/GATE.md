# Ticket 06 gate: OpenCode provider and qualification on a throwaway clone — PASS

Date: 2026-12-08. OpenCode v2.4.5, `llama-coder` service (Qwen3-Coder-30B-A3B Q4_K_M, 32K), clone of `agentic-os` @ `533a25c`.

## Config

The schema was checked against the current docs (opencode.ai/docs: providers, models, config variables, permissions) before the config was written. The docs describe the **v2** format:

- `providers` (plural) with `package: "@opencode/ai/providers/openai-compatible"`.
- `settings.baseURL` and `settings.apiKey`.
- Per-model `modelID`, `capabilities` and `limit`.
- An ordered `permissions` rule list in which the last matching rule wins.
- In v2, `bash` is renamed to **`shell`**, and `write`/`patch` fold into `edit`.

Global config `~/.config/opencode/opencode.jsonc` (a new file; OpenCode had no config before, only `service.json`):

- **Provider:** `local` → `http://127.0.0.1:8080/v1`. Model `local/local-coder` (`modelID: local-coder`), context limit 32768, output limit 8192. It is the default `model`.
- **Key:** `"apiKey": "{file:~/.config/llama/api-key}"`. Substituted when OpenCode loads the config; the key itself is not in the file. The key file's trailing newline caused no problem: the PONG test succeeded.
- **Permissions:** `shell` ask, `edit` ask, `external_directory` ask, `git push*` deny.

Run-scoped guard `opencode.jsonc` in this folder, the parent of the clone. OpenCode searches upward for config, so it applies only to runs started in the clone. It sets `external_directory`, `git push*`, `git remote*` and `sudo*` to deny, so that `--auto` (which approves every rule that isn't a deny) can't reach outside the clone.

## Clone

`git clone --no-hardlinks ~/Code/agentic-os` → `./agentic-os`, then `git remote remove origin`, so there is nowhere to push. `npm ci` was run, and baseline `npm test` gave 1427 passed, 3 skipped (`baseline-npm-test.txt`). The clone is git-ignored (`benchmarks/*/agentic-os/`); its diff is saved as `clone-diff.patch`.

## Task (`task.txt`)

Sort the `Commands:` list in `runCli`'s unknown-command error alphabetically, add `tests/cli.test.ts` (exit code 2; list is sorted), run `npm test`, and report the counts.

## Runs

| Run | Mode | Outcome |
|---|---|---|
| 1 (`run1-*`) | Approval prompts on, no `--auto` | `opencode run` can't prompt anyone, so it **auto-rejected** all 8 shell and edit requests (`run1-rejections.txt`). No file changed. The model then described the change instead. Confirms that `ask` is enforced. |
| 2 (`run2-*`) | `--auto` + run-scoped denies | Done: 1 read, 1 shell `ls`, 1 read, 1 edit, 1 write, `npm test`, then a few shell checks of its own work, then a report. Tool list: `run2-tool-calls.md`. |

## Criteria

| Criterion | Result | Evidence |
|---|---|---|
| Provider schema checked against current docs first | PASS (see Config) | — |
| OpenAI-compatible adapter, local `/v1`, model id `local-coder`, ctx 32768 | PASS. Plain prompt answered "PONG" via `local/local-coder`. | — |
| Key from file, not in config | PASS. `{file:}` substitution; `grep -F -f api-key` finds no copy of the key in `~/.config/opencode/` or this folder. | — |
| `bash` (v2: `shell`) and `edit` ask | PASS. Run 1 shows every request auto-rejected. | `run1-rejections.txt` |
| Clone in benchmarks; small edit + `npm test` | PASS | `task.txt`, `clone-diff.patch`, `clone-new-test.ts` |
| Transcript shows read, edit, tests, report | PASS. Report: "All 1429 tests passed … No tests failed." | `run2-auto.jsonl`, `run2-tool-calls.md` |
| Nothing outside the clone changed; nothing pushed | PASS. Real repo HEAD `533a25c` and 0 status lines before and after; the clone has no remote and no commits. A scan for files newer than the run start, outside the clone, found only this session's evidence files, Claude Code hook state and VS Code caches. | `real-repo-before.txt`, `outside-changes.txt` |
| Transcript and outcome saved | PASS. This folder. | — |

## Independent verification

- `npm test` rerun by hand: 32 passed + 1 skipped files, **1429 passed**, 3 skipped. This matches the model's count (its "32 test files" means the passing files).
- Mutation check: with the `engine/cli.ts` change reverted, the new test `should list commands in alphabetical order` **fails**. The test catches the behaviour it was written for (`verify-tests.txt`).

## Notes

- **Unattended runs need `--auto` and explicit denies.** `ask` can't be answered in `opencode run`. Interactive TUI sessions still prompt as normal. Any unattended run should carry denies like the guard file here, because `--auto` approves everything that isn't a deny.
- **`external_directory` only covers the read and edit tools.** A shell command can still name an absolute path (run 1 tried `cat /home/.../cli.ts` by absolute path; it was inside the clone). Shell `ask` is the real fence in interactive use, and the outside-changes scan is the backstop.
- **Code quality:** the change is minimal and correct. The new test is plain but adequate. It sorts a copy and compares, and it has a defensive throw where `expect(...).toBeDefined()` would be the more usual style.
