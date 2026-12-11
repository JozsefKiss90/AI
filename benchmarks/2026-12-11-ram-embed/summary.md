| question (answer file) | EmbeddingGemma 2 | Qwen3-Embedding-0.6B | BM25 |
|---|---|---|---|
| How does a command make sure writing several files is all-or-nothing, and put things back if a rename fails halfway? (`engine/core/write-files.ts`) | 1 | 1 | 1 |
| What stops environment variables set by a git hook from pointing git at the wrong repository? (`engine/core/git.ts`) | 2 | 1 | 1 |
| When does the web app rebuild its in-memory data instead of answering from memory? (`engine/read/cache.ts`) | 2 | miss | miss |
| How are quoted cells that contain line breaks handled when reading the tool spreadsheet? (`engine/read/csv.ts`) | 2 | 1 | 1 |
| Which command deletes notes that dropped out of the matrix, and what keeps a note from being deleted? (`engine/commands/prune.ts`) | 1 | 1 | 1 |
| How do I mark a tool as no longer used, giving a reason and what replaces it? (`engine/commands/retire.ts`) | 1 | 1 | 1 |
| How are YAML header keys changed without reformatting the rest of the note? (`engine/translate/frontmatter-splice.ts`) | 1 | miss | 5 |
| What checks that the history of tool status changes was only appended to and never rewritten? (`engine/commands/lint-moves.ts`) | miss | miss | miss |
| How is the matrix copied in from the roadmap repository, and why is a checkout with uncommitted changes refused? (`engine/commands/sync-matrix.ts`) | 1 | 2 | 2 |
| Where can a test point the code at a different list of partners? (`engine/read/partners.ts`) | 2 | 3 | 1 |
| **hit@5** | **9/10** | **7/10** | **8/10** |
| rank 1 | 5/10 | 5/10 | 6/10 |
| MRR@5 | 0.70 | 0.58 | 0.67 |
