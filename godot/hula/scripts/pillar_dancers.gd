extends RefCounted
# Backup dancers for The Pillar of Jeff (upgraded high-detail procedural troupe).
#
# Every dancer is ONE skinned ArrayMesh (a lit surface + a small unshaded glow surface) on a 16-bone Skeleton3D:
#   pelvis > torso > neck > head ; torso > arm_l/r > elbow_l/r > hand_l/r ; thigh_l/r > knee_l/r > ankle_l/r
# Upgrades over v1:
#   - Shoulders seated inside the torso socket (no floating/detached arms during dance moves) with sculpted
#     trapezius/clavicle bridges and 50/50 blended deltoid caps + hip socket blend balls.
#   - Surface-hugging curved bands (band_arc) and smooth tori (ring_torus) replace flat floating chest planks,
#     lumpy dot hoop earrings, and square straps.
#   - Anatomical limb/torso sculpting, curved brows, almond eyes with eyelids/lash lines, sculpted nose/lips/ears,
#     multi-puff afro, layered hair styles, contoured boots/platforms, curved sunglasses, gripped glow-sticks,
#     and baked subtle AO/highlight vertex shading.
#   - Undead Patrick (build_patrick / _sync_patrick) is left completely untouched.

const SKINS := ["f6c9a0", "e8a878", "c98755", "8d5a3b", "6b4429", "ffd6c0"]
const HAIRS := ["2b1a12", "141118", "e8c14a", "b5402a", "7a3fd0", "ff69c8", "9ad7ff", "37e08a"]
const CAMP := ["ff2d6f", "ff5fae", "3bd6ff", "ffd23a", "ff8a1f", "8a4fff", "4dff6a", "ffffff", "1c1c1c"]
const IRIS := ["3a2412", "2f6fd0", "2a8a4a", "6b4429", "7a3fd0"]
const JOINTS := ["pelvis", "torso", "head", "arm_l", "arm_r", "elbow_l", "elbow_r", "hand_l", "hand_r",
	"leg_l", "leg_r", "knee_l", "knee_r", "ankle_l", "ankle_r"]
# control joint -> skeleton bone (the head control splits across neck + head so the neck bends too)
const BONE_OF := {"pelvis": "pelvis", "torso": "torso", "arm_l": "arm_l", "arm_r": "arm_r", "elbow_l": "elbow_l", "elbow_r": "elbow_r",
	"hand_l": "hand_l", "hand_r": "hand_r", "leg_l": "thigh_l", "leg_r": "thigh_r", "knee_l": "knee_l", "knee_r": "knee_r",
	"ankle_l": "ankle_l", "ankle_r": "ankle_r"}

