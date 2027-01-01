extends Node3D
# The roof of the disco temple where the chase ended: one big stone stage, three hover-tiles, jungle and temples far below. Still wearing Jake.
const HALF := 8.6
const DEPTH := 1.7
const ROUND := 1.5      # the radius the stage's lower corners are rounded off to
# how far from the middle the main stage reaches at this height (-DEPTH..0)
static func edge_x(y: float) -> float:
	var u := clampf(-DEPTH + ROUND - y, 0.0, ROUND)
	return HALF - ROUND + sqrt(ROUND * ROUND - u * u)
const PLATS := [[-8.6, 8.6, 0.0], [-6.7, -2.7, 2.75], [2.7, 6.7, 2.75], [-2.1, 2.1, 5.35]]
var kit := {}
var cam: Camera3D
var env: Environment
var sun: DirectionalLight3D
var spot: SpotLight3D
var ball: Node3D
var tiles: Array = []        # [node, base y, phase]
var hover: Array = []        # respawn tiles, one per fighter
var glow_mats: Array = []
var t := 0.0
var rng := RandomNumberGenerator.new()

func mat(c: Color, rough := 0.6, metal := 0.0, emit := Color.BLACK, e := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; m.metallic = metal
	if e > 0.0: m.emission_enabled = true; m.emission = emit; m.emission_energy_multiplier = e
	return m
func put(par: Node, mesh: Mesh, m: Material, p: Vector3, rot := Vector3.ZERO, sc := Vector3.ONE, shadow := true) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); mi.mesh = mesh; if m: mi.material_override = m
	mi.position = p; mi.rotation_degrees = rot; mi.scale = sc; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	par.add_child(mi); return mi
func many(mesh: Mesh, xs: Array, m: Material = null, shadow := false) -> MultiMesh:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh; mm.instance_count = xs.size()
	for i in xs.size(): mm.set_instance_transform(i, xs[i])
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; if m: mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(mi); return mm
func xf(p: Vector3, yaw := 0.0, s := Vector3.ONE) -> Transform3D: return Transform3D(Basis(Vector3.UP, deg_to_rad(yaw)) * Basis.from_scale(s), p)

# a block with worn, chamfered edges
func block(w: float, h: float, d: float, b := 0.07) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var x := w * 0.5; var y := h * 0.5; var z := d * 0.5
	var ring := func(yy: float, i: float) -> Array: return [Vector3(-x + i, yy, z - i), Vector3(x - i, yy, z - i), Vector3(x - i, yy, -z + i), Vector3(-x + i, yy, -z + i)]
	var R: Array = [ring.call(-y, b), ring.call(-y + b, 0.0), ring.call(y - b, 0.0), ring.call(y, b)]
	for k in 3:
		for i in 4:
			var a: Vector3 = R[k][i]; var c: Vector3 = R[k][(i + 1) % 4]; var e: Vector3 = R[k + 1][(i + 1) % 4]; var g: Vector3 = R[k + 1][i]; var n := (c - a).cross(g - a).normalized()
			for v in [a, e, c, a, g, e]: st.set_normal(n); st.set_uv(Vector2(v.x + v.z, v.y)); st.add_vertex(v)
	for q in [[R[3], Vector3.UP, [0, 2, 1, 0, 3, 2]], [R[0], Vector3.DOWN, [0, 1, 2, 0, 2, 3]]]:
		for i in q[2]: var v: Vector3 = q[0][i]; st.set_normal(q[1]); st.set_uv(Vector2(v.x, v.z)); st.add_vertex(v)
	return st.commit()

