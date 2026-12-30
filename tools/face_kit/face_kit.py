"""face_kit.py (v2: real face deformation): PRE-RIG face kit for img2model / AUTORI characters.

Run headless:  blender --background --python tools/face_kit/face_kit.py -- IN.glb OUT.glb [--proof DIR]
              [--mouth x,y,z] [--eyes xl,yl,zl,xr,yr,zr]   (override auto landmarks, metres, after normalise)

Stage 1 (this script, BEFORE rigging): normalise (height 1.7, feet z=0, centred x, front = -Y), find eye + mouth
landmarks from the albedo texture of front-facing head faces, then add separate overlay objects:
  FaceKit_Mouth   shape keys Basis(hidden in skull) / jawOpen / yell / chew   (cavity, lip rim, teeth, tongue)
  FaceKit_Eyelids shape keys Basis(hidden) / blink / blink_L / blink_R
Landmarks are written to custom props on the objects + FaceKit_landmarks.json so stage 2 can use them.
Stage 2 (the rigger): skin the BODY only, add a `jaw` bone at mouth z, bind FaceKit_* 100% to `head` (jaw optional).
Shape-key names are the game contract (rig_jake.gd / jake_level.gd).
"""
import sys, json, math
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
IN, OUT = Path(argv[0]), Path(argv[1])
PROOF = Path(argv[argv.index("--proof") + 1]) if "--proof" in argv else None
def vec_arg(flag, n):
    return [float(x) for x in argv[argv.index(flag) + 1].split(",")] if flag in argv else None
OV_MOUTH, OV_EYES = vec_arg("--mouth", 3), vec_arg("--eyes", 6)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(IN))
scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type == 'MESH']
body = max(meshes, key=lambda o: len(o.data.vertices))
# --- normalise: apply transforms, height 1.7, feet z=0, centre x/y ---
for o in scene.objects:
    o.parent = None if o.type == 'MESH' else o.parent
bpy.context.view_layer.update()
for o in meshes:
    o.data.transform(o.matrix_world); o.matrix_world.identity()
co = np.array([v.co[:] for v in body.data.vertices])
h = co[:, 2].max() - co[:, 2].min()
sc = 1.7 / h
for o in meshes:
    o.data.transform(__import__("mathutils").Matrix.Scale(sc, 4))
co = np.array([v.co[:] for v in body.data.vertices])
off = Vector((-(co[:, 0].max() + co[:, 0].min()) / 2, -(co[:, 1].max() + co[:, 1].min()) / 2, -co[:, 2].min()))
for o in meshes:
    o.data.transform(__import__("mathutils").Matrix.Translation(off))
bpy.context.view_layer.update()
H = 1.7

# --- albedo ---
img = None
for mat in body.data.materials:
    if mat and mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                img = n.image; break
    if img: break
W, Hh = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(Hh, W, 4)

def sample_rgb(uv):
    x = int(min(max(uv[0], 0), 0.9999) * W); y = int(min(max(uv[1], 0), 0.9999) * Hh)
    return px[y, x, :3]

# --- landmarks: front-facing head faces, dark = eye, red/dark low = mouth ---
me = body.data; me.calc_loop_triangles()
uvl = me.uv_layers.active.data
cen, rgb = [], []
for t in me.loop_triangles:
    n = t.normal
    if n.y > -0.45: continue
    c = sum((me.vertices[i].co for i in t.vertices), Vector()) / 3
    if c.z < 0.80 * H: continue
    uv = sum((uvl[l].uv for l in t.loops), Vector((0, 0))) / 3
    cen.append(c[:]); rgb.append(sample_rgb(uv))
