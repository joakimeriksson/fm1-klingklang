#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Songs for the KLINGKLANG pack's tracker (fm1-dock modules/lib/pack.c), as .hbk files for `dock.py bank-put`.

  uv run --with cmudict tools/song.py [--no-text] [--song maschinen-zeit | automat | satellit] [-o build/klingklang-song.hbk]
  uv run --with cmudict --with numpy --with scipy tools/song.py --song santas -o songs/santas.hbk
  uv run --with python-rtmidi ../fm1-dock/tools/dock.py bank-put songs/automat.hbk KLINGKLANG

The tracker's four tracks play the pack's first four parts: MINIMOOG (1), VOCODER (2), POLYMOOG (3), ROBODRUMS (10).
In MASCHINEN-ZEIT its PLAY also starts MINIMOOG's and ROBODRUMS' own sequencers on the tracker's clock: the bass line
and the drum pattern come from them, a note on the MINIMOOG track transposing the bass line (note - 48), and the
VOCODER, in LPC mode (a program change in the first row), sings the song's English words (PKS2, the English speaker:
a word starting with '~') with CC 75, each on its cell's chord, the mix set so the voice sits above the band.
AUTOMAT and SATELLIT (PKS2, English, the VOCODER in LPC ROBOT as in MASCHINEN-ZEIT: its band vocoder with the old
phoneme speaker took twice the time, past a block on an FM-1) play
everything from the tracker (CC 80 0 stops the parts' own sequencers in the first row), change the MINIMOOG's and
POLYMOOG's patches as they go (a program change before a row's note), set the POLYMOOG's echo, and carry their words:
the VOCODER in CUE mode says each line where the song says so (Band).

