/* SPDX-License-Identifier: GPL-3.0-only */
/* The VOCODER's phrases (phoneme codes, vc_engine.c's VC_CODES; ':' makes one longer) and its patches. The
 * phrases are words of this module's own, German and English, none a line of a record. */
#ifndef VC_PRESETS_H
#define VC_PRESETS_H
#include "vc_engine.h"

typedef struct { const char *name, *text; } vc_phrase_t;
static const vc_phrase_t VC_PHRASES[] = {
    { "KLING KLANG",   "K L IH NG , K L A: NG ," },
    { "EINS ZWEI",     "A I N S _ TS V A I _ D R A I _ F I: ER ," },
    { "ROBOTER",       "R O: B O T ER ," },
    { "COMPUTER",      "K OH M P J U: T ER ," },
    { "MASCHINE",      "M A SH I: N @ ," },
    { "ELEKTRONIK",    "E L EH K T R O: N IH K ," },
    { "ACHTUNG",       "A X T UH NG ," },
    { "HALLO",         "H A L O: ," },
    { "ONE TWO",       "W UH N _ T U: _ F R I: _ F OH R ," },
    { "I AM A MACHINE","A I _ AE M _ @ _ M @ SH I: N ," },
    { "SYSTEM",        "S IH S T @ M ," },
    { "VOWELS",        "A: E: I: O: U: ," },
    { "ROBOT",         "R O: B OH T _ R O: B OH T ," },
    /* the songs' (tools/song.py): AUTOMAT, SATELLIT */
    { "AUTOMAT",       "A U T O M A: T _ A U T O M A: T ," },
    { "SATELLIT",      "Z A T @ L I: T ," },
    { "HOERST DU MICH","H OE: R S T _ D U: _ M IH CH ," },
};
#define VC_N_PHRASES ((uint32_t)(sizeof VC_PHRASES / sizeof VC_PHRASES[0]))

/*  phrase speed drone drone_on | shift release sibil emph | wave sub attack rel | volume dry loop free */
static const vc_patch_t VC_PATCHES[] = {
    { 0, 50, 45, 1,   6, 12, 30, 25,   VC_SAW, 0, 21, 55,     80, 0, 0, 0, "ROBOT VOICE" },
    { 2, 40, 38, 1,   5, 18, 25, 20,   VC_BOTH, 40, 21, 60,   80, 0, 0, 0, "DEEP ROBOT" },
    { 1, 55, 57, 1,   7, 10, 35, 35,   VC_PULSE, 0, 19, 50,   78, 0, 0, 0, "HIGH SIGNAL" },
    { 11, 35, 50, 1,  6, 30, 20, 20,   VC_SAW, 20, 45, 75,    76, 0, 0, 0, "CHOIR VOWEL" },
    { 3, 50, 45, 0,   6, 12, 30, 25,   VC_SAW, 0, 21, 55,     80, 0, 0, 0, "KEYS ONLY" },
    { 0, 50, 45, 1,   6, 12, 30, 25,   VC_SAW, 0, 21, 55,     70, 35, 0, 0, "SPEAKER MIX" },
};
#define VC_N_PATCHES ((uint32_t)(sizeof VC_PATCHES / sizeof VC_PATCHES[0]))

#endif
