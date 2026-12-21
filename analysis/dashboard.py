#!/usr/bin/env python3
"""One-page dashboard of phone-moe results: a single HTML file, no server, no internet.

    python3 analysis/dashboard.py                      # newest results of each kind
    python3 analysis/dashboard.py --bench results/bench_X --mcq results/mcq_Y --mcq-base results/mcq_Z

Reads what phone-moe (and the scripts under it) wrote in results/:
  check_*            phone + flash + memory plan (check.md)
  bench_* / run_*    speed runs (results.csv)          -> speed by language, where the time goes
  predict_*          predicted speed per cache size (predict.md)
  mcq_*              multiple choice (out.txt)          -> score per language
  ppl_*              perplexity (summary.md)
Writes results/dashboard.html. Charts are inline SVG, so the file can be sent or published as is.
"""
import argparse
import csv
import html
import math
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from by_language import NAMES, lang  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
INK, AMBER, MUTED, LINE, BG, SURF = "#111111", "#A86F00", "#5A5750", "#C9C5BB", "#ECE9E1", "#F3F1EB"
LANG_ORDER = ["en", "hi", "hg", "code", "other"]
LANG_STYLE = {"en": (INK, ""), "hi": (AMBER, ""), "hg": (INK, "5 4"), "code": (MUTED, "2 3"), "other": (MUTED, "")}
e = html.escape


def newest(*patterns):
    found = [p for pat in patterns for p in RES.glob(pat) if p.is_dir()]
    return max(found, key=lambda p: p.name.split("_", 1)[-1]) if found else None


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ data
def md_table(lines):
    """First markdown table in lines -> (header, rows)."""
    rows = [l.strip().strip("|").split("|") for l in lines if l.strip().startswith("|")]
    rows = [[c.strip() for c in r] for r in rows if not set("".join(r)) <= set("-: ")]
    return (rows[0], rows[1:]) if rows else ([], [])


def bench_data(d):
    rows = [r for r in csv.DictReader(open(d / "results.csv")) if r.get("exit") == "0"]
    g = defaultdict(list)
    for r in rows:
        g[lang(r["prompt"])].append(r)
    out = {}
    for l, rs in g.items():
        tok = sum(num(r["n_gen"]) or 0 for r in rs)
        sec = sum((num(r["n_gen"]) or 0) * (num(r["s_per_tok"]) or 0) for r in rs) or 1
        words = sum(num(r["out_words"]) or 0 for r in rs)
        mean = lambda k: sum(num(r[k]) or 0 for r in rs) / len(rs)
        out[l] = {"runs": len(rs), "tok_s": tok / sec, "words_s": words / sec, "hit": mean("hit_pct"),
                  "ttft": mean("ttft_s"), "compute": mean("compute_s") + mean("cache_mgmt_s"),
                  "flash": mean("flash_io_s"), "flash_mibs": mean("flash_mib_s"),
                  "cache": mean("resident_mib"), "configs": sorted({r["config"] for r in rs})}
    return out


def predict_data(d):
    series, cur = {}, None
    for line in (d / "predict.md").read_text().splitlines():
        if line.startswith("## "):
            cur = line[3:].strip()
            series[cur] = {"points": [], "measured": None}
        elif cur and (m := re.match(r"measured run: ([\d.]+) tok/s, cache (\d+) MiB", line)):
            series[cur]["measured"] = (float(m[2]), float(m[1]))
        elif cur and re.match(r"\| \d", line):
            c = [x.strip() for x in line.strip("|").split("|")]
            series[cur]["points"].append((float(c[0]), float(c[4]), c[5]))
    return series


def mcq_data(d):
    from score_mcq import load
    by = defaultdict(lambda: [0, 0, 0.0])
    for r in load(d):
        k = {"hinglish": "hg"}.get(r["lang"], r["lang"])
        by[k][0] += r["pick"] == r["answer"]
        by[k][1] += 1
        by[k][2] += r["p_right"]
    return {k: (ok, n, p / n) for k, (ok, n, p) in by.items()}


