cd /data/local/tmp/bmoe || exit 1
pr="$(cat p1/px_monsoon_hi.txt; echo x)"; pr="${pr%x}"
LD_LIBRARY_PATH=. taskset c0 timeout 900 ./bmoe-cli -m LFM2.5-8B-A1B-Q4_0.gguf --threads 2 --moe-stream --cache-mb 1500 --dense-weights pinned --cache-pin-fit -n 256 --csv p1/20261217_191757_stream1500__px_monsoon_hi__r1.csv -p "$pr" > p1/20261217_191757_stream1500__px_monsoon_hi__r1.out 2>&1
echo EXIT=$? >> p1/20261217_191757_stream1500__px_monsoon_hi__r1.out
echo done > p1/20261217_191757_stream1500__px_monsoon_hi__r1.done
