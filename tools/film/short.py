#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The short film: an upright (1080 x 1920) MASCHINEN-ZEIT on the FM-1 in 3D, for YouTube Shorts, about 52 s. Its
own FM-1 run (the release film's flash, tools/film/release.py: WORK/fm1.fwsc, WORK/fm1-flash.bin): the song started
as the release film's run does, then the pack's pages in turn, the VOCODER's the longest (bars 7..14 of the song,
its words one after another). The camera turns slowly round the model, closer on the screen for each page; a box
over it says what is on it, and the words the VOCODER sings come up under it as it sings them.

  uv run --with playwright --with numpy --with pillow python tools/film/short.py WORK OUT.mp4 [--stills DIR]

--stills: a frame of each page as a JPEG into DIR instead (the boxes on it), to see the framing. The run and the 3D
picture are kept in WORK/runs (short-fm1.*) and beside OUT, so new words need neither again."""
import argparse, math, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render3d  # noqa: E402

W, H, FPS, SR = 1080, 1920, 25, 44118
LIVE = Path(os.environ.get("FM1_LIVE", Path(__file__).resolve().parents[3] / "fm1-emu/target/release/fm1-live"))
FONT = "/System/Library/Fonts/Avenir Next.ttc"
RED, AMBER = (230, 30, 30), (255, 179, 71)
BEAT = 60 / 112                                 # MASCHINEN-ZEIT, 112 BPM, a pattern a bar of 16 rows
BAR, ROW = 4 * BEAT, BEAT / 4
T0, T1 = 9.54, 62.0                             # the run's span: its first beat (PLAY at 9.5 s, the kick measured)
RUN_END = 63

# the run's keys (fm1-live's names; SEL is its SCL): to the tracker, its song, PLAY (as release.py's START); then a
# page at each time: MIX, MINIMOOG, VOCODER (for the song's bars 7..14), POLYMOOG, ROBODRUMS, the tracker
KEYS = [(3.0, "SCL"), (4.2, "SCL"), (5.4, "SCL"), (6.6, "SCL"), (8.0, "GLO"), (9.5, "PLAY"),
        (15.0, "SCL"), (19.0, "SCL"), (24.0, "SCL"), (42.0, "SCL"), (49.0, "SCL"), (56.0, "SCL")]

# the pages, from (the run's seconds): the box's name and line; the camera: zoom (1: the synth fills the frame's
# width), the point looked at (between the screen, 0, and the middle of the synth, 1), the tilt
PAGES = [
    (T0, "KLINGKLANG", "A Kling Klang-style electronic studio for the FM-1: four synths in one pack, and songs that play them all", (0.80, 0.55, 0.62)),
    (15.0, "THE PACK", "MINIMOOG, VOCODER, POLYMOOG and ROBODRUMS play together, each on its own MIDI channel, mixed on one page", (0.56, 0.15, 0.50)),
    (19.0, "MINIMOOG", "Three oscillators, the 24 dB ladder filter and a ring modulator, with a step sequencer on the bass", (0.54, 0.10, 0.46)),
    (24.0, "VOCODER", "Twenty bands after the Sennheiser VSM 201, and a speaker of its own that sings the song's words in English", (0.48, 0.00, 0.40)),
    (42.0, "POLYMOOG", "Every key its own voice: strings, vox, brass, vibes, an Orchestron choir and a tape echo", (0.56, 0.15, 0.48)),
    (49.0, "ROBODRUMS", "Nine struck voices from kick to clave, eight patterns, four kits", (0.66, 0.55, 0.62)),
    (56.0, "THE SONGS", "fm1-dock's tracker plays MASCHINEN-ZEIT, AUTOMAT and SATELLIT. Free and open source, for the FM-1 and the SMK-37", (0.78, 0.45, 0.60)),
]
END = "github.com/joakimeriksson/fm1-klingklang"

# the song's words (tools/song.py maschinen_zeit): each pattern's (row on, row off, the words), and its order
WORDS = {0: [(1, 12, "KLING KLANG")], 1: [(0, 7, "MACHINE"), (8, 15, "COMPUTER")],
         2: [(0, 7, "ROBOTS"), (8, 16, "ELECTRONIC")], 3: [(0, 14, "I AM A MACHINE")],
         4: [(0, 7, "ROBOT"), (8, 15, "ROBOT")], 5: [(0, 15, "ONE TWO THREE FOUR")], 6: [(0, 8, "ATTENTION")]}
ORDER = [0, 0, 1, 2, 1, 2, 3, 4, 5, 1, 2, 3, 4, 3, 6]


def sung():
    """the words as sung: (from, to, words) in the run's seconds, the song round again after its last pattern"""
    out, bar = [], 0
    while T0 + bar * BAR < T1:
        p = ORDER[bar % len(ORDER)]
        for a, b, w in WORDS[p]:
            out.append((T0 + bar * BAR + a * ROW, T0 + bar * BAR + b * ROW, w))
        bar += 1
    return [x for x in out if x[0] < T1]


