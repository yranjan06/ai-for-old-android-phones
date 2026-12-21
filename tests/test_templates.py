"""Prompt formats: the hand-written LFM format must stay byte-identical to the prompts the
phone actually ran, or new results would not be comparable with the committed ones."""
import json
import subprocess
import sys
import unittest

from helpers import MCQ_A, ROOT, SPEED_A

import templates


class TestTemplates(unittest.TestCase):
    def test_bench_prompts_match_what_the_phone_ran(self):
        wrapped = [p for p in (SPEED_A / "wrapped").glob("*.txt") if not p.name.startswith("run_")]
        self.assertEqual(len(wrapped), 5)
        for w in wrapped:
            q = (ROOT / "prompts" / w.name).read_text(encoding="utf-8")
            self.assertEqual(templates.wrap("lfm", q), w.read_text(encoding="utf-8"), w.name)

    def test_all_160_mcq_prompts_match(self):
        qs = [json.loads(l) for l in (ROOT / "eval" / "mcq.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        n = 0
        for q in qs:
            orig = list(q["choices"])
            for r in range(4):
                order = orig[r:] + orig[:r]
                opts = "\n".join(f"({'ABCD'[i]}) {q['choices'][o]}" for i, o in enumerate(order))
                text = templates.wrap("lfm", f"{q['q']}\n\n{opts}\n\nReply in the form (X), where X is the letter of the correct answer.", "(")
                self.assertEqual(text, (MCQ_A / "q" / f"{q['id']}_r{r}.txt").read_text(encoding="utf-8"))
                n += 1
        self.assertEqual(n, 160)

    def test_family_of(self):
        cases = {"lfm2moe": "lfm", "LFM2": "lfm", "qwen3moe": "qwen3", "qwen2moe": "chatml", "gemma3n": "gemma",
                 "olmoe": "olmoe", "deepseek2": "engine", "gpt-oss": "engine", "": "engine"}
        for arch, fam in cases.items():
            self.assertEqual(templates.family_of(arch), fam, arch)

    def test_every_format_keeps_the_question_and_ends_on_the_answer_turn(self):
        for fam in templates.FORMATS:
            t = templates.wrap(fam, "Q?", "(")
            self.assertIn("Q?", t)
            self.assertTrue(t.endswith("("), fam)

    def test_unknown_family_raises(self):
        with self.assertRaises(KeyError):
            templates.wrap("engine", "x")

    def test_cli_engine_passes_raw_text(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "templates.py"), "engine"], input="raw q\n",
                           capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout, "raw q\n")


if __name__ == "__main__":
    unittest.main()