# ------------------------------------------------------------------------------------------------ mesh builder
class MB:
	var P := PackedVector3Array()
	var N := PackedVector3Array()
	var C := PackedColorArray()
	var B := PackedInt32Array()
	var W := PackedFloat32Array()
	var I := PackedInt32Array()

	func vtx(p: Vector3, n: Vector3, c: Color, b0: int, w0: float, b1 := 0, w1 := 0.0, b2 := 0, w2 := 0.0) -> int:
		P.append(p); N.append(n); C.append(c)
		var tot := maxf(w0 + w1 + w2, 0.0001)
		B.append(b0); B.append(b1); B.append(b2); B.append(0)
		W.append(w0 / tot); W.append(w1 / tot); W.append(w2 / tot); W.append(0.0)
		return P.size() - 1

	func tri(a: int, b: int, c: int) -> void:
		I.append(a); I.append(b); I.append(c)

	# ellipsoid (UV sphere); `basis` tilts it, bone2/w2 lets a ball blend into a second bone (deltoids, hips, ponytail)
	func ellipsoid(c: Vector3, r: Vector3, col: Color, bone: int, segs := 16, rings := 10, basis := Basis.IDENTITY, bone2 := -1, w2 := 0.0, shade_y := 0.0) -> void:
		var base := P.size()
		for ri in rings + 1:
			var th := PI * float(ri) / float(rings)
			var cy := cos(th)
			var vc := col
			if shade_y != 0.0:
				var f := clampf(1.0 + shade_y * cy, 0.72, 1.18)
				vc = Color(clampf(col.r * f, 0.0, 1.0), clampf(col.g * f, 0.0, 1.0), clampf(col.b * f, 0.0, 1.0), col.a)
			for si in segs + 1:
				var ph := TAU * float(si) / float(segs)
				var d := Vector3(sin(th) * cos(ph), cy, sin(th) * sin(ph))
				var p: Vector3 = basis * (d * r) + c
				var n: Vector3 = (basis * Vector3(d.x / maxf(r.x, 0.0001), d.y / maxf(r.y, 0.0001), d.z / maxf(r.z, 0.0001))).normalized()
				if bone2 >= 0 and w2 > 0.0:
					vtx(p, n, vc, bone, 1.0 - w2, bone2, w2)
				else:
					vtx(p, n, vc, bone, 1.0)
		for ri in rings:
			for si in segs:
				var a := base + ri * (segs + 1) + si
				var b := a + 1
				var c2 := a + segs + 1
				var d2 := c2 + 1
				tri(a, c2, b); tri(b, c2, d2)

	func box(c: Vector3, s: Vector3, col: Color, bone: int, basis := Basis.IDENTITY) -> void:
		var h := s * 0.5
		var faces := [[Vector3(0, 0, 1), Vector3(1, 0, 0), Vector3(0, 1, 0)], [Vector3(0, 0, -1), Vector3(-1, 0, 0), Vector3(0, 1, 0)],
			[Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0)], [Vector3(-1, 0, 0), Vector3(0, 0, 1), Vector3(0, 1, 0)],
			[Vector3(0, 1, 0), Vector3(1, 0, 0), Vector3(0, 0, -1)], [Vector3(0, -1, 0), Vector3(1, 0, 0), Vector3(0, 0, 1)]]
		for f in faces:
			var n: Vector3 = f[0]; var u: Vector3 = f[1]; var v: Vector3 = f[2]
			var o: Vector3 = n * h
			var q := [o - u * h - v * h, o + u * h - v * h, o + u * h + v * h, o - u * h + v * h]
			var nn: Vector3 = (basis * n).normalized()
			var ia := vtx(basis * (q[0] * 1.0) + c, nn, col, bone, 1.0)
			var ib := vtx(basis * (q[1] * 1.0) + c, nn, col, bone, 1.0)
			var ic := vtx(basis * (q[2] * 1.0) + c, nn, col, bone, 1.0)
			var id := vtx(basis * (q[3] * 1.0) + c, nn, col, bone, 1.0)
			tri(ia, ic, ib); tri(ia, id, ic)

	# Smooth curved vertical tube with proper joint blending and outward normals.
	func tube(pts: Array, rad: Array, cols: Array, main: int, prev := -1, next := -1, segs := 16, cap0 := true, cap1 := true, blend_start := 0.45, blend_end := 0.55) -> void:
		var n := pts.size()
		var dist: Array = [0.0]
		for i in range(1, n):
			dist.append(float(dist[i - 1]) + (pts[i] as Vector3).distance_to(pts[i - 1] as Vector3))
		var total := maxf(float(dist[n - 1]), 0.0001)
		var base := P.size()
		for i in n:
			var t := float(dist[i]) / total
			var wp := 0.0
			var wn := 0.0
			if prev >= 0: wp = 0.5 * (1.0 - smoothstep(0.0, blend_start, t))
			if next >= 0: wn = 0.5 * smoothstep(blend_end, 1.0, t)
			var wm := 1.0 - wp - wn
			var r: Vector2 = rad[i]
			var dr := 0.0
			if i > 0 and i < n - 1:
				var dy := (pts[i + 1] as Vector3).y - (pts[i - 1] as Vector3).y
				if absf(dy) > 0.001:
					dr = ((rad[i + 1] as Vector2).x - (rad[i - 1] as Vector2).x) / dy
			elif i == 0 and n > 1:
				var dy0 := (pts[1] as Vector3).y - (pts[0] as Vector3).y
				if absf(dy0) > 0.001:
					dr = ((rad[1] as Vector2).x - r.x) / dy0
			elif n > 1:
				var dy1 := (pts[n - 1] as Vector3).y - (pts[n - 2] as Vector3).y
				if absf(dy1) > 0.001:
					dr = (r.x - (rad[n - 2] as Vector2).x) / dy1
			var dir_y := signf(((pts[n - 1] as Vector3).y - (pts[0] as Vector3).y)) if n > 1 else -1.0
			for si in segs + 1:
				var ph := TAU * float(si) / float(segs)
				var cp := cos(ph); var sp := sin(ph)
				var p: Vector3 = (pts[i] as Vector3) + Vector3(cp * r.x, 0.0, sp * r.y)
				var nrm := Vector3(cp / maxf(r.x, 0.001), -dr * dir_y * 0.45, sp / maxf(r.y, 0.001)).normalized()
				if wp > 0.0 and wn > 0.0: vtx(p, nrm, cols[i], main, wm, prev, wp, next, wn)
				elif wp > 0.0: vtx(p, nrm, cols[i], main, wm, prev, wp)
				elif wn > 0.0: vtx(p, nrm, cols[i], main, wm, next, wn)
				else: vtx(p, nrm, cols[i], main, 1.0)
		for i in n - 1:
			for si in segs:
				var a := base + i * (segs + 1) + si
				var b := a + 1
				var c2 := a + segs + 1
				var d2 := c2 + 1
				if dir_flip(pts, i):
					tri(a, b, c2); tri(b, d2, c2)
				else:
					tri(a, c2, b); tri(b, c2, d2)
		if cap0: _cap(pts[0] as Vector3, rad[0] as Vector2, cols[0], main, 0 if prev < 0 else prev, wp_end(prev, 0.0), segs, true)
		if cap1: _cap(pts[n - 1] as Vector3, rad[n - 1] as Vector2, cols[n - 1], main, 0 if next < 0 else next, wp_end(next, 1.0), segs, false)

	func dir_flip(pts: Array, i: int) -> bool:
		return (pts[i + 1] as Vector3).y > (pts[i] as Vector3).y

	func wp_end(b: int, _t: float) -> float:
		return 0.5 if b >= 0 else 0.0

	func _cap(c: Vector3, r: Vector2, col: Color, main: int, other: int, w_other: float, segs: int, is_start: bool) -> void:
		var nrm := Vector3(0, 1, 0) if is_start else Vector3(0, -1, 0)
		var ctr: int
		if w_other > 0.0: ctr = vtx(c, nrm, col, main, 1.0 - w_other, other, w_other)
		else: ctr = vtx(c, nrm, col, main, 1.0)
		var ring := []
		for si in segs + 1:
			var ph := TAU * float(si) / float(segs)
			var p := c + Vector3(cos(ph) * r.x, 0.0, sin(ph) * r.y)
			if w_other > 0.0: ring.append(vtx(p, nrm, col, main, 1.0 - w_other, other, w_other))
			else: ring.append(vtx(p, nrm, col, main, 1.0))
		for si in segs:
			if is_start == (nrm.y > 0.0):
				tri(ctr, ring[si + 1], ring[si])
			else:
				tri(ctr, ring[si], ring[si + 1])

	# Curved, thick surface-hugging ribbon around an ellipse (replaces flat floating chest planks!).
	# ang=0 points along +Z (front of chest); span_rad = half-width in radians (PI for full wrap).
	func band_arc(y0: float, y1: float, rx0: float, rz0: float, rx1: float, rz1: float, thick: float, ang_c: float, half_span: float, col: Color, bone: int, bone2 := -1, w2 := 0.0, segs := 12) -> void:
		var base := P.size()
		var inner0: Array = []; var inner1: Array = []
		var outer0: Array = []; var outer1: Array = []
		for si in segs + 1:
			var u := float(si) / float(segs)
			var a := ang_c + lerpf(-half_span, half_span, u)
			var sa := sin(a); var ca := cos(a)
			var p_in0 := Vector3(sa * rx0, y0, ca * rz0)
			var p_in1 := Vector3(sa * rx1, y1, ca * rz1)
			var nrm0 := Vector3(sa / maxf(rx0, 0.001), 0.0, ca / maxf(rz0, 0.001)).normalized()
			var nrm1 := Vector3(sa / maxf(rx1, 0.001), 0.0, ca / maxf(rz1, 0.001)).normalized()
			var p_out0 := p_in0 + nrm0 * thick
			var p_out1 := p_in1 + nrm1 * thick
			if bone2 >= 0 and w2 > 0.0:
				inner0.append(vtx(p_in0, -nrm0, col.darkened(0.18), bone, 1.0 - w2, bone2, w2))
				inner1.append(vtx(p_in1, -nrm1, col.darkened(0.18), bone, 1.0 - w2, bone2, w2))
				outer0.append(vtx(p_out0, nrm0, col, bone, 1.0 - w2, bone2, w2))
				outer1.append(vtx(p_out1, nrm1, col.lightened(0.05), bone, 1.0 - w2, bone2, w2))
			else:
				inner0.append(vtx(p_in0, -nrm0, col.darkened(0.18), bone, 1.0))
				inner1.append(vtx(p_in1, -nrm1, col.darkened(0.18), bone, 1.0))
				outer0.append(vtx(p_out0, nrm0, col, bone, 1.0))
				outer1.append(vtx(p_out1, nrm1, col.lightened(0.05), bone, 1.0))
		for si in segs:
			# outer face (CW outward: (b-a)x(c-a) points inward)
			tri(outer0[si], outer1[si], outer0[si + 1]); tri(outer0[si + 1], outer1[si], outer1[si + 1])
			# top bevel lip
			tri(outer1[si], inner1[si], outer1[si + 1]); tri(outer1[si + 1], inner1[si], inner1[si + 1])
			# bottom bevel lip
			tri(inner0[si], outer0[si], inner0[si + 1]); tri(inner0[si + 1], outer0[si], outer0[si + 1])
		# end caps
		if half_span < PI - 0.01:
			tri(inner0[0], outer1[0], outer0[0]); tri(inner0[0], inner1[0], outer1[0])
			tri(outer0[segs], outer1[segs], inner0[segs]); tri(outer1[segs], inner1[segs], inner0[segs])

	# Smooth torus ring (gold hoop earrings, navel rings, chains, chokers, ankle bracelets, cuffs).
	func ring_torus(c: Vector3, major_r: float, minor_r: float, col: Color, bone: int, basis := Basis.IDENTITY, maj_segs := 14, min_segs := 6, rx_mul := 1.0, rz_mul := 1.0) -> void:
		var base := P.size()
		for i in maj_segs + 1:
			var u := TAU * float(i) / float(maj_segs)
			var cu := cos(u); var su := sin(u)
			var ring_c := Vector3(cu * major_r * rx_mul, 0.0, su * major_r * rz_mul)
			var rad_dir := Vector3(cu / maxf(rx_mul, 0.001), 0.0, su / maxf(rz_mul, 0.001)).normalized()
			for j in min_segs + 1:
				var v := TAU * float(j) / float(min_segs)
				var cv := cos(v); var sv := sin(v)
				var n_loc := (rad_dir * cv + Vector3(0, sv, 0)).normalized()
				var p_loc := ring_c + n_loc * minor_r
				var shade := clampf(0.92 + 0.14 * sv, 0.78, 1.12)
				var vc := Color(clampf(col.r * shade, 0.0, 1.0), clampf(col.g * shade, 0.0, 1.0), clampf(col.b * shade, 0.0, 1.0), col.a)
				vtx(basis * p_loc + c, (basis * n_loc).normalized(), vc, bone, 1.0)
		for i in maj_segs:
			for j in min_segs:
				var a := base + i * (min_segs + 1) + j
				var b := a + 1
				var c2 := a + min_segs + 1
				var d2 := c2 + 1
				tri(a, c2, b); tri(b, c2, d2)

	# Surface-hugging vertical strap (for shirtless harness / suspenders — wraps tightly over chest & shoulders).
	func strap_v(x_off: float, y0: float, y1: float, half_w: float, rx_fn: Callable, rz_fn: Callable, thick: float, col: Color, bone: int, segs := 8) -> void:
		var prev_idx_l := -1; var prev_idx_r := -1
		for i in segs + 1:
			var u := float(i) / float(segs)
			var y := lerpf(y0, y1, u)
			var rx: float = float(rx_fn.call(u))
			var rz: float = float(rz_fn.call(u))
			var nx := clampf(x_off / maxf(rx, 0.001), -0.88, 0.88)
			var ang := asin(nx)
			var xl := sin(ang) * rx - half_w * cos(ang)
			var xr := sin(ang) * rx + half_w * cos(ang)
			var zl := cos(asin(clampf(xl / maxf(rx, 0.001), -0.95, 0.95))) * rz
			var zr := cos(asin(clampf(xr / maxf(rx, 0.001), -0.95, 0.95))) * rz
			var nrm := Vector3(sin(ang), 0.08 * (u - 0.5), cos(ang)).normalized()
			var pl := Vector3(xl, y, zl) + nrm * thick
			var pr := Vector3(xr, y, zr) + nrm * thick
			var il := vtx(pl, nrm, col, bone, 1.0)
			var ir := vtx(pr, nrm, col.lightened(0.05), bone, 1.0)
			if i > 0:
				tri(prev_idx_l, il, prev_idx_r)
				tri(prev_idx_r, il, ir)
			prev_idx_l = il; prev_idx_r = ir

	# surface of revolution around +Y (hat brims, cones, crowns): prof = [Vector2(radius, y), ...] bottom -> top
	func lathe(c: Vector3, prof: Array, col: Color, bone: int, segs := 18) -> void:
		var base := P.size()
		var n := prof.size()
		for i in n:
			var pr: Vector2 = prof[i]
			var a: Vector2 = prof[maxi(i - 1, 0)]
			var b: Vector2 = prof[mini(i + 1, n - 1)]
			var tg := b - a
			var nr := Vector2(tg.y, -tg.x).normalized()
			for si in segs + 1:
				var ph := TAU * float(si) / float(segs)
				var p := c + Vector3(cos(ph) * pr.x, pr.y, sin(ph) * pr.x)
				vtx(p, Vector3(cos(ph) * nr.x, nr.y, sin(ph) * nr.x).normalized(), col, bone, 1.0)
		for i in n - 1:
			for si in segs:
				var a2 := base + i * (segs + 1) + si
				var b2 := a2 + 1
				var c2 := a2 + segs + 1
				var d2 := c2 + 1
				tri(a2, b2, c2); tri(b2, d2, c2)

	func arrays() -> Array:
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = P
		arr[Mesh.ARRAY_NORMAL] = N
		arr[Mesh.ARRAY_COLOR] = C
		arr[Mesh.ARRAY_BONES] = B
		arr[Mesh.ARRAY_WEIGHTS] = W
		arr[Mesh.ARRAY_INDEX] = I
		return arr

# ------------------------------------------------------------------------------------------------ build a dancer
static func _col(rng: RandomNumberGenerator, list: Array) -> Color:
	return Color(list[rng.randi() % list.size()])

static func _hz(rx: float, ry: float, rz: float, x: float, y: float) -> float:
	return rz * sqrt(maxf(0.0, 1.0 - (x / rx) * (x / rx) - (y / ry) * (y / ry)))

