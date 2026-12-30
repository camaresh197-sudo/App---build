"""Writes the finished Jake: new meshes and paint on the old model's own bones and clips (their numbers are copied byte for byte)."""
import json, struct, sys
import numpy as np, cv2
from kit import Glb


class Out:
    def __init__(s): s.b = bytearray(); s.v = []; s.a = []
    def view(s, raw, target=None):
        while len(s.b) % 4: s.b.append(0)
        s.v.append({"buffer": 0, "byteOffset": len(s.b), "byteLength": len(raw), **({"target": target} if target else {})}); s.b += raw; return len(s.v) - 1
    def acc(s, x, kind, target=None, box=False):
        x = np.ascontiguousarray(x); ct = {"f4": 5126, "u1": 5121, "u2": 5123, "u4": 5125}[x.dtype.str[1:]]; a = {"bufferView": s.view(x.tobytes(), target), "componentType": ct, "count": len(x) if x.ndim > 1 else x.size, "type": kind}
        if box: a["min"], a["max"] = [float(q) for q in x.min(0)], [float(q) for q in x.max(0)]
        s.a.append(a); return len(s.a) - 1
    def copy(s, g, i):      # an accessor of the old file as it is
        a = dict(g.j["accessors"][i]); v = g.j["bufferViews"][a["bufferView"]]; assert "byteStride" not in v and "sparse" not in a; n = a["count"] * {5126: 4, 5123: 2, 5121: 1, 5125: 4}[a["componentType"]] * {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]; o = v.get("byteOffset", 0) + a.pop("byteOffset", 0); a["bufferView"] = s.view(g.b[o:o + n]); s.a.append(a); return len(s.a) - 1


def picture(im, ext, q=93):
    x = (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8); x = np.dstack([x[..., 2::-1], x[..., 3:]]) if x.shape[-1] == 4 else x[..., ::-1]; ok, b = cv2.imencode(ext, x, [cv2.IMWRITE_JPEG_QUALITY, q] if ext == ".jpg" else [cv2.IMWRITE_PNG_COMPRESSION, 9]); return b.tobytes(), "image/jpeg" if ext == ".jpg" else "image/png"


def four(W):      # the four strongest bones of every point
    i = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, i, 1).astype(np.float32); w[w < 1e-3] = 0; w /= w.sum(1, keepdims=True); i[w == 0] = 0; return i.astype(np.uint8), w


