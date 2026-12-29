#!/usr/bin/env python3
"""Unit tests for SculptSDF engine core invariants (pure math, fast, no downloads)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import EngineConfig
from engine.cues import compute_medial_depth, compute_sdf_2d, extract_cues
from engine.mesher import extract_mesh
from engine.sdf_engine import SDFVolume, _smax, solve_sdf
from engine.texturer import bake_mesh_textures
from engine.views import ROLE_AZIMUTH, ViewPanel, pad_foreground_rgb


def test_kuhn_mesher_sphere():
    """Exact sphere SDF -> watertight mesh with radius == 0.35 and outward normals."""
    n = 48
    step = 1.0 / (n - 1)
    origin = np.array([-0.5, -0.5, -0.5], dtype=np.float32)
    coords = origin[:, None] + np.arange(n, dtype=np.float32)[None, :] * step
    X, Y, Z = np.meshgrid(coords[0], coords[1], coords[2], indexing="ij")
    R = 0.35
    F = (np.sqrt(X * X + Y * Y + Z * Z) - R).astype(np.float32)
    vol = SDFVolume(F, origin, step, origin, origin + (n - 1) * step, "test", {})
    mesh = extract_mesh(vol, taubin_iters=2, newton_steps=2)
    assert len(mesh.verts) > 500 and len(mesh.faces) > 1000
    # Center shifted to z_min=0, x_mid=0, y_mid=0 -> center is (0, 0, R)
    c = np.array([0.0, 0.0, R], dtype=np.float32)
    radii = np.linalg.norm(mesh.verts - c[None, :], axis=1)
    err = float(np.abs(radii - R).mean())
    assert err < 0.015, f"sphere radius mean err too high: {err}"
    # Check outward normals point away from center
    out_dot = ((mesh.verts - c[None, :]) * mesh.normals).sum(axis=1)
    assert float((out_dot > 0).mean()) > 0.99, "normals not outward"
    print(f"PASS test_kuhn_mesher_sphere: V={len(mesh.verts)} F={len(mesh.faces)} mean_r_err={err:.4f}")


def test_multiview_quadruped_topology():
    """Synthetic 2-view arch (two separated legs + bridge) -> preserves gap under arch & 4 legs!"""
    H, W = 128, 128
    # Front view: two vertical legs + top bridge
    mf = np.zeros((H, W), dtype=bool)
    mf[16:56, 20:108] = True   # body
    mf[56:124, 24:46] = True   # left leg
    mf[56:124, 82:104] = True  # right leg
    # Side view: two separated leg pairs + body
    ms = np.zeros((H, W), dtype=bool)
    ms[16:56, 12:116] = True   # body
    ms[56:124, 18:40] = True   # front legs
    ms[56:124, 88:110] = True  # back legs

    rgb_f = np.full((H, W, 3), [0.8, 0.2, 0.2], dtype=np.float32)
    rgb_s = np.full((H, W, 3), [0.2, 0.2, 0.8], dtype=np.float32)
    vf = ViewPanel("front", ROLE_AZIMUTH["front"], rgb_f, mf, pad_foreground_rgb(rgb_f, mf), (0, 0, W, H), 1.0, 1.0, is_hero=True)
    vs = ViewPanel("side_r", ROLE_AZIMUTH["side_r"], rgb_s, ms, pad_foreground_rgb(rgb_s, ms), (0, 0, W, H), 1.0, 1.0)
    cues = [extract_cues(vf, use_depth=False), extract_cues(vs, use_depth=False)]
    cfg = EngineConfig(grid_res=72, use_depth=False, depth_strength=0.0, taubin_iters=3, atlas_size=256)
    vol = solve_sdf(cues, cfg)
    mesh = extract_mesh(vol, taubin_iters=3)

    # Check center under the belly (x=0, y=0, z=0.25) is strictly OUTSIDE (F > 0)
    ix = int(round((0.0 - vol.origin[0]) / vol.step))
    iy = int(round((0.0 - vol.origin[1]) / vol.step))
    iz = int(round((0.25 - vol.origin[2]) / vol.step))
    assert vol.sdf[ix, iy, iz] > 0.05, f"belly arch not hollow: F={vol.sdf[ix, iy, iz]}"

    # Check all 4 legs at z=0.25 are strictly INSIDE (F < 0)
    leg_pts = [(-0.22, -0.27), (0.22, -0.27), (-0.22, 0.27), (0.22, 0.27)]
    for lx, ly in leg_pts:
        gx = int(round((lx - vol.origin[0]) / vol.step))
        gy = int(round((ly - vol.origin[1]) / vol.step))
        assert vol.sdf[gx, gy, iz] < 0.0, f"missing leg at ({lx}, {ly}): F={vol.sdf[gx, gy, iz]}"

    tex = bake_mesh_textures(mesh, [vf, vs], height=1.0, atlas_size=256)
    assert tex.atlas.shape == (256, 256, 3)
    assert tex.loop_uv.shape == (len(mesh.faces) * 3, 2)
    print(f"PASS test_multiview_quadruped_topology: 4 legs + hollow arch verified, V={len(mesh.verts)} F={len(mesh.faces)}")


def test_singleview_non_mirrored_back():
    """Single-view disc with bright face center + dark rim -> back must get dark rim, NOT bright face!"""
    H, W = 128, 128
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt((xx - 64.0) ** 2 + (yy - 64.0) ** 2)
    mask = r <= 52.0
    rgb = np.zeros((H, W, 3), dtype=np.float32)
    rgb[mask] = [0.15, 0.10, 0.08]          # dark brown rim (hair/crust)
    rgb[r <= 30.0] = [0.95, 0.90, 0.85]     # bright face center
    vf = ViewPanel("front", 0.0, rgb, mask, pad_foreground_rgb(rgb, mask), (0, 0, W, H), 1.0, 1.0, is_hero=True)
    cues = [extract_cues(vf, use_depth=False)]
    cfg = EngineConfig(grid_res=64, use_depth=False, taubin_iters=3, atlas_size=256)
    vol = solve_sdf(cues, cfg)
    mesh = extract_mesh(vol, taubin_iters=3)
    tex = bake_mesh_textures(mesh, [vf], height=1.0, atlas_size=256)

    front_center = (mesh.normals[:, 1] < -0.7) & (np.abs(mesh.verts[:, 0]) < 0.15) & (np.abs(mesh.verts[:, 2] - 0.5) < 0.15)
    back_center = (mesh.normals[:, 1] > 0.7) & (np.abs(mesh.verts[:, 0]) < 0.15) & (np.abs(mesh.verts[:, 2] - 0.5) < 0.15)
    assert front_center.any() and back_center.any()
    f_lum = float(tex.colors[front_center].mean())
    b_lum = float(tex.colors[back_center].mean())
    assert f_lum > 0.65 and b_lum < 0.25, f"back mirrored front! f_lum={f_lum:.2f} b_lum={b_lum:.2f}"
    print(f"PASS test_singleview_non_mirrored_back: front_lum={f_lum:.2f} back_lum={b_lum:.2f}")


def test_hybrid_routing():
    """Verify hybrid auto-router picks cat for quadruped, human for upright turnaround, neural for single/bust."""
    from engine.hybrid import choose_backend

    dummy = np.ones((64, 64, 3), dtype=np.float32)
    mask = np.ones((64, 64), dtype=bool)
    # Single view -> neural
    assert choose_backend([ViewPanel("front", 0.0, dummy, mask, dummy, (0, 0, 64, 64), 0.8, 1.0)]) == "neural"
    # Quadruped turnaround (wide side > 1.38 * front) -> cat
    assert choose_backend([
        ViewPanel("front", 0.0, dummy, mask, dummy, (0, 0, 64, 64), 0.42, 1.0),
        ViewPanel("side_r", 90.0, dummy, mask, dummy, (0, 0, 64, 64), 1.25, 1.0),
        ViewPanel("back", 180.0, dummy, mask, dummy, (0, 0, 64, 64), 0.42, 1.0),
    ]) == "cat"
    # Upright human turnaround -> human
    assert choose_backend([
        ViewPanel("front", 0.0, dummy, mask, dummy, (0, 0, 64, 64), 0.55, 1.0),
        ViewPanel("back", 180.0, dummy, mask, dummy, (0, 0, 64, 64), 0.55, 1.0),
        ViewPanel("side_r", 90.0, dummy, mask, dummy, (0, 0, 64, 64), 0.25, 1.0),
    ]) == "human"
    # Wide bust (aspect >= 0.78, no back) -> neural
    assert choose_backend([
        ViewPanel("front", 0.0, dummy, mask, dummy, (0, 0, 64, 64), 0.85, 1.0),
        ViewPanel("side_r", 90.0, dummy, mask, dummy, (0, 0, 64, 64), 0.78, 1.0),
        ViewPanel("three_quarter_r", 38.0, dummy, mask, dummy, (0, 0, 64, 64), 0.82, 1.0),
    ]) == "neural"
    print("PASS test_hybrid_routing: cat / human / neural routing verified")


def test_enclosed_bg_hole_cutout():
    """Verify enclosed gray background loop (e.g. strap/handle) is cut out while interior bright logo stays solid."""
    from engine.views import cut_mask

    H, W = 128, 128
    rgb = np.full((H, W, 3), 0.82, dtype=np.float32)     # studio gray backdrop
    rgb[20:108, 24:104] = [0.12, 0.12, 0.14]             # dark backpack body
    rgb[44:72, 40:64] = 0.82                             # enclosed gray strap loop hole (28x24 = 672px)
    rgb[44:60, 72:88] = [0.96, 0.96, 0.96]               # bright white patch/eye (must NOT be punched!)
    fg = cut_mask(rgb, tol=0.10)
    assert not fg[58, 52], "enclosed gray strap hole should be cut out!"
    assert fg[52, 80], "bright white logo patch must stay foreground!"
    print("PASS test_enclosed_bg_hole_cutout: strap hole removed, white patch preserved")


if __name__ == "__main__":
    test_kuhn_mesher_sphere()
    test_multiview_quadruped_topology()
    test_singleview_non_mirrored_back()
    test_hybrid_routing()
    test_enclosed_bg_hole_cutout()
    print("ALL ENGINE UNIT TESTS PASSED")
