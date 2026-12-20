"""Render preview tiles for STEEL SUIT from the exported GLB.

Usage:
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup \
      -P tools/pillar_suit/render_previews.py -- [turnaround|parts|poses|all]

Tiles are written to preview/pillar_suit/_work/ and then composited into
turnaround.png / parts.png / poses.png by tools/pillar_suit/composite_previews.py.
"""
import bpy
import bmesh
import json
import math
import os
import sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_suit as bs  # noqa: E402  (constants only; main() is not run)

GLB = os.path.join(ROOT, "godot", "hula", "art", "robot_suit.glb")
OUT = os.path.join(ROOT, "preview", "pillar_suit")
WORK = os.path.join(OUT, "_work")
os.makedirs(WORK, exist_ok=True)


def hex_lin(h):
    h = h.lstrip("#")
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


# ----------------------------------------------------------------------------
# scene import + studio
# ----------------------------------------------------------------------------
def import_model():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                 bpy.data.lights, bpy.data.worlds, bpy.data.curves):
        for d in list(coll):
            coll.remove(d)
    bpy.ops.import_scene.gltf(filepath=GLB)
    bpy.context.view_layer.update()
    return {o.name: o for o in bpy.data.objects}


def make_mat(name, base_hex, metallic=0.0, rough=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    rgb = hex_lin(base_hex)
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return m


def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_shadows = True
    try:
        sc.eevee.use_raytracing = True
        sc.eevee.ray_tracing_method = "SCREEN"
    except Exception:
        pass
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_percentage = 100
    sc.render.use_file_extension = True
    # colour management (overridable for look tests)
    vt_want = os.environ.get("SUIT_VT", "Standard")
    look_want = os.environ.get("SUIT_LOOK", "None")
    for vt in (vt_want, "AgX", "Filmic", "Standard"):
        try:
            sc.view_settings.view_transform = vt
            print("view_transform:", vt)
            break
        except Exception:
            continue
    for look in (look_want, "None", "AgX - Medium High Contrast"):
        try:
            sc.view_settings.look = look
            print("look set:", look)
            break
        except Exception:
            continue
    try:
        sc.view_settings.exposure = float(os.environ.get("SUIT_EXPOSURE", "-0.22"))
    except Exception:
        pass
    # world
    w = bpy.data.worlds.new("PreviewWorld")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*hex_lin("#0C1322"), 1.0)
    bg.inputs[1].default_value = 0.55
    sc.world = w
    return sc


