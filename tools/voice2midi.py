#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""A voice into the VOCODER over MIDI: the voice's twenty band levels (100 Hz .. 8 kHz, as the module's bands and
the Sennheiser VSM 201's), 50 times a second, as channel 16 poly aftertouch (note = band 0..19, value 0..127 on a
48 dB scale, 6 dB per 16 steps). The FM-1 does the other half: the levels onto the carrier its keys play. Over
USB, DIN or BLE MIDI alike: about 1-3 KB/s.

  live, from the microphone (needs: uv run --with numpy --with sounddevice --with mido --with python-rtmidi):
      tools/voice2midi.py --live [--port NAME]
  a recording, into a script for tests/kk_host.c (tools/host.sh vocoder SCRIPT):
      tools/voice2midi.py --wav IN.wav --script OUT.txt [--at MS] [--keys 48,55]

Only the levels that change are sent (running status on the wire keeps it at two bytes each)."""
import argparse
import math
import sys

import numpy as np

SR_IN = 44100
BANDS = 20
LO, HI = 100.0, 8000.0
FPS = 50
CENTRES = [LO * (HI / LO) ** (i / (BANDS - 1)) for i in range(BANDS)]


def band_weights(n, sr):
    """an FFT of n points to twenty bands: each bin to the bands whose third-octave-and-a-bit it falls in"""
    f = np.fft.rfftfreq(n, 1 / sr)
    w = np.zeros((BANDS, len(f)))
    for b, c in enumerate(CENTRES):
        lo, hi = c / 2 ** (1 / 6 * 1.2), c * 2 ** (1 / 6 * 1.2)
        w[b] = np.clip(1 - np.abs(np.log2(np.maximum(f, 1) / c)) / np.log2(hi / c), 0, 1)
    return w


class Analyser:
    def __init__(self, sr):
        self.sr = sr
        self.n = 1024 if sr <= 48000 else 2048
        self.win = np.hanning(self.n)
        self.w = band_weights(self.n, sr)
        self.prev = 0.0
        self.ref = 1e-9

    def frame(self, x):
        """a frame of samples (n) to twenty levels 0..127"""
        x = np.asarray(x, dtype=np.float64)
        pre = np.empty_like(x)                   # pre-emphasis, as the module's analysis: x - 0.94 x[-1]
        pre[0] = x[0] - 0.94 * self.prev
        pre[1:] = x[1:] - 0.94 * x[:-1]
        self.prev = x[-1]
        spec = np.abs(np.fft.rfft(pre * self.win)) ** 2
        e = np.sqrt(self.w @ spec + 1e-12)
        self.ref = max(self.ref * 0.999, e.max())  # a slow peak follower: the loudest band of late is 127
        db = 20 * np.log10(e / self.ref + 1e-9)    # 0 dB at the reference, down to -48
        return [int(max(0, min(127, round(127 + d * 16 / 6)))) if d > -48 else 0 for d in db]


def from_wav(a):
    import wave
    w = wave.open(a.wav)
    sr, ch = w.getframerate(), w.getnchannels()
    pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64)[::ch] / 32768
    an = Analyser(sr)
    hop = sr // FPS
    last = [-1] * BANDS
    lines = [f"# {a.wav} as the VOCODER's external voice (tools/voice2midi.py), {FPS} frames a second"]
    keys = [int(k) for k in a.keys.split(",")] if a.keys else []
    for k in keys:
        lines.append(f"{a.at - 50} on {k} 100")
    t_end = a.at
    for i in range(0, len(pcm) - an.n, hop):
        lv = an.frame(pcm[i:i + an.n])
        t = a.at + i * 1000 // sr
        for b in range(BANDS):
            if lv[b] != last[b]:
                lines.append(f"{t} pat {b} {lv[b]}")
                last[b] = lv[b]
        t_end = t
    for b in range(BANDS):
        lines.append(f"{t_end + 20} pat {b} 0")
    for k in keys:
        lines.append(f"{t_end + 400} off {k}")
    lines.append(f"{t_end + 900} end")
    open(a.script, "w").write("\n".join(lines) + "\n")
    print(f"{a.script}: {len(lines)} events, {(t_end - a.at) / 1000:.1f} s of voice")


def live(a):
    import mido
    import sounddevice as sd
    port = mido.open_output(a.port) if a.port else mido.open_output()
    an = Analyser(SR_IN)
    last = [-1] * BANDS
    buf = np.zeros(an.n)
    hop = SR_IN // FPS

    def cb(indata, frames, t, status):
        nonlocal buf
        buf = np.concatenate([buf[frames:], indata[:, 0]])
        lv = an.frame(buf)
        for b in range(BANDS):
            if lv[b] != last[b]:
                port.send(mido.Message("polytouch", channel=15, note=b, value=lv[b]))
                last[b] = lv[b]

    print(f"to {port.name}: speak (Ctrl-C ends)")
    with sd.InputStream(channels=1, samplerate=SR_IN, blocksize=hop, callback=cb):
        try:
            while True:
                sd.sleep(1000)
        except KeyboardInterrupt:
            pass
    for b in range(BANDS):
        port.send(mido.Message("polytouch", channel=15, note=b, value=0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--port")
    ap.add_argument("--wav")
    ap.add_argument("--script")
    ap.add_argument("--at", type=int, default=500)
    ap.add_argument("--keys", default="")
    a = ap.parse_args()
    if a.live:
        live(a)
    elif a.wav and a.script:
        from_wav(a)
    else:
        ap.print_help()
        sys.exit(2)