# a slab of the stage from y0 up to y1, its ends following the rounded corners
func curved(y0: float, y1: float, d: float, inset := 0.0, lip := 0.06) -> ArrayMesh:
	var rows: Array = []      # [y, half width, half depth]
	var ys := [y0]; var cy := -DEPTH + ROUND
	for i in range(1, 13):
		var y := cy - ROUND * cos(PI * .5 * i / 12.0)
		if y > y0 + .01 and y < y1 - lip - .01: ys.append(y)
	ys.append(y1 - lip)
	for y in ys: rows.append([y, edge_x(y) - inset, d * .5])
	rows.append([y1, edge_x(y1) - inset - lip, d * .5 - lip])
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ring := func(q: Array) -> Array: return [Vector3(-q[1], q[0], q[2]), Vector3(q[1], q[0], q[2]), Vector3(q[1], q[0], -q[2]), Vector3(-q[1], q[0], -q[2])]
	var norm := func(y: float, side: int) -> Vector3:
		if side % 2 == 0: return Vector3(0, 0, 1 - side)
		var u := clampf(cy - y, 0.0, ROUND) / ROUND; return Vector3(sqrt(1.0 - u * u) * (2 - side), -u, 0)
	for k in rows.size() - 1:
		var lo: Array = ring.call(rows[k]); var hi: Array = ring.call(rows[k + 1])
		for i in 4:
			var q := [[lo[i], rows[k][0]], [hi[(i + 1) % 4], rows[k + 1][0]], [lo[(i + 1) % 4], rows[k][0]], [lo[i], rows[k][0]], [hi[i], rows[k + 1][0]], [hi[(i + 1) % 4], rows[k + 1][0]]]
			for v in q: st.set_normal(norm.call(v[1], i)); st.set_uv(Vector2((v[0] as Vector3).x + (v[0] as Vector3).z, v[1])); st.add_vertex(v[0])
	for c in [[ring.call(rows[-1]), Vector3.UP, [0, 2, 1, 0, 3, 2]], [ring.call(rows[0]), Vector3.DOWN, [0, 1, 2, 0, 2, 3]]]:
		for i in c[2]: var v: Vector3 = c[0][i]; st.set_normal(c[1]); st.set_uv(Vector2(v.x, v.z)); st.add_vertex(v)
	return st.commit()

