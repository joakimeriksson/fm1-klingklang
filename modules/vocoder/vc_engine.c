/* SPDX-License-Identifier: GPL-3.0-only */
/* The VOCODER engine (vc_engine.h): the speaker, the analysis, the carrier and the synthesis. */
#include "vc_engine.h"

#define VC_DIV 2                                /* the engine runs at 44.1 kHz / 2 */
#define VC_RATE (KK_SR / VC_DIV)
#define VC_F0 90                                /* the speaker's own pitch, Hz: a low man's monotone */
#define VC_ASP 60                               /* the breath after a voiceless plosive, and an H: its level */
#define VC_ASP_MS 40                            /* the breath after a voiceless plosive: its length */
#ifndef VC_NOISE_PINK
#define VC_NOISE_PINK 1
#endif
#ifndef VC_UV_BASE
#define VC_UV_BASE (Q16 / 8)
#endif
#ifndef VC_NOISE_LP
#define VC_NOISE_LP 44600
#endif
#ifndef VC_UV_SIBIL
#define VC_UV_SIBIL (Q16 / 2)
#endif
#ifndef VC_UNVOICED
#define VC_UNVOICED 1
#endif
#ifndef VC_FLOOR
#define VC_FLOOR 20000                          /* the scale of the gains never under it: a quiet voice and the
                                                 * silence after a phrase stay quiet (not raised into a hiss) */
#endif

#ifndef VC_HOT
#define VC_HOT
#endif

/* The phonemes: formants of a man's voice (Peterson & Barney's vowels, the German ones from the standard
 * tables), the consonants as a formant set (0: keep the vowel's), a voicing, a hiss and its colour, a length and,
 * for a plosive, its closure. The codes below, in the same order. */
const char *const VC_CODES[] = {
    "_", ",", "A", "E", "EH", "I", "IH", "O", "OH", "U", "UH", "Y", "OE", "AE", "ER", "@",
    "M", "N", "NG", "L", "R", "W", "J",
    "S", "Z", "SH", "F", "V", "CH", "X", "H",
    "P", "T", "K", "B", "D", "G", "TS", "DJ", "ZH", "EI", 0,
};
const vc_phoneme_t VC_PHONEMES[] = {
    /*  f1    f2    f3   av  af  ff  fq dur clo */
    {   0,    0,    0,   0,  0,  0,  0, 45, 0 },   /* _  a pause, 90 ms */
    {   0,    0,    0,   0,  0,  0,  0, 125, 0 },  /* ,  a longer one */
    { 730, 1100, 2450, 100,  0,  0,  0, 60, 0 },   /* A  (Vater) */
    { 400, 2000, 2600, 100,  0,  0,  0, 55, 0 },   /* E  (See) */
    { 550, 1800, 2500, 100,  0,  0,  0, 48, 0 },   /* EH (Bett) */
    { 280, 2250, 2900,  95,  0,  0,  0, 50, 0 },   /* I  (vier) */
    { 390, 1990, 2550,  95,  0,  0,  0, 38, 0 },   /* IH (ich) */
    { 450,  800, 2400, 100,  0,  0,  0, 58, 0 },   /* O  (so) */
    { 570,  840, 2410, 100,  0,  0,  0, 48, 0 },   /* OH (Sonne) */
    { 300,  750, 2250,  95,  0,  0,  0, 55, 0 },   /* U  (gut) */
    { 440, 1020, 2240,  95,  0,  0,  0, 40, 0 },   /* UH (und) */
    { 250, 1750, 2150,  95,  0,  0,  0, 55, 0 },   /* Y  (über) */
    { 370, 1500, 2300,  95,  0,  0,  0, 55, 0 },   /* OE (schön) */
    { 660, 1720, 2410, 100,  0,  0,  0, 55, 0 },   /* AE (cat) */
    { 490, 1350, 1690,  90,  0,  0,  0, 50, 0 },   /* ER (bird; -er) */
    { 500, 1500, 2500,  80,  0,  0,  0, 30, 0 },   /* @  (the schwa) */
    { 250, 1100, 2200,  55,  0,  0,  0, 35, 0 },   /* M */
    { 250, 1700, 2600,  55,  0,  0,  0, 35, 0 },   /* N */
    { 250, 2000, 2700,  50,  0,  0,  0, 40, 0 },   /* NG */
    { 360, 1300, 2700,  75,  0,  0,  0, 30, 0 },   /* L */
    { 500, 1300, 1800,  65,  0,  0,  0, 25, 0 },   /* R */
    { 290,  610, 2150,  75,  0,  0,  0, 30, 0 },   /* W */
    { 260, 2100, 3000,  75,  0,  0,  0, 30, 0 },   /* J */
    {   0,    0,    0,   0, 70, 55, 30, 55, 0 },   /* S */
    {   0,    0,    0,  35, 45, 55, 30, 45, 0 },   /* Z  (English z) */
    {   0,    0,    0,   0, 75, 27, 20, 55, 0 },   /* SH (Schule) */
    {   0,    0,    0,   0, 35, 45,  8, 50, 0 },   /* F */
    {   0,    0,    0,  40, 25, 45,  8, 35, 0 },   /* V  (wie) */
    {   0,    0,    0,   0, 55, 32, 30, 50, 0 },   /* CH (ich) */
    {   0,    0,    0,   0, 50, 14, 20, 50, 0 },   /* X  (ach) */
    {   0,    0,    0,   0, 30, 15,  7, 35, 0 },   /* H */
    {   0,    0,    0,   0, 55,  9, 10, 10, 30 },  /* P */
    {   0,    0,    0,   0, 60, 45, 15, 12, 28 },  /* T */
    {   0,    0,    0,   0, 55, 22, 20, 14, 30 },  /* K */
    {   0,    0,    0,  25, 35,  9, 10,  8, 20 },  /* B */
    {   0,    0,    0,  25, 40, 40, 15,  8, 18 },  /* D */
    {   0,    0,    0,  25, 40, 20, 20, 10, 20 },  /* G */
    {   0,    0,    0,   0, 65, 55, 25, 50, 25 },  /* TS (Zeit) */
    {   0,    0,    0,  0, 85, 30, 20, 24, 18 },  /* DJ (agent, John): a closure, then a long SH-coloured hiss */
    {   0,    0,    0,  45, 50, 26, 18, 45, 0 },   /* ZH (vision, Journal) */
    { 520, 1900, 2550, 100,  0,  0,  0, 70, 0 },   /* EI (agent, day): a long open E, gliding on into the next I */
};

