"""face_kit.py: PRE-RIG face kit for img2model / AUTORI characters.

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

def surf_y(x, z, fb):
    ok, loc, _, _ = body.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    return float(loc.y) if ok else fb

def mat(name, rgba, rough=0.7, spec=0.15):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Base Color"].default_value = rgba; b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = spec
    return m

# skin/lip colours sampled from the albedo around the mouth
def avg_rgb(c, r):
    sel = np.linalg.norm(cen - c, axis=1) < r
    return rgb[sel].mean(axis=0) if sel.any() else np.array([0.6, 0.4, 0.3])
skin = avg_rgb((eyeL + eyeR) / 2 - np.array([0, 0, 0.03 * S]), 0.02 * S) * 0.78
lipc = np.clip(avg_rgb(mouth, 0.012 * S) * 0.8, 0, 1)
m_lip = mat("fk_lip", (*lipc, 1), 0.72); m_cav = mat("fk_cavity", (0.06, 0.01, 0.016, 1), 0.94, 0.04)
m_tee = mat("fk_teeth", (0.92, 0.89, 0.80, 1), 0.3, 0.32); m_ton = mat("fk_tongue", (0.68, 0.2, 0.24, 1), 0.46, 0.22)
m_skin = mat("fk_lid", (*skin, 1), 0.82, 0.1); m_lash = mat("fk_lash", (0.045, 0.024, 0.016, 1), 0.82, 0.06)

def blob(bm, c, rx, ry, rz, mi, yo, segs=20, rings=10):
    vs = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)["verts"]
    for v in vs:
        x = c[0] + v.co.x * rx * S; z = c[2] + v.co.z * rz * S
        v.co = Vector((x, surf_y(x, z, c[1]) + yo * S + v.co.y * ry * S, z))
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = True

def finish(name, bm, mats, hidden, keys):
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    o = bpy.data.objects.new(name, mesh); scene.collection.objects.link(o)
    for m in mats: mesh.materials.append(m)
    open_co = np.array([v.co[:] for v in mesh.vertices], dtype=np.float32)
    mesh.vertices.foreach_set("co", hidden(open_co).ravel()); mesh.update()
    o.shape_key_add(name="Basis", from_mix=False)
    for k, arr in keys(open_co):
        o.shape_key_add(name=k, from_mix=False).data.foreach_set("co", arr.ravel())
    return o

# ---- mouth ----
mc = mouth
bm = bmesh.new()
blob(bm, mc, 0.031, 0.004, 0.0195, 0, -0.0012, 22)
blob(bm, mc, 0.0265, 0.0038, 0.015, 1, -0.0036, 22)
blob(bm, mc + [0, 0, 0.0096 * S], 0.0215, 0.003, 0.0046, 2, -0.0054, 18, 8)
blob(bm, mc - [0, 0, 0.0102 * S], 0.0175, 0.0026, 0.0032, 2, -0.0052, 16, 8)
blob(bm, mc - [0, 0, 0.0068 * S], 0.016, 0.0032, 0.0056, 3, -0.0058, 16, 8)
def m_hidden(a):
    a = a.copy(); a[:, 1] += 0.048 * S; a[:, 2] = mc[2] + (a[:, 2] - mc[2]) * 0.06; a[:, 0] = mc[0] + (a[:, 0] - mc[0]) * 0.2; return a
def m_keys(a):
    ch = a.copy(); ch[:, 2] = mc[2] + (ch[:, 2] - mc[2]) * 0.55
    return [("jawOpen", a), ("yell", a), ("chew", ch)]
mouth_o = finish("FaceKit_Mouth", bm, [m_lip, m_cav, m_tee, m_ton], m_hidden, m_keys)

# ---- eyelids ----
bm = bmesh.new(); side = []
for c, sd in ((eyeL, "L"), (eyeR, "R")):
    n0 = len(bm.verts); blob(bm, c, 0.0225, 0.0036, 0.0155, 0, -0.0018, 18)
    side += [sd] * (len(bm.verts) - n0)
    n0 = len(bm.verts)
    vs = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=6, radius=1.0)["verts"]
    for v in vs:
        t = v.co.x; x = c[0] + t * 0.0205 * S; z = c[2] - 0.004 * S + 0.0034 * S * t * t + v.co.z * 0.002 * S
        v.co = Vector((x, surf_y(x, z, c[1]) - 0.0046 * S + v.co.y * 0.0018 * S, z))
    for f in {f for v in vs for f in v.link_faces}: f.material_index = 1; f.smooth = True
    side += [sd] * (len(bm.verts) - n0)
def e_hidden(a):
    a = a.copy(); a[:, 1] += 0.052 * S; a[:, 2] += 0.008 * S; return a
def e_keys(a):
    hid = e_hidden(a); l = hid.copy(); r = hid.copy()
    for i, sd in enumerate(side):
        (l if sd == "L" else r)[i] = a[i]
    return [("blink", a), ("blink_L", l), ("blink_R", r)]
lids_o = finish("FaceKit_Eyelids", bm, [m_skin, m_lash], e_hidden, e_keys)

lm = dict(mouth=mouth.tolist(), eye_L=eyeL.tolist(), eye_R=eyeR.tolist(), scale=S, height=H, head_top=float(head_top))
for o in (mouth_o, lids_o):
    o["facekit_landmarks"] = json.dumps(lm)
OUT.parent.mkdir(parents=True, exist_ok=True)
(OUT.with_suffix(".landmarks.json")).write_text(json.dumps(lm, indent=1))
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format='GLB', export_morph=True, export_yup=True)
print("FACEKIT_EXPORTED", OUT, OUT.stat().st_size // 1024, "KB")

# ---- proof renders ----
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
    scene.camera = cam; cd.type = 'ORTHO'; cd.ortho_scale = 0.55
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.device = 'CPU'; scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 520; scene.view_settings.view_transform = 'Standard'
    def shot(nm, blink, jaw):
        for o, k, v in ((lids_o, "blink", blink), (mouth_o, "jawOpen", jaw)):
            o.data.shape_keys.key_blocks[k].value = v
        cam.location = ft + Vector((0.15, -1, 0.03)).normalized() * 5
        cam.rotation_euler = (ft - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(PROOF / f"{nm}.png"); bpy.ops.render.render(write_still=True)
    shot("1_rest", 0, 0); shot("2_blink", 1, 0); shot("3_open", 0, 1)
