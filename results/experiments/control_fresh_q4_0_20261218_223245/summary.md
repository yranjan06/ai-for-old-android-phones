| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | en_fridge | 1 | 1 | 0.95 | 0.23 | 1.41 | 0 | 72.3 | 0.731 | 0.198 | 136.0 | 52.6 | 31.5 | 3228 | 31.4 |
| stream1500 | hi_monsoon | 1 | 1 | 1.28 | 0.50 | 2.59 | 87 | 80.5 | 0.501 | 0.197 | 92.0 | 53.9 | 27.0 | 3447 | 31.3 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 2 | 1.12 | 76.4 | 0.616 | 53.3 |
