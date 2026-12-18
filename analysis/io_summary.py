#!/usr/bin/env python3
"""Summarise bmoe-cli --io-trace files (io_trace v1): how fast is each expert read?

    python3 analysis/io_summary.py results/run_*/iotrace/*.csv

For the decode phase (phase 1) it prints the number of reads, the read size, the mean
latency per read, the per-read rate (read_bytes / latency, i.e. one lane's view of the
flash) and the summed bytes over the summed latency divided by the lane count, which is
what the flash delivered if the lanes were always busy. Comparing these with the engine's
own "flash I/O ... MiB/s" line separates the time spent reading from time spent after the
read (for example converting the weights to another layout).
"""
import csv
import statistics
import sys


def summarise(path):
    with open(path) as f:
        all_lines = f.readlines()
    meta = " ".join(l.strip("# \n") for l in all_lines if l.startswith("#"))
    rows = []
    for r in csv.DictReader(l for l in all_lines if not l.startswith("#")):
        if r["phase"] == "1":
            rows.append((int(r["read_bytes"]), int(r["latency_ns"]), int(r["lane"])))
    if not rows:
        print(f"{path}: no decode-phase reads"); return
    lanes = len({l for _, _, l in rows})
    size = statistics.median(b for b, _, _ in rows) / 2**20
    lat = [ns / 1e6 for _, ns, _ in rows]
    per_read = [b / 2**20 / (ns / 1e9) for b, ns, _ in rows]
    total_mib = sum(b for b, _, _ in rows) / 2**20
    busy_s = sum(ns for _, ns, _ in rows) / 1e9
    print(f"{path}\n  {meta.strip()}")
    print(f"  decode reads {len(rows)}, median size {size:.2f} MiB, lanes {lanes}, total {total_mib:.0f} MiB")
    print(f"  latency per read: median {statistics.median(lat):.1f} ms, mean {statistics.mean(lat):.1f} ms")
    print(f"  per-read rate: median {statistics.median(per_read):.0f} MiB/s")
    print(f"  bytes / summed latency x lanes: {total_mib / busy_s * lanes:.0f} MiB/s (flash if all lanes stayed busy)")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        summarise(p)
