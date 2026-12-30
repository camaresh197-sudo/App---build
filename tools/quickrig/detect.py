"""Landmark detection for the quick-rig engine.

Order of evidence (first hit wins, later fills gaps):
  1. Explicit --landmarks JSON joint overrides (world coords).
  2. Named joint/segment parts (e.g. knee_l_1, thigh_L, upperarm_L, pelvis, neck,
     head) - typical for multi-part / kitbashed / GLB models.
  3. Silhouette heuristics on the whole point cloud (T/A pose arms, leg gap,
     anthropometric fallback: Drillis & Contini / Winter fractions of height).
"""
import re
import math

import numpy as np
from mathutils import Vector


def _tokens(name):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    low = spaced.lower()
    toks = re.findall(r"[a-z]+", low)
    return toks, "".join(toks)


class Part:
    __slots__ = ("obj", "name", "tokens", "joined", "verts", "centroid", "bmin",
                 "bmax", "nverts", "diag", "side")

    def __init__(self, obj, verts):
        self.obj = obj
        self.name = obj.name
        self.tokens, self.joined = _tokens(obj.name)
        self.verts = verts
        self.nverts = len(verts)
        self.centroid = verts.mean(axis=0)
        self.bmin = verts.min(axis=0)
        self.bmax = verts.max(axis=0)
        self.diag = float(np.linalg.norm(self.bmax - self.bmin))
        self.side = ""

    def has(self, *words):
        return any(w in self.tokens or w == self.joined for w in words)


def _tok_has(part, *words):
    t = part.tokens
    j = part.joined
    return any(w in t or w == j for w in words)


JOINT_WORDS = ("hip", "knee", "ankle", "shoulder", "elbow", "wrist")


def _classify(part):
    """Return (bucket_kind, key) or (None, None)."""
    t, j = part.tokens, part.joined
    if any(w in t for w in ("fg", "fh", "thumb", "finger")) or "finger" in j:
        return ("finger", None)
    if any(w in t for w in ("iris", "pupil")):
        return ("eye", None)
    if "eyeball" in j or ("white" in t and len(part.tokens) <= 3 and part.diag < 0.2):
        return ("eye", None)
    if any(w in t for w in ("pelvis", "hips")):
        return ("body", "pelvis")
    if "torso" in t or j == "body":
        return ("body", "torso")
    if "neck" in t:
        return ("body", "neck")
    if "head" in t or "skull" in t:
        return ("body", "head")
    if "jaw" in t:
        return ("body", "jaw")
    if "chin" in t:
        return ("body", "chin")
    if "spine" in t:
        return ("body", "spine")
    if "chest" in t:
        return ("body", "chest")
    # joints (single ball / marker parts)
    for w in JOINT_WORDS:
        if w in t:
            return ("joint", w)
    # limb segments
    if "thigh" in t or "upleg" in t:
        return ("seg", "thigh")
    if "shin" in t or "calf" in t or "lowerleg" in j:
        return ("seg", "shin")
    if "toe" in t or "toes" in t:
        return ("seg", "toe")
    if "foot" in t or "feet" in t:
        return ("seg", "foot")
    if "upperarm" in t or "uarm" in t or j.startswith("upperarm"):
        return ("seg", "upperarm")
    if "forearm" in t or "lowerarm" in j or "fore" in t:
        return ("seg", "forearm")
    if "hand" in t or "fist" in t or "palm" in t:
        return ("seg", "hand")
    if "arm" in t:
        return ("seg", "upperarm")
    return (None, None)


def _avg_centroid(parts):
    if not parts:
        return None
    w = np.array([max(p.nverts, 1) for p in parts], dtype=np.float64)
    c = np.sum([p.centroid * wi for p, wi in zip(parts, w)], axis=0) / w.sum()
    return c


def _lerp(a, b, t):
    return a + (b - a) * t


