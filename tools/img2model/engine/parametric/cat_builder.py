#!/usr/bin/env python3
"""Procedural quad-topology Quadruped Cat builder (runs headless inside Blender).

Reads `param_spec.json` produced by `fit_cat_sheet()` and builds a clean, anatomical,
Subdivision-Surface, Godot-riggable 3D cat:
  - Curved feline torso (deep chest, graceful waist, rounded haunches, neck, layered chest ruff)
  - Sculpted feline head (rounded cranium, soft cheeks, tapered muzzle, nose pad, chin)
  - Separate glossy golden/colored eyeballs with dark vertical slit pupils
  - Separate cupped triangular pointed ears with warm inner ear hollow
  - 4 articulated feline legs (front shoulders/forearms/paws + hind thighs/hocks/paws)
  - Graceful curved fluffy tapered tail
  - Automatic Cycles ortho studio renders + .blend + .glb
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

# Reuse clean Blender helpers from human_builder in same directory
sys.path.insert(0, str(Path(__file__).resolve().parent))
from human_builder import (
    add_subsurf_mesh,
    loft_rings,
    loft_tube,
    make_pbr_mat,
    parse_args,
    render_and_export,
)


def build_cat(spec: dict, root):
    H = float(spec.get("height", 1.0))
    pr = spec["proportions"]
    cols = spec["colors"]

    mat_fur = make_pbr_mat("fur", cols["fur"], rough=0.84, spec=0.22)
    mat_chest = make_pbr_mat("chest_fur", cols.get("chest_fur", cols["fur"]), rough=0.86, spec=0.20)
    mat_ear_in = make_pbr_mat("inner_ear", cols.get("inner_ear", [0.28, 0.21, 0.20]), rough=0.72, spec=0.25)
    mat_nose = make_pbr_mat("nose", cols.get("nose", [0.16, 0.12, 0.12]), rough=0.42, spec=0.48)
    mat_eye = make_pbr_mat("eye", cols.get("eye", [0.88, 0.72, 0.22]), rough=0.10, spec=0.90)
    mat_pupil = make_pbr_mat("pupil", cols.get("pupil", [0.02, 0.02, 0.02]), rough=0.06, spec=0.92)

    L = float(pr.get("body_len", 1.05 * H))
    W = float(pr.get("body_w", 0.34 * H))
    HW = float(pr.get("head_w", 0.30 * H))
    tswing = float(pr.get("tail_swing", -1.0))

    objs = []
    # Coordinate convention: -Y is front (nose), +Y is back (tail), +Z is up, ground Z=0
    y_chest = -0.32 * L
    y_rump = 0.28 * L

    # ------------------------------------------------------------------ 1. FELINE TORSO + NECK (ref_up=+Z!)
    torso_pts = [
        (0.0, y_chest - 0.09 * L, 0.69 * H),   # upper neck base
        (0.0, y_chest - 0.05 * L, 0.56 * H),   # lower neck / chest front
        (0.0, y_chest + 0.04 * L, 0.48 * H),   # shoulders / deep chest
        (0.0, y_chest + 0.20 * L, 0.49 * H),   # ribcage
        (0.0, 0.02 * L,           0.49 * H),   # waist
        (0.0, y_rump - 0.08 * L,  0.50 * H),   # pelvis / haunches
        (0.0, y_rump + 0.03 * L,  0.48 * H),   # rump
        (0.0, y_rump + 0.08 * L,  0.45 * H),   # tail root
    ]
    torso_r = [
        (0.32 * W, 0.10 * H),
        (0.45 * W, 0.14 * H),
        (0.50 * W, 0.17 * H),
        (0.49 * W, 0.17 * H),
        (0.43 * W, 0.15 * H),
        (0.48 * W, 0.17 * H),
        (0.38 * W, 0.14 * H),
        (0.18 * W, 0.07 * H),
    ]
    objs.append(add_subsurf_mesh("Torso", loft_tube(torso_pts, torso_r, seg=24, ref_up=(0.0, 0.0, 1.0)), mat_fur, root, subsurf=2))

    # Soft layered chest ruff draping smoothly over front chest
    ruff_specs = [
        (0.0,       y_chest - 0.07 * L, 0.62 * H, 0.0,       y_chest - 0.10 * L, 0.37 * H, 0.28 * W),
        (-0.18 * W, y_chest - 0.05 * L, 0.62 * H, -0.22 * W, y_chest - 0.07 * L, 0.40 * H, 0.21 * W),
        ( 0.18 * W, y_chest - 0.05 * L, 0.62 * H,  0.22 * W, y_chest - 0.07 * L, 0.40 * H, 0.21 * W),
        (-0.28 * W, y_chest - 0.02 * L, 0.61 * H, -0.30 * W, y_chest - 0.03 * L, 0.46 * H, 0.15 * W),
        ( 0.28 * W, y_chest - 0.02 * L, 0.61 * H,  0.30 * W, y_chest - 0.03 * L, 0.46 * H, 0.15 * W),
    ]
    for i, (x0, y0, z0, x1, y1, z1, r) in enumerate(ruff_specs):
        pts = [(x0, y0, z0), ((x0 + x1) * 0.5, min(y0, y1) - 0.015 * L, (z0 + z1) * 0.5), (x1, y1, z1)]
        objs.append(add_subsurf_mesh(f"ChestRuff_{i}",
                                     loft_tube(pts, [(r, r * 0.72), (r * 0.88, r * 0.65), (r * 0.22, r * 0.18)], seg=12),
                                     mat_chest, root, subsurf=1))

    # ------------------------------------------------------------------ 2. COMPACT ROUND FELINE HEAD + SHORT MUZZLE
    hc = Vector((0.0, y_chest - 0.10 * L, 0.76 * H))
    hrx = 0.52 * HW
    hry = 0.48 * HW
    hrz = 0.138 * H

    def cat_head_deform(ri, s, ang, x, y, z):
        # Fluffy wider feline cheeks on lower-mid rings
        if ri in (2, 3) and abs(math.cos(ang)) > 0.35:
            x *= 1.16
        # Slight forehead bridge flatten
        if ri == 5 and math.sin(ang) < -0.5:
            y += 0.03 * hry
        return x, y, z

    head_rings = [
        (hc.x, hc.y + 0.01 * H, hc.z - 0.92 * hrz, 0.44 * hrx, 0.46 * hry),
        (hc.x, hc.y - 0.01 * H, hc.z - 0.58 * hrz, 0.84 * hrx, 0.84 * hry),
        (hc.x, hc.y - 0.01 * H, hc.z - 0.18 * hrz, 1.04 * hrx, 0.98 * hry),
        (hc.x, hc.y + 0.00 * H, hc.z + 0.18 * hrz, 1.00 * hrx, 1.00 * hry),
        (hc.x, hc.y + 0.01 * H, hc.z + 0.56 * hrz, 0.86 * hrx, 0.88 * hry),
        (hc.x, hc.y + 0.01 * H, hc.z + 0.86 * hrz, 0.56 * hrx, 0.58 * hry),
        (hc.x, hc.y + 0.01 * H, hc.z + 1.02 * hrz, 0.24 * hrx, 0.25 * hry),
    ]
    objs.append(add_subsurf_mesh("Head", loft_rings(head_rings, seg=24, deform_fn=cat_head_deform), mat_fur, root, subsurf=2))

    # Short compact feline muzzle + twin whisker pads (NOT a long fox snout!)
    muz_pts = [
        (0.0, hc.y - 0.52 * hry, hc.z - 0.24 * hrz),
        (0.0, hc.y - 0.92 * hry, hc.z - 0.26 * hrz),
        (0.0, hc.y - 1.12 * hry, hc.z - 0.28 * hrz),
    ]
    muz_r = [
        (0.54 * hrx, 0.40 * hrz),
        (0.42 * hrx, 0.32 * hrz),
        (0.22 * hrx, 0.18 * hrz),
    ]
    objs.append(add_subsurf_mesh("Muzzle", loft_tube(muz_pts, muz_r, seg=18, ref_up=(0.0, 0.0, 1.0)), mat_fur, root, subsurf=2))

    # Cute feline triangular nose pad
    nose_pts = [
        (0.0, hc.y - 1.06 * hry, hc.z - 0.18 * hrz),
        (0.0, hc.y - 1.18 * hry, hc.z - 0.20 * hrz),
    ]
    objs.append(add_subsurf_mesh("Nose", loft_tube(nose_pts, [(0.15 * hrx, 0.11 * hrz), (0.07 * hrx, 0.06 * hrz)], seg=12, ref_up=(0.0, 0.0, 1.0)),
                                 mat_nose, root, subsurf=1))

    # ------------------------------------------------------------------ 3. POINTED CUPPED EARS + HORIZONTAL ALMOND EYES
    for side_s in (-1.0, 1.0):
        tag = "R" if side_s > 0 else "L"
        e0 = Vector((side_s * 0.56 * hrx, hc.y + 0.04 * hry, hc.z + 0.66 * hrz))
        e1 = Vector((side_s * 0.74 * hrx, hc.y - 0.02 * hry, hc.z + 1.20 * hrz))
        e2 = Vector((side_s * 0.82 * hrx, hc.y - 0.06 * hry, hc.z + 1.66 * hrz))
        objs.append(add_subsurf_mesh(
            f"Ear_{tag}",
            loft_tube([e0, e1, e2], [(0.36 * hrx, 0.20 * hry), (0.24 * hrx, 0.12 * hry), (0.04 * hrx, 0.03 * hry)], seg=14),
            mat_fur, root, subsurf=2,
        ))
        ie0 = e0 + Vector((side_s * 0.02 * hrx, -0.14 * hry, 0.04 * hrz))
        ie1 = e1 + Vector((side_s * 0.01 * hrx, -0.11 * hry, -0.02 * hrz))
        ie2 = e2 + Vector((0.0, -0.05 * hry, -0.14 * hrz))
        objs.append(add_subsurf_mesh(
            f"InnerEar_{tag}",
            loft_tube([ie0, ie1, ie2], [(0.21 * hrx, 0.06 * hry), (0.12 * hrx, 0.04 * hry), (0.02 * hrx, 0.02 * hry)], seg=10),
            mat_ear_in, root, subsurf=1,
        ))

        # Horizontal golden almond cat eye (ref_up=+Z -> WIDE horizontal, SLEEK vertical!)
        eye_pos = Vector((side_s * 0.44 * hrx, hc.y - 0.84 * hry, hc.z + 0.10 * hrz))
        eye_pts = [
            eye_pos + Vector((0.0,  0.14 * hry, 0.0)),
            eye_pos + Vector((0.0,  0.00 * hry, 0.0)),
            eye_pos + Vector((0.0, -0.14 * hry, 0.0)),
        ]
        objs.append(add_subsurf_mesh(
            f"Eye_{tag}",
            loft_tube(eye_pts, [(0.18 * hrx, 0.12 * hrz), (0.25 * hrx, 0.17 * hrz), (0.10 * hrx, 0.08 * hrz)],
                      seg=16, ref_up=(0.0, 0.0, 1.0)),
            mat_eye, root, subsurf=2,
        ))
        # Crisp vertical black slit pupil
        pup_pos = eye_pos + Vector((0.0, -0.14 * hry, 0.0))
        pup_pts = [
            pup_pos + Vector((0.0, 0.0, -0.11 * hrz)),
            pup_pos + Vector((0.0, -0.025 * hry, 0.0)),
            pup_pos + Vector((0.0, 0.0,  0.11 * hrz)),
        ]
        objs.append(add_subsurf_mesh(
            f"Pupil_{tag}",
            loft_tube(pup_pts, [(0.025 * hrx, 0.03 * hry), (0.065 * hrx, 0.04 * hry), (0.025 * hrx, 0.03 * hry)], seg=10),
            mat_pupil, root, subsurf=1,
        ))

    # ------------------------------------------------------------------ 4. FOUR ARTICULATED FELINE LEGS + PAWS
    leg_x = 0.25 * W
    for side_s in (-1.0, 1.0):
        tag = "R" if side_s > 0 else "L"
        lx = side_s * leg_x
        fl_pts = [
            (lx * 0.90, y_chest + 0.03 * L, 0.48 * H),
            (lx * 0.98, y_chest + 0.06 * L, 0.34 * H),
            (lx * 1.00, y_chest + 0.02 * L, 0.18 * H),
            (lx * 1.00, y_chest + 0.00 * L, 0.05 * H),
            (lx * 1.00, y_chest - 0.06 * L, 0.032 * H),
        ]
        fl_r = [
            (0.24 * W, 0.26 * W),
            (0.19 * W, 0.21 * W),
            (0.15 * W, 0.16 * W),
            (0.14 * W, 0.15 * W),
            (0.16 * W, 0.032 * H),
        ]
        objs.append(add_subsurf_mesh(f"FrontLeg_{tag}", loft_tube(fl_pts, fl_r, seg=16), mat_fur, root, subsurf=2))

        hl_pts = [
            (lx * 0.95, y_rump - 0.04 * L, 0.50 * H),
            (lx * 1.04, y_rump - 0.02 * L, 0.36 * H),
            (lx * 1.02, y_rump + 0.08 * L, 0.22 * H),
            (lx * 1.00, y_rump + 0.06 * L, 0.06 * H),
            (lx * 1.00, y_rump + 0.00 * L, 0.032 * H),
        ]
        hl_r = [
            (0.26 * W, 0.32 * W),
            (0.22 * W, 0.26 * W),
            (0.15 * W, 0.17 * W),
            (0.14 * W, 0.15 * W),
            (0.16 * W, 0.032 * H),
        ]
        objs.append(add_subsurf_mesh(f"HindLeg_{tag}", loft_tube(hl_pts, hl_r, seg=16), mat_fur, root, subsurf=2))

    # ------------------------------------------------------------------ 5. GRACEFUL CURVED FLUFFY TAIL (Tucked near haunch)
    tail_pts = [
        (0.0,               y_rump + 0.06 * L, 0.46 * H),
        (tswing * 0.04 * W, y_rump + 0.15 * L, 0.38 * H),
        (tswing * 0.14 * W, y_rump + 0.24 * L, 0.26 * H),
        (tswing * 0.28 * W, y_rump + 0.29 * L, 0.20 * H),
        (tswing * 0.38 * W, y_rump + 0.31 * L, 0.24 * H),
        (tswing * 0.44 * W, y_rump + 0.32 * L, 0.31 * H),
    ]
    tail_r = [
        (0.17 * W, 0.17 * W),
        (0.22 * W, 0.22 * W),
        (0.24 * W, 0.24 * W),
        (0.23 * W, 0.23 * W),
        (0.18 * W, 0.18 * W),
        (0.08 * W, 0.08 * W),
    ]
    objs.append(add_subsurf_mesh("Tail", loft_tube(tail_pts, tail_r, seg=16), mat_fur, root, subsurf=2))
    return objs


def main():
    t0 = time.time()
    spec_path, out_dir, res, samples, views, do_render, do_glb = parse_args()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    root = bpy.data.objects.new("ModelRoot", None)
    bpy.context.scene.collection.objects.link(root)
    objs = build_cat(spec, root)
    render_and_export(spec.get("name", spec_path.stem), float(spec.get("height", 1.0)), objs, root, out_dir, res, samples, views, do_render, do_glb, t0)


if __name__ == "__main__":
    main()
