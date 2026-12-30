"""Validation, test poses, preview renders and static GLB checks for quick-rig."""
import json
import math
import os
import struct

import bpy
import numpy as np
from mathutils import Matrix, Vector

MAX_INF = 4
WEIGHT_SUM_TOL = 1e-3


# --------------------------------------------------------------------------
# static weight validation
# --------------------------------------------------------------------------
def validate_weights(arm, parts):
    bone_names = set(b.name for b in arm.data.bones)
    res = {
        "meshes": len(parts), "verts": 0, "unweighted": 0, "orphan_groups": [],
        "bad_sum": 0, "max_sum_err": 0.0, "max_influences": 0, "over4": 0,
        "zero_weight_bones": [], "bones_with_weights": 0, "nonfinite": 0,
    }
    used_bones = set()
    for part in parts:
        obj = part.obj
        gnames = [g.name for g in obj.vertex_groups]
        for g in gnames:
            if g not in bone_names:
                res["orphan_groups"].append("%s:%s" % (obj.name, g))
        gmap = {i: n for i, n in enumerate(gnames)}
        for v in obj.data.vertices:
            res["verts"] += 1
            cnt = 0
            s = 0.0
            for g in v.groups:
                nm = gmap.get(g.group)
                w = g.weight
                if nm not in bone_names or w <= 0:
                    continue
                if not math.isfinite(w):
                    res["nonfinite"] += 1
                    continue
                cnt += 1
                s += w
                used_bones.add(nm)
            if cnt == 0:
                res["unweighted"] += 1
            else:
                err = abs(s - 1.0)
                res["max_sum_err"] = max(res["max_sum_err"], err)
                if err > WEIGHT_SUM_TOL:
                    res["bad_sum"] += 1
                if cnt > res["max_influences"]:
                    res["max_influences"] = cnt
                if cnt > MAX_INF:
                    res["over4"] += 1
    deform = [b.name for b in arm.data.bones if b.use_deform]
    res["zero_weight_bones"] = sorted(b for b in deform if b not in used_bones)
    res["bones_with_weights"] = len(used_bones)
    res["ok"] = (res["unweighted"] == 0 and res["bad_sum"] == 0 and res["over4"] == 0
                 and not res["orphan_groups"] and res["nonfinite"] == 0)
    return res


# --------------------------------------------------------------------------
# poses
# --------------------------------------------------------------------------
def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()