func build(mobile: bool) -> void:
	rng.seed = 77
	var ps := load("res://art/jake_jungle_kit.glb") as PackedScene
	if ps:
		var inst := ps.instantiate()
		for n in inst.find_children("*", "MeshInstance3D", true, false): kit[String(n.name)] = (n as MeshInstance3D).mesh
		inst.free()
	# the kit is lit for a level you run through; here it is the backdrop, so it steps back from the fighters
	for q in [["DiscoTileA", .62, .26], ["DiscoTileB", .62, .26], ["TropicalBush", .42, .3], ["PalmTree", .5, .4], ["BgTempleRidge", .45, .22], ["GlowMushroomA", .6, .6]]:
		if kit.has(q[0]): kit[q[0]] = _dim(kit[q[0]], q[1], q[2])
	_sky(mobile)
	# carved stone: noise colour and noise bumps wrapped on from three sides
	var nz := FastNoiseLite.new(); nz.frequency = 0.02; nz.fractal_octaves = 5
	var nt := NoiseTexture2D.new(); nt.width = 256; nt.height = 256; nt.seamless = true; nt.noise = nz; var gr := Gradient.new(); gr.set_color(0, Color(.42, .38, .52)); gr.set_color(1, Color(1, .96, 1)); nt.color_ramp = gr
	var nn := NoiseTexture2D.new(); nn.width = 256; nn.height = 256; nn.seamless = true; nn.noise = nz; nn.as_normal_map = true; nn.bump_strength = 7.0
	var stone := mat(Color("6a5c86"), 0.82); stone.albedo_texture = nt; stone.normal_enabled = true; stone.normal_texture = nn; stone.uv1_triplanar = true; stone.uv1_scale = Vector3.ONE * 0.35
	var dark := stone.duplicate() as StandardMaterial3D; dark.albedo_color = Color("41365c")
	var pink := mat(Color("ff3fa8"), 0.3, 0.0, Color("ff2f9c"), 2.2); var cyan := mat(Color("35e8ff"), 0.3, 0.0, Color("19d8ff"), 2.2); var gold := mat(Color("e8b040"), 0.32, 0.85, Color("a86a10"), 0.25); glow_mats = [pink, cyan]
	# the stage: slab, cornice with a neon tube, stepped underside
	var D := 5.4
	put(self, curved(-.64, -.02, D), stone, Vector3.ZERO); put(self, curved(-DEPTH, -.60, D - .4, .03), dark, Vector3.ZERO)
	for i in 5: put(self, block(HALF * 2.0 - 3.2 - i * 2.9, .72, D - .9 - i * .7, .09), dark if i % 2 else stone, Vector3(0, -1.42 - i * .70, 0))
	put(self, block(3.0, 1.6, 1.6, .2), dark, Vector3(0, -5.4, 0)); put(self, block(1.2, 1.4, .8, .2), stone, Vector3(0, -6.6, 0))
	var tube := CapsuleMesh.new(); tube.radius = .045; tube.height = HALF * 2.0 - .3; put(self, tube, pink, Vector3(0, -.60, D * .5 + .02), Vector3(0, 0, 90), Vector3.ONE, false)
	var tube2 := CapsuleMesh.new(); tube2.radius = .035; tube2.height = HALF * 2.0 - 2.6; put(self, tube2, cyan, Vector3(0, -1.10, D * .5 - .18), Vector3(0, 0, 90), Vector3.ONE, false)
	# a frieze of gold faces and studs along the front edge
	var stud := SphereMesh.new(); stud.radius = .085; stud.height = .12; stud.radial_segments = 14; stud.rings = 6; var xs := []
	for i in 23: xs.append(xf(Vector3(-HALF + .5 + i * (HALF * 2.0 - 1.0) / 22.0, -.30, D * .5 + .0)))
	many(stud, xs, gold)
	for i in 5: _mask(Vector3(-6.8 + i * 3.4, -.98, D * .5 - .12), gold, dark, cyan if i % 2 else pink, .52)
	# disco floor
	var ta := []; var tb := []
	for i in 9:
		for k in 3: (ta if (i + k) % 2 == 0 else tb).append(xf(Vector3(-7.62 + i * 1.905, .0, -1.76 + k * 1.76), 0.0, Vector3(.965, 1, .885)))
	if kit.has("DiscoTileA"): many(kit.DiscoTileA, ta); many(kit.DiscoTileB, tb)
	for s in [-1, 1]:      # gold lip where hands grab
		put(self, block(.16, .16, D + .06, .05), gold, Vector3(s * (HALF - .06), -.07, 0))
		if kit.has("ObsHigh"): pass
	# hover-tiles
	for i in range(1, 4):
		var p: Array = PLATS[i]; var n := Node3D.new(); add_child(n); n.position = Vector3((p[0] + p[1]) * .5, p[2], 0); var w: float = p[1] - p[0]
		put(n, block(w, .20, 2.5, .05), stone, Vector3(0, -.11, 0)); put(n, block(w - .5, .16, 1.9, .05), dark, Vector3(0, -.27, 0)); put(n, block(w * .4, .22, 1.1, .08), stone, Vector3(0, -.42, 0))
		var tb2 := CapsuleMesh.new(); tb2.radius = .032; tb2.height = w - .1; put(n, tb2, cyan if i < 3 else pink, Vector3(0, -.12, 1.27), Vector3(0, 0, 90), Vector3.ONE, false)
		var ds := []; for k in int(w / .5): ds.append(xf(Vector3(-w * .5 + .5 + k * .5, -.27, .96), 0.0, Vector3.ONE * .7))
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = stud; mm.instance_count = ds.size(); for k in ds.size(): mm.set_instance_transform(k, ds[k])
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = gold; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.add_child(mi)
		_jet(n, Vector3(0, -.55, 0), cyan if i < 3 else pink); tiles.append([n, p[2], i * 1.7])
	for i in 5:      # where a fighter comes back
		var n := Node3D.new(); add_child(n); n.visible = false; put(n, block(1.7, .14, 1.5, .05), dark, Vector3(0, -.08, 0)); var tr := TorusMesh.new(); tr.inner_radius = .62; tr.outer_radius = .70; put(n, tr, cyan if i == 0 else pink, Vector3(0, .0, 0), Vector3.ZERO, Vector3(1.1, .5, 1), false); _jet(n, Vector3(0, -.2, 0), cyan if i == 0 else pink); hover.append(n)
	_vines(D); _far(gold, mobile); _mess(); _bake(self)
	for q in tiles: _bake(q[0])

