"""The browser UI end to end: a real HTTP server, a fake phone (adb is replaced), a fake job."""
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

from helpers import MCQ_A

import dashboard
import ui_server

SERIAL = "FAKESERIAL0042"


class FakePhone:
    def __init__(self):
        self.up, self.busy = True, False

    def __call__(self, *args, timeout=8):
        a = " ".join(args)
        if a == "get-state":
            return "device\n" if self.up else ""
        if a == "get-serialno":
            return SERIAL + "\n"
        if not self.up:
            return ""
        if "ro.board.platform" in a:
            return "mt6785\n"
        if "ro.build.version.release" in a:
            return "12\n"
        if "dumpsys meminfo" in a:
            return "Free RAM: 3,307,137K (1,008,765K cached pss)\n"
        if a.startswith("shell df -k"):
            return "Filesystem 1K-blocks Used Available Use% Mounted\n/dev/x 51091424 45139504 5852256 89% /data\n"
        if "stat -c" in a:
            return "219306944 /data/local/tmp/bmoe/small.gguf\n4158389600 /data/local/tmp/bmoe/big-moe.gguf\n"
        if "ls" in a and "bmoe-cli" in a:
            return "/data/local/tmp/bmoe/bmoe-cli\n"
        if "pidof bmoe-cli" in a:
            return "4242\n" if self.busy else ""
        return ""


class TestUiServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        (cls.root / "models").mkdir()
        (cls.root / "models" / "laptop-model.gguf").write_bytes(b"GGUF" + b"\0" * 100)
        res = cls.root / "results"
        (res / "bench_20991231_000000" / "logs").mkdir(parents=True)
        (res / "bench_20991231_000000" / "logs" / "a.log").write_text(f"device {SERIAL} home {Path.home()}/x\n")
        shutil.copytree(MCQ_A, res / "mcq_20991231_000000")
        cls.saved = (ui_server.ROOT, ui_server.adb, dashboard.RES, ui_server.launch)
        ui_server.ROOT, dashboard.RES = cls.root, res
        cls.phone = ui_server.adb = FakePhone()
        cls.launched = []
        real_popen = cls.saved[3]

        def fake_popen(args, **kw):           # every job becomes a harmless 'sleep'
            cls.launched.append(args)
            return real_popen(["sleep", "30"], **{k: v for k, v in kw.items() if k != "env"})
        ui_server.launch = fake_popen
        ui_server.read_phone()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), ui_server.H)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        ui_server.stop(False)
        cls.srv.shutdown()
        cls.srv.server_close()
        ui_server.ROOT, ui_server.adb, dashboard.RES, ui_server.launch = cls.saved
        shutil.rmtree(cls.root)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=10) as r:
            return r.status, r.headers.get("Content-Type"), r.read()

    def post(self, path, body, origin=None):
        h = {"Content-Type": "application/json"}
        if origin:
            h["Origin"] = origin
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), headers=h, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as ex:
            return ex.code, json.loads(ex.read())

    def setUp(self):
        ui_server.stop(False)
        self.phone.up, self.phone.busy = True, False
        ui_server.read_phone()

    # ------------------------------------------------------------- pages
    def test_page_logo_dashboard(self):
        code, ctype, body = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        for page in ("#/phone", "#/models", "#/run", "#/results"):
            self.assertIn(page.encode(), body)
        code, ctype, body = self.get("/logo.svg")
        self.assertIn("svg", ctype)
        self.assertTrue(body.startswith(b"<svg"))
        code, _, body = self.get("/dashboard?embed=1")
        self.assertEqual(code, 200)
        self.assertNotIn(b"<h1>", body)

    def test_status(self):
        _, _, body = self.get("/api/status")
        s = json.loads(body)
        p = s["phone"]
        self.assertTrue(p["connected"])
        self.assertEqual(p["models"], ["big-moe.gguf", "small.gguf"])        # biggest first
        self.assertEqual(p["model_sizes"]["big-moe.gguf"], 4158389600)
        self.assertEqual(p["free_ram_mib"], 3229)
        self.assertEqual(s["laptop_models"], [{"path": "models/laptop-model.gguf", "size": 104}])
        self.assertFalse(s["job"]["running"])

    def test_usb_drop_keeps_last_good_reading(self):
        self.phone.up = True
        ui_server.read_phone()
        real = self.phone.__call__
        self.phone.up = True
        calls = {"n": 0}

        def flaky(*a, timeout=8):              # answers get-state, then drops off mid-read
            calls["n"] += 1
            return real(*a, timeout=timeout) if a == ("get-state",) else ""
        ui_server.adb = flaky
        try:
            v = ui_server.read_phone()
        finally:
            ui_server.adb = self.phone
        self.assertTrue(v["usb_unstable"])
        self.assertEqual(v["models"], ["big-moe.gguf", "small.gguf"])

    # ------------------------------------------------------------- jobs
    def test_bad_requests(self):
        self.assertEqual(self.post("/api/run", {"kind": "rm -rf"})[0], 400)
        self.assertEqual(self.post("/api/run", {"kind": "check", "model": "not-there.gguf"})[0], 400)
        self.assertEqual(self.post("/api/run", {"kind": "bench", "model": "big-moe.gguf", "cache": "15; reboot"})[0], 400)
        self.assertEqual(self.post("/api/run", {"kind": "push", "model": "../../etc/passwd"})[0], 400)
        self.assertEqual(self.post("/api/run", {"kind": "download", "model": "bad repo::x.gguf"})[0], 400)
        self.assertEqual(self.post("/api/run", {"kind": "check", "model": "big-moe.gguf"}, origin="http://evil.example")[0], 403)

    def test_refuses_while_a_model_runs_on_the_phone(self):
        self.phone.busy = True
        code, d = self.post("/api/run", {"kind": "check", "model": "big-moe.gguf"})
        self.assertEqual(code, 409)
        self.assertIn("already running", d["message"])

    def test_refuses_without_phone(self):
        self.phone.up = False
        self.assertEqual(self.post("/api/run", {"kind": "check", "model": "big-moe.gguf"})[0], 409)

    def test_one_job_at_a_time_and_stop(self):
        n = len(self.launched)
        code, _ = self.post("/api/run", {"kind": "bench", "model": "big-moe.gguf", "cache": "1500"})
        self.assertEqual(code, 200)
        self.assertEqual(self.launched[n], ["./phone-moe", "bench", "big-moe.gguf", "1500"])
        code, d = self.post("/api/run", {"kind": "check", "model": "big-moe.gguf"})
        self.assertEqual(code, 409)
        self.assertIn("still running", d["message"])
        _, _, body = self.get("/api/status")
        self.assertTrue(json.loads(body)["job"]["running"])
        self.assertEqual(self.post("/api/stop", {"on_phone": False})[0], 200)
        time.sleep(0.3)
        _, _, body = self.get("/api/status")
        self.assertFalse(json.loads(body)["job"]["running"])

    def test_download_and_push_build_the_right_command(self):
        n = len(self.launched)
        self.assertEqual(self.post("/api/run", {"kind": "download", "model": "Owner/Repo-GGUF::sub/m.gguf"})[0], 200)
        self.assertEqual(self.launched[n], ["./phone-moe", "download", "Owner/Repo-GGUF", "sub/m.gguf"])
        ui_server.stop(False)
        time.sleep(0.2)
        self.assertEqual(self.post("/api/run", {"kind": "push", "model": "models/laptop-model.gguf"})[0], 200)
        self.assertEqual(self.launched[n + 1], ["./phone-moe", "push", "models/laptop-model.gguf"])

    # ------------------------------------------------------------- results
    def test_runs_list_and_no_path_escape(self):
        _, _, body = self.get("/api/runs")
        runs = json.loads(body)
        self.assertIn("mcq_20991231_000000", [r["path"] for r in runs])
        self.assertIsNone(ui_server.results_dir("../../etc"))
        self.assertIsNone(ui_server.results_dir("/etc"))
        self.assertIsNotNone(ui_server.results_dir("mcq_20991231_000000"))
        code, _, _ = self.get("/dashboard?mcq=../../../../etc")
        self.assertEqual(code, 200)

    def test_export_zip_has_no_personal_data(self):
        code, ctype, body = self.get("/export.zip")
        self.assertEqual(code, 200)
        self.assertIn("zip", ctype)
        z = zipfile.ZipFile(io.BytesIO(body))
        names = z.namelist()
        self.assertIn("phone-moe/dashboard.html", names)
        self.assertTrue(any(n.endswith("logs/a.log") for n in names))
        for n in names:
            text = z.read(n).decode("utf-8", "replace")
            self.assertNotIn(SERIAL, text, n)
            self.assertNotIn(str(Path.home()), text, n)

    def test_hf_rejects_bad_repo_without_network(self):
        try:
            self.get("/api/hf?repo=not%20a%20repo")
            self.fail("expected 400")
        except urllib.error.HTTPError as ex:
            self.assertEqual(ex.code, 400)


if __name__ == "__main__":
    unittest.main()
