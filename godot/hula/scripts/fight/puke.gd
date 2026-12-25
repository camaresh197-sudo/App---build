extends Node3D
# The hero's special: what comes out of him. Drops fly, hit Jake, land and stay as splats; a puddle makes him slip. Two crowds of wet blobs, two draws.
const MAX := 260
const DT := 1.0 / 60.0
const GOO := [Color("7f8f22"), Color("93912a"), Color("6c7f1e"), Color("a39a3c"), Color("768a24")]
const BITS := [Color("e2741f"), Color("d8401f"), Color("f0d040"), Color("6fae2e"), Color("f3e6c0")]
var L
var drops: Array = []      # [pos, vel, size, colour, harmful, age]
var spots: Array = []      # [pos, width, depth, colour, life]
var globs: Array = []      # [pos, vel, age]
var puddle = null          # {x, y, t}
var cd := 0
var drip := 0
var last := Vector3.ZERO     # where the mouth was a frame ago, so a fast stream has no holes
var last_t := -1.0
var age := 0.0
var mm: Array = []
const DRIP = preload("res://scripts/fight/attacks/hero/puke_drip.tres")
const GLOB = preload("res://scripts/fight/attacks/hero/puke_glob.tres")
const SLIP = preload("res://scripts/fight/attacks/hero/puke_slip.tres")
var rng := RandomNumberGenerator.new()

func build(level) -> void:
	L = level
	for i in 2:
		var q := MultiMesh.new(); q.transform_format = MultiMesh.TRANSFORM_3D; q.use_colors = true; var s := SphereMesh.new(); s.radius = 1.0; s.height = 2.0; s.radial_segments = 10; s.rings = 5; q.mesh = s; q.instance_count = MAX; q.visible_instance_count = 0
		var t := StandardMaterial3D.new(); t.vertex_color_use_as_albedo = true; t.vertex_color_is_srgb = true; t.roughness = .14; t.metallic_specular = .85; t.emission_enabled = true; t.emission = Color("3a4408"); t.emission_energy_multiplier = .30
		var n := MultiMeshInstance3D.new(); n.multimesh = q; n.material_override = t; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.custom_aabb = AABB(Vector3(-60, -40, -20), Vector3(120, 100, 40)); add_child(n); mm.append(q)
func clear() -> void: drops = []; spots = []; globs = []; puddle = null; drip = 0; show_all()
func r(a: float, b: float) -> float: return rng.randf_range(a, b)
func drop(p: Vector3, v: Vector3, size: float, harm: bool) -> void:
	if drops.size() >= MAX: drops.pop_front()
	var bit := rng.randf() < .13; drops.append([p, v, size * (.62 if bit else 1.0), BITS[rng.randi() % 5] if bit else GOO[rng.randi() % 5], harm, 0.0])
func mouth() -> Vector3: return L.hero.rig.pts.get("MO", Vector3(L.hero.pos.x, L.hero.pos.y + 1.6, 0))

# one frame of it. ang: 0 = ahead, 90 = up
func stream(b, ang: float, speed: float, n := 5) -> void:
	var m := mouth(); var a := deg_to_rad(ang); var d := Vector3(cos(a) * b.face, sin(a), 0)
	var from := last + d * speed * DT if age - last_t < DT * 1.5 else m; last = m; last_t = age
	for i in n:
		var v := d.rotated(Vector3(0, 0, 1), r(-.07, .07)) * speed * r(.93, 1.05) + Vector3(b.vel.x * .5, 0, r(-.5, .5)); drop(from.lerp(m, float(i) / n), v, r(.05, .085), true)
	if rng.randf() < .35: drop(m, d.rotated(Vector3(0, 0, 1), r(-.7, .7)) * speed * r(.3, .6) + Vector3(0, 0, r(-1, 1)), r(.03, .055), false)
