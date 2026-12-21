# Perplexity, larger held-out set: ppl_big_20261219_004702

Per-token perplexity (512-token chunks, second half of each scored). Text: local/eval_big/.

| model | en ppl (chunks) | hi ppl (chunks) | hg ppl (chunks) |
|---|---|---|---|
| Q4_0 | 33.43 (14) | 7.60 (19) | 232.05 (17) |
| e3k-A | 33.88 (14) | 7.53 (19) | 236.83 (17) |
| e3k-B | 36.28 (14) | 7.95 (19) | 246.00 (17) |
| e3k-C | 36.00 (14) | 7.97 (19) | 229.52 (17) |

Change against Q4_0, paired by chunk. 90% interval from resampling chunks;
'better' = chunks where the file beat the base. Lower is better.

| model | en | hi | hg |
|---|---|---|---|
| e3k-A | +1.3% [-2.2, +4.9] · better 5/14 | -0.9% [-2.7, +1.0] · better 9/19 | +2.1% [-1.7, +5.6] · better 7/17 |
| e3k-B | +8.5% [+4.2, +13.1] · better 3/14 | +4.6% [+2.9, +6.3] · better 3/19 | +6.0% [+0.8, +11.2] · better 7/17 |
| e3k-C | +7.7% [+3.8, +11.4] · better 4/14 | +4.9% [+2.8, +7.1] · better 3/19 | -1.1% [-5.5, +3.1] · better 7/17 |