static func build(parent: Node3D, rng: RandomNumberGenerator, style: int, side: float, lit: Material, glow: Material, trashy := false) -> Dictionary:
	var root := Node3D.new(); root.name = "Dancer"; parent.add_child(root)
	var sc := rng.randf_range(0.92, 1.08)
	var skin := Color(SKINS[rng.randi() % SKINS.size()])
	var skin_d := skin.darkened(0.14)
	var skin_ao := skin.darkened(0.24)
	var skin_hi := skin.lightened(0.07)
	var hair := _col(rng, HAIRS)
	var top_col := _col(rng, CAMP)
	var shirtless := rng.randf() < 0.4
	if shirtless: top_col = skin
	var short_col := _col(rng, CAMP)
	var boot_col := _col(rng, CAMP)
	var acc := _col(rng, CAMP)
	# ensure acc contrasts cleanly with top_col
	if acc.is_equal_approx(top_col):
		acc = Color("ffd23a") if top_col.get_luminance() < 0.5 else Color("ff2d6f")
	var wf := rng.randf_range(0.93, 1.12)
	var husky := false
	if trashy:
		husky = true; shirtless = false
		wf = 1.08
		top_col = Color("5cc628"); short_col = Color("f03e88"); boot_col = Color("f23c90"); acc = Color("5cc628"); hair = Color("6b3822")
	var iris := Color(IRIS[rng.randi() % IRIS.size()])
	var lip := Color("d9356b")
	var dark := Color("16161c")
	var gold := Color("f5be2e")
	var silver := Color("c8d0dc")
	var tw := wf * (1.10 if husky else 1.0)
	var td := 1.18 if husky else 1.0

	# Shoulder & hip socket coordinates matched 1:1 to torso/pelvis geometry so limbs NEVER detach!
	var sh_x := 0.236 * tw
	var sh_y_rel := 0.40                 # global y = 0.92 + 0.20 + 0.40 = 1.52 (sleek seated shoulder)
	var sh_y := 1.52
	var hip_x := 0.118 * wf

	# ---- skeleton (all rests are pure translations)
	var sk := Skeleton3D.new(); sk.name = "Skel"; root.add_child(sk)
	var bi := {}
	var defs := [
		["pelvis", "", Vector3(0, 0.92, 0)],
		["torso", "pelvis", Vector3(0, 0.20, 0)],
		["neck", "torso", Vector3(0, 0.48, 0)],
		["head", "neck", Vector3(0, 0.08, 0)],
		["arm_l", "torso", Vector3(-sh_x, sh_y_rel, 0)], ["elbow_l", "arm_l", Vector3(0, -0.30, 0)], ["hand_l", "elbow_l", Vector3(0, -0.29, 0)],
		["arm_r", "torso", Vector3(sh_x, sh_y_rel, 0)], ["elbow_r", "arm_r", Vector3(0, -0.30, 0)], ["hand_r", "elbow_r", Vector3(0, -0.29, 0)],
		["thigh_l", "", Vector3(-hip_x, 0.92, 0)], ["knee_l", "thigh_l", Vector3(0, -0.46, 0)], ["ankle_l", "knee_l", Vector3(0, -0.40, 0)],
		["thigh_r", "", Vector3(hip_x, 0.92, 0)], ["knee_r", "thigh_r", Vector3(0, -0.46, 0)], ["ankle_r", "knee_r", Vector3(0, -0.40, 0)],
	]
	for d in defs:
		var nm: String = d[0]
		sk.add_bone(nm)
		var idx := sk.get_bone_count() - 1
		bi[nm] = idx
		var pn: String = d[1]
		if pn != "":
			sk.set_bone_parent(idx, int(bi[pn]))
		sk.set_bone_rest(idx, Transform3D(Basis.IDENTITY, d[2] as Vector3))
	sk.reset_bone_poses()
	var b_pel: int = bi["pelvis"]; var b_tor: int = bi["torso"]; var b_nek: int = bi["neck"]; var b_hed: int = bi["head"]

	var mb := MB.new()          # lit
	var mg := MB.new()          # glow (unshaded)

	# ---- torso (contoured waist -> ribcage -> chest -> rounded shoulder slope)
	var tp: Array = []; var tr: Array = []; var tc: Array = []
	var top_d := top_col.darkened(0.14)
	var rings := [
		[0.92, 0.212, 0.142, short_col.darkened(0.08)],
		[1.02, 0.188, 0.126, short_col],
		[1.02, 0.188, 0.126, top_d],
		[1.14, 0.196, 0.128, top_col],
		[1.28, 0.218, 0.138, top_col],
		[1.41, 0.246, 0.152, top_col.lightened(0.04)],
		[1.51, 0.258, 0.148, top_col.lightened(0.05)],
		[1.58, 0.228, 0.126, top_col],
		[1.63, 0.130, 0.095, top_d],
	]
	if trashy:
		rings = [
			[0.92, 0.215, 0.144, short_col.darkened(0.08)],
			[1.02, 0.192, 0.128, short_col],
			[1.02, 0.192, 0.128, skin_d],
			[1.15, 0.212, 0.136, skin],
			[1.27, 0.224, 0.140, skin_d],
			[1.27, 0.232, 0.146, top_col.darkened(0.08)],
			[1.38, 0.244, 0.152, top_col],
			[1.49, 0.255, 0.146, top_col.lightened(0.04)],
			[1.50, 0.252, 0.144, skin_d],
			[1.58, 0.224, 0.124, skin],
			[1.63, 0.128, 0.094, skin_d],
		]
	for rg in rings:
		tp.append(Vector3(0, float(rg[0]), 0))
		tr.append(Vector2(float(rg[1]) * tw, float(rg[2]) * td))
		tc.append(rg[3])
	mb.tube(tp, tr, tc, b_tor, b_pel, -1, 16, false, true, 0.34, 0.65)

	# Trapezius slope bridging neck smoothly into both shoulders
	for sx: float in [-1.0, 1.0]:
		var trap_col := skin if (shirtless or trashy) else top_col
		mb.ellipsoid(Vector3(0.110 * tw * sx, 1.588, -0.006), Vector3(0.118, 0.050, 0.082), trap_col, b_tor, 10, 6, Basis(Vector3(0, 0, 1), -0.38 * sx), b_nek, 0.28)

	if trashy:
		# Big smooth round pregnant belly + recessed navel & gold barbell ring + dangling pink gem
		mb.ellipsoid(Vector3(0, 1.135, 0.112), Vector3(0.230, 0.202, 0.226), skin, b_tor, 16, 10, Basis.IDENTITY, b_pel, 0.16, 0.05)
		mb.ellipsoid(Vector3(0, 1.105, 0.338), Vector3(0.015, 0.018, 0.009), skin_ao, b_tor, 7, 5)
		mb.ring_torus(Vector3(0, 1.112, 0.340), 0.016, 0.0045, gold, b_tor, Basis(Vector3.RIGHT, PI * 0.5), 12, 5)
		mb.ellipsoid(Vector3(0, 1.095, 0.347), Vector3(0.010, 0.012, 0.007), Color("ff4aa8"), b_tor, 6, 4)
		# Green strapless bandeau bra + symmetrical silver nipple piercing barbell studs
		var bra_trim := Color("347c18")
		for sxx: float in [-1.0, 1.0]:
			var bx := 0.095 * wf * sxx
			mb.ellipsoid(Vector3(bx, 1.395, 0.098), Vector3(0.098, 0.080, 0.084), top_col, b_tor, 12, 8, Basis.IDENTITY, -1, 0.0, 0.07)
			# Silver nipple piercing barbell studs showing cleanly on the green bandeau
			mb.box(Vector3(bx, 1.396, 0.181), Vector3(0.032, 0.0045, 0.0045), silver, b_tor)
			mb.ellipsoid(Vector3(bx - 0.016, 1.396, 0.182), Vector3(0.0068, 0.0068, 0.0068), silver, b_tor, 6, 4)
			mb.ellipsoid(Vector3(bx + 0.016, 1.396, 0.182), Vector3(0.0068, 0.0068, 0.0068), silver, b_tor, 6, 4)
		mb.band_arc(1.268, 1.286, 0.230 * tw, 0.145 * td, 0.232 * tw, 0.146 * td, 0.008, 0.0, PI, bra_trim, b_tor, -1, 0.0, 16)
		mb.band_arc(1.486, 1.504, 0.253 * tw, 0.145 * td, 0.252 * tw, 0.144 * td, 0.008, 0.0, PI, bra_trim, b_tor, -1, 0.0, 16)
		# Minimal tribal wing flourishes flanking the "Daddy" lower-back Label3D tattoo
		for wx: float in [-1.0, 1.0]:
			mb.ellipsoid(Vector3(0.105 * wx, 1.076, -0.118 * td - 0.004), Vector3(0.026, 0.009, 0.004), Color("1f2654"), b_tor, 6, 4, Basis(Vector3(0, 0, 1), 0.22 * wx))
	if shirtless:
		# Sculpted pecs, subtle abs/rib shadow & collarbone + CURVED leather harness (NO floating planks!)
		for sx: float in [-1.0, 1.0]:
			mb.ellipsoid(Vector3(0.096 * tw * sx, 1.425, 0.114), Vector3(0.104, 0.064, 0.036), skin.lightened(0.03), b_tor, 10, 6, Basis(Vector3.UP, 0.18 * sx), -1, 0.0, 0.04)
			mb.ellipsoid(Vector3(0.102 * tw * sx, 1.402, 0.149), Vector3(0.011, 0.010, 0.005), skin_d.darkened(0.08), b_tor, 6, 4)
			mb.ellipsoid(Vector3(0.092 * tw * sx, 1.542, 0.105), Vector3(0.068, 0.010, 0.012), skin_hi, b_tor, 7, 4, Basis(Vector3(0, 0, 1), 0.12 * sx))
		mb.ellipsoid(Vector3(0, 1.115, 0.125 * td), Vector3(0.011, 0.014, 0.007), skin_ao, b_tor, 7, 5)
		# Curved front + back chest harness band hugging the torso contour cleanly
		mb.band_arc(1.402, 1.452, 0.246 * tw, 0.154 * td, 0.254 * tw, 0.156 * td, 0.016, 0.0, 1.18, dark, b_tor, -1, 0.0, 14)
		mb.band_arc(1.402, 1.452, 0.246 * tw, 0.154 * td, 0.254 * tw, 0.156 * td, 0.016, PI, 1.18, dark, b_tor, -1, 0.0, 14)
		# Vertical contoured harness straps hugging front & ribs (clipped cleanly into shoulder)
		var rx_f := func(u: float) -> float: return lerpf(0.195, 0.254, u) * tw
		var rz_f := func(u: float) -> float: return lerpf(0.128, 0.154, sin(PI * clampf(u, 0.0, 1.0) * 0.72)) * td
		for hs: float in [-1.0, 1.0]:
			mb.strap_v(0.125 * wf * hs, 1.03, 1.55, 0.022, rx_f, rz_f, 0.014, dark, b_tor, 10)
		# Center chest accent O-ring + metallic glow trim
		mb.ring_torus(Vector3(0, 1.427, 0.172 * td + 0.006), 0.031, 0.008, acc, b_tor, Basis(Vector3.RIGHT, PI * 0.5), 12, 5)
		mb.ring_torus(Vector3(0, 1.427, 0.173 * td + 0.006), 0.019, 0.0045, silver, b_tor, Basis(Vector3.RIGHT, PI * 0.5), 10, 5)
	elif not trashy:
		# Fitted shirt details: curved collar rib + curved wrap-around chest stripe + sculpted badge
		mb.band_arc(1.56, 1.605, 0.232 * tw, 0.130 * td, 0.200 * tw, 0.115 * td, 0.012, 0.0, PI, top_col.darkened(0.22), b_tor, -1, 0.0, 18)
		if rng.randf() < 0.72:
			# Wraps smoothly around torso — NO floating edges sticking off the sides!
			mb.band_arc(1.375, 1.455, 0.242 * tw, 0.150 * td, 0.252 * tw, 0.152 * td, 0.012, 0.0, 1.38, acc, b_tor, -1, 0.0, 18)
			mb.band_arc(1.375, 1.455, 0.242 * tw, 0.150 * td, 0.252 * tw, 0.152 * td, 0.012, PI, 1.15, acc, b_tor, -1, 0.0, 14)
		if rng.randf() < 0.5:
			# Raised crest emblem curved onto the chest
			mb.ring_torus(Vector3(0, 1.29, 0.145 * td + 0.004), 0.046, 0.010, acc.lightened(0.15), b_tor, Basis(Vector3.RIGHT, PI * 0.5), 16, 6)
			mb.ellipsoid(Vector3(0, 1.29, 0.145 * td + 0.002), Vector3(0.036, 0.036, 0.010), gold, b_tor, 10, 6)
		# Shirt bottom hem
		mb.band_arc(1.015, 1.045, 0.190 * tw, 0.128 * td, 0.194 * tw, 0.130 * td, 0.010, 0.0, PI, top_col.darkened(0.18), b_tor, -1, 0.0, 18)

	# Contoured wrap-around belt + metallic rounded buckle
	mb.band_arc(0.992, 1.046, 0.192 * tw, 0.130 * td, 0.192 * tw, 0.130 * td, 0.014, 0.0, PI, acc.darkened(0.15) if not trashy else Color("4c1830"), b_tor, b_pel, 0.28, 16)
	mb.box(Vector3(0, 1.019, 0.142 * td + 0.006), Vector3(0.068, 0.056, 0.016), gold, b_tor)
	mb.box(Vector3(0, 1.019, 0.145 * td + 0.009), Vector3(0.044, 0.036, 0.014), dark, b_tor)

	# ---- hips + booty (smooth rounded pelvis & glutes)
	var hp: Array = [Vector3(0, 0.79, 0), Vector3(0, 0.88, 0), Vector3(0, 0.98, 0)]
	mb.tube(hp, [Vector2(0.175 * wf, 0.124), Vector2(0.210 * wf, 0.142), Vector2(0.204 * wf, 0.138)], [short_col.darkened(0.08), short_col, short_col], b_pel, -1, b_tor, 16, true, false)
	for sx: float in [-1.0, 1.0]:
		mb.ellipsoid(Vector3(0.086 * wf * sx, 0.895, -0.102), Vector3(0.098, 0.112, 0.102), short_col, b_pel, 14, 10, Basis.IDENTITY, -1, 0.0, 0.06)
		# Hip socket blend ball so thigh never tears off pelvis
		mb.ellipsoid(Vector3(hip_x * sx, 0.90, 0.0), Vector3(0.108, 0.112, 0.112), short_col, b_pel, 12, 8, Basis.IDENTITY, bi["thigh_" + ("l" if sx < 0 else "r")], 0.45)

	# ---- neck + sculpted collarbones + chain / choker
	mb.tube([Vector3(0, 1.56, 0), Vector3(0, 1.64, 0), Vector3(0, 1.72, 0)], [Vector2(0.072, 0.070), Vector2(0.058, 0.056), Vector2(0.060, 0.058)], [skin_d, skin, skin_ao], b_nek, b_tor, b_hed, 14, false, false)
	if trashy:
		# Black leather studded choker + 8 silver studs + center silver O-ring
		mb.ring_torus(Vector3(0, 1.622, 0.0), 0.068, 0.012, dark, b_nek, Basis.IDENTITY, 16, 6)
		for si2 in 8:
			var sa2 := TAU * float(si2) / 8.0
			mb.ellipsoid(Vector3(sin(sa2) * 0.079, 1.622, cos(sa2) * 0.079), Vector3(0.007, 0.007, 0.007), silver, b_nek, 5, 4)
		mb.ring_torus(Vector3(0, 1.610, 0.084), 0.015, 0.004, silver, b_nek, Basis(Vector3.RIGHT, PI * 0.5), 12, 5)
		# Layered gold curb necklaces below choker
		for ci in 2:
			var cy := 1.572 - 0.030 * float(ci)
			var cr := 0.096 + 0.015 * float(ci)
			mb.ring_torus(Vector3(0, cy, 0.010), cr, 0.0085, gold, b_tor, Basis(Vector3.RIGHT, 0.20), 16, 6, 1.0, 0.96)
	elif rng.randf() < 0.6:
		mb.ring_torus(Vector3(0, 1.605, 0.0), 0.076, 0.011, acc, b_nek, Basis.IDENTITY, 14, 5)
		if not shirtless:
			mb.ring_torus(Vector3(0, 1.565, 0.012), 0.094, 0.007, gold, b_tor, Basis(Vector3.RIGHT, 0.16), 14, 5)
			mb.ellipsoid(Vector3(0, 1.495, 0.148), Vector3(0.020, 0.024, 0.009), gold, b_tor, 8, 5)

	# ---- legs (anatomical thigh -> knee -> calf bulge -> tapered ankle -> detailed boots/heels)
	for sd in ["l", "r"]:
		var sx := -1.0 if sd == "l" else 1.0
		var bt: int = bi["thigh_" + sd]; var bk: int = bi["knee_" + sd]; var ba: int = bi["ankle_" + sd]
		var hx := hip_x * sx
		mb.tube([
			Vector3(hx, 0.96, 0),
			Vector3(hx, 0.80, 0.006),
			Vector3(hx, 0.72, 0),
			Vector3(hx, 0.72, 0),
			Vector3(hx, 0.58, 0.004),
			Vector3(hx, 0.46, 0),
		], [
			Vector2(0.106, 0.108),
			Vector2(0.102, 0.106),
			Vector2(0.096, 0.100),
			Vector2(0.092, 0.095),
			Vector2(0.080, 0.084),
			Vector2(0.068, 0.070),
		], [short_col, short_col, short_col.darkened(0.16), skin_d, skin, skin], bt, b_pel, bk, 12, false, false, 0.35, 0.65)
		# Rounded shorts hem cuff
		mb.ring_torus(Vector3(hx, 0.72, 0), 0.098, 0.012, short_col.darkened(0.14) if not trashy else Color("ff7cb4"), bt, Basis.IDENTITY, 14, 5)
		# Knee cap blend ball
		mb.ellipsoid(Vector3(hx, 0.46, 0.006), Vector3(0.064, 0.056, 0.060), skin, bk, 10, 6, Basis.IDENTITY, bt, 0.45)
		# Shin + calf bulge + sock trim + boot shaft
		mb.tube([
			Vector3(hx, 0.46, 0),
			Vector3(hx, 0.34, -0.012),
			Vector3(hx, 0.23, -0.004),
			Vector3(hx, 0.23, 0),
			Vector3(hx, 0.185, 0),
			Vector3(hx, 0.185, 0),
			Vector3(hx, 0.08, 0),
		], [
			Vector2(0.066, 0.068),
			Vector2(0.074, 0.080),
			Vector2(0.052, 0.055),
			Vector2(0.058, 0.060),
			Vector2(0.058, 0.060),
			Vector2(0.062, 0.064),
			Vector2(0.054, 0.062),
		], [skin, skin, skin_d, acc, acc, boot_col, boot_col.darkened(0.10)], bk, bt, ba, 12, false, true, 0.30, 0.68)
		# Boot cuff collar ring
		mb.ring_torus(Vector3(hx, 0.185, 0), 0.062, 0.010, boot_col.lightened(0.10), ba, Basis.IDENTITY, 14, 6)
		if trashy:
			# Heavily padded chunky quilted pink/white/green platform shoes (no stilettos!)
			var pad_w := Color("f5f3f8")
			mb.ellipsoid(Vector3(hx, 0.026, 0.048), Vector3(0.074, 0.030, 0.148), pad_w, ba, 14, 7)             # thick chunky white platform sole
			mb.box(Vector3(hx, 0.014, 0.046), Vector3(0.132, 0.022, 0.255), Color("d6d2de"), ba)                  # flat chunky sole tread base
			mb.ellipsoid(Vector3(hx, 0.072, 0.052), Vector3(0.068, 0.050, 0.132), boot_col, ba, 12, 8)            # padded pink upper
			mb.ellipsoid(Vector3(hx, 0.060, 0.142), Vector3(0.062, 0.040, 0.058), boot_col.lightened(0.10), ba, 10, 6)
			# Bright green forefoot strap across padded shoe
			mb.ring_torus(Vector3(hx, 0.095, 0.075), 0.058, 0.010, acc, ba, Basis(Vector3.RIGHT, 0.65), 12, 5)
			# 3 puffy quilted pink cushion rings up the padded boot shaft + white padded front panels
			for qi in 3:
				var qy := 0.115 + 0.038 * float(qi)
				mb.ring_torus(Vector3(hx, qy, 0.0), 0.066, 0.020, boot_col.lightened(0.08 if qi == 2 else 0.0), ba, Basis.IDENTITY, 14, 6)
				mb.ellipsoid(Vector3(hx, qy, 0.064), Vector3(0.036, 0.018, 0.022), pad_w, ba, 8, 5)
			if sd == "l":
				# Gold ankle bracelet on left ankle
				mb.ring_torus(Vector3(hx, 0.228, 0.0), 0.058, 0.0085, gold, bk, Basis.IDENTITY, 14, 5)
			else:
				# GPS ankle monitor on right ankle (black strap + grey tracker box + glowing red LED!)
				mb.ring_torus(Vector3(hx, 0.242, 0.0), 0.060, 0.011, dark, bk, Basis.IDENTITY, 14, 5)
				mb.box(Vector3(hx + 0.068, 0.246, 0.004), Vector3(0.046, 0.072, 0.062), Color("32343e"), bk)
				mb.box(Vector3(hx + 0.090, 0.246, 0.004), Vector3(0.010, 0.054, 0.046), Color("1e2028"), bk)
				mg.ellipsoid(Vector3(hx + 0.094, 0.264, 0.018), Vector3(0.007, 0.007, 0.007), Color("ff2424"), bk, 6, 4)
		else:
			# Contoured foot / boot vamp / rounded toe box / stacked sole
			mb.ellipsoid(Vector3(hx, 0.058, 0.048), Vector3(0.058, 0.052, 0.120), boot_col, ba, 12, 8)
			mb.ellipsoid(Vector3(hx, 0.044, 0.132), Vector3(0.052, 0.036, 0.056), boot_col.lightened(0.10), ba, 10, 6)
			mb.ellipsoid(Vector3(hx, 0.016, 0.050), Vector3(0.062, 0.020, 0.140), dark, ba, 12, 5)
			mb.box(Vector3(hx, 0.026, -0.065), Vector3(0.104, 0.036, 0.068), dark, ba)
			mb.ring_torus(Vector3(hx, 0.095, 0.028), 0.056, 0.008, acc, ba, Basis(Vector3.RIGHT, 0.45), 12, 5)

	# ---- arms: seated socket deltoids + smooth bicep/elbow/forearm + wrist cuffs + natural hand
	var long_sleeve := rng.randf() < 0.22 and not shirtless
	for sd in ["l", "r"]:
		var sx := -1.0 if sd == "l" else 1.0
		var ba2: int = bi["arm_" + sd]; var be: int = bi["elbow_" + sd]; var bh: int = bi["hand_" + sd]
		var ax := sh_x * sx
		var sleeve := skin if (shirtless or trashy) else top_col
		# Deltoid ball CENTERED right on arm bone pivot (ax, sh_y, 0), blended heavily into torso so NEVER disconnects!
		mb.ellipsoid(Vector3(ax, sh_y, 0.0), Vector3(0.074, 0.072, 0.072), sleeve, ba2, 12, 8, Basis.IDENTITY, b_tor, 0.50, 0.05)
		var cut := 1.38 if not long_sleeve else 1.24
		var arm_low := sleeve if long_sleeve else skin
		mb.tube([
			Vector3(ax, sh_y, 0),
			Vector3(ax, 1.44, 0),
			Vector3(ax, cut, 0),
			Vector3(ax, cut, 0),
			Vector3(ax, 1.23, 0),
		], [
			Vector2(0.078, 0.078),
			Vector2(0.072, 0.074),
			Vector2(0.068, 0.070),
			Vector2(0.064, 0.065),
			Vector2(0.056, 0.058),
		], [sleeve, sleeve, sleeve if (shirtless or trashy) else sleeve.darkened(0.14), arm_low, arm_low], ba2, b_tor, be, 11, false, false, 0.40, 0.60)
		# Sleeve cuff ring
		if not shirtless and not trashy:
			mb.ring_torus(Vector3(ax, cut, 0), 0.066, 0.008, sleeve.darkened(0.20), ba2, Basis.IDENTITY, 12, 5)
		# Smooth elbow joint sphere
		mb.ellipsoid(Vector3(ax, 1.23, -0.008), Vector3(0.056, 0.054, 0.056), arm_low, be, 12, 8, Basis.IDENTITY, ba2, 0.45)
		var fa := sleeve if long_sleeve else skin
		mb.tube([
			Vector3(ax, 1.23, 0),
			Vector3(ax, 1.11, 0.004),
			Vector3(ax, 0.99, 0),
			Vector3(ax, 0.99, 0),
			Vector3(ax, 0.945, 0),
		], [
			Vector2(0.055, 0.056),
			Vector2(0.052, 0.054),
			Vector2(0.039, 0.041),
			Vector2(0.043, 0.044),
			Vector2(0.043, 0.044),
		], [fa, fa, fa.darkened(0.06), acc if not trashy else gold, acc if not trashy else gold], be, ba2, bh, 11, false, false, 0.35, 0.65)
		# Wrist bangle / cuff ring (stacked gold bangles for trashy mama)
		mb.ring_torus(Vector3(ax, 0.966, 0), 0.045, 0.0085, gold if trashy else acc, be, Basis.IDENTITY, 12, 5)
		if trashy:
			mb.ring_torus(Vector3(ax, 0.985, 0), 0.047, 0.008, gold, be, Basis.IDENTITY, 12, 5)
		# Natural hand: rounded palm + thumb + 4 slightly curled tapered fingers
		var hy := 0.94
		mb.ellipsoid(Vector3(ax, hy - 0.044, 0.004), Vector3(0.042, 0.052, 0.021), skin, bh, 12, 8)
		mb.ellipsoid(Vector3(ax - 0.040 * sx, hy - 0.030, 0.016), Vector3(0.015, 0.032, 0.015), skin, bh, 8, 6, Basis(Vector3(0, 0, 1), 0.52 * sx) * Basis(Vector3.RIGHT, -0.25))
		for f in 4:
			var fxo := (-0.028 + 0.019 * float(f)) * sx
			var fl := 0.038 + (0.007 if f == 1 or f == 2 else 0.0)
			mb.ellipsoid(Vector3(ax + fxo * 0.9, hy - 0.105 - (0.005 if f == 1 or f == 2 else 0.0), 0.014), Vector3(0.0108, fl, 0.0115), skin, bh, 7, 5, Basis(Vector3.RIGHT, 0.32))

	# ---- head, sculpted cheekbones, jaw, ears, expressive eyes, curved brows, lips
	var hc := Vector3(0, 1.84, 0.0)
	var hrx := 0.148; var hry := 0.170; var hrz := 0.156
	mb.ellipsoid(hc, Vector3(hrx, hry, hrz), skin, b_hed, 18, 12, Basis.IDENTITY, -1, 0.0, 0.04)
	# Sculpted jaw / chin
	mb.ellipsoid(hc + Vector3(0, -0.092, 0.046), Vector3(0.096, 0.072, 0.092), skin, b_hed, 14, 10)
	mb.ellipsoid(hc + Vector3(0, -0.142, 0.074), Vector3(0.048, 0.032, 0.048), skin_hi, b_hed, 10, 6)
	for ex: float in [-1.0, 1.0]:
		# Subtle cheek tint (no protruding spheres)
		# Sculpted ear (helix + inner cavity + lobe)
		mb.ellipsoid(hc + Vector3(0.145 * ex, -0.004, -0.010), Vector3(0.020, 0.044, 0.030), skin_d, b_hed, 10, 7)
		mb.ellipsoid(hc + Vector3(0.151 * ex, -0.002, -0.004), Vector3(0.010, 0.028, 0.018), skin_ao, b_hed, 8, 5)
		mb.ellipsoid(hc + Vector3(0.146 * ex, -0.038, -0.006), Vector3(0.014, 0.016, 0.014), skin_d, b_hed, 7, 5)
		# Recessed eye socket + almond sclera + glossy iris + limbal ring + dual specular highlights
		var ex2 := 0.058 * ex; var ey := 0.032
		var ez := _hz(hrx, hry, hrz, ex2, ey)
		mb.ellipsoid(hc + Vector3(ex2, ey, ez - 0.012), Vector3(0.040, 0.034, 0.014), skin_d.lerp(skin, 0.35), b_hed, 10, 6)
		mb.ellipsoid(hc + Vector3(ex2, ey, ez - 0.005), Vector3(0.033, 0.030, 0.020), Color("f7f8fc"), b_hed, 12, 8)
		mb.ellipsoid(hc + Vector3(ex2, ey - 0.001, ez + 0.010), Vector3(0.020, 0.022, 0.011), iris.darkened(0.35), b_hed, 10, 7)
		mb.ellipsoid(hc + Vector3(ex2, ey - 0.001, ez + 0.013), Vector3(0.016, 0.018, 0.009), iris, b_hed, 10, 6)
		mb.ellipsoid(hc + Vector3(ex2, ey - 0.001, ez + 0.018), Vector3(0.0085, 0.0095, 0.005), Color("050508"), b_hed, 8, 5)
		mb.ellipsoid(hc + Vector3(ex2 + 0.006 * ex, ey + 0.009, ez + 0.022), Vector3(0.0042, 0.0042, 0.003), Color("ffffff"), b_hed, 6, 4)
		mb.ellipsoid(hc + Vector3(ex2 - 0.005 * ex, ey - 0.007, ez + 0.021), Vector3(0.0024, 0.0024, 0.002), Color("ffffff"), b_hed, 5, 4)
		# Upper eyelid crease + dark lash rim
		mb.ellipsoid(hc + Vector3(ex2, ey + 0.022, ez + 0.002), Vector3(0.034, 0.007, 0.014), dark, b_hed, 10, 4, Basis(Vector3(0, 0, 1), -0.08 * ex))
		# Curved expressive eyebrow (3 smooth blended arcs)
		for bk in 3:
			var bu := float(bk - 1)
			var bx := ex2 + bu * 0.018 * ex
			var by := ey + 0.048 - 0.005 * absf(bu) + (0.004 if bu > 0 else 0.0)
			var bz := _hz(hrx, hry, hrz, bx, by) + 0.004
			mb.ellipsoid(hc + Vector3(bx, by, bz), Vector3(0.016, 0.0065, 0.008), hair.darkened(0.20), b_hed, 7, 4, Basis(Vector3(0, 0, 1), -0.22 * bu * ex))
		# Soft flush cheek blush (blended gently into skin instead of bright polka dots!)
		var cz := _hz(hrx, hry, hrz, 0.086 * ex, -0.038)
		mb.ellipsoid(hc + Vector3(0.084 * ex, -0.038, cz - 0.004), Vector3(0.028, 0.014, 0.003), Color("ff7fa8").lerp(skin, 0.72), b_hed, 8, 4)
	# Sculpted nose bridge + tip + nostrils
	var nz := _hz(hrx, hry, hrz, 0.0, -0.024)
	mb.ellipsoid(hc + Vector3(0, 0.002, nz - 0.002), Vector3(0.013, 0.030, 0.016), skin_hi, b_hed, 8, 6, Basis(Vector3.RIGHT, 0.25))
	mb.ellipsoid(hc + Vector3(0, -0.030, nz + 0.008), Vector3(0.021, 0.020, 0.022), skin_hi, b_hed, 10, 7)
	for nsx: float in [-1.0, 1.0]:
		mb.ellipsoid(hc + Vector3(0.014 * nsx, -0.038, nz + 0.004), Vector3(0.010, 0.009, 0.010), skin, b_hed, 7, 5)
		mb.ellipsoid(hc + Vector3(0.010 * nsx, -0.046, nz + 0.010), Vector3(0.0055, 0.0045, 0.005), skin_ao, b_hed, 6, 4)
	# Contoured grin + teeth + cupid's bow upper lip + full lower lip
	var mz := _hz(hrx, hry, hrz, 0.0, -0.092)
	mb.ellipsoid(hc + Vector3(0, -0.092, mz - 0.004), Vector3(0.048, 0.017, 0.011), Color("280812"), b_hed, 12, 6)
	mb.ellipsoid(hc + Vector3(0, -0.085, mz + 0.002), Vector3(0.038, 0.0065, 0.006), Color("f8f8f5"), b_hed, 10, 4)
	mb.ellipsoid(hc + Vector3(0, -0.104, mz + 0.002), Vector3(0.036, 0.010, 0.009), lip, b_hed, 10, 6)
	for ulx: float in [-1.0, 1.0]:
		mb.ellipsoid(hc + Vector3(0.016 * ulx, -0.076, mz + 0.002), Vector3(0.022, 0.008, 0.008), lip.darkened(0.06), b_hed, 8, 5, Basis(Vector3(0, 0, 1), -0.14 * ulx))
	if rng.randf() < 0.28 and not trashy:
		mb.ellipsoid(hc + Vector3(0.05, -0.06, _hz(hrx, hry, hrz, 0.05, -0.06) + 0.001), Vector3(0.005, 0.005, 0.003), dark, b_hed, 5, 4)
	if rng.randf() < 0.26 and not trashy:
		for mx2: float in [-1.0, 1.0]:
			mb.ellipsoid(hc + Vector3(0.024 * mx2, -0.065, mz + 0.005), Vector3(0.028, 0.011, 0.010), hair.darkened(0.22), b_hed, 8, 5, Basis(Vector3(0, 0, 1), -0.22 * mx2))

	if trashy:
		for mx: float in [-1.0, 1.0]:
			var mex := 0.058 * mx; var mez := _hz(hrx, hry, hrz, mex, 0.054)
			mb.ellipsoid(hc + Vector3(mex, 0.052, mez + 0.003), Vector3(0.044, 0.020, 0.008), Color("3bd6ff"), b_hed, 10, 5, Basis(Vector3(0, 0, 1), -0.20 * mx))
			mb.ellipsoid(hc + Vector3(mex, 0.056, mez + 0.006), Vector3(0.040, 0.006, 0.006), Color("050508"), b_hed, 8, 4, Basis(Vector3(0, 0, 1), 0.24 * mx))
			mb.ellipsoid(hc + Vector3(mex + 0.032 * mx, 0.046, mez - 0.002), Vector3(0.016, 0.004, 0.005), Color("050508"), b_hed, 6, 4, Basis(Vector3(0, 0, 1), 0.55 * mx))
		mb.ellipsoid(hc + Vector3(0, -0.092, mz + 0.010), Vector3(0.054, 0.024, 0.015), Color("ff2d9a"), b_hed, 12, 8)
		mb.ellipsoid(hc + Vector3(0.016, -0.094, mz + 0.042), Vector3(0.042, 0.042, 0.042), Color("ff93cc"), b_hed, 12, 8, Basis.IDENTITY, -1, 0.0, 0.07)
		mb.ellipsoid(hc + Vector3(0.030, -0.080, mz + 0.072), Vector3(0.011, 0.007, 0.004), Color("ffffff"), b_hed, 5, 3)
		mb.ellipsoid(hc + Vector3(0.007, -0.108, mz + 0.073), Vector3(0.006, 0.004, 0.003), Color("ffd8ec"), b_hed, 5, 3)
		# Eyebrow / eyelid barbell piercing (outer brow arch)
		var ebz := _hz(hrx, hry, hrz, -0.088, 0.078) + 0.007
		mb.box(hc + Vector3(-0.088, 0.078, ebz), Vector3(0.004, 0.022, 0.004), silver, b_hed, Basis(Vector3(0, 0, 1), 0.25))
		mb.ellipsoid(hc + Vector3(-0.091, 0.089, ebz + 0.001), Vector3(0.005, 0.005, 0.005), silver, b_hed, 6, 4)
		mb.ellipsoid(hc + Vector3(-0.085, 0.067, ebz + 0.001), Vector3(0.005, 0.005, 0.005), silver, b_hed, 6, 4)
		# Silver nostril hoop ring
		mb.ring_torus(hc + Vector3(-0.020, -0.036, nz + 0.011), 0.009, 0.0024, silver, b_hed, Basis(Vector3(0, 0, 1), PI * 0.5), 10, 4)
		# Silver lower-lip ring (offset cleanly beside the bubblegum bubble)
		mb.ring_torus(hc + Vector3(-0.028, -0.104, mz + 0.012), 0.010, 0.0025, silver, b_hed, Basis(Vector3(0, 0, 1), PI * 0.5), 10, 4)

	# ---- hair (multi-layered, organic silhouettes — NO smooth egg afro!)
	var hstyle := rng.randi_range(0, 6)
	if trashy: hstyle = 7
	var hair_d := hair.darkened(0.20)
	var hair_hi := hair.lightened(0.12)
	match hstyle:
		0:   # layered swept quiff + sideburns
			mb.ellipsoid(hc + Vector3(0, 0.072, -0.028), Vector3(hrx + 0.014, hry * 0.78, hrz + 0.014), hair, b_hed, 18, 10, Basis.IDENTITY, -1, 0.0, 0.08)
			for k in 5:
				var qx := float(k - 2) * 0.038
				mb.ellipsoid(hc + Vector3(qx, 0.148 - 0.010 * absf(float(k - 2)), 0.085 - 0.014 * absf(float(k - 2))), Vector3(0.046, 0.062 - 0.006 * absf(float(k - 2)), 0.080), hair_hi if k == 2 else hair, b_hed, 10, 7, Basis(Vector3.RIGHT, -0.45) * Basis(Vector3(0, 0, 1), -0.18 * float(k - 2)))
			for sb: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.136 * sb, 0.01, 0.022), Vector3(0.022, 0.062, 0.032), hair_d, b_hed, 8, 5)
		1:   # textured multi-puff afro (optimized for mobile GPU)
			mb.ellipsoid(hc + Vector3(0, 0.092, -0.025), Vector3(0.192, 0.182, 0.188), hair_d, b_hed, 12, 8)
			for k in 16:
				var phi := TAU * float(k) / 8.0 + (0.39 if k >= 8 else 0.0)
				var elev := 0.28 + (0.66 if k < 8 else 1.04)
				var rr := 0.168 if k < 8 else 0.138
				var pr := Vector3(sin(elev) * cos(phi) * rr, cos(elev) * rr + 0.112, sin(elev) * sin(phi) * rr - 0.026)
				var sz := rng.randf_range(0.076, 0.098)
				mb.ellipsoid(hc + pr, Vector3(sz, sz * 0.94, sz), hair_hi if k % 3 == 0 else hair, b_hed, 8, 5)
			mb.ellipsoid(hc + Vector3(0, 0.245, -0.020), Vector3(0.105, 0.092, 0.105), hair_hi, b_hed, 10, 7)
		2:   # sleek angled bob + feathered bangs
			mb.ellipsoid(hc + Vector3(0, 0.076, -0.028), Vector3(hrx + 0.016, hry * 0.80, hrz + 0.016), hair, b_hed, 18, 10, Basis.IDENTITY, -1, 0.0, 0.08)
			for hx2: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.132 * hx2, -0.055, -0.018), Vector3(0.048, 0.142, 0.115), hair, b_hed, 12, 8, Basis(Vector3(0, 0, 1), -0.10 * hx2))
				mb.ellipsoid(hc + Vector3(0.068 * hx2, 0.118, 0.118), Vector3(0.062, 0.036, 0.032), hair_hi, b_hed, 9, 6, Basis(Vector3(0, 0, 1), 0.35 * hx2))
			mb.ellipsoid(hc + Vector3(0, -0.045, -0.105), Vector3(0.135, 0.148, 0.068), hair_d, b_hed, 14, 8, Basis.IDENTITY, b_nek, 0.25)
		3:   # sculpted spiked punk mohawk
			mb.ellipsoid(hc + Vector3(0, 0.062, -0.028), Vector3(hrx + 0.005, hry * 0.70, hrz + 0.005), hair_d.darkened(0.35), b_hed, 16, 8)
			for k in 8:
				var yy := 0.18 - 0.016 * float(k)
				var zz := 0.088 - 0.034 * float(k)
				var h_sp := 0.092 - 0.005 * float(k)
				mb.ellipsoid(hc + Vector3(0, yy + 0.036, zz), Vector3(0.024, h_sp, 0.036), hair_hi if k % 2 == 0 else hair, b_hed, 8, 6, Basis(Vector3.RIGHT, -0.25 - 0.14 * float(k)))
		4:   # long swinging ponytail + smooth scrunchie ring
			mb.ellipsoid(hc + Vector3(0, 0.072, -0.028), Vector3(hrx + 0.014, hry * 0.78, hrz + 0.014), hair, b_hed, 18, 10)
			mb.ring_torus(hc + Vector3(0, 0.025, -0.155), 0.042, 0.016, acc, b_hed, Basis(Vector3.RIGHT, 1.15), 14, 6)
			mb.tube([hc + Vector3(0, 0.02, -0.155), hc + Vector3(0, -0.09, -0.215), hc + Vector3(0, -0.27, -0.220), hc + Vector3(0, -0.46, -0.185)],
				[Vector2(0.044, 0.044), Vector2(0.056, 0.052), Vector2(0.048, 0.044), Vector2(0.018, 0.018)], [hair_d, hair, hair_hi, hair_d], b_hed, -1, b_nek, 12, true, true)
		5:   # twin space buns + smooth hair ties + front wisps
			mb.ellipsoid(hc + Vector3(0, 0.072, -0.028), Vector3(hrx + 0.014, hry * 0.78, hrz + 0.014), hair, b_hed, 18, 10)
			for hx3: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.106 * hx3, 0.178, -0.022), Vector3(0.064, 0.062, 0.062), hair_hi, b_hed, 10, 7)
				mb.ring_torus(hc + Vector3(0.106 * hx3, 0.145, -0.022), 0.044, 0.011, acc, b_hed, Basis.IDENTITY, 12, 5)
				mb.ellipsoid(hc + Vector3(0.088 * hx3, 0.095, 0.118), Vector3(0.036, 0.048, 0.024), hair, b_hed, 8, 5, Basis(Vector3(0, 0, 1), 0.45 * hx3))
		7:   # pregnant mama (matches concept art): brown + hot-pink streaked high ponytail, neon green scrunchie, gold hoops
			var h_pink := Color("ff2d8f")
			var h_pink_hi := Color("ff6cb4")
			mb.ellipsoid(hc + Vector3(0, 0.078, -0.024), Vector3(hrx + 0.014, hry * 0.78, hrz + 0.014), hair, b_hed, 16, 10, Basis.IDENTITY, -1, 0.0, 0.06)
			# Sleek swept brown + hot-pink bangs framing forehead & cheeks
			for hx5: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.082 * hx5, 0.126, 0.102), Vector3(0.078, 0.036, 0.044), hair if hx5 < 0 else h_pink, b_hed, 9, 6, Basis(Vector3(0, 0, 1), 0.42 * hx5))
				mb.ellipsoid(hc + Vector3(0.126 * hx5, 0.052, 0.054), Vector3(0.038, 0.088, 0.046), h_pink if hx5 > 0 else hair, b_hed, 8, 5, Basis(Vector3(0, 0, 1), -0.18 * hx5))
				mb.ellipsoid(hc + Vector3(0.146 * hx5, -0.012, -0.032), Vector3(0.044, 0.118, 0.082), hair_d, b_hed, 9, 6)
				# Big smooth gold hoop earrings anchored cleanly at the earlobe
				mb.ring_torus(hc + Vector3(0.164 * hx5, -0.104, -0.004), 0.064, 0.008, gold, b_hed, Basis(Vector3(0, 0, 1), PI * 0.5) * Basis(Vector3.RIGHT, 0.12 * hx5), 16, 6)
			# Bright neon green scrunchie high on the crown
			mb.ring_torus(hc + Vector3(0, 0.205, -0.068), 0.056, 0.022, Color("47eb55"), b_hed, Basis(Vector3.RIGHT, 0.55), 14, 6)
			# Full flared high ponytail crown puff + strictly descending brown/pink locks (smooth normals, swings with neck!)
			mb.ellipsoid(hc + Vector3(0, 0.265, -0.105), Vector3(0.118, 0.095, 0.110), hair, b_hed, 12, 8, Basis(Vector3.RIGHT, -0.42), -1, 0.0, 0.08)
			mb.ellipsoid(hc + Vector3(0.036, 0.280, -0.098), Vector3(0.056, 0.068, 0.062), h_pink, b_hed, 9, 6, Basis(Vector3.RIGHT, -0.40))
			mb.ellipsoid(hc + Vector3(-0.042, 0.272, -0.104), Vector3(0.050, 0.064, 0.058), h_pink_hi, b_hed, 9, 6, Basis(Vector3.RIGHT, -0.45))
			mb.tube([hc + Vector3(0, 0.255, -0.125), hc + Vector3(0, 0.135, -0.215), hc + Vector3(0, -0.055, -0.235), hc + Vector3(0, -0.235, -0.195)],
				[Vector2(0.095, 0.085), Vector2(0.122, 0.092), Vector2(0.102, 0.072), Vector2(0.030, 0.024)],
				[hair, hair_d, h_pink, h_pink_hi], b_hed, -1, b_nek, 12, false, true)
			for pk in 5:
				var pxo := float(pk - 2) * 0.044
				var pc := h_pink if pk % 2 == 1 else hair
				var ptc := h_pink_hi if pk % 2 == 1 else h_pink
				mb.tube([hc + Vector3(pxo * 0.6, 0.250 - 0.012 * absf(float(pk - 2)), -0.135), hc + Vector3(pxo * 1.15, 0.085, -0.235), hc + Vector3(pxo * 0.95, -0.155 - 0.02 * float(pk % 2), -0.220)],
					[Vector2(0.042, 0.040), Vector2(0.048, 0.040), Vector2(0.015, 0.015)],
					[pc, ptc, h_pink_hi], b_hed, -1, b_nek, 8, false, true)
		_:   # sculpted spiky flare
			mb.ellipsoid(hc + Vector3(0, 0.072, -0.028), Vector3(hrx + 0.012, hry * 0.76, hrz + 0.012), hair, b_hed, 16, 8)
			for k in 10:
				var an := TAU * float(k) / 10.0
				var dir := Vector3(cos(an) * 0.58, 1.0, sin(an) * 0.58).normalized()
				var bas := Basis(Vector3(dir.z, 0, -dir.x).normalized() if absf(dir.x) + absf(dir.z) > 0.01 else Vector3.RIGHT, acos(dir.y))
				mb.ellipsoid(hc + Vector3(cos(an) * 0.082, 0.198, sin(an) * 0.082 - 0.022), Vector3(0.028, 0.082, 0.028), hair_hi if k % 2 == 0 else hair, b_hed, 8, 6, bas)

	# ---- wrap-around sunglasses (flush with brow & ears) + upgraded hats
	if not trashy and rng.randf() < 0.55:
		var gz := _hz(hrx, hry, hrz, 0.058, 0.032) + 0.016
		for gx: float in [-1.0, 1.0]:
			var gb := Basis(Vector3.UP, -0.18 * gx)
			mb.ellipsoid(hc + Vector3(0.058 * gx, 0.032, gz), Vector3(0.046, 0.029, 0.010), Color("0d0f1a"), b_hed, 10, 5, gb)
			mb.ellipsoid(hc + Vector3(0.058 * gx, 0.032, gz - 0.004), Vector3(0.052, 0.034, 0.008), acc, b_hed, 10, 5, gb)
			mb.ellipsoid(hc + Vector3(0.058 * gx + 0.010 * gx, 0.044, gz + 0.009), Vector3(0.016, 0.006, 0.004), Color("e8f4ff"), b_hed, 6, 4, Basis(Vector3(0, 0, 1), 0.55))
			# Temple arms reaching ears cleanly
			mb.box(hc + Vector3(0.145 * gx, 0.034, 0.040), Vector3(0.010, 0.012, 0.18), acc, b_hed)
		mb.box(hc + Vector3(0, 0.038, gz), Vector3(0.040, 0.012, 0.010), acc, b_hed)
	var hat := rng.randi_range(0, 5)
	if trashy: hat = 0
	var ht := hc
	match hat:
		1:   # sombrero (curved brim + sculpted crown + gold trim)
			mb.lathe(ht + Vector3(0, 0.142, 0), [Vector2(0.24, 0.0), Vector2(0.42, -0.010), Vector2(0.51, 0.012), Vector2(0.52, 0.028), Vector2(0.46, 0.036), Vector2(0.22, 0.028)], acc, b_hed, 24)
			mb.lathe(ht + Vector3(0, 0.142, 0), [Vector2(0.192, 0.026), Vector2(0.165, 0.125), Vector2(0.105, 0.205), Vector2(0.0, 0.220)], acc, b_hed, 18)
			mb.ring_torus(ht + Vector3(0, 0.192, 0), 0.186, 0.016, gold, b_hed, Basis.IDENTITY, 20, 6)
			mb.ring_torus(ht + Vector3(0, 0.164, 0), 0.505, 0.014, gold, b_hed, Basis.IDENTITY, 24, 6)
		2:   # baseball cap
			mb.ellipsoid(ht + Vector3(0, 0.142, -0.016), Vector3(0.164, 0.105, 0.170), acc, b_hed, 18, 9)
			mb.ellipsoid(ht + Vector3(0, 0.102, 0.155), Vector3(0.122, 0.013, 0.115), acc.darkened(0.18), b_hed, 14, 5, Basis(Vector3.RIGHT, 0.12))
			mb.ellipsoid(ht + Vector3(0, 0.242, -0.016), Vector3(0.020, 0.014, 0.020), gold, b_hed, 8, 5)
		3:   # party cone (with ruffled base ring + striped accent + multi-puff pom)
			mb.lathe(ht + Vector3(0, 0.148, 0), [Vector2(0.142, 0.0), Vector2(0.105, 0.115), Vector2(0.055, 0.245), Vector2(0.0, 0.34)], acc, b_hed, 18)
			mb.ring_torus(ht + Vector3(0, 0.152, 0), 0.142, 0.016, gold, b_hed, Basis.IDENTITY, 18, 7)
			mb.ring_torus(ht + Vector3(0, 0.248, 0), 0.108, 0.010, Color("ff5fae"), b_hed, Basis(Vector3.RIGHT, 0.16), 16, 6)
			mb.ellipsoid(ht + Vector3(0, 0.495, 0), Vector3(0.058, 0.058, 0.058), gold, b_hed, 12, 8)
		4:   # tilted beret
			mb.ellipsoid(ht + Vector3(0.028, 0.162, -0.018), Vector3(0.205, 0.062, 0.195), dark, b_hed, 18, 8, Basis(Vector3(0, 0, 1), -0.14))
			mb.ellipsoid(ht + Vector3(0.032, 0.218, -0.018), Vector3(0.016, 0.022, 0.016), dark.lightened(0.12), b_hed, 8, 5)
		5:   # bunny headband
			mb.ring_torus(ht + Vector3(0, 0.158, 0), 0.160, 0.014, acc, b_hed, Basis(Vector3.RIGHT, -0.12), 20, 7)
			for hx4: float in [-1.0, 1.0]:
				mb.ellipsoid(ht + Vector3(0.075 * hx4, 0.312, 0.0), Vector3(0.042, 0.152, 0.024), acc, b_hed, 12, 8, Basis(Vector3(0, 0, 1), -0.14 * hx4))
				mb.ellipsoid(ht + Vector3(0.075 * hx4, 0.312, 0.015), Vector3(0.023, 0.105, 0.010), Color("ff9fc8"), b_hed, 10, 6, Basis(Vector3(0, 0, 1), -0.14 * hx4))
			mb.ellipsoid(ht + Vector3(0, 0.175, 0.08), Vector3(0.042, 0.034, 0.030), Color("ff69c8"), b_hed, 10, 6)

	# ---- glow-stick gripped inside the palm (unshaded surface)
	var pen_col := Color(["ff2d6f", "ffd23a", "3bd6ff", "4dff6a", "ff8a1f", "ff69f0", "ffffff"][rng.randi() % 7])
	var has_pen := style != 4 and rng.randf() < 0.72 and not trashy
	var pen_side: String = "r" if rng.randf() < 0.5 else "l"
	if has_pen:
		var pbone: int = bi["hand_" + pen_side]
		var px := sh_x * (1.0 if pen_side == "r" else -1.0)
		var pz := 0.022
		mg.tube([Vector3(px, 0.94, pz), Vector3(px, 0.59, pz + 0.08)], [Vector2(0.024, 0.024), Vector2(0.024, 0.024)], [pen_col, pen_col], pbone, -1, -1, 10, true, true)
		mb.tube([Vector3(px, 0.95, pz), Vector3(px, 0.87, pz + 0.018)], [Vector2(0.031, 0.031), Vector2(0.031, 0.031)], [dark, dark], pbone, -1, -1, 10, true, true)
		mb.ellipsoid(Vector3(px, 0.585, pz + 0.082), Vector3(0.028, 0.026, 0.028), pen_col.lightened(0.2), pbone, 8, 6)

	# ---- finish: mesh + skin
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mb.arrays())
	mesh.surface_set_material(0, lit)
	if mg.P.size() > 0:
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mg.arrays())
		mesh.surface_set_material(1, glow)
	mesh.custom_aabb = AABB(Vector3(-1.2, -0.3, -1.2), Vector3(2.4, 3.2, 2.4))
	var mi := MeshInstance3D.new(); mi.name = "Body"
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sk.add_child(mi)
	mi.skin = sk.create_skin_from_rest_transforms()
	mi.skeleton = NodePath("..")
	if trashy:
		var ba_tor := BoneAttachment3D.new(); ba_tor.name = "DaddyTattoo"; ba_tor.bone_name = "torso"
		sk.add_child(ba_tor)
		var lbl_d := Label3D.new()
		lbl_d.text = "Daddy"
		lbl_d.font_size = 34
		lbl_d.pixel_size = 0.0017
		lbl_d.modulate = Color("1f2654")
		lbl_d.outline_size = 4
		lbl_d.outline_modulate = Color("0c1026")
		lbl_d.double_sided = false
		lbl_d.position = Vector3(0.0, -0.044, -0.160)
		lbl_d.rotation = Vector3(0.0, PI, 0.0)
		ba_tor.add_child(lbl_d)
		var ba_pel := BoneAttachment3D.new(); ba_pel.name = "JuicyButt"; ba_pel.bone_name = "pelvis"
		sk.add_child(ba_pel)
		var lbl_j := Label3D.new()
		lbl_j.text = "Juicy"
		lbl_j.font_size = 44
		lbl_j.pixel_size = 0.0023
		lbl_j.modulate = Color("fff6d6")
		lbl_j.outline_size = 8
		lbl_j.outline_modulate = Color("b6821c")
		lbl_j.double_sided = false
		lbl_j.position = Vector3(0.0, -0.024, -0.208)
		lbl_j.rotation = Vector3(0.0, PI, 0.0)
		ba_pel.add_child(lbl_j)

	# ---- control joints (the dance styles write to these; sync() copies them to the bones)
	var jn := {}
	for nm in JOINTS:
		var n3 := Node3D.new(); n3.name = "c_" + nm; root.add_child(n3)
		jn[nm] = n3
	(jn["pelvis"] as Node3D).position = Vector3(0, 0.92, 0)
	(jn["leg_l"] as Node3D).position = Vector3(-hip_x, 0.92, 0)
	(jn["leg_r"] as Node3D).position = Vector3(hip_x, 0.92, 0)
	var d := {"root": root, "sk": sk, "mesh": mi, "style": style, "sc": sc, "side": side, "kind": "proc",
		"bi": bi, "tris": mb.I.size() / 3 + mg.I.size() / 3, "pen": has_pen}
	for nm in JOINTS: d[nm] = jn[nm]
	d["head_bone"] = b_hed; d["neck_bone"] = b_nek
	return d

