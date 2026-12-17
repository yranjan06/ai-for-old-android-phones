#!/usr/bin/env bash
# How fast does this phone's CPU run each quantization format?
#
# Uses a small dense model that fits in RAM (no flash streaming), so the speed
# only reflects how expensive each weight format is to decode and multiply.
# That is the number that decides which low-bit format is worth using for the
# experts of the big model.
#
#   bash scripts/format_speed.sh LFM2-350M-Q4_0.gguf p1/fmt/LFM2-350M-Q3_K.gguf ...
#   RUNS=3 TOKENS=128 bash scripts/format_speed.sh <model files on the phone, relative to /data/local/tmp/bmoe>
#
# Runs detached on the phone and writes results/format_speed_<timestamp>/.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}"
RUNS="${RUNS:-3}"
TOKENS="${TOKENS:-128}"
PROMPT="${PROMPT:-p1/en_fridge.txt}"     # a chat-wrapped prompt already on the phone
MASK="${MASK:-c0}"                       # the two Cortex-A76 cores on a Helio G95
[ $# -ge 1 ] || { sed -n '2,13p' "$0"; exit 1; }

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="$ROOT/results/format_speed_$STAMP"
RID="fmt_$STAMP"
mkdir -p "$OUT"
adb shell pidof bmoe-cli >/dev/null 2>&1 && { echo "[STOP] bmoe-cli is already running on the phone"; exit 1; }

{
  echo "cd $PDIR || exit 1"
  echo "pr=\"\$(cat $PROMPT; echo x)\"; pr=\"\${pr%x}\""
  for r in $(seq 1 "$RUNS"); do          # repeat outermost so heat affects every format equally
    for m in "$@"; do
      echo "echo \"=== model=$m run=$r\" >> p1/$RID.out"
      echo "LD_LIBRARY_PATH=. taskset $MASK ./bmoe-cli -m $m --threads 2 -n $TOKENS -p \"\$pr\" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/$RID.out"
      echo "echo \"temp=\$(dumpsys battery | awk -F': ' '/temperature/{print \$2/10}')\" >> p1/$RID.out"
    done
  done
  echo "echo done > p1/$RID.done"
} > "$OUT/runner.sh"

adb push "$OUT/runner.sh" "$PDIR/p1/$RID.sh" >/dev/null
adb shell "cd $PDIR && setsid nohup sh p1/$RID.sh </dev/null >/dev/null 2>&1 &"
echo "running on the phone ($RUNS runs × $# models)..."
until [ -n "$(adb shell "cat $PDIR/p1/$RID.done 2>/dev/null" 2>/dev/null | tr -d '\r')" ]; do sleep 10; done
adb pull "$PDIR/p1/$RID.out" "$OUT/raw.txt" >/dev/null

python3 - "$OUT/raw.txt" <<'PY' | tee "$OUT/summary.md"
import re, statistics, sys
from collections import defaultdict
gen, pre, size = defaultdict(list), defaultdict(list), {}
model = None
for line in open(sys.argv[1], errors="replace"):
    if m := re.match(r"=== model=(\S+)", line):
        model = m.group(1).split("/")[-1].replace(".gguf", "")
    elif m := re.match(r"generation: \d+ tokens, [\d.]+ s/token \(([\d.]+) tok/s\)", line):
        gen[model].append(float(m.group(1)))
    elif m := re.match(r"prefill: \d+ tokens, [\d.]+ s \(([\d.]+) tok/s\)", line):
        pre[model].append(float(m.group(1)))
    elif m := re.match(r"print_info: file size\s*=\s*([\d.]+ \w+) \(([\d.]+) BPW\)", line):
        size[model] = f"{m.group(1)} ({m.group(2)} bpw)"
base = next((k for k in gen if k.endswith("Q4_0")), None)
print("| format | file | decode tok/s (median) | vs Q4_0 | prefill tok/s | runs |")
print("|---|---|---|---|---|---|")
for k in gen:
    g = statistics.median(gen[k])
    rel = f"{100 * g / statistics.median(gen[base]):.0f}%" if base else "-"
    p = f"{statistics.median(pre[k]):.0f}" if pre[k] else "-"
    print(f"| {k.split('-')[-1]} | {size.get(k, '-')} | {g:.1f} | {rel} | {p} | {len(gen[k])} |")
PY
echo "=== Done: $OUT ==="