# everything that never moves on its own becomes one mesh per material: 200 draws less
func _bake(root: Node3D) -> void:
	var by := {}
	var walk := func(n: Node, x: Transform3D, me: Callable) -> void:
		for c in n.get_children():
			if not (c is Node3D) or c in hover or c == ball or (root == self and tiles.any(func(q): return q[0] == c)): continue
			var y: Transform3D = x * (c as Node3D).transform
			if c is MeshInstance3D and not (c.material_override is ShaderMaterial):
				var mesh: Mesh = c.mesh
				for s in mesh.get_surface_count():
					var mt: Material = c.material_override if c.material_override else mesh.surface_get_material(s); var k := "%d %d" % [mt.get_instance_id() if mt else 0, c.cast_shadow]
					if not by.has(k): var st := SurfaceTool.new(); by[k] = [st, mt, c.cast_shadow]
					by[k][0].append_from(mesh, s, y)
				c.queue_free()
			me.call(c, y, me)
	walk.call(root, Transform3D.IDENTITY, walk)
	for k in by: put(root, by[k][0].commit(), by[k][1], Vector3.ZERO, Vector3.ZERO, Vector3.ONE, by[k][2] == GeometryInstance3D.SHADOW_CASTING_SETTING_ON)
func _dim(mesh: Mesh, k: float, e: float) -> Mesh:
	var n := mesh.duplicate() as Mesh
	for i in n.get_surface_count():
		var b := n.surface_get_material(i) as BaseMaterial3D
		if b == null: continue
		b = b.duplicate(); b.albedo_color = Color(b.albedo_color.r * k, b.albedo_color.g * k, b.albedo_color.b * k, b.albedo_color.a); b.emission_energy_multiplier *= e; n.surface_set_material(i, b)
	return n
func _jet(par: Node, p: Vector3, m: Material) -> void:
	var c := CylinderMesh.new(); c.top_radius = .30; c.bottom_radius = .02; c.height = .6; c.radial_segments = 14; var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;\nuniform vec3 col = vec3(0.1, 0.8, 1.0);\nvoid fragment(){ float f = 0.7 + 0.3 * sin(TIME * 40.0 + UV.y * 9.0); ALBEDO = col * 1.6; ALPHA = pow(1.0 - UV.y, 1.6) * 0.34 * f * pow(abs(dot(NORMAL, VIEW)), 2.0); }"
	var sm := ShaderMaterial.new(); sm.shader = s; var e := (m as StandardMaterial3D).emission; sm.set_shader_parameter("col", Vector3(e.r, e.g, e.b)); put(par, c, sm, p + Vector3(0, -.4, 0), Vector3.ZERO, Vector3.ONE, false)

func _mask(p: Vector3, gold: Material, dark: Material, lit: Material, k: float) -> void:      # a grumpy stone face with lit eyes
	var n := Node3D.new(); add_child(n); n.position = p; n.scale = Vector3.ONE * k
	put(n, block(1.5, 1.15, .34, .12), gold, Vector3.ZERO); put(n, block(1.75, .22, .42, .06), gold, Vector3(0, .50, .03)); put(n, block(.30, .52, .30, .08), gold, Vector3(0, .02, .20)); put(n, block(.92, .20, .2, .05), dark, Vector3(0, -.38, .13))
	for s in [-1, 1]:
		put(n, block(.42, .24, .12, .05), dark, Vector3(s * .40, .16, .15)); var e := SphereMesh.new(); e.radius = .10; e.height = .16; put(n, e, lit, Vector3(s * .40, .15, .21), Vector3.ZERO, Vector3(1.3, .8, .6), false)
		put(n, block(.22, .50, .26, .06), gold, Vector3(s * .88, -.05, 0))
	for i in 4: put(n, block(.15, .13, .12, .03), gold, Vector3(-.33 + i * .22, -.33, .22))

