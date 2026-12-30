"""Headless Blender quick-rig engine for human / humanoid models (v1).

    blender --background --factory-startup --python tools/quickrig/quickrig.py -- \
        <in.blend|in.glb> <out_dir> [options]

What it does:
  1. loads the model, bakes transforms, strips any existing armature
  2. detects landmarks (named parts -> silhouette/proportions -> JSON overrides)
  3. builds the 56-bone Godot SkeletonProfileHumanoid skeleton (T/A rest as posed)
  4. skins every mesh: rigid named parts, soft spine, bone-heat + inverse-distance^4
     fallback for organic meshes; cleanup: <=4 influences, sum 1, quantised 1/1024
  5. validates weights, runs two test poses (numeric edge stretch + preview renders)
  6. saves <name>_rigged.blend, exports <name>_rigged.glb (deform-only, 4 influences),
     writes <name>_preview.png, <name>_landmarks.json, <name>_report.json

Options:
  --landmarks FILE   JSON {"joints": {"hips": [x,y,z], ...}} world-space overrides;
                     also accepts top-level "arm_angle_deg", "forward"
  --organic MODE     auto | heat | distance  (default auto)
  --no-render        skip preview PNG renders (numeric checks still run)
  --name NAME        output file prefix (default input stem)
  --keep-blend       do not write the _rigged.blend (GLB + reports only)
  --no-export        skip the GLB export
  --scan-hands       (--fight) keep the scan's hands instead of fitting the sculpted ones (hands.py)
"""
import argparse
import json
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rigdef          # noqa: E402
import detect          # noqa: E402
import weights         # noqa: E402
import checks          # noqa: E402
import fight           # noqa: E402
import hands           # noqa: E402
import face            # noqa: E402
import tuck            # noqa: E402
import seams           # noqa: E402
import ears            # noqa: E402
import bones as helper_bones  # noqa: E402


def log(msg):
    print("QUICKRIG " + msg)
    sys.stdout.flush()


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="quickrig.py")
    p.add_argument("src")
    p.add_argument("out_dir")
    p.add_argument("--landmarks", default=None)
    p.add_argument("--organic", choices=["auto", "heat", "distance"], default="auto")
    p.add_argument("--no-render", action="store_true")
    p.add_argument("--name", default=None)
    p.add_argument("--keep-blend", action="store_true")
    p.add_argument("--no-export", action="store_true")
    # fight ("smash test level") profile
    p.add_argument("--profile", choices=["godot", "fight"], default="godot")
    p.add_argument("--fight", default=None, metavar="KEY",
                   help="rig as a playable fight-level fighter named KEY (implies --profile fight)")
    p.add_argument("--game", default=None, metavar="DIR",
                   help="Godot project dir (godot/hula) to install the fighter into; needs --fight")
    p.add_argument("--force", action="store_true",
                   help="overwrite an existing fighter of the same key in --game")
    p.add_argument("--fight-scale", type=float, default=None, metavar="S",
                   help="force a uniform scale on the fight model (e.g. 1.8 for a 1.0-unit scan)")
    p.add_argument("--fight-name", default=None, metavar="NAME",
                   help="display name on the roster (default: KEY in caps); needs --fight")
    p.add_argument("--scan-hands", action="store_true",
                   help="keep the scan's own hands (default for --fight: fit the sculpted five-finger hands, hands.py)")
    p.add_argument("--paint-sides", action="store_true",
                   help="repaint both sides of the head (two ears, blotches): cheek, ear, sideburn, hair; needs --fight")
    p.add_argument("--heal-seams", action="store_true",
                   help="repaint dark projection smears on the sleeves and shoulders (seams.py); needs --fight")
    return p.parse_args(argv)