void vc_init(vc_t *v)
{
    uint32_t i, *w = (uint32_t *)v;
    for (i = 0; i < sizeof *v / 4; i++) w[i] = 0;
    v->ch_vol = Q16;
    v->seed = 0x13579BDFu;
    v->ginc = kk_inc(VC_F0 * Q16) * VC_DIV;       /* the speaker's own pitch */
    v->f1 = 500 * Q16; v->f2 = 1500 * Q16; v->f3 = 2500 * Q16;
    v->tf1 = v->f1; v->tf2 = v->f2; v->tf3 = v->f3;
    v->ffreq = v->tff = 4000 * Q16;
    v->fdamp = v->tfd = Q16 / 2;
}

void vc_set_patch(vc_t *v, const vc_patch_t *p)
{
    if (p != &v->patch) v->patch = *p;
    p = &v->patch;
    /* (kk_k_of_ms counts samples at 44.1 kHz; these run at half the rate, so half the time gives the time) */
    v->k_att = kk_k_of_ms(2 * Q16 / VC_DIV);
    v->k_rel = kk_k_of_ms((5 + (int32_t)p->release * 3) * Q16 / VC_DIV);      /* 5 .. 305 ms */
    v->k_cat = kk_k_of_ms(kk_ms_of(p->attack) / 3 / VC_DIV);
    v->k_crel = kk_k_of_ms(kk_ms_of(p->rel) / 3 / VC_DIV);
}

