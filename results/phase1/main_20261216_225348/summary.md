| config | prompt | runs | ok | tok/s | hit % | flash I/O s/tok | compute s/tok | MiB/tok read | TTFT s | load s | peak RSS MiB | temp after C |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stream0 | code_palindrome | 3 | 3 | 0.37 | - | 2.478 | 0.201 | 520.8 | 47.8 | 29.0 | 3158 | 32.0 |
| stream0 | en_fridge | 3 | 3 | 0.39 | - | 2.366 | 0.194 | 520.8 | 42.3 | 26.5 | 3128 | 32.1 |
| stream0 | en_story | 3 | 2 | 0.40 | - | 2.322 | 0.204 | 520.8 | 45.3 | 29.3 | 3033 | 31.8 |
| stream0 | hi_monsoon | 3 | 3 | 0.40 | - | 2.340 | 0.192 | 520.8 | 44.7 | 27.7 | 2984 | 32.1 |
| stream0 | hinglish_budget | 3 | 3 | 0.40 | - | 2.337 | 0.194 | 520.8 | 47.2 | 29.2 | 3233 | 32.1 |
| stream1000 | code_palindrome | 3 | 3 | 0.69 | 56.9 | 1.036 | 0.195 | 217.6 | 51.4 | 30.9 | 3119 | 32.3 |
| stream1000 | en_fridge | 3 | 1 | 0.67 | 54.9 | 1.086 | 0.197 | 228.6 | 45.0 | 26.5 | 3219 | 32.0 |
| stream1000 | en_story | 3 | 3 | 0.66 | 55.7 | 1.094 | 0.208 | 224.3 | 46.9 | 27.3 | 3064 | 32.9 |
| stream1000 | hi_monsoon | 3 | 3 | 1.00 | 70.8 | 0.660 | 0.199 | 143.7 | 49.9 | 30.8 | 2966 | 32.5 |
| stream1000 | hinglish_budget | 3 | 3 | 0.96 | 69.1 | 0.699 | 0.198 | 152.2 | 49.8 | 26.0 | 3090 | 32.2 |
| stream1500 | code_palindrome | 3 | 3 | 1.02 | 71.9 | 0.652 | 0.200 | 137.8 | 46.6 | 27.4 | 3061 | 32.5 |
| stream1500 | en_fridge | 3 | 3 | 1.00 | 72.3 | 0.653 | 0.198 | 136.0 | 49.5 | 30.8 | 2994 | 32.7 |
| stream1500 | en_story | 3 | 3 | 1.05 | 72.9 | 0.626 | 0.200 | 132.8 | 44.8 | 25.8 | 3235 | 33.0 |
| stream1500 | hi_monsoon | 3 | 3 | 1.41 | 80.5 | 0.428 | 0.197 | 92.0 | 47.8 | 26.2 | 3163 | 32.8 |
| stream1500 | hinglish_budget | 3 | 3 | 1.39 | 79.9 | 0.437 | 0.200 | 94.5 | 49.1 | 28.4 | 3117 | 32.6 |

**Config median (saare prompts):**

| config | runs | tok/s | hit % | flash I/O s/tok | TTFT s |
|---|---|---|---|---|---|
| stream0 | 15 | 0.39 | - | 2.347 | 44.9 |
| stream1000 | 15 | 0.70 | 56.9 | 1.032 | 49.8 |
| stream1500 | 15 | 1.05 | 72.9 | 0.626 | 47.8 |

**Fail / timeout / crash (3):** stream0__en_story__r1.log, stream1000__en_fridge__r1.log, stream1000__en_fridge__r3.log