def load_scene(src):
    ext = os.path.splitext(src)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src))
    elif ext in (".glb", ".gltf"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
    else:
        raise SystemExit("unsupported input (use .blend/.glb/.gltf): " + src)


def prepare_meshes():
    """Bake mesh world transforms (keeping node/empty hierarchy intact while doing
    so!), then strip armatures/empties/cameras and any existing skin data."""
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) > 0]
    if not meshes:
        raise SystemExit("no mesh objects found in input")
    bpy.context.view_layer.objects.active = meshes[0]
    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:
        pass
    # 1. bake every mesh's world transform into its mesh data while the hierarchy
    #    (empties, parents, glTF root scale) is still intact
    baked = []
    for obj in meshes:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        for m in list(obj.modifiers):
            if m.type == "ARMATURE":
                obj.modifiers.remove(m)
        obj.vertex_groups.clear()
        M = obj.matrix_world.copy()
        baked.append((obj, M))
    for obj, M in baked:
        obj.data.transform(M)
        obj.data.update()
    for obj, _ in baked:
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
    # 2. remove everything that is not a kept mesh (armatures, empties, cameras...)
    keep = set(o.name for o in meshes)
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    return meshes


def build_armature(bones, name="QuickRig"):
    arm_data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    for bname, head, tail, parent in bones:
        b = eb.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = 0.0
        b.use_connect = False
    for bname, head, tail, parent in bones:
        if parent:
            eb[bname].parent = eb[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm_data.bones:
        b.use_deform = True
    arm.show_in_front = True
    return arm


def export_glb(path):
    kwargs = dict(
        filepath=path, export_format="GLB", use_selection=False, export_apply=False,
        export_skins=True, export_yup=True, export_animations=False, export_texcoords=True,
        export_normals=True, export_tangents=False, export_def_bones=True,
        export_influence_nb=4, export_all_influences=False, export_leaf_bone=False,
        export_rest_position_armature=True, export_armature_object_remove=True,
        export_cameras=False, export_lights=False, export_morph=True, export_extras=False,
    )
    try:
        props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
        unknown = sorted(k for k in kwargs if k not in props)
        if unknown:
            log("gltf exporter ignores unknown args: %s" % ", ".join(unknown))
        kwargs = {k: v for k, v in kwargs.items() if k in props}
    except Exception:
        pass
    bpy.ops.export_scene.gltf(**kwargs)


def main():
    t0 = time.time()
    args = parse_args()
    src = os.path.abspath(args.src)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    profile = "fight" if args.fight else args.profile
    fight_key = fight.valid_key(args.fight) if args.fight else None
    if args.game and not fight_key:
        raise SystemExit("--game needs --fight KEY")
    name = args.name or (fight_key if fight_key else os.path.splitext(os.path.basename(src))[0])

    overrides = {}
    opts = {"arm_angle_deg": 30.0}
    if args.landmarks:
        with open(args.landmarks, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        overrides = raw
        if "joints" not in raw:
            overrides = {"joints": raw}
        for k, v in raw.items():
            if k not in ("joints", "meta"):
                opts[k] = v
    log("input=%s out=%s" % (src, out_dir))

    load_scene(src)
    meshes = prepare_meshes()
    parts = []
    for obj in meshes:
        n = len(obj.data.vertices)
        arr = np.empty(n * 3, dtype=np.float64)
        obj.data.vertices.foreach_get("co", arr)
        parts.append(detect.Part(obj, arr.reshape(n, 3)))
    allv = np.concatenate([p.verts for p in parts], axis=0)
    mn = allv.min(axis=0)
    mx = allv.max(axis=0)
    log("loaded meshes=%d verts=%d bounds=(%.3f..%.3f, %.3f..%.3f, %.3f..%.3f)" % (
        len(parts), len(allv), mn[0], mx[0], mn[1], mx[1], mn[2], mx[2]))

    # ---- landmarks + skeleton ------------------------------------------------
    J = detect.detect_landmarks(parts, overrides=overrides, opts=opts)
    normalize_info = None
    if profile == "fight":
        normalize_info = fight.normalize_scene(J, parts, log=log, scale_override=args.fight_scale)
        fight.fix_elbows(J, log=log)
        allv = np.concatenate([p.verts for p in parts], axis=0)
        mn = allv.min(axis=0)
        mx = allv.max(axis=0)
        log("fight frame bounds=(%.3f..%.3f, %.3f..%.3f, %.3f..%.3f) facing=-Y forward" % (
            mn[0], mx[0], mn[1], mx[1], mn[2], mx[2]))
    bones = rigdef.build_bones(J)
    arm = build_armature(bones)
    log("skeleton bones=%d  hips_z=%.3f neck_z=%.3f head=%.3f..%.3f  shoulder=%.3f..%.3f" % (
        len(bones), J["hips"].z, J["neck_base"].z, J["head_base"].z, J["head_top"].z,
        J["shoulder_l"].z, J["shoulder_r"].z))

    # ---- weights -------------------------------------------------------------
    w_report, w_stats = weights.assign_all_weights(arm, parts, J, {"organic": args.organic})
    log("weights: rigid=%d blend=%d soft=%d nearest=%d heat_ok=%d heat_fallback=%d filled=%d" % (
        len(w_report["rigid"]), len(w_report["blend"]), len(w_report["soft"]),
        len(w_report["nearest"]), len(w_report["heat_ok"]), len(w_report["heat_fallback"]),
        w_stats["filled"]))

    # ---- face pass: jaw weights, mouth cut + cavity, expression blend shapes --
    face_report = face.apply(arm, parts, J, log=log)
    if face_report.get("applied"):
        fin = weights.finalize_all(arm, parts)
        face_report["finalize"] = fin
        log("face: finalize verts=%d filled=%d" % (fin["verts"], fin["filled"]))

    # ---- validation + test poses --------------------------------------------
    validation = checks.validate_weights(arm, parts)
    log("validation ok=%s unweighted=%d bad_sum=%d over4=%d max_inf=%d max_sum_err=%.6f bones_used=%d" % (
        validation["ok"], validation["unweighted"], validation["bad_sum"], validation["over4"],
        validation["max_influences"], validation["max_sum_err"], validation["bones_with_weights"]))

    checks.reset_pose(arm)
    rest_coords = checks.eval_coords(meshes)
    edges = checks._edge_arrays(meshes)
    pose_stats = {}
    render = not args.no_render
    frame_mn = mn - np.array([(mx[0] - mn[0]) * 0.08, (mx[1] - mn[1]) * 0.08, 0.02 * (mx[2] - mn[2])])
    frame_mx = mx + np.array([(mx[0] - mn[0]) * 0.08, (mx[1] - mn[1]) * 0.08, 0.02 * (mx[2] - mn[2])])
    view_tags, view_files = [], []

    def capture(tag, az, el):
        apply = getattr(checks, "apply_pose")
        if not render:
            return
        path = os.path.join(out_dir, "%s_%s.png" % (name, tag))
        try:
            checks.render_views(meshes, (frame_mn, frame_mx), [path], [(tag, az, el)])
            view_tags.append(tag)
            view_files.append(path)
        except Exception as exc:
            log("render %s failed: %s" % (tag, exc))

    forward = tuple(J.get("forward", Vector((0.0, -1.0, 0.0))))
    base_az = 180.0 if forward[1] > 0 else 0.0
    checks.apply_pose(arm, "rest", forward=forward)
    capture("rest", base_az, 6)
    for pose in checks.TEST_POSES:
        checks.apply_pose(arm, pose, forward=forward)
        coords = checks.eval_coords(meshes)
        pose_stats[pose] = checks.edge_stretch_stats(rest_coords, coords, edges)
        az, el = (base_az + 35, 10) if pose == "arms_bent" else (base_az - 35, 10)
        capture(pose, az, el)
        log("pose %-12s edge stretch p99=%s max=%s over2x=%.2f%%" % (
            pose, pose_stats[pose].get("p99"), pose_stats[pose].get("max"),
            pose_stats[pose].get("over_2x_pct", 0.0)))
    checks.reset_pose(arm)

    fight_info = None
    if profile == "fight":
        fight_info = {"normalize": normalize_info, "rename": fight.apply_fight_names(arm, parts)}
        validation = checks.validate_weights(arm, parts)
        log("fight rename bones=%d dot-names ok=%s validation_ok=%s" % (
            fight_info["rename"]["bones"], len(fight.FIGHT_REQUIRED), validation["ok"]))
        tuck.tuck(arm, meshes, log=log)
        if args.heal_seams:
            seams.heal(arm, meshes, log=log)
        if not args.scan_hands:
            hands.swap(arm, meshes, log=log)
        skinned = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature() is arm]
        fight_info["details"] = helper_bones.add(arm, skinned, log=log)
        if args.heal_seams:
            seams.heal_hat(arm, skinned, log=log)
        if args.paint_sides:
            ears.paint_sides(arm, skinned, log=log)

    preview_path = None
    if render and view_files:
        preview_path = os.path.join(out_dir, "%s_preview.png" % name)
        if not checks.combine_sheet(view_files, view_tags, preview_path):
            preview_path = view_files[0] if len(view_files) == 1 else None
        for p in view_files:
            if preview_path and os.path.abspath(p) != os.path.abspath(preview_path):
                try:
                    os.remove(p)
                except OSError:
                    pass

    # ---- write landmarks / blend / glb --------------------------------------
    lm_path = os.path.join(out_dir, "%s_landmarks.json" % name)
    with open(lm_path, "w", encoding="utf-8") as fh:
        json.dump({"joints": detect.joints_for_report(J),
                   "arm_angle_deg": opts.get("arm_angle_deg", 30.0),
                   "forward": [round(float(c), 3) for c in forward],
                   "meta": detect.landmarks_meta(J)}, fh, indent=2)

    blend_path = os.path.join(out_dir, "%s_rigged.blend" % name)
    if not args.keep_blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        log("saved blend %s" % blend_path)
    else:
        blend_path = None

    glb_path = None
    glb_check = None
    fight_glb_check = None
    fight_meta = None
    fight_install = None
    fight_script = None
    if not args.no_export:
        glb_path = os.path.join(out_dir, "%s_rigged.glb" % name)
        export_glb(glb_path)
        glb_check = checks.check_glb(glb_path, expected_bones=len(bones))
        log("glb %s ok=%s skins=%s joints=%s prims=%s missing_jw=%s" % (
            glb_path, glb_check.get("ok"), glb_check.get("skins"), glb_check.get("joints"),
            glb_check.get("primitives"), glb_check.get("missing_joint_attrs")))
        if profile == "fight":
            fight_glb_check = fight.verify_fight_glb(glb_path)
            log("fight glb ok=%s missing=%s bad_parents=%s checks=%s hinge=%s" % (
                fight_glb_check.get("ok"), fight_glb_check.get("missing_bones"),
                fight_glb_check.get("bad_parents"), fight_glb_check.get("checks"),
                fight_glb_check.get("hinge_sin")))
            fight_meta = fight.fight_meta(J)
            fight_meta["glb_ok"] = bool(fight_glb_check.get("ok"))
            fmeta_path = os.path.join(out_dir, "%s_fight.json" % name)
            with open(fmeta_path, "w", encoding="utf-8") as fh:
                json.dump(fight_meta, fh, indent=2)
            if fight_key:
                fight_script = os.path.join(out_dir, "rig_%s.gd" % fight_key)
                with open(fight_script, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(fight.rig_script_text(fight_key, fight_meta))
            if args.game:
                if not fight_glb_check.get("ok"):
                    log("fight install SKIPPED: static GLB check failed")
                else:
                    fight_install = fight.install_fighter(
                        args.game, fight_key, glb_path, fight_meta, force=args.force, log=log,
                        display_name=args.fight_name)
    else:
        bpy.ops.wm.save_as_mainfile(filepath=blend_path) if blend_path else None

    report = {
        "input": src, "name": name, "elapsed_sec": round(time.time() - t0, 2),
        "outputs": {"blend": blend_path, "glb": glb_path, "preview": preview_path,
                    "landmarks": lm_path, "fight_script": fight_script},
        "counts": {"meshes": len(parts), "verts": int(len(allv)), "bones": len(bones)},
        "landmarks": detect.joints_for_report(J),
        "weights": w_report, "weight_finalize": w_stats,
        "validation": validation, "poses": pose_stats, "glb_check": glb_check,
        "face": face_report,
        "options": {"organic": args.organic, "landmarks_override": args.landmarks,
                    "profile": profile, "fight": fight_key, "game": args.game},
    }
    if profile == "fight":
        report["fight"] = {"meta": fight_meta, "rename": fight_info["rename"] if fight_info else None,
                           "normalize": normalize_info, "glb_check": fight_glb_check,
                           "installed": fight_install}
    rep_path = os.path.join(out_dir, "%s_report.json" % name)
    with open(rep_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    log("done in %.1fs  report=%s" % (time.time() - t0, rep_path))
    if not validation["ok"]:
        log("WARNING: weight validation failed")


if __name__ == "__main__":
    main()
