#!/usr/bin/env bash
# Benchmark LFM2.5-8B-A1B on an Android phone with bmoe-cli, driven over adb.
#
# Each run is a fresh process (cold cache + model load), so time-to-first-token
# is measured too. The run itself is started detached on the phone (setsid +
# nohup), so a USB hiccup or a killed laptop script does not kill it; the laptop
# only polls for the result and pulls the log when it is done.
#
# Usage:
#   bash scripts/bench.sh                                  # default matrix, ~3.5 h
#   RUNS=1 PROMPTS=en_fridge bash scripts/bench.sh         # 5-minute check
#   CONFIGS="stream1500 stream1500ov" RUNS=1 bash scripts/bench.sh
#   DRY=1 bash scripts/bench.sh                            # print what would run
#   TRACE=1 CONFIGS=stream1500 PROMPTS=px_monsoon_en RUNS=1 bash scripts/bench.sh
#                                                          # also record which experts each token used
#
# Writes only new files: results/run_<timestamp>/ on the laptop and
# /data/local/tmp/bmoe/p1/ on the phone. Nothing is deleted.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}"
MODEL="${MODEL:-LFM2.5-8B-A1B-Q4_0.gguf}"

RUNS="${RUNS:-3}"
PROMPTS="${PROMPTS:-en_fridge en_story hi_monsoon hinglish_budget code_palindrome}"
CONFIGS="${CONFIGS:-stream1500 stream1000 stream0}"
MAX_TEMP="${MAX_TEMP:-36.0}"      # battery temp in C; wait until the phone is cooler than this
MAX_WAIT="${MAX_WAIT:-600}"       # longest wait for cooldown / free memory / reconnect, seconds
FIXED_MIB="${FIXED_MIB:-723}"     # always-resident weights + context, from bmoe-cli --plan
MARGIN_MIB="${MARGIN_MIB:-500}"   # RAM to leave for Android
DRY="${DRY:-0}"
TRACE="${TRACE:-0}"               # 1 = write bmoe-cli's routing trace (slows decode a little)
IOTRACE="${IOTRACE:-0}"           # 1 = write bmoe-cli's --io-trace (one row per expert read: size, latency)
MASK="${MASK:-c0}"                # big cores (hex taskset mask); c0 = cores 6,7 = the two Cortex-A76 on a Helio G95
THREADS="${THREADS:-2}"           # compute threads, one per big core
OUT_PREFIX="${OUT_PREFIX:-run}"   # results/<prefix>_<timestamp>/
TEMPLATE="${TEMPLATE:-lfm}"       # chat format (scripts/templates.py); engine = bmoe-cli --chatml, the model's own

# config -> "tokens|timeout_s|cache_mib|flags|core mask"
# Core mask: big = $MASK (phone-moe check finds the big cores), ff = all eight.
cfg() {
  local base="--moe-stream --dense-weights pinned"
  case "$1" in
    stream1500)     echo "256|900|1500|$base --cache-mb 1500 --cache-pin-fit|c0" ;;
    stream1000)     echo "256|1200|1000|$base --cache-mb 1000 --force-cache --cache-pin-fit|c0" ;;  # below the engine's 1500 MiB guard
    stream0)        echo "64|900|0|$base --cache-mb 0|c0" ;;                                       # no cache: every expert from flash
    stream2107)     echo "256|900|2107|$base --cache-mb 2107 --cache-pin-fit|c0" ;;                # what --plan suggests; often too big
    stream1500ov)   echo "256|900|1500|$base --cache-mb 1500 --cache-pin-fit --overlap|c0" ;;
    stream1500pp)   echo "256|900|1500|$base --cache-mb 1500 --cache-pin-fit --predict-prefetch|c0" ;;
    stream1500ff)   echo "256|900|1500|$base --cache-mb 1500 --cache-pin-fit|ff" ;;
    stream1500ovff) echo "256|900|1500|$base --cache-mb 1500 --cache-pin-fit --overlap|ff" ;;
    mmap)           echo "16|1200|0||c0" ;;                                                        # plain llama.cpp mmap
    stream[0-9]*)   local n="${1#stream}"; [[ "$n" =~ ^[0-9]+$ ]] || return 1                      # any cache size, e.g. stream1800
                    local f=""; [ "$n" -lt 1500 ] && f="--force-cache"
                    echo "256|1200|$n|$base --cache-mb $n $f --cache-pin-fit|c0" ;;
    *) return 1 ;;
  esac
}

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="${OUT_DIR:-$ROOT/results/${OUT_PREFIX}_$STAMP}"   # OUT_DIR: tests write elsewhere
mkdir -p "$OUT/logs" "$OUT/csv" "$OUT/wrapped"
exec > >(tee -a "$OUT/phase1_driver.txt") 2>&1

adbq() { if [ "$DRY" = 1 ]; then echo "[DRY] adb $*"; else adb "$@"; fi; }

