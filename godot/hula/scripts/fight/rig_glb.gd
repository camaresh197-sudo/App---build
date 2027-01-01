extends Node3D
# Drives a GLB skeleton (Patrick, Jeff, Trashy Mama) from the fight's shared poses (anim.gd). Same idea as rig_jake.gd:
# the poses are 43 numbers in the fighter's own frame, mapped onto whatever bones the model has by role name.
const A = preload("res://scripts/fight/anim.gd")
const Grips = preload("res://scripts/fight/grips.gd")
const Hybrid = preload("res://scripts/fight/hybrid.gd")
var who := ""
var MODEL := ""
var SCHEME := "dot"         # "dot": Jeff / "pat": Patrick / "mama": Trashy Mama
var MID := 1.0
var K := 1.0                # pose metres -> this model's legs
var HAS_BELLY := false
var SWAY: Array = []        # loose bones that lag behind him: bone names
var HIDE: Array = []        # mesh names put away (stain, drool)
var model: Node3D
var ap: AnimationPlayer
var sk: Skeleton3D
var tilt: Node3D
var head: MeshInstance3D
var pts := {}
var solid: Array = []
var grip := {}
var props := {}
var hold := {}
var par := PackedInt32Array()
var CLEAR := false          # tool-rigged fighters: keep the hands out of his own chest
var HYBRID := false         # tool-rigged fighters: the layered rig's helper bones (hybrid.gd)
var _hy := {}
var gait := 0.0            # tool-rigged fighters: 1 = walking or running, set by fighter.gd; the hero's stride is copied joint for joint
var _torso: Array = []      # [bottom, top, half width, middle z, to the front, to the back], at rest
static var _torsos := {}
var H := PackedVector3Array()
var RB: Array = []
var G: Array = []
var ix := {}
var NM := {}
var bk := {}
var heads: Array = []       # [MeshInstance3D, {shape: index}]
var shapes := {}
var _sh := {}
var jaw := 0.0
var fat := 0.0
var belly_flat := 0.0       # 1 = baby born: the bump goes down (Trashy Mama); 0 = pregnant
var _flat := 0.0
var _sw := {}
var _bv := 0.0
var _bp := 0.0
var _lv := Vector3.ZERO

func build(_level = null) -> void:
	tilt = Node3D.new(); tilt.position.y = MID; add_child(tilt)
	model = (load(MODEL) as PackedScene).instantiate(); model.position.y = -MID; tilt.add_child(model)
	ap = _find(model, "AnimationPlayer") as AnimationPlayer
	if ap: ap.active = false
	sk = _find(model, "Skeleton3D") as Skeleton3D
	_names()
	for i in sk.get_bone_count():
		var g := sk.get_bone_global_rest(i); ix[sk.get_bone_name(i)] = i; par.append(sk.get_bone_parent(i)); H.append(g.origin); RB.append(g.basis.orthonormalized()); G.append(g)
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh:
			var map := {}
			for i in mi.mesh.get_blend_shape_count(): map[String(mi.mesh.get_blend_shape_name(i))] = i
			if map.size() > 0:
				heads.append([mi, map])
				if (map.has("jawOpen") or map.has("v_AA")) and head == null: head = mi
		for h in HIDE:
			if String(mi.name).begins_with(h): mi.visible = false
	for sd in ["l", "r"]:
		var hi: int = _b("hand_" + sd); var ii: int = _b("index_" + sd + "_1"); var pi: int = _b("pinky_" + sd + "_1")
		var up := (H[ii] - H[hi]).cross(H[pi] - H[hi]).normalized()
		bk[sd] = up if up.y > 0.0 else -up
	if CLEAR: _torso = _measure()
	for b in SWAY:
		if ix.has(b): _sw[b] = [Vector2.ZERO, Vector2.ZERO]

func _b(k: String) -> int: return ix.get(NM.get(k, ""), -1)
func _ok(k: String) -> bool: return ix.has(NM.get(k, ""))

