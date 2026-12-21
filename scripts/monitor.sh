#!/usr/bin/env bash
# Live view of a benchmark while it runs. Read-only: it never starts, changes or
# deletes anything on the phone.
#
#   bash scripts/monitor.sh              # refresh every 10 s, Ctrl+C to quit
#   INTERVAL=20 SHOW=4 bash scripts/monitor.sh
#
# One adb call per refresh: ps, /proc/<pid>/io, /proc/meminfo, cpufreq,
# dumpsys battery and the tail of the live output file.

INTERVAL="${INTERVAL:-10}"
SHOW="${SHOW:-2}"                    # how many of the newest result folders to list
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}/p1"
prev_rb=""; prev_t=""; prev_pid=""

phone_snapshot() {
  adb shell '
    p=$(pidof bmoe-cli)
    echo "pid=$p"
    if [ -n "$p" ]; then
      set -- $(ps -o ETIME=,%CPU=,RSS= -p $p); echo "etime=$1"; echo "cpu=$2"; echo "rss_kb=$3"
      echo "read_bytes=$(awk "/^read_bytes/{print \$2}" /proc/$p/io)"
    fi
    awk "/^MemAvailable:/{print \"memavail_mib=\" int(\$2/1024)}" /proc/meminfo
    echo "f_little=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq)"
    echo "f_big=$(cat /sys/devices/system/cpu/cpu6/cpufreq/scaling_cur_freq)"
    dumpsys battery | awk -F": " "/ level:/{print \"bat=\" \$2} /temperature/{print \"temp=\" \$2/10}"
    m=$(ls -td '"$PDIR"'/mcq_* '"$PDIR"'/ppl_* 2>/dev/null | head -1)
    if [ -n "$m" ]; then
      case ${m##*/} in ppl_*) pat="^ppl:";; *) pat="^ppl-choices";; esac
      echo "mcq_dir=${m##*/}"; echo "mcq_done=$(grep -c "$pat" $m/out.txt 2>/dev/null)"
      echo "mcq_total=$(wc -l < $m/list.txt 2>/dev/null)"; [ -f $m/done ] && echo "mcq_finished=1"
      case ${m##*/} in ppl_*)
        sed "s#.*/#pplname=#" $m/list.txt
        grep "^ppl:" $m/out.txt 2>/dev/null | sed "s/^/pplline=/";;
      esac
    fi
    o=$(ls -t '"$PDIR"'/*.out 2>/dev/null | head -1); echo "outfile=${o##*/}"
    [ -n "$o" ] && [ -n "$m" ] && [ "$o" -nt "$m" ] && echo "out_newer=1"
    echo "@@TAIL@@"
    [ -n "$o" ] && tail -c 4000 $o
  ' 2>/dev/null | tr -d '\r'
}

while :; do
  NOW="$(date +%H:%M:%S)"; now_s=$(date +%s)
  if [ "$(adb get-state 2>/dev/null | tr -d '\r')" = device ]; then SNAP="$(phone_snapshot)"; CONNECTED=1; else SNAP=""; CONNECTED=0; fi
  KV="$(printf '%s\n' "$SNAP" | sed '/^@@TAIL@@$/,$d')"
  TAIL="$(printf '%s\n' "$SNAP" | sed '1,/^@@TAIL@@$/d')"
  get() { printf '%s\n' "$KV" | awk -F= -v k="$1" '$1 == k {sub(/^[^=]*=/, ""); print; exit}'; }
  pid="$(get pid)"; rb="$(get read_bytes)"

  # flash read rate = change in the process's read_bytes over the refresh interval
  rate="-"
  if [ -n "$pid" ] && [ "$pid" = "$prev_pid" ] && [ -n "$rb" ] && [ -n "$prev_rb" ] && [ "$now_s" -gt "$prev_t" ]; then
    rate=$(( (rb - prev_rb) / 1048576 / (now_s - prev_t) ))
  fi
  prev_rb="$rb"; prev_t="$now_s"; prev_pid="$pid"

  clear
  echo "=== benchmark monitor  $NOW  (every ${INTERVAL}s, Ctrl+C to quit) ==="
  if [ "$CONNECTED" != 1 ]; then
    echo "!!! phone not connected. A running benchmark keeps going on the phone; plug the cable back in."
  else
    printf 'phone   %sC | battery %s%% | MemAvailable %s MiB | CPU clock: A55 %s MHz, A76 %s MHz\n' \
      "$(get temp)" "$(get bat)" "$(get memavail_mib)" "$(( $(get f_little || echo 0) / 1000 ))" "$(( $(get f_big || echo 0) / 1000 ))"
    if [ -n "$pid" ]; then
      printf 'run     pid %s | running %s | CPU %s%% (200%% = both A76 busy) | RAM %s MiB | flash read %s MiB/s\n' \
        "$pid" "$(get etime)" "$(get cpu)" "$(( $(get rss_kb || echo 0) / 1024 ))" "$rate"
    else
      echo "run     no bmoe-cli right now (between runs, or finished)"
    fi
  fi

  # quality test (scripts/eval_mcq.sh): progress through its prompts
  if [ -n "$(get mcq_dir)" ]; then
    md="$(get mcq_done)"; mt="$(get mcq_total)"
    if [ -n "$(get mcq_finished)" ]; then mst="finished"; else mst="running"; fi
    echo
    dir="$(get mcq_dir)"
    if [ "${dir#ppl_}" != "$dir" ]; then
      # scripts/eval_ppl.sh: one "ppl:" line per text, in the order of list.txt
      echo "perplexity ${mst}: $dir  ${md:-0}/${mt:-?} texts scored  (~1.5 min per English text, Hindi longer)"
      paste <(printf '%s\n' "$KV" | sed -n 's/^pplname=//p') <(printf '%s\n' "$KV" | sed -n 's/^pplline=//p') \
        | awk -F'\t' '{ if ($2 == "") { if (!w) { printf "  %-18s ...\n", $1; w = 1 } next }
                        split($2, f, " +"); printf "  %-18s ppl %8s  nll %7s  top-1 %s %s  %s s\n", $1, f[2], f[4], f[7], f[8], f[9] }'
    else
      echo "quality ${mst}: $dir  ${md:-0}/${mt:-?} prompts scored  (~20-32 s each, faster on the low-bit file)"
    fi
  fi

  # laptop: llama.cpp build progress, if a build log is there
  if [ -f "$ROOT/local/llama_build.log" ]; then
    pct="$(grep -o '^\[ *[0-9]*%\]' "$ROOT/local/llama_build.log" | tail -1 | tr -d '[] ')"
    [ -x "$ROOT/llama.cpp/build/bin/llama-quantize" ] && pct="done"
    echo "laptop  llama-quantize build: ${pct:-starting}"
  fi

  # laptop: newest scripts/eval_ppl_laptop.sh run (model x language, chunks done so far)
  pb="$(ls -d "$ROOT"/results/ppl_big_* 2>/dev/null | sort | tail -1)"
  if [ -n "$pb" ] && [ -f "$pb/run.log" ]; then
    jobs_total=$(( $(grep -c '^model ' "$pb/config.txt") * $(sed -n 's/^langs=\([^=]*\) chunks=.*/\1/p' "$pb/config.txt" | wc -w) ))
    jobs_done=$(grep -c ' done ' "$pb/run.log")
    cur="$(tail -1 "$pb/run.log")"
    if [ "${cur#*all done}" != "$cur" ]; then
      echo "laptop  perplexity ${pb##*/}: finished ($jobs_done/$jobs_total) -> python3 analysis/score_ppl_big.py results/${pb##*/}"
    else
      set -- $cur; clog="$pb/${3}__${4}.log"
      cn="$(grep -oE '\[[0-9]+\]' "$clog" 2>/dev/null | tail -1 | tr -d '[]')"
      ct="$(sed -n 's/.*calculating perplexity over \([0-9]*\) chunks.*/\1/p' "$clog" 2>/dev/null)"
      echo "laptop  perplexity ${pb##*/}: job $((jobs_done + 1))/$jobs_total  ${3#LFM2.5-8B-A1B-} $4  chunk ${cn:-0}/${ct:-loading}  (~75 s per chunk)"
    fi
  fi

  of="$(get outfile)"
  if [ -n "$of" ] && [ -z "$(get mcq_dir)" -o -n "$(get out_newer)" ]; then
    stage="loading model"
    printf '%s\n' "$TAIL" | grep -q '^bmoe: expert' && stage="prefill / generating"
    printf '%s\n' "$TAIL" | grep -q '^generation:' && stage="finished"
    ans="$(printf '%s\n' "$TAIL" | awk '/^bmoe:/{b=""; next} /^generation:/{exit} {b=b $0 "\n"} END{printf "%s", b}')"
    echo
    echo "now     ${of%.out}  [$stage]  $(printf '%s' "$ans" | wc -m) characters so far"
    if [ -n "$ans" ]; then
      # sed counts UTF-8 characters; cut -c would split Devanagari letters (3 bytes each)
      printf '%s\n' "$ans" | grep -v '^[[:space:]]*$' | tail -4 | sed -E 's/^(.{150}).*/\1/; s/^/  | /'
    fi
  fi

  echo
  printf '%-6s %-40s %7s %7s %6s  %s\n' "#" "config__prompt__run" "tok/s" "hit%" "wall" "status / temp"
  # newest folders by the timestamp in their name (…_YYYYMMDD_HHMMSS), not by file time
  DRVS="$(find "$ROOT"/results -maxdepth 3 -name phase1_driver.txt 2>/dev/null \
          | awk '{ n = split($0, p, "/"); s = p[n-1]; print substr(s, length(s) - 14) "\t" $0 }' \
          | sort | tail -n "$SHOW" | cut -f2)"
  LAST="$(printf '%s\n' "$DRVS" | tail -1)"
  for drv in $DRVS; do
    awk -v folder="$(basename "$(dirname "$drv")")" -v live="$([ "$drv" = "$LAST" ] && echo 1 || echo 0)" '
      /^CONFIGS=/ { cfg = $0 }
      /^\[[0-9]+\/[0-9]+\]/ { s = $1; gsub(/[\[\]]/, "", s); split(s, a, "/"); idx = a[1]; N = a[2]; tag = $2; tok = "-"; hit = "-"; ex = ""; open = 1 }
      /generation:/ { for (k = 1; k <= NF; k++) if ($k ~ /^\(/) { tok = $k; gsub(/\(/, "", tok) } }
      /moe-cache: [0-9.]+% hit/ { hit = $2; gsub(/%/, "", hit) }
      /EXIT=/ { ex = $1; gsub(/EXIT=/, "", ex) }
      /\[SKIP\]/ { printf "%-6s %-40s %7s %7s %6s  %s\n", idx "/" N, tag, "-", "-", "-", "skipped (memory)"; open = 0; done++ }
      /wall [0-9]+s/ { w = $2; gsub(/,/, "", w); t2 = $0; sub(/.*temp /, "", t2)
        st = (ex == "0") ? "ok" : (ex == "" ? "FAIL" : "FAIL/timeout")
        printf "%-6s %-40s %7s %7s %6s  %s  %s\n", idx "/" N, tag, tok, hit, w, st, t2; open = 0; done++ }
      END { if (open) printf "%-6s %-40s %7s %7s %6s  %s\n", idx "/" N, tag, "...", "...", "", (live ? "<- running / waiting" : "unfinished (stopped)")
            printf "       [%s: %d/%d done | %s]\n", folder, done, N, cfg }' "$drv"
  done
  echo
  echo "Hit rate is the same every run for a given prompt (greedy decoding). tok/s varies with cores, heat and timing."
  sleep "$INTERVAL"
done
