"""The cache-size predictor, checked against real phone runs it never saw."""
import re
import subprocess
import sys
import unittest

from helpers import Q4_EXPERT_MIB, ROOT, TRACE_DIR

import predict


def run(lang, caches, extra=()):
    tag = f"stream1500__px_monsoon_{lang}__r1"
    r = subprocess.run([sys.executable, str(ROOT / "analysis" / "predict.py"),
                        "--trace", str(TRACE_DIR / "trace" / f"{tag}.csv"), "--log", str(TRACE_DIR / "logs" / f"{tag}.log"),
                        "--expert-mib", str(Q4_EXPERT_MIB), "--token-mib", "519", "--cache-mb", caches, *extra],
                       capture_output=True, text=True, check=True)
    rows = {int(m[1]): (float(m[2]), float(m[3]), m[4]) for m in
            re.finditer(r"^\| (\d+) \| \d+ \| ([\d.]+) \| \d+ \| ([\d.]+) \| (\S+) \|$", r.stdout, re.M)}
    return r.stdout, rows


class TestPredict(unittest.TestCase):
    def test_reproduces_the_run_it_came_from(self):
        out, _ = run("en", "1500")
        m = re.search(r"\(([+-]\d+)% vs measured\)", out)
        self.assertLessEqual(abs(int(m[1])), 3)

    def test_predicts_other_cache_sizes_measured_on_the_phone(self):
        # Phase 1 medians over 5 prompts: 1000 MiB 0.69 tok/s, no cache 0.39 tok/s (results/phase1/summary.md).
        _, rows = run("en", "0,1000")
        self.assertAlmostEqual(rows[1000][1], 0.69, delta=0.69 * 0.10)
        self.assertAlmostEqual(rows[0][1], 0.39, delta=0.39 * 0.20)

    def test_more_cache_never_predicts_slower_or_fewer_hits(self):
        _, rows = run("hi", "250,500,1000,1500,2000,3000")
        sizes = sorted(rows)
        for a, b in zip(sizes, sizes[1:]):
            self.assertLessEqual(rows[a][0], rows[b][0])
            self.assertLessEqual(rows[a][1], rows[b][1])

    def test_fits_column(self):
        _, rows = run("en", "1000,2500", ["--free-mib", "3000", "--fixed-mib", "700"])
        self.assertEqual(rows[1000][2], "yes")     # 1000 + 700 + 500 <= 3000
        self.assertEqual(rows[2500][2], "no")

    def test_read_log_rejects_a_log_without_streaming(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
            f.write("generation: 10 tokens, 0.1 s/token (10.0 tok/s)\n")
        with self.assertRaises(SystemExit):
            predict.read_log(f.name)


if __name__ == "__main__":
    unittest.main()
