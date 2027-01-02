extends Node3D
# Starlight Rocket: the fighters' big stage in deep space. The whole deck is the hull of a rocket ship flying right:
# long silver hull with a red nose cone and tail fins, two big round pods on the left (one above the deck, one below it)
# and the open hatch doorway between the two circles leading inside the ship. Bigger than the temple roof (HALF 13 vs 8.6).
const HALF := 13.0
const DEPTH := 3.2
const ROUND := 2.0
static func edge_x(y: float) -> float:
	var u := clampf(-DEPTH + ROUND - y, 0.0, ROUND)
	return HALF - ROUND + sqrt(ROUND * ROUND - u * u)
const PLATS := [[-13.0, 13.0, 0.0], [-10.2, -6.2, 4.6], [-2.2, 2.2, 3.3], [5.0, 9.6, 3.2], [-1.4, 1.4, 6.2]]
const BLAST := Rect2(-23.96, -13.68, 47.92, 38.83)
const CAM_LO := Vector2(-15.5, -4.5)
const CAM_HI := Vector2(15.5, 10.5)
var kit := {}
var cam: Camera3D
var env: Environment
var sun: DirectionalLight3D
var spot: SpotLight3D
var ball: Node3D
var tiles: Array = []
var hover: Array = []
var glow_mats: Array = []
var flames: Array = []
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

func curved(y0: float, y1: float, d: float, inset := 0.0, lip := 0.06) -> ArrayMesh:
	var rows: Array = []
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
			for v in q:
				var p: Vector3 = v[0]; var nn: Vector3 = norm.call(float(v[1]), i); st.set_normal(nn); st.set_uv(Vector2(p.x + p.z, p.y)); st.add_vertex(p)
	var top: Array = rows[rows.size() - 1]
	# top face
	var y1v: float = top[0]; var hw: float = top[1]; var hd: float = top[2]
	var tq := [Vector3(-hw, y1v, hd), Vector3(hw, y1v, hd), Vector3(hw, y1v, -hd), Vector3(-hw, y1v, -hd)]
	for i in [0, 2, 1, 0, 3, 2]: st.set_normal(Vector3.UP); st.set_uv(Vector2(tq[i].x, tq[i].z)); st.add_vertex(tq[i])
	# bottom face
	var y0v: float = rows[0][0]; var hw0: float = edge_x(y0v); var hd0: float = d * .5
	var bq := [Vector3(-hw0, y0v, hd0), Vector3(hw0, y0v, hd0), Vector3(hw0, y0v, -hd0), Vector3(-hw0, y0v, -hd0)]
	for i in [0, 1, 2, 0, 2, 3]: st.set_normal(Vector3.DOWN); st.set_uv(Vector2(bq[i].x, bq[i].z)); st.add_vertex(bq[i])
	return st.commit()

