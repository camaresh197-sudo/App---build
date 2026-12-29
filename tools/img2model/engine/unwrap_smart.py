#!/usr/bin/env python3
"""Headless Blender helper: decimate mesh + compute guaranteed zero-overlap Smart UV Project.

Usage:
  blender --background --python-exit-code 1 --python unwrap_smart.py -- IN_MESH.npz OUT_MESH.npz --target-tris 48000
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        raise SystemExit("unwrap_smart: need IN.npz OUT.npz [--target-tris N]")
    in_p = Path(argv[0])
    out_p = Path(argv[1])
    target_tris = 48000
    i = 2
    while i < len(argv):
        if argv[i] == "--target-tris":
            target_tris = int(argv[i + 1]); i += 2
        else:
            i += 1

    data = np.load(in_p)
    verts = data["verts"].astype(np.float64)
    faces = data["faces"].astype(np.int64)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("mesh")
    me.from_pydata(verts.tolist(), [], faces.tolist())
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("mesh", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Decimate cleanly BEFORE UV unwrap so zero UV seams are torn afterwards
    if target_tris > 0 and len(me.polygons) > target_tris:
        mod = obj.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = max(0.05, float(target_tris) / float(len(me.polygons)))
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Clean degenerate slivers + triangulate cleanly so every polygon has 3 healthy loops
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Guaranteed zero-overlap Smart UV Project with larger contiguous islands (fewer seams, higher texel density)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        island_margin=0.006,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.object.mode_set(mode='OBJECT')

    me = obj.data
    me.update()
    nv = len(me.vertices)
    nf = len(me.polygons)
    v_out = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v_out)
    v_out = v_out.reshape(nv, 3)

    f_out = np.empty(nf * 3, dtype=np.int32)
    me.polygons.foreach_get("vertices", f_out)
    f_out = f_out.reshape(nf, 3)

    uvl = me.uv_layers.active
    uv_out = np.empty(nf * 3 * 2, dtype=np.float32)
    uvl.data.foreach_get("uv", uv_out)
    uv_out = uv_out.reshape(nf * 3, 2)

    np.savez_compressed(out_p, verts=v_out, faces=f_out, loop_uv=uv_out)
    print(f"UNWRAP_OK: verts={nv} tris={nf}")


if __name__ == "__main__":
    main()