def _face_eyes(allv, cx, cy, fwd, H, z0, z1):
    """(half spacing, y, z) of the eyes, read off the face: the nose tip is the front-most point of the middle line
    under any hat, and the eyes sit above and either side of it in proportion to the head's width there. A hat is
    where the head gets suddenly much wider; measuring the face across a brim put the eyes out by the ears."""
    sign = -1.0 if fwd[1] < 0 else 1.0
    front = allv[:, 1] * sign
    mid = np.abs(allv[:, 0] - cx)
    brim, seen = z1, []
    for z in np.arange(z0 + 0.02 * H, z1, 0.006 * H):
        band = mid[np.abs(allv[:, 2] - z) < 0.004 * H]
        if len(band) < 8:
            continue
        half = float(np.percentile(band, 98))
        if len(seen) >= 6 and half > 1.45 * float(np.median(seen)):
            brim = z
            break
        seen.append(half)
    # the side profile of the face, bottom up, until something overhangs it (a hat brim, a cap's bill)
    zs, fs = [], []
    for z in np.arange(z0 + 0.02 * H, brim - 0.008 * H, 0.012 * H):
        m = (mid < 0.012 * H) & (np.abs(allv[:, 2] - z) < 0.006 * H)
        if m.sum() < 2:
            continue
        f = float(front[m].max())
        if len(fs) >= 3 and f - fs[-1] > 0.018 * H:
            break
        zs.append(z)
        fs.append(f)
    if len(fs) < 3 or not seen:
        return 0.02 * H, cy + sign * 0.06 * H, z0 + 0.45 * (z1 - z0)
    # the nose is the lowest bump that comes about as far forward as anything on the face
    bumps = [k for k in range(1, len(fs) - 1) if fs[k] >= fs[k - 1] and fs[k] >= fs[k + 1] and fs[k] > max(fs) - 0.008 * H]
    nose_z = float(zs[bumps[0] if bumps else int(np.argmax(fs))])
    # the head's half width just over the nose, slice by slice so a brim edge at the top cannot widen it
    halves = []
    for z in np.arange(nose_z, min(nose_z + 0.04 * H, brim), 0.006 * H):
        band = mid[np.abs(allv[:, 2] - z) < 0.003 * H]
        if len(band) >= 8:
            halves.append(float(np.percentile(band, 98)))
    half = float(np.percentile(halves, 30)) if halves else float(np.median(seen))
    ex, ez = 0.40 * half, min(nose_z + 0.45 * half, brim - 0.008 * H)
    spot = (np.abs(mid - ex) < 0.012 * H) & (np.abs(allv[:, 2] - ez) < 0.012 * H)
    ey = sign * (float(front[spot].max()) - 0.008 * H) if spot.any() else cy + sign * 0.06 * H
    return ex, ey, ez


