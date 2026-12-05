#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The English speaker's source (tools/tts_build.py): every pair of 40 English phonemes (and silence) said by Kokoro
(hexgrad/Kokoro-82M, Apache-2.0; the voice server's English engine) in a carrier, 'ə A B ə', the vowels stressed, given
as phonemes, so it says exactly them. Each phoneme's onset from Kokoro's own predicted durations (25 ms steps; a
vowel's stress mark counted as the vowel's), moved SHIFT earlier: its audio leads those durations by that much
(measured over the corpus: 71..92 ms). Each carrier a WAV and a JSON: its pair and phonemes, the onsets ('p@seconds',
a diphthong two of them, as tts_build.py reads), the phonemes as given and their durations.
  uv run --python 3.12 --with kokoro --with soundfile tools/tts_corpus.py OUTDIR [VOICE]     (am_michael)"""
import json
import os
import sys

PH = {"AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "W", "AY": "I", "B": "b", "CH": "ʧ", "D": "d", "DH": "ð",
      "EH": "ɛ", "ER": "ɜɹ", "EY": "A", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "i", "JH": "ʤ", "K": "k",
      "L": "l", "M": "m", "N": "n", "NG": "ŋ", "OW": "O", "OY": "Y", "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ",
      "T": "t", "TH": "θ", "UH": "ʊ", "UW": "u", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ", "AX": "ə"}
DIPH = {"AW", "AY", "EY", "OW", "OY"}          # two onset marks each (tts_build.py skips the second)
VOW = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
SR = 24000
STEP = 600                                     # samples a duration unit
SHIFT = 0.08


def carriers():
    out = []
    for a in PH:
        out += [("_", a, ["", a, "AX"]), (a, "_", ["AX", a, ""])] + [(a, b, ["AX", a, b, "AX"]) for b in PH]
    return out


def main():
    import numpy as np
    import soundfile as sf
    import torch
    from kokoro import KModel, KPipeline
    out = sys.argv[1]
    voice = sys.argv[2] if len(sys.argv) > 2 else "am_michael"
    os.makedirs(out, exist_ok=True)
    m = KModel().eval()
    pack = KPipeline(lang_code="a", model=False).load_voice(voice)
    for i, (a, b, seq) in enumerate(carriers()):
        stem = f"{out}/c{i:04d}"
        if os.path.exists(stem + ".json"):
            continue
        ph = [p for p in seq if p]
        toks, own = [], []                     # the characters, and the phoneme each belongs to
        for j, p in enumerate(ph):
            for c in ("ˈ" if p in VOW else "") + PH[p]:
                toks.append(c); own.append(j)
        ps = "".join(toks)
        with torch.no_grad():
            o = m(ps, pack[len(ps) - 1], 1.0, return_output=True)
        d = o.pred_dur.numpy()                 # d[0] the start's, d[-1] the end's
        t = np.concatenate([[0], np.cumsum(d)]) * STEP / SR
        on = {}
        for k, j in enumerate(own):
            on.setdefault(j, t[k + 1] - SHIFT)
        marks = []
        for j, p in enumerate(ph):
            marks += [f"{p}@{on[j]:.4f}"] * (2 if p in DIPH else 1)
        sf.write(stem + ".wav", (o.audio.numpy() * 32767).clip(-32768, 32767).astype(np.int16), SR)
        json.dump({"items": [[a, b, seq]], "marks": marks, "ps": ps, "dur": d.tolist()}, open(stem + ".json", "w"))


if __name__ == "__main__":
    main()
