| model                          |       size |     params | backend    | ngl | type_k | type_v |  fa | dev          |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | --: | -----: | -----: | --: | ------------ | --------------: | -------------------: |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   q8_0 |   q8_0 |   1 | Vulkan1      |           pp512 |       1048.85 ± 0.43 |
| qwen35 27B Q4_K - Medium       |  15.42 GiB |    27.32 B | Vulkan     |  99 |   q8_0 |   q8_0 |   1 | Vulkan1      |           tg128 |         32.07 ± 0.02 |

build: b40e0def7 (13070)
