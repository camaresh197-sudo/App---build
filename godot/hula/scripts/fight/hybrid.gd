extends RefCounted
# The layered rig of fighters made by tools/quickrig (user, 2026-12-30: "go up to 88 bones", "the same hybrid bone rig
# the hero uses"): on top of the bones the fight poses, twist bones along each limb, half-way bones at each joint, a
# soft belly, brows, lids and a lip, and a hat and hair that trail him. tools/quickrig/bones.py places and weights
# them. rig_glb.gd calls drive() when its HYBRID is set; a bone that is missing is skipped.

static func _half(a: Basis, b: Basis, k: float) -> Basis:
	return Basis(a.get_rotation_quaternion().slerp(b.get_rotation_quaternion(), k))

static func _put(r, Q: Dictionary, name: String, v) -> void:
	if r.ix.has(name): Q[name] = v

static func drive(r, Q: Dictionary, off: Dictionary, dt: float, vel: Vector3) -> void:
	var pel: Basis = Q[r.NM.pelvis]; var chest: Basis = Q[r.NM.sp3]; var head: Basis = Q[r.NM.head]
	for sd in ["l", "r"]:
		var S: String = "L" if sd == "l" else "R"
		var ua: int = r._b("upperarm_" + sd); var la: int = r._b("lowerarm_" + sd); var ha: int = r._b("hand_" + sd)
		var th: int = r._b("thigh_" + sd); var cf: int = r._b("calf_" + sd); var ft: int = r._b("foot_" + sd)
		var clav: Basis = Q[r.NM["clav_" + sd]]; var upper: Basis = Q[r.NM["upperarm_" + sd]]; var lower: Basis = Q[r.NM["lowerarm_" + sd]]
		var hand: Basis = Q[r.NM["hand_" + sd]]; var thigh: Basis = Q[r.NM["thigh_" + sd]]; var calf: Basis = Q[r.NM["calf_" + sd]]
		_put(r, Q, "shoulder_mus." + S, _half(clav, upper, 0.5))
		_put(r, Q, "chest_mus." + S, _half(chest, upper, 0.3))
		_put(r, Q, "elbow_mus." + S, _half(upper, lower, 0.5))
		_put(r, Q, "wrist_mus." + S, _half(lower, hand, 0.5))
		_put(r, Q, "hip_mus." + S, _half(pel, thigh, 0.5))
		_put(r, Q, "knee_mus." + S, _half(thigh, calf, 0.5))
		# near the shoulder and the hip the skin only takes half of the limb's own twist
		for q in [["upperarm_twist." + S, clav, upper, r.H[la] - r.H[ua]], ["thigh_twist." + S, pel, thigh, r.H[cf] - r.H[th]]]:
			if not r.ix.has(q[0]): continue
			var tw: Basis = r._twist_only(Basis.IDENTITY, (q[1] as Basis).inverse() * (q[2] as Basis), (q[3] as Vector3).normalized())
			Q[q[0]] = (q[2] as Basis) * _half(Basis.IDENTITY, tw, 0.5).inverse()
		# near the wrist and the ankle it takes half of the hand's and the foot's
		_put(r, Q, "shin_twist." + S, r._twist_only(calf, _half(calf, Q[r.NM["foot_" + sd]], 0.5), (r.H[ft] - r.H[cf]).normalized()))
		if r.ix.has("forearm_twist." + S) and r.NM["ftwist_" + sd] != "forearm_twist." + S:
			Q["forearm_twist." + S] = r._twist_only(lower, _half(lower, hand, 0.5), (r.H[ha] - r.H[la]).normalized())
	_put(r, Q, "neck_up", _half(Q[r.NM.neck], head, 0.5))
	if r.ix.has("lip.low"):
		Q["lip.low"] = _half(head, Q.get(r.NM.jaw, head), 0.7)

	# face: the brows and lids move with what he is feeling, and he blinks
	var h: Dictionary = r._hy
	if h.is_empty(): h.merge({"t": randf() * 3.0, "brow": 0.0, "lid": 0.0, "hat": [Vector2.ZERO, Vector2.ZERO], "hair": [Vector2.ZERO, Vector2.ZERO], "belly": [Vector2.ZERO, Vector2.ZERO]})
	var m: Dictionary = r.shapes
	var brow := 0.007 * float(m.get("browOuterUpLeft", 0.0)) - 0.005 * float(m.get("browDownLeft", 0.0))
	var lid := maxf(float(m.get("eyeSquintLeft", 0.0)) * 0.7, float(m.get("blink_L", 0.0)))
	h.t += dt
	if fposmod(h.t, 3.4) < 0.12: lid = 1.0
	h.brow = lerpf(h.brow, brow, 1.0 - exp(-dt * 14.0)); h.lid = lerpf(h.lid, lid, 1.0 - exp(-dt * 30.0))
	for S in ["L", "R"]:
		if r.ix.has("brow." + S): off["brow." + S] = Vector3(0, h.brow, 0)
		if r.ix.has("lid_up." + S): off["lid_up." + S] = Vector3(0, -0.007 * h.lid, 0.001 * h.lid)      # a squint: painted eyes turn ragged if it goes further
		if r.ix.has("lid_low." + S): off["lid_low." + S] = Vector3(0, 0.0025 * h.lid, 0)

	# hat, hair and belly trail him on springs
	var st := clampf(dt, 0.001, 0.05) / 3.0
	var v := (pel.inverse() * vel).limit_length(12.0)
	var tg := {"hat": Vector2(clampf(v.z * 0.012 - v.y * 0.006, -0.09, 0.09), clampf(v.x * 0.01, -0.07, 0.07)),
		"hair": Vector2(clampf(v.z * 0.04 - v.y * 0.025, -0.12, 0.35), clampf(-v.x * 0.03, -0.2, 0.2)),
		"belly": Vector2(clampf(-v.y * 0.006, -0.03, 0.03), clampf(-v.x * 0.004, -0.02, 0.02))}
	var stiff := {"hat": [260.0, 16.0], "hair": [150.0, 10.0], "belly": [320.0, 9.0]}
	for key in tg:
		var x: Vector2 = h[key][0]; var y: Vector2 = h[key][1]
		for _i in 3: y += ((tg[key] - x) * stiff[key][0] - y * stiff[key][1]) * st; x += y * st
		h[key] = [x, y]
	var hat: Vector2 = h.hat[0]; var hair: Vector2 = h.hair[0]; var belly: Vector2 = h.belly[0]
	_put(r, Q, "hat", head * Basis(Vector3.RIGHT, hat.x) * Basis(Vector3(0, 0, 1), hat.y))
	for S in ["L", "R"]:
		_put(r, Q, "hair." + S, head * Basis(Vector3.RIGHT, hair.x) * Basis(Vector3(0, 0, 1), hair.y))
	if r.ix.has("belly_mus"): off["belly_mus"] = Vector3(belly.y, belly.x, 0)
