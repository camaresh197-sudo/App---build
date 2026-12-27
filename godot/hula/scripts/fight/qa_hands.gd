extends RefCounted
# How deep hands and forearms go into a body, measured on the skinned meshes themselves (qa.gd, mode "hands").
const SKIP := ["Fur", "Hair", "FX", "Head", "sombrero", "hair_side", "hair_top", "head_12_skinned", "neck_code_skinned"]
var parts := {}      # who -> [{mi, sk, v, b, w, bind, kind (per vertex), tri: {kind: indices}}]

static func kind(n: String) -> String:
	for q in [["hand", ["hand", "fg", "fh", "thumb", "thtip", "index", "middle", "ring_", "pinky"]], ["fore", ["fore", "lowerarm", "elbow"]], ["arm", ["uarm", "upperarm", "shoulder", "clav"]], ["thigh", ["thigh", "hip_"]], ["shin", ["shin", "calf", "knee"]], ["foot", ["foot", "ball", "toe", "ankle"]], ["head", ["head", "neck", "jaw", "hair", "eye"]]]:
		for s in q[1]: if n.begins_with(s): return q[0]
	return "trunk"

func _init(L) -> void:
	for t in [L.hero, L.jake]:
		var out := []
		for mi in t.rig.meshes():
			if mi.skin == null or not mi.is_visible_in_tree() or String(mi.name) in SKIP: continue
			var sk := mi.get_node(mi.skeleton) as Skeleton3D; var K := []; var bind := []
			for i in mi.skin.get_bind_count():
				var bn: String = mi.skin.get_bind_name(i); var bi: int = sk.find_bone(bn) if bn != "" else mi.skin.get_bind_bone(i)
				bind.append([bi, mi.skin.get_bind_pose(i)]); K.append(kind(sk.get_bone_name(bi)) + ("_l" if sk.get_bone_name(bi).contains("_l") else "_r" if sk.get_bone_name(bi).contains("_r") else ""))
			for s in mi.mesh.get_surface_count():
				var a: Array = mi.mesh.surface_get_arrays(s); var v: PackedVector3Array = a[0]; var b: PackedInt32Array = a[10]; var w: PackedFloat32Array = a[11]; var n := b.size() / v.size(); var ks := PackedStringArray(); var use := {}
				for i in v.size():
					var top := 0
					for k in n: if w[i * n + k] > w[i * n + top]: top = k
					ks.append(K[b[i * n + top]]); (use.get_or_add(ks[i], []) as Array).append(i)
				var tri := {}; var ix: PackedInt32Array = a[12] if a[12] != null else PackedInt32Array(range(v.size()))
				for i in range(0, ix.size(), 3): var k: String = ks[ix[i]]; (tri.get_or_add(k, []) as Array).append_array([ix[i], ix[i + 1], ix[i + 2]])
				out.append({"mi": mi, "sk": sk, "v": v, "b": b, "w": w, "n": n, "bind": bind, "use": use, "tri": tri, "name": String(mi.name)})
		parts[t.who] = out

func _mats(p: Dictionary) -> Array:
	var g: Transform3D = p.sk.global_transform; var out := []
	for q in p.bind: out.append(g * p.sk.get_bone_global_pose(q[0]) * (q[1] as Transform3D))
	return out
func _at(p: Dictionary, M: Array, i: int) -> Vector3:
	var o := Vector3.ZERO; var n: int = p.n
	for k in n:
		var w: float = p.w[i * n + k]
		if w > 0.0: o += (M[p.b[i * n + k]] as Transform3D) * (p.v[i] as Vector3) * w
	return o
func points(who: String, k: String, step := 1) -> PackedVector3Array:
	var out := PackedVector3Array()
	for p in parts[who]:
		if not p.use.has(k): continue
		var M := _mats(p); var u: Array = p.use[k]
		for i in range(0, u.size(), step): out.append(_at(p, M, u[i]))
	return out
func shell(who: String, k: String) -> TriangleMesh:
	var f := PackedVector3Array()
	for p in parts[who]:
		if not p.tri.has(k): continue
		var M := _mats(p); var seen := {}
		for i in p.tri[k]:
			if not seen.has(i): seen[i] = _at(p, M, i)
			f.append(seen[i])
	var t := TriangleMesh.new(); return t if f.size() > 8 and t.create_from_faces(f) else null

# how far c has to go to get out of the shell round the axis a-b: 0 if it is outside
static func depth(t: TriangleMesh, pts: PackedVector3Array, a: Vector3, b: Vector3, c: Vector3) -> float:
	var q := Geometry3D.get_closest_point_to_segment(c, a, b); var d := c - q; var r := d.length()
	if r > .45 or r < .001 or absf(d.normalized().dot((b - a).normalized())) > .35: return 0.0
	d /= r; var hit := t.intersect_ray(q + d * .6, -d)
	if hit.is_empty(): return 0.0
	var out: float = .6 - ((hit.position as Vector3) - q - d * .6).length() - r
	if out <= .004: return 0.0
	for p in pts: out = minf(out, p.distance_to(c))
	return out

# every hand and forearm of one against the trunk and legs of the other: [[depth, what, where on the body: side, up, front]], deepest first
func test(me, o) -> Array:
	var P: Dictionary = o.rig.pts; var up: Vector3 = (P.CH - P.PE).normalized(); var out := []; var B: Vector3 = o.rig.tilt.global_basis.x.normalized()
	var body := [["trunk", P.PE - up * .05, P.CH + up * .1]]
	for k in ["_l", "_r"]:      # the rigs name their sides differently: by the nearer knee
		var th := points(o.who, "thigh" + k, 25); var mid := Vector3.ZERO
		for c in th: mid += c / th.size()
		var hipL: Vector3 = (P.PE as Vector3) + B * .09 - up * .04; var hipR: Vector3 = (P.PE as Vector3) - B * .09 - up * .04
		var left: bool = mid.distance_to((hipL + P.LK) * .5) < mid.distance_to((hipR + P.RK) * .5)
		body.append(["thigh" + k, hipL if left else hipR, P.LK if left else P.RK]); body.append(["shin" + k, P.LK if left else P.RK, P.LF if left else P.RF])
	for q in body: q.append(shell(o.who, q[0])); q.append(points(o.who, q[0], 3))
	var fr := Transform3D(Basis(B, up, B.cross(up).normalized()), P.PE).affine_inverse()
	for k in ["hand_l", "hand_r", "fore_l", "fore_r"]:
		var pt := points(me.who, k, 14)
		for q in body:
			if q[3] == null: continue
			var worst := 0.0; var at := Vector3.ZERO
			for c in pt:
				var d := depth(q[3], q[4], q[1], q[2], c)
				if d > worst: worst = d; at = fr * c
			if worst > .005: out.append([worst, "%s in %s" % [k, q[0]], at.snapped(Vector3.ONE * .01)])
	out.sort_custom(func(x, y): return x[0] > y[0]); return out
