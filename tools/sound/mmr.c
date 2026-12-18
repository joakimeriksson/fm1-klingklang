/* SPDX-License-Identifier: GPL-3.0-only */
/* One MINIMOOG patch played on this computer, straight from mm_engine.c: a note held, mono float at 44.1 kHz, and
 * cutoff changes (as CC 74) at given seconds. For trying patch values fast (milliseconds a try), then the real
 * thing in the emulator. Build and run:
 *   cc -O2 -Imodules/lib -Imodules/minimoog -o build/mmr tools/sound/mmr.c modules/minimoog/mm_engine.c
 *   build/mmr OUT.f32 NOTE SECONDS v0 .. v35 [AT_S CUTOFF ...]   (the 36 values: an mm_patch_t, as mm_presets.h) */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mm_engine.h"
int main(int argc, char **argv)
{
    static mm_t m; mm_patch_t p; uint8_t *b = (uint8_t *)&p; int i, k, n, at = 0; int32_t buf[2 * 64]; float o[64];
    FILE *f = fopen(argv[1], "wb"); int note = atoi(argv[2]); double secs = atof(argv[3]);
    memset(&p, 0, sizeof p); for (i = 0; i < 36; i++) b[i] = (uint8_t)atoi(argv[4 + i]); strcpy(p.name, "FIT");
    mm_init(&m); mm_set_patch(&m, &p); mm_note_on(&m, (uint32_t)note, 100);
    n = (int)(secs * 44100 / 64);
    for (k = 0; k < n; k++) {
        while (40 + 2 * at + 1 < argc && k * 64 >= atof(argv[40 + 2 * at]) * 44100) {   /* a cutoff change (CC 74) */
            p.cutoff = (uint8_t)atoi(argv[40 + 2 * at + 1]); mm_set_patch(&m, &p); at++;
        }
        memset(buf, 0, sizeof buf); mm_render(&m, buf, 64);
        for (i = 0; i < 64; i++) o[i] = buf[2 * i] / 32768.f;
        fwrite(o, 4, 64, f);
    }
    fclose(f); return 0;
}
