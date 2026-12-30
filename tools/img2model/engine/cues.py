"""Stage 2: 2.5D Geometric Cue Extractor (exact 2D SDF, medial-axis tubular field, depth sensor).

Provides dense per-view geometric signals to the 3D volumetric SDF solver:
- `sdf_2d`: sub-pixel signed distance field in model units (negative inside, positive outside).
- `medial_radius`: local cross-section half-thickness derived from the Voronoi ridge / medial axis
  so limbs, ears, tails, and torsos inflate as round 3D volumes instead of flat EDT slabs.
- `depth`: normalized relative front-depth map in [0, 1] (higher = closer to camera), computed by
  a local ONNX monocular depth sensor (Depth Anything V2-Small, Apache-2.0, ~99 MB, ~0.5 s CPU)
  used strictly as a 2D depth sensor, with an automatic pure-math fallback if disabled/offline.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from .views import ViewPanel


@dataclass
class ViewCues:
    view: ViewPanel
    sdf_2d: np.ndarray         # (H, W) float32 in model units (negative inside)
    medial_depth: np.ndarray   # (H, W) float32 in model units (>= 0 inside: tubular half-depth)
    local_radius: np.ndarray   # (H, W) float32 in model units (constant across limb/body cross-section)
    slice_radius: np.ndarray   # (H, W) float32 in model units (per-row horizontal segment peak inward SDF)
    depth: np.ndarray          # (H, W) float32 in [0, 1] inside mask (higher = closer to camera)
    depth_source: str          # "onnx_da2s" | "math_sfs"


def compute_sdf_2d(mask: np.ndarray, height_model: float) -> np.ndarray:
    """Exact 2D Euclidean signed distance field in model units (negative inside, positive outside)."""
    h = max(1, mask.shape[0])
    px_size = height_model / float(h)
    d_out = ndimage.distance_transform_edt(~mask).astype(np.float32)
    d_in = ndimage.distance_transform_edt(mask).astype(np.float32)
    return ((d_out - d_in) * px_size).astype(np.float32)


def compute_slice_radius(sdf_2d: np.ndarray, mask: np.ndarray, height_model: float) -> np.ndarray:
    """Per-row contiguous horizontal run peak inward distance (normalizes each limb/torso slice to [0, 1])."""
    h, w = mask.shape
    rmax = np.zeros((h, w), dtype=np.float32)
    inw = np.maximum(0.0, -sdf_2d)
    min_r = max(height_model / float(max(h, 1)) * 1.5, 1e-4)
    for r in range(h):
        row = mask[r]
        if not row.any():
            continue
        padded = np.concatenate([[False], row, [False]])
        starts = np.nonzero(padded[1:] & ~padded[:-1])[0]
        ends = np.nonzero(~padded[1:] & padded[:-1])[0]
        for s, e in zip(starts, ends):
            pk = float(inw[r, s:e].max())
            rmax[r, s:e] = max(pk, min_r)
    if mask.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_distances=True, return_indices=True)
        rmax[~mask] = rmax[iy[~mask], ix[~mask]]
    rmax = ndimage.gaussian_filter(rmax, sigma=max(1.2, h * 0.008))
    return np.maximum(rmax, min_r).astype(np.float32)


def compute_medial_depth(mask: np.ndarray, height_model: float) -> tuple[np.ndarray, np.ndarray]:
    """Compute tubular 3D half-depth AND propagated local tube radius from the medial axis.

    `medial_depth` drops smoothly to 0 at the silhouette boundary (circular cross-section).
    `local_radius` stays equal to the limb/body half-width R all the way to the boundary
    (and slightly outside) so multi-view smooth-max (`smax`) rounds 45-degree visual-hull
    corners into organic circular cross-sections instead of collapsing to a boxy square!
    """
    h = max(1, mask.shape[0])
    px_size = height_model / float(h)
    d_in = ndimage.distance_transform_edt(mask).astype(np.float32)
    if d_in.max() <= 1e-4:
        z = np.zeros_like(d_in)
        return z, z

    loc_max = ndimage.maximum_filter(d_in, size=5)
    ridge = mask & (d_in >= loc_max - 0.5) & (d_in >= 2.0)
    if not ridge.any():
        ridge = mask & (d_in >= 0.5 * d_in.max())

    # Propagate ridge radius R to EVERY pixel (including boundary & exterior) via nearest ridge
    _, (iy, ix) = ndimage.distance_transform_edt(~ridge, return_distances=True, return_indices=True)
    R = np.maximum(d_in, d_in[iy, ix])
    R = ndimage.gaussian_filter(R, sigma=max(1.5, h * 0.012))
    R = np.maximum(R, d_in)

    max_r = float(np.percentile(d_in[mask], 95)) * 1.15
    R_cap = np.minimum(R, max_r)
    half_px = np.sqrt(np.maximum(0.0, d_in * np.maximum(0.0, 2.0 * R_cap - d_in)))
    half_px[~mask] = 0.0
    half_px = ndimage.gaussian_filter(half_px, sigma=max(1.0, h * 0.008)) * mask.astype(np.float32)
    return (half_px * px_size).astype(np.float32), (R_cap * px_size).astype(np.float32)


def _math_shading_depth(rgb: np.ndarray, mask: np.ndarray, medial_depth: np.ndarray) -> np.ndarray:
    """Pure-math fallback depth cue combining medial-axis roundness + soft luminance shading relief."""
    h, w = mask.shape
    lum = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]).astype(np.float32)
    if not mask.any():
        return np.zeros((h, w), dtype=np.float32)

    # Normalize medial depth to [0, 1]
    md = medial_depth.copy()
    mmax = float(md[mask].max())
    if mmax > 1e-6:
        md = md / mmax

    # High-pass soft luminance relief (brighter lit peaks slightly forward, dark creases slightly recessed)
    blur_low = ndimage.gaussian_filter(lum, sigma=max(4.0, h * 0.05))
    blur_mid = ndimage.gaussian_filter(lum, sigma=max(1.5, h * 0.012))
    relief = np.clip((blur_mid - blur_low) * 1.8, -0.35, 0.35)
    d = np.clip(0.75 * md + 0.25 * (0.5 + relief), 0.0, 1.0)
    d[~mask] = 0.0
    return d.astype(np.float32)


class _DepthSensorCache:
    session = None
    tried = False
    model_path: Path | None = None


def _get_depth_session():
    """Lazily load local ONNX Depth Anything V2-Small (~99 MB, Apache-2.0) as a 2D depth sensor."""
    if _DepthSensorCache.tried:
        return _DepthSensorCache.session
    _DepthSensorCache.tried = True
    try:
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
    except Exception:
        return None

    cache_dir = Path(os.environ.get("IMG2MODEL_CACHE", Path.home() / ".cache" / "img2model"))
    cache_dir.mkdir(parents=True, exist_ok=True)
    local_onnx = cache_dir / "depth_anything_v2_small.onnx"
    try:
        if not local_onnx.exists():
            dl = hf_hub_download(
                repo_id="onnx-community/depth-anything-v2-small",
                filename="onnx/model.onnx",
                cache_dir=str(cache_dir / "hf"),
            )
            local_onnx = Path(dl)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(str(local_onnx), sess_options=opts, providers=["CPUExecutionProvider"])
        _DepthSensorCache.session = sess
        _DepthSensorCache.model_path = local_onnx
        return sess
    except Exception as exc:
        print(f"cues: depth ONNX unavailable ({exc}); using pure-math relief fallback")
        return None


def _run_onnx_depth(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray | None:
    """Run local Depth Anything V2-Small ONNX on the padded subject crop -> normalized depth [0, 1]."""
    sess = _get_depth_session()
    if sess is None:
        return None
    h, w = mask.shape
    # Pad subject with neutral gray border (10%) so depth estimator sees clean figure context
    pad = max(16, int(max(h, w) * 0.12))
    canvas = np.full((h + 2 * pad, w + 2 * pad, 3), 0.5, dtype=np.float32)
    # Use clean rgb inside mask, neutral gray outside so background noise doesn't skew depth range
    fg_rgb = np.where(mask[:, :, None], rgb, 0.5)
    canvas[pad:pad + h, pad:pad + w] = fg_rgb

    # Depth Anything V2 expects 518x518 RGB normalized with ImageNet mean/std
    sz = 518
    pil_in = Image.fromarray(np.clip(canvas * 255.0, 0, 255).astype(np.uint8)).resize((sz, sz), Image.BICUBIC)
    x = np.asarray(pil_in, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    x = ((x - mean) / std).transpose(2, 0, 1)[None, :, :, :]

    inp_name = sess.get_inputs()[0].name
    out = sess.run(None, {inp_name: x})[0]
    pred = np.squeeze(out).astype(np.float32)
    if pred.ndim != 2:
        return None

    # Resize back to padded canvas, then crop back to exact panel shape
    pred_im = Image.fromarray(pred, mode="F").resize((w + 2 * pad, h + 2 * pad), Image.BICUBIC)
    pred_full = np.asarray(pred_im, dtype=np.float32)[pad:pad + h, pad:pad + w]

    # Normalize robustly inside foreground mask to [0, 1] (higher = closer to camera)
    vals = pred_full[mask]
    if len(vals) < 16:
        return None
    p2, p98 = float(np.percentile(vals, 2)), float(np.percentile(vals, 98))
    if p98 - p2 < 1e-5:
        return None
    norm = np.clip((pred_full - p2) / (p98 - p2), 0.0, 1.0)
    # Mild edge-preserving smooth to suppress 518->H resampling stairsteps
    norm = ndimage.gaussian_filter(norm, sigma=max(0.8, h * 0.004))
    norm[~mask] = 0.0
    return norm.astype(np.float32)


def extract_cues(view: ViewPanel, use_depth: bool = True) -> ViewCues:
    """Compute all 2.5D geometric cues for one calibrated view."""
    sdf_2d = compute_sdf_2d(view.mask, view.height_model)
    medial, local_r = compute_medial_depth(view.mask, view.height_model)
    slice_r = compute_slice_radius(sdf_2d, view.mask, view.height_model)
    depth = None
    src = "math_sfs"
    if use_depth:
        depth = _run_onnx_depth(view.rgb, view.mask)
        if depth is not None:
            src = "onnx_da2s"
    if depth is None:
        depth = _math_shading_depth(view.rgb, view.mask, medial)
    return ViewCues(
        view=view, sdf_2d=sdf_2d, medial_depth=medial,
        local_radius=local_r, slice_radius=slice_r, depth=depth, depth_source=src,
    )
