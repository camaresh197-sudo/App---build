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
from engine.texturer import MultiViewProjector, bake_mesh_textures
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
    """Verify hybrid auto-router defaults to hunyuan and zero-overlap UV baking works cleanly."""
    from engine.hybrid import choose_backend
    from engine.mesher import MeshData
    from engine.texturer import bake_on_existing_uvs

    dummy = np.ones((64, 64, 3), dtype=np.float32)
    mask = np.ones((64, 64), dtype=bool)
    vf = ViewPanel("front", 0.0, dummy, mask, dummy, (0, 0, 64, 64), 0.8, 1.0)
    assert choose_backend([vf]) == "hunyuan"
    # Verify bake_on_existing_uvs produces valid atlas + matching loop_uv
    verts = np.array([[-0.3, 0.0, 0.0], [0.3, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    faces = np.array([[0, 1, 2]], dtype=np.int32)
    norms = np.array([[0.0, -1.0, 0.0]] * 3, dtype=np.float32)
    uv = np.array([[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]], dtype=np.float32)
    tex = bake_on_existing_uvs(MeshData(verts, faces, norms), uv, [vf], height=1.0, atlas_size=128)
    assert tex.atlas.shape == (128, 128, 3) and tex.loop_uv.shape == (3, 2)
    print("PASS test_hybrid_routing: hunyuan default + zero-overlap UV bake verified")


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


def test_bilateral_texture_smoother():
    """Verify bilateral smoother reduces flat-region noise while keeping sharp color boundaries crisp."""
    from engine.texturer import _bilateral_smooth_rgb

    rng = np.random.default_rng(7)
    img = np.zeros((64, 64, 3), dtype=np.float32)
    img[:, :32] = 0.20
    img[:, 32:] = 0.85
    noisy = np.clip(img + rng.normal(0.0, 0.03, img.shape).astype(np.float32), 0.0, 1.0)
    out = _bilateral_smooth_rgb(noisy, radius=2, sigma_s=1.8, sigma_r=0.095)

    std_in = float(noisy[8:56, 4:26, 0].std())
    std_out = float(out[8:56, 4:26, 0].std())
    edge_jump = float(out[32, 32, 0] - out[32, 31, 0])
    assert std_out < std_in * 0.45, f"expected >=55% noise reduction, got {std_in:.4f} -> {std_out:.4f}"
    assert edge_jump > 0.55, f"expected sharp edge preserved (>0.55), got {edge_jump:.3f}"
    print(f"PASS test_bilateral_texture_smoother: noise std {std_in:.4f}->{std_out:.4f}, edge={edge_jump:.2f}")


def test_side_profile_owns_the_side_of_the_head():
    """Side of the head, turned a little forward (cheek and ear): the profile photo must win over the 3/4 photo,
    whose drawn angle is never exact and put a second ear there. A front-facing cheek still ignores the profile."""
    from types import SimpleNamespace
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 65), np.linspace(0.001, np.pi - 0.001, 33))
    pts = np.stack([0.5 * np.sin(v) * np.cos(u), 0.5 * np.sin(v) * np.sin(u), 0.5 - 0.5 * np.cos(v)], -1).reshape(-1, 3)
    faces = [t for r in range(32) for c in range(64) for a in [r * 65 + c]
             for t in ((a, a + 1, a + 66), (a, a + 66, a + 65))]
    mesh = SimpleNamespace(verts=pts.astype(np.float32), faces=np.array(faces, dtype=np.int32))
    S = 128
    yy, xx = np.mgrid[0:S, 0:S]
    mask = np.hypot(xx - 63.5, yy - 63.5) <= 63.5

    def panel(role, col):
        rgb = np.zeros((S, S, 3), dtype=np.float32) + np.array(col, dtype=np.float32)
        return ViewPanel(role, ROLE_AZIMUTH[role], rgb, mask, rgb.copy(), (0, 0, S, S), 1.0, 1.0)

    proj = MultiViewProjector(mesh, [panel("front", (0, 0, 1)), panel("side_r", (0, 1, 0)), panel("side_l", (0, 1, 0)),
                                     panel("three_quarter_r", (1, 0, 0))], 1.0, pre_denoise=False)
    deg = np.deg2rad([20.0, 75.0])      # turned forward from straight sideways
    n = np.stack([np.cos(deg), -np.sin(deg), np.zeros(2)], -1).astype(np.float32)
    rgb, _ = proj.sample(n * 0.5 + np.array([0, 0, 0.5], dtype=np.float32), n)
    assert rgb[0, 1] > 0.8 and rgb[0, 0] < 0.15, f"3/4 photo bleeds onto the side of the head: {rgb[0]}"
    assert rgb[1, 1] < 0.1, f"profile painted on a front-facing cheek: {rgb[1]}"
    print(f"PASS test_side_profile_owns_the_side_of_the_head: side_share={rgb[0, 1]:.2f}")


if __name__ == "__main__":
    test_kuhn_mesher_sphere()
    test_multiview_quadruped_topology()
    test_singleview_non_mirrored_back()
    test_hybrid_routing()
    test_enclosed_bg_hole_cutout()
    test_bilateral_texture_smoother()
    test_side_profile_owns_the_side_of_the_head()
    print("ALL ENGINE UNIT TESTS PASSED")
