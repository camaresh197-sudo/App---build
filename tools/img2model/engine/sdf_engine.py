"""Stage 3: Core 3D Volumetric SDF Solver (SculptSDF).

Builds a unified 3D signed distance field F(x, y, z) (negative inside, positive outside):
- Multi-view mode:
  * Exact unified orthographic camera projection for any combination of
    front, back, side_r (facing left), side_l (facing right), and 3/4 views.
  * Depth-scoped Front/Back blending so back-visible features (e.g. cat's curved tail)
    are preserved cleanly instead of being sliced off by a front view.
  * Adaptive local-radius polynomial smooth-max (`smax`) across orthogonal views:
    rounds unmeasured 45-degree corners into organic circular/elliptical cross-sections
    while preserving exact silhouettes and full multi-limb topology (4 legs, belly gap,
    ears, arms, tail).
  * Pose-divergent appendage preservation: regions of the hero front view not backed by
    a secondary side view (e.g. raised arm holding a prop) are reconstructed with tubular
    medial-axis SDF and smoothly unioned (`smin`) onto the consensus body.
  * Depth-guided concavity & relief carving: fits each view's 2D depth cue to the visible
    hull surface and carves real 3D relief (eye sockets, nose bridge, brow, cheeks, folds,
    chest pouches) inside the silhouette envelope.
- Single-view mode:
  * Medial-axis tubular 3D base volume (circular cross-sections, not flat EDT slabs) +
    depth-driven front-to-back centerline placement + front depth sculpting + smooth
    anatomical back surface.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
from scipy import ndimage

from . import EngineConfig
from .cues import ViewCues


@dataclass
class SDFVolume:
    sdf: np.ndarray        # (nx, ny, nz) float32 signed distance in model units (F < 0 inside)
    origin: np.ndarray     # (3,) float32 world coord of voxel (0, 0, 0)
    step: float            # voxel spacing in model units
    bbox_min: np.ndarray   # (3,) float32
    bbox_max: np.ndarray   # (3,) float32
    mode_used: str         # "multiview" | "single"
    meta: dict


def _smax(a: np.ndarray, b: np.ndarray, k: np.ndarray | float) -> np.ndarray:
    """Polynomial smooth maximum (organic SDF intersection) with adaptive radius k."""
    k_safe = np.maximum(k, 1e-6)
    h = np.clip(0.5 - 0.5 * (b - a) / k_safe, 0.0, 1.0)
    return (b * (1.0 - h) + a * h + k_safe * h * (1.0 - h)).astype(np.float32)


def _smin(a: np.ndarray, b: np.ndarray, k: np.ndarray | float) -> np.ndarray:
    """Polynomial smooth minimum (organic SDF union) with radius k."""
    return -_smax(-a, -b, k)


def _sample_2d_bilinear(arr: np.ndarray, cols: np.ndarray, rows: np.ndarray, fill: float) -> np.ndarray:
    """Fast vectorized bilinear interpolation on a 2D float32 image with out-of-bounds fill."""
    h, w = arr.shape
    in_b = (cols >= 0.0) & (cols <= w - 1.0) & (rows >= 0.0) & (rows <= h - 1.0)
    c = np.clip(cols, 0.0, w - 1.0001)
    r = np.clip(rows, 0.0, h - 1.0001)
    c0 = c.astype(np.int32)
    r0 = r.astype(np.int32)
    c1 = np.minimum(c0 + 1, w - 1)
    r1 = np.minimum(r0 + 1, h - 1)
    fc = (c - c0).astype(np.float32)
    fr = (r - r0).astype(np.float32)
    v00 = arr[r0, c0]
    v01 = arr[r0, c1]
    v10 = arr[r1, c0]
    v11 = arr[r1, c1]
    val = (v00 * (1.0 - fc) + v01 * fc) * (1.0 - fr) + (v10 * (1.0 - fc) + v11 * fc) * fr
    return np.where(in_b, val, fill).astype(np.float32)


def _project_grid_to_view(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    cue: ViewCues,
    height: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Project 3D voxel coords into a view's image space.

    Returns (cols, rows, dist_outside_box, t_toward_cam).
    """
    az = np.deg2rad(cue.view.azimuth_deg)
    ca, sa = float(np.cos(az)), float(np.sin(az))
    u = X * ca + Y * sa
    t = X * sa - Y * ca

    h_px, w_px = cue.view.mask.shape
    w_m = cue.view.width_model
    h_m = cue.view.height_model

    cols = (u / max(w_m, 1e-5) + 0.5) * (w_px - 1.0)
    rows = (1.0 - Z / max(h_m, 1e-5)) * (h_px - 1.0)

    # Distance outside the tight view image rectangle (in model units) for exact exterior SDF
    du = np.maximum(0.0, np.abs(u) - 0.5 * w_m)
    dz = np.maximum(0.0, np.maximum(-Z, Z - h_m))
    d_box = np.sqrt(du * du + dz * dz).astype(np.float32)
    return cols.astype(np.float32), rows.astype(np.float32), d_box, t.astype(np.float32)