# copy the control joints onto the bones (procedural dancers) - call once per frame after the dance pose is set
static func sync(dd: Dictionary, beat := 0.0) -> void:
	if str(dd.get("kind", "")) == "patrick":
		_sync_patrick(dd, beat); return
	if str(dd.get("kind", "")) != "proc": return
	var sk: Skeleton3D = dd["sk"]
	var bi: Dictionary = dd["bi"]
	for cn in BONE_OF:
		var n3: Node3D = dd[cn]
		var i: int = bi[BONE_OF[cn]]
		var q := n3.basis.get_rotation_quaternion()
		sk.set_bone_pose_rotation(i, q)
		if cn == "pelvis":
			sk.set_bone_pose_position(i, n3.position)
	var hq := (dd["head"] as Node3D).basis.get_rotation_quaternion()
	sk.set_bone_pose_rotation(int(dd["head_bone"]), Quaternion().slerp(hq, 0.62))
	sk.set_bone_pose_rotation(int(dd["neck_bone"]), Quaternion().slerp(hq, 0.38))


# ------------------------------------------------------------------------------------------------ undead Patrick
# patrick_undead.glb = Greg's Patrick decimated to <= 50k faces (tools/pillar_dancers/make_undead_patrick.py), grey-green and
# dead; faces +Z at rest, 1.75 m. His 90-bone rig is driven by the SAME control joints as the procedural dancers: a control
# joint's rotation is an increment in dancer space, so the bone pose is that rotation conjugated by the bone's global rest basis
# (pose = G^-1 * delta * G); that makes the dance styles work whatever the bone's local axes are.
const PATRICK_GLB := "res://art/patrick_undead.glb"
const PAT_SCALE := 1.10
const PAT_MAP := {   # control joint -> [[bone base name, share of the rotation], ...]; the l/r bones are told apart by rest x
	"torso": [["spine", 0.35], ["chest", 0.35], ["chest_up", 0.30]],
	"head": [["neck", 0.38], ["head", 0.62]],
	"arm": [["upperarm", 1.0]], "elbow": [["forearm", 1.0]], "hand": [["hand", 1.0]],
	"leg": [["thigh", 1.0]], "knee": [["shin", 1.0]], "ankle": [["foot", 1.0]],
}

