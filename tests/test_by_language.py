"""Speed per answer language."""
import csv
import io
from contextlib import redirect_stdout
import shutil
import tempfile
import unittest
from pathlib import Path

from helpers import SPEED_A

import by_language


class TestByLanguage(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        shutil.copy(SPEED_A / "results.csv", self.d / "results.csv")

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_language_of_prompt_names(self):
        cases = {"px_monsoon_en": "en", "px_budget_hi": "hi", "px_exam_hg": "hg", "en_fridge": "en",
                 "hi_monsoon": "hi", "hinglish_budget": "hg", "code_palindrome": "code", "sky": "other"}
        for p, l in cases.items():
            self.assertEqual(by_language.lang(p), l, p)

    def test_table_uses_totals_not_averages(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(by_language.main([str(self.d)]), 0)
        text = (self.d / "by_language.md").read_text()
        rows = list(csv.DictReader(open(self.d / "results.csv")))
        en = [r for r in rows if by_language.lang(r["prompt"]) == "en"]
        tok = sum(float(r["n_gen"]) for r in en)
        sec = sum(float(r["n_gen"]) * float(r["s_per_tok"]) for r in en)
        self.assertIn(f"| English | {len(en)} | {tok / sec:.2f} |", text)

    def test_hindi_reads_faster_in_tokens_than_in_words(self):
        with redirect_stdout(io.StringIO()):
            by_language.main([str(self.d)])
        line = next(l for l in (self.d / "by_language.md").read_text().splitlines() if l.startswith("| Hindi"))
        cells = [c.strip() for c in line.strip("|").split("|")]
        tok_s, words_s, tok_word = float(cells[2]), float(cells[3]), float(cells[4])
        self.assertGreater(tok_word, 2.0)
        self.assertGreater(tok_s, words_s)

    def test_missing_folder_argument(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(by_language.main([]), 1)


if __name__ == "__main__":
    unittest.main()
