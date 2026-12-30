#!/usr/bin/env python3
"""Score a Blender render against the measured reference and build review sheets.

  * silhouette IoU (front ortho vs reference cutout, aligned by height, bottom and centre)
  * aspect ratio difference and per-height width errors (worst rows printed)
  * mean foreground colour error (rough, lighting-dependent)
  * compare.png  = reference | Blender front | silhouette overlay (red = ref only, blue = render only)
  * views.png    = all rendered views side by side

Run: python3 tools/img2model/compare.py --analysis OUT/analysis --renders OUT/model/renders --out OUT/model
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BG = (30, 33, 40)


def load_font(size: int):
    for p in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def fit_panel(img: Image.Image, size: int, bg=BG, height_frac: float = 0.86) -> Image.Image:
    """Letterbox an RGBA image onto a square panel, keeping aspect."""
    panel = Image.new("RGB", (size, size), bg)
    w, h = img.size
    scale = (size * height_frac) / h
    if w * scale > size * 0.94:
        scale = (size * 0.94) / w
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    r = img.resize((nw, nh), Image.LANCZOS)
    panel.paste(r, ((size - nw) // 2, (size - nh) // 2), r)
    return panel


def tight_crop_rgba(im: Image.Image):
    a = np.asarray(im)
    ys, xs = np.nonzero(a[:, :, 3] > 127)
    if len(xs) == 0:
        raise SystemExit("compare: empty alpha channel in image")
    return im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", type=Path, required=True, help="analysis dir (analysis.json + cutout.png)")
    ap.add_argument("--renders", type=Path, required=True, help="renders dir from build.py")
    ap.add_argument("--out", type=Path, default=None, help="where to write compare.png / views.png (default: renders parent)")
    a = ap.parse_args()
    adir = a.analysis if a.analysis.is_dir() else a.analysis.parent
    info = json.loads((adir / "analysis.json").read_text(encoding="utf-8"))
    rdir = a.renders
    out = a.out or rdir.parent
    out.mkdir(parents=True, exist_ok=True)
    Hmodel = float(info["target_height"])

    ref_im = Image.open(adir / "cutout.png").convert("RGBA")
    ref_arr = np.asarray(ref_im)
    ref_mask = ref_arr[:, :, 3] > 127
    ys, xs = np.nonzero(ref_mask)
    rx0, rx1, ry0, ry1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    rw, rh = rx1 - rx0, ry1 - ry0
    rcx = (rx0 + rx1) / 2.0

    ren_im = tight_crop_rgba(Image.open(rdir / "front.png").convert("RGBA"))
    rw2, rh2 = ren_im.size
    scale = rh / rh2
    new_w = max(1, round(rw2 * scale))
    ren_small = ren_im.resize((new_w, rh), Image.LANCZOS)

    # canvas in reference-image pixel space
    canvas = Image.new("RGBA", ref_im.size, (0, 0, 0, 0))
    px = int(round(rcx - new_w / 2.0))
    py = ry1 - rh
    canvas.paste(ren_small, (px, py))
    c_arr = np.asarray(canvas)
    ren_mask = np.zeros_like(ref_mask)
    # clip paste region
    sx0, sy0 = max(0, px), max(0, py)
    sx1, sy1 = min(ref_im.width, px + new_w), min(ref_im.height, py + rh)
    sub = c_arr[sy0:sy1, sx0:sx1, 3] > 127
    ren_mask[sy0:sy1, sx0:sx1] = sub

    inter = ref_mask & ren_mask
    union = ref_mask | ren_mask
    iou = float(inter.sum() / max(1, union.sum()))
    recall = float(inter.sum() / max(1, ref_mask.sum()))
    precision = float(inter.sum() / max(1, ren_mask.sum()))
    aspect_ref = rw / rh
    aspect_ren = rw2 / rh2

    # per-band widths in model units
    bands = 24
    rows = []
    for i in range(bands):
        zlo = i / bands; zhi = (i + 1) / bands
        rlo = max(ry0, int(np.floor(ry1 - zhi * rh)))   # top row (small y)
        rhi = min(ry1 - 1, int(np.ceil(ry1 - zlo * rh)))
        if rhi < rlo:
            continue
        def ext(mask):
            cols = np.nonzero(mask[rlo:rhi + 1, :].any(axis=0))[0]
            if len(cols) == 0:
                return None
            return (cols.min() - rcx) * Hmodel / rh, (cols.max() + 1 - rcx) * Hmodel / rh
        er = ext(ref_mask); en = ext(ren_mask)
        if er is None:
            continue
        wr = er[1] - er[0]
        wn = (en[1] - en[0]) if en else 0.0
        rows.append({
            "z": round((i + 0.5) / bands * Hmodel, 3),
            "ref_w": round(float(wr), 3), "render_w": round(float(wn), 3),
            "ref_x0": round(float(er[0]), 3), "ref_x1": round(float(er[1]), 3),
            "render_x0": round(float(en[0]), 3) if en else None,
            "render_x1": round(float(en[1]), 3) if en else None,
            "w_diff": round(float(wn - wr), 3),
        })
    worst = sorted(rows, key=lambda r: -abs(r["w_diff"]))[:6]
    worst.sort(key=lambda r: -r["z"])

    # colour error over the overlap (rough: render is lit)
    ra = ref_arr[:, :, :3].astype(np.float32)
    ca = c_arr[:, :, :3].astype(np.float32)
    if inter.sum() > 0:
        col_err = float(np.abs(ra[inter] - ca[inter]).mean())
    else:
        col_err = float("nan")

    res = {
        "front_iou": round(iou, 4), "recall_ref_covered": round(recall, 4), "precision_render_inside_ref": round(precision, 4),
        "aspect_ref": round(aspect_ref, 4), "aspect_render": round(aspect_ren, 4),
        "aspect_delta_pct": round((aspect_ren / aspect_ref - 1.0) * 100.0, 2),
        "mean_color_err_0_255": round(col_err, 2),
        "worst_rows": worst, "rows": rows,
    }

    # Optional multi-view silhouette scoring (side / back) so flat slabs cannot hide behind front IoU
    extra_scores = {}
    for vname, ref_fname, ren_fname in [
        ("side", "cutout_side.png", "side.png"),
        ("back", "cutout_back.png", "back.png"),
    ]:
        rp = adir / ref_fname
        np_ren = rdir / ren_fname
        if rp.exists() and np_ren.exists():
            r_im = tight_crop_rgba(Image.open(rp).convert("RGBA"))
            m_im = tight_crop_rgba(Image.open(np_ren).convert("RGBA"))
            rw_e, rh_e = r_im.size
            mw_e, mh_e = m_im.size
            # Align by height, bottom-centre, testing both normal and mirrored side facing
            sc_e = rh_e / max(1, mh_e)
            nw_e = max(1, round(mw_e * sc_e))
            m_res = m_im.resize((nw_e, rh_e), Image.LANCZOS)
            r_msk = np.asarray(r_im)[:, :, 3] > 127
            best_iou = -1.0
            for flip in ([False, True] if vname == "side" else [False]):
                cand_im = m_res.transpose(Image.FLIP_LEFT_RIGHT) if flip else m_res
                c_arr_e = np.asarray(cand_im)[:, :, 3] > 127
                pad_w = max(rw_e, nw_e)
                a_m = np.zeros((rh_e, pad_w), dtype=bool)
                b_m = np.zeros((rh_e, pad_w), dtype=bool)
                ox_a = (pad_w - rw_e) // 2
                ox_b = (pad_w - nw_e) // 2
                a_m[:, ox_a:ox_a + rw_e] = r_msk
                b_m[:, ox_b:ox_b + nw_e] = c_arr_e
                cur_iou = float((a_m & b_m).sum() / max(1, (a_m | b_m).sum()))
                if cur_iou > best_iou:
                    best_iou = cur_iou
            extra_scores[f"{vname}_iou"] = round(best_iou, 4)
            res[f"{vname}_iou"] = round(best_iou, 4)
    if extra_scores:
        all_ious = [iou] + list(extra_scores.values())
        res["multiview_mean_iou"] = round(float(np.mean(all_ious)), 4)

    (out / "compare.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

    # ---------------------------------------------------------------- compare.png
    P = 512
    ref_panel = fit_panel(ref_im, P)
    ren_panel = fit_panel(Image.open(rdir / "front.png").convert("RGBA"), P)
    # overlay panel in reference-image space
    ov = np.full(ref_arr.shape[:2] + (3,), BG, dtype=np.uint8)
    ov[ref_mask] = (235, 70, 70)
    ov[ren_mask] = (70, 130, 255)
    ov[inter] = (225, 240, 225)
    ov_im = Image.fromarray(ov, "RGB").resize(ref_im.size, Image.NEAREST)
    # fit overlay to 512 square
    ov_scale = min((P * 0.94) / ov_im.width, (P * 0.94) / ov_im.height)
    ov_small = ov_im.resize((max(1, round(ov_im.width * ov_scale)), max(1, round(ov_im.height * ov_scale))), Image.LANCZOS)
    ov_panel = Image.new("RGB", (P, P), BG)
    ov_panel.paste(ov_small, ((P - ov_small.width) // 2, (P - ov_small.height) // 2))

    head = 40; foot = 34
    sheet = Image.new("RGB", (P * 3, P + head + foot), (18, 20, 25))
    dr = ImageDraw.Draw(sheet)
    f1 = load_font(20); f2 = load_font(17)
    for i, (label, pnl) in enumerate([("REFERENCE", ref_panel), ("BLENDER FRONT", ren_panel), (f"OVERLAY  IoU {iou:.2f}", ov_panel)]):
        x = i * P
        sheet.paste(pnl, (x, head))
        dr.text((x + 12, 9), label, fill=(235, 238, 245), font=f1)
        if i < 2:
            dr.line([(x + P - 1, 0), (x + P - 1, head + P + foot)], fill=(45, 50, 60), width=1)
    extra_txt = ("  " + "  ".join(f"{k}={v:.2f}" for k, v in extra_scores.items())) if extra_scores else ""
    foot_txt = (f"IoU {iou:.2f}{extra_txt}  (ref covered {recall * 100:.0f}%, render inside ref {precision * 100:.0f}%)   "
                f"aspect ref {aspect_ref:.2f} vs render {aspect_ren:.2f} ({(aspect_ren / aspect_ref - 1) * 100:+.0f}%)   "
                f"colour err {col_err:.0f}/255")
    dr.text((12, head + P + 7), foot_txt, fill=(190, 196, 208), font=f2)
    sheet.save(out / "compare.png")

    # ---------------------------------------------------------------- views.png
    vnames = [v for v in ("front", "three_quarter", "side", "back") if (rdir / f"{v}.png").exists()]
    if vnames:
        vs = Image.new("RGB", (P * len(vnames), P + head), (18, 20, 25))
        dv = ImageDraw.Draw(vs)
        for i, v in enumerate(vnames):
            im = Image.open(rdir / f"{v}.png").convert("RGBA")
            vs.paste(fit_panel(im, P), (i * P, head))
            dv.text((i * P + 12, 9), v.replace("_", " ").upper(), fill=(235, 238, 245), font=f1)
        vs.save(out / "views.png")

    mv_str = (" " + " ".join(f"{k}={v:.3f}" for k, v in extra_scores.items())) if extra_scores else ""
    print(f"COMPARE front_iou={iou:.3f}{mv_str} ref_covered={recall:.3f} render_inside_ref={precision:.3f} "
          f"aspect_ref={aspect_ref:.3f} aspect_render={aspect_ren:.3f} ({(aspect_ren / aspect_ref - 1) * 100:+.1f}%) "
          f"color_err={col_err:.1f}/255")
    print("WORST HEIGHT BANDS (z  ref_w -> render_w  diff  ref_x0..x1):")
    for r in worst:
        print(f"  z={r['z']:.2f}  {r['ref_w']:.3f} -> {r['render_w']:.3f}  {r['w_diff']:+.3f}   x=[{r['ref_x0']:+.2f},{r['ref_x1']:+.2f}]")
    print(f"wrote {out / 'compare.png'} / views.png / compare.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
