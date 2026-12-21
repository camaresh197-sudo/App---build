extends RefCounted
# Pregnant mama, pillar dancer slot 4: skinned Blender model (tools/pillar_dancers/mama, 36k tris, 67 bones, 18 face shapes).
# Eleven 8-beat clips are sampled straight from the song beat (so she can never drift), cross-faded at the block edges; on top:
# lip sync on the GO! GO! GO! shouts only (data_mama_lipsync.json), blinks, winks,
# expressions and eyes that find the camera. All state is a function of beat / song time, nothing accumulates.
const GLB := "res://art/pillar_mama.glb"
const LIPS := "res://data/data_mama_lipsync.json"
const SCALE := 1.0
const BLOCK := 8.0                    # beats per clip
const FADE := 1.0                     # beats of cross-fade into the next block
const BEAT_S := 60.0 / 134.4
const CLIPS := ["mama_idle", "mama_groove", "mama_twerk", "mama_shimmy", "mama_pop", "mama_hype", "mama_sass", "mama_whip", "mama_stomp", "mama_drop", "mama_cheer"]
# one entry per 8 beats from the drop (22.0 s); GO GO GO sections (blocks 12-15, 32-35) get the big jumps
const INTRO := ["groove", "shimmy", "groove", "sass", "twerk", "whip", "pop", "hype", "stomp", "drop", "twerk", "shimmy", "hype", "stomp", "hype", "cheer",
	"sass", "groove", "shimmy", "pop", "twerk", "twerk", "whip", "groove", "drop", "stomp", "sass", "groove", "pop", "shimmy", "twerk", "whip", "hype", "cheer", "stomp", "cheer"]
const LOOP := ["twerk", "groove", "stomp", "shimmy", "pop", "whip", "drop", "hype"]
const MOOD := {"idle": {"smile": 0.35}, "groove": {"smile": 0.7}, "twerk": {"grin": 0.55, "sass_brow": 0.8}, "shimmy": {"grin": 0.7}, "pop": {"wide": 0.5, "grin": 0.5}, "hype": {"grin": 0.8, "wide": 0.35},
	"sass": {"sass_brow": 1.0, "pout": 0.45}, "whip": {"angry": 0.35, "grin": 0.4}, "stomp": {"angry": 0.6, "smile": 0.3}, "drop": {"pout": 0.6, "sass_brow": 0.6}, "cheer": {"grin": 1.0, "wide": 0.6}}

static func build(parent: Node3D, side: float) -> Dictionary:
	if not ResourceLoader.exists(GLB): return {}
	var ps = load(GLB)
	if not (ps is PackedScene): return {}
	var root := Node3D.new(); root.name = "Dancer"; parent.add_child(root)
	var inst: Node3D = (ps as PackedScene).instantiate(); root.add_child(inst)
	var sks := inst.find_children("*", "Skeleton3D", true, false)
	var aps := inst.find_children("*", "AnimationPlayer", true, false)
	if sks.is_empty() or aps.is_empty():
		root.queue_free(); return {}
	var sk: Skeleton3D = sks[0]
	var ap: AnimationPlayer = aps[0]
	ap.active = false                        # clips are sampled by hand
	var clips := {}
	for cn in CLIPS:
		if not ap.has_animation(cn):
			root.queue_free(); return {}
		var an := ap.get_animation(cn)
		var rot := PackedInt32Array(); rot.resize(sk.get_bone_count()); rot.fill(-1)
		var pos := rot.duplicate()
		for ti in an.get_track_count():
			var b := sk.find_bone(String(an.track_get_path(ti).get_concatenated_subnames()))
			if b < 0: continue
			if an.track_get_type(ti) == Animation.TYPE_ROTATION_3D: rot[b] = ti
			elif an.track_get_type(ti) == Animation.TYPE_POSITION_3D: pos[b] = ti
		clips[String(cn).trim_prefix("mama_")] = {"an": an, "rot": rot, "pos": pos}
	var tris := 0
	var faces: Array = []                    # [mesh instance, {shape name: index}]
	for m in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.extra_cull_margin = 1.0
		if mi.mesh == null: continue
		for si in mi.mesh.get_surface_count():
			tris += (mi.mesh as ArrayMesh).surface_get_array_index_len(si) / 3
		if mi.get_blend_shape_count() > 0:
			var ix := {}
			for bi in mi.get_blend_shape_count(): ix[String((mi.mesh as ArrayMesh).get_blend_shape_name(bi))] = bi
			faces.append([mi, ix])
	var lips := {"visemes": [], "intro": []}
	if FileAccess.file_exists(LIPS):
		var js = JSON.parse_string(FileAccess.get_file_as_string(LIPS))
		if js is Dictionary: lips = js
	var d := {"root": root, "sk": sk, "kind": "mama", "style": 6, "sc": SCALE, "side": side, "tris": tris, "clips": clips, "faces": faces, "lips": lips,
		"eyes": [sk.find_bone("eye_l"), sk.find_bone("eye_r")], "head_i": sk.find_bone("head")}
	return d

