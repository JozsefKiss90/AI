| model                          |       size |     params | backend    | ngl |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --: | ------------ | --------------: | -------------------: |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   1 | Vulkan0      |          pp2048 |       1027.41 ± 1.04 |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   1 | Vulkan0      |          pp8192 |        996.53 ± 3.03 |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   1 | Vulkan0      |           tg256 |         32.02 ± 0.07 |

build: b40e0def7 (13070)
