"""Texture layout. Cloth, gear and cat are unwrapped into their own rectangles; hair, beard and fur read a shared strand sheet by column and length."""
import bpy, math
import numpy as np
from uvs_rects import STR


def put(o, rect, keep_aspect=True):
    me = o.data; u = np.zeros(len(me.loops) * 2); l = me.uv_layers["UVMap"]; l.data.foreach_get("uv", u); u = u.reshape(-1, 2); lo, hi = u.min(0), u.max(0); w = np.array([rect[1] - rect[0], rect[3] - rect[2]]) - .008; k = min(w / (hi - lo)) if keep_aspect else w / (hi - lo); u = (u - lo) * k + [rect[0] + .004, rect[2] + .004]; l.data.foreach_set("uv", u.ravel())


def smart(o, angle=62, margin=.004, aspect=1.0):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; o.data.uv_layers.active_index = 0; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=.6); bpy.ops.object.mode_set(mode="OBJECT")


def smart_sel(o, sel, angle=60, margin=.004):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; me = o.data; me.uv_layers.active_index = 0; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); me.polygons.foreach_set("select", sel); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=.6); bpy.ops.object.mode_set(mode="OBJECT")


def cyl(o, rects):
    """cloth: unwrap as flat pattern pieces - front, back, sleeves or legs - straight projection keeps the print sharp"""
    me = o.data; n = len(me.loops); vi = np.zeros(n, int); me.loops.foreach_get("vertex_index", vi); P = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", P); return P.reshape(-1, 3)[vi]


