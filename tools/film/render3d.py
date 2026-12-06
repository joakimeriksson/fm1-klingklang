#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The FM-1's part of the release film in 3D: a recorded run's flat panel (fm1-live --record) played on fm1-emu's 3D
model (tools/film/fm1_3d.html, in a headless Chromium): its screen on the model's LCD, its button LEDs on the model's
caps, the camera on a slow push towards the screen.

  python3 tools/film/render3d.py FM1.mp4 FROM TO OUT.mp4 [--keys KEYS] [--turn0 T] [--stills DIR]

FROM, TO: the run's seconds to render. KEYS: the run's FM1_BENCH_KEYS ("3000:SCL,3080:SCL^,..."): each press marked
on the model (its cap flashes, a ring and its name over it). T: the camera's first turn (radians, to the side). Needs fm1-emu beside this repository (web/fm1.glb), playwright (Chromium),
ffmpeg, numpy and Pillow; the page loads three.js from jsDelivr."""
import argparse, base64, http.server, io, math, os, shutil, subprocess, sys, tempfile, threading
from functools import partial
from pathlib import Path
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
GLB = Path(os.environ.get("FM1_EMU", HERE.parents[2] / "fm1-emu")) / "web/fm1.glb"
FPS, PW, PH = 25, 1280, 820                     # the film's rate; the flat panel's size
GLOW = 0.22                                     # a glowing cap's light on the model, a lit one's 1
LCD = (370, 42)                                 # the flat panel's LCD (2x, 480 x 480) and its buttons (matrix id: centre)
BTN = {id_: (906 + i * 58 + 25, 232 + r * 76 + 32) for r, row in enumerate(((2, 3, 4, 5, 6, 7), (8, 9, 10, 11, 12, 13)))
       for i, id_ in enumerate(row)}
# the note keys' pills on the flat panel (fm1-live panel.rs keys()): matrix id 14 + n, a point in the pill's left half
KEY = {14 + n: (61 + i * 73 + 18, 733) for i, n in enumerate((0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26))}
KEY.update({14 + n: (61 + (a + 1) * 73 - 5 - 31 + 18, 621) for n, a in ((1, 0), (3, 1), (5, 2), (8, 4), (10, 5), (13, 7),
                                                                       (15, 8), (17, 9), (20, 11), (22, 12), (25, 14))})


def ease(p):
    return 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, p)))


PUSH = 14.0                                     # the push in takes this long, then the camera drifts


def camera(t, dur, model, turn0=-0.06):
    """the view at t of dur seconds: from the whole synth, a little from above and to the side, in towards the screen
    and its buttons over PUSH seconds (or the whole shot, if shorter), then a slow drift; kept above the captions"""
    p = ease(t / min(dur, PUSH))
    (mx, my), (lx, ly) = model["mid"], model["lcd"]
    q = max(0.0, t - PUSH)
    drift = math.sin(q / 11.0) * min(1.0, q / 4.0)
    return {"tilt": 0.40 - 0.10 * p + 0.025 * drift, "turn": turn0 + (0.04 - turn0) * p + 0.05 * drift,
            "zoom": 1.08 - 0.30 * p + 0.02 * math.sin(q / 17.0) * min(1.0, q / 4.0),
            "x": mx + (lx - mx) * 0.6 * p, "y": my - 0.006 + (ly - my + 0.008) * p}


# fm1-live's key names: the model's button, the name printed on it
LABEL = {"SCL": "SEL"}
MODEL_BTN = {"SCL": "sel", "GLO": "glo", "PLAY": "play_stop", "HOME": "home", "SEQ": "seq", "REC": "rec", "EDIT": "edit"}


def presses(keys):
    """the presses in FM1_BENCH_KEYS: (seconds, the model's button, its name)"""
    out = []
    for k in filter(None, (keys or "").split(",")):
        ms, name = k.split(":", 1)
        if not name.endswith("^") and name in MODEL_BTN:
            out.append((int(ms) / 1000, MODEL_BTN[name], LABEL.get(name, name)))
    return out


def frames(src, t0, t1):
    """the run's frames from t0 to t1: the screen (240 x 240 PNG) and the LEDs (by matrix id)"""
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-i", str(src), "-t", str(t1 - t0), "-f",
                           "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = PW * PH * 3
    while True:
        raw = ff.stdout.read(n)
        if len(raw) < n:
            break
        a = np.frombuffer(raw, np.uint8).reshape(PH, PW, 3)
        lcd = a[LCD[1]:LCD[1] + 480:2, LCD[0]:LCD[0] + 480:2]
        buf = io.BytesIO()
        Image.fromarray(lcd).save(buf, "PNG")
        leds = [0.0] * 41
        for i, (x, y) in KEY.items():           # a sounding key's pill amber (about 35), an unlit one's grey 19
            c = a[y - 10:y + 10, x - 10:x + 10].astype(int)
            leds[i] = 1.0 if np.median(c.max(2) - c.min(2)) > 27 else 0.0
        for i, (x, y) in BTN.items():           # a cap's colour, the middle of it: lit (amber or green) about 90+,
            c = a[y - 14:y + 14, x - 18:x + 18].astype(int)   # glowing (the host's dim light) about 22, unlit grey 8
            sat = float(np.median(c.max(2) - c.min(2)))
            leds[i] = 1.0 if sat > 60 else GLOW if sat > 15 else 0.0
        yield "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), leds
    ff.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"), ap.add_argument("t0", type=float), ap.add_argument("t1", type=float), ap.add_argument("out")
    ap.add_argument("--keys"), ap.add_argument("--turn0", type=float, default=-0.06), ap.add_argument("--stills")
    a = ap.parse_args()
    render(Path(a.src).resolve(), a.t0, a.t1, Path(a.out).resolve(), keys=a.keys,
           stills=Path(a.stills) if a.stills else None,
           cam=lambda t, dur, model: camera(t, dur, model, a.turn0))


def render(src, t0, t1, out, cam, keys=None, size=(1920, 1080), stills=None, pick=None):
    """the run src's t0..t1 on the model into out: cam(t, dur, model) the view at the shot's t (seconds), the frame
    size (w, h); with keys, the presses marked; with stills (a directory), only some frames as JPEGs: those in
    pick (frame numbers), else four"""
    press = presses(keys)
    with tempfile.TemporaryDirectory() as t:
        site = Path(t)
        shutil.copy(HERE / "fm1_3d.html", site / "index.html")
        shutil.copy(GLB, site / "fm1.glb")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=t))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
            page = br.new_page(viewport={"width": size[0], "height": size[1]})
            page.on("console", lambda m: print("page:", m.text) if m.type == "error" else None)
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html?w={size[0]}&h={size[1]}")
            page.wait_for_function("window.ready === true", timeout=60000)
            model = page.evaluate("window.MODEL")
            dur = t1 - t0
            enc = None if stills else subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i",
                 "-", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)],
                stdin=subprocess.PIPE)
            for k, (lcd, leds) in enumerate(frames(src, t0, t1)):
                t = k / FPS
                if stills and (k not in pick if pick is not None else k % int(FPS * dur / 4 or 1)):
                    continue
                u = t0 + t
                marks = [{"btn": b, "label": n, "age": u - s} for s, b, n in press if 0 <= u - s < 1.5]
                url = page.evaluate("([l, e, v, m]) => window.frame(l, e, v, m)",
                                    [lcd, leds, cam(t, dur, model), marks])
                jpg = base64.b64decode(url.split(",", 1)[1])
                if stills:
                    (stills / f"s{k:05d}.jpg").write_bytes(jpg)
                else:
                    enc.stdin.write(jpg)
                if k % 250 == 0:
                    print(f"{k} frames", flush=True)
            if enc:
                enc.stdin.close()
                enc.wait()
            br.close()
        srv.shutdown()
    print(out)


if __name__ == "__main__":
    main()
