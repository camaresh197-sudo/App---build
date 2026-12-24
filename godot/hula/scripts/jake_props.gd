extends RefCounted
## Procedural props for Jake's level: vines over the speaker towers, electric tree stumps and the jump-then-slide gate.
## Everything is built once and shared by every spawn.

var _leaf_mat: StandardMaterial3D
var _wood_mat: StandardMaterial3D
var _arc_mat: StandardMaterial3D
var _glow_mat: StandardMaterial3D
var _cyan_mat: StandardMaterial3D
var _pink_mat: StandardMaterial3D
var _vines: Array = []          # 3 variants of the tower covering
var _stumps: Array = []         # 3 variants of one lane's stump pair
var _arcs: Array = []           # 6 crackle frames for one lane's stumps
var _fence: Array = []          # 6 crackle frames across all three lanes
var _top_vines: ArrayMesh
var _post_vines: ArrayMesh
var _rng := RandomNumberGenerator.new()
var beam_mat: Material          # speaker cabinet material from the kit, for the gate's top beam
var bark_mat: Material          # the palms' bark, for the stumps

const GATE_LOW := 1.0           # must match the hit boxes in jake_level.gd
const GATE_HIGH := 2.75
const GATE_HALF := 3.25         # half width across the three lanes

func _init(bark: Material = null, speaker: Material = null) -> void:
	bark_mat = bark
	beam_mat = speaker
	_rng.seed = 7741
	_leaf_mat = _vcol_mat(0.62)
	_leaf_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_leaf_mat.emission_enabled = true
	_leaf_mat.emission = Color("0d3a14")
	_wood_mat = _vcol_mat(0.85)
	_arc_mat = _add_mat(Color(0.75, 0.97, 1.0, 1.0))
	_glow_mat = _add_mat(Color(0.12, 0.55, 1.0, 0.34))
	_cyan_mat = _neon(Color("19e6ff"))
	_pink_mat = _neon(Color("ff2fb4"))
	for i in 3:
		_vines.append(_tower_vines())
		_stumps.append(_stump_pair())
	for i in 6:
		_arcs.append(_stump_arcs())
		_fence.append(_fence_arcs())
	_top_vines = _beam_vines()
	_post_vines = _wrap_post()

func _vcol_mat(rough: float) -> StandardMaterial3D:
	var mt := StandardMaterial3D.new()
	mt.vertex_color_use_as_albedo = true
	mt.roughness = rough
	return mt

func _add_mat(col: Color) -> StandardMaterial3D:
	var mt := StandardMaterial3D.new()
	mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mt.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mt.cull_mode = BaseMaterial3D.CULL_DISABLED
	mt.albedo_color = col
	return mt

func _neon(col: Color) -> StandardMaterial3D:
	var mt := StandardMaterial3D.new()
	mt.albedo_color = col
	mt.emission_enabled = true
	mt.emission = col
	mt.emission_energy_multiplier = 2.2
	return mt

# ---------------------------------------------------------------- geometry helpers
## a, b, c run counter-clockwise seen from the front (Godot wants them the other way round, so they are swapped).
func _tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, ca: Color, cb: Color, cc: Color) -> void:
	var n := (b - a).cross(c - a).normalized()
	for v in [[a, ca], [c, cc], [b, cb]]:
		st.set_color(v[1]); st.set_normal(n); st.add_vertex(v[0])

func _tube(st: SurfaceTool, pts: Array, r0: float, r1: float, col: Color, segs := 5) -> void:
	var rings: Array = []
	for i in pts.size():
		var dir: Vector3 = (pts[mini(i + 1, pts.size() - 1)] - pts[maxi(i - 1, 0)]).normalized()
		var side := dir.cross(Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT).normalized()
		var up := side.cross(dir).normalized()
		var r := lerpf(r0, r1, float(i) / float(maxi(pts.size() - 1, 1)))
		var ring: Array = []
		for s in segs:
			var an := TAU * float(s) / float(segs)
			ring.append([pts[i] + (side * cos(an) + up * sin(an)) * r, side * cos(an) + up * sin(an)])
		rings.append(ring)
	for i in rings.size() - 1:
		for s in segs:
			var t := (s + 1) % segs
			for v in [rings[i][s], rings[i + 1][t], rings[i + 1][s], rings[i][s], rings[i][t], rings[i + 1][t]]:
				st.set_color(col); st.set_normal(v[1]); st.add_vertex(v[0])

