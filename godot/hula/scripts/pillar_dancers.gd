extends RefCounted
# Backup dancers for The Pillar of Jeff (user 2026-12-21: "way too low quality, double their quality and details ... use
# meshes and very primitive bone rigs so they can do full dance moves fluidly").
#
# Every dancer is ONE skinned ArrayMesh (a lit surface + a small unshaded glow surface) on a 16-bone Skeleton3D:
#   pelvis > torso > neck > head ; torso > arm_l/r > elbow_l/r > hand_l/r ; thigh_l/r > knee_l/r > ankle_l/r
# Limbs are smooth tubes whose vertices blend between the two bones at every joint (bend instead of intersecting boxes);
# heads, hands, boots, hair, hats and glasses are rigid ellipsoids / lathes weighted to one bone. All bones rest with an
# identity rotation, so a joint's pose rotation is a plain Euler rotation (same convention as the old Node3D joint rig that
# pillar.gd's dance styles still drive: they write to Node3D "control" joints, sync() copies those onto the bones).
#
# build() returns the dancer dictionary pillar.gd keeps in `dancers`. The undead Patrick dancer (a 50k-face decimated
# patrick.glb, see tools/pillar_dancers/make_undead_patrick.py) is built by build_patrick().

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

	# ellipsoid (UV sphere); `basis` tilts it, bone2/w2 lets a ball blend into a second bone (deltoids, ponytail roots)
	func ellipsoid(c: Vector3, r: Vector3, col: Color, bone: int, segs := 14, rings := 9, basis := Basis.IDENTITY, bone2 := -1, w2 := 0.0) -> void:
		var base := P.size()
		for ri in rings + 1:
			var th := PI * float(ri) / float(rings)
			for si in segs + 1:
				var ph := TAU * float(si) / float(segs)
				var d := Vector3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph))
				var p: Vector3 = basis * (d * r) + c
				var n: Vector3 = (basis * Vector3(d.x / r.x, d.y / r.y, d.z / r.z)).normalized()
				if bone2 >= 0 and w2 > 0.0:
					vtx(p, n, col, bone, 1.0 - w2, bone2, w2)
				else:
					vtx(p, n, col, bone, 1.0)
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

	# a vertical tube through rings (pts = centres, rad = Vector2(rx, rz), cols = per ring colour; a repeated y with a new
	# colour makes a hard colour edge). Bones: main, prev (blends in over the first 45 % of the length), next (last 45 %).
	func tube(pts: Array, rad: Array, cols: Array, main: int, prev := -1, next := -1, segs := 12, cap0 := true, cap1 := true) -> void:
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
			if prev >= 0: wp = 0.5 * (1.0 - smoothstep(0.0, 0.45, t))
			if next >= 0: wn = 0.5 * smoothstep(0.55, 1.0, t)
			var wm := 1.0 - wp - wn
			var r: Vector2 = rad[i]
			var dr := 0.0
			if i > 0 and i < n - 1:
				dr = (((rad[i + 1] as Vector2).x - (rad[i - 1] as Vector2).x) * 0.5) / maxf(absf(((pts[i + 1] as Vector3).y - (pts[i - 1] as Vector3).y)) * 0.5, 0.001)
			elif i == 0 and n > 1:
				dr = ((rad[1] as Vector2).x - r.x) / maxf(absf((pts[1] as Vector3).y - (pts[0] as Vector3).y), 0.001)
			elif n > 1:
				dr = (r.x - (rad[n - 2] as Vector2).x) / maxf(absf((pts[n - 1] as Vector3).y - (pts[n - 2] as Vector3).y), 0.001)
			var dir_y := signf(((pts[n - 1] as Vector3).y - (pts[0] as Vector3).y)) if n > 1 else -1.0
			for si in segs + 1:
				var ph := TAU * float(si) / float(segs)
				var cp := cos(ph); var sp := sin(ph)
				var p: Vector3 = (pts[i] as Vector3) + Vector3(cp * r.x, 0.0, sp * r.y)
				var nrm := Vector3(cp / maxf(r.x, 0.001), -dr * dir_y * 0.5, sp / maxf(r.y, 0.001)).normalized()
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
		# caps: a flat fan on the end rings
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

	# surface of revolution around +Y (hat brims, cones, crowns): prof = [Vector2(radius, y), ...] bottom -> top
	func lathe(c: Vector3, prof: Array, col: Color, bone: int, segs := 14) -> void:
		var base := P.size()
		var n := prof.size()
		for i in n:
			var pr: Vector2 = prof[i]
			var a: Vector2 = prof[maxi(i - 1, 0)]
			var b: Vector2 = prof[mini(i + 1, n - 1)]
			var tg := b - a
			var nr := Vector2(tg.y, -tg.x).normalized()      # outward normal in (radius, y)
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
	var sc := rng.randf_range(0.92, 1.1)
	var skin := Color(SKINS[rng.randi() % SKINS.size()])
	var skin_d := skin.darkened(0.12)
	var hair := _col(rng, HAIRS)
	var top_col := _col(rng, CAMP)
	var shirtless := rng.randf() < 0.4
	if shirtless: top_col = skin
	var short_col := _col(rng, CAMP)
	var boot_col := _col(rng, CAMP)
	var acc := _col(rng, CAMP)
	var wf := rng.randf_range(0.92, 1.14)
	var husky := rng.randf() < 0.28 and false      # the one belly in the troupe is the trashy mama (user 2026-12-21)
	if trashy:
		# the trashy, very pregnant mama: leopard tube top, bare belly with a navel ring, denim short-shorts, platform heels,
		# bleached teased hair with dark roots, huge gold hoops, heavy makeup, a bubblegum bubble, tramp stamp
		husky = true; shirtless = false
		wf = 1.10
		top_col = Color("ffd23a"); short_col = Color("5f8fd8"); boot_col = Color("ff2d9a"); acc = Color("ffd23a"); hair = Color("f2dd8e")
	var iris := Color(IRIS[rng.randi() % IRIS.size()])
	var lip := Color("e0356f")
	var dark := Color("16161c")

	# ---- skeleton (all rests are pure translations)
	var sk := Skeleton3D.new(); sk.name = "Skel"; root.add_child(sk)
	var bi := {}
	var defs := [
		["pelvis", "", Vector3(0, 0.92, 0)],
		["torso", "pelvis", Vector3(0, 0.20, 0)],
		["neck", "torso", Vector3(0, 0.48, 0)],
		["head", "neck", Vector3(0, 0.08, 0)],
		["arm_l", "torso", Vector3(-0.33 * wf, 0.47, 0)], ["elbow_l", "arm_l", Vector3(0, -0.34, 0)], ["hand_l", "elbow_l", Vector3(0, -0.32, 0)],
		["arm_r", "torso", Vector3(0.33 * wf, 0.47, 0)], ["elbow_r", "arm_r", Vector3(0, -0.34, 0)], ["hand_r", "elbow_r", Vector3(0, -0.32, 0)],
		["thigh_l", "", Vector3(-0.15, 0.92, 0)], ["knee_l", "thigh_l", Vector3(0, -0.46, 0)], ["ankle_l", "knee_l", Vector3(0, -0.40, 0)],
		["thigh_r", "", Vector3(0.15, 0.92, 0)], ["knee_r", "thigh_r", Vector3(0, -0.46, 0)], ["ankle_r", "knee_r", Vector3(0, -0.40, 0)],
	]
	var gpos := {}
	for d in defs:
		var nm: String = d[0]
		sk.add_bone(nm)
		var idx := sk.get_bone_count() - 1
		bi[nm] = idx
		var pn: String = d[1]
		if pn != "":
			sk.set_bone_parent(idx, int(bi[pn]))
			gpos[nm] = (gpos[pn] as Vector3) + (d[2] as Vector3)
		else:
			gpos[nm] = d[2] as Vector3
		sk.set_bone_rest(idx, Transform3D(Basis.IDENTITY, d[2] as Vector3))
	sk.reset_bone_poses()
	var b_pel: int = bi["pelvis"]; var b_tor: int = bi["torso"]; var b_nek: int = bi["neck"]; var b_hed: int = bi["head"]

	var mb := MB.new()          # lit
	var mg := MB.new()          # glow (unshaded)

	# ---- torso (waist -> shoulders), shorts hem colour edge at the waistband
	var tw := wf * (1.12 if husky else 1.0)
	var td := 1.22 if husky else 1.0
	var tp: Array = []; var tr: Array = []; var tc: Array = []
	var rings := [[0.93, 0.205, 0.135, short_col], [1.03, 0.19, 0.125, short_col], [1.03, 0.19, 0.125, top_col], [1.20, 0.215, 0.135, top_col],
		[1.38, 0.240, 0.150, top_col], [1.52, 0.262, 0.145, top_col], [1.63, 0.20, 0.115, top_col]]
	if trashy:
		rings = [[0.93, 0.205, 0.135, short_col], [1.03, 0.19, 0.125, short_col], [1.03, 0.19, 0.125, skin], [1.27, 0.215, 0.135, skin],
			[1.27, 0.225, 0.14, top_col], [1.38, 0.240, 0.150, top_col], [1.50, 0.255, 0.145, top_col], [1.52, 0.255, 0.145, skin], [1.63, 0.20, 0.115, skin]]
	for rg in rings:
		tp.append(Vector3(0, float(rg[0]), 0)); tr.append(Vector2(float(rg[1]) * tw, float(rg[2]) * td)); tc.append(rg[3])
	mb.tube(tp, tr, tc, b_tor, b_pel, -1, 16, false, true)
	if trashy:
		# big round pregnant belly (bare skin), navel ring, stretch lines; tube-top bust; leopard spots
		mb.ellipsoid(Vector3(0, 1.13, 0.115), Vector3(0.235, 0.205, 0.235), skin, b_tor, 18, 12, Basis.IDENTITY, b_pel, 0.18)
		mb.ellipsoid(Vector3(0, 1.10, 0.348), Vector3(0.024, 0.024, 0.010), Color("ffd23a"), b_tor, 8, 5)
		mb.ellipsoid(Vector3(0, 1.078, 0.352), Vector3(0.010, 0.010, 0.008), Color("ffd23a"), b_tor, 6, 4)
		for sxx: float in [-1.0, 1.0]:
			mb.ellipsoid(Vector3(0.100 * sxx, 1.40, 0.095), Vector3(0.100, 0.085, 0.085), top_col, b_tor, 12, 8)
		for k in 34:
			var an := rng.randf_range(-1.25, 1.25); var yy := rng.randf_range(1.29, 1.49)
			mb.ellipsoid(Vector3(sin(an) * 0.262 * wf, yy, cos(an) * 0.158 + 0.010), Vector3(0.032, 0.022, 0.008), Color("1a0c06"), b_tor, 6, 4, Basis(Vector3(0, 1, 0), an))
		for k in 7:                                                    # lower-back tattoo (tramp stamp)
			var tx := (float(k) - 3.0) * 0.030
			mb.ellipsoid(Vector3(tx, 1.02 + 0.016 * (3.0 - absf(float(k) - 3.0)), -0.128), Vector3(0.014, 0.014, 0.006), Color("2b3a8f"), b_tor, 6, 4)
		mb.ellipsoid(Vector3(0, 1.06, -0.130), Vector3(0.022, 0.04, 0.006), Color("2b3a8f"), b_tor, 6, 4)
	elif husky:
		mb.ellipsoid(Vector3(0, 1.10, 0.09), Vector3(0.23 * wf, 0.20, 0.17), top_col, b_tor, 14, 8)
	if shirtless:                                   # pecs + shoulder line + abs hint
		for sx: float in [-1.0, 1.0]:
			mb.ellipsoid(Vector3(0.095 * wf * sx, 1.43, 0.11), Vector3(0.085, 0.065, 0.05), skin.lightened(0.05), b_tor, 10, 7)
			mb.ellipsoid(Vector3(0.095 * wf * sx, 1.405, 0.158), Vector3(0.016, 0.012, 0.008), skin_d, b_tor, 6, 4)
		mb.ellipsoid(Vector3(0, 1.12, 0.12 * td), Vector3(0.012, 0.012, 0.008), skin_d, b_tor, 6, 4)
		for hs: float in [-1.0, 1.0]:                      # suspender straps / harness
			mb.box(Vector3(0.14 * wf * hs, 1.36, 0.115 * td + 0.012), Vector3(0.045, 0.34, 0.012), dark, b_tor)
		mb.box(Vector3(0, 1.45, 0.14 * td + 0.016), Vector3(0.30 * wf, 0.05, 0.012), acc, b_tor)
	else:
		if rng.randf() < 0.6:                       # chest stripe
			mb.box(Vector3(0, 1.43, 0.14 * td + 0.014), Vector3(0.44 * tw, 0.075, 0.012), acc, b_tor)
		if rng.randf() < 0.45:                      # heart / star patch
			mb.ellipsoid(Vector3(0, 1.30, 0.148 * td), Vector3(0.055, 0.055, 0.012), acc.lightened(0.15), b_tor, 10, 6)
	# belt + buckle
	mb.tube([Vector3(0, 0.995, 0), Vector3(0, 1.045, 0)], [Vector2(0.195 * tw, 0.130 * td), Vector2(0.195 * tw, 0.130 * td)], [acc, acc], b_tor, b_pel, -1, 16, false, false)
	mb.box(Vector3(0, 1.02, 0.135 * td + 0.012), Vector3(0.07, 0.055, 0.02), Color("ffd23a"), b_tor)

	# ---- hips + booty (two cheeks)
	var hp: Array = [Vector3(0, 0.80, 0), Vector3(0, 0.88, 0), Vector3(0, 0.97, 0)]
	mb.tube(hp, [Vector2(0.17 * wf, 0.120), Vector2(0.205 * wf, 0.14), Vector2(0.20 * wf, 0.135)], [short_col, short_col, short_col], b_pel, -1, b_tor, 16, true, false)
	for sx: float in [-1.0, 1.0]:
		mb.ellipsoid(Vector3(0.082 * wf * sx, 0.90, -0.105), Vector3(0.092, 0.105, 0.098), short_col, b_pel, 12, 8)

	# ---- neck + chain
	mb.tube([Vector3(0, 1.58, 0), Vector3(0, 1.66, 0), Vector3(0, 1.72, 0)], [Vector2(0.070, 0.068), Vector2(0.060, 0.058), Vector2(0.060, 0.058)], [skin, skin, skin], b_nek, b_tor, b_hed, 10, false, false)
	if trashy:
		for ci in 3:
			var cy := 1.575 - 0.03 * float(ci)
			mb.tube([Vector3(0, cy, 0), Vector3(0, cy + 0.014, 0)], [Vector2(0.088 + 0.010 * float(ci), 0.084 + 0.010 * float(ci)), Vector2(0.088 + 0.010 * float(ci), 0.084 + 0.010 * float(ci))], [Color("ffd23a"), Color("ffd23a")], b_tor, -1, -1, 14, false, false)
		mb.ellipsoid(Vector3(0, 1.47, 0.155), Vector3(0.032, 0.040, 0.012), Color("ffd23a"), b_tor, 8, 5)
	elif rng.randf() < 0.55:
		mb.tube([Vector3(0, 1.585, 0), Vector3(0, 1.62, 0)], [Vector2(0.084, 0.082), Vector2(0.084, 0.082)], [acc, acc], b_nek, -1, -1, 12, false, false)
		mb.ellipsoid(Vector3(0, 1.50, 0.15), Vector3(0.028, 0.028, 0.012), Color("ffd23a"), b_tor, 8, 5)

	# ---- legs
	for sd in ["l", "r"]:
		var sx := -1.0 if sd == "l" else 1.0
		var bt: int = bi["thigh_" + sd]; var bk: int = bi["knee_" + sd]; var ba: int = bi["ankle_" + sd]
		var hx := 0.15 * sx
		mb.tube([Vector3(hx, 0.96, 0), Vector3(hx, 0.74, 0), Vector3(hx, 0.74, 0), Vector3(hx, 0.60, 0), Vector3(hx, 0.46, 0)],
			[Vector2(0.112, 0.112), Vector2(0.094, 0.098), Vector2(0.094, 0.098), Vector2(0.082, 0.084), Vector2(0.070, 0.072)],
			[short_col, short_col, skin, skin, skin], bt, b_pel, bk, 12, false, false)
		# shin + calf + sock band + boot shaft
		mb.tube([Vector3(hx, 0.46, 0), Vector3(hx, 0.34, -0.006), Vector3(hx, 0.22, 0), Vector3(hx, 0.22, 0), Vector3(hx, 0.18, 0), Vector3(hx, 0.18, 0), Vector3(hx, 0.10, 0)],
			[Vector2(0.068, 0.070), Vector2(0.070, 0.074), Vector2(0.052, 0.054), Vector2(0.056, 0.058), Vector2(0.056, 0.058), Vector2(0.060, 0.062), Vector2(0.052, 0.060)],
			[skin, skin, skin, acc, acc, boot_col, boot_col], bk, bt, ba, 12, false, true)
		# foot: boot body, toe cap, heel, sole
		mb.ellipsoid(Vector3(hx, 0.055, 0.045), Vector3(0.056, 0.05, 0.115), boot_col, ba, 12, 8)
		mb.ellipsoid(Vector3(hx, 0.045, 0.125), Vector3(0.05, 0.038, 0.055), boot_col.lightened(0.08), ba, 10, 6)
		mb.box(Vector3(hx, 0.012, 0.045), Vector3(0.115, 0.024, 0.27), dark, ba)
		if trashy:
			mb.box(Vector3(hx, 0.045, 0.06), Vector3(0.12, 0.05, 0.25), boot_col.darkened(0.25), ba)      # platform
			mb.box(Vector3(hx, 0.03, -0.08), Vector3(0.05, 0.07, 0.05), dark, ba)                       # stiletto heel
			mb.ellipsoid(Vector3(hx, 0.09, 0.0), Vector3(0.062, 0.012, 0.062), Color("ffd23a"), bk, 10, 4)      # anklet
		mb.box(Vector3(hx, 0.028, -0.07), Vector3(0.105, 0.032, 0.06), dark, ba)
		mb.ellipsoid(Vector3(hx, 0.115, 0.07), Vector3(0.04, 0.012, 0.045), acc, ba, 8, 4)    # tongue / bow

	# ---- arms: deltoid, sleeve (short or long), forearm, wristband, hand + thumb + fingers
	var long_sleeve := rng.randf() < 0.2 and not shirtless
	for sd in ["l", "r"]:
		var sx := -1.0 if sd == "l" else 1.0
		var ba2: int = bi["arm_" + sd]; var be: int = bi["elbow_" + sd]; var bh: int = bi["hand_" + sd]
		var ax := 0.33 * wf * sx
		var sleeve := skin if shirtless else top_col
		mb.ellipsoid(Vector3(ax, 1.575, 0), Vector3(0.078, 0.080, 0.078), sleeve, ba2, 12, 8, Basis.IDENTITY, b_tor, 0.35)
		var cut := 1.40 if not long_sleeve else 1.24
		mb.tube([Vector3(ax, 1.58, 0), Vector3(ax, cut, 0), Vector3(ax, cut, 0), Vector3(ax, 1.25, 0)],
			[Vector2(0.077, 0.079), Vector2(0.068, 0.070), Vector2(0.068, 0.070), Vector2(0.058, 0.059)],
			[sleeve, sleeve, skin if not long_sleeve else sleeve, skin if not long_sleeve else sleeve], ba2, b_tor, be, 10, false, false)
		var fa := Color("ffffff") if false else (sleeve if long_sleeve else skin)
		mb.tube([Vector3(ax, 1.25, 0), Vector3(ax, 1.10, 0), Vector3(ax, 0.98, 0), Vector3(ax, 0.98, 0), Vector3(ax, 0.945, 0)],
			[Vector2(0.056, 0.057), Vector2(0.052, 0.054), Vector2(0.040, 0.042), Vector2(0.045, 0.046), Vector2(0.045, 0.046)],
			[fa, fa, fa, acc, acc], be, ba2, bh, 10, false, false)
		# hand (flat palm, thumb, 4 fingers)
		var hy := 0.93
		mb.ellipsoid(Vector3(ax, hy - 0.045, 0), Vector3(0.044, 0.056, 0.022), skin, bh, 10, 6)
		mb.ellipsoid(Vector3(ax - 0.040 * sx, hy - 0.03, 0.012), Vector3(0.016, 0.034, 0.016), skin, bh, 8, 5, Basis(Vector3(0, 0, 1), 0.5 * sx))
		for f in 4:
			var fxo := (-0.03 + 0.02 * float(f)) * sx
			mb.ellipsoid(Vector3(ax + fxo * 0.9, hy - 0.115 - (0.004 if f == 1 or f == 2 else 0.0), 0.0), Vector3(0.0115, 0.036 + (0.006 if f == 1 or f == 2 else 0.0), 0.0125), skin, bh, 7, 5)

	# ---- head, face, ears
	var hc := Vector3(0, 1.84, 0.0)
	var hrx := 0.150; var hry := 0.172; var hrz := 0.158
	mb.ellipsoid(hc, Vector3(hrx, hry, hrz), skin, b_hed, 20, 14)
	mb.ellipsoid(hc + Vector3(0, -0.095, 0.045), Vector3(0.100, 0.075, 0.095), skin, b_hed, 12, 8)          # jaw / chin
	for ex: float in [-1.0, 1.0]:
		mb.ellipsoid(hc + Vector3(0.148 * ex, -0.005, -0.012), Vector3(0.018, 0.042, 0.030), skin_d, b_hed, 8, 6)
		mb.ellipsoid(hc + Vector3(0.150 * ex, -0.005, -0.004), Vector3(0.010, 0.026, 0.018), skin.darkened(0.25), b_hed, 6, 4)
		var ex2 := 0.062 * ex; var ey := 0.035
		var ez := _hz(hrx, hry, hrz, ex2, ey)
		mb.ellipsoid(hc + Vector3(ex2, ey, ez - 0.006), Vector3(0.033, 0.039, 0.022), Color("ffffff"), b_hed, 10, 7)
		mb.ellipsoid(hc + Vector3(ex2, ey - 0.002, ez + 0.011), Vector3(0.019, 0.022, 0.012), iris, b_hed, 9, 6)
		mb.ellipsoid(hc + Vector3(ex2, ey - 0.002, ez + 0.020), Vector3(0.009, 0.011, 0.006), Color("050508"), b_hed, 7, 5)
		mb.ellipsoid(hc + Vector3(ex2 + 0.006 * ex, ey + 0.01, ez + 0.024), Vector3(0.004, 0.004, 0.003), Color("ffffff"), b_hed, 5, 4)
		mb.ellipsoid(hc + Vector3(ex2, ey + 0.047, ez + 0.002), Vector3(0.040, 0.008, 0.010), hair, b_hed, 8, 5, Basis(Vector3(0, 0, 1), -0.18 * ex))   # brow
		var cz := _hz(hrx, hry, hrz, 0.095 * ex, -0.045)
		mb.ellipsoid(hc + Vector3(0.095 * ex, -0.045, cz - 0.002), Vector3(0.030, 0.018, 0.008), Color("ff7fa8").lerp(skin, 0.45), b_hed, 8, 5)   # blush
	var nz := _hz(hrx, hry, hrz, 0.0, -0.025)
	mb.ellipsoid(hc + Vector3(0, -0.028, nz + 0.004), Vector3(0.023, 0.030, 0.028), skin.lightened(0.04), b_hed, 10, 7)
	mb.ellipsoid(hc + Vector3(-0.011, -0.052, nz + 0.012), Vector3(0.007, 0.006, 0.006), skin_d, b_hed, 6, 4)
	mb.ellipsoid(hc + Vector3(0.011, -0.052, nz + 0.012), Vector3(0.007, 0.006, 0.006), skin_d, b_hed, 6, 4)
	var mz := _hz(hrx, hry, hrz, 0.0, -0.092)
	mb.ellipsoid(hc + Vector3(0, -0.092, mz - 0.002), Vector3(0.046, 0.016, 0.012), Color("2a0a14"), b_hed, 10, 6)            # open grin
	mb.ellipsoid(hc + Vector3(0, -0.086, mz + 0.003), Vector3(0.036, 0.006, 0.006), Color("ffffff"), b_hed, 8, 4)            # teeth
	mb.ellipsoid(hc + Vector3(0, -0.103, mz + 0.002), Vector3(0.036, 0.009, 0.009), lip, b_hed, 8, 5)
	mb.ellipsoid(hc + Vector3(0, -0.077, mz + 0.002), Vector3(0.038, 0.008, 0.009), lip, b_hed, 8, 5)
	if rng.randf() < 0.3:                                                                                                    # beauty mark
		mb.ellipsoid(hc + Vector3(0.05, -0.06, _hz(hrx, hry, hrz, 0.05, -0.06) + 0.002), Vector3(0.006, 0.006, 0.004), dark, b_hed, 5, 4)
	if rng.randf() < 0.28:                                                                                                   # moustache
		mb.ellipsoid(hc + Vector3(0, -0.068, mz + 0.004), Vector3(0.050, 0.010, 0.010), hair.darkened(0.2), b_hed, 8, 4)

	if trashy:
		for mx: float in [-1.0, 1.0]:
			var mex := 0.062 * mx; var mez := _hz(hrx, hry, hrz, mex, 0.062)
			mb.ellipsoid(hc + Vector3(mex, 0.062, mez + 0.004), Vector3(0.046, 0.022, 0.010), Color("3bd6ff"), b_hed, 10, 5, Basis(Vector3(0, 0, 1), -0.25 * mx))   # eyeshadow
			mb.ellipsoid(hc + Vector3(mex, 0.072, _hz(hrx, hry, hrz, mex, 0.072) + 0.006), Vector3(0.042, 0.007, 0.007), Color("050508"), b_hed, 8, 4, Basis(Vector3(0, 0, 1), 0.3 * mx))   # lashes
			mb.ellipsoid(hc + Vector3(mex + 0.03 * mx, 0.05, mez), Vector3(0.012, 0.004, 0.006), Color("050508"), b_hed, 5, 4, Basis(Vector3(0, 0, 1), -0.7 * mx))
		mb.ellipsoid(hc + Vector3(0, -0.092, mz + 0.012), Vector3(0.060, 0.026, 0.016), Color("ff2d9a"), b_hed, 10, 6)         # glossy hot-pink lips
		mb.ellipsoid(hc + Vector3(0.02, -0.088, mz + 0.045), Vector3(0.052, 0.052, 0.052), Color("ff8fc8"), b_hed, 12, 8)      # bubblegum bubble
		mb.ellipsoid(hc + Vector3(0.036, -0.074, mz + 0.072), Vector3(0.012, 0.008, 0.005), Color("ffffff"), b_hed, 5, 4)
	# ---- hair (varied)
	var hstyle := rng.randi_range(0, 6)
	if trashy: hstyle = 7
	match hstyle:
		0:   # quiff
			mb.ellipsoid(hc + Vector3(0, 0.07, -0.03), Vector3(hrx + 0.012, hry * 0.78, hrz + 0.012), hair, b_hed, 16, 8)
			mb.ellipsoid(hc + Vector3(0, 0.15, 0.09), Vector3(0.115, 0.06, 0.085), hair, b_hed, 12, 6, Basis(Vector3(1, 0, 0), -0.4))
		1:   # afro
			mb.ellipsoid(hc + Vector3(0, 0.10, -0.03), Vector3(0.235, 0.225, 0.225), hair, b_hed, 18, 11)
		2:   # bob
			mb.ellipsoid(hc + Vector3(0, 0.07, -0.03), Vector3(hrx + 0.014, hry * 0.8, hrz + 0.014), hair, b_hed, 16, 8)
			for hx2: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.135 * hx2, -0.07, -0.03), Vector3(0.05, 0.13, 0.11), hair, b_hed, 10, 7)
			mb.ellipsoid(hc + Vector3(0, -0.04, -0.105), Vector3(0.13, 0.14, 0.06), hair, b_hed, 12, 7)
		3:   # mohawk
			for k in 7:
				var yy := 0.17 - 0.012 * float(k)
				var zz := 0.07 - 0.032 * float(k)
				mb.ellipsoid(hc + Vector3(0, yy + 0.04, zz), Vector3(0.020, 0.07 - 0.004 * float(k), 0.034), hair, b_hed, 8, 6)
			mb.ellipsoid(hc + Vector3(0, 0.06, -0.03), Vector3(hrx + 0.006, hry * 0.7, hrz + 0.006), hair.darkened(0.45), b_hed, 14, 6)
		4:   # long ponytail (blends into the neck + torso so it swings)
			mb.ellipsoid(hc + Vector3(0, 0.07, -0.03), Vector3(hrx + 0.012, hry * 0.78, hrz + 0.012), hair, b_hed, 16, 8)
			mb.tube([hc + Vector3(0, 0.02, -0.15), hc + Vector3(0, -0.10, -0.20), hc + Vector3(0, -0.28, -0.20), hc + Vector3(0, -0.46, -0.17)],
				[Vector2(0.045, 0.045), Vector2(0.050, 0.050), Vector2(0.046, 0.046), Vector2(0.020, 0.020)], [hair, hair, hair, hair], b_hed, -1, b_nek, 8, true, true)
			mb.ellipsoid(hc + Vector3(0, 0.02, -0.16), Vector3(0.035, 0.035, 0.035), acc, b_hed, 8, 5)
		5:   # twin buns
			mb.ellipsoid(hc + Vector3(0, 0.07, -0.03), Vector3(hrx + 0.012, hry * 0.78, hrz + 0.012), hair, b_hed, 16, 8)
			for hx3: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.10 * hx3, 0.19, -0.03), Vector3(0.062, 0.062, 0.062), hair, b_hed, 10, 7)
				mb.ellipsoid(hc + Vector3(0.10 * hx3, 0.165, -0.03), Vector3(0.035, 0.014, 0.035), acc, b_hed, 8, 4)
		7:   # trashy: huge teased bleached bouffant, dark roots, scrunchie, hoop earrings
			mb.ellipsoid(hc + Vector3(0, 0.075, -0.02), Vector3(hrx + 0.010, hry * 0.74, hrz + 0.008), Color("3a2412"), b_hed, 16, 8)   # roots
			mb.ellipsoid(hc + Vector3(0, 0.15, -0.06), Vector3(0.215, 0.20, 0.20), hair, b_hed, 18, 10)
			mb.ellipsoid(hc + Vector3(0, 0.30, -0.02), Vector3(0.16, 0.12, 0.15), hair.lightened(0.1), b_hed, 14, 8)
			mb.ellipsoid(hc + Vector3(0, -0.02, -0.15), Vector3(0.20, 0.22, 0.10), hair, b_hed, 14, 8, Basis.IDENTITY, b_nek, 0.25)
			for hx5: float in [-1.0, 1.0]:
				mb.ellipsoid(hc + Vector3(0.165 * hx5, 0.0, -0.03), Vector3(0.05, 0.12, 0.10), hair, b_hed, 10, 7)
				mb.ellipsoid(hc + Vector3(0.105 * hx5, 0.115, 0.12), Vector3(0.05, 0.03, 0.03), hair, b_hed, 8, 5, Basis(Vector3(0, 0, 1), 0.9 * hx5))   # curtain bangs
			mb.ellipsoid(hc + Vector3(0, 0.25, -0.13), Vector3(0.05, 0.05, 0.05), Color("39ff6a"), b_hed, 10, 6)      # neon scrunchie
			for hx6: float in [-1.0, 1.0]:                                                                           # huge gold hoops
				for k in 14:
					var an2 := TAU * float(k) / 14.0
					mb.ellipsoid(hc + Vector3(0.238 * hx6, -0.12 + cos(an2) * 0.075, sin(an2) * 0.075 - 0.01), Vector3(0.011, 0.011, 0.011), Color("ffd23a"), b_hed, 5, 4)
		_:   # spiky
			mb.ellipsoid(hc + Vector3(0, 0.07, -0.03), Vector3(hrx + 0.010, hry * 0.75, hrz + 0.010), hair, b_hed, 14, 7)
			for k in 9:
				var an := TAU * float(k) / 9.0
				var dir := Vector3(cos(an) * 0.6, 1.0, sin(an) * 0.6).normalized()
				var bas := Basis(Vector3(dir.z, 0, -dir.x).normalized() if absf(dir.x) + absf(dir.z) > 0.01 else Vector3.RIGHT, acos(dir.y))
				mb.ellipsoid(hc + Vector3(cos(an) * 0.08, 0.20, sin(an) * 0.08 - 0.02), Vector3(0.026, 0.075, 0.026), hair, b_hed, 6, 5, bas)

	# ---- sunglasses + hats
	if not trashy and rng.randf() < 0.55:
		var gz := _hz(hrx, hry, hrz, 0.062, 0.035) + 0.012
		for gx: float in [-1.0, 1.0]:
			mb.ellipsoid(hc + Vector3(0.062 * gx, 0.035, gz), Vector3(0.044, 0.036, 0.012), Color("0e0e16"), b_hed, 10, 5)
			mb.ellipsoid(hc + Vector3(0.062 * gx, 0.035, gz - 0.004), Vector3(0.050, 0.042, 0.008), acc, b_hed, 10, 5)
		mb.box(hc + Vector3(0, 0.04, gz - 0.002), Vector3(0.05, 0.010, 0.010), acc, b_hed)
		mb.box(hc + Vector3(0, 0.043, -0.0), Vector3(0.31, 0.010, 0.010), acc, b_hed)
	var hat := rng.randi_range(0, 5)
	if trashy: hat = 0
	var ht := hc + Vector3(0, 0.0, 0)
	match hat:
		1:   # sombrero
			mb.lathe(ht + Vector3(0, 0.145, 0), [Vector2(0.26, 0.0), Vector2(0.50, -0.005), Vector2(0.52, 0.010), Vector2(0.50, 0.025), Vector2(0.24, 0.025)], acc, b_hed, 20)
			mb.lathe(ht + Vector3(0, 0.145, 0), [Vector2(0.19, 0.025), Vector2(0.16, 0.12), Vector2(0.10, 0.20), Vector2(0.0, 0.215)], acc, b_hed, 14)
			mb.lathe(ht + Vector3(0, 0.145, 0), [Vector2(0.185, 0.04), Vector2(0.195, 0.06), Vector2(0.17, 0.075)], Color("ffd23a"), b_hed, 14)
		2:   # baseball cap
			mb.ellipsoid(ht + Vector3(0, 0.14, -0.015), Vector3(0.162, 0.10, 0.168), acc, b_hed, 14, 7)
			mb.ellipsoid(ht + Vector3(0, 0.105, 0.15), Vector3(0.12, 0.012, 0.11), acc.darkened(0.15), b_hed, 12, 4)
			mb.ellipsoid(ht + Vector3(0, 0.235, -0.015), Vector3(0.018, 0.012, 0.018), Color("ffd23a"), b_hed, 6, 4)
		3:   # party cone
			mb.lathe(ht + Vector3(0, 0.15, 0), [Vector2(0.14, 0.0), Vector2(0.10, 0.12), Vector2(0.05, 0.25), Vector2(0.0, 0.34)], acc, b_hed, 12)
			mb.ellipsoid(ht + Vector3(0, 0.50, 0), Vector3(0.055, 0.055, 0.055), Color("ffd23a"), b_hed, 8, 6)
			mb.lathe(ht + Vector3(0, 0.15, 0), [Vector2(0.141, 0.0), Vector2(0.138, 0.012)], Color("ffd23a"), b_hed, 12)
		4:   # beret
			mb.ellipsoid(ht + Vector3(0.025, 0.16, -0.02), Vector3(0.20, 0.06, 0.19), dark, b_hed, 16, 6)
			mb.ellipsoid(ht + Vector3(0.025, 0.215, -0.02), Vector3(0.018, 0.016, 0.018), dark, b_hed, 6, 4)
		5:   # bunny headband
			mb.lathe(ht + Vector3(0, 0.155, 0), [Vector2(0.160, 0.0), Vector2(0.163, 0.020)], acc, b_hed, 18)
			for hx4: float in [-1.0, 1.0]:
				mb.ellipsoid(ht + Vector3(0.075 * hx4, 0.31, 0.0), Vector3(0.040, 0.15, 0.022), acc, b_hed, 8, 7, Basis(Vector3(0, 0, 1), -0.12 * hx4))
				mb.ellipsoid(ht + Vector3(0.075 * hx4, 0.31, 0.014), Vector3(0.022, 0.10, 0.010), Color("ff9fc8"), b_hed, 8, 6, Basis(Vector3(0, 0, 1), -0.12 * hx4))
			mb.ellipsoid(ht + Vector3(0, 0.17, 0.06), Vector3(0.05, 0.04, 0.04), Color("ff69c8"), b_hed, 8, 5)

	# ---- glow-stick (unshaded surface)
	var pen_col := Color(["ff2d6f", "ffd23a", "3bd6ff", "4dff6a", "ff8a1f", "ff69f0", "ffffff"][rng.randi() % 7])
	var has_pen := style != 4 and rng.randf() < 0.72 and not trashy
	var pen_side: String = "r" if rng.randf() < 0.5 else "l"
	if has_pen:
		var pbone: int = bi["hand_" + pen_side]
		var px := (0.33 * wf) * (1.0 if pen_side == "r" else -1.0)
		mg.tube([Vector3(px, 0.99, 0.03), Vector3(px, 0.62, 0.03)], [Vector2(0.026, 0.026), Vector2(0.026, 0.026)], [pen_col, pen_col], pbone, -1, -1, 8, true, true)
		mb.tube([Vector3(px, 0.99, 0.03), Vector3(px, 0.95, 0.03)], [Vector2(0.034, 0.034), Vector2(0.034, 0.034)], [dark, dark], pbone, -1, -1, 8, true, true)
		mb.tube([Vector3(px, 0.64, 0.03), Vector3(px, 0.61, 0.03)], [Vector2(0.032, 0.032), Vector2(0.032, 0.032)], [dark, dark], pbone, -1, -1, 8, true, true)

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

	# ---- control joints (the dance styles write to these; sync() copies them to the bones)
	var jn := {}
	for nm in JOINTS:
		var n3 := Node3D.new(); n3.name = "c_" + nm; root.add_child(n3)
		jn[nm] = n3
	(jn["pelvis"] as Node3D).position = Vector3(0, 0.92, 0)
	(jn["leg_l"] as Node3D).position = Vector3(-0.15, 0.92, 0)
	(jn["leg_r"] as Node3D).position = Vector3(0.15, 0.92, 0)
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
