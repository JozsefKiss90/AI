# Contention (ticket 08 B), generated from contention/*.json

Main: Qwen3.8 on 8081, 20K warm prefix, 5 steps of ~3.5K new prompt tokens + 500 forced output tokens. Load: helper requests of ~1.5K fresh tokens + 200 forced output tokens, back to back.

| arm | main median step s | main prompt t/s | main gen t/s | helper requests | helper gen t/s | helper prompt t/s | helper request s |
|---|---|---|---|---|---|---|---|
| alone-1 | 21.36 | 836.6 | 29.11 | 0 | - | - | - |
| alone-2 | 21.47 | 823.4 | 29.02 | 0 | - | - | - |
| cpu8b-1 | 22.5 | 767.9 | 27.82 | 7 | 12.63 | 241.2 | 21.77 |
| cpu8b-2 | 22.6 | 767.1 | 27.68 | 7 | 12.63 | 240.8 | 21.87 |
| cpu8b-only | - | - | - | 6 | 12.79 | 247.7 | 21.6 |
| hybrid-1 | 23.45 | 798.2 | 26.22 | 12 | 24.71 | 435.6 | 12.01 |
| hybrid-2 | 23.49 | 778.2 | 26.32 | 12 | 24.59 | 434.45 | 11.89 |
| hybrid-only | - | - | - | 14 | 33.33 | 438.05 | 9.38 |
