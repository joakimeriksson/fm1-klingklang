# KLINGKLANG

A pack of four small synth modules for [fm1-dock](https://github.com/joakimeriksson/fm1-dock) on the M-VAVE FM-1
(and the SMK-37): the instruments behind Kraftwerk's "The Robots" ("Die Roboter", *The Man-Machine*, 1978), each
its own module, so you can add one, two or all four.

| module | after | what it plays on the record |
| --- | --- | --- |
| **MINIMOOG** | Moog Minimoog Model D, with a step sequencer after the Matten & Wiechers **Synthanorma** | the sequenced bass, the staccato lead |
| **VOCODER** | Sennheiser **VSM 201** (20 bands, 100 Hz to 8 kHz), with a built-in phoneme speaker in the manner of the **Votrax** | the robot voice |
| **POLYMOOG** | Moog **Polymoog 203a** | chords and the "synthetic violin" |
| **ROBODRUMS** | the band's electronic drums: struck analog voices (a modified Maestro Rhythm King, it is said) on Synthanorma-style switch rows | the sequenced drums |

[Try the short **The Robots** study on FM-1 or SMK-37](https://joakimeriksson.github.io/fm1-klingklang/#robots).
Choose the [demo](docs/songs/robots-demo.hbk) for the full lead or the [play-along](docs/songs/robots-play-along.hbk)
to play the hook yourself. Both require [KLINGKLANG 0.3.4](https://github.com/joakimeriksson/fm1-klingklang/releases/tag/v0.3.4) and loop after about 1:43. **Back up KLINGKLANG bank 0
before sending either file.** The study approximates the opening through the first chorus using synthesized sounds.

The Robots (1978), Kraftwerk. Written by Ralf Hütter, Florian Schneider and Karl Bartos. Independent synthesized
cover, no samples from the original recording.

Independent project. Not affiliated with or endorsed by Kraftwerk. Product and artist names belong to their owners.

### Audio processing in 0.3.2

The combined module runs the vocoder on the second core when fm1-dock makes it available.
Bass, keys and drums run on the first core. The mixer waits for the voice before the next tracker step.
If no worker is available the parts run sequentially. This fallback can struggle with dense passages.
The module still identifies as v3 for preset compatibility. Install the 0.3.4 binary for the Robots sounds.

For a matching build use fm1-dock commit `999d5fa1482644dd336a53b0327edabd1b63f027` and
`tools/dock.sh klingklang`. The pack uses a local copy of that revision's pack mixer with the audio split,
and compiles the tracker from fm1-dock.

## What is known about the song's instruments

Only a few things rest on a band member's own account. Karl Bartos (*Der Klang der Maschine*, 2017, and interviews)
says the bass sequence was **Ralf Hütter's Minimoog**, the voice was **Florian Schneider's vocoder**, and *The
Man-Machine* was the first record on which the electronic drums ran from a sequencer. The 2009 remaster credits
list the **Synthanorma** sequencer, a **Polymoog**, an **Orchestron** and a **Votrax** for the album, not for this
song.

The vocoder was most likely the **Sennheiser VSM 201**, though that is not proven. Whether the Votrax is on "The
Robots" is unknown; its well-known uses come with *Computer World* (1981). The drums' sound source (a modified
**Maestro Rhythm King**) and the Synthanorma's step count (16 or 32 steps) are disputed. That is why these modules
offer up to 32 steps.

The Polymoog's "Vox Humana" preset belongs to the later 280a, so it isn't used here. Nothing documents the actual
patch settings of any part. Automatic analyses put the 1978 track at about 115 BPM in D minor, which is the factory
default here.

Sources: [Bartos via readwriterespond.com](https://readwriterespond.com/2025/10/bartos/),
[The Electricity Club on Bartos's book](https://electricityclub.co.uk/karl-bartos-the-sound-of-the-machine/),
MusicRadar's analyses, [eclipsed.de: The Origin of The Man-Machine](https://www.eclipsed.de/en/current/kraftwerk-origin-man-machine),
FACT magazine on Kraftwerk's gear (2017),
[Wikipedia: The Man-Machine](https://en.wikipedia.org/wiki/The_Man-Machine),
[Wikipedia: Kling Klang Studio](https://en.wikipedia.org/wiki/Kling_Klang_Studio).

## The modules

Each one has the whole panel and screen. HOME held for 1.5 s opens fm1-dock's list. Every module keeps four USER
slots in its flash bank (press SAVE), and its settings two seconds after a change.

On fm1-dock 1.1 and later, MINIMOOG, POLYMOOG and VOCODER ask the host for each key's note (`HB_F_ASK`), so the
host's TRANSPOSE and the PLAY add-on's scale lock, arpeggio and steps reach their keys; a key's release ends the note
its press started, even after an OCT change. On an older fm1-dock they play as before. ROBODRUMS' keys pick drums
and steps, not pitches, so it keeps its own. MINIMOOG's and ROBODRUMS' sequencers follow MIDI clock.

**MINIMOOG.** The keys are mono, single trigger, with glide. While the sequence runs, they transpose it from C3.
- **EDIT** steps through OSC 1, OSC 2, OSC 3 and MIXER.
- **GLO** is the FILTER (cutoff, emphasis, contour, keyboard 0/⅓/⅔/full).
- **ENV** is the filter contour, then the loudness contour (attack, decay, sustain, the DECAY switch).
- **LFO** is MODULATION (the wheel, OSC 3 against noise, to pitch, to filter); **FX** is OUTPUT.
- **SEQ** opens the Synthanorma: SELECT moves the step, the knobs set note, gate, accent and tempo. SEQ again is
  the setup (length 1–32, swing). **REC** writes steps from the keys (OCT− a rest, OCT+ a tie); **PLAY** runs the
  sequence.
- **PRESETS** picks the patch, **ALGORITHM** the sequence.
- MIDI: the pitch wheel, CC 1, 74, 71, program change, start and stop; CC 80 runs or stops the sequence; CC 91,
  92 and 95 its tape echo (as POLYMOOG's, below).

**VOCODER.** The keys play the carrier, up to four notes. The first key down says the phrase from its start (**KEYS** RETRIG, on the OUTPUT page); with **KEYS** FREE a phrase already speaking, from a key or **PLAY**, goes on under new notes, detached ones too, and with LOOP on it keeps talking. **PLAY** says it on
the DRONE note when no key is held.
- **ALGORITHM** picks the phrase (KLING KLANG, EINS ZWEI, ROBOTER, COMPUTER, …, and four in English: HELLO,
  TALKING, MACHINES, ANY WORDS).
- **LFO** is VOICE: **MODE** VOCODER (the twenty bands) or LPC (a ten-pole LPC-10 filter at 11 kHz, the keys' carrier
  through it: robotic, and the words easier to hear); **SOURCE** PHONEME (the speakers) or RECORD (phrases encoded by
  `tools/lpc_encode.py`; none are built in). The presets LPC ROBOT and LPC CHOIR are in LPC mode.
- The English phrases come from the **English speaker**: a table of 612 sound pairs (diphones, 25 KB) said by
  Kokoro (`am_michael`), joined at their boundaries and blended where a pair is missing. It covers 90 % of the pairs
  in running English and can say any English text: `tools/tts_text.py` turns words into its code. A speech
  recogniser (Whisper) got 77 % of the words of 44 test sentences, against 1 % for the phoneme speaker.
- **EDIT** is the speaker (phrase, speed, drone); **GLO** the vocoder (band shift, release, sibilance, emphasis);
  **ENV** the carrier (wave, sub-octave, attack, release); **FX** the output (volume, the speaker dry, loop).
- The screen shows the twenty bands live.

**POLYMOOG.** Six voices, velocity sensitive.
- **EDIT** steps through the oscillators, the filter and modulation; **ENV** the loudness and filter contours.
- **GLO** is the three resonators, **FX** the ensemble.

**ROBODRUMS.** The lowest nine keys (F3–C#4) strike KICK, SNARE, TSCHAK, HAT C, HAT O, TOM L, TOM H, CLAVE and
WOOD, and pick that voice. The next nine set an accent at the cursor.
- On the **ROWS** page (**SEQ**), stopped, a key switches its voice's step at the cursor on or off. In REC while
  running, it writes the step that is playing.
- **EDIT** is the picked voice's tune, decay, tone and level; OCT−/OCT+ pick another voice. **ARP** mutes the
  picked voice.
- MIDI: the General MIDI drum notes.

### On an SMK-37

The SMK-37 has the same controls under other names, and the screens use the names of the board they run on. Below
each page, the controls that lead to the other pages are listed, with the current one in red.

| FM-1 | SMK-37 |
| --- | --- |
| EDIT | PARA |
| GLO | GLOBE |
| ENV | CHORD |
| LFO | NOTE REPEAT |
| SAVE | BT |
| HOME (held 1.5 s) | PATCH (held 1.5 s) |
| PLAY / REC | SEQ PLAY / SEQ REC |
| SELECT | K2 |
| ALGORITHM | K3 |
| PRESETS | K4 |
| KNOB1–4 | K5–K8 |
| FX, ARP, SEQ, OCT−/+ | the same |

The middle 27 keys (F3–G5) are the panel's keys. The outer keys play on from them, in the module's octave. The pads
arrive as MIDI notes 36–51 on channel 10, so on ROBODRUMS the GM drum notes among them (36 kick, 38 snare, 39
tschak, 42 and 46 hats, 45 and 50 toms) strike the voices.

## A voice into the FM-1

The FM-1 has no audio input that a module can read. The VOCODER covers that three ways:

1. **Built in.** The phoneme speaker says its phrases on the FM-1 alone.
2. **A real voice over MIDI.** `tools/voice2midi.py` analyses a microphone (`--live`) or a recording (`--wav`) into
   the same twenty bands, 50 times a second. It sends them as channel 16 poly aftertouch (note = band, value =
   level), about 1–3 KB/s, which fits USB, DIN and **BLE MIDI** alike. The FM-1 then puts that voice onto the
   carrier its keys play.

   ```sh
   uv run --with numpy --with sounddevice --with mido --with python-rtmidi tools/voice2midi.py --live --port "FM-1"
   ```

   This was tested offline only: a recording from macOS `say`, through the script and into the module on this
   computer (`--wav … --script …`, then `tools/host.sh vocoder SCRIPT`). It has not yet been run live, or over BLE,
   on a device.
3. **USB audio into the FM-1** would need new work in fm1-dock's host: an audio OUT endpoint beside the existing
   IN, and a host call for modules. That isn't built.

## Install on an FM-1 or SMK-37

The simplest way: on [fm1-dock's page](https://joakimeriksson.github.io/fm1-dock/#install) (Chrome or Edge, the unit on
USB), pick the **KLINGKLANG** package and install fm1-dock 1.1.0 or later: the unit starts in KLINGKLANG with
MASCHINEN-ZEIT (`fm1-dock-X.Y.Z-klingklang.fwsc` and its `-smk37` packages on
[fm1-dock's releases](https://github.com/joakimeriksson/fm1-dock/releases/latest)). On fm1-dock 1.1 with another
package, add KLINGKLANG from the page's catalog.

The four synths one by one, on the computer the unit is plugged into (USB data cable, fm1-dock 1.0 or later running on it; `gh` and `uv`
installed):

```sh
gh repo clone joakimeriksson/fm1-klingklang && cd fm1-klingklang
tools/deploy.sh            # checks the unit, deploys all four, lists what is on it
```

It takes the `.dock` files from the latest release and clones fm1-dock beside it for its `tools/dock.py`.
`tools/deploy.sh --port NAME` picks the MIDI port; `tools/deploy.sh vocoder` deploys one. Or add the files from
the release by hand with fm1-dock's page (Chrome or Edge, "Your own module"). Then hold HOME to pick a module.

## All four at once: the KLINGKLANG pack

`modules/klingklang` is one module that runs all four together, each on its own MIDI channel (MINIMOOG 1, VOCODER
2, POLYMOOG 3, ROBODRUMS 10), with fm1-dock's tracker sending them its notes and its clock (MINIMOOG's and
ROBODRUMS' sequencers follow it). It is only a `module.cfg` with a `parts =` line; fm1-dock's `modules/lib/pack.c`
does the rest, so it builds only with an fm1-dock that has packs ([fm1-dock #157](https://github.com/joakimeriksson/fm1-dock/pull/157));
`tools/dock.sh` passes it over otherwise. Inside the pack the four start from their defaults (no USER slots), and
there are no part levels yet. In fm1-emu, all four playing: 60 % of a block at worst, no overruns.

**Four songs for it**, all this repository's own, in the Kling Klang manner (none a transcription of a record):

| Song | Key, tempo | What plays |
|---|---|---|
| `songs/santas.hbk` WE ARE THE SANTAS | A minor, 120 BPM, 2:20 | The song carries a recorded laugh for KLINGKLANG 0.3.1. On 0.3.0 the English voice sings the same lines. [Add your own recording](songs/recordings/README.md). |
| `songs/maschinen-zeit.hbk` MASCHINEN-ZEIT | D minor, 112 BPM | ROBODRUMS' and MINIMOOG's own sequencers on the tracker's clock, POLYMOOG's strings, brass and vibes, the VOCODER singing English words in LPC mode |
| `songs/automat.hbk` AUTOMAT | A minor, 118 BPM, 1:58 | a vending machine counting in ones and noughts: CALC BLEEPs, RING HITs, ROBO SWEEP's bass, VIBES off the beat, a HARPSI hook in the echo, three verses and "Automat" |
| `songs/satellit.hbk` SATELLIT | E minor, 100 BPM, 1:55 | a satellite circling in the dark: WIND NOISE, VIBES signals in the echo, OCTAVE BASS, the ORCHESTRON's choir, ZAP RISEs into the chorus, "Hoerst du mich?" |

**Load one from the web**: on fm1-dock's page (Chrome or Edge, the unit on USB), the **Presets** box under the room
meter: **Restore from a file…**, pick the song's `.hbk` (from the release). Or
`uv run --with python-rtmidi ../fm1-dock/tools/dock.py bank-put songs/automat.hbk KLINGKLANG`. Either way, then pick
another module and KLINGKLANG again (the pack reads its song when it starts). To play it: on an FM-1, SEL four times
(past the four synths) to the tracker's page, GLO for the song, PLAY; on an SMK-37 the same with SCALE and GLOBE
(and SEQ PLAY). The pack needs fm1-dock 1.1.0 or later: on 1.0.x an FM-1
runs out of time (it loads and plays on 1.0.1, but overruns). Switch the EFFECT off with KLINGKLANG: four synths
and an insert effect are too much for one block. Each song sets its own balance in its first bar (CC 7 to each
part, 100 = the patch's level; the voice at 120, the others at 90); the MIX page trims on top. `tools/song.py --song NAME` writes them; `tools/smk_install.sh [SONG.hbk]` puts the pack and a song on a
unit in one go (a backup first, the song read back after). AUTOMAT and SATELLIT play everything from the tracker
(their first row sends CC 80 = 0, which stops MINIMOOG's and ROBODRUMS' own sequencers) and need fm1-dock's PKS2
songs (below).

**The sounds the songs use.** MINIMOOG has a ring modulator (OSC 1 x OSC 2, RING MOD on its OUTPUT page) and
twenty-three patches: besides the basses and leads, ROBO SWEEP (a resonant bass that sweeps down on every note), SLOW
SWEEP, WAH WOBBLE, RING BELL, RING SWEEP, METAL CLANG, WIND NOISE, SPACE GLIDE, CALC BLEEP, ZAP RISE (a resonant
climb), DEEP SWELL and RING HIT, and the three sounds of the start of "The Robots": ROBO ZAP (the filter alone,
oscillating, rising from C4), ROBO DRONE (a low saw under a resonant filter that falls) and ROBO SEQ (the short,
bright sequence bass). POLYMOOG has an ORCHESTRON choir, ROBO BEEP and ROBO BUZZ (the beeps over that drone) and a
tape echo (CC 91 its level, 92 its time in 3 ms steps, 95 its repeats; off until a song or a controller sets it);
MINIMOOG has the same echo on the same CCs. The VOCODER's KEYS has a third mode, CUE: the
keys only give the pitch and a song's CC 75 says each line (127: the song's next line, 126: back to its first;
CC 76 sets KEYS, CC 77 the speaker's speed).

**Words in a song.** On an fm1-dock whose pack has PKS2 songs (16 patterns, 128 places, about four minutes at 123
BPM), a song carries up to 24 words that the pack hands to the VOCODER when it starts (its `data()`: `'w'` clears,
`'W'` index text); CC 75 64 + i has the VOCODER say word i. In `tools/song.py` a lyric line is written in plain words
(`s.word("ICH BIN EIN AUTOMAT")`) and becomes phonemes through its `LEX`, a word list to add to. A song also carries
each line as written (an optional block after the words, 24 bytes a line: 8024-byte songs), which the pack hands
over as `'T'` index text, and the VOCODER's screen shows the line it is singing (SONG WORD and its number without;
`song.py --no-text` leaves the block out, `VC_WORD_TEXT 0` builds the VOCODER without it). That needs the pack from
fm1-dock after [#166](https://github.com/joakimeriksson/fm1-dock/pull/166) (the release's `klingklang.dock` has it):
an older pack takes only 7448-byte songs. The VOCODER also
has DJ, ZH and EI among its phonemes now, and a voiced / unvoiced switch after the VSM 201's: while its voice
hisses, that share of the carrier is a soft (pink, lowpassed) noise, so the consonants are hiss, not the keys' buzz
(SIBIL sets how far).

**Films of it.** `tools/film/release.py` makes the release films (a short announcement and a three-minute tutorial)
from fm1-emu runs on the FM-1 (in 3D, fm1-emu's model) and the SMK-37; `tools/film/short.py` an upright YouTube
Short of MASCHINEN-ZEIT on the FM-1, the VOCODER singing with its words on its screen and under it.

**A film of it.** `tools/film/make.sh` builds fm1-dock's SMK-37 firmware and the pack, loads both and the song into
an emulated SMK-37 (fm1-emu, over its emulated USB), and films the four instruments and the song with captions:
`build/film/klingklang-smk37.mp4`. Needs fm1-emu beside this repository (built), Docker, uv and ffmpeg.

## Build and check

Beside an [fm1-dock](https://github.com/joakimeriksson/fm1-dock) checkout (`../fm1-dock`, or set `FM1_DOCK`):

| | |
| --- | --- |
| `tools/host.sh MODULE tests/scripts/MODULE.txt` | the module on this computer, against a fake host (`tests/kk_host.c`), with the sanitizers: `build/host/MODULE.wav` and screens as PNG. Needs no toolchain. `KK_BOARD=smk37` draws the SMK-37's names |
| `tools/dock.sh [MODULE …]` | builds for the FM-1 with fm1-dock's `tools/hbmod.py`, using JieLi's toolchain (`tools/get_toolchain.sh` in fm1-dock) through Docker on a Mac (colima with Rosetta works) |
| `tools/emu.sh MODULE MS KEYS` | deploys the `.dock` into fm1-dock 1.0.1's empty release in fm1-emu (`build/fw/`, from the fm1-dock releases) and plays it: `build/emu/MODULE/audio.wav`, `panel.png`, the worst render block |
| `tools/pack.sh` | the pack: `build/pack/*.dock`, their checksums and `catalog/klingklang.json` (entries for fm1-dock's catalog) |
| `tools/tts_corpus.py`, `tools/tts_build.py`, `tools/tts_text.py` | the English speaker: Kokoro says every sound pair, the table (`modules/vocoder/vc_tts.h`) is built from them, and English text becomes its code |
| `tools/lpc_encode.py` | recordings into LPC-10 phrases (`modules/vocoder/vc_lpc.h`, empty as shipped) |
| `tools/spectrogram.py`, `tools/levels.py`, `tools/vowels.py` | how this was listened to: a spectrogram, peak and RMS per slice, the vocoder's vowels band by band |

In fm1-emu (fm1-dock 1.0.1, empty dock), with no overruns:

| module | worst block (emulator) | code |
| --- | --- | --- |
| MINIMOOG | 6.6 % (sequence running) | 14.8 KB |
| VOCODER | 20.1 % (three-note chord, speaking) | 10.4 KB |
| POLYMOOG | 19.4 % (six-note chords) | 10.5 KB |
| ROBODRUMS | 9.9 % (pattern and live hits) | 9.7 KB |

ORRERY's notes put the device at about 1.5 times the emulator's figures. All four deploy into one dock side by side
(slots 1–4) and start. **None of this has run on a real FM-1 yet.**

The VOCODER runs at 22.05 kHz inside and is interpolated up to 44.1 kHz. Everything it makes lies under 8 kHz,
and the halved rate halves its cost.

Notes on time: fm1-dock hands MIDI over while it draws too, to a module with `HB_F_DRAW_MIDI` (fm1-dock 1.2.1 and later; older
ones pass the flag over). So `midi()` and all it calls draws, loads and saves nothing, and what must do that waits for the
draw's end. In an fm1-dock checkout `tests/midi_late_test.py MODULE.dock` says how long a note waits with the screen busy
(the limit is 8 ms): run it before a release. The rules are in fm1-dock's `docs/RESPONSIVE.md`.

## Licence

GPL-3.0-only (`LICENSE`), as fm1-dock. The GPL covers this project's own code. The Robots remains the property of its
rights holders and is not licensed under it; that includes the composition as it appears in the demo, the play-along
and the practice loop.

`modules/lib/kk_dsp.h` carries the exp2 table, soft clip, PolyBLEP and
analog envelope of fm1-dock's ARP 2600 module, by the same author. The VOCODER's English speaker (`vc_tts.h`) is
measured from speech by Kokoro-82M (hexgrad, Apache-2.0; `tools/tts_corpus.py`), and `tools/tts_text.py` spells
words with the CMU Pronouncing Dictionary (cmudict, BSD-2-Clause).