func build(mobile: bool) -> void:
	rng.seed = 99
	_sky(mobile)
	var hull := mat(Color("bcb9df"), .5, .3)
	var hull_dark := mat(Color("5c5982"), .55, .3)
	var deck := mat(Color("d2cef0"), .5, .25)
	var red := mat(Color("f04a58"), .38, .3, Color("b0182a"), .15)
	var gold := mat(Color("e8b040"), .32, .85, Color("a86a10"), .25)
	var cyan := mat(Color("35e8ff"), .3, 0.0, Color("19d8ff"), 1.2)
	var pink := mat(Color("ff3fa8"), .3, 0.0, Color("ff2f9c"), 1.2)
	var dark := mat(Color("1c1836"), .7, .2)
	glow_mats = [cyan, pink]
	var D := 4.8
	# hull slab: silver rocket body with red stripe and gold pinstripe
	put(self, curved(-DEPTH, -.02, D), hull, Vector3.ZERO)
	put(self, curved(-DEPTH + .10, -DEPTH + .46, D - .5, .02), hull_dark, Vector3.ZERO)
	put(self, curved(-2.42, -2.12, D + .06, 0.0, .02), red, Vector3.ZERO)
	put(self, curved(-2.02, -1.92, D + .08, 0.0, .02), gold, Vector3.ZERO)
	put(self, curved(-.30, -.04, D + .14, 0.0, .03), deck, Vector3.ZERO)
	# nose cone on the right
	var nose := CylinderMesh.new(); nose.top_radius = 0.02; nose.bottom_radius = 2.5; nose.height = 4.0; nose.radial_segments = 24
	put(self, nose, red, Vector3(HALF + 2.0, -1.7, 0.0), Vector3(0, 0, -90))
	var tip := SphereMesh.new(); tip.radius = .16; tip.height = .32; put(self, tip, gold, Vector3(HALF + 3.98, -1.7, 0.0), Vector3.ZERO, Vector3(1, 1, 1), false)
	# tail fins on the left
	for q in [[1.15, 32.0, 1.0], [-4.05, -32.0, -1.0]]:
		var y: float = q[0]
		put(self, block(2.2, 1.55, .42, .12), red, Vector3(-HALF - .25, y, 0.0), Vector3(0, 0, float(q[1]) * .55))
		put(self, block(.5, .42, .5, .08), gold, Vector3(-HALF - 1.0, y + float(q[2]) * .45, 0.0), Vector3.ZERO, Vector3.ONE, false)
	# engines + flame jets pointing left
	for i in 3:
		var z: float = -1.35 + i * 1.35
		var en := CylinderMesh.new(); en.top_radius = .46; en.bottom_radius = .58; en.height = 1.0; en.radial_segments = 16
		put(self, en, gold, Vector3(-HALF - .35, -DEPTH * .5, z), Vector3(0, 0, 90))
		var fl := CylinderMesh.new(); fl.top_radius = .40; fl.bottom_radius = .03; fl.height = 3.2; fl.radial_segments = 14
		var fm := put(self, fl, _flame_mat(Color("47e6ff") if i != 1 else Color("ff7ad9")), Vector3(-HALF - 2.5, -DEPTH * .5, z), Vector3(0, 0, -90), Vector3.ONE, false)
		flames.append([fm, i * 1.7])
	# rivets and trim along the hull front
	var stud := SphereMesh.new(); stud.radius = .085; stud.height = .12; stud.radial_segments = 14; stud.rings = 6; var xs := []
	for i in 37: xs.append(xf(Vector3(-HALF + .6 + i * (HALF * 2.0 - 1.2) / 36.0, -.18, (D + .14) * .5 + .04)))
	many(stud, xs, gold)
	# portholes along the right half
	for i in 6:
		var px := -4.5 + i * 2.9
		put(self, _disc(.36), gold, Vector3(px, -1.35, D * .5 + .04), Vector3(90, 0, 0), Vector3.ONE, false)
		put(self, _disc(.25), cyan if i % 2 else pink, Vector3(px, -1.35, D * .5 + .08), Vector3(90, 0, 0), Vector3.ONE, false)
	# two big circles on the left: upper pod above the deck, lower pod below the hull, the hatch doorway sits between them
	_circle_pod(Vector3(-8.6, 2.35, D * .5 + .30), 1.75, hull, red, gold, cyan)
	_circle_pod(Vector3(-8.6, -3.55, D * .5 + .30), 1.75, hull_dark, red, gold, pink)
	_hatch(Vector3(-8.6, -0.6, D * .5 + .42), gold, dark, cyan)
	# deck hover platforms (4)
	for i in range(1, 5):
		var p: Array = PLATS[i]; var n := Node3D.new(); add_child(n); n.position = Vector3((p[0] + p[1]) * .5, p[2], 0); var w: float = p[1] - p[0]
		put(n, block(w, .18, 2.6, .05), hull, Vector3(0, -.10, 0)); put(n, block(w - .4, .15, 2.0, .05), hull_dark, Vector3(0, -.26, 0)); put(n, block(w * .42, .2, 1.1, .08), red if i % 2 else hull, Vector3(0, -.42, 0))
		var tb := CapsuleMesh.new(); tb.radius = .032; tb.height = w - .1; put(n, tb, cyan if i != 4 else pink, Vector3(0, -.12, 1.31), Vector3(0, 0, 90), Vector3.ONE, false)
		var ds := []; for k in maxi(1, int(w / .5)): ds.append(xf(Vector3(-w * .5 + .5 + k * .5, -.26, .98), 0.0, Vector3.ONE * .7))
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = stud; mm.instance_count = ds.size(); for k in ds.size(): mm.set_instance_transform(k, ds[k])
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = gold; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.add_child(mi)
		_jet(n, Vector3(0, -.55, 0), cyan if i != 4 else pink); tiles.append([n, p[2], i * 1.7])
	# respawn hover pads
	for i in 5:
		var n := Node3D.new(); add_child(n); n.visible = false; put(n, block(1.7, .14, 1.5, .05), dark, Vector3(0, -.08, 0)); var tr := TorusMesh.new(); tr.inner_radius = .62; tr.outer_radius = .70; put(n, tr, cyan if i == 0 else pink, Vector3(0, .0, 0), Vector3.ZERO, Vector3(1.1, .5, 1), false); _jet(n, Vector3(0, -.2, 0), cyan if i == 0 else pink); hover.append(n)
	# far planets / asteroids behind the stage
	for i in 12:
		var a := SphereMesh.new(); a.radius = rng.randf_range(.3, .9); a.height = a.radius * 2.0; a.radial_segments = 12; a.rings = 6
		put(self, a, hull_dark if i % 3 else gold, Vector3(rng.randf_range(-34, 34), rng.randf_range(-8, 14), rng.randf_range(-30, -16)), Vector3.ZERO, Vector3.ONE, false)
	_bake(self)
	for q in tiles: _bake(q[0])