## One pointed, folded leaf hanging from `at`, facing `out`.
func _leaf(st: SurfaceTool, at: Vector3, out: Vector3, size: float) -> void:
	var n := (out + Vector3(_rng.randf_range(-0.5, 0.5), _rng.randf_range(-0.2, 0.6), _rng.randf_range(-0.5, 0.5))).normalized()
	var down := (Vector3.DOWN - n * Vector3.DOWN.dot(n))
	down = (down.normalized() if down.length() > 0.05 else Vector3.RIGHT).rotated(n, _rng.randf_range(-1.1, 1.1))
	var side := n.cross(down).normalized()
	var hue := _rng.randf_range(0.27, 0.38)
	var base := Color.from_hsv(hue, _rng.randf_range(0.75, 0.92), _rng.randf_range(0.30, 0.62))
	var tipc := base.lightened(0.28)
	var mid := at + down * size * 0.45 + n * size * 0.13
	var tip := at + down * size * 1.15
	var l := at + down * size * 0.30 + side * size * 0.52
	var r := at + down * size * 0.30 - side * size * 0.52
	_tri(st, at, l, mid, base, base, tipc)
	_tri(st, l, tip, mid, base, tipc, tipc)
	_tri(st, at, mid, r, base, tipc, base)
	_tri(st, mid, tip, r, tipc, tipc, base)

func _blossom(st: SurfaceTool, at: Vector3, out: Vector3) -> void:
	var col := Color("ff4fc3") if _rng.randf() < 0.6 else Color("ffe14d")
	var u := out.cross(Vector3.UP if absf(out.y) < 0.9 else Vector3.RIGHT).normalized()
	var v := out.cross(u).normalized()
	for i in 5:
		var a0 := TAU * float(i) / 5.0
		var a1 := a0 + TAU / 7.0
		_tri(st, at + out * 0.035, at + (u * cos(a0) + v * sin(a0)) * 0.085, at + (u * cos(a1) + v * sin(a1)) * 0.085, Color.WHITE, col, col)

func _strand(st: SurfaceTool, pts: Array, out_of: Callable, leaf_every: int, leaf_size: float) -> void:
	_tube(st, pts, 0.034, 0.014, Color(0.16, 0.26, 0.07))
	for i in pts.size():
		var out: Vector3 = out_of.call(pts[i])
		for k in leaf_every:
			var j := Vector3(_rng.randf_range(-0.09, 0.09), _rng.randf_range(-0.08, 0.08), _rng.randf_range(-0.09, 0.09))
			_leaf(st, pts[i] + j + out * 0.03, out, leaf_size * _rng.randf_range(0.7, 1.25))
		if _rng.randf() < 0.07:
			_blossom(st, pts[i] + out * 0.14, out)

# ---------------------------------------------------------------- vines over a speaker tower
## The cabinet is 1.36 (x) by 1.66 (z) and 3.0 high. The woofers stay half visible so it still reads as a speaker.
func _tower_vines() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hx := 0.72
	var hz := 0.87
	var out_of := func(p: Vector3) -> Vector3:
		if p.y > 3.02: return Vector3.UP
		return Vector3(p.x / hx, 0.0, 0.0).normalized() if absf(p.x / hx) > absf(p.z / hz) else Vector3(0.0, 0.0, p.z / hz).normalized()
	var around := func(a: float, y: float) -> Vector3:      # a point on the cabinet walls at angle a
		var c := cos(a); var s := sin(a)
		var k := 1.0 / maxf(absf(c) / hx, absf(s) / hz)
		return Vector3(c * k, y, s * k)
	# thick creepers winding up from the ground
	for i in 5:
		var a0 := TAU * float(i) / 5.0 + _rng.randf_range(-0.4, 0.4)
		var turns := _rng.randf_range(0.7, 1.1) * (1.0 if i % 2 == 0 else -1.0)
		var pts: Array = []
		for s in 22:
			var u := float(s) / 21.0
			pts.append(around.call(a0 + TAU * turns * u, 0.08 + 2.9 * u + sin(u * 17.0 + i) * 0.07))
		_strand(st, pts, out_of, 2, 0.17)
	# curtains dripping over the edge of the crown, ragged lengths
	for i in 30:
		var a := TAU * float(i) / 30.0 + _rng.randf_range(-0.12, 0.12)
		var drop := _rng.randf_range(0.35, 1.0)
		if _rng.randf() < 0.22: drop = _rng.randf_range(1.6, 2.7)
		var pts: Array = [around.call(a, 3.08) * Vector3(0.45, 1.0, 0.45)]
		var n := int(drop / 0.15) + 2
		for s in n:
			var p: Vector3 = around.call(a + sin(s * 1.3 + i) * 0.05, 3.07 - drop * float(s) / float(n - 1))
			pts.append(p * Vector3(1.04, 1.0, 1.04))
		_strand(st, pts, out_of, 2, 0.15)
	# leafy clumps spreading over the faces
	for i in 16:
		var a := _rng.randf() * TAU
		var y := _rng.randf_range(0.25, 2.7)
		for k in 9:
			var p: Vector3 = around.call(a + _rng.randf_range(-0.22, 0.22), y + _rng.randf_range(-0.2, 0.2))
			_leaf(st, p * Vector3(1.05, 1.0, 1.05), out_of.call(p), 0.17)
	# a thick mat on top and leaf litter round the foot
	for i in 90:
		_leaf(st, Vector3(_rng.randf_range(-hx, hx), 3.08 + _rng.randf() * 0.16, _rng.randf_range(-hz, hz)), Vector3.UP, 0.21)
	for i in 46:
		var p: Vector3 = around.call(_rng.randf() * TAU, _rng.randf_range(0.04, 0.36))
		_leaf(st, p * Vector3(1.08, 1.0, 1.08), out_of.call(p), 0.19)
	var mesh := st.commit()
	mesh.surface_set_material(0, _leaf_mat)
	return mesh

