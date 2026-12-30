#!/usr/bin/env python3
"""Procedural quad-topology Human A-Pose builder (runs headless inside Blender).

Reads `param_spec.json` produced by `fitter.py` and builds a clean, multi-part,
Subdivision-Surface, Godot-riggable 3D human character:
  - Sculpted anatomical head (cranium, brow, nose bridge/tip, cheekbones, jaw, chin, ears)
    with smoothly feathered front-face decal + 3D layered hair cap & bangs/locks
  - Optional over-ear headphones (padded headband + beveled earcups)
  - Clean quad T-shirt torso + short sleeves + ribbed collar + front-chest graphic decal
    (pure clean shirt fabric on sides/sleeves/back — zero stretching or arm-skin bleed)
  - Sculpted arms + 5-finger hands at the exact fitted A-pose angle
  - Clean quad jeans (pelvis + separated anatomical legs + cuffs)
  - Sculpted sneakers (upper, padded collar, tongue, separate contrast midsole)
  - Optional sculpted backpack + curved shoulder straps
  - Automatic Cycles ortho studio renders (front, three_quarter, side, back) + .blend + .glb

Run:
  blender --background --python-exit-code 1 --python human_builder.py -- param_spec.json --out OUT_DIR
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("human_builder: need PARAM_SPEC.json --out OUT_DIR")
    spec_path = Path(argv[0])
    out_dir = spec_path.parent / "model"
    res = 640
    samples = 16
    views = ["front", "three_quarter", "side", "back"]
    do_render = True
    do_glb = True
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--out":
            out_dir = Path(argv[i + 1]); i += 2
        elif a == "--res":
            res = int(argv[i + 1]); i += 2
        elif a == "--samples":
            samples = int(argv[i + 1]); i += 2
        elif a == "--views":
            views = [v.strip() for v in argv[i + 1].split(",") if v.strip()]; i += 2
        elif a == "--no-render":
            do_render = False; i += 1
        elif a == "--no-glb":
            do_glb = False; i += 1
        else:
            i += 1
    return spec_path, out_dir, res, samples, views, do_render, do_glb


def srgb_to_lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col_lin(rgb) -> tuple[float, float, float, float]:
    return (srgb_to_lin(float(rgb[0])), srgb_to_lin(float(rgb[1])), srgb_to_lin(float(rgb[2])), 1.0)


def make_pbr_mat(name: str, rgb, rough: float = 0.72, metal: float = 0.0, spec: float = 0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = col_lin(rgb)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    return m


def make_decal_mat(name: str, base_rgb, decal_path: Path, rough: float = 0.78, feather_x=(0.08, 0.92), feather_y=(0.08, 0.92)):
    """Material that cleanly blends a front-projected UV decal onto a solid PBR base color with soft feathered edges."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # UV -> Separate XYZ
    uv_n = nt.nodes.new("ShaderNodeUVMap")
    uv_n.uv_map = "UVMap"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_n.outputs["UV"], sep.inputs["Vector"])

    # Front-facing normal check (world normal Y < -0.25 so decal ONLY appears on front, never back!)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    # Map normal.y from [-0.28, -0.68] -> [0, 1] so decals stay strictly on front face/chest
    mr_n = nt.nodes.new("ShaderNodeMapRange")
    mr_n.clamp = True
    mr_n.inputs["From Min"].default_value = -0.28
    mr_n.inputs["From Max"].default_value = -0.68
    nt.links.new(sep_n.outputs["Y"], mr_n.inputs["Value"])

    def soft_window(sock, lo, hi, margin=0.10):
        m1 = nt.nodes.new("ShaderNodeMapRange"); m1.clamp = True
        m1.inputs["From Min"].default_value = lo
        m1.inputs["From Max"].default_value = lo + margin
        nt.links.new(sock, m1.inputs["Value"])
        m2 = nt.nodes.new("ShaderNodeMapRange"); m2.clamp = True
        m2.inputs["From Min"].default_value = hi
        m2.inputs["From Max"].default_value = hi - margin
        nt.links.new(sock, m2.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
        nt.links.new(m1.outputs["Result"], mul.inputs[0])
        nt.links.new(m2.outputs["Result"], mul.inputs[1])
        return mul.outputs["Value"]

    wx = soft_window(sep.outputs["X"], feather_x[0], feather_x[1], margin=0.10)
    wy = soft_window(sep.outputs["Y"], feather_y[0], feather_y[1], margin=0.10)
    mxy = nt.nodes.new("ShaderNodeMath"); mxy.operation = 'MULTIPLY'
    nt.links.new(wx, mxy.inputs[0]); nt.links.new(wy, mxy.inputs[1])
    mn = nt.nodes.new("ShaderNodeMath"); mn.operation = 'MULTIPLY'
    nt.links.new(mxy.outputs["Value"], mn.inputs[0])
    nt.links.new(mr_n.outputs["Result"], mn.inputs[1])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(decal_path))
    tex.extension = 'EXTEND'
    nt.links.new(uv_n.outputs["UV"], tex.inputs["Vector"])

    # Also multiply by decal PNG alpha (strictly kills any background pixels at waist/chin!)
    mall = nt.nodes.new("ShaderNodeMath"); mall.operation = 'MULTIPLY'
    nt.links.new(mn.outputs["Value"], mall.inputs[0])
    nt.links.new(tex.outputs["Alpha"], mall.inputs[1])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["A"].default_value = col_lin(base_rgb)
    nt.links.new(mall.outputs["Value"], mix.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    return m


def add_subsurf_mesh(name: str, bm: bmesh.types.BMesh, mat, parent, subsurf: int = 2, smooth: bool = True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    me.materials.append(mat)
    if subsurf > 0:
        mod = o.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = subsurf
        mod.render_levels = subsurf
    return o


def project_front_uv(obj, x0: float, x1: float, z0: float, z1: float):
    """Assign clean orthographic front planar UVs onto an object's mesh."""
    me = obj.data
    uvl = me.uv_layers.new(name="UVMap")
    dx = max(x1 - x0, 1e-5)
    dz = max(z1 - z0, 1e-5)
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            u = (v.x - x0) / dx
            w = (v.z - z0) / dz
            uvl.data[li].uv = (u, w)


def loft_rings(rings, seg: int = 24, cap_bot: bool = True, cap_top: bool = True, deform_fn=None) -> bmesh.types.BMesh:
    """Create a clean quad loft from rings = [(cx, cy, cz, rx, ry), ...]."""
    bm = bmesh.new()
    v_rings = []
    for ri, (cx, cy, cz, rx, ry) in enumerate(rings):
        ring = []
        for s in range(seg):
            ang = 2.0 * math.pi * s / seg
            ca, sa = math.cos(ang), math.sin(ang)
            x = cx + rx * ca
            y = cy + ry * sa
            z = cz
            if deform_fn is not None:
                x, y, z = deform_fn(ri, s, ang, x, y, z)
            ring.append(bm.verts.new((x, y, z)))
        v_rings.append(ring)
    for r0, r1 in zip(v_rings[:-1], v_rings[1:]):
        for s in range(seg):
            sn = (s + 1) % seg
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_bot and len(v_rings) >= 1:
        bm.faces.new(list(reversed(v_rings[0])))
    if cap_top and len(v_rings) >= 1:
        bm.faces.new(v_rings[-1])
    return bm


def loft_tube(
    points,
    radii,
    seg: int = 16,
    cap_start: bool = True,
    cap_end: bool = True,
    ref_up=(0.0, -1.0, 0.0),
) -> bmesh.types.BMesh:
    """Clean quad tube along a 3D spine curve `points` with deterministic radii `(r_lateral, r_up)`."""
    bm = bmesh.new()
    pts = [Vector(p) for p in points]
    rings = []
    prev_n = Vector(ref_up).normalized()
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        n = prev_n - t * prev_n.dot(t)
        if n.length < 1e-4:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.8 else Vector((0.0, -1.0, 0.0))
            n = (ref - t * ref.dot(t)).normalized()
        else:
            n.normalize()
        prev_n = n
        b = t.cross(n).normalized()
        r = radii[i]
        rx, ry = (r, r) if isinstance(r, (int, float)) else (r[0], r[1])
        ring = []
        for s in range(seg):
            ang = 2.0 * math.pi * s / seg
            pos = p + b * (rx * math.cos(ang)) + n * (ry * math.sin(ang))
            ring.append(bm.verts.new(pos))
        rings.append(ring)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for s in range(seg):
            sn = (s + 1) % seg
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])
    return bm


