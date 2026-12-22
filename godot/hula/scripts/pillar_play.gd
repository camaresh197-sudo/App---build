extends RefCounted
# Pillar gameplay on top of pillar.gd (held there as `play`):
#  CLIMB: a course of boost rings, mirror walls with a gap (or punch through), spinning light arms, a falling mirror ball,
#         gold notes to punch back at Jeff, and a TURBO meter.
#  BOSS:  1 POPSTAR JEFF  - notes, laser, shit; gold notes are sent back with a well-timed GUARD
#         2 DJ JEFF       - locked in the sound cage: break the amps while the floor burns lane by lane on the beat
#         3 HEARTBREAKER  - the shell is off and his heart shows: parry the lunge, then shoot the heart. Then rip it out.
const Fx := preload("res://scripts/pillar_fx.gd")
const BT := 0.446428571
const PH_HP := 1000.0
const NAMES := ["", "POPSTAR JEFF", "DJ JEFF", "HEARTBREAKER JEFF"]
const SUBS := ["", "ROUND 1", "ROUND 2 — THE FLOOR IS LAVA", "ROUND 3 — SHOOT THE HEART"]
const SEQ := {1: ["gold", "laser", "gold", "shit", "bass", "gold"], 2: ["discs", "bass", "discs", "laser"], 3: ["lunge", "shock", "lunge", "beam", "shit", "lunge", "shock", "beam"]}
const COURSE := [[14.0, "rings"], [36.0, "wall"], [48.0, "rings"], [66.0, "spin"], [84.0, "rings"], [108.0, "wall"], [116.0, "ball"], [146.0, "rings"], [171.0, "spin"], [183.0, "wall"], [198.0, "rings"], [221.0, "wall"]]
const CLIMB_FLOOR := 2700.0      # the most he can lose on the way up
const RING_N := 6
const RING_DY := 3.4
const LANES := 5
const LANE_W := 0.42

var L                            # pillar.gd
var od := 0.0                    # overdrive meter (0..100)
var od_t := 0.0                  # overdrive running
var streak := 0
var ci := 0                      # next course entry
var rings: Array = []            # {y, a, n, got, last}
var walls: Array = []            # {y, a, hp[12], n[12], root, done}
var spins: Array = []            # {y, a, w, n}
var ball := {}                   # {gap, a, hp, n, spin}
var punch_n := 0
var flash_ring := 0.0

var ph := 1
var trans := 0.0                 # seconds into a phase change (0 = none)
var trans_to := 0
var cages := 0
var guard_age := 0.0
var heart_t := 0.0               # heart open for this long
var heart: Node3D; var heart_mi: MeshInstance3D; var heart_mt: ShaderMaterial
var lg := {}                     # lunge
var shocks: Array = []           # {t, n, hit}
var sb := {}                     # sweeping heart beam
var lanes: Array = []            # {floor, wall, fm, wm}
var lane_hot := [false, false, false, false, false]
var lane_cyc := -1; var lane_fired := true; var lane_phase := 0.0; var lane_clock := 0.0
var grab := 0.0; var grab_t := 0.0
var look := 0.0                  # 1..3, eases between the phases' skies
var bolt_l := 0.0                # lightning
var perfects := 0
var layer: AudioStreamPlayer
var layer_nm := ""
var calls := {}

func _init(level) -> void:
	L = level
	var p := "res://data/data_pillar_outro.json"
	if FileAccess.file_exists(p):
		var j = JSON.parse_string(FileAccess.get_file_as_string(p))
		if j is Dictionary: calls = j.get("calls", {})

static func orb(a: float, y: float, r := 17.5) -> Vector3: return Vector3(sin(a) * r, y, cos(a) * r)

func beat() -> float: return float(L.loop_t) / BT

func call_jeff(id: String) -> void:
	if calls.has(id): L._play_vox(str(calls[id]["file"]), calls[id], L.vox_p)

# ================================================================ CLIMB
func clear_course() -> void:
	for r in rings: r.n.queue_free()
	for w in walls: w.root.queue_free()
	for s in spins: s.n.queue_free()
	if ball.has("n"): ball["n"].queue_free()
	rings.clear(); walls.clear(); spins.clear(); ball = {}

func reset_climb(h: float) -> void:
	clear_course(); clear_fight()
	od = 0.0; od_t = 0.0; streak = 0; ph = 1; look = 0.0; cages = 0; trans = 0.0; perfects = 0
	ci = 0
	while ci < COURSE.size() and float(COURSE[ci][0]) < h + 9.0: ci += 1
	set_layer("")

func near_gate() -> bool:                              # Jeff holds his fire while one of these is close
	if not ball.is_empty(): return true
	for w in walls:
		if not w.done and w.y > L.climb_h - 0.5 and w.y - L.climb_h < 13.0: return true
	for s in spins:
		if s.y > L.climb_h - 0.6 and s.y - L.climb_h < 9.0: return true
	return false

func climb_mul() -> float:
	if od_t > 0.0: return 2.9
	return 0.62 if not ball.is_empty() else 1.0

func _spawn_course() -> void:
	while ci < COURSE.size() and float(COURSE[ci][0]) - L.climb_h < 30.0:
		var y: float = COURSE[ci][0]; var kind: String = COURSE[ci][1]
		if kind == "ball":
			if y - L.climb_h > 2.0: return
			L._beam_off(); L.climb_atk = ""
		ci += 1
		match kind:
			"rings":
				var a: float = L.th; var dir := 1.0 if randf() < 0.5 else -1.0
				for k in RING_N:
					if k > 0:
						if k % 3 == 0 and randf() < 0.6: dir = -dir
						a += dir * randf_range(0.20, 0.36)
					var last := k == RING_N - 1
					var col: Color = Color("ffd23e") if last else (Color("39d5ff") if k % 2 == 0 else Color("ff5fae"))
					var n := Node3D.new(); L.world.add_child(n)
					Fx.node(n, Fx.ring(), Fx.paint(col, 0.95, 0.75)); Fx.halo(n, 5.4, Color(col.r, col.g, col.b, 0.28))
					n.position = orb(a, y + RING_DY * float(k)); n.rotation.y = a
					rings.append({"y": y + RING_DY * float(k), "a": wrapf(a, -PI, PI), "n": n, "got": -1.0, "last": last})
			"wall":
				var side := 1.0 if randf() < 0.5 else -1.0
				var ga: float = L.th + side * randf_range(1.15, 1.55)
				var root := Node3D.new(); L.world.add_child(root); root.position.y = y; root.rotation.y = ga
				var hp: Array = []; var ns: Array = []
				for k in 12:
					var open := k <= 1 or k == 11
					hp.append(0 if open else 3)
					var sa := TAU * float(k) / 12.0
					if open:
						ns.append(null)
						continue
					var mt := Fx.sm(Fx.WALL); mt.set_shader_parameter("seed", float(k) + float(ci) * 13.0)
					var mi := Fx.node(root, Fx.sector(4.72, 25.0, PI / 12.0 - 0.006, 0.7), mt); mi.rotation.y = sa
					ns.append(mi)
				for sd in [-1.0, 1.0]:                            # the gap's edges are lit green
					var ea: float = sd * PI * 0.25
					var bm := Fx.beam(root, 0.34, 20.5, Color(0.25, 1.0, 0.45, 0.95)); bm.position = Vector3(sin(ea) * 14.9, 0, cos(ea) * 14.9); bm.rotation = Vector3(PI * 0.5, ea, 0)
				walls.append({"y": y, "a": wrapf(ga, -PI, PI), "hp": hp, "n": ns, "root": root, "done": false})
				L._banner("MIRROR WALL!", Color("ffd23e"), 1.3); L._sfx("alarm", 0.6)
			"spin":
				for q in 2:
					var n := Node3D.new(); L.world.add_child(n); n.position.y = y + 5.0 * float(q)
					var c: Color = Color(1.0, 0.25, 0.55, 1.0) if q == 0 else Color(0.25, 0.75, 1.0, 1.0)
					for k in 4:
						var sa := TAU * float(k) / 4.0
						var bm := Fx.beam(n, 0.42, 20.0, c); bm.position = Vector3(sin(sa) * 14.6, 0, cos(sa) * 14.6); bm.rotation = Vector3(PI * 0.5, sa, 0)
						var hub := Fx.node(n, Fx._box(Vector3(1.0, 1.2, 0.9)), Fx.paint(Color("2a2440"), 1.0), Vector3(sin(sa) * 4.9, 0, cos(sa) * 4.9)); hub.rotation.y = sa
					spins.append({"y": y + 5.0 * float(q), "a": L.th + 0.7, "w": 0.62 if q == 0 else -0.62, "n": n})
				L._banner("LASER WHEELS!  TIME IT!", Color("ff7ab8"), 1.4); L._sfx("alarm", 0.6)
			"ball":
				var n := Node3D.new(); L.world.add_child(n)
				var mt := Fx.sm(Fx.WALL); mt.set_shader_parameter("seed", 5.0)
				var core := Fx.node(n, Fx._sph(3.0, 26), Fx.paint(Color("8a8fc0"), 1.0, 0.05)); core.name = "core"
				var tx: Array = []; var tc: Array = []
				for i in 240:
					var yy := 1.0 - 2.0 * (float(i) + 0.5) / 240.0; var a := float(i) * 2.39996
					var nn := Vector3(cos(a) * sqrt(1.0 - yy * yy), yy, sin(a) * sqrt(1.0 - yy * yy))
					var c: Color = Color.WHITE if i % 7 == 0 else (Color.from_hsv(fmod(float(i) * 0.137, 1.0), 0.45, 1.0) if i % 3 == 0 else Color("aeb8ee"))
					tx.append(Transform3D(Basis.looking_at(nn, Vector3.UP if absf(nn.y) < 0.95 else Vector3.RIGHT), nn * 3.02)); tc.append(c)
				L.dress._batch(core, Fx._box(Vector3(0.36, 0.36, 0.08)), tx, tc)
				Fx.halo(n, 11.0, Color(0.7, 0.8, 1.0, 0.45))
				ball = {"gap": 26.0, "a": L.th, "hp": 7, "n": n, "core": core, "hit": 0.0}
				L._banner_force("MIRROR BALL!  PUNCH IT!", Color("9fe8ff"), 2.0); L._sfx("alarm", 1.0)
				L._jplay("pillar_throw", 0.1, 1.0, true)

