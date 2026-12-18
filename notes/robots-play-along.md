# The Robots (start): a KLINGKLANG play-along

A song for fm1-dock's tracker that plays the opening of Kraftwerk's "The Robots" (Hütter / Schneider / Bartos, 1978) on
the KLINGKLANG pack, then a long groove for people to play a lead over. Two versions: one with a practice lead in it
(an original one, ours: the record's melody is not in either file), and one with the lead left out for the player.

Status 2026-12-18: the opening exists (`tools/song.py --song robots-start`, merged in PR #9); its drone, plings and
buzz were reworked on branch `robots-drone` (not committed). Everything below is to do.

## 1. What the tracker does (checked in fm1-dock)

- **The song loops.** At the end of the order the tracker goes back to its first place and plays on, and only PLAY
  or MIDI stop ends it (fm1-dock `modules/lib/tracker.c:96-105`). There is no loop point in the song format. So
  the whole song repeats from the setup: its end has to lead back into the zaps, and a "loop the groove only" mode
  is not possible without a firmware change (not planned).
- **The keys play live while the song plays.** On the TRACKER page the keys play the selected track's part (SELECT,
  K2, picks the track); on a part's own page, that part (`pack.c:353-356`). So: TRACKER page, K2 to POLYMOOG, play.
  REC must be off, or the keys also write into the pattern.
- **The tracker and a player on the same part get in each other's way.** The tracker's note-off releases any voice
  on that pitch, and on MINIMOOG (mono) they fight over the one voice. In the backing version POLYMOOG plays
  nothing in the grooves, so the player has it to themselves; in the practice version the player plays along on
  POLYMOOG too (six voices) and only the same pitch, held, is cut.
- Channels: MINIMOOG 1, VOCODER 2, POLYMOOG 3, ROBODRUMS 10 (an external keyboard: POLYMOOG on channel 3).

## 2. The song (115 BPM, a bar 2.09 s, a row a sixteenth)

| # | Section | Bars | Parts | Marks |
|---|---|---|---|---|
| 0 | setup | 6 rows | sequencers off, echo set, VOCODER hushed | (on every loop) |
| 1 | opening (as now) | 10 | zaps; drone sweep and plings, twice; zaps | |
| 2 | bass alone | 4 | MINIMOOG's sequence, its filter closing in bar 4 | get ready |
| 3 | groove A | 8 | bass + drums; practice lead phrase A | |
| 4 | break | 2 | drums out, one zap and its echo | next section |
| 5 | groove B | 8 | bass + drums; phrase B | |
| 6 | drone return | 2 | the sweep and the plings, the chirp at its end, no drums | halfway |
| 7 | groove A again | 8 | bass + drums; phrase A | |
| 8 | ending | 2 | bass stops on D, a zap, its echo | then the song starts over |

44 bars and the setup, about 92 s; the order (at most 128 places) has room to make the grooves longer.

Files: `robots-play` (with the practice lead) and `robots-minus` (POLYMOOG silent in the grooves), both from
`tools/song.py`, both written to the unit as songs (`tools/deploy.sh`, or `render_song.py` for the emulator).

## 3. The practice lead (original)

On POLYMOOG, a new patch ROBO LEAD: a bright pulse, a little vibrato, its filter contour snapping open on each note,
the tape echo (CC 91/92/95) at an eighth. The lead is written for this groove, not taken from the record:

- D minor, D4 to D5, on the notes of the bass (D, C, F, A) so it always fits;
- robot-like: eighths and rests, repeated notes, a few slides; nothing longer than a half note;
- phrase A, 4 bars: two bars that climb (a call), two that fall back to D (the answer); played twice in a groove;
- phrase B: the same shape a fourth higher, its last bar falling to D;
- easy: a player should have it after a few times round. The record's lead can then be played by ear over
  `robots-minus`.

## 4. Sounds to finish

- ROBO DRONE, ROBO BEEP (ring-mod), the buzz dropped: done on `robots-drone`, to commit.
- The chirp at the end of the drone, one of: a filter tweet (a resonant POLYMOOG voice whose filter flicks up and
  back in ~50 ms), a pitch chirp (MINIMOOG, free once the drone stops: a fast glide up, cut off), or ring-mod birds.
  An original sound; the user picks the style.
- ROBO LEAD (above).

## 5. How each sound and the whole song are checked

Always from spectrograms over time, never from a spectrum averaged over a note (that hid the drone's sweep).

**a. Try a patch fast (MINIMOOG):**

```
cc -O2 -Imodules/lib -Imodules/minimoog -o build/mmr tools/sound/mmr.c modules/minimoog/mm_engine.c
build/mmr build/try.f32 38 3.6 <36 patch values as in mm_presets.h> [AT_S CUTOFF ...]
```

(other modules: `tools/host.sh MODULE SCRIPT OUT`, a script of `pc`, `on`, `off`, `cc` lines at milliseconds; it
also catches UBSan errors and clipping.)

**b. Render the song as the unit plays it** (fm1-emu 0.6.0, the pack built from the copy of fm1-dock with our
`kk_dsp.h`):

```
FM1_DOCK=$PWD/build/fm1-dock-kk tools/dock.sh klingklang      # (it fails now and then in Docker: run it again)
python3 tools/song.py --song robots-play -o build/robots/play.hbk
FM1_LIVE=$PWD/build/emu060/fm1-emu-0.6.0-macos-universal/fm1-live python3 tools/film/render_song.py \
    build/fw/fm1-dock-1.1.3-empty.fwsc build/robots/play.hbk 95 build/robots/play.wav \
    --pack build/fm1-dock-kk/build/modules/klingklang.dock
```

**c. Look at it**: spectrograms stacked on the same axes, before over after (or the render over a reference
recording you own, kept out of the repo):

```
uv run --with numpy --with soundfile --with pillow python3 tools/sound/spec.py build/robots/drone.png \
    "BEFORE=build/robots/old.wav@4.97" "AFTER=build/robots/play.wav@4.97" --dur 3.6 --fmax 6000
```

What to look for, sound by sound:

| Sound | In the spectrogram | Not right if |
|---|---|---|
| zap | one line rising C4 to G#5 in ~0.6 s, its echoes an eighth apart, each fainter | it stalls, or echoes are missing |
| drone | harmonics from 73 Hz, a bright line falling through them from ~4 kHz to ~350 Hz over the note | the line fades out early or is covered by another part |
| plings | the played note with sidebands at odd spacings (ring-mod), decaying in ~0.3 s | only clean harmonics |
| bass sequence | short notes with a bright onset that closes within ~100 ms | smeared or clicking (vertical lines) |
| practice lead | its notes clear above the bass, the echo trailing | it masks the bass's onsets |
| whole song | no part covers another's range at the same time; no vertical lines (clicks) | |

**d. Follow a filter**: `tools/sound/ridge.py FILE ONSET F0` prints where a resonant peak is every 50 ms and how
far it stands out; under ~3 dB it is not heard as a filter.

**e. Levels**: each part's level over its section (RMS in dB) beside the others', and the peak under full scale.

**f. Listen**: both versions on the A/B page (one clock, switch while playing), then on the unit.

**g. Tests**: every script in `tests/scripts` with `tools/host.sh`: 0 UBSan errors, nothing over full scale; the
pack's RAM under 96 KB (56 KB now).

## 6. The play-along sheet (a page to share)

Tempo, key (D minor; the D minor scale and its pentatonic marked), the bar map with times, which track to pick and
how (TRACKER page, K2 to POLYMOOG, REC off; or a keyboard on MIDI channel 3), what to ride live (MINIMOOG's cutoff on
CC 74, the echo level on CC 91), and the practice lead written out (it is ours).

## 7. Order of work

1. Commit `robots-drone` (drone, ring-mod plings, no buzz) once the user is happy with it.
2. The chirp, in the style the user picks.
3. ROBO LEAD and the practice lead; `robots-play` and `robots-minus` in `tools/song.py`.
4. Render, check (section 5), listen, fix; then on the unit.
5. The play-along sheet.
6. A PR when the user asks; then the tutorial film (how the song is sequenced, on the panel).
