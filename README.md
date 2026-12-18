# AI for old Android phones

I wanted to know how far a cheap phone can be pushed with a modern language model, fully offline.
So I took an 8-billion-parameter model and ran it on a 2021 Redmi Note 10S with 6 GB of RAM.
The model file is 4.84 GB. After Android takes its share, the phone has about 3 GB free.

It runs. With the official 4-bit file, about 1 token per second in English and 1.4 in Hindi. With
the experts rebuilt in fewer bits ([section 9](#9-lower-bit-experts-about-twice-as-fast)), about 2
in English and 2.5 in Hindi. This repo has the scripts, every raw log, and what I learned about
*why* it runs at that speed.

| | |
|---|---|
| **Phone** | Redmi Note 10S · Helio G95 (2× Cortex-A76 + 6× Cortex-A55) · 6 GB RAM · UFS 2.2 · Android 12 |
| **Model** | [LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI, Q4_0, 4.84 GB |
| **Engine** | [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) `bmoe-cli` v0.38.0 (built on llama.cpp) |
| **Speed** | Q4_0: 1.05 tokens/s (English) · 1.40 tokens/s (Hindi) · 1.5 GB expert cache |
| | Low-bit experts (3958 MiB): 1.9–2.1 tokens/s (English) · 2.5 tokens/s (Hindi) |

## How a model bigger than RAM can run

![How it works](docs/img/how-it-works.png)

LFM2.5-8B-A1B is a Mixture-of-Experts model. Every layer has 32 small "expert" networks, but the
router only picks 4 of them for each token. So out of 8.3B parameters, only about 1.5B do any work
for a given token.

That means the experts don't all have to sit in RAM. The engine keeps the always-needed parts in
memory (0.7 GB), leaves the 704 experts on flash storage (4.1 GB), and keeps the ones it used
recently in a RAM cache. If the expert is in the cache, great. If not, it reads it from flash.

So speed comes down to two numbers: how often the expert is already cached (the hit rate) and how
fast the phone reads from flash when it isn't. This one formula matched every configuration I ran
within about 5%:

```
time per token  ≈  0.26 s  +  (1 − hit rate) × 519 MB ÷ 214 MB/s
                   CPU work    the experts that had to come from flash
```

## Results

Every number comes from logs in [`results/`](results). Unless noted: 256 generated tokens,
greedy decoding, threads on the two A76 cores, median of 3 runs per prompt.

### 1. The cache is everything

![Cache size vs speed](docs/img/cache-vs-speed.png)

| Expert cache | Tokens/s | Cache hits | Waiting for flash |
|---|---|---|---|
| none | 0.39 | – | 92% of each token |
| 1000 MB | 0.69 | 57% | 72% |
| 1500 MB | **1.05** | **73%** | 66% |

Even with the bigger cache, the CPU spends two thirds of every token waiting for storage.

![Where the time goes](docs/img/time-per-token.png)

### 2. The cache works better for Hindi, depending on what the model writes

I asked the same five questions in English, Hindi (Devanagari) and Hinglish (Hindi in Roman letters).
Hit rate is deterministic here (same prompt, same answer, same hits every time), so one run each is enough.

![Hit rate by topic](docs/img/hit-rate-by-topic.png)

| Question | English | Hindi | Hinglish | Hinglish answer came out in |
|---|---|---|---|---|
| How a fridge works | 72.3% | **81.0%** | 74.1% | Roman |
| Monsoon | 72.5% | **80.5%** | 80.3% | Devanagari |
| Budget on ₹20,000 | 73.1% | 78.3% | **79.9%** | Devanagari |
| A short story | 72.9% | 82.4% | **83.3%** | Devanagari |
| Exam tips | 71.1% | **81.9%** | 76.3% | Roman |

Hindi beat English on all five, by 5 to 11 points. The Hinglish column is the interesting one: when
the model answered in Roman script, the hit rate stayed close to English. When it answered in
Devanagari, it looked like Hindi. So what matters is the language the model is *writing*, not the
language of the question. Writing Devanagari, it keeps going back to a smaller set of experts.

### 3. But a Hindi word costs twice the tokens

![Tokens per word](docs/img/tokens-per-word.png)

This model's tokenizer splits an English word into about 1.4 tokens and a Hindi word into about 2.7.
So Hindi wins on tokens per second and loses part of that back on words per second.

One more thing muddies the comparison. Even with thinking turned off, the model still "thinks" in
plain text on some English prompts before it answers (on the fridge question most of the 256 tokens
went there). On Hindi prompts it answers straight away. Both effects are in
[`results/experiments/same_question_3_languages_*`](results/experiments).

Note: Hindi is not in this model's list of supported languages. The Hindi answers I read sound like
translated English and sometimes get facts wrong, so treat the Hindi results as a case study.

### 4. More cores and overlap made it slower

![Cores and overlap](docs/img/cores-and-overlap.png)

| Setup (1500 MB cache) | English | Hindi |
|---|---|---|
| 2 big cores | **1.01** | **1.40** |
| 2 big cores + `--overlap` | 0.88 | not measured |
| all 8 cores | 0.77 | 1.03 |
| all 8 cores + `--overlap` | 0.79 | 1.06 |

Overlap is meant to compute on cached experts while the missing ones load. On two cores the I/O and
compute threads just fight over the same cores. With all eight, Android moved the compute work onto
the slow A55 cores. Overlap would probably need compute and I/O pinned to separate cores, which the
engine can't do yet.

### 5. The storage can do more than the engine gets from it

A plain sequential read of the model file runs at up to 493 MB/s. The engine's scattered 2 MB expert
reads get about 214 MB/s, and four scattered streams at once drop to 139 MB/s.
Details in [`flash_read_probe.md`](results/experiments/flash_read_probe.md).

### 6. What the routing trace shows

`bmoe-cli --route-trace` logs which 4 experts every layer picked for every token, and whether each
one was already cached. I recorded the monsoon question in all three languages (256 tokens each) and
replayed the traces through a cache simulator ([`analysis/cache_sim.py`](analysis/cache_sim.py)).
First check: the simulator's LRU matches the engine's own decode hit rate within 0.1 points
(English 74.0 vs 74.1, Hindi 82.3 vs 82.3, Hinglish 82.0 vs 82.1), so its other numbers can be trusted.

| 1.5 GB cache, decode only | Engine today (LRU) | Best possible (Belady) | Flash read per token, LRU → Belady |
|---|---|---|---|
| English | 74% | 89% | 135 MB → 55 MB |
| Hindi | 82% | 93% | 92 MB → 38 MB |
| Hinglish (answered in Devanagari) | 82% | 93% | 93 MB → 39 MB |

Belady needs to know the future, so no real cache gets there. But the gap is large: a cache that
guessed the next experts well could cut flash reads by more than half.

A few more things from the same traces:

- In each layer, about 10–12 of the 32 experts handle 80% of the work (Hindi 10, English 12).
- The busy experts are different per language. Per layer, English and Hindi share only 4 of their
  top 8 experts, while Hindi and Hinglish-answered-in-Devanagari share 7. That is the direct evidence
  behind result 2: the model routes by the language it is writing in.
- Over 768 decode tokens in three languages, 61 of the 704 experts were never used and 45 only 1–5 times.
- If every expert were ~3 bits instead of 4 (4.5 MB instead of 5.9 MB), the same 1.5 GB would hold
  332 experts instead of 253, and the simulated hit rate goes to 85% (English) and 89% (Hindi).
  That is the case for lower-bit experts, which is what I'm trying next.

### 7. Quality baseline

40 school-level multiple-choice questions ([`eval/mcq.jsonl`](eval/mcq.jsonl)), scored by the
probability the model gives each letter ([`scripts/eval_mcq.sh`](scripts/eval_mcq.sh),
[`analysis/score_mcq.py`](analysis/score_mcq.py)). No text is generated, so the score doesn't
depend on sampling.

The first run had a problem: the model picked "A" 25 times out of 40, although the right answers
are spread evenly, and 15 of its 16 wrong answers were "A". When it wasn't sure in Hindi, it fell
back to the first option. So every question was asked again four times, with the options shifted
one place each time, and the probabilities averaged per option. That cancels any preference for a
position.

| | Questions | First run | **Rotated (bias removed)** |
|---|---|---|---|
| English | 8 | 7 (88%) | **8 (100%)** |
| Hindi | 20 | 12 (60%) | **14 (70%)** |
| Hinglish | 12 | 5 (42%) | **9 (75%)** |
| Picks per letter (right: 10/10/10/10) | | A 25, B 7, C 3, D 5 | A 10, B 12, C 8, D 10 |

On easy questions the model is perfect in English and loses about a quarter of them in Hindi and
Hinglish. On Hinglish it also wins by small margins (the right letter gets 0.34 probability on
average), so that's where a lower-bit model will show damage first. The rotated run is the
baseline for everything that follows.

### 8. Which low-bit formats are fast on this CPU

Lower-bit experts only help if the CPU can still decode them quickly. Some newer llama.cpp formats
(the "IQ" family) unpack weights through a lookup table, which is known to be slow on some ARM chips.
So before building a low-bit version of the big model, I converted a small dense model (LFM2-350M,
fits in RAM, no streaming) to each format and timed it on the phone
([`scripts/format_speed.sh`](scripts/format_speed.sh), [details](results/experiments/format_speed_20261218_020434)).

| Format | Bits per weight | Decode speed | vs Q4_0 |
|---|---|---|---|
| Q4_K | 4.5 | 42.3 tok/s | **110%** |
| Q4_0 (what the model uses now) | 4.5 | 38.4 tok/s | 100% |
| Q2_K | 2.56 | 35.6 tok/s | 93% |
| IQ4_XS | 4.25 | 35.3 tok/s | 92% |
| Q3_K | 3.44 | 32.4 tok/s | 84% |
| IQ2_S | 2.5 | 23.4 tok/s | 61% |
| IQ3_XXS | 3.06 | 18.4 tok/s | 48% |
| IQ3_S | 3.44 | 12.8 tok/s | **33%** |

On this Cortex-A76 the IQ3 formats are two to three times slower than Q4_0. IQ3_S is often
recommended as the best quality for its size, but here it would cost more compute than it saves in
flash reads. The K formats keep their speed: Q3_K loses 16%, Q2_K only 7%. So the low-bit experts
for this phone will be Q3_K (and maybe Q2_K for experts that are rarely used), not IQ.

### 9. Lower-bit experts: about twice as fast

The routing trace said a smaller expert would buy more cache hits. So I rebuilt the model with the
experts in fewer bits and left everything else as it was
([`scripts/make_quant.sh`](scripts/make_quant.sh)), starting from Liquid AI's Q8_0 file:

| Part | Official Q4_0 | New file |
|---|---|---|
| Expert gate and up projections | Q4_0 | **Q3_K** |
| Expert down projection | Q4_0 | **Q4_K** (same size, the most sensitive of the three) |
| Attention, short-conv, first two dense layers | Q4_0 | Q4_0 |
| Embedding (also the output layer) | Q6_K | Q6_K |
| **File size** | 4612 MiB | **3958 MiB (−14%)** |
| One expert | 5.9 MiB | 5.0 MiB, so the 1500 MiB cache holds 301 instead of 254 |

![Low-bit experts vs the official 4-bit file](docs/img/lowbit-speed.png)

**Speed** (same five prompts, 256 tokens, 1500 MiB cache; old numbers are the Phase 1 medians,
[new run](results/experiments/speed_e3k_B_20261218_221502) on file B below; A, B and C have the
same size and formats, so the same speed):

| Prompt | Q4_0 tok/s | **New tok/s** | | Cache hit | Time to first token |
|---|---|---|---|---|---|
| en_fridge | 1.00 | **2.12** | 2.1× | 72% → 81% | 50 s → 25 s |
| en_story | 1.05 | **1.94** | 1.8× | 73% → 80% | 45 s → 27 s |
| code_palindrome | 1.02 | **1.86** | 1.8× | 72% → 78% | 47 s → 28 s |
| hi_monsoon | 1.41 | **2.51** | 1.8× | 81% → 86% | 48 s → 28 s |
| hinglish_budget | 1.39 | **1.84** | 1.3× | 80% → 78% | 49 s → 27 s |

The cache simulator predicted the hit rates almost exactly (81% English, 87% Hindi), and with them
about 1.5×. The rest came from somewhere I didn't expect: the flash reads themselves got faster.
The engine reported 214 MiB/s for the old file and 330–370 MiB/s for the new one.

Two things I checked before believing it:

- **Is the old file just badly placed on the storage?** I copied the Q4_0 file to the phone again
  and ran it straight away: 0.95 tok/s and 186 MiB/s
  ([run](results/experiments/control_fresh_q4_0_20261218_223245)). Still slow, so it isn't a stale
  or fragmented copy.
- **Is it the read size?** With `--io-trace` every expert read is logged
  ([Q4_0](results/experiments/iotrace_q4_0_20261218_224251),
  [new](results/experiments/iotrace_e3k_C_20261218_225853),
  [`analysis/io_summary.py`](analysis/io_summary.py)). The new file still has reads of the old size
  (the 2 MiB down projections), and those are as fast as its small reads: 7.2 ms per MiB against
  11 ms per MiB for the same-size reads in the old file. Fewer reads per layer explain part of it
  (the old file slows down as more reads queue up), but even with the same number of reads in a
  layer the new file is about 1.5× faster per MiB. Alignment is the same for both.
  **The cause of this part is still open.**

**Quality.** Perplexity on nine held-out passages (the same three texts written in English, Hindi
and Hinglish, [`eval/ppl/`](eval/ppl), [`scripts/eval_ppl.sh`](scripts/eval_ppl.sh),
[`analysis/score_ppl.py`](analysis/score_ppl.py)). Each value is the change against the official
Q4_0 ([baseline](results/experiments/ppl_q4_0_baseline_20261218_183313)), lower is better. Three
versions of the new file, which differ only in the importance matrix (the calibration text that
tells the quantizer which weights matter most):

| | [A: no imatrix](results/experiments/ppl_e3k_A_20261218_211150) | [B: English imatrix](results/experiments/ppl_e3k_B_20261218_215807) | [**C: Hindi + Hinglish + English imatrix**](results/experiments/ppl_e3k_C_20261218_213048) |
|---|---|---|---|
| English | +0.0% | +7.3% | +8.4% |
| Hindi | −0.4% | +0.8% | −0.2% |
| Hinglish | +6.7% | +5.0% | **+1.6%** |

- Hindi doesn't care: all three are within 1% of the 4-bit model.
- Hinglish is the one that suffers from fewer bits, as the quality baseline suggested, and
  calibrating on Hindi and Hinglish text protects it: C has the smallest loss on each of the three
  Hinglish passages.
- English looks like the price. C is worse than A on all three English passages (+7 to +9% each),
  the same kind of consistency that makes the Hinglish result believable, so the mixed imatrix
  seems to move protection from English to Hinglish. Odd part: B, calibrated on English, also does
  worse on English than no imatrix at all. Maybe because the imatrix was computed on the Q4_0
  model, or because wikitext reads nothing like these short stories. Three passages per language
  is thin; more held-out English text would settle it.
- B's calibration text came out shorter than C's (55 chunks against 67), so B vs C is not a
  perfectly even comparison.

The multiple-choice test (rotated, as in section 7) on file C
([run](results/experiments/mcq_rotated_e3k_C_20261218_230147)):

| | Questions | Q4_0 | **File C** | Probability of the right letter |
|---|---|---|---|---|
| English | 8 | 8 | **8** | 0.97 → 0.94 |
| Hindi | 20 | 14 | **14** (one lost, one gained) | 0.59 → 0.56 |
| Hinglish | 12 | 9 | **6** | 0.34 → 0.31 |
| All | 40 | 31 | **28** | 0.59 → 0.56 |

English and Hindi hold. Hinglish loses three questions, although the average probability of the
right letter only drops from 0.34 to 0.31: these were near-ties in the 4-bit model already, and a
small push flips them. Both tests point the same way: Hinglish is where fewer bits hurt first. With
12 questions, a difference of three is not much more than noise, and I only ran this test on C, so
it can't say whether C does better on it than A or B would.

C is the one I'm keeping for now: it has the smallest Hinglish loss in perplexity, and it's as fast
as the others (C ran en_fridge at 2.04–2.12 tok/s).

**Predictive prefetch doesn't help here.** bmoe-cli can guess the next layer's experts from the
current layer's input and start reading them early (`--predict-prefetch`). On file C it made things
slower: en_fridge 2.12 → 1.85 tok/s, hi_monsoon 2.52 → 2.14
([run](results/experiments/predict_prefetch_e3k_C_20261218_235941)). Only 45% (English) and 24%
(Hindi) of the guessed experts were actually used, so it read a third more from flash per token,
and the extra cache bookkeeping cost more than the waiting it saved. The hit rate didn't change.

Calibration text: Hindi Wikipedia, CMU's Hinglish dialogue set and wikitext, fetched with
[`scripts/fetch_calib.py`](scripts/fetch_calib.py) (CC BY-SA, not stored in this repo). Across about
34k calibration tokens only 3 of the 704 experts were never routed to (in layers 10, 14 and 15,
the same ones in the English-only run), so rarely used experts are rare, not dead.

### Smaller things

- **Prefill reads every expert once.** A 30–50 token prompt touches nearly all experts in every layer,
  so prefill takes about 19.5 s no matter how short the prompt is (4158 MB ÷ 214 MB/s).
  Loading the model adds about 27 s.
- **Don't run two at once.** Two runs that each pin 1.5–2 GB of RAM made the phone power itself off.
  The benchmark script refuses to start a second run.
- **A one-second USB glitch used to kill a run**, because the run lived inside the adb session.
  Runs now start detached on the phone and the laptop just collects the result.

## Run it yourself

You need a Linux machine with `adb` and Python 3, and an arm64 Android phone with USB debugging on
and about 5.5 GB free on internal storage (an SD card is far too slow for this).

```bash
git clone https://github.com/yranjan06/ai-for-old-android-phones
cd ai-for-old-android-phones
bash scripts/setup_check.sh        # phone info, gets bmoe-cli onto the phone
```

Then download the model and copy it to the phone:

```bash
wget https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF/resolve/main/LFM2.5-8B-A1B-Q4_0.gguf
adb push LFM2.5-8B-A1B-Q4_0.gguf /data/local/tmp/bmoe/
```

And run:

```bash
RUNS=1 PROMPTS=en_fridge bash scripts/bench.sh     # a 5-minute check
bash scripts/bench.sh                              # the full benchmark, about 3.5 hours
bash scripts/monitor.sh                            # live view, from a second terminal
```

To build the low-bit-expert file (section 9) you also need `llama-quantize` and `llama-imatrix`
from a [llama.cpp](https://github.com/ggml-org/llama.cpp) build in `llama.cpp/`, and both the Q4_0
and the Q8_0 file (9 GB) in `models/`:

```bash
python3 scripts/fetch_calib.py                     # calibration text -> local/calib/
./llama.cpp/build/bin/llama-imatrix -m models/LFM2.5-8B-A1B-Q4_0.gguf \
  -f local/calib/calib_mixed.txt -o local/imatrix/imatrix_mixed.gguf -c 512
bash scripts/make_quant.sh C local/imatrix/imatrix_mixed.gguf
MODEL=LFM2.5-8B-A1B-e3k-C-from-q8_0.gguf bash scripts/eval_ppl.sh   # after copying it to the phone
```

The core mask in `scripts/bench.sh` (`c0` = cores 6 and 7) is for the Helio G95.
`setup_check.sh` prints which cores are the big ones on your phone.

## What's where

| Folder | What's in it |
|---|---|
| [`scripts/`](scripts) | `setup_check.sh` checks the phone and installs the engine · `bench.sh` runs the benchmark (`TRACE=1` also records routing, `IOTRACE=1` every expert read) · `eval_mcq.sh` quality test (`ROTATE=1` cancels position bias) · `eval_ppl.sh` perplexity on held-out passages · `fetch_calib.py` builds the calibration text · `make_quant.sh` builds the low-bit-expert file · `format_speed.sh` speed of each quantization format · `monitor.sh` live view |
| [`analysis/`](analysis) | `summarize.py` turns logs into tables · `cache_sim.py` replays a routing trace through LRU, LFU and Belady caches · `score_mcq.py` scores the quality test · `score_ppl.py` scores and compares perplexity runs · `io_summary.py` summarises expert-read traces |
| [`prompts/`](prompts) | the test prompts, including the same five questions in English, Hindi and Hinglish |
| [`eval/`](eval) | 40 multiple-choice and 15 open questions (Hindi, Hinglish, English) for checking answer quality · `ppl/` three passages written in English, Hindi and Hinglish for perplexity |
| [`results/`](results) | every run: raw log, per-token CSV, summary. `phase1/` is the main benchmark, `experiments/` the follow-ups |
| [`docs/`](docs) | the engine's full help text and its memory plan for this model |

## What's next

- More held-out text per language, so the quality comparison can resolve a few percent
- Find out why the new file reads faster from flash (same read size, same queue depth)
- Fewer bits only for the experts a language rarely uses, which needs per-expert types in the file
- Try a file layout that keeps a layer's experts together, to get closer to the sequential read speed
- A small offline Hindi chat demo on a faster model

## Credits

The heavy lifting is done by [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) (expert streaming
engine) and [llama.cpp](https://github.com/ggml-org/llama.cpp). The model is
[LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI. This repo only adds
the benchmark harness, the measurements and the analysis.

## License

The scripts in this repo are Apache-2.0. The model and the engine come with their own licenses.
