#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# A module on this computer (tests/kk_host.c): tools/host.sh MODULE SCRIPT [OUT]  -> OUT.wav, OUT-<ms>.png
#   FM1_DOCK: an fm1-dock checkout (default ../fm1-dock)
set -e
cd "$(dirname "$0")/.."
D="${FM1_DOCK:-../fm1-dock}"
M="$1"; S="$2"; O="${3:-build/host/$M}"
mkdir -p build/host "$(dirname "$O")"
cc -O2 -std=c11 -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -Wno-missing-field-initializers -fsanitize=address,undefined \
   "-DHB_DESC=const hb_module_t hb_module" -I"$D/firmware/dock" -I"$D/firmware/gen" -Imodules/lib \
   -o "build/host/$M.bin" tests/kk_host.c modules/"$M"/*.c
"build/host/$M.bin" "$O" "$S"
for p in "$O"-*.ppm; do
    [ -f "$p" ] || continue
    sips -s format png "$p" --out "${p%.ppm}.png" >/dev/null && rm "$p"
done
