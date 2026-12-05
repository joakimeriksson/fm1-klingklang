#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The VOCODER's English speaker (modules/vocoder/vc_tts.h) from Kokoro's diphone corpus (tools/tts_corpus.py):
  - each of the 40 phonemes: its length (stressed) and three targets (its start, middle and end, LPC frames, the
    median over every context)
  - the pairs (diphones) that cover 90 % of running English (wordfreq's commonest words, inside them and across the
    joins between them), each only its join: three frames either side of the boundary; and every pair with silence
  - the frames 7 bytes each, as tools/lpc_encode.py's, with tables trained on them; 11.6 ms a frame (128 samples
    at 11.025 kHz)
  - the code of a phrase's text: '~' first, then a character a phoneme (VC_TTS_CODE), a vowel's stress after it
    ('1' primary, '2' secondary, none: unstressed), ' ' between words, ',' a pause; tools/tts_text.py writes it
The engine joins them (vc_engine.c vc_load_tts): a known pair's join as it was said, the rest blended between the
two sounds' targets, each sound as long as its stress and place say. Measured with a speech recogniser on 44
sentences (Whisper), through the engine's LPC: 77 % of the words, against 53 % for the same table from CHIMERA's
voice and 1 % for the phoneme speaker before it.
  uv run --with numpy --with scipy --with wordfreq --with cmudict tools/tts_build.py CORPUS modules/vocoder/vc_tts.h"""
import collections
import glob
import json
import math
import os
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lpc_encode as L
from tts_corpus import PH, DIPH

FS = 11025
HOP = 128
L.FRAME, L.WIN = HOP, 256
J = 3                                           # frames kept either side of a pair's boundary
COVER = 0.90
ORDER = list(PH)                                # the phoneme indices; silence is len(ORDER)
VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW", "AX"}
CODE = {"AA": "A", "AE": "Q", "AH": "V", "AO": "O", "AW": "W", "AY": "Y", "EH": "E", "ER": "R", "EY": "J",
        "IH": "I", "IY": "L", "OW": "K", "OY": "X", "UH": "H", "UW": "U", "AX": "Z",
        "B": "b", "CH": "c", "D": "d", "DH": "q", "F": "f", "G": "g", "HH": "h", "JH": "j", "K": "k", "L": "l",
        "M": "m", "N": "n", "NG": "a", "P": "p", "R": "r", "S": "s", "SH": "x", "T": "t", "TH": "e", "V": "v",
        "W": "w", "Y": "y", "Z": "z", "ZH": "u"}


def segs_of(items, marks):
    t = [float(m.rsplit("@", 1)[1]) for m in marks]
    k = 0; out = []
    for _, _, seq in items:
        s = []
        for p in (p for p in seq if p):
            s.append([p, t[k]]); k += 2 if p in DIPH else 1
        out.append(s)
    return out


def analyse(corpus):
    data = []
    for js in sorted(glob.glob(os.path.join(corpus, "*.json"))):
        j = json.load(open(js))
        sr, x = wavfile.read(js[:-5] + ".wav")
        x = resample_poly(x.astype(float) / 32768, FS, sr)
        fr = L.analyse(x)
        env = np.array([f[0] for f in fr])
        for (a, b, seq), s in zip(j["items"], segs_of(j["items"], j["marks"])):
            for i in range(len(s) - 1): s[i].append(s[i + 1][1])
            f0 = int(s[-1][1] * FS / HOP); pk = env[max(0, f0 - 40):f0 + 40].max() + 1e-12; e = f0 + 3
            while e < len(env) - 1 and e < f0 + 60 and env[e] > pk * 10 ** (-35 / 20): e += 1
            s[-1].append(e * HOP / FS)
            data.append((a, b, s, fr))
    return data


def pairs(data):
    D = {}
    for a, b, s, fr in data:
        if a == "_":
            seg = s[0]; c0, c1, bound = seg[1] - 0.06, (seg[1] + seg[2]) / 2, seg[1]
        elif b == "_":
            seg = s[1]; c0, c1, bound = (seg[1] + seg[2]) / 2, seg[2] + 0.06, seg[2]
        else:
            sa, sb = s[1], s[2]; c0, c1, bound = (sa[1] + sa[2]) / 2, (sb[1] + sb[2]) / 2, sb[1]
        i0, i1 = max(0, int(round(c0 * FS / HOP))), min(len(fr), int(round(c1 * FS / HOP)))
        sp = int(round(bound * FS / HOP))
        D[(a, b)] = [fr[i] for i in range(max(i0, sp - J), sp)], [fr[i] for i in range(sp, min(i1, sp + J))]
    return D


def targets(data):
    acc = {}
    for a, b, s, fr in data:
        for p, t0, t1 in (s[1:-1] if len(s) > 2 else s):
            if t1 <= t0: continue
            d = acc.setdefault(p, {"dur": [], "t": [[], [], []]})
            d["dur"].append(t1 - t0)
            for q, rel in enumerate((0.2, 0.5, 0.8)):
                i = int(round((t0 + rel * (t1 - t0)) * FS / HOP))
                if 0 <= i < len(fr): d["t"][q].append(fr[i])
    T = {}
    for p, d in acc.items():
        tg = []
        for frs in d["t"]:
            k = np.array([f[3] for f in frs]); g = np.array([f[0] for f in frs])
            tg.append((float(np.exp(np.median(np.log(g + 1e-9)))), bool(np.mean([f[1] for f in frs]) > 0.5), 0.0,
                       np.median(k, axis=0)))
        T[p] = (float(np.median(d["dur"])), tg)
    return T


def keep(cmu):
    from wordfreq import top_n_list, word_frequency
    c = collections.Counter(); fin = collections.Counter(); ini = collections.Counter(); joins = 0.0
    for w in top_n_list("en", 30000):
        if w not in cmu: continue
        f = word_frequency(w, "en")
        ph = ["AX" if p == "AH0" else p.rstrip("012") for p in cmu[w][0]]
        for a, b in zip(ph, ph[1:]): c[(a, b)] += f
        fin[ph[-1]] += f; ini[ph[0]] += f; joins += f
    for a, fa in fin.items():
        for b, fb in ini.items(): c[(a, b)] += fa * fb / joins
    tot = sum(c.values()); acc = 0; out = set()
    for k, v in c.most_common():
        if acc / tot >= COVER: break
        out.add(k); acc += v
    return out | {("_", p) for p in PH} | {(p, "_") for p in PH}


def main():
    import cmudict
    corpus, out = sys.argv[1], sys.argv[2]
    data = analyse(corpus)
    D = pairs(data); T = targets(data); K = keep(cmudict.dict())
    idx = {p: i for i, p in enumerate(ORDER)}; idx["_"] = len(ORDER)
    kept = sorted((idx[a] * 41 + idx[b], (a, b)) for a, b in K if (a, b) in D)
    frames = []
    for _, k in kept: frames += D[k][0] + D[k][1]
    tg = [f for p in ORDER for f in T[p][1]]
    # the loudness over both, as one scale: its top the 99th percentile (the odd loudest frame not setting it)
    top = float(np.percentile([f[0] for f in frames + tg], 99))
    scaled = [(min(f[0] / top, 1.0), f[1], f[2], f[3]) for f in frames + tg]
    L.train(scaled)
    blob = L.encode(scaled)
    fb, tb = blob[:7 * len(frames)], blob[7 * len(frames):]
    print(f"{len(kept)} pairs, {len(frames)} frames ({len(fb)} bytes), {len(ORDER)} phonemes", file=sys.stderr)
    with open(out, "w") as f:
        f.write(f"""/* SPDX-License-Identifier: GPL-3.0-only */
