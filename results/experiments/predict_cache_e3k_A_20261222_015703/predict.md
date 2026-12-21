# Predicted speed at other cache sizes: LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf

## px_monsoon_en__r1

measured run: 1.35 tok/s, cache 1498 MiB, hit 79.4% (engine, counts prefill), flash 285 MiB/s, compute+bookkeeping 0.453 s/token
model at the same cache: decode hit 81.1%, 1.35 tok/s (+0% vs measured)

| cache MiB | slots | predicted hit % | flash read MiB/token | predicted tok/s | fits in RAM |
|---|---|---|---|---|---|
| 500 | 100 | 48.8 | 224 | 0.81 | yes |
| 1000 | 200 | 66.2 | 148 | 1.03 | yes |
| 1500 | 301 | 81.1 | 82 | 1.35 | yes |
| 2000 | 401 | 91.3 | 38 | 1.70 | yes |
| 2500 | 502 | 97.8 | 10 | 2.05 | yes |

Same phone, model, prompt language and storage state. Hit rates are decode-only (prefill = warm-up).

## px_monsoon_hi__r1

measured run: 1.83 tok/s, cache 1498 MiB, hit 86.7% (engine, counts prefill), flash 268 MiB/s, compute+bookkeeping 0.361 s/token
model at the same cache: decode hit 88.6%, 1.83 tok/s (+0% vs measured)

| cache MiB | slots | predicted hit % | flash read MiB/token | predicted tok/s | fits in RAM |
|---|---|---|---|---|---|
| 500 | 100 | 58.2 | 183 | 0.96 | yes |
| 1000 | 200 | 79.1 | 91 | 1.43 | yes |
| 1500 | 301 | 88.6 | 50 | 1.83 | yes |
| 2000 | 401 | 94.7 | 23 | 2.24 | yes |
| 2500 | 502 | 98.3 | 7 | 2.57 | yes |

Same phone, model, prompt language and storage state. Hit rates are decode-only (prefill = warm-up).

