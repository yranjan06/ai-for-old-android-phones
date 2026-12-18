# Perplexity: ppl_e3k_A_20261218_211150

Baseline: `ppl_q4_0_baseline_20261218_183313`, new: `ppl_e3k_A_20261218_211150`

| text | tokens | words | tok/word | nll | ppl | top-1 % | nats/word | new ppl | delta ppl % |
|---|---|---|---|---|---|---|---|---|---|
| en_1_cooker | 316 | 276 | 1.14 | 3.1513 | 23.37 | 42.1 | 3.61 | 23.99 | +2.69 |
| en_2_station | 324 | 281 | 1.15 | 2.9100 | 18.36 | 39.8 | 3.36 | 19.81 | +7.92 |
| en_3_dairy | 302 | 271 | 1.11 | 3.7284 | 41.61 | 36.8 | 4.15 | 37.33 | -10.31 |
| hg_1_cooker | 443 | 281 | 1.58 | 4.1936 | 66.26 | 32.1 | 6.61 | 69.73 | +5.24 |
| hg_2_station | 461 | 276 | 1.67 | 4.8725 | 130.65 | 18.9 | 8.14 | 146.33 | +12.00 |
| hg_3_dairy | 427 | 273 | 1.56 | 4.7453 | 115.04 | 25.3 | 7.42 | 118.23 | +2.77 |
| hi_1_cooker | 660 | 285 | 2.32 | 1.9326 | 6.91 | 57.7 | 4.48 | 6.60 | -4.39 |
| hi_2_station | 679 | 276 | 2.46 | 2.4568 | 11.67 | 45.2 | 6.04 | 12.35 | +5.85 |
| hi_3_dairy | 699 | 280 | 2.50 | 2.3144 | 10.12 | 48.5 | 5.78 | 9.89 | -2.27 |

Per language (all tokens of the three texts together):

| lang | tokens | nll | ppl | top-1 % | nats/word | new ppl | delta ppl % |
|---|---|---|---|---|---|---|---|
| en | 942 | 3.2533 | 25.88 | 39.6 | 3.70 | 25.88 | +0.02 |
| hg | 1331 | 4.6057 | 100.06 | 25.3 | 7.39 | 106.78 | +6.72 |
| hi | 2038 | 2.2382 | 9.38 | 50.4 | 5.42 | 9.34 | -0.35 |

en = English, hi = Hindi (Devanagari), hg = Hinglish (Roman script). Same three passages in each language.
ppl and top-1 are per token; compare languages with nats/word only.
