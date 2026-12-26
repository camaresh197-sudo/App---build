extends RefCounted
# El-Taquito Hombre, pillar dancer slot 1: skinned model (tools/taquito, 30k build, 75 bones, no clips). He dances the crew's own moves:
# pillar_moves.gd gives a key pose, solved here for HIS proportions (arms and legs by two-bone IK, feet planted), so he is in unison
# with the others. On top: hands kept out of his body, vest, moustache and hat brim; vest, moustache, tail, hat, bow and pouch lag
# behind on springs; blinks, eyes that find the camera, and the crew's GO! GO! GO! shouts.
# Moves.crew_apply() stores the pose (dd.key), DancerScript.sync() calls tick(). dd.song_t = song time for the mouth, -1 = silent.
const GLB := "res://art/pillar_taquito.glb"
const LIPS := "res://data/data_mama_lipsync.json"
const Moves := preload("res://scripts/pillar_moves.gd")
const SCALE := 0.86
const GLOW := 0.34
const BEAT_S := 60.0 / 134.4
# rest pose of tools/taquito/rig.py, seen from the hips
const DIM := {"s": 0.63, "h": 0.84, "tor": 0.13, "sh": Vector2(.150, .298), "ua": Vector2(.235, -.148), "fa": Vector2(.275, -.015), "hip": Vector2(.112, -.005), "th": .291, "sn": .4566, "ank": .115}
const THIGH := Vector3(.120, -.265, .012)
const SHIN := Vector3(.036, -.455, -.012)
const REACH := (0.2777 + 0.2754) / 0.767          # pillar_moves scales a hand by arm length / the suit's arm length
const LAG := ["chest", "head", "hips"]

static func build(parent: Node3D, side: float) -> Dictionary:
	if not ResourceLoader.exists(GLB): return {}
	var ps = load(GLB)
	if not (ps is PackedScene): return {}
	var root := Node3D.new(); root.name = "Dancer"; parent.add_child(root)
	var inst: Node3D = (ps as PackedScene).instantiate(); root.add_child(inst)
	var sks := inst.find_children("*", "Skeleton3D", true, false)
	if sks.is_empty():
		root.queue_free(); return {}
	var sk: Skeleton3D = sks[0]
	var bi := {}
	for i in sk.get_bone_count(): bi[String(sk.get_bone_name(i)).replace(".", "_")] = i
	var tris := 0
	var faces: Array = []
	for m in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.extra_cull_margin = 1.0
		if mi.mesh == null: continue
		for si in mi.mesh.get_surface_count():
			tris += (mi.mesh as ArrayMesh).surface_get_array_index_len(si) / 3
			var mt = mi.get_active_material(si)
			if mt is StandardMaterial3D:                                         # the stage light is violet and eats yellow: he glows a little in his own colours, like the crew's flat ones
				var m2: StandardMaterial3D = mt.duplicate(); m2.emission_enabled = true; m2.emission = Color.BLACK; m2.emission_texture = m2.albedo_texture
				m2.emission_operator = BaseMaterial3D.EMISSION_OP_ADD; m2.emission_energy_multiplier = GLOW; m2.albedo_color = Color(1.25, 1.22, 1.15); mi.set_surface_override_material(si, m2)
		if mi.get_blend_shape_count() > 0:
			var ix := {}
			for b in mi.get_blend_shape_count(): ix[String((mi.mesh as ArrayMesh).get_blend_shape_name(b))] = b
			faces.append([mi, ix])
	var ev: Array = []
	if FileAccess.file_exists(LIPS):
		var js = JSON.parse_string(FileAccess.get_file_as_string(LIPS))
		if js is Dictionary: ev = js.get("intro", [])
	return {"root": root, "sk": sk, "bi": bi, "kind": "taquito", "style": 3, "sc": SCALE, "side": side, "tris": tris, "faces": faces,
		"lips": ev, "key": Moves.key("rest"), "song_t": -1.0, "lag": {}, "lag_b": -100.0, "push": [Vector3.ZERO, Vector3.ZERO], "drv": load("res://scripts/pillar_taquito.gd")}

# how far from the body's axis a hand has to stay at height y (chest frame, 0 = waist hinge, .97 m up): x and z radius
static func _clear(y: float) -> Vector2:
	var r := Vector2(.33, .25).lerp(Vector2(.27, .25), smoothstep(.22, .36, y))       # vest -> moustache and face
	return r.lerp(Vector2(.45, .45), smoothstep(.62, .78, y))                       # the brim

