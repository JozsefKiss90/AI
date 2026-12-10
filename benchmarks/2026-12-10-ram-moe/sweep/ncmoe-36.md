| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | ------------ | --------------: | -------------------: |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         36 |   1 | Vulkan0      |           pp512 |        146.93 ± 2.62 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         36 |   1 | Vulkan0      |          pp4096 |        140.83 ± 0.17 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         36 |   1 | Vulkan0      |           tg128 |         18.70 ± 0.64 |

build: b40e0def7 (13070)