# ------------------------------------------------------------------ charts
def svg(w, h, body):
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="IBM Plex Mono, ui-monospace, monospace" font-size="12">{body}</svg>')


def bars_by_language(b):
    """Two bars per language: tok/s (ink) and words/s (amber)."""
    langs = [l for l in LANG_ORDER if l in b]
    mx = max(max(b[l]["tok_s"], b[l]["words_s"]) for l in langs) * 1.15
    W, left, row = 640, 150, 46
    s = ""
    for i, l in enumerate(langs):
        y = 10 + i * row
        s += f'<text x="0" y="{y + 17}" fill="{INK}" font-family="Mukta, Noto Sans, sans-serif" font-size="14">{e(NAMES.get(l, l))}</text>'
        for j, (k, col, unit) in enumerate((("tok_s", INK, "tok/s"), ("words_s", AMBER, "words/s"))):
            v = b[l][k]
            w = (W - left - 90) * v / mx
            s += f'<rect x="{left}" y="{y + j * 17}" width="{w:.1f}" height="13" fill="{col}"/>'
            s += f'<text x="{left + w + 6:.1f}" y="{y + j * 17 + 11}" fill="{col}">{v:.2f} {unit}</text>'
    return svg(W, 14 + len(langs) * row, s)


def time_split(b):
    """Seconds per token: compute (+ cache bookkeeping) and waiting for flash."""
    langs = [l for l in LANG_ORDER if l in b]
    mx = max(b[l]["compute"] + b[l]["flash"] for l in langs) * 1.1
    W, left, row = 640, 150, 30
    s = ""
    for i, l in enumerate(langs):
        y = 10 + i * row
        c, f = b[l]["compute"], b[l]["flash"]
        wc, wf = (W - left - 210) * c / mx, (W - left - 210) * f / mx
        s += f'<text x="0" y="{y + 13}" fill="{INK}" font-family="Mukta, Noto Sans, sans-serif" font-size="14">{e(NAMES.get(l, l))}</text>'
        s += f'<rect x="{left}" y="{y}" width="{wc:.1f}" height="16" fill="{INK}"/>'
        s += f'<rect x="{left + wc:.1f}" y="{y}" width="{wf:.1f}" height="16" fill="{SURF}" stroke="{INK}" stroke-width="1"/>'
        s += f'<text x="{left + wc + wf + 6:.1f}" y="{y + 12}" fill="{INK}">{c + f:.2f} s/token ({100 * f / (c + f):.0f}% flash)</text>'
    y = 14 + len(langs) * row
    s += (f'<rect x="{left}" y="{y}" width="12" height="10" fill="{INK}"/><text x="{left + 18}" y="{y + 9}" fill="{MUTED}">compute + cache bookkeeping</text>'
          f'<rect x="{left + 250}" y="{y}" width="12" height="10" fill="{SURF}" stroke="{INK}"/><text x="{left + 268}" y="{y + 9}" fill="{MUTED}">waiting for flash</text>')
    return svg(W, y + 16, s)


