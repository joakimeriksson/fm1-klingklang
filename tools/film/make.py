#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The KLINGKLANG film: the pack on an emulated SMK-37 in fm1-emu, its tracker playing a song, with captions.

  tools/film/make.sh            (builds what it needs, then this)
  python3 tools/film/make.py FIRMWARE.fwsc FLASH.bin OUT.mp4

FLASH.bin holds the pack and the song (tools/film/emu_load.py). fm1-live runs the key script of
tools/film/klingklang.json and streams the SMK-37's panel (--record -) straight into ffmpeg, so no frames are kept on
disk; then each frame gets its captions (fm1-emu's tools/film.py draws them and the cards) and the title card goes in
front. Needs fm1-emu beside this repository (built: cargo build --release), ffmpeg and Pillow."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[2]
EMU = Path(os.environ.get("FM1_EMU", WORK / "fm1-emu"))
LIVE = Path(os.environ.get("FM1_LIVE", EMU / "target/release/fm1-live"))
sys.path.insert(0, str(EMU / "tools"))
import film                                     # fm1-emu's: its captions and cards, its cross-fade
FW, FH, FPS, REC_FPS = 1920, 880, 25, 62.5      # the SMK-37's panel; fm1-live --record makes a frame every 16 ms
film.W, film.H = FW, FH
A = ["-f", "s16le", "-ar", "44100", "-ac", "2"]


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)


def record(fwsc, flash, spec, tmp):
    """the run: the panel at 25 fps (tmp/frames.mp4) and its audio (tmp/audio.raw), the flash a copy"""
    (tmp / "work").mkdir()
    shutil.copy(flash, tmp / "flash.bin")
    env = dict(os.environ, FM1_BENCH_KEYS=spec["keys"], FM1_WARMUP_MS="0")
    live = subprocess.Popen([str(LIVE), "--fwsc", str(fwsc), "--shot", str(spec["ms"]), "--record", "-",
                             "--flash", str(tmp / "flash.bin")], cwd=tmp, env=env, stdout=subprocess.PIPE)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "ppm", "-framerate", str(REC_FPS),
                    "-i", "-", "-r", str(FPS), "-c:v", "libx264", "-crf", "12", "-preset", "veryfast",
                    "-pix_fmt", "yuv444p", str(tmp / "frames.mp4")], stdin=live.stdout, check=True)
    if live.wait():
        raise SystemExit("fm1-live failed")
    shutil.move(tmp / "work/audio.raw", tmp / "audio.raw")


def compose(spec, tmp, out):
    play, t0 = spec["play"], spec["play"]["from"]
    dur = play["dur"]
    caps = []
    for i, c in enumerate(play["captions"]):
        p = tmp / f"cap{i}.png"
        film.caption_png(str(p), c["text"], c.get("sub"), c.get("style"))
        caps.append((c["from"], c["to"], Image.open(p).convert("RGBA")))
    film.card_png(str(tmp / "title.png"), spec["title"]["lines"])
    film.card_png(str(tmp / "outro.png"), spec["outro"]["lines"])
    end_card, end_in = Image.open(tmp / "outro.png").convert("RGBA"), dur - spec["outro"]["fade_in_before_end"]
    raw = tmp / "audio.raw"
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-i", str(tmp / "frames.mp4"), "-t", str(dur),
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{FW}x{FH}", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{FW}x{FH}", "-r", str(FPS), "-i", "-", *A, "-ss", str(t0), "-t", str(dur), "-i", str(raw),
                            "-af", f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=out:st={dur - 1.5:.2f}:d=1.5",
                            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-b:a", "192k", "-ar", "44100", "-shortest", str(tmp / "play.mp4")], stdin=subprocess.PIPE)
    k = 0
    while len(buf := dec.stdout.read(FW * FH * 3)) == FW * FH * 3:
        t = k / FPS
        f = Image.frombytes("RGB", (FW, FH), buf).convert("RGBA")
        for a, b, im in caps:
            if a <= t <= b:
                al = min(1.0, (t - a) / 0.3, (b - t) / 0.3)
                f = Image.alpha_composite(f, Image.blend(Image.new("RGBA", im.size, (0, 0, 0, 0)), im, al))
        if t >= end_in:
            f = Image.blend(f, end_card, min(1.0, (t - end_in) / 1.0))
        enc.stdin.write(f.convert("RGB").tobytes())
        k += 1
    enc.stdin.close()
    if enc.wait() or dec.wait():
        raise SystemExit("ffmpeg failed")
    ti = spec["title"]
    ff("-loop", 1, "-framerate", FPS, "-t", ti["dur"], "-i", tmp / "title.png", *A, "-ss", ti["from"], "-t", ti["dur"],
       "-i", raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:d=0.8", "-c:v", "libx264", "-crf", "18",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest", tmp / "title.mp4")
    film.assemble([str(tmp / "title.mp4"), str(tmp / "play.mp4")], str(out))


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    fwsc, flash, out = (Path(x).resolve() for x in sys.argv[1:])
    spec = json.loads((HERE / "klingklang.json").read_text())
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        record(fwsc, flash, spec, tmp)
        compose(spec, tmp, out)
    print(f"{out}: {film.duration(str(out)):.1f} s")


if __name__ == "__main__":
    main()
