| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | code_palindrome | 1 | 1 | 1.86 | 1.41 | 1.32 | 0 | 78.2 | 0.246 | 0.212 | 87.9 | 28.4 | 15.7 | 3193 | 32.8 |
| stream1500 | en_fridge | 1 | 1 | 2.12 | 0.22 | 1.45 | 0 | 81.4 | 0.199 | 0.207 | 73.9 | 25.2 | 14.7 | 2982 | 33.3 |
| stream1500 | en_story | 1 | 1 | 1.94 | 0.83 | 1.25 | 0 | 79.7 | 0.235 | 0.210 | 81.3 | 27.3 | 16.6 | 2924 | 33.5 |
| stream1500 | hi_monsoon | 1 | 1 | 2.50 | 0.96 | 2.61 | 95 | 85.7 | 0.150 | 0.203 | 54.2 | 28.4 | 15.7 | 3040 | 33.4 |
| stream1500 | hinglish_budget | 1 | 1 | 1.84 | 0.77 | 2.39 | 0 | 78.4 | 0.235 | 0.226 | 86.6 | 27.0 | 14.1 | 3215 | 33.4 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 5 | 1.94 | 79.7 | 0.235 | 27.3 |
