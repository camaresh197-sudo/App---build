extends Node3D
# The hero's special: what comes out of him. Drops fly, hit whoever is not on his side, land and stay as splats; a puddle makes them slip.
# Everybody's is in here together: two crowds of wet blobs, two draws.
const MAX := 400
const DT := 1.0 / 60.0
const GOO := [Color("7f8f22"), Color("93912a"), Color("6c7f1e"), Color("a39a3c"), Color("768a24")]
const BITS := [Color("e2741f"), Color("d8401f"), Color("f0d040"), Color("6fae2e"), Color("f3e6c0")]
var L
var drops: Array = []      # [pos, vel, size, colour, harmful, age, whose]
var spots: Array = []      # [pos, width, depth, colour, life]
var globs: Array = []      # [pos, vel, age, whose]
var puddles: Array = []    # {x, y, t, by}: one for each of them
var puddle = null:         # the first of them
	get: return puddles[0] if puddles else null
	set(v): puddles = [v] if v else []
var cd := {}               # slot -> steps until the stream hurts him again
const RUNS := [Color("5a3412"), Color("6b4018"), Color("4a290d"), Color("7a4c1e"), Color("5f3a14")]      # what chili dogs turn into (Jake's up special)
const BEANS := [Color("7c2a12"), Color("3a1c0a"), Color("c8902c"), Color("8a3a16"), Color("42220c")]
var stain := {}            # slot -> true: what drips off him is brown
var drip := {}             # slot -> steps he goes on dripping
var last := {}             # slot -> [where the mouth was a frame ago, when], so a fast stream has no holes
var age := 0.0
var mm: Array = []
const DRIP = preload("res://scripts/fight/attacks/hero/puke_drip.tres")
const RUNS_HIT = preload("res://scripts/fight/attacks/jake/runs.tres")
const GLOB = preload("res://scripts/fight/attacks/hero/puke_glob.tres")
const SLIP = preload("res://scripts/fight/attacks/hero/puke_slip.tres")
var rng := RandomNumberGenerator.new()

func build(level) -> void:
	L = level
	for i in 2:
		var q := MultiMesh.new(); q.transform_format = MultiMesh.TRANSFORM_3D; q.use_colors = true; var s := SphereMesh.new(); s.radius = 1.0; s.height = 2.0; s.radial_segments = 10; s.rings = 5; q.mesh = s; q.instance_count = MAX; q.visible_instance_count = 0
		var t := StandardMaterial3D.new(); t.vertex_color_use_as_albedo = true; t.vertex_color_is_srgb = true; t.roughness = .14; t.metallic_specular = .85; t.emission_enabled = true; t.emission = Color("3a4408"); t.emission_energy_multiplier = .30
		var n := MultiMeshInstance3D.new(); n.multimesh = q; n.material_override = t; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.custom_aabb = AABB(Vector3(-60, -40, -20), Vector3(120, 100, 40)); add_child(n); mm.append(q)
func clear() -> void: drops = []; spots = []; globs = []; puddles = []; drip = {}; stain = {}; show_all()
func r(a: float, b: float) -> float: return rng.randf_range(a, b)
func drop(p: Vector3, v: Vector3, size: float, harm: bool, by = null, brown := false) -> void:
	if drops.size() >= MAX: drops.pop_front()
	var bit := rng.randf() < .13; drops.append([p, v, size * (.62 if bit else 1.0), (BEANS if brown else BITS)[rng.randi() % 5] if bit else (RUNS if brown else GOO)[rng.randi() % 5], harm, 0.0, by, brown])
func mouth(b) -> Vector3: return b.rig.pts.get("MO", Vector3(b.pos.x, b.pos.y + 1.6, 0))

# one frame of it. ang: 0 = ahead, 90 = up
func stream(b, ang: float, speed: float, n := 5) -> void:
	var m := mouth(b); var a := deg_to_rad(ang); var d := Vector3(cos(a) * b.face, sin(a), 0)
	var w: Array = last.get(b.slot, [m, -1.0]); var from: Vector3 = w[0] + d * speed * DT if age - w[1] < DT * 1.5 else m; last[b.slot] = [m, age]
	for i in n:
		var v := d.rotated(Vector3(0, 0, 1), r(-.07, .07)) * speed * r(.93, 1.05) + Vector3(b.vel.x * .5, 0, r(-.5, .5)); drop(from.lerp(m, float(i) / n), v, r(.05, .085), true, b)
	if rng.randf() < .35: drop(m, d.rotated(Vector3(0, 0, 1), r(-.7, .7)) * speed * r(.3, .6) + Vector3(0, 0, r(-1, 1)), r(.03, .055), false)