func _disc(r: float) -> CylinderMesh:
	var c := CylinderMesh.new(); c.top_radius = r; c.bottom_radius = r; c.height = .07; c.radial_segments = 20; return c

func _flame_mat(col: Color) -> ShaderMaterial:
	var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;\nuniform vec3 col = vec3(0.3, 0.9, 1.0);\nvoid fragment(){ float f = 0.65 + 0.35 * sin(TIME * 34.0 + UV.y * 14.0); ALBEDO = col * 1.9; ALPHA = pow(1.0 - UV.y, 1.4) * 0.55 * f * pow(abs(dot(NORMAL, VIEW)), 1.4); }"
	var sm := ShaderMaterial.new(); sm.shader = s; sm.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); return sm

# a round pod on the ship: torch ring, disc face split in quadrants and a glowing hub
func _circle_pod(c: Vector3, r: float, face_m: Material, ring_m: Material, gold: Material, glow_m: Material) -> void:
	var tr := TorusMesh.new(); tr.inner_radius = r - .26; tr.outer_radius = r; tr.rings = 40; tr.ring_segments = 14
	put(self, tr, gold, c, Vector3(90, 0, 0))
	var tr2 := TorusMesh.new(); tr2.inner_radius = r - .50; tr2.outer_radius = r - .32; tr2.rings = 40; tr2.ring_segments = 10
	put(self, tr2, ring_m, c + Vector3(0, 0, .04), Vector3(90, 0, 0), Vector3.ONE, false)
	put(self, _disc(r - .5), face_m, c + Vector3(0, 0, -.02), Vector3(90, 0, 0))
	put(self, _disc(r - .62), mat(Color("e4e0f6"), .45, .25), c + Vector3(0, 0, .02), Vector3(90, 0, 0), Vector3.ONE, false)
	for k in 4:
		var a := k * PI * .5 + PI * .25
		put(self, block(r * .9, .10, .12, .03), gold, c + Vector3(0, 0, .12), Vector3(0, 0, rad_to_deg(a)), Vector3.ONE, false)
	put(self, _disc(.42), glow_m, c + Vector3(0, 0, .16), Vector3(90, 0, 0), Vector3.ONE, false)
	put(self, _disc(.22), gold, c + Vector3(0, 0, .20), Vector3(90, 0, 0), Vector3.ONE, false)

