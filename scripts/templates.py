#!/usr/bin/env python3
"""Chat turn formats, written by hand so the answer starts with thinking switched off.

    python3 scripts/templates.py FAMILY < question.txt > prompt.txt
    python3 scripts/templates.py --family-of lfm2moe            # -> lfm

Why by hand: the multiple-choice test needs the answer pre-filled up to "(" so the very
next token is the letter, and LFM2.5's template has no switch to turn thinking off (the
engine version used here then thinks for minutes). For families not listed, the benchmark
sends the raw question with bmoe-cli --chatml (the engine's own template, thinking off) and
the multiple-choice test is skipped; perplexity needs no template at all.
"""
import sys

FORMATS = {
    # LFM2 / LFM2.5: ChatML with an empty think block already in place.
    "lfm":   "<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n",
    # Qwen3 MoE: ChatML; an empty think block is how Qwen3 itself turns thinking off.
    "qwen3": "<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
    # Qwen1.5/2 MoE: plain ChatML.
    "chatml": "<|im_start|>user\n{q}<|im_end|>\n<|im_start|>assistant\n",
    # Gemma MoE.
    "gemma": "<start_of_turn>user\n{q}<end_of_turn>\n<start_of_turn>model\n",
    # OLMoE-Instruct (Tulu format).
    "olmoe": "<|user|>\n{q}\n<|assistant|>\n",
}


def family_of(arch):
    a = arch.lower()
    if a.startswith("lfm2"):
        return "lfm"
    if a.startswith("qwen3"):
        return "qwen3"
    if a.startswith("qwen"):
        return "chatml"
    if a.startswith("gemma"):
        return "gemma"
    if a.startswith("olmoe"):
        return "olmoe"
    return "engine"   # unknown family: let bmoe-cli --chatml apply the model's own template


def wrap(family, question, prefill=""):
    if family not in FORMATS:
        raise KeyError(f"no hand-written format for '{family}'")
    return FORMATS[family].format(q=question) + prefill


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--family-of":
        print(family_of(sys.argv[2]))
    elif len(sys.argv) == 2:
        q = sys.stdin.read()
        sys.stdout.write(q if sys.argv[1] == "engine" else wrap(sys.argv[1], q))
    else:
        print(__doc__)
        sys.exit(1)