static func _hash(n: float) -> float:
	return fposmod(sin(n * 127.1 + 11.7) * 43758.5453, 1.0)

static func clip_at(block: int, intro: bool) -> String:
	var l: Array = INTRO if intro else LOOP
	return l[posmod(block, l.size())]

# song_t = seconds into pillar_intro.ogg, or -1 in the fight loop
static func tick(dd: Dictionary, beat: float, song_t: float) -> void:
	var intro := song_t >= 0.0
	var blk := int(floor(beat / BLOCK))
	var inb := beat - float(blk) * BLOCK
	var a := clip_at(blk, intro)
	var b := clip_at(blk + 1, intro)
	var w := smoothstep(BLOCK - FADE, BLOCK, inb) if a != b else 0.0
	_pose(dd, a, b, w, fposmod(beat, BLOCK) / BLOCK)
	_eyes(dd, beat)
	_face(dd, a, b, w, beat, song_t)

static func _pose(dd: Dictionary, a: String, b: String, w: float, ph: float) -> void:
	var sk: Skeleton3D = dd["sk"]
	var ca: Dictionary = dd["clips"][a]; var cb: Dictionary = dd["clips"][b]
	var aa: Animation = ca["an"]; var ab: Animation = cb["an"]
	var ta := ph * aa.length; var tb := ph * ab.length
	var ra: PackedInt32Array = ca["rot"]; var pa: PackedInt32Array = ca["pos"]
	var rb: PackedInt32Array = cb["rot"]; var pb: PackedInt32Array = cb["pos"]
	for i in sk.get_bone_count():
		var rest := sk.get_bone_rest(i)
		var q := aa.rotation_track_interpolate(ra[i], ta) if ra[i] >= 0 else rest.basis.get_rotation_quaternion()
		var p := aa.position_track_interpolate(pa[i], ta) if pa[i] >= 0 else rest.origin
		if w > 0.001:
			q = q.slerp(ab.rotation_track_interpolate(rb[i], tb) if rb[i] >= 0 else rest.basis.get_rotation_quaternion(), w)
			p = p.lerp(ab.position_track_interpolate(pb[i], tb) if pb[i] >= 0 else rest.origin, w)
		sk.set_bone_pose_rotation(i, q)
		sk.set_bone_pose_position(i, p)