# Jake's up special: a wide, loose jet out of the seat of his trousers. load: how fat he was, 0..1
func runs(b, n: int, load_: float) -> void:
	var big := lerpf(.75, 1.35, load_); var wide := lerpf(.12, .27, load_)
	var pe: Vector3 = b.rig.pts.get("PE", Vector3(b.pos.x, b.pos.y + .8, 0)); var m := pe + Vector3(-b.face * .16 + b.vel.x * DT, -.16 + b.vel.y * DT, 0)
	var w: Array = last.get(b.slot, [m, -1.0]); var from: Vector3 = w[0] if age - w[1] < DT * 1.5 else m; last[b.slot] = [m, age]
	for i in n:
		var d := Vector3(-b.face * .16, -1, 0).normalized().rotated(Vector3(0, 0, 1), r(-wide, wide))
		drop(from.lerp(m, float(i) / n) + Vector3(r(-.05, .05), 0, r(-.05, .05)), d * r(9.0, 14.0) + Vector3(b.vel.x * .3, 0, r(-1.1, 1.1)), r(.05, .10) * big, true, b, true)
	if rng.randf() < .7: drop(m, Vector3(r(-3.5, 3.5), r(-4.0, 1.0), r(-1.5, 1.5)), r(.03, .06), false, null, true)
func glob(b) -> void: globs.append([mouth(b) + Vector3(b.face * .2, 0, 0), Vector3(b.face * 15.5, 4.2 + clampf(b.cmd.stick.y, -.5, .8) * 6.0, 0), 0.0, b])
func burst(p: Vector3, n: int, v: float) -> void:
	for i in n: var a := r(0, TAU); drop(p, Vector3(cos(a), absf(sin(a)) * 1.1, r(-.5, .5)) * v * r(.3, 1.0), r(.04, .12), false)
func floor_at(x: float, y: float) -> float:      # the first floor under this point, -99 = none
	var o := -99.0
	for p in L.PLATS: if x > p[0] and x < p[1] and p[2] <= y + .1: o = maxf(o, p[2])
	return o
func make_puddle(b, x: float, y: float) -> void:
	var f := floor_at(x, y)
	if f < -50.0: return
	# a puddle patch lasts 9 s and takes TWO slips before it is used up: it is a zone the vaquero holds, not a one-shot trap
	puddles = puddles.filter(func(q): return q.by != b); puddles.append({"x": x, "y": f, "t": 9.0, "uses": 2, "by": b})
	for i in 13: spots.append([Vector3(x + r(-.62, .62), f + .015, r(-.35, .55)), r(.22, .46), r(.14, .26), GOO[rng.randi() % 5], 9.0])
	for i in 6: spots.append([Vector3(x + r(-.7, .7), f + .03, r(-.2, .5)), r(.04, .07), .05, BITS[rng.randi() % 5], 9.0])

