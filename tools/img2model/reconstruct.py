#!/usr/bin/env python3
"""Build a real 3D mesh straight from a reference sheet and project the photos onto it.

No LLM / primitive guessing in the loop:
  * multi-view sheet (front + profile(s)): a smooth lofted body whose rings follow the
    measured front half-widths (x0..x1 per height) AND the side depth extents (front/back
    per height), so both front and side silhouettes match the reference by construction
  * single-view image: a rounded relief carved from the front silhouette (distance-transform
    thickness) so arbitrary silhouettes (tails, arms, separate legs) survive in 3D
  * per-vertex colours sampled from the front / profile photos by normal direction
  * writes recon/mesh.npz, recon/spec.json (consumed by build.py), recon/meta.json

Run: python3 tools/img2model/reconstruct.py ANALYSIS_DIR --out RECON_DIR [--height 1.0]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def load_panel(path: Path) -> dict:
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im).astype(np.float32) / 255.0
    rgb = arr[:, :, :3]
    mask = arr[:, :, 3] > 0.5
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise SystemExit(f"reconstruct: empty panel {path}")
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    # safe interior (a few px inside the silhouette) for texture sampling: keeps dark cutout
    # fringe pixels out of the projected albedo
    safe = ndimage.distance_transform_edt(mask) > 2.0
    return {"rgb": rgb, "mask": mask, "safe": safe, "x0": x0, "x1": x1, "y0": y0, "y1": y1,
            "cx": (x0 + x1) / 2.0, "H": float(y1 - y0 + 1), "W": float(x1 - x0 + 1)}


def facing_sign(p: dict) -> float:
    """+1 if the profile faces left in the image (front = -x), -1 if it faces right.
    Looks at which side protrudes in the nose/chin band (z 0.36..0.48)."""
    h, w = p["mask"].shape
    rlo = int(round(p["y1"] - 0.48 * p["H"])); rhi = int(round(p["y1"] - 0.36 * p["H"]))
    sub = p["mask"][max(0, rlo):min(h, rhi + 1)]
    cols = np.nonzero(sub.any(axis=0))[0]
    if len(cols) == 0:
        return 1.0
    left = p["cx"] - cols.min()
    right = cols.max() - p["cx"]
    return 1.0 if left >= right else -1.0


def mask_at(mask: np.ndarray, cols: np.ndarray, rows: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    ci = np.clip(np.rint(cols).astype(np.int32), 0, w - 1)
    ri = np.clip(np.rint(rows).astype(np.int32), 0, h - 1)
    inside = (cols >= 0) & (cols <= w - 1) & (rows >= 0) & (rows <= h - 1)
    return mask[ri, ci] & inside


def sample_rgb(rgb: np.ndarray, cols: np.ndarray, rows: np.ndarray) -> np.ndarray:
    h, w, _ = rgb.shape
    ci = np.clip(np.rint(cols).astype(np.int32), 0, w - 1)
    ri = np.clip(np.rint(rows).astype(np.int32), 0, h - 1)
    return rgb[ri, ci]


# --------------------------------------------------------------------------- loft (multi-view)
def _interp_extents(rows: list[dict], height: float, n_rings: int, top_taper: bool):
    """Interpolate profile rows {z,x0,x1} onto n_rings ring heights in [0, height).
    Bottom extends the first row flat; top tapers to the ring centre at z=height."""
    R = np.linspace(0.0, height, n_rings + 1)
    z = np.array([r["z"] for r in rows], dtype=np.float64)
    x0 = np.array([r["x0"] for r in rows], dtype=np.float64)
    x1 = np.array([r["x1"] for r in rows], dtype=np.float64)
    # extend bottom and top
    zz = np.concatenate([[0.0], z, [height]])
    a = np.concatenate([[x0[0]], x0, [x0[-1]]])
    b = np.concatenate([[x1[0]], x1, [x1[-1]]])
    lo = np.interp(R, zz, a)
    hi = np.interp(R, zz, b)
    if top_taper:
        # over the last band (from the last measured row to the apex) shrink to the centre
        z_last = z[-1]
        t = np.clip((R - z_last) / max(height - z_last, 1e-6), 0.0, 1.0)
        mid = 0.5 * (lo + hi)
        lo = mid + (lo - mid) * (1.0 - t) ** 0.65
        hi = mid + (hi - mid) * (1.0 - t) ** 0.65
    return R[:-1], lo[:-1], hi[:-1]


def _extent_at(rows: list[dict], height: float, zq: np.ndarray, top_taper: bool = True):
    """Continuous interpolation of {z,x0,x1} extents at arbitrary heights zq (0..height)."""
    z = np.array([r["z"] for r in rows], dtype=np.float64)
    x0 = np.array([r["x0"] for r in rows], dtype=np.float64)
    x1 = np.array([r["x1"] for r in rows], dtype=np.float64)
    zz = np.concatenate([[0.0], z, [height]])
    a = np.concatenate([[x0[0]], x0, [x0[-1]]])
    b = np.concatenate([[x1[0]], x1, [x1[-1]]])
    lo = np.interp(zq, zz, a)
    hi = np.interp(zq, zz, b)
    if top_taper:
        z_last = z[-1]
        t = np.clip((zq - z_last) / max(height - z_last, 1e-6), 0.0, 1.0)
        mid = 0.5 * (lo + hi)
        f = (1.0 - t) ** 0.65
        lo = mid + (lo - mid) * f
        hi = mid + (hi - mid) * f
    return lo, hi


def loft_mesh(front_rows: list[dict], side_rows: list[dict], side_sign: float, height: float,
              n_rings: int = 64, seg: int = 48, p_exp: float = 2.0):
    """Rings follow front widths (x) and side depth extents (y). p_exp=2 -> ellipse.
    Returns (V, F, UV); parameter angle 0 sits at the back (+Y) so the UV seam is hidden there."""
    zf, fx0, fx1 = _interp_extents(front_rows, height, n_rings, top_taper=True)
    srows = []
    for r in side_rows:
        a, b = r["x0"] * side_sign, r["x1"] * side_sign
        srows.append({"z": r["z"], "x0": min(a, b), "x1": max(a, b)})
    zs_, sy0, sy1 = _interp_extents(srows, height, n_rings, top_taper=True)

    cr = np.empty((n_rings, seg, 3), dtype=np.float64)
    uv_ring = np.empty((n_rings, seg, 2), dtype=np.float64)
    t = np.linspace(0.0, 2.0 * np.pi, seg, endpoint=False) + np.pi / 2.0   # 0 => +Y (back)
    ct, st = np.cos(t), np.sin(t)
    cx_ = np.sign(ct) * np.abs(ct) ** (2.0 / p_exp)
    sy_ = np.sign(st) * np.abs(st) ** (2.0 / p_exp)
    for k in range(n_rings):
        cx = 0.5 * (fx0[k] + fx1[k]); rx = 0.5 * (fx1[k] - fx0[k])
        cy = 0.5 * (sy0[k] + sy1[k]); ry = 0.5 * (sy1[k] - sy0[k])
        cr[k, :, 0] = cx + rx * cx_
        cr[k, :, 1] = cy + ry * sy_
        cr[k, :, 2] = zf[k]
        uv_ring[k, :, 0] = np.arange(seg) / seg
        uv_ring[k, :, 1] = zf[k] / height

    top_c = np.array([0.5 * (fx0[-1] + fx1[-1]), 0.5 * (sy0[-1] + sy1[-1]), height])
    bot_c = np.array([0.5 * (fx0[0] + fx1[0]), 0.5 * (sy0[0] + sy1[0]), 0.0])
    V = np.vstack([cr.reshape(-1, 3), bot_c[None, :], top_c[None, :]])
    UV = np.vstack([uv_ring.reshape(-1, 2), [[0.5, 0.0]], [[0.5, 1.0]]])
    nverts = n_rings * seg
    ib, it = nverts, nverts + 1

    faces = []
    for k in range(n_rings - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            a, b = k * seg + j, k * seg + j2
            c, d = (k + 1) * seg + j2, (k + 1) * seg + j
            faces.append((a, b, c))
            faces.append((a, c, d))
    for j in range(seg):
        j2 = (j + 1) % seg
        faces.append((ib, j2, j))
        faces.append((it, (n_rings - 1) * seg + j, (n_rings - 1) * seg + j2))
    F = np.array(faces, dtype=np.int32)

    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    cen = V.mean(axis=0)
    if (fn * (V[F[:, 0]] - cen)).sum() < 0:
        F = F[:, ::-1].copy()
    return V.astype(np.float32), F, UV.astype(np.float32)


# --------------------------------------------------------------------------- relief (single view)
def relief_mesh(front: dict, height: float, nz: int, inflate: float):
    """Single image -> clean two-sheet relief mesh with the photo projected on it:
    front sheet y=-thickness, back sheet y=+thickness, walls on the silhouette boundary;
    thickness comes from the distance transform of the front silhouette (rounded volume).
    Returns (V, F, UV, albedo_rgb)."""
    ph, pw = front["mask"].shape
    s = height / front["H"]
    # keep cells <= ~3 source pixels tall, capped by --nz (default 224)
    nz = max(48, min(nz, int(round(front["H"] / 3.0))))
    nx = max(8, int(round(front["W"] / front["H"] * nz)))
    cols = np.linspace(front["x0"], front["x1"], nx)
    rows = np.linspace(front["y1"], front["y0"], nz)          # bottom -> top
    dcol = cols[1] - cols[0]; drow = rows[1] - rows[0]
    xw = (cols - front["cx"]) * s
    zw = (front["y1"] - rows) * s
    # sample mask at grid vertices
    cc = np.broadcast_to(cols[None, :], (nz, nx)); rr = np.broadcast_to(rows[:, None], (nz, nx))
    mg = mask_at(front["mask"], cc, rr)
    edt = ndimage.distance_transform_edt(front["mask"])
    # smooth the distance field so the inflated surface has no roof-ridge facets
    edt = ndimage.gaussian_filter(edt, sigma=max(2.0, 0.045 * min(nx, nz)))
    ci = np.clip(np.rint(cc).astype(int), 0, pw - 1); ri = np.clip(np.rint(rr).astype(int), 0, ph - 1)
    thick = edt[ri, ci] * s * inflate + 0.008 * height
    thick = np.where(mg, thick, 0.0)
    # cells fully inside the mask
    cell_in = mg[:-1, :-1] & mg[1:, :-1] & mg[:-1, 1:] & mg[1:, 1:]
    # vertices: front sheet (nx*nz) then back sheet
    Xg = np.broadcast_to(xw[None, :], (nz, nx)); Zg = np.broadcast_to(zw[:, None], (nz, nx))
    Vf = np.stack([Xg, -thick, Zg], axis=-1).reshape(-1, 3)
    Vb = np.stack([Xg, thick, Zg], axis=-1).reshape(-1, 3)
    V = np.vstack([Vf, Vb]).astype(np.float32)
    # planar UV from the panel pixels (u right, v up)
    U = (np.broadcast_to(cols[None, :], (nz, nx)) + 0.5) / pw
    Vv = 1.0 - (np.broadcast_to(rows[:, None], (nz, nx)) + 0.5) / ph
    UVone = np.stack([U, Vv], axis=-1).reshape(-1, 2)
    UV = np.vstack([UVone, UVone]).astype(np.float32)
    n = nx * nz

    def vid(k, i, j):  # k sheet (0 front, 1 back), i column, j row (0 bottom)
        return k * n + j * nx + i

    faces = []
    jj, ii = np.nonzero(cell_in)
    for j, i in zip(jj.tolist(), ii.tolist()):
        # front sheet (faces -Y), back sheet (faces +Y)
        faces.append((vid(0, i, j), vid(0, i + 1, j), vid(0, i + 1, j + 1)))
        faces.append((vid(0, i, j), vid(0, i + 1, j + 1), vid(0, i, j + 1)))
        faces.append((vid(1, i, j), vid(1, i + 1, j + 1), vid(1, i + 1, j)))
        faces.append((vid(1, i, j), vid(1, i, j + 1), vid(1, i + 1, j + 1)))
    # walls around the boundary of the inside cells
    for j, i in zip(jj.tolist(), ii.tolist()):
        def wall(va0, va1, vb0, vb1):
            faces.append((va0, va1, vb1)); faces.append((va0, vb1, vb0))
        if i == 0 or not cell_in[j, i - 1]:
            wall(vid(0, i, j), vid(0, i, j + 1), vid(1, i, j), vid(1, i, j + 1))
        if i == nx - 2 or not cell_in[j, i + 1]:
            wall(vid(0, i + 1, j + 1), vid(0, i + 1, j), vid(1, i + 1, j + 1), vid(1, i + 1, j))
        if j == 0 or not cell_in[j - 1, i]:
            wall(vid(0, i + 1, j), vid(0, i, j), vid(1, i + 1, j), vid(1, i, j))
        if j == nz - 2 or not cell_in[j + 1, i]:
            wall(vid(0, i, j + 1), vid(0, i + 1, j + 1), vid(1, i, j + 1), vid(1, i + 1, j + 1))
    F = np.array(faces, dtype=np.int32)
    # albedo: panel photo, background painted with the nearest subject pixel
    bg = ~front["mask"]
    if bg.any() and front["mask"].any():
        ind = ndimage.distance_transform_edt(bg, return_distances=False, return_indices=True)
        albedo = front["rgb"][ind[0], ind[1]]
    else:
        albedo = front["rgb"]
    return V, F, UV, np.clip(albedo, 0.0, 1.0).astype(np.float32)


def inflated_relief(front: dict, height: float, nz: int, inflate: float):
    """Single image -> rounded relief: front mask extruded with thickness = distance-to-edge."""
    s = height / front["H"]
    fx0 = (front["x0"] - front["cx"]) * s
    fx1 = (front["x1"] + 1 - front["cx"]) * s
    halfx = max(abs(fx0), abs(fx1)) * 1.06
    step = height / nz
    nx = max(6, int(np.ceil(2 * halfx / step)))
    xs = (np.arange(nx) + 0.5) * step - halfx
    zs = (np.arange(nz) + 0.5) * step
    fcols = front["cx"] + xs[:, None] / s
    frows = front["y1"] - zs[None, :] / s
    in_front = mask_at(front["mask"], np.broadcast_to(fcols, (nx, nz)), np.broadcast_to(frows, (nx, nz)))
    edt = ndimage.distance_transform_edt(in_front) * s
    thick = edt * inflate + 0.012 * height
    depth_half = float(thick.max()) * 1.08 + step
    ny = max(6, int(np.ceil(2 * depth_half / step)))
    ys = (np.arange(ny) + 0.5) * step - depth_half
    occ = in_front[:, None, :] & (np.abs(ys)[None, :, None] < thick[:, None, :])
    occ = np.pad(occ, 1, mode="constant", constant_values=False)
    origin = np.array([-halfx - 1.5 * step, -depth_half - 1.5 * step, -0.5 * step], dtype=np.float32)
    return occ, origin, step


TETS = [(0, 4, 6, 7), (0, 4, 5, 7), (0, 2, 6, 7), (0, 2, 3, 7), (0, 1, 5, 7), (0, 1, 3, 7)]
CPOS = np.array([[(c >> 2) & 1, (c >> 1) & 1, c & 1] for c in range(8)], dtype=np.float32)


def surface_marching_tets(occ: np.ndarray, origin: np.ndarray, step: float):
    nx, ny, nz = occ.shape
    C = np.empty((nx - 1, ny - 1, nz - 1, 8), dtype=bool)
    for c in range(8):
        dx = (c >> 2) & 1; dy = (c >> 1) & 1; dz = c & 1
        C[..., c] = occ[dx:dx + nx - 1, dy:dy + ny - 1, dz:dz + nz - 1]
    ii, jj, kk = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1), np.arange(nz - 1), indexing="ij")
    base = np.stack([ii, jj, kk], axis=-1).astype(np.float32)
    tri_idx = []
    for tet in TETS:
        tet_arr = np.array(tet)
        vals = C[..., tet_arr]
        cnt = vals.sum(axis=-1)
        active = (cnt == 1) | (cnt == 3)
        if not active.any():
            continue
        v = vals[active]
        b = base[active]
        lone = np.where(v.sum(axis=1) == 1, v.argmax(axis=1), v.argmin(axis=1))
        po = b + CPOS[tet_arr[lone]]
        pts = np.zeros((len(v), 3, 3), dtype=np.float32)
        for l in range(4):
            m = lone == l
            if not m.any():
                continue
            others = [tet_arr[t] for t in range(4) if t != l]
            for e, oc in enumerate(others):
                pts[m, e] = 0.5 * (po[m] + b[m] + CPOS[oc])
        tri_idx.append(pts)
    if not tri_idx:
        raise SystemExit("reconstruct: no surface (image mask may be empty)")
    P = np.concatenate(tri_idx, axis=0).reshape(-1, 3)
    key = np.round(P * 1000.0).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    Vg = P[first]
    F = inv.reshape(-1, 3).astype(np.int32)
    V = origin[None, :] + Vg * step
    return V.astype(np.float32), F


def smooth_mesh(V: np.ndarray, F: np.ndarray, iters: int, lam: float = 0.5) -> np.ndarray:
    if iters <= 0:
        return V
    n = len(V)
    a = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
    b = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
    for _ in range(iters):
        acc = np.zeros_like(V)
        cnt = np.zeros(n, dtype=np.float32)
        np.add.at(acc, a, V[b]); np.add.at(acc, b, V[a])
        np.add.at(cnt, a, 1.0); np.add.at(cnt, b, 1.0)
        V = (1.0 - lam) * V + lam * (acc / np.maximum(cnt, 1.0)[:, None])
    return V.astype(np.float32)


def normals(V: np.ndarray, F: np.ndarray) -> np.ndarray:
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(F.shape[1]):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(ln, 1e-12)


def texture(V: np.ndarray, N: np.ndarray, panels: list[dict], fi: int, sides: list[int], height: float,
            return_valid: bool = False):
    n = len(V)
    x, y, z = V[:, 0], V[:, 1], V[:, 2]

    fp = panels[fi]; sf = height / fp["H"]
    # hard view selection: (camera direction, panel, y mapping sign, scale, front-priority bonus).
    # The bonus keeps the front photo on the whole face; profiles take over on the sides/back.
    views = [((0.0, -1.0, 0.0), fp, None, sf, 0.75)]
    side_views = []
    for si in sides:
        p = panels[si]; sp = height / p["H"]; ysign = facing_sign(p)
        side_views.append(((ysign, 0.0, 0.0), p, ysign, sp, 0.0))  # faces left (+1) => camera on +X
    if len(side_views) == 1:
        (cd, p, ysign, sp, _b) = side_views[0]
        views.append(((1.0, 0.0, 0.0), p, ysign, sp, 0.0))
        # the unseen side is the mirror image across the middle, so front stays front: the same mapping (the
        # flipped sign put his ear, mark or pocket as far in front of centre as it should be behind)
        views.append(((-1.0, 0.0, 0.0), p, ysign, sp, 0.0))
    else:
        views.extend(side_views[:2])

    base = fp["rgb"][fp["mask"]].mean(axis=0)
    best_score = np.full(n, -9.0)
    colors = np.tile(base[None, :], (n, 1))
    valid_any = np.zeros(n, dtype=bool)
    for cam_dir, p, ysign, sp, bonus in views:
        d = N @ np.array(cam_dir, dtype=np.float32) + bonus
        cols = p["cx"] + (x / sp if ysign is None else (y * ysign) / sp)
        rows = p["y1"] - z / sp
        inside = mask_at(p["mask"], cols, rows)
        better = inside & (~valid_any | (d > best_score))
        if better.any():
            colors[better] = sample_rgb(p["rgb"], cols[better], rows[better])
            best_score[better] = d[better]
            valid_any |= better
    if not valid_any.all() and valid_any.any():
        # outside every photo: borrow from nearest coloured vertex
        from scipy.spatial import cKDTree
        miss = ~valid_any
        tree = cKDTree(V[valid_any])
        _, idx = tree.query(V[miss])
        colors[miss] = colors[valid_any][idx]
    colors = np.clip(colors, 0.0, 1.0).astype(np.float32)
    return (colors, valid_any) if return_valid else colors


def bake_atlas(front_rows, side_rows, side_sign, height, panels, fi, sides, seg: int, p_exp: float,
               tu: int = 1024, tv: int = 512):
    """Bake a sharp u-v photo atlas for the loft: u = around (same angle as loft_mesh, seam at back),
    v = z/height. Each texel gets the colour of the photo view facing its surface normal."""
    u = (np.arange(tu) + 0.5) / tu
    v = (np.arange(tv) + 0.5) / tv
    zq = v * height
    fx0, fx1 = _extent_at(front_rows, height, zq, top_taper=True)
    srows = []
    for r in side_rows:
        a, b = r["x0"] * side_sign, r["x1"] * side_sign
        srows.append({"z": r["z"], "x0": min(a, b), "x1": max(a, b)})
    sy0, sy1 = _extent_at(srows, height, zq, top_taper=True)
    cx = 0.5 * (fx0 + fx1); rx = 0.5 * (fx1 - fx0)
    cy = 0.5 * (sy0 + sy1); ry = 0.5 * (sy1 - sy0)

    t = 2.0 * np.pi * u + np.pi / 2.0
    ct, st = np.cos(t), np.sin(t)
    sx = np.sign(ct) * np.abs(ct) ** (2.0 / p_exp)
    sy = np.sign(st) * np.abs(st) ** (2.0 / p_exp)
    # positions (tu, tv)
    X = cx[None, :] + rx[None, :] * sx[:, None]
    Y = cy[None, :] + ry[None, :] * sy[:, None]
    Z = np.broadcast_to(zq[None, :], (tu, tv))
    # XY normals of the superellipse
    ex = 2.0 - 2.0 / p_exp
    nx = np.sign(ct)[:, None] * np.abs(ct)[:, None] ** ex / np.maximum(rx[None, :], 1e-6)
    ny = np.sign(st)[:, None] * np.abs(st)[:, None] ** ex / np.maximum(ry[None, :], 1e-6)
    ln = np.sqrt(nx * nx + ny * ny) + 1e-12
    nx /= ln; ny /= ln
    V = np.stack([X, Y, Z], axis=-1).reshape(-1, 3).astype(np.float32)
    N = np.stack([nx, ny, np.zeros_like(nx)], axis=-1).reshape(-1, 3).astype(np.float32)
    cols, valid = texture(V, N, panels, fi, sides, height, return_valid=True)
    atlas = cols.reshape(tu, tv, 3).transpose(1, 0, 2)   # rows = v (bottom->top), cols = u
    val = valid.reshape(tu, tv).T
    if not val.all() and val.any():
        # fill holes from the nearest valid texel
        ind = ndimage.distance_transform_edt(~val, return_distances=False, return_indices=True)
        atlas = atlas[ind[0], ind[1]]
    return np.clip(atlas, 0.0, 1.0).astype(np.float32)


def reconstruct(analysis_dir: Path, out_dir: Path, height: float, nz: int, smooth: int, inflate: float,
                name: str | None = None, mode: str = "auto", rings: int = 64, seg: int = 48,
                p_exp: float = 2.0) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    a = json.loads((analysis_dir / "analysis.json").read_text(encoding="utf-8"))
    vdir = analysis_dir / "views"
    nviews = int(a["sheet_views"])
    fi = int(a["front_panel"]) - 1
    panels = [load_panel(vdir / f"view_{i + 1}.png") for i in range(nviews)]
    sides = [i for i in range(nviews) if i != fi]
    if len(sides) > 2:
        sides = [sides[0], sides[-1]]
    name = name or a.get("name", "model")

    use_loft = (mode == "loft") or (mode == "auto" and bool(sides) and a.get("side"))
    UV = None
    atlas = None
    if use_loft:
        side = a.get("side") or {}
        srows = side.get("profile") or []
        if not srows:
            raise SystemExit("reconstruct: --mode loft needs a side profile (multi-view sheet)")
        sp_idx = int(side.get("panel", sides[0] + 1)) - 1
        if sp_idx not in sides:
            sp_idx = sides[0]
        ysign = facing_sign(panels[sp_idx])
        V, F, UV = loft_mesh(a["profile"], srows, ysign, height, n_rings=rings, seg=seg, p_exp=p_exp)
        if smooth > 0:
            V = smooth_mesh(V, F, smooth)
            # keep bottom flat at z=0 and top apex at z=height after smoothing
            V[:, 2] = np.clip(V[:, 2], 0.0, height)
        # bake the photo atlas from the unsmoothed ring functions (UVs still line up)
        atlas = bake_atlas(a["profile"], srows, ysign, height, panels, fi, sides, seg, p_exp)
        Image.fromarray((np.flipud(np.clip(atlas, 0, 1) * 255).astype(np.uint8)), "RGB").save(out_dir / "albedo.png")
        method = "profile_loft"
    else:
        V, F, UV, albedo = relief_mesh(panels[fi], height, nz, inflate)
        Image.fromarray((np.clip(albedo, 0, 1) * 255).astype(np.uint8), "RGB").save(out_dir / "albedo.png")
        method = "inflated_relief"

    N = normals(V, F)
    C = texture(V, N, panels, fi, sides, height)

    mesh_data = dict(verts=V, faces=F, colors=C, normals=N)
    if UV is not None:
        mesh_data["uv"] = UV
    np.savez_compressed(out_dir / "mesh.npz", **mesh_data)
    meta = {
        "source": a.get("image"), "name": name, "views": nviews, "front_panel": fi + 1,
        "side_panels": [s + 1 for s in sides], "method": method,
        "textured_atlas": atlas is not None,
        "verts": int(len(V)), "tris": int(len(F)), "smooth_iters": smooth,
        "bbox_min": [round(float(v), 4) for v in V.min(axis=0)],
        "bbox_max": [round(float(v), 4) for v in V.max(axis=0)],
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    spec = {"name": name + "_recon", "height": height, "auto_normalize": True,
            "mesh_file": "mesh.npz", "materials": {}, "parts": []}
    if atlas is not None:
        spec["texture"] = "albedo.png"
    (out_dir / "spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    print(f"RECONSTRUCT {name}: {method} views={nviews} front={fi + 1} sides={meta['side_panels']} "
          f"-> {len(V)} verts / {len(F)} tris")
    print(f"out: {out_dir / 'mesh.npz'} + spec.json + meta.json")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("analysis", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--height", type=float, default=1.0)
    ap.add_argument("--mode", choices=["auto", "loft", "relief"], default="auto",
                    help="auto: loft when the sheet has a profile view, else inflated relief")
    ap.add_argument("--nz", type=int, default=224, help="relief grid rows along height, upper cap (default 224)")
    ap.add_argument("--rings", type=int, default=64, help="loft rings (default 64)")
    ap.add_argument("--seg", type=int, default=48, help="loft ring segments (default 48)")
    ap.add_argument("--p_exp", type=float, default=2.0, help="loft cross-section superellipse exponent (2=ellipse)")
    ap.add_argument("--smooth", type=int, default=2, help="Laplacian smoothing passes (default 2; 0 for loft keeps exact silhouette)")
    ap.add_argument("--inflate", type=float, default=1.2, help="single-view thickness factor (multiples of edge distance)")
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    reconstruct(a.analysis, a.out, a.height, a.nz, a.smooth, a.inflate, a.name, a.mode, a.rings, a.seg, a.p_exp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