func _vines(D: float) -> void:      # ivy hanging over the lip: a stem and folded, pointed leaves getting smaller to the tip
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 46:
		var x := rng.randf_range(-HALF + .1, HALF - .1); var z := D * .5 + .05; var end := i % 5 == 0; var len := rng.randf_range(.35, 1.2) + (rng.randf_range(.5, 1.9) if i % 3 == 0 else 0.0); var a := rng.randf() * TAU; var n := int(len / .075)
		if end: x = signf(x) * (HALF + .04); z = rng.randf_range(-D * .45, D * .5)
		var last := Vector3(x, .03, z - .1)
		for k in n:
			var u := float(k) / n; var c := Vector3(x + sin(k * .32 + a) * .06, .02 - k * .075, z + cos(k * .27 + a) * .025); var dk := Color(.07, .20, .09)
			for v in [last + Vector3(-.008, 0, 0), last + Vector3(.008, 0, 0), c + Vector3(.008, 0, 0), last + Vector3(-.008, 0, 0), c + Vector3(.008, 0, 0), c + Vector3(-.008, 0, 0)]: st.set_color(dk); st.set_normal(Vector3(0, 0, 1)); st.add_vertex(v)
			last = c; var s := lerpf(.15, .06, u) * rng.randf_range(.8, 1.2); var side := 1.0 if k % 2 else -1.0; var r := rng.randf_range(-.4, .4)
			var o := Vector3(side * cos(r) * .8, -.62 + sin(r) * .4, .25).normalized() * s; var w := Vector3(-o.y, o.x, 0).normalized() * s * .42; var up := Vector3(0, 0, s * .16); var col := Color(.10, .30, .13).lerp(Color(.30, .50, .16), rng.randf())
			for h in [1.0, -1.0]:
				var q: Vector3 = c + o * .38 + w * h; var nr := Vector3(w.x * h * 2.5 / s, w.y * h * 2.5 / s + .3, 1).normalized()
				for v in [c, q, c + o * .5 + up, q, c + o, c + o * .5 + up]: st.set_color(col if h > 0 else col.darkened(.2)); st.set_normal(nr); st.add_vertex(v)
	var m := mat(Color.WHITE, .55); m.vertex_color_use_as_albedo = true; m.vertex_color_is_srgb = true; m.cull_mode = BaseMaterial3D.CULL_DISABLED; put(self, st.commit(), m, Vector3.ZERO, Vector3.ZERO, Vector3.ONE, false)

func _far(gold: Material, mobile: bool) -> void:
	if kit.has("BgTempleRidge"):
		var a := []; for i in 7: a.append(xf(Vector3(-46 + i * 15.5, -15.5 - (i % 2) * 2.0, -34 - (i * 7) % 13), (i * 37) % 40 - 20, Vector3.ONE * (1.5 + .35 * (i % 3))))
		many(kit.BgTempleRidge, a)
	if kit.has("PalmTree"):
		var a := []; for i in (20 if mobile else 40): a.append(xf(Vector3(rng.randf_range(-40, 40), -15.0 + rng.randf_range(-1.5, 2.2), rng.randf_range(-29, -8)), rng.randf() * 360, Vector3.ONE * rng.randf_range(1.3, 2.3)))
		many(kit.PalmTree, a)
	if kit.has("TropicalBush"):
		var a := []; for i in 34: a.append(xf(Vector3(rng.randf_range(-38, 38), -13.8 + rng.randf_range(-1.0, 1.0), rng.randf_range(-26, -6)), rng.randf() * 360, Vector3.ONE * rng.randf_range(1.6, 3.0)))
		many(kit.TropicalBush, a)
	if kit.has("GlowMushroomA"):
		var a := []; for i in 14: a.append(xf(Vector3(rng.randf_range(-30, 30), -13.6, rng.randf_range(-20, -7)), rng.randf() * 360, Vector3.ONE * rng.randf_range(1.2, 2.4)))
		many(kit.GlowMushroomA, a)
	if kit.has("DiscoBall"):
		ball = Node3D.new(); add_child(ball); ball.position = Vector3(0, 10.4, -10.0); put(ball, kit.DiscoBall, null, Vector3.ZERO, Vector3.ZERO, Vector3.ONE * 2.1, false); var c := CylinderMesh.new(); c.top_radius = .05; c.bottom_radius = .05; c.height = 30.0; put(self, c, gold, Vector3(0, 27.0, -10.0), Vector3.ZERO, Vector3.ONE, false)