var told_ring := false; var told_od := false
func climb(dt: float, h0: float) -> void:                 # h0 = height before this frame's move
	var h: float = L.climb_h; var th: float = L.th
	if od_t > 0.0:
		od_t -= dt; L.climb_kick = maxf(L.climb_kick, 0.35); L._speed_v = 0.0
		if od_t <= 0.0: L.climb_mercy = maxf(L.climb_mercy, 0.8)
	flash_ring = maxf(0.0, flash_ring - dt * 2.5)
	_spawn_course()
	if not told_ring and not rings.is_empty(): told_ring = true; L._banner("CLIMB THROUGH THE RINGS!  THEY CHARGE YOUR TURBO", Color("9fe8ff"), 1.8)
	if od >= 100.0 and not told_od: told_od = true; L._banner_force("TURBO READY!  RAM THROUGH EVERYTHING", Color("ffd23e"), 1.8)
	# rings
	var kr: Array = []
	for r in rings:
		if r.got >= 0.0:
			r.got += dt * 3.2; r.n.scale = Vector3.ONE * (1.0 + r.got * 1.2); r.n.position.y += dt * 9.0
		else:
			r.n.rotation.y += dt * 1.4; r.n.scale = Vector3.ONE * (1.0 + 0.07 * exp(-fposmod(beat(), 1.0) * 3.0))
			if h0 < r.y and h >= r.y:
				if absf(wrapf(r.a - th, -PI, PI)) < 0.135 or od_t > 0.0:
					r.got = 0.0; streak += 1; flash_ring = 1.0
					od = minf(100.0, od + 11.0)
					L.score += 40 + 10 * mini(streak, 12); L.climb_vel = maxf(L.climb_vel, 6.0)
					L._popup(L._cpos + L._cfw * 3.0, "+%d" % (40 + 10 * mini(streak, 12)), Color("9fe8ff"))
					L._sfx("power" if r.last else "clank", 0.5)
					if r.last and streak >= RING_N and streak % RING_N == 0:
						L.score += 300; od = minf(100.0, od + 15.0)
						L._banner("PERFECT LINE!  +300", Color("ffd23e"), 1.2)
				else: streak = 0
		if r.got > 1.0 or r.y < h - 7.0: r.n.queue_free()
		else: kr.append(r)
	rings = kr
	# walls
	var kw: Array = []
	for w in walls:
		for k in 12:
			if w.n[k] == null: continue
			var mt: ShaderMaterial = w.n[k].material_override
			mt.set_shader_parameter("beat", beat())
			mt.set_shader_parameter("hit", maxf(0.0, float(mt.get_shader_parameter("hit") if mt.get_shader_parameter("hit") != null else 0.0) - dt * 5.0))
		if h0 < w.y - 1.2 and h >= w.y - 1.2 and not w.done:
			var k := sector_of(w, th)
			if int(w.hp[k]) > 0:
				if od_t > 0.0: _smash(w, k)
				else:
					L.climb_h = w.y - 1.5; L.climb_vel = -13.0; streak = 0
					L._hurt(9.0, "BONK!"); L._sfx("clank", 1.0); L.climb_kick = 1.0
			else:
				w.done = true; L.score += 120; od = minf(100.0, od + 8.0)
				L._popup(L._cpos + L._cfw * 3.0, "THROUGH! +120", Color("7dff9a"))
		elif h > w.y: w.done = true
		if w.y < h - 9.0: w.root.queue_free()
		else: kw.append(w)
	walls = kw
	# spinning arms
	var ks: Array = []
	for s in spins:
		s.a = wrapf(s.a + s.w * dt, -PI, PI); s.n.rotation.y = s.a
		if absf(s.y - h) < 0.75 and od_t <= 0.0:
			for k in 4:
				if absf(wrapf(s.a + PI * 0.5 * float(k) - th, -PI, PI)) < 0.055:
					L._hurt(11.0, "ZAPPED!"); streak = 0
					break
		if h0 < s.y + 0.75 and h >= s.y + 0.75 and L.climb_mercy <= 0.0:
			L.score += 80; od = minf(100.0, od + 6.0); L._popup(L._cpos + L._cfw * 3.0, "CLEAN! +80", Color("7dff9a"))
		if s.y < h - 7.0: s.n.queue_free()
		else: ks.append(s)
	spins = ks
	# mirror ball: rides down toward you; every punch knocks it back up
	if not ball.is_empty():
		ball["a"] = lerp_angle(ball["a"], th, 1.0 - pow(0.10, dt)); ball["hit"] = maxf(0.0, ball["hit"] - dt * 4.0)
		ball["gap"] = float(ball["gap"]) - dt * (5.4 if float(ball["gap"]) > 12.0 else 3.3)
		var n: Node3D = ball["n"]; n.position = orb(ball["a"], h + ball["gap"])
		(ball["core"] as Node3D).rotation += Vector3(0.5, 1.6, 0.2) * dt; n.scale = Vector3.ONE * (1.0 + 0.10 * float(ball["hit"]))
		if float(ball["gap"]) < 2.4:
			if od_t > 0.0: _ball_break()
			elif absf(wrapf(float(ball["a"]) - th, -PI, PI)) < 0.22:
				L._hurt(18.0, "CRUSHED!"); L.climb_vel = -14.0; L._sfx("clank", 1.0); _ball_gone()
			else: L._popup(n.position, "MISSED!", Color("9fe8ff")); _ball_gone()

func _ball_gone() -> void:
	ball["n"].queue_free(); ball = {}

func _ball_break() -> void:
	var p: Vector3 = ball["n"].position
	for i in 5: L._spark_at(p + Vector3(randf_range(-2, 2), randf_range(-2, 2), randf_range(-2, 2)), Color.from_hsv(randf(), 0.4, 1.0), 16)
	L.score += 1000; od = 100.0
	L._banner_force("BALL BUSTED!  +1000  TURBO READY!", Color("ffd23e"), 1.8); L._sfx("punchfire", 1.0); L._sfx("power", 0.8)
	if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.4)
	_ball_gone()

func sector_of(w: Dictionary, a: float) -> int:
	return posmod(int(round(wrapf(a - float(w.a), -PI, PI) / (TAU / 12.0))), 12)

func _smash(w: Dictionary, k: int) -> void:
	w.hp[k] = 0; w.done = true
	if w.n[k] != null: w.n[k].queue_free(); w.n[k] = null
	for i in 3: L._spark_at(orb(L.th + randf_range(-0.15, 0.15), w.y), Color("ffd0f0"), 14)
	L.score += 200; L._popup(orb(L.th, w.y), "SMASH! +200", Color("ffd23e")); L._sfx("punchfire", 0.9)
	if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.3)

func arrive(b: Dictionary) -> float:                      # seconds until a projectile reaches your height (climb) or you (fight)
	if L.state == "climb":
		var v := -float(b.vel.y)
		return (float(b.pos.y) - L.climb_h) / v if v > 1.0 else 99.0
	return (b.pos - L._cpos).length() / maxf(1.0, b.vel.length())

func in_lane(b: Dictionary) -> bool:
	return absf(wrapf(atan2(float(b.pos.x) + float(b.vel.x) * arrive(b), float(b.pos.z) + float(b.vel.z) * arrive(b)) - L.th, -PI, PI)) < 0.24

