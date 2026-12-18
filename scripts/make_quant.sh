#!/usr/bin/env bash
# Build a low-bit-expert GGUF of LFM2.5-8B-A1B from a higher-precision file.
#
# Recipe (the same for every variant; only the imatrix changes):
#   routed experts   ffn_gate_exps, ffn_up_exps  -> Q3_K
#                    ffn_down_exps                -> Q4_K  (down is the most sensitive, kept higher)
#   everything else  attention, short-conv, the dense FFN of blocks 0-1 -> Q4_0, as in the
#                    official Q4_0 file (the router and the norms stay unquantized)
#   token embedding  -> Q6_K (it is also the output layer), as in the official Q4_0 file
# No IQ formats: on the Cortex-A76 they decode 2-3x slower than Q3_K (results/experiments/format_speed_*).
#
#   bash scripts/make_quant.sh A                                   # no imatrix
#   bash scripts/make_quant.sh B local/imatrix/imatrix_en.gguf     # English imatrix
#   bash scripts/make_quant.sh C local/imatrix/imatrix_mixed.gguf  # Hindi + Hinglish + English imatrix
#   DRY=1 bash scripts/make_quant.sh A                             # print the per-tensor plan only
#   SRC=models/LFM2.5-8B-A1B-Q4_0.gguf bash scripts/make_quant.sh A   # requantize from Q4_0 instead
#
# Output: models/LFM2.5-8B-A1B-e3k-<variant>-from-<source type>.gguf, plus .log and .sha256

set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TAG="${1:?usage: make_quant.sh <variant name> [imatrix file]}"
IMAT="${2:-}"
SRC="${SRC:-$ROOT/models/LFM2.5-8B-A1B-Q8_0.gguf}"
THREADS="${THREADS:-4}"
DRY="${DRY:-0}"

src_type="$(basename "$SRC" .gguf | sed 's/.*-//' | tr 'A-Z' 'a-z')"      # ...-Q8_0.gguf -> q8_0
OUT="$ROOT/models/LFM2.5-8B-A1B-e3k-$TAG-from-$src_type.gguf"

[ -f "$SRC" ] || { echo "[STOP] source not found: $SRC"; exit 1; }
[ -z "$IMAT" ] || [ -f "$IMAT" ] || { echo "[STOP] imatrix not found: $IMAT"; exit 1; }
[ "$DRY" = 1 ] || [ ! -e "$OUT" ] || { echo "[STOP] $OUT already exists"; exit 1; }

args=(--allow-requantize
      --tensor-type 'ffn_(gate|up)_exps=q3_k'
      --tensor-type 'ffn_down_exps=q4_k'
      --token-embedding-type q6_k)
[ -n "$IMAT" ] && args+=(--imatrix "$IMAT")
[ "$DRY" = 1 ] && args+=(--dry-run)

echo "source  $SRC"
echo "imatrix ${IMAT:-none}"
echo "output  $OUT"
if [ "$DRY" = 1 ]; then
  "$ROOT/llama.cpp/build/bin/llama-quantize" "${args[@]}" "$SRC" "$OUT" Q4_0 "$THREADS"
  exit
fi
"$ROOT/llama.cpp/build/bin/llama-quantize" "${args[@]}" "$SRC" "$OUT" Q4_0 "$THREADS" 2>&1 | tee "$OUT.log"
( cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256" && cat "$(basename "$OUT").sha256" )
ls -l "$OUT"