# bits of him are still lying about
func _mess() -> void:
	var red := mat(Color("e65470"), .16, .05, Color("5a1020"), .2); var must := mat(Color("ffd000"), .2, 0, Color("a87000"), .4)
	var L := [["GutsSausage", null], ["GutsCoil", red], ["GutsChunk", null], ["GutsBun", null], ["GutsChunk", must], ["GutsSausage", null]]
	for i in 20:
		var q: Array = L[i % 6]; if not kit.has(q[0]): continue
		var z := rng.randf_range(-2.3, -.9) if i % 3 else rng.randf_range(1.2, 2.2); put(self, kit[q[0]], q[1], Vector3(rng.randf_range(-7.8, 7.8), .09, z), Vector3(rng.randf() * 20, rng.randf() * 360, rng.randf() * 20), Vector3.ONE * rng.randf_range(.8, 1.3))
	var img := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 64:
			var v := Vector2(x - 31.5, y - 31.5) / 32.0; var an := v.angle(); var lobe := .62 + .2 * sin(an * 5.0 + .7) + .13 * cos(an * 9.0 - 1.2); img.set_pixel(x, y, Color(.42, .09, .05, clampf((lobe - v.length()) * 7.0, 0, 1) * .85))
	img.generate_mipmaps(); var sm := mat(Color.WHITE, .12); sm.albedo_texture = ImageTexture.create_from_image(img); sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; var pm := PlaneMesh.new(); pm.size = Vector2(1, 1)
	for i in 9: put(self, pm, sm, Vector3(rng.randf_range(-7.4, 7.4), .032 + i * .0006, rng.randf_range(-1.8, 1.8)), Vector3(0, rng.randf() * 360, 0), Vector3.ONE * rng.randf_range(.8, 2.6), false)

func _sky(mobile: bool) -> void:
	env = Environment.new(); env.background_mode = Environment.BG_SKY; var sky := Sky.new(); var sh := Shader.new()
	sh.code = "shader_type sky;
