# Perplexity, larger held-out set: ppl_big_20261219_004702

Per-token perplexity (512-token chunks, second half of each scored). Text: local/eval_big/.

| model | en ppl (chunks) | hi ppl (chunks) | hg ppl (chunks) |
|---|---|---|---|
| Q4_0 | 33.43 (14) | 7.60 (19) | 232.05 (17) |
| e3k-A | 33.88 (14) | 7.53 (19) | 236.83 (17) |
| e3k-B | 36.28 (14) | 7.95 (19) | 246.00 (17) |
| e3k-C | 36.00 (14) | 7.97 (19) | 229.52 (17) |

Change against e3k-B, paired by chunk. 90% interval from resampling chunks;
'better' = chunks where the file beat the base. Lower is better.

| model | en | hi | hg |
|---|---|---|---|
| Q4_0 | -7.9% [-11.6, -4.0] · better 11/14 | -4.4% [-5.9, -2.9] · better 16/19 | -5.7% [-10.1, -0.8] · better 10/17 |
| e3k-A | -6.6% [-10.3, -2.9] · better 10/14 | -5.2% [-6.8, -3.8] · better 18/19 | -3.7% [-7.9, +0.7] · better 10/17 |
| e3k-C | -0.8% [-3.2, +1.7] · better 6/14 | +0.3% [-0.9, +1.4] · better 9/19 | -6.7% [-9.2, -4.2] · better 14/17 |
