#!/usr/bin/env python3
"""Build the imatrix calibration texts from public datasets (standard library only).

    python3 scripts/fetch_calib.py            # writes local/calib/

Three sources, read through the Hugging Face dataset viewer API (JSON rows, no parquet):
  en  Salesforce/wikitext, wikitext-2-raw-v1, train       CC BY-SA 3.0 / GFDL
  hi  wikimedia/wikipedia, 20231101.hi, train             CC BY-SA 3.0 / GFDL
  hg  festvox/cmu_hinglish_dog, train, field hi_en        CC BY-SA 3.0 / GFDL (as listed on the Hub)
      (Roman-script Hinglish chat about films, CMU Document Grounded Conversations)

Offsets are spread evenly over each split (or drawn with a fixed seed), so a rerun gives
the same text. Output (gitignored, the texts are share-alike and are not part of the repo):
  local/calib/en.txt, hi.txt, hg.txt      ~10k tokens each
  local/calib/en_30k.txt                  ~30k tokens of English (same size as the mix)
  local/calib/calib_mixed.txt             hi + hg + en, ~30k tokens
  local/calib/calib_en.txt                = en_30k.txt
  local/calib/sources.md                  what was taken from where

Token counts are estimated from words (en ~1.3, hi ~2.4, hg ~1.6 tokens per word).
None of this text may overlap with eval/ppl/ (those passages were written for this project).
"""
import json
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://datasets-server.huggingface.co/rows"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "local" / "calib"
TARGET_TOKENS = 10_000
TOK_PER_WORD = {"en": 1.3, "hi": 2.4, "hg": 1.6}
fetched_bytes = 0


def rows(dataset, config, split, offset, length):
    global fetched_bytes
    q = urllib.parse.urlencode(dict(dataset=dataset, config=config, split=split, offset=offset, length=length))
    for attempt in range(6):
        try:
            with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
                body = r.read()
            fetched_bytes += len(body)
            time.sleep(1.5)                       # be polite to the API
            return [x["row"] for x in json.loads(body)["rows"]]
        except Exception as e:                    # rate limit or a network hiccup: wait and retry
            wait = 30 * (attempt + 1)
            if isinstance(e, urllib.error.HTTPError) and e.headers.get("Retry-After", "").isdigit():
                wait = max(wait, int(e.headers["Retry-After"]))
            print(f"  retry {attempt + 1} in {wait} s ({e})")
            time.sleep(wait)
    raise SystemExit(f"could not fetch {dataset} offset {offset}")


def words(text):
    return len(text.split())


def english(target_words):
    """Short 25-line blocks of wikitext-2 train, spread over the whole split.

    One wikitext line is a whole paragraph (~60 words), so long blocks would come from
    only a handful of articles; short, spread-out blocks give many different topics."""
    total, parts, got, used = 36718, [], 0, []
    for off in range(0, total - 25, 900):
        block = "".join(r["text"] for r in rows("Salesforce/wikitext", "wikitext-2-raw-v1", "train", off, 25))
        block = re.sub(r"\n{3,}", "\n\n", block).strip()
        if not block:
            continue
        parts.append(block); got += words(block); used.append(off)
        if got >= target_words:
            break
    return "\n\n".join(parts), f"rows at offsets {used} (25 lines each)"


def hindi(target_words, seed=7):
    """Random articles from Hindi Wikipedia; the first ~600 words of each, cut at a sentence end."""
    rng, parts, got, used = random.Random(seed), [], 0, []
    while got < target_words:
        off = rng.randrange(163093)
        art = rows("wikimedia/wikipedia", "20231101.hi", "train", off, 1)[0]
        text = art["text"].strip()
        if words(text) < 150:                     # skip stubs and lists
            continue
        cut = " ".join(text.split(" ")[:600])
        end = cut.rfind("।")
        if end > 200:
            cut = cut[:end + 1]
        parts.append(cut); got += words(cut); used.append(f"{off} ({art['title']})")
    return "\n\n".join(parts), "articles " + ", ".join(used)


def hinglish(target_words):
    """Consecutive chat turns (hi_en field) from evenly spaced 100-row blocks."""
    total, parts, got, used = 8060, [], 0, []
    for off in range(0, total - 100, 500):
        turns = [r["translation"]["hi_en"].strip() for r in rows("festvox/cmu_hinglish_dog", "default", "train", off, 100)]
        turns = [t for t in turns if words(t) >= 3]
        block = "\n".join(turns)
        parts.append(block); got += words(block); used.append(off)
        if got >= target_words:
            break
    return "\n\n".join(parts), f"rows at offsets {used} (100 rows each, turns with < 3 words dropped)"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    notes = ["# Calibration text sources", ""]
    texts = {}
    for lang, fn, n_tokens in (("hi", hindi, TARGET_TOKENS), ("hg", hinglish, TARGET_TOKENS),
                               ("en_30k", english, 3 * TARGET_TOKENS)):
        tpw = TOK_PER_WORD[lang[:2]]
        done, how_file = OUT / f"{lang}.txt", OUT / f"{lang}.how"
        if done.exists():                         # fetched by an earlier run: reuse, fewer API calls
            text = done.read_text(encoding="utf-8").strip()
            how = how_file.read_text(encoding="utf-8").strip() if how_file.exists() else "fetched by an earlier run (same offsets / seed)"
            print(f"{lang}: reusing {done.name}")
        else:
            print(f"{lang}: fetching ~{n_tokens} tokens (~{int(n_tokens / tpw)} words)")
            text, how = fn(int(n_tokens / tpw))
            done.write_text(text + "\n", encoding="utf-8")
            how_file.write_text(how + "\n", encoding="utf-8")
        texts[lang] = text
        notes.append(f"- {lang}: {words(text)} words, ~{int(words(text) * tpw)} tokens. {how}")
        print(f"  {words(text)} words")

    # the 10k-token English part of the mix = the first third of the 30k English text
    en_words = texts["en_30k"].split(" ")
    texts["en"] = " ".join(en_words[: len(en_words) // 3])
    (OUT / "en.txt").write_text(texts["en"] + "\n", encoding="utf-8")
    (OUT / "calib_mixed.txt").write_text("\n\n".join(texts[k] for k in ("hi", "hg", "en")) + "\n", encoding="utf-8")
    (OUT / "calib_en.txt").write_text(texts["en_30k"] + "\n", encoding="utf-8")

    notes += ["", "Licenses: Wikipedia and wikitext text is CC BY-SA 3.0 / GFDL; cmu_hinglish_dog is listed",
              "on the Hub as CC BY-SA 3.0 / GFDL. Used only to compute importance statistics (imatrix).",
              f"Fetched {fetched_bytes / 1e6:.2f} MB from {API} on {time.strftime('%Y-%m-%d')}."]
    (OUT / "sources.md").write_text("\n".join(notes) + "\n", encoding="utf-8")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
