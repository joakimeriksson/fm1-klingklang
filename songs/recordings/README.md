# Recorded words in KLINGKLANG 0.3.1

The combined pack can sing a short recording on any numbered lyric with SOURCE set to RECORD. The tracker controls timing and pitch. The bank still carries the phonemes for older players. No separate WAV is needed on the keyboard.

Rebuild We Are the Santas from the repository root with

```sh
uv run --with cmudict --with numpy --with scipy tools/song.py --song santas -o songs/santas.hbk
python3 tools/test_song_lpc.py
```

To replace the recordings in an existing single-song bank, use

```sh
uv run --with numpy --with scipy tools/song_lpc.py songs/santas.hbk --clip 7,15,19=mine.wav -o custom.hbk
```

Lines start at 1. Repeat --clip for separate recordings. Each invocation replaces the complete set of recordings. Trim silence and use a short, clean voice take. The encoder reports if the clips exceed the available space. Use --speech-only with tools/song.py for a bank without recordings.

## LPC1 layout

Gather the bytes following the first NUL in each of the 24 PKS2 phoneme fields in order, including unused rows. The first eight bytes contain ASCII LPC1, a little-endian 16-bit payload size and CRC-16/CCITT-FALSE of the payload. Each record contains a 24-bit little-endian line mask (bit 0 for line 1), one byte of frame count and seven bytes per frame. Masks must be disjoint. The codebook is the 0.3.1 VC_TTS_KT table and VC_LPC_GAIN with a hop of 256 samples at 11025 Hz. Preserve these tables for LPC1. Invalid extensions fall back to speech. Repack after changing phoneme lengths.

The Santas recording uses 66 frames, 474 bytes including headers. The source for ho-ho-ho.wav is [Santa Claus, Oh Oh Oh #1 by Joseph Sardin, BigSoundBank](https://bigsoundbank.com/santa-claus-oh-oh-oh-1-s2074.html) (CC0).

## Rebuild the 0.3.1 player

Use fm1-dock commit 04d94f9448bce8495a7784023d4f06148ff647fa in ../fm1-dock with its JieLi toolchain configured. Run `tools/pack.sh` to build build/pack/klingklang.dock, the standalone modules and song set. The 0.3.1 change applies only to the combined pack. Its module and bank version remains 3. Use SHA256SUMS to identify the new binary.

For an emulator check with fm1-emu built in the sibling directory, run

```sh
python3 tools/film/render_song.py fm1-dock-1.1.3-empty.fwsc songs/santas.hbk 141 build/santas.wav --pack build/pack/klingklang.dock
```