def cache_curve(series):
    W, H, l, r, t, bm = 640, 320, 52, 20, 44, 40
    pts = [p for v in series.values() for p in v["points"]]
    xmax = max(p[0] for p in pts) or 1
    ymax = max(max(p[1] for p in pts), *(v["measured"][1] for v in series.values() if v["measured"])) * 1.15
    X = lambda x: l + (W - l - r) * x / xmax
    Y = lambda y: H - bm - (H - bm - t) * y / ymax
    s = f'<line x1="{l}" y1="{H - bm}" x2="{W - r}" y2="{H - bm}" stroke="{INK}"/><line x1="{l}" y1="{t}" x2="{l}" y2="{H - bm}" stroke="{INK}"/>'
    for i in range(6):
        y = ymax * i / 5
        s += f'<text x="{l - 6}" y="{Y(y) + 4:.1f}" text-anchor="end" fill="{MUTED}">{y:.1f}</text>'
        s += f'<line x1="{l}" y1="{Y(y):.1f}" x2="{W - r}" y2="{Y(y):.1f}" stroke="{LINE}" stroke-width="0.5"/>' if i else ""
    for x in sorted({p[0] for p in pts}):
        s += f'<text x="{X(x):.1f}" y="{H - bm + 16}" text-anchor="middle" fill="{MUTED}">{x:.0f}</text>'
    s += f'<text x="{(l + W - r) / 2}" y="{H - 6}" text-anchor="middle" fill="{INK}">expert cache, MiB</text>'
    s += f'<text x="{l}" y="{t - 10}" text-anchor="middle" fill="{INK}">tok/s</text>'
    no_fit = [p[0] for p in pts if p[2] == "no"]
    fit = [p[0] for p in pts if p[2] == "yes"]
    if no_fit:
        xf = (max([x for x in fit if x < min(no_fit)], default=0) + min(no_fit)) / 2   # between the last size that fits and the first that does not
        s += (f'<rect x="{X(xf):.1f}" y="{t}" width="{W - r - X(xf):.1f}" height="{H - bm - t}" fill="{LINE}" opacity="0.35"/>'
              f'<line x1="{X(xf):.1f}" y1="{t}" x2="{X(xf):.1f}" y2="{H - bm}" stroke="{MUTED}" stroke-dasharray="3 3"/>'
              f'<text x="{X(xf) - 6:.1f}" y="{H - bm - 8}" text-anchor="end" fill="{MUTED}">free RAM ends here</text>')
    leg = ""
    for i, (name, v) in enumerate(series.items()):
        col, dash = LANG_STYLE.get(lang(name.split("__")[0]), (MUTED, ""))
        d = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y, _ in v["points"])
        s += f'<polyline points="{d}" fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}"/>'
        if v["measured"]:
            mx_, my = v["measured"]
            s += f'<circle cx="{X(mx_):.1f}" cy="{Y(my):.1f}" r="5" fill="{BG}" stroke="{col}" stroke-width="2"/>'
        lab = NAMES.get(lang(name.split("__")[0]), name)
        leg += (f'<line x1="{l + 40 + i * 175}" y1="{t - 26}" x2="{l + 64 + i * 175}" y2="{t - 26}" stroke="{col}" stroke-width="2" stroke-dasharray="{dash}"/>'
                f'<text x="{l + 70 + i * 175}" y="{t - 22}" fill="{INK}" font-family="Mukta, Noto Sans, sans-serif">{e(lab)}</text>')
    return svg(W, H, s + leg)


def mcq_bars(m, base=None):
    W, left, row = 640, 150, 30
    keys = [k for k in ("en", "hi", "hg") if k in m]
    s = ""
    for i, k in enumerate(keys):
        ok, n, p = m[k]
        y = 10 + i * row
        w = (W - left - 240) * ok / n
        s += f'<text x="0" y="{y + 13}" fill="{INK}" font-family="Mukta, Noto Sans, sans-serif" font-size="14">{e(NAMES.get(k, k))}</text>'
        s += f'<rect x="{left}" y="{y}" width="{W - left - 240}" height="16" fill="{SURF}" stroke="{LINE}"/>'
        s += f'<rect x="{left}" y="{y}" width="{w:.1f}" height="16" fill="{INK}"/>'
        extra = f" (base {base[k][0]}/{base[k][1]})" if base and k in base else ""
        s += f'<text x="{W - 232}" y="{y + 12}" fill="{INK}">{ok}/{n} · p {p:.2f}{e(extra)}</text>'
    return svg(W, 14 + len(keys) * row, s)


def table(header, rows, max_rows=40):
    th = "".join(f"<th>{e(h)}</th>" for h in header)
    tr = "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in rows[:max_rows])
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


