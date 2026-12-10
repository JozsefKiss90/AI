| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | ------------ | --------------: | -------------------: |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         44 |   1 | Vulkan0      |           pp512 |        130.14 ± 1.27 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         44 |   1 | Vulkan0      |          pp4096 |        125.73 ± 0.68 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         44 |   1 | Vulkan0      |           tg128 |         17.11 ± 0.07 |

build: b40e0def7 (13070)