func punch() -> void:                                     # climb: throw a fist upward at whatever is in the way
	if L.state != "climb" or L.fire_cd > 0.0 or L.finished: return
	L.fire_cd = 0.36; L.muzzle_t = 0.09; punch_n += 1; L._sfx("whoosh", 0.7)
	var f: Vector3 = L._fist_world()
	var best := -1; var bt := 0.42
	for i in L.bolts.size():
		var b: Dictionary = L.bolts[i]
		if b.kind == "lob" or b.get("ret", false): continue
		var ta := arrive(b)
		if ta > -0.02 and ta < bt + (0.12 if b.get("gold", false) else 0.0) and in_lane(b): best = i; bt = minf(ta, 0.42)
	if best >= 0:
		var b: Dictionary = L.bolts[best]
		L.tracers.append({"a": f, "b": b.pos, "t": 0.14, "col": Color(1.0, 0.9, 0.5)})
		if b.get("gold", false): return_note(b)
		else:
			L.bolts.remove_at(best); if b.n: b.n.queue_free()
			L._spark_at(b.pos, Color("ffe36a"), 12); L._sfx("bonk", 0.6)
			if b.kind == "turd":
				L.splat_t = 0.8; L._sfx("splat", 0.8); L._popup(L._cpos + L._cfw * 3.0, "EW! +20", Color("c98b4a")); L.score += 20
			else: L._popup(L._cpos + L._cfw * 3.0, "SMASHED! +40", Color("ffe36a")); L.score += 40
		return
	if not ball.is_empty() and float(ball["gap"]) < 17.0 and absf(wrapf(float(ball["a"]) - L.th, -PI, PI)) < 0.3:
		var bp: Vector3 = ball["n"].position
		L.tracers.append({"a": f, "b": bp, "t": 0.14, "col": Color(0.6, 0.95, 1.0)}); L._spark_at(bp, Color("d8f4ff"), 16); L._sfx("bonk", 0.8)
		ball["hp"] = int(ball["hp"]) - 1; ball["gap"] = float(ball["gap"]) + 1.3; ball["hit"] = 1.0
		L.climb_kick = maxf(L.climb_kick, 0.4)
		if int(ball["hp"]) <= 0: _ball_break()
		else: L._popup(bp, str(ball["hp"]), Color("9fe8ff"))
		return
	for w in walls:
		if w.done or w.y - L.climb_h > 15.0 or w.y < L.climb_h: continue
		var k := sector_of(w, L.th)
		if int(w.hp[k]) <= 0: continue
		var p := orb(L.th, w.y - 0.4)
		L.tracers.append({"a": f, "b": p, "t": 0.14, "col": Color(1.0, 0.7, 0.9)}); L._spark_at(p, Color("ffd0f0"), 12); L._sfx("clank", 0.8)
		w.hp[k] = int(w.hp[k]) - 1
		if int(w.hp[k]) <= 0: _smash(w, k); w.done = false
		else:
			var mt: ShaderMaterial = w.n[k].material_override
			mt.set_shader_parameter("crack", (3.0 - float(w.hp[k])) / 2.0); mt.set_shader_parameter("hit", 0.6)
		return
	L.tracers.append({"a": f, "b": L._cpos + L._cfw * 24.0, "t": 0.1, "col": Color(0.6, 0.85, 1.0)})

func turbo() -> void:
	if L.state != "climb" or od < 100.0 or od_t > 0.0: return
	od = 0.0; od_t = 2.2
	L._banner_force("TURBO!!!", Color("ffd23e"), 1.2); L._sfx("boost", 1.0); L._say_suit("punch")
	for b in L.bolts:
		if b.n: b.n.queue_free()
	L.bolts.clear(); L.pending.clear(); L._beam_off(); L.volley_t = 0.0; L.volley_armed = false
	if not ball.is_empty(): _ball_break(); od = 0.0

func return_note(b: Dictionary) -> void:                  # back to sender
	b["ret"] = true; b["gold"] = false; b["drop"] = false; b.t = 0.0; b.life = 6.0
	var to: Vector3 = L.chest_or_self()
	b.vel = (to - b.pos).normalized() * (130.0 if L.state == "climb" else 26.0)
	b["fly"] = (to - b.pos).length() / b.vel.length()
	perfects += 1; od = minf(100.0, od + 12.0)
	L.score += 150; L._popup(L._cpos + L._cfw * 3.0, "RETURN TO SENDER! +150", Color("ffd23e")); L._sfx("bonk", 1.0); L._sfx("whoosh", 0.8)
	L._spark_at(b.pos, Color("ffe36a"), 20)

func note_home(b: Dictionary) -> void:                    # a returned note reaches Jeff
	var c: Vector3 = L.chest_or_self(); L._spark_at(c, Color("ffe36a"), 22); L._sfx("punchfire", 0.7); L.jflash = 1.0
	if L.state == "climb":
		L.jeff_hp = maxf(CLIMB_FLOOR, L.jeff_hp - 50.0)
		L._popup(L._cpos + L._cfw * 4.0 + Vector3(0, 0.7, 0), "JEFF -50", Color("ff7ab8"))
	else:
		hit_jeff(95.0); L.jstagger_t = maxf(L.jstagger_t, 0.9); L._jplay("pillar_stagger", 0.1, 1.0, true); L._popup(c + Vector3(0, 1.6, 0), "95!", Color("ffd23e"))
		if randf() < 0.5: call_jeff("rude")

# ================================================================ BOSS
# ================================================================ the sky of the climb
const VCOL := [   # height, low, middle, high
	[0.0, Color("ff5a7a"), Color("7a1e8c"), Color("1a0a48")], [60.0, Color("ff3f9d"), Color("5a1a9a"), Color("140a44")],
	[110.0, Color("a23cff"), Color("2c1890"), Color("060626")], [160.0, Color("2fa0e8"), Color("1a2a9a"), Color("08103c")], [205.0, Color("ff7a3c"), Color("8a2080"), Color("130c3c")], [240.0, Color("ff6f30"), Color("8a2060"), Color("130c3c")]]
var vort: MeshInstance3D
func _vortex() -> void:
	if L.state != "climb":
		if vort: vort.visible = false
		return
	if vort == null:
		var c := CylinderMesh.new(); c.top_radius = 30.0; c.bottom_radius = 150.0; c.height = 420.0; c.radial_segments = 48; c.rings = 8; c.cap_top = false; c.cap_bottom = false
		vort = Fx.node(L.world, c, Fx.sm(Fx.VORTEX)); (vort.material_override as ShaderMaterial).render_priority = -100; vort.extra_cull_margin = 1000.0; vort.material_override.set_shader_parameter("nz", Fx.noise_tex())
	var h: float = L.climb_h; vort.visible = true; vort.position = Vector3(0, h + 150.0, 0)
	var i := 1
	while i < VCOL.size() - 1 and h > float(VCOL[i][0]): i += 1
	var u := smoothstep(float(VCOL[i - 1][0]), float(VCOL[i][0]), h); var mt: ShaderMaterial = vort.material_override
	for k in 3: mt.set_shader_parameter(["lo", "mid", "hi"][k], (VCOL[i - 1][k + 1] as Color).lerp(VCOL[i][k + 1], u))
	mt.set_shader_parameter("climb", h); mt.set_shader_parameter("beat", beat()); mt.set_shader_parameter("rush", clampf(od_t, 0.0, 1.0)); mt.set_shader_parameter("alpha", 1.0 - smoothstep(205.0, 232.0, h))

var booth: Node3D; var cans: Node3D; var plates: Array = []; var bars: Array = []; var booth_k := 0.0
func _booth_make() -> void:                                # round 2: he plays behind his own decks, headphones on
	booth = Node3D.new(); L.world.add_child(booth)
	var pink := Fx.paint(Color("ff3f9d"), 0.95); var dark := Fx.paint(Color("231a3c"), 0.9); var gold := Fx.paint(Color("ffc531"), 1.0)
	Fx.node(booth, Fx._box(Vector3(4.6, 1.55, 0.9)), dark, Vector3(0, 0.78, 0))
	Fx.node(booth, Fx._box(Vector3(4.9, 0.14, 1.25)), pink, Vector3(0, 1.62, 0.02), Vector3(-6, 0, 0))
	for y in [0.10, 1.50]: Fx.node(booth, Fx._box(Vector3(4.66, 0.07, 0.96)), gold, Vector3(0, y, 0))
	for s in [-1.0, 1.0]:
		Fx.node(booth, Fx._cyl(0.62, 0.66, 0.10, 32), gold, Vector3(1.45 * s, 1.74, 0.02))
		var d := Fx.node(booth, Fx.disc(), Fx.paint(Color("3bd6ff") if s < 0.0 else Color("c86bff"), 0.95, 0.5), Vector3(1.45 * s, 1.83, 0.02)); d.scale = Vector3.ONE * 0.62; plates.append(d)
		Fx.node(booth, Fx._box(Vector3(0.36, 1.2, 0.5)), pink, Vector3(2.45 * s, 0.78, 0), Vector3(0, 0, -6.0 * s))
	for i in 5: Fx.node(booth, Fx._cyl(0.06, 0.07, 0.12, 12), gold, Vector3(-0.4 + 0.2 * float(i), 1.76, 0.15 * float(i % 2)))
	for i in 15:
		var mt := StandardMaterial3D.new(); mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; mt.albedo_color = Color.from_hsv(0.5 + 0.42 * float(i) / 14.0, 0.75, 1.0)
		bars.append(Fx.node(booth, Fx._box(Vector3(0.19, 1.0, 0.04)), mt, Vector3(-1.82 + 0.26 * float(i), 0.8, 0.47)))
	var ba := BoneAttachment3D.new(); L.jskel.add_child(ba); ba.bone_name = "head"
	cans = Node3D.new(); ba.add_child(cans); cans.position = Vector3(0, 0.075, 0.0)
	for s in [-1.0, 1.0]:
		Fx.node(cans, Fx._cyl(0.075, 0.085, 0.06, 24), dark, Vector3(0.155 * s, 0, 0), Vector3(0, 0, 90))
		Fx.node(cans, Fx._tor(0.045, 0.085, 24, 8), Fx.paint(Color("3bd6ff"), 1.0, 1.2), Vector3(0.19 * s, 0, 0), Vector3(0, 0, 90))
	booth.visible = false; cans.visible = false