def ease(p):
    return 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, p)))


def framing(u):
    """the page's camera at the run's second u, eased over 2.5 s from the page before's"""
    i = max(k for k, p in enumerate(PAGES) if p[0] <= u or k == 0)
    cur = PAGES[i][3]
    if i == 0:
        return cur
    prev, p = PAGES[i - 1][3], ease((u - PAGES[i][0]) / 2.5)
    return tuple(a + (b - a) * p for a, b in zip(prev, cur))


def cam(t, dur, model):
    """the camera turning slowly from the left to the right over the film, a little up and down"""
    zoom, at, tilt = framing(T0 + t)
    (mx, my), (lx, ly) = model["mid"], model["lcd"]
    turn = -0.34 + 0.62 * ease(t / dur)
    return {"tilt": tilt + 0.03 * math.sin(t / 7.0), "turn": turn, "zoom": zoom,
            "x": lx - 0.005 + (mx - lx + 0.005) * at, "y": ly + (my - ly) * at + 0.003}


# --- the run

def record(work):
    run = work / "runs/short-fm1"
    if run.with_suffix(".mp4").exists():
        return run
    keys = ",".join(f"{int(s * 1000)}:{k},{int(s * 1000) + 80}:{k}^" for s, k in KEYS)
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / "work").mkdir()
        shutil.copy(work / "fm1-flash.bin", d / "flash.bin")
        env = dict(os.environ, FM1_BENCH_KEYS=keys, FM1_WARMUP_MS="0", FM1_USB_SEND="@" + str(work / "usb-select.txt"))
        live = subprocess.Popen([str(LIVE), "--fwsc", str(work / "fm1.fwsc"), "--shot", str(RUN_END * 1000), "--record",
                                 "-", "--usb", "--flash", str(d / "flash.bin")], cwd=d, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "ppm", "-framerate", "62.5",
                        "-i", "-", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt",
                        "yuv444p", str(run) + ".part.mp4"], stdin=live.stdout, check=True)
        if live.wait():
            raise SystemExit("fm1-live failed")
        shutil.move(d / "work/audio.raw", run.with_suffix(".raw"))
        Path(str(run) + ".part.mp4").rename(run.with_suffix(".mp4"))
    return run


# --- the boxes

def font(size, face=0):
    return ImageFont.truetype(FONT, size, index=face)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        nxt = (cur + " " + w).strip()
        if d.textlength(nxt, font=f) <= width:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def page_box(name, line):
    """the box at the top: the page's name, red-ruled, and what it is"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fn, fl = font(78), font(44, 2)
    rows = wrap(d, line, fl, W - 160)
    h = 60 + 92 + 26 + 58 * len(rows) + 40
    d.rectangle((40, 110, W - 40, 110 + h), fill=(12, 12, 16, 222))
    d.rectangle((40, 110, 50, 110 + h), fill=RED + (255,))
    d.text((84, 140), name, font=fn, fill=(255, 255, 255, 255))
    d.rectangle((86, 248, 206, 256), fill=RED + (255,))
    y = 282
    for r in rows:
        d.text((84, y), r, font=fl, fill=(222, 222, 230, 255))
        y += 58
    return im


def word_box(words):
    """a sung word, under the synth: big, as the VOCODER says it"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(104)
    while d.textlength(words, font=f) > W - 120:
        f = font(f.size - 4)
    tw = d.textlength(words, font=f)
    d.rounded_rectangle(((W - tw) / 2 - 40, 1500, (W + tw) / 2 + 40, 1500 + f.size + 70), radius=18,
                        fill=(12, 12, 16, 200))
    d.text(((W - tw) / 2, 1528), words, font=f, fill=AMBER + (255,))
    return im


