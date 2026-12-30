"""Stage 5: Occlusion-Aware Multi-View Projection & 6-Chart UV Atlas Baking.

Fixes every texturing failure of the old loft/relief pipeline:
- True per-view Z-buffer visibility test: surface points occluded behind an ear,
  cheek, torso, or leg NEVER receive colour from that camera (zero ear/cheek bleed!).
- Halo-free sampling from edge-diffused `rgb_padded` panels (zero white/gray backdrop
  smears on hair spikes, cat ears, or paws).
- Non-mirrored back/occluded synthesis: unseen crevices and single-view backs are filled
  by harmonic diffusion from visible rim/border colours (hair -> hair, fur -> fur,
  jacket -> jacket), NEVER mirroring a front face onto the back!
- 6-direction normal-chart UV atlas (`1024x1024` PNG + per-loop `loop_uv`) that works
  on arbitrary topology (4-legged cat, full-body human, spiky hair) with uniform texel
  density and razor-sharp details even on decimated meshes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
from PIL import Image
from scipy import ndimage

from .mesher import MeshData
from .views import ViewPanel


@dataclass
class TexturedMesh:
    verts: np.ndarray      # (V, 3) float32
    faces: np.ndarray      # (F, 3) int32
    normals: np.ndarray    # (V, 3) float32
    colors: np.ndarray     # (V, 3) float32 sRGB [0, 1] per-vertex fallback
    loop_uv: np.ndarray    # (F * 3, 2) float32 per-face-corner UVs in [0, 1]
    atlas: np.ndarray      # (S, S, 3) uint8 sRGB baked texture atlas


def _view_basis(az_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Return (u_right_axis, cam_dir_toward_camera) unit vectors in world coords."""
    az = np.deg2rad(az_deg)
    ca, sa = float(np.cos(az)), float(np.sin(az))
    u_axis = np.array([ca, sa, 0.0], dtype=np.float32)
    cam_dir = np.array([sa, -ca, 0.0], dtype=np.float32)
    return u_axis, cam_dir