static func build_patrick(parent: Node3D, style: int, side: float) -> Dictionary:
	var ps = load(PATRICK_GLB)
	if ps == null or not (ps is PackedScene): return {}
	var root := Node3D.new(); root.name = "Dancer"; parent.add_child(root)
	var inst: Node3D = (ps as PackedScene).instantiate()
	root.add_child(inst)
	var sks := inst.find_children("*", "Skeleton3D", true, false)
	if sks.is_empty():
		root.queue_free(); return {}
	var sk: Skeleton3D = sks[0]
	var rel := Basis.IDENTITY
	var nd: Node = sk
	while nd != null and nd != root:
		rel = (nd as Node3D).basis * rel
		nd = nd.get_parent()
	var bones := {}                     # bone name -> {i, G (global rest basis in dancer space), p (parent idx)}
	for i in sk.get_bone_count():
		# the glb's initial POSE differs from its bone rest (A-pose vs rest), so every delta is applied on top of that initial
		# pose: H = parent's reference global * the bone's rest = reference global * pose^-1 (dancer space)
		var gp := sk.get_bone_global_pose(i).basis
		var p0 := sk.get_bone_pose_rotation(i)
		bones[sk.get_bone_name(i)] = {"i": i, "G": (rel * gp * Basis(p0.inverse())).orthonormalized(), "p": sk.get_bone_parent(i),
			"p0": p0, "pos0": sk.get_bone_pose_position(i), "x": sk.get_bone_global_pose(i).origin.x}
	# bone lists per control joint
	var drive := {}                     # control joint name -> Array[[bone name, share]]
	for key in PAT_MAP:
		for entry in PAT_MAP[key]:
			var base: String = entry[0]
			if key in ["torso", "head"]:
				if not bones.has(base): continue
				if not drive.has(key): drive[key] = []
				(drive[key] as Array).append([base, float(entry[1])])
			else:
				var lname := ""; var rname := ""
				for sfx in [".L", ".R", "_L", "_R", "_l", "_r"]:
					var bn: String = base + sfx
					if bones.has(bn):
						if float(bones[bn]["x"]) < 0.0: lname = bn
						else: rname = bn
				if lname != "":
					drive[key + "_l"] = [[lname, 1.0]]
				if rname != "":
					drive[key + "_r"] = [[rname, 1.0]]
	var jn := {}
	for nm in JOINTS:
		var n3 := Node3D.new(); n3.name = "c_" + nm; root.add_child(n3)
		jn[nm] = n3
	(jn["pelvis"] as Node3D).position = Vector3(0, 0.92, 0)
	(jn["leg_l"] as Node3D).position = Vector3(-0.15, 0.92, 0)
	(jn["leg_r"] as Node3D).position = Vector3(0.15, 0.92, 0)
	var tris := 0
	for m in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.mesh != null:
			for si in mi.mesh.get_surface_count():
				var a := mi.mesh.surface_get_arrays(si)
				if a.size() > Mesh.ARRAY_INDEX and a[Mesh.ARRAY_INDEX] != null: tris += (a[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
	var hips_i: int = bones["hips"]["i"] if bones.has("hips") else -1
	var d := {"root": root, "sk": sk, "kind": "patrick", "style": style, "sc": PAT_SCALE, "side": side, "bones": bones, "drive": drive,
		"hips": hips_i, "tris": tris, "inst": inst}
	if hips_i >= 0:
		d["hips_rest_pos"] = sk.get_bone_pose_position(hips_i)
		var hp: int = bones["hips"]["p"]
		d["hips_parent_G"] = (rel * sk.get_bone_global_pose(hp).basis).orthonormalized() if hp >= 0 else rel
	for nm in JOINTS: d[nm] = jn[nm]
	# optional extras (tail, mohawk, jaw): rest rotations kept so they can sway
	return d

static func _pose_from_delta(bb: Dictionary, delta: Quaternion) -> Quaternion:
	var gq := (bb["G"] as Basis).get_rotation_quaternion()
	return gq.inverse() * delta * gq * (bb["p0"] as Quaternion)

static func _sync_patrick(dd: Dictionary, beat: float) -> void:
	var sk: Skeleton3D = dd["sk"]
	var bones: Dictionary = dd["bones"]
	var drive: Dictionary = dd["drive"]
	var pel_q := ((dd["pelvis"] as Node3D).basis).get_rotation_quaternion()
	if int(dd["hips"]) >= 0:
		var hb: Dictionary = bones["hips"]
		sk.set_bone_pose_rotation(int(hb["i"]), _pose_from_delta(hb, pel_q))
		var dpos: Vector3 = (dd["pelvis"] as Node3D).position - Vector3(0, 0.92, 0)
		var pg: Basis = dd["hips_parent_G"]
		sk.set_bone_pose_position(int(hb["i"]), (dd["hips_rest_pos"] as Vector3) + pg.inverse() * dpos)
	for key in drive:
		var cn: String = key
		var q: Quaternion
		var is_leg := cn.begins_with("leg_")
		if cn == "torso" or cn == "head":
			q = ((dd[cn] as Node3D).basis).get_rotation_quaternion()
		else:
			q = ((dd[cn] as Node3D).basis).get_rotation_quaternion()
		if is_leg:
			q = pel_q.inverse() * q          # the legs hang off the hips bone here, but are independent of the pelvis in the dance code
		for entry in drive[key]:
			var bn: String = entry[0]
			var share: float = entry[1]
			var bb: Dictionary = bones[bn]
			var part := Quaternion().slerp(q, share) if share < 0.999 else q
			sk.set_bone_pose_rotation(int(bb["i"]), _pose_from_delta(bb, part))
	# undead extras: tail wag, mohawk sway, loose jaw clacking on the beat
	var wag := sin(beat * TAU * 0.5)
	for tn in ["tail", "tail_2", "tail_tip", "tail_end"]:
		if bones.has(tn):
			sk.set_bone_pose_rotation(int(bones[tn]["i"]), _pose_from_delta(bones[tn], Quaternion(Vector3.UP, 0.30 * wag)))
	var k := 0
	for mn in ["mohawk_1", "mohawk_2", "mohawk_3"]:
		if bones.has(mn):
			k += 1
			sk.set_bone_pose_rotation(int(bones[mn]["i"]), _pose_from_delta(bones[mn], Quaternion(Vector3.RIGHT, 0.10 * float(k) * sin(beat * TAU * 0.5 - 0.5 * float(k)))))
	if bones.has("jaw"):
		var jo := 0.20 + 0.18 * (0.5 + 0.5 * sin(beat * TAU))
		sk.set_bone_pose_rotation(int(bones["jaw"]["i"]), _pose_from_delta(bones["jaw"], Quaternion(Vector3.RIGHT, jo)))
