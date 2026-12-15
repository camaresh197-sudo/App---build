"""Make a hair-only GLB (skeleton + two hair meshes, no anims) for fast Blender import."""
import sys, os, copy
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prune_glb_morphs.py")
ns = {"__file__": src, "__name__": "prune_glb_morphs"}
exec(compile(open(src, encoding="utf-8").read(), src, "exec"), ns)

inp, outp = sys.argv[1], sys.argv[2]
TARGETS = {"Jeff_14_hair_blond2", "Jeff_15_hair_blond"}
doc, blob, rest = ns["read_glb"](inp)
keep_meshes = []
mesh_map = {}
for ni, n in enumerate(doc["nodes"]):
    if "mesh" in n:
        mname = doc["meshes"][n["mesh"]].get("name", "")
        if mname in TARGETS:
            mesh_map[n["mesh"]] = len(keep_meshes)
            keep_meshes.append(doc["meshes"][n["mesh"]])
        else:
            del n["mesh"]
            if "skin" in n:
                del n["skin"]
doc["meshes"] = keep_meshes
for n in doc["nodes"]:
    if "mesh" in n:
        n["mesh"] = mesh_map[n["mesh"]]
doc.pop("animations", None)
blob = ns["compact"](doc, blob, print)
ns["write_glb"](outp, doc, blob, rest)
print("wrote", outp, os.path.getsize(outp))
