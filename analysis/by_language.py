#!/usr/bin/env python3
"""Speed per answer language, from a benchmark folder's results.csv.

    python3 analysis/by_language.py results/bench_<stamp>

Groups runs by the language of the prompt (prompt names end in _en, _hi or _hg; the
older names en_*, hi_*, hinglish_*, code_* work too) and writes by_language.md.

tok/s alone misleads across languages: Hindi in Devanagari costs about twice the
tokens per word of English with this tokenizer, so words/s is the reader's speed.
Totals are summed over the runs (tokens over seconds), not averaged per run.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

NAMES = {"en": "English", "hi": "Hindi (Devanagari)", "hg": "Hinglish (Roman)", "code": "Code"}


def lang(prompt):
    for suf in ("_en", "_hi", "_hg"):
        if prompt.endswith(suf):
            return suf[1:]
    for pre, l in (("en_", "en"), ("hi_", "hi"), ("hinglish_", "hg"), ("code_", "code")):
        if prompt.startswith(pre):
            return l
    return "other"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main(args):
    if len(args) != 1:
        print(__doc__)
        return 1
    d = Path(args[0])
    rows = [r for r in csv.DictReader(open(d / "results.csv")) if r.get("exit") == "0"]
    if not rows:
        print("no finished runs in", d)
        return 1
    g = defaultdict(list)
    for r in rows:
        g[lang(r["prompt"])].append(r)

    out = ["| answer language | runs | tok/s | words/s | tokens per word | cache hit % | first token s | Devanagari % |",
           "|---|---|---|---|---|---|---|---|"]
    for l in ("en", "hi", "hg", "code", "other"):
        rs = g.get(l)
        if not rs:
            continue
        tok = sum(f(r["n_gen"]) or 0 for r in rs)
        sec = sum((f(r["n_gen"]) or 0) * (f(r["s_per_tok"]) or 0) for r in rs)
        words = sum(f(r["out_words"]) or 0 for r in rs)
        hit = [f(r["hit_pct"]) for r in rs if f(r["hit_pct"]) is not None]
        ttft = [f(r["ttft_s"]) for r in rs if f(r["ttft_s"]) is not None]
        deva = [f(r["deva_pct"]) for r in rs if f(r["deva_pct"]) is not None]
        mean = lambda v: sum(v) / len(v) if v else float("nan")
        out.append(f"| {NAMES.get(l, l)} | {len(rs)} | {tok / sec:.2f} | {words / sec:.2f} | {tok / max(words, 1):.2f} | "
                   f"{mean(hit):.1f} | {mean(ttft):.1f} | {mean(deva):.0f} |")
    out += ["", "words/s = words the reader gets per second. A Hinglish question can be answered in Devanagari;",
            "the Devanagari % column shows which script the answers came out in."]
    text = "\n".join(out)
    (d / "by_language.md").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
