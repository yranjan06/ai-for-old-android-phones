#!/usr/bin/env python3
"""Summarise a perplexity run from scripts/eval_ppl.sh, or compare two of them.

    python3 analysis/score_ppl.py results/ppl_<baseline>
    python3 analysis/score_ppl.py results/ppl_<baseline> results/ppl_<new>

Per-token perplexity cannot be compared across languages: Hindi splits a word into
~2.3 tokens and English into ~1.15, and the later pieces of a word are easy to guess,
which pulls the Hindi average down. So the table also gives nats per word
(nll x scored tokens / words), which is comparable across languages.

With two runs, the same tokens are scored by both models, so the per-text change in
nll is a paired difference: delta ppl % = exp(new nll - old nll) - 1.
Writes summary.md into the last folder given.
"""
import math
import re
import sys
from pathlib import Path

LINE = re.compile(r"^ppl: ([\d.]+)\s+nll: ([\d.]+)\s+next-token hits: (\d+)/(\d+)")


def load(folder):
    folder = Path(folder)
    names = [Path(l.strip()).name for l in open(folder / "list.txt") if l.strip()]
    scores = [m.groups() for m in map(LINE.match, open(folder / "out.txt", errors="replace")) if m]
    if len(scores) != len(names):
        sys.exit(f"{folder}: {len(names)} texts in list.txt but {len(scores)} ppl lines in out.txt")
    rows = {}
    for name, (ppl, nll, hits, toks) in zip(names, scores):
        words = len((folder / "texts" / name).read_text(encoding="utf-8").split())
        rows[name] = dict(lang=name.split("_")[0], nll=float(nll), toks=int(toks), hits=int(hits), words=words)
    return rows


def by_lang(rows):
    out = {}
    for r in rows.values():
        a = out.setdefault(r["lang"], dict(nats=0.0, toks=0, words=0, hits=0))
        a["nats"] += r["nll"] * r["toks"]; a["toks"] += r["toks"]; a["words"] += r["words"]; a["hits"] += r["hits"]
    return out


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    base = load(sys.argv[1])
    new = load(sys.argv[2]) if len(sys.argv) == 3 else None
    md = [f"# Perplexity: {Path(sys.argv[-1]).name}", ""]
    if new:
        md += [f"Baseline: `{Path(sys.argv[1]).name}`, new: `{Path(sys.argv[2]).name}`", ""]

    md += ["| text | tokens | words | tok/word | nll | ppl | top-1 % | nats/word |" + (" new ppl | delta ppl % |" if new else ""),
           "|---|---|---|---|---|---|---|---|" + ("---|---|" if new else "")]
    for name, r in base.items():
        row = (f"| {name.removesuffix('.txt')} | {r['toks']} | {r['words']} | {r['toks'] / r['words']:.2f} | {r['nll']:.4f} | "
               f"{math.exp(r['nll']):.2f} | {100 * r['hits'] / r['toks']:.1f} | {r['nll'] * r['toks'] / r['words']:.2f} |")
        if new:
            n = new[name]
            row += f" {math.exp(n['nll']):.2f} | {100 * (math.exp(n['nll'] - r['nll']) - 1):+.2f} |"
        md.append(row)

    md += ["", "Per language (all tokens of the three texts together):", "",
           "| lang | tokens | nll | ppl | top-1 % | nats/word |" + (" new ppl | delta ppl % |" if new else ""),
           "|---|---|---|---|---|---|" + ("---|---|" if new else "")]
    nb = by_lang(new) if new else None
    for lang, a in sorted(by_lang(base).items()):
        nll = a["nats"] / a["toks"]
        row = f"| {lang} | {a['toks']} | {nll:.4f} | {math.exp(nll):.2f} | {100 * a['hits'] / a['toks']:.1f} | {a['nats'] / a['words']:.2f} |"
        if new:
            nn = nb[lang]["nats"] / nb[lang]["toks"]
            row += f" {math.exp(nn):.2f} | {100 * (math.exp(nn - nll) - 1):+.2f} |"
        md.append(row)
    md += ["", "en = English, hi = Hindi (Devanagari), hg = Hinglish (Roman script). Same three passages in each language.",
           "ppl and top-1 are per token; compare languages with nats/word only."]

    text = "\n".join(md) + "\n"
    (Path(sys.argv[-1]) / "summary.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
