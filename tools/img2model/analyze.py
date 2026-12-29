#!/usr/bin/env python3
"""Measure a reference image (concept art / render / turnaround sheet) for the img2model pipeline.

Reads one image, cuts the subject out of the background, splits multi-view sheets into
separate panels, and writes hard numbers an LLM or a human can place Blender parts from:
  * front silhouette bbox, aspect, width profile every 1/24 of height
  * colour palette with the spatial bbox + centroid of every colour cluster
  * (if the sheet has 2+ views) side-view depth profile, also in model units
  * annotated preview and transparent cutout (used later for silhouette scoring)

All output coordinates are in *model units*: X right, Z up, origin at the bottom
centre of the silhouette (so z=0 is the feet and z=height is the top).

Run:  python3 tools/img2model/analyze.py IMAGE --out OUTDIR [--height 1.0]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from scipy.cluster.vq import kmeans2

MAX_DIM = 1280


def load_font(size: int) -> ImageFont.ImageFont:
    for p in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def hexcol(rgb: np.ndarray) -> str:
    r, g, b = (int(round(float(c) * 255)) for c in np.clip(rgb, 0, 1))
    return f"#{r:02x}{g:02x}{b:02x}"


def _flat_bg(rgb: np.ndarray, tol: float, k: int = 4) -> np.ndarray:
    """Background = pixels close to a border colour and connected to the image border."""
    h, w = rgb.shape[:2]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]], axis=0).astype(np.float64)
    cent, _ = kmeans2(border, k, minit="++", seed=1)
    cand = np.zeros((h, w), dtype=bool)
    for y0 in range(0, h, 128):
        chunk = rgb[y0:y0 + 128].astype(np.float32)
        d = np.full(chunk.shape[:2], 9.0, dtype=np.float32)
        for c in cent:
            d = np.minimum(d, np.linalg.norm(chunk - c.astype(np.float32), axis=2))
        cand[y0:y0 + 128] = d < tol
    clab, cn = ndimage.label(cand)
    if cn == 0:
        return np.zeros((h, w), dtype=bool)
    el = np.unique(np.concatenate([clab[0], clab[-1], clab[:, 0], clab[:, -1]]))
    el = el[el > 0]
    return np.isin(clab, el)


def _gradient_bg(rgb: np.ndarray, grad: float) -> np.ndarray:
    """Background = low-gradient regions connected to the border (handles gradient backdrops)."""
    h, w = rgb.shape[:2]
    sm = ndimage.gaussian_filter(rgb, sigma=(1.0, 1.0, 0.0))
    gy = np.zeros((h, w, 3), dtype=np.float32); gx = np.zeros((h, w, 3), dtype=np.float32)
    gy[1:-1] = (sm[2:] - sm[:-2]) * 0.5
    gx[:, 1:-1] = (sm[:, 2:] - sm[:, :-2]) * 0.5
    mag = np.sqrt((gx * gx + gy * gy).sum(axis=2))
    edge = mag > grad
    nonedge = ~edge
    lab, n = ndimage.label(nonedge)
    if n == 0:
        return np.zeros((h, w), dtype=bool)
    border_lab = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    border_lab = border_lab[border_lab > 0]
    is_bg = np.zeros(n + 1, dtype=bool)
    is_bg[border_lab] = True
    if edge.any():
        _, (iy, ix) = ndimage.distance_transform_edt(edge, return_distances=True, return_indices=True)
        return is_bg[lab[iy, ix]]
    return is_bg[lab]


def cut_subject(rgb: np.ndarray, alpha: np.ndarray | None, tol: float, bg_mode: str, grad: float = 0.045) -> np.ndarray:
    """Return a boolean foreground mask.

    Primary: border-colour flood (flat studio backgrounds like the gray head sheet);
    fallback: low-gradient region flood (smooth studio gradients like a lit backdrop).
    `tol` 0 disables the flat rule; `grad` is the edge threshold for the fallback."""
    h, w = rgb.shape[:2]
    if bg_mode == "none":
        if alpha is not None:
            return alpha > 0.5
        return np.ones((h, w), dtype=bool)

    bg = _flat_bg(rgb, tol) if tol > 0 else np.zeros((h, w), dtype=bool)
    if bg.mean() < 0.05:   # background is not flat (e.g. gradient backdrop + floor)
        bg = _gradient_bg(rgb, grad)
    fg = ~bg

    # strip thin annotation strokes (guide lines, leader arrows, label text) with a 5x5
    # opening, then regrow into the original mask so real silhouettes keep their edge.
    st = np.ones((5, 5), dtype=bool)
    opened = ndimage.binary_opening(fg, structure=st)
    if opened.any():
        fg = ndimage.binary_dilation(opened, structure=st) & fg

    # keep only real subject blobs (drop speckles < 2% of the largest blob)
    fg = keep_blobs(fg, 0.02)
    return fg


def keep_blobs(mask: np.ndarray, min_frac: float) -> np.ndarray:
    """Drop connected blobs smaller than min_frac of the largest blob."""
    lab, n = ndimage.label(mask)
    if n <= 1:
        return mask
    sizes = ndimage.sum(mask, lab, index=np.arange(1, n + 1))
    keep = [i + 1 for i, s in enumerate(sizes) if s >= min_frac * sizes.max()]
    if len(keep) == n:
        return mask
    return np.isin(lab, keep)


def parse_panels(spec: str) -> list[tuple[int, int, int, int]]:
    """Parse --panels 'x0,y0,x1,y1;x0,y0,x1,y1;...' into pixel boxes."""
    out = []
    for chunk in spec.replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [p.strip() for p in chunk.replace(" ", ",").split(",") if p.strip()]
        if len(parts) != 4:
            raise SystemExit(f"analyze: bad --panels box '{chunk}' (want x0,y0,x1,y1)")
        x0, y0, x1, y1 = (int(round(float(v))) for v in parts)
        out.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    if not out:
        raise SystemExit("analyze: --panels gave no boxes")
    return out


def isolate_subject(fg: np.ndarray, mode: str = "auto"):
    """Concept sheets often have inset drawings / callouts / text next to the main figure.
    Keep only the largest connected blob when it clearly dominates the rest
    (auto: >=3x area and >=1.4x height of the next blob); largest: always; all: never.
    Returns (mask, info)."""
    if mode == "all":
        return fg, {"subject_mode": "all"}
    lab, n = ndimage.label(fg)
    if n <= 1:
        return fg, {"subject_mode": "single" if n == 1 else "empty", "components": int(n)}
    sizes = ndimage.sum(fg, lab, index=np.arange(1, n + 1))
    order = np.argsort(sizes)[::-1]
    big = int(order[0]) + 1

    def bbox_h(k: int) -> int:
        ys = np.nonzero(lab == k)[0]
        return int(ys.max() - ys.min() + 1) if len(ys) else 0

    if mode == "auto":
        second = int(order[1]) + 1
        if not (sizes[order[0]] >= 3.0 * sizes[order[1]] and bbox_h(big) >= 1.4 * bbox_h(second)):
            return fg, {"subject_mode": "all", "components": int(n)}
    out = lab == big
    ys, xs = np.nonzero(out)
    info = {
        "subject_mode": "largest",
        "components": int(n),
        "dropped_components": int(n - 1),
        "bbox_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
    }
    return out, info


def detect_panels(fg: np.ndarray, min_gap_frac: float = 0.03):
    """Split a multi-view sheet into horizontal panels (column ranges) at empty gaps."""
    h, w = fg.shape
    cols = fg.any(axis=0)
    idx = np.nonzero(cols)[0]
    if len(idx) == 0:
        return [(0, w - 1)]
    runs = []
    start = prev = int(idx[0])
    for c in idx[1:]:
        c = int(c)
        if c == prev + 1:
            prev = c
            continue
        runs.append([start, prev])
        start = prev = c
    runs.append([start, prev])
    min_gap = max(3, int(w * min_gap_frac))
    merged = [runs[0]]
    for a, b in runs[1:]:
        if a - merged[-1][1] - 1 < min_gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    tot = int(fg.sum())
    good = [(a, b) for a, b in merged if fg[:, a:b + 1].sum() >= 0.05 * tot]
    return good or [(0, w - 1)]


def make_profile(fg: np.ndarray, x0: int, y0: int, x1: int, y1: int, target_height: float, bands: int = 24):
    """Width (x0/x1/w) per height band, in model units, origin bottom-centre of bbox."""
    H = y1 - y0 + 1
    cx = (x0 + x1) / 2.0
    scale = target_height / H
    prof = []
    for i in range(bands):
        zlo = i / bands
        zhi = (i + 1) / bands
        rlo = max(y0, int(np.floor(y1 - zhi * H)))
        rhi = min(y1, int(np.ceil(y1 - zlo * H)))
        cols = np.nonzero(fg[rlo:rhi + 1, :].any(axis=0))[0]
        if len(cols) == 0:
            continue
        lx, rx = int(cols.min()), int(cols.max())
        prof.append({
            "z": round((i + 0.5) / bands * target_height, 4),
            "x0": round((lx - cx) * scale, 4),
            "x1": round((rx + 1 - cx) * scale, 4),
            "w": round((rx + 1 - lx) * scale, 4),
        })
    return prof


def analyze(image_path: Path, out_dir: Path, target_height: float, tol: float, colors: int, bg_mode: str,
            grad: float = 0.045, view: int | None = None, subject: str = "auto",
            panels: list[tuple[int, int, int, int]] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(image_path).convert("RGBA")
    if max(im.size) > MAX_DIM:
        s = MAX_DIM / max(im.size)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    arr = np.asarray(im).astype(np.float32) / 255.0
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3] if arr[:, :, 3].min() < 0.98 else None
    h, w = rgb.shape[:2]

    fg_full = cut_subject(rgb, alpha, tol, bg_mode, grad)
    fg_full, subject_info = isolate_subject(fg_full, subject)
    ys, xs = np.nonzero(fg_full)
    if len(xs) == 0:
        raise SystemExit("analyze: empty foreground mask (try --tol lower, --grad higher, or --bg none)")

    if panels:
        regions = []
        for bx0, by0, bx1, by1 in panels:
            bx0 = max(0, min(w - 1, bx0)); bx1 = max(0, min(w - 1, bx1))
            by0 = max(0, min(h - 1, by0)); by1 = max(0, min(h - 1, by1))
            regions.append((bx0, by0, bx1, by1))
    else:
        regions = [(c0, 0, c1, h - 1) for c0, c1 in detect_panels(fg_full)]
    nviews = len(regions)

    # per-panel masks: drop stray label/arrow blobs inside the panel box (<5% of its main blob)
    panel_masks = []
    for (rx0, ry0, rx1, ry1) in regions:
        panel_masks.append(keep_blobs(fg_full[ry0:ry1 + 1, rx0:rx1 + 1].copy(), 0.05))

    if view is not None and 1 <= view <= nviews:
        fi = view - 1
    elif panels:
        fi = 0                        # explicit --panels: first box is the front unless --view says otherwise
    elif nviews >= 3 and nviews % 2 == 1:
        fi = nviews // 2               # middle panel of a turnaround is the front
    elif nviews == 2:
        widths = [int(pm.any(axis=0).sum()) for pm in panel_masks]
        fi = int(np.argmax(widths))
    else:
        fi = 0

    # save every panel as its own cutout
    vdir = out_dir / "views"
    vdir.mkdir(exist_ok=True)
    for old in vdir.glob("view_*.png"):
        old.unlink()
    panel_info = []
    for pi, (rx0, ry0, rx1, ry1) in enumerate(regions):
        sub = panel_masks[pi]
        pys, pxs = np.nonzero(sub)
        rgba = np.zeros((ry1 - ry0 + 1, rx1 - rx0 + 1, 4), dtype=np.uint8)
        rgba[:, :, :3] = (rgb[ry0:ry1 + 1, rx0:rx1 + 1] * 255).astype(np.uint8)
        rgba[:, :, 3] = (sub * 255).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").save(vdir / f"view_{pi + 1}.png")
        panel_info.append({
            "index": pi + 1,
            "cols_px": [int(rx0 + pxs.min()), int(rx0 + pxs.max())] if len(pxs) else [int(rx0), int(rx1)],
            "rows_px": [int(ry0 + pys.min()), int(ry0 + pys.max())] if len(pys) else [int(ry0), int(ry1)],
            "width_px": int(pxs.max() - pxs.min() + 1) if len(pxs) else 0,
            "height_px": int(pys.max() - pys.min() + 1) if len(pys) else 0,
        })

    # ---- chosen (front) panel ----
    rx0, ry0, rx1, ry1 = regions[fi]
    fg = panel_masks[fi]
    p_rgb = rgb[ry0:ry1 + 1, rx0:rx1 + 1]
    p_h, p_w = fg.shape
    ys, xs = np.nonzero(fg)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    W = x1 - x0 + 1
    H = y1 - y0 + 1
    cx = (x0 + x1) / 2.0
    scale = target_height / H
    aspect = W / H
    rng = np.random.default_rng(0)

    profile = make_profile(fg, x0, y0, x1, y1, target_height)

    # ---- side panel (depth profile) when the sheet has more than one view ----
    side = None
    if nviews >= 2:
        si = 0 if fi != 0 else nviews - 1
        sfg = panel_masks[si]
        sys_, sxs_ = np.nonzero(sfg)
        sx0, sx1 = int(sxs_.min()), int(sxs_.max())
        sy0, sy1 = int(sys_.min()), int(sys_.max())
        sW = sx1 - sx0 + 1; sH = sy1 - sy0 + 1
        side = {
            "panel": si + 1,
            "width_model": round(sW * target_height / sH, 4),
            "aspect": round(sW / sH, 4),
            "profile": make_profile(sfg, sx0, sy0, sx1, sy1, target_height),
            "note": "depth along the view's horizontal axis; profile x0/x1 = back/front extents for each z (left/right direction depends on which way the profile faces)",
        }

    # ---- palette + where each colour lives ----
    fg_rgb = p_rgb[fg]
    fg_xy = np.stack([xs, ys], axis=1)
    n = len(fg_rgb)
    sample = rng.choice(n, size=min(n, 30000), replace=False)
    k = max(1, min(colors, len(np.unique((fg_rgb[sample] * 32).astype(int), axis=0))))
    data = fg_rgb[sample].astype(np.float64)
    cent, _ = kmeans2(data, k, minit="++", seed=3, iter=40)
    labels = np.empty(n, dtype=np.int32)
    for a in range(0, n, 65536):
        blk = fg_rgb[a:a + 65536].astype(np.float32)
        d = ((blk[:, None, :] - cent[None, :, :].astype(np.float32)) ** 2).sum(axis=2)
        labels[a:a + 65536] = d.argmin(axis=1)

    palette = []
    for ci in range(k):
        m = labels == ci
        cnt = int(m.sum())
        if cnt == 0:
            continue
        share = cnt / n
        if share < 0.008:
            continue
        px = fg_xy[m]
        c_rgb = fg_rgb[m].mean(axis=0)
        bx0, bx1 = int(px[:, 0].min()), int(px[:, 0].max())
        by0, by1 = int(px[:, 1].min()), int(px[:, 1].max())
        palette.append({
            "hex": hexcol(c_rgb),
            "rgb": [round(float(c), 3) for c in c_rgb],
            "share": round(float(share), 3),
            "centroid": [round((px[:, 0].mean() - cx) * scale, 3), round((y1 - px[:, 1].mean()) * scale, 3)],
            "bbox": [
                round((bx0 - cx) * scale, 3), round((bx1 + 1 - cx) * scale, 3),
                round((y1 - by1) * scale, 3), round((y1 - by0 + 1) * scale, 3),
            ],
        })
    palette.sort(key=lambda p: -p["share"])

    # ---- write cutout + mask (front panel crop) ----
    out_rgba = np.zeros((p_h, p_w, 4), dtype=np.uint8)
    out_rgba[:, :, :3] = (p_rgb * 255).astype(np.uint8)
    out_rgba[:, :, 3] = (fg * 255).astype(np.uint8)
    cutout_img = Image.fromarray(out_rgba, "RGBA")
    cutout_img.save(out_dir / "cutout.png")
    Image.fromarray((fg * 255).astype(np.uint8), "L").save(out_dir / "mask.png")

    # ---- annotated preview ----
    prev = Image.new("RGB", (p_w, p_h), (46, 50, 58))
    dr = ImageDraw.Draw(prev)
    for yy in range(0, p_h, 24):
        for xx in range(0, p_w, 24):
            if ((xx // 24) + (yy // 24)) % 2:
                dr.rectangle([xx, yy, xx + 23, yy + 23], fill=(54, 58, 68))
    prev.paste(cutout_img, (0, 0), cutout_img)
    dr = ImageDraw.Draw(prev)
    f = load_font(15)
    for i in range(0, 11):
        zz = i / 10.0
        yy = int(round(y1 - zz * H))
        dr.line([(max(0, x0 - 26), yy), (min(p_w - 1, x1 + 10), yy)], fill=(255, 220, 90), width=1)
        dr.text((max(2, x0 - 30), max(0, yy - 9)), f"{zz * target_height:.2f}", fill=(255, 230, 140), font=f)
    dr.rectangle([x0, y0, x1, y1], outline=(0, 220, 255), width=2)
    pal_cols = [(255, 80, 80), (80, 255, 120), (120, 160, 255), (255, 120, 255), (255, 180, 60), (60, 230, 230)]
    for i, p in enumerate(palette[:6]):
        bx0, bx1, bz0, bz1 = p["bbox"]
        bx0p = int(round(bx0 / scale + cx)); bx1p = int(round(bx1 / scale + cx)) - 1
        by0p = int(round(y1 - bz1 / scale)); by1p = int(round(y1 - bz0 / scale)) - 1
        col = pal_cols[i % len(pal_cols)]
        dr.rectangle([bx0p, by0p, bx1p, by1p], outline=col, width=1)
        tx = min(max(2, bx0p + 2), p_w - 96)
        ty = min(max(2, by0p + 1), p_h - 18)
        dr.rectangle([tx, ty, tx + 92, ty + 16], fill=(0, 0, 0))
        dr.text((tx + 3, ty), f"{i} {p['hex']} {p['share'] * 100:.0f}%", fill=col, font=f)
    prev.save(out_dir / "analysis_preview.png")

    result = {
        "image": str(image_path),
        "name": image_path.stem,
        "work_size_px": [w, h],
        "sheet_views": nviews,
        "front_panel": fi + 1,
        "panels_explicit": panels is not None,
        "subject": subject_info,
        "subject_policy": subject,
        "panels": panel_info,
        "bbox_px": [x0, y0, x1, y1],
        "target_height": target_height,
        "height_model": target_height,
        "width_model": round(W * scale, 4),
        "aspect": round(aspect, 4),
        "profile": profile,
        "side": side,
        "palette": palette,
        "coords": "model units: X right, Z up (0=feet), origin bottom-centre of the front bbox; Blender front is -Y; use -Y for depth toward viewer",
        "cutout": str(out_dir / "cutout.png"),
        "preview": str(out_dir / "analysis_preview.png"),
    }
    (out_dir / "analysis.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

    print(f"ANALYZE {image_path.name}: views={nviews} front_panel={fi + 1} bbox={W}x{H}px aspect={aspect:.3f} model_width={result['width_model']} (height={target_height})")
    print("PALETTE (hex  share  centroid x,z  bbox x0,x1,z0,z1):")
    for i, p in enumerate(palette[:10]):
        print(f"  {i} {p['hex']} {p['share'] * 100:4.1f}%  c=({p['centroid'][0]:+.3f},{p['centroid'][1]:.3f})  bbox=({p['bbox'][0]:+.3f},{p['bbox'][1]:+.3f},{p['bbox'][2]:.3f},{p['bbox'][3]:.3f})")
    print("PROFILE (z: width x0..x1):")
    for r in profile:
        print(f"  z={r['z']:.3f}  w={r['w']:.3f}  x=[{r['x0']:+.3f}..{r['x1']:+.3f}]")
    if side:
        print(f"SIDE depth panel {side['panel']}: width={side['width_model']} aspect={side['aspect']}")
        for r in side["profile"]:
            print(f"  z={r['z']:.3f}  d={r['w']:.3f}  y=[{r['x0']:+.3f}..{r['x1']:+.3f}]")
    print(f"wrote {out_dir / 'analysis.json'} + cutout.png + mask.png + analysis_preview.png + views/")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--height", type=float, default=1.0, help="target model height in Blender units (default 1.0)")
    ap.add_argument("--tol", type=float, default=0.10, help="flat background colour tolerance 0..1 (default 0.10; lower = keeps more dark parts; 0 disables)")
    ap.add_argument("--grad", type=float, default=0.045, help="edge threshold for gradient background removal (default 0.045; higher = merges soft edges into bg)")
    ap.add_argument("--colors", type=int, default=8, help="palette clusters (default 8)")
    ap.add_argument("--bg", choices=["auto", "none"], default="auto", help="auto = remove the background; none = keep the whole image / alpha")
    ap.add_argument("--view", type=int, default=None, help="1-based panel to treat as the front view (default: auto)")
    ap.add_argument("--subject", choices=["auto", "largest", "all"], default="auto",
                    help="auto = keep only the dominant figure on concept sheets with inset drawings; largest = always; all = keep every blob")
    ap.add_argument("--panels", default=None,
                    help="explicit view boxes 'x0,y0,x1,y1;x0,y0,x1,y1;...' in source pixels (e.g. front;profile) for complex sheets; first box is front unless --view")
    a = ap.parse_args()
    if not a.image.exists():
        print(f"missing image: {a.image}", file=sys.stderr)
        return 2
    analyze(a.image, a.out, a.height, a.tol, a.colors, a.bg, a.grad, a.view, a.subject,
            parse_panels(a.panels) if a.panels else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