static func _hand(h: Vector3, g: float) -> Vector3:
	var sh := Vector3(g * .150, .298, 0)
	var p := sh + (h - Vector3(g * .455, 0, 0)) * REACH
	var own := smoothstep(.06, .26, p.y)                                     # a raised hand stays on its own side, never across his face
	if own > 0.0: p.x = g * maxf(p.x * g, lerpf(p.x * g, .47, own))
	var d := p - sh
	if d.length() > .545: p = sh + d.normalized() * .545
	for it in 3:
		var r := _clear(p.y)
		var e := Vector2(p.x / r.x, p.z / r.y)
		if e.length() < 1.0:
			if e.length() < 0.05: e = Vector2(g * 0.3, 0.6)
			e = (e + Vector2(g * 0.12, 0.0)).normalized()
			p.x = e.x * r.x; p.z = e.y * r.y
		d = p - sh
		if d.length() > .545: p = sh + d.normalized() * .545
	return Vector3(g * .455, 0, 0) + (p - sh) / REACH

static func _part(b: Basis, w: float) -> Quaternion: return Quaternion.IDENTITY.slerp(b.get_rotation_quaternion(), w)

static func _hash(n: float) -> float: return fposmod(sin(n * 91.7 + 3.1) * 43758.5453, 1.0)

static func tick(dd: Dictionary, beat: float) -> void:
	var sk: Skeleton3D = dd["sk"]; var bi: Dictionary = dd["bi"]
	var k: Array = (dd["key"] as Array).duplicate()
	var dt := (beat - float(dd["lag_b"])) * BEAT_S
	var fresh := dt < 0.0 or dt > .25
	for i in 2:                                                              # the push out of the way eases in and out, so a hand never pops
		var raw: Vector3 = k[4 + i]; var c := _hand(raw, -1.0 if i == 0 else 1.0) - raw
		if not fresh: c = (dd["push"][i] as Vector3).lerp(c, 1.0 - exp(-dt * 16.0))
		dd["push"][i] = c; k[4 + i] = raw + c
	k[0] = Vector3(k[0].x, maxf(k[0].y, -.40), k[0].z)                       # his tail hangs .42 m over the floor
	var r := Moves.solve(k, DIM)
	var set_q := func(n: String, q: Quaternion) -> void: sk.set_bone_pose_rotation(int(bi[n]), q)
	var bp: Basis = r["pelvis"]
	sk.set_bone_pose_position(int(bi["hips"]), r["p"]); set_q.call("hips", bp.get_rotation_quaternion())
	# the roll bends softly over three joints; the arms keep the solved direction whatever the chest does
	var ts: Basis = r["torso"]
	for pr in [["spine", .36], ["chest", .34], ["chest_up", .30]]: set_q.call(pr[0], _part(ts, pr[1]))
	var bt := bp * ts
	var hd: Basis = r["head"]
	set_q.call("neck", _part(hd, .38)); set_q.call("head", _part(hd, .50))
	for i in 2:
		var g := -1.0 if i == 0 else 1.0
		var nm := "l" if i == 0 else "r"; var S := "_R" if i == 0 else "_L"     # the engine's "l" is the viewer's left = his right
		var hy: float = (k[4 + i] as Vector3).y
		var up := smoothstep(-.1, .75, hy)
		var ar: Basis = r["arm_" + nm]
		var clav := Basis(Vector3(0, 0, 1), g * .30 * up)
		set_q.call("shoulder" + S, clav.get_rotation_quaternion())
		set_q.call("upperarm" + S, (clav.inverse() * ar).get_rotation_quaternion())
		set_q.call("forearm" + S, (r["elbow_" + nm] as Basis).get_rotation_quaternion())
		set_q.call("hand" + S, Quaternion.from_euler(Vector3(0, g * (.10 - .30 * up), g * .12 * sin(PI * beat))))
		var c := lerpf(.55, .05, smoothstep(-.35, .30, hy))                    # low hands half closed, high hands spread
		for f in ["index", "middle", "pinky"]:
			for j in 3: set_q.call("%s_%d%s" % [f, j + 1, S], Quaternion(Vector3.UP, -g * c * [.8, 1.0, .9][j]))
		for j in 2: set_q.call("thumb_%d%s" % [j + 1, S], Quaternion(Vector3.UP, -g * c * .5))
		# legs: the solver's limb frame has -Y down the bone, his bones are axis-aligned with splayed legs
		var rt := Moves._frame(Vector3(g * THIGH.x, THIGH.y, THIGH.z), Vector3(0, 0, 1)); var rs := Moves._frame(Vector3(g * SHIN.x, SHIN.y, SHIN.z), Vector3(0, 0, 1))
		var gt: Basis = (r["leg_" + nm] as Basis) * rt.inverse()
		var gs: Basis = (r["leg_" + nm] as Basis) * (r["knee_" + nm] as Basis) * rs.inverse()
		var gf: Basis = (r["leg_" + nm] as Basis) * (r["knee_" + nm] as Basis) * (r["ankle_" + nm] as Basis) * Basis(Vector3.UP, -g * .26)
		set_q.call("thigh" + S, (bp.inverse() * gt).get_rotation_quaternion())
		set_q.call("shin" + S, (gt.inverse() * gs).get_rotation_quaternion())
		set_q.call("foot" + S, (gs.inverse() * gf).get_rotation_quaternion())
	_loose(dd, r, bt, beat)
	_face(dd, beat, float(dd["song_t"]))
	dd["song_t"] = -1.0

