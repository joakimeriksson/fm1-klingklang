#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# The KLINGKLANG pack and a song onto an FM-1 or SMK-37 over USB-MIDI, checked:
#   tools/smk_install.sh [SONG.hbk]          the pack and the song (default: songs/maschinen-zeit.hbk)
#   tools/smk_install.sh --song SONG.hbk     only the song (the pack on the unit already the latest)
# backs the unit's banks up (~/work/fm1-backups), moves off KLINGKLANG, deletes it, deploys the build from fm1-dock,
# writes the song, selects KLINGKLANG again (the pack reads its song only then) and reads the song back to compare.
set -e
cd "$(dirname "$0")/.."
ONLY_SONG=""
if [ "$1" = "--song" ]; then ONLY_SONG=1; shift; fi
SONG="${1:-songs/maschinen-zeit.hbk}"
PACK="${FM1_DOCK:-../fm1-dock}/build/modules/klingklang.dock"
D() { uv run -q --with python-rtmidi "${FM1_DOCK:-../fm1-dock}/tools/dock.py" "$@"; }
B="$HOME/work/fm1-backups/smk37-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$B"
D bank-get -o "$B/all-banks.hbk" || echo "(nothing to back up)"
if [ -z "$ONLY_SONG" ]; then
    D select CS-1
    D delete KLINGKLANG || true                 # (not there: a first install)
    D deploy "$PACK"
fi
D bank-put "$SONG" KLINGKLANG
D select CS-1
D select KLINGKLANG
D bank-get KLINGKLANG -o "$B/check.hbk"
cmp "$B/check.hbk" "$SONG"
D modules | tail -2
echo "INSTALLED-OK (backup: $B)"