# the doorway between the two circles: way into the inside of the ship (warm glow, frame, little steps)
func _hatch(p: Vector3, gold: Material, dark: Material, glow_m: Material) -> void:
	put(self, block(2.1, 2.2, .30, .10), dark, p)
	var warm := mat(Color("ffb347"), .5, 0.0, Color("ff9a2e"), 1.1)
	put(self, block(1.5, 1.55, .16, .06), warm, p + Vector3(0, -.16, .12), Vector3.ZERO, Vector3.ONE, false)
	put(self, block(2.45, .24, .42, .08), gold, p + Vector3(0, 1.10, .05))
	for s in [-1, 1]: put(self, block(.24, 2.2, .42, .08), gold, p + Vector3(s * 1.12, .08, .05))
	# steps up into the glowing doorway
	for i in 2: put(self, block(1.7 - i * .3, .16, .5, .04), mat(Color("8d86b4"), .55, .2), p + Vector3(0, -1.05 - i * .22, .42 + i * .18), Vector3.ZERO, Vector3.ONE, false)
	var lamp := SphereMesh.new(); lamp.radius = .12; lamp.height = .22; put(self, lamp, glow_m, p + Vector3(0, 1.30, .38), Vector3.ZERO, Vector3.ONE, false)

func _bake(root: Node3D) -> void:
	var by := {}
	var walk := func(n: Node, x: Transform3D, me: Callable) -> void:
		for c in n.get_children():
			if not (c is Node3D) or c in hover or c == ball or (root == self and tiles.any(func(q): return q[0] == c)) or flames.any(func(q): return q[0] == c): continue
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

func _jet(par: Node, p: Vector3, m: Material) -> void:
	var c := CylinderMesh.new(); c.top_radius = .30; c.bottom_radius = .02; c.height = .6; c.radial_segments = 14
	var sm := ShaderMaterial.new(); var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;\nuniform vec3 col = vec3(0.1, 0.8, 1.0);\nvoid fragment(){ float f = 0.7 + 0.3 * sin(TIME * 40.0 + UV.y * 9.0); ALBEDO = col * 1.6; ALPHA = pow(1.0 - UV.y, 1.6) * 0.34 * f * pow(abs(dot(NORMAL, VIEW)), 2.0); }"
	sm.shader = s; var e := (m as StandardMaterial3D).emission; sm.set_shader_parameter("col", Vector3(e.r, e.g, e.b)); put(par, c, sm, p + Vector3(0, -.4, 0), Vector3.ZERO, Vector3.ONE, false)

func _sky(mobile: bool) -> void:
	env = Environment.new(); env.background_mode = Environment.BG_SKY; var sky := Sky.new(); var sh := Shader.new()
	sh.code = "shader_type sky;
