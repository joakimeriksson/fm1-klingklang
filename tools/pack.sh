#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# The KLINGKLANG pack: all four modules built for the FM-1 (tools/dock.sh), into build/pack/ with their checksums.
#   tools/pack.sh   -> build/pack/{minimoog,vocoder,polymoog,robodrums,klingklang}.dock, the songs (*.hbk), SHA256SUMS
# Add them to an FM-1 running fm1-dock 1.0 or later from fm1-dock's page (Your own module), or:
#   uv run --with python-rtmidi ../fm1-dock/tools/dock.py deploy build/pack/minimoog.dock   (and the others)
set -e
cd "$(dirname "$0")/.."
D="${FM1_DOCK:-../fm1-dock}"
MODS="minimoog vocoder polymoog robodrums"
tools/dock.sh $MODS klingklang                 # (the pack: an fm1-dock whose hbmod builds packs)
mkdir -p build/pack
for m in $MODS klingklang; do cp "$D/build/modules/$m.dock" build/pack/; done
cp catalog/klingklang.json songs/*.hbk build/pack/   # (the songs: the page's Presets box restores them)
python3 tools/check_robots.py build/pack
(cd build/pack && shasum -a 256 *.dock *.hbk > SHA256SUMS && cat SHA256SUMS)
