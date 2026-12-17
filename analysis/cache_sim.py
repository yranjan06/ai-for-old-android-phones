#!/usr/bin/env python3
"""Expert-cache simulator: given the sequence of experts a model asked for,
what hit rate would different cache policies get?

Policies: LRU (what the engine does), LFU, Static (the most-used experts pinned,
chosen with hindsight) and Belady/OPT (evicts the expert needed furthest in the
future, the best any policy can do). The gap between LRU and Belady is the most a
smarter eviction policy could ever win.

One cache slot holds one whole expert of one layer. For LFM2.5-8B-A1B that is
22 MoE layers x 32 experts = 704 experts, 4158 MiB in total, about 5.9 MiB each.

Usage:
  python3 analysis/cache_sim.py --synthetic                     # self-test on a made-up trace
  python3 analysis/cache_sim.py --trace trace.csv               # a real routing trace
  python3 analysis/cache_sim.py --trace t.csv --cache-mb 1000,1500,2107 --skip-steps 20

Trace format: bmoe-cli's --route-trace CSV (route_trace v1: '#' header lines, then
turn,phase,step,layer,slot,expert,weight,residency,expert_bytes,dropped; phase 0 =
prefill, 1 = decode), or any CSV/JSON-lines file with step, layer and expert columns,
in the order the engine asked for them.

With a bmoe-cli trace, prefill is used as warm-up and the hit rate is measured on
decode only. The engine's own hit rate (from the trace's residency column) is
printed next to the simulated LRU as a check that the simulator matches the engine.
"""
import argparse
import csv
import heapq
import json
import random
from collections import Counter, OrderedDict, defaultdict

EXPERT_MIB = 4158 / (22 * 32)


# ---------------------------------------------------------------- traces
def load_trace(path):
    """Returns (trace, decode_start, engine) where trace is [(step, layer, expert)],
    decode_start is the index of the first decode row (0 if the file has no phases)
    and engine is {"hits": .., "uses": ..} for decode rows when the file says what
    was resident, else None."""
    names = {"step": ("step", "token", "t", "tok"), "layer": ("layer", "l", "blk"), "expert": ("expert", "e", "exp", "id")}

    def pick(row, key):
        for n in names[key]:
            if n in row and row[n] not in ("", None):
                return int(row[n])
        raise KeyError(f"no column for '{key}' in {list(row)}")

    out, decode_start, hits, uses, seq, last = [], None, 0, 0, -1, None
    with open(path, newline="") as f:
        lines = [l for l in f if l.strip() and not l.startswith("#")]
    rows = (json.loads(l) for l in lines) if lines[0].lstrip().startswith("{") else csv.DictReader(lines)
    for r in rows:
        phase = int(r.get("phase") or 0)
        key = (r.get("turn"), phase, r.get("step"))
        if key != last:            # step numbers restart per phase, so give every step its own id
            seq, last = seq + 1, key
        if phase == 1 and decode_start is None:
            decode_start = len(out)
        if phase == 1 and "residency" in r:
            uses += 1
            hits += r["residency"] == "1"
        out.append((seq, pick(r, "layer"), pick(r, "expert")))
    engine = {"hits": hits, "uses": uses} if uses else None
    return out, decode_start or 0, engine


def synthetic(n_tokens=300, layers=22, experts=32, k=4, zipf_s=1.1, reuse=0.35, seed=0):
    """A made-up trace: each layer has its own skewed (Zipf) popularity, and a token
    tends to reuse some of the previous token's experts."""
    rng = random.Random(seed)
    weights = [1 / (r + 1) ** zipf_s for r in range(experts)]
    perms = [rng.sample(range(experts), experts) for _ in range(layers)]
    prev = [[] for _ in range(layers)]
    out = []
    for t in range(n_tokens):
        for l in range(layers):
            chosen = []
            for e in prev[l]:
                if len(chosen) < k and rng.random() < reuse and e not in chosen:
                    chosen.append(e)
            while len(chosen) < k:
                e = perms[l][rng.choices(range(experts), weights)[0]]
                if e not in chosen:
                    chosen.append(e)
            prev[l] = chosen
            out += [(t, l, e) for e in chosen]
    return out


# ---------------------------------------------------------------- policies
# Each takes (keys, capacity, start) and returns the number of hits at index >= start.
def sim_lru(keys, cap, start):
    cache, hits = OrderedDict(), 0
    for i, k in enumerate(keys):
        if k in cache:
            cache.move_to_end(k)
            hits += i >= start
        else:
            if len(cache) >= cap:
                cache.popitem(last=False)
            cache[k] = True
    return hits