cen, rgb = np.array(cen), np.array(rgb)
lum = rgb @ np.array([0.3, 0.59, 0.11])
head_top = co[:, 2].max()
# face box: skin-coloured front faces give hairline + centre + width; neck narrowest slice gives chin
skin_m = (lum > 0.28) & ((rgb[:, 0] - rgb[:, 2]) > 0.06) & (cen[:, 1] < np.percentile(cen[:, 1], 60))
zs = np.linspace(0.78 * H, 0.93 * H, 40)
wid = [np.ptp(co[(co[:, 2] > z) & (co[:, 2] < z + 0.01 * H), 0]) if ((co[:, 2] > z) & (co[:, 2] < z + 0.01 * H)).any() else 9 for z in zs]
z_neck = zs[int(np.argmin(wid))]
chin = z_neck + 0.02
face_pts = cen[skin_m & (cen[:, 2] > chin)]
hair_line = np.percentile(face_pts[:, 2], 97) if len(face_pts) else head_top - 0.1
cx = float(np.median(face_pts[:, 0])); fh = hair_line - chin
band = face_pts[np.abs(face_pts[:, 2] - (hair_line - 0.35 * fh)) < 0.05 * fh]
fw = np.percentile(band[:, 0], 95) - np.percentile(band[:, 0], 5) if len(band) > 5 else 0.7 * fh
def refine(c, win, want):  # snap a prior to the darkest (eye) / reddest-dark (mouth) spot nearby
    sel = (np.abs(cen[:, 0] - c[0]) < win) & (np.abs(cen[:, 2] - c[2]) < win * 0.6) & (cen[:, 1] < np.percentile(cen[:, 1], 60))
    if sel.sum() < 5: return np.array(c)
    score = lum[sel] if want == "dark" else lum[sel] - 0.5 * (rgb[sel, 0] - rgb[sel, 1])
    k = score <= np.percentile(score, 12)
    return np.median(cen[sel][k], axis=0)
ez = hair_line - 0.33 * fh; mz = ez - 0.64 * (hair_line - ez)
yfront = float(np.percentile(face_pts[:, 1], 20)) if len(face_pts) else -0.1
eyeL = refine((cx + 0.22 * fw, yfront, ez), 0.05 * fh, "dark"); eyeR = refine((cx - 0.22 * fw, yfront, ez), 0.05 * fh, "dark")
mouth = refine((cx, yfront, mz), 0.06 * fh, "red")
# keep symmetric & centred: lock eyes to a shared height, mouth to the centreline
ez2 = (eyeL[2] + eyeR[2]) / 2; eyeL[2] = eyeR[2] = ez2; mouth[0] = cx
eye_pts = mouth_pts = []
if OV_MOUTH: mouth = np.array(OV_MOUTH)
if OV_EYES: eyeL, eyeR = np.array(OV_EYES[:3]), np.array(OV_EYES[3:])
print("LANDMARKS", dict(mouth=mouth.round(4).tolist(), eyeL=eyeL.round(4).tolist(), eyeR=eyeR.round(4).tolist(), face=(round(float(hair_line),3), round(float(chin),3), round(float(fw),3))))
eye_sep = abs(eyeL[0] - eyeR[0])
S = eye_sep / 0.071   # Jake's eye separation = 0.071 -> uniform kit scale


bm = bmesh.new(); bm.from_mesh(body.data)
ey = (eyeL[1] + eyeR[1]) / 2; my = mouth[1]
hw = 0.45 * eye_sep                    # mouth half-width
ex, ezr = 0.34 * eye_sep, 0.26 * eye_sep   # eye region half-width / half-height

# 1) densify the front-face skin around eyes + mouth so the deformers have vertices to push
def near(v, c, rx, rz): return abs(v.co.x - c[0]) < rx and abs(v.co.z - c[2]) < rz and v.co.y < c[1] + 0.05
for _ in range(2):
    ed = [e for e in bm.edges if any(near(v, c, rx, rz) for v in e.verts for c, rx, rz in
          ((eyeL, ex * 1.5, ezr * 1.6), (eyeR, ex * 1.5, ezr * 1.6), (mouth, hw * 1.6, 0.05 * eye_sep * 8)))]
    bmesh.ops.subdivide_edges(bm, edges=ed, cuts=1, use_grid_fill=True)

