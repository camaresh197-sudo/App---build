extends Node3D
# Everything that sparks, smokes, flashes and trails in the fight. Two crowds of camera-facing quads (glowing and smoky) moved by hand, so a
# hundred sparks cost two draws.
const MAX := 260
var glow: MultiMesh
var haze: MultiMesh
var G: Array = []       # [pos, vel, life, max, size, grow, colour, shape, rot, drag, gravity, stretch]
var H: Array = []
var ribbons: Array = []
var cam: Camera3D
var rng := RandomNumberGenerator.new()
var _q := [0, 0]

const SH := "shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, %s, shadows_disabled, fog_disabled;
varying flat vec4 c; varying flat float kind;
void vertex(){ c = COLOR; kind = INSTANCE_CUSTOM.x; }
void fragment(){
	vec2 p = UV * 2.0 - 1.0; float r = length(p); float a = 0.0;
	if (kind < 0.5) { a = pow(max(0.0, 1.0 - r), 1.6); }
	else if (kind < 1.5) { a = max(0.0, 1.0 - abs(p.y) * 1.02) * smoothstep(1.0, 0.1, abs(p.x)); a *= a; }
	else if (kind < 2.5) { a = smoothstep(0.70, 0.86, r) * smoothstep(1.0, 0.92, r) + 0.18 * smoothstep(0.2, 0.95, r) * step(r, 0.95); }
	else if (kind < 3.5) { float an = atan(p.y, p.x); float s = 0.42 + 0.58 * pow(abs(cos(an * 4.0)), 9.0); a = smoothstep(s, s * 0.35, r); }
	else { float n = sin(p.x * 3.0 + c.r * 9.0) * sin(p.y * 3.4 + c.g * 7.0) * 0.10; a = smoothstep(0.95, 0.2, r + n) * 0.8; }
	ALBEDO = c.rgb * %s; ALPHA = clamp(a * c.a, 0.0, 1.0);
}"

func _ready() -> void:
	for i in 2:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.use_custom_data = true
		var q := QuadMesh.new(); q.size = Vector2(2, 2); mm.mesh = q; mm.instance_count = MAX; mm.visible_instance_count = 0
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.custom_aabb = AABB(Vector3(-60, -40, -20), Vector3(120, 100, 40))
		var m := ShaderMaterial.new(); var s := Shader.new(); s.code = SH % (["blend_add", "1.9"] if i == 0 else ["blend_mix", "1.0"]); m.shader = s; m.render_priority = 5 + i; mi.material_override = m; add_child(mi)
		if i == 0: glow = mm
		else: haze = mm

func add(on: Array, p: Vector3, v: Vector3, life: float, size: float, grow: float, col: Color, shape: int, rot := 0.0, drag := 2.0, g := 0.0, stretch := 1.0) -> void:
	if on.size() >= MAX: on.pop_front()
	on.append([p, v, life, life, size, grow, col, shape, rot, drag, g, stretch])
func _3(p: Vector2, z := 0.35) -> Vector3: return Vector3(p.x, p.y, z)
func r(a: float, b: float) -> float: return rng.randf_range(a, b)

func dust(p: Vector2, d: int, n: int) -> void:
	for i in n: add(H, _3(p + Vector2(r(-.25, .25), r(.03, .15)), r(-.3, .5)), Vector3((d if d != 0 else (1 if i % 2 else -1)) * r(1.0, 4.6), r(.3, 1.7), r(-.4, .4)), r(.25, .5), r(.12, .24), .8, Color(.86, .80, .92, .55), 4, 0.0, 5.0, -1.0)
func smoke(p: Vector2, s: float) -> void: add(H, _3(p, -.2), Vector3(r(-.4, .4), r(-.2, .6), 0), .5, s, .7, Color(.9, .9, .95, .5), 4)
func ring(p: Vector2, s: float, col: Color, flat := false) -> void: add(G, _3(p, .1), Vector3.ZERO, .30, s * .35, s * 4.2, col, 2, 0.0, 0.0, 0.0, 0.32 if flat else 1.0)
func star(p: Vector2, s: float, col: Color) -> void: add(G, _3(p, .55), Vector3.ZERO, .16, s, 1.5, col, 3, r(0, TAU))
func sparkle(p: Vector3, col: Color) -> void:
	for i in 3: var a := r(0, TAU); var o := Vector3(cos(a), sin(a), 0) * r(.5, .9); add(G, p + o + Vector3(0, 0, .3), -o * 5.0, .16, .07, 0.0, col, 1, a, 0.0, 0.0, 4.0)
func rise_dot(p: Vector2, col: Color) -> void: add(G, _3(p, r(-.4, .5)), Vector3(0, r(3.0, 6.0), 0), .5, .10, 0.0, col, 1, PI * .5, 0.0, 0.0, 4.0)
func burst(p: Vector2, col: Color, n: int, v: float, g := -9.0) -> void:
	for i in n: var a := r(0, TAU); add(G, _3(p, .4), Vector3(cos(a), sin(a), r(-.3, .3)) * v * r(.4, 1.0), r(.25, .55), r(.05, .09), 0.0, col, 1, 0.0, 2.6, g, 4.5)
