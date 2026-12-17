| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | px_monsoon_en | 1 | 1 | 0.95 | 0.64 | 1.48 | 0 | 72.5 | 0.668 | 0.240 | 134.9 | 47.9 | 29.5 | 2892 | 27.7 |
| stream1500 | px_monsoon_hg | 1 | 1 | 1.27 | 0.47 | 2.72 | 75 | 80.3 | 0.441 | 0.247 | 93.4 | 47.5 | 27.9 | 2920 | 28.7 |
| stream1500 | px_monsoon_hi | 1 | 1 | 1.31 | 0.51 | 2.59 | 87 | 80.5 | 0.431 | 0.234 | 92.0 | 52.4 | 29.8 | 2893 | 28.0 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 3 | 1.27 | 80.3 | 0.441 | 47.9 |
