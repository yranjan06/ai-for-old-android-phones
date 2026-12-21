#!/usr/bin/env bash
# Perplexity check: how surprised is the model by fixed held-out texts?
#
#   bash scripts/eval_ppl.sh                       # all texts in eval/ppl/
#   LIMIT=1 bash scripts/eval_ppl.sh               # first text only (format check)
#   MODEL=LFM2.5-8B-A1B-<new>.gguf bash scripts/eval_ppl.sh
#
# eval/ppl/ holds the same three passages (pressure cooker, railway station, dairy
# cooperative) written in English (en), Hindi in Devanagari (hi) and Hinglish in Roman
# script (hg). Same content in each language, so a quantization loss can be compared
# across languages. These texts must never be used as imatrix calibration data.
#
# Every model scores the same token sequence (teacher forcing), so a lower-bit model can
# be compared with the baseline text by text, even when a few points of MCQ accuracy
# would be lost in the noise. bmoe-cli loads the model once (--ppl-list).
#
# Writes results/ppl_<timestamp>/ on the laptop and p1/ppl_<timestamp>/ on the phone.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}"
MODEL="${MODEL:-LFM2.5-8B-A1B-Q4_0.gguf}"
LIMIT="${LIMIT:-0}"
EXTRA="${EXTRA:---cache-mb 1500 --cache-pin-fit}"
MASK="${MASK:-c0}"                # big cores (taskset mask); c0 = the Helio G95's two Cortex-A76
THREADS="${THREADS:-2}"
STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$ROOT/results/ppl_$STAMP"
REMOTE="p1/ppl_$STAMP"
mkdir -p "$OUT/texts"
echo "$MODEL" > "$OUT/model.txt"

files=$(cd "$ROOT/eval/ppl" && ls *.txt | sort)
[ "$LIMIT" -gt 0 ] && files=$(echo "$files" | head -n "$LIMIT")
for f in $files; do cp "$ROOT/eval/ppl/$f" "$OUT/texts/"; done
echo "$files" | sed "s#^#$REMOTE/#" > "$OUT/list.txt"
echo "$(echo "$files" | wc -l) texts, model $MODEL"

adb shell pidof bmoe-cli >/dev/null 2>&1 && { echo "[STOP] bmoe-cli is already running on the phone"; exit 1; }
adb shell mkdir -p "$PDIR/$REMOTE"
adb push "$OUT/texts/." "$PDIR/$REMOTE/" >/dev/null
adb push "$OUT/list.txt" "$PDIR/$REMOTE/list.txt" >/dev/null

# Run detached on the phone, like bench.sh, so a USB drop does not kill it.
adb shell "cd $PDIR && setsid nohup sh -c 'LD_LIBRARY_PATH=. taskset $MASK ./bmoe-cli -m $MODEL --threads $THREADS --moe-stream --dense-weights pinned $EXTRA --ppl-list $REMOTE/list.txt > $REMOTE/out.txt 2>&1; echo EXIT=\$? >> $REMOTE/out.txt; echo done > $REMOTE/done' </dev/null >/dev/null 2>&1 &"
echo "running on the phone: $PDIR/$REMOTE/out.txt"
until [ -n "$(adb shell "cat $PDIR/$REMOTE/done 2>/dev/null" 2>/dev/null | tr -d '\r')" ]; do sleep 15; done
adb pull "$PDIR/$REMOTE/out.txt" "$OUT/out.txt" >/dev/null
tail -20 "$OUT/out.txt"
echo "=== Done: $OUT ==="