The songs, all this repository's own, written in the Kling Klang manner, none a transcription of any record:
MASCHINEN-ZEIT (D minor, 112 BPM), AUTOMAT (A minor, 118 BPM) and SATELLIT (E minor, 100 BPM)."""
import argparse, struct, sys, zlib
from pathlib import Path

T_ROWS, T_PATS, T_ORDER, T_NOTES, T_OFF, T_PC = 16, 8, 16, 3, 0xFF, 128
MAGIC = 0x31534B50                              # "PKS1"
MM, VC, PM, RD = 0, 1, 2, 3                     # the tracks
PH = {"KLING KLANG": 0, "EINS ZWEI": 1, "ROBOTER": 2, "COMPUTER": 3, "MASCHINE": 4, "ELEKTRONIK": 5, "ACHTUNG": 6,
      "HALLO": 7, "ONE TWO": 8, "I AM A MACHINE": 9, "SYSTEM": 10, "VOWELS": 11, "ROBOT": 12}
KICK, SNARE, TSCHAK, HATC, HATO, TOML, TOMH, CLAVE, WOOD = 36, 38, 39, 42, 46, 45, 50, 75, 76   # ROBODRUMS' notes
RUN = 80                                        # CC 80: MINIMOOG's / ROBODRUMS' own sequencer run (127) or stopped (0)
PMP = {"SYN VIOLIN": 0, "STRINGS 2": 1, "VOX FLOAT": 2, "ORGAN": 3, "BRASS": 4, "PIANO": 5, "VIBES": 6, "HARPSI": 7,
       "ORCHESTRON": 8, "ROBO BEEP": 9, "ROBO BUZZ": 10, "ROBO LEAD": 11}
MMP = {"ROBOT BASS": 0, "STACCATO": 1, "OCTAVE BASS": 2, "THIN LEAD": 3, "WHISTLE": 4, "FAT UNISON": 5, "ZAP DRUM": 6,
       "LOOP GROWL": 7, "ROBO SWEEP": 8, "SLOW SWEEP": 9, "WAH WOBBLE": 10, "RING BELL": 11, "RING SWEEP": 12,
       "METAL CLANG": 13, "WIND NOISE": 14, "SPACE GLIDE": 15, "CALC BLEEP": 16, "ZAP RISE": 17, "DEEP SWELL": 18,
       "RING HIT": 19, "ROBO ZAP": 20, "ROBO DRONE": 21, "ROBO SEQ": 22}
def pc(name): return (T_PC, PMP[name])          # a POLYMOOG cell's FX: its patch, before the row's notes
def mpc(name): return (T_PC, MMP[name])         # a MINIMOOG cell's

# the chords: POLYMOOG's an octave and a bit up, the VOCODER's low (its carrier), the bass line's transposition
CH = {
    "Dm": dict(pm=(62, 65, 69), vc=(50, 53, 57), mm=48),
    "Bb": dict(pm=(58, 62, 65), vc=(46, 50, 53), mm=44),
    "C":  dict(pm=(60, 64, 67), vc=(48, 52, 55), mm=46),
    "A":  dict(pm=(61, 64, 69), vc=(45, 49, 52), mm=43),
    "Gm": dict(pm=(62, 67, 70), vc=(43, 46, 50), mm=41),
}


# PKS2 (fm1-dock's pack.c from its "longer songs and words" change): 16 patterns, 128 places, and up to 24 words
# that the pack hands to one part (data() 'W'), here the VOCODER, part 1; CC 75 64 + i picks word i
PKS2, PKS2_PATS, PKS2_ORDER, PKS2_WORDS, WORD_LEN, VOCODER_PART = 0x32534B50, 16, 128, 24, 48, 1
TEXT_LEN = 24                                   # a word as written (for the VOCODER's screen; after the words, optional)

# the words, in the VOCODER's phoneme codes (vc_engine.c VC_CODES: no TH, so T or D; English v as V, ch as T SH):
# a lyric line in plain words becomes its phrase (words()); a word that is not here is an error, so add it here
LEX = {
    "ICH": "IH CH", "BIN": "B IH N", "EIN": "A I N", "AUTOMAT": "A U T O M A: T", "ARBEITE": "A R B A I T @",
    "TAG": "T A: K", "UND": "UH N T", "NACHT": "N A X T", "EINS": "A I N S", "NULL": "N UH L", "IST": "IH S T",
    "MEIN": "M A I N", "GEDICHT": "G @ D IH CH T", "RECHNE": "R EH CH N @", "OHNE": "O: N @", "LICHT": "L IH CH T",
    "MUENZE": "M Y N TS @", "REIN": "R A I N", "DRUECK": "D R Y K", "DEN": "D E: N", "KNOPF": "K N OH P F",
    "DIE": "D I:", "MASCHINE": "M A SH I: N @", "DENKT": "D EH NG K T", "FUER": "F Y: R", "DICH": "D IH CH",
    "SATELLIT": "Z A T @ L I: T", "KREISE": "K R A I Z @", "UM": "UH M", "WELT": "V EH L T", "IM": "IH M",
    "DUNKEL": "D UH NG K @ L", "ZEIT": "TS A I T", "SENDE": "Z EH N D @", "DEINE": "D A I N @",
    "STIMME": "SH T IH M @", "VON": "F OH N", "STADT": "SH T A T", "ZU": "TS U:", "ERDE": "E: R D @",
    "LEUCHTET": "L OH I CH T @ T", "BLAU": "B L A U", "HOERE": "H OE: R @", "ALLES": "A L @ S", "GENAU": "G @ N A U",
    "HOERST": "H OE: R S T", "DU": "D U:", "MICH": "M IH CH",
}


# English words CMUdict lacks, in the English speaker's code (tools/tts_text.py)
EN_LEX = {"KLING": "klI1a", "KLANG": "klA1a", "AUTOMAT": "O1tZmQ2t"}


def words(line, english=False):
    """a lyric line as the VOCODER's phrase. German ("ICH BIN EIN AUTOMAT"): its words' phonemes (LEX) for the
    phoneme speaker, a short pause between. English ("I AM A MACHINE"): the English speaker's code ('~' ...,
    tools/tts_text.py, CMUdict's words and EN_LEX's)"""
    if english:
        import tts_text
        text = "~" + " ".join(EN_LEX[w] if w in EN_LEX else tts_text.code(w)[1:] for w in line.upper().split())
        if len(text) >= WORD_LEN:
            raise SystemExit(f"song.py: {line!r} is {len(text)} characters as code, {WORD_LEN - 1} at most: split it")
        return text
    try:
        text = " _ ".join(LEX[w] for w in line.upper().split()) + " ,"
    except KeyError as e:
        raise SystemExit(f"song.py: no phonemes for {e} (add it to LEX)")
    if len(text) >= WORD_LEN:
        raise SystemExit(f"song.py: {line!r} is {len(text)} characters as phonemes, {WORD_LEN - 1} at most: split it")
    return text


class Song:
    def __init__(self, bpm, pks2=False, english=False):
        self.bpm, self.order, self.pks2, self.lyrics, self.english = bpm, [], pks2, [], english
        n = PKS2_PATS if pks2 else T_PATS
        self.lens = [16] * n
        self.c = [[[None] * 4 for _ in range(T_ROWS)] for _ in range(n)]

    def word(self, line):
        """the CC 75 value that has the VOCODER say this lyric line (a song word, PKS2)"""
        if line not in self.lyrics:
            if len(self.lyrics) == PKS2_WORDS:
                raise SystemExit(f"song.py: more than {PKS2_WORDS} lyric lines")
            words(line, self.english)
            self.lyrics.append(line)
        return 64 + self.lyrics.index(line)

    def cell(self, p, row, tr, notes=(), vel=100, cc=None, off=False):   # cc: (CC, value) or pc(patch)
        self.c[p][row][tr] = (tuple(notes), vel, cc, off)

    def chord(self, p, row, name, pm_vel=70, phrase=None, voc=True, bass=True, pm=True):
        ch = CH[name]
        if bass:
            self.cell(p, row, MM, (ch["mm"],))
        if pm:
            self.cell(p, row, PM, ch["pm"], pm_vel)
        if voc:
            self.cell(p, row, VC, ch["vc"], 110, (75, self.say(phrase)) if phrase else None)

    def say(self, phrase):
        """CC 75's value for a phrase: a song word in an English song, else the built-in phrase"""
        return self.word(phrase) if self.english else PH[phrase]

    def bytes(self, text=True):
        if self.pks2:
            return self.bytes2(text)
        out = bytearray(struct.pack("<IBB2x", MAGIC, self.bpm, len(self.order)))
        out += bytes(self.lens) + bytes(self.order + [0] * (T_ORDER - len(self.order)))
        for p in range(T_PATS):
            for r in range(T_ROWS):
                for t in range(4):
                    x = self.c[p][r][t]
                    if x is None:
                        out += bytes(6)
                        continue
                    notes, vel, cc, off = x
                    n = [T_OFF, 0, 0] if off else (list(notes) + [0] * T_NOTES)[:T_NOTES]   # (no notes: FX only)
                    fxc, fxv = cc if cc else (0, 0)
                    out += bytes(n + [vel if not off and notes else 0, fxc, fxv])
        assert len(out) == 3104, len(out)
        return bytes(out)

    def cells(self):
        out = bytearray()
        for p in range(len(self.c)):
            for r in range(T_ROWS):
                for t in range(4):
                    x = self.c[p][r][t]
                    if x is None:
                        out += bytes(6)
                        continue
                    notes, vel, cc, off = x
                    n = [T_OFF, 0, 0] if off else (list(notes) + [0] * T_NOTES)[:T_NOTES]
                    fxc, fxv = cc if cc else (0, 0)
                    out += bytes(n + [vel if not off and notes else 0, fxc, fxv])
        return out

    def bytes2(self, text=True):
        """PKS2: magic, bpm, n_order, w_part, n_words, len[16], order[128], cells[16][16][4], words[24][48] = 7448 B;
        with text, the words as written after them (text[24][24], 8024 B in all): the VOCODER shows them as it sings"""
        assert 1 <= len(self.order) <= PKS2_ORDER
        out = bytearray(struct.pack("<IBBBB", PKS2, self.bpm, len(self.order), VOCODER_PART if self.lyrics else 0xFF,
                                    len(self.lyrics)))
        out += bytes(self.lens) + bytes(self.order + [0] * (PKS2_ORDER - len(self.order)))
        out += self.cells()
        for i in range(PKS2_WORDS):
            out += words(self.lyrics[i], self.english).encode().ljust(WORD_LEN, b"\0") if i < len(self.lyrics) else bytes(WORD_LEN)
        assert len(out) == 7448, len(out)
        if text:
            for i in range(PKS2_WORDS):
                t = self.lyrics[i].upper().encode() if i < len(self.lyrics) else b""
                if len(t) >= TEXT_LEN:
                    raise SystemExit(f"song.py: {self.lyrics[i]!r} is {len(t)} characters, {TEXT_LEN - 1} at most")
                out += t.ljust(TEXT_LEN, b"\0")
            assert len(out) == 8024, len(out)
        return bytes(out)


LPC_MIX = {MM: 60, VC: 127, PM: 55, RD: 65}     # MASCHINEN-ZEIT's balance: the English voice over the band
LPC_ROBOT = 6                                   # the VOCODER's preset (vc_presets.h): LPC mode, the clearest words


