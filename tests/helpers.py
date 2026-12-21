"""Shared paths for the tests. Run everything with:  python3 -m unittest discover -s tests -v"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "results" / "experiments"
for sub in ("analysis", "scripts"):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

# Fixtures: real runs from the phone, committed in results/experiments/.
TRACE_DIR = EXP / "route_trace_monsoon_20261217_234846"      # Q4_0, 1500 MiB, routing traces
SPEED_A = EXP / "speed_e3k_A_20261222_000538"                 # low-bit file A, 5 prompts
MCQ_A = EXP / "mcq_rotated_e3k_A_20261222_002121"            # 160 rotated MCQ prompts on A
MCQ_Q4 = EXP / "mcq_rotated_20261218_003742"                  # the same on Q4_0
PPL_A = EXP / "ppl_e3k_A_20261218_211150"
PPL_Q4 = EXP / "ppl_q4_0_baseline_20261218_183313"
Q4_EXPERT_MIB = 4158 / (22 * 32)
