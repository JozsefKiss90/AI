# Routing runs (ticket 08 B), scored by ../2026-12-09-model-compare/score.py

Runs live in `../2026-12-09-model-compare/runs/b-*` (run-one.sh writes there). base = Qwen3.8 alone (guard config); routed = same guard + `opencode-routed.jsonc` (title, explore → llama-coder-hybrid).

| run | wall_s | opencode_rc | suite | tests | mutation | tool_calls | tool_errors | edits | npm_test_calls | out_tok | reasoning_tok | diff |
| b-base-r1 | 136 | 0 | pass | 1429 passed , 3 skipped | caught | 10 | 0 | 2 | 1 | 2951 | 0 |  2 files changed, 26 insertions(+), 1 deletion(-) |
| b-base-r2 | 149 | 0 | pass | 1431 passed , 3 skipped | caught | 11 | 1 | 3 | 1 | 3169 | 0 |  2 files changed, 43 insertions(+), 1 deletion(-) |
| b-base-r3 | 173 | 0 | pass | 1430 passed , 3 skipped | caught | 13 | 2 | 2 | 1 | 3874 | 0 |  2 files changed, 47 insertions(+), 1 deletion(-) |
| b-routed-r1 | 170 | 0 | pass | 1430 passed , 3 skipped | caught | 10 | 0 | 2 | 1 | 3661 | 0 |  2 files changed, 48 insertions(+), 1 deletion(-) |
| b-routed-r2 | 154 | 0 | pass | 1430 passed , 3 skipped | caught | 10 | 0 | 2 | 1 | 3231 | 0 |  2 files changed, 48 insertions(+), 1 deletion(-) |
| b-routed-r3 | 131 | 0 | pass | 1430 passed , 3 skipped | caught | 10 | 0 | 2 | 1 | 2831 | 0 |  2 files changed, 50 insertions(+), 1 deletion(-) |

## Requests per run (unit journals)

```
b-base-r1 main_requests=9 helper_requests=0
b-routed-r1 main_requests=9 helper_requests=1
b-base-r2 main_requests=9 helper_requests=0
b-routed-r2 main_requests=7 helper_requests=1
b-base-r3 main_requests=9 helper_requests=0
b-routed-r3 main_requests=9 helper_requests=1
```
