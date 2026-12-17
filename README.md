# AI for old Android phones

I wanted to know how far a cheap phone can be pushed with a modern language model, fully offline.
So I took an 8-billion-parameter model and ran it on a 2021 Redmi Note 10S with 6 GB of RAM.
The model file is 4.84 GB. After Android takes its share, the phone has about 3 GB free.

It runs. About 1 token per second in English and 1.4 in Hindi. This repo has the scripts,
every raw log, and what I learned about *why* it runs at that speed.

| | |
|---|---|
| **Phone** | Redmi Note 10S · Helio G95 (2× Cortex-A76 + 6× Cortex-A55) · 6 GB RAM · UFS 2.2 · Android 12 |
| **Model** | [LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI, Q4_0, 4.84 GB |
| **Engine** | [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) `bmoe-cli` v0.38.0 (built on llama.cpp) |
| **Speed** | 1.05 tokens/s (English) · 1.40 tokens/s (Hindi) · 1.5 GB expert cache |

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

The core mask in `scripts/bench.sh` (`c0` = cores 6 and 7) is for the Helio G95.
`setup_check.sh` prints which cores are the big ones on your phone.

## What's where

| Folder | What's in it |
|---|---|
| [`scripts/`](scripts) | `setup_check.sh` checks the phone and installs the engine · `bench.sh` runs the benchmark (`TRACE=1` also records routing) · `eval_mcq.sh` quality test (`ROTATE=1` cancels position bias) · `format_speed.sh` speed of each quantization format · `monitor.sh` live view |
| [`analysis/`](analysis) | `summarize.py` turns logs into tables · `cache_sim.py` replays a routing trace through LRU, LFU and Belady caches · `score_mcq.py` scores the quality test |
| [`prompts/`](prompts) | the test prompts, including the same five questions in English, Hindi and Hinglish |
| [`eval/`](eval) | 40 multiple-choice and 15 open questions (Hindi, Hinglish, English) for checking answer quality |
| [`results/`](results) | every run: raw log, per-token CSV, summary. `phase1/` is the main benchmark, `experiments/` the follow-ups |
| [`docs/`](docs) | the engine's full help text and its memory plan for this model |

## What's next

- Lower-bit experts in Q3_K (about 30% more of them fit in the same cache), with the importance
  matrix calibrated on Hindi and Hinglish as well as English, then the same speed and quality tests
- Try a file layout that keeps a layer's experts together, to get closer to the sequential read speed
- A small offline Hindi chat demo on a faster model

## Credits

The heavy lifting is done by [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) (expert streaming
engine) and [llama.cpp](https://github.com/ggml-org/llama.cpp). The model is
[LFM2.5-8B-A1B](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B-GGUF) by Liquid AI. This repo only adds
the benchmark harness, the measurements and the analysis.

## License

The scripts in this repo are Apache-2.0. The model and the engine come with their own licenses.