func glob(b) -> void: globs.append([mouth() + Vector3(b.face * .2, 0, 0), Vector3(b.face * 15.5, 4.2 + clampf(b.cmd.stick.y, -.5, .8) * 6.0, 0), 0.0])
func burst(p: Vector3, n: int, v: float) -> void:
	for i in n: var a := r(0, TAU); drop(p, Vector3(cos(a), absf(sin(a)) * 1.1, r(-.5, .5)) * v * r(.3, 1.0), r(.04, .12), false)
func floor_at(x: float, y: float) -> float:      # the first floor under this point, -99 = none
	var o := -99.0
	for p in L.PLATS: if x > p[0] and x < p[1] and p[2] <= y + .1: o = maxf(o, p[2])
	return o
func make_puddle(x: float, y: float) -> void:
	var f := floor_at(x, y)
	if f < -50.0: return
	puddle = {"x": x, "y": f, "t": 7.0}
	for i in 13: spots.append([Vector3(x + r(-.62, .62), f + .015, r(-.35, .55)), r(.22, .46), r(.14, .26), GOO[rng.randi() % 5], 7.0])
	for i in 6: spots.append([Vector3(x + r(-.7, .7), f + .03, r(-.2, .5)), r(.04, .07), .05, BITS[rng.randi() % 5], 7.0])

func step() -> void:
	var j = L.jake; var h = L.hero; var alive: bool = not (j.st in ["dead", "scene", "float"]); cd = maxi(0, cd - 1); age += DT; var B: Array = j.hurtbox.refresh(j.rig.pts) if alive else []
	var shield: bool = alive and j.st in ["guard", "guardhit"]; var bub: float = L._bubble(j)
	for d in drops:
		d[5] += DT; var v: Vector3 = d[1]; v.y -= 17.0 * DT; d[1] = v; var p: Vector3 = d[0]; var q := p + v * DT; d[0] = q
		if v.y < 0.0:
			for f in L.PLATS:
				if p.y >= f[2] and q.y <= f[2] + .03 and q.x > f[0] and q.x < f[1]:
					d[5] = 99.0
					if rng.randf() < .6: _spot(Vector3(q.x, f[2] + .012, q.z), d)
					break
		if not d[4] or d[5] > 90.0: continue
		var p2 := Vector2(q.x, q.y)
		for b in L.bullets: if b.by == j and b.p.distance_to(p2) < .4 and b.life > 0.0: b.life = -1.0; burst(q, 5, 4.0); L.sfx("splat", h, .5)
		var hit: bool = shield and p2.distance_to(j._mid()) < bub
		if not hit: hit = alive and j.hurtbox.touch(Vector2(p.x, p.y), p2, float(d[2])) != null
		if not hit: continue
		d[4] = false; d[1] = Vector3(-v.x * r(.05, .3), r(.5, 3.0), r(-1.5, 1.5)); d[2] *= .7
		if cd > 0: continue
		cd = 5
		if j.inv > 0: j.dodged(); continue
		drip = 150; L.strike(h, j, DRIP, int(signf(v.x)) if absf(v.x) > .5 else h.face, p2, "goo", false); L.sfx("splat", h, .55)
	drops = drops.filter(func(d): return d[5] < 2.2 and d[0].y > -14.0)
	for g in globs:
		g[2] += DT; g[1].y -= 15.0 * DT; var p: Vector3 = g[0]; g[0] = p + g[1] * DT; var p2 := Vector2(g[0].x, g[0].y); drop(p + Vector3(r(-.1, .1), r(-.12, .12), r(-.1, .1)), g[1] * r(.35, .7), r(.04, .09), false)
		var hit: bool = shield and p2.distance_to(j._mid()) < bub + .3
		if alive and j.hurtbox.touch(Vector2(p.x, p.y), p2, GLOB.radius) != null: hit = true
		if hit:
			if j.inv > 0: j.dodged(); continue
			g[2] = 99.0; drip = 210; burst(g[0], 26, 7.0); L.sfx("splat", h, 1.1); L.strike(h, j, GLOB, int(signf(g[1].x)), p2, "goo", false)
		elif g[1].y < 0.0 and floor_at(p.x, p.y) > -50.0 and g[0].y < floor_at(p.x, p.y) + .15:
			g[2] = 99.0; burst(g[0], 20, 5.0); L.sfx("splat", h, .8); for i in 5: spots.append([Vector3(p2.x + r(-.4, .4), floor_at(p.x, p.y) + .015, r(-.25, .4)), r(.14, .3), r(.1, .2), GOO[i], 3.5])
	globs = globs.filter(func(g): return g[2] < 3.0 and g[0].y > -14.0)
	for s in spots: s[4] -= DT
	spots = spots.filter(func(s): return s[4] > 0.0)
	while spots.size() > MAX: spots.pop_front()
	# he drips for a while
	if drip > 0 and alive:
		drip -= 1
		if drip % 7 == 0: var k: Array = B[rng.randi() % 3]; drop(Vector3(k[0].x + r(-.2, .2), k[0].y, r(.1, .35)), Vector3(r(-.3, .3), -.5, 0), r(.03, .06), false)
	if puddle:
		puddle.t -= DT
		if puddle.t <= 0.0: puddle = null
		elif alive and j.ground and j.inv == 0 and absf(j.pos.y - puddle.y) < .1 and absf(j.pos.x - puddle.x) < SLIP.radius and j.st in ["idle", "walk", "run", "dash", "skid", "land", "crouch", "attack", "charge"]:
			var dir: int = j.face if absf(j.vel.x) < .5 else int(signf(j.vel.x)); puddle = null; burst(Vector3(j.pos.x, j.pos.y + .1, .2), 18, 5.0); L.sfx("slip", j); L.say_at(j._mid() + Vector2(0, 1.4), "SLIPPED!", Color("d6e04a")); drip = 200
			L.stop_sfx("charge"); L.strike(h, j, SLIP, dir, j.pos + Vector2(0, .3), "slip", false); j.slip(dir)
			for s in spots: if s[4] > 1.0 and absf(s[0].x - j.pos.x) < 1.5: s[4] = r(.4, 1.0)
