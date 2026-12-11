# Ticket 08 Scenario D: CPU embedding model for code search: REJECT (no follow-up ticket now)

Date 2026-12-11 · llama.cpp b13070, CPU only (`DEVICE=none`, 16 threads) · Ryzen 9 9950X, 123 GiB RAM · corpus `~/Code/agentic-os` @ `533a25c` (clean; `*/repo-commit.txt`, `*/repo-status.txt`)

**Verdict: reject.** An embedding server on the CPU is cheap: EmbeddingGemma 2 indexes agentic-os in 3.2 min, peaks at 822 MiB RSS, uses no VRAM and answers a query in 42 ms. But on 10 hand-written questions it finds only one more answer file than a plain BM25 keyword search over the same chunks (hit@5 9/10 vs 8/10), and BM25 puts the right file first more often (6 vs 5). The runner-up, Qwen3-Embedding-0.6B, does worse than BM25 (7/10). OpenCode's agent already searches with grep and glob, so one extra hit out of 10 does not justify a service plus an MCP server or plugin. **No follow-up ticket for the OpenCode integration now.**

Nothing runs afterwards: no unit or profile in `profiles/` (both profiles were moved here as evidence). The Qwen GGUF is deleted. The 300 MB EmbeddingGemma 2 GGUF is listed in MANIFEST as kept for later. `tools/code-search.py` stays, with tests, so the check can be repeated.

## Pick

From Hugging Face on 2026-12-11 (GGUF embedding repos by downloads, plus code-specific ones). Both architectures are in b13070 (`strings libllama.so`: `gemma-embedding2`, `qwen3`).

