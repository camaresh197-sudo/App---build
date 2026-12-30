"""Stage 1: Sheet parser, spike-safe cutout, panel detector, and view calibrator.

Handles:
- Flat and gradient backgrounds (auto-detected per image or per panel).
- Spike-safe annotation stripping: removes thin guide lines, arrows, box borders,
  and text labels without eroding attached hair spikes, ears, or fur tips.
- Automatic turnaround row extraction on complex concept sheets (filters out
  bordered inset boxes and smaller callout drawings), with optional --panels override.
- Automatic view-role classification (front, back, side_r [facing left],
  side_l [facing right], three_quarter_r, three_quarter_l) and vertical alignment.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.cluster.vq import kmeans2

MAX_DIM = 1400


@dataclass
class ViewPanel:
    role: str                       # front | back | side_r | side_l | three_quarter_r | three_quarter_l
    azimuth_deg: float              # 0=front(-Y), +90=side_r(+X cam, faces left), -90=side_l(-X cam, faces right), 180=back(+Y)
    rgb: np.ndarray                 # (H, W, 3) float32 in [0, 1]
    mask: np.ndarray                # (H, W) bool tight-cropped subject silhouette
    rgb_padded: np.ndarray          # (H, W, 3) float32 with foreground diffused over bg (kills border halos)
    bbox_px: tuple[int, int, int, int]  # (x0, y0, x1, y1) in working image pixels
    width_model: float              # width in model units when height = target_height
    height_model: float             # height in model units (typically target_height)
    sym_score: float = 0.0
    is_hero: bool = False
    meta: dict = field(default_factory=dict)


ROLE_AZIMUTH = {
    "front": 0.0,
    "back": 180.0,
    "side_r": 90.0,          # camera at +X looking -X; subject nose faces LEFT (-Y)
    "side_l": -90.0,         # camera at -X looking +X; subject nose faces RIGHT (-Y)
    "three_quarter_r": 38.0, # camera at +X,-Y; subject turned slightly left
    "three_quarter_l": -38.0,
}


def load_image(path: Path, max_dim: int = MAX_DIM) -> tuple[np.ndarray, np.ndarray | None, float]:
    """Load RGB float32 [0,1], optional alpha float32 [0,1], and scale factor applied."""
    im = Image.open(path).convert("RGBA")
    w0, h0 = im.size
    scale = 1.0
    if max(w0, h0) > max_dim:
        scale = max_dim / float(max(w0, h0))
        im = im.resize((max(1, round(w0 * scale)), max(1, round(h0 * scale))), Image.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3] if (arr[:, :, 3] < 0.99).any() else None
    return rgb, alpha, scale


def _poly_bg_flood(rgb: np.ndarray, tol: float) -> np.ndarray:
    """Fit a smooth 2D quadratic RGB surface to image border pixels (handles flat AND gradient backdrops)."""
    h, w = rgb.shape[:2]
    # Collect border coordinates (normalized to [-1, 1]) and RGB values
    xs_top = np.linspace(-1.0, 1.0, w, dtype=np.float32)
    ys_side = np.linspace(-1.0, 1.0, h, dtype=np.float32)
    bx = np.concatenate([xs_top, xs_top, np.full(h, -1.0, np.float32), np.full(h, 1.0, np.float32)])
    by = np.concatenate([np.full(w, -1.0, np.float32), np.full(w, 1.0, np.float32), ys_side, ys_side])
    bc = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], axis=0).astype(np.float32)

    if len(bx) > 3000:
        idx = np.linspace(0, len(bx) - 1, 3000, dtype=int)
        bx, by, bc = bx[idx], by[idx], bc[idx]

    def design(x, y):
        return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=1)

    A = design(bx, by)
    # 2-pass robust least squares (rejects border pixels where subject touches the image edge, e.g. shoulders)
    coef, _, _, _ = np.linalg.lstsq(A, bc, rcond=None)
    res = np.linalg.norm(A @ coef - bc, axis=1)
    inliers = res <= max(tol * 1.1, float(np.percentile(res, 75)))
    if inliers.sum() >= 12:
        coef, _, _, _ = np.linalg.lstsq(A[inliers], bc[inliers], rcond=None)
        res_in = np.linalg.norm(A[inliers] @ coef - bc[inliers], axis=1)
        if float(res_in.mean()) > 0.08:
            # Border is too noisy / non-smooth for a polynomial backdrop
            return np.zeros((h, w), dtype=bool)

    # Evaluate background surface chunk-by-chunk (low RAM)
    gx = np.linspace(-1.0, 1.0, w, dtype=np.float32)
    gy = np.linspace(-1.0, 1.0, h, dtype=np.float32)
    cand = np.zeros((h, w), dtype=bool)
    coef = coef.astype(np.float32)
    for y0 in range(0, h, 128):
        y1 = min(h, y0 + 128)
        yy, xx = np.meshgrid(gy[y0:y1], gx, indexing="ij")
        bg_est = (
            coef[0]
            + xx[:, :, None] * coef[1]
            + yy[:, :, None] * coef[2]
            + (xx * xx)[:, :, None] * coef[3]
            + (xx * yy)[:, :, None] * coef[4]
            + (yy * yy)[:, :, None] * coef[5]
        )
        diff = rgb[y0:y1] - bg_est
        d = np.sqrt((diff * diff).sum(axis=2))
        cand[y0:y1] = d < tol

    lab, n = ndimage.label(cand)
    if n == 0:
        return np.zeros((h, w), dtype=bool)
    el = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    el = el[el > 0]
    return np.isin(lab, el)


def _vgrad_bg_flood(rgb: np.ndarray, tol: float) -> np.ndarray:
    """Fit a smooth 1D vertical background gradient bg(y) from left/right border columns.

    Studio concept sheets (like cat_ref_sheet.jpg) often have a top-to-bottom gray gradient
    with diagram boxes on one side; taking the row-wise median of the outer left/right border
    strips recovers the exact vertical backdrop cleanly without being skewed by inset panels.
    """
    h, w = rgb.shape[:2]
    strip = max(3, min(12, w // 40))
    # Sample left and right border strips per row and take median RGB per row
    border_rows = np.concatenate([rgb[:, :strip, :], rgb[:, w - strip:, :]], axis=1)  # (h, 2*strip, 3)
    row_med = np.median(border_rows, axis=1).astype(np.float32)  # (h, 3)
    # Smooth vertically with robust median + Gaussian filter to ignore any subject touching a side edge
    row_bg = np.stack(
        [ndimage.gaussian_filter1d(ndimage.median_filter(row_med[:, c], size=max(9, (h // 20) | 1)), sigma=max(4.0, h * 0.02))
         for c in range(3)],
        axis=1,
    )
    diff = rgb - row_bg[:, None, :]
    d = np.sqrt((diff * diff).sum(axis=2))
    cand = d < tol
    lab, n = ndimage.label(cand)
    if n == 0:
        return np.zeros((h, w), dtype=bool)
    el = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    el = el[el > 0]
    return np.isin(lab, el)


def _border_bg_flood(rgb: np.ndarray, tol: float, k: int = 4) -> np.ndarray:
    """Flood-fill background connected to the border matching border k-means colours."""
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], axis=0).astype(np.float64)
    if len(border) > 4000:
        idx = np.linspace(0, len(border) - 1, 4000, dtype=int)
        border = border[idx]
    k_eff = min(k, max(1, len(np.unique(border.round(2), axis=0))))
    cent, _ = kmeans2(border, k_eff, minit="++", seed=1)
    cent = cent.astype(np.float32)

    cand = np.zeros((h, w), dtype=bool)
    for y0 in range(0, h, 128):
        chunk = rgb[y0:y0 + 128]
        d = np.full(chunk.shape[:2], 9.0, dtype=np.float32)
        for c in cent:
            diff = chunk - c
            d = np.minimum(d, np.sqrt((diff * diff).sum(axis=2)))
        cand[y0:y0 + 128] = d < tol

    lab, n = ndimage.label(cand)
    if n == 0:
        return np.zeros((h, w), dtype=bool)
    el = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    el = el[el > 0]
    return np.isin(lab, el)


def _gradient_bg_flood(rgb: np.ndarray, grad: float) -> np.ndarray:
    """Fallback for smooth gradient studio backgrounds (low-gradient border flood)."""
    h, w = rgb.shape[:2]
    sm = ndimage.gaussian_filter(rgb, sigma=(1.0, 1.0, 0.0))
    gy = np.zeros_like(sm)
    gx = np.zeros_like(sm)
    gy[1:-1] = (sm[2:] - sm[:-2]) * 0.5
    gx[:, 1:-1] = (sm[:, 2:] - sm[:, :-2]) * 0.5
    mag = np.sqrt((gx * gx + gy * gy).sum(axis=2))
    edge = mag > grad
    lab, n = ndimage.label(~edge)
    if n == 0:
        return np.zeros((h, w), dtype=bool)
    el = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    el = el[el > 0]
    is_bg = np.zeros(n + 1, dtype=bool)
    is_bg[el] = True
    if edge.any():
        _, (iy, ix) = ndimage.distance_transform_edt(edge, return_distances=True, return_indices=True)
        return is_bg[lab[iy, ix]]
    return is_bg[lab]


def _strip_thin_guides(fg: np.ndarray) -> np.ndarray:
    """Remove thin horizontal/vertical guide lines, label pills, & text WITHOUT eroding hair spikes."""
    h, w = fg.shape
    if h > 5:
        vcount = ndimage.uniform_filter(fg.astype(np.float32), size=(5, 1)) * 5.0
        thin_h = fg & (vcount <= 2.2)
        hlen = ndimage.binary_opening(thin_h, structure=np.ones((1, 29), dtype=bool))
        if hlen.any():
            cut_h = ndimage.binary_dilation(hlen, structure=np.ones((3, 5), dtype=bool)) & thin_h
            fg = fg & ~cut_h

    if w > 5:
        hcount = ndimage.uniform_filter(fg.astype(np.float32), size=(1, 5)) * 5.0
        thin_v = fg & (hcount <= 2.2)
        vlen = ndimage.binary_opening(thin_v, structure=np.ones((29, 1), dtype=bool))
        if vlen.any():
            cut_v = ndimage.binary_dilation(vlen, structure=np.ones((5, 3), dtype=bool)) & thin_v
            fg = fg & ~cut_v

    lab, n = ndimage.label(fg)
    if n > 1:
        sizes = ndimage.sum(fg, lab, index=np.arange(1, n + 1))
        core = ndimage.binary_opening(fg, structure=np.ones((4, 4), dtype=bool))
        core_area = ndimage.sum(core, lab, index=np.arange(1, n + 1))
        slices = ndimage.find_objects(lab)
        max_sz = float(sizes.max())
        keep = []
        for idx in range(n):
            sz = float(sizes[idx])
            ca = float(core_area[idx])
            sl = slices[idx]
            if sl is None:
                continue
            bh = sl[0].stop - sl[0].start
            bw = sl[1].stop - sl[1].start
            rect_fill = sz / float(max(1, bh * bw))
            # Drop rectangular UI label pills (e.g. 'STANDING — SIDE PROFILE', 'FRONT VIEW')
            if bh <= max(36, int(h * 0.06)) and bw >= 1.9 * bh and rect_fill > 0.72:
                continue
            if sz >= max(120.0, 0.008 * max_sz) and ca >= 0.20 * sz:
                keep.append(idx + 1)
        if keep:
            fg = np.isin(lab, keep)
    return fg


def cut_mask(
    rgb: np.ndarray,
    alpha: np.ndarray | None = None,
    tol: float = 0.10,
    bg_mode: str = "auto",
    grad: float = 0.045,
) -> np.ndarray:
    """Segment foreground subject(s) from background without eroding spikes or fur."""
    h, w = rgb.shape[:2]
    if bg_mode == "none":
        return (alpha > 0.5) if alpha is not None else np.ones((h, w), dtype=bool)
    if alpha is not None and (alpha < 0.1).mean() > 0.05:
        return alpha > 0.5

    # Combine flat border flood with a colour-guarded low-gradient flood so smooth studio
    # vignettes and top-to-bottom gradients (cat_ref_sheet, hero_apose_sheet) clear completely
    # without ever leaking into colourful/textured subjects.
    bg_flat = _border_bg_flood(rgb, tol) if tol > 0 else np.zeros((h, w), dtype=bool)
    bg_grad = _gradient_bg_flood(rgb, min(grad, 0.028))
    # Guard gradient flood: pixel must stay close in colour to border median (protects colored clothing)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], axis=0)
    b_med = np.median(border, axis=0).astype(np.float32)
    b_dist = np.sqrt(((rgb - b_med[None, None, :]) ** 2).sum(axis=2))
    bg_grad_safe = bg_grad & (b_dist < max(tol * 2.2, 0.22))
    # Re-flood bg_grad_safe from border so it stays connected to image border
    if bg_grad_safe.any():
        glab, gn = ndimage.label(bg_grad_safe | bg_flat)
        el = np.unique(np.concatenate([glab[0], glab[-1], glab[:, 0], glab[:, -1]]))
        el = el[el > 0]
        bg_union = np.isin(glab, el)
    else:
        bg_union = bg_flat

    if 0.05 <= bg_union.mean() <= 0.94:
        bg = bg_union
    elif 0.05 <= bg_flat.mean() <= 0.94:
        bg = bg_flat
    else:
        bg = _gradient_bg_flood(rgb, grad)

    # Clear soft neutral studio floor shadows connected to neutral backdrops (e.g. under paws/tail/shoes)
    b_sat = float(b_med.max() - b_med.min())
    b_lum = float(b_med.mean())
    b_lo = float(min(np.median(rgb[0]), np.median(rgb[-1])))
    b_hi = float(max(np.median(rgb[0]), np.median(rgb[-1])))
    if b_lum > 0.45 and b_sat < 0.07:
        px_sat = rgb.max(axis=2) - rgb.min(axis=2)
        px_lum = rgb.mean(axis=2)
        shadow_cand = bg | ((px_sat < 0.055) & (px_lum >= max(0.45, b_lo - 0.12)) & (px_lum <= b_hi + 0.04))
        slab, sn = ndimage.label(shadow_cand)
        if sn > 0:
            sel = np.unique(np.concatenate([slab[0], slab[-1], slab[:, 0], slab[:, -1]]))
            sel = sel[sel > 0]
            bg_sh = np.isin(slab, sel)
            if bg_sh.mean() <= 0.95:
                bg = bg_sh

    fg = ~bg
    fg = _cut_enclosed_bg_holes(rgb, fg, b_med, tol=tol, b_lo=b_lo, b_hi=b_hi)
    fg = _strip_thin_guides(fg)
    fg = _fill_small_holes(fg, max_hole_frac=0.004)
    return fg


def _cut_enclosed_bg_holes(
    rgb: np.ndarray,
    fg: np.ndarray,
    b_med: np.ndarray,
    tol: float,
    b_lo: float | None = None,
    b_hi: float | None = None,
) -> np.ndarray:
    """Cut out enclosed uniform background loops inside straps, handles, or between legs."""
    b_dist = np.sqrt(((rgb - b_med[None, None, :]) ** 2).sum(axis=2))
    b_sat = float(b_med.max() - b_med.min())
    px_sat = rgb.max(axis=2) - rgb.min(axis=2)
    px_lum = rgb.mean(axis=2)
    b_lum = float(b_med.mean())
    lo_l = b_lo if b_lo is not None else b_lum
    hi_l = b_hi if b_hi is not None else b_lum
    # Match border background OR soft neutral studio shadow (strictly <= backdrop max lum, never bright white eyes/logos!)
    cand = fg & (b_dist < min(tol * 0.85, 0.075))
    if b_lum > 0.45 and b_sat < 0.07:
        cand = cand | (fg & (px_sat < 0.05) & (px_lum >= max(0.48, lo_l - 0.10)) & (px_lum <= hi_l + 0.03) & (b_dist < 0.30))
    if not cand.any():
        return fg
    lab, n = ndimage.label(cand)
    if n == 0:
        return fg
    out = fg.copy()
    sizes = ndimage.sum(cand, lab, index=np.arange(1, n + 1))
    for i, sz in enumerate(sizes, start=1):
        if sz < 45:
            continue
        m = lab == i
        px = rgb[m]
        if float(px.std()) < 0.055 and float(b_dist[m].mean()) < 0.28:
            out[m] = False
    return out


def _fill_small_holes(mask: np.ndarray, max_hole_frac: float = 0.004) -> np.ndarray:
    """Fill tiny enclosed background holes inside a foreground blob without closing leg/arm gaps."""
    inv = ~mask
    lab, n = ndimage.label(inv)
    if n <= 1:
        return mask
    border_labs = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    fg_area = max(1, int(mask.sum()))
    max_hole = max(16, int(fg_area * max_hole_frac))
    out = mask.copy()
    sizes = ndimage.sum(inv, lab, index=np.arange(1, n + 1))
    for i, s in enumerate(sizes, start=1):
        if i not in border_labs and s <= max_hole:
            out[lab == i] = True
    return out


def pad_foreground_rgb(rgb: np.ndarray, mask: np.ndarray, radius_px: int = 8) -> np.ndarray:
    """Diffuse foreground RGB outward over background so silhouette sampling has zero bg halo."""
    if not mask.any():
        return rgb.copy()
    core = ndimage.binary_erosion(mask, iterations=1)
    src = core if core.any() else mask
    dist, (iy, ix) = ndimage.distance_transform_edt(~src, return_distances=True, return_indices=True)
    padded = rgb.copy()
    replace = (~src) & (dist <= radius_px)
    padded[replace] = rgb[iy[replace], ix[replace]]
    far = ~src & ~replace
    if far.any():
        padded[far] = rgb[iy[far], ix[far]]
    return padded


def parse_panels_spec(spec: str, scale: float = 1.0) -> list[tuple[str | None, tuple[int, int, int, int]]]:
    """Parse --panels '[role:]x0,y0,x1,y1;...' into (optional_role, (x0, y0, x1, y1))."""
    out = []
    for chunk in spec.replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        role = None
        if ":" in chunk:
            role_s, coords_s = chunk.split(":", 1)
            role = role_s.strip().lower()
        else:
            coords_s = chunk
        parts = [p.strip() for p in coords_s.replace(" ", ",").split(",") if p.strip()]
        if len(parts) != 4:
            raise SystemExit(f"views: bad panel box '{chunk}' (expected [role:]x0,y0,x1,y1)")
        x0, y0, x1, y1 = (int(round(float(v) * scale)) for v in parts)
        out.append((role, (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))))
    if not out:
        raise SystemExit("views: --panels gave no boxes")
    return out


def _box_cutout(
    rgb: np.ndarray,
    alpha: np.ndarray | None,
    box: tuple[int, int, int, int],
    tol: float,
    bg_mode: str,
    grad: float,
) -> tuple[np.ndarray, np.ndarray, tuple[int, int, int, int]]:
    """Cut out the dominant subject inside an explicit pixel box."""
    h, w = rgb.shape[:2]
    x0 = max(0, min(w - 1, box[0]))
    y0 = max(0, min(h - 1, box[1]))
    x1 = max(x0 + 1, min(w, box[2]))
    y1 = max(y0 + 1, min(h, box[3]))
    sub_rgb = rgb[y0:y1, x0:x1]
    sub_a = alpha[y0:y1, x0:x1] if alpha is not None else None
    m = cut_mask(sub_rgb, sub_a, tol=tol, bg_mode=bg_mode, grad=grad)
    lab, n = ndimage.label(m)
    if n > 1:
        sizes = ndimage.sum(m, lab, index=np.arange(1, n + 1))
        big = float(sizes.max())
        keep = [i + 1 for i, s in enumerate(sizes) if s >= 0.08 * big]
        m = np.isin(lab, keep)
    if not m.any():
        m = np.ones(sub_rgb.shape[:2], dtype=bool)
    ys, xs = np.nonzero(m)
    tx0, tx1 = int(xs.min()), int(xs.max()) + 1
    ty0, ty1 = int(ys.min()), int(ys.max()) + 1
    return (
        sub_rgb[ty0:ty1, tx0:tx1],
        m[ty0:ty1, tx0:tx1],
        (x0 + tx0, y0 + ty0, x0 + tx1, y0 + ty1),
    )


def _detect_framed_boxes(rgb: np.ndarray) -> np.ndarray:
    """Detect rectangular framed callout/diagram panels (e.g. inset boxes on model sheets)."""
    h, w = rgb.shape[:2]
    lum = rgb.mean(axis=2)
    gy = np.abs(lum[2:, :] - lum[:-2, :])
    gx = np.abs(lum[:, 2:] - lum[:, :-2])
    eh = np.zeros((h, w), dtype=bool)
    ev = np.zeros((h, w), dtype=bool)
    # Catch even subtle thin white/dark 1px frame outlines
    eh[1:-1, :] = gy > 0.055
    ev[:, 1:-1] = gx > 0.055
    long_h = ndimage.binary_opening(eh, structure=np.ones((1, max(24, int(w * 0.14))), dtype=bool))
    long_v = ndimage.binary_opening(ev, structure=np.ones((max(24, int(h * 0.14)), 1), dtype=bool))
    if not (long_h.any() and long_v.any()):
        return np.zeros((h, w), dtype=bool)

    frame_edges = ndimage.binary_dilation(long_h | long_v, iterations=2)
    lab, n = ndimage.label(~frame_edges)
    border_labs = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    framed = np.zeros((h, w), dtype=bool)
    sizes = ndimage.sum(~frame_edges, lab, index=np.arange(1, n + 1))
    slices = ndimage.find_objects(lab)
    for i, sz in enumerate(sizes, start=1):
        if i in border_labs:
            continue
        if sz < 0.015 * h * w or sz > 0.45 * h * w:
            continue
        sl = slices[i - 1]
        if sl is None:
            continue
        bh = sl[0].stop - sl[0].start
        bw = sl[1].stop - sl[1].start
        rect_fill = float(sz) / float(max(1, bh * bw))
        if rect_fill > 0.80:
            y0 = max(0, sl[0].start - 4); y1 = min(h, sl[0].stop + 4)
            x0 = max(0, sl[1].start - 4); x1 = min(w, sl[1].stop + 4)
            framed[y0:y1, x0:x1] = True
    return framed


def _split_touching_panels(fg: np.ndarray, box: tuple[int, int, int, int]) -> list[tuple[int, int, int, int]]:
    """Split a wide horizontal blob if two turnaround views barely touch (e.g. tail tip touching next view)."""
    x0, y0, x1, y1 = box
    sub = fg[y0:y1, x0:x1]
    bh, bw = sub.shape
    if bw < int(bh * 1.45):
        return [box]
    col_fill = sub.mean(axis=0)  # fraction of height filled per column
    lo = max(1, int(bw * 0.22))
    hi = min(bw - 1, int(bw * 0.88))
    best_split = None
    best_val = 0.28
    for c in range(lo, hi):
        if col_fill[c] < best_val:
            l_peak = float(col_fill[:c].max())
            r_peak = float(col_fill[c + 1:].max())
            if col_fill[c] > 0.36 * min(l_peak, r_peak):
                continue
            l_mass = sub[:, :c].sum()
            r_mass = sub[:, c + 1:].sum()
            l_ys = np.nonzero(sub[:, :c].any(axis=1))[0]
            r_ys = np.nonzero(sub[:, c + 1:].any(axis=1))[0]
            if len(l_ys) and len(r_ys):
                lh = l_ys.max() - l_ys.min() + 1
                rh = r_ys.max() - r_ys.min() + 1
                if lh >= 0.84 * bh and rh >= 0.84 * bh and min(l_mass, r_mass) >= 0.16 * sub.sum():
                    best_val = float(col_fill[c])
                    best_split = c
    if best_split is None:
        return [box]
    left_box = (x0, y0, x0 + best_split, y1)
    right_box = (x0 + best_split + 1, y0, x1, y1)
    return _split_touching_panels(fg, left_box) + _split_touching_panels(fg, right_box)


def _auto_detect_boxes(rgb: np.ndarray, fg: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Automatically detect turnaround view boxes on single-image or multi-view sheets."""
    h, w = fg.shape
    framed = _detect_framed_boxes(rgb)
    work = fg & ~framed
    if work.sum() < 0.05 * fg.sum():
        work = fg

    merged = ndimage.binary_closing(work, structure=np.ones((5, 5), dtype=bool))
    lab, n = ndimage.label(merged)
    if n == 0:
        return [(0, 0, w, h)]

    comps = []
    for k in range(1, n + 1):
        cm = (lab == k) & work
        area = int(cm.sum())
        if area < 400:
            continue
        ys, xs = np.nonzero(cm)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        for bx0, by0, bx1, by1 in _split_touching_panels(work, (x0, y0, x1, y1)):
            sub_m = cm[by0:by1, bx0:bx1]
            sa = int(sub_m.sum())
            if sa < 400:
                continue
            sys_, sxs_ = np.nonzero(sub_m)
            tx0, tx1 = bx0 + int(sxs_.min()), bx0 + int(sxs_.max()) + 1
            ty0, ty1 = by0 + int(sys_.min()), by0 + int(sys_.max()) + 1
            comps.append({"x0": tx0, "y0": ty0, "x1": tx1, "y1": ty1, "h": ty1 - ty0, "w": tx1 - tx0, "area": sa})

    if not comps:
        return [(0, 0, w, h)]
    if len(comps) == 1:
        c = comps[0]
        return [(c["x0"], c["y0"], c["x1"], c["y1"])]

    by_area = sorted(comps, key=lambda c: -c["area"])
    big = by_area[0]
    if len(by_area) >= 2 and big["area"] >= 3.0 * by_area[1]["area"] and big["h"] >= 1.5 * by_area[1]["h"]:
        return [(big["x0"], big["y0"], big["x1"], big["y1"])]

    best_row = []
    best_score = -1.0
    for anchor in comps:
        row = []
        for c in comps:
            same_h = 0.68 * anchor["h"] <= c["h"] <= 1.32 * anchor["h"]
            y_overlap = min(c["y1"], anchor["y1"]) - max(c["y0"], anchor["y0"])
            aligned = y_overlap >= 0.60 * min(c["h"], anchor["h"])
            if same_h and aligned and c["area"] >= 0.10 * anchor["area"]:
                row.append(c)
        score = float(sum(c["area"] for c in row)) * (1.0 + 0.35 * (len(row) - 1))
        if score > best_score:
            best_score = score
            best_row = row

    if not best_row:
        best_row = [big]
    best_row.sort(key=lambda c: c["x0"])
    return [(c["x0"], c["y0"], c["x1"], c["y1"]) for c in best_row]