func _names() -> void:
	for sd in ["l", "r"]:
		var S: String = "L" if sd == "l" else "R"
		if SCHEME == "mama":
			NM["thigh_" + sd] = "thigh_" + sd; NM["calf_" + sd] = "calf_" + sd; NM["foot_" + sd] = "foot_" + sd; NM["ball_" + sd] = "foot_" + sd
			NM["clav_" + sd] = "clavicle_" + sd; NM["upperarm_" + sd] = "upperarm_" + sd; NM["lowerarm_" + sd] = "lowerarm_" + sd; NM["hand_" + sd] = "hand_" + sd
			NM["ftwist_" + sd] = ""; NM["eye_" + sd] = "eye_" + sd
			for fn in ["thumb", "index", "middle", "ring", "pinky"]:
				for j in 3: NM["%s_%s_%d" % [fn, sd, j + 1]] = "%s_%02d_%s" % [fn, j + 1, sd]
		else:
			NM["thigh_" + sd] = "thigh." + S; NM["calf_" + sd] = "shin." + S; NM["foot_" + sd] = "foot." + S; NM["ball_" + sd] = "toe." + S
			NM["clav_" + sd] = "shoulder." + S; NM["upperarm_" + sd] = "upperarm." + S; NM["lowerarm_" + sd] = "forearm." + S; NM["hand_" + sd] = "hand." + S
			NM["ftwist_" + sd] = "forearm_twist." + S; NM["eye_" + sd] = "eye." + S
			for fn in ["thumb", "index", "middle", "ring", "pinky"]:
				for j in 3: NM["%s_%s_%d" % [fn, sd, j + 1]] = ("%s_%d." % [fn, j + 1]) % [] if false else (("%s_%d.%s" % [fn, j + 1, S]) if SCHEME == "pat" else ("%s.%d.%s" % [fn, j + 1, S]))
	if SCHEME == "mama":
		NM["pelvis"] = "pelvis"; NM["sp1"] = "spine_01"; NM["sp2"] = "spine_02"; NM["sp3"] = "spine_03"; NM["neck"] = "neck_01"; NM["head"] = "head"; NM["jaw"] = ""; NM["belly"] = "belly"
	else:
		NM["pelvis"] = "hips"; NM["sp1"] = "spine"; NM["sp2"] = "chest"; NM["sp3"] = "chest_up"; NM["neck"] = "neck"; NM["head"] = "head"; NM["jaw"] = "jaw"; NM["belly"] = "belly"

func _find(n: Node, c: String) -> Node:
	if n.is_class(c): return n
	for k in n.get_children():
		var r := _find(k, c)
		if r: return r
	return null

static func fr(x: Vector3, y: Vector3) -> Basis:      # x along x, y as near as it can be
	x = x.normalized(); y = (y - x * y.dot(x)).normalized()
	return Basis(x, y, x.cross(y))

