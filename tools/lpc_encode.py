#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Recorded phrases into the VOCODER's LPC voice (modules/vocoder/vc_lpc.h): each WAV analysed at 11.025 kHz (the
engine's half rate) into frames of 256 samples (23 ms), each frame a loudness, voiced or not, a pitch and ten
reflection coefficients (LPC-10, as the Speak & Spell's chip; its bits laid out here, its tables trained on the
phrases, so adding one re-encodes them all):

    loudness 5 bits (2 dB steps, 0: silence) | voiced 1 | pitch 6 (semitones over MIDI 36) | k1..k10 6,6,5,5,4,4,4,4,3,3

56 bits, seven bytes a frame, about 300 bytes a second. The header carries the frames, the phrases (by the name of a
VC_PHRASES entry, vc_presets.h) and the tables that turn the bits back into numbers.

  uv run --with numpy --with scipy tools/lpc_encode.py OUT.h NAME=IN.wav [NAME=IN.wav ...] [--list FILE]
  ... --wav-out DIR   also each phrase as the encoder hears it back (a plain lattice on a 110 Hz buzz), to check"""
import argparse
import math
import os
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly

FS = 11025
FRAME = 256
WIN = 384
ORDER = 10
KBITS = [6, 6, 5, 5, 4, 4, 4, 4, 3, 3]
EBITS, EDB = 5, 2.0                             # loudness: 31 steps of 2 dB under the phrase's loudest
PBASE = 36                                      # pitch: MIDI 36 (65 Hz) + 0..63 semitones
PRE = 0.9375                                    # pre-emphasis (the engine's carrier, a saw, has the de-emphasis's tilt)


LEV = []                                        # each k's levels (train(): from the phrases themselves)


def train(frames):
    """each k's levels: a 1D k-means in the arcsine domain over every sounding frame of every phrase, so the bits
    go where the voice's coefficients are (uniform levels lost a quarter of the words a speech recogniser heard)"""
    ks = np.array([f[3] for f in frames if f[0] > 0])
    LEV.clear()
    for i in range(ORDER):
        th = np.arcsin(np.clip(ks[:, i], -0.9999, 0.9999)); n = 2 ** KBITS[i]
        c = np.quantile(th, (np.arange(n) + 0.5) / n)
        for _ in range(30):
            a = np.argmin(np.abs(th[:, None] - c[None, :]), axis=1)
            for j in range(n):
                if np.any(a == j): c[j] = th[a == j].mean()
        LEV.append(np.sort(np.sin(c)))


def k_level(i, q):
    return float(LEV[i][q])


def k_index(i, k):
    return int(np.argmin(np.abs(LEV[i] - k)))


def levinson(r):
    k = np.zeros(ORDER)
    a = np.zeros(ORDER + 1); a[0] = 1
    err = r[0] * (1 + 1e-9)
    for i in range(1, ORDER + 1):
        acc = r[i] + a[1:i] @ r[i - 1:0:-1]
        ki = -acc / err
        a[1:i] = a[1:i] + ki * a[i - 1:0:-1]; a[i] = ki
        err *= 1 - ki * ki
        k[i - 1] = ki
    return k, err