def _symmetry_score(mask: np.ndarray) -> float:
    """Horizontal mirror IoU of a tight-cropped silhouette mask (high for front/back, lower for profile)."""
    flipped = mask[:, ::-1]
    inter = (mask & flipped).sum()
    union = (mask | flipped).sum()
    return float(inter) / float(max(1, union))


def _mirror_pair_iou(m1: np.ndarray, m2: np.ndarray) -> float:
    """IoU between mask m1 and horizontally-flipped m2 resized to m1's shape."""
    if m1.shape != m2.shape:
        im2 = Image.fromarray((m2.astype(np.uint8) * 255)).resize((m1.shape[1], m1.shape[0]), Image.NEAREST)
        m2r = np.asarray(im2) > 127
    else:
        m2r = m2
    f2 = m2r[:, ::-1]
    return float((m1 & f2).sum()) / float(max(1, (m1 | f2).sum()))


def _facing_direction(mask: np.ndarray, rgb: np.ndarray) -> str:
    """Determine whether a side profile faces LEFT ('side_r', +X cam) or RIGHT ('side_l', -X cam)."""
    h, w = mask.shape
    top = mask[:max(1, int(h * 0.35)), :]
    bot = mask[int(h * 0.35):, :]
    if top.any() and bot.any():
        _, top_xs = np.nonzero(top)
        _, bot_xs = np.nonzero(bot)
        top_cx = float(top_xs.mean()) / max(1, w - 1)
        bot_cx = float(bot_xs.mean()) / max(1, w - 1)
        if abs(top_cx - bot_cx) > 0.10:
            return "side_r" if top_cx < bot_cx else "side_l"

    left_edge = np.full(h, np.nan)
    right_edge = np.full(h, np.nan)
    for r in range(int(h * 0.25), int(h * 0.85)):
        cols = np.nonzero(mask[r])[0]
        if len(cols):
            left_edge[r] = cols[0]
            right_edge[r] = cols[-1]
    valid = ~np.isnan(left_edge)
    if valid.sum() > 10:
        l_var = float(np.abs(np.diff(left_edge[valid])).sum())
        r_var = float(np.abs(np.diff(right_edge[valid])).sum())
        if abs(l_var - r_var) > 0.08 * max(l_var, r_var, 1.0):
            return "side_r" if l_var > r_var else "side_l"

    gray = rgb.mean(axis=2)
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    mid = w // 2
    l_detail = float(gx[:, :mid][mask[:, :mid]].mean()) if mask[:, :mid].any() else 0.0
    r_detail = float(gx[:, mid:][mask[:, mid:]].mean()) if mask[:, mid:].any() else 0.0
    return "side_r" if l_detail >= r_detail else "side_l"