func _booth_tick(dt: float) -> void:
	var on: bool = L.state == "fight" and ((ph == 2 and (trans <= 0.0 or trans_to == 2)) or (trans_to == 2 and trans > 1.0))
	booth_k = move_toward(booth_k, 1.0 if on else 0.0, dt * (2.2 if on else 1.4))
	if booth_k <= 0.0:
		if booth: booth.visible = false; cans.visible = false
		return
	if booth == null: _booth_make()
	var e := 1.0 - pow(1.0 - booth_k, 3.0); var a: float = L.jeff.rotation.y; var b := beat()
	booth.visible = true; cans.visible = on
	booth.position = Vector3(L.jeff.position.x + sin(a) * 1.75, L.TOP_Y - 2.3 * (1.0 - e), L.jeff.position.z + cos(a) * 1.75); booth.rotation.y = a
	for i in 2: plates[i].rotation.y = -L.t * 3.6 + (1.6 * sin(L.t * 14.0) if fposmod(b * 0.25 + float(i) * 0.5, 1.0) < 0.2 else 0.0)
	for i in bars.size():
		var h := 0.12 + 0.95 * pow(0.5 + 0.5 * sin(b * PI * (1.0 + float(i % 3)) + float(i) * 2.4), 2.0) * (0.55 + 0.45 * exp(-fposmod(b, 1.0) * 3.0))
		bars[i].scale.y = h; bars[i].position.y = 0.22 + h * 0.5

func clear_fight() -> void:
	for s in shocks: s.n.queue_free()
	shocks.clear(); lg = {}; heart_t = 0.0
	if sb.has("n"): sb["n"].queue_free()
	sb = {}; lanes_show(false)
	if heart: heart.visible = false

func enter_fight() -> void:
	clear_course(); clear_fight()
	ph = 1; trans = 0.0; cages = 0; look = 1.0; grab = 0.0; guard_age = 0.0; od_t = 0.0
	set_layer("")
	call_card(1)

var card_t := 0.0; var card_n := 0
func call_card(n: int) -> void: card_t = 2.8; card_n = n

func set_layer(nm: String) -> void:                       # extra drums and bass on top of the fight loop
	if nm == layer_nm: return
	layer_nm = nm
	if layer == null:
		layer = AudioStreamPlayer.new(); layer.bus = "AnthemMusic"; layer.volume_db = -10.5; L.add_child(layer)
	layer.stop()
	var f := "res://audio/pillar/pillar_loop_%s.ogg" % nm
	if nm != "" and ResourceLoader.exists(f):
		layer.stream = load(f); layer.play(clampf(float(L.loop_t), 0.0, 28.5))

func loop_again() -> void:
	if layer and layer_nm != "": layer.play()

func hit_jeff(d: float) -> void:
	var fl: float = PH_HP * float(3 - ph)
	L.jeff_hp = maxf(fl, L.jeff_hp - d)

func shot_dmg() -> float:
	var d := 16.0
	if ph == 3: d = 34.0 if heart_t > 0.0 else 6.0
	if L.jstagger_t > 0.0 and ph < 3: d *= 1.5
	return d

func duet_ok() -> bool: return ph == 1 and L.jeff_hp <= 2500.0

func next_atk() -> String:
	if L.fight_phase == "cage": return "discs"
	var s: Array = SEQ[ph]
	L.fight_atk_i += 1
	return s[(L.fight_atk_i - 1) % s.size()]

func busy() -> bool: return trans > 0.0 or not lg.is_empty() or not sb.is_empty() or not shocks.is_empty() or grab_t > 0.0 or heart_t > 0.0

# Jeff's own movement while he lunges or is stunned at the end of it; false = pillar.gd's idle drift
func jeff_move(dt: float) -> bool:
	if lg.is_empty(): return false
	var lt: float = lg["t"]; var p: Vector3 = lg["to"]
	var home := Vector3(0, L.TOP_Y, 0); var u := 0.0
	if lt < 0.95: u = -0.16 * smoothstep(0.1, 0.8, lt)                          # he leans away before he goes
	elif lt < 1.22: u = pow((lt - 0.95) / 0.27, 1.6)
	elif lt < 1.22 + float(lg["stay"]): u = 1.0
	else: u = 1.0 - smoothstep(0.0, 0.5, lt - 1.22 - float(lg["stay"]))
	var y: float = 1.1 * sin(PI * clampf((lt - 0.95) / 0.27, 0.0, 1.0))
	L.jeff.position = home.lerp(p, u) + Vector3(0, y, 0)
	return true

func fight(dt: float) -> void:
	if L.guard_on: guard_age += dt
	else: guard_age = 0.0
	card_t = maxf(0.0, card_t - dt)
	if ph == 3 and trans <= 0.0 and heart and not heart.visible: heart.visible = true
	bolt_l = maxf(0.0, bolt_l - dt * 3.0)
	_heart_tick(dt)
	if trans > 0.0: _trans_tick(dt); return
	if grab_t > 0.0: _grab_tick(dt); return
	_lanes_tick(dt)
	_lunge_tick(dt)
	_shock_tick(dt)
	_beam_tick(dt)
	if ph == 3 and randf() < dt * 0.35: bolt_l = 1.0

func check() -> bool:                                     # phase gates; true when something took over
	if trans > 0.0 or grab_t > 0.0: return true
	if L.duet_active: return false
	if ph == 1 and L.jeff_hp <= PH_HP * 2.0: start_trans(2); return true
	if ph == 2 and L.jeff_hp <= PH_HP: start_trans(3); return true
	if ph == 2 and cages == 1 and L.jeff_hp <= PH_HP * 1.5 and L.fight_phase == "duel" and L.bolts.is_empty():
		cages = 2; L._start_cage(); return true
	if ph == 3 and L.jeff_hp <= 0.0: start_grab(); return true
	return false

func start_trans(to: int) -> void:
	trans = 0.001; trans_to = to; clear_fight()
	L._clear_bolts(); L._clear_laser(); L.bass_on = false; L.fight_atk = ""; L.jstagger_t = 0.0; L.duet_active = false; L.duet_stage = ""; L.combo_t = 0.0
	L.fight_phase = "trans"; card_t = 0.0; L.cage_on = false
	if L.cage_node: L.cage_node.visible = false
	for i in L.amps.size():
		L.amps[i].alive = false
		if L.amp_nodes[i]: (L.amp_nodes[i] as Node3D).visible = false
	L._jplay("pillar_stagger", 0.1, 1.0, true); L._sfx("punchfire", 1.0); L._flash_v = 0.0
	if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.5)
	if not L.has_meta("god"): L.m.hp = minf(float(L.m.deck.st.max_hp), L.m.hp + 18.0)
	L.oil = 100.0
	L.score += 750

func _trans_tick(dt: float) -> void:
	var t0 := trans; trans += dt; var t := trans
	var cr := func(x: float) -> bool: return t0 < x and t >= x
	look = lerpf(float(trans_to - 1), float(trans_to), smoothstep(0.4, 1.6, t))
	if trans_to == 2:
		if cr.call(0.7): call_jeff("p2"); L._jplay("pillar_dance_spin", 0.2, 1.3, true)
		if cr.call(1.0): call_card(2); set_layer("club"); L._sfx("alarm", 0.8)
		if cr.call(2.3): L._jplay("pillar_point", 0.2, 1.0, true)
	else:
		if cr.call(0.55): L._jplay("woe", 0.2, 1.0, true)
		if t > 0.9 and t < 2.1:                                      # the shell blows off him
			if cr.call(0.9 + 0.001) or t0 < 0.9:
				L._armor_set_vis(31, true); L._sfx("punchfire", 1.0); L._sfx("clank", 1.0)
				for i in 5: L._spark_at(Vector3(randf_range(-1.6, 1.6), L.TOP_Y + randf_range(2.0, 5.2), 1.0), [Color("ff5fae"), Color("ffd23e"), Color("ffffff")][i % 3], 18)
				if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.6)
			for e in L.armor_meshes:
				if int(e[1]) in [1, 2, 4]: (e[0].material_override as ShaderMaterial).set_shader_parameter("fly", pow((t - 0.9) / 1.1, 0.6) * 2.4)
		if cr.call(2.1): shell_off()
		if cr.call(1.35): call_jeff("p3"); set_layer("rage")
		if cr.call(1.6): call_card(3); L._jplay("pillar_dance_hype", 0.2, 1.2, true)
	if t >= 4.0:
		trans = 0.0; ph = trans_to; look = float(ph)
		L.fight_phase = "duel"; L.fight_atk_i = 0; L.fight_atk_cd = 0.9; L.jeff_cur = ""; L.jeff.position = Vector3(0, L.TOP_Y, 0)
		if ph == 2: cages = 1; L._start_cage(); lane_clock = 0.0; lane_cyc = -1; lane_fired = true
		else: shell_off()