func _open(o) -> bool: return not (o.st in ["dead", "scene", "float"])
func _shielded(o, p: Vector2, more := 0.0) -> bool: return o.st in ["guard", "guardhit"] and p.distance_to(o._mid()) < L._bubble(o) + more
func step() -> void:
	age += DT; var body := {}; var them := {}      # whose hurtboxes are where; who each one's can hit
	for o in L.fighters:
		cd[o.slot] = maxi(0, int(cd.get(o.slot, 0)) - 1); them[o] = L.foes(o).filter(_open)
		if _open(o): body[o.slot] = o.hurtbox.refresh(o.rig.pts)
	for d in drops:
		d[5] += DT; var v: Vector3 = d[1]; v.y -= 17.0 * DT; d[1] = v; var p: Vector3 = d[0]; var q := p + v * DT; d[0] = q
		if v.y < 0.0:
			for f in L.PLATS:
				if p.y >= f[2] and q.y <= f[2] + .03 and q.x > f[0] and q.x < f[1]:
					d[5] = 99.0
					if rng.randf() < .6: _spot(Vector3(q.x, f[2] + .012, q.z), d)
					break
		if not d[4] or d[5] > 90.0: continue
		var p2 := Vector2(q.x, q.y); var h = d[6]
		for b in L.bullets: if b.by.team != h.team and b.p.distance_to(p2) < .4 and b.life > 0.0: b.life = -1.0; burst(q, 5, 4.0); L.sfx("splat", h, .5)
		for j in them[h]:
			if absf(j.pos.x - q.x) > 3.0 or not _open(j) or not (_shielded(j, p2) or j.hurtbox.touch(Vector2(p.x, p.y), p2, float(d[2])) != null): continue
			d[4] = false; d[1] = Vector3(-v.x * r(.05, .3), r(.5, 3.0), r(-1.5, 1.5)); d[2] *= .7
			if cd[j.slot] > 0: break
			cd[j.slot] = 5
			if j.inv > 0: j.dodged(); break
			drip[j.slot] = 150; stain[j.slot] = d[7]; L.strike(h, j, RUNS_HIT if d[7] else DRIP, int(signf(v.x)) if absf(v.x) > .5 else h.face, p2, "goo", false); L.sfx("splat", h, .55); break
	drops = drops.filter(func(d): return d[5] < 2.2 and d[0].y > -14.0)
	for g in globs:
		g[2] += DT; g[1].y -= 15.0 * DT; var p: Vector3 = g[0]; g[0] = p + g[1] * DT; var p2 := Vector2(g[0].x, g[0].y); var h = g[3]; drop(p + Vector3(r(-.1, .1), r(-.12, .12), r(-.1, .1)), g[1] * r(.35, .7), r(.04, .09), false)
		var through := false
		for j in them[h]:
			if not _open(j) or not (_shielded(j, p2, .3) or j.hurtbox.touch(Vector2(p.x, p.y), p2, GLOB.radius) != null): continue
			if j.inv > 0: j.dodged(); through = true; continue
			g[2] = 99.0; drip[j.slot] = 210; stain[j.slot] = false; burst(g[0], 26, 7.0); L.sfx("splat", h, 1.1); L.strike(h, j, GLOB, int(signf(g[1].x)), p2, "goo", false); break
		if g[2] < 90.0 and not through and g[1].y < 0.0 and floor_at(p.x, p.y) > -50.0 and g[0].y < floor_at(p.x, p.y) + .15:
			g[2] = 99.0; burst(g[0], 20, 5.0); L.sfx("splat", h, .8); for i in 5: spots.append([Vector3(p2.x + r(-.4, .4), floor_at(p.x, p.y) + .015, r(-.25, .4)), r(.14, .3), r(.1, .2), GOO[i], 3.5])
	globs = globs.filter(func(g): return g[2] < 3.0 and g[0].y > -14.0)
	for s in spots: s[4] -= DT
	spots = spots.filter(func(s): return s[4] > 0.0)
	while spots.size() > MAX: spots.pop_front()
	# they drip for a while
	for i in drip:
		if drip[i] <= 0 or not body.has(i): continue
		drip[i] -= 1
		if drip[i] % 7 == 0: var k: Array = body[i][rng.randi() % 3]; drop(Vector3(k[0].x + r(-.2, .2), k[0].y, r(.1, .35)), Vector3(r(-.3, .3), -.5, 0), r(.03, .06), false, null, stain.get(i, false))
	for u in puddles:
		u.t -= DT
		if u.t <= 0.0: continue
		for j in them[u.by]:
			if not (j.ground and j.inv == 0 and absf(j.pos.y - u.y) < .1 and absf(j.pos.x - u.x) < SLIP.radius and j.st in ["idle", "walk", "run", "dash", "skid", "land", "crouch", "attack", "charge"]): continue
			var dir: int = j.face if absf(j.vel.x) < .5 else int(signf(j.vel.x))
			u.uses = int(u.get("uses", 1)) - 1
			if u.uses <= 0: u.t = 0.0
			else: u.t = minf(u.t, 3.0)      # one slip used up: what is left dries out sooner
			burst(Vector3(j.pos.x, j.pos.y + .1, .2), 18, 5.0); L.sfx("slip", j); L.say_at(j._mid() + Vector2(0, 1.4), "SLIPPED!", Color("d6e04a")); drip[j.slot] = 200
			L.stop_sfx("charge"); L.strike(u.by, j, SLIP, dir, j.pos + Vector2(0, .3), "slip", false); j.slip(dir); j.tar = 1.0      # coated: slower when he gets up
			for s in spots: if s[4] > 1.0 and absf(s[0].x - j.pos.x) < 1.5: s[4] = r(.4, 1.0)
			break
	puddles = puddles.filter(func(u): return u.t > 0.0)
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