def build_human(spec: dict, spec_dir: Path, root):
    H = float(spec.get("height", 1.0))
    pr = spec["proportions"]
    acc = spec.get("accessories", {})
    cols = spec["colors"]
    decals = spec.get("decals", {})

    mat_skin = make_pbr_mat("skin", cols["skin"], rough=0.60, spec=0.35)
    mat_hair = make_pbr_mat("hair", cols["hair"], rough=0.80, spec=0.22)
    mat_shirt_plain = make_pbr_mat("shirt_plain", cols["shirt"], rough=0.86, spec=0.15)
    mat_pants = make_pbr_mat("pants", cols["pants"], rough=0.88, spec=0.14)
    mat_shoe = make_pbr_mat("shoes", cols["shoes"], rough=0.52, spec=0.40)
    mat_sole = make_pbr_mat("sole", cols.get("sole", [0.92, 0.93, 0.91]), rough=0.72, spec=0.25)
    mat_hp = make_pbr_mat("headphones", cols.get("headphones", [0.09, 0.09, 0.10]), rough=0.32, metal=0.18, spec=0.50)
    mat_hp_pad = make_pbr_mat("headphones_pad", [0.05, 0.05, 0.06], rough=0.75, spec=0.20)
    mat_bp = make_pbr_mat("backpack", cols.get("backpack", [0.10, 0.10, 0.11]), rough=0.85, spec=0.15)

    shirt_decal_p = spec_dir / decals["shirt_front"] if decals.get("shirt_front") else None
    if shirt_decal_p and shirt_decal_p.exists():
        mat_shirt = make_decal_mat("shirt_front_decal", cols["shirt"], shirt_decal_p, rough=0.86,
                                   feather_x=(0.06, 0.94), feather_y=(0.05, 0.95))
    else:
        mat_shirt = mat_shirt_plain

    face_decal_p = spec_dir / decals["face_front"] if decals.get("face_front") else None
    if face_decal_p and face_decal_p.exists():
        mat_head = make_decal_mat("head_face_decal", cols["skin"], face_decal_p, rough=0.60,
                                  feather_x=(0.08, 0.92), feather_y=(0.06, 0.94))
    else:
        mat_head = mat_skin

    hw = float(pr["head_w"]) * 0.5
    hd = float(pr["head_d"]) * 0.5
    nw = float(pr["neck_w"]) * 0.5
    cw = float(pr["chest_w"]) * 0.5
    cd = float(pr["chest_d"]) * 0.5
    ww = float(pr["waist_w"]) * 0.5
    wd = float(pr["waist_d"]) * 0.5
    hip_w = float(pr["hip_w"]) * 0.5
    hip_d = float(pr["hip_d"]) * 0.5
    tw = float(pr["thigh_w"]) * 0.5
    aw = float(pr["ankle_w"]) * 0.5
    flen = float(pr["foot_len"])
    arm_deg = float(pr.get("arm_angle_deg", 28.0))

    objs = []

    # ------------------------------------------------------------------ 1. HEAD & NECK
    z_chin = 0.856 * H
    z_crown = 0.988 * H
    h_head = z_crown - z_chin

    def head_deform(ri, s, ang, x, y, z):
        front = max(0.0, -math.sin(ang))
        cx_frac = abs(math.cos(ang))
        nose_w = math.exp(-((cx_frac / 0.22) ** 2))
        if ri == 4:
            y -= 0.16 * hd * front * nose_w
        elif ri == 5:
            y -= 0.10 * hd * front * nose_w
        elif ri == 6:
            y -= 0.05 * hd * front * math.exp(-((cx_frac / 0.65) ** 2))
        elif ri == 3:
            y -= 0.05 * hd * front * math.exp(-((cx_frac / 0.38) ** 2))
        elif ri == 2:
            y -= 0.05 * hd * front * math.exp(-((cx_frac / 0.35) ** 2))
        if ri in (1, 2) and math.sin(ang) < 0:
            x *= 0.90
        return x, y, z

    head_rings = [
        (0.0,  0.008 * H, z_chin - 0.005 * H, 0.32 * hw, 0.35 * hd),
        (0.0, -0.005 * H, z_chin + 0.06 * h_head, 0.58 * hw, 0.68 * hd),
        (0.0, -0.007 * H, z_chin + 0.18 * h_head, 0.80 * hw, 0.86 * hd),
        (0.0, -0.003 * H, z_chin + 0.32 * h_head, 0.92 * hw, 0.95 * hd),
        (0.0,  0.000 * H, z_chin + 0.46 * h_head, 0.97 * hw, 0.98 * hd),
        (0.0,  0.002 * H, z_chin + 0.60 * h_head, 1.00 * hw, 1.00 * hd),
        (0.0,  0.004 * H, z_chin + 0.74 * h_head, 0.98 * hw, 1.01 * hd),
        (0.0,  0.006 * H, z_chin + 0.88 * h_head, 0.84 * hw, 0.88 * hd),
        (0.0,  0.004 * H, z_crown,                0.42 * hw, 0.46 * hd),
    ]
    o_head = add_subsurf_mesh("Head", loft_rings(head_rings, seg=28, deform_fn=head_deform), mat_head, root, subsurf=2)
    project_front_uv(o_head, -hw * 0.96, hw * 0.96, z_chin - 0.005 * H, z_crown - 0.008 * H)
    objs.append(o_head)

    # Neck with smooth sternocleidomastoid taper into collar
    neck_rings = [
        (0.0, 0.008 * H, 0.790 * H, nw * 1.18, nw * 1.08),
        (0.0, 0.007 * H, 0.828 * H, nw * 0.94, nw * 0.92),
        (0.0, 0.005 * H, 0.870 * H, nw * 0.96, nw * 0.95),
    ]
    objs.append(add_subsurf_mesh("Neck", loft_rings(neck_rings, seg=20), mat_skin, root, subsurf=2))

    # Ears
    for side_s in (-1.0, 1.0):
        ear_pts = [
            (side_s * hw * 0.94, 0.006 * H, z_chin + 0.34 * h_head),
            (side_s * hw * 1.05, 0.010 * H, z_chin + 0.48 * h_head),
            (side_s * hw * 1.02, 0.008 * H, z_chin + 0.60 * h_head),
        ]
        objs.append(add_subsurf_mesh(f"Ear_{'R' if side_s > 0 else 'L'}",
                                     loft_tube(ear_pts, [(0.007 * H, 0.011 * H), (0.009 * H, 0.015 * H), (0.006 * H, 0.010 * H)], seg=12),
                                     mat_skin, root, subsurf=1))

    # ------------------------------------------------------------------ 2. LAYERED TOUSLED 3D HAIR
    def hair_cap_deform(ri, s, ang, x, y, z):
        sin_a = math.sin(ang)
        if sin_a < -0.10 and ri <= 2:
            y += 0.42 * hd * (-sin_a)
            z += 0.022 * H * (-sin_a)
        wave = 1.0 + 0.055 * math.sin(ang * 7.0 + ri * 1.3)
        x *= wave; y *= wave
        return x, y, z

    hair_rings = [
        (0.0, 0.014 * H, z_chin + 0.42 * h_head, hw * 1.08, hd * 1.10),
        (0.0, 0.012 * H, z_chin + 0.58 * h_head, hw * 1.15, hd * 1.14),
        (0.0, 0.010 * H, z_chin + 0.76 * h_head, hw * 1.18, hd * 1.16),
        (0.0, 0.008 * H, z_chin + 0.92 * h_head, hw * 1.02, hd * 1.04),
        (0.0, 0.006 * H, z_crown + 0.018 * H,    hw * 0.56, hd * 0.60),
    ]
    objs.append(add_subsurf_mesh("HairCap", loft_rings(hair_rings, seg=24, deform_fn=hair_cap_deform), mat_hair, root, subsurf=2))

    # Layered tousled locks around forehead, temples, crown, and back nape
    locks = [
        [(-0.22, -0.25, 0.98), (-0.46, -0.82, 0.90), (-0.56, -0.98, 0.74)],
        [( 0.00, -0.28, 1.00), (-0.14, -0.88, 0.89), (-0.24, -1.02, 0.75)],
        [( 0.24, -0.25, 0.99), ( 0.26, -0.86, 0.88), ( 0.12, -1.00, 0.74)],
        [( 0.48, -0.18, 0.94), ( 0.72, -0.68, 0.82), ( 0.68, -0.86, 0.68)],
        [(-0.52, -0.18, 0.94), (-0.76, -0.64, 0.82), (-0.72, -0.82, 0.66)],
        # Tousled crown spikes/tufts
        [(-0.28, -0.05, 0.98), (-0.64, -0.05, 1.10), (-0.92,  0.04, 0.96)],
        [( 0.30, -0.05, 0.98), ( 0.66, -0.04, 1.10), ( 0.94,  0.04, 0.94)],
        [( 0.00,  0.05, 1.00), (-0.06,  0.22, 1.14), (-0.14,  0.48, 1.06)],
        [( 0.14,  0.10, 1.00), ( 0.30,  0.34, 1.12), ( 0.44,  0.62, 1.00)],
        # Back nape locks
        [(-0.44,  0.78, 0.66), (-0.48,  0.98, 0.48), (-0.42,  0.96, 0.34)],
        [( 0.00,  0.84, 0.64), ( 0.00,  1.04, 0.46), ( 0.00,  1.00, 0.30)],
        [( 0.44,  0.78, 0.66), ( 0.48,  0.98, 0.48), ( 0.42,  0.96, 0.34)],
    ]
    for li, pts_rel in enumerate(locks):
        pts = [(px * hw * 1.12, py * hd * 1.12, z_chin + pz * h_head) for px, py, pz in pts_rel]
        r0 = 0.017 * H
        objs.append(add_subsurf_mesh(f"HairLock_{li}",
                                     loft_tube(pts, [(r0 * 1.1, r0 * 0.75), (r0 * 0.95, r0 * 0.65), (r0 * 0.25, r0 * 0.20)], seg=10),
                                     mat_hair, root, subsurf=1))

    # ------------------------------------------------------------------ 3. OVER-EAR HEADPHONES
    if acc.get("headphones", False):
        hb_pts = []
        for k in range(13):
            t = k / 12.0
            ang = math.pi * (0.06 + 0.88 * t)
            hx = -math.cos(ang) * (hw * 1.24)
            hz = (z_chin + 0.50 * h_head) + math.sin(ang) * (0.60 * h_head + 0.020 * H)
            hy = 0.010 * H
            hb_pts.append((hx, hy, hz))
        objs.append(add_subsurf_mesh("Headband",
                                     loft_tube(hb_pts, [(0.006 * H, 0.011 * H)] * len(hb_pts), seg=12, ref_up=(0.0, -1.0, 0.0)),
                                     mat_hp, root, subsurf=2))
        for side_s in (-1.0, 1.0):
            z_ear = z_chin + 0.49 * h_head
            cup_pts = [
                (side_s * hw * 1.02, 0.010 * H, z_ear),
                (side_s * hw * 1.18, 0.010 * H, z_ear),
                (side_s * hw * 1.32, 0.010 * H, z_ear),
                (side_s * hw * 1.40, 0.010 * H, z_ear),
            ]
            cup_r = [
                (0.023 * H, 0.031 * H),
                (0.026 * H, 0.035 * H),
                (0.023 * H, 0.031 * H),
                (0.014 * H, 0.019 * H),
            ]
            objs.append(add_subsurf_mesh(f"EarCup_{'R' if side_s > 0 else 'L'}",
                                         loft_tube(cup_pts, cup_r, seg=20, ref_up=(0.0, 0.0, 1.0)), mat_hp, root, subsurf=1))
            pad_pts = [
                (side_s * hw * 0.98, 0.010 * H, z_ear),
                (side_s * hw * 1.14, 0.010 * H, z_ear),
            ]
            objs.append(add_subsurf_mesh(f"EarPad_{'R' if side_s > 0 else 'L'}",
                                         loft_tube(pad_pts, [(0.025 * H, 0.033 * H), (0.026 * H, 0.034 * H)], seg=20, ref_up=(0.0, 0.0, 1.0)),
                                         mat_hp_pad, root, subsurf=1))

    # ------------------------------------------------------------------ 4. T-SHIRT TORSO + TRAPEZIUS + COLLAR
    z_hem = 0.515 * H
    z_waist = 0.585 * H
    z_chest = 0.725 * H
    z_sh = 0.795 * H
    z_neck_base = 0.832 * H

    def torso_deform(ri, s, ang, x, y, z):
        ca = math.cos(ang); sa = math.sin(ang)
        # Anatomical chest curve + gently flattened back + smooth trapezius shoulder drop
        if sa < 0 and ri in (3, 4):
            y *= 1.06
        elif sa > 0:
            y *= 0.93
        if ri == 4:
            # Slope outer shoulder caps naturally downward
            z -= 0.018 * H * (ca * ca)
        return x, y, z

    torso_rings = [
        (0.0, 0.002 * H, z_hem,             max(ww, hip_w * 0.96), max(wd, hip_d * 0.95)),
        (0.0, 0.003 * H, z_waist,           ww * 1.00,             wd * 1.00),
        (0.0, 0.002 * H, 0.655 * H,         (ww + cw) * 0.50,      (wd + cd) * 0.50),
        (0.0, 0.000 * H, z_chest,           cw * 1.02,             cd * 1.04),
        (0.0, 0.003 * H, z_sh,              cw * 1.12,             cd * 0.86),
        (0.0, 0.006 * H, z_neck_base - 0.012 * H, nw * 1.75,       nw * 1.38),
        (0.0, 0.007 * H, z_neck_base,       nw * 1.28,             nw * 1.22),
    ]
    o_shirt = add_subsurf_mesh("TShirt", loft_rings(torso_rings, seg=28, deform_fn=torso_deform), mat_shirt, root, subsurf=2)
    project_front_uv(o_shirt, -cw * 0.96, cw * 0.96, z_hem + 0.015 * H, z_neck_base - 0.010 * H)
    objs.append(o_shirt)

    col_rings = [
        (0.0, 0.007 * H, z_neck_base - 0.009 * H, nw * 1.32, nw * 1.26),
        (0.0, 0.007 * H, z_neck_base + 0.004 * H, nw * 1.18, nw * 1.14),
    ]
    objs.append(add_subsurf_mesh("Collar", loft_rings(col_rings, seg=24), mat_shirt_plain, root, subsurf=1))

    # ------------------------------------------------------------------ 5. SLEEVES, ARMS & 5-FINGER HANDS
    arm_rad = math.radians(arm_deg)
    dx_a = math.sin(arm_rad)
    dz_a = -math.cos(arm_rad)
    arm_len_upper = 0.148 * H
    arm_len_fore = 0.138 * H

    for side_s in (-1.0, 1.0):
        tag = "R" if side_s > 0 else "L"
        # Embed shoulder origin smoothly inside torso so deltoid/sleeve flows naturally (no shoulder bulb)
        p_sh_in = Vector((side_s * cw * 0.70, 0.004 * H, z_sh - 0.016 * H))
        p_sh = Vector((side_s * cw * 0.96, 0.004 * H, z_sh - 0.024 * H))
        dir_u = Vector((side_s * dx_a, -0.03, dz_a)).normalized()
        p_slv_mid = p_sh + dir_u * (0.044 * H)
        p_slv_end = p_sh + dir_u * (0.090 * H)
        p_elbow = p_sh + dir_u * arm_len_upper
        dir_f = Vector((side_s * (dx_a * 0.95), -0.07, dz_a)).normalized()
        p_wrist = p_elbow + dir_f * arm_len_fore

        # Smooth T-shirt sleeve sloping seamlessly from trapezius/shoulder into hem
        slv_r = [
            (0.028 * H, 0.030 * H),
            (0.033 * H, 0.035 * H),
            (0.033 * H, 0.034 * H),
            (0.032 * H, 0.033 * H),
        ]
        objs.append(add_subsurf_mesh(f"Sleeve_{tag}",
                                     loft_tube([p_sh_in, p_sh, p_slv_mid, p_slv_end], slv_r, seg=18),
                                     mat_shirt_plain, root, subsurf=2))

        arm_pts = [
            p_sh,
            p_sh + dir_u * (0.065 * H),
            p_elbow,
            p_elbow + dir_f * (0.052 * H),
            p_wrist + dir_f * (0.008 * H),
        ]
        arm_r = [
            (0.028 * H, 0.029 * H),
            (0.025 * H, 0.026 * H),
            (0.021 * H, 0.022 * H),
            (0.022 * H, 0.021 * H),
            (0.0155 * H, 0.0125 * H),
        ]
        objs.append(add_subsurf_mesh(f"Arm_{tag}", loft_tube(arm_pts, arm_r, seg=16), mat_skin, root, subsurf=2))

        # Sculpted Palm (overlaps 10mm into wrist so there is zero dark crease!) + 5 Fingers
        palm_dir = dir_f
        palm_out = Vector((0.0, -1.0, 0.0))
        palm_side = palm_dir.cross(palm_out).normalized() * side_s
        p_palm_in = p_wrist - palm_dir * (0.010 * H)
        p_palm_mid = p_wrist + palm_dir * (0.018 * H)
        p_knuckles = p_wrist + palm_dir * (0.038 * H)
        objs.append(add_subsurf_mesh(
            f"Palm_{tag}",
            loft_tube([p_palm_in, p_wrist, p_palm_mid, p_knuckles],
                      [(0.0145 * H, 0.0115 * H), (0.0165 * H, 0.0115 * H), (0.0195 * H, 0.0095 * H), (0.020 * H, 0.008 * H)], seg=14),
            mat_skin, root, subsurf=1,
        ))
        f_specs = [
            (-0.013 * H, 0.030 * H, 0.0044 * H),
            (-0.004 * H, 0.034 * H, 0.0046 * H),
            ( 0.004 * H, 0.031 * H, 0.0043 * H),
            ( 0.013 * H, 0.024 * H, 0.0038 * H),
        ]
        for fi, (lat, flen_f, frad) in enumerate(f_specs):
            f0 = p_knuckles + palm_side * lat - palm_dir * (0.003 * H)
            f1 = f0 + palm_dir * (flen_f * 0.55) + palm_out * (0.003 * H)
            f2 = f0 + palm_dir * flen_f + palm_out * (0.006 * H)
            objs.append(add_subsurf_mesh(
                f"Finger_{tag}_{fi}",
                loft_tube([f0, f1, f2], [frad, frad * 0.88, frad * 0.58], seg=8),
                mat_skin, root, subsurf=1,
            ))
        th0 = p_wrist + palm_dir * (0.014 * H) - palm_side * (0.015 * H) + palm_out * (0.004 * H)
        th1 = th0 + (palm_dir * 0.55 - palm_side * 0.65 + palm_out * 0.25).normalized() * (0.019 * H)
        th2 = th1 + (palm_dir * 0.70 - palm_side * 0.45 + palm_out * 0.30).normalized() * (0.015 * H)
        objs.append(add_subsurf_mesh(
            f"Thumb_{tag}",
            loft_tube([th0, th1, th2], [0.0055 * H, 0.0050 * H, 0.0038 * H], seg=8),
            mat_skin, root, subsurf=1,
        ))

    # ------------------------------------------------------------------ 6. TAILORED JEANS (Unified Hip-Thigh Contour)
    z_crotch = 0.435 * H
    z_knee = 0.245 * H
    z_ankle = 0.056 * H

    def pelvis_deform(ri, s, ang, x, y, z):
        # Natural glute curve in back (+Y) and flatter front (-Y)
        sa = math.sin(ang)
        if sa > 0 and ri in (1, 2):
            y *= 1.12
        elif sa < 0:
            y *= 0.92
        return x, y, z

    pelvis_rings = [
        (0.0, 0.003 * H, z_crotch - 0.015 * H, hip_w * 0.78, hip_d * 0.80),
        (0.0, 0.003 * H, 0.455 * H,            hip_w * 0.99, hip_d * 1.00),
        (0.0, 0.002 * H, 0.495 * H,            hip_w * 0.98, hip_d * 0.98),
        (0.0, 0.002 * H, z_hem + 0.025 * H,    hip_w * 0.90, hip_d * 0.90),
    ]
    objs.append(add_subsurf_mesh("JeansPelvis", loft_rings(pelvis_rings, seg=24, deform_fn=pelvis_deform), mat_pants, root, subsurf=2))

    # Legs originate cleanly inside hip block (no waist/thigh pinch gap!) and taper realistically
    leg_cx = max(tw * 1.06, hip_w * 0.54)
    for side_s in (-1.0, 1.0):
        tag = "R" if side_s > 0 else "L"
        lx_top = side_s * (leg_cx * 0.92)
        lx_mid = side_s * (leg_cx * 1.02)
        lx_bot = side_s * (leg_cx * 1.12)
        leg_rings = [
            (lx_bot, 0.002 * H, z_ankle,            aw * 1.16, aw * 1.24),
            (lx_bot, 0.006 * H, 0.145 * H,          aw * 1.32, aw * 1.40),
            (lx_mid, 0.002 * H, z_knee,             tw * 0.82, tw * 0.86),
            (lx_top, 0.000 * H, 0.355 * H,          tw * 0.98, tw * 1.02),
            (lx_top, 0.002 * H, z_crotch + 0.022 * H, tw * 1.08, hip_d * 0.94),
            (lx_top * 0.82, 0.002 * H, 0.495 * H,   tw * 0.94, hip_d * 0.92),
        ]
        objs.append(add_subsurf_mesh(f"Leg_{tag}", loft_rings(leg_rings, seg=20), mat_pants, root, subsurf=2))

    # ------------------------------------------------------------------ 7. SCULPTED SNEAKERS (Proper Horizontal Orientation!)
    for side_s in (-1.0, 1.0):
        tag = "R" if side_s > 0 else "L"
        sx_heel = side_s * leg_cx * 1.12
        # Subtle natural 7-deg outward toe stance
        toe_out = side_s * 0.015 * H
        heel_y = 0.044 * H
        toe_y = heel_y - flen
        # Upper sneaker body (ref_up=+Z so rx=horizontal width, ry=vertical height!)
        shoe_pts = [
            (sx_heel,                   heel_y,                0.036 * H),
            (sx_heel + toe_out * 0.25,  heel_y - 0.26 * flen,  0.044 * H),
            (sx_heel + toe_out * 0.58,  heel_y - 0.58 * flen,  0.032 * H),
            (sx_heel + toe_out * 0.85,  toe_y + 0.14 * flen,   0.024 * H),
            (sx_heel + toe_out,         toe_y,                 0.018 * H),
        ]
        shoe_r = [
            (aw * 1.05, 0.022 * H),
            (aw * 1.18, 0.028 * H),
            (aw * 1.24, 0.021 * H),
            (aw * 1.15, 0.015 * H),
            (aw * 0.72, 0.010 * H),
        ]
        objs.append(add_subsurf_mesh(f"Sneaker_{tag}",
                                     loft_tube(shoe_pts, shoe_r, seg=18, ref_up=(0.0, 0.0, 1.0)),
                                     mat_shoe, root, subsurf=2))
        # Flat wide rubber midsole touching Z=0 (ref_up=+Z -> WIDE horizontal, THIN vertical!)
        sole_pts = [
            (sx_heel,                   heel_y + 0.004 * H,    0.009 * H),
            (sx_heel + toe_out * 0.35,  heel_y - 0.35 * flen,  0.009 * H),
            (sx_heel + toe_out * 0.72,  heel_y - 0.72 * flen,  0.009 * H),
            (sx_heel + toe_out,         toe_y - 0.003 * H,     0.008 * H),
        ]
        sole_r = [
            (aw * 1.12, 0.009 * H),
            (aw * 1.24, 0.009 * H),
            (aw * 1.30, 0.008 * H),
            (aw * 0.80, 0.007 * H),
        ]
        objs.append(add_subsurf_mesh(f"SneakerSole_{tag}",
                                     loft_tube(sole_pts, sole_r, seg=16, ref_up=(0.0, 0.0, 1.0)),
                                     mat_sole, root, subsurf=1))

    # ------------------------------------------------------------------ 8. OPTIONAL BACKPACK
    if acc.get("backpack", False):
        bp_y = cd + 0.048 * H
        bp_rings = [
            (0.0, bp_y, 0.560 * H, cw * 0.68, 0.046 * H),
            (0.0, bp_y + 0.008 * H, 0.620 * H, cw * 0.80, 0.056 * H),
            (0.0, bp_y + 0.004 * H, 0.710 * H, cw * 0.76, 0.052 * H),
            (0.0, bp_y - 0.008 * H, 0.775 * H, cw * 0.56, 0.036 * H),
        ]
        objs.append(add_subsurf_mesh("Backpack", loft_rings(bp_rings, seg=20), mat_bp, root, subsurf=2))
        pk_rings = [
            (0.0, bp_y + 0.048 * H, 0.575 * H, cw * 0.55, 0.018 * H),
            (0.0, bp_y + 0.052 * H, 0.625 * H, cw * 0.58, 0.022 * H),
            (0.0, bp_y + 0.044 * H, 0.665 * H, cw * 0.50, 0.015 * H),
        ]
        objs.append(add_subsurf_mesh("BackpackPocket", loft_rings(pk_rings, seg=16), mat_bp, root, subsurf=2))
        for side_s in (-1.0, 1.0):
            sx_str = side_s * cw * 0.58
            st_pts = [
                (sx_str, cd + 0.020 * H, 0.580 * H),
                (sx_str * 1.12, -cd * 0.88, 0.620 * H),
                (sx_str * 1.05, -cd * 0.96, 0.720 * H),
                (sx_str * 0.90, -cd * 0.40, 0.798 * H),
                (sx_str * 0.78, cd + 0.025 * H, 0.755 * H),
            ]
            objs.append(add_subsurf_mesh(f"Strap_{'R' if side_s > 0 else 'L'}",
                                         loft_tube(st_pts, [(0.013 * H, 0.005 * H)] * len(st_pts), seg=10),
                                         mat_bp, root, subsurf=1))

    return objs