func shell_off() -> void:                                  # core and boots stay on; his own head and arms, and the heart
	L._armor_set_vis(9); _heart_on(true)

func cam_over() -> bool: return trans > 0.0 or grab_t > 0.0
func cam(dt: float) -> void:
	var hm: float = 1.0
	if trans > 0.0:
		var k := smoothstep(0.0, 0.5, trans) * (1.0 - smoothstep(3.45, 4.0, trans))
		var a: float = L.fa + 0.5 * sin(trans * 0.7) * k; var r := lerpf(L.FIGHT_R, 6.6 - 0.35 * trans, k)
		var p := Vector3(sin(a) * r, L.TOP_Y + lerpf(2.72, 0.95 + 0.35 * trans, k), cos(a) * r)
		var at := Vector3(L.jeff.position.x, L.TOP_Y + lerpf(L._jchest(), 3.35, k), L.jeff.position.z)
		L._set_cam(p, at, lerpf(L.FOV, 56.0, k), 0.05 * sin(trans * 1.3) * k)
	else:
		var k := smoothstep(0.0, 0.8, grab_t); var r := lerpf(L.FIGHT_R, 4.3, k) - 0.5 * grab / 100.0
		var p := Vector3(sin(L.fa) * r, L.TOP_Y + 2.3, cos(L.fa) * r); var hp: Vector3 = heart.global_position if heart else Vector3(0, L.TOP_Y + 2.2, 0)
		var j := 0.03 * grab / 100.0
		L._set_cam(p + Vector3(randf_range(-j, j), randf_range(-j, j), 0), Vector3(0, L.TOP_Y + 2.4, 0).lerp(hp, 0.75), lerpf(L.FOV, 46.0, k), 0.02 * sin(grab_t * 9.0))

# ---- the heart in his chest
func _heart_on(on: bool) -> void:
	if heart == null:
		var ba := BoneAttachment3D.new(); L.jskel.add_child(ba); ba.bone_name = "chest"
		heart = Node3D.new(); ba.add_child(heart); heart.position = Vector3(0.0, 0.03, 0.262)      # in front of the breastplate, which hides anything nearer
		Fx.node(heart, Fx._cyl(0.20, 0.215, 0.03, 32), L._get_mat(Color("14060f"), "sky"), Vector3(0, 0.005, -0.035), Vector3(90, 0, 0))
		Fx.node(heart, Fx._tor(0.195, 0.225, 40, 8), Fx.paint(Color("ffc531"), 1.0), Vector3(0, 0.005, -0.022), Vector3(90, 0, 0))
		heart_mt = Fx.RobotShell.material(); heart_mt.set_shader_parameter("use_vertex", false); heart_mt.set_shader_parameter("paint", Vector3(0.80, 0.0, 0.05)); heart_mt.set_shader_parameter("gloss", 0.95)
		heart_mi = Fx.node(heart, Fx.heart(), heart_mt); heart_mi.scale = Vector3.ONE * 0.13
		Fx.halo(heart, 0.62, Color(1.0, 0.15, 0.35, 0.85)).name = "glow"
	heart.visible = on

func beat_k() -> float:                                    # lub-dub, once every two beats
	var f := fposmod(beat(), 2.0)
	return exp(-f * 5.0) + 0.7 * exp(-maxf(f - 0.42, 0.0) * 6.0) * (1.0 if f > 0.42 else 0.0)

func _heart_tick(dt: float) -> void:
	if heart == null or not heart.visible: return
	var open := heart_t > 0.0 or grab_t > 0.0
	var k := beat_k()
	heart_mi.scale = Vector3.ONE * 0.13 * ((1.18 if open else 1.0) + (0.22 if open else 0.16) * k)
	heart_mt.set_shader_parameter("glow", (0.35 if open else 0.12) + 0.45 * k); heart_mt.set_shader_parameter("hit", 0.35 * clampf(L.jflash, 0.0, 1.0) if open else 0.0)
	(heart.get_node("glow") as MeshInstance3D).set_instance_shader_parameter("col", Color(1.0, 0.12, 0.3, (0.6 if open else 0.25) * (0.5 + 0.5 * k)))
	if heart_t > 0.0:
		heart_t -= dt
		if heart_t <= 0.0: L._popup(heart.global_position, "HEART CLOSED", Color("c9c9d9"))

func open_heart(s: float) -> void:
	heart_t = s; L._sfx("power", 1.0)
	L._banner_force("HEART OPEN!  SHOOT IT!", Color("ff5f8a"), 1.4)

# ---- DJ: burning lanes on the beat
func _lanes_build() -> void:
	for k in LANES:
		var a := (float(k) - 2.0) * LANE_W
		var fm := Fx.sm(Fx.LANE); var wm := Fx.sm(Fx.CURTAIN)
		var f := Fx.node(L.world, Fx.sector(3.5, 8.9, LANE_W * 0.5 - 0.012, 0.02, 8), fm, Vector3(0, L.TOP_Y + 0.12, 0)); f.rotation.y = a
		var cy := CylinderMesh.new(); cy.top_radius = 5.9; cy.bottom_radius = 5.9; cy.height = 4.4
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in 6:
			var a0 := lerpf(-LANE_W * 0.48, LANE_W * 0.48, float(i) / 6.0); var a1 := lerpf(-LANE_W * 0.48, LANE_W * 0.48, float(i + 1) / 6.0)
			for e in [[a0, 0], [a1, 0], [a1, 1], [a0, 0], [a1, 1], [a0, 1]]:
				st.set_uv(Vector2(float(e[0]) / LANE_W + 0.5, 1.0 - float(e[1]))); st.add_vertex(Vector3(sin(e[0]) * 5.9, 4.2 * float(e[1]), cos(e[0]) * 5.9))
		var w := Fx.node(L.world, st.commit(), wm, Vector3(0, L.TOP_Y + 0.1, 0)); w.rotation.y = a
		lanes.append({"f": f, "w": w, "fm": fm, "wm": wm, "fire": 0.0})

func lanes_show(on: bool) -> void:
	for l in lanes: l.f.visible = on; l.w.visible = on

func lane_at(a: float) -> int: return clampi(int(round(a / LANE_W)) + 2, 0, LANES - 1)

func lanes_on() -> bool: return ph == 2 and trans <= 0.0 and not L.duet_active

func _lanes_tick(dt: float) -> void:
	if not lanes_on(): lanes_show(false); return
	if lanes.is_empty(): _lanes_build()
	lanes_show(true)
	var b := beat(); var cyc := int(floor(b / 4.0)); lane_phase = fposmod(b, 4.0); lane_clock += dt
	if cyc != lane_cyc:
		lane_cyc = cyc; lane_fired = false
		var n := 2 if lane_clock < 11.0 else 3
		if lane_clock < 1.4: n = 0
		lane_hot = [false, false, false, false, false]
		var pl := lane_at(L.fa); var picks: Array = [0, 1, 2, 3, 4]; picks.shuffle()
		if n > 0: lane_hot[pl] = true; picks.erase(pl); n -= 1                  # always the one you stand in
		for k in n: lane_hot[picks[k]] = true
		var ok := false                                                       # and always a neighbour that is safe
		for d in [-1, 1]:
			var q: int = pl + int(d)
			if q >= 0 and q < LANES and not lane_hot[q]: ok = true
		if not ok: lane_hot[pl + (1 if pl < 2 else -1)] = false
	var arm := clampf(lane_phase / 3.0, 0.0, 1.0)
	if lane_phase >= 3.0 and not lane_fired:
		lane_fired = true
		for k in LANES:
			if lane_hot[k]: lanes[k].fire = 1.0
		if true in lane_hot: L._sfx("punchfire", 0.45)
		if lane_hot[lane_at(L.fa)]:
			if L.invuln > 0.0: L._popup(L._cpos + L._cfw * 2.4, "DODGED!", Color("3bd6ff"))
			else: L._hurt(12.0, "BURNED!")
		elif true in lane_hot: L.score += 25
	for k in LANES:
		var l: Dictionary = lanes[k]; l.fire = maxf(0.0, float(l.fire) - dt * 2.6)
		l.fm.set_shader_parameter("arm", arm if lane_hot[k] and not lane_fired else 0.0); l.fm.set_shader_parameter("fire", l.fire)
		l.wm.set_shader_parameter("fire", l.fire)

