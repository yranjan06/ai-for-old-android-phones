cd /data/local/tmp/bmoe || exit 1
pr="$(cat p1/en_fridge.txt; echo x)"; pr="${pr%x}"
echo "=== model=LFM2-350M-Q4_0.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m LFM2-350M-Q4_0.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q4_K.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q4_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ4_XS.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ4_XS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q3_K.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q3_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_S.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_XXS.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_XXS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q2_K.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q2_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ2_S.gguf run=1" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ2_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=LFM2-350M-Q4_0.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m LFM2-350M-Q4_0.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q4_K.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q4_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ4_XS.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ4_XS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q3_K.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q3_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_S.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_XXS.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_XXS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q2_K.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q2_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ2_S.gguf run=2" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ2_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=LFM2-350M-Q4_0.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m LFM2-350M-Q4_0.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q4_K.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q4_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ4_XS.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ4_XS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q3_K.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q3_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_S.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ3_XXS.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ3_XXS.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-Q2_K.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-Q2_K.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo "=== model=p1/fmt/LFM2-350M-IQ2_S.gguf run=3" >> p1/fmt_20261218_020434.out
LD_LIBRARY_PATH=. taskset c0 ./bmoe-cli -m p1/fmt/LFM2-350M-IQ2_S.gguf --threads 2 -n 128 -p "$pr" 2>&1 | grep -E '^(generation|prefill|print_info: file (type|size))' >> p1/fmt_20261218_020434.out
echo "temp=$(dumpsys battery | awk -F': ' '/temperature/{print $2/10}')" >> p1/fmt_20261218_020434.out
echo done > p1/fmt_20261218_020434.done
