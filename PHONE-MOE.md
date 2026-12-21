# phone-moe

Measure a mixture-of-experts model on your own Android phone: how fast it runs per language, where the
time goes, how fast it would run with a bigger or smaller expert cache, and what fewer bits cost in
quality. One command, or a small web app. It grew out of the measurements in the [main README](README.md).

## Get started

`phone-moe` wraps the scripts below into one command. Plug in a phone, point it at a
mixture-of-experts GGUF, and it tells you how fast that model runs on that phone, per language,
and how fast it would run with a bigger or smaller expert cache.

You need a Linux machine with `adb` and Python 3, and an arm64 Android phone with USB debugging on
and room for the model on internal storage (an SD card is far too slow for this).

```bash
git clone https://github.com/yranjan06/ai-for-old-android-phones
cd ai-for-old-android-phones
./phone-moe setup                                  # puts the engine (bmoe-cli) on the phone
./phone-moe models LiquidAI/LFM2.5-8B-A1B-GGUF     # any Hugging Face GGUF repo: lists files and sizes
./phone-moe download LiquidAI/LFM2.5-8B-A1B-GGUF LFM2.5-8B-A1B-Q4_0.gguf   # sha256 checked against Hugging Face
./phone-moe push models/LFM2.5-8B-A1B-Q4_0.gguf    # copies it and checks the sha256 on the phone
```

## Commands

| Command | What you get | Time |
|---|---|---|
| `./phone-moe check MODEL` | big cores (from the kernel's cpu_capacity), free RAM, flash read speed (one long read vs. four scattered ones, which is what expert streaming does), the model's memory plan | 2 min |
| `./phone-moe bench MODEL [CACHE_MIB]` | the same two questions asked in English, Hindi and Hinglish: tok/s, **words/s**, cache hit, time to first token, per answer language | ~25 min |
| `./phone-moe predict MODEL [CACHE_MIB]` | one run that records which expert each token used, then predicted tok/s at 500–2500 MiB of cache (and whether each size fits in RAM) | ~10 min |
| `./phone-moe quality MODEL` | 40 multiple-choice questions, each asked 4 times with the options rotated, plus perplexity on 9 passages | ~1.5 h |
| `./phone-moe compare results/A results/B` | two quality runs side by side | seconds |
| `./phone-moe report` | the newest of each, in one markdown file | seconds |
| `./phone-moe dashboard` | the same as one HTML page with charts: speed by language, where the time goes, cache size → speed, quality | seconds |

## The web app

`./phone-moe ui` opens a small web app in your browser, with four pages:

| Page | What it does |
|---|---|
| Phone | connection, chip, free RAM and storage, a getting-started checklist, engine setup |
| Models | what is on the phone and on the laptop, copy to the phone, and a Hugging Face picker (type a repo, pick a file, download, sha256 checked) |
| Run | Check, Bench, Predict, Quality, with a live log, progress and Stop |
| Results | the dashboard; pick two quality runs to compare two models; **Download results** gives a zip of the dashboard and raw logs with the phone's serial number and your home folder taken out |

It listens on this laptop only (127.0.0.1), runs one job at a time, and every button runs the same
`./phone-moe` command shown above, so the results are identical. Nothing to install beyond Python 3.

## Tests

`./phone-moe test` runs the test suite (46 tests, a few seconds, no phone needed): the prompt formats
against the prompts the phone actually ran, the predictor against phone runs it never saw, the
dashboard, the web app end to end with a fake phone, the Hugging Face download with a fake server,
and dry runs of the benchmark script.
It listens on this laptop only (127.0.0.1), runs one job at a time, and every button runs the same
`./phone-moe` command shown above, so the results are identical. Nothing to install beyond Python 3.

`MODEL` is the file name on the phone. Results go to `results/`; nothing on the phone is deleted.
Close any app that runs a model before you start: two runs that each hold 1.5 GB of RAM can make
a 6 GB phone power off.

## How `predict` works, and why to trust it

 the routing trace is replayed through the same LRU policy
the engine uses at each cache size, and time per token = compute + (1 − hit) × expert bytes per
token ÷ flash speed. From one 1500 MiB run of the Q4_0 file it predicted 0.71 tok/s at 1000 MiB
(measured: 0.69) and 0.34 tok/s with no cache (measured: 0.39).

What it gave on the test phone (file A, [run](results/experiments/predict_cache_e3k_A_20261222_015703/predict.md)):

| Expert cache | English tok/s | Hindi tok/s |
|---|---|---|
| 500 MiB | 0.81 | 0.96 |
| 1000 MiB | 1.03 | 1.43 |
| **1500 MiB (measured)** | **1.35** | **1.83** |
| 2000 MiB | 1.70 | 2.24 |
| 2500 MiB | 2.05 | 2.57 |

Recording the trace costs some speed (about 0.15 s per token here), and the prediction starts from
the traced run, so it is on the low side: the real speed at each size will be a little higher.
Flash speed also varies from run to run on some phones (up to 2× on this one), which moves every row.

## Which models

Any mixture-of-experts GGUF that llama.cpp loads should work: `check` reads the model family from
the engine's plan and picks a hand-written prompt format (LFM2/LFM2.5, Qwen, Gemma, OLMoE; thinking
off). For other families the benchmark uses the engine's own template and the multiple-choice test is
skipped (perplexity needs no template). Tested on one phone and one model family so far (Helio G95,
6 GB, UFS 2.2; LFM2.5-8B-A1B). Results from other phones are very welcome.

## Credits

The engine is [BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) (`bmoe-cli`), built on
[llama.cpp](https://github.com/ggml-org/llama.cpp). phone-moe drives it over adb and adds the analysis,
the dashboard and the web app. Apache-2.0, like the rest of this repo.
