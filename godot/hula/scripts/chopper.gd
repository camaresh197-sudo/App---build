extends RefCounted
# Presidential/VIP transport helicopter for the anthem level, built at runtime from primitives + one lofted hull.
# Reference: Sikorsky VH-3D Sea King "White Top" Marine One (white upper fuselage, dark green lower, gold cheatline,
# boat-hull nose, big 5-blade main rotor, swept tail pylon with 5-blade tail rotor on the port side, wheel sponsons)
# with a heavy-lift rear cabin doorway (CH-53 style) sized so giant Trump can stumble backwards into it.
# Local axes: +Z nose, +X port/left, +Y up; origin = cabin floor centre, rear opening plane z = -2.2, floor y = 0.
# The caller spins the "Rotor" child around Y and "TailRotor" around X.

const MAT_KEYS := ["white", "green", "gold", "glass", "interior", "floor", "metal", "blade", "tip", "light"]

static func _mat(col: Color, rough := 0.55, metal := 0.0, unshaded := false, cull_dis := false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col; m.roughness = rough; m.metallic = metal
	if unshaded: m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	if cull_dis: m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m

static func _mats() -> Dictionary:
	return {
		"white": _mat(Color("f0eee4"), 0.42, 0.08, false, true),
		"green": _mat(Color("1f3b2b"), 0.48, 0.12, false, true),
		"gold": _mat(Color("c9a23a"), 0.34, 0.5, false, true),
		"glass": _mat(Color("0a1622"), 0.08, 0.55),
		"interior": _mat(Color(0.23, 0.24, 0.29), 0.9, 0.0, true, true),
		"floor": _mat(Color(0.34, 0.34, 0.38), 0.85, 0.0, true),
		"metal": _mat(Color("24272e"), 0.4, 0.6),
		"blade": _mat(Color("565a63"), 0.45, 0.35),
		"tip": _mat(Color("f4c430"), 0.45, 0.1),
		"light": _mat(Color("ff5a4a"), 0.4, 0.0, true),
	}

static func _ring(st: Dictionary, segs: int) -> Array:
	var z: float = float(st.z); var yc: float = float(st.yc)
	var w: float = float(st.w); var h: float = float(st.h)
	var p: float = float(st.get("p", 2.4))
	var out: Array = []
	for i in segs:
		var th := TAU * float(i) / float(segs)
		var cx := cos(th); var sy := sin(th)
		var x := w * signf(cx) * pow(absf(cx), 2.0 / p)
		var y := yc + h * signf(sy) * pow(absf(sy), 2.0 / p)
		out.append(Vector3(x, y, z))
	return out

static func _loft(parent: Node3D, stations: Array, segs: int, mat_of: Callable, mats: Dictionary) -> void:
	var sts := {}
	for j in stations.size() - 1:
		var ra := _ring(stations[j], segs)
		var rb := _ring(stations[j + 1], segs)
		for i in segs:
			var i2 := (i + 1) % segs
			var a: Vector3 = ra[i]; var a2: Vector3 = ra[i2]
			var b: Vector3 = rb[i]; var b2: Vector3 = rb[i2]
			var c := (a + a2 + b + b2) * 0.25
			var key: String = String(mat_of.call(c))
			var st: SurfaceTool = sts.get(key)
			if st == null:
				st = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); sts[key] = st
			st.add_vertex(a); st.add_vertex(a2); st.add_vertex(b2)
			st.add_vertex(a); st.add_vertex(b2); st.add_vertex(b)
	for key in sts:
		var st: SurfaceTool = sts[key]
		st.generate_normals()
		var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = mats[key]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(mi)

