#!/usr/bin/env python3
"""Procedural 3D GLB builder for fighter `freshtoast2` (Toast Squirrel).

Outputs: godot/hula/art/freshtoast2.glb
Coordinate convention: Y-up, +Z forward (facing camera at yaw=0), bottom resting at y=0.0.
Multi-node hierarchy for live expression animation in rig_freshtoast2.gd:
  Root -> Body, EyeL, EyeR, LidUpL, LidUpR, LidLoL, LidLoR, Nose, MouthSlot, Teeth
"""
import io
import json
import math
import os
import struct
import numpy as np
from PIL import Image

OUT_GLB = os.path.join(os.path.dirname(__file__), "..", "..", "..", "godot", "hula", "art", "freshtoast2.glb")


# ---------------------------------------------------------------------------
# 1. Exact Toast-Squirrel 2D Contour (symmetric, Y in [0, 1.18], X in [-0.61, 0.61])
# ---------------------------------------------------------------------------
def _catmull_rom_closed(pts: np.ndarray, samples_per_seg: int = 10) -> np.ndarray:
    n = len(pts)
    out = []
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2 = t * t
            t3 = t2 * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(q)
    return np.array(out, dtype=np.float64)


def build_toast_contour(n_points: int = 180) -> np.ndarray:
    """Return CCW 2D contour (x, y) matching the concept art proportions (taller sturdy base, fuller ears, smooth cheeks)."""
    # Right half control points from bottom-center -> right -> top-center
    right = [
        (0.00, 0.00),   # bottom center
        (0.24, 0.00),   # flat bottom
        (0.355, 0.015), # bottom-right rounded corner start
        (0.398, 0.075), # bottom-right corner
        (0.405, 0.23),  # sturdy lower torso right side
        (0.402, 0.40),  # upper lower-torso just below cheek
        (0.445, 0.445), # cheek underside curve
        (0.555, 0.515), # lower cheek swell
        (0.592, 0.625), # cheek apex (widest point)
        (0.562, 0.745), # upper cheek curve
        (0.482, 0.835), # pinch between cheek and top bread lobe
        (0.488, 0.905), # inner upper waist
        (0.525, 1.005), # outer top ear-lobe swell
        (0.495, 1.125), # upper-outer bread crown
        (0.385, 1.225), # crown top-outer
        (0.240, 1.255), # crown lobe peak
        (0.105, 1.205), # slope into crisp top cleft
        (0.00, 1.120),  # top central V-cleft dip
    ]
    # Mirror to left half (excluding top-center and bottom-center duplicates)
    left = [(-x, y) for (x, y) in reversed(right[1:-1])]
    ctrl = np.array(right + left, dtype=np.float64)
    dense = _catmull_rom_closed(ctrl, samples_per_seg=12)
    # Resample uniformly by arc length
    diffs = np.roll(dense, -1, axis=0) - dense
    seg_len = np.hypot(diffs[:, 0], diffs[:, 1])
    cum = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = cum[-1]
    targets = np.linspace(0.0, total, n_points, endpoint=False)
    xs = np.interp(targets, cum, np.append(dense[:, 0], dense[0, 0]))
    ys = np.interp(targets, cum, np.append(dense[:, 1], dense[0, 1]))
    ys -= ys.min()
    return np.stack([xs, ys], axis=1)


