# SPDX-License-Identifier: GPL-3.0-only
"""Spectrograms of passages stacked one over another on the same log-frequency and time axes, as a PNG: the way to
compare a sound before and after a change (or a render with a reference you own), by eye.

  uv run --with numpy --with soundfile --with pillow python3 tools/sound/spec.py OUT.png "LABEL=FILE@START" ...
      [--dur 3.6] [--fmin 60] [--fmax 6000] [--range 60]

FILE: a WAV (or anything soundfile reads); START: seconds into it where the passage starts (0.1 s shown before it).
Each panel is normalised to its own loudest bin; RANGE dB under that is black. Frequency ticks are cyan, seconds
yellow."""
import argparse, numpy as np, soundfile as sf
from PIL import Image, ImageDraw

W, H = 1200, 520


def load(fn):
    x, sr = sf.read(fn)
    return (x.mean(1) if x.ndim > 1 else x), sr


def panel(x, sr, start, a):
    n, hop = a.n, max(16, a.n // 32)
    seg = x[max(0, int((start - 0.1) * sr)):int((start + a.dur) * sr)]
    w = np.hanning(n); f = np.fft.rfftfreq(n, 1 / sr)
    fr = np.array([20 * np.log10(np.abs(np.fft.rfft(seg[i:i + n] * w)) + 1e-9) for i in range(0, len(seg) - n, hop)])
    lf = np.exp(np.linspace(np.log(a.fmax), np.log(a.fmin), H))
    img = np.array([np.interp(lf, f, r) for r in fr]).T
    img -= np.percentile(img, 99.5)
    return np.clip((img + a.range) / a.range, 0, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out"); ap.add_argument("panels", nargs="+", help='"LABEL=FILE@START"')
    ap.add_argument("--dur", type=float, default=3.6); ap.add_argument("--fmin", type=float, default=60)
    ap.add_argument("--fmax", type=float, default=6000); ap.add_argument("--range", type=float, default=60)
    ap.add_argument("--n", type=int, default=4096, help="FFT size: smaller for finer time (2048: 46 ms)")
    a = ap.parse_args()
    out = Image.new("RGB", (W, (H + 24) * len(a.panels)))
    for i, p in enumerate(a.panels):
        label, rest = p.split("=", 1); fn, start = rest.rsplit("@", 1)
        x, sr = load(fn)
        im = Image.fromarray((panel(x, sr, float(start), a) ** 1.3 * 255).astype(np.uint8)).resize((W, H)).convert("RGB")
        d = ImageDraw.Draw(im)
        for fq in (100, 200, 300, 500, 1000, 2000, 3000, 5000, 8000):
            if a.fmin < fq < a.fmax:
                y = int(H * np.log(a.fmax / fq) / np.log(a.fmax / a.fmin))
                d.line([(0, y), (12, y)], fill=(0, 255, 255)); d.text((14, y - 6), str(fq), fill=(0, 255, 255))
        for k in range(int(a.dur) + 1):
            xx = int(W * (0.1 + k) / (a.dur + 0.1))
            d.line([(xx, H - 14), (xx, H)], fill=(255, 255, 0)); d.text((xx + 3, H - 14), "%ds" % k, fill=(255, 255, 0))
        d.text((60, 4), label, fill=(255, 255, 0))
        out.paste(im, (0, i * (H + 24)))
    out.save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
