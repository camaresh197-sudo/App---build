extends Resource
# One baked gait cycle for rig_cam.gd (walk or run): art/cam_walk.res, art/cam_run.res.
# frames: n_frames * n_bones * 7 floats: per bone local origin (3) and rotation quaternion (x, y, z, w), in the
# skeleton bone order of art/cam.glb. Written by tools/fighters/bake_cam_gait.gd from Cam.blend's baked actions.
@export var frames := PackedFloat32Array()
@export var n_frames := 0
@export var n_bones := 0