# ------------------------------------------------------------------ page
LOGO_FILE = ROOT / "scripts" / "logo.svg"
LOGO_SVG = (LOGO_FILE.read_text().replace("<svg ", '<svg width="30" height="30" style="vertical-align:-6px;margin-right:10px" ', 1)
            if LOGO_FILE.exists() else "")

CSS = f"""
body{{background:{BG};color:{INK};margin:0;font-family:Mukta,"Noto Sans",system-ui,sans-serif;line-height:1.5}}
main{{max-width:760px;margin:0 auto;padding:32px 20px 64px}}
h1{{font-family:"Space Grotesk",system-ui,sans-serif;font-size:28px;margin:0 0 4px;letter-spacing:-0.5px}}
.sub{{color:{MUTED};font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:13px;margin-bottom:28px}}
section{{border-top:1.5px solid {INK};padding:16px 0 24px}}
h2{{font-size:13px;letter-spacing:1.5px;text-transform:uppercase;margin:0 0 4px;font-family:"IBM Plex Mono",ui-monospace,monospace}}
.note{{color:{MUTED};font-size:14px;margin:0 0 12px}}
table{{border-collapse:collapse;width:100%;font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:12px}}
th,td{{text-align:left;padding:5px 8px;border-bottom:1px solid {LINE}}}
th{{border-bottom:1.5px solid {INK};font-weight:600}}
.empty{{color:{MUTED};font-style:italic}}
a{{color:{INK}}}
footer{{color:{MUTED};font-size:12px;font-family:"IBM Plex Mono",ui-monospace,monospace;margin-top:24px}}
"""


def label(d):
    """A quality run's model, if it recorded one, else its folder name."""
    d = Path(d)
    m = d / "model.txt"
    return f"{m.read_text().strip()} ({d.name})" if m.exists() else d.name


def rel(d):
    if not d:
        return ""
    d = Path(d).resolve()
    return d.relative_to(RES).as_posix() if d.is_relative_to(RES) else d.name