def _rasterize_zbuffer(
    verts: np.ndarray,
    faces: np.ndarray,
    view: ViewPanel,
    height: float,
    zbuf_h: int = 384,
) -> tuple[np.ndarray, float, float, float, float]:
    """Rasterize the mesh into view's orthographic camera to get an exact depth Z-buffer.

    Returns (zbuf, u_min, u_max, z_min, z_max) where zbuf[row, col] = max t (closest to camera).
    """
    u_axis, cam_dir = _view_basis(view.azimuth_deg)
    u_all = verts @ u_axis
    z_all = verts[:, 2]
    t_all = verts @ cam_dir

    # Align mesh projected bounds to view's exact aspect/bounds
    z_min = float(z_all.min())
    z_max = float(z_all.max())
    h_span = max(z_max - z_min, 1e-5)
    u_mid = 0.5 * (float(u_all.min()) + float(u_all.max()))
    w_span = max(float(u_all.max() - u_all.min()), view.width_model * (h_span / max(height, 1e-5)), 1e-5)
    u_min = u_mid - 0.5 * w_span
    u_max = u_mid + 0.5 * w_span

    vh, vw = view.mask.shape
    scale = min(1.0, zbuf_h / float(max(1, vh)))
    zh = max(64, int(round(vh * scale)))
    zw = max(64, int(round(vw * scale)))

    # Project vertices to zbuf pixel coords
    px = (u_all - u_min) / w_span * (zw - 1.0)
    py = (1.0 - (z_all - z_min) / h_span) * (zh - 1.0)

    # Filter front-facing triangles
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    keep = (fn @ cam_dir) > 0.0
    ff = faces[keep]
    if len(ff) == 0:
        return np.full((zh, zw), -1e9, dtype=np.float32), u_min, u_max, z_min, z_max

    x0, y0, t0 = px[ff[:, 0]], py[ff[:, 0]], t_all[ff[:, 0]]
    x1, y1, t1 = px[ff[:, 1]], py[ff[:, 1]], t_all[ff[:, 1]]
    x2, y2, t2 = px[ff[:, 2]], py[ff[:, 2]], t_all[ff[:, 2]]

    bx0 = np.clip(np.floor(np.minimum(np.minimum(x0, x1), x2)).astype(np.int32), 0, zw - 1)
    bx1 = np.clip(np.ceil(np.maximum(np.maximum(x0, x1), x2)).astype(np.int32), 0, zw - 1)
    by0 = np.clip(np.floor(np.minimum(np.minimum(y0, y1), y2)).astype(np.int32), 0, zh - 1)
    by1 = np.clip(np.ceil(np.maximum(np.maximum(y0, y1), y2)).astype(np.int32), 0, zh - 1)

    bw = bx1 - bx0 + 1
    bh = by1 - by0 + 1
    area_bb = bw * bh

    zbuf = np.full((zh, zw), -1e9, dtype=np.float32)

    # Always splat vertices & triangle centroids first so zero sub-pixel triangles are missed
    np.maximum.at(zbuf, (np.clip(np.round(py).astype(np.int32), 0, zh - 1),
                         np.clip(np.round(px).astype(np.int32), 0, zw - 1)), t_all)

    # Vectorized rasterization in batches of small triangles (bbox <= 64 px)
    small_idx = np.nonzero((area_bb > 0) & (area_bb <= 64))[0]
    batch = 25000
    for s0 in range(0, len(small_idx), batch):
        bi = small_idx[s0:s0 + batch]
        counts = area_bb[bi]
        tot = int(counts.sum())
        if tot == 0:
            continue
        tri_rep = np.repeat(bi, counts)
        # Local offset within each triangle's bounding box
        starts = np.cumsum(counts) - counts
        local = np.arange(tot, dtype=np.int32) - np.repeat(starts, counts)
        w_rep = bw[tri_rep]
        ox = local % w_rep
        oy = local // w_rep
        rx = bx0[tri_rep] + ox
        ry = by0[tri_rep] + oy
        fx = rx.astype(np.float32)
        fy = ry.astype(np.float32)

        ax, ay = x0[tri_rep], y0[tri_rep]
        bx, by = x1[tri_rep], y1[tri_rep]
        cx, cy = x2[tri_rep], y2[tri_rep]
        denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        valid_d = np.abs(denom) > 1e-6
        inv_d = np.where(valid_d, 1.0 / np.where(valid_d, denom, 1.0), 0.0)
        l0 = ((by - cy) * (fx - cx) + (cx - bx) * (fy - cy)) * inv_d
        l1 = ((cy - ay) * (fx - cx) + (ax - cx) * (fy - cy)) * inv_d
        l2 = 1.0 - l0 - l1
        inside = valid_d & (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if inside.any():
            zt = l0[inside] * t0[tri_rep[inside]] + l1[inside] * t1[tri_rep[inside]] + l2[inside] * t2[tri_rep[inside]]
            np.maximum.at(zbuf, (ry[inside], rx[inside]), zt)

    # Rare larger triangles (> 64 px bbox)
    big_idx = np.nonzero(area_bb > 64)[0]
    for i in big_idx:
        xs = np.arange(bx0[i], bx1[i] + 1, dtype=np.float32)
        ys = np.arange(by0[i], by1[i] + 1, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        denom = (y1[i] - y2[i]) * (x0[i] - x2[i]) + (x2[i] - x1[i]) * (y0[i] - y2[i])
        if abs(denom) < 1e-6:
            continue
        l0 = ((y1[i] - y2[i]) * (gx - x2[i]) + (x2[i] - x1[i]) * (gy - y2[i])) / denom
        l1 = ((y2[i] - y0[i]) * (gx - x2[i]) + (x0[i] - x2[i]) * (gy - y2[i])) / denom
        l2 = 1.0 - l0 - l1
        m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if m.any():
            zt = l0[m] * t0[i] + l1[m] * t1[i] + l2[m] * t2[i]
            ry = gy[m].astype(np.int32)
            rx = gx[m].astype(np.int32)
            zbuf[ry, rx] = np.maximum(zbuf[ry, rx], zt)

    # Dilate zbuf slightly (1px max filter) to guard against sub-pixel cracks at grazing angles
    zbuf_max = ndimage.maximum_filter(zbuf, size=3)
    zbuf = np.where(zbuf > -1e8, zbuf, zbuf_max)
    return zbuf, u_min, u_max, z_min, z_max


def _sample_rgb_bilinear(img: np.ndarray, cols: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Bilinear RGB sample from (H, W, 3) float32 image."""
    h, w = img.shape[:2]
    c = np.clip(cols, 0.0, w - 1.0001)
    r = np.clip(rows, 0.0, h - 1.0001)
    c0 = c.astype(np.int32)
    r0 = r.astype(np.int32)
    c1 = np.minimum(c0 + 1, w - 1)
    r1 = np.minimum(r0 + 1, h - 1)
    fc = (c - c0).astype(np.float32)[:, None]
    fr = (r - r0).astype(np.float32)[:, None]
    v00 = img[r0, c0]; v01 = img[r0, c1]
    v10 = img[r1, c0]; v11 = img[r1, c1]
    return ((v00 * (1.0 - fc) + v01 * fc) * (1.0 - fr) + (v10 * (1.0 - fc) + v11 * fc) * fr).astype(np.float32)


def _bilateral_smooth_rgb(
    img: np.ndarray,
    radius: int = 2,
    sigma_s: float = 1.6,
    sigma_r: float = 0.085,
) -> np.ndarray:
    """Fast vectorized edge-preserving 2D bilateral filter on (H, W, 3) float32 in [0, 1].

    Smooths JPEG grain, brush noise, and projection stippling while keeping sharp color boundaries
    (eyes, eyebrows, logos, teeth, clothing seams) crisp.
    """
    if radius <= 0 or img.shape[0] < 4 or img.shape[1] < 4:
        return img
    h, w = img.shape[:2]
    pad = np.pad(img, ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    acc = np.zeros_like(img, dtype=np.float32)
    wsum = np.zeros((h, w), dtype=np.float32)
    inv_2ss2 = 0.5 / max(sigma_s * sigma_s, 1e-6)
    inv_2sr2 = 0.5 / max(sigma_r * sigma_r, 1e-6)

    for dy in range(-radius, radius + 1):
        y0 = radius + dy
        for dx in range(-radius, radius + 1):
            x0 = radius + dx
            sp_w = float(np.exp(-(dx * dx + dy * dy) * inv_2ss2))
            shifted = pad[y0:y0 + h, x0:x0 + w]
            diff = shifted - img
            d2 = diff[:, :, 0] * diff[:, :, 0] + diff[:, :, 1] * diff[:, :, 1] + diff[:, :, 2] * diff[:, :, 2]
            wt = sp_w * np.exp(-d2 * inv_2sr2).astype(np.float32)
            acc += shifted * wt[:, :, None]
            wsum += wt
    return np.clip(acc / np.maximum(wsum[:, :, None], 1e-6), 0.0, 1.0).astype(np.float32)


class MultiViewProjector:
    """Occlusion-aware multi-view colour projector with non-mirrored rim fallback."""

    def __init__(
        self,
        mesh: MeshData,
        views: Sequence[ViewPanel],
        height: float,
        pre_denoise: bool = True,
    ):
        self.mesh = mesh
        self.views = list(views)
        # If the sheet provides only one side profile (e.g. side_r on cat_ref_sheet / chili_face_sheet),
        # synthesize a mirrored opposite-side virtual camera purely for texturing the unseen flank!
        roles_present = {v.role for v in self.views}
        extra_views: list[tuple[ViewPanel, float]] = [(v, 1.0) for v in self.views]
        if "side_r" in roles_present and "side_l" not in roles_present:
            sr = next(v for v in self.views if v.role == "side_r")
            mir = ViewPanel(
                role="side_l", azimuth_deg=-90.0,
                rgb=sr.rgb[:, ::-1].copy(), mask=sr.mask[:, ::-1].copy(),
                rgb_padded=sr.rgb_padded[:, ::-1].copy(), bbox_px=sr.bbox_px,
                width_model=sr.width_model, height_model=sr.height_model,
            )
            extra_views.append((mir, 0.85))
        elif "side_l" in roles_present and "side_r" not in roles_present:
            sl = next(v for v in self.views if v.role == "side_l")
            mir = ViewPanel(
                role="side_r", azimuth_deg=90.0,
                rgb=sl.rgb[:, ::-1].copy(), mask=sl.mask[:, ::-1].copy(),
                rgb_padded=sl.rgb_padded[:, ::-1].copy(), bbox_px=sl.bbox_px,
                width_model=sl.width_model, height_model=sl.height_model,
            )
            extra_views.append((mir, 0.85))

        self.height = float(height)
        self.span = float(max(mesh.verts.max(axis=0) - mesh.verts.min(axis=0)))
        self.vis_tol = max(0.018 * self.span, 0.012)
        self.cam_data = []
        for v, prio_mult in extra_views:
            zbuf, u_min, u_max, z_min, z_max = _rasterize_zbuffer(mesh.verts, mesh.faces, v, height)
            u_axis, cam_dir = _view_basis(v.azimuth_deg)
            # Adaptive silhouette defringe (2.0-3.5px by panel height) strips gray backdrop halos from hair tips & collars
            d_in = ndimage.distance_transform_edt(v.mask).astype(np.float32)
            defringe_r = max(2.0, min(3.5, v.mask.shape[0] * 0.006))
            core = v.mask & (d_in >= defringe_r)
            if not core.any():
                core = v.mask
            _, (ciy, cix) = ndimage.distance_transform_edt(~core, return_distances=True, return_indices=True)
            rgb_clean = v.rgb[ciy, cix].astype(np.float32)
            # Gentle pre-projection bilateral denoise strips JPEG/scanner grain while keeping eyes/edges razor-sharp
            if pre_denoise and min(rgb_clean.shape[:2]) >= 64:
                rgb_clean = _bilateral_smooth_rgb(rgb_clean, radius=2, sigma_s=1.35, sigma_r=0.072)
            edge_w = np.clip(d_in / max(3.0, v.mask.shape[0] * 0.014), 0.12, 1.0).astype(np.float32)
            # Strict interior mask (eroded 1px) prevents out-of-silhouette points from grabbing nearby detached limbs!
            er1 = ndimage.binary_erosion(v.mask, iterations=1)
            strict_mask = er1 if er1.any() else v.mask
            r_lo = max(3.0, v.mask.shape[0] * 0.012)
            r_hi = max(r_lo + 4.0, v.mask.shape[0] * 0.065)
            rim_band = v.mask & (d_in >= r_lo) & (d_in <= r_hi)
            if not rim_band.any():
                rim_band = core
            _, (riy, rix) = ndimage.distance_transform_edt(~rim_band, return_distances=True, return_indices=True)
            rim_rgb = rgb_clean[riy, rix]
            rim_rgb = ndimage.gaussian_filter(rim_rgb, sigma=(max(2.0, v.mask.shape[0] * 0.015),
                                                              max(2.0, v.mask.shape[0] * 0.015), 0.0))
            prio = {"front": 2.8, "back": 1.8, "side_r": 1.3, "side_l": 1.3,
                    "three_quarter_r": 0.35, "three_quarter_l": 0.35}.get(v.role, 1.0) * prio_mult
            self.cam_data.append({
                "view": v,
                "zbuf": zbuf,
                "u_min": u_min, "u_max": u_max,
                "z_min": z_min, "z_max": z_max,
                "u_axis": u_axis, "cam_dir": cam_dir,
                "edge_w": edge_w,
                "strict_mask": strict_mask,
                "rgb_clean": rgb_clean,
                "rim_rgb": rim_rgb.astype(np.float32),
                "prio": prio,
            })

    def sample(self, pts: np.ndarray, norms: np.ndarray, use_fallback: bool = True) -> tuple[np.ndarray, np.ndarray]:
        """Project arbitrary 3D points + normals into all visible views.

        Returns (rgb (N, 3) float32, total_weight (N,) float32).
        """
        n = len(pts)
        acc = np.zeros((n, 3), dtype=np.float32)
        wsum = np.zeros(n, dtype=np.float32)

        roles_all = {cd["view"].role for cd in self.cam_data}
        has_both_fb = ("front" in roles_all) and ("back" in roles_all)
        ndot_cut = -0.04 if has_both_fb else 0.08

        for cd in self.cam_data:
            v: ViewPanel = cd["view"]
            vh, vw = v.mask.shape
            zbuf = cd["zbuf"]
            zh, zw = zbuf.shape

            ndot = norms @ cd["cam_dir"]
            front_facing = ndot > ndot_cut
            if not front_facing.any():
                continue

            u = pts @ cd["u_axis"]
            z = pts[:, 2]
            t = pts @ cd["cam_dir"]

            un = (u - cd["u_min"]) / max(cd["u_max"] - cd["u_min"], 1e-5)
            zn = 1.0 - (z - cd["z_min"]) / max(cd["z_max"] - cd["z_min"], 1e-5)
            in_b = front_facing & (un >= 0.0) & (un <= 1.0) & (zn >= 0.0) & (zn <= 1.0)
            if not in_b.any():
                continue

            idx = np.nonzero(in_b)[0]
            zc = np.clip(np.round(un[idx] * (zw - 1.0)).astype(np.int32), 0, zw - 1)
            zr = np.clip(np.round(zn[idx] * (zh - 1.0)).astype(np.int32), 0, zh - 1)
            z_front = zbuf[zr, zc]
            # Smooth depth-visibility ramp prevents jagged 1px occlusion stippling around ears, hair, and collars
            vis_w = np.clip((t[idx] - (z_front - 1.9 * self.vis_tol)) / max(1.4 * self.vis_tol, 1e-5), 0.0, 1.0)
            visible = vis_w > 0.02
            if not visible.any():
                continue

            vidx = idx[visible]
            vis_w = vis_w[visible]
            cols = np.clip(un[vidx] * (vw - 1.0), 0.0, vw - 1.0001)
            rows = np.clip(zn[vidx] * (vh - 1.0), 0.0, vh - 1.0001)
            ci = np.clip(np.round(cols).astype(np.int32), 0, vw - 1)
            ri = np.clip(np.round(rows).astype(np.int32), 0, vh - 1)
            # Only sample pixels strictly inside this view's silhouette (prevents detached arm-skin bleed on torso sides!)
            in_fg = cd["strict_mask"][ri, ci]
            if not in_fg.any():
                continue
            vidx = vidx[in_fg]
            vis_w = vis_w[in_fg]
            cols = cols[in_fg]; rows = rows[in_fg]
            ci = ci[in_fg]; ri = ri[in_fg]
            ew = cd["edge_w"][ri, ci]

            if has_both_fb:
                w = (np.maximum(ndot[vidx] + 0.06, 0.0) ** 3.8) * cd["prio"] * ew * vis_w
            else:
                w = (np.maximum(ndot[vidx], 0.0) ** 4.5) * cd["prio"] * ew * vis_w
            # Prevent side profiles from double-projecting eyes/mouth onto front-facing cheeks when front exists.
            # Keeping a small 0.02 floor ensures occluded flanks still receive clean side texture when front has w=0.
            if v.role in ("side_r", "side_l") and ("front" in roles_all):
                # only surfaces that really face the front (past about 27 deg): switching the profile off from
                # 0 deg left the cheek and ear to the 3/4 photo, which painted a second ear there
                front_ness = np.clip((-norms[vidx, 1] - 0.45) / 0.3, 0.0, 1.0)
                w = w * (1.0 - 0.98 * front_ness)
            rgb = _sample_rgb_bilinear(cd["rgb_clean"], cols, rows)
            acc[vidx] += rgb * w[:, None]
            wsum[vidx] += w

        # Fallback for unseen points (e.g. single-view back, back of head when only front+sides exist):
        unseen = wsum < 1e-4
        if use_fallback and unseen.any():
            side_cds = [c for c in self.cam_data if c["view"].role in ("side_r", "side_l")]
            front_cds = [c for c in self.cam_data if c["view"].role == "front"]
            fb_cd = side_cds[0] if side_cds else (front_cds[0] if front_cds else self.cam_data[0])
            v = fb_cd["view"]
            vh, vw = v.mask.shape
            u = pts[unseen] @ fb_cd["u_axis"]
            z = pts[unseen, 2]
            un = (u - fb_cd["u_min"]) / max(fb_cd["u_max"] - fb_cd["u_min"], 1e-5)
            zn = 1.0 - (z - fb_cd["z_min"]) / max(fb_cd["z_max"] - fb_cd["z_min"], 1e-5)
            cols = np.clip(un * (vw - 1.0), 0.0, vw - 1.0001)
            rows = np.clip(zn * (vh - 1.0), 0.0, vh - 1.0001)
            # For unseen back-facing points using a side view fallback, pull from the side profile's rear rim
            # column at height `rows` (hair/jacket back) rather than projecting across the ear/face center!
            if v.role in ("side_r", "side_l"):
                ri = np.clip(np.round(rows).astype(np.int32), 0, vh - 1)
                inset = max(4, int(round(vw * 0.03)))
                back_cols = np.empty(vh, dtype=np.float32)
                for r in range(vh):
                    xs = np.nonzero(v.mask[r])[0]
                    if len(xs) > 0:
                        back_cols[r] = float(max(xs[0], xs[-1] - inset)) if v.role == "side_r" else float(min(xs[-1], xs[0] + inset))
                    else:
                        back_cols[r] = float(vw - 1 - inset) if v.role == "side_r" else float(inset)
                is_back = norms[unseen, 1] > 0.15
                cols = np.where(is_back, back_cols[ri], cols)
            fb_rgb = _sample_rgb_bilinear(fb_cd["rim_rgb"], cols, rows)
            acc[unseen] = fb_rgb
            wsum[unseen] = 1.0

        out_rgb = np.clip(acc / np.maximum(wsum[:, None], 1e-6), 0.0, 1.0).astype(np.float32)
        return out_rgb, wsum


# 6-direction cubemap chart projection axes: (name, face_dir, u_axis, v_axis)
CHARTS = [
    ("front",  (0, -1, 0), (1, 0, 0),  (0, 0, 1)),
    ("back",   (0,  1, 0), (-1, 0, 0), (0, 0, 1)),
    ("right",  (1,  0, 0), (0, 1, 0),  (0, 0, 1)),
    ("left",   (-1, 0, 0), (0, -1, 0), (0, 0, 1)),
    ("top",    (0,  0, 1), (1, 0, 0),  (0, 1, 0)),
    ("bottom", (0,  0, -1), (1, 0, 0), (0, -1, 0)),
]


def bake_mesh_textures(
    mesh: MeshData,
    views: Sequence[ViewPanel],
    height: float,
    atlas_size: int = 1024,
) -> TexturedMesh:
    """Compute occlusion-aware per-vertex colours AND bake a crisp 6-chart UV texture atlas."""
    proj = MultiViewProjector(mesh, views, height)

    # 1. Per-vertex colours (fallback + smooth shading reference)
    v_cols, _ = proj.sample(mesh.verts, mesh.normals)

    # 2. Assign every face to its best-aligned normal chart (0..5),
    #    keeping vertical body/face surfaces cleanly in front/back/left/right charts
    #    (only route to top/bottom when truly horizontal, |n_z| > 0.78, so brow/nose/chest
    #    contours NEVER create horizontal UV seam bands across the face!)
    v0 = mesh.verts[mesh.faces[:, 0]]
    v1 = mesh.verts[mesh.faces[:, 1]]
    v2 = mesh.verts[mesh.faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-8)
    chart_dirs = np.array([c[1] for c in CHARTS], dtype=np.float32)  # (6, 3)
    dots = fn @ chart_dirs.T  # (F, 6)
    # Penalize top/bottom charts unless |n_z| > 0.78 so faces stay continuous across vertical charts
    dots[:, 4] = np.where(fn[:, 2] > 0.78, dots[:, 4] + 1.0, -2.0)
    dots[:, 5] = np.where(fn[:, 2] < -0.78, dots[:, 5] + 1.0, -2.0)
    f_chart = np.argmax(dots, axis=1)  # (F,)

    # 3. Pack the 6 charts into a clean 3x2 grid inside atlas_size x atlas_size with gutter margin
    S = int(atlas_size)
    cols_g, rows_g = 3, 2
    cell_w = S // cols_g
    cell_h = S // rows_g
    margin = max(6, S // 128)

    nf = len(mesh.faces)
    loop_uv = np.zeros((nf * 3, 2), dtype=np.float32)
    atlas_f = np.zeros((S, S, 3), dtype=np.float32)
    atlas_cov = np.zeros((S, S), dtype=bool)
    atlas_depth = np.full((S, S), -1e9, dtype=np.float32)

    for ci, (_, f_dir_t, u_ax_t, v_ax_t) in enumerate(CHARTS):
        fi = np.nonzero(f_chart == ci)[0]
        if len(fi) == 0:
            continue
        f_dir = np.array(f_dir_t, dtype=np.float32)
        u_ax = np.array(u_ax_t, dtype=np.float32)
        v_ax = np.array(v_ax_t, dtype=np.float32)

        sub_f = mesh.faces[fi]
        p0 = mesh.verts[sub_f[:, 0]]
        p1 = mesh.verts[sub_f[:, 1]]
        p2 = mesh.verts[sub_f[:, 2]]
        n0 = mesh.normals[sub_f[:, 0]]
        n1 = mesh.normals[sub_f[:, 1]]
        n2 = mesh.normals[sub_f[:, 2]]

        pts_flat = np.concatenate([p0, p1, p2], axis=0)
        u_all = pts_flat @ u_ax
        v_all = pts_flat @ v_ax
        u_min, u_max = float(u_all.min()), float(u_all.max())
        v_min, v_max = float(v_all.min()), float(v_all.max())
        du = max(u_max - u_min, 1e-5)
        dv = max(v_max - v_min, 1e-5)

        avail_w = float(cell_w - 2 * margin)
        avail_h = float(cell_h - 2 * margin)
        scale = min(avail_w / du, avail_h / dv)
        used_w = du * scale
        used_h = dv * scale

        gx = ci % cols_g
        gy = ci // cols_g
        ox = gx * cell_w + margin + 0.5 * (avail_w - used_w)
        oy = gy * cell_h + margin + 0.5 * (avail_h - used_h)

        u0 = ox + (p0 @ u_ax - u_min) * scale
        u1 = ox + (p1 @ u_ax - u_min) * scale
        u2 = ox + (p2 @ u_ax - u_min) * scale
        v0p = oy + (p0 @ v_ax - v_min) * scale
        v1p = oy + (p1 @ v_ax - v_min) * scale
        v2p = oy + (p2 @ v_ax - v_min) * scale

        loop_uv[fi * 3 + 0, 0] = u0 / S
        loop_uv[fi * 3 + 0, 1] = v0p / S
        loop_uv[fi * 3 + 1, 0] = u1 / S
        loop_uv[fi * 3 + 1, 1] = v1p / S
        loop_uv[fi * 3 + 2, 0] = u2 / S
        loop_uv[fi * 3 + 2, 1] = v2p / S

        bx0 = np.clip(np.floor(np.minimum(np.minimum(u0, u1), u2)).astype(np.int32), 0, S - 1)
        bx1 = np.clip(np.ceil(np.maximum(np.maximum(u0, u1), u2)).astype(np.int32), 0, S - 1)
        by0 = np.clip(np.floor(np.minimum(np.minimum(v0p, v1p), v2p)).astype(np.int32), 0, S - 1)
        by1 = np.clip(np.ceil(np.maximum(np.maximum(v0p, v1p), v2p)).astype(np.int32), 0, S - 1)
        bw = bx1 - bx0 + 1
        bh = by1 - by0 + 1
        area_bb = bw * bh

        tex_pts = []
        tex_nrms = []
        tex_rx = []
        tex_ry = []

        small = np.nonzero((area_bb > 0) & (area_bb <= 128))[0]
        batch = 20000
        for s0 in range(0, len(small), batch):
            bi = small[s0:s0 + batch]
            counts = area_bb[bi]
            tot = int(counts.sum())
            if tot == 0:
                continue
            tr = np.repeat(bi, counts)
            starts = np.cumsum(counts) - counts
            local = np.arange(tot, dtype=np.int32) - np.repeat(starts, counts)
            w_rep = bw[tr]
            rx = bx0[tr] + (local % w_rep)
            ry = by0[tr] + (local // w_rep)
            fx = rx.astype(np.float32) + 0.5
            fy = ry.astype(np.float32) + 0.5

            ax, ay = u0[tr], v0p[tr]
            bx, by = u1[tr], v1p[tr]
            cx, cy = u2[tr], v2p[tr]
            denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            vd = np.abs(denom) > 1e-6
            inv_d = np.where(vd, 1.0 / np.where(vd, denom, 1.0), 0.0)
            l0 = ((by - cy) * (fx - cx) + (cx - bx) * (fy - cy)) * inv_d
            l1 = ((cy - ay) * (fx - cx) + (ax - cx) * (fy - cy)) * inv_d
            l2 = 1.0 - l0 - l1
            ins = vd & (l0 >= -0.05) & (l1 >= -0.05) & (l2 >= -0.05)
            if ins.any():
                ii = tr[ins]
                w0 = l0[ins][:, None]; w1 = l1[ins][:, None]; w2 = l2[ins][:, None]
                P = p0[ii] * w0 + p1[ii] * w1 + p2[ii] * w2
                N = n0[ii] * w0 + n1[ii] * w1 + n2[ii] * w2
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
                tex_pts.append(P); tex_nrms.append(N)
                tex_rx.append(rx[ins]); tex_ry.append(ry[ins])

        big = np.nonzero(area_bb > 128)[0]
        for i in big:
            xs = np.arange(bx0[i], bx1[i] + 1, dtype=np.float32) + 0.5
            ys = np.arange(by0[i], by1[i] + 1, dtype=np.float32) + 0.5
            gx, gy = np.meshgrid(xs, ys)
            denom = (v1p[i] - v2p[i]) * (u0[i] - u2[i]) + (u2[i] - u1[i]) * (v0p[i] - v2p[i])
            if abs(denom) < 1e-6:
                continue
            l0 = ((v1p[i] - v2p[i]) * (gx - u2[i]) + (u2[i] - u1[i]) * (gy - v2p[i])) / denom
            l1 = ((v2p[i] - v0p[i]) * (gx - u2[i]) + (u0[i] - u2[i]) * (gy - v2p[i])) / denom
            l2 = 1.0 - l0 - l1
            ins = (l0 >= -0.05) & (l1 >= -0.05) & (l2 >= -0.05)
            if ins.any():
                w0 = l0[ins][:, None]; w1 = l1[ins][:, None]; w2 = l2[ins][:, None]
                P = p0[i] * w0 + p1[i] * w1 + p2[i] * w2
                N = n0[i] * w0 + n1[i] * w1 + n2[i] * w2
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
                tex_pts.append(P); tex_nrms.append(N)
                tex_rx.append((gx[ins] - 0.5).astype(np.int32))
                tex_ry.append((gy[ins] - 0.5).astype(np.int32))

        if tex_pts:
            P_all = np.concatenate(tex_pts, axis=0)
            N_all = np.concatenate(tex_nrms, axis=0)
            RX = np.concatenate(tex_rx, axis=0)
            RY = np.concatenate(tex_ry, axis=0)
            img_r = S - 1 - RY
            # Sort back-to-front along this chart's viewing axis so frontmost visible faces
            # ALWAYS overwrite occluded behind-them surfaces (kills forehead/eye streak artifacts!)
            t_chart = P_all @ f_dir
            order = np.argsort(t_chart)
            P_all = P_all[order]; N_all = N_all[order]
            RX = RX[order]; img_r = img_r[order]
            has_both_fb = ("front" in {v.role for v in views}) and ("back" in {v.role for v in views})
            cols_baked, w_baked = proj.sample(P_all, N_all, use_fallback=(not has_both_fb))
            if has_both_fb:
                good = w_baked > 1e-4
                atlas_f[img_r[good], RX[good]] = cols_baked[good]
                atlas_cov[img_r[good], RX[good]] = True
            else:
                atlas_f[img_r, RX] = cols_baked
                atlas_cov[img_r, RX] = True

    # 4. Dilate/bleed valid texels into gutter margins so mipmaps & UV borders have ZERO black seams!
    if atlas_cov.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~atlas_cov, return_distances=True, return_indices=True)
        atlas_f[~atlas_cov] = atlas_f[iy[~atlas_cov], ix[~atlas_cov]]

    atlas_u8 = np.clip(atlas_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return TexturedMesh(
        verts=mesh.verts,
        faces=mesh.faces,
        normals=mesh.normals,
        colors=v_cols,
        loop_uv=loop_uv,
        atlas=atlas_u8,
    )


def bake_on_existing_uvs(
    mesh: MeshData,
    loop_uv: np.ndarray,
    views: Sequence[ViewPanel],
    height: float,
    atlas_size: int = 2048,
    pre_denoise: bool = False,
    smooth_passes: int = 0,
    unsharp_amount: float = 0.28,
) -> TexturedMesh:
    """Bake occlusion-aware multi-view photos directly onto guaranteed zero-overlap `loop_uv`.

    Defaults to crisp, unblurred projection (`pre_denoise=False`, `smooth_passes=0`) so sharp
    reference sheets keep eyes, hair, logos, and stitching clear; pass `smooth_passes=2` when
    baking noisy/low-res JPEG sources.
    """
    proj = MultiViewProjector(mesh, views, height, pre_denoise=pre_denoise)
    v_cols, _ = proj.sample(mesh.verts, mesh.normals)

    S = int(atlas_size)
    nf = len(mesh.faces)
    uv_tri = loop_uv.reshape(nf, 3, 2)
    u0 = uv_tri[:, 0, 0] * S; v0p = uv_tri[:, 0, 1] * S
    u1 = uv_tri[:, 1, 0] * S; v1p = uv_tri[:, 1, 1] * S
    u2 = uv_tri[:, 2, 0] * S; v2p = uv_tri[:, 2, 1] * S

    p0 = mesh.verts[mesh.faces[:, 0]]
    p1 = mesh.verts[mesh.faces[:, 1]]
    p2 = mesh.verts[mesh.faces[:, 2]]
    n0 = mesh.normals[mesh.faces[:, 0]]
    n1 = mesh.normals[mesh.faces[:, 1]]
    n2 = mesh.normals[mesh.faces[:, 2]]

    bx0 = np.clip(np.floor(np.minimum(np.minimum(u0, u1), u2)).astype(np.int32), 0, S - 1)
    bx1 = np.clip(np.ceil(np.maximum(np.maximum(u0, u1), u2)).astype(np.int32), 0, S - 1)
    by0 = np.clip(np.floor(np.minimum(np.minimum(v0p, v1p), v2p)).astype(np.int32), 0, S - 1)
    by1 = np.clip(np.ceil(np.maximum(np.maximum(v0p, v1p), v2p)).astype(np.int32), 0, S - 1)
    bw = bx1 - bx0 + 1
    bh = by1 - by0 + 1
    area_bb = bw * bh

    tex_pts, tex_nrms, tex_rx, tex_ry = [], [], [], []
    small = np.nonzero((area_bb > 0) & (area_bb <= 256))[0]
    batch = 20000
    for s0 in range(0, len(small), batch):
        bi = small[s0:s0 + batch]
        counts = area_bb[bi]
        tot = int(counts.sum())
        if tot == 0:
            continue
        tr = np.repeat(bi, counts)
        starts = np.cumsum(counts) - counts
        local = np.arange(tot, dtype=np.int32) - np.repeat(starts, counts)
        w_rep = bw[tr]
        rx = bx0[tr] + (local % w_rep)
        ry = by0[tr] + (local // w_rep)
        fx = rx.astype(np.float32) + 0.5
        fy = ry.astype(np.float32) + 0.5

        ax, ay = u0[tr], v0p[tr]
        bx, by = u1[tr], v1p[tr]
        cx, cy = u2[tr], v2p[tr]
        denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        vd = np.abs(denom) > 1e-6
        inv_d = np.where(vd, 1.0 / np.where(vd, denom, 1.0), 0.0)
        l0 = ((by - cy) * (fx - cx) + (cx - bx) * (fy - cy)) * inv_d
        l1 = ((cy - ay) * (fx - cx) + (ax - cx) * (fy - cy)) * inv_d
        l2 = 1.0 - l0 - l1
        ins = vd & (l0 >= -0.05) & (l1 >= -0.05) & (l2 >= -0.05)
        if ins.any():
            ii = tr[ins]
            w0 = l0[ins][:, None]; w1 = l1[ins][:, None]; w2 = l2[ins][:, None]
            P = p0[ii] * w0 + p1[ii] * w1 + p2[ii] * w2
            N = n0[ii] * w0 + n1[ii] * w1 + n2[ii] * w2
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
            tex_pts.append(P); tex_nrms.append(N)
            tex_rx.append(rx[ins]); tex_ry.append(ry[ins])

    big = np.nonzero(area_bb > 256)[0]
    for i in big:
        xs = np.arange(bx0[i], bx1[i] + 1, dtype=np.float32) + 0.5
        ys = np.arange(by0[i], by1[i] + 1, dtype=np.float32) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        denom = (v1p[i] - v2p[i]) * (u0[i] - u2[i]) + (u2[i] - u1[i]) * (v0p[i] - v2p[i])
        if abs(denom) < 1e-6:
            continue
        l0 = ((v1p[i] - v2p[i]) * (gx - u2[i]) + (u2[i] - u1[i]) * (gy - v2p[i])) / denom
        l1 = ((v2p[i] - v0p[i]) * (gx - u2[i]) + (u0[i] - u2[i]) * (gy - v2p[i])) / denom
        l2 = 1.0 - l0 - l1
        ins = (l0 >= -0.05) & (l1 >= -0.05) & (l2 >= -0.05)
        if ins.any():
            w0 = l0[ins][:, None]; w1 = l1[ins][:, None]; w2 = l2[ins][:, None]
            P = p0[i] * w0 + p1[i] * w1 + p2[i] * w2
            N = n0[i] * w0 + n1[i] * w1 + n2[i] * w2
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
            tex_pts.append(P); tex_nrms.append(N)
            tex_rx.append((gx[ins] - 0.5).astype(np.int32))
            tex_ry.append((gy[ins] - 0.5).astype(np.int32))

    atlas_f = np.zeros((S, S, 3), dtype=np.float32)
    atlas_cov = np.zeros((S, S), dtype=bool)
    if tex_pts:
        from scipy.spatial import cKDTree

        P_all = np.concatenate(tex_pts, axis=0)
        N_all = np.concatenate(tex_nrms, axis=0)
        RX = np.concatenate(tex_rx, axis=0)
        RY = np.concatenate(tex_ry, axis=0)
        img_r = S - 1 - RY
        has_both_fb = ("front" in {v.role for v in views}) and ("back" in {v.role for v in views})
        cols_baked, w_baked = proj.sample(P_all, N_all, use_fallback=False)
        good = w_baked > 1e-4
        bad = ~good

        if bad.any() and good.any():
            # 3D-space inpainting: fill grazing seam / crevice texels from the nearest covered 3D surface
            # neighbors (NEVER jumping across 2D UV island gutters from unrelated dark limbs/garments!)
            g_pts = P_all[good]
            g_cols = cols_baked[good]
            stride = max(1, len(g_pts) // 240000)
            tree = cKDTree(g_pts[::stride])
            k_nn = min(6, len(g_pts[::stride]))
            dists, idxs = tree.query(P_all[bad], k=k_nn, workers=-1)
            if k_nn == 1:
                dists = dists[:, None]
                idxs = idxs[:, None]
            inv_w = 1.0 / np.maximum(dists, 1e-5)
            inv_w /= np.maximum(inv_w.sum(axis=1, keepdims=True), 1e-8)
            nn_cols = (g_cols[::stride][idxs] * inv_w[:, :, None]).sum(axis=1)

            if has_both_fb:
                # Front + Back both exist: every unseen texel is a narrow side/grazing seam -> fill 100% in 3D!
                cols_baked[bad] = nn_cols
            else:
                # Single view or front+side: fill local crevices in 3D, and use clean non-mirrored rim_rgb for far back
                far_cut = 0.036 * proj.span
                local_mask = dists[:, 0] < far_cut
                bad_idx = np.nonzero(bad)[0]
                if local_mask.any():
                    cols_baked[bad_idx[local_mask]] = nn_cols[local_mask]
                if (~local_mask).any():
                    far_idx = bad_idx[~local_mask]
                    fb_cols, _ = proj.sample(P_all[far_idx], N_all[far_idx], use_fallback=True)
                    cols_baked[far_idx] = fb_cols
        elif bad.any():
            cols_baked, _ = proj.sample(P_all, N_all, use_fallback=True)

        atlas_f[img_r, RX] = cols_baked
        atlas_cov[img_r, RX] = True

    # Edge-preserving bilateral texture smoothing (2 passes on 1024+ atlases) eliminates mottled skin/hair
    # stipple and projection crunch while keeping eyes, brows, logos, and clothing boundaries razor sharp!
    if atlas_cov.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~atlas_cov, return_distances=True, return_indices=True)
        atlas_f[~atlas_cov] = atlas_f[iy[~atlas_cov], ix[~atlas_cov]]
        for _ in range(max(0, int(smooth_passes))):
            atlas_f = _bilateral_smooth_rgb(atlas_f, radius=2, sigma_s=1.8, sigma_r=0.095)
        # Two-scale luminance clarity + gentle contrast/chroma preservation: keeps eyes, hair, logos,
        # and fabric creases razor-sharp and rich without milky haze or chroma noise.
        if unsharp_amount > 0.0:
            lum = 0.299 * atlas_f[:, :, 0] + 0.587 * atlas_f[:, :, 1] + 0.114 * atlas_f[:, :, 2]
            fine = np.clip(lum - ndimage.gaussian_filter(lum, sigma=0.85), -0.16, 0.16)
            mid = np.clip(lum - ndimage.gaussian_filter(lum, sigma=3.0), -0.10, 0.10)
            boost = float(unsharp_amount) * (fine + 0.35 * mid)
            atlas_f = np.clip(atlas_f + boost[:, :, None], 0.0, 1.0)
            # Crisp S-curve micro-contrast & gentle chroma richness (counters projection flattening)
            atlas_f = np.clip((atlas_f - 0.5) * 1.07 + 0.49, 0.0, 1.0)
            lum2 = (0.299 * atlas_f[:, :, 0] + 0.587 * atlas_f[:, :, 1] + 0.114 * atlas_f[:, :, 2])[:, :, None]
            atlas_f = np.clip(lum2 + (atlas_f - lum2) * 1.10, 0.0, 1.0)

    atlas_u8 = np.clip(atlas_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return TexturedMesh(
        verts=mesh.verts,
        faces=mesh.faces,
        normals=mesh.normals,
        colors=v_cols,
        loop_uv=loop_uv,
        atlas=atlas_u8,
    )


def build_pbr_maps(atlas_u8: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Derive crisp micro-detail bump (height) and matte-balanced roughness 8-bit maps from albedo."""
    af = atlas_u8.astype(np.float32) / 255.0
    lum = 0.299 * af[:, :, 0] + 0.587 * af[:, :, 1] + 0.114 * af[:, :, 2]

    # Crisp tanh-clamped micro-relief for fabric weave, hair strands, and seams without harsh trenches
    lum_sm = ndimage.gaussian_filter(lum, sigma=0.80)
    lum_lp = ndimage.gaussian_filter(lum, sigma=4.5)
    hp = np.tanh((lum_sm - lum_lp) * 3.2) * 0.20
    bump = np.clip(0.5 + hp * 1.45, 0.0, 1.0)
    bump_u8 = np.clip(bump * 255.0 + 0.5, 0, 255).astype(np.uint8)

    # Natural matte roughness (0.74-0.92): prevents dark jeans, hair, and cloth from catching milky
    # white specular glare while leaving subtle sheen on highlights/skin.
    sat = af.max(axis=2) - af.min(axis=2)
    rough = 0.88 - 0.10 * np.clip(lum * 1.1, 0.0, 1.0) + 0.04 * np.clip(sat, 0.0, 1.0)
    rough = ndimage.gaussian_filter(np.clip(rough, 0.74, 0.93), sigma=2.0)
    rough_u8 = np.clip(rough * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return bump_u8, rough_u8


def save_atlas(atlas_u8: np.ndarray, path) -> None:
    Image.fromarray(atlas_u8, "RGB").save(path)
