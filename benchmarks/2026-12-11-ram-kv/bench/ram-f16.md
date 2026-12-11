| model                          |       size |     params | backend    | ngl |          nkvo |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | ------------: | --: | ------------ | --------------: | -------------------: |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |             1 |   1 | Vulkan1      |           pp512 |       812.26 ± 41.96 |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |             1 |   1 | Vulkan1      |           tg128 |         13.73 ± 0.05 |

build: b40e0def7 (13070)
