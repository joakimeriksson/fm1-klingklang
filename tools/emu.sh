#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# A module built for the FM-1 (tools/dock.sh) in fm1-emu: deployed into fm1-dock's empty release, then played.
#   tools/emu.sh MODULE MS KEYS     (KEYS: fm1-live's FM1_BENCH_KEYS, from the deploy's end; see fm1-dock's tools/dock.py)
#   -> build/emu/MODULE/audio.wav, panel.png, log.txt; prints the render's worst block and the overruns
set -e
cd "$(dirname "$0")/.."
D="${FM1_DOCK:-../fm1-dock}"
M="$1"; MS="$2"; K="$3"
FW="${FM1_DOCK_FWSC:-build/fw/fm1-dock-1.0.1-empty.fwsc}"
python3 "$D/tools/dock.py" emu --fwsc "$FW" --deploy "$D/build/modules/$M.dock" --ms "$MS" --keys "$K" --out "build/emu/$M"
