# AI for old Android phones

I wanted to know how far a cheap phone can be pushed with a modern language model, fully offline.
So I took an 8-billion-parameter model and ran it on a 2021 Redmi Note 10S with 6 GB of RAM.
The model file is 4.84 GB. After Android takes its share, the phone has about 3 GB free.

It runs. With the official 4-bit file, about 1 token per second in English and 1.4 in Hindi. With
the experts rebuilt in fewer bits ([section 9](#9-lower-bit-experts-about-16-faster-with-no-measurable-loss)),
about 1.6 in English and 2.3 in Hindi, with no measurable loss in perplexity, and up to 2 and 2.5 when
the phone's flash happens to read fast. This repo has the scripts, every raw log, and what I learned
about *why* it runs at that speed.

**Try it:** the low-bit file is on
[Hugging Face](https://huggingface.co/imranjan/LFM2.5-8B-A1B-LowBitExperts-BudgetPhone-HindiTested-GGUF),
and [NoNet Brain](https://github.com/yranjan06/nonet-brain) is an Android app that runs it on the
phone (APK on its Releases page).

| | |
|---|---|
| **Phone** | Redmi Note 10S · Helio G95 (2× Cortex-A76 + 6× Cortex-A55) · 6 GB RAM · UFS 2.2 · Android 12 |
| **Model** | [LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI, Q4_0, 4.84 GB |
| **Engine** | [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) `bmoe-cli` v0.38.0 (built on llama.cpp) |
| **Speed** | Q4_0: 1.05 tokens/s (English) · 1.40 tokens/s (Hindi) · 1.5 GB expert cache |
| | Low-bit experts (3958 MiB): 1.5–2.1 tokens/s (English) · 2.3–2.5 tokens/s (Hindi), depending on the flash speed that day |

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
reads get about 214 MB/s, and four scattered streams at once drop to 139 MB/s. Later runs showed
that the scattered speed also swings by up to 2× from one run to the next (section 9).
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

### 9. Lower-bit experts: about 1.6× faster, with no measurable loss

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

I built three versions that differ only in the importance matrix (the calibration text that tells the
quantizer which weights matter most): **A** with none, **B** with an English one, **C** with a mixed
Hindi + Hinglish + English one.

![Low-bit experts vs the official 4-bit file](docs/img/lowbit-speed.png)

**Speed.** Same five prompts, 256 tokens, 1500 MiB cache. Q4_0 numbers are the Phase 1 medians.
File A was run on 22 Dec ([run](results/experiments/speed_e3k_A_20261222_000538)), file B on 18 Dec
([run](results/experiments/speed_e3k_B_20261218_221502)). A and B have the same size and formats.

| Prompt | Q4_0 tok/s | **File A** | A vs Q4_0 | File B (18 Dec) | Cache hit, Q4_0 → A | Time to first token |
|---|---|---|---|---|---|---|
| en_fridge | 1.00 | **1.53** | 1.5× | 2.12 | 72% → 81% | 50 s → 32 s |
| en_story | 1.05 | **1.71** | 1.6× | 1.94 | 73% → 79% | 45 s → 30 s |
| code_palindrome | 1.02 | **1.67** | 1.6× | 1.86 | 72% → 79% | 47 s → 31 s |
| hi_monsoon | 1.41 | **2.31** | 1.6× | 2.51 | 81% → 87% | 48 s → 31 s |
| hinglish_budget | 1.39 | **1.58** | 1.1× | 1.84 | 80% → 76% | 49 s → 32 s |

The cache simulator predicted these hit rates almost exactly (81% English, 87% Hindi), and with them
about 1.5×. A and B hit the cache the same way; B was faster only because the flash read faster that
evening (engine: about 370 MiB/s for B, 213–290 MiB/s for A). The Hinglish prompt gains least because
the low-bit model answers it in English, not in Devanagari, and English caches worse (section 2).

**The flash speed moves around.** For a while it looked as if the new file itself read faster. It
doesn't: the same file A, read the same way, came out at 269–325 MB/s at 01:38 and 385–415 MB/s at
01:56 (four scattered `dd` reads at once,
[`flash_read_probe.md`](results/experiments/flash_read_probe.md)). On 18 Dec a fresh copy of the
Q4_0 file read at 186 MiB/s minutes after file B read at about 370. So on this phone the scattered
read speed swings by up to 2× from one run to the next, whatever the file. What drives it (background
storage maintenance, heat, how full the storage is) is still open. It matters: by the formula at the
top, 213 vs 370 MiB/s is the difference between 1.5 and 2.1 tokens per second. The honest number for
low-bit experts is **about 1.5–1.6× at the flash's usual speed, up to about 2× when it reads fast.**

![Same phone, same kind of reads, different speed](docs/img/flash-swing.png)

All rows are four scattered reads with `dd`, except the fresh 4-bit copy on 18 Dec, which is the
engine's own read rate during a benchmark run (the same kind of reads, measured inside `bmoe-cli`).

**Quality: perplexity.** Held-out text the calibration never saw: about 8,000 tokens per language
(English: WikiText-2 test; Hindi: Wikipedia articles not used for calibration; Hinglish: CMU Hinglish
DoG test), 512-token chunks, run on the laptop with llama.cpp
([`scripts/fetch_eval.py`](scripts/fetch_eval.py), [`scripts/eval_ppl_laptop.sh`](scripts/eval_ppl_laptop.sh),
[`analysis/score_ppl_big.py`](analysis/score_ppl_big.py),
[results](results/ppl_big_20261219_004702/summary.md)). Change against the official Q4_0, paired by
chunk, with a 90% bootstrap interval; lower is better:

| | English | Hindi | Hinglish |
|---|---|---|---|
| **A: no imatrix** | **+1.3%** [−2.2, +4.9] | **−0.9%** [−2.7, +1.0] | **+2.1%** [−1.7, +5.6] |
| B: English imatrix | +8.5% [+4.2, +13.1] | +4.6% [+2.9, +6.3] | +6.0% [+0.8, +11.2] |
| C: Hindi + Hinglish + English imatrix | +7.7% [+3.8, +11.4] | +4.9% [+2.8, +7.1] | −1.1% [−5.5, +3.1] |

![What fewer bits cost in quality](docs/img/quality-ci.png)

- **A shows no measurable loss in any language**: every interval includes zero.
- **Both importance matrices cost 5–8% in English and Hindi.** I computed them on the Q4_0 model
  (the 8 GB laptop could not hold the Q8_0 or BF16 one), which is the first suspect; it is not settled.
- **Given an imatrix, the calibration language matters for Hinglish.** C against B directly:
  English −0.8% [−3.2, +1.7], Hindi +0.3% [−0.9, +1.4], **Hinglish −6.7% [−9.2, −4.2]**, C better
  on 14 of 17 chunks ([C vs B](results/ppl_big_20261219_004702/summary_vs_B.md)). Calibrating on
  Hindi and Hinglish protects Hinglish at no cost to the other two.
- An earlier, smaller test on nine passages ([`eval/ppl/`](eval/ppl)) pointed the same way but had
  about ±5% noise per language, too much to separate the files.

**Quality: multiple choice** (rotated, as in section 7;
[A](results/experiments/mcq_rotated_e3k_A_20261222_002121),
[C](results/experiments/mcq_rotated_e3k_C_20261218_230147)):

| | Questions | Q4_0 | **File A** | File C | Probability of the right letter, Q4_0 → A |
|---|---|---|---|---|---|
| English | 8 | 8 | **8** | 8 | 0.97 → 0.95 |
| Hindi | 20 | 14 | **14** | 14 | 0.59 → 0.57 |
| Hinglish | 12 | 9 | **6** | 6 | 0.34 → 0.29 |
| All | 40 | 31 | **28** | 28 | 0.59 → 0.56 |

English and Hindi hold. Both low-bit files lose three Hinglish questions: these were near-ties in the
4-bit model already (the right letter got 0.34 on average), and a small push flips them. With 12
questions that is close to noise, but it agrees with section 7: Hinglish is where fewer bits show first.

**File A is the one I'm keeping and releasing**: no imatrix, no measurable perplexity loss, the same
speed as the others.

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

## Measure your own phone

[`phone-moe`](PHONE-MOE.md) wraps the scripts below into one command and a small web app: plug in a
phone, pick a mixture-of-experts GGUF (from Hugging Face or your laptop), and it measures speed per
language, predicts the speed at other cache sizes, checks quality, and shows it all on a dashboard.

```bash
./phone-moe setup && ./phone-moe ui        # or: ./phone-moe check / bench / predict / quality MODEL
```

Details, every command, and the test suite: [PHONE-MOE.md](PHONE-MOE.md).

## Reproduce the results

You need a Linux machine with `adb` and Python 3, and an arm64 Android phone with USB debugging on
and room for the model on internal storage (an SD card is far too slow for this).

```bash
git clone https://github.com/yranjan06/ai-for-old-android-phones && cd ai-for-old-android-phones
./phone-moe setup                                                        # engine onto the phone
./phone-moe download LiquidAI/LFM2.5-8B-A1B-GGUF LFM2.5-8B-A1B-Q4_0.gguf  # 4.5 GiB into models/
./phone-moe push models/LFM2.5-8B-A1B-Q4_0.gguf
MODEL=LFM2.5-8B-A1B-Q4_0.gguf RUNS=1 PROMPTS=en_fridge bash scripts/bench.sh   # a 5-minute check
MODEL=LFM2.5-8B-A1B-Q4_0.gguf bash scripts/bench.sh                            # Phase 1, about 3.5 hours
bash scripts/monitor.sh                                                  # live view, from a second terminal
```

To build the low-bit-expert files (section 9) you also need `llama-quantize`, `llama-imatrix` and
`llama-perplexity` from a [llama.cpp](https://github.com/ggml-org/llama.cpp) build in `llama.cpp/`,
and the Q8_0 file (8.4 GiB) in `models/`:

```bash
bash scripts/make_quant.sh A                                 # file A: no importance matrix (the one I keep)
python3 scripts/fetch_calib.py                               # calibration text -> local/calib/ (for B and C)
./llama.cpp/build/bin/llama-imatrix -m models/LFM2.5-8B-A1B-Q4_0.gguf \
  -f local/calib/calib_mixed.txt -o local/imatrix/imatrix_mixed.gguf -c 512
bash scripts/make_quant.sh C local/imatrix/imatrix_mixed.gguf
python3 scripts/fetch_eval.py && bash scripts/eval_ppl_laptop.sh   # the held-out perplexity test, on the laptop
python3 analysis/score_ppl_big.py results/ppl_big_<stamp>
```

Run directly, the scripts default to the Helio G95's big cores (`MASK=c0`, `THREADS=2`);
`phone-moe` finds and passes your phone's own.

## What's where

| Folder | What's in it |
|---|---|
| [`phone-moe`](phone-moe) | one command and a web app to measure your own phone, see [PHONE-MOE.md](PHONE-MOE.md) |
| [`tests/`](tests) | the test suite (`./phone-moe test`) |
| [`scripts/`](scripts) | `setup_check.sh` checks the phone and installs the engine · `bench.sh` runs the benchmark (`TRACE=1` also records routing, `IOTRACE=1` every expert read) · `eval_mcq.sh` quality test (`ROTATE=1` cancels position bias) · `eval_ppl.sh` perplexity on held-out passages · `fetch_calib.py` builds the calibration text · `make_quant.sh` builds the low-bit-expert file · `format_speed.sh` speed of each quantization format · `monitor.sh` live view · `ui_server.py` + `ui_page.html` the browser UI · `hf_model.py` lists and downloads GGUF files from Hugging Face · `templates.py` chat formats per model family |
| [`analysis/`](analysis) | `summarize.py` turns logs into tables · `by_language.py` speed per answer language · `dashboard.py` the HTML dashboard · `predict.py` tok/s at other cache sizes from one traced run · `cache_sim.py` replays a routing trace through LRU, LFU and Belady caches · `score_mcq.py` scores the quality test · `score_ppl.py` scores and compares perplexity runs · `io_summary.py` summarises expert-read traces |
| [`prompts/`](prompts) | the test prompts, including the same five questions in English, Hindi and Hinglish |
| [`eval/`](eval) | 40 multiple-choice and 15 open questions (Hindi, Hinglish, English) for checking answer quality · `ppl/` three passages written in English, Hindi and Hinglish for perplexity |
| [`results/`](results) | every run: raw log, per-token CSV, summary. `phase1/` is the main benchmark, `experiments/` the follow-ups |
| [`docs/`](docs) | the engine's full help text and its memory plan for this model |

## What's next

- Find out what makes the flash read speed swing by 2× on the same file
- An importance matrix computed on the full-precision model, to see whether the 5–8% English and
  Hindi cost goes away
- Try a file layout that keeps a layer's experts together, to get closer to the sequential read speed
- Results from other phones ([`phone-moe`](PHONE-MOE.md) measures yours)

## How this was built

I am building this project with the help of an AI coding agent. The agent wrote much of the code, ran
many of the experiments on my phone over USB, and helped with the analysis and the writing. I chose the
question, the phone, the languages and what to test next, and I decide what gets published.

You don't have to trust either of us: the raw logs are in [`results/`](results), the scripts that
produced them are in [`scripts/`](scripts) and [`analysis/`](analysis), and earlier claims that turned
out wrong are corrected in the text. If you find a mistake, please open an issue.

## Credits

The heavy lifting is done by [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) (expert streaming
engine) and [llama.cpp](https://github.com/ggml-org/llama.cpp). The model is
[LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI. This repo only adds
the benchmark harness, the measurements and the analysis.

## License

The scripts in this repo are Apache-2.0. The model and the engine come with their own licenses.