# ---- HEARTBREAKER: lunge, heart quake, heart beam
func windup(kind: String) -> bool:
	match kind:
		"lunge":
			lg = {"t": 0.0, "to": Vector3(sin(L.fa), 0, cos(L.fa)) * 4.9 + Vector3(0, L.TOP_Y, 0), "hit": false, "stay": 0.5}
			L._jplay("pillar_point", 0.12, 1.4, true); L._sfx("alarm", 1.0); L._banner("HE'S COMING!  GUARD ON THE RING!", Color("ffd23e"), 1.0)
		"shock":
			for i in 3:
				var n := Fx.node(L.world, Fx._tor(0.955, 1.0, 56, 8), Fx.paint(Color("ff2a4a"), 0.9, 1.6)); n.visible = false
				shocks.append({"t": -0.55 - 2.0 * BT * float(i), "n": n, "hit": false})
			L._jplay("pillar_cast", 0.12, 0.8, true); L._sfx("charge", 1.0); L._banner("HEARTQUAKE!  DASH THE RINGS!", Color("ff5f8a"), 1.5)
		"beam":
			var d := 1.0 if randf() < 0.5 else -1.0
			var n := Node3D.new(); L.world.add_child(n)
			var bm := Fx.beam(n, 0.34, 13.0, Color(1.0, 0.12, 0.30, 1.0)); bm.position = Vector3(0, 0, 6.5); bm.rotation = Vector3(PI * 0.5, 0, 0); n.visible = false
			sb = {"t": 0.0, "d": d, "a": L.fa - d * 1.5, "n": n, "hit": false, "pass": 0}
			L._jplay("pillar_cast", 0.12, 0.8, true); L._sfx("charge", 1.0); L._banner("LOVE BEAM!  DASH THROUGH IT!", Color("ff5f8a"), 1.5)
		"gold", "discs":
			L._jplay("pillar_cast", 0.12, 1.0, true); L._sfx("charge", 0.85)
		_: return false
	return true

func wind(kind: String) -> float: return {"lunge": 0.05, "shock": 0.05, "beam": 0.05, "gold": 0.62, "discs": 0.62, "laser": 0.2, "shit": 0.45, "bass": 0.55}.get(kind, 0.6)

func release(kind: String) -> bool:
	match kind:
		"lunge", "shock", "beam": L.fight_atk_cd = 0.7
		"gold", "discs":
			L._jplay("pillar_throw", 0.1, 1.0, true); L._sfx("whoosh", 0.9)
			var chest := Vector3(L.jeff.position.x, L.TOP_Y + L._jchest(), L.jeff.position.z)
			var side := Vector3(cos(L.fa), 0, -sin(L.fa))
			var n := 4 if kind == "gold" else 3
			for i in n:
				var gold := kind == "gold" and i == n - 1                       # the last one is the gold one, straight at you
				var tgt: Vector3 = L._cpos + (Vector3.ZERO if gold else side * (float(i) - 1.0) * 1.25 + side * L.last_move * 0.35)
				var o: Vector3 = chest + (L._cpos - chest).normalized() * 2.0 + Vector3(0, 0.5, 0)
				L.pending.append({"tt": float(i) * 0.26 + (0.25 if gold else 0.0), "kind": "orb", "o": o, "tgt": tgt, "speed": 15.0 if not gold else 11.5, "col": Color("ffd23e") if gold else [Color("ff5fae"), Color("3bd6ff"), Color("b86bff")][i % 3], "gold": gold, "aim": gold,
					"look": "disc" if kind == "discs" else "note"})
			L.fight_atk_cd = (2.0 if L.fight_phase == "cage" else 1.6) + randf() * 0.4
		_: return false
	return true

func _lunge_tick(dt: float) -> void:
	if lg.is_empty(): return
	var t0: float = lg["t"]; lg["t"] = t0 + dt; var lt: float = lg["t"]
	if lt < 0.9:                                                              # he tracks you until the last moment
		var a := atan2(lg["to"].x, lg["to"].z); a = lerp_angle(a, L.fa, 1.0 - pow(0.02, dt)); lg["to"] = Vector3(sin(a), 0, cos(a)) * 4.9 + Vector3(0, L.TOP_Y, 0)
	if t0 < 0.95 and lt >= 0.95: L._jplay("slap", 0.05, 1.5, true); L._sfx("boost", 1.0)
	if not lg["hit"] and lt >= 1.20:
		lg["hit"] = true
		var a := atan2(lg["to"].x, lg["to"].z); var near: bool = absf(wrapf(a - L.fa, -PI, PI)) < 0.36
		if L.guard_on and guard_age < 0.42 and near:
			perfects += 1; lg["stay"] = 3.0; L.guard_on = false; hit_jeff(60.0); L.score += 400; L.oil = minf(100.0, L.oil + 45.0)
			L._popup(L._cpos + L._cfw * 3.0, "PERFECT PARRY! +400", Color("ffd23e")); L._sfx("block", 1.0); L._sfx("bonk", 1.0)
			if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.5)
			L._jplay("pillar_stagger", 0.08, 0.35, true); open_heart(3.0); call_jeff("rude")
		elif L.invuln > 0.0 or not near:
			lg["stay"] = 1.5; L._popup(L._cpos + L._cfw * 3.0, "DODGED!", Color("3bd6ff")); L._jplay("pillar_stagger", 0.1, 0.8, true); open_heart(1.5)
		elif L.guard_on: L._hurt(20.0, ""); lg["stay"] = 0.4
		else: L._hurt(20.0, "BITCH-SLAPPED!"); lg["stay"] = 0.5
	if lt > 1.22 + float(lg["stay"]) + 0.55:
		lg = {}; L.jeff_cur = ""; L.fight_atk_cd = 0.7

func _shock_tick(dt: float) -> void:
	var keep: Array = []
	for s in shocks:
		var r0: float = maxf(0.0, s.t) * 11.0; s.t += dt; var r: float = maxf(0.0, s.t) * 11.0
		s.n.visible = r > 0.05
		if r > 0.0 and r0 <= 0.0: L._sfx("punchfire", 0.7); (L.m as Node).set("shake", maxf(float(L.m.shake), 0.2))
		s.n.transform = Transform3D(Basis.from_scale(Vector3(maxf(r, 0.05), 6.0 + 3.0 * sin(r), maxf(r, 0.05))), Vector3(0, L.TOP_Y + 0.35, 0))
		if r0 < L.FIGHT_R and r >= L.FIGHT_R:
			if L.invuln > 0.0: L._popup(L._cpos + L._cfw * 2.4, "JUMPED! +60", Color("3bd6ff")); L.score += 60
			else: L._hurt(10.0, "HEARTBROKEN!")
		if r > 13.0: s.n.queue_free()
		else: keep.append(s)
	if shocks.size() > 0 and keep.is_empty(): open_heart(1.8); L._jplay("pillar_stagger", 0.1, 0.8, true)
	shocks = keep

func _beam_tick(dt: float) -> void:
	if sb.is_empty(): return
	sb["t"] = float(sb["t"]) + dt; var t: float = sb["t"]
	var n: Node3D = sb["n"]; var hp: Vector3 = heart.global_position if heart else Vector3(0, L.TOP_Y + 3.0, 0)
	n.visible = t > 0.5; n.position = hp
	if t > 0.5:
		var a0: float = sb["a"]; sb["a"] = a0 + float(sb["d"]) * dt * 1.55
		var a: float = sb["a"]
		n.look_at(Vector3(sin(a) * L.FIGHT_R, L.TOP_Y + 2.2, cos(a) * L.FIGHT_R), Vector3.UP, true)
		var da0 := wrapf(a0 - L.fa, -PI, PI); var da := wrapf(a - L.fa, -PI, PI)
		if absf(da) < 0.8 and (signf(da0) != signf(da) or absf(da) < 0.05) and not sb["hit"]:
			sb["hit"] = true
			if L.invuln > 0.0: L._popup(L._cpos + L._cfw * 2.4, "THROUGH! +80", Color("3bd6ff")); L.score += 80
			else: L._hurt(14.0, "LOVED TO DEATH!")
	if t > 0.5 + 3.0 / 1.55:
		if int(sb["pass"]) == 0:                                              # and back again
			sb["pass"] = 1; sb["d"] = -float(sb["d"]); sb["t"] = 0.35; sb["hit"] = false; L._sfx("charge", 0.7)
		else: n.queue_free(); sb = {}; open_heart(1.8); L._jplay("pillar_stagger", 0.1, 0.8, true)