void sky(){
	vec3 d = normalize(EYEDIR); float y = d.y; float az = atan(d.x, -d.z);
	vec3 c = mix(vec3(0.015, 0.012, 0.06), vec3(0.04, 0.02, 0.13), smoothstep(-0.25, 0.35, y));
	c += vec3(0.28, 0.08, 0.42) * exp(-abs(y) * 5.0) * 0.45;
	float n1 = sin(az * 3.0 + y * 2.0) * 0.5 + 0.5; c += vec3(0.05, 0.20, 0.36) * n1 * smoothstep(-0.1, 0.5, y) * 0.4;
	// bright stars of several sizes
	vec2 g = vec2(az * 90.0, y * 90.0); vec2 q = floor(g); vec2 f = fract(g) - 0.5;
	float h = fract(sin(dot(q, vec2(127.1, 311.7))) * 43758.5453);
	float h2 = fract(sin(dot(q, vec2(269.5, 183.3))) * 24634.6345);
	vec2 off = (vec2(h, h2) - 0.5) * 0.7;
	float star = step(0.90, h) * smoothstep(0.11 + h * 0.10, 0.0, length(f - off));
	c += vec3(0.85, 0.9, 1.0) * star * (0.55 + 0.45 * sin(TIME * 2.2 + h * 500.0));
	// a big ringed planet far behind the stage
	vec3 pd = normalize(vec3(-0.48, -0.02, -1.0)); float pr = acos(clamp(dot(d, pd), -1.0, 1.0));
	float planet = smoothstep(0.30, 0.285, pr);
	vec3 pc = mix(vec3(0.95, 0.55, 0.28), vec3(0.55, 0.25, 0.55), smoothstep(-0.25, 0.25, (d.y - pd.y) * 6.0 + sin(d.x * 30.0) * 0.08));
	pc *= 0.72 + 0.28 * smoothstep(-0.30, 0.25, d.x - pd.x);
	c = mix(c, pc, planet * 0.9);
	vec3 rd = d - pd; float ring = smoothstep(0.03, 0.0, abs(rd.y * 7.0 + rd.x * 2.2)) * smoothstep(0.62, 0.44, length(rd)) * smoothstep(0.30, 0.34, length(rd));
	c = mix(c, vec3(0.9, 0.82, 0.72), ring * 0.6);
	if (y < -0.25) c = mix(c, vec3(0.012, 0.008, 0.045), smoothstep(-0.25, -0.6, y));
	COLOR = c;
}"
	var sm := ShaderMaterial.new(); sm.shader = sh; sky.sky_material = sm; sky.radiance_size = Sky.RADIANCE_SIZE_64; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("7c86cf"); env.ambient_light_energy = .85
	env.ssao_enabled = not mobile; env.ssao_radius = .6; env.ssao_intensity = .5; env.ssao_power = 1.2; env.ssao_detail = .5; env.ssao_light_affect = .08
	env.fog_enabled = true; env.fog_light_color = Color("161238"); env.fog_light_energy = .6; env.fog_density = .009; env.fog_sky_affect = 0.0; env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true; env.glow_hdr_threshold = 1.15; env.glow_intensity = .45; env.glow_bloom = .12
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	sun = DirectionalLight3D.new(); sun.light_energy = 1.55; sun.light_color = Color("fff0de"); sun.rotation_degrees = Vector3(-46, 24, 0); sun.shadow_enabled = true; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL; sun.directional_shadow_max_distance = 60.0; sun.shadow_bias = .04; sun.shadow_normal_bias = 1.2; sun.shadow_blur = 2.0; sun.shadow_opacity = .6; sun.light_specular = .35; add_child(sun)
	var f := DirectionalLight3D.new(); f.light_energy = .5; f.light_color = Color("4fd0ff"); f.rotation_degrees = Vector3(-12, 160, 0); f.light_specular = .12; add_child(f)
	var g := DirectionalLight3D.new(); g.light_energy = .32; g.light_color = Color("ff5fb4"); g.rotation_degrees = Vector3(-18, -120, 0); g.light_specular = .12; add_child(g)
	if not mobile: spot = SpotLight3D.new(); spot.light_energy = 5.0; spot.light_color = Color("ff44cc"); spot.spot_range = 30.0; spot.spot_angle = 30.0; spot.position = Vector3(0, 13, 6); add_child(spot)
	cam = Camera3D.new(); cam.fov = 30.0; cam.near = .5; cam.far = 220.0; add_child(cam)

func tick(dt: float, beat: float) -> void:
	t += dt; var pulse := pow(1.0 - fposmod(beat, 1.0), 2.5)
	for q in tiles: (q[0] as Node3D).position.y = float(q[1]); (q[0] as Node3D).rotation.x = sin(t * 1.1 + float(q[2])) * .012
	for q in flames: (q[0] as Node3D).scale = Vector3(1.0 + .10 * sin(t * 26.0 + float(q[1])), 1.0 + .22 * sin(t * 31.0 + float(q[1])), 1.0)
	for m in glow_mats: (m as StandardMaterial3D).emission_energy_multiplier = 1.3 + 1.4 * pulse
	if spot: spot.rotation = Vector3(-1.2 + sin(t * .7) * .18, sin(t * .9) * .5, 0); spot.light_color = Color.from_hsv(fposmod(t * .06 + .8, 1.0), .7, 1.0)