def detect_landmarks(parts, overrides=None, opts=None):
    """parts: list[Part] (verts already in world/armature space). Returns J dict of
    Vector/np landmarks."""
    overrides = overrides or {}
    opts = opts or {}
    allv = np.concatenate([p.verts for p in parts], axis=0)
    mn = allv.min(axis=0)
    mx = allv.max(axis=0)
    # body centre line: midpoint of the legs (a vertex median leans toward hats, hair, hand props)
    legs = allv[(allv[:, 2] > mn[2] + 0.05 * (mx[2] - mn[2])) & (allv[:, 2] < mn[2] + 0.40 * (mx[2] - mn[2])), 0]
    cx = (float(0.5 * (np.percentile(legs, 1) + np.percentile(legs, 99))) if len(legs) > 50
          else float(np.median(allv[:, 0])))
    cy_bbox = float(0.5 * (mn[1] + mx[1]))
    ground = float(mn[2])
    top = float(mx[2])
    H = top - ground
    if H <= 1e-6:
        raise RuntimeError("degenerate mesh bounds")
    cy_ref = float(0.5 * (mn[1] + mx[1]))

    # ---- facing direction (front markers vs back markers) -------------------
    FWD_MARK = ("visor", "nose", "nost", "cheek", "lip", "liplm", "lipum", "mouth", "chin",
                "jaw", "iris", "pupil", "eyeball", "brow", "eyelid", "lidu", "lidl",
                "buckle", "chest_core", "beak", "muzzle")
    BACK_MARK = ("backpack", "back", "rear", "tail", "thruster", "cape")

    def _marker_y(mark):
        ys, ws = [], []
        for p in parts:
            if any(w in p.tokens for w in mark):
                ys.append(p.centroid[1])
                ws.append(max(p.nverts, 1))
        if not ys:
            return None
        return float(np.average(ys, weights=ws))

    if "forward" in opts:
        fwd_vec = Vector(opts["forward"])
    else:
        fy = _marker_y(FWD_MARK)
        by = _marker_y(BACK_MARK)
        if fy is not None:
            sign = 1.0 if fy > cy_ref else -1.0
        elif by is not None:
            sign = -1.0 if by > cy_ref else 1.0
        else:
            sign = -1.0
        fwd_vec = Vector((0.0, sign, 0.0))
    side_eps = 0.012 * H
    for p in parts:
        dx = p.centroid[0] - cx
        p.side = "l" if dx > side_eps else ("r" if dx < -side_eps else "")

    # ---- bucket named parts -------------------------------------------------
    joints = {"l": {}, "r": {}}
    segs = {"l": {}, "r": {}}
    body = {}
    for p in parts:
        kind, key = _classify(p)
        if kind == "joint" and p.side:
            joints[p.side].setdefault(key, []).append(p)
        elif kind == "seg" and p.side:
            segs[p.side].setdefault(key, []).append(p)
        elif kind == "body":
            body.setdefault(key, []).append(p)
        elif kind == "eye" and p.side:
            body.setdefault("eye_" + p.side, []).append(p)

    def main_seg(side, key):
        lst = segs[side].get(key)
        if not lst:
            return None
        return max(lst, key=lambda p: p.nverts)

    def main_body(key):
        lst = body.get(key)
        if not lst:
            return None
        return max(lst, key=lambda p: p.nverts)

    def joint_center(side, key):
        lst = joints[side].get(key)
        if not lst:
            return None
        return _avg_centroid(lst)

    J = {"forward": fwd_vec}
    fwd = np.array(fwd_vec, dtype=np.float64)

    # ---- silhouette helpers -------------------------------------------------
    def silhouette_crotch():
        bins = np.linspace(ground + 0.12 * H, ground + 0.62 * H, 41)
        for i in range(len(bins) - 2, -1, -1):
            m = (allv[:, 2] >= bins[i]) & (allv[:, 2] < bins[i + 1])
            pts = allv[m]
            if len(pts) < 10:
                continue
            center = np.abs(pts[:, 0] - cx) < 0.025 * H
            sl = pts[:, 0] > cx + 0.04 * H
            sr = pts[:, 0] < cx - 0.04 * H
            if sl.sum() > 5 and sr.sum() > 5 and center.sum() == 0:
                return float(bins[i + 1])
        return ground + 0.47 * H

    crotch = silhouette_crotch()

    def silhouette_arm(side):
        SH_X, SH_DROP = 0.11, 0.042
        sg = 1.0 if side == "l" else -1.0
        xs = (allv[:, 0] - cx) * sg
        mask = (xs > 0.16 * H) & (allv[:, 2] > ground + 0.35 * H) & (allv[:, 2] < ground + 0.86 * H)
        pts = allv[mask]
        xsp = xs[mask]
        if len(pts) < 50 or xsp.max() < 0.22 * H:
            # A-pose / arms close to body: proportional fallback, 30 deg from vertical
            sh = np.array([cx + sg * 0.12 * H, cy_bbox, ground + 0.818 * H])
            ang = math.radians(float(opts.get("arm_angle_deg", 30.0)))
            d = np.array([sg * math.sin(ang), 0.0, -math.cos(ang)])
            el = sh + d * (0.186 * H)
            wr = el + d * (0.146 * H)
            he = wr + d * (0.108 * H)
            return sh, el, wr, he
        xmax = float(np.percentile(xsp, 99.7))
        edges = np.linspace(0.16 * H, xmax, max(6, int((xmax - 0.16 * H) / (0.03 * H)) + 2))
        bx, bz, by = [], [], []
        # A slice may also hold a wing, a hat brim, a pouch or a big head. Keep every separate
        # run of each slice, then take the straight line from the hand that most slices agree on.
        slices = []
        for i in range(len(edges) - 1):
            m = (xsp >= edges[i]) & (xsp < edges[i + 1])
            if m.sum() < 6:
                continue
            zs = np.sort(pts[m, 2])
            runs = [r for r in np.split(zs, np.nonzero(np.diff(zs) > 0.025 * H)[0] + 1) if len(r) >= 3] or [zs]
            slices.append((0.5 * (edges[i] + edges[i + 1]), m,
                           [(float(np.median(r)), float(r[0]), float(r[-1])) for r in runs]))
        if slices:
            # the hand: the lowest thing in the outer quarter (a wing tip can reach further out)
            anchor = min((sl for sl in slices if sl[0] >= 0.75 * slices[-1][0]), key=lambda sl: min(sl[2])[0])
            hx = anchor[0]
            hz, h0, h1 = min(anchor[2])
            best = (-1.0, [(anchor, (hz, h0, h1))])
            slices = [sl for sl in slices if sl[0] <= hx]
            for x, _, runs in slices[:-1]:
                for z, _, _ in runs:
                    slope = (z - hz) / (x - hx)
                    if not -2.0 <= slope <= 0.3:          # an A or T pose arm is never steeper
                        continue
                    picks, miss = [], 0.0
                    for sl in slices:
                        run = min(sl[2], key=lambda r: abs(r[0] - (hz + slope * (sl[0] - hx))))
                        off = abs(run[0] - (hz + slope * (sl[0] - hx)))
                        if off <= 0.05 * H:
                            picks.append((sl, run))
                            miss += off
                    score = len(picks) - miss / (0.5 * H) - 0.3 * abs(slope + 1.4)
                    if score > best[0]:
                        best = (score, picks)
            for (x, m, _), (z, lo, hi) in best[1]:
                bx.append(x)
                bz.append(z)
                by.append(float(np.median(pts[m & (pts[:, 2] >= lo) & (pts[:, 2] <= hi), 1])))
            # the hand hangs at its own angle: aim the line with the arm only
            arm = [k for k, x in enumerate(bx) if x < hx - 0.04 * H]
            if len(arm) >= 3:
                bx, bz, by = [bx[k] for k in arm], [bz[k] for k in arm], [by[k] for k in arm]
        lost = True
        if len(bx) < 2:
            b_ang = 0.0
            y_arm = float(np.median(pts[:, 1])) if len(pts) else cy_bbox
        else:
            bx = np.array(bx); bz = np.array(bz); by = np.array(by)
            # robust line fit z = a + b*x (drop outliers with median filter residual)
            b, a = np.polyfit(bx, bz, 1)
            res = np.abs(bz - (a + b * bx))
            keep = res <= max(3.0 * np.median(res), 0.01 * H)
            if keep.sum() >= 2:
                b, a = np.polyfit(bx[keep], bz[keep], 1)
            lost = b < -2.05     # steeper than an A pose can be: wings or armour, not the arm
            if lost:             # fall back on ordinary proportions, aimed at the hand
                a_z = ground + 0.70 * H
                b = (hz - a_z) / max(hx - 0.12 * H, 0.05 * H)
                a = a_z - b * 0.12 * H
            b = float(np.clip(b, -2.5, 0.6))
            b_ang = b
        dirv = np.array([sg * 1.0, 0.0, b_ang])
        dirv /= np.linalg.norm(dirv)
        sh_x = 0.12 * H
        sh_z = float(np.clip(a + b * sh_x if len(bx) >= 2 else ground + 0.818 * H,
                             ground + 0.60 * H, ground + 0.92 * H))
        y_arm = float(np.median(by)) if len(bx) >= 2 else (float(np.median(pts[:, 1])) if len(pts) else cy_bbox)
        sh = np.array([cx + sg * sh_x, y_arm, sh_z])
        # farthest arm point along the fitted direction, from the shoulder
        rel = pts - sh
        t_max = float(np.max(rel @ dirv))
        total = max(t_max, 0.25 * H)    # trust the mesh: short arms must not push the wrist past the hand
        total = min(total, 0.62 * H)
        el = sh + dirv * (total * 0.42)
        wr = sh + dirv * (total * 0.75)
        he = sh + dirv * total
        # The sleeve's middle runs under the joint: the shoulder sits a little below the top of the body there
        # (not the top of a hat brim above it). The elbow and wrist stay on the sleeve.
        col = np.sort(allv[np.abs(xs - SH_X * H) < 0.012 * H, 2])
        col = col[col > sh[2] - 0.02 * H]
        if not lost and len(col) > 3 and col[0] < sh[2] + 0.05 * H:
            gap = np.nonzero(np.diff(col) > 0.02 * H)[0]
            top_here = float(col[gap[0]] if len(gap) else col[-1])
            z = float(np.clip(top_here - SH_DROP * H, sh[2], sh[2] + 0.07 * H))
            sh = np.array([cx + sg * SH_X * H, y_arm, z])
            # raising the shoulder must not leave a long upper arm on a stub of a forearm
            back = el - wr
            if np.linalg.norm(el - sh) > 1.35 * np.linalg.norm(back):
                lo, hi = 0.0, 1.0
                for _ in range(30):
                    u = 0.5 * (lo + hi)
                    if np.linalg.norm(el + back * u - sh) > 1.2 * np.linalg.norm(back) * (1.0 + u):
                        lo = u
                    else:
                        hi = u
                el = el + back * lo
        return sh, el, wr, he

    def silhouette_leg(side):
        sg = 1.0 if side == "l" else -1.0
        side_mask = (allv[:, 0] - cx) * sg > 0.0
        xs = (allv[:, 0] - cx) * sg
        shin_mask = side_mask & (allv[:, 2] > ground + 0.05 * H) & (allv[:, 2] < ground + 0.32 * H) & (xs < 0.2 * H)
        leg_x = float(np.median(xs[shin_mask])) if shin_mask.sum() > 20 else 0.06 * H
        # The gap between the legs ends well below the hips on anything wearing clothes, so the
        # joints are placed from the shoulder height (bench.py: hips 0.66 of it, on every body).
        sh_rel = 0.5 * (J["shoulder_l"].z + J["shoulder_r"].z) - ground
        hip_z = ground + float(np.clip(0.66 * sh_rel, crotch - ground + 0.03 * H, crotch - ground + 0.24 * H))
        ankle_z = ground + 0.062 * H
        knee_z = ankle_z + 0.49 * (hip_z - ankle_z)
        foot_mask = side_mask & (allv[:, 2] < ground + 0.14 * H) & (xs < 0.28 * H)
        fpts = allv[foot_mask]
        if len(fpts) > 10:
            toe_y = float(fpts[:, 1].min()) if fwd[1] < 0 else float(fpts[:, 1].max())
            ank_y = float(np.median(fpts[:, 1]))
        else:
            toe_y = cy_bbox + float(fwd[1]) * 0.12 * H
            ank_y = cy_bbox + float(fwd[1]) * 0.02 * H
        hip = np.array([cx + sg * leg_x, cy_bbox, hip_z])
        ankle = np.array([cx + sg * leg_x, ank_y, ankle_z])
        knee = np.array([cx + sg * leg_x, cy_bbox + 0.1 * (ank_y - cy_bbox), knee_z])
        toe = np.array([cx + sg * leg_x, toe_y, ground + 0.025 * H])
        ball = _lerp(ankle, toe, 0.55)
        ball[2] = ground + 0.03 * H
        return hip, knee, ankle, ball, toe

    # ---- arms ---------------------------------------------------------------
    arm_y_vals = []
    for side in ("l", "r"):
        up_p, fo_p, ha_p = main_seg(side, "upperarm"), main_seg(side, "forearm"), main_seg(side, "hand")
        j_sh, j_el, j_wr = joint_center(side, "shoulder"), joint_center(side, "elbow"), joint_center(side, "wrist")
        el = j_el if j_el is not None else (_lerp(up_p.centroid, fo_p.centroid, 0.55) if up_p and fo_p else None)
        if j_wr is not None:
            wr = j_wr
        elif fo_p is not None and ha_p is not None:
            wr = _lerp(fo_p.centroid, ha_p.centroid, 0.55)
        elif fo_p is not None and el is not None:
            wr = 2.0 * fo_p.centroid - el
        else:
            wr = None
        if j_sh is not None:
            sh = j_sh
        elif up_p is not None and el is not None:
            sh = up_p.centroid + (up_p.centroid - el) * 0.8
        else:
            sh = None
        if sh is None or el is None or wr is None:
            s_sh, s_el, s_wr, s_he = silhouette_arm(side)
            sh = s_sh if sh is None else sh
            el = s_el if el is None else el
            wr = s_wr if wr is None else wr
            he = s_he if ha_p is None else None
        else:
            he = None
        if ha_p is not None:
            d = ha_p.centroid - wr
            L = float(np.linalg.norm(d))
            if L < 1e-5:
                d = wr - el
                L = float(np.linalg.norm(d))
            d = d / max(L, 1e-9)
            proj = (ha_p.verts - wr) @ d
            he = wr + d * max(float(np.max(proj)), L * 0.5)
        elif he is None:
            d = wr - el
            L = float(np.linalg.norm(d))
            d = d / max(L, 1e-9)
            he = wr + d * (0.108 * H)
        J["shoulder_" + side] = Vector(sh)
        J["elbow_" + side] = Vector(el)
        J["wrist_" + side] = Vector(wr)
        J["hand_end_" + side] = Vector(he)
        arm_y_vals.append(float(sh[1]))

    # ---- legs ---------------------------------------------------------------
    for side in ("l", "r"):
        th_p, sh_p, ft_p, to_p = (main_seg(side, "thigh"), main_seg(side, "shin"),
                                  main_seg(side, "foot"), main_seg(side, "toe"))
        j_hip, j_kn, j_an = joint_center(side, "hip"), joint_center(side, "knee"), joint_center(side, "ankle")
        kn = j_kn if j_kn is not None else (_lerp(th_p.centroid, sh_p.centroid, 0.55) if th_p and sh_p else None)
        hp = j_hip if j_hip is not None else (th_p.centroid + (th_p.centroid - kn) * 0.55 if th_p is not None and kn is not None else None)
        an = j_an if j_an is not None else ((2.0 * sh_p.centroid - kn) if sh_p is not None and kn is not None else None)
        if hp is None or kn is None or an is None:
            s_hp, s_kn, s_an, s_ball, s_toe = silhouette_leg(side)
            hp = s_hp if hp is None else hp
            kn = s_kn if kn is None else kn
            an = s_an if an is None else an
        # foot / toes
        if to_p is not None:
            toe = to_p.centroid.copy()
            ball = _lerp(an, toe, 0.55)
        elif ft_p is not None:
            if fwd[1] < 0:
                toe_y = float(ft_p.bmin[1])
            else:
                toe_y = float(ft_p.bmax[1])
            toe = np.array([an[0], toe_y, ground + 0.025 * H])
            ball = _lerp(an, toe, 0.55)
            ball[2] = ground + 0.03 * H
        else:
            toe = np.array(an) + fwd * 0.09 * H
            toe[2] = ground + 0.025 * H
            ball = _lerp(an, toe, 0.55)
            ball[2] = ground + 0.03 * H
        if ball[2] > ground + 0.06 * H:
            ball[2] = ground + 0.03 * H
        J["hip_" + side] = Vector(hp)
        J["knee_" + side] = Vector(kn)
        J["ankle_" + side] = Vector(an)
        J["ball_" + side] = Vector(ball)
        J["toe_" + side] = Vector(toe)

    # ---- trunk / head -------------------------------------------------------
    pelvis_p = main_body("pelvis")
    torso_p = main_body("torso")
    chest_p = main_body("chest")
    spine_p = main_body("spine")
    neck_p = main_body("neck")
    head_p = main_body("head")
    jaw_p = main_body("jaw")
    chin_p = main_body("chin")

    # Torso centre-y: prefer a real torso/pelvis/spine part (never a small chest prop),
    # else the median y of central body-band vertices.
    if torso_p is not None:
        cy = float(torso_p.centroid[1])
    elif spine_p is not None:
        cy = float(spine_p.centroid[1])
    elif pelvis_p is not None:
        cy = float(pelvis_p.centroid[1])
    else:
        band = (allv[:, 2] > ground + 0.45 * H) & (allv[:, 2] < ground + 0.8 * H) & \
               (np.abs(allv[:, 0] - cx) < 0.15 * H)
        cy = float(np.median(allv[band, 1])) if band.sum() > 20 else cy_bbox

    mean_hip_z = 0.5 * (J["hip_l"].z + J["hip_r"].z)
    if pelvis_p is not None:
        hips_z = float(pelvis_p.centroid[2])
    else:
        hips_z = mean_hip_z + 0.03 * H
    hips = np.array([cx, cy, hips_z])

    sh_z = 0.5 * (J["shoulder_l"].z + J["shoulder_r"].z)
    if neck_p is not None:
        neck_z = float(neck_p.bmin[2])
        neck_top_z = float(neck_p.bmax[2])
    else:
        neck_z = ground + 1.04 * (sh_z - ground)
        neck_top_z = neck_z + 0.05 * H
    if head_p is not None:
        head_bot_z = float(head_p.bmin[2])
        head_top_z = float(head_p.bmax[2])
        head_base_z = max(neck_top_z, head_bot_z)
    else:
        head_base_z = ground + 1.13 * (sh_z - ground)
        head_top_z = top
    head_base_z = max(head_base_z, neck_z + 0.02 * H)
    if head_top_z <= head_base_z + 0.02 * H:
        head_top_z = head_base_z + 0.11 * H
    if head_p is not None:
        head_cy = float(head_p.centroid[1])
    else:      # the middle of the head itself: a big belly drags the torso's centre in front of the face
        hm = (allv[:, 2] >= head_base_z) & (allv[:, 2] <= head_top_z) & (np.abs(allv[:, 0] - cx) < 0.12 * H)
        head_cy = float(np.percentile(allv[hm, 1], [2, 98]).mean()) if hm.sum() > 20 else cy
    J["cx"] = cx
    J["cy"] = cy
    J["height"] = float(max(head_top_z - ground, 0.5 * H, 1e-6))
    J["body_height"] = H
    J["ground"] = ground
    J["top"] = float(head_top_z)
    J["hips"] = Vector(hips)
    J["neck_base"] = Vector((cx, cy if neck_p is None else float(neck_p.centroid[1]), neck_z))
    J["head_base"] = Vector((cx, head_cy, head_base_z))
    J["head_top"] = Vector((cx, head_cy, head_top_z))

    # eyes
    found = None
    if not (body.get("eye_l") and body.get("eye_r")):
        found = _face_eyes(allv, cx, cy, fwd, H, head_base_z, head_top_z)
    for side in ("l", "r"):
        eyes = body.get("eye_" + side)
        sg = 1.0 if side == "l" else -1.0
        if eyes:
            J["eye_" + side] = Vector(_avg_centroid(eyes))
        else:
            x, y, z = found
            J["eye_" + side] = Vector((cx + sg * x, y, z))
    # jaw
    if jaw_p is not None:
        jc = jaw_p.centroid
        hh = max(head_top_z - head_base_z, 0.05 * H)
        back = float(fwd[1]) * -1.0 if abs(fwd[1]) > 0.5 else 0.0
        J["jaw_hinge"] = Vector((jc[0], jc[1] + back * 0.35 * hh, jc[2] + 0.08 * hh))
        if chin_p is not None:
            J["jaw_tip"] = Vector(chin_p.centroid)
        else:
            J["jaw_tip"] = Vector((jc[0], jc[1] + float(fwd[1]) * 0.35 * hh, jc[2] - 0.3 * hh))
    else:
        hh = max(head_top_z - head_base_z, 0.05 * H)
        J["jaw_hinge"] = Vector((cx, head_cy + 0.12 * hh, head_base_z + 0.12 * hh))
        J["jaw_tip"] = Vector((cx, head_cy + float(fwd[1]) * 0.55 * hh, head_base_z + 0.02 * hh))

    # ---- explicit overrides -------------------------------------------------
    for k, v in (overrides.get("joints") or {}).items():
        if isinstance(v, (list, tuple)) and len(v) == 3:
            J[k] = Vector(v)
    # scalar frame overrides (axis/ground/height) for landmark files on scans
    for k in ("cx", "cy", "ground", "height"):
        if isinstance(overrides.get(k), (int, float)) and not isinstance(overrides.get(k), bool):
            J[k] = float(overrides[k])
    if "forward" in overrides:
        J["forward"] = Vector(overrides["forward"])
    return J


