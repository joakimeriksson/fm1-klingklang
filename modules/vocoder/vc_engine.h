/* SPDX-License-Identifier: GPL-3.0-only */
/* VOCODER: a twenty-band channel vocoder after the Sennheiser VSM 201 (100 Hz .. 8 kHz), with what the FM-1
 * lacks, a voice, built in: a formant speaker in the manner of the Votrax phoneme synthesizers says phrases of
 * phonemes, and the vocoder puts its spectrum onto the carrier the keys play (up to four notes, saw / pulse),
 * the noise standing in for the carrier on the voice's hiss (the VSM 201's voiced / unvoiced switch).
 *
 *   speaker: a glottal saw through three formant resonators, a noise through a fricative band; the formants glide
 *            from phoneme to phoneme; plosives close and burst
 *   analysis: twenty bandpasses (vc_tables.h), each rectified and smoothed (a fast attack, the RELEASE knob)
 *   synthesis: the carrier through the same twenty bands (SHIFT moves them against the analysis), each scaled by
 *            its band's envelope
 * The engine runs at 22.05 kHz (all of it lies under 8 kHz) and is interpolated up to the host's 44.1.
 * Integers only: signals Q20, the bands Q24, coefficients Q28 / Q30 (kk_dsp.h). */
#ifndef VC_ENGINE_H
#define VC_ENGINE_H
#include <stdint.h>
#include "kk_dsp.h"
#include "vc_tables.h"

#define VC_VOICES 4
#define VC_PHRASE_MAX 64                         /* phonemes in a phrase */
enum { VC_SAW, VC_PULSE, VC_BOTH };

typedef struct {                                /* four a page */
    uint8_t phrase, speed, drone, drone_on;     /* speed 0..100 (50 as written); drone: the carrier's note without keys */
    uint8_t shift, release, sibil, emph;        /* shift 0..12 (= -6 .. +6 bands); release 0..100; sibilance; emphasis */
    uint8_t wave, sub, attack, rel;             /* the carrier: its wave, a sub-octave square's level, its envelope */
    uint8_t volume, dry, loop, free;            /* dry: the speaker itself into the output; loop: the phrase over and over;
                                                 * free: a key does not restart a phrase already speaking (0: RETRIG) */
    char name[12];
} vc_patch_t;

typedef struct {
    uint16_t f1, f2, f3;                        /* the formants, Hz */
    uint8_t av, af;                             /* voiced, fricative level 0..100 */
    uint8_t ff, fq;                             /* the fricative's centre (x 100 Hz), its Q x 10 */
    uint8_t dur;                                /* ms / 2 */
    uint8_t closure;                            /* a plosive: ms / 2 of silence (a voice bar if av) before its burst */
} vc_phoneme_t;

typedef struct {
    uint32_t ph, inc, sub;
    int32_t env, gate, note;
} vc_voice_t;

typedef struct {
    vc_patch_t patch;
    /* the speaker */
    uint8_t seq[VC_PHRASE_MAX], dur2[VC_PHRASE_MAX];   /* phoneme indices, their lengths (ms / 2, the phrase's) */
    uint8_t n_seq;
    volatile uint32_t req_say, said;            /* a phrase asked for (the main loop) / begun (the render) */
    volatile uint8_t speaking;                  /* (the main loop clears it before it changes the phrase) */
    uint8_t idx;
    int32_t left;                               /* samples to the next phoneme */
    int32_t t_in;                               /* samples into this one */
    int32_t f1, f2, f3, av, af, ffreq, fdamp, asp, tasp;   /* the speaker's state now: Q16 Hz, Q20 levels, Q16; the breath */
    int32_t tf1, tf2, tf3, tav, taf, tff, tfd;  /* where it goes */
    uint32_t gph, ginc, seed;
    kk_svf_t r1, r2, r3, rf;
    int32_t k1, k2, k3, kf, d1, d2, d3;         /* the resonators' f (Q30) and damping (Q16), per 32 samples */
    /* the vocoder */
    int32_t mx1[VC_BANDS], mx2[VC_BANDS], my1[VC_BANDS], my2[VC_BANDS];   /* analysis DF1 state, Q24 */
    int32_t mz1[VC_BANDS], mz2[VC_BANDS];                                 /* its second stage's output */
    int32_t cx1[VC_BANDS], cx2[VC_BANDS], cy1[VC_BANDS], cy2[VC_BANDS];   /* synthesis */
    int32_t cz1[VC_BANDS], cz2[VC_BANDS];
    int32_t peak;                               /* the voice's loudness, held (the gains' scale) */
    int32_t uv;                                 /* the voice's unvoiced share now, Q16 (the carrier's noise) */
    int32_t pk0, pk1, pk2, pk3;                 /* the pink filter's poles, its lowpass */
    int32_t env[VC_BANDS];                      /* Q24 */
    int32_t gain[VC_BANDS];                     /* the synthesis's, Q16 */
    volatile int32_t ext[VC_BANDS];             /* the external voice's band levels (MIDI), Q24 */
    volatile int32_t ext_left;                  /* samples it still counts: frames keep it up */
    volatile int32_t meter[VC_BANDS];           /* for the screen */
    int32_t k_att, k_rel, unvoiced, y_prev;
    /* the carrier */
    vc_voice_t v[VC_VOICES];
    uint32_t age[VC_VOICES], ages;
    int32_t k_cat, k_crel;
    vc_voice_t drone;
    uint8_t held;
    kk_dc_t dc;
    int32_t ch_vol;                             /* MIDI CC 7 (a song's balance), Q16: 100 the patch's own level */
} vc_t;

void vc_init(vc_t *v);
void vc_set_patch(vc_t *v, const vc_patch_t *p);
/* a phrase as text (phoneme codes, vc_phrases.h) into the speaker; main loop. Returns phonemes parsed */
uint32_t vc_load_phrase(vc_t *v, const char *text);
void vc_say(vc_t *v);                           /* from the phrase's start */
/* an external voice: one band's level 0..127 (MIDI channel 16 poly aftertouch, note = band 0..19), from a
 * computer or phone that analyses a microphone (tools/voice2midi.py); main loop */
void vc_ext_band(vc_t *v, uint32_t band, uint32_t val);
void vc_hush(vc_t *v);
void vc_note_on(vc_t *v, uint32_t note, uint32_t vel);
void vc_note_off(vc_t *v, uint32_t note);
void vc_all_off(vc_t *v);
void vc_render(vc_t *v, int32_t *out, uint32_t n);
extern const vc_phoneme_t VC_PHONEMES[];
extern const char *const VC_CODES[];

#endif