def _rotate_world(arm, bone_name, axis, angle_deg):
    """Rotate a pose bone around its head, about a world/armature-space axis."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return
    head = pb.head.copy()
    R = Matrix.Rotation(math.radians(angle_deg), 4, Vector(axis).normalized())
    M = Matrix.Translation(head) @ R @ Matrix.Translation(-head)
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


def _bone_dir(arm, name):
    pb = arm.pose.bones[name]
    d = (pb.tail - pb.head).copy()
    return d.normalized() if d.length > 1e-9 else Vector((0, 0, -1))


def apply_pose(arm, pose_name, forward=(0.0, -1.0, 0.0)):
    reset_pose(arm)
    fwd = Vector(forward)
    if pose_name == "rest":
        return
    if pose_name == "arms_bent":
        # raise both upper arms to horizontal (T), then bend elbows 90 deg forward
        for side in ("Left", "Right"):
            ua = side + "UpperArm"
            d = _bone_dir(arm, ua)
            angle = math.degrees(math.atan2(d.z, d.x))
            # atan2 returns in (-180,180]; bring to [-90,90] (direction along X)
            if angle > 90:
                angle -= 180
            if angle < -90:
                angle += 180
            _rotate_world(arm, ua, (0, 1, 0), angle)
            la = side + "LowerArm"
            d2 = _bone_dir(arm, la)
            axis = d2.cross(fwd)
            if axis.length > 1e-4:
                _rotate_world(arm, la, axis, 90.0)
    elif pose_name == "knees_twist":
        _rotate_world(arm, "Chest", (0, 0, 1), 22.0)
        _rotate_world(arm, "Head", (0, 0, 1), -38.0)
        for side in ("Left", "Right"):
            _rotate_world(arm, side + "UpperLeg", (1, 0, 0), -32.0)
            _rotate_world(arm, side + "LowerLeg", (1, 0, 0), 78.0)
        # arms slightly out to the side so the shoulders are visible
        for side in ("Left", "Right"):
            ua = side + "UpperArm"
            d = _bone_dir(arm, ua)
            ang = math.degrees(math.atan2(d.z, d.x))
            if ang > 90:
                ang -= 180
            if ang < -90:
                ang += 180
            _rotate_world(arm, ua, (0, 1, 0), ang * 0.55)


TEST_POSES = ("arms_bent", "knees_twist")


# --------------------------------------------------------------------------
# evaluated mesh + edge stretch
# --------------------------------------------------------------------------
def eval_coords(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    out = []
    for obj in meshes:
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        n = len(me.vertices)
        arr = np.empty(n * 3, dtype=np.float64)
        if n:
            me.vertices.foreach_get("co", arr)
        arr = arr.reshape(n, 3)
        M = np.array(ev.matrix_world, dtype=np.float64)
        arr = arr @ M[:3, :3].T + M[:3, 3]
        out.append(arr)
        ev.to_mesh_clear()
    return out


def _edge_arrays(meshes):
    edges = []
    for obj in meshes:
        me = obj.data
        ne = len(me.edges)
        e = np.empty(ne * 2, dtype=np.int32)
        if ne:
            me.edges.foreach_get("vertices", e)
        edges.append(e.reshape(ne, 2))
    return edges


def edge_stretch_stats(rest_coords, pose_coords, edges):
    ratios = []
    for r, p, e in zip(rest_coords, pose_coords, edges):
        if len(e) == 0:
            continue
        rl = np.linalg.norm(r[e[:, 0]] - r[e[:, 1]], axis=1)
        pl = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
        m = rl > 1e-6
        if m.any():
            ratios.append(pl[m] / rl[m])
    if not ratios:
        return {"edges": 0}
    allr = np.concatenate(ratios)
    return {
        "edges": int(allr.size),
        "p50": round(float(np.percentile(allr, 50)), 3),
        "p99": round(float(np.percentile(allr, 99)), 3),
        "max": round(float(allr.max()), 3),
        "min": round(float(allr.min()), 3),
        "over_2x_pct": round(float((allr > 2.0).mean() * 100.0), 3),
    }


# --------------------------------------------------------------------------
# preview renders
# --------------------------------------------------------------------------
def _add_render_helpers():
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("qr_cam")
    cam = bpy.data.objects.new("qr_cam", cam_data)
    scene.collection.objects.link(cam)
    cam_data.lens = 50.0
    scene.camera = cam
    sun_data = bpy.data.lights.new("qr_sun", type="SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("qr_sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(55), math.radians(8), math.radians(35))
    fill_data = bpy.data.lights.new("qr_fill", type="SUN")
    fill_data.energy = 1.2
    fill = bpy.data.objects.new("qr_fill", fill_data)
    scene.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(65), 0.0, math.radians(-140))
    w = scene.world or bpy.data.worlds.new("qr_world")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs[0].default_value = (0.55, 0.58, 0.63, 1.0)
        bg.inputs[1].default_value = 0.85
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 480
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    return cam, [cam, sun, fill]


def _aim_camera(cam, pos, target):
    cam.location = pos
    direction = target - pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_views(meshes, bounds, out_files, tags):
    """bounds: (mn, mx). out_files/tags parallel; each view is (tag, azim_deg, elev_deg).
    Writes individual PNGs then a contact sheet at out_files[0] if PIL is present."""
    cx = 0.5 * (bounds[0][0] + bounds[1][0])
    cy = 0.5 * (bounds[0][1] + bounds[1][1])
    cz = 0.5 * (bounds[0][2] + bounds[1][2])
    H = bounds[1][2] - bounds[0][2]
    W = max(bounds[1][0] - bounds[0][0], bounds[1][1] - bounds[0][1])
    size = max(H, W)
    target = Vector((cx, cy, cz))
    cam, helpers = _add_render_helpers()
    scene = bpy.context.scene
    files = []
    try:
        for (tag, azim, elev), path in zip(tags, out_files):
            az = math.radians(azim)
            el = math.radians(elev)
            dist = 2.3 * size
            pos = target + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el),
                                   math.sin(el))) * dist
            _aim_camera(cam, pos, target)
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            files.append(path)
    finally:
        for o in helpers:
            try:
                data = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
            except Exception:
                pass
    return files


def combine_sheet(files, tags, out_path):
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return False
    imgs = []
    for f in files:
        try:
            imgs.append(Image.open(f).convert("RGB"))
        except Exception:
            return False
    if not imgs:
        return False
    w = sum(im.width for im in imgs)
    h = max(im.height for im in imgs)
    sheet = Image.new("RGB", (w, h), (30, 32, 36))
    x = 0
    for im, tag in zip(imgs, tags):
        sheet.paste(im, (x, 0))
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 6, 6, x + 12 + 8 * len(tag), 26], fill=(20, 20, 24))
        d.text((x + 10, 10), tag, fill=(240, 240, 240))
        x += im.width
    sheet.save(out_path)
    return True


# --------------------------------------------------------------------------
# static GLB check (pure python)
# --------------------------------------------------------------------------
def check_glb(path, expected_bones=None):
    res = {"path": path, "ok": False}
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        magic, version, length = struct.unpack("<4sII", data[:12])
        if magic != b"glTF":
            res["error"] = "bad magic"
            return res
        chunk_len, chunk_type = struct.unpack("<II", data[12:20])
        js = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    except Exception as exc:
        res["error"] = str(exc)
        return res
    skins = js.get("skins", [])
    joints = set()
    for s in skins:
        joints.update(s.get("joints", []))
    node_names = [n.get("name", "") for n in js.get("nodes", [])]
    prims = 0
    missing_jw = 0
    has_joints1 = 0
    for m in js.get("meshes", []):
        for p in m.get("primitives", []):
            prims += 1
            attrs = p.get("attributes", {})
            if "JOINTS_0" not in attrs or "WEIGHTS_0" not in attrs:
                missing_jw += 1
            if "JOINTS_1" in attrs:
                has_joints1 += 1
    res.update({
        "skins": len(skins),
        "joints": len(joints),
        "meshes": len(js.get("meshes", [])),
        "primitives": prims,
        "missing_joint_attrs": missing_jw,
        "joints_1_prims": has_joints1,
        "animations": len(js.get("animations", [])),
        "size_bytes": len(data),
        "joint_names_sample": [node_names[i] for i in sorted(joints)[:8] if i < len(node_names)],
    })
    if expected_bones is not None:
        res["expected_bones"] = expected_bones
    res["ok"] = (len(skins) >= 1 and missing_jw == 0 and has_joints1 == 0
                 and (expected_bones is None or len(joints) == expected_bones))
    return res
