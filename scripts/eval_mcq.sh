#!/usr/bin/env bash
# Multiple-choice quality check: how often does the model pick the right letter?
#
#   bash scripts/eval_mcq.sh                     # all questions in eval/mcq.jsonl
#   LIMIT=2 bash scripts/eval_mcq.sh             # first 2 questions only (format check)
#   EXTRA="--cache-mb 1000 --force-cache" bash scripts/eval_mcq.sh
#   ROTATE=1 bash scripts/eval_mcq.sh            # ask each question 4 times, options shifted by one
#                                                # each time, to cancel the model's bias towards "A"
#
# Each question is written as a chat turn that asks for one letter, followed by an
# empty think block and an opening "(". bmoe-cli loads the model once (--ppl-list) and reports the
# log-probability of A, B, C and D as the first answer token (--ppl-choices).
# No text is generated, so the score does not depend on sampling.
#
# Writes results/mcq_<timestamp>/ on the laptop and p1/mcq_<timestamp>/ on the phone.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}"
MODEL="${MODEL:-LFM2.5-8B-A1B-Q4_0.gguf}"
LIMIT="${LIMIT:-0}"
ROTATE="${ROTATE:-0}"
EXTRA="${EXTRA:---cache-mb 1500 --cache-pin-fit}"
MASK="${MASK:-c0}"                # big cores (taskset mask); c0 = the Helio G95's two Cortex-A76
THREADS="${THREADS:-2}"
TEMPLATE="${TEMPLATE:-lfm}"       # chat format, see scripts/templates.py
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$ROOT/results/mcq_$STAMP"
REMOTE="p1/mcq_$STAMP"
[ "$TEMPLATE" = engine ] && { echo "[STOP] the multiple-choice test needs a hand-written chat format; this model family has none yet (perplexity still works)"; exit 2; }
mkdir -p "$OUT/q"
echo "$MODEL" > "$OUT/model.txt"

python3 - "$ROOT/eval/mcq.jsonl" "$OUT/q" "$LIMIT" "$ROTATE" "$TEMPLATE" "$ROOT/scripts" <<'PY'
import json, sys
from pathlib import Path
src, out, limit, rotate = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4] == "1"
sys.path.insert(0, sys.argv[6])
from templates import wrap
qs = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
if limit:
    qs = qs[:limit]
letters = "ABCD"
mapping = {}                                   # file name -> {shown letter: original letter}
for q in qs:
    orig = list(q["choices"])                  # ["A", "B", "C", "D"]
    for r in range(4 if rotate else 1):
        order = orig[r:] + orig[:r]            # rotation r: shown A = original orig[r], ...
        name = f"{q['id']}" if not rotate else f"{q['id']}_r{r}"
        mapping[name] = {letters[i]: o for i, o in enumerate(order)}
        # The answer is pre-filled up to "(" so the very next token has to be a letter.
        # Without that the model wants to open with something else ("**", "The answer"),
        # and the letter scores only measure a habit, not the answer.
        opts = "\n".join(f"({letters[i]}) {q['choices'][o]}" for i, o in enumerate(order))
        text = wrap(sys.argv[5], f"{q['q']}\n\n{opts}\n\nReply in the form (X), where X is the letter of the correct answer.", "(")
        (out / f"{name}.txt").write_text(text, encoding="utf-8")
(out.parent / "mapping.json").write_text(json.dumps(mapping, indent=0))
print(f"{len(qs)} questions, {len(mapping)} prompts written")
PY

adb shell pidof bmoe-cli >/dev/null 2>&1 && { echo "[STOP] bmoe-cli is already running on the phone"; exit 1; }
adb shell mkdir -p "$PDIR/$REMOTE"
adb push "$OUT/q/." "$PDIR/$REMOTE/" >/dev/null
( cd "$OUT/q" && ls *.txt | sed "s#^#$REMOTE/#" ) > "$OUT/list.txt"
adb push "$OUT/list.txt" "$PDIR/$REMOTE/list.txt" >/dev/null

# Run detached on the phone, like bench.sh, so a USB drop does not kill it.
adb shell "cd $PDIR && setsid nohup sh -c 'LD_LIBRARY_PATH=. taskset $MASK ./bmoe-cli -m $MODEL --threads $THREADS --moe-stream --dense-weights pinned $EXTRA --ppl-list $REMOTE/list.txt --ppl-choices A,B,C,D > $REMOTE/out.txt 2>&1; echo EXIT=\$? >> $REMOTE/out.txt; echo done > $REMOTE/done' </dev/null >/dev/null 2>&1 &"
echo "running on the phone: $PDIR/$REMOTE/out.txt"
until [ -n "$(adb shell "cat $PDIR/$REMOTE/done 2>/dev/null" 2>/dev/null | tr -d '\r')" ]; do sleep 15; done
adb pull "$PDIR/$REMOTE/out.txt" "$OUT/out.txt" >/dev/null
tail -5 "$OUT/out.txt"
echo "=== Done: $OUT ==="