# what hangs on him follows a point that chases the body on a spring (reset when the clock jumps)
static func _loose(dd: Dictionary, r: Dictionary, bt: Basis, beat: float) -> void:
	var sk: Skeleton3D = dd["sk"]; var bi: Dictionary = dd["bi"]; var bp: Basis = r["pelvis"]; var P: Vector3 = r["p"]
	var bh := bt * (r["head"] as Basis)
	var at := {"hips": P + bp * Vector3(0, -.35, 0), "chest": P + bp * Vector3(0, .13, 0) + bt * Vector3(0, .10, 0), "head": P + bp * Vector3(0, .13, 0) + bt * Vector3(0, .45, 0) + bh * Vector3(0, .45, 0)}
	var dt := (beat - float(dd["lag_b"])) * BEAT_S
	var lag: Dictionary = dd["lag"]
	var fresh := dt < 0.0 or dt > .25 or lag.is_empty()
	dd["lag_b"] = beat
	var off := {}
	for n in LAG:
		if fresh: lag[n] = [at[n], Vector3.ZERO]
		var x: Vector3 = lag[n][0]; var v: Vector3 = lag[n][1]
		var steps := clampi(ceili(dt / .008), 0, 32)
		for s in steps:
			v += ((at[n] - x) * 210.0 - v * 15.0) * (dt / steps); x += v * (dt / steps)
		lag[n] = [x, v]
		off[n] = (x - (at[n] as Vector3)).limit_length(.12)
	var dc: Vector3 = bt.inverse() * (off["chest"] as Vector3); var dh: Vector3 = bh.inverse() * (off["head"] as Vector3); var dp: Vector3 = bp.inverse() * (off["hips"] as Vector3)
	var hang := func(n: String, d: Vector3, kx: float) -> void: sk.set_bone_pose_rotation(int(bi[n]), Quaternion.from_euler(Vector3(-d.z, 0, d.x) * kx))
	var flare := clampf(dc.y * 3.2, -.02, .34)
	for S in ["_L", "_R"]:
		var g := 1.0 if S == "_L" else -1.0
		sk.set_bone_pose_rotation(int(bi["vest" + S]), Quaternion.from_euler(Vector3(clampf(-dc.z * 2.4, -.30, .06) - flare * .3, 0, clampf(dc.x * 2.4 * g, -.03, .30) * g + g * flare)))
		var w := clampf(dh.y * 3.0, -.28, .28)
		sk.set_bone_pose_rotation(int(bi["stache_2" + S]), Quaternion.from_euler(Vector3(0, clampf(dh.z * 2.0, -.2, .2) * -g, g * w)))
		sk.set_bone_pose_rotation(int(bi["stache_3" + S]), Quaternion.from_euler(Vector3(0, 0, g * w * 1.3)))
	sk.set_bone_pose_rotation(int(bi["vest_B"]), Quaternion.from_euler(Vector3(clampf(-dc.z * 2.4, -.04, .30) + flare, 0, 0)))
	hang.call("tail", dp, 1.5); hang.call("holster", dp, 2.2); hang.call("bow", dc, 1.6)
	sk.set_bone_pose_rotation(int(bi["hat"]), Quaternion.from_euler(Vector3(clampf(dh.z, -.08, .08), 0, clampf(-dh.x, -.08, .08)) * 1.1))
	sk.set_bone_pose_position(int(bi["hat"]), sk.get_bone_rest(int(bi["hat"])).origin + Vector3(0, clampf(dh.y * .35, -.004, .03), 0))

