| model                          |       size |     params | backend    | ngl |  n_cpu_moe |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ---------: | --: | ------------ | --------------: | -------------------: |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         49 |   1 | Vulkan0      |           pp512 |        122.52 ± 2.86 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         49 |   1 | Vulkan0      |          pp4096 |        117.75 ± 0.88 |
| qwen35moe 122B.A10B Q4_K - Medium |  74.23 GiB |   124.64 B | Vulkan     |  99 |         49 |   1 | Vulkan0      |           tg128 |         16.26 ± 0.09 |

build: b40e0def7 (13070)
