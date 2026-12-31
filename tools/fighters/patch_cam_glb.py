"""Repair Cam's exported cam.glb so Godot draws the hair, brows, lashes and eye corners in their own colour.

Cam.blend gives these meshes a 'tone' vertex colour (tools/fighters/duo/head_look.py material(vcol=True)), multiplied with
the texture by a VectorMath node. Blender's glTF exporter does not follow that node: it writes the 'tone' layer as
COLOR_1 and leaves COLOR_0 plain white, and it exports the cap material's soft glow (texture * tone) as grey emission.
Godot reads only COLOR_0 and multiplies it with the albedo texture, so the hair came out white.
This promotes COLOR_1 to COLOR_0 on those primitives and drops the cap's grey emission.

Run after exporting cam.glb from Cam.blend:  python tools/fighters/patch_cam_glb.py [path/to/cam.glb]
"""
import json, struct, sys

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else r"godot/hula/art/cam.glb"
    b = open(path, "rb").read()
    magic, ver, total = struct.unpack_from("<III", b, 0)
    assert magic == 0x46546C67 and ver == 2, "not a GLB"
    off = 12; chunks = []
    while off < total:
        n, t = struct.unpack_from("<II", b, off); chunks.append((t, b[off + 8: off + 8 + n])); off += 8 + n
    j = json.loads(chunks[0][1]); bin_ = chunks[1][1]
    fixed = []
    def view(i):
        a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]
        s = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        c = {5121: ("B", 1), 5123: ("H", 2), 5126: ("f", 4)}[a["componentType"]]
        k = {"VEC3": 3, "VEC4": 4}[a["type"]]
        return struct.unpack_from("<%d%s" % (a["count"] * k, c[0]), bin_, s)
    for m in j["meshes"]:
        for p in m["primitives"]:
            at = p["attributes"]; mat = j["materials"][p["material"]]["name"]
            if "COLOR_1" not in at: continue
            c0 = view(at["COLOR_0"]); c1 = j["accessors"][at["COLOR_1"]]
            assert all(x == 255 for x in c0), "%s: COLOR_0 is not white, check before patching" % m["name"]
            assert c1["count"] == j["accessors"][at["COLOR_0"]]["count"] and c1["type"] == "VEC4"
            p["attributes"]["COLOR_0"] = p["attributes"].pop("COLOR_1")
            fixed.append("%s (%s)" % (m["name"], mat))
    for mat in j["materials"]:
        if mat.get("name") == "cap" and "emissiveTexture" in mat:
            for k in ("emissiveTexture", "emissiveFactor"):
                mat.pop(k, None)
            fixed.append("cap emission off")
    js = json.dumps(j, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    bn = bin_ + b"\0" * ((4 - len(bin_) % 4) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bn))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bn), 0x004E4942) + bn
    open(path, "wb").write(out)
    print("patched", path, "->", ", ".join(fixed))

if __name__ == "__main__":
    main()