def maschinen_zeit():
    """MASCHINEN-ZEIT, in English: the VOCODER in LPC ROBOT sings its words with the English speaker (vc_tts.h)"""
    s = Song(112, pks2=True, english=True)
    # POLYMOOG over the VOCODER: an octave and more above its low carrier chords, velocity 65..90, its patch set in
    # each section's first row (the pack sends the program change before the row's notes)
    # 0: the intro, the bass line and the drums; the VOCODER to LPC ROBOT, then the name on Dm, a 16th late; a soft
    # VOX FLOAT pad under it
    s.cell(0, 0, MM, (48,))
    s.cell(0, 0, VC, (), cc=(T_PC, LPC_ROBOT))
    s.cell(0, 1, VC, CH["Dm"]["vc"], 110, (75, s.say("KLING KLANG")))
    s.cell(0, 0, PM, (62, 65, 69), 62, pc("VOX FLOAT"))
    s.cell(0, 12, VC, off=True)
    balance(s, 0, LPC_MIX)                      # (the balance: CC 7, the voice on top)
    # 1: verse, Dm: SYN VIOLIN held the whole pattern; MACHINE, then COMPUTER
    s.cell(1, 0, MM, (48,))
    s.cell(1, 0, PM, (62, 65, 69), 75, pc("SYN VIOLIN"))
    s.cell(1, 0, VC, CH["Dm"]["vc"], 110, (75, s.say("MACHINE")))
    s.cell(1, 7, VC, off=True)
    s.cell(1, 8, VC, CH["Dm"]["vc"], 110, (75, s.say("COMPUTER")))
    s.cell(1, 15, VC, off=True)
    # 2: verse, Bb then C, half a pattern each: ROBOTS, ELECTRONIC; the violin climbs to the top note
    s.cell(2, 0, PM, (58, 62, 65), 75, pc("SYN VIOLIN"))
    s.chord(2, 0, "Bb", phrase="ROBOTS", pm=False)
    s.cell(2, 7, VC, off=True)
    s.cell(2, 8, PM, (60, 64, 67), 80)
    s.chord(2, 8, "C", phrase="ELECTRONIC", pm=False)
    # 3: the hook, Dm: I AM A MACHINE; BRASS stabs on the off-beats, each cut short
    s.cell(3, 0, MM, (48,))
    s.cell(3, 0, PM, off=True, cc=pc("BRASS"))
    s.cell(3, 0, VC, CH["Dm"]["vc"], 110, (75, s.say("I AM A MACHINE")))
    for r, ch in ((2, (65, 69, 74)), (6, (65, 69, 74)), (10, (67, 70, 74)), (14, (64, 69, 73))):
        s.cell(3, r, PM, ch, 88)
        s.cell(3, r + 1, PM, off=True)
    s.cell(3, 14, VC, off=True)
    # 4: Gm then A: STRINGS 2 swells; ROBOT twice, the A pulling back to Dm
    s.cell(4, 0, PM, (62, 67, 70), 72, pc("STRINGS 2"))
    s.chord(4, 0, "Gm", phrase="ROBOT", pm=False)
    s.cell(4, 7, VC, off=True)
    s.cell(4, 8, PM, (61, 64, 69), 85)
    s.chord(4, 8, "A", phrase="ROBOT", pm=False)
    s.cell(4, 15, VC, off=True)
    # 5: the break: VIBES arpeggiate Dm in eighths while the voice counts: ONE TWO THREE FOUR
    s.cell(5, 0, MM, (48,))
    s.cell(5, 0, VC, CH["Dm"]["vc"], 110, (75, s.say("ONE TWO THREE FOUR")))
    for i, n in enumerate((62, 65, 69, 74, 69, 65, 62, 65)):
        s.cell(5, 2 * i, PM, (n,), 80, pc("VIBES") if i == 0 else None)
    s.cell(5, 15, VC, off=True)
    # 6: the end: VOX FLOAT on Dm, ATTENTION, then everything lets go
    s.cell(6, 0, MM, (48,))
    s.cell(6, 0, PM, (62, 65, 69), 70, pc("VOX FLOAT"))
    s.cell(6, 0, VC, CH["Dm"]["vc"], 110, (75, s.say("ATTENTION")))
    s.cell(6, 8, VC, off=True)
    s.cell(6, 12, PM, off=True)
    s.order = [0, 0, 1, 2, 1, 2, 3, 4, 5, 1, 2, 3, 4, 3, 6]
    return s


MIX = {MM: 90, VC: 120, PM: 90, RD: 90}         # a song's balance: CC 7 per part (100 = as its patch), the voice forward


BAL_ROW = {MM: 1, VC: 4, PM: 7, RD: 1}          # rows of a song's first bar that its set-up and notes leave free


def balance(s, p, mix=MIX):
    for t, v in mix.items():
        assert s.c[p][BAL_ROW[t]][t] is None, f"balance: row {BAL_ROW[t]} of track {t} is taken"
        s.cell(p, BAL_ROW[t], t, (), cc=(7, v))


class Band:
    """the four tracks of a PKS2 song as a band: the machine beat, the bass in eighths, the VOCODER in CUE mode (its
    notes only the pitch; a song's CC 75 says each line: 127 the next verse line in order, 64 + i a fixed one)"""
    def __init__(self, s):
        self.s = s

    def setup(self, p, echo=(45, 122, 50), mix=MIX):   # a song's first bar: the parts' own sequencers off, the
        s = self.s                              # VOCODER's ROBOT VOICE in CUE, its lines from the first and a little
        s.cell(p, 0, MM, (), cc=(RUN, 0)); s.cell(p, 0, RD, (), cc=(RUN, 0))   # faster, the POLYMOOG's echo; the
        self.mix = mix                                                         # balance last (Band.done)
        s.cell(p, 0, VC, (), cc=(T_PC, LPC_ROBOT)); s.cell(p, 1, VC, (), cc=(76, 127)); s.cell(p, 2, VC, (), cc=(75, 126))
        s.cell(p, 3, VC, (), cc=(77, 96))
        s.cell(p, 1, PM, (), cc=(91, echo[0])); s.cell(p, 3, PM, (), cc=(92, echo[1])); s.cell(p, 5, PM, (), cc=(95, echo[2]))

    def beat(self, p, full=False, fill=False, light=False):
        for r in range(16):
            if fill and r >= 12:
                self.s.cell(p, r, RD, ((TOMH,), (TOMH,), (TOML,), (TOML, KICK))[r - 12], 100)
                continue
            if r % 4 == 0:
                n, v = ((KICK, TSCHAK) if r in (4, 12) else (KICK, HATC)), 115
            elif r % 4 == 2:
                n, v = ((HATO,) if full else (HATC,)), 95
            elif light:
                continue
            else:
                n, v = ((HATC, CLAVE) if full and r in (3, 11) else (HATC,)), 60
            self.s.cell(p, r, RD, n, v)

    def bass(self, p, notes, patch=None, row=0):   # eighths, as they sound (the MINIMOOG's 16' an octave down)
        for i, n in enumerate(notes):
            self.s.cell(p, row + 2 * i, MM, (n + 12,), 100, mpc(patch) if patch and i == 0 else None)

    def arp(self, p, notes, patch=None, vel=72, step=2):
        for i, n in enumerate(notes):
            self.s.cell(p, step * i, PM, (n,), vel, pc(patch) if patch and i == 0 else None)

    def voice(self, p, row, chord, line=None, nxt=False):
        self.s.cell(p, row, VC, chord, 115, (75, self.s.word(line)) if line else (75, 127) if nxt else None)

    def next_line(self, p, row):
        self.s.cell(p, row, VC, (), cc=(75, 127))


