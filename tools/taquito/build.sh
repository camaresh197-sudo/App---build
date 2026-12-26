#!/bin/sh
# sh build.sh WORKDIR OUT.glb [notex]  -> geometry, textures, shading, GLB (about 30 s)
set -e; cd "$(dirname "$0")"; W=$1; mkdir -p "$W"
[ "$3" = notex ] || python3 tex.py "$W" & 
python3 geo.py "$W/g.npz"
for k in 0 1 2 3; do blender -b --factory-startup -P ao.py -- "$W/g.npz" "$W/ao_$k.npy" $k 4 > "$W/ao$k.log" 2>&1 & done
wait; python3 export.py "$W/g.npz" "$W" "$2" "$W"/ao_?.npy
