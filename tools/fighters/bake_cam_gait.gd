extends SceneTree
# Samples the walk and run actions exported from Cam.blend (art/cam_gait_tmp.glb) into art/cam_walk.res and
# art/cam_run.res (scripts/fight/gait_data.gd), in the bone order of art/cam.glb.
# Run from the project folder:  copy to godot/hula/_bake_cam_gait.gd, then
#   godot --headless --path godot/hula -s res://_bake_cam_gait.gd
func _find(n: Node, c: String) -> Node:
	if n.is_class(c): return n
	for k in n.get_children():
		var r := _find(k, c)
		if r: return r
	return null

func _init() -> void:
	var sk: Skeleton3D = _find((load("res://art/cam.glb") as PackedScene).instantiate(), "Skeleton3D")
	var names := []
	for i in sk.get_bone_count(): names.append(sk.get_bone_name(i))
	var idx := {}
	for i in names.size(): idx[names[i]] = i
	var ap: AnimationPlayer = _find((load("res://art/cam_gait_tmp.glb") as PackedScene).instantiate(), "AnimationPlayer")
	print("bake: bones ", names.size(), " anims ", ap.get_animation_list())
	for gname in ["walk", "run"]:
		var a: Animation = ap.get_animation(gname)
		var fps := 60.0
		var n := int(round(a.length * fps))
		var tr := {}
		for ti in a.get_track_count():
			var path := a.track_get_path(ti)
			var leaf := String(path.get_name(path.get_name_count() - 1))
			if not idx.has(leaf): continue
			var bi: int = idx[leaf]
			if not tr.has(bi): tr[bi] = [-1, -1]
			var tt := a.track_get_type(ti)
			if tt == Animation.TYPE_ROTATION_3D: tr[bi][0] = ti
			elif tt == Animation.TYPE_POSITION_3D: tr[bi][1] = ti
		var out := PackedFloat32Array(); out.resize(n * names.size() * 7)
		var no_track := 0
		var rest := []
		for bi in names.size(): rest.append(sk.get_bone_rest(bi))
		for f in n:
			var t := float(f) / fps
			for bi in names.size():
				var o := (f * names.size() + bi) * 7
				var rq: Quaternion = (rest[bi] as Transform3D).basis.orthonormalized().get_rotation_quaternion()
				var q := rq; var p: Vector3 = (rest[bi] as Transform3D).origin
				if tr.has(bi):
					var rt: int = tr[bi][0]; var pt: int = tr[bi][1]
					if rt >= 0: q = a.rotation_track_interpolate(rt, t)
					if pt >= 0: p = a.position_track_interpolate(pt, t)
				elif f == 0: no_track += 1
				out[o] = p.x; out[o + 1] = p.y; out[o + 2] = p.z
				out[o + 3] = q.x; out[o + 4] = q.y; out[o + 5] = q.z; out[o + 6] = q.w
		var res = load("res://scripts/fight/gait_data.gd").new()
		res.frames = out; res.n_frames = n; res.n_bones = names.size()
		var err := ResourceSaver.save(res, "res://art/cam_%s.res" % gname)
		print("bake: ", gname, " frames=", n, " bones=", names.size(), " tracks=", tr.size(), " no_track=", no_track, " len=", a.length, " save=", err)
	quit()
