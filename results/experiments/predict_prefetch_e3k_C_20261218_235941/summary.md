| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | en_fridge | 1 | 1 | 2.12 | 1.39 | 1.52 | 0 | 81.6 | 0.198 | 0.209 | 73.1 | 29.7 | 18.8 | 2693 | 33.5 |
| stream1500 | hi_monsoon | 1 | 1 | 2.52 | 1.07 | 2.35 | 87 | 85.3 | 0.152 | 0.198 | 56.2 | 28.3 | 16.2 | 3075 | 33.7 |
| stream1500pp | en_fridge | 1 | 1 | 1.85 | 1.21 | 1.52 | 0 | 81.7 | 0.200 | 0.233 | 97.6 | 25.1 | 14.6 | 3219 | 33.9 |
| stream1500pp | hi_monsoon | 1 | 1 | 2.14 | 0.91 | 2.35 | 87 | 85.3 | 0.147 | 0.228 | 83.3 | 27.8 | 15.6 | 3196 | 33.9 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 2 | 2.32 | 83.4 | 0.175 | 29.0 |
| stream1500pp | 2 | 2.00 | 83.5 | 0.173 | 26.4 |
