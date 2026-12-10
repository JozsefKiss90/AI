| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | ------------ | --------------: | -------------------: |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         40 |   1 | Vulkan0      |           pp512 |        138.71 ± 1.71 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         40 |   1 | Vulkan0      |          pp4096 |        132.96 ± 0.60 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         40 |   1 | Vulkan0      |           tg128 |         18.32 ± 0.05 |

build: b40e0def7 (13070)