def _three_quarter_facing(mask: np.ndarray, rgb: np.ndarray, fallback_side: str) -> str:
    """In a 3/4 view, brighter face/skin pixels shift toward the facing direction while hair/ear sit behind."""
    h, w = mask.shape
    roi_m = mask[int(h * 0.25):int(h * 0.72), :]
    roi_l = rgb[int(h * 0.25):int(h * 0.72), :].mean(axis=2)
    if roi_m.sum() > 30:
        vals = roi_l[roi_m]
        hi = roi_m & (roi_l >= np.percentile(vals, 65))
        if hi.any():
            _, xs = np.nonzero(hi)
            _, all_xs = np.nonzero(roi_m)
            cx_hi = float(xs.mean())
            cx_all = float(all_xs.mean())
            if abs(cx_hi - cx_all) > 0.03 * w:
                return "three_quarter_r" if cx_hi < cx_all else "three_quarter_l"
    return "three_quarter_r" if fallback_side == "side_r" else "three_quarter_l"


def _face_feature_score(rgb: np.ndarray, mask: np.ndarray) -> float:
    """Estimate how 'front-like' vs 'back-like' a view is (eyes/face/chest contrast in upper half)."""
    h, w = mask.shape
    roi_m = mask[int(h * 0.12):int(h * 0.48), int(w * 0.22):int(w * 0.78)]
    roi_r = rgb[int(h * 0.12):int(h * 0.48), int(w * 0.22):int(w * 0.78)]
    if roi_m.sum() < 20:
        return 0.0
    cmax = roi_r.max(axis=2)
    cmin = roi_r.min(axis=2)
    sat = (cmax - cmin)[roi_m]
    lum = roi_r.mean(axis=2)[roi_m]
    # Bright/saturated eye highlights (e.g. yellow cat eyes on dark fur, white sclera) show up in 99th pct!
    eye_pop = float(np.percentile(sat, 99) * 1.6 + (np.percentile(lum, 99) - np.median(lum)) * 1.2)
    return float(sat.mean() * 0.8 + eye_pop)


