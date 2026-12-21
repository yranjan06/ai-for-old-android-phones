"""The shell side: syntax, help, and what bench.sh would run (dry run, no phone needed)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

SCRIPTS = [ROOT / "phone-moe", *sorted((ROOT / "scripts").glob("*.sh"))]


def dry_bench(**env):
    out = Path(tempfile.mkdtemp())
    e = {"PATH": "/usr/bin:/bin", "HOME": str(out), "DRY": "1", "RUNS": "1", "MODEL": "m.gguf",
         "PROMPTS": "px_monsoon_hi", "OUT_DIR": str(out / "run"), **env}
    r = subprocess.run(["bash", str(ROOT / "scripts" / "bench.sh")], env=e, capture_output=True, text=True, timeout=60)
    return r, out


class TestShell(unittest.TestCase):
    def test_syntax(self):
        for s in SCRIPTS:
            r = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{s.name}: {r.stderr}")

    def test_help_lists_every_command(self):
        r = subprocess.run([str(ROOT / "phone-moe"), "help"], capture_output=True, text=True, check=True)
        for c in ("setup", "models", "download", "push", "check", "bench", "predict", "quality", "compare", "report", "dashboard", "ui"):
            self.assertRegex(r.stdout, rf"phone-moe {c}\b")

    def test_dry_bench_uses_the_profile_settings(self):
        r, out = dry_bench(CONFIGS="stream1800", MASK="f0", THREADS="4")
        try:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("taskset f0", r.stdout)
            self.assertIn("--threads 4", r.stdout)
            self.assertIn("--cache-mb 1800", r.stdout)
            self.assertNotIn("--force-cache", r.stdout)
            wrapped = (out / "run" / "wrapped" / "px_monsoon_hi.txt").read_text(encoding="utf-8")
            self.assertTrue(wrapped.startswith("<|im_start|>user\n") and wrapped.endswith("<think>\n</think>\n"))
        finally:
            shutil.rmtree(out)

    def test_dry_bench_small_cache_forces_it(self):
        r, out = dry_bench(CONFIGS="stream800")
        shutil.rmtree(out)
        self.assertIn("--cache-mb 800 --force-cache", r.stdout)

    def test_dry_bench_engine_template_sends_raw_text_with_chatml(self):
        r, out = dry_bench(CONFIGS="stream1500", TEMPLATE="engine")
        try:
            self.assertIn("--chatml", r.stdout)
            raw = (out / "run" / "wrapped" / "px_monsoon_hi.txt").read_text(encoding="utf-8")
            self.assertEqual(raw, (ROOT / "prompts" / "px_monsoon_hi.txt").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(out)

    def test_dry_bench_rejects_unknown_config_and_template(self):
        r, out = dry_bench(CONFIGS="streamXL")
        shutil.rmtree(out)
        self.assertNotEqual(r.returncode, 0)
        r, out = dry_bench(CONFIGS="stream1500", TEMPLATE="nope")
        shutil.rmtree(out)
        self.assertNotEqual(r.returncode, 0)

    def test_mcq_refuses_unknown_family_before_creating_anything(self):
        before = set((ROOT / "results").iterdir())
        r = subprocess.run(["bash", str(ROOT / "scripts" / "eval_mcq.sh")], env={"PATH": "/usr/bin:/bin", "TEMPLATE": "engine"},
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(set((ROOT / "results").iterdir()), before)

    def test_page_script_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        html = (ROOT / "scripts" / "ui_page.html").read_text()
        js = re.search(r"<script>(.*)</script>", html, re.S)[1]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
