#!/bin/sh
# Build the harness against a modem_sound.c tree (default: the pinned b0d8a70 copy). Output in $OUT.
# Usage: tools/modem-sound/build.sh [src dir with modem_sound.c + modem_sound.h] [out dir]
set -e
H=$(cd "$(dirname "$0")" && pwd)
SRC=${1:-$HOME/RetroLab/src/86box-b0d8a70-modem}
OUT=${2:-$HOME/RetroLab/src/modem-sound-out}
mkdir -p "$OUT/inc/86box/modem"
cp "$SRC/modem_sound.h" "$OUT/inc/86box/modem/"
clang -O2 -std=c11 -Wall -Wno-unused-function -I"$H/stub" -I"$OUT/inc" -I"$SRC" "$H/render.c" -lm -o "$OUT/render"
echo "$OUT/render"
