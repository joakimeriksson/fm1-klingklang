#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The VOCODER's vowels test (tests/scripts/vocoder_vowels.txt): each vowel's energy in six bands, dB of its total
  uv run --with numpy tools/vowels.py build/host/vowels.wav"""
import sys, wave, numpy as np
w = wave.open(sys.argv[1]); x = np.frombuffer(w.readframes(w.getnframes()), '<i2')[0::2].astype(float)
segs = {'A': (0.33, 0.50), 'E': (0.57, 0.70), 'I': (0.77, 0.89), 'O': (0.96, 1.10), 'U': (1.18, 1.32)}
bands = [(200, 400), (400, 700), (700, 1300), (1300, 2000), (2000, 3200), (3200, 5000)]
print('     ' + ' '.join(f'{a}-{b}'.rjust(10) for a, b in bands))
for k, (t0, t1) in segs.items():
    s = x[int(t0 * 44100):int(t1 * 44100)]
    S = np.abs(np.fft.rfft(s * np.hanning(len(s)))) ** 2; f = np.fft.rfftfreq(len(s), 1 / 44100)
    tot = S[f > 150].sum()
    print(k.ljust(4), ' '.join(f'{10 * np.log10(S[(f >= a) & (f < b)].sum() / tot):10.1f}' for a, b in bands))
