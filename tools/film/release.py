#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The release films, two cuts of the same runs in fm1-emu:

  announce   about 35 s: the FM-1 (fm1-emu's 3D model) starting MASCHINEN-ZEIT, a few seconds of each part of the
             KLINGKLANG pack, the SMK-37, the links
  tutorial   about 3 min: how to play it. The FM-1 from the start, every key press marked on the model and named
             under the caption (SEL to the next page, GLO, PLAY), each page explained; how to get the pack and the
             songs; the SMK-37 the same with its own keys (SCALE, GLOBE, SEQ PLAY) marked; AUTOMAT and SATELLIT

  python3 tools/film/release.py WORK OUTDIR [--stage record|render|compose|all] [--cut announce|tutorial|both]

WORK holds the firmwares (fm1.fwsc, smk37.fwsc), the flash images with the pack and a song in each (as
tools/film/emu_load.py writes them: fm1-flash.bin and smk-flash.bin with MASCHINEN-ZEIT, fm1-automat-flash.bin, ...)
and usb-select.txt (FM1_USB_SEND: dock.py's SELECT KLINGKLANG). The runs and the 3D renders are kept in WORK/runs,
so a later stage reuses them. The sound is always the SMK-37's run of the same song (both units are on the same
keys and clock). Needs fm1-emu beside this repository (built), ffmpeg, Pillow, uv (render3d.py's playwright) and
the Avenir Next font (macOS)."""
import argparse, os, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
LIVE = Path(os.environ.get("FM1_LIVE", HERE.parents[2] / "fm1-emu/target/release/fm1-live"))
FONT = "/System/Library/Fonts/Avenir Next.ttc"
W, H, FPS, SR = 1920, 1080, 25, 44118
RED, AMBER = (230, 30, 30), (255, 179, 71)
VERSION = os.environ.get("KK_VERSION", "0.3.0")   # (the films' title and file names)

# the keys, the same on every run (seconds): KLINGKLANG selected over USB at 1.5 s, opening on MINIMOOG; SEL four
# times to the tracker, GLO for its song, PLAY; then the tour, a page every 10 s: MIX, the four synths, the tracker,
# GLO for the pattern playing
START = [(3.0, "SEL"), (4.2, "SEL"), (5.4, "SEL"), (6.6, "SEL"), (8.0, "GLO"), (9.5, "PLAY")]
TOUR = [(20.0, "SEL"), (30.0, "SEL"), (40.0, "SEL"), (50.0, "SEL"), (60.0, "SEL"), (70.0, "SEL"), (76.0, "GLO")]
NAMES = {"fm1": {"SEL": "SCL",   # (fm1-live's name for SEL)
          "GLO": "GLO", "PLAY": "PLAY"}, "smk": {"SEL": "scale", "GLO": "globe", "PLAY": "seq play"}}
SMK_LABEL = {"SEL": "SCALE", "GLO": "GLOBE", "PLAY": "SEQ PLAY"}
SMK_BTN = {"SEL": (1638, 410, 56, 44), "GLO": (1762, 410, 56, 44), "PLAY": (1762, 462, 56, 44)}   # fm1-emu panel_smk.rs
SMK_DRAWN = 5.3                                 # the SMK-37 redraws a page over ~5 s while a song plays
# the runs: unit, firmware, flash, the tour too, how long (s)
RUNS = {"mz-fm1": ("fm1", "fm1.fwsc", "fm1-flash.bin", True, 87),
        "mz-smk": ("smk", "smk37.fwsc", "smk-flash.bin", True, 100),
        "automat-fm1": ("fm1", "fm1.fwsc", "fm1-automat-flash.bin", False, 25),
        "automat-smk": ("smk", "smk37.fwsc", "smk-automat-flash.bin", False, 25),
        "satellit-fm1": ("fm1", "fm1.fwsc", "fm1-satellit-flash.bin", False, 31),
        "satellit-smk": ("smk", "smk37.fwsc", "smk-satellit-flash.bin", False, 31)}
# the FM-1 runs in 3D: the run, from, to (s), the camera's first turn
RENDERS = {"mz": ("mz-fm1", 0.3, 86.6, -0.06), "automat": ("automat-fm1", 8.6, 23.8, 0.16),
           "satellit": ("satellit-fm1", 8.6, 30.0, -0.18)}


def keys(unit, tour):
    out = []
    for s, k in START + (TOUR if tour else []):
        ms, name = int(s * 1000), NAMES[unit][k]
        out += [f"{ms}:{name}", f"{ms + 80}:{name}^"]
    return ",".join(out)


# --- the runs and the renders

def record(work, run):
    unit, fw, flash, tour, end = RUNS[run]
    runs = work / "runs"
    if (runs / f"{run}.mp4").exists():
        return
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        (d / "work").mkdir()
        shutil.copy(work / flash, d / "flash.bin")
        env = dict(os.environ, FM1_BENCH_KEYS=keys(unit, tour), FM1_WARMUP_MS="0",
                   FM1_USB_SEND="@" + str(work / "usb-select.txt"))
        live = subprocess.Popen([str(LIVE), "--fwsc", str(work / fw), "--shot", str(end * 1000), "--record", "-", "--usb",
                                 "--flash", str(d / "flash.bin")], cwd=d, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "ppm", "-framerate", "62.5",
                        "-i", "-", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt",
                        "yuv444p", str(runs / f"{run}.part.mp4")], stdin=live.stdout, check=True)
        if live.wait():
            raise SystemExit(f"fm1-live ({run}) failed")
        shutil.move(d / "work/audio.raw", runs / f"{run}.raw")
        (runs / f"{run}.part.mp4").rename(runs / f"{run}.mp4")
    print("recorded", run, flush=True)


def render(work, name):
    run, t0, t1, turn = RENDERS[name]
    out = work / "runs" / f"3d-{name}.mp4"
    if out.exists():
        return
    unit, _, _, tour, _ = RUNS[run]
    subprocess.run(["uv", "run", "-q", "--with", "playwright", "--with", "numpy", "--with", "pillow", "python",
                    str(HERE / "render3d.py"), str(work / "runs" / f"{run}.mp4"), str(t0), str(t1), str(out),
                    "--keys", keys(unit, tour), "--turn0", str(turn)], check=True)


# --- the pictures

def font(size, face=2):
    return ImageFont.truetype(FONT, size, index=face)


def background(path):
    im = Image.new("RGB", (W, H), (14, 14, 18))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 6), fill=RED)
    d.text((40, 24), "KLINGKLANG", font=font(44, 0), fill=(245, 245, 245))
    d.text((420, 38), "the KLINGKLANG pack on fm1-dock", font=font(26), fill=(170, 170, 178))
    im.save(path)


def label(path, text):
    im = Image.new("RGBA", (360, 70), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(44, 0)
    d.text((360 - 20 - d.textlength(text, font=f), 8), text, font=f, fill=RED + (255,))
    im.save(path)


def keyline(d, x, y, line, size=30):
    """a line with its keys as caps: "[SEL] ×4 to the tracker   [GLO] its song" """
    f, fk = font(size), font(size - 4, 0)
    for i, part in enumerate(line.replace("]", "[").split("[")):
        if not part:
            continue
        if i % 2:                               # a key
            w = d.textlength(part, font=fk)
            d.rounded_rectangle((x, y - 4, x + w + 28, y + size + 10), radius=8, fill=(44, 44, 52, 255),
                                outline=AMBER + (255,), width=2)
            d.text((x + 14, y), part, font=fk, fill=AMBER + (255,))
            x += w + 28 + 14
        else:
            d.text((x, y), part, font=f, fill=(230, 230, 236, 255))
            x += d.textlength(part, font=f) + 14


def caption(path, text, sub=None, keys_=None):
    """the caption box at the foot of the frame: the name, a line, the keys"""
    rows = [r for r in (sub, keys_) if r]
    h = 112 + 56 * len(rows)
    im = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = 300 - 20 - h
    d.rectangle((40, top, W - 40, 280), fill=(22, 22, 28, 235))
    d.rectangle((40, top, 48, 280), fill=RED + (255,))
    d.text((80, top + 18), text, font=font(54, 0), fill=(255, 255, 255, 255))
    y = top + 100
    if sub:
        f = font(30)
        while d.textlength(sub, font=f) > W - 160 and f.size > 18:
            f = font(f.size - 1)
        d.text((80, y), sub, font=f, fill=(205, 205, 212, 255))
        y += 56
    if keys_:
        keyline(d, 80, y, keys_)
    im.save(path)


def card(path, lines, steps=None):
    """a full frame: a title, lines under it; or a title and numbered steps"""
    im = Image.new("RGBA", (W, H), (10, 10, 13, 255))
    d = ImageDraw.Draw(im)
    if steps:
        y = 150
        d.text((200, y), lines[0], font=font(84, 0), fill=(245, 245, 245))
        d.rectangle((200, y + 118, 320, y + 124), fill=RED)
        y += 200
        for i, s in enumerate(steps):
            d.text((200, y), str(i + 1), font=font(52, 0), fill=RED)
            keyline(d, 280, y + 10, s, 36)
            y += 120
        im.save(path)
        return
    sizes = [96] + [40] * (len(lines) - 1)
    y = H / 2 - (sum(sizes) + 30 * (len(lines) - 1)) / 2
    for i, (text, size) in enumerate(zip(lines, sizes)):
        f = font(size, 0 if i == 0 else 2)
        d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=(245, 245, 245) if i == 0 else (200, 200, 206))
        y += size + 30
        if i == 0:
            d.rectangle((W / 2 - 60, y - 14, W / 2 + 60, y - 8), fill=RED)
    im.save(path)


def smk_press(path, k):
    """an SMK-37 key marked: a ring round it, its name over it (the panel at y 96 in the frame)"""
    x, y, w, h = SMK_BTN[k]
    y += 96
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x - 10, y - 10, x + w + 10, y + h + 10), radius=10, outline=AMBER + (255,), width=5)
    f = font(38, 0)
    t = SMK_LABEL[k]
    tw = d.textlength(t, font=f)
    bx = min(x + w / 2 - tw / 2 - 18, W - tw - 60)
    d.rounded_rectangle((bx, y - 90, bx + tw + 36, y - 30), radius=10, fill=(20, 20, 26, 235), outline=AMBER + (255,), width=3)
    d.text((bx + 18, y - 84), t, font=f, fill=(255, 255, 255, 255))
    im.save(path)


# --- the cuts: a section is pieces (a source's span in its unit's seconds, or a card), the sound under them (a run's
# from), and what goes over them: ("abs", picture, from, to, fade in, fade out) in the section's seconds (to <= 0:
# from the end), ("cap", name, line, keys, source, from, to) and ("smkpress", key, source, from, to) in the source's

TITLE = [f"KLINGKLANG {VERSION}", "four Kling Klang-style synths, one pack, three songs", "for fm1-dock on the FM-1 and the SMK-37"]
TITLE_TUT = [f"KLINGKLANG {VERSION}", "how to play it: the start, the pages, the keys", "on the FM-1 and the SMK-37"]
OUTRO = ["KLINGKLANG", "on fm1-dock's page: joakimeriksson.github.io/fm1-dock",
         "with MASCHINEN-ZEIT, AUTOMAT and SATELLIT to load", "github.com/joakimeriksson/fm1-klingklang"]
GET_IT = ["GET IT", [
    "fm1-dock's page:  joakimeriksson.github.io/fm1-dock   (Chrome or Edge, the unit on USB)",
    "fm1-dock's firmware from main (210526c or later), then deploy KLINGKLANG 0.3.0",
    "a song:  [Presets]  Restore from a file… › maschinen-zeit.hbk, automat.hbk or satellit.hbk",
    "another module, then KLINGKLANG again (it reads its song when it starts); the EFFECT off",
    "[SEL] ×4    [GLO]    [PLAY]        on an SMK-37:  [SCALE] ×4    [GLOBE]    [SEQ PLAY]"]]

PAGES = [  # the tour's pages: from, to (the units' seconds), name, the line, the next page
    (20.0, 30.0, "MIX", "a level for each part: MINIMOOG on channel 1, VOCODER 2, POLYMOOG 3, ROBODRUMS 10", "MINIMOOG"),
    (30.0, 40.0, "MINIMOOG", "three oscillators, the 24 dB ladder, a ring modulator, the Synthanorma step sequencer on the bass", "VOCODER"),
    (40.0, 50.0, "VOCODER", "twenty bands after the Sennheiser VSM 201, and an English speaker: it sings the song's words, shown on its screen", "POLYMOOG"),
    (50.0, 60.0, "POLYMOOG", "every key its own voice: strings, vox, brass, vibes, an Orchestron choir, a tape echo", "ROBODRUMS"),
    (60.0, 70.0, "ROBODRUMS", "nine struck voices from kick to clave, eight patterns, four kits", "the tracker"),
    (70.0, 76.0, "THE TRACKER", "back on the song", None),
]


def tutorial():
    fm1 = [("cap", "START A SONG", "KLINGKLANG opens on the MINIMOOG; SEL steps through the pack's pages, four times to the tracker; the keys a page uses glow",
            "[SEL] ×4  to the tracker    [GLO]  its song    [PLAY]  play", "3d:mz", 2.6, 9.4),
           ("cap", "MASCHINEN-ZEIT", "the tracker's song: its patterns in order, the one playing marked",
            "[PLAY]  start / stop    [SEL]  the next page", "3d:mz", 9.5, 19.9)]
    smk = [("cap", "THE SMK-37", "the same pack, the same steps, its own keys",
            "[SCALE] ×4  to the tracker    [GLOBE]  its song    [SEQ PLAY]  play", "smk:mz", 2.6, 9.4),
           ("cap", "MASCHINEN-ZEIT", None, "[SEQ PLAY]  start / stop    [SCALE]  the next page", "smk:mz", 9.5, 19.9)]
    for a, b, name, line, nxt in PAGES:
        fm1.append(("cap", name, line, f"[SEL]  next: {nxt}" if nxt else "[GLO]  the pattern playing", "3d:mz", a, b - 0.1))
        smk.append(("cap", name, None, f"[SCALE]  next: {nxt}" if nxt else "[GLOBE]  the pattern playing", "smk:mz", a, b - 0.1))
    fm1.append(("cap", "THE PATTERN", "four tracks, MINIMOOG, VOCODER, POLYMOOG and ROBODRUMS: notes, chords and CCs",
                "[GLO]  back to the song", "3d:mz", 76.0, 86.6))
    smk.append(("cap", "THE PATTERN", None, "[GLOBE]  back to the song", "smk:mz", 76.0, 88.0))
    smk += [("smkpress", k, "smk:mz", s, s + 1.3) for s, k in START + TOUR]
    # the SMK-37's tour: each press and a second after, then its page once drawn
    p = [s for s, _ in TOUR]
    segs = [(2.6, p[0] + 0.9)] + [(p[i] + SMK_DRAWN, p[i + 1] + 0.9) for i in range(len(p) - 1)] + [(p[-1] + SMK_DRAWN, 88.0)]
    return [
        {"pieces": [("3d:mz", 0.3, 86.6), ("card:getit", 0, 14.0)], "audio": ("mz-smk", 0.3), "fade": (0.0, 2.0),
         "over": [("abs", "title-tut", 0, 2.4, 0, 0.6), *fm1]},
        {"pieces": [("smk:mz", a, b) for a, b in segs], "audio": ("mz-smk", 2.6), "fade": (0.4, 0.6), "over": smk},
        {"pieces": [("3d:automat", 8.6, 23.8)], "audio": ("automat-smk", 8.6), "fade": (0.3, 0.6),
         "over": [("cap", "AUTOMAT", "A minor, 118 BPM: a vending machine counting in ones and noughts",
                   "load it:  [Presets]  Restore from a file… › automat.hbk,  then  [SEL] ×4  [GLO]  [PLAY]",
                   "3d:automat", 8.6, 23.8)]},
        {"pieces": [("3d:satellit", 8.6, 30.0)], "audio": ("satellit-smk", 8.6), "fade": (0.3, 2.5),
         "over": [("cap", "SATELLIT", "E minor, 100 BPM: a satellite circling in the dark, sending the voices on",
                   "load it:  [Presets]  Restore from a file… › satellit.hbk,  then  [SEL] ×4  [GLO]  [PLAY]",
                   "3d:satellit", 8.6, 24.9), ("abs", "outro", -5.0, 0.0, 0.8, 0)]},
    ]


def announce():
    shots = [(6.8, 14.0)] + [(a + 0.15, a + 3.4) for a, *_ in PAGES] + [(76.15, 79.6)]
    short = ["four Kling Klang-style synths in one pack, fm1-dock's tracker playing them, the voice singing in English", "a level for each part",
             "three oscillators, the ladder, a ring modulator", "twenty bands, and a voice that sings in English",
             "strings, vox, brass, vibes, a choir, a tape echo", "nine voices, eight patterns, four kits",
             "the songs play all four", "four tracks of notes, chords and CCs"]
    names = ["MASCHINEN-ZEIT"] + [p[2] for p in PAGES] + ["THE PATTERN"]
    over = [("abs", "title", 0, 2.4, 0, 0.6)]
    for (a, b), n, s in zip(shots, names, short):
        over.append(("cap", n, s, None, "3d:mz", max(a, 9.4), b))
    over.append(("cap", "AND ON THE SMK-37", "three songs to load from the web: MASCHINEN-ZEIT, AUTOMAT, SATELLIT", None,
                 "smk:mz", 81.3, 85.3))
    pieces = [("3d:mz", a, b) for a, b in shots] + [("smk:mz", 81.3, 85.3), ("card:outro", 0, 5.0)]
    return [{"pieces": pieces, "audio": ("mz-smk", 6.8), "fade": (0.0, 2.5), "over": over}]


# --- composing

def src_file(work, src):
    kind, name = src.split(":")
    return work / "runs" / (f"3d-{name}.mp4" if kind == "3d" else f"{name}-smk.mp4")


def src_t0(src):
    kind, name = src.split(":")
    return RENDERS[name][1] if kind == "3d" else 0.0


def section(work, tmp, sec, out, idx):
    pieces, t, offs = sec["pieces"], 0.0, []
    for p in pieces:
        offs.append(t)
        t += p[2] - p[1]
    dur = t

    def spans(src, a, b):
        """a source's span (its seconds) in the section's: one span for each run of pieces it shows in"""
        sp = []
        for (s, p0, p1), o in zip(pieces, offs):
            if s == src and min(b, p1) > max(a, p0):
                x0, x1 = o + max(a, p0) - p0, o + min(b, p1) - p0
                if sp and abs(sp[-1][1] - x0) < 0.05:
                    sp[-1] = (sp[-1][0], x1)
                else:
                    sp.append((x0, x1))
        return sp

    ins, g, n = [], [], 0

    def add(args):
        nonlocal n
        ins.extend(args)
        n += 1
        return n - 1

    still = lambda f, d=dur: ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", str(f)]
    for i, (src, a, b) in enumerate(pieces):
        d = b - a
        if src.startswith("card:"):
            k = add(still(tmp / f"{src[5:]}.png", d))
            g.append(f"[{k}:v]format=yuv420p,setsar=1[p{i}]")
        elif src.startswith("3d:"):
            k = add(["-ss", f"{a - src_t0(src):.3f}", "-t", f"{d:.3f}", "-i", str(src_file(work, src))])
            g.append(f"[{k}:v]scale={W}:{H},fps={FPS},format=yuv420p,setsar=1,setpts=PTS-STARTPTS[p{i}]")
        else:
            k = add(["-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", str(src_file(work, src))])
            bg = add(still(tmp / "bg.png", d))
            g.append(f"[{k}:v]fps={FPS},setpts=PTS-STARTPTS[q{i}];"
                     f"[{bg}:v][q{i}]overlay=0:96:shortest=1,format=yuv420p,setsar=1[p{i}]")
    g.append("".join(f"[p{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=0[base]")
    last = "base"
    overs = []                                  # (picture, spans, fade in, fade out, x, y)
    for kind, lab in (("3d:", "fm1"), ("smk:", "smk")):   # the unit's name over its pieces
        sp = sorted(s for src in {p[0] for p in pieces if p[0].startswith(kind)} for s in spans(src, -1, 999))
        if sp:
            overs.append((tmp / f"label-{lab}.png", sp, 0, 0, W - 380, 22))
    for o in sec["over"]:
        if o[0] == "abs":
            a, b = (o[2], o[3]) if o[3] > 0 else (dur + o[2], dur + o[3])
            overs.append((tmp / f"{o[1]}.png", [(a, b)], o[4], o[5], 0, 0))
        elif o[0] == "cap":
            _, text, sub, ky, src, a, b = o
            png = tmp / f"cap-{idx}-{len(overs)}.png"
            caption(png, text, sub, ky)
            overs.append((png, spans(src, a, b), 0.35, 0.35, 0, H - 300))
        elif o[0] == "smkpress":
            _, k, src, a, b = o
            png = tmp / f"press-{k}.png"
            if not png.exists():
                smk_press(png, k)
            overs.append((png, spans(src, a, b), 0.0, 0.3, 0, 0))
    for j, (png, sp, fi, fo, x, y) in enumerate(overs):
        if not sp:
            continue
        k = add(still(png))
        g.append(f"[{k}:v]format=rgba,split={len(sp)}" + "".join(f"[o{j}_{m}]" for m in range(len(sp))))
        for m, (s0, s1) in enumerate(sp):
            f = f"[o{j}_{m}]"
            if fi:
                f += f"fade=in:st={s0:.2f}:d={fi}:alpha=1,"
            if fo and s1 - s0 > fo:
                f += f"fade=out:st={s1 - fo:.2f}:d={fo}:alpha=1,"
            g.append(f"{f}null[f{j}_{m}]")
            g.append(f"[{last}][f{j}_{m}]overlay={x}:{y}:enable='between(t,{s0:.2f},{s1:.2f})'[v{j}_{m}]")
            last = f"v{j}_{m}"
    run, a0 = sec["audio"]
    k = add(["-f", "s16le", "-ar", str(SR), "-ac", "2", "-ss", f"{a0:.3f}", "-t", f"{dur:.3f}", "-i",
             str(work / "runs" / f"{run}.raw")])
    fi, fo = sec["fade"]
    vf = ([f"fade=in:d={fi}"] if fi else []) + [f"fade=out:st={dur - min(fo, 0.8):.2f}:d={min(fo, 0.8)}"]
    g.append(f"[{last}]{','.join(vf)}[vout]")
    g.append(f"[{k}:a]aresample=48000,apad,atrim=0:{dur:.3f},afade=in:d={max(fi, 0.05)},"
             f"afade=out:st={dur - fo:.2f}:d={fo}[aout]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(g), "-map", "[vout]",
                    "-map", "[aout]", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset",
                    "fast", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(out)], check=True)
    return dur


def compose(work, outdir, cut):
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        background(tmp / "bg.png")
        card(tmp / "title.png", TITLE)
        card(tmp / "title-tut.png", TITLE_TUT)
        card(tmp / "outro.png", OUTRO)
        card(tmp / "getit.png", [GET_IT[0]], GET_IT[1])
        label(tmp / "label-fm1.png", "FM-1")
        label(tmp / "label-smk.png", "SMK-37")
        if os.environ.get("FILM_KEEP_PICS"):
            for f in tmp.glob("*.png"):
                shutil.copy(f, Path(os.environ["FILM_KEEP_PICS"]) / f.name)
        secs = tutorial() if cut == "tutorial" else announce()
        parts = []
        for i, sec in enumerate(secs):
            parts.append(tmp / f"sec{i}.mov")
            section(work, tmp, sec, parts[-1], i)
        ins = [x for p in parts for x in ("-i", str(p))]
        g = "".join(f"[{i}:v][{i}:a]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=1[v][a0];" \
            "[a0]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]"
        out = outdir / f"klingklang-{VERSION}-{cut}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", g, "-map", "[v]", "-map", "[a]",
                        "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)], check=True)
        print(out, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work"), ap.add_argument("outdir")
    ap.add_argument("--stage", default="all", choices=["record", "render", "compose", "all"])
    ap.add_argument("--cut", default="both", choices=["announce", "tutorial", "both"])
    a = ap.parse_args()
    work, outdir = Path(a.work).resolve(), Path(a.outdir).resolve()
    (work / "runs").mkdir(exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)
    if a.stage in ("record", "all"):
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda r: record(work, r), RUNS))
    if a.stage in ("render", "all"):
        for name in RENDERS:
            render(work, name)
    if a.stage in ("compose", "all"):
        for cut in (["announce", "tutorial"] if a.cut == "both" else [a.cut]):
            compose(work, outdir, cut)


if __name__ == "__main__":
    main()
