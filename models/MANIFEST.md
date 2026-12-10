# Model manifest

One row per downloaded artifact. Only GGUF weights; no pickle, no `trust_remote_code`. sha256 checked against the Hugging Face LFS digest.

| Local path (under `~/AI/models/`) | Upstream model | GGUF repo @ revision | sha256 | Licence | Size (bytes) | Added |
|---|---|---|---|---|---|---|
| `Qwen/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf` | `Qwen/Qwen3-8B` | `Qwen/Qwen3-8B-GGUF` @ `7c41481f57cb95916b40956ab2f0b139b296d974` | `d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785` | Apache-2.0 | 5027783488 | 2026-12-08 |
| `unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf` | `Qwen/Qwen3-Coder-30B-A3B-Instruct` | `unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF` @ `b17cb02dd882d5b6ab62fc777ad2995f19668350` (no official Qwen GGUF repo) | `fadc3e5f8d42bf7e894a785b05082e47daee4df26680389817e2093056f088ad` | Apache-2.0 | 18556689568 | 2026-12-08 |
| `unsloth/Qwen3.8-27B-GGUF/Qwen3.8-27B-UD-Q4_K_M.gguf` | `Qwen/Qwen3.8-27B` | `unsloth/Qwen3.8-27B-GGUF` @ `4af51b3542f775b0a8e4b310bfb3f17e01c306c9` (no official Qwen GGUF repo; text only, mmproj not downloaded) | `1bce504dfecd84153666928a41d8a66706f0158d3a317bc5196b72819d7dc529` | Apache-2.0 | 16564259744 | 2026-12-09 |
| `unsloth/Ornith-1.5-122B-GGUF/Ornith-1.5-122B-UD-Q4_K_XL.gguf` | `ornith-ai/Ornith-1.5-122B` (qwen35moe, 122B total / ~10B active; built on Qwen3.5) | `unsloth/Ornith-1.5-122B-GGUF` @ `745bd742473a6cdddb1c6f78fb9a3b3a9293bd41`, UD-Q4_K_XL, 3 shards each sha256-checked against the LFS digest, then merged with `llama-gguf-split --merge` (b13070); sha256 is of the merged file (ticket 08 C, `benchmarks/2026-12-10-ram-moe/hf-verify.txt`) | `4fc5de4c9ebf441cdbfe492fb95054e4e82e0de95a30ba83986ba50100f5f042` | MIT | 79713771456 | 2026-12-10; **deleted 2026-12-10** (ticket 08 C rejected it: not clearly better than Qwen3.8, 1.9x slower per step; `benchmarks/2026-12-10-ram-moe/GATE.md`) |