def render_and_export(name: str, H_target: float, objs, root, out_dir: Path, res: int, samples: int, views, do_render: bool, do_glb: bool, t0: float):
    scene = bpy.context.scene
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.context.view_layer.update()

    # Apply subsurf modifiers cleanly before measuring/exporting? Keep live for .blend; gltf export applies them
    bmn = Vector((1e9, 1e9, 1e9)); bmx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            bmn.x = min(bmn.x, w.x); bmn.y = min(bmn.y, w.y); bmn.z = min(bmn.z, w.z)
            bmx.x = max(bmx.x, w.x); bmx.y = max(bmx.y, w.y); bmx.z = max(bmx.z, w.z)
    # Normalize height strictly to H_target, base at Z=0
    s = H_target / max(bmx.z - bmn.z, 1e-6)
    cx = 0.5 * (bmn.x + bmx.x)
    cy = 0.5 * (bmn.y + bmx.y)
    root.scale = (s, s, s)
    root.location = (-cx * s, -cy * s, -bmn.z * s)
    bpy.context.view_layer.update()

    bmn = Vector((1e9, 1e9, 1e9)); bmx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            bmn.x = min(bmn.x, w.x); bmn.y = min(bmn.y, w.y); bmn.z = min(bmn.z, w.z)
            bmx.x = max(bmx.x, w.x); bmx.y = max(bmx.y, w.y); bmx.z = max(bmx.z, w.z)
    W = bmx.x - bmn.x; D = bmx.y - bmn.y; H = bmx.z - bmn.z
    center = Vector(((bmn.x + bmx.x) * 0.5, (bmn.y + bmx.y) * 0.5, (bmn.z + bmx.z) * 0.5))

    # Studio lighting (matches build.py)
    world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.55, 0.58, 0.65, 1.0)
    bg.inputs[1].default_value = 0.45

    def sun(nm, loc, energy, col=(1, 1, 1), angle=0.25):
        bpy.ops.object.light_add(type='SUN', location=loc)
        l = bpy.context.active_object; l.name = nm
        l.data.energy = energy; l.data.color = col; l.data.angle = angle
        l.rotation_euler = (center - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return l

    sun("key", (-2.0, -3.0, 3.0), 3.2, (1.0, 0.96, 0.92), 0.3)
    sun("fill", (3.0, -2.0, 1.2), 1.2, (0.80, 0.88, 1.0), 0.5)
    sun("rim", (0.6, 3.0, 2.6), 2.0, (1.0, 0.94, 0.85), 0.4)

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_data.type = 'ORTHO'
    cam_data.clip_start = 0.01; cam_data.clip_end = 200.0

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    try:
        scene.cycles.use_denoising = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
    except Exception:
        scene.cycles.use_denoising = False
    scene.render.resolution_x = res; scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'Standard'

    span = max(H, W, D, 1e-3)

    def set_cam(v):
        if v == "front":
            d = Vector((0, -1, 0)); ortho = max(H, W) * 1.12
        elif v == "back":
            d = Vector((0, 1, 0)); ortho = max(H, W) * 1.12
        elif v == "side":
            d = Vector((1, 0, 0)); ortho = max(H, D) * 1.12
        elif v in ("three_quarter", "34"):
            az = math.radians(35); el = math.radians(12)
            d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            ortho = max(H, abs(W * math.cos(az)) + abs(D * math.sin(az))) * 1.12
        else:
            raise SystemExit(f"human_builder: unknown view {v}")
        cam.location = center + d * (span * 4.0)
        cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.ortho_scale = ortho

    if do_render:
        rdir = out_dir / "renders"; rdir.mkdir(parents=True, exist_ok=True)
        for v in views:
            set_cam(v)
            scene.render.filepath = str(rdir / f"{v}.png")
            bpy.ops.render.render(write_still=True)

    set_cam("three_quarter")
    blend_path = out_dir / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    if do_glb:
        glb_path = out_dir / f"{name}.glb"
        bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_apply=True, export_cameras=False, export_lights=False)

    # Count evaluated triangles
    deps = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for o in objs:
        eo = o.evaluated_get(deps)
        em = eo.to_mesh()
        em.calc_loop_triangles()
        tris += len(em.loop_triangles)
        eo.to_mesh_clear()

    print(f"BUILD_OK {name}: parts={len(objs)} tris={tris} size={W:.3f}x{D:.3f}x{H:.3f} ({time.time() - t0:.1f}s)")
    print(f"out: {blend_path} | renders: {out_dir / 'renders'}")


def main():
    t0 = time.time()
    spec_path, out_dir, res, samples, views, do_render, do_glb = parse_args()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    root = bpy.data.objects.new("ModelRoot", None)
    bpy.context.scene.collection.objects.link(root)
    objs = build_human(spec, spec_path.parent, root)
    render_and_export(spec.get("name", spec_path.stem), float(spec.get("height", 1.0)), objs, root, out_dir, res, samples, views, do_render, do_glb, t0)


if __name__ == "__main__":
    main()