static func _box(parent: Node3D, size: Vector3, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = size; mi.mesh = bm
	mi.material_override = mat; mi.position = pos; mi.rotation = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

static func _sph(parent: Node3D, r: float, pos: Vector3, mat: Material, scl := Vector3.ONE) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = r; sm.height = r * 2.0
	sm.radial_segments = 20; sm.rings = 10; mi.mesh = sm; mi.material_override = mat
	mi.position = pos; mi.scale = scl
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

static func _cyl(parent: Node3D, r0: float, r1: float, h: float, pos: Vector3, mat: Material, rot := Vector3.ZERO, segs := 16) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new()
	cm.top_radius = r1; cm.bottom_radius = r0; cm.height = h; cm.radial_segments = segs
	mi.mesh = cm; mi.material_override = mat; mi.position = pos; mi.rotation = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

static func _cyl_between(parent: Node3D, p0: Vector3, p1: Vector3, r0: float, r1: float, mat: Material, segs := 12) -> MeshInstance3D:
	var d := p1 - p0
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new()
	cm.top_radius = r1; cm.bottom_radius = r0; cm.height = d.length(); cm.radial_segments = segs
	mi.mesh = cm; mi.material_override = mat
	mi.transform = Transform3D(Basis(Quaternion(Vector3(0, 1, 0), d.normalized())), (p0 + p1) * 0.5)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

static func build() -> Node3D:
	var root := Node3D.new(); root.name = "Chopper"
	var mats := _mats()
	# ---- outer fuselage loft (rear rim open at z=-2.2; tail cap at nose)
	# tall rear cabin (interior roof 5.37 m): Trump is 5.3 m tall, so the doorway has to clear his sweep as he
	# falls backwards in (3 m roof sliced through him); cabin floor stays y=0, roof 5.5, nose drops to the cockpit
	var hull := [
		{"z": -2.2, "yc": 2.05, "w": 1.66, "h": 2.05},
		{"z": -1.0, "yc": 2.07, "w": 1.78, "h": 2.08},
		{"z": 0.6, "yc": 2.07, "w": 1.80, "h": 2.10},
		{"z": 1.8, "yc": 2.00, "w": 1.72, "h": 2.02},
		{"z": 2.7, "yc": 1.58, "w": 1.45, "h": 1.52},
		{"z": 3.35, "yc": 1.22, "w": 1.05, "h": 1.07},
		{"z": 3.8, "yc": 0.98, "w": 0.55, "h": 0.65},
		{"z": 4.02, "yc": 0.88, "w": 0.16, "h": 0.20},
	]
	_loft(root, hull, 22, func(c: Vector3) -> String:
		if c.z > 2.35 and c.y > 1.42: return "glass"
		if c.z > 1.65 and c.z <= 2.55 and c.y > 2.02 and c.y < 3.05 and absf(c.x) > 0.55: return "glass"
		if c.y > 2.36: return "white"
		if c.y > 2.20: return "gold"
		return "green", mats)
	# gold trim ring around the rear doorway
	_loft(root, [{"z": -2.29, "yc": 2.05, "w": 1.70, "h": 2.11}, {"z": -2.19, "yc": 2.05, "w": 1.72, "h": 2.13}],
		22, func(_c: Vector3) -> String: return "gold", mats)
	# ---- inner cabin lining (dark) + floor, front bulkhead, ceiling lights, bench
	var inner: Array = []
	for st in hull:
		if float(st.z) > 2.82: continue
		inner.append({"z": float(st.z), "yc": float(st.yc), "w": maxf(0.6, float(st.w) - 0.14), "h": maxf(0.6, float(st.h) - 0.13)})
	inner.append({"z": 2.86, "yc": 1.40, "w": 1.25, "h": 1.15})
	_loft(root, inner, 22, func(_c: Vector3) -> String: return "interior", mats)
	_box(root, Vector3(3.18, 0.07, 5.0), Vector3(0, 0.035, -0.18), mats["floor"])
	_box(root, Vector3(3.25, 3.9, 0.14), Vector3(0, 1.97, 2.78), mats["interior"])
	for lx in [-0.62, 0.62]:
		_box(root, Vector3(0.22, 0.05, 2.9), Vector3(lx, 3.88, 0.1), _mat(Color(1.0, 0.97, 0.86), 0.5, 0.0, true))
		_box(root, Vector3(0.07, 0.06, 2.2), Vector3(lx, 2.32, 0.1), _mat(Color(1.0, 0.72, 0.35), 0.6, 0.0, true))
	# VIP bench along the front bulkhead (behind where he lands)
	_box(root, Vector3(2.5, 0.5, 0.55), Vector3(0, 0.42, 2.28), _mat(Color("3a2b33"), 0.8, 0.0, true))
	_box(root, Vector3(2.5, 0.75, 0.16), Vector3(0, 0.95, 2.52), _mat(Color("4a3340"), 0.8, 0.0, true))
	# ---- roof engine fairing, intakes, exhausts, mast
	_sph(root, 1.0, Vector3(0, 4.08, 0.45), mats["white"], Vector3(1.08, 0.48, 1.9))
	_box(root, Vector3(1.5, 0.16, 0.55), Vector3(0, 4.14, 2.0), mats["metal"])
	for sx in [-1.0, 1.0]:
		_box(root, Vector3(0.46, 0.2, 0.34), Vector3(sx * 0.62, 4.22, 1.68), mats["interior"], Vector3(deg_to_rad(-25.0), 0, 0))
		_cyl_between(root, Vector3(sx * 0.88, 3.98, -0.55), Vector3(sx * 1.05, 4.02, -1.35), 0.19, 0.23, mats["metal"], 12)
	_cyl(root, 0.15, 0.14, 0.62, Vector3(0, 4.84, 0.45), mats["metal"], Vector3.ZERO, 14)
	# ---- main rotor (spins around Y): mast head + 5 blades with yellow tips
	var rotor := Node3D.new(); rotor.name = "Rotor"; rotor.position = Vector3(0, 5.14, 0.45); root.add_child(rotor)
	_cyl(rotor, 0.27, 0.24, 0.18, Vector3.ZERO, mats["metal"], Vector3.ZERO, 16)
	_sph(rotor, 0.24, Vector3(0, 0.11, 0), mats["metal"], Vector3(1, 0.6, 1))
	for i in 5:
		var a := TAU * float(i) / 5.0 + 0.31
		var dx := Vector3(cos(a), 0.0, -sin(a))
		_box(rotor, Vector3(5.95, 0.085, 0.68), dx * 3.45, mats["blade"], Vector3(0, a, deg_to_rad(-1.5)))
		_box(rotor, Vector3(0.42, 0.095, 0.68), dx * 6.42, mats["tip"], Vector3(0, a, deg_to_rad(-1.5)))
		_cyl(rotor, 0.13, 0.11, 0.55, dx * 0.55, mats["metal"], Vector3(0, a, deg_to_rad(90.0)), 10)
	# ---- swept tail pylon over the rear doorway (lofted vertical slices: green lower / gold band / white top)
	var fin: Array = []
	var fin_y := [3.96, 4.46, 4.96, 5.42, 5.84]
	var fin_z := [-1.45, -2.08, -2.72, -3.28, -3.72]
	var fin_hw := [0.58, 0.50, 0.41, 0.32, 0.20]
	var fin_hc := [1.08, 1.00, 0.87, 0.69, 0.41]
	for k in fin_y.size():
		# build each station as a horizontal ellipse-like ring; reuse _ring with z encoded as x? instead build local ring arrays directly
		pass
	# custom vertical loft: stations along the pylon centre line; ring in (x, z) plane, then map to Vector3(x, y + .., z)
	var p_sts := {}
	for k in fin_y.size() - 1:
		var ra: Array = []; var rb: Array = []
		for i in 14:
			var th := TAU * float(i) / 14.0
			var cx := cos(th); var sy := sin(th)
			var yy0: float = float(fin_y[k]); var yy1: float = float(fin_y[k + 1])
			ra.append(Vector3(float(fin_hw[k]) * cx, yy0, float(fin_z[k]) + float(fin_hc[k]) * sy))
			rb.append(Vector3(float(fin_hw[k + 1]) * cx, yy1, float(fin_z[k + 1]) + float(fin_hc[k + 1]) * sy))
		for i in 14:
			var i2 := (i + 1) % 14
			var a: Vector3 = ra[i]; var a2: Vector3 = ra[i2]; var b: Vector3 = rb[i]; var b2: Vector3 = rb[i2]
			var c := (a + a2 + b + b2) * 0.25
			var key := "white" if c.y > 4.55 else ("gold" if c.y > 4.35 else "green")
			var st: SurfaceTool = p_sts.get(key)
			if st == null:
				st = SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); p_sts[key] = st
			st.add_vertex(a); st.add_vertex(b2); st.add_vertex(a2)
			st.add_vertex(a); st.add_vertex(b); st.add_vertex(b2)
	for key in p_sts:
		var st: SurfaceTool = p_sts[key]
		st.generate_normals()
		var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = mats[key]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(mi)
	# closing cap on the pylon tip
	_sph(root, 0.2, Vector3(0, 5.84, -3.72), mats["white"], Vector3(0.95, 0.5, 1.9))
	# horizontal stabiliser
	_box(root, Vector3(2.9, 0.11, 0.72), Vector3(0, 4.86, -4.05), mats["green"])
	# ---- tail rotor on the port side of the pylon (spins around X)
	var tr := Node3D.new(); tr.name = "TailRotor"; tr.position = Vector3(-0.48, 5.48, -3.52); root.add_child(tr)
	_cyl(tr, 0.18, 0.18, 0.28, Vector3(0, 0, 0), mats["metal"], Vector3(0, 0, deg_to_rad(90.0)), 14)
	for i in 5:
		var a := TAU * float(i) / 5.0
		var off := Vector3(0.0, cos(a), sin(a)) * 0.54
		_box(tr, Vector3(0.08, 1.08, 0.34), off, mats["blade"], Vector3(a, 0, 0))
		var off2 := Vector3(-0.01, cos(a), sin(a)) * 1.035
		_box(tr, Vector3(0.085, 0.14, 0.34), off2, mats["tip"], Vector3(a, 0, 0))
	# ---- sponsons with wheels (sides), nav lights
	for sx in [-1.0, 1.0]:
		_sph(root, 1.0, Vector3(sx * 1.82, 0.46, 0.25), mats["green"], Vector3(0.56, 0.48, 1.95))
		_box(root, Vector3(0.20, 0.10, 2.2), Vector3(sx * 2.22, 0.74, 0.25), mats["gold"])
		_cyl(root, 0.42, 0.42, 0.30, Vector3(sx * 2.10, 0.42, 1.05), mats["metal"], Vector3(0, 0, deg_to_rad(90.0)), 18)
		_cyl(root, 0.19, 0.19, 0.34, Vector3(sx * 2.10, 0.42, 1.05), mats["white"], Vector3(0, 0, deg_to_rad(90.0)), 12)
		_cyl(root, 0.42, 0.42, 0.30, Vector3(sx * 2.10, 0.42, -0.55), mats["metal"], Vector3(0, 0, deg_to_rad(90.0)), 18)
		_cyl(root, 0.19, 0.19, 0.34, Vector3(sx * 2.10, 0.42, -0.55), mats["white"], Vector3(0, 0, deg_to_rad(90.0)), 12)
	_sph(root, 0.085, Vector3(2.05, 0.82, 2.0), mats["light"])
	_sph(root, 0.07, Vector3(0.0, 5.96, -3.95), _mat(Color("ffffff"), 0.4, 0.0, true))
	return root
