#!/usr/bin/env python3
"""phone-moe in the browser: buttons for every step, a live log, and the dashboard.

    ./phone-moe ui               # then open http://127.0.0.1:8765 (opened for you)

Listens on 127.0.0.1 only (this laptop). Each button runs the same ./phone-moe command you
could type, so the results are the same either way. One job at a time: two model runs on
one phone can use up its RAM and make it power off.
Python standard library only.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
from argparse import Namespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
import dashboard  # noqa: E402

PDIR = os.environ.get("PDIR", "/data/local/tmp/bmoe")
JOBS = {  # kind -> (needs a model on the phone, takes a cache size, rough minutes)
    "download": (False, False, 15), "setup": (False, False, 2), "push": (False, False, 4), "check": (True, False, 2),
    "bench": (True, True, 25), "predict": (True, True, 10), "quality": (True, True, 90),
}
job = {"proc": None, "kind": None, "model": None, "log": None, "started": 0, "ended": 0, "code": None}
lock = threading.Lock()
cache = {"t": 0, "v": None}


def adb(*args, timeout=8):
    try:
        r = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)
        return r.stdout.replace("\r", "")
    except (OSError, subprocess.TimeoutExpired):
        return ""


plock = threading.Lock()


def phone_state():
    """Last known phone facts. A background thread refreshes them; reading the phone takes
    several seconds (dumpsys meminfo is slow), so page polls never wait on adb."""
    return cache["v"] or {"connected": False, "loading": True}


def refresh_loop():
    while True:
        try:
            read_phone()
        except Exception as ex:  # keep the thread alive whatever adb does
            print("phone refresh failed:", ex)
        for _ in range(10):      # every ~5 s, sooner after a job starts or stops
            if cache["t"] == 0:
                break
            time.sleep(0.5)


def read_phone():
    with plock:
        return _read_phone()


def _read_phone():
    up = adb("get-state", timeout=3).strip() == "device"
    v = {"connected": up}
    if up:
        v["soc"] = adb("shell", "getprop", "ro.board.platform").strip()
        v["android"] = adb("shell", "getprop", "ro.build.version.release").strip()
        m = re.search(r"Free RAM:\s+([\d,]+)K", adb("shell", "dumpsys", "meminfo", timeout=20))
        v["free_ram_mib"] = int(m[1].replace(",", "")) // 1024 if m else None
        df = adb("shell", f"df -k {PDIR}").splitlines()
        v["free_storage_mib"] = int(df[1].split()[3]) // 1024 if len(df) > 1 else None
        sizes = [l.split(None, 1) for l in adb("shell", f"stat -c '%s %n' {PDIR}/*.gguf 2>/dev/null").splitlines() if l.strip()]
        v["models"] = [Path(n).name for _, n in sorted(sizes, key=lambda x: -int(x[0]))]   # biggest first: the MoE
        v["model_sizes"] = {Path(n).name: int(z) for z, n in sizes}
        v["engine"] = bool(adb("shell", f"ls {PDIR}/bmoe-cli 2>/dev/null").strip())
        v["engine_running"] = bool(adb("shell", "pidof bmoe-cli").strip())
        if v["free_storage_mib"] is None or not v["soc"]:
            # The phone answered once and then dropped off USB mid-read: keep the last full
            # reading instead of reporting "no engine, no models", and say the cable is unsteady.
            prev = dict(cache["v"] or {})
            v = {**prev, "connected": True, "usb_unstable": True} if prev.get("free_storage_mib") is not None else {"connected": False, "usb_unstable": True}
    cache.update(t=time.time(), v=v)
    return v


def progress(text):
    """What the running job has done, from its log (and the phone for long quality runs)."""
    steps = re.findall(r"^\[(\d+)/(\d+)\] (\S+)", text, re.M)
    if steps:
        i, n, tag = steps[-1]
        return f"run {i} of {n}: {tag.replace('__', ' · ')}"
    m = re.findall(r"running on the phone: (\S+out\.txt)", text)
    if m:
        n = adb("shell", f"grep -c ppl- {m[-1]} 2>/dev/null").strip()
        return f"{n or 0} prompts scored so far" if "mcq_" in m[-1] else f"perplexity: {n or 0} lines so far"
    return ""


def status():
    with lock:
        p = job["proc"]
        running = p is not None and p.poll() is None
        if p is not None and not running and job["code"] is None:
            job["code"], job["ended"] = p.returncode, time.time()
        text = job["log"].read_text(errors="replace") if job["log"] and job["log"].exists() else ""
        j = {"running": running, "kind": job["kind"], "model": job["model"], "code": job["code"],
             "elapsed": int((time.time() if running else job["ended"] or time.time()) - job["started"]) if job["started"] else 0,
             "log": "\n".join(text.splitlines()[-40:]),
             "progress": progress(text) if running else "",
             "estimate_min": JOBS.get(job["kind"], (0, 0, 0))[2]}
    laptop = [{"path": str(p.relative_to(ROOT)), "size": p.stat().st_size} for p in sorted((ROOT / "models").glob("*.gguf"))]
    has_results = any((ROOT / "results").glob("check_*")) or any((ROOT / "results").glob("bench_*"))
    return {"phone": phone_state(), "job": j, "laptop_models": laptop, "has_results": has_results,
            "jobs": {k: v[2] for k, v in JOBS.items()}}


def start(kind, model, cache_mib):
    if kind not in JOBS:
        return 400, "unknown job"
    with lock:
        if job["proc"] is not None and job["proc"].poll() is None:
            return 409, f"{job['kind']} is still running"
    ph = read_phone() if kind != "download" else {"connected": True}
    if not ph["connected"]:
        return 409, "phone not connected"
    if kind != "download" and adb("shell", "pidof bmoe-cli").strip():
        return 409, "a model is already running on the phone (close the app, or wait)"
    args = ["./phone-moe", kind]
    needs_model, takes_cache, _ = JOBS[kind]
    if kind == "download":
        repo, _, path = (model or "").partition("::")
        if not REPO_ID.match(repo) or ".." in repo or not path.endswith(".gguf") or ".." in path:
            return 400, "pick a repo and a .gguf file first"
        args += [repo, path]
    elif kind == "push":
        laptop = {str(p.relative_to(ROOT)) for p in (ROOT / "models").glob("*.gguf")}
        if model not in laptop:
            return 400, "pick a model file from models/"
        args.append(model)
    elif needs_model:
        if not ph.get("models"):
            return 409, "could not read the phone's models: is the USB cable steady? try again"
        if model not in ph["models"]:
            return 400, "pick a model that is on the phone"
        args.append(model)
        if takes_cache:
            if not re.fullmatch(r"\d{2,5}", str(cache_mib or "")):
                return 400, "cache size in MiB, e.g. 1500"
            args.append(str(cache_mib))
    logs = ROOT / "results" / "ui_logs"          # under ROOT at call time (the tests point ROOT elsewhere)
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / f"{time.strftime('%Y%m%d_%H%M%S')}_{kind}.log"
    f = open(log, "w")
    f.write("$ " + " ".join(args) + "\n\n")
    f.flush()
    p = launch(args, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         start_new_session=True, env={**os.environ, "PDIR": PDIR})
    with lock:
        job.update(proc=p, kind=kind, model=model, log=log, started=time.time(), ended=0, code=None)
    cache["t"] = 0
    return 200, "started"


def stop(on_phone):
    with lock:
        p = job["proc"]
        if p is not None and p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
    if on_phone:
        adb("shell", "pkill -x bmoe-cli")   # stops the model run; deletes nothing
    cache["t"] = 0
    return 200, "stopped"


REPO_ID = re.compile(r"^[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*$")


def hf_files(repo):
    if not REPO_ID.match(repo) or ".." in repo:
        return 400, {"error": "a repo id looks like owner/name"}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "hf_model.py"), "list", repo], capture_output=True,
                       text=True, timeout=40, env={**os.environ, "JSON": "1"})
    if r.returncode:
        return 400, {"error": (r.stderr or r.stdout).strip()[-300:]}
    files = json.loads(r.stdout)
    import shutil
    laptop_free = shutil.disk_usage(ROOT).free
    phone_free = (phone_state().get("free_storage_mib") or 0) * 2**20
    for f in files:
        f["fits_laptop"] = f["size"] + 2**30 <= laptop_free
        f["fits_phone"] = f["size"] + 300 * 2**20 <= phone_free if phone_free else None
        f["on_laptop"] = (ROOT / "models" / Path(f["path"]).name).exists()
    return 200, {"files": files, "laptop_free": laptop_free, "phone_free": phone_free}


def quality_runs():
    out = []
    for kind in ("mcq", "ppl"):
        for d in list((ROOT / "results").glob(f"{kind}_*")) + list((ROOT / "results" / "experiments").glob(f"{kind}_*")):
            if (d / "out.txt").exists():
                m = d / "model.txt"
                out.append({"kind": kind, "path": str(d.relative_to(ROOT / "results")),
                            "label": (m.read_text().strip() + " · " if m.exists() else "") + d.name})
    return sorted(out, key=lambda x: x["path"].split("_")[-2:], reverse=True)


def results_dir(rel):
    """A folder under results/ named by the page; anything else is refused."""
    if not rel:
        return None
    d = (ROOT / "results" / rel).resolve()
    return d if d.is_dir() and d.is_relative_to((ROOT / "results").resolve()) else None


def export_zip(q):
    """The dashboard plus the raw files behind it, with the phone's serial number and this
    laptop's home folder taken out of every text file."""
    import io
    import zipfile
    a = dash_args(q)
    picked = [a.check or dashboard.newest("check_*"), a.bench or dashboard.newest("bench_*", "run_*"),
              a.predict or dashboard.newest("predict_*"), a.mcq or dashboard.newest("mcq_*"), a.mcq_base,
              a.ppl or dashboard.newest("ppl_*"), a.ppl_base]
    serial = adb("get-serialno", timeout=3).strip()
    secrets = [x for x in (serial, str(Path.home()), os.environ.get("USER", "")) if len(x) >= 4]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("phone-moe/dashboard.html", dashboard.page(a))
        for d in {Path(x) for x in picked if x}:
            for f in sorted(d.rglob("*")):
                if not f.is_file() or f.stat().st_size > 50 * 2**20:
                    continue
                data = f.read_bytes()
                if f.suffix in (".txt", ".log", ".md", ".csv", ".json", ".sh", ".env", ""):
                    t = data.decode("utf-8", "replace")
                    for x in secrets:
                        t = t.replace(x, "<removed>")
                    data = t.encode()
                z.writestr(f"phone-moe/{d.name}/{f.relative_to(d)}", data)
    return buf.getvalue()


