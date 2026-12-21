"""Stage 4: python3 splice.py RIG.glb MESH.glb OUT.glb
Keeps RIG's nodes, skin (rest pose, inverse binds) and every animation byte for byte; replaces its meshes, materials and images with MESH's."""
import json, struct, sys
import numpy as np
def load(p):
    d = open(p, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; return json.loads(d[20:20 + n]), d[28 + n:]
R, rb = load(sys.argv[1]); M, mb = load(sys.argv[2]); out = dict(asset=R["asset"], scene=R.get("scene", 0), accessors=[], bufferViews=[]); BIN = bytearray()
def view(raw, bv):
    while len(BIN) % 4: BIN.append(0)
    n = {k: v for k, v in bv.items() if k in ("target", "byteStride")}; n.update(buffer=0, byteOffset=len(BIN), byteLength=len(raw)); BIN.extend(raw); out["bufferViews"].append(n); return len(out["bufferViews"]) - 1
class Src:
    def __init__(s, g, b): s.g, s.b, s.va, s.aa = g, b, {}, {}
    def raw(s, i): v = s.g["bufferViews"][i]; o = v.get("byteOffset", 0); return s.b[o:o + v["byteLength"]]
    def v(s, i):
        if i not in s.va: s.va[i] = view(s.raw(i), s.g["bufferViews"][i])
        return s.va[i]
    def a(s, i):
        if i not in s.aa:
            q = json.loads(json.dumps(s.g["accessors"][i]))
            if "bufferView" in q: q["bufferView"] = s.v(q["bufferView"])
            if "sparse" in q: q["sparse"]["indices"]["bufferView"] = s.v(q["sparse"]["indices"]["bufferView"]); q["sparse"]["values"]["bufferView"] = s.v(q["sparse"]["values"]["bufferView"])
            out["accessors"].append(q); s.aa[i] = len(out["accessors"]) - 1
        return s.aa[i]
r, m = Src(R, rb), Src(M, mb)
keep = [i for i, n in enumerate(R["nodes"]) if "mesh" not in n]; nm = {o: k for k, o in enumerate(keep)}; nodes = []; par = next((i for i, n in enumerate(R["nodes"]) if any("mesh" in R["nodes"][c] for c in n.get("children", []))), None)
for i in keep:
    n = dict(R["nodes"][i])
    if "children" in n: n["children"] = [nm[c] for c in n["children"] if c in nm]
    nodes.append(n)
sk = R["skins"][0]; out["skins"] = [dict(name=sk.get("name", "rig"), joints=[nm[j] for j in sk["joints"]], inverseBindMatrices=r.a(sk["inverseBindMatrices"]))]
if "skeleton" in sk: out["skins"][0]["skeleton"] = nm[sk["skeleton"]]
out["animations"] = [dict(name=a["name"], channels=[dict(sampler=c["sampler"], target=dict(c["target"], node=nm[c["target"]["node"]])) for c in a["channels"]], samplers=[dict(s, input=r.a(s["input"]), output=r.a(s["output"])) for s in a["samplers"]]) for a in R["animations"]]
# joint order: MESH's skin -> RIG's skin, by bone name
ri = {R["nodes"][j]["name"]: k for k, j in enumerate(sk["joints"])}; done = set()
for k, s in enumerate(M["skins"]):
    lut = np.array([ri[M["nodes"][j]["name"]] for j in s["joints"]]); mb2 = bytearray(m.b)
    for n in M["nodes"]:
        if n.get("skin") != k: continue
        for p in M["meshes"][n["mesh"]]["primitives"]:
            i = p["attributes"]["JOINTS_0"]
            if i in done: continue
            done.add(i); a = M["accessors"][i]; bv = M["bufferViews"][a["bufferView"]]; dt = {5121: np.uint8, 5123: np.uint16}[a["componentType"]]; assert not bv.get("byteStride") or bv["byteStride"] == 4 * dt().itemsize; o = bv.get("byteOffset", 0) + a.get("byteOffset", 0); q = np.frombuffer(bytes(mb2[o:o + a["count"] * 4 * dt().itemsize]), dt); raw = lut[q].astype(dt).tobytes(); mb2[o:o + len(raw)] = raw
    m.b = bytes(mb2)
out["images"] = [dict(name=i["name"], mimeType=i["mimeType"], bufferView=m.v(i["bufferView"])) for i in M["images"]]; out["textures"], out["samplers"], out["materials"] = M["textures"], M.get("samplers", []), M["materials"]; out["meshes"] = []; top = []
for n in M["nodes"]:
    if "mesh" not in n: continue
    q = M["meshes"][n["mesh"]]; prims = [dict({k: v for k, v in p.items() if k not in ("attributes", "indices", "targets")}, attributes={k: m.a(v) for k, v in p["attributes"].items()}, indices=m.a(p["indices"]), **({"targets": [{k: m.a(v) for k, v in t.items()} for t in p["targets"]]} if "targets" in p else {})) for p in q["primitives"]]
    out["meshes"].append({k: v for k, v in dict(name=n["name"], primitives=prims, weights=q.get("weights"), extras=q.get("extras")).items() if v is not None}); nodes.append(dict(name=n["name"], mesh=len(out["meshes"]) - 1, skin=0)); top.append(len(nodes) - 1)
if par is not None: nodes[nm[par]]["children"] = nodes[nm[par]].get("children", []) + top
out["nodes"] = nodes; out["scenes"] = [dict(s, nodes=[nm[i] for i in s["nodes"] if i in nm] + ([] if par is not None else top)) for s in R["scenes"]]; out["buffers"] = [dict(byteLength=len(BIN))]
ex = set(R.get("extensionsUsed", [])) | set(M.get("extensionsUsed", []))
if ex: out["extensionsUsed"] = sorted(ex)
if not out["samplers"]: del out["samplers"]
j = json.dumps(out, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); BIN += b"\0" * (-len(BIN) % 4)
open(sys.argv[3], "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(BIN)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(BIN), b"BIN\0") + bytes(BIN)); print("GLB", 28 + len(j) + len(BIN), "clips", len(out["animations"]), "joints", len(sk["joints"]), "surfaces", sum(len(q["primitives"]) for q in out["meshes"]))