void sky(){
	vec3 d = normalize(EYEDIR); float y = d.y; float az = atan(d.x, -d.z);
	vec3 c = mix(vec3(0.20, 0.045, 0.21), vec3(0.055, 0.02, 0.17), smoothstep(-0.12, 0.30, y)); c = mix(c, vec3(0.015, 0.01, 0.06), smoothstep(0.25, 0.8, y));
	c += vec3(0.60, 0.22, 0.20) * exp(-abs(y + 0.05) * 11.0) * 0.45;
	float a = sin(az * 5.0 + y * 7.0 + sin(TIME * 0.2) * 0.6) * 0.5 + 0.5; c += mix(vec3(0.25, 0.02, 0.22), vec3(0.02, 0.26, 0.30), a) * smoothstep(0.02, 0.24, y) * (1.0 - smoothstep(0.30, 0.66, y)) * 0.55;
	vec2 g = vec2(az * 60.0, y * 66.0); vec2 q = floor(g); float h = fract(sin(dot(q, vec2(127.1, 311.7))) * 43758.5453); c += vec3(0.9, 0.93, 1.0) * step(0.95, h) * smoothstep(0.10 + h * 0.08, 0.0, length(fract(g) - 0.5)) * smoothstep(0.05, 0.4, y) * (0.55 + 0.45 * sin(TIME * 2.0 + h * 400.0));
	// two moons, one with a bite out of it
	vec2 m = vec2(az - 0.42, y - 0.30); float r = length(m); float moon = smoothstep(0.105, 0.100, r) * (1.0 - smoothstep(0.050, 0.046, length(m - vec2(0.085, 0.045)))); float cr = 0.86 + 0.14 * sin(m.x * 70.0) * sin(m.y * 60.0 + 1.0); c = mix(c, vec3(1.0, 0.86, 0.62) * cr, moon); c += vec3(0.5, 0.25, 0.25) * exp(-r * 9.0) * 0.5;
	if (y < -0.1) c = mix(c, vec3(0.05, 0.02, 0.10), smoothstep(-0.1, -0.5, y));
	COLOR = c;
}"
	var sm := ShaderMaterial.new(); sm.shader = sh; sky.sky_material = sm; sky.radiance_size = Sky.RADIANCE_SIZE_128; env.sky = sky
	# sky light: the neon night sky is the ambient and reflection source; SSAO/SSIL and a soft key give contact shadows
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_sky_contribution = 1.0; env.ambient_light_energy = 1.5
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ssao_enabled = true; env.ssao_radius = .8; env.ssao_intensity = 1.2; env.ssao_power = 1.4; env.ssao_detail = 0.5; env.ssao_light_affect = 0.15
	env.ssil_enabled = true; env.ssil_radius = 4.0; env.ssil_intensity = 0.35; env.ssil_sharpness = 0.98; env.ssil_normal_rejection = 1.0
	env.fog_enabled = true; env.fog_light_color = Color("3a1650"); env.fog_light_energy = .7; env.fog_density = .014; env.fog_sky_affect = 0.0; env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true; env.glow_hdr_threshold = 1.15; env.glow_intensity = .45; env.glow_bloom = .12
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	sun = DirectionalLight3D.new(); sun.light_energy = 2.0; sun.light_color = Color("ffe6cf"); sun.rotation_degrees = Vector3(-46, 38, 0); sun.shadow_enabled = true; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS; sun.directional_shadow_max_distance = 44.0; sun.shadow_bias = .035; sun.shadow_normal_bias = 1.0; sun.shadow_blur = 3.0; sun.shadow_opacity = .62; sun.light_specular = .35; add_child(sun)
	var f := DirectionalLight3D.new(); f.light_energy = .5; f.light_color = Color("4fd0ff"); f.rotation_degrees = Vector3(-12, 160, 0); f.light_specular = .12; add_child(f)
	var g := DirectionalLight3D.new(); g.light_energy = .3; g.light_color = Color("ff5fb4"); g.rotation_degrees = Vector3(-18, -120, 0); g.light_specular = .12; add_child(g)
	if not mobile: spot = SpotLight3D.new(); spot.light_energy = 5.0; spot.light_color = Color("ff44cc"); spot.spot_range = 26.0; spot.spot_angle = 30.0; spot.position = Vector3(0, 13, 6); add_child(spot)
	cam = Camera3D.new(); cam.fov = 30.0; cam.near = .5; cam.far = 190.0; add_child(cam)

func tick(dt: float, beat: float) -> void:
	t += dt; var pulse := pow(1.0 - fposmod(beat, 1.0), 2.5)
	for q in tiles: (q[0] as Node3D).position.y = float(q[1]) - 0.0; (q[0] as Node3D).rotation.x = sin(t * 1.1 + float(q[2])) * .012
	if ball: ball.rotation.y += dt * .5
	for m in glow_mats: (m as StandardMaterial3D).emission_energy_multiplier = 1.5 + 1.5 * pulse
	if spot: spot.rotation = Vector3(-1.2 + sin(t * .7) * .18, sin(t * .9) * .5, 0); spot.light_color = Color.from_hsv(fposmod(t * .06 + .8, 1.0), .7, 1.0)