battery_temp() {
  adb shell dumpsys battery 2>/dev/null | tr -d '\r' | awk -F': ' '/temperature/ {printf "%.1f", $2/10; exit}'
}
thermal_status() {
  adb shell dumpsys thermalservice 2>/dev/null | tr -d '\r' | awk -F': ' '/Thermal Status/ {print $2; exit}'
}
memavail_kernel() {   # MiB. Ignores RAM that Android can reclaim from cached apps, so it reads low.
  adb shell cat /proc/meminfo 2>/dev/null | tr -d '\r' | awk '/^MemAvailable:/ {print int($2/1024); exit}'
}
mem_avail() {         # MiB, Android's "Free RAM" (includes killable cached apps)
  local f
  f="$(adb shell dumpsys meminfo 2>/dev/null | tr -d '\r' | awk '/Free RAM:/ {gsub(/[,K]/, "", $3); print int($3/1024); exit}')"
  if [ -n "$f" ]; then echo "$f"; else memavail_kernel; fi
}
bmoe_running() { adb shell pidof bmoe-cli >/dev/null 2>&1; }
adb_up() { [ "$(adb get-state 2>/dev/null | tr -d '\r')" = device ]; }

cooldown() {
  [ "$DRY" = 1 ] && return
  local waited=0 t
  while :; do
    t="$(battery_temp)"
    if [ -z "$t" ] || awk -v t="$t" -v m="$MAX_TEMP" 'BEGIN{exit !(t<=m)}'; then break; fi
    if [ "$waited" -ge "$MAX_WAIT" ]; then echo "  [warn] still ${t}C after ${MAX_WAIT}s, going ahead"; break; fi
    echo "  cooldown: ${t}C > ${MAX_TEMP}C, waiting 30s"
    sleep 30; waited=$((waited + 30))
  done
}
mem_gate() {          # $1 = MiB needed. Two runs that pin RAM at once can make the phone power off.
  [ "$DRY" = 1 ] && return 0
  local need="$1" waited=0 a
  while :; do
    a="$(mem_avail)"
    [ -n "$a" ] && [ "$a" -ge "$need" ] && return 0
    if [ "$waited" -ge "$MAX_WAIT" ]; then echo "  [SKIP] free RAM ${a} MiB < ${need} MiB after ${MAX_WAIT}s"; return 1; fi
    echo "  memory gate: free RAM ${a} MiB < ${need} MiB, waiting 30s (close apps on the phone)"
    sleep 30; waited=$((waited + 30))
  done
}
wait_adb() {
  local w=0
  until adb_up; do
    [ "$w" -ge "$MAX_WAIT" ] && return 1
    echo "  [usb] phone not connected, waiting 15s"; sleep 15; w=$((w + 15))
  done
}
wait_done() {         # $1 = run id, $2 = max seconds. The run keeps going on the phone while USB is down.
  local rid="$1" max="$2" waited=0 drop=0
  while [ "$waited" -lt "$max" ]; do
    if adb_up; then
      [ "$drop" = 1 ] && { echo "  [usb] phone back, the run kept going"; drop=0; }
      [ -n "$(adb shell "cat $PDIR/p1/$rid.done 2>/dev/null" 2>/dev/null | tr -d '\r')" ] && return 0
    elif [ "$drop" = 0 ]; then
      echo "  [usb] phone disconnected, the run is still going on the phone"; drop=1
    fi
    sleep 10; waited=$((waited + 10))
  done
  echo "  [warn] no $rid.done after ${max}s"; return 1
}
pull_retry() {
  local i
  for i in 1 2 3 4 5 6; do adb pull "$1" "$2" >/dev/null 2>&1 && return 0; sleep 10; done
  return 1
}

echo "=== Benchmark run $STAMP ==="
echo "CONFIGS=[$CONFIGS] PROMPTS=[$PROMPTS] RUNS=$RUNS MAX_TEMP=$MAX_TEMP DRY=$DRY"
echo "Phone: airplane mode on, other apps closed, screen kept awake, phone cool."
echo

if [ "$DRY" != 1 ]; then
  adb_up || { echo "[STOP] phone not connected"; exit 1; }
  adb shell "ls $PDIR/$MODEL" >/dev/null || { echo "[STOP] $PDIR/$MODEL not found on the phone"; exit 1; }
fi
for c in $CONFIGS; do cfg "$c" >/dev/null || { echo "[STOP] unknown config: $c"; exit 1; }; done

# LFM2.5's chat template has no switch to turn thinking off, so the prompt is
# written by hand with an empty think block already in place (scripts/templates.py,
# other families too). TEMPLATE=engine sends the raw question with --chatml instead.
CHATML=""; [ "$TEMPLATE" = engine ] && CHATML="--chatml"
adbq shell mkdir -p "$PDIR/p1"
for p in $PROMPTS; do
  src="$ROOT/prompts/$p.txt"
  [ -f "$src" ] || { echo "[STOP] prompt not found: $src"; exit 1; }
  python3 "$ROOT/scripts/templates.py" "$TEMPLATE" < "$src" > "$OUT/wrapped/$p.txt" || { echo "[STOP] unknown TEMPLATE=$TEMPLATE"; exit 1; }
  adbq push "$OUT/wrapped/$p.txt" "$PDIR/p1/$p.txt" >/dev/null
done

