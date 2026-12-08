# 06: OpenCode provider and qualification on a throwaway clone

Spec: `artifacts/local-model-setup/SPEC.md`

**What to build:** OpenCode able to use the local coder as an OpenAI-compatible provider, and shown to complete a real coding loop safely: on a throwaway clone of `agentic-os`, never on the real repo, with approval prompts on.

**Blocked by:** 05 `llama-coder` user service

**Status:** done

- [x] Provider schema checked against the current OpenCode provider docs before the config is written
- [x] Custom provider using the OpenAI-compatible AI SDK adapter, base URL of the local `/v1`, model id `local-coder`, context limit 32768
- [x] API key read from a file or environment variable; it does not appear in the OpenCode config
- [x] OpenCode permissions: `bash` and `edit` ask for approval
- [x] `agentic-os` cloned into the benchmarks folder; OpenCode asked for a small edit plus `npm test`
- [x] Transcript shows it reading files, editing, running the tests and reporting the result
- [x] Nothing changed outside the clone (real repo `git status` clean, no stray new files); nothing pushed
- [x] Transcript and outcome saved under a dated benchmark folder

Evidence: `benchmarks/2026-12-08-opencode-qualification/GATE.md`. Note: OpenCode v2 renamed the `bash` permission to `shell`.