# 2) cut a real lip slit: bisect at mouth height, then split the cut edges inside the mouth width
mz = float(mouth[2])
zone = [f for f in bm.faces if abs(f.calc_center_median().x - mouth[0]) < hw + 0.015 and abs(f.calc_center_median().z - mz) < 0.035 and f.calc_center_median().y < my + 0.04]
geom = list(zone) + [e for f in zone for e in f.edges] + [v for f in zone for v in f.verts]
r = bmesh.ops.bisect_plane(bm, geom=list(dict.fromkeys(geom)), plane_co=(0, 0, mz), plane_no=(0, 0, 1))
cut = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
slit = [e for e in cut if abs(e.verts[0].co.x - mouth[0]) < hw and abs(e.verts[1].co.x - mouth[0]) < hw and e.verts[0].co.y < my + 0.03 and e.verts[1].co.y < my + 0.03]

# Split edges ONLY on the interior of the slit, then cleanly duplicate the lower-lip edge vertices
# by detaching faces BELOW mz from faces ABOVE mz along the slit edges.
lower_faces_adj = {f for e in slit for f in e.link_faces if f.calc_center_median().z < mz}
upper_faces_adj = {f for e in slit for f in e.link_faces if f.calc_center_median().z >= mz}
res = bmesh.ops.split_edges(bm, edges=slit)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
# Recompute topological side for every vertex on the cut plane inside mouth width
slit_verts_now = {v for f in (lower_faces_adj | upper_faces_adj) for v in f.verts if abs(v.co.z - mz) < 1e-4 and abs(v.co.x - mouth[0]) < hw + 1e-4 and v.co.y < my + 0.035}
# If any vertex still links both an upper and a lower face near the slit, split it only at the corner
is_lower_v = set()
is_upper_v = set()
for v in slit_verts_now:
    zs = [f.calc_center_median().z for f in v.link_faces]
    if not zs: continue
    if all(zz < mz for zz in zs):
        is_lower_v.add(v)
    elif all(zz >= mz for zz in zs):
        is_upper_v.add(v)
print("SLIT edges", len(slit), "lower_only", len(is_lower_v), "upper_only", len(is_upper_v), "shared_corner", len(slit_verts_now - is_lower_v - is_upper_v))

bm.verts.index_update()
low_idx = {v.index for v in is_lower_v}
up_idx = {v.index for v in is_upper_v}
shared_idx = {v.index for v in (slit_verts_now - is_lower_v - is_upper_v)}
bm.to_mesh(body.data); bm.free(); body.data.update()
base = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
x, y, z = base[:, 0], base[:, 1], base[:, 2]
frontw = 1 - sstep(my + 0.02, my + 0.09, y)
dx = np.abs(x - mouth[0])
# Width of jaw motion starts strictly inside the cut slit (hw) at the lip line so NO uncut edge stretches,
# and widens slightly lower down near the chin for natural jaw drop.
dz_below = np.maximum(0.0, mz - z)
eff_hw = hw * 1.05 + 0.45 * np.minimum(dz_below, 0.05)
lip_lat = 1.0 - sstep(hw * 0.38, hw * 0.96, dx)
jaw_lat = 1.0 - sstep(hw * 0.45, eff_hw, dx)
# Smooth vertical falloff: 1 from lip line through chin, tapering smoothly to 0 into the neck
below_mask = sstep(chin - 0.035, chin + 0.01, z)
mjaw = np.where(z < mz - 1e-5, below_mask * jaw_lat * frontw, 0.0)
# At the slit edge itself, use the exact same smooth lip_lat so corners stay pinned with zero seam
for i in low_idx:
    mjaw[i] = float(lip_lat[i]) * float(frontw[i])
for i in up_idx:
    mjaw[i] = 0.0
