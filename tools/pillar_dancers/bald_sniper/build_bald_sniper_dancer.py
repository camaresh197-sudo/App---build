"""
Build, rig, and animate the unhinged bald sniper dad as a stylized 3D backup dancer in Blender.

Compatible with Blender 3.6 - 4.x.

Usage (headless):
    blender --background --python build_bald_sniper_dancer.py

Usage (inside Blender):
    Open this file in the Scripting workspace and click Run Script.
    Outputs `bald_sniper_dancer.blend` and `bald_sniper_dancer.glb` next to this script
    (when run from disk).
"""

import math
import os
import sys
import bpy
from mathutils import Euler, Vector


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, color, roughness=0.55, metallic=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if emission and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif emission and "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emission, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def smooth(obj):
    if obj.type != "MESH":
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def add_sphere(name, loc, scale, mat, col, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_mat(obj, mat)
    smooth(obj)
    link_to_collection(obj, col)
    return obj


def add_cylinder(name, loc, radius, depth, rot=(0, 0, 0), mat=None, col=None, vertices=20, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        assign_mat(obj, mat)
    smooth(obj)
    if col:
        link_to_collection(obj, col)
    return obj


def add_box(name, loc, scale, rot=(0, 0, 0), mat=None, col=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    if mat:
        assign_mat(obj, mat)
    if col:
        link_to_collection(obj, col)
    return obj


def add_torus(name, loc, major_r, minor_r, rot=(0, 0, 0), mat=None, col=None):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r,
        minor_radius=minor_r,
        major_segments=28,
        minor_segments=12,
        location=loc,
        rotation=rot,
    )
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        assign_mat(obj, mat)
    smooth(obj)
    if col:
        link_to_collection(obj, col)
    return obj


def parent_to_bone(obj, armature, bone_name):
    """Bone-parent an object cleanly without shifting its world transform."""
    world_mat = obj.matrix_world.copy()
    obj.parent = armature
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    # Bone parent places the child relative to the bone's tail; restore world transform.
    bpy.context.view_layer.update()
    obj.matrix_world = world_mat


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def create_materials():
    return {
        "skin": make_material("Skin", (0.86, 0.67, 0.56), roughness=0.62),
        "skin_flush": make_material("SkinFlush", (0.76, 0.44, 0.40), roughness=0.68),
        "undereye": make_material("UnderEye", (0.36, 0.25, 0.30), roughness=0.72),
        "stubble": make_material("Stubble", (0.28, 0.24, 0.22), roughness=0.88),
        "shirt": make_material("ShirtWhite", (0.84, 0.82, 0.75), roughness=0.75),
        "shirt_stain": make_material("ShirtStain", (0.72, 0.67, 0.54), roughness=0.88),
        "pants": make_material("PantsGreen", (0.22, 0.39, 0.24), roughness=0.78),
        "belt": make_material("BeltDark", (0.14, 0.10, 0.08), roughness=0.55),
        "buckle": make_material("BuckleBrass", (0.72, 0.58, 0.24), roughness=0.35, metallic=0.85),
        "shoe": make_material("ShoeBrown", (0.30, 0.18, 0.10), roughness=0.45),
        "glasses": make_material("GlassesFrame", (0.06, 0.06, 0.07), roughness=0.30, metallic=0.2),
        "lens": make_material("GlassesLens", (0.78, 0.88, 0.92), roughness=0.08),
        "eye_white": make_material("EyeBloodshot", (0.94, 0.82, 0.82), roughness=0.25),
        "pupil": make_material("Pupil", (0.03, 0.03, 0.04), roughness=0.2),
        "mouth_dark": make_material("MouthDark", (0.16, 0.05, 0.06), roughness=0.8),
        "teeth": make_material("Teeth", (0.88, 0.84, 0.66), roughness=0.35),
        "gun_metal": make_material("GunMetal", (0.13, 0.14, 0.16), roughness=0.38, metallic=0.85),
        "gun_stock": make_material("GunStock", (0.18, 0.19, 0.17), roughness=0.62, metallic=0.1),
        "scope_glass": make_material("ScopeGlass", (0.12, 0.45, 0.52), roughness=0.12, metallic=0.6),
        "sling": make_material("CanvasSling", (0.34, 0.31, 0.22), roughness=0.88),
        "floor": make_material("StageFloor", (0.16, 0.16, 0.19), roughness=0.48),
    }


# ---------------------------------------------------------------------------
# Armature / Rig
# ---------------------------------------------------------------------------

def create_rig(col):
    arm_data = bpy.data.armatures.new("BaldSniperRigData")
    arm_obj = bpy.data.objects.new("BaldSniperRig", arm_data)
    link_to_collection(arm_obj, col)

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def bone(name, head, tail, parent=None, use_connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = use_connect
        return b

    # Core spine
    bone("root", (0, 0, 0.0), (0, 0, 0.25))
    bone("hips", (0, 0, 0.82), (0, 0, 1.00), "root")
    bone("spine", (0, 0, 1.00), (0, 0, 1.24), "hips", True)
    bone("chest", (0, 0, 1.24), (0, 0, 1.48), "spine", True)
    bone("neck", (0, 0, 1.48), (0, 0.01, 1.56), "chest", True)
    bone("head", (0, 0.01, 1.56), (0, 0.02, 1.92), "neck", True)

    # Sniper rifle mount on back
    bone("rifle", (0.04, 0.28, 1.28), (-0.18, 0.30, 1.66), "chest")

    # Arms
    for side, s in (("L", 1.0), ("R", -1.0)):
        bone(f"shoulder.{side}", (s * 0.14, 0.0, 1.42), (s * 0.34, 0.0, 1.40), "chest")
        bone(f"upper_arm.{side}", (s * 0.34, 0.0, 1.40), (s * 0.56, 0.02, 1.16), f"shoulder.{side}", True)
        bone(f"forearm.{side}", (s * 0.56, 0.02, 1.16), (s * 0.68, -0.08, 0.90), f"upper_arm.{side}", True)
        bone(f"hand.{side}", (s * 0.68, -0.08, 0.90), (s * 0.72, -0.14, 0.80), f"forearm.{side}", True)

    # Legs
    for side, s in (("L", 1.0), ("R", -1.0)):
        bone(f"thigh.{side}", (s * 0.18, 0.0, 0.84), (s * 0.20, -0.02, 0.45), "hips")
        bone(f"shin.{side}", (s * 0.20, -0.02, 0.45), (s * 0.20, 0.02, 0.10), f"thigh.{side}", True)
        bone(f"foot.{side}", (s * 0.20, 0.02, 0.10), (s * 0.20, -0.18, 0.03), f"shin.{side}", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.show_in_front = True
    return arm_obj


# ---------------------------------------------------------------------------
# Character Geometry
# ---------------------------------------------------------------------------

def build_character(arm, mats, col):
    def attach(obj, bone_name):
        parent_to_bone(obj, arm, bone_name)
        return obj

    # --- Hips / Belly / Pants ---
    attach(add_sphere("Pelvis", (0, -0.01, 0.82), (0.31, 0.26, 0.22), mats["pants"], col), "hips")
    attach(add_cylinder("Belt", (0, -0.02, 0.92), 0.30, 0.06, mat=mats["belt"], col=col, scale=(1.05, 0.92, 1.0)), "hips")
    attach(add_box("BeltBuckle", (0, -0.30, 0.92), (0.10, 0.03, 0.07), mat=mats["buckle"], col=col, bevel=0.008), "hips")

    # Big round Peter-Griffin-style belly (white shirt)
    attach(add_sphere("Belly", (0, -0.06, 1.12), (0.34, 0.33, 0.26), mats["shirt"], col), "spine")
    attach(add_sphere("ShirtStain1", (0.10, -0.37, 1.09), (0.065, 0.02, 0.045), mats["shirt_stain"], col), "spine")
    attach(add_sphere("ShirtStain2", (-0.09, -0.35, 1.19), (0.045, 0.02, 0.035), mats["shirt_stain"], col), "spine")
    # Untucked shirt hem flare
    attach(add_cylinder("ShirtHem", (0.03, -0.05, 0.94), 0.32, 0.11, rot=(0.06, -0.05, 0), mat=mats["shirt"], col=col, scale=(1.04, 1.02, 1.0)), "spine")

    # Chest / shoulders
    attach(add_sphere("Chest", (0, 0.0, 1.34), (0.33, 0.25, 0.20), mats["shirt"], col), "chest")
    # Open rumpled collar flaps
    attach(add_box("CollarL", (0.11, -0.15, 1.49), (0.12, 0.07, 0.03), rot=(0.35, -0.45, 0.35), mat=mats["shirt"], col=col, bevel=0.008), "chest")
    attach(add_box("CollarR", (-0.11, -0.15, 1.49), (0.12, 0.07, 0.03), rot=(0.35, 0.45, -0.35), mat=mats["shirt"], col=col, bevel=0.008), "chest")
    # Chest skin peek in open collar
    attach(add_sphere("ChestSkin", (0, -0.18, 1.45), (0.09, 0.06, 0.08), mats["skin"], col), "chest")

    # --- Neck ---
    attach(add_cylinder("Neck", (0, 0.0, 1.52), 0.12, 0.14, mat=mats["skin"], col=col), "neck")

    # --- Head (bald, wide jaw, crazy unhinged expression) ---
    attach(add_sphere("Head", (0, -0.01, 1.72), (0.20, 0.21, 0.22), mats["skin"], col), "head")
    # Wide jowls / chin
    attach(add_sphere("DoubleChin", (0, -0.11, 1.56), (0.16, 0.14, 0.09), mats["skin"], col), "head")
    attach(add_sphere("ChinLobeL", (0.045, -0.18, 1.55), (0.055, 0.05, 0.045), mats["skin"], col), "head")
    attach(add_sphere("ChinLobeR", (-0.045, -0.18, 1.55), (0.055, 0.05, 0.045), mats["skin"], col), "head")

    # Flushed nose & cheeks
    attach(add_sphere("Nose", (0.0, -0.22, 1.69), (0.042, 0.058, 0.038), mats["skin_flush"], col), "head")
    attach(add_sphere("CheekL", (0.11, -0.18, 1.65), (0.052, 0.03, 0.035), mats["skin_flush"], col), "head")
    attach(add_sphere("CheekR", (-0.11, -0.18, 1.65), (0.052, 0.03, 0.035), mats["skin_flush"], col), "head")

    # Ears
    attach(add_sphere("EarL", (0.20, 0.0, 1.70), (0.032, 0.042, 0.055), mats["skin"], col), "head")
    attach(add_sphere("EarR", (-0.20, 0.0, 1.70), (0.032, 0.042, 0.055), mats["skin"], col), "head")

    # Heavy dark undereye bags
    attach(add_sphere("EyeBagL", (0.075, -0.19, 1.725), (0.052, 0.025, 0.026), mats["undereye"], col), "head")
    attach(add_sphere("EyeBagR", (-0.075, -0.19, 1.720), (0.054, 0.025, 0.028), mats["undereye"], col), "head")

    # Wide uneven bloodshot eyes + tiny manic pinpoint pupils
    attach(add_sphere("EyeL", (0.075, -0.195, 1.762), (0.052, 0.038, 0.052), mats["eye_white"], col), "head")
    attach(add_sphere("EyeR", (-0.075, -0.195, 1.756), (0.044, 0.035, 0.044), mats["eye_white"], col), "head")
    attach(add_sphere("PupilL", (0.082, -0.232, 1.768), (0.011, 0.008, 0.011), mats["pupil"], col), "head")
    attach(add_sphere("PupilR", (-0.068, -0.228, 1.752), (0.009, 0.008, 0.009), mats["pupil"], col), "head")

    # Crooked / askew round glasses
    g_tilt = (math.radians(90), math.radians(11), 0)
    attach(add_torus("GlassesRimL", (0.078, -0.238, 1.762), 0.060, 0.008, rot=g_tilt, mat=mats["glasses"], col=col), "head")
    attach(add_torus("GlassesRimR", (-0.078, -0.238, 1.742), 0.060, 0.008, rot=g_tilt, mat=mats["glasses"], col=col), "head")
    attach(add_cylinder("GlassesBridge", (0.0, -0.242, 1.754), 0.007, 0.042, rot=(0, math.radians(101), 0), mat=mats["glasses"], col=col), "head")
    attach(add_cylinder("GlassesArmL", (0.155, -0.12, 1.748), 0.006, 0.24, rot=(math.radians(90), 0, math.radians(16)), mat=mats["glasses"], col=col), "head")
    attach(add_cylinder("GlassesArmR", (-0.155, -0.12, 1.728), 0.006, 0.24, rot=(math.radians(90), 0, math.radians(-16)), mat=mats["glasses"], col=col), "head")

    # Lopsided manic gap-toothed grin
    attach(add_sphere("Mouth", (0.02, -0.195, 1.615), (0.092, 0.032, 0.038), mats["mouth_dark"], col), "head")
    # Individual crooked teeth with a gap
    for idx, (tx, tz, sx) in enumerate([
        (-0.045, 1.633, 0.015),
        (-0.015, 1.635, 0.015),
        # Gap around x = +0.015
        (0.044, 1.636, 0.016),
        (0.070, 1.632, 0.014),
    ]):
        attach(add_box(f"Tooth_{idx}", (tx, -0.220, tz), (sx, 0.012, 0.018), rot=(0, idx * 0.08 - 0.1, 0), mat=mats["teeth"], col=col, bevel=0.002), "head")

    # Patchy stubble bumps
    for idx, (sx, sy, sz, rx) in enumerate([
        (-0.11, -0.15, 1.59, 0.045),
        (-0.04, -0.20, 1.56, 0.042),
        (0.08, -0.18, 1.57, 0.048),
        (0.13, -0.13, 1.60, 0.038),
        (0.0, -0.205, 1.66, 0.028),
    ]):
        attach(add_sphere(f"Stubble_{idx}", (sx, sy, sz), (rx, 0.016, 0.022), mats["stubble"], col), "head")

    # --- Arms & Hands ---
    for side, s in (("L", 1.0), ("R", -1.0)):
        attach(add_sphere(f"ShoulderCap_{side}", (s * 0.34, 0.0, 1.38), (0.11, 0.11, 0.11), mats["shirt"], col), f"upper_arm.{side}")
        attach(add_cylinder(f"UpperArm_{side}", (s * 0.45, 0.01, 1.28), 0.092, 0.30, rot=(0, s * 0.72, 0), mat=mats["shirt"], col=col), f"upper_arm.{side}")
        attach(add_sphere(f"Elbow_{side}", (s * 0.56, 0.02, 1.16), (0.078, 0.078, 0.078), mats["skin"], col), f"forearm.{side}")
        attach(add_cylinder(f"Forearm_{side}", (s * 0.62, -0.03, 1.03), 0.072, 0.28, rot=(0.35, s * 0.44, 0), mat=mats["skin"], col=col), f"forearm.{side}")
        attach(add_sphere(f"Hand_{side}", (s * 0.70, -0.10, 0.87), (0.072, 0.055, 0.082), mats["skin"], col), f"hand.{side}")

    # --- Legs & Brown Loafers ---
    for side, s in (("L", 1.0), ("R", -1.0)):
        attach(add_cylinder(f"Thigh_{side}", (s * 0.19, -0.01, 0.64), 0.125, 0.42, mat=mats["pants"], col=col), f"thigh.{side}")
        attach(add_sphere(f"Knee_{side}", (s * 0.20, -0.02, 0.45), (0.11, 0.11, 0.10), mats["pants"], col), f"shin.{side}")
        attach(add_cylinder(f"Shin_{side}", (s * 0.20, 0.0, 0.27), 0.105, 0.36, mat=mats["pants"], col=col), f"shin.{side}")
        attach(add_sphere(f"Shoe_{side}", (s * 0.20, -0.07, 0.06), (0.105, 0.175, 0.062), mats["shoe"], col), f"foot.{side}")
        attach(add_box(f"ShoeSole_{side}", (s * 0.20, -0.07, 0.018), (0.18, 0.31, 0.036), mat=mats["belt"], col=col, bevel=0.008), f"foot.{side}")

    # --- Tactical Sniper Rifle strapped diagonally across his back ---
    rifle_rot = (0.05, math.radians(-30), 0.0)
    attach(add_box("RifleReceiver", (0.0, 0.30, 1.38), (0.055, 0.065, 0.36), rot=rifle_rot, mat=mats["gun_metal"], col=col, bevel=0.008), "rifle")
    attach(add_box("RifleStock", (0.20, 0.29, 1.04), (0.048, 0.095, 0.32), rot=rifle_rot, mat=mats["gun_stock"], col=col, bevel=0.012), "rifle")
    attach(add_cylinder("RifleBarrel", (-0.23, 0.30, 1.77), 0.018, 0.62, rot=rifle_rot, mat=mats["gun_metal"], col=col), "rifle")
    attach(add_cylinder("RifleSuppressor", (-0.42, 0.30, 2.09), 0.028, 0.18, rot=rifle_rot, mat=mats["gun_metal"], col=col), "rifle")
    attach(add_cylinder("RifleScope", (-0.01, 0.37, 1.44), 0.028, 0.30, rot=rifle_rot, mat=mats["gun_metal"], col=col), "rifle")
    attach(add_cylinder("RifleScopeLens", (-0.09, 0.37, 1.58), 0.024, 0.015, rot=rifle_rot, mat=mats["scope_glass"], col=col), "rifle")
    attach(add_box("RifleMag", (-0.02, 0.23, 1.32), (0.038, 0.12, 0.09), rot=rifle_rot, mat=mats["gun_metal"], col=col, bevel=0.005), "rifle")
    # Canvas sling wrapping from shoulder down across chest
    attach(add_box("SlingBack", (0.0, 0.26, 1.35), (0.055, 0.018, 0.72), rot=(0.0, math.radians(-30), 0.0), mat=mats["sling"], col=col), "chest")
    attach(add_box("SlingFront", (-0.01, -0.29, 1.24), (0.055, 0.022, 0.68), rot=(0.24, math.radians(32), -0.10), mat=mats["sling"], col=col), "chest")


# ---------------------------------------------------------------------------
# Backup Dancer Animation (64-frame seamless loop @ 30 fps)
# ---------------------------------------------------------------------------

def set_pose_key(pb, frame, loc=None, rot_deg=None):
    if loc is not None:
        pb.location = Vector(loc)
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot_deg is not None:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def animate_backup_dancer(arm):
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 64

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm.pose.bones

    # 8 beats over 64 frames (1 beat = 8 frames, loops back cleanly on frame 65)
    beats = [1, 9, 17, 25, 33, 41, 49, 57, 65]

    for i, f in enumerate(beats):
        # Alternating direction every bar/beat for classic backup-dancer bounce
        side = 1 if (i // 2) % 2 == 0 else -1
        half = 1 if i % 2 == 0 else -1

        # Hips: funky side sway + beat drop
        set_pose_key(
            pb["hips"], f,
            loc=(side * 0.08, 0.0, -0.055 if i % 2 == 1 else 0.02),
            rot_deg=(4 if i % 2 == 1 else -2, side * 6, side * 12),
        )
        # Spine & chest counter-groove
        set_pose_key(pb["spine"], f, rot_deg=(-4 if i % 2 == 1 else 2, -side * 5, -side * 10))
        set_pose_key(pb["chest"], f, rot_deg=(5 * half, side * 4, -side * 8))

        # Head nod + occasional unhinged twitch
        twitch = 18 if i in (3, 7) else 0
        set_pose_key(pb["head"], f, rot_deg=(10 if i % 2 == 1 else -6, twitch, side * 8))

        # Backup dancer alternating arm pumps & points
        if i % 4 == 0:
            l_up, l_fore = (-45, -18, 28), (-85, 0, 15)
            r_up, r_fore = (18, 12, -25), (-45, 0, -15)
        elif i % 4 == 1:
            l_up, l_fore = (-15, -12, 22), (-65, 0, 10)
            r_up, r_fore = (-52, 20, -32), (-90, 0, -18)
        elif i % 4 == 2:
            l_up, l_fore = (-78, -22, 42), (-38, 0, 20)
            r_up, r_fore = (-78, 22, -42), (-38, 0, -20)
        else:
            l_up, l_fore = (12, -10, 18), (-55, 0, 12)
            r_up, r_fore = (-12, 10, -18), (-55, 0, -12)

        set_pose_key(pb["upper_arm.L"], f, rot_deg=l_up)
        set_pose_key(pb["forearm.L"], f, rot_deg=l_fore)
        set_pose_key(pb["upper_arm.R"], f, rot_deg=r_up)
        set_pose_key(pb["forearm.R"], f, rot_deg=r_fore)

        # Synchronized knee dips & step-touch groove
        dip = 16 if i % 2 == 1 else 4
        step_l = 12 if side == 1 and i % 2 == 1 else 0
        step_r = 12 if side == -1 and i % 2 == 1 else 0

        set_pose_key(pb["thigh.L"], f, rot_deg=(-dip - step_l, 0, -6))
        set_pose_key(pb["shin.L"], f, rot_deg=(dip * 1.7 + step_l, 0, 0))
        set_pose_key(pb["foot.L"], f, rot_deg=(-dip * 0.7, 0, 0))

        set_pose_key(pb["thigh.R"], f, rot_deg=(-dip - step_r, 0, 6))
        set_pose_key(pb["shin.R"], f, rot_deg=(dip * 1.7 + step_r, 0, 0))
        set_pose_key(pb["foot.R"], f, rot_deg=(-dip * 0.7, 0, 0))

        # Subtle sniper rifle bounce on the back
        set_pose_key(pb["rifle"], f, rot_deg=(6 * half, side * 5, 0))

    # Add an extra jittery head twitch between beats for the "crazy" energy
    set_pose_key(pb["head"], 29, rot_deg=(-12, -22, 14))
    set_pose_key(pb["head"], 31, rot_deg=(8, 16, -10))

    # Make all animation curves smooth cyclic Bezier (compatible with Blender 3.6 - 5.x)
    act = arm.animation_data.action if arm.animation_data else None
    if act is not None:
        fcurves = []
        if hasattr(act, "fcurves"):
            fcurves = list(act.fcurves)
        elif hasattr(act, "layers"):
            for layer in act.layers:
                for strip in getattr(layer, "strips", []):
                    for bag in getattr(strip, "channelbags", []):
                        fcurves.extend(getattr(bag, "fcurves", []))
        for fc in fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"

    bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------------------
# Stage, Lighting & Camera
# ---------------------------------------------------------------------------

def setup_stage(mats, col):
    # Stage floor
    add_cylinder("StageFloor", (0, 0, -0.025), 3.2, 0.05, mat=mats["floor"], col=col, vertices=48)

    # Dark studio world background
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.06, 0.06, 0.08, 1.0)
        bg.inputs["Strength"].default_value = 0.8

    # 3-point lighting
    def area_light(name, loc, target, energy, color, size):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.color = color
        ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = Vector(loc)
        direction = Vector(target) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_to_collection(lobj, col)

    area_light("KeyLight", (2.8, -3.2, 3.6), (0, 0, 1.1), 420, (1.0, 0.96, 0.90), 2.2)
    area_light("FillLight", (-3.0, -2.5, 2.2), (0, 0, 1.0), 160, (0.76, 0.86, 1.0), 2.6)
    area_light("RimLight", (-0.8, 3.2, 2.8), (0, 0, 1.3), 300, (1.0, 0.85, 0.65), 1.8)

    # Camera framed on 3/4 view
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 45
    cam = bpy.data.objects.new("Camera", cam_data)
    cam.location = Vector((2.1, -3.8, 1.55))
    direction = Vector((0, 0, 1.10)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cam, col)
    bpy.context.scene.camera = cam


def render_previews(out_dir):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    if hasattr(scene.cycles, "use_denoising"):
        scene.cycles.use_denoising = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    cam = scene.camera
    target = Vector((0.0, 0.0, 1.08))

    shots = [
        ("preview_front.png", 1, Vector((1.5, -3.5, 1.55)), "Front 3/4 (f1)"),
        ("preview_back_rifle.png", 1, Vector((-1.9, 3.3, 1.65)), "Back Rifle (f1)"),
        ("preview_dance_a.png", 17, Vector((2.1, -3.4, 1.50)), "Dance A (f17)"),
        ("preview_dance_b.png", 41, Vector((-2.1, -3.4, 1.50)), "Dance B (f41)"),
    ]

    rendered = []
    for fname, frame, loc, label in shots:
        scene.frame_set(frame)
        cam.location = loc
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        out_path = os.path.join(out_dir, fname)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        print(f"Rendered: {out_path}")
        rendered.append((out_path, label))

    # Stitch 2x2 contact sheet using Pillow if available
    try:
        from PIL import Image, ImageDraw
        w, h = 640, 640
        sheet = Image.new("RGB", (w * 2, h * 2), (16, 16, 20))
        draw = ImageDraw.Draw(sheet)
        positions = [(0, 0), (w, 0), (0, h), (w, h)]
        for (path, label), (px, py) in zip(rendered, positions):
            img = Image.open(path).convert("RGB")
            sheet.paste(img, (px, py))
            draw.rectangle([px + 10, py + 10, px + 185, py + 38], fill=(0, 0, 0))
            draw.text((px + 18, py + 18), label, fill=(255, 255, 255))
        sheet_path = os.path.join(out_dir, "preview_sheet.png")
        sheet.save(sheet_path)
        print(f"Saved contact sheet: {sheet_path}")
    except Exception as exc:
        print(f"Contact sheet skipped: {exc}")


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    char_col = ensure_collection("BaldSniperDancer")
    stage_col = ensure_collection("Stage")
    mats = create_materials()

    arm = create_rig(char_col)
    build_character(arm, mats, char_col)
    animate_backup_dancer(arm)
    setup_stage(mats, stage_col)

    out_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    blend_path = os.path.join(out_dir, "bald_sniper_dancer.blend")
    glb_path = os.path.join(out_dir, "bald_sniper_dancer.glb")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved Blender scene: {blend_path}")

    # Export GLB with baked animation if glTF exporter is available
    try:
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            export_animations=True,
            export_yup=True,
        )
        print(f"Exported GLB: {glb_path}")
    except Exception as exc:
        print(f"GLB export skipped: {exc}")

    # Render preview PNGs + 2x2 sheet
    if "--no-render" not in sys.argv:
        render_previews(out_dir)


if __name__ == "__main__":
    main()