def _classify_roles(raw_panels: list[tuple[str | None, np.ndarray, np.ndarray, tuple[int, int, int, int]]]) -> list[str]:
    """Assign canonical roles to panels when not explicitly labeled."""
    n = len(raw_panels)
    roles = [r for r, _, _, _ in raw_panels]
    if all(r is not None for r in roles):
        return [r for r in roles if r is not None]
    if n == 1:
        return [roles[0] or "front"]

    syms = [_symmetry_score(m) for _, _, m, _ in raw_panels]
    aspects = [m.shape[1] / float(max(1, m.shape[0])) for _, _, m, _ in raw_panels]
    fscores = [_face_feature_score(rgb, m) for _, rgb, m, _ in raw_panels]

    if n == 3 and all(r is None for r in roles):
        max_asp = max(aspects)
        min_asp = min(aspects)
        med_asp = sorted(aspects)[1]
        # Case A1 (Quadruped turnaround, e.g. cat_ref_sheet): 1 wide side profile + 2 narrower front/back views
        if max_asp > 1.45 * med_asp:
            side_i = int(np.argmax(aspects))
            others = [i for i in range(3) if i != side_i]
            s0 = fscores[others[0]] + 0.65 * syms[others[0]]
            s1 = fscores[others[1]] + 0.65 * syms[others[1]]
            front_i = others[0] if s0 >= s1 else others[1]
            back_i = others[1] if front_i == others[0] else others[0]
            out = [""] * 3
            out[side_i] = _facing_direction(raw_panels[side_i][2], raw_panels[side_i][1])
            out[front_i] = "front"
            out[back_i] = "back"
            return out

        # Case A2 (Humanoid 3-view turnaround, e.g. hero_apose_sheet): 2 wide front/back + 1 narrow side profile!
        if med_asp > 1.35 * min_asp:
            side_i = int(np.argmin(aspects))
            others = [i for i in range(3) if i != side_i]
            # Higher face/chest saturation+contrast = front (eyes/skin/logo vs back of head/shirt)
            s0 = fscores[others[0]]
            s1 = fscores[others[1]]
            front_i = others[0] if s0 >= s1 else others[1]
            back_i = others[1] if front_i == others[0] else others[0]
            out = [""] * 3
            out[side_i] = _facing_direction(raw_panels[side_i][2], raw_panels[side_i][1])
            out[front_i] = "front"
            out[back_i] = "back"
            return out

        # Case B (Classic 3-view head sheet, e.g. head_3view): check if panels 0 & 2 are mirror profiles!
        m02 = _mirror_pair_iou(raw_panels[0][2], raw_panels[2][2])
        if m02 > 0.78 and abs(aspects[0] - aspects[2]) < 0.15 * max(aspects[0], 0.5):
            d0 = _facing_direction(raw_panels[0][2], raw_panels[0][1])
            d2 = "side_l" if d0 == "side_r" else "side_r"
            return [d0, "front", d2]

        # Case C (Concept facial sheet, e.g. chili_face_sheet: Front | Side Profile | 3/4 view):
        front_i = int(np.argmax([s * 1.4 + f * 0.25 for s, f in zip(syms, fscores)]))
        others = [i for i in range(3) if i != front_i]
        o0, o1 = others[0], others[1]
        if syms[o1] >= syms[o0]:
            side_i, q_i = o0, o1
        else:
            side_i, q_i = o1, o0
        out = [""] * 3
        out[front_i] = "front"
        sd = _facing_direction(raw_panels[side_i][2], raw_panels[side_i][1])
        out[side_i] = sd
        out[q_i] = _three_quarter_facing(raw_panels[q_i][2], raw_panels[q_i][1], sd)
        return out

    # General N-view assignment
    out = [r or "" for r in roles]
    if "front" not in out:
        unlabeled = [i for i, r in enumerate(out) if not r]
        front_i = max(unlabeled, key=lambda i: syms[i] * 1.4 + fscores[i] * 0.5)
        out[front_i] = "front"
    fi = out.index("front")
    for i in range(n):
        if out[i]:
            continue
        if syms[i] > 0.80 and abs(aspects[i] - aspects[fi]) < 0.25 * max(aspects[fi], 0.5) and "back" not in out:
            out[i] = "back"
        else:
            d = _facing_direction(raw_panels[i][2], raw_panels[i][1])
            if d in out and syms[i] > 0.65:
                out[i] = _three_quarter_facing(raw_panels[i][2], raw_panels[i][1], d)
            else:
                out[i] = d
    return out


