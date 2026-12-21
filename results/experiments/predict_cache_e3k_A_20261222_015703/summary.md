| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | px_monsoon_en | 1 | 1 | 1.35 | 0.93 | 1.45 | 0 | 79.4 | 0.289 | 0.375 | 82.5 | 31.2 | 17.8 | 2503 | 30.4 |
| stream1500 | px_monsoon_hi | 1 | 1 | 1.83 | 0.66 | 2.78 | 95 | 86.7 | 0.186 | 0.318 | 49.8 | 38.3 | 23.4 | 2720 | 32.1 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 2 | 1.59 | 83.1 | 0.237 | 34.7 |
