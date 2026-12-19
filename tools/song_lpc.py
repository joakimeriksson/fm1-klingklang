# SPDX-License-Identifier: GPL-3.0-only
"""LPC1 audio for a PKS2 song. See songs/recordings/README.md for the format."""
import binascii
import re
import struct
from pathlib import Path


def slots(data):
    """Bytes following each spelling's terminating NUL. The spelling itself is immutable."""
    if len(data) not in (7448, 8024) or data[:4] != b'PKS2' or data[6] != 1 or not 1 <= data[7] <= 24:
        raise ValueError("expected PKS2 with VOCODER lyrics")
    return [i for start in range(6296, 7448, 48)
            for i in range(data.index(0, start, start + 48) + 1, start + 48)]


def embed(data, clips):
    """clips is a sequence of (one-based lyric numbers, seven-byte frames)."""
    space = slots(data)
    if not clips:
        raise ValueError("provide at least one clip")
    payload = bytearray()
    assigned = set()
    for lines, frames in clips:
        if not lines or not frames or len(frames) % 7 or len(frames) > 255 * 7:
            raise ValueError("a clip needs lines and 1 to 255 complete frames")
        mask = 0
        for line in lines:
            if not 1 <= line <= data[7] or not data[6296 + (line-1)*48]:
                raise ValueError(f"no lyric at line {line}")
            if line in assigned:
                raise ValueError(f"duplicate recording for line {line}")
            assigned.add(line)
            mask |= 1 << (line-1)
        payload += mask.to_bytes(3, 'little') + bytes([len(frames)//7]) + frames
    if len(payload)+8 > len(space):
        raise ValueError(f"recordings need {len(payload)+8} bytes, only {len(space)} available")
    blob = struct.pack('<4sHH', b'LPC1', len(payload), binascii.crc_hqx(payload, 0xffff)) + payload
    out = bytearray(data)
    for i, b in zip(space, blob.ljust(len(space), b'\0')):
        out[i] = b
    return bytes(out)


def wav(path):
    import numpy as np
    import lpc_encode as codec
    # LPC1 uses the existing English quantizers, independent of the particular WAVs.
    header = (Path(__file__).resolve().parents[1]/'modules/vocoder/vc_tts.h').read_text()
    codec.LEV.clear()
    for i, bits in enumerate(codec.KBITS):
        values = re.search(r'VC_TTS_K%d\[\d+\] = \{([^}]+)\}' % i, header)
        table = np.fromstring(values[1], sep=',') / 32767
        if len(table) != 2**bits:
            raise ValueError("unexpected LPC1 codebook")
        codec.LEV.append(table)
    sr, samples = codec.wavfile.read(path)
    x = samples.astype(float)
    if samples.dtype.kind == 'u':
        x -= 128
    if x.ndim > 1:
        x = x.mean(axis=1)
    if not x.size or not np.isfinite(x).all() or not np.max(np.abs(x)):
        raise ValueError(f"{path}: empty, silent or invalid input")
    signal = codec.trim(codec.resample_poly(x / np.max(np.abs(x)), codec.FS, sr))
    if len(signal) > 255 * codec.FRAME:
        raise ValueError(f"{path}: over 255 frames after trimming")
    return codec.encode(codec.analyse(signal))


def add(data, specs):
    clips = []
    for spec in specs:
        numbers, path = spec.split('=', 1)
        clips.append(([int(x) for x in numbers.split(',')], wav(path)))
    return embed(data, clips)


def main():
    import argparse
    import zlib
    ap = argparse.ArgumentParser(description="Replace the recordings in one KLINGKLANG song.")
    ap.add_argument("song", type=Path)
    ap.add_argument("--clip", action="append", required=True, metavar="LINES=WAV")
    ap.add_argument("-o", type=Path, required=True)
    a = ap.parse_args()
    try:
        if a.song.resolve() == a.o.resolve():
            raise ValueError("choose a separate output file")
        bank = a.song.read_bytes()
        data = bank[56:]
        if (bank[:8] != b'HBKF\x01\0\x01\0' or bank[16:40].rstrip(b'\0') != b'KLINGKLANG'
                or bank[40:42] != b'\0\0' or bank[48:56] != struct.pack('<II', len(data), zlib.crc32(data))):
            raise ValueError("expected one intact KLINGKLANG song bank")
        updated = add(data, a.clip)
        a.o.write_bytes(bank[:52] + struct.pack('<I', zlib.crc32(updated)) + updated)
    except (ValueError, OSError) as exc:
        ap.error(str(exc))


if __name__ == '__main__':
    main()