func add_vines(parent: Node3D, variant: int) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = _vines[variant % _vines.size()]
	parent.add_child(mi)

# ---------------------------------------------------------------- electric tree stumps
const STUMPS := [[Vector3(0.0, 0.0, -0.36), 0.46, 0.76], [Vector3(-0.08, 0.0, 0.53), 0.33, 0.58]]     # centre, radius, height

func _stump(st: SurfaceTool, side: SurfaceTool, at: Vector3, r: float, h: float) -> void:
	var segs := 18
	var levels := [[0.0, 1.38], [0.1, 1.12], [0.35, 1.0], [0.7, 0.94], [1.0, 0.91]]
	var phase := _rng.randf() * TAU
	var ridge: Array = []
	for s in segs:
		ridge.append(_rng.randf_range(0.86, 1.14))
	var rim: Array = []
	var rings: Array = []
	for lv in levels:
		var ring: Array = []
		for s in segs:
			var an := TAU * float(s) / float(segs)
			var flare: float = 1.0 + (float(lv[1]) - 1.0) * (1.0 + 0.9 * maxf(0.0, sin(an * 4.0 + phase)))
			var rr: float = r * flare * float(ridge[s])
			var jag: float = (sin(an * 3.0 + phase) * 0.06 + (float(ridge[s]) - 1.0) * 0.5) if float(lv[0]) > 0.9 else 0.0
			ring.append(at + Vector3(cos(an) * rr, h * float(lv[0]) + jag, sin(an) * rr))
		rings.append(ring)
	rim = rings[rings.size() - 1]
	for i in rings.size() - 1:
		for s in segs:
			var t := (s + 1) % segs
			var u0 := float(s) * 3.0 / float(segs)
			var u1 := float(s + 1) * 3.0 / float(segs)
			var v0 := float(levels[i][0]) * 0.8
			var v1 := float(levels[i + 1][0]) * 0.8
			for v in [[rings[i][s], u0, v0], [rings[i + 1][t], u1, v1], [rings[i + 1][s], u0, v1], [rings[i][s], u0, v0], [rings[i][t], u1, v0], [rings[i + 1][t], u1, v1]]:
				var out: Vector3 = (v[0] as Vector3) - at
				side.set_normal(Vector3(out.x, r * 0.25, out.z).normalized()); side.set_uv(Vector2(float(v[2]), float(v[1])))      # palm bark turned on its side: furrows run up the stump
				side.set_color(Color(1.25, 1.05, 0.9) if bark_mat else Color(0.45, 0.26, 0.13)); side.add_vertex(v[0])
	# the sawn face, with growth rings and a scorched heart
	var centre := at + Vector3(0.0, h + 0.02, 0.0)
	var bands := [[1.0, Color(0.30, 0.16, 0.08)], [0.86, Color(0.86, 0.66, 0.38)], [0.66, Color(0.55, 0.36, 0.18)], [0.55, Color(0.82, 0.62, 0.34)],
		[0.36, Color(0.46, 0.28, 0.14)], [0.26, Color(0.74, 0.54, 0.29)], [0.12, Color(0.09, 0.07, 0.06)]]
	for b in bands.size():
		var k0: float = bands[b][0]
		var k1: float = bands[b + 1][0] if b + 1 < bands.size() else 0.0
		var col: Color = bands[b][1]
		for s in segs:
			var t := (s + 1) % segs
			var a: Vector3 = centre.lerp(rim[s], k0)
			var c: Vector3 = centre.lerp(rim[t], k0)
			var d: Vector3 = centre.lerp(rim[t], k1)
			var e: Vector3 = centre.lerp(rim[s], k1)
			_tri(st, a, d, c, col, col, col)
			_tri(st, a, e, d, col, col, col)
	# roots crawling out over the floor
	for i in 5:
		var an := TAU * float(i) / 5.0 + phase
		var dir := Vector3(cos(an), 0.0, sin(an))
		_tube(st, [at + dir * r * 0.9 + Vector3(0, 0.2, 0), at + dir * r * 1.45 + Vector3(0, 0.07, 0), at + dir * r * 1.95 + Vector3(0, 0.02, 0)], r * 0.22, 0.015, Color(0.27, 0.15, 0.08))