func apply(a: PackedFloat32Array, dt: float, vel := Vector3.ZERO) -> void:
	tilt.basis = Basis.from_euler(Vector3(a[15], a[16], a[17]), EULER_ORDER_YXZ)
	var sy := clampf(a[41], 0.6, 1.5); tilt.scale = Vector3(1.0 / sqrt(sy), sy, 1.0 / sqrt(sy)); tilt.position.y = MID * sy + a[42]
	var Q := {}      # bone -> turn away from rest (skeleton space); the others ride their parent
	var S := {}      # bone -> scale
	var off := {}
	var pb := A.eul(a, 3); Q[NM.pelvis] = pb; off[NM.pelvis] = A.v3(a, 0) * K
	var stride := _stride(a, pb, off) if gait > 0.0 else []
	var sp := A.eul(a, 6, 0.5); Q[NM.sp1] = pb * sp; Q[NM.sp2] = pb * sp * sp; var cb := pb * sp * sp * A.eul(a, 9); Q[NM.sp3] = cb
	var want := A.eul(a, 12); var rel := want.get_rotation_quaternion().slerp((cb.inverse() * want).get_rotation_quaternion(), clampf(a[40], 0.0, 1.0))
	var ang := rel.get_angle(); if ang > PI: ang -= TAU
	if absf(ang) > 1.3: rel = Quaternion(rel.get_axis(), clampf(ang, -1.3, 1.3))
	Q[NM.neck] = cb * Basis(Quaternion.IDENTITY.slerp(rel, 0.4)); Q[NM.head] = cb * Basis(rel)
	if NM.jaw != "" and ix.has(NM.jaw): Q[NM.jaw] = (Q[NM.head] as Basis) * Basis(Vector3.RIGHT, jaw)
	_solve(Q, off, S)
	for q in [[1.0, "l", 18, 24, 0], [-1.0, "r", 21, 27, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[4]
		var th: int = _b("thigh_" + sd); var cf: int = _b("calf_" + sd); var ft: int = _b("foot_" + sd)
		var lf := A.v3(a, q[3]) * K; var tgt := Vector3(H[ft].x + s * (lf.x + 0.03), H[ft].y + lf.y, H[ft].z + lf.z)
		var yw: float = (a[38 + o] + 0.18) * s; var pole := Vector3(sin(yw) + s * 0.14, 0.0, cos(yw))
		var hp: Vector3 = (G[th] as Transform3D).origin
		var r := A.reach(hp, tgt, H[cf].distance_to(H[th]), H[ft].distance_to(H[cf]), pole); var u := (tgt - hp).normalized(); var pl := (pole - u * pole.dot(u)).normalized()
		if gait > 0.0: r[2] = (r[2] as Vector3).slerp(stride[o][0], gait); r[3] = (r[3] as Vector3).slerp(stride[o][1], gait); pl = pl.slerp(stride[o][2], gait)
		var b0 := Vector3(s * 0.10, 0, 1)
		Q[NM["thigh_" + sd]] = fr(r[2], pl) * fr(H[cf] - H[th], b0).transposed(); Q[NM["calf_" + sd]] = fr(r[3], pl) * fr(H[ft] - H[cf], b0).transposed()
		Q[NM["foot_" + sd]] = Basis(Vector3.UP, yw - 0.18 * s) * Basis(Vector3.RIGHT, a[36 + o])
		if NM["ball_" + sd] != NM["foot_" + sd]: Q[NM["ball_" + sd]] = (Q[NM["foot_" + sd]] as Basis) * Basis(Vector3.RIGHT, -clampf(a[36 + o], 0.0, 0.8) * 0.8 if lf.y < 0.14 else 0.1)
		var hv := A.v3(a, q[2]); hv.x *= s
		Q[NM["clav_" + sd]] = cb * Basis(Vector3(0, 0, 1), s * clampf(hv.y * 0.30 + 0.05, -0.04, 0.4)) * Basis(Vector3.UP, -s * clampf(hv.z * 0.2, -0.2, 0.22))
	_solve(Q, off, S)
	for q in [[1.0, "l", 18, 0], [-1.0, "r", 21, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[3]
		var hv := A.v3(a, q[2]); var guard := 0.0
		if CLEAR:      # a borrowed guard folds flat across a thick chest: elbows to the ribs, fists up, instead
			guard = clampf((0.30 - hv.distance_to(Vector3(-.02, .02, .58) if o == 0 else Vector3(-.08, -.02, .46))) / 0.18, 0.0, 1.0) * (1.0 - gait)
			hv += Vector3(0, .08, -.04) * guard
		hv.x *= s
		var ua: int = _b("upperarm_" + sd); var la: int = _b("lowerarm_" + sd); var ha: int = _b("hand_" + sd)
		var d0 := H[la] - H[ua]; var d1 := H[ha] - H[la]; var l1 := d0.length(); var l2 := d1.length(); var h0: Vector3 = (G[ua] as Transform3D).origin
		if grip.has(q[2]): hv = hv.lerp((sk.global_transform.affine_inverse() * (grip[q[2]][0] as Vector3) - h0) / (l1 + l2), grip[q[2]][1])
		var ep := A.elbow(a[30 + o] - 0.6 * guard, s); var r: Array = A.reach(h0, h0 + hv * (l1 + l2), l1, l2, ep)
		if gait > 0.0:      # both halves of the hero's arm are the same length: bend this one as his bends, not to where his hand is
			var hr: Array = A.reach(Vector3.ZERO, A.v3(a, q[2]) * Vector3(s, 1, 1) * .6, .3, .3, A.elbow(a[30 + o], s))
			for i in [2, 3, 4]: r[i] = (r[i] as Vector3).slerp(hr[i], gait)
			r[0] = h0 + (r[2] as Vector3) * l1; r[1] = (r[0] as Vector3) + (r[3] as Vector3) * l2
		if not _torso.is_empty() and gait < 1.0:      # a thick shirt and short arms: the hand stays outside it
			var cs: int = _b("sp2"); var D: Basis = (G[cs] as Transform3D).basis.orthonormalized() * (RB[cs] as Basis).inverse()
			var o0: Vector3 = (G[cs] as Transform3D).origin; var hl: float = H[_b("middle_" + sd + "_1")].distance_to(H[ha])
			var front := A.v3(a, q[2]).z >= 0.0
			for it in 6:
				var dz := 0.0
				for p: Vector3 in [r[1], r[1] + (r[3] as Vector3) * hl, r[1] + (r[3] as Vector3) * (hl + .06)]:
					var need := _inside(D.inverse() * (p - o0) + H[cs], front)
					if absf(need) > absf(dz): dz = need
				if absf(dz) < .004: break
				hv += D * Vector3(0, 0, dz) / (l1 + l2); r = A.reach(h0, h0 + hv * (l1 + l2), l1, l2, ep)
		if not solid.is_empty():      # the arm goes round the other one's body
			var g0 := sk.global_transform; var gb := g0.basis.inverse(); var len: float = (H[_b("middle_" + sd + "_1")] - H[ha]).length()
			for it in 6:
				var fd: Vector3 = r[3]
				if grip.has(q[2]): fd = Grips.wrist(fd, gb * (grip[q[2]][2] as Vector3), grip[q[2]][1]) * fd
				var w: Vector3 = r[1]; var e: Vector3 = r[0]; var tip: float = len + .09 * (1.0 - .6 * clampf(a[34 + o], 0.0, 1.0))
				var out := Grips.push(solid, [[g0 * w, .045], [g0 * w.lerp(e, .33), .05], [g0 * w.lerp(e, .66), .055], [g0 * (w + fd * len), .045], [g0 * (w + fd * tip), .035]])
				if out.length() < .003: break
				hv += gb * out / (l1 + l2); r = A.reach(h0, h0 + hv * (l1 + l2), l1, l2, ep)
		var hin: Vector3 = (r[4] as Vector3)      # the elbow's hinge; at rest it is the normal of his bent arm
		var hin0 := d0.cross(d1).normalized(); var flip := -1.0
		hin *= flip
		Q[NM["upperarm_" + sd]] = fr(r[2], hin) * fr(d0, hin0).transposed(); Q[NM["lowerarm_" + sd]] = fr(r[3], hin) * fr(d1, hin0).transposed()
		var d2 := H[_b("middle_" + sd + "_1")] - H[ha]; var back: Vector3 = bk[sd]
		var tw: float = a[32 + o] * PI * 0.5 * s
		var f: Vector3 = r[3]; var outw: Vector3 = -hin * s      # palm in, thumb up: the back of the hand looks outward, along the hinge
		var bh := outw.rotated(f, tw)
		if grip.has(q[2]): var wq: Quaternion = Grips.wrist(f, sk.global_transform.basis.inverse() * (grip[q[2]][2] as Vector3), grip[q[2]][1]); f = wq * f; bh = wq * bh
		var wb: float = deg_to_rad(a[43 + o]) if a.size() > 44 else 0.0      # wrist bend: + tips the hand back toward the back-of-hand side (palm pushes forward at 90)
		if wb != 0.0: f = f.rotated(f.cross(bh).normalized(), wb)
		var hb := fr(f, bh) * fr(d2, back).transposed()
		Q[NM["hand_" + sd]] = hb
		if _ok("ftwist_" + sd):
			var half := ((Q[NM["lowerarm_" + sd]] as Basis).get_rotation_quaternion()).slerp(hb.get_rotation_quaternion(), 0.5)
			Q[NM["ftwist_" + sd]] = Basis(_twist_only(Q[NM["lowerarm_" + sd]], Basis(half), d1.normalized()))
		var g: float = clampf(a[34 + o], 0.0, 1.0)
		for fn in ["thumb", "index", "middle", "ring", "pinky"]:
			var acc := hb; var gg := g
			for jn in 3:
				var key: String = "%s_%s_%d" % [fn, sd, jn + 1]
				var bi: int = _b(key)
				if bi < 0: continue
				var nx: Vector3
				if jn < 2: nx = H[_b("%s_%s_%d" % [fn, sd, jn + 2])] - H[bi]
				else: nx = H[bi] - H[_b("%s_%s_%d" % [fn, sd, jn])]
				var axs: Vector3
				if fn != "thumb": axs = nx.cross(-back)
				else: axs = nx.cross((H[_b("pinky_" + sd + "_1")] - H[_b("thumb_" + sd + "_1")]).normalized() - back * 0.8)
				acc = acc * Basis(axs.normalized(), deg_to_rad(([76, 88, 56] if fn != "thumb" else [16, 34, 46])[jn] * gg)); Q[NM[key]] = acc
	_sway(Q, off, S, dt, vel)
	if HYBRID: Hybrid.drive(self, Q, off, dt, vel)
	if HAS_BELLY and ix.has(NM.belly):
		var st := clampf(dt, 0.001, 0.05) / 3.0; var pel: Basis = Q[NM.pelvis]
		var acc2 := (vel - _lv) / maxf(dt, 0.004); _lv = vel
		for _i in 3: _bv += (-_bp * 420.0 - _bv * 9.0 - clampf(acc2.y, -90.0, 90.0) * 0.11) * st; _bp += _bv * st
		_bp = clampf(_bp, -0.16, 0.16)
		var f2 := fat
		_flat = lerpf(_flat, clampf(belly_flat, 0.0, 1.0), 1.0 - exp(-maxf(dt, 0.0) * 9.0)); var fl := _flat
		S[NM.belly] = Vector3((1.0 + 1.3 * f2 - _bp * 0.4) * (1.0 + 0.12 * fl), (1.0 + 1.45 * f2 + _bp * 0.5) * (1.0 - 0.46 * fl), (1.0 + 1.2 * f2 + _bp) * (1.0 - 0.56 * fl))
		off[NM.belly] = Vector3(0, -0.04 * f2 + _bp * 0.09 + 0.05 * fl, 0.17 * f2 - 0.085 * fl)
	_solve(Q, off, S)
	for i in par.size():
		var p := par[i]; var t: Transform3D = G[i] if p < 0 else (G[p] as Transform3D).affine_inverse() * (G[i] as Transform3D)
		sk.set_bone_pose(i, t)
	_face(dt); _points()

# how far to move a point (rest space) along z to get it out of his chest; 0 when it is clear
# the hero's legs in this pose: [thigh, shin, knee plane] for each side. The hips are put at the height that keeps the lower foot
# where his would be, so other leg lengths neither float nor sink
func _stride(a: PackedFloat32Array, pb: Basis, off: Dictionary) -> Array:
	var o := []; var lift := -INF; var pel: int = _b("pelvis"); var p0: Vector3 = H[pel] + (off[NM.pelvis] as Vector3)
	for q in [[1.0, "l", 24, 0], [-1.0, "r", 27, 1]]:
		var s: float = q[0]; var lf := A.v3(a, q[2]); var yw: float = a[38 + int(q[3])] * s; var pole := Vector3(sin(yw) + s * 0.12, 0.0, cos(yw))
		var hp := Vector3(a[0], 0.834 + a[1], a[2]) + pb * Vector3(0.1 * s, -0.04, 0); var tgt := Vector3(s * (0.125 + lf.x), 0.1 + lf.y, lf.z)
		var r := A.reach(hp, tgt, 0.36, 0.34, pole); var u := (tgt - hp).normalized()
		o.append([r[2], r[3], (pole - u * pole.dot(u)).normalized()])
		var th: int = _b("thigh_" + q[1]); var cf: int = _b("calf_" + q[1]); var ft: int = _b("foot_" + q[1])
		var foot: Vector3 = p0 + pb * (H[th] - H[pel]) + (r[2] as Vector3) * H[cf].distance_to(H[th]) + (r[3] as Vector3) * H[ft].distance_to(H[cf])
		lift = maxf(lift, H[ft].y + lf.y * K - foot.y)
	off[NM.pelvis] = (off[NM.pelvis] as Vector3) + Vector3(0, lift * gait, 0)
	return o

func _inside(u: Vector3, front: bool) -> float:
	if u.y < _torso[0] or u.y > _torso[1] or absf(u.x) >= _torso[2]: return 0.0
	var k := sqrt(1.0 - pow(u.x / _torso[2], 2.0))
	var zf: float = _torso[3] + _torso[4] * k + .03; var zb: float = _torso[3] - _torso[5] * k - .03
	if u.z >= zf or u.z <= zb: return 0.0
	return zf - u.z if front else zb - u.z

# the size of his chest and belly, read off the mesh once (the middle strip, so no arm counts)
func _measure() -> Array:
	if _torsos.has(MODEL): return _torsos[MODEL]
	var low: float = H[_b("sp1")].y; var high: float = H[_b("sp3")].y; var half: float = absf(H[_b("upperarm_l")].x) * 0.85
	var zs := PackedFloat32Array()
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null: continue
		for i in mi.mesh.get_surface_count():
			for v: Vector3 in mi.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]:
				if v.y > low and v.y < high and absf(v.x) < half * 0.5: zs.append(v.z)
	if zs.size() < 20: return []
	zs.sort()
	var zb: float = zs[int(zs.size() * 0.01)]; var zf: float = zs[int(zs.size() * 0.99)]; var zc := (zf + zb) * 0.5
	_torsos[MODEL] = [low - .05, H[_b("neck")].y, half, zc, zf - zc, zc - zb]
	return _torsos[MODEL]

func _twist_only(base: Basis, to: Basis, ax: Vector3) -> Basis:      # the part of the wrist's turn that is about the forearm
	var q := (base.inverse() * to).get_rotation_quaternion(); var p := ax * Vector3(q.x, q.y, q.z).dot(ax); var t := Quaternion(p.x, p.y, p.z, q.w)
	return base * Basis(t.normalized()) if t.length() > 0.001 else base

func _solve(Q: Dictionary, off: Dictionary, S: Dictionary) -> void:
	var D: Array = []; D.resize(par.size())
	for i in par.size():
		var n := sk.get_bone_name(i); var p := par[i]; var d: Basis; var x: Vector3
		if p < 0: d = Q.get(n, Basis.IDENTITY); x = H[i] + (off.get(n, Vector3.ZERO) as Vector3)
		else: d = Q[n] if Q.has(n) else D[p]; x = (G[p] as Transform3D).origin + (D[p] as Basis) * (H[i] - H[p] + (off.get(n, Vector3.ZERO) as Vector3))
		D[i] = d
		var b: Basis = d * (RB[i] as Basis)
		if S.has(n): b = b.scaled_local(S[n] if S[n] is Vector3 else Vector3.ONE * float(S[n]))
		G[i] = Transform3D(b, x)

# loose hair, tails and capes lag behind him
func _sway(Q: Dictionary, _off: Dictionary, _S: Dictionary, dt: float, vel: Vector3) -> void:
	if _sw.is_empty(): return
	var st := clampf(dt, 0.001, 0.05) / 3.0; var pel: Basis = Q[NM.pelvis]
	var v := (pel.inverse() * vel).limit_length(13.0)
	for b in _sw:
		var bn := String(b)
		var up: bool = bn.begins_with("mohawk") or bn.begins_with("mullet") or bn.begins_with("fringe") or bn.begins_with("plume") or bn.begins_with("ponytail")
		var k := 1.0 if bn.ends_with("_1") or bn.ends_with(".1") or bn.ends_with(".0") or bn.ends_with("_2") or bn.ends_with(".2") else 0.75
		var tg := Vector2(clampf(v.z * 0.085, -0.25, 1.15) * k, clampf(-v.x * 0.05, -0.4, 0.4)) + Vector2(clampf(-v.y * 0.055, -0.2, 0.9), 0.0) * k
		if up: tg = Vector2(-v.z * 0.03 - v.y * 0.02, 0.0)
		var q: Array = _sw[bn]; var x: Vector2 = q[0]; var y: Vector2 = q[1]
		for _i in 3: y += ((tg - x) * (170.0 if not up else 300.0) - y * 11.0) * st; x += y * st
		q[0] = x; q[1] = y
		var pr := sk.get_bone_name(par[ix[bn]]); var base: Basis = Q.get(pr, pel)
		Q[bn] = base * Basis(Vector3.RIGHT, x.x) * Basis(Vector3(0, 0, 1), x.y)

func _face(dt: float) -> void:
	for n in shapes:
		if not _sh.has(n): _sh[n] = 0.0
	for n in _sh:
		_sh[n] = lerpf(_sh[n], float(shapes.get(n, 0.0)), 1.0 - exp(-dt * 16.0))
		if absf(_sh[n]) < 0.001: continue
		for q in heads:
			var map: Dictionary = q[1]
			if map.has(n): (q[0] as MeshInstance3D).set_blend_shape_value(map[n], _sh[n])

const FACES := {
	"calm": {}, "grin": {"mouthSmileLeft": 0.7, "mouthSmileRight": 0.7, "smile": 0.6},
	"happy": {"mouthSmileLeft": 0.9, "mouthSmileRight": 0.9, "cheekSquintLeft": 0.4, "cheekSquintRight": 0.4, "grin": 0.8},
	"angry": {"browDownLeft": 0.8, "browDownRight": 0.8, "noseSneerLeft": 0.3, "noseSneerRight": 0.3, "angry": 0.8, "sass_brow": 0.4},
	"yell": {"browDownLeft": 0.8, "browDownRight": 0.8, "jawOpen": 0.8, "v_AA": 0.8, "angry": 0.7, "wide": 0.4},
	"hurt": {"eyeSquintLeft": 0.8, "eyeSquintRight": 0.8, "jawOpen": 0.4, "browDownLeft": 0.4, "browDownRight": 0.4, "v_AA": 0.5, "pout": 0.5},
	"pain": {"eyeSquintLeft": 1.0, "eyeSquintRight": 1.0, "cheekSquintLeft": 0.5, "cheekSquintRight": 0.5, "browDownLeft": 0.6, "browDownRight": 0.6, "jawOpen": 0.55, "v_AA": 0.85, "v_OH": 0.35, "pout": 0.35, "angry": 0.85, "blink_L": 1.0, "blink_R": 1.0},
	"shock": {"eyeWideLeft": 0.9, "eyeWideRight": 0.9, "browOuterUpLeft": 0.8, "browOuterUpRight": 0.8, "jawOpen": 0.5, "wide": 0.8, "v_OH": 0.5},
	"sad": {"mouthFrownLeft": 0.7, "mouthFrownRight": 0.7, "browInnerUp": 0.5, "pout": 0.6}, "laugh": {"mouthSmileLeft": 0.8, "mouthSmileRight": 0.8, "jawOpen": 0.5, "grin": 0.8, "v_AA": 0.4}
}
func face(n: String) -> void:
	var m: Dictionary = FACES.get(n, {})
	if n in ["disgust", "battle_cry", "triumph", "sorrow", "determined"]:
		m = {"disgust": FACES.hurt, "battle_cry": FACES.yell, "triumph": FACES.happy, "sorrow": FACES.sad, "determined": FACES.angry}[n]
	shapes = m; jaw = 0.32 if n in ["yell", "battle_cry", "laugh"] else (0.24 if n in ["shock", "hurt", "pain"] else 0.0)
func screen(_n: String, _on := 1.0) -> void: pass
func gape(_k: float) -> void: pass
func react(_n: String, _s: float) -> void: pass
func outfit(_skin := 0) -> void: pass
const SHADOW := []        # in a crowd nothing of his throws a shadow (light mesh pass)

# per-frame look of this fighter: belly swell, face from what he is doing (level calls this for every rig)
func dress(me, L, dt: float) -> void:
	if HAS_BELLY:
		var bl: Array = me.mv.get("belly", []) if me.st == "attack" else []
		fat = move_toward(fat, .42 if bl and me.cf >= bl[0] and me.cf <= bl[1] else 0.0, dt * 6.0)
	if L.cut.on: return
	# Trashy Mama while she gives birth: eyes shut and mouth wide in pain as she pushes, shock as it comes out,
	# then a pleased grin (gasps between the pushes: eyes pop open while she catches her breath)
	# Trashy Mama side-B: sobbing face until she takes the cone, then a full yell as she blasts them back
	if me.st == "attack" and me.move == "sspec":
		if me.did.has("yelling"):
			face("yell"); return
		if me.clip == "sspec":
			face("sad"); shapes = shapes.duplicate(); shapes["blink_L"] = .55; shapes["blink_R"] = .55; shapes["eyeSquintLeft"] = .35; shapes["eyeSquintRight"] = .35; return
	if me.st == "gift":
		face("happy"); return
	if me.st == "attack" and me.mv.has("wink") and me.cf >= float(me.mv.wink[0]) and me.cf <= float(me.mv.wink[1]):
		face("grin"); shapes = shapes.duplicate(); shapes["blink_L"] = 1.0; shapes["eyeBlinkLeft"] = 1.0; return
	if me.st == "attack" and me.mv.has("baby"):
		var cf: float = me.cf
		if cf < 24.0: face("shock" if ((cf >= 11.0 and cf < 14.0) or (cf >= 18.5 and cf < 21.3)) else "pain")
		elif cf < 44.0: face("shock")
		else: face("grin")
		return
	var want := "angry"
	if me.st in ["hurt", "tumble", "down", "stun", "held"]: want = "pain"
	elif me.st in ["power", "charge"] or (me.st == "attack" and me.mv.get("smash", false)): want = "yell"
	elif me.C.get(me.clip) is Dictionary and me.C[me.clip].has("chain"): want = "laugh"      # squealing through the slap fight
	elif me.st == "taunt" or me.clip == "win": want = "happy"
	elif me.st == "float" or me.clip == "lose": want = "sad"
	face(want)
	# idle blink: eyes shut for a beat every few seconds while he is just moving around
	if want == "angry" and me.st in ["idle", "walk", "run", "dash", "air", "crouch", "guard"] and fmod(L.clock, 3.3) < 0.13:
		shapes = shapes.duplicate(); shapes["blink_L"] = 1.0; shapes["blink_R"] = 1.0

func _points() -> void:
	var T := sk.global_transform
	for q in [["LH", "middle_" + "l" + "_1"], ["RH", "middle_" + "r" + "_1"], ["LF", "ball_l"], ["RF", "ball_r"], ["LK", "calf_l"], ["RK", "calf_r"], ["LE", "lowerarm_l"], ["RE", "lowerarm_r"], ["HD", "head"], ["CH", "sp3"], ["PE", "pelvis"]]:
		pts[q[0]] = T * (G[_b(q[1])] as Transform3D).origin
	pts["HD"] += T.basis * Vector3(0, 0.09, 0.03); pts["CH"] += T.basis * Vector3(0, 0.15, 0.05)
	pts["MO"] = pts["HD"] + T.basis * Vector3(0, -0.05, 0.12)      # where it comes up from (puke.gd)
	if HAS_BELLY and ix.has(NM.belly): pts["BE"] = T * (G[ix[NM.belly]] as Transform3D).origin
	else: pts["BE"] = pts["PE"]
	var fwd: Vector3 = T.basis.z.normalized()
	for s in ["L", "R"]:
		var hkey: String = "LH" if s == "L" else "RH"
		pts["Gun" + s] = (pts[hkey] as Vector3) + fwd * 0.28
func meshes() -> Array: return model.find_children("*", "MeshInstance3D", true, false)