| Model | Licence | Q8_0 file | Context | Published MTEB-Code | Outcome |
|---|---|---|---|---|---|
| **EmbeddingGemma 2** (`ggml-org/embeddinggemma-2-GGUF` @ `6ea3e3a3`) | Apache-2.0 | 296 MiB (270M text backbone, 768-d) | 8K | 78.68 (Google's card) | Primary: highest code score, smallest |
| **Qwen3-Embedding-0.6B** (`Qwen/Qwen3-Embedding-0.6B-GGUF` @ `370f27d7`) | Apache-2.0 | 610 MiB (1024-d) | 32K | not on its card (MTEB multilingual 64.33, eng 70.70) | Runner-up, measured on the same questions |
| jina-code-embeddings 0.5b/1.5b | CC-BY-NC-4.0 | | | | Dropped: non-commercial licence |
| nomic-embed-code (7B) | | ~7 GiB Q8 | | | Dropped: too slow to index on a CPU |

Both downloads matched their LFS sha256 (MANIFEST rows).

## Setup

- `tools/code-search.py` (stdlib only; tests in `tools/tests/test_code_search.py`, 5 tests against the fake server, which now serves `/v1/embeddings`). It indexes every git-tracked text file in windows of 60 lines that overlap by 10, capped at 6,000 characters. A longer line is cut into pieces of its own. Files over 256 KiB are left out and listed: here the 10 generated `.archify/*/analysis/{raw-facts.json,repo.analysis.html}` reports, 1.1–2.6 MB each. Their single lines reach 700K characters; the first run hit llama-server's "input (22695 tokens) is too large" refusal, which the tool reports instead of truncating.
- Each model uses the query and document prompts from its card (`PRESETS`): Gemma `task: code retrieval | query: …` / `title: <path> | text: …`, Qwen `Instruct: … Query:…` / `<path>\n…` with `--pooling last`.
- The server comes from `profile-local-embed-*.env` through `llama-launch.sh … --embedding`, port 8084, 8K context, `UBATCH_SIZE=8192` (one chunk per micro-batch), `CACHE_RAM_MIB=0`. Driver: `run-embed.sh <gemma|qwen>`.
- Baseline: Okapi BM25 (k1 1.2, b 0.75) over the same chunks and paths, with camelCase split. It stands in for the lexical search an agent already does with grep.
- Questions (`questions.json`): 10 questions about agentic-os's engine, each with one known answer file. I wrote them from the files' header comments, paraphrased so that they do not reuse the files' identifiers. A hit is the answer file among the top 5 distinct files (each file ranked by its best chunk).

## Results (`summary.md`, `*/index-stats.json`, `*/eval.json`)

| | EmbeddingGemma 2 | Qwen3-Embedding-0.6B | BM25 |
|---|---|---|---|
| hit@5 | **9/10** | 7/10 | 8/10 |
| answer ranked first | 5/10 | 5/10 | 6/10 |
| MRR@5 | 0.70 | 0.58 | 0.67 |
| Index (1,097 files, 1,784 chunks, 2.08 M chars) | 193 s (9.2 chunks/s) | 300 s (6.0 chunks/s) | instant |
| Server RSS loaded → peak while indexing | 495 → 822 MiB | 1,652 → 1,854 MiB | 0 |
| Query, median of 10 (embed + score, Python) | 42 ms | 70 ms | 2 ms |
| Index file (vectors as JSON, not committed) | 32 MB | 41 MB | none |
| Lowest MemAvailable while indexing | 118,876 MiB | 118,647 MiB | |
| VRAM / GTT | none: GTT unchanged at 16.8 MiB; whole-card VRAM moved ≤ 17 MiB (desktop) | same | none |

Per question (rank of the answer file, "miss" = not in the top 5):

| Answer file | Gemma | Qwen | BM25 |
|---|---|---|---|
| `engine/core/write-files.ts` | 1 | 1 | 1 |
| `engine/core/git.ts` | 2 | 1 | 1 |
| `engine/read/cache.ts` | 2 | miss | miss |
| `engine/read/csv.ts` | 2 | 1 | 1 |
| `engine/commands/prune.ts` | 1 | 1 | 1 |
| `engine/commands/retire.ts` | 1 | 1 | 1 |
| `engine/translate/frontmatter-splice.ts` | 1 | miss | 5 |
| `engine/commands/lint-moves.ts` | miss | miss | miss |
| `engine/commands/sync-matrix.ts` | 1 | 2 | 2 |
| `engine/read/partners.ts` | 2 | 3 | 1 |

- Gemma's only gain over BM25 is `cache.ts`. That question ("rebuild its in-memory data") shares no rare word with the file. Gemma also ranks `frontmatter-splice.ts` first where BM25 has it fifth. Where Gemma is second, the file above is usually the matching test or a sibling file, such as `tests/git-environment.test.ts` or `engine/schema/partners.ts`, which an agent would also find useful.
- Two of Qwen's three misses (`cache.ts`, `frontmatter-splice.ts`) go to the 842 vault notes about tools: `vault/tools/sqlite-session-database.md` and `yaml-frontmatter.md` outrank the code.
- All three miss `lint-moves.ts`. Both embedding models return the state schema files instead. BM25 puts `README.md` first and the matching `tests/lint-moves.test.ts` second, so it nearly finds the file.

## OpenCode integration (Context7, `/anomalyco/opencode`, v2 docs)

Two ways exist. Neither was built, given the verdict:
1. **Local MCP server**: `"mcp": { "servers": { "code-search": { "type": "local", "command": [...], "environment": {...} } } }`. It needs a small MCP wrapper around `code-search.py query`.
2. **Plugin tool**: a local plugin folder listed in `"plugins": ["./plugins/code-search"]` whose `setup` adds a `code_search` tool through `ctx.tool.transform`. Its `execute` runs `code-search.py query` and returns the hits. This is less code than MCP.

Either one also needs the index kept fresh. Re-indexing takes 3 min per full run, and the tool has no incremental mode.

## When to revisit

- With a question set of 30 or more, or with questions written by someone who has not read the files, a gap of 3 or more hits over BM25 would justify the plugin-tool route (~1 day).
- Untested here: fusing BM25 and embedding ranks, and asking about the vault notes, where the wording varies more than in code.

## Limits

- Only agentic-os was indexed and questioned. The ticket's use case also names `~/AI`, but that is mostly Markdown evidence and a few tools, so the same trade-off is expected there; it was not measured.
- RAM was sampled (peak RSS, lowest MemAvailable) only while indexing. The queries add one 10-request burst, and RSS at the end of the run (`*/rss-end.txt`, VmHWM) equals the indexing peak.
- Each question has one answer file. A matching test or sibling file above it counts as a lower rank or a miss, which understates all three methods alike.
- 10 questions is a small sample: one question is 10 points of hit@5. The verdict rests on the gap being 0–1 question, not on exact rates.
- I wrote the questions after reading the files' headers. Paraphrasing reduces the shared words but cannot remove them, which may favour BM25.
- Query latency includes Python's cosine scoring over all 1,784 chunks (stdlib, no numpy), not split out from the server's embedding time; numpy or a vector store would lower it. Index time is the server's embedding work.