# eyes: on the camera when it is in reach, small saccades otherwise
static func _eyes(dd: Dictionary, beat: float) -> void:
	var sk: Skeleton3D = dd["sk"]
	if not sk.is_inside_tree(): return
	var cam := sk.get_viewport().get_camera_3d()
	var hg := sk.get_bone_global_pose(int(dd["head_i"]))
	var n := floorf(beat / 1.7)
	var dart := Vector3((_hash(n) - 0.5) * 0.16, (_hash(n + 50.0) - 0.5) * 0.08, 0.0)
	for ei in dd["eyes"]:
		var i := int(ei)
		if i < 0: continue
		var rest := sk.get_bone_rest(i)
		var fwd := rest.basis.y.normalized()                       # bone axis = line of sight, in head space
		var want := fwd
		if cam != null:
			var to := hg.affine_inverse() * (sk.global_transform.affine_inverse() * cam.global_position) - rest.origin
			if to.length() > 0.05: want = to.normalized()
		var ang := fwd.angle_to(want)
		if ang > 1.15: want = fwd                                  # behind her: look ahead
		elif ang > 0.42: want = fwd.slerp(want, 0.42 / ang)
		want = (want + dart * (0.35 if ang < 0.42 else 1.0)).normalized()
		sk.set_bone_pose_rotation(i, Quaternion(fwd, want) * rest.basis.get_rotation_quaternion())

static func _blink(t: float) -> float:
	# one blink per 2.6 s cell at a hashed moment, sometimes doubled
	var c := floorf(t / 2.6)
	var t0 := c * 2.6 + 0.3 + 1.6 * _hash(c)
	var v := 0.0
	for k in (2 if _hash(c + 9.0) > 0.72 else 1):
		var u := (t - t0 - 0.26 * float(k)) / 0.19
		if u > 0.0 and u < 1.0: v = maxf(v, smoothstep(0.0, 0.32, u) * (1.0 - smoothstep(0.45, 1.0, u)))
	return v

static func _face(dd: Dictionary, a: String, b: String, w: float, beat: float, song_t: float) -> void:
	var v := {}
	var mouth := 0.0
	var names: Array = dd["lips"]["visemes"]
	if song_t >= 0.0:
		var ev: Array = dd["lips"]["intro"]
		var lo := 0; var hi := ev.size()                           # first event that may still sound (events are < 0.6 s long)
		while lo < hi:
			var mid := (lo + hi) / 2
			if float(ev[mid][0]) < song_t - 0.9: lo = mid + 1
			else: hi = mid
		while lo < ev.size() and float(ev[lo][0]) < song_t + 0.07:
			var e: Array = ev[lo]; lo += 1
			var k := smoothstep(float(e[0]) - 0.065, float(e[0]) + 0.02, song_t) * (1.0 - smoothstep(float(e[1]) - 0.02, float(e[1]) + 0.07, song_t))
			if k <= 0.0: continue
			var nm: String = names[int(e[2])]
			v[nm] = maxf(float(v.get(nm, 0.0)), k * float(e[3]))
	var tot := 0.0
	for k2 in v: tot += float(v[k2])
	if tot > 1.1:
		for k3 in v: v[k3] = float(v[k3]) * 1.1 / tot              # overlapping shapes never over-open the jaw
	mouth = clampf(tot, 0.0, 1.0)
	for pair in [[a, 1.0 - w], [b, w]]:
		var md: Dictionary = MOOD[pair[0]]
		for s in md:
			var g := float(md[s]) * float(pair[1])
			if s in ["grin", "smile", "pout"]: g *= 1.0 - 0.80 * mouth
			v[s] = float(v.get(s, 0.0)) + g
	var tb := beat * BEAT_S
	var bl := _blink(tb)
	var wink := 0.0
	if a in ["sass", "drop", "groove"]:
		var u2 := fposmod(beat, BLOCK) - 5.0
		wink = smoothstep(0.0, 0.18, u2) * (1.0 - smoothstep(0.75, 1.0, u2))
	v["blink_L"] = maxf(bl, wink); v["blink_R"] = maxf(bl, 0.18 * wink)
	v["wide"] = float(v.get("wide", 0.0)) * (1.0 - maxf(bl, wink))
	for fa in dd["faces"]:
		var mi: MeshInstance3D = fa[0]
		var ix: Dictionary = fa[1]
		for nm2 in ix: mi.set_blend_shape_value(int(ix[nm2]), float(v.get(nm2, 0.0)))
