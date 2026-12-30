"""Paint the sides of the head again (--paint-sides). Image-to-3D scans project angled photos there, and their ears
land beside the modelled one: two ears a side, dark blotches, a black crescent. No patching can sort that out, so
the whole side is repainted from its shape: cheek, one ear shaded by its own hollows, a sideburn, hair behind.
Skin and hair colours are read off his own face and head. The ear is placed by human proportions from the eyes."""
import numpy as np

import seams


def _noise(p, scale):
    """Smooth value noise in -1..1 over points (n,3); scale = size of a blob per axis, in metres."""
    q = p / np.asarray(scale)
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for corner in range(8):
        o = np.array([(corner >> k) & 1 for k in range(3)])
        h = ((i + o) * np.array([73856093, 19349663, 83492791])).sum(axis=1)
        h = ((h ^ (h >> 13)) * 1274126177) & 0xffffff
        w = np.prod(np.where(o, f, 1 - f), axis=1)
        out = out + w * (h / 0x7fffff - 1.0)
    return out


def _ramp(a, b, v):
    t = np.clip((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _relief(pos, side, keep):
    """How far each point stands out from the surface round it, seen from the side (the ear's rim and hollows)."""
    res = 0.0015
    y, z = pos[keep, 1], pos[keep, 2]
    y0, z0 = y.min(), z.min()
    ix = ((y - y0) / res).astype(int)
    iz = ((z - z0) / res).astype(int)
    depth = np.zeros((iz.max() + 1, ix.max() + 1))
    np.maximum.at(depth, (iz, ix), side[keep])

    def blur(a, r):
        for axis in (0, 1):
            a = sum(np.roll(a, k, axis=axis) for k in range(-r, r + 1)) / (2 * r + 1)
        return a

    have = (depth > 0).astype(float)
    full = np.where(have > 0, depth, blur(depth, 2) / np.maximum(blur(have, 2), 1e-6))
    near = blur(full, 1)
    wide = blur(blur(full * have, 5), 2) / np.maximum(blur(blur(have, 5), 2), 1e-6)
    out = np.zeros(len(pos))
    out[keep] = (near - wide)[iz, ix]
    return out


def paint_sides(arm, meshes, log=print):
    """Needs the helper bones on (the hat bone says what is hat). Returns the number of texels painted."""
    eyes = [arm.data.bones.get("eye." + s) for s in ("L", "R")]
    if None in eyes:
        return 0
    el, er = (np.array(arm.matrix_world @ b.head_local) for b in eyes)
    e = float(np.linalg.norm(el - er))       # everything here is measured in eye spacings
    cx, ey, ez = (el + er) / 2.0
    ear_y, ear_z = ey + 1.39 * e, ez - 0.37 * e      # it faces down -Y
    ry, rz = 0.30 * e, 0.47 * e
    done = 0
    for obj, img, x, y, pos, hat in seams.head_texels(arm, meshes):
        side = np.abs(pos[:, 0] - cx)
        brim = ez + 0.65 * e - (pos[:, 1] - ey) * 0.24
        area = (~hat) & (side > 0.55 * e) & (side < 1.55 * e) & (pos[:, 1] > ey + 0.14 * e) & (pos[:, 1] < ear_y + 1.3 * e) \
            & (pos[:, 2] > ear_z - 0.75 * e) & (pos[:, 2] < brim + 0.08 * e)      # never the hat
        if area.sum() < 500:
            continue
        w, h = img.size
        px = np.empty(w * h * img.channels, dtype=np.float32)
        img.pixels.foreach_get(px)
        a = px.reshape(h, w, img.channels)
        col = a[y, x, :3].copy()
        val = col.max(axis=1)
        cheek = (~hat) & (pos[:, 1] > ey + 0.1 * e) & (pos[:, 1] < ey + 0.5 * e) & (pos[:, 2] > ez - 0.75 * e) \
            & (pos[:, 2] < ez - 0.3 * e) & (side > 0.35 * e) & (side < 1.0 * e) \
            & (val > 0.55) & (col[:, 0] > col[:, 1]) & (col[:, 1] > col[:, 2])
        locks = (pos[:, 1] > ear_y + 0.8 * e) & (val < 0.3)
        if cheek.sum() < 200:
            continue
        skin = np.median(col[cheek], axis=0)
        dark = np.median(col[locks], axis=0) if locks.sum() > 200 else np.array([0.10, 0.07, 0.05])

        p = pos[area]
        py, pz = p[:, 1], p[:, 2]
        tilt = ear_y + 0.35 * (pz - ear_z)      # an ear leans back at the top
        oval = np.sqrt(((py - tilt) / ry) ** 2 + ((pz - ear_z) / rz) ** 2)
        out = _relief(pos, side, area)[area]

        grain = 0.045 * _noise(p, (0.004,) * 3) + 0.03 * _noise(p, (0.013,) * 3)
        paint = skin * (1.0 + grain)[:, None]
        # the ear, drawn in its own oval (u towards the back, w up) on top of what its shape already shades
        inside = 1.0 - _ramp(0.92, 1.12, oval)
        u, v = (py - tilt) / ry, (pz - ear_z) / rz
        r = np.sqrt(u * u + v * v)
        turn = np.degrees(np.arctan2(v, u))
        arc = _ramp(-75.0, -35.0, turn) * (1.0 - _ramp(140.0, 175.0, turn))      # round the top and back

        def band(lo, hi, soft=0.07):
            return _ramp(lo - soft, lo + soft, r) * (1.0 - _ramp(hi - soft, hi + soft, r))

        def spot(cu, cv, su, sv):
            return 1.0 - _ramp(0.6, 1.25, np.sqrt(((u - cu) / su) ** 2 + ((v - cv) / sv) ** 2))

        tone = 0.12 * band(0.76, 0.96) * arc - 0.30 * band(0.53, 0.72) * arc + 0.07 * band(0.33, 0.50) * arc \
            - 0.34 * spot(-0.12, -0.10, 0.34, 0.27) - 0.25 * spot(-0.30, -0.14, 0.15, 0.12) \
            + 0.10 * spot(-0.62, -0.16, 0.16, 0.17) + 0.06 * spot(-0.15, -0.74, 0.35, 0.18)
        shade = np.clip(out / (0.06 * e), -1.0, 1.0)
        ear = skin * np.array([1.0, 0.93, 0.91]) * (1.0 + 0.14 * shade + 0.03 * _noise(p, (0.003,) * 3))[:, None]
        ear *= (1.0 + tone)[:, None] ** np.array([0.7, 1.0, 1.1])      # shadows in skin stay warm
        paint += (ear - paint) * inside[:, None]
        rim = band(0.93, 1.12, 0.1) * (0.35 + 0.65 * arc)                    # the crease round it
        paint *= (1.0 - 0.30 * rim)[:, None]
        # hair: behind and above the ear, and a sideburn in front of it
        streak = _noise(p, (0.0016, 0.0016, 0.012))
        hair = dark * (1.0 + 0.55 * np.maximum(streak, 0) + 0.2 * _noise(p, (0.004,) * 3))[:, None]
        behind = _ramp(1.05, 1.3, oval) * _ramp(tilt + 0.6 * ry, tilt + 1.2 * ry, py + 0.004 * streak) \
            * _ramp(ear_z - 0.55 * e, ear_z - 0.35 * e, pz)
        above = _ramp(ear_z + rz * 0.95, ear_z + rz * 1.2, pz + 0.004 * streak) * _ramp(ey + 0.85 * e, ey + 1.05 * e, py)
        front = tilt - ry
        low = _ramp(ear_z - 0.3 * e, ear_z + 0.25 * e, pz + 0.003 * streak)      # it tapers out at the bottom
        wide = 0.16 + 0.16 * _ramp(ear_z - 0.2 * e, ear_z + 0.5 * e, pz)      # fuller up by the hat
        burn = _ramp(front - wide * e - 0.03 * e, front - wide * e + 0.04 * e, py + 0.004 * streak) \
            * (1.0 - _ramp(front - 0.07 * e, front, py + 0.003 * streak)) * low
        # what juts out past the face above the ear is his hair under the hat, however far forward
        shelf = _ramp(1.08 * e, 1.2 * e, side[area]) * _ramp(ear_z + rz * 0.6, ear_z + rz * 0.9, pz) * (1.0 - inside)
        cover = np.clip(np.maximum(np.maximum(behind, above), np.maximum(0.92 * burn, shelf)), 0.0, 1.0)
        paint += (hair - paint) * cover[:, None]

        # meet the face, the jaw and the neck softly
        brow = _ramp(ez + 0.08 * e, ez + 0.16 * e, pz) * (1.0 - _ramp(ez + 0.40 * e, ez + 0.50 * e, pz))
        start = ey + e * (0.14 + 0.16 * brow)      # further back at eyebrow height, so its tail stays
        mix = _ramp(start, start + 0.14 * e, py) * _ramp(ear_z - 0.75 * e, ear_z - 0.45 * e, pz)
        mix *= np.where(py > tilt + ry, _ramp(ear_z - 0.55 * e, ear_z - 0.3 * e, pz), 1.0)      # keep the curls
        a[y[area], x[area], :3] = np.clip(col[area] + (paint - col[area]) * mix[:, None], 0.0, 1.0)
        img.pixels.foreach_set(px)
        img.update()
        img.pack()
        done += int((mix > 0).sum())
    if done:
        log("ears: repainted both sides of his head (%d texels)" % done)
    return done
