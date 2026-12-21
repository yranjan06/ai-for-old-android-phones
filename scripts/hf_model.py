#!/usr/bin/env python3
"""List and download GGUF files from a Hugging Face model repo, checking the sha256.

    python3 scripts/hf_model.py list LiquidAI/LFM2.5-8B-A1B-GGUF
    python3 scripts/hf_model.py get  LiquidAI/LFM2.5-8B-A1B-GGUF LFM2.5-8B-A1B-Q4_0.gguf

Files go to models/ (a .part file while downloading; an interrupted download resumes).
Hugging Face publishes each large file's sha256 (the LFS object id); the finished file is
checked against it. Public repos only, no token. Standard library only.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
UA = {"User-Agent": "phone-moe"}
REPO = re.compile(r"^[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*$")   # owner/name; no "..", no leading dot


def repo_files(repo):
    if not REPO.match(repo) or ".." in repo:
        sys.exit(f"[STOP] not a repo id: {repo!r} (expected owner/name)")
    url = f"https://huggingface.co/api/models/{repo}/tree/main?recursive=1"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            items = json.load(r)
    except Exception as ex:
        sys.exit(f"[STOP] could not list {repo}: {ex}")
    out = []
    for it in items:
        p = it.get("path", "")
        if it.get("type") == "file" and p.endswith(".gguf"):
            lfs = it.get("lfs") or {}
            out.append({"path": p, "size": lfs.get("size") or it.get("size", 0), "sha256": lfs.get("oid", "")})
    return sorted(out, key=lambda x: x["size"])


def cmd_list(repo):
    files = repo_files(repo)
    print(json.dumps(files) if os.environ.get("JSON") else
          "\n".join(f"{f['size'] / 2**30:7.2f} GiB  {f['path']}" for f in files) or "no .gguf files")


def cmd_get(repo, path):
    f = next((x for x in repo_files(repo) if x["path"] == path), None)
    if not f:
        sys.exit(f"[STOP] {path} is not a .gguf file in {repo}")
    MODELS.mkdir(exist_ok=True)
    dest = MODELS / Path(path).name
    if dest.exists():
        sys.exit(f"[STOP] models/{dest.name} already exists")
    free = shutil.disk_usage(MODELS).free
    if free < f["size"] + 2**30:
        sys.exit(f"[STOP] laptop has {free / 2**30:.1f} GiB free, the file needs {f['size'] / 2**30:.1f} GiB + 1 GiB room")
    part = dest.with_suffix(".gguf.part")
    have = part.stat().st_size if part.exists() else 0
    url = f"https://huggingface.co/{repo}/resolve/main/{urllib.parse.quote(path)}"
    req = urllib.request.Request(url, headers={**UA, **({"Range": f"bytes={have}-"} if have else {})})
    print(f"downloading {path} ({f['size'] / 2**30:.2f} GiB) from {repo}" + (f", resuming at {have / 2**30:.2f} GiB" if have else ""), flush=True)
    t0, last = time.time(), 0
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as out:
        if have and r.status != 206:
            have = 0
        done = have
        while chunk := r.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            if time.time() - last > 2:
                last = time.time()
                rate = (done - have) / max(last - t0, 1e-6)
                print(f"  {100 * done / f['size']:5.1f}%  {done / 2**30:.2f} of {f['size'] / 2**30:.2f} GiB  "
                      f"{rate / 2**20:.1f} MiB/s  ~{(f['size'] - done) / max(rate, 1) / 60:.0f} min left", flush=True)
    print("checking sha256 …", flush=True)
    h = hashlib.sha256()
    with open(part, "rb") as fh:
        while b := fh.read(1 << 24):
            h.update(b)
    if f["sha256"] and h.hexdigest() != f["sha256"]:
        sys.exit(f"[STOP] sha256 mismatch: got {h.hexdigest()}, Hugging Face says {f['sha256']}. Kept as {part.name}")
    part.rename(dest)
    (dest.parent / (dest.name + ".sha256")).write_text(f"{h.hexdigest()}  {dest.name}\n")
    print(f"done: models/{dest.name}, sha256 {'matches Hugging Face' if f['sha256'] else 'written (none published)'}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "list":
        cmd_list(a[1])
    elif len(a) == 3 and a[0] == "get":
        cmd_get(a[1], a[2])
    else:
        print(__doc__)
        sys.exit(1)
