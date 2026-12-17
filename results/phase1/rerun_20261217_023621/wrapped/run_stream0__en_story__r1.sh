cd /data/local/tmp/bmoe || exit 1
pr="$(cat p1/en_story.txt; echo x)"; pr="${pr%x}"
LD_LIBRARY_PATH=. taskset c0 timeout 900 ./bmoe-cli -m LFM2.5-8B-A1B-Q4_0.gguf --threads 2 --moe-stream --cache-mb 0 --dense-weights pinned -n 64 --csv p1/20261217_023621_stream0__en_story__r1.csv -p "$pr" > p1/20261217_023621_stream0__en_story__r1.out 2>&1
echo EXIT=$? >> p1/20261217_023621_stream0__en_story__r1.out
echo done > p1/20261217_023621_stream0__en_story__r1.done