/* The VOCODER's English speaker: made by tools/tts_build.py from Kokoro's am_michael (tools/tts_corpus.py); do not edit.
 * The phonemes (VC_TTS_CODE, a character each), their stressed lengths (ms / 2) and three targets each (start,
 * middle, end); the pairs kept (key: first * 41 + second, 40 silence, sorted) with their frames from VC_TTS_AT: n_left
 * before the boundary, n_right after it. Frames: seven bytes as vc_lpc.h's, {HOP} samples at {FS} Hz. */
#ifndef VC_TTS_H
#define VC_TTS_H
#include <stdint.h>

#define VC_TTS_N {len(ORDER)}                         /* phonemes; VC_TTS_N is silence */
#define VC_TTS_HOP {HOP}
#define VC_TTS_J {J}
#define VC_TTS_NP {len(kept)}
static const char VC_TTS_CODE[VC_TTS_N + 1] = "{''.join(CODE[p] for p in ORDER)}";
static const uint8_t VC_TTS_VOWEL[VC_TTS_N] = {{{", ".join("1" if p in VOWELS else "0" for p in ORDER)}}};
static const uint8_t VC_TTS_DUR[VC_TTS_N] = {{{", ".join(str(min(255, round(T[p][0] * 500))) for p in ORDER)}}};   /* ms / 2 */
#define VC_TTS_AX {ORDER.index("AX")}                         /* the schwa: unstressed as it is */
""")
        for i in range(10):
            f.write(f"static const int16_t VC_TTS_K{i}[{2 ** L.KBITS[i]}] = {{" +
                    ", ".join(str(int(round(L.k_level(i, q) * 32767))) for q in range(2 ** L.KBITS[i])) + "};\n")
        f.write("static const int16_t *const VC_TTS_KT[10] = {" + ", ".join(f"VC_TTS_K{i}" for i in range(10)) + "};\n")
        f.write("static const uint16_t VC_TTS_KEY[VC_TTS_NP] = {" + ", ".join(str(k) for k, _ in kept) + "};\n")
        at = 0; ats = []; ns = []
        for _, k in kept:
            ats.append(at); ns.append(len(D[k][0]) << 4 | len(D[k][1])); at += len(D[k][0]) + len(D[k][1])
        f.write("static const uint16_t VC_TTS_AT[VC_TTS_NP] = {" + ", ".join(map(str, ats)) + "};\n")
        f.write("static const uint8_t VC_TTS_LR[VC_TTS_NP] = {" + ", ".join(map(str, ns)) + "};   /* n_left << 4 | n_right */\n")
        f.write(f"static const uint8_t VC_TTS_TGT[VC_TTS_N * 3 * 7] = {{\n{L.c_bytes(tb)}\n}};\n")
        f.write(f"static const uint8_t VC_TTS_FR[{len(fb)}] = {{\n{L.c_bytes(fb)}\n}};\n#endif\n")
    # the code, for tools/tts_text.py
    json.dump(CODE, open(os.path.join(os.path.dirname(out), "..", "..", "tools", "tts_code.json"), "w"))


if __name__ == "__main__":
    main()
