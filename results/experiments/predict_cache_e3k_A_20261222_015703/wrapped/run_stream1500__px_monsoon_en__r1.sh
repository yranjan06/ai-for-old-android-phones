cd /data/local/tmp/bmoe || exit 1
pr="$(cat p1/px_monsoon_en.txt; echo x)"; pr="${pr%x}"
LD_LIBRARY_PATH=. taskset c0 timeout 900 ./bmoe-cli -m LFM2.5-8B-A1B-e3k-A-from-q8_0.gguf --threads 2 --moe-stream --dense-weights pinned --cache-mb 1500 --cache-pin-fit  --route-trace p1/20261222_015703_stream1500__px_monsoon_en__r1.trace.csv -n 256 --csv p1/20261222_015703_stream1500__px_monsoon_en__r1.csv -p "$pr" > p1/20261222_015703_stream1500__px_monsoon_en__r1.out 2>&1
echo EXIT=$? >> p1/20261222_015703_stream1500__px_monsoon_en__r1.out
echo done > p1/20261222_015703_stream1500__px_monsoon_en__r1.done
