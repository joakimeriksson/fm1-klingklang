#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# The KLINGKLANG film (tools/film/make.py): fm1-dock's SMK-37 firmware and the pack built, the song written, both
# loaded into an emulated SMK-37's flash, then the film.  -> build/film/klingklang-smk37.mp4
# Needs fm1-dock and fm1-emu beside this repository (fm1-emu built: cargo build --release), Docker for the
# toolchain, uv, ffmpeg.
set -e
cd "$(dirname "$0")/../.."
D="$(cd "${FM1_DOCK:-../fm1-dock}" && pwd)"
PY="uv run -q --with pillow python3"
mkdir -p build/film
[ -f "$D/build/fm1-dock-smk37.fwsc" ] || (cd "$D" && printf '#!/bin/sh\nexec %s "$@"\n' "$PY" > /tmp/kk-py && chmod +x /tmp/kk-py && PYTHON=/tmp/kk-py ./build.sh --board smk37)
tools/dock.sh klingklang
python3 tools/song.py -o build/film/song.hbk
rm -f build/film/flash.bin
python3 tools/film/emu_load.py "$D/build/fm1-dock-smk37.fwsc" "$D/build/modules/klingklang.dock" build/film/song.hbk build/film/flash.bin
$PY tools/film/make.py "$D/build/fm1-dock-smk37.fwsc" build/film/flash.bin build/film/klingklang-smk37.mp4