def dash_args(q):
    g = lambda k: results_dir(q.get(k, [""])[0])
    return Namespace(check=None, bench=None, predict=None, mcq=g("mcq"), mcq_base=g("mcq_base"),
                     ppl=g("ppl"), ppl_base=g("ppl_base"), embed=q.get("embed", [""])[0] == "1")


launch = subprocess.Popen   # starts a job; the tests swap it for a harmless one
PAGE = Path(__file__).parent / "ui_page.html"
LOGO = Path(__file__).parent / "logo.svg"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html")
        elif u.path in ("/logo.svg", "/favicon.ico"):
            self.send(200, LOGO.read_bytes(), "image/svg+xml")
        elif u.path == "/api/status":
            self.send(200, json.dumps(status()))
        elif u.path == "/api/hf":
            code, body = hf_files(q.get("repo", [""])[0].strip())
            self.send(code, json.dumps(body))
        elif u.path == "/api/runs":
            self.send(200, json.dumps(quality_runs()))
        elif u.path == "/dashboard":
            self.send(200, dashboard.page(dash_args(q)), "text/html")
        elif u.path == "/export.zip":
            data = export_zip(q)
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="phone-moe_{time.strftime("%Y%m%d_%H%M")}.zip"')
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
            return self.send(403, '{"error":"other origin"}')   # only this page may start jobs
        n = int(self.headers.get("Content-Length") or 0)
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self.send(400, '{"error":"bad json"}')
        if self.path == "/api/run":
            code, msg = start(d.get("kind"), d.get("model"), d.get("cache"))
        elif self.path == "/api/stop":
            code, msg = stop(bool(d.get("on_phone")))
        else:
            code, msg = 404, "not found"
        self.send(code, json.dumps({"ok": code == 200, "message": msg}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    threading.Thread(target=refresh_loop, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"phone-moe UI: http://127.0.0.1:{a.port}   (Ctrl+C to stop; a run on the phone keeps going)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