static func _blink(t: float) -> float:
	var c := floorf(t / 2.9)
	var u := (t - c * 2.9 - .4 - 1.7 * _hash(c)) / .19
	return smoothstep(0.0, .35, u) * (1.0 - smoothstep(.5, 1.0, u)) if u > 0.0 and u < 1.0 else 0.0

static func _face(dd: Dictionary, beat: float, song_t: float) -> void:
	var sk: Skeleton3D = dd["sk"]; var bi: Dictionary = dd["bi"]
	var op := 0.0; var ooh := 0.0                                            # GO! GO! GO!: [start, end, viseme (0 IH, 1 OH, 2 OO), weight]
	if song_t >= 0.0:
		for e in dd["lips"]:
			if float(e[0]) > song_t + .07: break
			if float(e[1]) < song_t - .08: continue
			var w := smoothstep(float(e[0]) - .065, float(e[0]) + .02, song_t) * (1.0 - smoothstep(float(e[1]) - .02, float(e[1]) + .07, song_t)) * float(e[3])
			op = maxf(op, w * [.35, 1.0, .45][int(e[2])]); ooh = maxf(ooh, w * [0.0, .45, 1.0][int(e[2])])
	var hit := exp(-fposmod(beat, 2.0) * 2.2)                                # brows and grin pop on the odd beats
	sk.set_bone_pose_rotation(int(bi["jaw"]), Quaternion(Vector3.RIGHT, deg_to_rad(4.0 * hit + 19.0 * op)))
	var bl := _blink(beat * BEAT_S)
	var n := floorf(beat / 1.6)
	var want := Vector3((_hash(n) - .5) * .30, (_hash(n + 40.0) - .5) * .14, 1.0).normalized()
	if sk.is_inside_tree():
		var cam := sk.get_viewport().get_camera_3d()
		if cam != null and _hash(n + 80.0) > .25:
			var e0 := sk.get_bone_rest(int(bi["eye_L"])).origin * Vector3(0, 1, 1)
			var to := (sk.global_transform * sk.get_bone_global_pose(int(bi["head"]))).affine_inverse() * cam.global_position - e0
			if to.length() > .05 and Vector3(0, 0, 1).angle_to(to) < 1.2:
				to = to.normalized(); want = Vector3(0, 0, 1).slerp(to, minf(1.0, .50 / maxf(.01, Vector3(0, 0, 1).angle_to(to)))).normalized()
	var eq := Quaternion(Vector3(0, 0, 1), want)
	for S in ["_L", "_R"]:
		sk.set_bone_pose_rotation(int(bi["eye" + S]), eq)
		sk.set_bone_pose_rotation(int(bi["lidU" + S]), Quaternion(Vector3.RIGHT, deg_to_rad(lerpf(-12.0 * hit - 14.0 * op - want.y * 18.0, 62.0, bl))))
		sk.set_bone_pose_rotation(int(bi["lidL" + S]), Quaternion(Vector3.RIGHT, deg_to_rad(-20.0 * bl)))
	var v := {"mouthSmileLeft": .62 * (1.0 - .8 * ooh), "mouthSmileRight": .62 * (1.0 - .8 * ooh), "cheekSquintLeft": .3, "cheekSquintRight": .3, "browInnerUp": .15 + .35 * hit,
		"browOuterUpLeft": .7 * hit + .5 * op, "browOuterUpRight": .35 * hit + .5 * op, "mouthFunnel": .55 * ooh, "mouthPucker": .5 * ooh}
	for fa in dd["faces"]:
		var mi: MeshInstance3D = fa[0]; var ix: Dictionary = fa[1]
		for nm in v:
			if ix.has(nm): mi.set_blend_shape_value(int(ix[nm]), float(v[nm]))
