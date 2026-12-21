cd /data/local/tmp/bmoe || exit 1
mkdir -p p1/check_20261222_015608
{
  echo "android $(getprop ro.build.version.release) $(getprop ro.build.version.sdk)"
  echo "soc $(getprop ro.board.platform)"
  grep MemTotal /proc/meminfo
  dumpsys meminfo | grep "Free RAM"
  echo "df $(df -k /data | tail -1)"
  grep -m1 Features /proc/cpuinfo
  for c in /sys/devices/system/cpu/cpu[0-9]*; do echo "cpu ${c##*cpu} $(cat $c/cpu_capacity 2>/dev/null || echo 0) $(cat $c/cpufreq/cpuinfo_max_freq 2>/dev/null || echo 0)"; done
} > p1/check_20261222_015608/facts.txt 2>/dev/null
LD_LIBRARY_PATH=. ./bmoe-cli -m LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf --plan > p1/check_20261222_015608/plan.txt 2>&1
a=$(date +%s%N); dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=4M iflag=skip_bytes,count_bytes skip=498073600 count=536870912 2>/dev/null; b=$(date +%s%N)
echo one $a $b > p1/check_20261222_015608/flash.txt
a=$(date +%s%N); dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=1330642944 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=1953497088 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=2577399808 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=3201302528 count=125829120 2>/dev/null &  wait; b=$(date +%s%N); echo fourA $a $b >> p1/check_20261222_015608/flash.txt
a=$(date +%s%N); dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=1538260992 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=2162163712 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=2786066432 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=3408920576 count=125829120 2>/dev/null &  wait; b=$(date +%s%N); echo fourB $a $b >> p1/check_20261222_015608/flash.txt
a=$(date +%s%N); dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=1330642944 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=1953497088 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=2577399808 count=125829120 2>/dev/null & dd if=LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf of=/dev/null bs=2M iflag=skip_bytes,count_bytes skip=3201302528 count=125829120 2>/dev/null &  wait; b=$(date +%s%N); echo fourC $a $b >> p1/check_20261222_015608/flash.txt

echo done > p1/check_20261222_015608/done
