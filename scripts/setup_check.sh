#!/usr/bin/env bash
# Check the phone and get the engine onto it.
#
#   bash scripts/setup_check.sh
#
# 1. Prints what matters about the phone: Android version, RAM, free storage,
#    which cores are big/little, and the CPU features llama.cpp kernels care about.
# 2. Downloads the BigMoeOnEdge APK (if missing) and unpacks its native libraries.
#    lib/arm64-v8a/libbmoe-cli.so inside the APK is really a command-line
#    executable, so there is no need to install the app.
# 3. Pushes bmoe-cli and its libraries to /data/local/tmp/bmoe/ on the phone.
#
# Nothing is uninstalled or deleted. The log goes to setup_log.txt (not committed,
# it contains the phone's serial number).

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PDIR="${PDIR:-/data/local/tmp/bmoe}"
ENGINE="$ROOT/engine"                # unpacked APK, not committed
APK="$ENGINE/app-dev-release.apk"
APK_URL="https://github.com/Helldez/BigMoeOnEdge/releases/download/v0.38.0/app-dev-release.apk"
LOG="$ROOT/setup_log.txt"

exec > >(tee -a "$LOG") 2>&1
echo "=== Setup check: $(date) ==="

command -v adb >/dev/null || { echo "[STOP] adb is not installed (Debian/Ubuntu: sudo apt install adb)"; exit 1; }
adb start-server >/dev/null 2>&1
if [ "$(adb get-state 2>/dev/null | tr -d '\r')" != device ]; then
  echo "[STOP] no phone. Turn on USB debugging, plug it in and accept the prompt on the phone."
  echo "       'no permissions' on Linux usually means: unplug and plug the cable back in."
  exit 1
fi

echo
echo "--- Phone ---"
for p in ro.product.model ro.build.version.release ro.build.version.sdk ro.product.cpu.abi ro.board.platform; do
  echo "$p = $(adb shell getprop "$p" | tr -d '\r')"
done
adb shell cat /proc/meminfo | grep -E 'MemTotal|MemAvailable' | tr -d '\r'
adb shell df -h /data | tr -d '\r'

echo
echo "--- Cores (0xd0b = Cortex-A76 big, 0xd05 = Cortex-A55 little) ---"
adb shell cat /proc/cpuinfo | grep -E '^processor|^CPU part' | tr -d '\r' | paste - -

echo
echo "--- CPU features ---"
FEAT=$(adb shell cat /proc/cpuinfo | grep -m1 '^Features' | tr -d '\r')
for f in asimddp i8mm sve; do
  if echo "$FEAT" | grep -qw "$f"; then echo "  $f: yes"; else echo "  $f: no"; fi
done
echo "  (asimddp = int8 dot product, i8mm = int8 matrix multiply, sve = scalable vectors)"

echo
echo "--- Engine ---"
mkdir -p "$ENGINE"
if [ ! -f "$APK" ]; then
  curl -fL --progress-bar -o "$APK.part" "$APK_URL" && mv "$APK.part" "$APK" || { echo "[STOP] download failed: $APK_URL"; exit 1; }
fi
python3 - "$APK" "$ENGINE" <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
for i in z.infolist():
    if i.filename.startswith("lib/arm64-v8a/") and i.filename.endswith(".so"):
        z.extract(i, sys.argv[2])
        print(f"{i.file_size:>12}  {i.filename}")
PY
LIB="$ENGINE/lib/arm64-v8a"
adb shell mkdir -p "$PDIR"
adb push "$LIB/libbmoe-cli.so" "$PDIR/bmoe-cli" >/dev/null && adb shell chmod 755 "$PDIR/bmoe-cli"
for so in "$LIB"/*.so; do
  [ "$(basename "$so")" = libbmoe-cli.so ] && continue
  adb push "$so" "$PDIR/" >/dev/null
done
adb shell "cd $PDIR && LD_LIBRARY_PATH=. ./bmoe-cli --version 2>&1 | head -2" | tr -d '\r'

echo
echo "Next: push the model to $PDIR/ (internal storage, not an SD card), then"
echo "      adb shell 'cd $PDIR && LD_LIBRARY_PATH=. ./bmoe-cli -m <model.gguf> --plan'"
echo "=== Done. Log: $LOG ==="