for i in shared_idx:
    mjaw[i] = 0.0

def jaw_key(d):
    k = base.copy(); k[:, 2] -= mjaw * d; k[:, 1] += mjaw * d * 0.12; return k
def blink_key(c, f=1.0):
    k = base.copy()
    dx = (x - c[0]) / ex; dz = (z - c[2]) / np.where(z > c[2], ezr, ezr * 0.55)
    w = np.clip(1 - (dx * dx + dz * dz), 0, 1) ** 0.7 * (1 - sstep(ey + 0.03, ey + 0.08, y)) * f
    zc = c[2] - 0.15 * ezr
    k[:, 2] = z + (zc - z) * w * np.where(z > c[2], 0.95, 0.55)
    return k
d0 = 0.022 * (eye_sep / 0.053)
o = body
o.shape_key_add(name="Basis", from_mix=False)
for nm, arr in (("jawOpen", jaw_key(d0)), ("yell", jaw_key(1.35 * d0)), ("chew", jaw_key(0.45 * d0)),
                ("blink_L", blink_key(eyeL)), ("blink_R", blink_key(eyeR))):
    o.shape_key_add(name=nm, from_mix=False).data.foreach_set("co", arr.ravel())
both = blink_key(eyeL) + blink_key(eyeR) - base
o.shape_key_add(name="blink", from_mix=False).data.foreach_set("co", both.ravel())

# 3) mouth interior behind the slit: dark cavity, upper teeth (static), lower teeth + tongue (follow the jaw)
def mat(name, rgba, rough=0.7, spec=0.15):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Base Color"].default_value = rgba; b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = spec
    return m
m_cav = mat("fk_cavity", (0.05, 0.008, 0.012, 1), 0.95, 0.04); m_tee = mat("fk_teeth", (0.80, 0.76, 0.68, 1), 0.35, 0.3)
m_ton = mat("fk_tongue", (0.62, 0.18, 0.2, 1), 0.5, 0.2)
bmm = bmesh.new()
tag_layer = bmm.verts.layers.int.new("fk_tag")  # 0=cav, 1=up_teeth, 2=low_teeth, 3=tongue
TAG = {"cav": 0, "up": 1, "low": 2, "tongue": 3}
def surf_y(x_, z_):
    ok, loc, _, _ = body.ray_cast(Vector((x_, -1.0, z_)), Vector((0, 1, 0)))
    return float(loc.y) if ok else my