def page(a):
    parts, model = [], ""
    check, bench, pred = a.check or newest("check_*"), a.bench or newest("bench_*", "run_*"), a.predict or newest("predict_*")
    mcq, ppl = a.mcq or newest("mcq_*"), a.ppl or newest("ppl_*")

    if check and (check / "check.md").exists():
        lines = (check / "check.md").read_text().splitlines()
        model = next((l[2:].split(": ", 1)[-1] for l in lines if l.startswith("# ")), "")
        h, rows = md_table(lines)
        parts.append(("Phone", "What the engine has to work with.", table(h or ["", ""], rows), check))
    else:
        parts.append(("Phone", "", '<p class="empty">No check yet: ./phone-moe check MODEL</p>', None))

    if bench and (bench / "results.csv").exists():
        b = bench_data(bench)
        if b:
            cfg = ", ".join(sorted({c for v in b.values() for c in v["configs"]}))
            parts.append(("Speed by answer language",
                          f"tok/s is what the engine does; words/s is what the reader gets. Config: {cfg}.",
                          bars_by_language(b), bench))
            parts.append(("Where the time goes", "Average seconds per token while answering.", time_split(b), None))
            hits = " · ".join(f"{NAMES.get(l, l)} {b[l]['hit']:.0f}% hit, first token {b[l]['ttft']:.0f} s"
                              for l in LANG_ORDER if l in b)
            parts[-1] = (parts[-1][0], parts[-1][1] + " " + hits + ".", parts[-1][2], None)
    else:
        parts.append(("Speed by answer language", "", '<p class="empty">No bench yet: ./phone-moe bench MODEL</p>', None))

    if pred and (pred / "predict.md").exists():
        ser = predict_data(pred)
        if ser and any(v["points"] for v in ser.values()):
            parts.append(("Cache size → speed",
                          "Predicted from one traced run by replaying it through the engine's LRU policy. "
                          "Circle = the measured run.", cache_curve(ser), pred))
    else:
        parts.append(("Cache size → speed", "", '<p class="empty">No prediction yet: ./phone-moe predict MODEL</p>', None))

    q = []
    if mcq and (mcq / "out.txt").exists():
        try:
            m = mcq_data(mcq)
            base = mcq_data(a.mcq_base) if a.mcq_base else None
            tot = sum(v[0] for v in m.values()), sum(v[1] for v in m.values())
            vs = f" Base: {e(label(a.mcq_base))}." if a.mcq_base else ""
            q.append(f'<p class="note">{e(label(mcq))}. Multiple choice, each question asked 4 times with the options rotated: '
                     f'<b>{tot[0]}/{tot[1]}</b>. p = average probability given to the right letter.{vs}</p>' + mcq_bars(m, base))
        except Exception as ex:  # an unfinished run
            q.append(f'<p class="empty">Multiple choice not readable yet ({e(str(ex))}).</p>')
    if ppl and getattr(a, "ppl_base", None):
        from score_ppl import load as pload, by_lang
        new, old = by_lang(pload(ppl)), by_lang(pload(a.ppl_base))
        rows = []
        for l in ("en", "hi", "hg"):
            if l in new and l in old:
                pn, po = math.exp(new[l]["nats"] / new[l]["toks"]), math.exp(old[l]["nats"] / old[l]["toks"])
                rows.append([NAMES.get(l, l), f"{po:.2f}", f"{pn:.2f}", f"{100 * (pn / po - 1):+.1f}%"])
        q.append(f'<p class="note" style="margin-top:16px">Perplexity on held-out passages (lower is better): '
                 f'{e(label(ppl))} against {e(label(a.ppl_base))}.</p>'
                 + table(["language", "base ppl", "this ppl", "change"], rows))
    elif ppl and (ppl / "summary.md").exists():
        lines = (ppl / "summary.md").read_text().splitlines()
        i = next((k for k, l in enumerate(lines) if l.startswith("Per language")), None)
        h, rows = md_table(lines[i:] if i is not None else lines)
        q.append('<p class="note" style="margin-top:16px">Perplexity on held-out passages (lower is better).</p>' + table(h, rows))
    parts.append(("Quality", "", "".join(q) or '<p class="empty">No quality run yet: ./phone-moe quality MODEL</p>', mcq or ppl))

    runs = sorted((p for p in RES.iterdir() if p.is_dir() and re.match(r"(check|bench|run|predict|mcq|ppl)_\d", p.name)),
                  key=lambda p: p.name.split("_", 1)[-1], reverse=True)[:12]
    parts.append(("Runs", "Newest first. Each folder holds the raw logs.",
                  table(["folder", "kind"], [[p.name, p.name.split("_")[0]] for p in runs]), None))

    body = ""
    for title, note, content, src in parts:
        srcs = f' <span class="note">· {e(rel(src))}</span>' if src else ""
        body += f"<section><h2>{e(title)}{srcs}</h2>" + (f'<p class="note">{e(note)}</p>' if note else "") + content + "</section>"
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>phone-moe · {e(model)}</title><style>{CSS}</style></head><body><main>"
            + ("" if getattr(a, "embed", False) else
               f"<h1>{LOGO_SVG}phone-moe</h1><div class=\"sub\">{e(model) or 'mixture-of-experts on a phone'} · {when}</div>")
            + f"{body}<footer>Made with phone-moe. Engine: BigMoeOnEdge. Numbers are from this phone only.</footer></main></body></html>")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("check", "bench", "predict", "mcq", "mcq-base", "ppl", "ppl-base"):
        ap.add_argument(f"--{k}", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=RES / "dashboard.html")
    a = ap.parse_args()
    a.out.write_text(page(a), encoding="utf-8")
    print(f"-> {a.out.relative_to(ROOT) if a.out.is_relative_to(ROOT) else a.out}")


if __name__ == "__main__":
    main()
