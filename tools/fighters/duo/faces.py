"""Faces in the clips: blinks, gaze and mouths for the man and the cat. Each clip gets two extra slots, "man face" and "cat face"; play(clip) turns body and faces on together.
New clips: "meow" (idle, she meows up at him, he looks down and smiles) and "talk" (idle, he speaks). Run by lite.py; alone: blender -b X.blend --python faces.py -- OUT.blend"""
import bpy, sys, os, numpy as np
from mathutils import Matrix
A = lambda: bpy.data.objects["DuoRig"]; CAT = lambda o: o.name.startswith("Cat_")
KEYED = lambda: [o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys]
def bump(f0, up, hold, down, top=1.0): return [(f0, 0), (f0 + up, top), (f0 + up + hold, top), (f0 + up + hold + down, 0)]
def both(k, v): return {k + "_L": v, k + "_R": v}
def lr(k, v): return {k + "Left": v, k + "Right": v}
def blink(*f): return sum([bump(x, 5, 3, 9) for x in f], [])
def slow(f): return bump(f, 20, 22, 26)                                          # the cat's slow blink
def say(f0, *t): return [(f0 + a, v) for a, v in t]


def clips():
    """clip: man's shapes, cat's shapes, man's eyes (frame, right, up in degrees), cat's eyes"""
    flat = [(0, 0)]
    C = {"idle": ({**both("blink", blink(52, 168)), **lr("eyeSquint", [(0, .06)]), "smile": [(0, 0), (92, 0), (118, .30), (150, .30), (184, 0)]},
                  both("blink", slow(112)), [(0, 0, 0), (52, 0, 0), (58, 22, -17), (100, 22, -17), (106, 22, -17), (168, 22, -17), (174, 0, 0), (208, 0, 0), (211, -7, 2), (232, -7, 2), (235, 0, 0)],
                  [(0, 0, 0), (30, 0, 0), (34, -13, 11), (96, -13, 11), (100, 0, 0), (196, 0, 0), (199, 9, 0), (226, 9, 0), (229, 0, 0)]),
         "walk": ({**both("blink", blink(12)), **lr("eyeSquint", [(0, .12)]), **lr("browDown", [(0, .18)])}, both("blink", bump(26, 4, 3, 7)), [], []),
         "run": ({"smile": [(0, .45)], "jawOpen": [(0, .06), (5, .02), (14, .26), (20, .16), (24, .06), (29, .02), (38, .26), (44, .16), (48, .06)], **lr("browUp", [(0, .15), (5, .05), (14, .55), (24, .15), (29, .05), (38, .55), (48, .15)]), **both("blink", blink(26))}, {}, [], []),
         "squat": ({**lr("eyeSquint", [(0, 0), (11, .35)]), **lr("browDown", [(0, 0), (11, .45)])}, both("blink", [(0, 0), (11, .18)]), [], []),
         "jump": ({**lr("eyeSquint", [(0, .35), (7, 0)]), **lr("browDown", [(0, .45), (7, 0)]), **lr("eyeWide", [(5, 0), (14, .35), (41, .30)]), **lr("browUp", [(5, 0), (14, .5), (41, .4)]), "jawOpen": [(3, 0), (12, .22), (30, .16), (41, .22)]}, both("blink", [(0, .18), (6, 0)]), [(0, 0, 0), (10, 0, 10), (28, 0, 6), (41, 0, -12)], [(0, 0, 0), (8, 0, 12), (28, 0, 4), (41, 0, -14)]),
         "fall": ({**lr("eyeWide", [(0, .30), (12, .42), (24, .30)]), **lr("browUp", [(0, .4), (12, .5), (24, .4)]), "jawOpen": [(0, .22), (12, .34), (24, .22)]}, {}, [(0, 0, -12)], [(0, 0, -14)]),
         "land": ({**both("blink", [(0, 0), (4, .85), (8, .85), (17, 0)]), **lr("browDown", [(0, 0), (5, .5), (12, .4), (24, 0)]), **lr("eyeWide", [(0, .30), (3, 0)]), **lr("browUp", [(0, .4), (3, 0)]), "jawOpen": [(0, .22), (5, .04), (20, .08), (32, 0)]}, both("blink", [(0, 0), (4, .7), (9, .7), (18, 0)]), [(0, 0, -12), (14, 0, -8), (20, 0, 0)], [(0, 0, -14), (14, 0, -8), (20, 0, 0)]),
         "hop": ({**both("blink", blink(76)), "smile": [(0, 0), (20, .25), (70, .25), (98, 0)], **lr("eyeWide", [(18, 0), (32, .2), (50, 0)])}, both("blink", bump(80, 4, 3, 8)), [], [])}
    m, c, e, k = C["idle"]
    # .15 s open, .3 s held, .15 s shut, like a real one
    C["meow"] = ({**both("blink", blink(24, 190)), "smile": [(0, 0), (70, 0), (92, .55), (170, .55), (205, 0)], **lr("browUp", [(44, 0), (56, .35), (100, .25), (150, 0)]), **lr("eyeSquint", [(0, .06), (76, .06), (94, .28), (170, .28), (200, .06)])},
                 {"jawOpen": [(50, 0), (55, .35), (59, .80), (66, .74), (77, .66), (82, .35), (87, .04), (91, 0), (128, 0), (133, .30), (137, .55), (146, .50), (152, .20), (158, 0)], **both("blink", [(48, 0), (58, .28), (80, .28), (92, 0), (126, 0), (136, .25), (150, .25), (160, 0), (176, 0), (190, 1), (204, 1), (224, 0)])},
                 [(0, 0, 0), (28, 0, 0), (34, 22, -17), (188, 22, -17), (194, 0, 0)], [(0, 0, 0), (36, 0, 0), (40, -14, 13), (170, -14, 13), (176, 0, 0)])
    # "Hey. You coming? All right, let's go."
    v = {"v_EE": [], "v_AE": [], "v_OO": [], "v_MBP": [], "v_IH": [], "v_OH": [], "v_AA": [], "v_L": [], "v_S": [], "v_FV": []}
    for n, f, w, top in (("v_AE", 12, 9, .75), ("v_EE", 21, 9, .55), ("v_EE", 52, 5, .45), ("v_OO", 59, 9, .8), ("v_AA", 71, 8, .8), ("v_MBP", 79, 4, .9), ("v_IH", 86, 7, .7), ("v_EE", 94, 9, .5), ("v_OH", 128, 9, .8), ("v_L", 137, 5, .7), ("v_AA", 144, 8, .8), ("v_EE", 152, 7, .5), ("v_S", 158, 4, .6), ("v_L", 168, 5, .7), ("v_AE", 175, 7, .7), ("v_S", 183, 6, .7), ("v_OH", 193, 9, .85), ("v_OO", 203, 9, .6)): v[n] += [(f - w, 0), (f, top), (f + w, 0)]
    C["talk"] = ({**{n: q for n, q in v.items() if q}, **both("blink", blink(36, 108, 214)), **lr("browUp", [(0, 0), (52, 0), (70, .45), (94, .45), (108, 0), (170, 0), (190, .3), (210, 0)]), "smile": [(0, 0), (190, 0), (212, .35), (228, .30), (240, 0)]}, both("blink", slow(60)),
                 [(0, 0, 0), (48, 0, 0), (52, 22, -17), (110, 22, -17), (115, 0, 0)], [(0, 0, 0), (14, 0, 0), (18, -14, 12), (130, -14, 12), (136, 0, 0)])
    return C