func _spot(p: Vector3, d: Array) -> void:
	var k: float = float(d[2]) * r(1.5, 2.6); spots.append([p, k, k * .6, d[3], r(1.4, 3.2)])

func show_all() -> void:
	var n := 0
	for g in globs:
		for i in 5: var o := Vector3(sin(i * 2.4 + g[2] * 14.0), cos(i * 1.9 + g[2] * 11.0), sin(i * 3.1)) * (.13 if i > 0 else 0.0); mm[0].set_instance_transform(n, Transform3D(Basis.from_scale(Vector3.ONE * (.27 if i == 0 else .16)), g[0] + o)); mm[0].set_instance_color(n, GOO[i] if i < 4 else BITS[0]); n += 1
	for d in drops:
		if n >= MAX: break
		var v: Vector3 = d[1]; var k := minf(v.length() * .16, 2.4); var s: float = d[2]; var b := Basis(Quaternion(Vector3.UP, v.normalized())) if v.length() > .3 and v.normalized().y > -.999 else Basis.IDENTITY
		mm[0].set_instance_transform(n, Transform3D(b * Basis.from_scale(Vector3(s, s * (1.0 + k), s)), d[0])); mm[0].set_instance_color(n, d[3]); n += 1
	mm[0].visible_instance_count = n; n = 0
	for s in spots: var k: float = clampf(s[4] * 2.0, 0.0, 1.0); mm[1].set_instance_transform(n, Transform3D(Basis.from_scale(Vector3(s[1] * k, .022, s[2] * k)), s[0])); mm[1].set_instance_color(n, s[3]); n += 1; if n >= MAX: break
	mm[1].visible_instance_count = n
