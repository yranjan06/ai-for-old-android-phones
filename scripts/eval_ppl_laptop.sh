#!/usr/bin/env bash
# Perplexity of several model files on the larger held-out set, on the laptop (llama.cpp's
# llama-perplexity, CPU). Comparing files needs no phone: the laptop holds all of them, the
# phone only one at a time. Absolute numbers differ slightly from the phone's engine; the
# differences between files are what this is for.
#
#   bash scripts/eval_ppl_laptop.sh models/A.gguf models/B.gguf ...
#   LANGS="hg en" CHUNKS=8 THREADS=4 bash scripts/eval_ppl_laptop.sh ...
#
# Text: local/eval_big/{en,hi,hg}.txt (scripts/fetch_eval.py). 512-token chunks; llama-perplexity
# scores the second half of each chunk. Output: results/ppl_big_<stamp>/<model>__<lang>.log,
# scored with analysis/score_ppl_big.py. Runs in the background; progress in run.log.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1                         # relative paths, so the logs carry no home folder
LANGS="${LANGS:-en hi hg}"
CHUNKS="${CHUNKS:--1}"                       # -1 = all chunks of the file
THREADS="${THREADS:-4}"
[ $# -ge 1 ] || { sed -n '2,13p' "$0"; exit 1; }
for m in "$@"; do [ -f "$m" ] || { echo "[STOP] not found: $m"; exit 1; }; done
pgrep -x llama-perplexit >/dev/null && { echo "[STOP] llama-perplexity is already running"; exit 1; }

OUT="results/ppl_big_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
{
  echo "langs=$LANGS chunks=$CHUNKS threads=$THREADS ctx=512"
  for m in "$@"; do echo "model $m"; done
  (cd llama.cpp && echo "llama.cpp $(git rev-parse --short HEAD)")
} > "$OUT/config.txt"

job() {
  for m in "$@"; do
    name="$(basename "$m" .gguf)"
    for l in $LANGS; do
      echo "$(date +%H:%M:%S) start $name $l" >> "$OUT/run.log"
      ./llama.cpp/build/bin/llama-perplexity -m "$m" -f "local/eval_big/$l.txt" \
        -c 512 -b 512 -t "$THREADS" --chunks "$CHUNKS" > "$OUT/${name}__$l.log" 2>&1
      echo "$(date +%H:%M:%S) done  $name $l exit=$? $(grep -o 'PPL = [0-9.]*' "$OUT/${name}__$l.log")" >> "$OUT/run.log"
    done
  done
  echo "$(date +%H:%M:%S) all done" >> "$OUT/run.log"
}
export -f job; export OUT LANGS CHUNKS THREADS
setsid nohup bash -c 'job "$@"' _ "$@" </dev/null >/dev/null 2>&1 &
echo "started in the background: $OUT  (follow with: tail -f $OUT/run.log)"