def curve(cb, path, i, pts, ease=True):
    f = cb.fcurves.find(path, index=i); 
    if f: cb.fcurves.remove(f)
    f = cb.fcurves.new(path, index=i); d = {}
    for x, y in pts: d[float(x)] = max(d.get(float(x), y), y) if y >= 0 else y
    pts = sorted(d.items()); f.keyframe_points.add(len(pts)); f.keyframe_points.foreach_set("co", np.array(pts, np.float32).ravel())
    for p in f.keyframe_points: p.interpolation = "BEZIER" if ease else "LINEAR"; p.handle_left_type = p.handle_right_type = "AUTO_CLAMPED"
    f.update(); return f


def slot(a, kind, name):
    for s in a.slots:
        if s.name_display == name: a.slots.remove(s); break
    s = a.slots.new(kind, name); st = a.layers[0].strips[0]; return s, st.channelbag(s, ensure=True)


def bake():
    rig = A(); has = {}
    for o in KEYED(): has.setdefault(CAT(o), set()).update(k.name for k in o.data.shape_keys.key_blocks[1:])
    for n in ("meow", "talk"):
        if n in bpy.data.actions: bpy.data.actions.remove(bpy.data.actions[n])
        a = bpy.data.actions["idle"].copy(); a.name = n; a.use_fake_user = True
    for n, (man, cat, me, ce) in clips().items():
        a = bpy.data.actions[n]; end = int(a.frame_range[1]); body = a.layers[0].strips[0].channelbag(a.slots[0])
        for kit, eyes in ((man, me), (cat, ce)):                                                    # looking down, the upper lids come down with the eyes
            if any(p[2] < 0 for p in eyes):
                fr = np.arange(end + 1); g = np.interp(fr, [p[0] for p in eyes], [-min(p[2], 0) * .011 for p in eyes])
                for q in ("blink_L", "blink_R"): kit[q] = [(int(f), max(float(g[f]), float(np.interp(f, *zip(*sorted(kit.get(q) or [(0, 0)])))))) for f in fr]
        for nm, kit, isc in (("man face", man, False), ("cat face", cat, True)):
            s, cb = slot(a, "KEY", nm); assert set(kit) <= has[isc], (n, set(kit) - has[isc])
            # every shape gets a curve in every clip, so nothing stays behind from the clip before
            for k in sorted(has[isc]): curve(cb, f'key_blocks["{k}"].value', 0, kit.get(k) or [(0, 0)])
        for eyes, bones in ((me, ("eye_l", "eye_r")), (ce, ("cat_eye_l", "cat_eye_r"))):
            pts = eyes or [(0, 0, 0)]; fr = np.arange(end + 1); r, u = (np.interp(fr, [p[0] for p in pts], [p[j] for p in pts]) for j in (1, 2))
            for b in bones:
                R = rig.data.bones[b].matrix_local.to_3x3(); Q = [(R.inverted() @ (Matrix.Rotation(np.radians(x), 3, "Z") @ Matrix.Rotation(np.radians(-y), 3, "X")) @ R).to_quaternion() for x, y in zip(r, u)]
                for i in range(4): curve(body, f'pose.bones["{b}"].rotation_quaternion', i, [(int(f), q[i] if abs(q[i]) > 1e-9 else 0.) for f, q in zip(fr, Q)], False)
        if n == "meow":                                                                             # her head goes up a little with the call
            b = "cat_head"; R = rig.data.bones[b].matrix_local.to_3x3(); w = np.interp(np.arange(end + 1), [44, 60, 78, 94, 126, 138, 148, 162], [0, 1, 1, 0, 0, .6, .6, 0]); w = w * w * (3 - 2 * w); fc = [body.fcurves.find(f'pose.bones["{b}"].rotation_quaternion', index=i) for i in range(4)]
            for f in range(end + 1):
                from mathutils import Quaternion
                q = Quaternion([c.evaluate(f) for c in fc]) @ (R.inverted() @ Matrix.Rotation(np.radians(-9 * w[f]), 3, "X") @ R).to_quaternion()
                for i, c in enumerate(fc): c.keyframe_points[f].co[1] = q[i]
            [c.update() for c in fc]
        print("FACES", n, "man", len(man), "cat", len(cat))


def play(n):
    """n = None: the A-pose, faces at rest"""
    rig = A(); a = bpy.data.actions[n] if n else None
    for ob, nm in [(rig, "DuoRig")] + [(o.data.shape_keys, "cat face" if CAT(o) else "man face") for o in KEYED()]:
        d = ob.animation_data or ob.animation_data_create(); d.action = a
        if a: d.action_slot = next(s for s in a.slots if s.name_display == nm)
    if not n:
        for b in rig.pose.bones: b.matrix_basis.identity()
        for o in KEYED():
            for k in o.data.shape_keys.key_blocks: k.value = 0


if __name__ == "__main__" and "faces.py" in " ".join(sys.argv) and "--" in sys.argv:
    bake(); play(None); bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--") + 1], compress=False)
