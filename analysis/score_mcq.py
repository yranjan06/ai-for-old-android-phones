#!/usr/bin/env python3
"""Score a multiple-choice run from scripts/eval_mcq.sh.

    python3 analysis/score_mcq.py results/mcq_<stamp>
    python3 analysis/score_mcq.py results/mcq_<before> results/mcq_<after>   # compare two runs

The model's pick is the letter with the highest log-probability. Also reports the
average probability given to the right letter, which moves before accuracy does
and is the better number for spotting a small loss in quality.

If the run was made with ROTATE=1, each question was asked 4 times with the options
shifted. Every option then sits once in every position, so a preference for a
position (like "always A") cancels out: the probabilities are mapped back to the
original options and averaged over the 4 rotations before picking.
"""
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = re.compile(r"^ppl-file: .*/([^/]+)\.txt")
CHOICES = re.compile(r"^ppl-choices: (.*)")


def load(run_dir):
    answers = {}
    for line in (ROOT / "eval" / "mcq.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            q = json.loads(line)
            answers[q["id"]] = q
    scores, cur = {}, None
    for line in (Path(run_dir) / "out.txt").read_text(errors="replace").splitlines():
        if m := FILE.match(line):
            cur = m.group(1)
        elif (m := CHOICES.match(line)) and cur:
            scores[cur] = {k: float(v) for k, v in (kv.split("=") for kv in m.group(1).split())}
    mfile = Path(run_dir) / "mapping.json"
    mapping = json.loads(mfile.read_text()) if mfile.exists() else {}
    probs = defaultdict(lambda: defaultdict(list))     # question -> original letter -> [p per rotation]
    for name, s in scores.items():
        z = sum(math.exp(v) for v in s.values())
        shown_to_orig = mapping.get(name, {k: k for k in s})
        qid = name.split("_r")[0]
        for shown, lp in s.items():
            probs[qid][shown_to_orig[shown]].append(math.exp(lp) / z)
    rows = []
    for qid, per in probs.items():
        q = answers[qid]
        avg = {k: sum(v) / len(v) for k, v in per.items()}
        rows.append({"id": qid, "lang": q["lang"], "cat": q["cat"], "answer": q["answer"],
                     "pick": max(avg, key=avg.get), "p_right": avg[q["answer"]]})
    return rows


def report(rows, title):
    by = defaultdict(list)
    for r in rows:
        by[r["lang"]].append(r)
        by["all"].append(r)
    print(f"\n{title}")
    print("| language | questions | correct | accuracy | avg prob. of right letter |")
    print("|---|---|---|---|---|")
    for lang in ["hi", "hinglish", "en", "all"]:
        rs = by.get(lang, [])
        if rs:
            ok = sum(r["pick"] == r["answer"] for r in rs)
            print(f"| {lang} | {len(rs)} | {ok} | {100 * ok / len(rs):.0f}% | {sum(r['p_right'] for r in rs) / len(rs):.2f} |")
    picks = defaultdict(int)
    for r in rows:
        picks[r["pick"]] += 1
    print("picks per letter (right answers are spread 10/10/10/10): " + ", ".join(f"{k}={picks[k]}" for k in "ABCD"))
    wrong = [f"{r['id']}({r['answer']}->{r['pick']})" for r in rows if r["pick"] != r["answer"]]
    print(f"wrong: {', '.join(wrong) if wrong else 'none'}")


def main(args):
    if not args:
        print(__doc__)
        return 1
    runs = [load(a) for a in args]
    for a, rows in zip(args, runs):
        report(rows, a)
    if len(runs) == 2:
        a, b = ({r["id"]: r for r in rows} for rows in runs)
        flips = [i for i in a if i in b and (a[i]["pick"] == a[i]["answer"]) != (b[i]["pick"] == b[i]["answer"])]
        print(f"\nquestions that changed between the two runs: {', '.join(flips) if flips else 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