def blob(c, rx, ry, rz, mi, tag_name, segs=18, rings=9):
    vs = bmesh.ops.create_uvsphere(bmm, u_segments=segs, v_segments=rings, radius=1.0)["verts"]
    ti = TAG[tag_name]
    for v in vs:
        x_ = c[0] + v.co.x * rx; z_ = c[2] + v.co.z * rz
        v.co = Vector((x_, surf_y(x_, z_) + c[1] + v.co.y * ry, z_))
        v[tag_layer] = ti
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = True
# Depth behind the local front face surface (per-vertex raycast snapped):
cy_cav = 0.016
cy_tee = 0.0110
cy_ton = 0.0125
blob((mouth[0], cy_cav, mz - 0.012), hw * 1.25, 0.006, 0.024, 0, "cav", segs=22, rings=10)
blob((mouth[0], cy_tee, mz - 0.0010), hw * 0.72, 0.0022, 0.0030, 1, "up", segs=22, rings=8)
blob((mouth[0], cy_tee + 0.001, mz + 0.0010), hw * 0.62, 0.0020, 0.0026, 1, "low", segs=20, rings=8)
blob((mouth[0], cy_ton, mz - 0.0010), hw * 0.56, 0.0040, 0.0042, 2, "tongue", segs=18, rings=8)
bmm.verts.index_update(); bmm.verts.ensure_lookup_table()
tags = np.array([v[tag_layer] for v in bmm.verts], dtype=np.int32)
mesh = bpy.data.meshes.new("FaceKit_Mouth"); bmm.to_mesh(mesh); bmm.free()
mo = bpy.data.objects.new("FaceKit_Mouth", mesh); scene.collection.objects.link(mo)
for m in (m_cav, m_tee, m_ton): mesh.materials.append(m)
open_co = np.array([v.co[:] for v in mesh.vertices], dtype=np.float32)
# Hide Basis deeply inside the skull and pinched flat at mz so zero bleed at rest
hid = open_co.copy()
hid[:, 1] += 0.025
hid[:, 2] = mz + (hid[:, 2] - mz) * 0.05
hid[:, 0] = mouth[0] + (hid[:, 0] - mouth[0]) * 0.5
mo.data.vertices.foreach_set("co", hid.ravel()); mo.data.update()
mo.shape_key_add(name="Basis", from_mix=False)
for nm, dd in (("jawOpen", d0), ("yell", 1.35 * d0), ("chew", 0.45 * d0)):
    k = open_co.copy()
    is_cav = (tags == TAG["cav"])
    k[is_cav, 2] = mz + (k[is_cav, 2] - mz) * (0.45 + 0.72 * (dd / d0))
    is_low = (tags == TAG["low"])
    k[is_low, 2] -= dd * 0.78
    is_ton = (tags == TAG["tongue"])
    k[is_ton, 2] -= dd * 0.55
    mo.shape_key_add(name=nm, from_mix=False).data.foreach_set("co", k.ravel())

lm = dict(mouth=mouth.tolist(), eye_L=eyeL.tolist(), eye_R=eyeR.tolist(), scale=S, height=H, head_top=float(head_top),
          body_mesh=body.name, jaw_weight_note="FaceKit_Mouth binds to head; body shape keys jawOpen/yell/chew/blink* live on the body")
mo["facekit_landmarks"] = json.dumps(lm)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.with_suffix(".landmarks.json").write_text(json.dumps(lm, indent=1))
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format='GLB', export_morph=True, export_yup=True)
print("FACEKIT_EXPORTED", OUT, OUT.stat().st_size // 1024, "KB; keys:", [k.name for k in body.data.shape_keys.key_blocks])

if PROOF:
    PROOF.mkdir(parents=True, exist_ok=True)
    w = bpy.data.worlds.new("W"); scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.74, 0.78, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.5
    ft = Vector((cx, mouth[1], (mouth[2] + eyeL[2]) / 2))
    for nm, d, en in (("k", (-0.4, -0.85, 0.5), 3.4), ("f", (0.7, -0.6, 0.25), 1.9)):
        loc = ft + Vector(d).normalized() * 4
        bpy.ops.object.light_add(type='AREA', location=loc); l = bpy.context.active_object
        l.data.size = 2; l.data.energy = en * 70; l.rotation_euler = (ft - loc).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); scene.collection.objects.link(cam)
    scene.camera = cam; cd.type = 'ORTHO'; cd.ortho_scale = 0.40
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.device = 'CPU'; scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 520; scene.view_settings.view_transform = 'Standard'
    def shot(nm, vals, dvec=(0.12, -1, 0.03)):
        for k in body.data.shape_keys.key_blocks: k.value = vals.get(k.name, 0.0) if k.name != "Basis" else 0
        for k in mo.data.shape_keys.key_blocks:
            if k.name != "Basis": k.value = vals.get(k.name, 0.0)
        cam.location = ft + Vector(dvec).normalized() * 5
        cam.rotation_euler = (ft - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(PROOF / f"{nm}.png"); bpy.ops.render.render(write_still=True)
    shot("1_rest", {}); shot("2_blink", {"blink": 1}); shot("3_jawOpen", {"jawOpen": 1}); shot("4_yell", {"yell": 1}); shot("5_open_3q", {"jawOpen": 1}, (0.7, -1, 0.1))
