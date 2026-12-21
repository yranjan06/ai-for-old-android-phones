#!/usr/bin/env python3
"""Score a scripts/eval_ppl_laptop.sh run: perplexity per model and language, and the change
against a base model with a paired 90% interval.

    python3 analysis/score_ppl_big.py results/ppl_big_<stamp>            # base = the Q4_0 file
    python3 analysis/score_ppl_big.py results/ppl_big_<stamp> --base NAME

llama-perplexity prints the running perplexity after each 512-token chunk ([1]x,[2]y,...), and
each chunk scores its second half (256 tokens). From the running values we recover every
chunk's own mean log-loss, so two files can be compared chunk by chunk on the same text.
The interval comes from resampling chunks (paired bootstrap), which keeps the heavy tails
(single chunks that are much harder or easier) that made the small passage set noisy.
Writes summary.md next to the logs.
"""
import math
import random
import re
import sys
from pathlib import Path


def chunks(log):
    vals = [float(x) for x in re.findall(r"\[\d+\]([\d.]+),", log.read_text(errors="replace"))]
    cum = [i * math.log(p) for i, p in enumerate(vals, 1)]          # sum of chunk mean-NLLs
    return [c - (cum[i - 1] if i else 0.0) for i, c in enumerate(cum)]


def paired(base, new, reps=4000, seed=1):
    n = min(len(base), len(new))
    d = [new[i] - base[i] for i in range(n)]
    point = math.exp(sum(d) / n) - 1
    rng = random.Random(seed)
    boots = sorted(math.exp(sum(d[rng.randrange(n)] for _ in range(n)) / n) - 1 for _ in range(reps))
    return point, boots[int(0.05 * reps)], boots[int(0.95 * reps)], sum(x < 0 for x in d), n


def main():
    run = Path(sys.argv[1])
    base_name = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else None
    data = {}
    for log in sorted(run.glob("*__*.log")):
        model, lang = log.stem.rsplit("__", 1)
        c = chunks(log)
        if c:
            data.setdefault(model, {})[lang] = c
    models = list(data)
    base = base_name or next((m for m in models if m.endswith("Q4_0")), models[0])
    langs = [l for l in ("en", "hi", "hg") if any(l in data[m] for m in models)]
    short = lambda m: m.replace("LFM2.5-8B-A1B-", "").replace("-from-q8_0", "")

    out = [f"# Perplexity, larger held-out set: {run.name}", "",
           "Per-token perplexity (512-token chunks, second half of each scored). Text: local/eval_big/.", "",
           "| model | " + " | ".join(f"{l} ppl (chunks)" for l in langs) + " |",
           "|---|" + "---|" * len(langs)]
    for m in models:
        cells = []
        for l in langs:
            c = data[m].get(l)
            cells.append(f"{math.exp(sum(c) / len(c)):.2f} ({len(c)})" if c else "-")
        out.append(f"| {short(m)} | " + " | ".join(cells) + " |")

    out += ["", f"Change against {short(base)}, paired by chunk. 90% interval from resampling chunks;",
            "'better' = chunks where the file beat the base. Lower is better.", "",
            "| model | " + " | ".join(langs) + " |", "|---|" + "---|" * len(langs)]
    for m in models:
        if m == base:
            continue
        cells = []
        for l in langs:
            if l in data[m] and l in data[base]:
                p, lo, hi, better, n = paired(data[base][l], data[m][l])
                cells.append(f"{100 * p:+.1f}% [{100 * lo:+.1f}, {100 * hi:+.1f}] · better {better}/{n}")
            else:
                cells.append("-")
        out.append(f"| {short(m)} | " + " | ".join(cells) + " |")
    text = "\n".join(out)
    (run / "summary.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
