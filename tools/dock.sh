#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build modules for the FM-1 with fm1-dock's tools/hbmod.py (JieLi's toolchain, Docker on a Mac):
#   tools/dock.sh [MODULE ...]  (default: all)  -> $FM1_DOCK/build/modules/MODULE.dock
set -e
cd "$(dirname "$0")/.."
D="$(cd "${FM1_DOCK:-../fm1-dock}" && pwd)"
HERE="$(pwd)"
# (default: all; a pack, a module.cfg with parts =, only with an fm1-dock whose hbmod builds packs)
if [ $# -eq 0 ]; then
    for m in $(ls modules | grep -v '^lib$'); do
        if grep -q '^parts' "modules/$m/module.cfg" && ! grep -q 'def pack_parts' "$D/tools/hbmod.py"; then
            echo "dock.sh: $m is a pack: this fm1-dock's hbmod does not build packs (fm1-dock PR #157); passed over" >&2
            continue
        fi
        set -- "$@" "$m"
    done
fi
DIRS=""
for m in "$@"; do DIRS="$DIRS $HERE/modules/$m"; done
cd "$D" && JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}" HB_MOUNT="$HERE" python3 tools/hbmod.py $DIRS
