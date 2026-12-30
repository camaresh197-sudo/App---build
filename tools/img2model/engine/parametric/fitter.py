"""Parametric Multi-Part Character Fitter (measures reference sheet -> clean proportions + PBR colours + decals).

Instead of carving a melted voxel lump from silhouettes, this module extracts clean anatomical
measurements, region-specific PBR colours, accessory flags (headphones, backpack), and crisp
front-only decal textures (chest graphic, face texture) from calibrated turnaround views,
which drive our procedural quad-topology Blender builders (`human_builder.py`, `cat_builder.py`).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image
from scipy import ndimage

from ..views import ViewPanel, extract_views, save_views_debug


def _band_width(mask: np.ndarray, z_lo: float, z_hi: float, width_model: float) -> tuple[float, float, float]:
    """Measure (width, x_min, x_max) in model units inside vertical fraction [z_lo, z_hi] (0=bottom, 1=top)."""
    h, w = mask.shape
    r0 = max(0, int(round((1.0 - z_hi) * h)))
    r1 = min(h, max(r0 + 1, int(round((1.0 - z_lo) * h))))
    sub = mask[r0:r1, :]
    if not sub.any():
        return 0.0, 0.0, 0.0
    # Use median row extents to ignore stray outlier pixels (hair tips, finger tips)
    ws, x0s, x1s = [], [], []
    cx = w * 0.5
    sc = width_model / float(max(1, w))
    for r in range(sub.shape[0]):
        cols = np.nonzero(sub[r])[0]
        if len(cols) >= 2:
            x0s.append((cols[0] - cx) * sc)
            x1s.append((cols[-1] + 1 - cx) * sc)
            ws.append((cols[-1] + 1 - cols[0]) * sc)
    if not ws:
        return 0.0, 0.0, 0.0
    return float(np.median(ws)), float(np.median(x0s)), float(np.median(x1s))


def _torso_core_width(mask: np.ndarray, z_lo: float, z_hi: float, width_model: float) -> float:
    """Measure width of the central torso run at [z_lo, z_hi] ignoring outstretched A-pose arms."""
    h, w = mask.shape
    r0 = max(0, int(round((1.0 - z_hi) * h)))
    r1 = min(h, max(r0 + 1, int(round((1.0 - z_lo) * h))))
    mid = w // 2
    sc = width_model / float(max(1, w))
    ws = []
    for r in range(r0, r1):
        row = mask[r]
        if not row[mid]:
            continue
        # Walk outward from center until first background gap (separates torso from outstretched arms!)
        l = mid
        while l > 0 and row[l - 1]:
            l -= 1
        rr = mid
        while rr < w - 1 and row[rr + 1]:
            rr += 1
        ws.append((rr - l + 1) * sc)
    if not ws:
        return _band_width(mask, z_lo, z_hi, width_model)[0]
    return float(np.median(ws))


def _sample_region_color(
    rgb: np.ndarray,
    mask: np.ndarray,
    z_lo: float,
    z_hi: float,
    x_lo: float = 0.0,
    x_hi: float = 1.0,
    exclude_extremes: bool = True,
) -> list[float]:
    """Sample clean interior median sRGB [0..1] from a normalized ROI inside the foreground mask."""
    h, w = mask.shape
    r0 = max(0, int(round((1.0 - z_hi) * h)))
    r1 = min(h, max(r0 + 1, int(round((1.0 - z_lo) * h))))
    c0 = max(0, int(round(x_lo * w)))
    c1 = min(w, max(c0 + 1, int(round(x_hi * w))))
    # Erode mask slightly so dark outlines/border halos never skew material colours
    core = ndimage.binary_erosion(mask, iterations=2)
    m_use = core if core.any() else mask
    roi_m = m_use[r0:r1, c0:c1]
    roi_c = rgb[r0:r1, c0:c1]
    if roi_m.sum() < 12:
        roi_m = mask[r0:r1, c0:c1]
    if roi_m.sum() == 0:
        return [0.5, 0.5, 0.5]
    px = roi_c[roi_m]
    if exclude_extremes and len(px) > 30:
        lum = px.mean(axis=1)
        lo, hi = np.percentile(lum, 15), np.percentile(lum, 85)
        mid = px[(lum >= lo) & (lum <= hi)]
        if len(mid) >= 10:
            px = mid
    med = np.median(px, axis=0)
    return [round(float(c), 4) for c in np.clip(med, 0.0, 1.0)]


def _crop_decal(
    rgb: np.ndarray,
    mask: np.ndarray,
    z_lo: float,
    z_hi: float,
    x_lo: float,
    x_hi: float,
    out_path: Path,
    size: int = 512,
    oval_feather: bool = False,
) -> str:
    """Save a crisp cropped RGBA decal texture with diffused fg RGB and feathered alpha (zero bg bleed)."""
    from ..views import pad_foreground_rgb

    h, w = mask.shape
    r0 = max(0, int(round((1.0 - z_hi) * h)))
    r1 = min(h, max(r0 + 1, int(round((1.0 - z_lo) * h))))
    c0 = max(0, int(round(x_lo * w)))
    c1 = min(w, max(c0 + 1, int(round(x_hi * w))))
    crop_m = mask[r0:r1, c0:c1].copy()
    # Keep only the central connected foreground region inside the crop so outstretched arms never bleed in
    if crop_m.any():
        lab, n = ndimage.label(crop_m)
        if n > 1:
            ch, cw_ = crop_m.shape
            center_lab = int(lab[ch // 2, cw_ // 2])
            if center_lab > 0:
                crop_m = lab == center_lab
            else:
                sizes = ndimage.sum(crop_m, lab, index=np.arange(1, n + 1))
                crop_m = lab == (int(np.argmax(sizes)) + 1)
    crop_rgb = pad_foreground_rgb(rgb[r0:r1, c0:c1], crop_m, radius_px=12)
    # Erode 2px + feather so border background pixels are strictly alpha=0
    er = ndimage.binary_erosion(crop_m, iterations=2)
    a_base = (er if er.any() else crop_m).astype(np.float32)
    alpha = ndimage.gaussian_filter(a_base, sigma=1.8)
    alpha = np.clip((alpha - 0.15) / 0.75, 0.0, 1.0)
    if oval_feather:
        yy, xx = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]].astype(np.float32)
        yn = (yy / max(1.0, alpha.shape[0] - 1) - 0.5) * 2.0
        xn = (xx / max(1.0, alpha.shape[1] - 1) - 0.5) * 2.0
        rad = np.sqrt((xn / 0.88) ** 2 + (yn / 0.92) ** 2)
        oval = np.clip((1.05 - rad) / 0.30, 0.0, 1.0)
        alpha = alpha * oval

    rgba = np.concatenate(
        [np.clip(crop_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8),
         np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)[:, :, None]],
        axis=2,
    )
    im = Image.fromarray(rgba, "RGBA")
    im = im.resize((size, size), Image.LANCZOS)
    im.save(out_path)
    return out_path.name


def _sample_skin_color(rgb: np.ndarray, mask: np.ndarray) -> list[float]:
    """Sample clean warm skin tone from upper face/cheeks (avoids dark beard/eyebrows/shadows)."""
    h, w = mask.shape
    # Forehead + upper cheeks band: z=0.895..0.945, central x=0.43..0.57
    r0 = max(0, int(round((1.0 - 0.945) * h)))
    r1 = min(h, max(r0 + 1, int(round((1.0 - 0.892) * h))))
    c0 = max(0, int(round(0.43 * w)))
    c1 = min(w, max(c0 + 1, int(round(0.57 * w))))
    roi_m = mask[r0:r1, c0:c1]
    roi_c = rgb[r0:r1, c0:c1]
    if roi_m.sum() >= 16:
        px = roi_c[roi_m]
        lum = px.mean(axis=1)
        # Warm skin filter: R >= G and R > B + 0.03 and above beard/eye darkness
        warm = (px[:, 0] >= px[:, 1] * 0.96) & (px[:, 0] > px[:, 2] + 0.03) & (lum > 0.34)
        cand = px[warm] if warm.sum() >= 12 else px
        if len(cand) >= 12:
            clum = cand.mean(axis=1)
            lo, hi = np.percentile(clum, 40), np.percentile(clum, 82)
            mid = cand[(clum >= lo) & (clum <= hi)]
            if len(mid) >= 8:
                cand = mid
        med = np.median(cand, axis=0)
        return [round(float(c), 4) for c in np.clip(med, 0.0, 1.0)]
    return _sample_region_color(rgb, mask, 0.86, 0.93, 0.45, 0.55)


def fit_human_sheet(
    image_path: Path,
    out_dir: Path,
    height: float = 1.0,
    panels_spec: str | None = None,
    name: str | None = None,
) -> dict:
    """Measure a human turnaround sheet and emit a parametric human_spec.json + decals."""
    out_dir = Path(out_dir)
    adir = out_dir / "analysis"
    rdir = out_dir / "recon"
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    views = extract_views(image_path, target_height=height, panels_spec=panels_spec)
    save_views_debug(views, adir)
    front = next((v for v in views if v.role == "front"), views[0])
    back = next((v for v in views if v.role == "back"), None)
    side = next((v for v in views if v.role in ("side_r", "side_l")), None)

    (adir / "analysis.json").write_text(
        json.dumps({
            "source": str(image_path),
            "target_height": float(height),
            "width_model": round(front.width_model, 4),
            "aspect": round(front.width_model / max(front.height_model, 1e-5), 4),
            "views": [{"role": v.role, "bbox_px": list(v.bbox_px), "width_model": round(v.width_model, 4)} for v in views],
        }, indent=1),
        encoding="utf-8",
    )

    fm, frgb, fw = front.mask, front.rgb, front.width_model
    H = float(height)

    # Measure vertical proportions & widths from Front
    head_w = max(0.085 * H, min(0.155 * H, _torso_core_width(fm, 0.88, 0.96, fw)))
    neck_w = max(0.052 * H, min(0.095 * H, _torso_core_width(fm, 0.82, 0.86, fw)))
    chest_w = max(0.16 * H, min(0.28 * H, _torso_core_width(fm, 0.66, 0.76, fw)))
    waist_w = max(0.13 * H, min(0.23 * H, _torso_core_width(fm, 0.54, 0.62, fw)))
    hip_w = max(0.15 * H, min(0.26 * H, _torso_core_width(fm, 0.46, 0.53, fw)))

    # Measure actual arm angle directly from outstretched arm span at wrist/forearm height!
    span_lo, _, _ = _band_width(fm, 0.50, 0.57, fw)
    span_hi, _, _ = _band_width(fm, 0.74, 0.79, fw)
    apose = span_lo > hip_w * 1.40
    if apose:
        # Shoulder outer X ~ 0.5 * chest_w * 1.02; forearm outer X at z=0.535 ~ 0.5 * span_lo - 0.018*H
        sh_x = 0.5 * chest_w * 0.98
        fa_x = max(sh_x + 0.02 * H, 0.5 * span_lo - 0.016 * H)
        dz = (0.785 - 0.535) * H
        arm_angle_deg = float(np.clip(np.degrees(np.arctan2(fa_x - sh_x, dz)), 18.0, 44.0))
    else:
        arm_angle_deg = 8.0

    # Measure leg & shoe widths
    leg_total_w, _, _ = _band_width(fm, 0.25, 0.40, fw)
    thigh_w = max(0.068 * H, min(0.105 * H, leg_total_w * 0.44))
    ankle_w = max(0.036 * H, min(0.064 * H, _band_width(fm, 0.06, 0.12, fw)[0] * 0.30))

    # Measure depths from Side profile when available
    if side is not None:
        sm, sw = side.mask, side.width_model
        head_d = max(0.095 * H, min(0.165 * H, _band_width(sm, 0.87, 0.96, sw)[0]))
        chest_d = max(0.095 * H, min(0.185 * H, _band_width(sm, 0.65, 0.76, sw)[0]))
        waist_d = max(0.085 * H, min(0.155 * H, _band_width(sm, 0.54, 0.62, sw)[0]))
        hip_d = max(0.095 * H, min(0.165 * H, _band_width(sm, 0.46, 0.53, sw)[0]))
        foot_len = max(0.105 * H, min(0.175 * H, _band_width(sm, 0.00, 0.05, sw)[0]))
        upper_d = _band_width(sm, 0.58, 0.78, sw)[0]
        has_backpack = bool(upper_d > waist_d * 1.40)
    else:
        head_d = head_w * 1.12
        chest_d = chest_w * 0.62
        waist_d = waist_w * 0.66
        hip_d = hip_w * 0.65
        foot_len = 0.140 * H
        has_backpack = False

    # Detect over-ear headphones: dark earcups widening temple silhouette relative to jaw
    temple_w = _torso_core_width(fm, 0.895, 0.935, fw)
    chin_w = _torso_core_width(fm, 0.855, 0.885, fw)
    ear_c = _sample_region_color(frgb, fm, 0.895, 0.94, 0.37, 0.44, exclude_extremes=False)
    has_headphones = bool(temple_w > chin_w * 1.18 and sum(ear_c) / 3.0 < 0.28)

    # Sample clean region colours
    hair_src = back if back is not None else front
    col_hair = _sample_region_color(hair_src.rgb, hair_src.mask, 0.90, 0.98, 0.42, 0.58)
    col_skin = _sample_skin_color(frgb, fm)
    if back is not None and not has_backpack:
        col_shirt = _sample_region_color(back.rgb, back.mask, 0.58, 0.78, 0.40, 0.60)
    else:
        # When backpack covers the back, sample shirt base color from front lower hem / upper chest sides
        col_shirt = _sample_region_color(frgb, fm, 0.54, 0.63, 0.40, 0.60)
    col_backpack = (
        _sample_region_color(back.rgb, back.mask, 0.58, 0.76, 0.36, 0.64)
        if (back is not None and has_backpack)
        else [0.10, 0.10, 0.11]
    )
    col_pants = _sample_region_color(frgb, fm, 0.18, 0.46, 0.38, 0.62)
    col_shoes = _sample_region_color(frgb, fm, 0.015, 0.055, 0.30, 0.70)
    col_beard = [round(c * 0.85, 4) for c in col_hair]

    # Crop crisp foreground-masked front decals (zero background bleed!)
    half_t = 0.5 * chest_w / max(fw, 1e-5)
    shirt_decal = _crop_decal(
        frgb, fm, 0.535, 0.815,
        max(0.0, 0.5 - half_t * 0.96), min(1.0, 0.5 + half_t * 0.96),
        rdir / "shirt_front.png", size=512, oval_feather=False,
    )
    half_h = 0.5 * head_w / max(fw, 1e-5)
    face_decal = _crop_decal(
        frgb, fm, 0.850, 0.970,
        max(0.0, 0.5 - half_h * 0.82), min(1.0, 0.5 + half_h * 0.82),
        rdir / "face_front.png", size=512, oval_feather=True,
    )

    params = {
        "archetype": "human",
        "name": name or (image_path.stem + "_param"),
        "height": H,
        "proportions": {
            "head_w": round(head_w, 4), "head_d": round(head_d, 4),
            "neck_w": round(neck_w, 4),
            "chest_w": round(chest_w, 4), "chest_d": round(chest_d, 4),
            "waist_w": round(waist_w, 4), "waist_d": round(waist_d, 4),
            "hip_w": round(hip_w, 4), "hip_d": round(hip_d, 4),
            "thigh_w": round(thigh_w, 4), "ankle_w": round(ankle_w, 4),
            "foot_len": round(foot_len, 4),
            "arm_angle_deg": round(arm_angle_deg, 1),
        },
        "accessories": {
            "headphones": has_headphones,
            "backpack": has_backpack,
        },
        "colors": {
            "skin": col_skin,
            "hair": col_hair,
            "beard": col_beard,
            "shirt": col_shirt,
            "pants": col_pants,
            "shoes": col_shoes,
            "sole": [0.90, 0.92, 0.90],
            "headphones": [0.09, 0.09, 0.10],
            "backpack": col_backpack,
        },
        "decals": {
            "shirt_front": shirt_decal,
            "face_front": face_decal,
        },
    }
    spec_path = rdir / "param_spec.json"
    spec_path.write_text(json.dumps(params, indent=2), encoding="utf-8")
    print(
        f"PARAM_FIT_OK {params['name']}: archetype=human arm={arm_angle_deg:.1f}deg "
        f"headphones={has_headphones} backpack={has_backpack} "
        f"skin={col_skin} shirt={col_shirt} pants={col_pants} shoes={col_shoes}"
    )
    return params


def fit_cat_sheet(
    image_path: Path,
    out_dir: Path,
    height: float = 1.0,
    panels_spec: str | None = None,
    name: str | None = None,
) -> dict:
    """Measure a quadruped cat turnaround sheet and emit a parametric cat param_spec.json."""
    out_dir = Path(out_dir)
    adir = out_dir / "analysis"
    rdir = out_dir / "recon"
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    views = extract_views(image_path, target_height=height, panels_spec=panels_spec)
    save_views_debug(views, adir)
    front = next((v for v in views if v.role == "front"), views[0])
    back = next((v for v in views if v.role == "back"), None)
    side = next((v for v in views if v.role in ("side_r", "side_l")), None)

    (adir / "analysis.json").write_text(
        json.dumps({
            "source": str(image_path),
            "target_height": float(height),
            "width_model": round(front.width_model, 4),
            "aspect": round(front.width_model / max(front.height_model, 1e-5), 4),
            "views": [{"role": v.role, "bbox_px": list(v.bbox_px), "width_model": round(v.width_model, 4)} for v in views],
        }, indent=1),
        encoding="utf-8",
    )

    H = float(height)
    fm, frgb, fw = front.mask, front.rgb, front.width_model
    body_w = max(0.24 * H, min(0.42 * H, _torso_core_width(fm, 0.34, 0.64, fw)))
    head_w = max(0.24 * H, min(0.38 * H, _torso_core_width(fm, 0.70, 0.88, fw)))
    if side is not None:
        # Side torso+head length (above low tail loop) so total model matches side profile aspect!
        torso_span = _band_width(side.mask, 0.38, 0.68, side.width_model)[0]
        body_len = max(0.85 * H, min(1.22 * H, torso_span * 1.15))
    else:
        body_len = 1.05 * H

    fur_src = side if side is not None else front
    col_fur = _sample_region_color(fur_src.rgb, fur_src.mask, 0.35, 0.65, 0.30, 0.72)
    col_chest = _sample_region_color(frgb, fm, 0.38, 0.64, 0.30, 0.70)

    # Detect bright saturated eye iris colour in the upper front face (z=0.70..0.84)
    h_px, w_px = fm.shape
    r0, r1 = int(round(0.16 * h_px)), int(round(0.32 * h_px))
    c0, c1 = int(round(0.24 * w_px)), int(round(0.76 * w_px))
    roi = frgb[r0:r1, c0:c1]
    roim = fm[r0:r1, c0:c1]
    col_eye = [0.88, 0.72, 0.22]
    if roim.any():
        sat = roi.max(axis=2) - roi.min(axis=2)
        lum = roi.mean(axis=2)
        eye_px = roi[roim & (sat > 0.20) & (lum > 0.28)]
        if len(eye_px) >= 8:
            col_eye = [round(float(c), 4) for c in np.clip(np.median(eye_px, axis=0), 0.0, 1.0)]

    tail_swing = -1.0
    if back is not None:
        bm = back.mask
        _, hx = np.nonzero(bm[:bm.shape[0] // 3, :])
        _, tx = np.nonzero(bm[bm.shape[0] // 2:, :])
        if len(hx) and len(tx):
            tail_swing = -1.0 if float(tx.mean()) > float(hx.mean()) else 1.0

    params = {
        "archetype": "cat",
        "name": name or (image_path.stem + "_param"),
        "height": H,
        "proportions": {
            "body_len": round(body_len, 4),
            "body_w": round(body_w, 4),
            "head_w": round(head_w, 4),
            "tail_swing": tail_swing,
        },
        "colors": {
            "fur": col_fur,
            "chest_fur": col_chest,
            "inner_ear": [round(min(1.0, col_fur[0] * 1.7 + 0.12), 4),
                          round(min(1.0, col_fur[1] * 1.4 + 0.08), 4),
                          round(min(1.0, col_fur[2] * 1.4 + 0.08), 4)],
            "nose": [0.16, 0.12, 0.12],
            "eye": col_eye,
            "pupil": [0.02, 0.02, 0.02],
        },
    }
    (rdir / "param_spec.json").write_text(json.dumps(params, indent=2), encoding="utf-8")
    print(f"PARAM_FIT_OK {params['name']}: archetype=cat len={body_len:.2f} w={body_w:.2f} fur={col_fur} eye={col_eye}")
    return params