# ---- the end: his heart is loose. Mash
func start_grab() -> void:
	clear_fight(); L._clear_bolts(); L._clear_laser(); L.bass_on = false; L.fight_atk = ""; L.jstagger_t = 0.0
	grab_t = 0.001; grab = 0.0; card_t = 0.0; L.fight_phase = "grab"; _heart_on(true); L.combo_t = 0.0
	L.jeff.position = Vector3(0, L.TOP_Y, 0); L._jplay("pillar_stagger", 0.1, 0.6, true); L._sfx("punchfire", 1.0)
	L._banner_force("HIS HEART IS LOOSE!", Color("ff5f8a"), 1.8)
	set_layer("")

func mash() -> bool:
	if grab_t <= 0.4: return false
	grab = minf(100.0, grab + 9.0); L._sfx("bonk", 0.5); L._spark_at(heart.global_position, Color("ff5f8a"), 10)
	if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, 0.12)
	return true

func _grab_tick(dt: float) -> void:
	grab_t += dt
	grab = clampf(grab + dt * (7.0 if grab_t > 3.0 else -5.0), 0.0, 100.0)
	if grab_t > 0.75: L._jhold("pillar_stagger", 0.5 + 0.06 * sin(grab_t * 22.0) * grab / 100.0)
	if grab >= 100.0: grab_t = 0.0; L.start_outro()

# ================================================================ looks: skies, floor, shaft
const SKY := [[Color("130c3c"), Color("ff6f30"), Color("ff8a3a"), Color(1, 1, 1)], [Color("130c3c"), Color("ff6f30"), Color("ff8a3a"), Color(1, 1, 1)],
	[Color("050326"), Color("7a22e8"), Color("2a5cff"), Color(0.42, 0.40, 1.15)], [Color("120106"), Color("ff1f1a"), Color("a80d1c"), Color(0.95, 0.22, 0.24)]]
func visuals(_dt: float) -> void:
	_booth_tick(_dt); _vortex()
	var b := beat()
	if L.shaft_mt: L.shaft_mt.set_shader_parameter("beat", b)
	if L.play_cage_mt: L.play_cage_mt.set_shader_parameter("beat", b)
	for i in L.play_amp_mt.size():
		L.play_amp_mt[i].set_shader_parameter("beat", b); L.play_amp_mt[i].set_shader_parameter("hp", float(L.amps[i].hp) / 5.0)
	if L.state == "climb":
		if L.dress: L.dress.clouds.material_override.set_shader_parameter("tint", Color(0.50, 0.42, 1.10))      # violet from below, or they read as brown smoke
		return
	if L.state == "outro": return                             # pillar_outro.gd lights itself
	var i := clampi(int(floor(look)), 0, 2); var f := clampf(look - float(i), 0.0, 1.0)
	var c := func(k: int) -> Color: return (SKY[i][k] as Color).lerp(SKY[i + 1][k], f)
	var fl := 0.55 * bolt_l * (0.5 + 0.5 * sin(bolt_l * 40.0))
	L.sky_mat.sky_top_color = (c.call(0) as Color).lerp(Color(1.0, 0.75, 0.8), fl); L.sky_mat.sky_horizon_color = (c.call(1) as Color).lerp(Color.WHITE, fl * 0.5); L.sky_mat.ground_horizon_color = c.call(2)
	if L.dress:
		L.dress.clouds.material_override.set_shader_parameter("tint", c.call(3))
		var h: Color = [Color(1, 1, 1), Color(1, 1, 1), Color(0.55, 0.45, 1.5), Color(1.6, 0.25, 0.30)][clampi(int(round(look)), 0, 3)]
		L.dress.deck_mat.set_shader_parameter("tint", h)

# ================================================================ drawing (2D, over the 3D view)
func _ring_prompt(m, c: Vector2, u: float, now: bool, txt: String) -> void:       # closing ring: act when it meets the circle
	var col := Color(0.4, 1.0, 0.55) if now else Color(1.0, 0.85, 0.3)
	m.draw_arc(c, 26.0, 0.0, TAU, 32, Color(1, 1, 1, 0.9), 3.0)
	m.draw_arc(c, lerpf(120.0, 26.0, clampf(u, 0.0, 1.0)), 0.0, TAU, 40, col, 5.0)
	L._out_text(txt, c.x, c.y + 52.0, 18, col, 1)

func draw(R: float) -> void:
	var m = L.m; var cx := R * 0.5; var cy: float = m.FH * 0.5
	if L.state == "climb":
		if od_t > 0.0:
			for i in 34:
				var a: float = float(i) * 2.399 + floor(L.t * 20.0) * 0.7; var r0 := 120.0 + fposmod(float(i) * 37.0, 90.0)
				var v := Vector2(cos(a), sin(a)); m.draw_line(Vector2(cx, cy * 0.7) + v * r0, Vector2(cx, cy * 0.7) + v * (r0 + 260.0), Color(1.0, 0.95, 0.6, 0.35), 3.0)
		if flash_ring > 0.0: m.draw_arc(Vector2(cx, cy * 0.62), lerpf(200.0, 60.0, flash_ring), 0.0, TAU, 40, Color(0.5, 0.95, 1.0, 0.7 * flash_ring), 5.0)
		for b in L.bolts:                                                       # gold notes: punch when the ring closes
			if b.get("gold", false):
				var ta := arrive(b)
				if ta < 1.2 and ta > -0.05 and in_lane(b):
					_ring_prompt(m, Vector2(cx, cy * 0.72), 1.0 - (ta - 0.2) / 1.0, ta < 0.54, "PUNCH IT BACK!"); break
		if not ball.is_empty(): L._out_text("PUNCH!  PUNCH!  PUNCH!", cx, cy + 46.0, 18, Color(0.65, 0.95, 1.0, 0.7 + 0.3 * sin(L.t * 20.0)), 1)
		for w in walls:
			if w.done or w.y - L.climb_h > 24.0 or w.y < L.climb_h: continue
			var d := wrapf(float(w.a) - L.th, -PI, PI)
			if int(w.hp[sector_of(w, L.th)]) > 0:
				var s := "▶▶  GAP" if d > 0.0 else "GAP  ◀◀"
				L._out_text(s, cx + (150.0 if d > 0.0 else -150.0), cy - 6.0, 20, Color(0.45, 1.0, 0.6, 0.75 + 0.25 * sin(L.t * 14.0)), 1)
				L._out_text("OR PUNCH THROUGH", cx, cy + 46.0, 14, Color(1.0, 0.8, 0.95, 0.9), 1)
			break
		var q := false
		for r in rings:                                                         # arrow to the next ring when it is off to one side
			if r.got < 0.0 and r.y > L.climb_h and not q:
				q = true; var d := wrapf(r.a - L.th, -PI, PI)
				if absf(d) > 0.12 and r.y - L.climb_h < 9.0 and walls.filter(func(w): return not w.done and w.y - L.climb_h < 14.0).is_empty():
					L._out_text("▶" if d > 0.0 else "◀", cx + (118.0 if d > 0.0 else -118.0), cy * 0.72, 26, Color(0.5, 0.95, 1.0, 0.8), 1)
	elif L.state == "fight":
		if not lg.is_empty() and float(lg["t"]) < 1.22:
			var u: float = float(lg["t"]) / 1.20; _ring_prompt(m, Vector2(cx, cy), u, float(lg["t"]) > 0.80, "GUARD!" if float(lg["t"]) > 0.80 else "WAIT...")
		for b in L.bolts:
			if b.get("gold", false):
				var ta := arrive(b)
				if ta < 0.8: _ring_prompt(m, Vector2(cx, cy), 1.0 - (ta - 0.1) / 0.7, ta < 0.40, "GUARD = SEND IT BACK!"); break
		var nx := 99.0
		for s in shocks:
			var tt: float = L.FIGHT_R / 11.0 - float(s.t)
			if tt > 0.0: nx = minf(nx, tt)
		if nx < 0.7: _ring_prompt(m, Vector2(cx, cy), 1.0 - nx / 0.7, nx < 0.30, "DASH!")
		if not sb.is_empty() and heart and not sb["hit"]:
			var d := wrapf(float(sb["a"]) - L.fa, -PI, PI)
			if absf(d) < 1.3 and signf(d) != signf(float(sb["d"])): _ring_prompt(m, Vector2(cx, cy), 1.0 - absf(d) / 1.2, absf(d) < 0.42, "DASH THROUGH!")
		if heart_t > 0.0 and heart:
			var p: Vector3 = L._proj(heart.global_position)
			if p.z > 0.0:
				var s := 30.0 + 5.0 * sin(L.t * 18.0)
				for k in 4:
					var v := Vector2.from_angle(PI * 0.25 + PI * 0.5 * float(k) + L.t * 1.5); m.draw_line(Vector2(p.x, p.y) + v * s, Vector2(p.x, p.y) + v * (s + 14.0), Color(1.0, 0.35, 0.5), 5.0)
		if ph == 3 and trans <= 0.0:                                             # embers
			for i in 26:
				var f := fposmod(L.t * (0.16 + 0.05 * float(i % 4)) + float(i) * 0.371, 1.0)
				m.draw_circle(Vector2(fposmod(float(i) * 97.0 + 40.0 * sin(L.t + float(i)), R), m.FH * (1.05 - f * 1.1)), 1.5 + float(i % 3), Color(1.0, 0.45, 0.15, 0.7 * sin(PI * f)))
		if lanes_on() and true in lane_hot:                                       # which lane burns next, and where you are
			var w := 44.0; var y: float = m.FH - 66.0; var x0 := cx - w * 2.5
			for k in LANES:
				var r := Rect2(x0 + w * float(k) + 2.0, y, w - 4.0, 16.0); m.draw_rect(r, Color(0.02, 0.02, 0.08, 0.7))
				if lane_hot[k] and not lane_fired:
					var u := clampf(lane_phase / 3.0, 0.0, 1.0); m.draw_rect(Rect2(r.position, Vector2(r.size.x * u, r.size.y)), Color(1.0, 0.75 - 0.6 * u, 0.1, 0.95))
				elif not lane_hot[k] and not lane_fired: m.draw_rect(r, Color(0.2, 0.9, 0.5, 0.55))
				m.draw_rect(r, Color(1, 1, 1, 0.5), false, 1.0)
			var px: float = cx + L.fa / LANE_W * w
			m.draw_colored_polygon(PackedVector2Array([Vector2(px, y - 2.0), Vector2(px - 7.0, y - 13.0), Vector2(px + 7.0, y - 13.0)]), Color.WHITE)
			if lane_hot[lane_at(L.fa)] and not lane_fired: L._out_text("MOVE!", cx, y - 16.0, 15, Color(1.0, 0.6, 0.3), 1)
		if grab_t > 0.4:
			var bw := 300.0; var by := cy + 78.0
			L._out_text("MASH IT!  RIP HIS HEART OUT!", cx, by - 12.0, 20 + int(3.0 * sin(L.t * 22.0)), Color(1.0, 0.85, 0.3), 1)
			m.draw_rect(Rect2(cx - bw * 0.5 - 3.0, by - 3.0, bw + 6.0, 22.0), Color(0, 0, 0, 0.8)); m.draw_rect(Rect2(cx - bw * 0.5, by, bw * grab / 100.0, 16.0), Color(1.0, 0.2, 0.4))
			L._out_text("TAP  /  F", cx, by + 34.0, 13, Color.WHITE, 1)
	if L.state == "fight" and card_t > 0.0 and card_n > 0:                       # name card
		var k := smoothstep(0.0, 0.35, 2.8 - card_t) * smoothstep(0.0, 0.35, card_t)
		var y: float = m.FH * 0.62; var x := lerpf(-R * 0.6, 0.0, k)
		var col: Color = [Color.WHITE, Color("ff5fae"), Color("8f5bff"), Color("ff2f45")][card_n]
		m.draw_colored_polygon(PackedVector2Array([Vector2(x, y), Vector2(x + R * 0.60, y), Vector2(x + R * 0.56, y + 58.0), Vector2(x, y + 58.0)]), Color(0.02, 0.01, 0.06, 0.85 * k))
		m.draw_colored_polygon(PackedVector2Array([Vector2(x, y + 58.0), Vector2(x + R * 0.56, y + 58.0), Vector2(x + R * 0.557, y + 63.0), Vector2(x, y + 63.0)]), Color(col, k))
		L._out_text(NAMES[card_n], x + 26.0, y + 34.0, 30, Color(col.lightened(0.3), k)); L._out_text(SUBS[card_n], x + 27.0, y + 51.0, 12, Color(1, 1, 1, k))