total=0; for c in $CONFIGS; do for p in $PROMPTS; do total=$((total + RUNS)); done; done
i=0
for r in $(seq 1 "$RUNS"); do      # repeat index outermost, so slow drift (heat) hits every config equally
  for c in $CONFIGS; do
    IFS='|' read -r N TO CACHE FLAGS CMASK <<< "$(cfg "$c")"
    [ "$CMASK" = c0 ] && CMASK="$MASK"
    NEED=$((CACHE + FIXED_MIB + MARGIN_MIB))
    for p in $PROMPTS; do
      i=$((i + 1))
      tag="${c}__${p}__r${r}"
      echo "[$i/$total] $tag  (n=$N, timeout=${TO}s, cache=${CACHE} MiB, need ${NEED} MiB free)"
      if [ "$DRY" != 1 ]; then
        wait_adb || { echo "[STOP] phone disconnected for ${MAX_WAIT}s"; exit 1; }
        if bmoe_running; then echo "[STOP] bmoe-cli is already running on the phone. One run at a time."; exit 1; fi
      fi
      cooldown
      if ! mem_gate "$NEED"; then
        { echo; echo "META skipped=1 mem_before=$(mem_avail) need_mib=$NEED config=$c prompt=$p run=$r n_predict=$N"; } > "$OUT/logs/$tag.log"
        continue
      fi
      t0="$( [ "$DRY" = 1 ] || battery_temp )"; s0="$( [ "$DRY" = 1 ] || thermal_status )"
      m0="$( [ "$DRY" = 1 ] || mem_avail )"; k0="$( [ "$DRY" = 1 ] || memavail_kernel )"

      # Small runner script for the phone. "$(cat f; echo x)" + "${pr%x}" keeps the prompt's trailing newline.
      rid="${STAMP}_${tag}"
      TFLAG=""; [ "$TRACE" = 1 ] && TFLAG="--route-trace p1/$rid.trace.csv"
      [ "$IOTRACE" = 1 ] && TFLAG="$TFLAG --io-trace p1/$rid.io.csv"
      {
        echo "cd $PDIR || exit 1"
        echo "pr=\"\$(cat p1/$p.txt; echo x)\"; pr=\"\${pr%x}\""
        echo "LD_LIBRARY_PATH=. taskset $CMASK timeout $TO ./bmoe-cli -m $MODEL --threads $THREADS $FLAGS $CHATML $TFLAG -n $N --csv p1/$rid.csv -p \"\$pr\" > p1/$rid.out 2>&1"
        echo "echo EXIT=\$? >> p1/$rid.out"
        echo "echo done > p1/$rid.done"
      } > "$OUT/wrapped/run_$tag.sh"
      start=$(date +%s)
      if [ "$DRY" = 1 ]; then sed 's/^/    /' "$OUT/wrapped/run_$tag.sh"; continue; fi
      if ! adb push "$OUT/wrapped/run_$tag.sh" "$PDIR/p1/run_$rid.sh" >/dev/null 2>&1; then
        { echo; echo "META launch_fail=1 config=$c prompt=$p run=$r n_predict=$N"; } > "$OUT/logs/$tag.log"
        echo "  [warn] could not push the runner, skipping"; continue
      fi
      adb shell "cd $PDIR && setsid nohup sh p1/run_$rid.sh </dev/null >/dev/null 2>&1 &"
      wait_done "$rid" $((TO + 300))
      wall=$(( $(date +%s) - start ))
      wait_adb
      pull_retry "$PDIR/p1/$rid.out" "$OUT/logs/$tag.log" || echo "  [warn] log not pulled (still on the phone: p1/$rid.out)"
      t1="$(battery_temp)"; s1="$(thermal_status)"
      { echo; echo "META wall_s=$wall mem_before=$m0 memavail_before=$k0 temp_before=$t0 temp_after=$t1 thermal_before=$s0 thermal_after=$s1 config=$c prompt=$p run=$r n_predict=$N"; } >> "$OUT/logs/$tag.log"
      pull_retry "$PDIR/p1/$rid.csv" "$OUT/csv/$tag.csv" || echo "  [warn] per-token CSV not pulled"
      if [ "$TRACE" = 1 ]; then
        mkdir -p "$OUT/trace"
        pull_retry "$PDIR/p1/$rid.trace.csv" "$OUT/trace/$tag.csv" || echo "  [warn] routing trace not pulled"
      fi
      if [ "$IOTRACE" = 1 ]; then
        mkdir -p "$OUT/iotrace"
        pull_retry "$PDIR/p1/$rid.io.csv" "$OUT/iotrace/$tag.csv" || echo "  [warn] io trace not pulled"
      fi
      grep -E '^generation:|^moe-cache: [0-9.]+% hit|^EXIT=' "$OUT/logs/$tag.log" | sed 's/^/  /'
      echo "  wall ${wall}s, temp ${t0}C -> ${t1}C"
    done
  done
done

echo
echo "=== Done. Summary: python3 analysis/summarize.py ${OUT#"$ROOT"/} ==="
[ "$DRY" = 1 ] || python3 "$ROOT/analysis/summarize.py" "$OUT"
