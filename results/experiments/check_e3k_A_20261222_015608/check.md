# Phone check: LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf

| | |
|---|---|
| Android | 12 (SDK 31) |
| SoC | mt6785 |
| RAM total | 5591 MiB |
| Free RAM now | 3709 MiB (Android's figure, counts killable cached apps) |
| Free storage /data | 1858 MiB |
| CPU features | dotprod yes, i8mm no |
| Big cores | 6,7 (mask c0, 2 threads) |
| Model experts | 32 per layer, top-4, 22 MoE layers, 3503 MiB (4.976 MiB each) |
| Expert bytes a token needs | 437 MiB |
| Always in RAM (dense + buffers) | ~708 MiB |
| Model family | lfm2moe (prompt format: lfm) |
| Flash, 1 long read | 324 MB/s |
| Flash, 4 scattered reads at once | 385 and 415 MB/s (page cache: 2999) |

Expert streaming reads like the scattered case. Memory plan: plan.txt.
