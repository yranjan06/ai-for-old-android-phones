#!/usr/bin/env python3
"""Turn bmoe-cli run logs into a per-run CSV and a table of medians.

Usage:
  python3 analysis/summarize.py results/run_<stamp>             # one benchmark folder
  python3 analysis/summarize.py results/phase1/*/               # several folders, merged
  python3 analysis/summarize.py some.log other.log              # loose log files

One folder: writes <folder>/results.csv and <folder>/summary.md.
Several folders: writes the merged files into their common parent folder.
"""
import csv
import os
import re
import statistics
import sys
from pathlib import Path

PATTERNS = {
    "gen": re.compile(r"^generation: (\d+) tokens, ([\d.]+) s/token \(([\d.]+) tok/s\)"),
    "prefill": re.compile(r"^prefill: (\d+) tokens, ([\d.]+) s \(([\d.]+) tok/s\) \| model load ([\d.]+) s \| TTFT ([\d.]+) s"),
    "stream": re.compile(r"^moe-stream: read ([\d.]+) MiB \(([\d.]+) MiB/token\), decode ([\d.]+) s/token "
                         r"\(compute ([\d.]+) \+ cache mgmt ([\d.]+) \+ flash I/O ([\d.]+) s/token, ([\d.]+) MiB/s\)"),
    "hit": re.compile(r"^moe-cache: ([\d.]+)% hit, resident ([\d.]+) MiB"),
    "rereads": re.compile(r"^moe-cache: (\d+) evictions, (\d+) re-reads \(([\d.]+)/token\)"),
    "cpu": re.compile(r"^compute: ([\d.]+)% CPU occupancy .* ([\d.]+) major faults/token"),
    "rss": re.compile(r"rss_mib=([\d.]+).*system_available_mib=([\d.]+)"),
    "exit": re.compile(r"^EXIT=(\d+)"),
    "meta": re.compile(r"META (\S+=.*)"),  # search, not match: after a crash META can end up on the last output line
}

FIELDS = ["config", "prompt", "run", "exit", "n_gen", "tok_s", "s_per_tok", "prefill_tok", "prefill_tok_s",
          "load_s", "ttft_s", "hit_pct", "resident_mib", "read_mib_tok", "compute_s", "cache_mgmt_s",
          "flash_io_s", "flash_mib_s", "rereads_tok", "cpu_pct", "major_faults_tok", "peak_rss_mib",
          "min_sys_avail_mib", "out_words", "out_chars", "deva_pct", "tok_per_word", "words_s", "chars_s",
          "mem_before", "memavail_before", "skipped", "wall_s", "temp_before", "temp_after",
          "thermal_before", "thermal_after", "folder", "log"]

DEVANAGARI = ("ऀ", "ॿ")


def is_deva(ch):
    return DEVANAGARI[0] <= ch <= DEVANAGARI[1]


def parse(path: Path) -> dict:
    row = {k: "" for k in FIELDS}
    row["log"] = path.name
    rss, avail = [], []
    buf, out_text = [], None   # the generated text sits between the last "bmoe:" line and "generation:"
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("bmoe:"):
            buf = []
        elif out_text is None and not PATTERNS["gen"].match(line):
            buf.append(line)
        if m := PATTERNS["gen"].match(line):
            row["n_gen"], row["s_per_tok"], row["tok_s"] = m.groups()
            out_text = "\n".join(buf)
        elif m := PATTERNS["prefill"].match(line):
            row["prefill_tok"], _, row["prefill_tok_s"], row["load_s"], row["ttft_s"] = m.groups()
        elif m := PATTERNS["stream"].match(line):
            (_, row["read_mib_tok"], _, row["compute_s"], row["cache_mgmt_s"],
             row["flash_io_s"], row["flash_mib_s"]) = m.groups()
        elif m := PATTERNS["hit"].match(line):
            row["hit_pct"], row["resident_mib"] = m.groups()
        elif m := PATTERNS["rereads"].match(line):
            row["rereads_tok"] = m.group(3)
        elif m := PATTERNS["cpu"].match(line):
            row["cpu_pct"], row["major_faults_tok"] = m.groups()
        elif m := PATTERNS["exit"].match(line):
            row["exit"] = m.group(1)
        elif m := PATTERNS["meta"].search(line):
            for kv in m.group(1).split():
                k, _, v = kv.partition("=")
                if k in ("wall_s", "mem_before", "memavail_before", "skipped", "config", "prompt", "run") \
                        or k.startswith(("temp_", "thermal_")):
                    row[k] = v
        if m := PATTERNS["rss"].search(line):
            rss.append(float(m.group(1)))
            avail.append(float(m.group(2)))

    if out_text and row["n_gen"]:
        # Tokens per second is not comparable across languages: this tokenizer needs about
        # twice as many tokens for a Hindi word. So words/s is reported too.
        # On some English prompts the model still reasons in plain text and closes it with
        # its own </think>. words/s counts only the answer after that (what a reader gets);
        # tokens/word uses everything that was generated.
        answer = out_text.split("</think>")[-1]
        all_words = len(out_text.split())
        words = len(answer.split())
        chars = sum(1 for ch in answer if not ch.isspace())
        decode_s = int(row["n_gen"]) * float(row["s_per_tok"])
        row["out_words"], row["out_chars"] = str(words), str(chars)
        letters = [ch for ch in answer if ch.isalpha() or is_deva(ch)]
        if letters:   # which script the answer came out in (a Hinglish question can get a Devanagari answer)
            row["deva_pct"] = f"{100 * sum(map(is_deva, letters)) / len(letters):.0f}"
        if all_words:
            row["tok_per_word"] = f"{int(row['n_gen']) / all_words:.2f}"
        if words:
            row["words_s"] = f"{words / decode_s:.2f}"
            row["chars_s"] = f"{chars / decode_s:.1f}"
    if rss:
        row["peak_rss_mib"] = f"{max(rss):.0f}"
        row["min_sys_avail_mib"] = f"{min(avail):.0f}"
    if not row["config"]:   # a log that was not written by scripts/bench.sh
        row["config"], row["prompt"], row["run"] = "adhoc", path.stem, "1"
    return row