def analyse(x):
    """frames: (residual rms, voiced, pitch Hz, k[10])"""
    xe = lfilter([1, -PRE], [1], x)
    win = np.hamming(WIN)
    pad = np.concatenate([np.zeros(WIN // 2), xe, np.zeros(WIN)])
    PW = max(WIN, 512)                          # the pitch's window: two cycles of a low voice, whatever the frame
    raw = np.concatenate([np.zeros(PW // 2), x, np.zeros(PW)])
    pwin = np.hamming(PW)
    out = []
    for s in range(0, len(x), FRAME):
        seg = pad[s:s + WIN] * win
        r = np.array([seg[:WIN - i] @ seg[i:] for i in range(ORDER + 1)])
        if r[0] < 1e-10:
            out.append((0.0, False, 0.0, np.zeros(ORDER))); continue
        k, err = levinson(r)
        res = math.sqrt(max(err, 0) / WIN)
        # voicing and pitch: the centre-clipped frame's autocorrelation, 60..400 Hz
        c = raw[s:s + PW] * pwin
        c = c - c.mean()
        cl = 0.3 * np.max(np.abs(c))
        c = np.where(np.abs(c) > cl, c - np.sign(c) * cl, 0)
        ac = np.correlate(c, c, "full")[PW - 1:]
        lo, hi = FS // 400, FS // 60
        lag = lo + int(np.argmax(ac[lo:hi])) if ac[0] > 0 else 0
        voiced = bool(ac[0] > 0 and ac[lag] / ac[0] > 0.3 and k[0] < 0.0)
        out.append((res, voiced, FS / lag if lag else 0.0, k))
    return out


def trim(x, db=-45):
    """the phrase from its first sound to its last (a little either side)"""
    env = np.convolve(np.abs(x), np.ones(256) / 256, "same")
    on = np.nonzero(env > np.max(env) * 10 ** (db / 20))[0]
    if not len(on): return x
    a, b = max(0, on[0] - 300), min(len(x), on[-1] + 600)
    return x[a:b]


def encode(frames):
    emax = max(f[0] for f in frames) or 1.0
    data = bytearray()
    for res, voiced, f0, k in frames:
        db = 20 * math.log10(res / emax + 1e-12)
        e = int(round(31 + db / EDB)) if res > 0 else 0
        e = max(0, min(31, e))
        p = 0
        if voiced and f0 > 0:
            p = int(max(0, min(63, round(12 * math.log2(f0 / 440) + 69 - PBASE))))
        bits = (e << 51) | (int(voiced and e > 0) << 50) | (p << 44)
        sh = 44
        for i in range(ORDER):
            sh -= KBITS[i]
            bits |= k_index(i, k[i] if e else 0.0) << sh
        data += bits.to_bytes(7, "big")
    return data


def decode(data):
    """the frames back, as the engine reads them: (gain 0..1, voiced, pitch, k[10])"""
    out = []
    for o in range(0, len(data), 7):
        bits = int.from_bytes(data[o:o + 7], "big")
        e = bits >> 51 & 31; v = bits >> 50 & 1; p = bits >> 44 & 63
        sh = 44; k = []
        for i in range(ORDER):
            sh -= KBITS[i]
            k.append(k_level(i, bits >> sh & (2 ** KBITS[i] - 1)))
        g = 0.0 if e == 0 else 10 ** ((e - 31) * EDB / 20)
        out.append((g, v, p, np.array(k)))
    return out


def hear(frames, hz=110.0):
    """the encoder's own check: a lattice on a 110 Hz saw (voiced) or noise, as the engine does"""
    n = len(frames) * FRAME
    y = np.zeros(n); b = np.zeros(ORDER + 1); rng = np.random.default_rng(1); nz_lp = 0.0
    for fi in range(len(frames)):
        g0, v0, _, k0 = frames[fi]
        g1, v1, _, k1 = frames[min(fi + 1, len(frames) - 1)]
        for s in range(fi * FRAME, (fi + 1) * FRAME):
            t = (s - fi * FRAME) / FRAME
            k = k0 + (k1 - k0) * (int(t * 8) / 8); g = g0 + (g1 - g0) * t
            if v0:
                e = ((s * hz / FS) % 1.0) * 2 - 1
            else:
                nz_lp = rng.standard_normal() * 0.35 + PRE * nz_lp
                e = nz_lp
            f = e * g
            for i in range(ORDER - 1, -1, -1):
                f -= k[i] * b[i]
                b[i + 1] = b[i] + k[i] * f
            b[0] = f
            y[s] = f
    return y


def c_bytes(data, per=21):
    rows = []
    for i in range(0, len(data), per):
        rows.append("    " + " ".join(f"0x{c:02x}," for c in data[i:i + per]))
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("phrases", nargs="*", help="NAME=IN.wav (NAME as in vc_presets.h's VC_PHRASES)")
    ap.add_argument("--list", help="a file of NAME=IN.wav lines")
    ap.add_argument("--wav-out")
    a = ap.parse_args()
    specs = list(a.phrases)
    if a.list:
        specs += [ln.strip() for ln in open(a.list) if "=" in ln and not ln.startswith("#")]
    if not specs:                               # none: the header with no phrases (the shared tables only)
        write(a.out, [], bytearray()); return
    blob = bytearray(); table = []; items = []
    for spec in specs:
        name, path = spec.split("=", 1)
        sr, x = wavfile.read(path)
        x = x.astype(float)
        if x.ndim > 1: x = x.mean(axis=1)
        x /= 32768 if np.max(np.abs(x)) > 1.5 else 1
        items.append((name, analyse(trim(resample_poly(x, FS, sr)))))
    train([f for _, fr in items for f in fr])
    for name, fr in items:
        data = encode(fr)
        table.append((name, len(blob) // 7, len(fr)))
        blob += data
        if a.wav_out:
            os.makedirs(a.wav_out, exist_ok=True)
            y = hear(decode(data))
            y = y / (np.max(np.abs(y)) + 1e-9) * 0.8
            wavfile.write(os.path.join(a.wav_out, name.replace(" ", "_").lower() + ".wav"), FS,
                          (y * 32767).astype(np.int16))
        print(f"{name:16s} {len(fr):4d} frames  {len(fr) * FRAME / FS:5.2f} s  {len(data):5d} bytes", file=sys.stderr)
    write(a.out, table, blob)


def write(out, table, blob):
    """the header: the shared tables (the loudness's steps, the meter's angles) always; the phrases' k tables,
    their list and their frames when there are any (VC_LPC_N 0: none, the engine leaves them out)"""
    klv = []
    for i in range(ORDER if table else 0):
        klv.append(", ".join(str(int(round(k_level(i, q) * 32767))) for q in range(2 ** KBITS[i])))
    gains = ", ".join(str(0 if e == 0 else int(round(10 ** ((e - 31) * EDB / 20) * 65536))) for e in range(32))
    with open(out, "w") as f:
        f.write(f"""/* SPDX-License-Identifier: GPL-3.0-only */
/* The VOCODER's LPC voice: recorded phrases as LPC-10 frames. Made by tools/lpc_encode.py: do not edit.
 * A frame, seven bytes, the bits from the top: loudness 5 (0: silence; 2 dB steps), voiced 1, pitch 6 (semitones
 * over MIDI {PBASE}), k1..k10 {",".join(map(str, KBITS))}. {FRAME} samples at {FS} Hz a frame. */
#ifndef VC_LPC_H
#define VC_LPC_H
#include <stdint.h>

#define VC_LPC_ORDER {ORDER}
#define VC_LPC_FRAME {FRAME}
#define VC_LPC_PBASE {PBASE}
#define VC_LPC_N {len(table)}
static const uint8_t VC_LPC_KBITS[VC_LPC_ORDER] = {{{", ".join(map(str, KBITS))}}};
""")
        for i in range(len(klv)):
            f.write(f"static const int16_t VC_LPC_K{i}[{2 ** KBITS[i]}] = {{{klv[i]}}};\n")
        if table:
            f.write("static const int16_t *const VC_LPC_KT[VC_LPC_ORDER] = {" +
                    ", ".join(f"VC_LPC_K{i}" for i in range(ORDER)) + "};\n")
        f.write(f"static const int32_t VC_LPC_GAIN[32] = {{{gains}}};   /* Q16 */\n")
        # the screen's meter: the filter's shape at the twenty bands' centres (vc_tables.h's VC_HZ; over the half
        # rate's 5.5 kHz, its top), cos and sin of each band's angle times 1..10, Q14
        hz = [min(100.0 * 80.0 ** (b / 19), 5400.0) for b in range(20)]
        for nm, fn in (("COS", math.cos), ("SIN", math.sin)):
            rows = ",\n    ".join("{" + ", ".join(str(int(round(fn(2 * math.pi * h / FS * (i + 1)) * 16384)))
                                             for i in range(ORDER)) + "}" for h in hz)
            f.write(f"static const int16_t VC_LPC_{nm}[20][VC_LPC_ORDER] = {{\n    {rows}\n}};\n")
        if table:
            f.write("typedef struct { const char *name; uint16_t at, n; } vc_lpc_phrase_t;   /* at: the first frame */\n")
            f.write("static const vc_lpc_phrase_t VC_LPC_PHRASES[VC_LPC_N] = {\n")
            for name, at, n in table:
                f.write(f'    {{"{name}", {at}, {n}}},\n')
            f.write("};\n")
            f.write(f"static const uint8_t VC_LPC_DATA[{len(blob)}] = {{\n{c_bytes(blob)}\n}};\n")
        f.write("#endif\n")
    print(f"{len(table)} phrases, {len(blob)} bytes -> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
