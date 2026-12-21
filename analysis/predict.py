#!/usr/bin/env python3
"""Predict decode speed at other expert-cache sizes from ONE traced run.

    python3 analysis/predict.py --trace run.trace.csv --log run.log --expert-mib 5.9 \
        --token-mib 519 --cache-mb 500,1000,1500,2000,2500

How it works:
  1. The routing trace says which expert every token asked for, in order. The LRU
     simulator (analysis/cache_sim.py, same policy as the engine) replays it at each
     cache size and gives the hit rate there.
  2. The run's log gives the time a token costs apart from flash reads (compute + cache
     bookkeeping) and the flash read rate the engine got.
  3. Time per token = (compute + bookkeeping) + (1 - hit) x expert MiB per token / flash MiB/s.
     On the phone this was within ~5% of the measured speed at three cache sizes.

The prediction holds for the same phone, model, prompt language and storage state. Bigger
caches also need the RAM: check the "fits" column against the phone's free RAM.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cache_sim import load_trace, sim_lru  # noqa: E402

STREAM = re.compile(r"^moe-stream: read [\d.]+ MiB \(([\d.]+) MiB/token\), decode ([\d.]+) s/token "
                    r"\(compute ([\d.]+) \+ cache mgmt ([\d.]+) \+ flash I/O ([\d.]+) s/token, ([\d.]+) MiB/s\)")
HIT = re.compile(r"^moe-cache: ([\d.]+)% hit, resident ([\d.]+) MiB")
GEN = re.compile(r"^generation: (\d+) tokens, ([\d.]+) s/token \(([\d.]+) tok/s\)")


def read_log(path):
    s = h = g = None
    for line in Path(path).read_text(errors="replace").splitlines():
        s = s or STREAM.match(line)
        h = h or HIT.match(line)
        g = g or GEN.match(line)
    if not (s and h and g):
        sys.exit(f"[STOP] {path}: no moe-stream / moe-cache / generation line (was the run streamed and finished?)")
    return {"read_tok": float(s[1]), "decode_s": float(s[2]), "compute": float(s[3]), "mgmt": float(s[4]),
            "flash_s": float(s[5]), "flash_mibs": float(s[6]), "hit": float(h[1]), "resident": float(h[2]),
            "tok_s": float(g[3])}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--expert-mib", type=float, required=True, help="one expert of one layer (from --plan)")
    ap.add_argument("--token-mib", type=float, required=True, help="expert MiB a token needs (--plan: experts ... MiB/token)")
    ap.add_argument("--cache-mb", default="500,1000,1500,2000,2500")
    ap.add_argument("--free-mib", type=float, default=0, help="phone's free RAM; marks cache sizes that will not fit")
    ap.add_argument("--fixed-mib", type=float, default=0, help="RAM the run needs besides the cache (--plan)")
    a = ap.parse_args()

    run = read_log(a.log)
    trace, decode_start, _ = load_trace(a.trace)
    keys = [(l, e) for _, l, e in trace]
    measured = len(keys) - decode_start
    base = run["compute"] + run["mgmt"]

    # Check the model against the run it came from: simulate the run's own cache size.
    cap0 = max(4, int(run["resident"] / a.expert_mib))
    hit0 = sim_lru(keys, cap0, decode_start) / measured
    t0 = base + (1 - hit0) * a.token_mib / run["flash_mibs"]

    print(f"measured run: {run['tok_s']:.2f} tok/s, cache {run['resident']:.0f} MiB, hit {run['hit']:.1f}% "
          f"(engine, counts prefill), flash {run['flash_mibs']:.0f} MiB/s, compute+bookkeeping {base:.3f} s/token")
    print(f"model at the same cache: decode hit {100 * hit0:.1f}%, {1 / t0:.2f} tok/s "
          f"({100 * (1 / t0 - run['tok_s']) / run['tok_s']:+.0f}% vs measured)")
    print()
    print("| cache MiB | slots | predicted hit % | flash read MiB/token | predicted tok/s | fits in RAM |")
    print("|---|---|---|---|---|---|")
    for mb in [float(x) for x in a.cache_mb.split(",")]:
        cap = max(4, int(mb / a.expert_mib))
        h = sim_lru(keys, cap, decode_start) / measured if mb > 0 else 0.0
        t = base + (1 - h) * a.token_mib / run["flash_mibs"]
        fits = "-" if not a.free_mib else ("yes" if mb + a.fixed_mib + 500 <= a.free_mib else "no")
        print(f"| {mb:.0f} | {cap if mb > 0 else 0} | {100 * h:.1f} | {(1 - h) * a.token_mib:.0f} | {1 / t:.2f} | {fits} |")
    print("\nSame phone, model, prompt language and storage state. Hit rates are decode-only (prefill = warm-up).")


if __name__ == "__main__":
    main()