def contour_sdf_grid(contour: np.ndarray, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Exact signed distance (positive inside, negative outside) to closed CCW contour."""
    px = contour[:, 0]
    py = contour[:, 1]
    qx = np.roll(px, -1)
    qy = np.roll(py, -1)
    ex = qx - px
    ey = qy - py
    el2 = ex * ex + ey * ey + 1e-12

    h, w = X.shape
    xf = X.ravel()
    yf = Y.ravel()
    min_d2 = np.full(xf.shape, 1e9, dtype=np.float64)
    inside = np.zeros(xf.shape, dtype=bool)

    for i in range(len(px)):
        dx = xf - px[i]
        dy = yf - py[i]
        t = np.clip((dx * ex[i] + dy * ey[i]) / el2[i], 0.0, 1.0)
        cx = dx - t * ex[i]
        cy = dy - t * ey[i]
        d2 = cx * cx + cy * cy
        min_d2 = np.minimum(min_d2, d2)
        cond = (py[i] > yf) != (qy[i] > yf)
        x_int = px[i] + (yf - py[i]) * (qx[i] - px[i]) / (qy[i] - py[i] + 1e-15)
        inside ^= cond & (xf < x_int)

    dist = np.sqrt(min_d2)
    return np.where(inside, dist, -dist).reshape(h, w)


# ---------------------------------------------------------------------------
# 2. Procedural Noise & High-Detail Bread / Eye / Charcoal PBR Textures
# ---------------------------------------------------------------------------
def value_noise_2d(h: int, w: int, grid_y: int, grid_x: int, seed: int, tile: bool = False) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((grid_y + 1, grid_x + 1), dtype=np.float32)
    if tile:
        g[-1, :] = g[0, :]
        g[:, -1] = g[:, 0]
    ys = np.linspace(0, grid_y, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, grid_x, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    fy = ys - y0
    fx = xs - x0
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    y1 = y0 + 1
    x1 = x0 + 1
    a = g[y0[:, None], x0[None, :]]
    b = g[y0[:, None], x1[None, :]]
    c = g[y1[:, None], x0[None, :]]
    d = g[y1[:, None], x1[None, :]]
    return (a * (1 - fx) + b * fx) * (1 - fy[:, None]) + (c * (1 - fx) + d * fx) * fy[:, None]


def fbm_2d(h: int, w: int, base: int, octaves: int, seed: int, tile: bool = False) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    freq = base
    for i in range(octaves):
        f = min(freq, max(h, w))
        acc += amp * value_noise_2d(h, w, f, f, seed + i * 37, tile=tile)
        tot += amp
        amp *= 0.52
        freq *= 2
    return acc / tot


def ridged_crumb_2d(h: int, w: int, base: int, octaves: int, seed: int, tile: bool = False) -> np.ndarray:
    """Crisp intersecting bread-crumb web fibers (1 - |2n - 1|)^2."""
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    freq = base
    for i in range(octaves):
        f = min(freq, max(h, w))
        n = value_noise_2d(h, w, f, f, seed + i * 53, tile=tile)
        r = 1.0 - np.abs(2.0 * n - 1.0)
        acc += amp * (r * r)
        tot += amp
        amp *= 0.55
        freq *= 2
    return acc / tot


def bread_pores(h: int, w: int, count: int, r_min: float, r_max: float, seed: int, tile: bool = False):
    """Generate organic irregular recessed bread air-pocket craters + bright crispy lip rims."""
    rng = np.random.default_rng(seed)
    depth = np.zeros((h, w), dtype=np.float32)
    rim = np.zeros((h, w), dtype=np.float32)
    # Precompute warp fields so pores look organic/irregular instead of round polka dots
    wx = (value_noise_2d(h, w, min(64, h // 4), min(64, w // 4), seed + 11, tile=tile) - 0.5) * 0.55
    wy = (value_noise_2d(h, w, min(64, h // 4), min(64, w // 4), seed + 23, tile=tile) - 0.5) * 0.55
    for _ in range(count):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        rx = rng.uniform(r_min, r_max)
        ry = rx * rng.uniform(0.55, 1.65)
        ang = rng.uniform(0, math.pi)
        amp = rng.uniform(0.45, 1.0)
        rad = int(math.ceil(max(rx, ry) * 1.8)) + 2
        x0, x1 = int(cx) - rad, int(cx) + rad + 1
        y0, y1 = int(cy) - rad, int(cy) + rad + 1
        ca, sa = math.cos(ang), math.sin(ang)
        if not tile:
            x0c, x1c = max(0, x0), min(w, x1)
            y0c, y1c = max(0, y0), min(h, y1)
            if x0c >= x1c or y0c >= y1c:
                continue
            xs = np.arange(x0c, x1c, dtype=np.float32) - cx
            ys = np.arange(y0c, y1c, dtype=np.float32) - cy
            u = (xs[None, :] * ca + ys[:, None] * sa) / rx + wx[y0c:y1c, x0c:x1c]
            v = (-xs[None, :] * sa + ys[:, None] * ca) / ry + wy[y0c:y1c, x0c:x1c]
            r2 = u * u + v * v
            # Steep-walled bread cavity (crisp interior, not fuzzy gaussian blob)
            pit = np.clip((1.0 - r2) * 1.45, 0.0, 1.0)
            pit = (pit * pit * (3.0 - 2.0 * pit)) * amp
            lip = np.exp(-((np.sqrt(np.maximum(r2, 1e-6)) - 1.05) / 0.24) ** 2) * amp * 0.55
            depth[y0c:y1c, x0c:x1c] = np.maximum(depth[y0c:y1c, x0c:x1c], pit)
            rim[y0c:y1c, x0c:x1c] = np.maximum(rim[y0c:y1c, x0c:x1c], lip)
        else:
            xs = np.arange(x0, x1, dtype=np.float32) - cx
            ys = np.arange(y0, y1, dtype=np.float32) - cy
            yi = (np.arange(y0, y1) % h)[:, None]
            xi = (np.arange(x0, x1) % w)[None, :]
            u = (xs[None, :] * ca + ys[:, None] * sa) / rx + wx[yi, xi]
            v = (-xs[None, :] * sa + ys[:, None] * ca) / ry + wy[yi, xi]
            r2 = u * u + v * v
            pit = np.clip((1.0 - r2) * 1.45, 0.0, 1.0)
            pit = (pit * pit * (3.0 - 2.0 * pit)) * amp
            lip = np.exp(-((np.sqrt(np.maximum(r2, 1e-6)) - 1.05) / 0.24) ** 2) * amp * 0.55
            depth[yi, xi] = np.maximum(depth[yi, xi], pit)
            rim[yi, xi] = np.maximum(rim[yi, xi], lip)
    return depth, rim


def height_to_normal_png(height: np.ndarray, strength: float = 4.5) -> bytes:
    """Convert scalar height field (0..1) into OpenGL tangent-space normal map PNG."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # glTF +Y normal matches image top-down flip
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        np.clip((nx * inv * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * inv * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * inv * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb, "RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def rgb_to_png(rgb: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def rgb_to_jpg(rgb: np.ndarray, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB").save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def _bread_crumb_field(size: int, seed_off: int = 0, tile: bool = False):
    """High-detail crispy toasted bread fiber, pore depth, pore rim, and fine grain."""
    sc = size / 1024.0
    n_macro = fbm_2d(size, size, 6, 4, seed=101 + seed_off, tile=tile)
    n_med = fbm_2d(size, size, 24, 4, seed=202 + seed_off, tile=tile)
    n_micro = fbm_2d(size, size, int(128 * sc), 3, seed=303 + seed_off, tile=tile)
    web = ridged_crumb_2d(size, size, int(48 * sc), 4, seed=355 + seed_off, tile=tile)
    p_big, r_big = bread_pores(size, size, int(140 * sc * sc + 35), 4.5 * sc, 11.5 * sc, seed=404 + seed_off, tile=tile)
    p_med, r_med = bread_pores(size, size, int(540 * sc * sc + 90), 2.0 * sc, 4.8 * sc, seed=505 + seed_off, tile=tile)
    p_sm, r_sm = bread_pores(size, size, int(1850 * sc * sc + 200), 0.9 * sc, 2.2 * sc, seed=606 + seed_off, tile=tile)
    pores = np.clip(p_big * 0.72 + p_med * 0.58 + p_sm * 0.42, 0.0, 1.0)
    rims = np.clip(r_big * 0.65 + r_med * 0.50 + r_sm * 0.35, 0.0, 1.0) * (1.0 - pores * 0.7)
    grain = np.clip(web * 0.55 + n_micro * 0.45, 0.0, 1.0)
    return n_macro, n_med, grain, pores, rims


def make_toast_face_textures(contour: np.ndarray, size: int = 1024, is_back: bool = False):
    """Build high-detail crispy toasted-bread Albedo, Normal, and ORM for front or back face."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    X = (U - 0.5) * 1.32
    Y = 1.32 - V * 1.36

    sdf = contour_sdf_grid(contour, X.astype(np.float64), Y.astype(np.float64)).astype(np.float32)
    n_macro, n_med, grain, pores, rims = _bread_crumb_field(size, seed_off=900 if is_back else 0, tile=False)

    # Rich calibrated PBR sRGB bread palette (warm creamy toasted bread, zero yellow cast)
    c_crust_dk = np.array([0.24, 0.095, 0.025], dtype=np.float32)   # deep baked crust
    c_toast_deep = np.array([0.48, 0.225, 0.058], dtype=np.float32) # rich caramelized toast (lower body & top ears)
    c_toast_gold = np.array([0.65, 0.375, 0.135], dtype=np.float32) # warm golden toasted crumb
    c_cheek_lt = np.array([0.76, 0.565, 0.325], dtype=np.float32)   # warm cream-tan squirrel cheek/muzzle
    c_crumb_hi = np.array([0.84, 0.675, 0.435], dtype=np.float32)   # crispy cream-gold fiber highlight
    c_pore_dk = np.array([0.33, 0.150, 0.042], dtype=np.float32)    # deep warm shadowed bread pocket

    if is_back:
        center_glow = np.clip(sdf / 0.34, 0.0, 1.0)
        col = c_toast_deep[None, None, :] * (1.0 - center_glow[:, :, None] * 0.62) + c_toast_gold[None, None, :] * (center_glow[:, :, None] * 0.62)
        mottle = (n_macro - 0.5) * 0.28 + (n_med - 0.5) * 0.18
        col = np.clip(col * (1.0 + mottle[:, :, None]), 0.0, 1.0)
    else:
        warp = (n_macro - 0.5) * 0.090 + (n_med - 0.5) * 0.045
        cheek_top = 0.77 + 0.055 * np.exp(-((X / 0.24) ** 2)) - 0.035 * np.clip((np.abs(X) - 0.34) / 0.25, 0.0, 1.0)
        cheek_bot = 0.35 + 0.120 * np.clip(np.abs(X) / 0.35, 0.0, 1.0) ** 1.35
        m_top = np.clip((cheek_top + warp - Y) / 0.14 + 0.5, 0.0, 1.0)
        m_bot = np.clip((Y - (cheek_bot + warp)) / 0.16 + 0.5, 0.0, 1.0)
        cheek_mask = m_top * m_bot
        cheek_mask = cheek_mask * cheek_mask * (3.0 - 2.0 * cheek_mask)

        toast_dark = (
            np.clip((0.43 - Y + warp * 0.8) / 0.38, 0.0, 1.0) * 0.70
            + np.clip((Y - 0.90 + warp * 0.8) / 0.34, 0.0, 1.0) * 0.58
        )
        toast_dark = np.clip(toast_dark + (n_macro - 0.5) * 0.36 + (n_med - 0.5) * 0.20, 0.0, 1.0)

        col = c_toast_gold[None, None, :] * (1.0 - cheek_mask[:, :, None]) + c_cheek_lt[None, None, :] * cheek_mask[:, :, None]
        col = col * (1.0 - toast_dark[:, :, None] * 0.64) + c_toast_deep[None, None, :] * (toast_dark[:, :, None] * 0.64)

    # Crispy fibrous crumb highlight ridges & bright pore lips
    hi_web = np.clip((grain - 0.45) * 2.2, 0.0, 1.0) * (1.0 - pores * 0.75)
    hi_tot = np.clip(hi_web * 0.32 + rims * 0.28, 0.0, 0.50)
    col = col * (1.0 - hi_tot[:, :, None]) + c_crumb_hi[None, None, :] * hi_tot[:, :, None]

    # Natural toasted bread micro-grain & recessed warm amber pores
    pore_w = np.clip(pores * 0.68 + np.clip(0.40 - grain, 0.0, 0.40) * 0.55, 0.0, 0.76)
    col = col * (1.0 - pore_w[:, :, None]) + c_pore_dk[None, None, :] * pore_w[:, :, None]

    # Irregular caramelized crispy outer edge transitioning smoothly into the side crust
    edge_warp = (n_med - 0.5) * 0.024 + (grain - 0.5) * 0.012
    edge_t = np.clip(1.0 - (sdf + edge_warp) / 0.072, 0.0, 1.0)
    edge_t = edge_t * edge_t * (3.0 - 2.0 * edge_t)
    col = col * (1.0 - edge_t[:, :, None] * 0.88) + c_crust_dk[None, None, :] * (edge_t[:, :, None] * 0.88)

    if not is_back:
        # Subtle clean contact shadow around eye sockets, nose, and behind teeth so features sit IN the toast
        for sx in (-1.0, 1.0):
            de = np.hypot((X - sx * 0.148) / 0.130, (Y - 0.865) / 0.145)
            ao_e = np.clip(1.0 - np.abs(de - 0.96) / 0.14, 0.0, 1.0) * 0.24
            col *= (1.0 - ao_e[:, :, None])
        dn = np.hypot(X / 0.100, (Y - 0.642) / 0.084)
        ao_n = np.clip(1.0 - dn / 1.15, 0.0, 1.0) ** 1.5 * 0.30
        col *= (1.0 - ao_n[:, :, None])
        dt = np.hypot(X / 0.082, (Y - 0.466) / 0.056)
        ao_t = np.clip(1.0 - dt / 1.15, 0.0, 1.0) ** 1.4 * 0.24
        col *= (1.0 - ao_t[:, :, None])

    height = 0.52 + (grain - 0.5) * 0.36 + rims * 0.20 + (n_med - 0.5) * 0.14 - pores * 0.55
    height = np.clip(height, 0.0, 1.0)

    ao = np.clip(1.0 - pores * 0.40 - edge_t * 0.14, 0.40, 1.0)
    rough = np.clip(0.88 + pores * 0.09 - hi_web * 0.08, 0.72, 0.98)
    metal = np.zeros_like(ao)
    orm = np.stack([ao, rough, metal], axis=-1)

    return rgb_to_jpg(col, 93), height_to_normal_png(height, strength=6.6), rgb_to_jpg(orm, 90)


def make_eyelid_textures(size: int = 512):
    """Dedicated clean toasted-bread eyelid texture matching the calibrated golden forehead tone."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    n_macro, n_med, grain, pores, rims = _bread_crumb_field(size, seed_off=1400, tile=False)

    c_base = np.array([0.65, 0.360, 0.102], dtype=np.float32)
    c_hi = np.array([0.84, 0.605, 0.285], dtype=np.float32)
    c_dk = np.array([0.38, 0.170, 0.042], dtype=np.float32)
    c_crease = np.array([0.20, 0.075, 0.016], dtype=np.float32)

    col = np.broadcast_to(c_base, (size, size, 3)).copy()
    col = col * (0.90 + 0.18 * n_macro[:, :, None])
    hi = np.clip((grain - 0.45) * 2.0, 0.0, 1.0) * 0.28 + rims * 0.22
    col = col * (1.0 - hi[:, :, None]) + c_hi[None, None, :] * hi[:, :, None]
    pw = np.clip(pores * 0.52 + np.clip(0.40 - grain, 0.0, 0.40) * 0.45, 0.0, 0.58)
    col = col * (1.0 - pw[:, :, None]) + c_dk[None, None, :] * pw[:, :, None]

    # Crisp dark toasted crease along angry bottom lash edge (V near 0) and top brow arch (V near 1)
    edge_bot = np.clip(1.0 - V / 0.12, 0.0, 1.0) ** 1.5
    edge_top = np.clip(1.0 - (1.0 - V) / 0.14, 0.0, 1.0) ** 1.7
    crease = np.clip(edge_bot * 0.82 + edge_top * 0.58, 0.0, 0.88)
    col = col * (1.0 - crease[:, :, None]) + c_crease[None, None, :] * crease[:, :, None]

    height = np.clip(0.55 + (grain - 0.5) * 0.30 - pores * 0.38 - crease * 0.24, 0.0, 1.0)
    orm = np.stack([
        np.clip(1.0 - pores * 0.30 - crease * 0.28, 0.42, 1.0),
        np.full((size, size), 0.88, dtype=np.float32),
        np.zeros((size, size), dtype=np.float32),
    ], axis=-1)
    return rgb_to_jpg(col, 92), height_to_normal_png(height, strength=5.0), rgb_to_jpg(orm, 90)


def make_crust_textures(size: int = 512):
    """Build 512x512 seamless continuous rich crispy dark baked bread crust (no artificial double stripe)."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    n1 = fbm_2d(size, size, 8, 4, seed=701, tile=True)
    n2 = fbm_2d(size, size, 32, 3, seed=702, tile=True)
    web = ridged_crumb_2d(size, size, 48, 3, seed=704, tile=True)
    pits, rims = bread_pores(size, size, 480, 1.6, 5.2, seed=703, tile=True)

    c_crust_dk = np.array([0.22, 0.085, 0.018], dtype=np.float32)
    c_crust_mid = np.array([0.42, 0.185, 0.048], dtype=np.float32)
    c_crust_hi = np.array([0.60, 0.310, 0.095], dtype=np.float32)

    t = np.clip(n1 * 0.65 + n2 * 0.35, 0.0, 1.0)
    # Slightly richer/warmer along the center of the side crust, dark toasted toward front/back bevel lips
    bevel_shade = 0.82 + 0.26 * np.sin(np.pi * V)
    col = (c_crust_dk[None, None, :] * (1.0 - t[:, :, None]) + c_crust_mid[None, None, :] * t[:, :, None]) * bevel_shade[:, :, None]
    hi_c = np.clip((web - 0.46) * 2.2, 0.0, 1.0) * 0.36 + rims * 0.22
    col = col * (1.0 - hi_c[:, :, None]) + c_crust_hi[None, None, :] * hi_c[:, :, None]
    col *= (1.0 - pits[:, :, None] * 0.42)

    height = np.clip(0.55 + (web - 0.5) * 0.34 + (n1 - 0.5) * 0.24 + rims * 0.16 - pits * 0.46, 0.0, 1.0)
    orm = np.stack([
        np.clip(1.0 - pits * 0.40, 0.40, 1.0),
        np.full((size, size), 0.90, dtype=np.float32),
        np.zeros((size, size), dtype=np.float32),
    ], axis=-1)
    return rgb_to_jpg(col, 92), height_to_normal_png(height, strength=5.8), rgb_to_jpg(orm, 90)


def make_eye_texture(size: int = 512) -> bytes:
    """Crisp expressive eyeball texture matching the 'Expressive Eyes' callout."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dx = (U - 0.5) * 2.0
    dy = (V - 0.5) * 2.0
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    sclera = np.array([0.975, 0.965, 0.945], dtype=np.float32)
    iris_outer = np.array([0.05, 0.20, 0.40], dtype=np.float32)
    iris_mid = np.array([0.11, 0.46, 0.78], dtype=np.float32)
    iris_hi = np.array([0.24, 0.64, 0.92], dtype=np.float32)
    pupil_c = np.array([0.02, 0.02, 0.03], dtype=np.float32)

    col = np.broadcast_to(sclera, (size, size, 3)).copy()
    col *= (1.0 - np.clip((r - 0.72) / 0.45, 0.0, 1.0)[:, :, None] * 0.14)

    # Rich cerulean-blue iris with fine radial striations & crisp dark limbal ring
    iris_r = 0.56
    limbal = np.clip((r - (iris_r - 0.052)) / 0.052, 0.0, 1.0)
    radial = 0.5 + 0.5 * (np.sin(ang * 36.0) * 0.55 + np.sin(ang * 72.0 + 1.3) * 0.45)
    lower_glow = np.clip((dy + 0.12) / 0.48, 0.0, 1.0) * 0.52
    ic = iris_mid[None, None, :] * (1.0 - lower_glow[:, :, None]) + iris_hi[None, None, :] * lower_glow[:, :, None]
    ic *= (0.90 + 0.16 * radial[:, :, None])
    ic = ic * (1.0 - limbal[:, :, None] * 0.72) + iris_outer[None, None, :] * (limbal[:, :, None] * 0.72)
    m_iris = np.clip((iris_r - r) / 0.014 + 0.5, 0.0, 1.0)
    col = col * (1.0 - m_iris[:, :, None]) + ic * m_iris[:, :, None]

    # Large intense black pupil
    rp = np.hypot(dx / 0.30, dy / 0.33)
    m_pup = np.clip((1.0 - rp) / 0.045 + 0.5, 0.0, 1.0)
    col = col * (1.0 - m_pup[:, :, None]) + pupil_c[None, None, :] * m_pup[:, :, None]

    # Clean sharp specular catchlight (upper-left + subtle lower-right rim reflection)
    sp1 = np.clip((0.088 - np.hypot(dx + 0.15, dy + 0.15)) / 0.014 + 0.5, 0.0, 1.0)
    sp2 = np.clip((0.032 - np.hypot(dx - 0.17, dy - 0.17)) / 0.012 + 0.5, 0.0, 1.0) * 0.55
    sp = np.clip(sp1 + sp2, 0.0, 1.0)
    col = col * (1.0 - sp[:, :, None]) + np.ones_like(col) * sp[:, :, None]

    return rgb_to_png(col)


def make_charcoal_textures(size: int = 512):
    """High-detail porous matte charred-toast nose matching the 'Toast Nose' callout."""
    n = fbm_2d(size, size, 24, 4, seed=808, tile=True)
    web = ridged_crumb_2d(size, size, 64, 3, seed=810, tile=True)
    pits, rims = bread_pores(size, size, 650, 1.2, 4.0, seed=809, tile=True)
    base = 0.068 + n * 0.045 + web * 0.035 + rims * 0.020 - pits * 0.048
    base = np.clip(base, 0.025, 0.22)
    col = np.stack([base, base * 0.97, base * 0.93], axis=-1)
    height = np.clip(0.52 + (web - 0.5) * 0.34 + (n - 0.5) * 0.22 + rims * 0.15 - pits * 0.55, 0.0, 1.0)
    return rgb_to_png(col), height_to_normal_png(height, strength=5.8)


# ---------------------------------------------------------------------------
# 3. 3D Mesh Primitives (Positions, Normals, UVs, Tangents, Indices)
# ---------------------------------------------------------------------------
def compute_normals_tangents(pos: np.ndarray, uv: np.ndarray, idx: np.ndarray):
    """Compute smooth area-weighted vertex normals and MikkTSpace-style vertex tangents."""
    p = pos.astype(np.float64)
    t = uv.astype(np.float64)
    tris = idx.reshape(-1, 3)
    v0, v1, v2 = p[tris[:, 0]], p[tris[:, 1]], p[tris[:, 2]]
    e1 = v1 - v0
    e2 = v2 - v0
    fn = np.cross(e1, e2)

    nrm = np.zeros_like(p)
    np.add.at(nrm, tris[:, 0], fn)
    np.add.at(nrm, tris[:, 1], fn)
    np.add.at(nrm, tris[:, 2], fn)
    nlen = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = nrm / np.maximum(nlen, 1e-12)

    uv0, uv1, uv2 = t[tris[:, 0]], t[tris[:, 1]], t[tris[:, 2]]
    du1 = uv1[:, 0] - uv0[:, 0]
    dv1 = uv1[:, 1] - uv0[:, 1]
    du2 = uv2[:, 0] - uv0[:, 0]
    dv2 = uv2[:, 1] - uv0[:, 1]
    det = du1 * dv2 - du2 * dv1
    inv_det = np.where(np.abs(det) > 1e-12, 1.0 / np.where(np.abs(det) > 1e-12, det, 1.0), 0.0)
    ft = (e1 * dv2[:, None] - e2 * dv1[:, None]) * inv_det[:, None]
    fb = (e2 * du1[:, None] - e1 * du2[:, None]) * inv_det[:, None]

    tan = np.zeros_like(p)
    btan = np.zeros_like(p)
    for k in range(3):
        np.add.at(tan, tris[:, k], ft)
        np.add.at(btan, tris[:, k], fb)

    # Gram-Schmidt orthogonalize
    dot_nt = np.sum(nrm * tan, axis=1, keepdims=True)
    tan_o = tan - nrm * dot_nt
    tlen = np.linalg.norm(tan_o, axis=1, keepdims=True)
    # Fallback tangent when UV degenerate
    fallback = np.cross(nrm, np.array([0.0, 1.0, 0.0]))
    flen = np.linalg.norm(fallback, axis=1, keepdims=True)
    fallback = np.where(flen > 1e-5, fallback / np.maximum(flen, 1e-12), np.array([1.0, 0.0, 0.0]))
    tan_o = np.where(tlen > 1e-8, tan_o / np.maximum(tlen, 1e-12), fallback)
    w = np.where(np.sum(np.cross(nrm, tan_o) * btan, axis=1) < 0.0, -1.0, 1.0)
    tangents = np.concatenate([tan_o, w[:, None]], axis=1).astype(np.float32)
    return nrm.astype(np.float32), tangents


def build_toast_body_primitives(contour: np.ndarray):
    """Build three primitives for the toast body:
    1. Front bread face (subtle pillow dome, cheek puff, recessed eye sockets, mouth groove)
    2. Back bread face (clean uniform crispy toasted bread)
    3. Rounded organic bread-to-crust side wall matching the concept art Side view.
    """
    n = len(contour)
    half_z = 0.168  # sleek chunky slice thickness (0.336m)
    bevel_xy = 0.038
    bevel_z = 0.042

    prev_p = np.roll(contour, 1, axis=0)
    next_p = np.roll(contour, -1, axis=0)
    tang2 = next_p - prev_p
    tlen = np.hypot(tang2[:, 0], tang2[:, 1])[:, None]
    tang2 /= np.maximum(tlen, 1e-9)
    out2 = np.stack([tang2[:, 1], -tang2[:, 0]], axis=1)
    for _ in range(3):
        out2 = 0.25 * np.roll(out2, 1, axis=0) + 0.5 * out2 + 0.25 * np.roll(out2, -1, axis=0)
        out2 /= np.maximum(np.hypot(out2[:, 0], out2[:, 1])[:, None], 1e-9)

    seg = np.hypot(np.roll(contour[:, 0], -1) - contour[:, 0], np.roll(contour[:, 1], -1) - contour[:, 1])
    perim = np.concatenate([[0.0], np.cumsum(seg[:-1])])
    perim_total = float(np.sum(seg))

    rings_spec = [
        (bevel_xy,          +half_z),
        (bevel_xy * 0.55,   +half_z - bevel_z * 0.14),
        (bevel_xy * 0.16,   +half_z - bevel_z * 0.52),
        (0.0,               +half_z - bevel_z),
        (-0.006,            +half_z * 0.42),
        (-0.010,             0.0),
        (-0.006,            -half_z * 0.42),
        (0.0,               -half_z + bevel_z),
        (bevel_xy * 0.16,   -half_z + bevel_z * 0.52),
        (bevel_xy * 0.55,   -half_z + bevel_z * 0.14),
        (bevel_xy,          -half_z),
    ]
    n_rings = len(rings_spec)
    crust_pos = []
    crust_uv = []
    for r_i, (ins, zz) in enumerate(rings_spec):
        v_coord = r_i / (n_rings - 1)
        # Subtle organic baked-bread waviness on the outer side rings (zero on front/back cap seam rings!)
        bump_env = math.sin(math.pi * v_coord)
        for j in range(n + 1):
            k = j % n
            ang_p = 2.0 * math.pi * k / n
            org_bump = 0.0032 * bump_env * (math.sin(ang_p * 17.0 + v_coord * 4.0) * 0.55 + math.cos(ang_p * 29.0 - v_coord * 7.0) * 0.45)
            # Keep bottom flat against the ground!
            if contour[k, 1] < 0.03:
                org_bump = 0.0
            xy = contour[k] - out2[k] * (ins - org_bump)
            y_val = max(0.0, xy[1]) if contour[k, 1] < 0.018 and ins <= 0.0 else xy[1]
            crust_pos.append([xy[0], y_val, zz])
            u_coord = (perim[k] / perim_total if j < n else 1.0) * 3.0
            crust_uv.append([u_coord, v_coord])
    crust_pos = np.array(crust_pos, dtype=np.float32)
    crust_uv = np.array(crust_uv, dtype=np.float32)

    crust_idx = []
    stride = n + 1
    for r_i in range(n_rings - 1):
        for j in range(n):
            a = r_i * stride + j
            b = a + 1
            c = (r_i + 1) * stride + j
            d = c + 1
            crust_idx.extend([a, c, b, b, c, d])
    crust_idx = np.array(crust_idx, dtype=np.uint32)
    crust_nrm, crust_tan = compute_normals_tangents(crust_pos, crust_uv, crust_idx)

    inner = contour - out2 * bevel_xy
    center = np.array([0.0, 0.62], dtype=np.float64)

    def face_relief(x: float, y: float, is_front: bool) -> float:
        if not is_front:
            r2 = (x / 0.55) ** 2 + ((y - 0.62) / 0.58) ** 2
            return -half_z - 0.012 * max(0.0, 1.0 - r2)
        z = half_z
        # Soft pillow dome across cheek & muzzle zones
        for sx in (-1.0, 1.0):
            dc2 = ((x - sx * 0.34) / 0.24) ** 2 + ((y - 0.62) / 0.18) ** 2
            z += 0.022 * math.exp(-dc2 * 1.4)
        dm2 = (x / 0.20) ** 2 + ((y - 0.64) / 0.16) ** 2
        z += 0.018 * math.exp(-dm2 * 1.6)
        # Clean recessed eye sockets at (±0.148, 0.865) so eyeballs sit snug inside the toast!
        for sx in (-1.0, 1.0):
            de2 = ((x - sx * 0.148) / 0.125) ** 2 + ((y - 0.865) / 0.140) ** 2
            z -= 0.028 * math.exp(-de2 * 2.2)
        # Subtle recessed groove for the horizontal mouth slit
        if abs(x) < 0.21:
            mt = math.exp(-((y - 0.515) / 0.018) ** 2) * max(0.0, 1.0 - (abs(x) / 0.21) ** 4)
            z -= 0.012 * mt
        return z

    def build_one_face(is_front: bool):
        f_pos, f_uv, f_idx = [], [], []
        n_in = 14
        for ri in range(n_in):
            frac = ri / n_in
            seam_fade = min(1.0, frac * 3.5)
            for j in range(n):
                xy = inner[j] * (1.0 - frac) + center * frac
                z0 = half_z if is_front else -half_z
                z_rel = face_relief(float(xy[0]), float(xy[1]), is_front)
                zz = z0 + (z_rel - z0) * seam_fade
                f_pos.append([xy[0], xy[1], zz])
                f_uv.append([xy[0] / 1.32 + 0.5, (1.32 - xy[1]) / 1.36])
        c_idx = len(f_pos)
        f_pos.append([center[0], center[1], face_relief(float(center[0]), float(center[1]), is_front)])
        f_uv.append([center[0] / 1.32 + 0.5, (1.32 - center[1]) / 1.36])
        for ri in range(n_in - 1):
            for j in range(n):
                jn = (j + 1) % n
                a = ri * n + j
                b = ri * n + jn
                c = (ri + 1) * n + j
                d = (ri + 1) * n + jn
                if is_front:
                    f_idx.extend([a, b, c, b, d, c])
                else:
                    f_idx.extend([a, c, b, b, c, d])
        last_ring = (n_in - 1) * n
        for j in range(n):
            jn = (j + 1) % n
            a = last_ring + j
            b = last_ring + jn
            if is_front:
                f_idx.extend([a, b, c_idx])
            else:
                f_idx.extend([a, c_idx, b])
        f_pos = np.array(f_pos, dtype=np.float32)
        f_uv = np.array(f_uv, dtype=np.float32)
        f_idx = np.array(f_idx, dtype=np.uint32)
        f_nrm, f_tan = compute_normals_tangents(f_pos, f_uv, f_idx)
        return (f_pos, f_nrm, f_uv, f_tan, f_idx)

    return (
        build_one_face(True),
        build_one_face(False),
        (crust_pos, crust_nrm, crust_uv, crust_tan, crust_idx),
    )


def build_eyeball(rx: float, ry: float, rz: float, n_u: int = 32, n_v: int = 24):
    """Ellipsoid eyeball facing +Z with planar-polar front UVs centered on +Z."""
    pos, uv, idx = [], [], []
    for iv in range(n_v + 1):
        phi = math.pi * iv / n_v
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(n_u + 1):
            th = 2.0 * math.pi * iu / n_u
            ct, st = math.cos(th), math.sin(th)
            x = rx * sp * ct
            y = ry * sp * st
            z = rz * cp
            pos.append([x, y, z])
            r_uv = min(0.99, (phi / (math.pi * 0.48))) * 0.5
            uv.append([0.5 + r_uv * ct, 0.5 - r_uv * st])
    stride = n_u + 1
    for iv in range(n_v):
        for iu in range(n_u):
            a = iv * stride + iu
            b = a + 1
            c = (iv + 1) * stride + iu
            d = c + 1
            idx.extend([a, c, b, b, c, d])
    pos = np.array(pos, dtype=np.float32)
    uv = np.array(uv, dtype=np.float32)
    idx = np.array(idx, dtype=np.uint32)
    nrm, tan = compute_normals_tangents(pos, uv, idx)
    return pos, nrm, uv, tan, idx


def build_eyelid(rx: float, ry: float, rz: float, y_lo: float, y_hi: float, thick: float = 0.011, lon_max: float = 1.05, n_u: int = 28, n_v: int = 10):
    """Sleek form-fitting 3D eyelid shell wrapping cleanly around the eyeball with dedicated UV mapping."""
    pos, uv, idx = [], [], []
    def shell_pt(lon, lat, scale_r):
        cl, sl = math.cos(lat), math.sin(lat)
        cn, sn = math.cos(lon), math.sin(lon)
        return [
            (rx + scale_r) * cl * sn,
            (ry + scale_r) * sl,
            (rz + scale_r) * cl * cn,
        ]

    for layer, dr in enumerate([thick, 0.002]):
        for iv in range(n_v + 1):
            t_v = iv / n_v
            lat = y_lo + (y_hi - y_lo) * t_v
            for iu in range(n_u + 1):
                t_u = iu / n_u
                lon = -lon_max + 2.0 * lon_max * t_u
                p = shell_pt(lon, lat, dr)
                pos.append(p)
                # Dedicated toast_lid UV: t_v=0 is crisp bottom rim crease, t_v=1 is crisp top arch crease
                uv.append([t_u, t_v])

    stride = n_u + 1
    off_in = (n_v + 1) * stride
    for iv in range(n_v):
        for iu in range(n_u):
            a = iv * stride + iu
            b = a + 1
            c = (iv + 1) * stride + iu
            d = c + 1
            idx.extend([a, b, c, b, d, c])
    for iv in range(n_v):
        for iu in range(n_u):
            a = off_in + iv * stride + iu
            b = a + 1
            c = off_in + (iv + 1) * stride + iu
            d = c + 1
            idx.extend([a, c, b, b, c, d])
    for iu in range(n_u):
        a, b = iu, iu + 1
        c, d = off_in + iu, off_in + iu + 1
        idx.extend([a, c, b, b, c, d])
        a2, b2 = n_v * stride + iu, n_v * stride + iu + 1
        c2, d2 = off_in + n_v * stride + iu, off_in + n_v * stride + iu + 1
        idx.extend([a2, b2, c2, b2, d2, c2])
    for iv in range(n_v):
        a, c = iv * stride, (iv + 1) * stride
        b, d = off_in + iv * stride, off_in + (iv + 1) * stride
        idx.extend([a, c, b, b, c, d])
        a2, c2 = iv * stride + n_u, (iv + 1) * stride + n_u
        b2, d2 = off_in + iv * stride + n_u, off_in + (iv + 1) * stride + n_u
        idx.extend([a2, b2, c2, b2, d2, c2])

    pos = np.array(pos, dtype=np.float32)
    uv = np.array(uv, dtype=np.float32)
    idx = np.array(idx, dtype=np.uint32)
    nrm, tan = compute_normals_tangents(pos, uv, idx)
    return pos, nrm, uv, tan, idx


def build_toast_nose(n_u: int = 36, n_v: int = 24):
    """Bilaterally symmetric 3D rounded inverted-triangle charred toast nose protruding forward (+Z)."""
    pos, uv, idx = [], [], []
    for iv in range(n_v + 1):
        phi = math.pi * iv / n_v
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(n_u + 1):
            th = 2.0 * math.pi * iu / n_u
            ct, st = math.cos(th), math.sin(th)
            # Symmetric inverted triangle: lobes at upper-left, upper-right, and rounded bottom apex
            tri_mod = 1.0 + 0.16 * math.sin(3.0 * th)
            y_raw = st * tri_mod
            x_raw = ct * tri_mod * (1.06 + 0.15 * y_raw)
            rx, ry, rz = 0.094, 0.072, 0.080
            x = rx * sp * x_raw
            y = ry * sp * y_raw + 0.008 * sp
            z = rz * (cp if cp >= 0 else cp * 0.55)
            pos.append([x, y, z])
            uv.append([iu / n_u, iv / n_v])
    stride = n_u + 1
    for iv in range(n_v):
        for iu in range(n_u):
            a = iv * stride + iu
            b = a + 1
            c = (iv + 1) * stride + iu
            d = c + 1
            idx.extend([a, c, b, b, c, d])
    pos = np.array(pos, dtype=np.float32)
    uv = np.array(uv, dtype=np.float32)
    idx = np.array(idx, dtype=np.uint32)
    nrm, tan = compute_normals_tangents(pos, uv, idx)
    return pos, nrm, uv, tan, idx


def build_rounded_box(w: float, h: float, d: float, bevel: float = 0.008, chamfer_bottom_side: int = 0):
    """Build a crisp beveled 3D prism (used for buck teeth and mouth slot)."""
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
    c_bl = bevel * 2.8 if chamfer_bottom_side < 0 else bevel
    c_br = bevel * 2.8 if chamfer_bottom_side > 0 else bevel
    pts2 = np.array([
        [-hw + c_bl, -hh],
        [+hw - c_br, -hh],
        [+hw,        -hh + c_br],
        [+hw,        +hh - bevel],
        [+hw - bevel, +hh],
        [-hw + bevel, +hh],
        [-hw,        +hh - bevel],
        [-hw,        -hh + c_bl],
    ], dtype=np.float64)
    n = len(pts2)
    center = pts2.mean(axis=0)
    rings = [
        (0.84, +hd),
        (1.00, +hd - bevel * 0.8),
        (1.00, -hd + bevel * 0.8),
        (0.84, -hd),
    ]
    pos, uv, idx = [], [], []
    for ri, (sc, zz) in enumerate(rings):
        for j in range(n):
            xy = center + (pts2[j] - center) * sc
            pos.append([xy[0], xy[1], zz])
            uv.append([j / n, ri / (len(rings) - 1)])
    for ri in range(len(rings) - 1):
        for j in range(n):
            jn = (j + 1) % n
            a = ri * n + j
            b = ri * n + jn
            c = (ri + 1) * n + j
            d = (ri + 1) * n + jn
            idx.extend([a, c, b, b, c, d])
    cf = len(pos)
    pos.append([center[0], center[1], +hd])
    uv.append([0.5, 0.5])
    cb = len(pos)
    pos.append([center[0], center[1], -hd])
    uv.append([0.5, 0.5])
    last_r = (len(rings) - 1) * n
    for j in range(n):
        jn = (j + 1) % n
        idx.extend([j, jn, cf])
        idx.extend([last_r + j, cb, last_r + jn])

    pos = np.array(pos, dtype=np.float32)
    uv = np.array(uv, dtype=np.float32)
    idx = np.array(idx, dtype=np.uint32)
    nrm, tan = compute_normals_tangents(pos, uv, idx)
    return pos, nrm, uv, tan, idx


def merge_meshes(parts):
    """Merge multiple (pos, nrm, uv, tan, idx) tuples with offsets into one mesh."""
    pos_l, nrm_l, uv_l, tan_l, idx_l = [], [], [], [], []
    v_off = 0
    for (p, n, u, t, ix, dx, dy, dz) in parts:
        pp = p.copy()
        pp[:, 0] += dx
        pp[:, 1] += dy
        pp[:, 2] += dz
        pos_l.append(pp)
        nrm_l.append(n)
        uv_l.append(u)
        tan_l.append(t)
        idx_l.append(ix + v_off)
        v_off += len(p)
    return (
        np.concatenate(pos_l, axis=0),
        np.concatenate(nrm_l, axis=0),
        np.concatenate(uv_l, axis=0),
        np.concatenate(tan_l, axis=0),
        np.concatenate(idx_l, axis=0),
    )


# ---------------------------------------------------------------------------
# 4. Minimal Clean glTF 2.0 Binary (.glb) Writer
# ---------------------------------------------------------------------------
class GLBBuilder:
    def __init__(self):
        self.bin = bytearray()
        self.buffer_views = []
        self.accessors = []
        self.images = []
        self.textures = []
        self.materials = []
        self.meshes = []
        self.nodes = []

    def _pad4(self):
        while len(self.bin) % 4 != 0:
            self.bin.append(0)

    def add_bytes(self, data: bytes, target: int = None) -> int:
        self._pad4()
        offset = len(self.bin)
        self.bin.extend(data)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        idx = len(self.buffer_views)
        self.buffer_views.append(bv)
        return idx

    def add_accessor(self, arr: np.ndarray, comp_type: int, acc_type: str, target: int = None, with_bounds: bool = False) -> int:
        arr_c = np.ascontiguousarray(arr)
        bv = self.add_bytes(arr_c.tobytes(), target=target)
        acc = {
            "bufferView": bv,
            "componentType": comp_type,
            "count": int(arr_c.shape[0]),
            "type": acc_type,
        }
        if with_bounds:
            acc["min"] = [float(x) for x in arr_c.min(axis=0)]
            acc["max"] = [float(x) for x in arr_c.max(axis=0)]
        idx = len(self.accessors)
        self.accessors.append(acc)
        return idx

    def add_texture(self, img_bytes: bytes, name: str) -> int:
        bv = self.add_bytes(img_bytes)
        img_i = len(self.images)
        mime = "image/jpeg" if img_bytes[:2] == b"\xff\xd8" else "image/png"
        self.images.append({"bufferView": bv, "mimeType": mime, "name": name})
        tex_i = len(self.textures)
        self.textures.append({"source": img_i, "sampler": 0})
        return tex_i

    def add_material(self, name: str, base_color=(1, 1, 1, 1), base_tex=None, normal_tex=None, orm_tex=None, roughness=0.8, metallic=0.0, double_sided=False) -> int:
        pbr = {
            "baseColorFactor": list(base_color),
            "roughnessFactor": float(roughness),
            "metallicFactor": float(metallic),
        }
        if base_tex is not None:
            pbr["baseColorTexture"] = {"index": base_tex}
        if orm_tex is not None:
            pbr["metallicRoughnessTexture"] = {"index": orm_tex}
        mat = {"name": name, "pbrMetallicRoughness": pbr, "doubleSided": double_sided}
        if normal_tex is not None:
            mat["normalTexture"] = {"index": normal_tex, "scale": 1.0}
        if orm_tex is not None:
            mat["occlusionTexture"] = {"index": orm_tex, "strength": 0.65}
        idx = len(self.materials)
        self.materials.append(mat)
        return idx

    def add_mesh(self, name: str, prims_data) -> int:
        prims = []
        for item in prims_data:
            (pos, nrm, uv, tan, ix, mat_i) = item[:6]
            attrs = {
                "POSITION": self.add_accessor(pos.astype(np.float32), 5126, "VEC3", 34962, with_bounds=True),
                "NORMAL": self.add_accessor(nrm.astype(np.float32), 5126, "VEC3", 34962),
                "TEXCOORD_0": self.add_accessor(uv.astype(np.float32), 5126, "VEC2", 34962),
                "TANGENT": self.add_accessor(tan.astype(np.float32), 5126, "VEC4", 34962),
            }
            if len(item) > 6:
                attrs["JOINTS_0"] = self.add_accessor(item[6].astype(np.uint8), 5121, "VEC4", 34962)
                attrs["WEIGHTS_0"] = self.add_accessor(item[7].astype(np.float32), 5126, "VEC4", 34962)
            ind = self.add_accessor(ix.astype(np.uint32), 5125, "SCALAR", 34963)
            prims.append({"attributes": attrs, "indices": ind, "material": mat_i})
        idx = len(self.meshes)
        self.meshes.append({"name": name, "primitives": prims})
        return idx

    def add_node(self, name: str, mesh=None, translation=None, rotation=None, children=None) -> int:
        nd = {"name": name}
        if mesh is not None:
            nd["mesh"] = mesh
        if translation is not None:
            nd["translation"] = [float(x) for x in translation]
        if rotation is not None:
            nd["rotation"] = [float(x) for x in rotation]
        if children:
            nd["children"] = list(children)
        idx = len(self.nodes)
        self.nodes.append(nd)
        return idx

    def write(self, path: str):
        self._pad4()
        gltf = {
            "asset": {"version": "2.0", "generator": "freshtoast2_builder"},
            "scene": 0,
            "scenes": [{"name": "FreshToast2", "nodes": [len(self.nodes) - 1]}],
            "nodes": self.nodes,
            "skins": getattr(self, "skins", []),
            "meshes": self.meshes,
            "materials": self.materials,
            "textures": self.textures,
            "images": self.images,
            "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.bin)}],
        }
        jbytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        while len(jbytes) % 4 != 0:
            jbytes += b" "
        total_len = 12 + 8 + len(jbytes) + 8 + len(self.bin)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total_len))
            f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
            f.write(jbytes)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942))
            f.write(self.bin)


