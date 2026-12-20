# SPDX-License-Identifier: GPL-3.0-only
"""Run from the repository root with python3 tools/test_song_lpc.py."""
import binascii
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib
from song_lpc import embed, slots

bank = Path("songs/santas.hbk").read_bytes()
data = bank[56:]
assert len(bank) == 8080 and zlib.crc32(data) == int.from_bytes(bank[52:56], "little")
space = slots(data)
plain = bytearray(data)
for i in space:
    plain[i] = 0


def damaged(payload):
    d = plain.copy()
    for i, b in zip(space, struct.pack("<4sHH", b"LPC1", len(payload), binascii.crc_hqx(payload, 65535)) + payload):
        d[i] = b
    return d


f = bytes(range(7))
two = embed(plain, [([1, 3], f), ([2], f * 2)])
assert all(two[i] == plain[i] for i in set(range(len(data))) - set(space))
for invalid in [[], [([0], f)], [([25], f)], [([1], f), ([1], f)], [([1], f * 130)], [([1], f[:5])]]:
    try:
        embed(plain, invalid)
    except ValueError:
        continue
    raise AssertionError(invalid)
bad_crc = bytearray(data)
bad_crc[space[9]] ^= 1
missing_nul = plain.copy()
missing_nul[6296:6344] = b'x' * 48
rec = b'\1\0\0\1' + f
samples = [data, plain, two, bad_crc, missing_nul] + [damaged(x) for x in
    (rec * 2, rec[:-1], rec + b'x', b'\0\0\0\1' + f, b'\0\0\x80\1' + f, rec * 80)]
samples += [Path('songs/' + name + '.hbk').read_bytes()[56:] for name in ('automat','maschinen-zeit','satellit')]
with tempfile.TemporaryDirectory() as tmp:
    exe = tmp + "/parser"
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                    "-Imodules/vocoder", "-x", "c", "-", "-o", exe], input=b"""
#include "vc_song.h"
#include <stdio.h>
#include <assert.h>
int main(void) {
    char rows[24][48];
    vc_song_t s = {0};
    int lines;
    for (int n=0; (lines=getchar())!=EOF; ++n) {
        assert(fread(rows,1,sizeof rows,stdin)==sizeof rows);
        assert(vs_read(&s,rows,lines)==(n==0 || n==2));
        for (int j=0;j<24;j++) {
            int expected = n==0 && (j==6 || j==14 || j==18) ? 66 :
                           n==2 && j<3 ? 1+(j==1) : 0;
            assert(s.count[j]==expected);
            if (n==2 && expected) assert(s.bytes[s.at[j]+6]==6);
        }
    }
}
""", check=True)
    subprocess.run([exe], input=b''.join(bytes([d[7]]) + d[6296:7448] for d in samples), check=True)
print("LPC1 writer and player checks passed")
