extends RefCounted
# Goofy Adult Drooling Dancer, pillar dancer slot 5: skinned MakeHuman HM08 model
# (tools/pillar_dancers/goofy, 56 bones w/ swinging drool & belt tail, 7 face shapes, 10 beat-synced 8-beat clips @ 134.4 BPM).
const GLB := "res://art/goofy_dancer.glb"
const LIPS := "res://data/data_mama_lipsync.json"
const SCALE := 1.0
const BLOCK := 8.0
const FADE := 1.0
const BEAT_S := 60.0 / 134.4
const CLIPS := [
	"goofy_idle", "goofy_flail", "goofy_chicken", "goofy_stumble", "goofy_robot",
	"goofy_wiggle", "goofy_airguitar", "goofy_charleston", "goofy_hype", "goofy_finale",
]
const INTRO := [
	"idle", "chicken", "flail", "stumble", "robot", "wiggle", "charleston", "hype",
	"airguitar", "chicken", "flail", "stumble", "hype", "finale", "hype", "finale",
	"robot", "wiggle", "charleston", "airguitar", "flail", "chicken", "stumble", "wiggle",
	"robot", "airguitar", "charleston", "flail", "chicken", "stumble", "wiggle", "airguitar",
	"hype", "finale", "hype", "finale",
]
const LOOP := ["flail", "chicken", "stumble", "robot", "wiggle", "airguitar", "charleston", "hype"]
const MOOD := {
	"idle": {"derp": 0.65, "grin": 0.25},
	"flail": {"wide": 0.90, "grin": 0.85},
	"chicken": {"derp": 0.85, "grin": 0.65},
	"stumble": {"wide": 0.80, "derp": 0.70},
	"robot": {"derp": 0.95},
	"wiggle": {"grin": 0.80, "derp": 0.45},
	"airguitar": {"grin": 1.0, "wide": 0.65},
	"charleston": {"grin": 0.85, "wide": 0.40},
	"hype": {"wide": 0.95, "grin": 0.95},
	"finale": {"wide": 1.0, "grin": 1.0},
}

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
	ap.active = false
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
		clips[String(cn).trim_prefix("goofy_")] = {"an": an, "rot": rot, "pos": pos}
	var tris := 0
	var faces: Array = []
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
	var d := {
		"root": root, "sk": sk, "kind": "goofy", "style": 2, "sc": SCALE, "side": side,
		"tris": tris, "clips": clips, "faces": faces, "lips": lips,
		"eyes": [sk.find_bone("eye_l"), sk.find_bone("eye_r")], "head_i": sk.find_bone("head"),
	}
	return d

static func _hash(n: float) -> float:
	return fposmod(sin(n * 149.3 + 7.9) * 43758.5453, 1.0)

static func clip_at(block: int, intro: bool) -> String:
	var l: Array = INTRO if intro else LOOP
	return l[posmod(block, l.size())]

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

# Comical googly eyes: each eye wanders slightly independently!
static func _eyes(dd: Dictionary, beat: float) -> void:
	var sk: Skeleton3D = dd["sk"]
	if not sk.is_inside_tree(): return
	var eyes: Array = dd["eyes"]
	for idx in eyes.size():
		var i := int(eyes[idx])
		if i < 0: continue
		var rest := sk.get_bone_rest(i)
		var fwd := rest.basis.y.normalized()
		var n := floorf(beat / (1.3 if idx == 0 else 1.7))
		var dx := (_hash(n + float(idx) * 31.0) - 0.5) * 0.28 + (0.08 if idx == 0 else -0.08)
		var dy := (_hash(n + 61.0 + float(idx) * 19.0) - 0.5) * 0.22
		var want := (fwd + Vector3(dx, dy, 0.0)).normalized()
		sk.set_bone_pose_rotation(i, Quaternion(fwd, want) * rest.basis.get_rotation_quaternion())

static func _blink(t: float) -> float:
	var c := floorf(t / 3.1)
	var t0 := c * 3.1 + 0.4 + 1.8 * _hash(c)
	var u := (t - t0) / 0.18
	return smoothstep(0.0, 0.35, u) * (1.0 - smoothstep(0.50, 1.0, u)) if (u > 0.0 and u < 1.0) else 0.0

static func _face(dd: Dictionary, a: String, b: String, w: float, beat: float, song_t: float) -> void:
	var v := {}
	var mouth := 0.0
	var names: Array = dd["lips"]["visemes"]
	if song_t >= 0.0:
		var ev: Array = dd["lips"]["intro"]
		var lo := 0; var hi := ev.size()
		while lo < hi:
			var mid := (lo + hi) / 2
			if float(ev[mid][0]) < song_t - 0.9: lo = mid + 1
			else: hi = mid
		while lo < ev.size() and float(ev[lo][0]) < song_t + 0.07:
			var e: Array = ev[lo]; lo += 1
			var k := smoothstep(float(e[0]) - 0.065, float(e[0]) + 0.02, song_t) * (1.0 - smoothstep(float(e[1]) - 0.02, float(e[1]) + 0.07, song_t))
			if k <= 0.0: continue
			var nm: String = names[int(e[2])]
			if nm == "v_AA" or nm == "v_OH":
				v[nm] = maxf(float(v.get(nm, 0.0)), k * float(e[3]))
			elif nm in ["v_AE", "v_EE", "v_IH", "v_L"]:
				v["v_AA"] = maxf(float(v.get("v_AA", 0.0)), k * float(e[3]) * 0.7)
			elif nm in ["v_OO", "v_FV"]:
				v["v_OH"] = maxf(float(v.get("v_OH", 0.0)), k * float(e[3]) * 0.75)
	var tot := 0.0
	for k2 in v: tot += float(v[k2])
	if tot > 1.0:
		for k3 in v: v[k3] = float(v[k3]) / tot
	mouth = clampf(tot, 0.0, 1.0)
	for pair in [[a, 1.0 - w], [b, w]]:
		var md: Dictionary = MOOD[pair[0]]
		for s in md:
			var g := float(md[s]) * float(pair[1])
			if s == "grin": g *= 1.0 - 0.75 * mouth
			v[s] = float(v.get(s, 0.0)) + g
	var tb := beat * BEAT_S
	var bl := _blink(tb)
	# Slightly asynchronous goofy blinks!
	v["blink_L"] = bl
	v["blink_R"] = _blink(tb - 0.06)
	v["wide"] = float(v.get("wide", 0.0)) * (1.0 - bl)
	for fa in dd["faces"]:
		var mi: MeshInstance3D = fa[0]
		var ix: Dictionary = fa[1]
		for nm2 in ix: mi.set_blend_shape_value(int(ix[nm2]), float(v.get(nm2, 0.0)))