def med(rows, key):
    vals = [float(r[key]) for r in rows if r[key] not in ("", None)]
    return statistics.median(vals) if vals else None


def fmt(v, nd=2):
    return "-" if v is None else f"{v:.{nd}f}"


def main(args):
    if not args:
        print(__doc__)
        return 1
    paths, dirs = [], []
    for a in map(Path, args):
        if a.is_dir():
            dirs.append(a)
            paths += sorted((a / "logs").glob("*.log")) or sorted(a.glob("*.log"))
        else:
            paths.append(a)
    if len(dirs) > 1:
        outdir = Path(os.path.commonpath([d.resolve() for d in dirs]))
    else:
        outdir = dirs[0] if dirs else Path.cwd()
    rows = []
    for p in paths:
        r = parse(p)
        r["folder"] = (p.parent.parent if p.parent.name == "logs" else p.parent).name
        rows.append(r)
    if not rows:
        print("no logs found")
        return 1

    with open(outdir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    groups = {}
    for r in rows:
        groups.setdefault((r["config"], r["prompt"]), []).append(r)

    cols = [("tok/s", "tok_s", 2), ("words/s", "words_s", 2), ("tok/word", "tok_per_word", 2),
            ("Devanagari %", "deva_pct", 0), ("hit %", "hit_pct", 1), ("flash wait s/tok", "flash_io_s", 3),
            ("compute s/tok", "compute_s", 3), ("MiB read/tok", "read_mib_tok", 1),
            ("TTFT s", "ttft_s", 1), ("load s", "load_s", 1), ("peak RSS MiB", "peak_rss_mib", 0),
            ("temp after C", "temp_after", 1)]
    lines = ["| config | prompt | runs | ok | " + " | ".join(c[0] for c in cols) + " |",
             "|---|---|---|---|" + "---|" * len(cols)]
    for (c, p), rs in sorted(groups.items()):
        ok = sum(1 for r in rs if r["exit"] == "0")
        lines.append(f"| {c} | {p} | {len(rs)} | {ok} | " + " | ".join(fmt(med(rs, k), nd) for _, k, nd in cols) + " |")

    by_cfg = {}
    for r in rows:
        by_cfg.setdefault(r["config"], []).append(r)
    lines += ["", "**Median per config, all prompts:**", "",
              "| config | runs | tok/s | hit % | flash wait s/tok | TTFT s |", "|---|---|---|---|---|---|"]
    for c, rs in sorted(by_cfg.items()):
        lines.append(f"| {c} | {len(rs)} | {fmt(med(rs, 'tok_s'))} | {fmt(med(rs, 'hit_pct'), 1)} | "
                     f"{fmt(med(rs, 'flash_io_s'), 3)} | {fmt(med(rs, 'ttft_s'), 1)} |")
    name = (lambda r: f"{r['folder']}/{r['log']}") if len(dirs) > 1 else (lambda r: r["log"])
    skipped = [name(r) for r in rows if r["skipped"] == "1"]
    bad = [name(r) for r in rows if r["exit"] != "0" and r["skipped"] != "1"]
    if skipped:
        lines += ["", f"**Skipped for lack of free RAM ({len(skipped)}):** " + ", ".join(skipped)]
    if bad:
        lines += ["", f"**Failed: USB drop, timeout or crash ({len(bad)}):** " +", ".join(bad)]

    text = "\n".join(lines)
    (outdir / "summary.md").write_text(text + "\n")
    print(text)
    print(f"\n-> {outdir.name}/results.csv\n-> {outdir.name}/summary.md")   # no absolute path in logs
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