def sim_lfu(keys, cap, start):
    cache, freq, last, hits = set(), Counter(), {}, 0
    for i, k in enumerate(keys):
        freq[k] += 1
        if k in cache:
            hits += i >= start
        else:
            if len(cache) >= cap:   # least frequent; ties go to the least recently used
                victim = min(cache, key=lambda x: (freq[x], last[x]))
                cache.discard(victim)
            cache.add(k)
        last[k] = i
    return hits


def sim_belady(keys, cap, start):
    INF = float("inf")
    nxt, seen = [INF] * len(keys), {}
    for i in range(len(keys) - 1, -1, -1):
        nxt[i] = seen.get(keys[i], INF)
        seen[keys[i]] = i
    cache, heap, hits = {}, [], 0   # cache: key -> next use; heap: (-next use, key), stale entries skipped
    for i, k in enumerate(keys):
        if k in cache:
            hits += i >= start
        elif len(cache) >= cap:
            while True:
                nu, v = heapq.heappop(heap)
                if v in cache and cache[v] == -nu:
                    del cache[v]
                    break
        cache[k] = nxt[i]
        heapq.heappush(heap, (-nxt[i], k))
    return hits


def sim_static(keys, cap, start):
    """Pin the `cap` most used experts of the whole trace; everything else always misses."""
    top = {k for k, _ in Counter(keys[start:]).most_common(cap)}
    return sum(1 for k in keys[start:] if k in top)


POLICIES = {"LRU": sim_lru, "LFU": sim_lfu, "Belady": sim_belady, "Static": sim_static}


# ---------------------------------------------------------------- report
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--trace")
    src.add_argument("--synthetic", action="store_true")
    ap.add_argument("--cache-mb", default="1000,1500,2107")
    ap.add_argument("--expert-mib", type=float, default=EXPERT_MIB)
    ap.add_argument("--skip-steps", type=int, default=0, help="warm-up steps left out of the hit rate")
    args = ap.parse_args()

    if args.synthetic:
        trace, decode_start, engine = synthetic(), 0, None
    else:
        trace, decode_start, engine = load_trace(args.trace)
    keys = [(l, e) for _, l, e in trace]
    steps = sorted({s for s, _, _ in trace[decode_start:]})
    start = next((i for i, (s, _, _) in enumerate(trace) if i >= decode_start and s >= steps[0] + args.skip_steps), len(trace))
    if decode_start:
        print(f"prefill: {decode_start} expert uses (warm-up, not measured)")
    if engine:
        print(f"engine's own decode hit rate in this trace: {100 * engine['hits'] / engine['uses']:.1f}% "
              f"({engine['uses']} uses) -> compare with the LRU column at the engine's cache size")
    measured = len(keys) - start
    n_steps = len({s for s, _, _ in trace[start:]})
    uniq = len(set(keys))

    per_layer = defaultdict(Counter)
    for _, l, e in trace[start:]:
        per_layer[l][e] += 1
    top4 = [sum(c for _, c in per_layer[l].most_common(4)) / sum(per_layer[l].values()) for l in per_layer]

    print(f"trace: {len(trace)} expert uses, {len(steps)} steps ({n_steps} measured), {len(per_layer)} layers, "
          f"{uniq} distinct experts ({uniq * args.expert_mib:.0f} MiB), {measured / max(n_steps, 1):.1f} uses per step")
    print(f"skew: the 4 most used experts of a layer take {100 * sum(top4) / len(top4):.1f}% of its uses "
          f"(uniform would be {100 * 4 / 32:.1f}%)")
    print()
    print("| cache MiB | slots | " + " | ".join(f"{p} hit %" for p in POLICIES) + " | LRU MiB read/step | Belady MiB read/step |")
    print("|---|---|" + "---|" * len(POLICIES) + "---|---|")
    for mb in [float(x) for x in args.cache_mb.split(",")]:
        cap = max(4, int(mb / args.expert_mib))
        res = {p: f(keys, cap, start) for p, f in POLICIES.items()}
        rd = lambda h: (measured - h) * args.expert_mib / max(n_steps, 1)
        print(f"| {mb:.0f} | {cap} | " + " | ".join(f"{100 * res[p] / measured:.1f}" for p in POLICIES)
              + f" | {rd(res['LRU']):.1f} | {rd(res['Belady']):.1f} |")
    print("\nBelady is the upper bound (it knows the future). LRU vs Belady = the most a better eviction policy could gain.")


if __name__ == "__main__":
    main()
