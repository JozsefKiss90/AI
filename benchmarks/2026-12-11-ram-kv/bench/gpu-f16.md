| model                          |       size |     params | backend    | ngl |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | --: | ------------ | --------------: | -------------------: |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   1 | Vulkan1      |           pp512 |       1059.71 ± 0.65 |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   1 | Vulkan1      |           tg128 |         32.39 ± 0.01 |

build: b40e0def7 (13070)