def euler_xyz_to_quat(rx: float, ry: float, rz: float):
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    return [
        sx * cy * cz + cx * sy * sz,
        cx * sy * cz - sx * cy * sz,
        cx * cy * sz + sx * sy * cz,
        cx * cy * cz - sx * sy * sz,
    ]


def main():
    contour = build_toast_contour(180)
    print(f"Contour bounds X:[{contour[:,0].min():.3f}, {contour[:,0].max():.3f}] Y:[{contour[:,1].min():.3f}, {contour[:,1].max():.3f}]")

    print("Generating high-detail crispy toasted-bread PBR textures (1024px front+back, eyelid, crust, eye, 512px nose)...")
    face_alb, face_nrm, face_orm = make_toast_face_textures(contour, size=1024, is_back=False)
    back_alb, back_nrm, back_orm = make_toast_face_textures(contour, size=1024, is_back=True)
    lid_alb, lid_nrm, lid_orm = make_eyelid_textures(size=512)
    crust_alb, crust_nrm, crust_orm = make_crust_textures(size=512)
    eye_alb = make_eye_texture(size=512)
    nose_alb, nose_nrm = make_charcoal_textures(size=512)

    g = GLBBuilder()
    t_face_alb = g.add_texture(face_alb, "toast_face_albedo")
    t_face_nrm = g.add_texture(face_nrm, "toast_face_normal")
    t_face_orm = g.add_texture(face_orm, "toast_face_orm")
    t_back_alb = g.add_texture(back_alb, "toast_back_albedo")
    t_back_nrm = g.add_texture(back_nrm, "toast_back_normal")
    t_back_orm = g.add_texture(back_orm, "toast_back_orm")
    t_lid_alb = g.add_texture(lid_alb, "toast_lid_albedo")
    t_lid_nrm = g.add_texture(lid_nrm, "toast_lid_normal")
    t_lid_orm = g.add_texture(lid_orm, "toast_lid_orm")
    t_crust_alb = g.add_texture(crust_alb, "toast_crust_albedo")
    t_crust_nrm = g.add_texture(crust_nrm, "toast_crust_normal")
    t_crust_orm = g.add_texture(crust_orm, "toast_crust_orm")
    t_eye_alb = g.add_texture(eye_alb, "toast_eye_albedo")
    t_nose_alb = g.add_texture(nose_alb, "toast_nose_albedo")
    t_nose_nrm = g.add_texture(nose_nrm, "toast_nose_normal")

    m_face = g.add_material("toast_face", (1, 1, 1, 1), t_face_alb, t_face_nrm, t_face_orm, roughness=0.92)
    m_back = g.add_material("toast_back", (1, 1, 1, 1), t_back_alb, t_back_nrm, t_back_orm, roughness=0.92)
    m_crust = g.add_material("toast_crust", (1, 1, 1, 1), t_crust_alb, t_crust_nrm, t_crust_orm, roughness=0.90)
    m_lid = g.add_material("toast_lid", (1, 1, 1, 1), t_lid_alb, t_lid_nrm, t_lid_orm, roughness=0.88)
    m_eye = g.add_material("toast_eye", (1, 1, 1, 1), t_eye_alb, roughness=0.12, metallic=0.0)
    m_nose = g.add_material("toast_nose", (1, 1, 1, 1), t_nose_alb, t_nose_nrm, roughness=0.82)
    m_mouth = g.add_material("toast_mouth", (0.04, 0.018, 0.008, 1.0), roughness=0.96)
    m_tooth = g.add_material("toast_tooth", (0.965, 0.945, 0.895, 1.0), roughness=0.26)

    # 1. Main Toast Body (Front Face + Clean Back Face + Two-Tone Crust Side Wall)
    front_p, back_p, crust_p = build_toast_body_primitives(contour)
    # 2. Expressive Recessed Eyes + Sleek Form-Fitting Angry Eyelids
    eye_rx, eye_ry, eye_rz = 0.118, 0.136, 0.068
    eye_geo = build_eyeball(eye_rx, eye_ry, eye_rz)
    lid_up_geo = build_eyelid(eye_rx, eye_ry, eye_rz, y_lo=0.05, y_hi=1.54, thick=0.012, lon_max=1.26)
    lid_lo_geo = build_eyelid(eye_rx, eye_ry, eye_rz, y_lo=-1.52, y_hi=-0.80, thick=0.009, lon_max=1.22)
    nose_geo = build_toast_nose()
    mouth_geo = build_rounded_box(0.37, 0.013, 0.026, bevel=0.003)
    tooth_l = build_rounded_box(0.060, 0.092, 0.036, bevel=0.007, chamfer_bottom_side=-1)
    tooth_r = build_rounded_box(0.060, 0.092, 0.036, bevel=0.007, chamfer_bottom_side=+1)
    teeth_geo = merge_meshes([
        (*tooth_l, -0.033, -0.046, 0.0),
        (*tooth_r, +0.033, -0.046, 0.0),
    ])
    eye_y, eye_z, eye_x = 0.865, 0.148, 0.148

    # ---- Skeleton: Base > Mid > Top squash chain; face bones hang off Mid ----
    # name, parent, world translation, rest quat (x,y,z,w)
    Q0 = [0.0, 0.0, 0.0, 1.0]
    BONES = [
        ("Base", None, (0.0, 0.0, 0.0), Q0),
        ("Mid", "Base", (0.0, 0.42, 0.0), Q0),
        ("Top", "Mid", (0.0, 0.84, 0.0), Q0),
        ("EyeL", "Mid", (-eye_x, eye_y, eye_z), euler_xyz_to_quat(0.02, 0.14, 0.0)),
        ("EyeR", "Mid", (+eye_x, eye_y, eye_z), euler_xyz_to_quat(0.02, -0.14, 0.0)),
        ("LidUpL", "Mid", (-eye_x, eye_y, eye_z), euler_xyz_to_quat(-0.04, 0.04, -0.44)),
        ("LidUpR", "Mid", (+eye_x, eye_y, eye_z), euler_xyz_to_quat(-0.04, -0.04, +0.44)),
        ("LidLoL", "Mid", (-eye_x, eye_y, eye_z), Q0),
        ("LidLoR", "Mid", (+eye_x, eye_y, eye_z), Q0),
        ("Nose", "Mid", (0.0, 0.655, 0.188), Q0),
        ("Mouth", "Mid", (0.0, 0.515, 0.174), Q0),
        ("Jaw", "Mid", (0.0, 0.512, 0.184), Q0),
    ]
    bidx = {b[0]: i for i, b in enumerate(BONES)}

    def qmat(q):
        x, y, z, w = q
        return np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

    def bake(geo, bone):
        # geometry authored around the bone origin -> model space (bone rest rotation + translation)
        pos, nrm, uv, tan, ix = geo
        _, _, t, q = BONES[bidx[bone]]
        R = qmat(q); t = np.array(t)
        pos2 = pos @ R.T + t
        nrm2 = nrm @ R.T
        tan2 = tan.copy(); tan2[:, :3] = tan[:, :3] @ R.T
        return (pos2, nrm2, uv, tan2, ix)

    def rigid(geo, bone):
        n = len(geo[0])
        j = np.zeros((n, 4), np.uint8); j[:, 0] = bidx[bone]
        w = np.zeros((n, 4), np.float32); w[:, 0] = 1.0
        return j, w

    def body_w(pos):
        # smooth hat weights along height: Base(0) -> Mid(.42) -> Top(.84)
        y = pos[:, 1]
        wb = np.clip((0.42 - y) / 0.42, 0, 1)
        wt = np.clip((y - 0.42) / 0.42, 0, 1)
        wm = 1.0 - wb - wt
        n = len(y)
        j = np.zeros((n, 4), np.uint8); w = np.zeros((n, 4), np.float32)
        j[:, 0] = bidx["Base"]; j[:, 1] = bidx["Mid"]; j[:, 2] = bidx["Top"]
        w[:, 0] = wb; w[:, 1] = wm; w[:, 2] = wt
        return j, w

    def skinned(geo, mat, bone):
        gb = bake(geo, bone)
        return (*gb, mat, *rigid(gb, bone))

    body_prims = []
    for geo, mat in ((front_p, m_face), (back_p, m_back), (crust_p, m_crust)):
        body_prims.append((*geo, mat, *body_w(geo[0])))
    mesh_body = g.add_mesh("Body", body_prims)
    mesh_eye_l = g.add_mesh("EyeL", [skinned(eye_geo, m_eye, "EyeL")])
    mesh_eye_r = g.add_mesh("EyeR", [skinned(eye_geo, m_eye, "EyeR")])
    mesh_lid_ul = g.add_mesh("LidUpL", [skinned(lid_up_geo, m_lid, "LidUpL")])
    mesh_lid_ur = g.add_mesh("LidUpR", [skinned(lid_up_geo, m_lid, "LidUpR")])
    mesh_lid_ll = g.add_mesh("LidLoL", [skinned(lid_lo_geo, m_lid, "LidLoL")])
    mesh_lid_lr = g.add_mesh("LidLoR", [skinned(lid_lo_geo, m_lid, "LidLoR")])
    mesh_nose = g.add_mesh("Nose", [skinned(nose_geo, m_nose, "Nose")])
    mesh_mouth = g.add_mesh("MouthSlot", [skinned(mouth_geo, m_mouth, "Mouth")])
    mesh_teeth = g.add_mesh("Teeth", [skinned(teeth_geo, m_tooth, "Jaw")])

    # bone nodes (local = world minus parent's world translation; parents carry no rotation except leaves)
    bnode = {}
    for name, parent, t, q in BONES:
        lt = np.array(t) - (np.array(BONES[bidx[parent]][2]) if parent else 0.0)
        bnode[name] = g.add_node(name, translation=lt, rotation=q)
    for name, parent, _, _ in BONES:
        if parent: g.nodes[bnode[parent]].setdefault("children", []).append(bnode[name])
    ibms = []
    for name, parent, t, q in BONES:
        M = np.eye(4); M[:3, :3] = qmat(q); M[:3, 3] = t
        ibms.append(np.linalg.inv(M).T.reshape(16))
    ibm_acc = g.add_accessor(np.array(ibms, np.float32), 5126, "MAT4")
    g.skins = [{"joints": [bnode[b[0]] for b in BONES], "inverseBindMatrices": ibm_acc, "skeleton": bnode["Base"]}]

    mesh_nodes = []
    for nm, mi in (("Body", mesh_body), ("EyeL", mesh_eye_l), ("EyeR", mesh_eye_r), ("LidUpL", mesh_lid_ul),
                   ("LidUpR", mesh_lid_ur), ("LidLoL", mesh_lid_ll), ("LidLoR", mesh_lid_lr), ("Nose", mesh_nose),
                   ("MouthSlot", mesh_mouth), ("Teeth", mesh_teeth)):
        n = g.add_node("M_" + nm if nm in bnode else nm, mesh=mi)
        g.nodes[n]["skin"] = 0
        mesh_nodes.append(n)
    g.add_node("FreshToast2", children=[bnode["Base"]] + mesh_nodes)
    g.write(OUT_GLB)
    sz = os.path.getsize(OUT_GLB)
    print(f"Wrote {OUT_GLB} ({sz / 1024:.1f} KB, body verts={len(front_p[0]) + len(back_p[0]) + len(crust_p[0])})")


if __name__ == "__main__":
    main()
