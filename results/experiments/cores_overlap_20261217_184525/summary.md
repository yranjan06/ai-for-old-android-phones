| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | en_fridge | 1 | 1 | 1.01 | 0.24 | 1.41 | 0 | 72.3 | 0.656 | 0.202 | 136.0 | 48.5 | 30.5 | 2496 | 30.2 |
| stream1500 | hi_monsoon | 1 | 1 | 1.40 | 0.54 | 2.59 | 87 | 80.5 | 0.434 | 0.198 | 92.0 | 46.7 | 27.1 | 3195 | 30.9 |
| stream1500ff | en_fridge | 1 | 1 | 0.77 | 0.18 | 1.41 | 0 | 72.3 | 0.668 | 0.447 | 136.0 | 51.8 | 30.8 | 2953 | 30.4 |
| stream1500ff | hi_monsoon | 1 | 1 | 1.02 | 0.40 | 2.59 | 87 | 80.5 | 0.440 | 0.421 | 92.0 | 53.7 | 31.0 | 3024 | 30.5 |
| stream1500ovff | en_fridge | 1 | 1 | 0.79 | 0.19 | 1.41 | 0 | 72.3 | 2.069 | 0.564 | 136.0 | 48.0 | 29.4 | 3050 | 30.6 |
| stream1500ovff | hi_monsoon | 1 | 1 | 1.06 | 0.41 | 2.59 | 87 | 80.5 | 1.290 | 0.475 | 92.0 | 47.3 | 27.6 | 3309 | 30.9 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 2 | 1.20 | 76.4 | 0.545 | 47.6 |
| stream1500ff | 2 | 0.90 | 76.4 | 0.554 | 52.8 |
| stream1500ovff | 2 | 0.93 | 76.4 | 1.679 | 47.7 |