func hud(R: float) -> void:
	var m = L.m; var cx := R * 0.5
	if L.state == "fight":                                                       # three health bars
		for k in 3:
			var r := Rect2(cx - 132.0 + 88.0 * float(k) + 1.0, 44.0, 86.0, 6.0)
			var f := clampf((float(L.jeff_hp) - PH_HP * float(2 - k)) / PH_HP, 0.0, 1.0)
			m.draw_rect(r, Color(0.02, 0.02, 0.07, 0.85)); m.draw_rect(Rect2(r.position, Vector2(r.size.x * f, r.size.y)), [Color("ff5fae"), Color("8f5bff"), Color("ff2f45")][k]); m.draw_rect(r, Color(1, 1, 1, 0.35), false, 1.0)
	elif L.state == "climb":
		var on := od >= 100.0
		var r := turbo_rect(); m.draw_rect(r, Color(0.03, 0.04, 0.11, 0.78)); m.draw_rect(Rect2(r.position + Vector2(2, 2), Vector2((r.size.x - 4.0) * (od_t / 2.2 if od_t > 0.0 else od / 100.0), r.size.y - 4.0)), Color(1.0, 0.82, 0.2, 0.95 if on or od_t > 0.0 else 0.5))
		m.draw_rect(r, Color(1.0, 0.9, 0.4, 1.0 if on else 0.45), false, 2.5 if on else 1.3)
		L._out_text(("TURBO!  [SHIFT]" if on else "TURBO"), r.position.x + r.size.x * 0.5, r.position.y + 21.0, 13 if on else 11, Color(1, 1, 1, 0.75 + 0.25 * sin(L.t * 16.0) if on else 0.8), 1)
		L._tbtn(Rect2(702, 288, 58, 62), "PUNCH", Color("ff5fae"), L.fire_cd > 0.1)
		if streak > 1: L._out_text("RINGS x%d" % streak, cx, 86.0, 12, Color("9fe8ff"), 1)

func turbo_rect() -> Rect2: return Rect2(624, 250, 136, 32)

# ================================================================ QA bot
var bot_miss := OS.get_environment("PILLAR_BOT_LAZY") == "1"      # never parries or punches: how hard is it?
func bot_climb(dir: float) -> float:                      # course first, Jeff's projectiles when nothing is near
	if od >= 100.0 and walls.is_empty() and spins.is_empty(): turbo()
	if not bot_miss:
		for b in L.bolts:
			if b.get("gold", false) and arrive(b) < 0.4 and in_lane(b): punch()
		if not ball.is_empty() and float(ball["gap"]) < 15.0: punch()
	var want := 99.0
	for w in walls:
		if not w.done and w.y > L.climb_h and w.y - L.climb_h < 15.0:
			want = wrapf(float(w.a) - L.th, -PI, PI)
			if absf(want) < 0.55: want = 0.0
			if not bot_miss and w.y - L.climb_h < 9.0: punch()
			break
	if want > 90.0 and dir == 0.0:
		for s in spins:
			if s.y > L.climb_h - 0.7 and s.y - L.climb_h < 7.0:
				var ta: float = maxf(0.0, s.y - L.climb_h) / L.CLIMB_SPD; var best := 0.0; var bs := -1.0
				for c in [0.0, 0.25, -0.25, 0.5, -0.5]:
					var g := 9.0
					for k in 4: g = minf(g, absf(wrapf(s.a + s.w * ta + PI * 0.5 * float(k) - L.th - float(c), -PI, PI)))
					if g - absf(c) * 0.3 > bs: bs = g - absf(c) * 0.3; best = c
				want = best; break
		if want > 90.0:
			for r in rings:
				if r.got < 0.0 and r.y > L.climb_h: want = wrapf(r.a - L.th, -PI, PI); break
	if want > 90.0: return dir
	var ve: float = clampf(want / 0.22, -1.0, 1.0) * 1.15 - L.circle_vel
	return 1.0 if ve > 0.12 else (-1.0 if ve < -0.12 else 0.0)

func bot_fight() -> Dictionary:                           # {"dir", "guard", "dash", "fire"}; empty = the old bot decides
	if grab_t > 0.0: mash(); return {"dir": 0.0, "guard": false, "dash": false}
	var o := {}
	if lanes_on() and true in lane_hot and not lane_fired:
		var k := lane_at(L.fa)
		if lane_hot[k]:
			for d in [1, -1, 2, -2, 3, -3]:
				var q: int = k + int(d)
				if q >= 0 and q < LANES and not lane_hot[q]: o["dir"] = signf(float(d)); break
		else:
			var c: float = (float(k) - 2.0) * LANE_W - L.fa; o["dir"] = signf(c) if absf(c) > 0.08 else 0.0
	if bot_miss: return o
	if not lg.is_empty() and float(lg["t"]) < 1.22: o["guard"] = float(lg["t"]) > 0.95; o["dir"] = 0.0; o["dash"] = false
	for b in L.bolts:
		if b.get("gold", false): o["guard"] = arrive(b) < 0.28; o["dash"] = false; o["dir"] = 0.0
	for s in shocks:
		var tt: float = L.FIGHT_R / 11.0 - float(s.t)
		if tt > 0.0 and tt < 0.16: o["dash"] = true
	if not sb.is_empty() and not sb["hit"] and float(sb["t"]) > 0.5 and absf(wrapf(float(sb["a"]) - L.fa, -PI, PI)) < 0.22: o["dash"] = true
	return o
