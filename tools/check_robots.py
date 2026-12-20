# SPDX-License-Identifier: GPL-3.0-only
"""Check the keyboard downloads against the actual release pack, not only its sources."""
from pathlib import Path
import sys
import zlib

root = Path(__file__).resolve().parents[1]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else root / 'build/pack'
pack = (folder / 'klingklang.dock').read_bytes()
for preset in (b'ROBO ZAP', b'ROBO DRONE', b'ROBO SEQ', b'ROBO BEEP', b'HARPSI'):
    assert preset + b'\0' in pack, preset

for name in ['robots-demo.hbk', 'robots-play-along.hbk']:
    raw = (folder / name).read_bytes()
    assert raw == (root / 'docs/songs' / name).read_bytes() == (root / 'songs' / name).read_bytes()
    bank = raw[56:]
    assert raw[:4] == b'HBKF' and raw[16:27] == b'KLINGKLANG\0' and raw[40:42] == bytes(2)
    assert len(bank) == 8024 and zlib.crc32(bank) == int.from_bytes(raw[52:56], 'little')
    assert bank[:6] == b'PKS2' + bytes([115, 50])
    order = bank[24:74]
    assert order[39:47] == bytes([13,14,13,14,9,5,9,5])

    def cell(pat, row, track):
        i = 152 + 384 * pat + 24 * row + 6 * track
        return bank[i:i+6]

    assert cell(7,14,1)[4:] == bytes([77,75])
    assert [cell(p, 0, 0)[4:] for p in (0,1,3)] == [bytes([128,x]) for x in (20,21,22)]
    assert cell(1,12,2)[4:] == bytes([128,9])
    for p, q in [(13,9), (14,5)]:
        for r in range(16):
            for track in range(4):
                a, b = cell(p,r,track), cell(q,r,track)
                assert a[3:] == b[3:]
                assert b[:3] == bytes(n-3 if track != 3 and 0 < n < 128 else n for n in a[:3])
    hook = [(j*16+r, cell(p,r,2)[0]) for j,p in enumerate([10,11]) for r in range(16)
            if 0 < cell(p,r,2)[0] < 128]
    assert hook == ([(0,62),(6,62),(8,65),(10,62),(16,77),(20,79),(22,84),(24,81)]
                    if name == 'robots-demo.hbk' else [])
    print(name, 'OK')
