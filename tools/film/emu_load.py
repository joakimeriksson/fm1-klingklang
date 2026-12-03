# SPDX-License-Identifier: GPL-3.0-only
"""The KLINGKLANG pack and a song into an emulated SMK-37's flash, over its emulated USB, as fm1-dock's
tests/smk_test.py and bank_test.py do (the SMK-37 has no MIDI DIN in to deploy through).
  python3 tools/film/emu_load.py FIRMWARE.fwsc klingklang.dock SONG.hbk FLASH.bin"""
import os, subprocess, sys, tempfile
from pathlib import Path
DOCK = Path(os.environ.get("FM1_DOCK", Path(__file__).resolve().parents[3] / "fm1-dock"))
sys.path.insert(0, str(DOCK / "tools"))
import hbdeploy as hd
LIVE = Path(os.environ.get("FM1_LIVE", DOCK.parent / "fm1-emu/target/release/fm1-live"))
FWSC, PACK, SONG, FLASH = (Path(x).resolve() for x in sys.argv[1:5])

def shot(ms, sends):
    with tempfile.TemporaryDirectory() as wd:
        (Path(wd) / "work").mkdir()
        (Path(wd) / "usb.txt").write_text(";".join(sends))
        env = dict(os.environ, FM1_USB_SEND="@" + str(Path(wd) / "usb.txt"), FM1_BENCH_NOKEYS="1")
        r = subprocess.run([str(LIVE), "--fwsc", str(FWSC), "--shot", str(ms), "--flash", str(FLASH), "--usb"],
                           cwd=wd, capture_output=True, text=True, env=env)
        replies = [hd.parse(bytes.fromhex(l.split("usb in:")[1].replace(" ", ""))) for l in r.stdout.splitlines() if "usb in:" in l]
        return [x for x in replies if x], r

# 1: the deploy (as tests/smk_test.py usb_deploy: each DATA twice, blind)
out, t = [], 1500
for i, (cmd, payload) in enumerate(hd.deploy_frames(PACK.read_bytes())):
    if cmd == hd.COMMIT: t += 400
    for _ in range(2 if cmd == hd.DATA else 1):
        out.append(f"{t}:{hd.frame(cmd, i & 0x7F, payload).hex()}")
        t += 600 if cmd == hd.BEGIN else 25
rep, r = shot(t + 4000, out)
print("deploy COMMIT:", [hd.status(x[2]) for x in rep if x[0] == hd.COMMIT] or "no answer", f"({t} ms)")
# 2: the song's bank
e = hd.hbk_unpack(SONG.read_bytes())[0]
out, t = [], 3000
for i, st in enumerate(hd.bank_write_frames(e["name"], e["idx"], e["data"])):
    out.append(f"{t}:{hd.frame(hd.BANK_WRITE, (i + 1) & 0x7F, st).hex()}")
    t += 1500 if st[:1] == b"E" else 60
rep, r = shot(t + 3000, out)
print("bank write replies:", [(x[0], x[2][:1].hex()) for x in rep if x[0] == hd.BANK_WRITE])
