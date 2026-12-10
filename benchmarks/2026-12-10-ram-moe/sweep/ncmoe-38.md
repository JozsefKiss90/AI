| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | ------------ | --------------: | -------------------: |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         38 |   1 | Vulkan0      |           pp512 |        141.57 ± 1.55 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         38 |   1 | Vulkan0      |          pp4096 |        136.30 ± 0.13 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         38 |   1 | Vulkan0      |           tg128 |         18.79 ± 0.24 |

build: b40e0def7 (13070)