def _sample_view_sdf(
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    cue: ViewCues,
    height: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate a view's extruded 2D SDF, medial depth, and local tube radius across the 3D grid."""
    cols, rows, d_box, t = _project_grid_to_view(X, Y, Z, cue, height)
    h_px, w_px = cue.view.mask.shape
    in_b = (cols >= 0.0) & (cols <= w_px - 1.0) & (rows >= 0.0) & (rows <= h_px - 1.0)
    c_cl = np.clip(cols, 0.0, w_px - 1.0001)
    r_cl = np.clip(rows, 0.0, h_px - 1.0001)
    sdf_edge = _sample_2d_bilinear(cue.sdf_2d, c_cl, r_cl, fill=0.0)
    sdf = np.where(in_b, sdf_edge, np.maximum(sdf_edge, 0.0) + d_box).astype(np.float32)
    med = _sample_2d_bilinear(cue.medial_depth, cols, rows, fill=0.0)
    # Local radius uses slice_radius (per-row segment peak inward SDF) so normalized u, v
    # span [0, 1] from centerline to silhouette boundary on every limb, torso, and head slice!
    loc_r = _sample_2d_bilinear(cue.slice_radius, c_cl, r_cl, fill=0.0)
    return sdf, med, loc_r, t


def _carve_view_depth_relief(
    F: np.ndarray,
    X: np.ndarray,
    Y: np.ndarray,
    Z: np.ndarray,
    cue: ViewCues,
    step: float,
    height: float,
    strength: float,
) -> np.ndarray:
    """Carve true 3D concavities and protrusions on the visible side of view `cue`."""
    if strength <= 1e-4:
        return F
    h_px, w_px = cue.view.mask.shape
    D = cue.depth.astype(np.float32)
    mask = cue.view.mask
    sig_macro = max(6.0, h_px * 0.075)
    sig_fine = max(1.0, h_px * 0.006)
    m_f = mask.astype(np.float32)
    d_macro = ndimage.gaussian_filter(D * m_f, sigma=sig_macro) / np.maximum(
        ndimage.gaussian_filter(m_f, sigma=sig_macro), 1e-4
    )
    d_fine = ndimage.gaussian_filter(D * m_f, sigma=sig_fine) / np.maximum(
        ndimage.gaussian_filter(m_f, sigma=sig_fine), 1e-4
    )
    detail = np.where(mask, d_fine - d_macro, 0.0).astype(np.float32)
    vals = detail[mask]
    if len(vals) < 32:
        return F
    scale = float(np.percentile(np.abs(vals), 95))
    if scale < 1e-4:
        return F
    detail = np.clip(detail / (scale * 1.15), -1.0, 1.0)

    edge_fade = np.clip(-cue.sdf_2d / max(0.035 * height, 2.5 * step), 0.0, 1.0).astype(np.float32)
    relief_2d = (detail * edge_fade).astype(np.float32)

    cols, rows, _, t = _project_grid_to_view(X, Y, Z, cue, height)
    relief_3d = _sample_2d_bilinear(relief_2d, cols, rows, fill=0.0)
    med_3d = _sample_2d_bilinear(cue.medial_depth, cols, rows, fill=0.0)

    role = cue.view.role
    inside = F <= 0.0
    if role == "front":
        t_in = np.where(inside, t, -1e9)
        t_surf = t_in.max(axis=1, keepdims=True)
        has_surf = (t_surf > -1e8)
    elif role == "back":
        t_in = np.where(inside, t, -1e9)
        t_surf = t_in.max(axis=1, keepdims=True)
        has_surf = (t_surf > -1e8)
    elif role in ("side_r", "side_l"):
        t_in = np.where(inside, t, -1e9)
        t_surf = t_in.max(axis=0, keepdims=True)
        has_surf = (t_surf > -1e8)
    else:
        gx, gy, gz = np.gradient(F, step)
        gn = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-6
        az = np.deg2rad(cue.view.azimuth_deg)
        ndot = (gx * np.sin(az) - gy * np.cos(az)) / gn
        band = np.exp(-((F / max(3.5 * step, 0.025 * height)) ** 2)) * np.clip(ndot, 0.0, 1.0)
        delta = np.clip(relief_3d * strength * np.maximum(med_3d, 0.04 * height), -0.04 * height, 0.04 * height)
        return (F - delta * band).astype(np.float32)

    band_w = max(4.0 * step, 0.045 * height)
    surf_gate = np.where(has_surf, np.exp(-(((t - t_surf) / band_w) ** 2)), 0.0).astype(np.float32)
    amp = np.minimum(strength * np.maximum(med_3d, 0.04 * height), 0.24 * np.maximum(med_3d, 0.02 * height))
    delta = (relief_3d * amp * surf_gate).astype(np.float32)
    return (F - delta).astype(np.float32)


def _superellipse_hull(d_a: np.ndarray, r_a: np.ndarray, d_b: np.ndarray, r_b: np.ndarray, step: float, p: float = 2.15) -> np.ndarray:
    """Exact continuous superellipse intersection of two orthogonal silhouette SDFs.

    - Preserves BOTH silhouettes 100% along their respective centerlines (u=0 or v=0).
    - Rounds all unmeasured 45-degree corners into smooth organic elliptical cross-sections
      (u^p + v^p <= 1), eliminating boxy visual-hull corners and horizontal nose/fur shelves.
    - Preserves arbitrary multi-component topology (4 legs, belly arch, arms, ears, tail).
    """
    ra = np.maximum(r_a, 1.5 * step)
    rb = np.maximum(r_b, 1.5 * step)
    u = np.maximum(0.0, 1.0 + d_a / ra)
    v = np.maximum(0.0, 1.0 + d_b / rb)
    rho = np.power(np.power(u, p) + np.power(v, p), 1.0 / p)
    f_ellip = (rho - 1.0) * np.minimum(ra, rb)
    # Guarantee exact exterior Euclidean bound outside either silhouette
    return np.maximum(f_ellip, np.maximum(d_a, d_b)).astype(np.float32)


def _build_multiview_sdf(cues: Sequence[ViewCues], cfg: EngineConfig) -> SDFVolume:
    """Construct a real 3D SDF from calibrated multi-view silhouettes + depth relief."""
    H = float(cfg.height)
    front_cues = [c for c in cues if c.view.role == "front"]
    back_cues = [c for c in cues if c.view.role == "back"]
    side_cues = [c for c in cues if c.view.role in ("side_r", "side_l")]
    oblique_cues = [c for c in cues if c.view.role in ("three_quarter_r", "three_quarter_l")]

    hero = front_cues[0] if front_cues else cues[0]
    w_x = max([c.view.width_model for c in (front_cues + back_cues)] or [hero.view.width_model])
    w_y = max([c.view.width_model for c in side_cues] or [w_x * 0.85])

    nz = int(cfg.grid_res)
    step = H / float(nz - 10)
    pad = 5.0 * step
    x_min, x_max = -0.5 * w_x - pad, 0.5 * w_x + pad
    y_min, y_max = -0.5 * w_y - pad, 0.5 * w_y + pad
    z_min, z_max = -pad, H + pad

    nx = max(24, int(np.ceil((x_max - x_min) / step)) + 1)
    ny = max(24, int(np.ceil((y_max - y_min) / step)) + 1)
    nz = max(24, int(np.ceil((z_max - z_min) / step)) + 1)
    tot = nx * ny * nz
    if tot > 6_500_000:
        shrink = (tot / 6_500_000.0) ** (1.0 / 3.0)
        step *= shrink
        nx = max(24, int(np.ceil((x_max - x_min) / step)) + 1)
        ny = max(24, int(np.ceil((y_max - y_min) / step)) + 1)
        nz = max(24, int(np.ceil((z_max - z_min) / step)) + 1)

    xs = x_min + np.arange(nx, dtype=np.float32) * step
    ys = y_min + np.arange(ny, dtype=np.float32) * step
    zs = z_min + np.arange(nz, dtype=np.float32) * step
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")

    # 1. Front / Back XZ silhouette field
    d_fb = None
    rad_fb = None
    med_fb = None
    d_front_only = None
    med_front_only = None
    if front_cues:
        d_front_only, med_front_only, rad_front, _ = _sample_view_sdf(X, Y, Z, front_cues[0], H)
        d_fb, rad_fb, med_fb = d_front_only, rad_front, med_front_only
    if back_cues:
        d_back, med_back, rad_back, _ = _sample_view_sdf(X, Y, Z, back_cues[0], H)
        if d_fb is None:
            d_fb, rad_fb, med_fb = d_back, rad_back, med_back
        else:
            trans = max(0.12 * w_y, 3.0 * step)
            wb = np.clip((Y / (2.0 * trans)) + 0.5, 0.0, 1.0).astype(np.float32)
            wb = wb * wb * (3.0 - 2.0 * wb)
            d_fb = ((1.0 - wb) * d_fb + wb * d_back).astype(np.float32)
            rad_fb = ((1.0 - wb) * rad_fb + wb * rad_back).astype(np.float32)
            med_fb = ((1.0 - wb) * med_fb + wb * med_back).astype(np.float32)

    # 2. Side YZ silhouette field
    d_side = None
    rad_side = None
    if len(side_cues) == 1:
        d_side, _, rad_side, _ = _sample_view_sdf(X, Y, Z, side_cues[0], H)
    elif len(side_cues) >= 2:
        sr = [c for c in side_cues if c.view.role == "side_r"]
        sl = [c for c in side_cues if c.view.role == "side_l"]
        if sr and sl:
            dr, _, rr, _ = _sample_view_sdf(X, Y, Z, sr[0], H)
            dl, _, rl, _ = _sample_view_sdf(X, Y, Z, sl[0], H)
            trans_x = max(0.12 * w_x, 3.0 * step)
            wr = np.clip((X / (2.0 * trans_x)) + 0.5, 0.0, 1.0).astype(np.float32)
            wr = wr * wr * (3.0 - 2.0 * wr)
            d_side = ((1.0 - wr) * dl + wr * dr).astype(np.float32)
            rad_side = ((1.0 - wr) * rl + wr * rr).astype(np.float32)
        else:
            d_side, _, rad_side, _ = _sample_view_sdf(X, Y, Z, side_cues[0], H)

    # Off-centerline vertical smoothing of d_side: keeps sharp centerline profile (nose/lips/muzzle)
    # exact while melting horizontal nose/fur ridges smoothly across the cheeks and flanks!
    if d_side is not None and d_fb is not None and rad_fb is not None:
        u_lat = np.clip(1.0 + d_fb / np.maximum(rad_fb, 1.5 * step), 0.0, 1.0).astype(np.float32)
        sig_z = max(2.2, nz * 0.036)
        d_side_zsm = ndimage.gaussian_filter(d_side, sigma=(0.0, 0.6, sig_z))
        # Blend smoothly from crisp centerline (u_lat ~ 0) to vertically smooth cheeks (u_lat > 0.35)
        w_sm = np.clip((u_lat - 0.08) / 0.45, 0.0, 1.0).astype(np.float32)
        w_sm = w_sm * w_sm * (3.0 - 2.0 * w_sm)
        d_side = ((1.0 - w_sm) * d_side + w_sm * d_side_zsm).astype(np.float32)

    # 3. Combine orthogonal views with exact Superellipse Volumetric SDF:
    if d_fb is not None and d_side is not None:
        F = _superellipse_hull(d_fb, rad_fb, d_side, rad_side, step, p=2.15)

        # Thin-limb depth envelope for A-pose / T-pose outstretched arms:
        if med_fb is not None and rad_fb is not None:
            thin_limb = (d_fb < 2.0 * step) & (rad_fb < 0.52 * rad_side) & (rad_fb > 0.5 * step)
            if thin_limb.any():
                limb_w = np.clip((0.55 - rad_fb / np.maximum(rad_side, 1e-4)) / 0.18, 0.0, 1.0).astype(np.float32)
                hy_limb = np.maximum(med_fb * 1.15, 1.5 * step)
                d_limb_y = (np.abs(Y) - hy_limb).astype(np.float32)
                F_limb = _smax(F, d_limb_y, np.maximum(0.65 * rad_fb, step))
                F = ((1.0 - limb_w) * F + limb_w * F_limb).astype(np.float32)

        # Pose-divergent appendage preservation (regions of Front/Back with zero Side backing)
        if d_front_only is not None and med_front_only is not None:
            has_col_vol = (F <= 0.0).any(axis=1, keepdims=True)
            d_check = d_fb if back_cues else d_front_only
            missing_front = (d_check < -1.2 * step) & (~has_col_vol)
            miss_frac = float(missing_front.sum()) / float(max(1, (d_check < 0).sum()))
            if miss_frac > 0.015:
                hy = np.maximum(med_front_only * 0.90, 1.5 * step)
                d_tube = _smax(d_check, np.abs(Y) - hy, np.maximum(0.85 * hy, step))
                join_mask = ndimage.binary_dilation(missing_front[:, 0, :], iterations=5)[:, None, :]
                F = np.where(join_mask, _smin(F, d_tube, 2.2 * step), F).astype(np.float32)
    elif d_fb is not None:
        F = d_fb
    else:
        F = d_side

    # 4. Incorporate any 3/4 views gently (carves cheek/jaw contour accurately)
    for oc in oblique_cues:
        d_ob, _, rad_ob, _ = _sample_view_sdf(X, Y, Z, oc, H)
        k_ob = np.clip(0.55 * np.maximum(rad_ob, step), 0.75 * step, 0.14 * H).astype(np.float32)
        F = _smax(F, d_ob, k_ob)

    # 5. Depth-guided concavity & relief carving (nose bridge, eye sockets, cheekbones, folds, pouches)
    if cfg.depth_strength > 0.0:
        for c in cues:
            # Front gets full strength; side/back get gentler relief so silhouettes stay crisp
            w_s = cfg.depth_strength if c.view.role == "front" else cfg.depth_strength * 0.6
            F = _carve_view_depth_relief(F, X, Y, Z, c, step, H, w_s)

    # 6. Feature-preserving narrow-band SDF smoothing (eliminates voxel stepping without eroding tips)
    if cfg.sdf_smooth > 0.0:
        F_sm = ndimage.gaussian_filter(F, sigma=float(cfg.sdf_smooth))
        # Blend smoothed SDF strongly near the zero isosurface while keeping sharp thin tips intact
        nb = np.exp(-((F / (3.0 * step)) ** 2)).astype(np.float32)
        F = (F * (1.0 - 0.75 * nb) + F_sm * (0.75 * nb)).astype(np.float32)

    return SDFVolume(
        sdf=F,
        origin=np.array([x_min, y_min, z_min], dtype=np.float32),
        step=float(step),
        bbox_min=np.array([x_min, y_min, z_min], dtype=np.float32),
        bbox_max=np.array([x_min + (nx - 1) * step, y_min + (ny - 1) * step, z_min + (nz - 1) * step], dtype=np.float32),
        mode_used="multiview",
        meta={
            "grid": [int(nx), int(ny), int(nz)],
            "step": round(float(step), 5),
            "views": [c.view.role for c in cues],
            "depth_sources": {c.view.role: c.depth_source for c in cues},
        },
    )


def _build_singleview_sdf(cue: ViewCues, cfg: EngineConfig) -> SDFVolume:
    """Construct a true 3D volumetric SDF from a single view (NOT a flat EDT pillow!).

    Uses:
    1. Medial-axis circular tube half-thickness (legs/arms/head/ears get real round depth).
    2. Monocular depth-driven centerline placement (arms/props closer to camera sit in front
       of the torso; receding limbs sit behind!).
    3. Front surface depth relief sculpting (eye sockets, nose, brows, jacket layers, pouches).
    4. Smooth anatomical back surface (rounded back, never mirroring front facial details).
    """
    H = float(cfg.height)
    w_x = cue.view.width_model
    mask = cue.view.mask
    h_px, w_px = mask.shape

    # Estimate natural 3D depth span from medial-axis thickness + macro depth shift
    max_med = float(cue.medial_depth[mask].max()) if mask.any() else 0.2 * H
    # Macro depth shift moves nearer parts (raised hand, nose, chest) forward in -Y
    D = cue.depth.astype(np.float32)
    m_f = mask.astype(np.float32)
    d_med_val = float(np.median(D[mask])) if mask.any() else 0.5

    # Smooth macro centerline depth (so whole limbs/head shift cleanly without jagged cliffs)
    sig_c = max(4.0, h_px * 0.03)
    d_center = ndimage.gaussian_filter((D - d_med_val) * m_f, sigma=sig_c) / np.maximum(
        ndimage.gaussian_filter(m_f, sigma=sig_c), 1e-4
    )
    d_center = np.where(mask, np.clip(d_center, -0.5, 0.5), 0.0).astype(np.float32)

    # Local high/mid-frequency front relief
    sig_f = max(1.0, h_px * 0.005)
    d_fine = ndimage.gaussian_filter(D * m_f, sigma=sig_f) / np.maximum(
        ndimage.gaussian_filter(m_f, sigma=sig_f), 1e-4
    )
    d_macro = ndimage.gaussian_filter(D * m_f, sigma=max(6.0, h_px * 0.07)) / np.maximum(
        ndimage.gaussian_filter(m_f, sigma=max(6.0, h_px * 0.07)), 1e-4
    )
    d_relief = np.where(mask, np.clip((d_fine - d_macro) * 2.5, -1.0, 1.0), 0.0).astype(np.float32)

    # Circular tube depth: thickness = 0.90 * medial_depth (round limbs & head, capped reasonably)
    depth_scale = 0.92
    hy_base = (cue.medial_depth * depth_scale).astype(np.float32)
    # Centerline shift scale: up to ~0.35 * max_med forward/backward for depth layering
    shift_scale = (0.45 * max_med) if cue.depth_source == "onnx_da2s" else (0.15 * max_med)
    # Edge fade so silhouette boundary meets cleanly without sharp overhangs
    edge_fade = np.clip(-cue.sdf_2d / max(0.03 * H, 0.01), 0.0, 1.0).astype(np.float32)

    # Front surface (-Y is toward camera), Back surface (+Y is away from camera)
    y_center_2d = (-d_center * shift_scale * np.sqrt(edge_fade)).astype(np.float32)
    relief_amp = (cfg.depth_strength * 1.15) if cue.depth_source == "onnx_da2s" else (cfg.depth_strength * 0.5)
    front_bump = (d_relief * relief_amp * np.maximum(hy_base, 0.04 * H) * edge_fade).astype(np.float32)

    # Front half gets real depth relief; back half stays smooth and anatomically rounded (0.78x)
    y_front_2d = (y_center_2d - hy_base - front_bump).astype(np.float32)
    y_back_2d = (y_center_2d + hy_base * 0.82).astype(np.float32)

    y_lo = float(y_front_2d[mask].min()) if mask.any() else -0.25 * H
    y_hi = float(y_back_2d[mask].max()) if mask.any() else 0.25 * H

    nz = int(cfg.grid_res)
    step = H / float(nz - 10)
    pad = 5.0 * step
    x_min, x_max = -0.5 * w_x - pad, 0.5 * w_x + pad
    y_min, y_max = y_lo - pad, y_hi + pad
    z_min, z_max = -pad, H + pad

    nx = max(24, int(np.ceil((x_max - x_min) / step)) + 1)
    ny = max(24, int(np.ceil((y_max - y_min) / step)) + 1)
    nz = max(24, int(np.ceil((z_max - z_min) / step)) + 1)
    tot = nx * ny * nz
    if tot > 6_500_000:
        shrink = (tot / 6_500_000.0) ** (1.0 / 3.0)
        step *= shrink
        nx = max(24, int(np.ceil((x_max - x_min) / step)) + 1)
        ny = max(24, int(np.ceil((y_max - y_min) / step)) + 1)
        nz = max(24, int(np.ceil((z_max - z_min) / step)) + 1)

    xs = x_min + np.arange(nx, dtype=np.float32) * step
    ys = y_min + np.arange(ny, dtype=np.float32) * step
    zs = z_min + np.arange(nz, dtype=np.float32) * step
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")

    d_sil, med_3d, rad_3d, _ = _sample_view_sdf(X, Y, Z, cue, H)
    cols, rows, _, _ = _project_grid_to_view(X, Y, Z, cue, H)
    # Sample y_front and y_back (diffuse outward slightly so silhouette rim interpolates cleanly)
    _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_distances=True, return_indices=True)
    yf_pad = y_front_2d[iy, ix]
    yb_pad = y_back_2d[iy, ix]
    yf_3d = _sample_2d_bilinear(yf_pad, cols, rows, fill=0.0)
    yb_3d = _sample_2d_bilinear(yb_pad, cols, rows, fill=0.0)

    # Signed distance to the [y_front, y_back] slab (negative inside)
    d_y = np.maximum(yf_3d - Y, Y - yb_3d).astype(np.float32)
    # Smooth-max with 2D silhouette SDF rounds the outer silhouette rim seamlessly
    k_rim = np.clip(0.55 * np.maximum(rad_3d, step), 0.75 * step, 0.14 * H).astype(np.float32)
    F = _smax(d_sil, d_y, k_rim)

    if cfg.sdf_smooth > 0.0:
        F_sm = ndimage.gaussian_filter(F, sigma=float(cfg.sdf_smooth))
        nb = np.exp(-((F / (3.0 * step)) ** 2)).astype(np.float32)
        F = (F * (1.0 - 0.70 * nb) + F_sm * (0.70 * nb)).astype(np.float32)

    return SDFVolume(
        sdf=F,
        origin=np.array([x_min, y_min, z_min], dtype=np.float32),
        step=float(step),
        bbox_min=np.array([x_min, y_min, z_min], dtype=np.float32),
        bbox_max=np.array([x_min + (nx - 1) * step, y_min + (ny - 1) * step, z_min + (nz - 1) * step], dtype=np.float32),
        mode_used="single",
        meta={
            "grid": [int(nx), int(ny), int(nz)],
            "step": round(float(step), 5),
            "views": [cue.view.role],
            "depth_sources": {cue.view.role: cue.depth_source},
        },
    )


def solve_sdf(cues: Sequence[ViewCues], cfg: EngineConfig) -> SDFVolume:
    """Dispatch to multi-view or single-view volumetric SDF solver."""
    has_front_or_back = any(c.view.role in ("front", "back") for c in cues)
    has_side_or_oblique = any(
        c.view.role in ("side_r", "side_l", "three_quarter_r", "three_quarter_l") for c in cues
    )
    use_multi = (
        cfg.mode == "multiview"
        or (cfg.mode == "auto" and len(cues) >= 2 and has_front_or_back and has_side_or_oblique)
    )
    if use_multi:
        return _build_multiview_sdf(cues, cfg)
    hero = next((c for c in cues if c.view.is_hero), cues[0])
    return _build_singleview_sdf(hero, cfg)