def automat():
    """AUTOMAT (A minor, 118 BPM), this repository's own: a vending machine that counts in ones and noughts. CALC
    BLEEPs and ring-modulated hits, ROBO SWEEP's bass, VIBES struck off the beat, a HARPSI hook in its echo, the
    voice in CUE: three verses, the chorus "Automat", and a bridge of the arpeggio alone. 58 bars, 1:58"""
    s = Song(118, pks2=True, english=True)
    s.lyrics = ["I AM", "THE AUTOMAT", "I WORK ALL DAY", "I WORK ALL NIGHT",
                "ONE AND ZERO", "IS MY POEM", "I CALCULATE", "WITHOUT LIGHT",
                "PUT A COIN IN", "AND PRESS THE BUTTON", "THE MACHINE", "THINKS FOR YOU",
                "AUTOMAT AUTOMAT", "ONE ZERO ONE ZERO"]
    b = Band(s)
    vc = {"Am": (45, 48, 52), "F": (45, 48, 53), "G": (47, 50, 55), "Dm": (45, 50, 53)}
    # 0 the intro: no beat, the machine wakes: CALC BLEEPs (A5 E6 C6 A5, then up), a RING HIT at the bar's end
    b.setup(0)
    for r, n in ((2, 81), (4, 88), (6, 84), (8, 81), (10, 84), (12, 88)):
        s.cell(0, r, MM, (n,), 100, mpc("CALC BLEEP") if r == 2 else None)
    s.cell(0, 14, MM, (69,), 110, mpc("RING HIT"))
    # 1 its second bar: the bleeps answered lower, VIBES ringing in the echo, "Automat" from the bar's middle
    for r, n in ((0, 76), (2, 72), (4, 69), (6, 72)):
        s.cell(1, r, MM, (n,), 100, mpc("CALC BLEEP") if r == 0 else None)
    s.cell(1, 7, MM, off=True)
    b.arp(1, (69, 76, 81, 76), "VIBES", 66, step=4)
    b.voice(1, 8, vc["Am"], "AUTOMAT AUTOMAT")
    # 2, 3 the groove: Am Am | F G; ROBO SWEEP's octave bass, VIBES struck off the beat
    b.beat(2, full=True); b.bass(2, (33, 45, 33, 45, 33, 45, 43, 45), "ROBO SWEEP")
    b.beat(3, full=True); b.bass(3, (29, 41, 29, 41, 31, 43, 31, 43))
    for p, chords in ((2, ((57, 60, 64), (57, 60, 64))), (3, ((57, 60, 65), (55, 59, 62)))):
        for r in (2, 6, 10, 14):
            s.cell(p, r, PM, chords[r // 8], 64, pc("VIBES") if (p, r) == (2, 2) else None)
    # 4, 5 the verse: Am | F G, the bass pulsing on ROBOT BASS, the voice saying the next line's halves (rows 0, 8)
    b.beat(4, light=True); b.bass(4, (33,) * 8, "ROBOT BASS")
    b.voice(4, 0, vc["Am"], nxt=True); b.next_line(4, 8)
    b.beat(5, light=True, fill=True); b.bass(5, (29,) * 4 + (31,) * 2)
    b.voice(5, 0, vc["F"]); b.voice(5, 8, vc["G"])
    s.cell(4, 0, PM, (57, 64), 48, pc("ORCHESTRON")); s.cell(5, 0, PM, (57, 65), 48); s.cell(5, 8, PM, (55, 62), 48)
    # 6, 7 the chorus: F G | Am; "Automat" on F, the HARPSI hook rising A4 C5 F5 | B4 D5 G5, falling E5 D5 C5 B4 C5 A4
    b.beat(6, full=True); b.bass(6, (29, 41, 29, 41, 31, 43, 31, 43), "ROBO SWEEP")
    b.voice(6, 0, vc["F"], "AUTOMAT AUTOMAT"); b.voice(6, 8, vc["G"])
    for r, n in ((0, 69), (2, 72), (4, 77), (8, 71), (10, 74), (12, 79)):
        s.cell(6, r, PM, (n,), 80, pc("HARPSI") if r == 0 else None)
    b.beat(7, full=True); b.bass(7, (33, 45, 33, 45, 33, 45, 40, 43))
    b.voice(7, 0, vc["Am"])
    for r, n in ((0, 76), (2, 74), (4, 72), (6, 71), (8, 72), (12, 69)):
        s.cell(7, r, PM, (n,), 80)
    s.cell(7, 15, PM, off=True)
    # 8..11 the bridge, no beat: Am | F | G | Am, the HARPSI arpeggio alone in its echo, DEEP SWELL on the roots,
    # "eins null eins null" over F and G; METAL CLANG at the end, back into the beat
    arps = {8: (57, 60, 64, 69, 64, 60, 57, 60), 9: (57, 60, 65, 69, 65, 60, 57, 60),
            10: (55, 59, 62, 67, 62, 59, 55, 59), 11: (57, 60, 64, 69, 72, 69, 64, 60)}
    roots = {8: 45, 9: 41, 10: 43, 11: 45}
    for p in (8, 9, 10, 11):
        b.arp(p, arps[p], "HARPSI" if p == 8 else None, 70)
        s.cell(p, 0, MM, (roots[p] + 12,), 100, mpc("DEEP SWELL") if p == 8 else None)
    b.voice(8, 0, vc["Am"]); b.voice(9, 0, vc["F"], "ONE ZERO ONE ZERO"); b.voice(10, 0, vc["G"])
    b.voice(11, 0, vc["Am"], "ONE ZERO ONE ZERO")
    s.cell(11, 14, MM, (57,), 110, mpc("METAL CLANG"))
    intro, groove, verse = [0, 1] * 2, [2, 3], [4, 5] * 2
    chorus = lambda n: [6, 7] * n
    s.order = (intro + groove * 4 + verse + chorus(2) + groove * 2 + verse + chorus(3) + groove + [8, 9, 10, 11] * 2
               + verse + chorus(4) + [0, 1])
    balance(s, 0, b.mix)
    return s


def satellit():
    """SATELLIT (E minor, 100 BPM), this repository's own: a satellite circling in the dark, sending the voices on.
    WIND NOISE and VIBES signals in the echo, OCTAVE BASS pulsing, the ORCHESTRON's choir, a ZAP RISE into each
    chorus, the voice in CUE; the chorus "Satellit", a bridge asking "hoerst du mich?". 48 bars, 1:55"""
    s = Song(100, pks2=True, english=True)
    s.lyrics = ["I CIRCLE", "AROUND THE WORLD", "IN THE DARK", "WITHOUT TIME",
                "I SEND", "YOUR VOICE", "FROM TOWN", "TO TOWN",
                "THE EARTH", "IS SHINING BLUE", "I HEAR", "EVERYTHING",
                "SATELLITE", "CAN YOU HEAR ME"]
    b = Band(s)
    vc = {"Em": (52, 55, 59), "C": (52, 55, 60), "D": (50, 54, 57), "Bm": (50, 54, 59), "Am": (52, 57, 60)}
    # 0 the intro: no beat; the wind rises (WIND NOISE), the VIBES send a signal, E6 B5 E6 . G6, into the echo
    b.setup(0, echo=(55, 122, 60))
    s.cell(0, 2, MM, (64,), 90, mpc("WIND NOISE"))
    for r, n in ((2, 88), (4, 83), (6, 88), (10, 91)):
        s.cell(0, r, PM, (n,), 70, pc("VIBES") if r == 2 else None)
    # 1 its second bar: the signal answered (D6 B5 . A5), "Satellit", the wind let go
    for r, n in ((0, 86), (2, 83), (6, 81)):
        s.cell(1, r, PM, (n,), 70)
    b.voice(1, 8, vc["Em"], "SATELLITE"); s.cell(1, 12, MM, off=True)
    # 2, 3 the pulse: Em | C, D | Bm; OCTAVE BASS in eighths, a soft beat, the HARPSI arpeggio in sixteenths' echo
    b.beat(2, light=True); b.bass(2, (28, 40, 28, 40, 24, 36, 24, 36), "OCTAVE BASS")
    b.beat(3, light=True); b.bass(3, (26, 38, 26, 38, 23, 35, 23, 35))
    b.arp(2, (64, 67, 71, 76, 60, 64, 67, 72), "HARPSI", 66)
    b.arp(3, (62, 66, 69, 74, 59, 62, 66, 71), None, 66)
    # 4, 5 the verse: the same chords, the ORCHESTRON's choir held, the voice on the next line's halves
    b.beat(4, light=True); b.bass(4, (28, 40, 28, 40, 24, 36, 24, 36))
    b.beat(5, light=True); b.bass(5, (26, 38, 26, 38, 23, 35, 23, 35))
    s.cell(4, 0, PM, (55, 59, 64), 44, pc("ORCHESTRON")); s.cell(4, 8, PM, (55, 60, 64), 44)
    s.cell(5, 0, PM, (54, 57, 62), 44); s.cell(5, 8, PM, (54, 59, 62), 44)
    b.voice(4, 0, vc["Em"], nxt=True); b.voice(4, 8, vc["C"], nxt=True)
    b.voice(5, 0, vc["D"]); b.voice(5, 8, vc["Bm"])
    s.cell(5, 12, MM, (36,), 100, mpc("ZAP RISE"))  # (a zap climbs into the chorus)
    # 6, 7 the chorus: C D | Em; the full beat, "Satellit" on C, a VIBES hook G5 A5 B5 | E6 D6 B5 . G5 A5
    b.beat(6, full=True); b.bass(6, (24, 36, 24, 36, 26, 38, 26, 38), "OCTAVE BASS")
    b.voice(6, 0, vc["C"], "SATELLITE"); b.voice(6, 8, vc["D"])
    for r, n in ((0, 79), (4, 81), (8, 83), (12, 81)):
        s.cell(6, r, PM, (n,), 78, pc("VIBES") if r == 0 else None)
    b.beat(7, full=True); b.bass(7, (28, 40, 28, 40, 28, 40, 31, 35))
    b.voice(7, 0, vc["Em"])
    for r, n in ((0, 88), (2, 86), (4, 83), (8, 79), (10, 81), (12, 83)):
        s.cell(7, r, PM, (n,), 78)
    # 8..11 the bridge, no beat: Am | Em | C | D, the arpeggio alone in its echo, DEEP SWELL on the roots, the voice
    # asking "hoerst du mich?" twice, the wind between
    arps = {8: (69, 72, 76, 81, 76, 72, 69, 72), 9: (64, 67, 71, 76, 71, 67, 64, 67),
            10: (60, 64, 67, 72, 67, 64, 60, 64), 11: (62, 66, 69, 74, 78, 74, 69, 66)}
    for p, root in ((8, 45), (9, 40), (10, 36), (11, 38)):
        b.arp(p, arps[p], "HARPSI" if p == 8 else None, 84)
        s.cell(p, 0, MM, (root + 12,), 100, mpc("DEEP SWELL") if p == 8 else None)
    b.voice(8, 0, vc["Am"], "CAN YOU HEAR ME"); b.voice(9, 0, vc["Em"]); b.voice(10, 0, vc["C"], "CAN YOU HEAR ME")
    b.voice(11, 0, vc["D"])
    s.cell(11, 12, MM, (36,), 100, mpc("ZAP RISE"))
    intro, pulse, verse = [0, 1] * 2, [2, 3], [4, 5] * 2
    chorus = lambda n: [6, 7] * n
    s.order = (intro + pulse * 3 + verse + chorus(2) + pulse + verse + chorus(2) + [8, 9, 10, 11] * 2 + verse
               + chorus(3) + [0, 1])
    balance(s, 0, b.mix)
    return s


def cc_cutoff(c):
    """the CC 74 value that sets MINIMOOG's CUTOFF to c (it takes d2 * 100 / 127)"""
    return next(d for d in range(128) if d * 100 // 127 == c)


def robots_start():
    """The start of Kraftwerk's "The Robots" ("Die Roboter", Hütter / Schneider / Bartos, 1978): only its opening, as
    a showcase of the pack, the rest left to the player. Taken by ear and spectrogram from the 2009 remaster (115
    BPM, D minor, the record about 20 cents sharp): two bars of rising zaps, one every two beats; two bars of a low D
    held under a resonant filter that falls; that twice more (the zaps only the last time); then the Minimoog's
    sequence alone, four bars, its filter closing in the fourth; then the drums, the snare on two and four"""
    s = Song(115, pks2=True)
    ECHO = 38                                   # (CC 91: the echo's level, the first repeat ~12 dB under the zap)
    # 8 six rows before it all: MINIMOOG's and ROBODRUMS' own sequencers off, the tracker plays them (again at row 2:
    # PLAY's start reaches them after the first row; and the VOCODER says its phrase at it: silent and hushed); the
    # zaps' echo, the record's: an eighth (87 x 3 ms = 261 ms at 115), each repeat ~5 dB under the one before; then
    # ROBO ZAP on MINIMOOG
    s.cell(8, 0, MM, (), cc=(RUN, 0)); s.cell(8, 0, RD, (), cc=(RUN, 0)); s.cell(8, 0, VC, (), cc=(7, 0))
    s.cell(8, 1, MM, (), cc=(92, 87))
    s.cell(8, 2, MM, (), cc=(RUN, 0)); s.cell(8, 2, RD, (), cc=(RUN, 0)); s.cell(8, 2, VC, (), cc=(123, 0))
    s.cell(8, 3, MM, (), cc=(95, 74))
    s.cell(8, 4, MM, (), cc=(91, ECHO))
    s.cell(8, 5, MM, (), cc=mpc("ROBO ZAP"))
    s.cell(3, 0, VC, (), cc=(7, 100))          # (the VOCODER's level back once the zaps are done)
    s.lens[8] = 6
    # 0 the zaps, every two beats (a bar: two); 1, 2 the low D, held for six beats
    for r in (0, 8):
        s.cell(0, r, MM, (60,), 110, mpc("ROBO ZAP") if r == 0 else None)
        s.cell(0, r + 5, MM, off=True)
    s.cell(1, 0, MM, (38,), 110, mpc("ROBO DRONE"))
    s.cell(1, 1, MM, (), cc=(91, 0))            # (no echo on the drone: the last zap's echoes ring into its first row)
    s.cell(2, 10, MM, off=True)
    s.cell(2, 14, MM, (), cc=(91, ECHO))        # (the echo back for the zaps, the drone gone from its tape by then)
    # over it, POLYMOOG's beeps: G#6 blips on the fourth beat, C#7 blips at the end of the next bar
    for r in (12, 13, 14):
        s.cell(1, r, PM, (92,), 100, pc("ROBO BEEP") if r == 12 else None)
    for r in (10, 11, 12, 13):
        s.cell(2, r, PM, (97,), 100, pc("ROBO BEEP") if r == 10 else None)
    s.cell(2, 14, PM, off=True)
    # 3, 4 the sequence (eighths, as they sound): D C D C D - F - | D C D C D D' A -; 5 its second bar, the filter
    # closing; 6, 7 the two bars with the drums, the filter as it closed
    A, B = (38, 36, 38, 36, 38, None, 41, None), (38, 36, 38, 36, 38, 50, 45, None)
    for p, notes in ((3, A), (4, B), (5, B), (6, A), (7, B)):
        for i, n in enumerate(notes):
            if n is not None:
                s.cell(p, 2 * i, MM, (n + 12,), 100, mpc("ROBO SEQ") if (p, i) == (3, 0) else None)
    s.cell(3, 1, MM, (), cc=(91, 0))            # (the sequence dry)
    # the cutoff ridden by hand, as on the record: ROBO SEQ's peak (KEYBD off, a formant) opening slowly over the four
    # bars, ~1.08 to ~1.4 kHz, wobbling on the way; back down as the drums come in, then wandering. (CC 74 between the
    # notes, on the odd rows; 9 is 3 again, its own values: the third bar higher than the first)
    s.c[9] = [list(r) for r in s.c[3]]
    RIDE = {3: (57, 58, 57, 58), 4: (58, 57, 59, 58), 9: (60, 59, 61, 60), 5: (61, 62, 61, 62), 6: (55, 56, 57, 56),
            7: (59, 58, 59, 58)}
    for p, cuts in RIDE.items():
        for row, c in zip((3, 7, 11, 15), cuts):
            s.cell(p, row, MM, (), cc=(74, cc_cutoff(c)))
    for p in (6, 7):
        for r in (0, 8):
            s.cell(p, r, RD, (KICK,), 90)
        for r in (4, 12):
            s.cell(p, r, RD, (SNARE,), 115)
    s.order = [8] + [0, 0, 1, 2] * 2 + [0, 0] + [3, 4, 9, 5] + [6, 7] * 2
    return s


def robots_play(lead=True):
    """The play-along: the start of "The Robots" once (its zaps and drone one round, the sequence's eight bars, as
    robots_start), then KLINGKLANG's own groove in D minor to play a lead over: our bass line, kick and snare and the
    closed hat on the off-beats, a practice lead (ours, not the record's) on POLYMOOG, or with lead=False none:
    POLYMOOG left to the player (TRACKER page, SELECT to POLYMOOG; or a keyboard on channel 3). Breaks: a zap, the
    drums out; the drone and its plings again halfway; the end a zap, and the song starts over"""
    s = robots_start()
    ECHO = 38
    # (POLYMOOG's echo an eighth, and ROBO LEAD, once the drums are in: the player's sound from there)
    s.cell(6, 0, PM, (), cc=pc("ROBO LEAD")); s.cell(6, 1, PM, (), cc=(92, 87)); s.cell(6, 2, PM, (), cc=(95, 50))
    s.cell(6, 3, PM, (), cc=(91, 30))
    # 11..14 the groove, two bars (Dm | Bb C), our bass (sounding D2 D3 A2 D3 D2 D3 A2 F2 | Bb1 Bb2 F2 Bb2 C2 C3 G2 E2;
    # ROBO SEQ is 16': written an octave up); 11, 12 with phrase A, 13, 14 with phrase B
    BASS = ((38, 50, 45, 50, 38, 50, 45, 41), (34, 46, 41, 46, 36, 48, 43, 40))
    H = "-"
    LEAD = {11: (69, 69, None, 69, 65, None, 62, None), 12: (65, H, 67, H, 69, H, 67, 64),
            13: (74, H, 69, H, 65, 69, 74, None), 14: (72, 70, 69, 67, 64, H, 62, None)}
    for p in range(11, 15):
        bar = (p - 11) % 2
        for i, n in enumerate(BASS[bar]):
            s.cell(p, 2 * i, MM, (n + 12,), 100, mpc("ROBO SEQ") if (i == 0 and bar == 0) else None)
        if bar == 0:
            s.cell(p, 1, MM, (), cc=(91, 0))   # (the bass dry, after a zap's echo)
        for r in (0, 8):
            s.cell(p, r, RD, (KICK,), 90)
        for r in (4, 12):
            s.cell(p, r, RD, (SNARE,), 115)
        for r in (2, 6, 10, 14):
            s.cell(p, r, RD, (HATC,), 70)
        if p in LEAD and lead:
            for i, n in enumerate(LEAD[p]):
                if n is None:
                    s.cell(p, 2 * i, PM, off=True)
                elif n != H:
                    s.cell(p, 2 * i, PM, (n,), 100, pc("ROBO LEAD") if (i == 0 and p in (11, 13)) else None)
        elif p in (11, 13):
            s.cell(p, 0, PM, (), cc=pc("ROBO LEAD"))   # (the player's sound back after the plings)
    # (the cutoff ridden in the grooves too, slower and smaller: rows 3 and 11, PC ROBO SEQ back to 59 each phrase)
    for p, cuts in {11: (58, 60), 12: (61, 59), 13: (57, 60), 14: (62, 60)}.items():
        for row, c in zip((3, 11), cuts):
            s.cell(p, row, MM, (), cc=(74, cc_cutoff(c)))
    # 15 the break and the end: a zap and its echo, no drums, the bass quiet
    s.cell(15, 0, MM, (60,), 110, mpc("ROBO ZAP")); s.cell(15, 1, MM, (), cc=(91, ECHO)); s.cell(15, 5, MM, off=True)
    s.cell(15, 0, PM, off=True)
    G = [11, 12, 13, 14] * 2                     # eight bars: phrase A, B, A, B
    s.order = ([8] + [0, 0, 1, 2] + [3, 4, 9, 5] + [6, 7] * 2      # the start, one round
               + G + [15, 15] + G + [1, 2] + G + [15])
    return s


def with_record():
    """To play along with a record of your own: no notes of anyone's song, only KLINGKLANG set up for it at 115 BPM
    (the start of "The Robots" is 114.8). The setup: MINIMOOG's and ROBODRUMS' own sequencers off (the keys play
    the parts), MINIMOOG on ROBO SEQ, dry; POLYMOOG on ROBO LEAD with its echo an eighth; the VOCODER quiet but
    ready. Then a bar counted in on the clave (four, the first loud) and a quiet hat on the beats to keep with:
    press PLAY on the record on the next one. TRACKER page, REC off, SELECT (K2) picks which part the keys play"""
    s = Song(115, pks2=True)
    s.cell(0, 0, MM, (), cc=(RUN, 0)); s.cell(0, 0, RD, (), cc=(RUN, 0)); s.cell(0, 0, VC, (), cc=(7, 0))
    s.cell(0, 0, PM, (), cc=pc("ROBO LEAD"))
    s.cell(0, 1, MM, (), cc=(91, 0)); s.cell(0, 1, PM, (), cc=(92, 87))
    s.cell(0, 2, MM, (), cc=(RUN, 0)); s.cell(0, 2, RD, (), cc=(RUN, 0)); s.cell(0, 2, VC, (), cc=(123, 0))
    s.cell(0, 2, PM, (), cc=(95, 50))
    s.cell(0, 3, MM, (), cc=mpc("ROBO SEQ")); s.cell(0, 3, PM, (), cc=(91, 30))
    s.cell(0, 4, MM, (), cc=(92, 87))           # (MINIMOOG's echo time an eighth, its level 0: for ROBO ZAP, CC 91)
    s.cell(0, 5, VC, (), cc=(7, 100))
    s.lens[0] = 6
    for r in (0, 4, 8, 12):                      # 1 the count: four on the clave
        s.cell(1, r, RD, (CLAVE,), 127 if r == 0 else 85)
        s.cell(2, r, RD, (HATC,), 60 if r == 0 else 40)   # 2 a quiet hat on the beats
    s.order = [0, 1] + [2] * 64                 # (64 bars, ~2 min 14 s; then it counts in again)
    return s


def santas():
    """WE ARE THE SANTAS (A minor, 120 BPM), this repository's own Christmas song in the Kling Klang manner: the robots
    deliver the presents. Its chords, melodies and hook first came from a prompt to ACE Music (an ABC score with the
    audio), reworked here for the pack; the words are ours. The chords fall round the circle, Am Dm | G C | F Bm7b5 |
    E; VIBES ring the hook like bells, OCTAVE BASS in eighths, the machine beat.
    A new voice for the VOCODER: it sings. In CUE its notes are only the pitch, so the tracker plays the melody
    under the words, a note at a time, where the other songs hold a chord. The verses are the elves, one voice,
    quick (CC 77 high); the chorus and the bridge are the Santas, at the speaker's own pace, a line on one low note. The
    bridge counts the reindeer, each line twice. HO HO HO is Santa himself, a recording in the song on the chorus note. 70 bars, 2:20"""
    s = Song(120, pks2=True, english=True)
    s.lyrics = ["WE ARE THE SANTAS", "WE CHARGE OUR BATTERIES", "WE FLY AT MIDNIGHT", "WE CALCULATE THE TREES",
                "WE ARE THE SANTAS", "WE ARE THE SANTAS", "HO HO HO", "WE ARE PROGRAMMED",
                "WE LOAD THE PRESENTS", "ONE ZERO ONE ZERO", "WE SCAN THE CHIMNEYS", "WE COUNT THE SNOW",
                "WE ARE THE SANTAS", "WE ARE THE SANTAS", "HO HO HO", "WE ARE PROGRAMMED",
                "WE ARE THE SANTAS", "WE ARE THE SANTAS", "HO HO HO", "WE ARE PROGRAMMED",
                "REINDEER NUMBER ONE", "REINDEER NUMBER TWO", "THE SLEIGH IS READY"]
    b = Band(s)
    QUICK, SANTA = 102, 64                      # CC 77: the elves' speed, and the Santas' (the speaker's own: slower
                                                # than that, LPC grinds)

    def sing(p, notes, line=None, row=None, two=False):   # notes: (row, MIDI note) of the melody, an octave down
        for r, n in notes:
            nn = (n - 12,)
            s.cell(p, r, VC, nn, 127, (75, 127) if r == row else (75, 64 + line) if line is not None and r == notes[0][0] else None)

    def bells(p, notes, patch=None, vel=74):     # the POLYMOOG's line: (row, note)
        for i, (r, n) in enumerate(notes):
            s.cell(p, r, PM, (n,), vel, pc(patch) if patch and i == 0 else None)
    BASS = {1: (33, 45, 33, 45, 38, 50, 38, 50), 2: (31, 43, 31, 43, 36, 48, 36, 48),
            3: (29, 41, 29, 41, 35, 47, 35, 47), 4: (28, 40, 28, 40, 28, 40, 28, 40)}
    # 0 the start and the end: the set-up (Band), no beat; an A minor bell chord, the hook's first note at the bar's end
    b.setup(0, echo=(50, 122, 55), mix={MM: 34, VC: 127, PM: 30, RD: 38})   # (the voice over the band)
    # the VOCODER's first rows, Band's in another order: PLAY's start has it say its own phrase, so silent and hushed
    # first (as robots_start); then LPC ROBOT, the clearest words (a program change sets the patch's KEYS too, so CUE
    # after it); the balance's volume at row 4, the lines from the first
    for r, cc in ((0, (7, 0)), (1, (T_PC, LPC_ROBOT)), (2, (76, 127)), (3, (123, 0)), (5, (75, 126))):
        s.cell(0, r, VC, (), cc=cc)
    s.cell(0, 10, VC, (), cc=(77, QUICK))
    # and the song's ending (the order's last entry, and the first bar again when it loops): everything stops on the
    # downbeat (the beat and the bass off), an eighth later the bells strike A minor over DEEP SWELL's low A, and
    # ring out before the pickup (the POLYMOOG's volume first, so the chord is as loud at the start as at the end)
    s.cell(0, 0, MM, (), cc=(RUN, 0), off=True); s.cell(0, 0, RD, (), cc=(RUN, 0), off=True)
    s.cell(0, 0, PM, (), cc=(7, b.mix[PM]))
    s.cell(0, 2, PM, (57, 64, 69), 84, pc("VIBES"))
    s.cell(0, 2, MM, (33 + 12,), 90, mpc("DEEP SWELL"))
    bells(0, ((14, 76),))                       # the pickup into the hook
    # 1..4 the hook over the four chords: falling in the sequence E A F E D C | D G E D C B | C F D C B A | G# A B
    hook = {1: ((0, 76), (4, 69), (8, 77), (10, 76), (12, 74), (14, 72)),
            2: ((0, 74), (4, 67), (8, 76), (10, 74), (12, 72), (14, 71)),
            3: ((0, 72), (4, 65), (8, 74), (10, 72), (12, 71), (14, 69)),
            4: ((0, 68), (4, 69), (8, 71))}
    for p in (1, 2, 3, 4):
        b.beat(p, full=p == 4); b.bass(p, BASS[p], "OCTAVE BASS" if p in (1, 4) else None)
        bells(p, hook[p], "VIBES" if p == 4 else None)
    s.cell(4, 14, VC, (), cc=(77, QUICK))       # (after the bridge: the elves' speed again, before a chorus sets it)
    # 5..8 the verse, the elves: E E E F F | answer | C C C D D D | answer, a line on the first and the third bar
    vb = {5: 1, 6: 2, 7: 3, 8: 4}
    for p in (5, 6, 7, 8):
        b.beat(p, light=True, fill=p == 8); b.bass(p, BASS[vb[p]])
    s.cell(5, 0, VC, (), cc=(77, QUICK))
    sing(5, ((2, 64), (4, 64), (6, 64), (8, 65), (10, 65)), row=2); s.cell(5, 14, VC, off=True)
    bells(6, ((2, 71), (4, 72), (6, 74), (8, 79), (12, 77)), vel=66)
    sing(7, ((2, 60), (4, 60), (6, 60), (8, 62), (10, 62), (12, 62)), row=2)
    s.cell(8, 4, VC, off=True)
    bells(8, ((2, 68), (4, 69), (6, 71), (8, 76), (12, 74)), vel=66)
    # 9..12 the chorus, the Santas: A . F E E | D D | C . D C C | B B, the bells answering in the gaps
    for p in (9, 10, 11, 12):
        b.beat(p, full=True); b.bass(p, BASS[p - 8])
    # (the Santas chant on one low note a line: a pitch moving under a word blurs it, and HO HO HO most of all)
    sing(9, ((0, 57),), row=0, two=True); s.cell(9, 1, VC, (), cc=(77, SANTA))
    s.cell(10, 8, VC, off=True)
    bells(10, ((6, 67), (8, 76), (10, 74), (12, 72), (14, 71)), vel=70)
    sing(11, ((0, 53),), row=0, two=True)
    s.cell(12, 8, VC, off=True)
    bells(12, ((6, 64), (8, 72), (10, 71), (12, 69), (14, 68)), vel=70)
    # 13..15 the bridge, no beat: F, C, Dm, two bars each, the ORCHESTRON held, the Santas counting the reindeer
    for p, chord, root, notes, line in ((13, (53, 57, 60), 29, ((0, 57), (4, 57), (8, 57), (10, 59), (14, 60)), 20),
                                        (14, (52, 55, 60), 36, ((0, 55), (4, 55), (8, 55), (10, 62), (14, 64)), 21),
                                        (15, (53, 57, 62), 38, ((0, 74), (4, 74), (6, 74), (10, 74)), 22)):
        s.cell(p, 0, PM, chord, 50, pc("ORCHESTRON") if p == 13 else None)
        for r in (0, 8):
            s.cell(p, r, MM, (root + 12,), 100, mpc("DEEP SWELL") if p == 13 and r == 0 else None)
        sing(p, notes, line=line, two=True)
        s.cell(p, 1, VC, (), cc=(77, SANTA))
        for r in (4, 12): s.cell(p, r, RD, (CLAVE,), 70)
    s.cell(1, 0, PM, hook[1][0][1:], 74, pc("VIBES"))   # (the bells again after the bridge)
    s.cell(1, 0, MM, (BASS[1][0] + 12,), 100, mpc("OCTAVE BASS"))
    hook4, verse, chorus = [1, 2, 3, 4], [5, 6, 7, 8] * 2, [9, 10, 11, 12] * 2
    s.order = ([0] + hook4 * 2 + verse + chorus + hook4 + verse + chorus + [13, 13, 14, 14, 15, 15, 4, 4]
               + chorus + hook4 * 2 + [0])
    balance(s, 0, {t: v for t, v in b.mix.items() if t != PM})   # (the POLYMOOG's at row 0)
    return s


SONGS = {"santas": ("WE ARE THE SANTAS", santas),
         "maschinen-zeit": ("MASCHINEN-ZEIT", maschinen_zeit),
         "with-record": ("PLAY WITH RECORD", with_record),
         "robots-start": ("THE ROBOTS (START)", robots_start),
         "robots-play": ("ROBOTS PLAY-ALONG", robots_play),
         "robots-minus": ("ROBOTS MINUS LEAD", lambda: robots_play(False)),
         "automat": ("AUTOMAT", automat),
         "satellit": ("SATELLIT", satellit)}


PACK_VERSION = int(next(l.split("=")[1] for l in (Path(__file__).resolve().parents[1] / "modules/klingklang/module.cfg")
                        .read_text().splitlines() if l.startswith("version")))   # a bank carries its module's version


def hbk(name, data, version=PACK_VERSION):
    head = b"HBKF" + struct.pack("<HH8x", 1, 1)
    nm = name.encode()[:23].ljust(24, b"\0")
    return head + nm + struct.pack("<HHIII", 0, 0, version, len(data), zlib.crc32(data)) + data


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--song", choices=SONGS, default="maschinen-zeit")
    ap.add_argument("-o", default="build/klingklang-song.hbk")
    ap.add_argument("--no-text", action="store_true", help="without the words as written (576 bytes less; the "
                    "VOCODER's screen shows SONG WORD and a number)")
    ap.add_argument("--clip", action="append", metavar="LINES=WAV",
                    help="attach a WAV to one or more 1-based lyric lines, e.g. 7,15,19=ho.wav (repeatable)")
    ap.add_argument("--speech-only", action="store_true", help="omit the song's default recordings")
    a = ap.parse_args()
    title, make = SONGS[a.song]
    data = make().bytes(not a.no_text)
    specs = a.clip
    if not specs and not a.speech_only and a.song == "santas":
        specs = ["7,15,19=" + str(Path(__file__).resolve().parents[1] / "songs/recordings/ho-ho-ho.wav")]
    if specs:
        import song_lpc
        try:
            data = song_lpc.add(data, specs)
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    Path(a.o).write_bytes(hbk("KLINGKLANG", data))
    print(f"{a.o}: {title}, {len(data)} bytes")


if __name__ == "__main__":
    sys.exit(main())
