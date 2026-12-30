#!/bin/sh
# His head from scratch to pictures. usage: look.sh PICTURE [WORKDIR]   (leaves look_front.png, look_side.png, full.png in WORKDIR)
set -e
H=$(cd "$(dirname "$0")" && pwd); PIC=$(readlink -f "$1"); D=${2:-/dev/shm/duo}; mkdir -p "$D"; cd "$H"
[ "$D/bare.npz" -nt man_fit.npz ] && [ "$D/bare.npz" -nt trace.py ] || { python3 bare.py save "$D/bare.npz"; rm -f "$D/geo.npz"; }
[ "$D/geo.npz" -nt head.py ] && [ "$D/geo.npz" -nt detail.py ] || blender -b --factory-startup -P head.py -- geo "$D/bare.npz" "$D/geo.npz" > "$D/geo.log" 2>&1
python3 skin.py "$PIC" "$D/geo.npz" "$D/bare.npz" "$D/tex" > "$D/skin.log" 2>&1
python3 hair_read.py "$PIC" "$D/tex" > "$D/hair.log" 2>&1
for v in front side; do blender -b --factory-startup -t 2 -P head.py -- render "$D/bare.npz" "$D/tex" "$D/look_$v.png" $v > "$D/$v.log" 2>&1 & done; wait
python3 calib.py "$PIC" "$D/look_front.png" "$D/look_side.png" > "$D/calib.log" 2>&1
python3 compare.py "$PIC" "$D"
grep "^skin\|^lids\|Error\|Trace" "$D/calib.log" || true
