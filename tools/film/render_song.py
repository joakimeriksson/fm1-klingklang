# SPDX-License-Identifier: GPL-3.0-only
"""A song played by the KLINGKLANG pack in an emulated FM-1, to a WAV: the song's bank written into the flash over
the emulated USB, KLINGKLANG selected, SEL four times to the tracker, GLO (the song), PLAY.

  python3 tools/film/render_song.py FIRMWARE.fwsc SONG.hbk SECONDS OUT.wav [--pack klingklang.dock]

FIRMWARE: fm1-dock's with the pack in it (fm1-dock-1.1.3-klingklang.fwsc), or any with --pack to deploy it first.
The WAV starts at PLAY. Needs fm1-emu beside this repository (fm1-live built)."""
import argparse, os, subprocess, sys, tempfile, wave
from pathlib import Path
DOCK = Path(os.environ.get("FM1_DOCK", Path(__file__).resolve().parents[3] / "fm1-dock"))
sys.path.insert(0, str(DOCK / "tools"))
import hbdeploy as hd
LIVE = Path(os.environ.get("FM1_LIVE", DOCK.parent / "fm1-emu/target/release/fm1-live"))
SR = 44118                                      # fm1-live's audio.raw: the FM-1's rate, 16-bit stereo
PLAY_S = 9.5
GAP_MS = int(os.environ.get("FM1_GAP_MS", "120"))   # (between the song's frames: more when the emulated bus drops one)


def run(fwsc, flash, ms, sends, keys="", record=False):
    with tempfile.TemporaryDirectory() as wd:
        (Path(wd) / "work").mkdir()
        (Path(wd) / "usb.txt").write_text(";".join(sends))
        env = dict(os.environ, FM1_USB_SEND="@" + str(Path(wd) / "usb.txt"), FM1_WARMUP_MS="0")
        if keys:
            env["FM1_BENCH_KEYS"] = keys
        else:
            env["FM1_BENCH_NOKEYS"] = "1"
        cmd = [str(LIVE), "--fwsc", str(fwsc), "--shot", str(ms), "--flash", str(flash), "--usb"]
        if record:
            cmd += ["--record", "-"]
        r = subprocess.run(cmd, cwd=wd, env=env, stdout=subprocess.DEVNULL if record else subprocess.PIPE, stderr=subprocess.PIPE,
                           text=not record)
        if r.returncode:
            raise SystemExit(f"fm1-live failed: {r.stderr[-800:] if isinstance(r.stderr, str) else r.stderr[-800:].decode()}")
        audio = (Path(wd) / "work/audio.raw")
        return audio.read_bytes() if audio.exists() else b"", r


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fwsc"); ap.add_argument("song"); ap.add_argument("seconds", type=float); ap.add_argument("out")
    ap.add_argument("--pack")
    ap.add_argument("--smk37", action="store_true", help="use SMK-37 SCALE, GLOBE and SEQ PLAY controls")
    a = ap.parse_args()
    a.fwsc = Path(a.fwsc).resolve()
    with tempfile.TemporaryDirectory() as t:
        flash = Path(t) / "flash.bin"
        if a.pack:                              # the pack deployed (each DATA twice, blind, as tests/smk_test.py)
            out, ms = [], 1500
            for i, (cmd, payload) in enumerate(hd.deploy_frames(Path(a.pack).read_bytes())):
                if cmd == hd.COMMIT:
                    ms += 400
                for _ in range(2 if cmd == hd.DATA else 1):
                    out.append(f"{ms}:{hd.frame(cmd, i & 0x7F, payload).hex()}")
                    ms += 600 if cmd == hd.BEGIN else 25
            run(a.fwsc, flash, ms + 4000, out)
        e = hd.hbk_unpack(Path(a.song).read_bytes())[0]
        for attempt in range(4):                # (a frame now and then goes missing on the emulated bus: again)
            out, ms = [], 3000
            for i, st in enumerate(hd.bank_write_frames(e["name"], e["idx"], e["data"])):
                out.append(f"{ms}:{hd.frame(hd.BANK_WRITE, (i + 1) & 0x7F, st).hex()}")
                ms += 1500 if st[:1] == b"E" else GAP_MS
            _, r = run(a.fwsc, flash, ms + 3000, out)
            rep = [hd.parse(bytes.fromhex(l.split("usb in:")[1].replace(" ", ""))) for l in r.stdout.splitlines() if "usb in:" in l]
            st = [x[2][:1] for x in rep if x and x[0] == hd.BANK_WRITE]
            if st and all(c == b"\0" for c in st):
                break
            print(f"the song's bank write: {[c.hex() for c in st] or 'no answer'}; again", file=sys.stderr)
        else:
            raise SystemExit("the song was not written")
        keys = []
        for s, k in ((3.0, "SCL"), (4.2, "SCL"), (5.4, "SCL"), (6.6, "SCL"), (8.0, "GLO"), (PLAY_S, "PLAY")):
            if a.smk37 or "smk37" in a.fwsc.name.lower():
                k = {"SCL": "scale", "GLO": "globe", "PLAY": "seqplay"}[k]
            keys += [f"{int(s * 1000)}:{k}", f"{int(s * 1000) + 80}:{k}^"]
        sel = [f"1500:{hd.frame(hd.SELECT, 1, hd.name24('KLINGKLANG')).hex()}"]
        raw, _ = run(a.fwsc, flash, int((PLAY_S + a.seconds) * 1000), sel, ",".join(keys), record=True)
    raw = raw[int(PLAY_S * SR) * 4:]
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(raw)
    print(f"{a.out}: {len(raw) / 4 / SR:.1f} s")


if __name__ == "__main__":
    main()