def joints_for_report(J):
    out = {}
    for k, v in J.items():
        if isinstance(v, Vector):
            out[k] = [round(float(c), 4) for c in v]
    return out


def landmarks_meta(J):
    return {
        "height": round(float(J.get("height", 0.0)), 4),
        "ground": round(float(J.get("ground", 0.0)), 4),
        "body_height": round(float(J.get("body_height", 0.0)), 4),
        "cx": round(float(J.get("cx", 0.0)), 4),
        "cy": round(float(J.get("cy", 0.0)), 4),
    }


def find_details(V, joints, fwd_y=-1.0):
    """Second pass, on the rigged mesh: the places the helper bones need (armpits, chest, belly, buttocks, crotch,
    face, hat brim, hair). V = (n,3) vertex positions, joints = bone name -> (x,y,z); the face looks down fwd_y.
    Every point is read off the mesh; one that cannot be found is left out."""
    J = {k: np.asarray(v, dtype=float) for k, v in joints.items()}
    H = float(V[:, 2].max() - V[:, 2].min())
    f = V[:, 1] * fwd_y      # larger = further forward
    out = {}

    def at(x, z, rx=0.012, rz=0.012, front=True):
        """The front-most (or back-most) surface point in a small window, or None."""
        m = (np.abs(V[:, 0] - x) < rx * H) & (np.abs(V[:, 2] - z) < rz * H)
        if m.sum() < 3:
            return None
        i = np.nonzero(m)[0]
        return V[i[np.argmax(f[i]) if front else np.argmin(f[i])]].copy()

    def put(name, p):
        if p is not None:
            out[name] = [round(float(c), 4) for c in p]

    cx = float(J["hips"][0])
    for s, sg in (("l", 1.0), ("r", -1.0)):
        S = s.upper()
        sh, el, hip = J["upperarm." + S], J["forearm." + S], J["thigh." + S]
        x = cx + (sh[0] - cx) * 0.55
        put("chest_" + s, at(x, sh[2] - 0.055 * H))
        put("buttock_" + s, at(hip[0], hip[2], 0.02, 0.02, front=False))
        heel = J["foot." + S]
        put("heel_" + s, at(heel[0], float(V[:, 2].min()) + 0.015 * H, 0.025, 0.015, front=False))
        # armpit: the highest height, walking up beside the chest, where the arm and the body still have air between
        pit = None
        for z in np.arange(sh[2] - 0.18 * H, sh[2], 0.008 * H):
            band = np.sort((V[:, 0] - cx)[(np.abs(V[:, 2] - z) < 0.006 * H) & ((V[:, 0] - cx) * sg > 0)] * sg)
            band = band[(band > abs(sh[0] - cx) * 0.55) & (band < abs(sh[0] - cx) * 1.7)]
            gap = np.nonzero(np.diff(band) > 0.012 * H)[0]
            if len(gap):
                pit = np.array([cx + sg * band[gap[0]], sh[1], z])
        put("armpit_" + s, pit)

    # crotch: the highest height where the two legs still have air between them
    top = float(J["hips"][2])
    crotch = None
    for z in np.arange(top - 0.22 * H, top, 0.008 * H):
        band = np.sort((V[:, 0] - cx)[np.abs(V[:, 2] - z) < 0.006 * H])
        band = band[np.abs(band) < abs(J["thigh.L"][0] - cx) * 1.2]
        if len(band) > 3 and np.diff(band).max() > 0.012 * H:
            crotch = np.array([cx, J["hips"][1], z])
    put("crotch", crotch)

    belly_z = 0.5 * (J["hips"][2] + J["chest"][2])
    put("belly_front", at(cx, belly_z, 0.02, 0.02))
    put("chest_front", at(cx, J["chest_up"][2], 0.02, 0.02))

    head, neck = J["head"], J["neck"]
    eye = J.get("eye.L")
    if eye is not None:
        ez = float(eye[2])
        for s, sg in (("l", 1.0), ("r", -1.0)):
            e = J["eye." + s.upper()]
            put("eye_" + s, at(e[0], ez, 0.006, 0.006))
            put("brow_" + s, at(e[0], ez + 0.016 * H, 0.007, 0.005))
            put("lid_up_" + s, at(e[0], ez + 0.007 * H, 0.007, 0.004))
            put("lid_low_" + s, at(e[0], ez - 0.007 * H, 0.007, 0.004))
        # nose tip: the furthest forward on the middle line below the eyes; mouth and chin under it
        m = (np.abs(V[:, 0] - head[0]) < 0.012 * H) & (V[:, 2] < ez - 0.008 * H) & (V[:, 2] > ez - 0.05 * H)
        if m.sum() > 5:
            i = np.nonzero(m)[0]
            nose = V[i[np.argmax(f[i])]].copy()
            out["nose"] = [round(float(c), 4) for c in nose]
            put("mouth", at(head[0], nose[2] - 0.022 * H, 0.012, 0.006))
            put("chin", at(head[0], nose[2] - 0.045 * H, 0.012, 0.008))
        # a hat: somewhere above the eyes the head gets much wider than at the eyes
        def half(z):
            band = np.abs(V[:, 0] - head[0])[np.abs(V[:, 2] - z) < 0.008 * H]
            return float(np.percentile(band, 99)) if len(band) > 10 else 0.0
        face = half(ez - 0.045 * H)      # under the eyes: a low brim would count at eye height
        zs = np.arange(ez + 0.015 * H, float(V[:, 2].max()), 0.008 * H)
        wide = [(half(z), z) for z in zs]
        if wide and face > 0 and max(wide)[0] > 1.45 * face:
            r, z = max(wide)
            out["hat_brim"] = [round(float(head[0]), 4), round(float(head[1]), 4), round(float(z), 4)]
            out["hat_radius"] = round(r, 4)
    put("nape", at(head[0], neck[2] + 0.02 * H, 0.015, 0.012, front=False))
    for s, sg in (("l", 1.0), ("r", -1.0)):
        put("hair_" + s, at(head[0] + sg * 0.035 * H, head[2] + 0.01 * H, 0.02, 0.02, front=False))
    return out
