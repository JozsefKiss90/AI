| model | --cache-ram MiB | X cold read s | X return read s | X return cached tokens | X continue read s | rotation round-2 hits | peak RSS MiB |
|---|---|---|---|---|---|---|---|
| qwen38 | 0 | 68.7 | 69.84 | 42 | 70.45 | 0/5 | 1721 |
| qwen38 | 8192 | 71.1 | 0.10 | 59253 | 1.12 | 0/5 | 9372 |
| qwen38 | 32768 | 70.8 | 0.10 | 59253 | 0.32 | 5/5 | 21846 |
| coder | 0 | 33.4 | 33.30 | 4 | 33.28 | 0/5 | 595 |
| coder | 8192 | 33.5 | 0.03 | 50010 | 0.15 | 0/5 | 8065 |
| coder | 32768 | 33.3 | 0.02 | 50010 | 0.15 | 5/5 | 24890 |
