# Plan: a local Qwen route for the TS roadmap, Phases 5–6

Date: 2026-12-08. Status: **proposed**. Nothing in the TS repo has been changed.
Target repo: `JozsefKiss90/TS`, branch `lesson-0016-evidence-enters-the-loop` (ROADMAP read on 2026-12-08).
Where to put it once the repo is cloned: `.scratch/qwen-local-route/PLAN.md` (the repo's local issue-tracker convention).
Depends on: steps 1–4 of `~/AI/artifacts/local-model-setup/PLAN.md` (Vulkan llama.cpp, with the Qwen3-Coder profile qualified).

---

## 1. Where the roadmap stands

| Phase | State | What matters for Qwen |
|---|---|---|
| 0–3 | complete | A `ModelGateway` port with `AnthropicGateway` / `FakeGateway` / `SeededFakeGateway` adapters. Lab 12's interpreter is the engine (ADR 0001: skip LangGraph.js, keep the port) |
| 4 | complete 2026-10-31 | `benchmark-v1` frozen by hash (ADR 0003), with baseline, `gate()` and `promote()`. **Runs on a fake only** (user decision 2026-10-30: "no budget") |
| 5 | not opened | Planned as "The Claude Agent SDK"; must answer to `benchmark-v1` |
| 6 | ⛔ gated | Needs a **live** benchmark that shows the single-agent ceiling. The roadmap says it "stays unmet until a live benchmark run exists, which needs a budget" |

What follows from this: a local model makes live runs **cost no money**, which removes the blocker recorded for Phase 6. It also reverses the 2026-10-30 decision, so it needs an ADR, not a silent edit.

## 2. Decisions for the owner (before any roadmap edit)

| # | Decision | Recommended | Recorded as |
|---|---|---|---|
| D1 | Allow live runs against a **local** model (no money, no cloud fallback) | Yes, local only | ADR 0004 |
| D2 | Use the Qwen Code SDK (`@qwen-code/sdk`) as Phase 5's SDK in place of "The Claude Agent SDK" | Yes. Keep the Claude Agent SDK only as an optional later comparison | ADR 0004 (scope) + ROADMAP |
| D3 | A promotion rule for a **live** baseline (ADR 0003's "ten runs, identical bytes" can't hold for a live model) | A statistical rule, see §5 | ADR 0005 |
| D4 | The baseline model profile | `Qwen/Qwen3-Coder-30B-A3B-Instruct` Q4_K_M on llama.cpp Vulkan, with `Qwen3.8-27B` as the second profile for the ceiling check | ADR 0004 appendix (profile file) |
| D5 | Where Qwen-Agent fits | Reference only: it's Python, and the roadmap keeps Python in its own territory | ROADMAP standing thread |

## 3. Proposed ROADMAP changes

### 3.1 Phase 4: not reopened
Phase 4 stays complete. Add one line under its consequence note:
> *Amended by ADR 0004 (proposed): from Phase 5, live runs against a pinned local model are allowed. Phase 4's numbers stay harness measurements.*

### 3.2 Phase 5: renamed and re-sequenced
**New title:** *Phase 5 — The live loop and the Agent SDK (Qwen, local)*. Gated on Phase 4 exit (met) and on ADR 0004 being accepted.

**Goal (same intent as before):** meet an agent SDK as a layer whose absorbed responsibilities you can already name, now argued from a **live** benchmark instead of a fake.

**Sequence rule, applied as before:** the hand-written version comes before the library. The hand-written live gateway (0028) and the live benchmark (0029) come before the SDK (0030–0031).

**Prerequisites:**
- Workstation: steps 1–4 of the local plan pass, and the profile file records the measured peak VRAM, the context limit and the tool-call check results.
- Pin the exact `llama.cpp` build, GGUF sha256 and `@qwen-code/sdk` version. Check the SDK's interfaces against the current docs in the session (Article IV.1–2).

| # (prov.) | Lesson | Lab (prov.) | The win |
|---|---|---|---|
| 0028 | The Local Gateway | `17-local-gateway` | `OpenAICompatGateway` behind the unchanged `ModelGateway` port, talking to `llama-server`'s `/v1/chat/completions`. Boundary parse with Zod (tool `arguments` arrive as a JSON **string**). `finish_reason` → `StopCause` (`stop` → completed, `tool_calls` → wants_tool, `length` → the max-tokens arm). Fixtures recorded from llama-server and replayed offline, in lab 08's style. A **model-profile line** added to the trace (model ID, GGUF sha256, quant, runtime build, chat-template hash, sampling, seed); older traces don't need it. `costReport` gains a `local` price row at $0, plus GPU-seconds and wall time. Regression proof: the tests of labs 08/11/12/14/16 stay unchanged |
| 0029 | The First Live Benchmark | `16-benchmark` continues (or `17`) | `benchmark-v1` (same hash) run through `runTrials` on the local profile with n = 20 and k = 4. Every trial's replies are recorded so it can be replayed. The numbers are labelled **model measurement**, with the profile. A separate live baseline, `baselines/benchmark-v1.live-qwen3-coder.json`, under ADR 0005. `gate()` compares it with its own baseline, never the fake's. Measured: pass rate and pass^k per task, tool-protocol validity (target ≥ 95%), and tokens and GPU-seconds per trial |
| 0030 | The Agent SDK, Evaluated | `18-agent-sdk` | `@qwen-code/sdk`'s `query()` behind a `NamedLoop` signature, pointed at the same `llama-server`. Hermes's tools exposed through `createSdkMcpServer` (lab 09's server via `mcpServers`). `canUseTool` mapped onto lab 07's `gateToolCall` (held → park, never auto-approved). Which-layer-moved measured as in 0020 and 0023. Lab 12's tests and the live `benchmark-v1` run through it |
| 0031 | Adopt, Wrap, or Keep | `18-agent-sdk` continues | One adopt/wrap/skip decision per subsystem (loop, tools, permissions, budgets, deadline, trace, evidence), argued from the 0029 and 0030 numbers and written as ADR 0006 |

**Exit criteria:** a written adopt/wrap/skip decision per subsystem, argued from live measurements, and the live `benchmark-v1` passes its gate through whatever was adopted.

### 3.3 Phase 6: entry criterion amended, not weakened
Keep the hard gate. Replace the "needs a budget" consequence with:
> *Live runs on the local profile (ADR 0004) can open this gate. Before a failure counts as the single-agent loop's ceiling, the same task is rerun on a larger profile: Qwen3.8-27B, the 70B offload lane, or one approved Claude spot run. If the larger model passes, the blocker is model size, not the single-agent design, and the gate stays shut.*

Add the local hardware facts as constraints:
- One GPU at concurrency 1: "agents" run one after another, so coordination costs wall time and GPU-seconds.
- Two roles on the same weights are not independent graders (Hermes ADR-0009: the grader is never the thing it grades).

### 3.4 Standing threads
- **Mock-first cost route:** replace "the user currently holds no API key" with: *offline by default; live runs use the pinned local profile (ADR 0004); no cloud fallback.*
- **New thread, model profiles:** every live number carries its profile. A profile change means a new baseline, never a silent swap (fail closed).
- **New thread, Qwen-Agent:** a reference for Qwen's tool-call format when debugging the gateway, not a dependency.

## 4. Lab 17 design notes (the local gateway)

| Port concept | Anthropic wire (today) | OpenAI-compatible wire (llama-server) |
|---|---|---|
| `Turn {from:"operator"}` | `user` text | `{role:"user", content}` |
| `Turn {from:"model", calls}` | `assistant` with `tool_use` blocks | `{role:"assistant", content, tool_calls:[{id, type:"function", function:{name, arguments:"<json string>"}}]}` |
| `Turn {from:"tools", results}` | `tool_result` blocks inside a user message | one `{role:"tool", tool_call_id, content}` message **per result** |
| `ToolSpec.inputSchema` | `input_schema` | `tools:[{type:"function", function:{name, description, parameters}}]` |
| `ToolOutcome.failed` | `is_error` | no wire field. Prefix the content instead (decide once and test it) |
| `StopCause` | `stop_reason` | `finish_reason` |
| usage | `input_tokens`/`output_tokens` | `usage.prompt_tokens`/`completion_tokens` |
| request id | header | the response's `id` |
| streaming/cancel (lesson 0009) | SSE events | SSE `chat.completion.chunk`. Check that aborting frees the server's slot |

Server flags for the lab profile: `--jinja` (tool calls), `-np 1`, `--host 127.0.0.1`, `--api-key-file`, a fixed `--seed`, and temperature 0 for benchmark runs. GPU inference isn't bit-exact across builds even at temperature 0, so **recorded replies stay the source of determinism**: any live trial can become a fixture for `SeededFakeGateway`.

Fixtures to record (mirroring lab 08): plain answer, tool ask, tool answered, malformed tool arguments, unknown tool name, context overflow, no auth (401), cancelled stream.

## 5. ADR drafts (outlines)

**ADR 0004: live runs on a pinned local model.** Context: the 2026-10-30 fake-only decision, and Phase 6 blocked on budget. Decision: allow live runs against `llama-server` on the workstation, using a pinned profile only, local only, with no cloud fallback. Phase 5 uses `@qwen-code/sdk`. Consequences: live numbers are model measurements tied to one profile, and the fake stays the default for tests.

**ADR 0005: promotion rule for a live baseline.** Byte identity is impossible. Proposed rule (the thresholds are owner decisions):
- The benchmark hash and the profile hash are unchanged.
- 3 consecutive series of n = 20 per task.
- Each series' pass rate per task falls within the first series' 95% interval (Wilson), and no (task, grader) failure mode missing from the baseline appears above a set frequency.
- Tool-protocol validity ≥ 95% across the series.

For live runs, `gate()` compares rates and failure modes, not seeds.

**ADR 0006: adopt/wrap/skip for `@qwen-code/sdk`.** Written in 0031, from measurements.

## 6. Order of work

1. Workstation: steps 1–4 of the local plan (outside TS).
2. The owner accepts D1–D5 → ADR 0004 (and a 0005 draft) on a branch, plus the ROADMAP amendment above.
3. Lesson 0028 / lab 17: the gateway, fixtures, the trace profile line and the cost row.
4. Lesson 0029: the first live benchmark; ADR 0005 accepted with real numbers.
5. Lessons 0030–0031 / lab 18: the SDK evaluation and ADR 0006.
6. The Phase 6 gate check, with the larger-profile rerun rule.

## 7. Risks

| Risk | Mitigation |
|---|---|
| llama.cpp parses tool calls from the Qwen3-Coder template differently than expected | Fixtures for malformed and unknown tools; pin the build; use a `--chat-template-file` override if needed |
| Live pass rates on `benchmark-v1` are low | That's a finding for 0029, not a failure; run the ceiling check before Phase 6 |
| `@qwen-code/sdk` runs its own loop and bypasses budgets and deadlines | Wrap it behind `NamedLoop`, keep the supervisor's bounds, and measure it in 0030 |
| The SDK depends on a CLI subprocess or on provider config different from what's expected | Check in the session before 0030 (Article IV); fall back to "keep the port" |
| The trace schema change breaks older traces | Make it an added, optional line in the parser; old recordings replay unchanged (regression test) |
| The GPU is busy with other work during runs | Benchmark runs take the single slot, with no other model loaded |
