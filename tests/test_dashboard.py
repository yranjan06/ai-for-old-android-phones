"""The HTML dashboard: renders real runs, compares two models, has empty states."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

from helpers import MCQ_A, MCQ_Q4, PPL_A, PPL_Q4, Q4_EXPERT_MIB, ROOT, SPEED_A, TRACE_DIR

import dashboard


def args(**kw):
    base = dict(check=None, bench=None, predict=None, mcq=None, mcq_base=None, ppl=None, ppl_base=None, embed=False)
    return Namespace(**{**base, **kw})


class TestDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A prediction folder made the way phone-moe makes one.
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pred = cls.tmp / "predict_x"
        cls.pred.mkdir()
        parts = ["# Predicted speed"]
        for lang in ("en", "hi"):
            tag = f"stream1500__px_monsoon_{lang}__r1"
            r = subprocess.run([sys.executable, str(ROOT / "analysis" / "predict.py"), "--trace", str(TRACE_DIR / "trace" / f"{tag}.csv"),
                                "--log", str(TRACE_DIR / "logs" / f"{tag}.log"), "--expert-mib", str(Q4_EXPERT_MIB), "--token-mib", "519",
                                "--cache-mb", "500,1000,1500,2500", "--free-mib", "3000", "--fixed-mib", "700"],
                               capture_output=True, text=True, check=True)
            parts += [f"## px_monsoon_{lang}__r1", "", r.stdout]
        (cls.pred / "predict.md").write_text("\n".join(parts))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_full_page_from_real_runs(self):
        html = dashboard.page(args(bench=SPEED_A, predict=self.pred, mcq=MCQ_A, mcq_base=MCQ_Q4, ppl=PPL_A, ppl_base=PPL_Q4))
        for section in ("Speed by answer language", "Where the time goes", "Cache size → speed", "Quality", "Runs"):
            self.assertIn(section, html)
        self.assertGreaterEqual(html.count("<svg"), 5)          # 4 charts + the logo
        self.assertIn("28/40", html)                            # file A's multiple choice
        self.assertIn("(base 9/12)", html)                      # Hinglish on Q4_0
        self.assertIn("+6.7%", html)                            # Hinglish perplexity change, A vs Q4_0
        self.assertIn("free RAM ends here", html)               # 2500 MiB does not fit in 3000 MiB
        self.assertNotIn("Traceback", html)

    def test_embedded_page_has_no_title_of_its_own(self):
        html = dashboard.page(args(bench=SPEED_A, embed=True))
        self.assertNotIn("<h1>", html)
        self.assertIn("Speed by answer language", html)

    def test_empty_results_folder_shows_what_to_run(self):
        old = dashboard.RES
        dashboard.RES = self.tmp / "empty"
        dashboard.RES.mkdir(exist_ok=True)
        try:
            html = dashboard.page(args())
        finally:
            dashboard.RES = old
        for hint in ("./phone-moe check", "./phone-moe bench", "./phone-moe predict", "./phone-moe quality"):
            self.assertIn(hint, html)

    def test_text_is_escaped(self):
        d = self.tmp / "mcq_evil"
        shutil.copytree(MCQ_A, d)
        (d / "model.txt").write_text("<script>alert(1)</script>")
        html = dashboard.page(args(mcq=d))
        self.assertNotIn("<script>alert(1)", html)
        self.assertIn("&lt;script&gt;", html)

    def test_md_table(self):
        h, rows = dashboard.md_table(["x", "| a | b |", "|---|---|", "| 1 | 2 |", "| 3 | 4 |"])
        self.assertEqual(h, ["a", "b"])
        self.assertEqual(rows, [["1", "2"], ["3", "4"]])

    def test_predict_data(self):
        s = dashboard.predict_data(self.pred)
        self.assertEqual(set(s), {"px_monsoon_en__r1", "px_monsoon_hi__r1"})
        en = s["px_monsoon_en__r1"]
        self.assertEqual([p[0] for p in en["points"]], [500, 1000, 1500, 2500])
        self.assertEqual(en["points"][-1][2], "no")
        self.assertTrue(re.match(r"\d", str(en["measured"][1])))


if __name__ == "__main__":
    unittest.main()