def write(path, old, meshes, mats, moved=None):
    """meshes: [(node name, [(part, material name)], names of face shapes)]; mats: {name: dict(albedo, normal, orm, emit, mask, double)}; moved: {bone: new rest place} for bones whose clips only turn them"""
    g = Glb(old); j, o = g.j, Out(); bones = j["skins"][0]["joints"]; assert set(bones) == set(range(len(bones))); nb = len(bones); nodes = [json.loads(json.dumps(n)) for n in j["nodes"][:nb]]; names, par, G = g.joints(); ib = g.acc(j["skins"][0]["inverseBindMatrices"]).astype(np.float32).copy()
    for b, p in (moved or {}).items():
        i = names.index(b); nd = nodes[bones[i]]; assert not nd.get("children"); L = np.linalg.inv(G[par[i]]) @ np.r_[p, 1]; nd["translation"] = [float(q) for q in L[:3]]; M = G[i].copy(); M[:3, 3] = p; ib[i] = np.linalg.inv(M).T.ravel()
    img, tex, mt, mi = [], [], [], {}
    def pic(x, what, ext, q=93): b, mime = picture(x, ext, q); img.append({"bufferView": o.view(b), "mimeType": mime, "name": what}); tex.append({"sampler": 0, "source": len(img) - 1}); return {"index": len(tex) - 1}
    for n, m in mats.items():
        d = {"name": n, "pbrMetallicRoughness": {"baseColorTexture": pic(m["albedo"], n[5:] + "_albedo", ".png" if m["albedo"].shape[-1] == 4 else ".jpg")}, "doubleSided": bool(m.get("double"))}; r = d["pbrMetallicRoughness"]
        if "orm" in m: r["metallicRoughnessTexture"] = pic(m["orm"], n[5:] + "_orm", ".jpg", 90); d["occlusionTexture"] = dict(r["metallicRoughnessTexture"])
        else: r["metallicFactor"], r["roughnessFactor"] = 0, m.get("rough", .8)
        if "normal" in m: d["normalTexture"] = pic(m["normal"], n[5:] + "_normal", ".jpg", 95)
        if "emit" in m: d["emissiveTexture"] = pic(m["emit"], n[5:] + "_emit", ".jpg", 90); d["emissiveFactor"] = [1, 1, 1]
        if "mask" in m: d["alphaMode"], d["alphaCutoff"] = "MASK", m["mask"]
        mi[n] = len(mt); mt.append(d)
    ms, at = [], {}
    for name, parts, shapes in meshes:
        pr = []
        for p, mat in parts:
            J, w = four(p["W"]); a = {"POSITION": o.acc(p["P"].astype(np.float32), "VEC3", 34962, True), "NORMAL": o.acc(p["N"].astype(np.float32), "VEC3", 34962), "TANGENT": o.acc(p["T"].astype(np.float32), "VEC4", 34962), "TEXCOORD_0": o.acc(p["UV"].astype(np.float32), "VEC2", 34962), "JOINTS_0": o.acc(J, "VEC4", 34962), "WEIGHTS_0": o.acc(w, "VEC4", 34962)}
            q = {"attributes": a, "indices": o.acc(p["F"].astype(np.uint16 if len(p["P"]) < 65535 else np.uint32).ravel(), "SCALAR", 34963), "material": mi[mat]}
            if shapes: q["targets"] = [{"POSITION": o.acc(p["S"][s].astype(np.float32), "VEC3", 34962, True), "NORMAL": o.acc(p["SN"][s].astype(np.float32), "VEC3", 34962)} for s in shapes]
            pr.append(q)
        at[name] = nb + len(ms); ms.append({"name": name, "primitives": pr, **({"weights": [0] * len(shapes), "extras": {"targetNames": list(shapes)}} if shapes else {})})
    root = bones[[i for i, p in enumerate(par) if p < 0][0]]; nodes += [{"mesh": i, "name": m["name"], "skin": 0} for i, m in enumerate(ms)] + [{"children": list(range(nb, nb + len(ms))) + [root], "name": "ChiliRig"}]; oldname = {i: n.get("name") for i, n in enumerate(j["nodes"])}; done, an = {}, []
    def once(i): done.setdefault(i, None); done[i] = o.copy(g, i) if done[i] is None else done[i]; return done[i]
    for a in j["animations"]:
        a = json.loads(json.dumps(a))
        for s in a["samplers"]: s["input"], s["output"] = once(s["input"]), once(s["output"])
        for c in a["channels"]:
            t = c["target"]
            if t["node"] >= nb: t["node"] = at[oldname[t["node"]]]
        an.append(a)
    sk = {"inverseBindMatrices": o.acc(ib, "MAT4"), "joints": bones, "name": j["skins"][0].get("name", "ChiliRig")}
    J = {"asset": {"version": "2.0", "generator": "tools/jake_model/build.py"}, "scene": 0, "scenes": [{"name": "Scene", "nodes": [len(nodes) - 1]}], "nodes": nodes, "meshes": ms, "skins": [sk], "materials": mt, "textures": tex, "images": img, "samplers": [{"magFilter": 9729, "minFilter": 9987}], "animations": an, "accessors": o.a, "bufferViews": o.v, "buffers": [{"byteLength": len(o.b)}]}
    js = json.dumps(J, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4); o.b += b"\0" * (-len(o.b) % 4); open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(o.b)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(o.b), 0x004E4942) + bytes(o.b))


def compare(a, b):      # largest difference of any bone in any clip, at every key and between keys: (turn, place)
    A, B = Glb(a), Glb(b); assert [n["name"] for n in A.j["animations"]] == [n["name"] for n in B.j["animations"]]; na, nb = A.joints(), B.joints(); assert na[0] == nb[0] and na[1] == nb[1]; worst = 0.
    for x, y in zip(A.j["animations"], B.j["animations"]):
        assert len(x["channels"]) == len(y["channels"])
        for c, d in zip(x["channels"], y["channels"]):
            assert c["target"]["path"] == d["target"]["path"] and A.j["nodes"][c["target"]["node"]]["name"] == B.j["nodes"][d["target"]["node"]]["name"]; s, t = x["samplers"][c["sampler"]], y["samplers"][d["sampler"]]; assert s.get("interpolation") == t.get("interpolation")
            for k in ("input", "output"): worst = max(worst, float(np.abs(A.acc(s[k]) - B.acc(t[k])).max()))
    r = np.abs(na[2] - nb[2]).max((1, 2)); return worst, {na[0][i]: round(float(r[i]) * 1000, 2) for i in np.where(r > 1e-7)[0]}