func _stump_pair() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var side := SurfaceTool.new()
	side.begin(Mesh.PRIMITIVE_TRIANGLES)
	for s in STUMPS:
		_stump(st, side, s[0], s[1], s[2])
	side.generate_tangents()
	var mesh := st.commit()
	side.commit(mesh)
	mesh.surface_set_material(0, _wood_mat)
	mesh.surface_set_material(1, bark_mat if bark_mat else _wood_mat)
	return mesh

## A jagged bolt from a to b as two crossed ribbons, so it shows from any angle.
func _bolt(core: SurfaceTool, glow: SurfaceTool, a: Vector3, b: Vector3, jitter: float, steps := 7) -> void:
	var prev := a
	for i in range(1, steps + 1):
		var p := a.lerp(b, float(i) / float(steps))
		if i < steps:
			p += Vector3(_rng.randf_range(-jitter, jitter), _rng.randf_range(-jitter, jitter), _rng.randf_range(-jitter, jitter))
		var dir := (p - prev).normalized()
		var s1 := dir.cross(Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT).normalized()
		for s in [s1, dir.cross(s1).normalized()]:
			for pair in [[core, 0.016], [glow, 0.065]]:
				var st: SurfaceTool = pair[0]
				var w: Vector3 = s * float(pair[1])
				for v in [prev - w, prev + w, p + w, prev - w, p + w, p - w]:
					st.add_vertex(v)
		prev = p

func _commit_arcs(core: SurfaceTool, glow: SurfaceTool) -> ArrayMesh:
	var mesh := core.commit()
	glow.commit(mesh)
	mesh.surface_set_material(0, _arc_mat)
	mesh.surface_set_material(1, _glow_mat)
	return mesh

func _stump_top(i: int) -> Vector3:
	var s: Array = STUMPS[i]
	var an := _rng.randf() * TAU
	return (s[0] as Vector3) + Vector3(cos(an) * float(s[1]) * _rng.randf(), float(s[2]) + 0.02, sin(an) * float(s[1]) * _rng.randf())

func _stump_arcs() -> ArrayMesh:
	var core := SurfaceTool.new(); core.begin(Mesh.PRIMITIVE_TRIANGLES)
	var glow := SurfaceTool.new(); glow.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 2:
		_bolt(core, glow, _stump_top(0), _stump_top(1), 0.11)
	for i in 3:                                        # forks licking up into the air
		var from := _stump_top(i % 2)
		_bolt(core, glow, from, from + Vector3(_rng.randf_range(-0.25, 0.25), _rng.randf_range(0.18, 0.34), _rng.randf_range(-0.25, 0.25)), 0.07, 5)
	for i in 3:                                        # crawling down the bark to the floor
		var from := _stump_top(i % 2)
		var out := Vector3(_rng.randf_range(-1.0, 1.0), 0.0, _rng.randf_range(-1.0, 1.0)).normalized()
		_bolt(core, glow, from, Vector3(from.x, 0.04, from.z) + out * 0.55, 0.09, 6)
	return _commit_arcs(core, glow)

func _fence_arcs() -> ArrayMesh:
	var core := SurfaceTool.new(); core.begin(Mesh.PRIMITIVE_TRIANGLES)
	var glow := SurfaceTool.new(); glow.begin(Mesh.PRIMITIVE_TRIANGLES)
	for y in [0.36, 0.66, 0.90]:
		_bolt(core, glow, Vector3(0.0, y, -GATE_HALF), Vector3(0.0, y, GATE_HALF), 0.09, 34)
	return _commit_arcs(core, glow)

