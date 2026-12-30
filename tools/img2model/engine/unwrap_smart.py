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
        raise SystemExit("unwrap_smart: need IN.(npz|glb) OUT.npz [--target-tris N] [--height H]")
    in_p = Path(argv[0])
    out_p = Path(argv[1])
    target_tris = 48000
    target_h = 0.0
    i = 2
    while i < len(argv):
        if argv[i] == "--target-tris":
            target_tris = int(argv[i + 1]); i += 2
        elif argv[i] == "--height":
            target_h = float(argv[i + 1]); i += 2
        else:
            i += 1

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if in_p.suffix.lower() in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(in_p))
        meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        if not meshes:
            raise SystemExit(f"unwrap_smart: no meshes found in {in_p}")
        bpy.ops.object.select_all(action='DESELECT')
        for o in meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        obj = bpy.context.active_object
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if target_h > 0.0:
            co = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
            mn = co.min(axis=0); mx = co.max(axis=0)
            s = target_h / max(mx[2] - mn[2], 1e-6)
            cx = 0.5 * (mn[0] + mx[0]); cy = 0.5 * (mn[1] + mx[1])
            for v in obj.data.vertices:
                v.co.x = (v.co.x - cx) * s
                v.co.y = (v.co.y - cy) * s
                v.co.z = (v.co.z - mn[2]) * s
            obj.data.update()
    else:
        data = np.load(in_p)
        verts = data["verts"].astype(np.float64)
        faces = data["faces"].astype(np.int64)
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


    # Strip tiny floating dust/wisp components (< 2% of total faces) before decimation
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    visited = set()
    comps = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for lf in e.link_faces:
                    if lf.index not in visited:
                        visited.add(lf.index)
                        stack.append(lf)
        comps.append(comp)
    if len(comps) > 1:
        tot_f = len(bm.faces)
        keep_thresh = max(64, int(tot_f * 0.02))
        largest = max(comps, key=len)
        del_faces = []
        for comp in comps:
            if comp is not largest and len(comp) < keep_thresh:
                del_faces.extend(comp)
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Decimate cleanly BEFORE UV unwrap so zero UV seams are torn afterwards
    if target_tris > 0 and len(obj.data.polygons) > target_tris:
        mod = obj.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = max(0.05, float(target_tris) / float(len(obj.data.polygons)))
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Gentle volume-safe smoothing relaxes pinched decimation slivers on hair/ears/cheeks
    smod = obj.modifiers.new("Smooth", 'SMOOTH')
    smod.factor = 0.35
    smod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smod.name)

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
        angle_limit=math.radians(68.0),
        island_margin=0.005,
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
