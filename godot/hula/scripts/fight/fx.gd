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
	else if (kind < 4.5) { float n = sin(p.x * 3.0 + c.r * 9.0) * sin(p.y * 3.4 + c.g * 7.0) * 0.10; a = smoothstep(0.95, 0.2, r + n) * 0.8; }
	else if (kind < 5.5) { float an = atan(p.y, p.x); float s = 0.60 + 0.16 * sin(an * 3.0 + c.r * 11.0) + 0.09 * sin(an * 5.0 + c.g * 8.0); a = smoothstep(s, s * 0.70, r); }
	else if (kind < 6.5) { float w = abs(p.y - 0.26 * sin(p.x * 5.2 + c.r * 4.0)); a = smoothstep(0.40, 0.16, w) * smoothstep(1.0, 0.66, abs(p.x)); }
	else { float an = atan(p.y, p.x); float s = 0.68 + 0.17 * sin(an * 2.0 + c.r * 9.0) + 0.11 * sin(an * 5.0 - c.g * 7.0); a = smoothstep(s, s * 0.55, r); }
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
# a thick gooey gush of discharge out of her as the baby fires: slow stretched globs, elastic strands, heavy drips and a glossy puddle
func squirt(p: Vector2, dirx: float, gy := -999.0) -> void:
	var goo := [Color("fff5ec"), Color("fbe8f4"), Color("ffe0ef"), Color("f4e3ee")]
	# the thick mass squeezing out at her crotch
	for i in 10:
		add(H, _3(p + Vector2(dirx * r(0.0, .28), r(-.06, .14)), r(.15, .55)), Vector3(dirx * r(.4, 2.4), r(-.4, 1.6), 0), r(.45, .8), r(.16, .28), .35, Color(goo[randi() % 4], .95), 0, 0.0, 1.8, -6.0)
	# slow stretched gooey globs flung out along the shot
	for i in 14:
		var a := r(-.36, .36)
		var sp := r(2.5, 7.0)
		add(H, _3(p + Vector2(dirx * r(0.05, .25), r(-.04, .12)), r(.2, .5)), Vector3(dirx * cos(a) * sp, sin(a) * sp * .45 + r(.2, 1.6), 0), r(.45, .85), r(.06, .16), .28, Color(goo[randi() % 4], r(.88, .98)), 5, r(0, TAU), 1.2, -13.0)
	# elastic strands of goo stretching and falling
	for i in 8:
		var a := r(-.30, .30)
		add(H, _3(p + Vector2(dirx * r(0.05, .22), r(-.02, .1)), r(.2, .45)), Vector3(dirx * cos(a) * r(2.2, 5.5), sin(a) * r(2.0, 4.5) + r(.2, 1.2), 0), r(.55, .95), r(.45, .75), .18, Color(goo[randi() % 4], .92), 6, r(-.7, .7), 1.1, -11.0, r(.34, .52))
	# heavy drips running off her crotch onto the floor
	for i in 7:
		add(H, _3(p + Vector2(dirx * r(-.08, .24), r(0.0, .06)), r(.1, .35)), Vector3(dirx * r(-.2, .9), r(-.2, .8), 0), r(.55, .9), r(.07, .13), .28, Color(goo[randi() % 4], .95), 0, 0.0, 1.0, -16.0)
	# a couple of wet shine glints on the thickest globs
	for i in 6:
		add(G, _3(p + Vector2(dirx * r(.05, .3), r(0.0, .15)), r(.35, .6)), Vector3(dirx * r(1.0, 4.0), r(0.0, 1.2), 0), r(.18, .32), r(.035, .06), 0.0, Color("fff8ff", .8), 0, 0.0, 1.6, -8.0)
	# the glossy goo puddle it leaves on the floor
	var gp := Vector2(p.x + dirx * .12, (gy + .02) if gy > -50.0 else p.y + .02)
	add(H, _3(gp, -.2), Vector3.ZERO, 4.2, r(1.0, 1.4), .28, Color("f6e0ee", .88), 7, r(0, TAU), 0.0, 0.0, .28)
	add(H, _3(gp + Vector2(dirx * r(.35, .8), r(-.04, .1)), -.19), Vector3.ZERO, 3.2, r(.4, .7), .2, Color("f0d2e4", .85), 7, r(0, TAU), 0.0, 0.0, .30)
	add(G, _3(gp + Vector2(dirx * r(.1, .4), r(.05, .16)), -.1), Vector3.ZERO, .9, .22, .05, Color("fff4fb", .35), 0, 0.0, 0.0, 0.0, .35)