def layout(O, T):
    # shoes: the right one shares the left one's space
    sh = O["Shoes"]; me = sh.data; half = len(me.polygons) // 2; smart(sh); u = np.zeros(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", u); u = u.reshape(-1, 2)
    a = [(p.loop_start, list(p.vertices)) for p in me.polygons]; nv = len(me.vertices) // 2
    keep = bpy.data.objects.new("tmp", me.copy()); bpy.context.scene.collection.objects.link(keep); import bmesh
    bm = bmesh.new(); bm.from_mesh(keep.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index >= half], context="FACES"); bm.to_mesh(keep.data); bm.free(); smart(keep); u1 = np.zeros(len(keep.data.loops) * 2); keep.data.uv_layers["UVMap"].data.foreach_get("uv", u1); u1 = u1.reshape(-1, 2); mp = {}; vk = [q.vertices[:] for q in keep.data.polygons]
    # vertex numbers may shift when half is deleted: match by face order
    for i, p in enumerate(keep.data.polygons):
        f0, f1 = a[i], a[i + half]; uvf = u1[p.loop_start:p.loop_start + p.loop_total]; u[f0[0]:f0[0] + p.loop_total] = uvf; by = {v: q for v, q in zip(f0[1], uvf)}
        for k, v in enumerate(f1[1]): u[f1[0] + k] = by[v - nv]
    bpy.data.objects.remove(keep); me.uv_layers["UVMap"].data.foreach_set("uv", u.ravel()); put(sh, (0, .5, 0, .5), False)
    smart(O["Phones"]); put(O["Phones"], (.5, 1, 0, .25), False); smart(O["Backpack"]); put(O["Backpack"], (0, 1, .5, 1), False)
    smart(O["Shirt"], 66); put(O["Shirt"], (0, 1, .5, 1), False); smart(O["Jeans"], 66); put(O["Jeans"], (0, 1, 0, .5), False)
    if "Cat" in O:                                                                     # her head gets as much paint as the whole body; both eyes their own discs
        o = O["Cat"]; me = o.data; nl, npl = len(me.loops), len(me.polygons); lt = np.zeros(npl, int); me.polygons.foreach_get("loop_total", lt); tg = np.zeros(npl, int); me.attributes["tag"].data.foreach_get("value", tg); pi = np.arange(npl); eye = tg == T["cateye"]; hd = (pi < o["nh"]) | np.isin(tg, [T[k] for k in ("catlid", "catteeth", "cattongue")]); U = np.zeros((nl, 2)); lp = np.repeat(pi, lt)
        for sel, rect in ((hd & ~eye, (0, .5, 0, .86)), (~hd & ~eye, (.5, 1, 0, .86))):
            smart_sel(o, sel); u = np.zeros(nl * 2); me.uv_layers["UVMap"].data.foreach_get("uv", u); u = u.reshape(-1, 2); m = sel[lp]; a = u[m]; lo, hi = a.min(0), a.max(0); U[m] = (a - lo) / (hi - lo) * [rect[1] - rect[0] - .008, rect[3] - rect[2] - .008] + [rect[0] + .004, rect[2] + .004]
        vi = np.zeros(nl, int); me.loops.foreach_get("vertex_index", vi); ov = np.zeros(len(me.vertices) * 3); me.attributes["orig"].data.foreach_get("vector", ov); co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", co); m = eye[lp]; e = ov.reshape(-1, 3)[vi][m]; e = e / np.linalg.norm(e, axis=1, keepdims=True); th = np.arccos(np.clip(e[:, 2], -1, 1)) / math.radians(100); h = np.maximum(np.hypot(e[:, 0], e[:, 1]), 1e-9); cx = co.reshape(-1, 3)[vi][m][:, 0]
        U[m] = np.stack([np.where(cx > np.median(cx), .07, .21) + e[:, 0] / h * th * .062, .93 + e[:, 1] / h * th * .062], 1); me.uv_layers["UVMap"].data.foreach_set("uv", U.ravel())
    inv = {i: n for n, i in T.items()}
    for n in ("Hair", "Beard", "Fur"):
        if n not in O: continue
        me = O[n].data; ov = np.zeros(len(me.vertices) * 3); me.attributes["orig"].data.foreach_get("vector", ov); ov = ov.reshape(-1, 3); vi = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); tg = np.zeros(len(me.polygons), int); me.attributes["tag"].data.foreach_get("value", tg); lt = np.zeros(len(me.polygons), int); me.polygons.foreach_get("loop_total", lt); tl = np.repeat(tg, lt); q = ov[vi]; uv = np.zeros((len(vi), 2))
        for t in np.unique(tl):
            m = tl == t; x0, x1, y0, y1, k = STR[inv[t]]; e = .003
            if inv[t] == "scalp": z = q[m]; a = np.arctan2(z[:, 0], -(z[:, 1] + .05)) / (2 * math.pi) + .5; h = (z[:, 2] - z[:, 2].min()) / np.ptp(z[:, 2]); uv[m] = np.stack([x0 + e + a * (x1 - x0 - 2 * e), y0 + e + h * (y1 - y0 - 2 * e)], 1); continue
            if inv[t] == "clash": uv[m] = np.stack([x0 + e + np.where(q[m][:, 0] >= 2, .5, 0) * (x1 - x0) + (q[m][:, 0] % 2).clip(0, 1) * ((x1 - x0) * .5 - 2 * e), y0 + e + q[m][:, 1] * (y1 - y0 - 2 * e)], 1); continue
            c = np.clip(np.floor(q[m][:, 0] - 1e-6), 0, k - 1) if inv[t] != "hair" else np.floor(q[m][:, 0]); cw = (x1 - x0) / k
            # a card's two edges sit on whole numbers: take the column from the polygon, not the corner
            if inv[t] != "hair": pid = np.repeat(np.arange(len(tg)), lt)[m]; mid = np.zeros(len(tg)); np.add.at(mid, pid, q[m][:, 0]); mid /= np.maximum(lt, 1); c = np.floor(mid[pid])
            f = np.clip(q[m][:, 0] - c, 0, 1); uv[m] = np.stack([x0 + cw * c + e + f * (cw - 2 * e), y1 - e - q[m][:, 1] * (y1 - y0 - 2 * e)], 1)
        me.uv_layers["UVMap"].data.foreach_set("uv", uv.ravel())
