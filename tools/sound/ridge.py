# SPDX-License-Identifier: GPL-3.0-only
"""A resonant filter's peak followed through a held note, frame by frame: on the note's odd harmonics only (so another
part an octave up, which has only even ones, does not lead it astray), the harmonic standing out most over its
neighbours, near where it was the frame before. Prints time, frequency, note and how far it stands out (dB).

  uv run --with numpy --with soundfile python3 tools/sound/ridge.py FILE START F0 [--from 4800] [--to 3.3] [--step 0.05]

START: the note's onset in seconds; F0: its fundamental in Hz (measure it: a record may be off concert pitch).
A peak standing out under ~3 dB is not heard as a filter: it is gone."""
import argparse, numpy as np, soundfile as sf


def track(x, sr, onset, f0, start_hz=4800.0, t_end=3.3, step=0.05, d=0.08):
    ks = np.arange(1, 90, 2); prev = start_hz; out = []
    n = int(d * sr); w = np.hanning(n); f = np.fft.rfftfreq(1 << 16, 1 / sr)
    for t in np.arange(0.04, t_end, step):
        a0 = int((onset + t) * sr)
        if a0 + n > len(x): break
        S = np.abs(np.fft.rfft(x[a0:a0 + n] * w, 1 << 16))
        a = np.array([20 * np.log10(S[(f > k * f0 * .99) & (f < k * f0 * 1.01)].max() + 1e-9) for k in ks])
        base = np.array([np.median(a[max(0, i - 4):i + 5]) for i in range(len(a))])
        pr = a - base; fk = ks * f0
        win = (fk > prev / 1.35) & (fk < prev * 1.12) & (fk > 2 * f0)
        if not win.any(): break
        i = np.where(win)[0][np.argmax(pr[win])]
        prev = fk[i]; out.append((t, fk[i], pr[i]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file"); ap.add_argument("start", type=float); ap.add_argument("f0", type=float)
    ap.add_argument("--from", dest="start_hz", type=float, default=4800); ap.add_argument("--to", type=float, default=3.3)
    ap.add_argument("--step", type=float, default=0.05)
    a = ap.parse_args()
    x, sr = sf.read(a.file); x = x.mean(1) if x.ndim > 1 else x
    for t, fq, p in track(x, sr, a.start, a.f0, a.start_hz, a.to, a.step):
        print("%.2f s  %5.0f Hz  note %5.1f  stands out %5.1f dB" % (t, fq, 69 + 12 * np.log2(fq / 440), p))


if __name__ == "__main__":
    main()
