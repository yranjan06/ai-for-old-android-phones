| config | prompt | runs | ok | tok/s | words/s | tok/word | Devanagari % | hit % | flash wait s/tok | compute s/tok | MiB read/tok | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream1500 | code_palindrome | 1 | 1 | 1.67 | 1.24 | 1.35 | 0 | 79.0 | 0.299 | 0.222 | 84.4 | 31.3 | 16.9 | 3250 | 29.6 |
| stream1500 | en_fridge | 1 | 1 | 1.53 | 1.14 | 1.34 | 0 | 81.1 | 0.353 | 0.229 | 75.1 | 32.0 | 19.4 | 2464 | 28.0 |
| stream1500 | en_story | 1 | 1 | 1.71 | 0.45 | 1.31 | 0 | 79.2 | 0.295 | 0.212 | 83.5 | 29.9 | 17.6 | 2965 | 28.8 |
| stream1500 | hi_monsoon | 1 | 1 | 2.31 | 0.83 | 2.78 | 95 | 86.7 | 0.178 | 0.210 | 49.8 | 31.2 | 17.0 | 3039 | 29.2 |
| stream1500 | hinglish_budget | 1 | 1 | 1.58 | 0.75 | 2.10 | 2 | 76.4 | 0.330 | 0.217 | 95.7 | 32.3 | 17.2 | 3094 | 29.4 |

**Median per config, all prompts:**

| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |
|---|---|---|---|---|---|
| stream1500 | 5 | 1.67 | 79.2 | 0.299 | 31.3 |
