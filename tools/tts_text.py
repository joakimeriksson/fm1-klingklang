#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""English text as the VOCODER's English speaker says it (vc_tts.h): '~', then a character a phoneme
(tools/tts_code.json, from tools/tts_build.py), a vowel's stress after it ('1', '2'; none: unstressed), ' ' between
words, ',' a pause. The words from CMUdict; one it lacks is an error (spell it as words it has).
  uv run --with cmudict tools/tts_text.py "Hello, can you hear me?"      -> ~hZl1K, kQ1n yU1 hI1r mL1"""
import json
import os
import re
import sys

CODE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tts_code.json")))
_cmu = None


def code(text):
    global _cmu
    if _cmu is None:
        import cmudict
        _cmu = cmudict.dict()
    out = []
    for tok in re.findall(r"[A-Za-z']+|[,;:.!?]", text):
        if tok in ",;:":
            out.append(","); continue
        if tok in ".!?":
            continue
        w = tok.lower()
        if w not in _cmu:
            raise SystemExit(f"tts_text: no {w!r} in CMUdict")
        word = ""
        for p in _cmu[w][0]:
            base = p.rstrip("012")
            if p == "AH0": base = "AX"
            word += CODE[base] + (p[-1] if p[-1] in "12" else "")
        out.append(word)
    s = "~"
    for x in out:
        s += x if x == "," or s.endswith((",", "~")) else " " + x
    return s


if __name__ == "__main__":
    for t in sys.argv[1:]:
        print(code(t))
