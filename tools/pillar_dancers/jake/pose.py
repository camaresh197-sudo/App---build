"""Look at one frame of a clip, or try a pose. Usage: blender -b --factory-startup -P pose.py -- g.blend OUT.blend CLIP BEAT ['dict(aR_th=20, ...)' ['dict(smirk=1, ...)']]
Without a pose of your own the coat tails hang and swing as they do in the clip."""
import os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
a = sys.argv[sys.argv.index("--") + 1:]; bpy.ops.wm.open_mainfile(filepath=a[0])
import moves
ao = bpy.data.objects["ChiliRig"]; rig = moves.make_rig(ao, [bpy.data.objects[n] for n in ("Body", "Coat", "Head")]); P = {**moves.BASE, **moves.CLIPS[a[2]](float(a[3])), **(eval(a[4]) if len(a) > 4 else {})}; q, l = moves.local(rig, *rig.pose(P))
if len(a) < 5: Q_, L_, _ = moves.bake(rig, moves.CLIPS[a[2]]); f_ = int(round(float(a[3]) / moves.NB * moves.FR)) % moves.FR; q, l = Q_[f_], L_[f_]
for k, n in enumerate(rig.n): b = ao.pose.bones[n]; b.rotation_mode = "QUATERNION"; b.rotation_quaternion = q[k]; b.location = l[k]
kb = bpy.data.objects["Head"].data.shape_keys.key_blocks
for n, v in zip(moves.FACE, moves.face(moves.CLIPS[a[2]], float(a[3]))): kb[n].value = v
for n, v in (eval(a[5]) if len(a) > 5 else {}).items(): kb[n].value = v
bpy.ops.wm.save_as_mainfile(filepath=a[1])
