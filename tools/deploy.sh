#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# The KLINGKLANG pack onto an FM-1 or SMK-37 running fm1-dock 1.0 or later, over USB-MIDI, from this computer.
#   tools/deploy.sh [--port NAME] [MODULE ...]     (default: all four)
# Takes the .dock files from build/pack/ if they are there (tools/pack.sh), else from this repository's latest
# release (gh). Needs an fm1-dock checkout beside this one (cloned if missing) and uv.
set -e
cd "$(dirname "$0")/.."
D="${FM1_DOCK:-../fm1-dock}"
PORT=""
if [ "$1" = "--port" ]; then PORT="--port $2"; shift 2; fi
[ $# -gt 0 ] || set -- minimoog vocoder polymoog robodrums
[ -d "$D" ] || gh repo clone joakimeriksson/fm1-dock "$D" -- --depth 1
if [ ! -f build/pack/minimoog.dock ]; then
    mkdir -p build/pack
    TAG="$(gh release list -R joakimeriksson/fm1-klingklang -L 1 --json tagName -q '.[0].tagName')"   # (prereleases too)
    gh release download "$TAG" -R joakimeriksson/fm1-klingklang -D build/pack --clobber
fi
(cd build/pack && shasum -a 256 -c SHA256SUMS)
DOCK="uv run -q --with python-rtmidi $D/tools/dock.py"
echo "--- the unit"
$DOCK info $PORT
for m in "$@"; do
    echo "--- $m"
    $DOCK deploy "build/pack/$m.dock" $PORT
done
echo "--- now on it"
$DOCK modules $PORT
