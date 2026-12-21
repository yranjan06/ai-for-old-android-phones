#!/usr/bin/env python3
"""Build a larger held-out perplexity set, one file per language (standard library only).

    python3 scripts/fetch_eval.py             # writes local/eval_big/

The nine hand-written passages in eval/ppl/ are ~300-700 tokens per language, so a single
passage can move a language's average by several percent. This set is ~10x larger and comes
from splits the calibration text (scripts/fetch_calib.py) never touched:

  en  Salesforce/wikitext, wikitext-2-raw-v1, TEST split          (calibration used train)
  hi  wikimedia/wikipedia, 20231101.hi, articles drawn with another seed, excluding every
      offset the calibration seed could have produced              (only a train split exists)
  hg  festvox/cmu_hinglish_dog, TEST split, field hi_en            (calibration used train)

Same sources as the calibration text, so this measures held-out text of the same kind;
eval/ppl/ stays the out-of-domain check. Output is gitignored (share-alike text):
  local/eval_big/en.txt, hi.txt, hg.txt, sources.md
After writing, it reports how many 8-word sequences each file shares with the calibration
text (should be ~0).
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_calib as fc                          # rows() with retry/backoff, words()

ROOT = fc.ROOT
OUT = ROOT / "local" / "eval_big"
TARGET_TOKENS = 8_000                             # per language; the runner can use fewer chunks


def english(target_words):
    """6-line blocks spread over the whole wikitext-2 test split (4358 lines, ~60 articles).

    One line is a whole paragraph, so long blocks would come from only a few articles."""
    parts, got, used = [], 0, []
    for off in range(0, 4358 - 6, 100):
        block = "".join(r["text"] for r in fc.rows("Salesforce/wikitext", "wikitext-2-raw-v1", "test", off, 6)).strip()
        if not block:
            continue
        parts.append(block); got += fc.words(block); used.append(off)
        if got >= target_words:
            break
    return "\n\n".join(parts), f"test split, rows at offsets {used} (6 lines each)"


def hindi(target_words, seed=2026):
    """Random Hindi Wikipedia articles (first ~600 words), never one the calibration seed drew."""
    calib_rng = random.Random(7)                  # fetch_calib.hindi() drew from this sequence
    banned = {calib_rng.randrange(163093) for _ in range(500)}
    rng, parts, got, used = random.Random(seed), [], 0, []
    while got < target_words:
        off = rng.randrange(163093)
        if off in banned:
            continue
        art = fc.rows("wikimedia/wikipedia", "20231101.hi", "train", off, 1)[0]
        text = art["text"].strip()
        if fc.words(text) < 150:
            continue
        cut = " ".join(text.split(" ")[:600])
        end = cut.rfind("।")
        if end > 200:
            cut = cut[:end + 1]
        parts.append(cut); got += fc.words(cut); used.append(f"{off} ({art['title']})")
    return "\n\n".join(parts), "articles " + ", ".join(used)


def hinglish(target_words):
    """Consecutive chat turns from the test split (960 rows), 100-row blocks spread over it."""
    parts, got, used = [], 0, []
    for off in range(0, 960 - 100, 190):
        turns = [r["translation"]["hi_en"].strip() for r in fc.rows("festvox/cmu_hinglish_dog", "default", "test", off, 100)]
        turns = [t for t in turns if fc.words(t) >= 3]
        block = "\n".join(turns)
        parts.append(block); got += fc.words(block); used.append(off)
        if got >= target_words:
            break
    return "\n\n".join(parts), f"test split, rows at offsets {used} (100 rows each, turns with < 3 words dropped)"


def shingles(text, n=8):
    w = text.split()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    calib = {"en": "en_30k.txt", "hi": "hi.txt", "hg": "hg.txt"}
    notes = ["# Held-out perplexity text sources", ""]
    for lang, fn in (("en", english), ("hi", hindi), ("hg", hinglish)):
        tpw = fc.TOK_PER_WORD[lang]
        done = OUT / f"{lang}.txt"
        if done.exists():
            text, how = done.read_text(encoding="utf-8").strip(), "fetched by an earlier run"
            print(f"{lang}: reusing {done.name}")
        else:
            print(f"{lang}: fetching ~{TARGET_TOKENS} tokens (~{int(TARGET_TOKENS / tpw)} words)")
            text, how = fn(int(TARGET_TOKENS / tpw))
            done.write_text(text + "\n", encoding="utf-8")
        cpath = fc.OUT / calib[lang]
        shared = len(shingles(text) & shingles(cpath.read_text(encoding="utf-8"))) if cpath.exists() else -1
        line = f"- {lang}: {fc.words(text)} words, ~{int(fc.words(text) * tpw)} tokens, {shared} 8-word sequences shared with calibration. {how}"
        notes.append(line); print(" ", line[:160])
    notes += ["", "Licenses: Wikipedia and wikitext text is CC BY-SA 3.0 / GFDL; cmu_hinglish_dog is listed",
              "on the Hub as CC BY-SA 3.0 / GFDL. Used only to measure perplexity; not stored in this repo."]
    (OUT / "sources.md").write_text("\n".join(notes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