# a blow lands. kind l m h; dir = where he is sent
func hit(p: Vector2, kind: String, dir: Vector2, col: Color) -> void:
	var k: float = {"l": .55, "m": .9, "h": 1.5}.get(kind, .8)
	star(p, .42 * k + .12, Color.WHITE); star(p, .72 * k, col); ring(p, .8 * k, Color(col, .8))
	for i in int(7 + 13 * k):
		var a := dir.angle() + r(-1.0, 1.0) * (1.3 if kind != "h" else .75); add(G, _3(p, .5), Vector3(cos(a), sin(a), r(-.2, .3)) * r(4.0, 13.0) * (.6 + k * .5), r(.14, .34), r(.045, .08) * (.8 + k * .4), 0.0, col.lerp(Color.WHITE, r(0, .7)), 1, 0.0, 3.5, -6.0, 6.0)
	if kind == "h": add(G, _3(p, .3), Vector3.ZERO, .22, .5, 8.0, Color(col, .5), 0); for i in 6: smoke(p + Vector2(r(-.3, .3), r(-.3, .3)), .3)
func blast(p: Vector2, dir: Vector2, col: Color) -> void:      # somebody left the screen: a pillar of light back in from the edge
	for i in 46:
		var a := dir.angle() + r(-.20, .20); var v := Vector3(cos(a), sin(a), 0) * r(12.0, 46.0); add(G, _3(p, r(-.5, .5)), v, r(.4, .9), r(.18, .5), 0.0, col.lerp(Color.WHITE, r(0, .8)), 1, 0.0, 2.0, 0.0, 6.0)
	for i in 5: add(G, _3(p, 0), Vector3(dir.x, dir.y, 0) * i * 7.0, .7, 1.4, 3.5, Color(col, .7), 0, 0.0, 2.0)
	ring(p, 5.0, col); ring(p, 3.0, Color.WHITE)
func shot(p: Vector3, d: Vector2) -> void:
	add(G, p, Vector3.ZERO, .08, .5, 2.0, Color("ffd060"), 3, d.angle()); for i in 5: add(G, p, Vector3(d.x, d.y, 0).rotated(Vector3(0, 0, 1), r(-.4, .4)) * r(4, 10), .15, .06, 0.0, Color("ffb040"), 1, 0.0, 3.0, 0.0, 4.0)
	add(H, p, Vector3(d.x * 1.5, 1.0, 0), .5, .14, .9, Color(.9, .88, .85, .6), 4)

func tick(dt: float) -> void:
	if cam == null: return
	var cb := cam.global_basis
	for q in [[G, glow, 0], [H, haze, 1]]:
		var arr: Array = q[0]; var mm: MultiMesh = q[1]; var n := 0; var i := arr.size() - 1
		while i >= 0:
			var e: Array = arr[i]; e[2] -= dt
			if e[2] <= 0.0: arr.remove_at(i)
			i -= 1
		for e in arr:
			var v: Vector3 = e[1]; v *= exp(-float(e[9]) * dt); v.y += float(e[10]) * dt; e[1] = v; e[0] = (e[0] as Vector3) + v * dt; e[4] = float(e[4]) + float(e[5]) * dt
			var k: float = clampf(float(e[2]) / float(e[3]), 0.0, 1.0); var rot: float = e[8]; var sx: float = e[4]; var sy: float = sx
			if int(e[7]) == 1:
				if v.length() > 0.5: var lv := cb.inverse() * v; rot = atan2(lv.y, lv.x)
				sx *= float(e[11]) * (0.35 + 0.65 * k)
			elif float(e[11]) != 1.0: sy *= float(e[11])
			var b := cb * Basis(Vector3(0, 0, 1), rot) * Basis.from_scale(Vector3(sx, sy, 1.0))
			mm.set_instance_transform(n, Transform3D(b, e[0])); var c: Color = e[6]; c.a *= k if int(e[7]) != 3 else minf(1.0, k * 2.0); mm.set_instance_color(n, c); mm.set_instance_custom_data(n, Color(float(e[7]), 0, 0, 0)); n += 1
		mm.visible_instance_count = n
	for rb in ribbons: rb.tick(dt)

# a smear behind a fist or a boot
class Ribbon extends MeshInstance3D:
	var im := ImmediateMesh.new()
	var pts: Array = []      # [a, b, age]
	var col := Color.WHITE
	func _init() -> void:
		mesh = im; cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var m := ShaderMaterial.new(); var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled, fog_disabled;\nvoid fragment(){ float e = smoothstep(0.0, 0.25, UV.y); ALBEDO = COLOR.rgb * (0.7 + 1.4 * UV.y * UV.y); ALPHA = COLOR.a * e * UV.x * UV.x; }"; m.shader = s; m.render_priority = 4; material_override = m
	func push(a: Vector3, b: Vector3) -> void: pts.append([a, b, 0.0])
	func tick(dt: float) -> void:
		for p in pts: p[2] += dt
		while not pts.is_empty() and pts[0][2] > 0.13: pts.pop_front()
		im.clear_surfaces()
		if pts.size() < 3: return
		im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
		var n := (pts.size() - 1) * 3
		for i in n + 1:      # smoothed through the points
			var f := float(i) / 3.0; var j := mini(int(f), pts.size() - 2); var k := f - j
			var a := _cr(j, 0, k); var b := _cr(j, 1, k); var u := float(i) / n
			im.surface_set_color(Color(col, 0.75)); im.surface_set_uv(Vector2(u, 0)); im.surface_add_vertex(a); im.surface_set_color(Color(col, 0.75)); im.surface_set_uv(Vector2(u, 1)); im.surface_add_vertex(b)
		im.surface_end()
	func _cr(j: int, w: int, k: float) -> Vector3:
		var p0: Vector3 = pts[maxi(j - 1, 0)][w]; var p1: Vector3 = pts[j][w]; var p2: Vector3 = pts[j + 1][w]; var p3: Vector3 = pts[mini(j + 2, pts.size() - 1)][w]
		return p1.cubic_interpolate(p2, p0, p3, k)
func ribbon(col: Color) -> Ribbon:
	var x := Ribbon.new(); x.col = col; add_child(x); ribbons.append(x); return x