# a body bursts: blood mist, spray, lumps of meat and cloth, ropes of gut, and the puddle it leaves
func gibs(p: Vector2, dirx: float, gy := -999.0) -> void:
	var reds := [Color("8f0b14"), Color("b3121d"), Color("6a0710"), Color("d41522"), Color("e8746f"), Color("f2a0a0")]
	var flesh := [Color("d9a07a"), Color("c87f58"), Color("e8b98a"), Color("f0b8c0"), Color("f8f6ff"), Color("ef2a8b"), Color("5f2e14")]
	var on_ground := gy > -50.0
	var gp := Vector2(p.x, (gy + .02) if on_ground else p.y)
	# the puddle and spatter it leaves behind
	add(H, _3(gp + Vector2(r(-.25, .25), 0), -.25), Vector3.ZERO, 4.2, r(1.35, 1.85), .18, Color("7a0a12", .95), 7, r(0, TAU), 0.0, 0.0, .30)
	for i in 4: add(H, _3(gp + Vector2(r(-1.0, 1.0), r(-.1, .25)), -.24), Vector3.ZERO, r(2.4, 3.4), r(.30, .58), .12, Color("9a0c16", .92), 7, r(0, TAU), 0.0, 0.0, .34)
	# the red mist
	for i in 22:
		add(H, _3(p + Vector2(r(-.25, .25), r(-.25, .25)), r(-.1, .5)), Vector3(r(-3.2, 3.2), r(-.8, 4.2), 0), r(.5, 1.05), r(.24, .52), 1.7, Color(reds[randi() % 4], r(.5, .88)), 0, 0.0, 2.2, -1.5)
	# spray of droplets
	for i in 34:
		var a := (r(-1.1, 1.4) * PI * .5) if i % 3 else r(0, TAU)
		add(H, _3(p, r(.1, .6)), Vector3(cos(a) * r(2.5, 10.5), sin(a) * r(3.0, 11.5) + 2.5, r(-.3, .3)), r(.4, .9), r(.04, .09), 0.0, reds[randi() % 4], 0, 0.0, 1.5, -24.0)
	# lumps of meat, bone and cloth
	for i in 30:
		var a := r(-.35, 1.35) * PI
		var v := Vector3(cos(a) * r(3.5, 13.5) + dirx * r(.5, 2.5), sin(a) * r(4.5, 15.0) + 2.0, r(-.5, .5))
		add(H, _3(p, r(0, .7)), v, r(.9, 1.9), r(.12, .34), 0.0, flesh[randi() % flesh.size()].lerp(reds[randi() % 4], r(.05, .65)), 5, r(0, TAU), 1.0, -18.0)
	# ropes of gut trailing everywhere
	for i in 16:
		var a := r(-.25, 1.25) * PI
		var v := Vector3(cos(a) * r(2.5, 9.5) + dirx * r(.5, 2.5), sin(a) * r(3.5, 11.0) + 1.5, r(-.3, .3))
		add(H, _3(p, r(.1, .6)), v, r(1.0, 1.9), r(.55, .95), .16, reds[randi() % 4].lerp(Color("f06a8a"), r(0.0, .6)), 6, r(-1.2, 1.2), .9, -10.0, r(.32, .55))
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