def extract_views(
    image_path: Path,
    target_height: float = 1.0,
    panels_spec: str | None = None,
    tol: float = 0.10,
    grad: float = 0.045,
    bg_mode: str = "auto",
) -> list[ViewPanel]:
    """Load sheet, detect/crop panels, classify camera poses, and calibrate model dimensions."""
    rgb, alpha, scale = load_image(image_path)

    fg = cut_mask(rgb, alpha, tol=tol, bg_mode=bg_mode, grad=grad)
    raw: list[tuple[str | None, np.ndarray, np.ndarray, tuple[int, int, int, int]]] = []
    if panels_spec:
        boxes_with_roles = parse_panels_spec(panels_spec, scale=scale)
    else:
        boxes_with_roles = [(None, b) for b in _auto_detect_boxes(rgb, fg)]

    h_im, w_im = fg.shape
    for role, box in boxes_with_roles:
        x0 = max(0, min(w_im - 1, box[0]))
        y0 = max(0, min(h_im - 1, box[1]))
        x1 = max(x0 + 1, min(w_im, box[2]))
        y1 = max(y0 + 1, min(h_im, box[3]))
        sub_rgb = rgb[y0:y1, x0:x1]
        sub_m = fg[y0:y1, x0:x1].copy()
        # Drop stray corner insets / neighboring figure fragments (<12% of main subject in this panel)
        lab, n = ndimage.label(ndimage.binary_closing(sub_m, structure=np.ones((5, 5), dtype=bool)))
        if n > 1:
            sizes = ndimage.sum(sub_m, lab, index=np.arange(1, n + 1))
            big = float(sizes.max())
            keep = [i + 1 for i, s in enumerate(sizes) if s >= 0.12 * big]
            sub_m = sub_m & np.isin(lab, keep)
        if not sub_m.any():
            sub_rgb, sub_m, tight_box = _box_cutout(rgb, alpha, (x0, y0, x1, y1), tol=tol, bg_mode=bg_mode, grad=grad)
            raw.append((role, sub_rgb, sub_m, tight_box))
            continue
        ys, xs = np.nonzero(sub_m)
        tx0, tx1 = int(xs.min()), int(xs.max()) + 1
        ty0, ty1 = int(ys.min()), int(ys.max()) + 1
        raw.append((role, sub_rgb[ty0:ty1, tx0:tx1], sub_m[ty0:ty1, tx0:tx1],
                    (x0 + tx0, y0 + ty0, x0 + tx1, y0 + ty1)))

    if not raw:
        raise SystemExit(f"views: no foreground subject found in {image_path}")

    roles = _classify_roles(raw)
    views: list[ViewPanel] = []
    for idx, (role, (_, srgb, smask, box)) in enumerate(zip(roles, raw)):
        if role not in ROLE_AZIMUTH:
            raise SystemExit(f"views: unknown role '{role}' (expected one of {sorted(ROLE_AZIMUTH)})")
        sh, sw = smask.shape
        w_model = target_height * (sw / float(max(1, sh)))
        padded = pad_foreground_rgb(srgb, smask, radius_px=8)
        views.append(
            ViewPanel(
                role=role,
                azimuth_deg=ROLE_AZIMUTH[role],
                rgb=srgb,
                mask=smask,
                rgb_padded=padded,
                bbox_px=box,
                width_model=float(w_model),
                height_model=float(target_height),
                sym_score=_symmetry_score(smask),
                is_hero=(role == "front"),
                meta={"index": idx, "size_px": [int(sw), int(sh)]},
            )
        )

    # Guarantee one hero view
    if not any(v.is_hero for v in views):
        views[0].is_hero = True
    return views


def save_views_debug(views: Sequence[ViewPanel], out_dir: Path) -> None:
    """Write cutout PNGs and view calibration metadata for inspection/compare.py."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, v in enumerate(views):
        rgba = np.concatenate(
            [np.clip(v.rgb * 255.0, 0, 255).astype(np.uint8), (v.mask.astype(np.uint8) * 255)[:, :, None]],
            axis=2,
        )
        im = Image.fromarray(rgba, "RGBA")
        im.save(out_dir / f"view_{i}_{v.role}.png")
        if v.role == "front":
            im.save(out_dir / "cutout.png")
        elif v.role in ("side_r", "side_l") and not (out_dir / "cutout_side.png").exists():
            im.save(out_dir / "cutout_side.png")
        elif v.role == "back":
            im.save(out_dir / "cutout_back.png")
