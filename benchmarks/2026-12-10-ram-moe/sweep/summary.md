# N_CPU_MOE sweep: Ornith-1.5-122B UD-Q4_K_XL (ticket 08 C)

llama-bench b13070, -dev Vulkan0 -ngl 99 -fa 1 -t 16, -r 3, default batch (-ub 512) unless noted. Nothing else on the GPU. VRAM delta = whole-card peak minus idle desktop; GTT growth stayed under 300 MiB at every point (no spill). RSS is llama-bench's peak: the whole 74 GiB file is mapped whatever the split.

| N_CPU_MOE | VRAM delta MiB | pp512 t/s | pp4096 t/s | tg128 t/s | peak RSS MiB |
|---|---|---|---|---|---|
| 49 | 6660 |         122.52 |        117.75 |         16.26  | 75783 |
| 44 | 13020 |         130.14 |        125.73 |         17.11  | 76207 |
| 40 | 18625 |         138.71 |        132.96 |         18.32  | 76207 |
| 38 | 21348 |         141.57 |        136.30 |         18.79  | 76207 |
| 36 | 24216 |         146.93 |        140.83 |         18.70  | 76207 |

Micro-batch at N_CPU_MOE=40 (pp4096 only, -b 4096):

| -ub | VRAM delta MiB | pp4096 t/s |
|---|---|---|
| 512 | 18625 | 132.96 |
| 1024 | 19004 | 229.81 |
| 2048 | 20834 | 392.70 |
| 4096 | 23382 | 610.63 |