def make_cyclorama():
    """Studio sweep in local rig coords: camera at +Y, sweep behind at -Y and under at Z=0."""
    rows = []
    rows.append((16.0, 0.0))
    rows.append((7.0, 0.0))
    rows.append((3.0, 0.0))
    rows.append((0.0, 0.0))
    rows.append((-2.0, 0.0))
    R = 2.0
    for k in range(1, 25):
        th = math.radians(-90.0 - 90.0 * k / 24.0)
        rows.append((-2.0 + R * math.cos(th), 2.0 + R * math.sin(th)))
    rows.append((-4.0, 5.0))
    rows.append((-4.0, 9.0))
    rows.append((-4.0, 15.0))
    xs = (-20.0, 20.0)
    verts = []
    for (y, z) in rows:
        for x in xs:
            verts.append((x, y, z))
    faces = []
    for i in range(len(rows) - 1):
        a = 2 * i
        b = 2 * (i + 1)
        # A=-x,row_i  B=-x,row_i+1  C=+x,row_i+1  D=+x,row_i  -> normal up on floor
        faces.append((a, b, b + 1, a + 1))
    mesh = bpy.data.meshes.new("PreviewCyclorama")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True
    mat = make_mat("Preview_Backdrop", "#243247", 0.0, 0.78)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("PreviewCyclorama", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_rig():
    rig = bpy.data.objects.new("StudioRig", None)
    bpy.context.scene.collection.objects.link(rig)
    cyc = make_cyclorama()
    cyc.parent = rig

    target_local = Vector((0.0, 0.0, 1.34))
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.45
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.parent = rig
    cam.location = (0.0, 9.0, 1.34)
    cam.rotation_euler = (Vector(target_local) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam

    def add_light(name, pos, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.shape = "DISK"
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.parent = rig
        lo.location = pos
        lo["base_energy"] = energy
        lo.rotation_euler = (Vector(target_local) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        return lo, pos, color

    lights = [
        add_light("Key", (-3.8, 4.8, 3.2), 900.0, 3.2, (1.0, 0.94, 0.86)),
        add_light("Fill", (4.4, 3.6, 1.5), 500.0, 4.5, (0.78, 0.88, 1.0)),
        add_light("Rim", (1.6, -3.6, 3.8), 1150.0, 2.6, (0.72, 0.9, 1.0)),
        add_light("Top", (0.0, 0.8, 4.6), 170.0, 5.0, (1.0, 0.97, 0.92)),
    ]
    return {"rig": rig, "cyc": cyc, "cam": cam, "lights": lights}


def set_rig(studio, az_deg, target_godot=(0.0, 1.34, 0.0), elev_deg=0.0, dist=9.0):
    """Rotate/move rig so camera sits at az (0=front, 90=character's left side) and elev."""
    rig = studio["rig"]
    az = math.radians(az_deg)
    el = math.radians(elev_deg)
    rig.rotation_euler = (0.0, 0.0, -az)
    # target in Blender coords, then into rig-local coords (Rz(+az))
    gx, gy, gz = target_godot
    tb = Vector((gx, -gz, gy))
    ca, sa = math.cos(az), math.sin(az)
    t_local = Vector((tb.x * ca - tb.y * sa, tb.x * sa + tb.y * ca, tb.z))
    cam = studio["cam"]
    cam_pos = t_local + Vector((0.0, dist * math.cos(el), dist * math.sin(el)))
    cam.location = cam_pos
    cam.rotation_euler = (t_local - cam_pos).to_track_quat("-Z", "Y").to_euler()
    for lo, base_pos, _ in studio["lights"]:
        lo.location = t_local + Vector(base_pos)
        lo.rotation_euler = (t_local - lo.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def render_to(path, res_x, res_y, transparent=False):
    sc = bpy.context.scene
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.film_transparent = transparent
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def fit_ortho_scale(cam, points_blender, aspect, margin=1.14):
    """points_blender: world points to fit. Sets cam.ortho_scale."""
    R = cam.rotation_euler.to_matrix()
    right = R @ Vector((1, 0, 0))
    up = R @ Vector((0, 1, 0))
    xs = [p.dot(right) for p in points_blender]
    ys = [p.dot(up) for p in points_blender]
    W = max(xs) - min(xs)
    H = max(ys) - min(ys)
    if aspect >= 1.0:
        scale = max(W, H * aspect)
    else:
        scale = max(H, W / aspect)
    cam.data.ortho_scale = max(0.2, scale * margin)


def object_bounds_points(objs):
    """8 bbox corners (or all verts) in Blender world space for given mesh objects."""
    pts = []
    for o in objs:
        if o.type != "MESH":
            continue
        M = o.matrix_world
        for v in o.data.vertices:
            pts.append(M @ v.co)
    return pts


# ----------------------------------------------------------------------------
# turnaround
# ----------------------------------------------------------------------------
def stage_turnaround(studio):
    set_light_scale(studio, 1.0)
    studio["cyc"].hide_render = False
    views = [
        ("front", 0.0, 5.0),
        ("side", 90.0, 5.0),
        ("three_quarter", 38.0, 5.0),
        ("back", 180.0, 5.0),
    ]
    cam = studio["cam"]
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 3.42
    for name, az, el in views:
        set_rig(studio, az, target_godot=(0.0, 1.34, 0.0), elev_deg=el)
        # keep horizontal cameras for a clean turnaround
        render_to(os.path.join(WORK, "turn_%s.png" % name), 800, 1000, transparent=False)


# ----------------------------------------------------------------------------
# parts contact sheet
# ----------------------------------------------------------------------------
def point_studio_at(studio, center_b, az_deg, elev_deg, dist=9.0):
    """Aim camera + lights at a Blender-world point (rig stays at origin, rotates by -az)."""
    rig = studio["rig"]
    az = math.radians(az_deg)
    el = math.radians(elev_deg)
    rig.rotation_euler = (0.0, 0.0, -az)
    Rz_inv = Matrix.Rotation(az, 3, "Z")
    t_local = Rz_inv @ Vector(center_b)
    dir_world = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    dir_local = Rz_inv @ dir_world
    cam = studio["cam"]
    cam.location = t_local + dir_local * dist
    cam.rotation_euler = (t_local - cam.location).to_track_quat("-Z", "Y").to_euler()
    for lo, base_pos, _ in studio["lights"]:
        lo.location = t_local + Vector(base_pos)
        lo.rotation_euler = (t_local - lo.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def set_light_scale(studio, scale):
    for lo, _, _ in studio["lights"]:
        lo.data.energy = lo["base_energy"] * scale


def stage_parts(studio, objs):
    mesh_names = [n for n, _, _ in bs.HIERARCHY]
    cam = studio["cam"]
    studio["cyc"].hide_render = True
    set_light_scale(studio, 0.74)
    cam.data.type = "ORTHO"
    for idx, name in enumerate(mesh_names):
        for n, o in objs.items():
            if o.type == "MESH":
                o.hide_render = (n != name)
        target_obj = objs[name]
        bpy.context.view_layer.update()
        pts = object_bounds_points([target_obj])
        mins = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        maxs = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        center = (mins + maxs) * 0.5
        # mirror pairs get a mirrored 3/4 view; under-foot glow discs are viewed from below
        if name.startswith("thruster_foot"):
            az = 24.0 if name.endswith("_L") else -24.0
            el = -52.0
        else:
            az = 34.0 if not name.endswith("_R") else -34.0
            el = 14.0
        point_studio_at(studio, center, az, el)
        res_x, res_y = 420, 320
        fit_ortho_scale(cam, pts, res_x / res_y, margin=1.22)
        render_to(os.path.join(WORK, "part_%02d_%s.png" % (idx, name)), res_x, res_y, transparent=True)
    # restore
    for o in objs.values():
        if o.type == "MESH":
            o.hide_render = False
    studio["cyc"].hide_render = False
    set_light_scale(studio, 1.0)


# ----------------------------------------------------------------------------
# posing (design-space rotations -> Blender local matrices)
# ----------------------------------------------------------------------------
def design_to_blender_matrix(Rd):
    # C maps design (x,y,z) -> Blender (x,-z,y)
    Cm = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
    return Cm @ Rd @ Cm.transposed()


def apply_pose(objs, rots=None, translations=None):
    """rots: {node: 3x3 design rotation matrix}; translations: {node: (dx,dy,dz) design}."""
    rots = rots or {}
    translations = translations or {}
    piv = dict(bs.PIV)
    parent_of = {n: p for n, p, _ in bs.HIERARCHY}
    parent_of["Suit"] = None
    tmp = {}
    for name, parent, _ in bs.HIERARCHY:
        pp = Vector((0, 0, 0)) if parent == "Suit" else piv[parent]
        td = piv[name] - pp + Vector(translations.get(name, (0.0, 0.0, 0.0)))
        Rd = rots.get(name, Matrix.Identity(3))
        Rb = design_to_blender_matrix(Rd)
        T = Matrix.Translation(Vector(bs.g2b(td))) @ Rb.to_4x4()
        obj = objs[name]
        obj.rotation_mode = "QUATERNION"
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = T
    bpy.context.view_layer.update()


def reset_pose(objs):
    apply_pose(objs, {}, {})


def pose_bounds_godot(objs):
    gmin = Vector((1e9, 1e9, 1e9))
    gmax = Vector((-1e9, -1e9, -1e9))
    for name, _, _ in bs.HIERARCHY:
        o = objs[name]
        M = o.matrix_world
        for v in o.data.vertices:
            w = M @ v.co
            g = Vector((w.x, w.z, -w.y))
            for k in range(3):
                gmin[k] = min(gmin[k], g[k])
                gmax[k] = max(gmax[k], g[k])
    return gmin, gmax


def frame_posed_camera(studio, az_deg, elev_deg, gmin, gmax, res_x, res_y, margin=1.10):
    center_g = (gmin + gmax) * 0.5
    center_b = (center_g.x, -center_g.z, center_g.y)
    point_studio_at(studio, center_b, az_deg, elev_deg)
    cam = studio["cam"]
    cam.data.type = "ORTHO"
    pts = []
    for x in (gmin.x, gmax.x):
        for y in (gmin.y, gmax.y):
            for z in (gmin.z, gmax.z):
                pts.append(Vector((x, -z, y)))
    fit_ortho_scale(cam, pts, res_x / res_y, margin=margin)


def stage_poses(studio, objs):
    rx, ry, rz = lambda a: bs.rot("X", a), lambda a: bs.rot("Y", a), lambda a: bs.rot("Z", a)
    res_x, res_y = 760, 960
    cam = studio["cam"]
    cam.data.type = "ORTHO"
    studio["cyc"].hide_render = False
    set_light_scale(studio, 1.0)

    poses = []

    # 1. PUNCH: right arm straight forward, left arm guard, torso twist
    poses.append({
        "name": "punch",
        "az": -60.0, "el": 7.0,
        "rots": {
            "torso": ry(14),
            "head": ry(-14),
            "shoulder_R": rx(90),
            "forearm_L": rx(100),
            "shoulder_L": rx(42),
            "fist_R": rx(0),
        },
        "trans": {},
    })
    # 2. VICTORY: both arms raised in a wide V, clear of the 1.4 m sombrero brim.
    # Godot default YXZ order: rotation_degrees = (150, 0, +25) for L / (150, 0, -25) for R
    # == Rx(150) * Rz(+25) / Rz(-25): the Z part spreads the arm to 45 deg, X lifts it up/forward.
    poses.append({
        "name": "victory",
        "az": 24.0, "el": 5.0,
        "rots": {
            "shoulder_L": rx(150) @ rz(25),
            "shoulder_R": rx(150) @ rz(-25),
            "forearm_L": rx(12),
            "forearm_R": rx(12),
            "head": rx(8),
            "torso": rx(-5),
        },
        "trans": {},
    })
    # 3. SITTING: hips +90 (thighs forward), knees -90 (shins down), pelvis lowered 0.55 m
    poses.append({
        "name": "sitting",
        "az": 36.0, "el": 9.0,
        "rots": {
            "thigh_L": rx(90),
            "thigh_R": rx(90),
            "shin_L": rx(-90),
            "shin_R": rx(-90),
            "shoulder_L": rx(28),
            "shoulder_R": rx(28),
            "forearm_L": rx(55),
            "forearm_R": rx(55),
        },
        "trans": {"pelvis": (0.0, -0.55, 0.0)},
    })

    for pose in poses:
        reset_pose(objs)
        apply_pose(objs, pose["rots"], pose["trans"])
        gmin, gmax = pose_bounds_godot(objs)
        frame_posed_camera(studio, pose["az"], pose["el"], gmin, gmax, res_x, res_y, margin=1.14)
        render_to(os.path.join(WORK, "pose_%s.png" % pose["name"]), res_x, res_y, transparent=False)
    reset_pose(objs)


def main():
    argv = sys.argv
    stage = "all"
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if rest:
            stage = rest[0]
    setup_render()
    objs = import_model()
    studio = make_rig()
    if stage in ("turnaround", "all"):
        stage_turnaround(studio)
    if stage in ("parts", "all"):
        stage_parts(studio, objs)
    if stage in ("poses", "all"):
        stage_poses(studio, objs)


if __name__ == "__main__":
    main()