def end_box():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(42, 2)
    tw = d.textlength(END, font=f)
    d.rounded_rectangle(((W - tw) / 2 - 30, 1740, (W + tw) / 2 + 30, 1820), radius=14, fill=(12, 12, 16, 220))
    d.text(((W - tw) / 2, 1756), END, font=f, fill=(235, 235, 240, 255))
    return im


def overlays():
    """(from, to, picture) in the film's seconds; each fades in and out over 0.3 s"""
    out = []
    for i, (u, name, line, _) in enumerate(PAGES):
        v = PAGES[i + 1][0] if i + 1 < len(PAGES) else T1
        out.append((u - T0 + (0.2 if i else 0.0), v - T0 - 0.15, page_box(name, line)))
    words = sung()
    for i, (a, b, w) in enumerate(words):        # (held a moment after, but gone as the next comes)
        nxt = words[i + 1][0] if i + 1 < len(words) else T1
        out.append((a - T0, min(b + 0.25, nxt - 0.05, T1) - T0, word_box(w)))
    out.append((T1 - T0 - 4.0, T1 - T0, end_box()))
    return out


def alpha(t, a, b, fade=0.3):
    if t < a or t > b:
        return 0.0
    return min(1.0, (t - a) / fade, (b - t) / fade) if a > 0 else min(1.0, (b - t) / fade)


def compose(pic, run, out, dur):
    over = overlays()
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(pic), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                            f"{W}x{H}", "-framerate", str(FPS), "-i", "-", "-f", "s16le", "-ar", str(SR), "-ac", "2",
                            "-ss", f"{T0:.3f}", "-t", f"{dur:.3f}", "-i", str(run.with_suffix(".raw")),
                            "-filter_complex", f"[0:v]fade=in:d=0.3,fade=out:st={dur - 0.5:.2f}:d=0.5[v];"
                            f"[1:a]aresample=48000,afade=out:st={dur - 1.5:.2f}:d=1.5,"
                            "loudnorm=I=-14:TP=-1.0:LRA=11,aresample=48000[a]", "-map", "[v]", "-map", "[a]",
                            "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-b:a", "256k", "-movflags", "+faststart", "-t", f"{dur:.3f}", str(out)],
                           stdin=subprocess.PIPE)
    n, k = W * H * 3, 0
    while True:
        raw = dec.stdout.read(n)
        if len(raw) < n:
            break
        t = k / FPS
        fr = Image.frombytes("RGB", (W, H), raw).convert("RGBA")
        for a, b, im in over:
            x = alpha(t, a, b)
            if x > 0:
                fr.alpha_composite(im if x >= 1 else Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 0)), im, x))
        enc.stdin.write(fr.convert("RGB").tobytes())
        k += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work"), ap.add_argument("out"), ap.add_argument("--stills")
    a = ap.parse_args()
    work, out = Path(a.work).resolve(), Path(a.out).resolve()
    (work / "runs").mkdir(exist_ok=True)
    run = record(work)
    dur = T1 - T0
    if a.stills:
        st = Path(a.stills)
        st.mkdir(parents=True, exist_ok=True)
        times = [(p[0] - T0) + 3.0 for p in PAGES] + [dur - 1.0]
        render3d.render(run.with_suffix(".mp4"), T0, T1, None, cam, size=(W, H), stills=st,
                        pick={int(x * FPS) for x in times})
        over = overlays()
        for f in sorted(st.glob("s*.jpg")):
            t = int(f.stem[1:]) / FPS
            im = Image.open(f).convert("RGBA")
            for x0, x1, o in over:
                if alpha(t, x0, x1) > 0:
                    im.alpha_composite(o)
            im.convert("RGB").save(f, quality=90)
        return
    pic = out.with_suffix(".pic.mp4")           # (the 3D picture kept: new words need no new render)
    if not pic.exists():
        render3d.render(run.with_suffix(".mp4"), T0, T1, pic, cam, size=(W, H))
    compose(pic, run, out, dur)
    print(out)


if __name__ == "__main__":
    main()