## Returns the MeshInstance whose mesh jake_level flickers between `arc_frames()`.
func add_stumps(parent: Node3D, variant: int) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = _stumps[variant % _stumps.size()]
	parent.add_child(mi)
	var arc := MeshInstance3D.new()
	arc.mesh = _arcs[variant % _arcs.size()]
	arc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(arc)
	return arc

func arc_frames() -> Array: return _arcs
func fence_frames() -> Array: return _fence

# ---------------------------------------------------------------- jump-then-slide gate
func _beam_vines() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var out_of := func(p: Vector3) -> Vector3: return Vector3(signf(p.x + 0.001), 0.4, 0.0).normalized()
	for side in [-0.27, 0.27]:
		var pts: Array = []
		for s in 36:
			var u := float(s) / 35.0
			pts.append(Vector3(side + sin(u * 31.0 + side * 9.0) * 0.05, GATE_HIGH + 0.36 + sin(u * 23.0 + side * 5.0) * 0.17, lerpf(-GATE_HALF, GATE_HALF, u)))
		_strand(st, pts, out_of, 2, 0.15)
	for i in 120:                                       # leafy crown on top of the beam
		var x := _rng.randf_range(-0.27, 0.27)
		_leaf(st, Vector3(x, GATE_HIGH + 0.55 + _rng.randf() * 0.22, _rng.randf_range(-GATE_HALF, GATE_HALF)), Vector3(x, 0.8, 0.0), 0.22)
	for i in 30:                                        # short tendrils that stop at the hit line
		var z := lerpf(-GATE_HALF + 0.2, GATE_HALF - 0.2, float(i) / 29.0)
		var x := -0.28 if i % 2 == 0 else 0.28
		_strand(st, [Vector3(x, GATE_HIGH + 0.42, z), Vector3(x * 1.05, GATE_HIGH + 0.24, z + 0.03), Vector3(x * 1.08, GATE_HIGH + 0.12, z)], out_of, 1, 0.09)
	var mesh := st.commit()
	mesh.surface_set_material(0, _leaf_mat)
	return mesh

func _wrap_post() -> ArrayMesh:
	var trunk := SurfaceTool.new()
	trunk.begin(Mesh.PRIMITIVE_TRIANGLES)
	_tube(trunk, [Vector3(0, 0, 0), Vector3(0.02, 1.2, 0), Vector3(-0.02, 2.4, 0), Vector3(0, GATE_HIGH + 0.6, 0)], 0.11, 0.08, Color(0.50, 0.30, 0.15), 8)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var out_of := func(p: Vector3) -> Vector3: return Vector3(p.x, 0.0, p.z).normalized()
	var pts: Array = []
	for s in 26:
		var u := float(s) / 25.0
		pts.append(Vector3(cos(u * 13.0) * 0.12, 0.1 + u * (GATE_HIGH + 0.4), sin(u * 13.0) * 0.12))
	_strand(st, pts, out_of, 1, 0.13)
	var mesh := trunk.commit()
	st.commit(mesh)
	mesh.surface_set_material(0, _wood_mat)
	mesh.surface_set_material(1, _leaf_mat)
	return mesh

## The whole gate, spanning all three lanes around z = 0. Returns the fence MeshInstance to flicker.
func add_gate(parent: Node3D) -> MeshInstance3D:
	for li in 3:
		var mi := MeshInstance3D.new()
		mi.mesh = _stumps[li]
		mi.position.z = float(li - 1) * 2.05
		parent.add_child(mi)
	var fence := MeshInstance3D.new()
	fence.mesh = _fence[0]
	fence.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(fence)
	var beam := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.46, 0.48, GATE_HALF * 2.0)
	beam.mesh = box
	beam.material_override = beam_mat if beam_mat else _wood_mat
	beam.position.y = GATE_HIGH + 0.30
	parent.add_child(beam)
	for strip in [[GATE_HIGH + 0.04, _pink_mat, -0.23], [GATE_HIGH + 0.52, _cyan_mat, -0.235]]:
		var s := MeshInstance3D.new()
		var sb := BoxMesh.new()
		sb.size = Vector3(0.05, 0.08, GATE_HALF * 2.0)
		s.mesh = sb
		s.material_override = strip[1]
		s.position = Vector3(float(strip[2]), float(strip[0]), 0.0)
		parent.add_child(s)
	var vines := MeshInstance3D.new()
	vines.mesh = _top_vines
	parent.add_child(vines)
	for z in [-GATE_HALF, GATE_HALF]:
		var post := MeshInstance3D.new()
		post.mesh = _post_vines
		post.position.z = z
		parent.add_child(post)
	return fence