static uint32_t same(const char *a, const char *b, uint32_t n)   /* a's first n characters are all of b */
{
    uint32_t i;
    for (i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return b[n] == 0;
}
uint32_t vc_load_phrase(vc_t *v, const char *t)
{
    uint32_t n = 0;
    uint8_t seq[VC_PHRASE_MAX], dur[VC_PHRASE_MAX];
    while (*t && n < VC_PHRASE_MAX) {
        uint32_t len = 0, k, longer = 0;
        while (*t == ' ') t++;
        while (t[len] && t[len] != ' ' && t[len] != ':') len++;
        if (!len) break;
        for (k = 0; VC_CODES[k]; k++) if (same(t, VC_CODES[k], len)) break;
        t += len;
        if (*t == ':') { longer = 1; t++; }
        if (!VC_CODES[k]) continue;             /* (an unknown code is passed over) */
        seq[n] = (uint8_t)k;
        dur[n] = (uint8_t)(longer ? (VC_PHONEMES[k].dur * 3u / 2u > 255u ? 255u : VC_PHONEMES[k].dur * 3u / 2u) : VC_PHONEMES[k].dur);
        n++;
    }
    /* hand over with the speaker stopped (the render reads seq only while speaking) */
    v->speaking = 0;
    {
        uint32_t i;
        for (i = 0; i < n; i++) { v->seq[i] = seq[i]; v->dur2[i] = dur[i]; }
    }
    v->n_seq = (uint8_t)n;
    return n;
}
void vc_say(vc_t *v) { v->req_say++; }
void vc_ext_band(vc_t *v, uint32_t band, uint32_t val)
{
    if (band >= VC_BANDS) return;
    /* 0..127 on a 48 dB scale (6 dB per 16 steps) to the analysis's Q24: 127 ~ a loud vowel's band */
    v->ext[band] = val ? (int32_t)((32u << 16 | (val & 15u) << 17) >> (7u - (val >> 4))) : 0;
    v->ext_left = VC_RATE / 4;                    /* a quarter second without frames: back to the speaker */
}
void vc_hush(vc_t *v) { v->speaking = 0; }

void vc_note_on(vc_t *v, uint32_t note, uint32_t vel)
{
    uint32_t i, pick = 0, best = 0xFFFFFFFFu;
    (void)vel;
    if (note > 127u) return;
    for (i = 0; i < VC_VOICES; i++) {           /* the same note, a free voice, else the oldest */
        uint32_t s = v->v[i].note == (int32_t)note && v->v[i].gate ? 0u : v->v[i].gate ? 0x80000000u + v->age[i] : (uint32_t)(v->v[i].env >> 8) + 1u;
        if (s < best) { best = s; pick = i; }
    }
    v->v[pick].note = (int32_t)note;
    v->v[pick].inc = kk_inc_note((int32_t)note * Q16) * VC_DIV;
    v->v[pick].gate = Q20;
    v->age[pick] = ++v->ages;
    v->held++;
}
void vc_note_off(vc_t *v, uint32_t note)
{
    uint32_t i;
    for (i = 0; i < VC_VOICES; i++)
        if (v->v[i].note == (int32_t)note && v->v[i].gate) { v->v[i].gate = 0; if (v->held) v->held--; }
}
void vc_all_off(vc_t *v)
{
    uint32_t i;
    for (i = 0; i < VC_VOICES; i++) v->v[i].gate = 0;
    v->held = 0;
}

/* the speaker's next phoneme: its targets */
KK_IN void phoneme_start(vc_t *v)
{
    const vc_phoneme_t *q = &VC_PHONEMES[v->seq[v->idx]];
    int32_t speed = 25 + (int32_t)v->patch.speed;   /* 25 .. 125: 75 as written */
    int32_t samples = ((int32_t)v->dur2[v->idx] + q->closure) * 2 * (VC_RATE / 100) / 10;   /* a plosive: its closure, then its burst */
    v->left = samples * 75 / speed;
    v->t_in = 0;
    if (q->f1) { v->tf1 = q->f1 * Q16; v->tf2 = q->f2 * Q16; v->tf3 = q->f3 * Q16; }
    v->tav = (int32_t)q->av * (Q20 / 100);
    v->taf = q->closure ? 0 : (int32_t)q->af * (Q20 / 100);
    if (q->closure) v->tav = v->tav / 2;        /* a voiced plosive's bar; a voiceless one is silent */
    if (q->ff) { v->tff = q->ff * 100 * Q16; v->tfd = (int32_t)(Q16 * 10 / (q->fq ? q->fq : 10)); }
    v->tasp = 0;
    if (q == &VC_PHONEMES[30]) {        /* H: breath through the next vowel's formants */
        uint32_t k;
        for (k = v->idx + 1u; k < v->n_seq; k++) {
            const vc_phoneme_t *nq = &VC_PHONEMES[v->seq[k]];
            if (nq->f1) { v->tf1 = nq->f1 * Q16; v->tf2 = nq->f2 * Q16; v->tf3 = nq->f3 * Q16; break; }
        }
        v->tasp = VC_ASP * (Q20 / 100); v->taf = v->taf / 2;
    }
}

VC_HOT void vc_render(vc_t *v, int32_t *out, uint32_t n)
{
    const vc_patch_t *p = &v->patch;
    uint32_t i, b;
    int32_t shift = (int32_t)p->shift - 6, vol, dry, sib, emph_mix, wave = p->wave, sub;
    uint32_t r = v->req_say;
    if (r != v->said) {
        v->said = r;
        if (v->n_seq) { v->speaking = 1; v->idx = 0; phoneme_start(v); }
    }
    vol = KK_MUL((int32_t)p->volume * 655, v->ch_vol, 16);
    dry = (int32_t)p->dry * 655;
    sib = (int32_t)p->sibil * 655;
    emph_mix = (int32_t)p->emph * 655;
    sub = (int32_t)p->sub * 655;
    for (i = 0; i < n; i += VC_DIV) {         /* a sample at 22.05 kHz, two out */
        int32_t g, nz, pink, voiced, speech, carrier, clevel, y, sum = 0;
        uint32_t j = i / VC_DIV;
        /* the speaker: its clock */
        if (v->speaking) {
            const vc_phoneme_t *q = &VC_PHONEMES[v->seq[v->idx]];
            if (q->closure && v->t_in == (int32_t)q->closure * 2 * (VC_RATE / 100) / 10 * 75 / (25 + (int32_t)p->speed)) {
                v->taf = (int32_t)q->af * (Q20 / 100);   /* the burst */
                v->tav = 0;
                if (!q->av) {                    /* a voiceless one: then breath, into the next vowel */
                    uint32_t k;
                    for (k = v->idx + 1u; k < v->n_seq; k++) {
                        const vc_phoneme_t *nq = &VC_PHONEMES[v->seq[k]];
                        if (nq->f1) { v->tf1 = nq->f1 * Q16; v->tf2 = nq->f2 * Q16; v->tf3 = nq->f3 * Q16; break; }
                    }
                    v->tasp = VC_ASP * (Q20 / 100);
                    v->left += VC_ASP_MS * (VC_RATE / 1000) * 75 / (25 + (int32_t)p->speed);
                }
            }
            v->t_in++;
            if (--v->left <= 0) {
                if (++v->idx >= v->n_seq) {
                    if (p->loop) { v->idx = 0; phoneme_start(v); }
                    else { v->speaking = 0; v->tav = v->taf = 0; }
                } else phoneme_start(v);
            }
        }
        if ((j & 15u) == 0) {                   /* the formants glide (~15 ms), their filters retuned */
            v->f1 += (v->tf1 - v->f1) >> 4; v->f2 += (v->tf2 - v->f2) >> 4; v->f3 += (v->tf3 - v->f3) >> 4;
            v->ffreq += (v->tff - v->ffreq) >> 2; v->fdamp += (v->tfd - v->fdamp) >> 2;
            {                                   /* f Hz Q16 -> 2 pi f / (2 fs), Q30, at 22.05 kHz run twice */
                v->k1 = (int32_t)(((int64_t)v->f1 * 152982) >> 16);
                v->k2 = (int32_t)(((int64_t)v->f2 * 152982) >> 16);
                v->k3 = (int32_t)(((int64_t)v->f3 * 152982) >> 16);
                v->kf = (int32_t)(((int64_t)v->ffreq * 152982) >> 16);
                if (v->kf > (int32_t)(Q30 * 0.85)) v->kf = (int32_t)(Q30 * 0.85);
            }
            /* bandwidths 70, 100, 150 Hz: damping = bw / f, Q16 */
            v->d1 = (int32_t)((70u << 16) / (uint32_t)(v->f1 >> 16 ? v->f1 >> 16 : 1));
            v->d2 = (int32_t)((100u << 16) / (uint32_t)(v->f2 >> 16 ? v->f2 >> 16 : 1));
            v->d3 = (int32_t)((150u << 16) / (uint32_t)(v->f3 >> 16 ? v->f3 >> 16 : 1));
        }
        v->av += (v->tav - v->av) >> 6;         /* ~3 ms */
        v->af += (v->taf - v->af) >> 6;
        v->asp += (v->tasp - v->asp) >> 6;
        v->gph += v->ginc;
        g = kk_saw(v->gph, v->ginc);
        nz = kk_noise(&v->seed);
        {                                       /* the carrier's hiss pink (-3 dB an octave, Kellet's three poles), as
                                                 * the keys' saw falls in the bands: the bands' compensation then makes
                                                 * it as even as the notes, not 11 dB brighter at the top */
            v->pk0 = KK_MUL(v->pk0, 65382, 16) + KK_MUL(nz, 6491, 16);
            v->pk1 = KK_MUL(v->pk1, 63111, 16) + KK_MUL(nz, 19432, 16);
            v->pk2 = KK_MUL(v->pk2, 37356, 16) + KK_MUL(nz, 68989, 16);
            pink = (v->pk0 + v->pk1 + v->pk2 + KK_MUL(nz, 12111, 16)) >> 2;
            v->pk3 += KK_MUL(pink - v->pk3, VC_NOISE_LP, 16);   /* and a gentle lowpass (~4 kHz): a soft hiss, not a hard one */
            pink = v->pk3;
        }
        voiced = KK_MUL(g, v->av, 20) + KK_MUL(nz, v->asp, 20);
        kk_svf_run(&v->r1, voiced, v->k1, v->d1);
        kk_svf_run(&v->r2, voiced, v->k2, v->d2);
        kk_svf_run(&v->r3, voiced, v->k3, v->d3);
        kk_svf_run(&v->rf, KK_MUL(nz, v->af, 20), v->kf, v->fdamp);
        speech = KK_MUL(v->r1.bp, v->d1, 16) + KK_MUL(KK_MUL(v->r2.bp, v->d2, 16), 52000, 16)
               + KK_MUL(KK_MUL(v->r3.bp, v->d3, 16), 30000, 16) + KK_MUL(v->rf.bp, v->fdamp, 16);
        speech = KK_MUL(speech, 3 * Q16 / 2, 16);
        /* the carrier: the keys (or the drone), the hiss on the voice's hiss */
        carrier = 0;
        clevel = 0;
        if (v->ext_left) v->ext_left--;
        {
            uint32_t k;
            int32_t drone_gate = p->drone_on && !v->held && (v->speaking || v->ext_left) ? Q20 : 0;
            for (k = 0; k <= VC_VOICES; k++) {
                vc_voice_t *c = k < VC_VOICES ? &v->v[k] : &v->drone;
                int32_t s, gt = k < VC_VOICES ? c->gate : drone_gate;
                if (k == VC_VOICES && (j & 127u) == 0) c->inc = kk_inc_note((int32_t)p->drone * Q16) * VC_DIV;
                c->env += KK_MUL(gt - c->env, gt > c->env ? v->k_cat : v->k_crel, 30);
                if (c->env < 64 && !gt) { c->env = 0; continue; }
                if (c->ph + c->inc < c->ph) c->sub ^= 1u;   /* the sub-octave square flips each cycle */
                c->ph += c->inc;
                s = wave == VC_SAW ? kk_saw(c->ph, c->inc)
                  : wave == VC_PULSE ? kk_pulse(c->ph, c->inc, 0x60000000u)
                  : (kk_saw(c->ph, c->inc) >> 1) + (kk_pulse(c->ph, c->inc, 0x30000000u) >> 1);
                s += KK_MUL(c->sub ? Q20 : -Q20, sub, 16);
                carrier += KK_MUL(s, c->env, 20) >> 1;   /* (four notes and a drone: half each) */
                clevel += c->env >> 1;
            }
        }
        /* the VSM 201's voiced / unvoiced switch: while the voice hisses (S, SH, F, a plosive's burst) its share of
         * the carrier is noise, so the consonants come out as hiss, not as the keys' buzz; SIBIL sets how far */
#if VC_UNVOICED
        if ((j & 15u) == 0) {                   /* (every 16 samples: 32-bit division only, fm1-dock's RULES) */
            int32_t hiss = v->ext_left ? 0 : v->af, sum_v = v->av + hiss;
            v->uv = sum_v > (Q20 >> 6) ? (int32_t)(((uint32_t)hiss << 10) / ((uint32_t)sum_v >> 6)) : 0;   /* Q16 */
            v->uv = KK_MUL(v->uv, VC_UV_BASE + KK_MUL(sib, VC_UV_SIBIL, 16), 16);   /* (SIBIL 30: about 28 % of the way to hiss) */
        }
        if (clevel > Q20) clevel = Q20;         /* (the noise as loud as the notes sounding: none without them) */
        carrier = KK_MUL(carrier, Q16 - v->uv, 16) + KK_MUL(KK_MUL(VC_NOISE_PINK ? pink : nz, clevel, 20), v->uv, 16);
#else
        carrier += KK_MUL(KK_MUL(nz, v->af, 20), sib, 16);
#endif
        /* the bands' gains, every 16 samples: each band's level in the voice, raised by the carrier's compensation
         * (VC_COMP) and the EMPHASIS knob's presence (VC_EMPH), over the voice's held loudness: a vowel and a hiss
         * keep the levels they have against each other, and the loudest sound gets gains summing to one */
        if ((j & 15u) == 0) {
            int32_t ec[VC_BANDS], t = 0, inv;
            for (b = 0; b < VC_BANDS; b++) {
                int32_t e = KK_MUL(v->env[b] >> 8, VC_COMP[b], 16);   /* Q16 */
                ec[b] = KK_MUL(e, Q16 + KK_MUL(VC_EMPH[b] - Q16, emph_mix, 16), 16);
                t += ec[b];
            }
            /* held: up at once, down over about a third of a second */
            if (t > v->peak) v->peak = t; else v->peak -= v->peak >> 9;
            inv = (int32_t)((1u << 30) / (uint32_t)(v->peak > VC_FLOOR ? v->peak : VC_FLOOR));   /* Q14 */
            for (b = 0; b < VC_BANDS; b++) v->gain[b] = KK_MUL(ec[b], inv, 14);   /* Q16 */
        }
        /* the twenty bands, each two biquads in a row: analyse the speech, put it on the carrier */
        {
            int32_t xm = speech * 32, xc = carrier * 8;   /* Q24 (the carrier with a little headroom) */
            for (b = 0; b < VC_BANDS; b++) {
                const int32_t *c = VC_COEF[b];
                int32_t a, e, ym, zm, yc, zc;
                int32_t src;
                ym = KK_MUL(c[0], xm - v->mx2[b], 28) - KK_MUL(c[1], v->my1[b], 28) - KK_MUL(c[2], v->my2[b], 28);
                v->mx2[b] = v->mx1[b]; v->mx1[b] = xm;
                zm = KK_MUL(c[0], ym - v->my2[b], 28) - KK_MUL(c[1], v->mz1[b], 28) - KK_MUL(c[2], v->mz2[b], 28);
                v->my2[b] = v->my1[b]; v->my1[b] = ym; v->mz2[b] = v->mz1[b]; v->mz1[b] = zm;
                a = zm < 0 ? -zm : zm;
                if (v->ext_left) a = v->ext[b];   /* the external voice's level instead (vc_ext_band) */
                e = v->env[b];
                e += KK_MUL(a - e, a > e ? v->k_att : v->k_rel, 30);
                v->env[b] = e;
                yc = KK_MUL(c[0], xc - v->cx2[b], 28) - KK_MUL(c[1], v->cy1[b], 28) - KK_MUL(c[2], v->cy2[b], 28);
                v->cx2[b] = v->cx1[b]; v->cx1[b] = xc;
                zc = KK_MUL(c[0], yc - v->cy2[b], 28) - KK_MUL(c[1], v->cz1[b], 28) - KK_MUL(c[2], v->cz2[b], 28);
                v->cy2[b] = v->cy1[b]; v->cy1[b] = yc; v->cz2[b] = v->cz1[b]; v->cz1[b] = zc;
                src = (int32_t)b - shift;
                if (src >= 0 && src < VC_BANDS) sum += KK_MUL(zc, v->gain[src], 16);
            }
            if ((j & 31u) == 0) for (b = 0; b < VC_BANDS; b++) v->meter[b] = v->env[b];
        }
        y = sum + (sum >> 1) + (sum >> 2) + KK_MUL(speech, dry, 16);   /* the bands (x 1.75, as loud as a vowel was before) and the dry voice */
        y = KK_MUL(y, vol, 16);
        y = kk_dc_run(&v->dc, y);
        {                                       /* up to 44.1 kHz: half way, then the sample */
            int32_t m = kk_out((v->y_prev >> 1) + (y >> 1)), z = kk_out(y);
            out[2 * i] += m;
            out[2 * i + 1] += m;
            if (i + 1u < n) { out[2 * i + 2] += z; out[2 * i + 3] += z; }
        }
        v->y_prev = y;
    }
}
