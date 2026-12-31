"""Bakes their clips onto DuoRig (both of them in each clip, 60 keys a second; loops end on their first key) and measures the feet.
idle, walk, run, squat, jump, fall, land are named as in the fight level and stay on the spot; "hop" is the whole jump with its height, for pictures and scenes.
blender -b Cam.blend -P clips.py -- OUT.blend [walk run ...]      only these; the faces are put back on afterwards"""
import bpy, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_gait, man_gait, pair_moves, posing
from posing import *
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); rig = bpy.data.objects["DuoRig"]; posing.use(rig); s = bpy.context.scene; s.render.fps = 60; hidden = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_viewport]
for o in hidden: o.hide_viewport = True                                     # only the bones matter here
rig.animation_data_create()
M = pair_moves; F60 = lambda a, b: round((b - a) * 60); CLIPS = dict(walk=(round(60 * man_gait.SECONDS["walk"]), 1, None), run=(round(60 * man_gait.SECONDS["run"]), 1, None), idle=(round(60 * M.IDLE), 1, lambda t: "idle:%.6f" % t), squat=(F60(0, M.OFF), 0, lambda t: "jump:%.6f" % (M.OFF * t)), jump=(F60(M.OFF, M.AIR), 0, lambda t: "jump:%.6f" % (M.OFF + (M.AIR - M.OFF) * t)),
    fall=(24, 1, lambda t: "fall:%.6f" % t), land=(F60(M.ON, M.END), 0, lambda t: "jump:%.6f" % (M.ON + (M.END - M.ON) * t)), hop=(F60(0, M.END), 0, lambda t: "jump:%.6f" % (M.END * t)))
ONLY = sys.argv[sys.argv.index("--") + 2:]
for kind, (n, loop, name) in CLIPS.items():
    if ONLY and kind not in ONLY: continue
    if kind in bpy.data.actions: bpy.data.actions.remove(bpy.data.actions[kind])
    gait = name is None; rows, feet, paws, worst = [], [], [], 0; man_gait.REACH.clear(); rig.animation_data.action = None      # or the last clip writes over the first key
    for i in range(n + 1):
        t = (i % n) / n if loop else i / n; clear()
        if gait: man_gait.pose("%s:%.6f" % (kind, t)); [turn(*p) for p in cat_gait.pose("%s:%.6f" % (man_gait.HER[kind], t * man_gait.HERS[kind] % 1))]
        else: pair_moves.pose(name(t))
        if kind == "hop": turn("Root", "loc", (0, 0, M.lift(M.END * t)))
        up_(); worst = max([worst] + [abs(v - 1) for pb in rig.pose.bones for v in pb.scale]); rows.append([(pb.rotation_quaternion.copy(), pb.location.copy()) for pb in rig.pose.bones])
        W = lambda b, r: rig.pose.bones[b].matrix @ rig.data.bones[b].matrix_local.inverted() @ r; a, b = posing.REST["foot_l"].translation, posing.REST["ball_l"].translation; feet.append([W("foot_l", Vector((a.x, a.y + .055, 0)))[:], W("ball_l", Vector((b.x, b.y - .02, 0)))[:]]); paws.append([list(H("cat_%s_%s" % (p, q))) for p in ("toe", "btoe") for q in "lr"])
    act = bpy.data.actions.new(kind); act.use_fake_user = True; rig.animation_data.action = act
    for j, pb in enumerate(rig.pose.bones):
        q = np.array([r[j][0][:] for r in rows]); l = np.array([r[j][1][:] for r in rows])
        for i in range(1, len(q)): q[i] *= -1 if (q[i] * q[i - 1]).sum() < 0 else 1
        if loop and (q[-1] * q[0]).sum() < 0: print("TURNOVER", kind, pb.name)
        for path, v in (("rotation_quaternion", q),) + ((("location", l),) if np.abs(l).max() > 1e-5 else ()):
            for k in range(v.shape[1]):
                fc = act.fcurve_ensure_for_datablock(rig, 'pose.bones["%s"].%s' % (pb.name, path), index=k); fc.keyframe_points.add(n + 1); fc.keyframe_points.foreach_set("co", np.stack([np.arange(n + 1), v[:, k]], 1).astype(np.float32).ravel()); fc.keyframe_points.foreach_set("interpolation", [1] * (n + 1)); fc.update()
    act.use_frame_range = True; act.frame_start, act.frame_end = 0, n; act.use_cyclic = bool(loop)
    F = np.array(feet); on = (F[:, :, 2] < .006); v = np.diff(F[:, :, 1], axis=0) * 60; m = on[1:] & on[:-1]; sp = man_gait.SPEED[kind] if gait else 0; C = np.array(paws); cv = np.diff(C[:, :, 1], axis=0) * 60; low = (C[1:, :, 2] < C[:, :, 2].min(0) + .006) & (cv > 0); q = np.array([[r[j][0][:] for j in range(len(rig.pose.bones))] for r in rows]); step = 2 * np.degrees(np.arccos(np.clip(np.abs((q[1:] * q[:-1]).sum(2)), 0, 1))); j = np.unravel_index(step.argmax(), step.shape)
    if not gait:
        gap = np.linalg.norm(np.diff(F, axis=0)[:, :, :2], axis=2); pg = np.linalg.norm(np.diff(C, axis=0)[:, :, :2], axis=2); flat = np.abs(np.diff(C[:, :, 2], axis=0)) < 5e-4; print("CLIP %s: %d keys; his standing feet drift %.1f mm a frame at most, hers %.1f; his lowest point %.1f mm; leg reach %.3f; biggest turn between keys %.0f degrees (%s); worst bone stretch %.5f" % (kind, n + 1, gap[m].max() * 1e3 if m.any() else 0, pg[flat].max() * 1e3 if flat.any() else 0, F[:, :, 2].min() * 1e3, max(man_gait.REACH), step[j], rig.pose.bones[j[1]].name, worst)); continue
    print("CLIP %s: %d keys, ground %.2f m/s; his planted heel/ball slide %.1f mm a frame at most, lowest %.1f mm; both feet off the ground %d of %d frames; leg reach %.3f; her planted paws %.2f m/s; biggest turn between keys %.0f degrees (%s); worst bone stretch %.5f" % (kind, n + 1, sp, np.abs(v[m] - sp).max() / 60 * 1e3 if m.any() else -1, F[:, :, 2].min() * 1e3, sum(1 for i in range(n) if not on[i].any() and not on[(i + n // 2) % n].any()), n, max(man_gait.REACH), np.median(cv[low]) if low.any() else 0, step[j], rig.pose.bones[j[1]].name, worst))
rig.animation_data.action = None; clear()
if "Cat_eyes" in bpy.data.objects: import faces; faces.bake(); faces.play(None)
for o in hidden: o.hide_viewport = False
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
