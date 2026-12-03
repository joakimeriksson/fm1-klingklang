#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A WAV's peak and RMS (dBFS) per slice: tools/levels.py IN.wav [SLICE_S]"""
import array, math, sys, wave
w = wave.open(sys.argv[1]); sl = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
a = array.array("h", w.readframes(w.getnframes()))[0::2]
n = int(44100 * sl)
for i in range(0, len(a), n):
    seg = a[i:i + n]
    if not seg: break
    pk = max(abs(x) for x in seg); rms = math.sqrt(sum(x * x for x in seg) / len(seg))
    db = lambda v: 20 * math.log10(v / 32767) if v else -120
    print(f"{i / 44100:6.2f} s  peak {db(pk):6.1f}  rms {db(rms):6.1f}")
