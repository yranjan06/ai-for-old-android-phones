cd /data/local/tmp/bmoe || exit 1
pr="$(cat p1/hi_monsoon.txt; echo x)"; pr="${pr%x}"
LD_LIBRARY_PATH=. taskset c0 timeout 900 ./bmoe-cli -m LFM2.5-8B-A1B-e3k-C-from-q8_0.gguf --threads 2 --moe-stream --dense-weights pinned --cache-mb 1500 --cache-pin-fit --predict-prefetch  -n 256 --csv p1/20261218_235941_stream1500pp__hi_monsoon__r1.csv -p "$pr" > p1/20261218_235941_stream1500pp__hi_monsoon__r1.out 2>&1
echo EXIT=$? >> p1/20261218_235941_stream1500pp__hi_monsoon__r1.out
echo done > p1/20261218_235941_stream1500pp__hi_monsoon__r1.done
