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
    """Return CCW 2D contour (x, y) matching both concept art references."""
    # Right half control points from bottom-center -> right -> top-center
    right = [
        (0.00, 0.00),   # bottom center
        (0.24, 0.00),   # flat bottom
        (0.36, 0.02),   # bottom-right rounded corner start
        (0.40, 0.08),   # bottom-right corner
        (0.405, 0.22),  # lower torso right side
        (0.40, 0.35),   # just below cheek
        (0.44, 0.39),   # cheek underside notch
        (0.56, 0.45),   # lower cheek swell
        (0.615, 0.56),  # cheek apex (widest point!)
        (0.585, 0.68),  # upper cheek curve
        (0.48, 0.76),   # pinch between cheek and top bread lobe
        (0.47, 0.81),   # inner waist
        (0.52, 0.92),   # outer top lobe swell
        (0.495, 1.04),  # upper-outer bread crown
        (0.39, 1.145),  # crown top-outer
        (0.25, 1.18),   # crown lobe peak
        (0.11, 1.145),  # slope into top cleft
        (0.00, 1.072),  # top central cleft dip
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
    # Ensure exact flat floor min_y = 0.0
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
        # Ray cast parity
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
        acc += amp * value_noise_2d(h, w, freq, freq, seed + i * 37, tile=tile)
        tot += amp
        amp *= 0.5
        freq *= 2
    return acc / tot


def bread_pores(h: int, w: int, count: int, r_min: float, r_max: float, seed: int, tile: bool = False) -> np.ndarray:
    """Generate realistic recessed bread air-pocket craters (0..1 depth)."""
    rng = np.random.default_rng(seed)
    depth = np.zeros((h, w), dtype=np.float32)
    for _ in range(count):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        rx = rng.uniform(r_min, r_max)
        ry = rx * rng.uniform(0.65, 1.45)
        ang = rng.uniform(0, math.pi)
        amp = rng.uniform(0.45, 1.0)
        rad = int(math.ceil(max(rx, ry) * 1.4)) + 1
        x0, x1 = int(cx) - rad, int(cx) + rad + 1
        y0, y1 = int(cy) - rad, int(cy) + rad + 1
        if not tile:
            x0c, x1c = max(0, x0), min(w, x1)
            y0c, y1c = max(0, y0), min(h, y1)
            if x0c >= x1c or y0c >= y1c:
                continue
            xs = np.arange(x0c, x1c, dtype=np.float32) - cx
            ys = np.arange(y0c, y1c, dtype=np.float32) - cy
            ca, sa = math.cos(ang), math.sin(ang)
            u = (xs[None, :] * ca + ys[:, None] * sa) / rx
            v = (-xs[None, :] * sa + ys[:, None] * ca) / ry
            r2 = u * u + v * v
            pit = np.clip(1.0 - r2, 0.0, 1.0)
            pit = (pit * pit) * amp
            depth[y0c:y1c, x0c:x1c] = np.maximum(depth[y0c:y1c, x0c:x1c], pit)
        else:
            xs = np.arange(x0, x1, dtype=np.float32) - cx
            ys = np.arange(y0, y1, dtype=np.float32) - cy
            ca, sa = math.cos(ang), math.sin(ang)
            u = (xs[None, :] * ca + ys[:, None] * sa) / rx
            v = (-xs[None, :] * sa + ys[:, None] * ca) / ry
            r2 = u * u + v * v
            pit = np.clip(1.0 - r2, 0.0, 1.0)
            pit = (pit * pit) * amp
            yi = (np.arange(y0, y1) % h)[:, None]
            xi = (np.arange(x0, x1) % w)[None, :]
            depth[yi, xi] = np.maximum(depth[yi, xi], pit)
    return depth


def height_to_normal_png(height: np.ndarray, strength: float = 3.0) -> bytes:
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


def make_toast_face_textures(contour: np.ndarray, size: int = 1024, is_back: bool = False):
    """Build 1024x1024 Albedo, Normal, and ORM PNGs for the toast front or back face."""
    # UV mapping: x in [-0.66, 0.66], y in [-0.04, 1.24] (matches planar UV on mesh)
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    X = (U - 0.5) * 1.32
    Y = 1.24 - V * 1.28

    sdf = contour_sdf_grid(contour, X.astype(np.float64), Y.astype(np.float64)).astype(np.float32)

    s_off = 900 if is_back else 0
    n_macro = fbm_2d(size, size, 6, 4, seed=101 + s_off)
    n_crumb = fbm_2d(size, size, 28, 4, seed=202 + s_off)
    n_fine = fbm_2d(size, size, 96, 2, seed=303 + s_off)
    pores_big = bread_pores(size, size, 260, 4.5, 13.0, seed=404 + s_off)
    pores_med = bread_pores(size, size, 950, 2.0, 5.5, seed=505 + s_off)
    pores_sm = bread_pores(size, size, 2200, 1.0, 2.6, seed=606 + s_off)
    pores = np.clip(pores_big * 0.85 + pores_med * 0.65 + pores_sm * 0.45, 0.0, 1.0)

    c_crust = np.array([0.33, 0.145, 0.038], dtype=np.float32)      # deep toasted crust
    c_toast_mid = np.array([0.74, 0.415, 0.125], dtype=np.float32)  # rich golden-amber toast
    c_toast_hi = np.array([0.90, 0.665, 0.345], dtype=np.float32)   # lighter squirrel cheek/muzzle tan
    c_crumb_hi = np.array([0.95, 0.77, 0.47], dtype=np.float32)     # crispy light bread ridge
    c_pore_dk = np.array([0.42, 0.20, 0.055], dtype=np.float32)     # warm toasted crater interior

    if is_back:
        cheek_mask = np.full((size, size), 0.32, dtype=np.float32)
    else:
        cheek_top = 0.72 + 0.05 * np.exp(-((X / 0.22) ** 2)) - 0.03 * np.clip((np.abs(X) - 0.35) / 0.25, 0.0, 1.0)
        cheek_bot = 0.355 + 0.08 * np.clip(np.abs(X) / 0.42, 0.0, 1.0) ** 1.6
        m_top = np.clip((cheek_top - Y) / 0.065 + 0.5, 0.0, 1.0)
        m_bot = np.clip((Y - cheek_bot) / 0.095 + 0.5, 0.0, 1.0)
        cheek_mask = m_top * m_bot
        cheek_mask = cheek_mask * cheek_mask * (3.0 - 2.0 * cheek_mask)

    toast_grad = np.clip((Y - 0.85) / 0.35, 0.0, 1.0) * 0.22 + np.clip((0.30 - Y) / 0.30, 0.0, 1.0) * 0.25
    toast_grad += (n_macro - 0.5) * 0.22

    col = c_toast_mid[None, None, :] * (1.0 - cheek_mask[:, :, None]) + c_toast_hi[None, None, :] * cheek_mask[:, :, None]
    col = col * (1.0 - toast_grad[:, :, None] * 0.45) + c_crust[None, None, :] * (np.clip(toast_grad, 0.0, 1.0)[:, :, None] * 0.25)

    ridge = np.clip((n_crumb * 0.7 + n_fine * 0.3 - 0.48) * 1.8, 0.0, 1.0) * (1.0 - pores)
    col = col * (1.0 - ridge[:, :, None] * 0.22) + c_crumb_hi[None, None, :] * (ridge[:, :, None] * 0.22)

    pore_w = np.clip(pores * 0.82, 0.0, 0.85)
    col = col * (1.0 - pore_w[:, :, None]) + c_pore_dk[None, None, :] * pore_w[:, :, None]

    edge_t = np.clip(1.0 - (sdf + (n_crumb - 0.5) * 0.025) / 0.072, 0.0, 1.0)
    edge_t = edge_t * edge_t * (3.0 - 2.0 * edge_t)
    col = col * (1.0 - edge_t[:, :, None] * 0.90) + c_crust[None, None, :] * (edge_t[:, :, None] * 0.90)

    if not is_back:
        for sx in (-1.0, 1.0):
            de = np.hypot((X - sx * 0.165) / 0.13, (Y - 0.805) / 0.145)
            ao_e = np.clip(1.0 - np.abs(de - 0.96) / 0.16, 0.0, 1.0) * 0.28
            col *= (1.0 - ao_e[:, :, None])
        dn = np.hypot(X / 0.11, (Y - 0.625) / 0.095)
        ao_n = np.clip(1.0 - dn / 1.15, 0.0, 1.0) * 0.25
        col *= (1.0 - ao_n[:, :, None])

    height = 0.55 + (n_crumb - 0.5) * 0.22 + (n_fine - 0.5) * 0.12 - pores * 0.55
    height = np.clip(height, 0.0, 1.0)

    ao = np.clip(1.0 - pores * 0.45 - edge_t * 0.15, 0.35, 1.0)
    rough = np.clip(0.84 + pores * 0.12 - ridge * 0.08, 0.65, 0.98)
    metal = np.zeros_like(ao)
    orm = np.stack([ao, rough, metal], axis=-1)

    return rgb_to_png(col), height_to_normal_png(height, strength=4.2), rgb_to_png(orm)


def make_crust_textures(size: int = 512):
    """Build 512x512 tileable dark toasted crust Albedo, Normal, ORM."""
    n1 = fbm_2d(size, size, 8, 4, seed=701, tile=True)
    n2 = fbm_2d(size, size, 32, 3, seed=702, tile=True)
    pits = bread_pores(size, size, 450, 1.8, 5.5, seed=703, tile=True)
    c_dk = np.array([0.23, 0.095, 0.025], dtype=np.float32)
    c_mid = np.array([0.43, 0.195, 0.055], dtype=np.float32)
    c_hi = np.array([0.58, 0.295, 0.095], dtype=np.float32)
    t = np.clip(n1 * 0.7 + n2 * 0.3, 0.0, 1.0)
    col = c_dk[None, None, :] * (1.0 - t[:, :, None]) + c_mid[None, None, :] * t[:, :, None]
    hi = np.clip((n2 - 0.55) * 2.5, 0.0, 1.0)
    col = col * (1.0 - hi[:, :, None] * 0.35) + c_hi[None, None, :] * (hi[:, :, None] * 0.35)
    col *= (1.0 - pits[:, :, None] * 0.40)
    height = np.clip(0.55 + (n1 - 0.5) * 0.25 + (n2 - 0.5) * 0.20 - pits * 0.45, 0.0, 1.0)
    orm = np.stack([np.clip(1.0 - pits * 0.4, 0.4, 1.0), np.full((size, size), 0.86, dtype=np.float32), np.zeros((size, size), dtype=np.float32)], axis=-1)
    return rgb_to_png(col), height_to_normal_png(height, strength=4.0), rgb_to_png(orm)


def make_eye_texture(size: int = 512) -> bytes:
    """Crisp cartoon eyeball texture mapped to front hemisphere (+Z pole at u=0.5, v=0.5)."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dx = (U - 0.5) * 2.0
    dy = (V - 0.5) * 2.0
    r = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)

    sclera = np.array([0.97, 0.96, 0.935], dtype=np.float32)
    iris_outer = np.array([0.07, 0.24, 0.44], dtype=np.float32)
    iris_mid = np.array([0.16, 0.52, 0.82], dtype=np.float32)
    iris_hi = np.array([0.36, 0.72, 0.96], dtype=np.float32)
    pupil_c = np.array([0.03, 0.03, 0.04], dtype=np.float32)

    col = np.broadcast_to(sclera, (size, size, 3)).copy()
    # Slight ambient shading toward outer edge of eyeball
    col *= (1.0 - np.clip((r - 0.72) / 0.45, 0.0, 1.0)[:, :, None] * 0.14)

    # Iris (r < 0.54)
    iris_r = 0.54
    limbal = np.clip((r - (iris_r - 0.055)) / 0.055, 0.0, 1.0)
    radial = 0.5 + 0.5 * np.sin(ang * 28.0) * 0.18
    lower_glow = np.clip((dy + 0.15) / 0.45, 0.0, 1.0) * 0.45
    ic = iris_mid[None, None, :] * (1.0 - lower_glow[:, :, None]) + iris_hi[None, None, :] * lower_glow[:, :, None]
    ic *= (0.94 + 0.10 * radial[:, :, None])
    ic = ic * (1.0 - limbal[:, :, None] * 0.65) + iris_outer[None, None, :] * (limbal[:, :, None] * 0.65)
    m_iris = np.clip((iris_r - r) / 0.015 + 0.5, 0.0, 1.0)
    col = col * (1.0 - m_iris[:, :, None]) + ic * m_iris[:, :, None]

    # Pupil (r < 0.30, slightly vertically oval like concept art)
    rp = np.hypot(dx / 0.275, dy / 0.31)
    m_pup = np.clip((1.0 - rp) / 0.05 + 0.5, 0.0, 1.0)
    col = col * (1.0 - m_pup[:, :, None]) + pupil_c[None, None, :] * m_pup[:, :, None]

    # Crisp cartoon specular catchlight (upper-left)
    sp1 = np.clip((0.085 - np.hypot(dx + 0.14, dy + 0.14)) / 0.015 + 0.5, 0.0, 1.0)
    sp2 = np.clip((0.038 - np.hypot(dx - 0.15, dy - 0.16)) / 0.012 + 0.5, 0.0, 1.0) * 0.65
    sp = np.clip(sp1 + sp2, 0.0, 1.0)
    col = col * (1.0 - sp[:, :, None]) + np.ones_like(col) * sp[:, :, None]

    return rgb_to_png(col)


def make_charcoal_textures(size: int = 256):
    """Porous matte charred-black toast nose texture."""
    n = fbm_2d(size, size, 16, 4, seed=808, tile=True)
    pits = bread_pores(size, size, 260, 1.5, 4.5, seed=809, tile=True)
    base = 0.075 + n * 0.055 - pits * 0.045
    col = np.stack([base, base * 0.98, base * 0.95], axis=-1)
    height = np.clip(0.5 + (n - 0.5) * 0.3 - pits * 0.5, 0.0, 1.0)
    return rgb_to_png(col), height_to_normal_png(height, strength=3.8)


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
    1. Front bread face (subtle cheek puff & eye socket recess)
    2. Back bread face (clean uniform toasted bread)
    3. Thick rounded dark-brown crust side wall wrapping the perimeter.
    """
    n = len(contour)
    half_z = 0.175  # total thickness = 0.35m (matches sleek chunky Side view!)
    bevel_xy = 0.040
    bevel_z = 0.044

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
        (-0.008,            +half_z * 0.42),
        (-0.012,             0.0),
        (-0.008,            -half_z * 0.42),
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
        for j in range(n + 1):
            k = j % n
            xy = contour[k] - out2[k] * ins
            y_val = max(0.0, xy[1]) if contour[k, 1] < 0.015 and ins <= 0.0 else xy[1]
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
    center = np.array([0.0, 0.58], dtype=np.float64)

    def face_relief(x: float, y: float, is_front: bool) -> float:
        if not is_front:
            r2 = (x / 0.55) ** 2 + ((y - 0.58) / 0.55) ** 2
            return -half_z - 0.012 * max(0.0, 1.0 - r2)
        z = half_z
        for sx in (-1.0, 1.0):
            dc2 = ((x - sx * 0.34) / 0.24) ** 2 + ((y - 0.56) / 0.18) ** 2
            z += 0.020 * math.exp(-dc2 * 1.4)
        dm2 = (x / 0.20) ** 2 + ((y - 0.60) / 0.16) ** 2
        z += 0.016 * math.exp(-dm2 * 1.6)
        for sx in (-1.0, 1.0):
            de2 = ((x - sx * 0.165) / 0.125) ** 2 + ((y - 0.805) / 0.135) ** 2
            z -= 0.024 * math.exp(-de2 * 2.2)
        if abs(x) < 0.21:
            mt = math.exp(-((y - 0.495) / 0.022) ** 2) * max(0.0, 1.0 - (abs(x) / 0.21) ** 4)
            z -= 0.010 * mt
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
                f_uv.append([xy[0] / 1.32 + 0.5, (1.24 - xy[1]) / 1.28])
        c_idx = len(f_pos)
        f_pos.append([center[0], center[1], face_relief(float(center[0]), float(center[1]), is_front)])
        f_uv.append([center[0] / 1.32 + 0.5, (1.24 - center[1]) / 1.28])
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


def build_eyelid(rx: float, ry: float, rz: float, y_lo: float, y_hi: float, thick: float = 0.018, n_u: int = 28, n_v: int = 10):
    """Solid thick curved 3D eyelid shell wrapping the front of an eyeball in local space."""
    pos, uv, idx = [], [], []
    lon_max = 1.18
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
                # Map strictly into clean inner uniform bread area of toast_back (no crust border!)
                uv.append([0.40 + t_u * 0.20, 0.42 + t_v * 0.16])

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
    """Bilaterally symmetric 3D rounded inverted-triangle squirrel/toast nose protruding forward (+Z)."""
    pos, uv, idx = [], [], []
    for iv in range(n_v + 1):
        phi = math.pi * iv / n_v
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(n_u + 1):
            th = 2.0 * math.pi * iu / n_u
            ct, st = math.cos(th), math.sin(th)
            # Symmetric inverted triangle: lobes at th=+pi/6 (upper-right), +5pi/6 (upper-left), -pi/2 (bottom point)!
            tri_mod = 1.0 + 0.16 * math.sin(3.0 * th)
            y_raw = st * tri_mod
            x_raw = ct * tri_mod * (1.08 + 0.16 * y_raw)
            rx, ry, rz = 0.098, 0.076, 0.092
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

    def add_texture(self, png_bytes: bytes, name: str) -> int:
        bv = self.add_bytes(png_bytes)
        img_i = len(self.images)
        self.images.append({"bufferView": bv, "mimeType": "image/png", "name": name})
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
        for (pos, nrm, uv, tan, ix, mat_i) in prims_data:
            attrs = {
                "POSITION": self.add_accessor(pos.astype(np.float32), 5126, "VEC3", 34962, with_bounds=True),
                "NORMAL": self.add_accessor(nrm.astype(np.float32), 5126, "VEC3", 34962),
                "TEXCOORD_0": self.add_accessor(uv.astype(np.float32), 5126, "VEC2", 34962),
                "TANGENT": self.add_accessor(tan.astype(np.float32), 5126, "VEC4", 34962),
            }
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

    print("Generating 1024x1024 porous toasted-bread PBR textures (front + clean back)...")
    face_alb, face_nrm, face_orm = make_toast_face_textures(contour, size=1024, is_back=False)
    back_alb, back_nrm, back_orm = make_toast_face_textures(contour, size=512, is_back=True)
    crust_alb, crust_nrm, crust_orm = make_crust_textures(size=512)
    eye_alb = make_eye_texture(size=512)
    nose_alb, nose_nrm = make_charcoal_textures(size=256)

    g = GLBBuilder()
    t_face_alb = g.add_texture(face_alb, "toast_face_albedo")
    t_face_nrm = g.add_texture(face_nrm, "toast_face_normal")
    t_face_orm = g.add_texture(face_orm, "toast_face_orm")
    t_back_alb = g.add_texture(back_alb, "toast_back_albedo")
    t_back_nrm = g.add_texture(back_nrm, "toast_back_normal")
    t_back_orm = g.add_texture(back_orm, "toast_back_orm")
    t_crust_alb = g.add_texture(crust_alb, "toast_crust_albedo")
    t_crust_nrm = g.add_texture(crust_nrm, "toast_crust_normal")
    t_crust_orm = g.add_texture(crust_orm, "toast_crust_orm")
    t_eye_alb = g.add_texture(eye_alb, "toast_eye_albedo")
    t_nose_alb = g.add_texture(nose_alb, "toast_nose_albedo")
    t_nose_nrm = g.add_texture(nose_nrm, "toast_nose_normal")

    m_face = g.add_material("toast_face", (1, 1, 1, 1), t_face_alb, t_face_nrm, t_face_orm, roughness=0.92)
    m_back = g.add_material("toast_back", (1, 1, 1, 1), t_back_alb, t_back_nrm, t_back_orm, roughness=0.92)
    m_crust = g.add_material("toast_crust", (1, 1, 1, 1), t_crust_alb, t_crust_nrm, t_crust_orm, roughness=0.90)
    m_lid = g.add_material("toast_lid", (0.94, 0.72, 0.44, 1.0), t_back_alb, t_back_nrm, t_back_orm, roughness=0.88)
    m_eye = g.add_material("toast_eye", (1, 1, 1, 1), t_eye_alb, roughness=0.14, metallic=0.0)
    m_nose = g.add_material("toast_nose", (1, 1, 1, 1), t_nose_alb, t_nose_nrm, roughness=0.78)
    m_mouth = g.add_material("toast_mouth", (0.05, 0.025, 0.012, 1.0), roughness=0.95)
    m_tooth = g.add_material("toast_tooth", (0.96, 0.94, 0.89, 1.0), roughness=0.28)

    # 1. Main Toast Body (Front Face + Clean Back Face + Crust)
    front_p, back_p, crust_p = build_toast_body_primitives(contour)
    mesh_body = g.add_mesh("Body", [(*front_p, m_face), (*back_p, m_back), (*crust_p, m_crust)])

    # 2. Expressive Eyes + Thick Sculpted Angry Eyelids
    eye_rx, eye_ry, eye_rz = 0.116, 0.132, 0.092
    eye_geo = build_eyeball(eye_rx, eye_ry, eye_rz)
    mesh_eye = g.add_mesh("Eye", [(*eye_geo, m_eye)])

    lid_up_geo = build_eyelid(eye_rx, eye_ry, eye_rz, y_lo=0.05, y_hi=1.28, thick=0.020)
    mesh_lid_up = g.add_mesh("LidUp", [(*lid_up_geo, m_lid)])

    lid_lo_geo = build_eyelid(eye_rx, eye_ry, eye_rz, y_lo=-1.24, y_hi=-0.68, thick=0.015)
    mesh_lid_lo = g.add_mesh("LidLo", [(*lid_lo_geo, m_lid)])

    # 3. Sculpted 3D Symmetric Charcoal Toast Nose
    nose_geo = build_toast_nose()
    mesh_nose = g.add_mesh("Nose", [(*nose_geo, m_nose)])

    # 4. Crisp Dark Mouth Slit
    mouth_geo = build_rounded_box(0.36, 0.016, 0.028, bevel=0.004)
    mesh_mouth = g.add_mesh("MouthSlot", [(*mouth_geo, m_mouth)])

    # 5. Iconic Two Chunky White Buck Teeth
    tooth_l = build_rounded_box(0.058, 0.088, 0.042, bevel=0.007, chamfer_bottom_side=-1)
    tooth_r = build_rounded_box(0.058, 0.088, 0.042, bevel=0.007, chamfer_bottom_side=+1)
    teeth_geo = merge_meshes([
        (*tooth_l, -0.032, -0.044, 0.0),
        (*tooth_r, +0.032, -0.044, 0.0),
    ])
    mesh_teeth = g.add_mesh("Teeth", [(*teeth_geo, m_tooth)])

    # Assemble Node Hierarchy (positioned cleanly on front of half_z=0.175 body so eyes/nose/teeth read in Side view!)
    eye_y, eye_z, eye_x = 0.805, 0.145, 0.162
    n_body = g.add_node("Body", mesh=mesh_body)
    n_eye_l = g.add_node("EyeL", mesh=mesh_eye, translation=[-eye_x, eye_y, eye_z], rotation=euler_xyz_to_quat(0.02, 0.12, 0.0))
    n_eye_r = g.add_node("EyeR", mesh=mesh_eye, translation=[+eye_x, eye_y, eye_z], rotation=euler_xyz_to_quat(0.02, -0.12, 0.0))
    n_lid_ul = g.add_node("LidUpL", mesh=mesh_lid_up, translation=[-eye_x, eye_y, eye_z], rotation=euler_xyz_to_quat(0.08, 0.06, -0.44))
    n_lid_ur = g.add_node("LidUpR", mesh=mesh_lid_up, translation=[+eye_x, eye_y, eye_z], rotation=euler_xyz_to_quat(0.08, -0.06, +0.44))
    n_lid_ll = g.add_node("LidLoL", mesh=mesh_lid_lo, translation=[-eye_x, eye_y, eye_z])
    n_lid_lr = g.add_node("LidLoR", mesh=mesh_lid_lo, translation=[+eye_x, eye_y, eye_z])
    n_nose = g.add_node("Nose", mesh=mesh_nose, translation=[0.0, 0.625, 0.194])
    n_mouth = g.add_node("MouthSlot", mesh=mesh_mouth, translation=[0.0, 0.494, 0.178])
    n_teeth = g.add_node("Teeth", mesh=mesh_teeth, translation=[0.0, 0.492, 0.192])

    g.add_node("FreshToast2", children=[n_body, n_eye_l, n_eye_r, n_lid_ul, n_lid_ur, n_lid_ll, n_lid_lr, n_nose, n_mouth, n_teeth])
    g.write(OUT_GLB)
    sz = os.path.getsize(OUT_GLB)
    print(f"Wrote {OUT_GLB} ({sz / 1024:.1f} KB, body verts={len(front_p[0]) + len(back_p[0]) + len(crust_p[0])})")


if __name__ == "__main__":
    main()
