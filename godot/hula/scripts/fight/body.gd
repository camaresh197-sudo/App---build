extends RefCounted
# One fighter: what he may do, where he moves, what he is hit by. Runs at a fixed 60 steps a second; every number of frames is a 60th.
const A = preload("res://scripts/fight/anim.gd")
const DT := 1.0 / 60.0
const SMASH_AT := 0.55          # the stick pushed over this far turns an attack into a smash
const BUF := 7                 # a press is remembered this many frames

# what the player (pad.gd) or the computer (brain.gd) wants this frame
class Cmd:
	var stick := Vector2.ZERO      # y up
	var smash := Vector2.ZERO      # the smash stick or the dragged smash button, y up; zero = let go
	var aim := Vector2.ZERO        # where the smash stick pointed when it was pressed; zero = use the stick
	var dash := 99                 # frames since the stick was thrown the same way twice
	var held := {}
	var buf := {}                  # action -> frames since pressed
	var flick := 99                # frames since the stick was thrown to its edge
	var snap := 99                 # frames since the stick was hit hard (from rest to full at once)
	var full := true               # a fully pushed stick turns an attack into a smash
	var by_flick := false
	func press(a: String) -> void: buf[a] = 0; held[a] = true
	func age() -> void:
		flick += 1; dash += 1; snap += 1
		for a in buf: buf[a] += 1
	func take(a: String, n := BUF) -> bool:
		if int(buf.get(a, 99)) <= n: buf[a] = 99; return true
		return false
	func peek(a: String, n := BUF) -> bool: return int(buf.get(a, 99)) <= n
	func down(a: String) -> bool: return bool(held.get(a, false))

var L                          # the level: stage, fx, sound
var who := "hero"
var rig
var foe
var C: Dictionary
var ST: Dictionary
var cmd := Cmd.new()
var pos := Vector2.ZERO
var vel := Vector2.ZERO
var push := Vector2.ZERO        # knockback, kept apart from his own movement so it can fade
var face := 1
var ground := true
var plat := 0
var st := "idle"
var f := 0.0                    # frames in this state
var clip := "idle"
var cf := 0.0                   # frame of the clip
var rate := 1.0
var move := ""                  # the attack in progress
var mv: Dictionary = {}
var did := {}                   # hit ids already landed
var pct := 0.0
var stocks := 3
var meter := 0.0
var powered := 0.0              # frames of power left
var shield := 50.0
var inv := 0                    # frames he cannot be hit
var lag := 0                    # hit freeze
var shake := 0.0
var stun := 0.0
var jumps := 1
var used := {}                  # once-per-airtime moves
var helpless := false
var fast := false
var drop := 0                   # frames he falls through platforms
var ledge := 0                  # -1 left, 1 right while hanging
var ledge_cd := 0
var charge := 0.0
var reach := 0.5
var sdir := Vector2.RIGHT       # which way the charged smash goes
var landlag := 0.0
var jab_n := 0
var tech := 99
var coyote := 0
var last_by := ""
var combo := 0
var combo_t := 0
var dead_t := 0
var trail_on := {}
var sweep := {}              # where each striking limb was a step ago
const DODGE_INV := 6         # frames a dodge cannot be hit
const DODGE_CD := 30         # half a second after a dodge before the next one
const TAP := 10              # the shield button let go this soon was a dodge
const DI_MAX := 0.26         # how far (radians) the stick bends a launch
var dodge_cd := 0
var tap_guard := false
var perfect := 0
var run_dir := 0                # keeps running this way as long as the stick stays over, also after a jump
var back_run := false
var let_go := false
# drawing
var yaw := 1.2
var shown := PackedFloat32Array()
var snap := PackedFloat32Array()
var bt := 99.0
var bn := 1.0
var hidden := false
var front := 0.0                # 1 = turned to the camera
var stats := {"dealt": 0.0, "best": 0, "kos": 0, "smash": 0, "dodges": 0}

func setup(level, name: String, r, moves) -> void:
	L = level; who = name; rig = r; C = moves.clips(); ST = moves.STATS
	shown = A.sample(C.idle, 0.0); snap = shown

func nm(n: String) -> String:      # facing left the pose is mirrored, so what the move calls his right hand is his left one
	if face > 0: return n
	if n.begins_with("Gun"): return "GunL" if n == "GunR" else "GunR"
	return ("R" if n[0] == "L" else "L") + n[1] if n in ["LH", "RH", "LF", "RF", "LK", "RK", "LE", "RE"] else n
func spd() -> float: return 1.16 if powered > 0.0 else 1.0
func body_h() -> float: return float(ST.h)
func act(s: String, c := "", r := 1.0) -> void:
	tap_guard = false; st = s; f = 0.0; move = ""; mv = {}; rate = r; charge = 0.0
	play(c if c != "" else s)
func play(c: String, r := -1.0) -> void:
	if r >= 0.0: rate = r
	if not C.has(c): push_error("fight: no clip " + c); return
	clip = c; cf = 0.0; snap = shown; bt = 0.0; bn = maxf(_cl().get("in", 3.0), 0.01)
func _cl() -> Dictionary:
	var c: Dictionary = C[clip]
	return c.clip if c.has("clip") else c

func attack(m: String) -> void:
	sweep = {}; tap_guard = false; st = "attack"; f = 0.0; move = m; mv = C[m]; did = {}; charge = 0.0; rate = 1.0; landlag = 0.0; let_go = false
	play(m)
	if mv.get("smash", false): stats.smash += 1
func busy() -> bool: return st in ["parry", "attack", "hurt", "tumble", "down", "getup", "dodge", "roll", "airdodge", "guardhit", "stun", "ledge", "ledgeup", "power", "dead", "scene", "squat", "land"]

func step() -> void:
	cmd.age(); tech += 1
	if cmd.stick.x * run_dir < 0.35: run_dir = 0
	if ledge_cd > 0: ledge_cd -= 1
	if combo_t > 0:
		combo_t -= 1
		if combo_t == 0: combo = 0
	if perfect > 0: perfect -= 1
	if lag > 0:
		lag -= 1; shake = 0.05 if lag > 0 else 0.0
		return
	shake = 0.0
	if inv > 0: inv -= 1
	if drop > 0: drop -= 1
	if powered > 0.0:
		powered -= 1.0
		if powered <= 0.0: L.on_power(self, false)
	if parry_cd > 0: parry_cd -= 1
	if dodge_cd > 0 and not (st in ["dodge", "roll", "airdodge"]): dodge_cd -= 1
	# nothing gets him out of a dodge, or out of the stun from a hit
	var locked: bool = st in ["dead", "scene", "float", "ledge", "ledgeup", "dodge", "roll", "airdodge", "hurt", "stun", "guardhit"] or (st == "tumble" and f < stun)
	if parry_cd == 0 and cmd.peek("parry") and not locked:
		if C.has("parry"): cmd.take("parry"); parry()
		elif C.has("slam"): cmd.take("parry"); rage_quit()
	f += rate; bt += 1.0
	if st != "guard" and st != "guardhit" and st != "stun": shield = minf(50.0, shield + 0.10)
	call("_s_" + st)
	_move()
	cf += rate      # a held smash is put back on its frame by _s_attack
	if ground and st != "attack": used = {}

# ---------- the parry: out of anything, at once. A short window that turns a hit or a shot back; a miss has to wait before the next
const PARRY_WIN := 12.0
const PARRY_END := 22.0
const PARRY_CD := 34
var parry_cd := 0
var parried := false        # this one caught something: he may act again straight away
func parry() -> void:
	if st == "power": inv = 0      # the power-up's cover goes with it
	L.stop_sfx("charge"); parry_cd = PARRY_CD; parried = false; stun = 0.0; push *= 0.25; vel *= 0.3; fast = false; helpless = false
	if not ground: vel.y = maxf(vel.y, 1.5)
	act("parry"); L.sfx("whoosh_s", self)
const RAGE_CD := 420      # seven seconds: it needs no timing, so it comes round slowly
func rage_quit() -> void:      # Jake's answer to the parry: out of anything, and everything near goes flying
	L.stop_sfx("charge"); parry_cd = RAGE_CD; stun = 0.0; push *= 0.1; vel *= 0.3; fast = false; helpless = false; inv = maxi(inv, 12)
	if not ground: vel.y = maxf(vel.y, 2.0)
	attack("slam")
func _s_parry() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
	var again: bool = parried and (cmd.peek("attack") or cmd.peek("smash") or cmd.peek("special") or cmd.peek("jump") or cmd.peek("dodge"))
	if f < PARRY_END and not again: return
	if not ground: _air("fall")
	else:
		act("idle")
		if again: _ground_actions()

# ---------- what he can do from the ground
func _ground_actions() -> bool:
	var s := cmd.stick
	if cmd.take("power"):
		if meter >= 100.0: act("power"); inv = 60; vel = Vector2.ZERO; L.sfx("power_up", self); return true
		act("charge"); L.sfx("charge", self); return true
	if cmd.take("smash"): _smash(cmd.aim if cmd.aim.length() > 0.2 else (s if s.length() > 0.2 else Vector2(face, 0) * 0.3)); return true
	if cmd.take("special") and _special(): return true
	if cmd.take("gun") and C.has("gun"):
		if foe: _turn_to(foe.pos.x)
		attack("guns2" if powered > 0.0 else "gun"); return true
	if cmd.take("attack"):
		var going: bool = st == "run" or (st == "dash" and f > 7.0)
		if not going and ((cmd.full and s.length() > SMASH_AT) or (cmd.by_flick and cmd.snap < 9 and s.length() > SMASH_AT)): _smash(s); return true
		if st in ["run", "dash"]: attack("dashatk"); return true
		if s.length() < 0.28:
			jab_n = 1; attack("jab1"); return true
		if absf(s.y) > absf(s.x) * 0.9: attack("utilt" if s.y > 0.0 else "dtilt"); return true
		if signf(s.x) != face: face = int(signf(s.x))
		attack("ftilt"); return true
	if cmd.take("taunt"): act("taunt"); vel.x = 0.0; return true
	if cmd.peek("dodge"):
		cmd.take("dodge")
		if absf(s.x) > 0.5 and dodge_cd == 0: _dodge_roll(int(signf(s.x)))
		else: act("guard"); tap_guard = dodge_cd == 0      # the shield is up at once; let go quickly and it was a dodge
		return true
	if cmd.peek("jump"):
		cmd.take("jump"); act("squat"); return true
	return false

func _turn_to(x: float) -> void:
	if absf(x - pos.x) > 0.1: face = 1 if x > pos.x else -1

# X: on the spot, to the side, up and down; the same four on the ground and in the air
func _special() -> bool:
	var s := cmd.stick
	if s.length() < 0.35:
		if C.has("gun"):
			if foe: _turn_to(foe.pos.x)
			attack("gunair" if not ground else ("guns2" if powered > 0.0 else "gun")); return true
		attack("puke"); return true
	if absf(s.y) > absf(s.x) * 0.95:
		var m := "rise" if s.y > 0.0 else ("puddle" if C.has("puddle") else ("trap" if C.has("trap") else "dair"))
		if used.has(m): return false
		used[m] = 1
		if absf(s.x) > 0.25: face = int(signf(s.x))
		attack(m); fast = false; if m == "rise": push *= 0.3
		return true
	if used.has("rocket"): return false
	used["rocket"] = 1; face = int(signf(s.x)); attack("glob" if C.has("glob") else "rocket"); fast = false; push *= 0.3
	return true

func _smash(d: Vector2) -> void:
	if absf(d.y) > absf(d.x) * 1.05: attack("usmash" if d.y > 0.0 else "dsmash"); sdir = Vector2(0, signf(d.y))
	else:
		if absf(d.x) > 0.2: face = int(signf(d.x))
		attack("fsmash"); sdir = Vector2(face, 0)
	reach = _rk(d.length()); charge = 0.0

func _rk(l: float) -> float: return clampf((l - 0.3) / 0.66, 0.0, 1.0)      # stick to range

func _dodge_roll(d: int) -> void: dodge_cd = DODGE_CD; _roll(d)
func _roll(d: int) -> void:
	var fwd := d == face
	act("roll", "rollf" if fwd else "rollb"); vel.x = d * 9.6 * spd(); L.sfx("roll", self); L.fx.dust(pos, -d, 5)

func _s_idle() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
	if _ground_actions(): return
	_steer()
func _s_walk() -> void:
	if _ground_actions(): return
	_steer()
const WALK_AT := 0.08      # the slightest push walks
const WALK_MIN := 0.55     # m/s at that push; full stick is 1.35 x the fighter's walk
func _steer() -> void:
	var s := cmd.stick
	if s.y < -0.62 and absf(s.x) < 0.6:
		if plat > 0 and cmd.flick < 5 and s.y < -0.8: drop = 12; ground = false; _air("fall"); return
		if st != "crouch": act("crouch")
		return
	var ax := absf(s.x)
	if ax < WALK_AT:
		if st != "idle": act("idle")
		return
	var d := int(signf(s.x))
	if cmd.dash < 6 and ax > 0.5: _dash(d); return
	if d != face: face = d; snap = shown; bt = 0.0; bn = 7.0
	if run_dir == d and ax > 0.5: act("run"); return
	if st != "walk": act("walk")
	vel.x = move_toward(vel.x, d * lerpf(WALK_MIN, ST.walk * 1.35, clampf((ax - WALK_AT) / (1.0 - WALK_AT), 0.0, 1.0)) * spd(), ST.fric * DT)      # as fast as the stick is held
	rate = clampf(absf(vel.x) / (2.5 if who == "hero" else 1.9), 0.22, 2.2)
func _dash(d: int) -> void:
	face = d; run_dir = d; back_run = false; act("dash"); vel.x = d * ST.dash * spd(); L.fx.dust(pos, -d, 6); L.sfx("dash", self)
func _s_dash() -> void:
	if _ground_actions(): return
	var s := cmd.stick
	if absf(s.x) > 0.6 and signf(s.x) != face and cmd.flick < 5: _dash(-face); return
	if f >= 11.0:
		if absf(s.x) > 0.6 and signf(s.x) == face: act("run")
		else: act("skid")
func _s_run() -> void:
	if _ground_actions(): return
	var s := cmd.stick
	if absf(s.x) < 0.5 or signf(s.x) != face:
		act("skid"); back_run = absf(s.x) > 0.5; L.fx.dust(pos, face, 4); return
	vel.x = move_toward(vel.x, face * ST.run * spd() * clampf(absf(s.x) + 0.05, 0.75, 1.0), 60.0 * DT)
	rate = absf(vel.x) / 7.2
	if int(f) % 11 == 0: L.fx.dust(pos, -face, 2)
	if int(cf) % 11 == 1: L.sfx("step", self, 0.35)
func _s_skid() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * 0.95 * DT)
	if _ground_actions(): return
	var over := absf(cmd.stick.x) > 0.5; var d := int(signf(cmd.stick.x))
	if over and cmd.dash < 6: _dash(d); return
	if over and d != face and f < 9.0: back_run = true      # thrown straight across: he turns round and keeps running
	if back_run and over and d != face and f > 4.0: _dash(d); return
	if f >= 12.0: act("idle")
func _s_crouch() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
	if _ground_actions(): return
	if plat > 0 and cmd.stick.y < -0.8 and f > 14.0: drop = 12; ground = false; _air("fall"); return
	if cmd.stick.y > -0.5: act("idle")
func _s_squat() -> void:
	vel.x = move_toward(vel.x, 0.0, 12.0 * DT)
	if f >= (3.0 if who == "hero" else 4.0):
		if cmd.stick.y > 0.5 and (cmd.take("smash") or ((cmd.full or (cmd.by_flick and cmd.snap < 9)) and cmd.take("attack"))): _smash(cmd.stick * Vector2(0, 1)); return      # up smash out of the crouch before a jump
		if cmd.stick.y > 0.5 and cmd.take("special"): _special(); return
		var hop := not cmd.down("jump")
		ground = false; vel.y = (ST.hop if hop else ST.jump); vel.x = clampf(vel.x + cmd.stick.x * 2.0, -ST.air * 1.15, ST.air * 1.15) * spd(); jumps = 1; fast = false
		_air("jump"); L.fx.ring(pos + Vector2(0, 0.05), 0.9, Color(1, 1, 1, 0.5), true); L.fx.dust(pos, 0, 6); L.sfx("jump", self)
func _s_land() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * 0.8 * DT)
	if f >= landlag:
		if _ground_actions(): return
		act("idle"); _steer()

# ---------- in the air
func _air(c: String) -> void: st = "air"; f = 0.0; move = ""; mv = {}; rate = 1.0; play(c)
func _drift(k := 1.0) -> void:
	var s := cmd.stick
	if absf(s.x) > 0.2: vel.x = move_toward(vel.x, s.x * ST.air * spd() * k, ST.air_acc * DT * k)
	else: vel.x = move_toward(vel.x, 0.0, 9.0 * DT)
	if s.y < -0.7 and cmd.flick < 6 and vel.y < 2.0 and not fast: fast = true; vel.y = -ST.ffall; L.fx.star(pos + Vector2(0, 1.0), 0.5, Color.WHITE)
func _s_air() -> void:
	coyote += 1
	_drift(0.6 if helpless else 1.0)
	if clip != "fall" and vel.y < -2.5 and (clip != "djump" or f > 22.0): play("fall")
	if helpless: return
	if _air_actions(): return
func _air_actions() -> bool:
	var s := cmd.stick
	if cmd.take("smash"): _aerial(cmd.aim if cmd.aim.length() > 0.2 else s); return true
	if cmd.take("special") and _special(): return true
	if cmd.take("gun") and C.has("gunair"):
		if foe: _turn_to(foe.pos.x)
		attack("gunair"); return true
	if cmd.take("attack"): _aerial(s); return true
	if cmd.peek("dodge") and not used.has("dodge") and dodge_cd == 0:
		cmd.take("dodge"); used["dodge"] = 1; dodge_cd = DODGE_CD; act("airdodge"); fast = false
		if s.length() > 0.35: vel = s.normalized() * 9.5; push *= 0.2
		else: vel.y = maxf(vel.y, 1.0)
		L.sfx("dodge", self); return true
	if cmd.peek("jump") and jumps > 0:
		cmd.take("jump"); jumps -= 1; fast = false; vel.y = ST.djump; vel.x = cmd.stick.x * ST.air * spd(); push *= 0.4
		_air("djump"); L.fx.ring(pos, 1.0, Color("7fe8ff"), true); L.sfx("djump", self); return true
	return false
func _aerial(s: Vector2) -> void:
	if s.length() < 0.3: attack("nair")
	elif absf(s.y) > absf(s.x) * 0.95: attack("uair" if s.y > 0.0 else "dair")
	elif signf(s.x) == face: attack("fair")
	else: attack("bair")
func _s_airdodge() -> void:
	if f == 2.0: inv = maxi(inv, DODGE_INV)
	vel *= 0.955
	if f >= 30.0: _air("fall")

# ---------- attacks
func _s_attack() -> void:
	var n := int(cf); var flying: bool = mv.get("air", false) or (mv.get("any", false) and not ground)
	# a hit dragged into a direction, or a jab that is held, turns into a smash
	if not cmd.down("attack"): let_go = true
	if cmd.aim.length() > 0.2 and cmd.peek("smash", 2):
		if n < 12 and move in ["jab1", "ftilt", "utilt", "dtilt"]: cmd.take("smash"); _smash(cmd.aim); return
		if n < 6 and move == "nair": cmd.take("smash"); _aerial(cmd.aim); return
	if move == "jab1" and n >= 13 and not let_go: _smash(cmd.stick if cmd.stick.length() > 0.2 else Vector2(face, 0) * 0.3); return
	if mv.get("smash", false) and charge >= 0.0 and n >= int(mv.hold):
		# the wind-up: hold the button to charge. How far the stick is pushed is how far he goes
		var on: bool = cmd.down("smash") or cmd.smash.length() > 0.4 or cmd.down("attack")
		var d := cmd.smash if cmd.smash.length() > 0.25 else cmd.stick
		var along := absf(d.x) if sdir.x != 0.0 else (d.y * sdir.y if sdir.y > 0.0 else d.length())
		if on: reach = move_toward(reach, _rk(along), 0.09)
		if on and charge < 60.0:
			charge += 1.0; cf = float(mv.hold) - rate + sin(charge * 2.2) * 0.02      # stays on the held frame
			if int(charge) % 6 == 0: L.fx.sparkle(rig.pts.get(nm("RH"), Vector3(pos.x, pos.y + 1.2, 0)), Color("ffe066") if charge < 40 else Color("ff5030"))
			if int(charge) == 1: L.sfx("smash_charge", self, 0.6)
			shake = 0.012 + charge * 0.0004; vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
			return
		charge = -maxf(charge, 0.001); cf = float(mv.hold); L.stop_sfx("smash_charge"); L.sfx("smash_go", self)
	for s in mv.get("sfx", []):
		if n == int(s[0]) and int(cf - rate) < n: L.sfx(s[1], self)
	for v in mv.get("vel", []):
		if n == int(v[0]) and int(cf - rate) < n:
			if v[1] != null: vel.x = float(v[1]) * face * spd()
			if v[2] != null: vel.y = float(v[2]); if vel.y > 0.0: ground = false; fast = false
	if mv.has("lunge"):
		var g: Array = mv.lunge
		if n >= g[0] and n < g[1]: vel.x = face * float(g[2]) * lerpf(0.15, 1.75, reach) * (sign(sdir.x * face) if sdir.x != 0.0 else clampf(cmd.stick.x * face, -1.0, 1.0))
		elif n >= g[1]: vel.x = move_toward(vel.x, 0.0, ST.fric * 1.5 * DT)
	elif not flying and n > 2: vel.x = move_toward(vel.x, 0.0, ST.fric * (0.45 if move != "dashatk" else 0.12) * DT)
	if mv.has("inv") and n >= mv.inv[0] and n <= mv.inv[1]: inv = maxi(inv, 1)
	for q in mv.get("shots", []):
		if n == int(q) and int(cf - rate) < n: L.shoot(self, q)
	if mv.has("quake") and n == int(mv.quake) and int(cf - rate) < n: L.blast(self)
	if mv.has("trap") and n == int(mv.trap) and int(cf - rate) < n: L.drop_item(self)
	if mv.has("puke"):
		if n >= mv.puke[0] and n <= mv.puke[1]:
			match move:
				"puke": L.puke.stream(self, 6.0 + cmd.stick.y * 38.0, 11.5)
				"rise": L.puke.stream(self, -84.0, 13.0, 11)
				"puddle": L.puke.stream(self, -66.0, 7.5)
				"glob": if int(cf - rate) < n: L.puke.glob(self)
		if move == "puke" and n >= 24 and n < 44 and not cmd.down("special"): cf = 44.0      # keeps coming while the button is held
		if move == "puddle" and n == 22 and int(cf - rate) < n: L.puke.make_puddle(pos.x + face * .85, pos.y)
		if move == "rise" and n == 3 and int(cf - rate) < n: vel.x = cmd.stick.x * 6.5
	if flying and not (move in ["rise", "rocket"] and n < 30): _drift(0.85)
	# jab string
	if move == "jab1" and n >= 8 and cmd.take("attack"): attack("jab2"); return
	if move == "jab2" and n >= 9 and cmd.take("attack"): attack("jab3"); return
	if n >= int(mv.n):
		if mv.get("helpless", false): helpless = true
		if ground: act("crouch" if move == "dtilt" and cmd.stick.y < -0.6 else "idle")
		else: _air("fall")

func active() -> Array:      # hit balls out this frame
	var o := []
	if st != "attack" or lag > 0: return o
	var n := int(cf)
	for h in mv.get("hit", []):
		if n >= int(h.on[0]) and n <= int(h.on[1]) and not did.has(h.get("id", 0)): o.append(h)
	return o

# ---------- defence
func _s_dodge() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
	if f == 2.0: inv = maxi(inv, DODGE_INV)
	if f >= 23.0: act("guard" if cmd.down("dodge") else "idle")
func _s_roll() -> void:
	if f == 2.0: inv = maxi(inv, DODGE_INV)
	vel.x *= 0.965
	if int(f) % 5 == 0: L.fx.dust(pos, 0, 1)
	if f >= 26.0:
		if clip == "rollf": face = -face; snap = shown; bt = 0.0; bn = 7.0
		vel.x *= 0.3; st = "idle"; f = 0.0; act("idle")
func _s_guard() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT); shield -= 0.12
	if shield <= 0.0: _break(); return
	if tap_guard and not cmd.down("dodge") and f <= TAP: dodge_cd = DODGE_CD; act("dodge"); L.sfx("dodge", self); return
	if cmd.take("jump"): act("squat"); return
	if absf(cmd.stick.x) > 0.75 and cmd.flick < 6 and dodge_cd == 0: _dodge_roll(int(signf(cmd.stick.x))); return
	if cmd.peek("smash") or cmd.peek("attack") or cmd.peek("special") or cmd.peek("power"):
		if _ground_actions(): return
	if not cmd.down("dodge") and f > 4: act("idle")
func _s_guardhit() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * 0.7 * DT)
	if f >= stun: st = "guard"; f = 5.0; play("guard")
func _break() -> void:
	act("stun"); shield = 20.0; stun = 150.0; L.sfx("shield_break", self); L.fx.burst(_mid(), Color("66d0ff"), 26, 9.0); L.say("GUARD BROKEN!", Color("66d0ff"))
func _s_stun() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT)
	if int(f) % 12 == 0: L.fx.star(_mid() + Vector2(randf_range(-0.4, 0.4), 1.0), 0.35, Color("ffe066"))
	if f >= stun: act("idle")

func _s_taunt() -> void:
	if f >= 42.0: act("idle")

# ---------- the power button
func _s_charge() -> void:
	vel.x = move_toward(vel.x, 0.0, ST.fric * DT); meter = minf(100.0, meter + 0.42)
	if int(f) % 4 == 0: L.fx.rise_dot(pos + Vector2(randf_range(-0.7, 0.7), 0.05), L.pcol(self))
	if cmd.peek("jump") or cmd.peek("dodge") or cmd.peek("attack") or cmd.peek("special"):
		L.stop_sfx("charge")
		if _ground_actions(): return
	if not cmd.down("power") and f > 6.0: L.stop_sfx("charge"); act("idle")
	elif meter >= 100.0: L.stop_sfx("charge"); act("power"); inv = 60; L.sfx("power_up", self)
func _s_power() -> void:
	vel.x = 0.0; inv = maxi(inv, 2)
	if int(f) == 25:
		meter = 0.0; powered = 600.0; L.on_power(self, true)
	if f >= 54.0: act("idle")

# ---------- being hit
func _mid() -> Vector2: return pos + Vector2(0, body_h() * 0.52)
func hurt(d: float, ang: float, base: float, growth: float, dir: int, from, kind: String) -> void:
	pct = minf(pct + d, 999.0)
	var w: float = ST.weight * (1.12 if powered > 0.0 else 1.0)
	var kb := base + growth * 0.01 * ((pct * 0.1 + pct * d * 0.05) * (200.0 / (w + 100.0)) * 1.4 + 18.0)
	if st == "charge": kb *= 1.2; L.stop_sfx("charge")
	if st == "attack" and mv.get("smash", false) and charge > 0.0: L.stop_sfx("smash_charge")
	if st == "crouch": kb *= 0.72
	var a := deg_to_rad(ang)
	# the victim's own stick bends the angle a little
	var v := Vector2(cos(a) * dir, sin(a)); var s := cmd.stick
	if s.length() > 0.25: v = v.rotated(clampf(v.cross(s), -1.0, 1.0) * DI_MAX)      # DI: the stick at the moment of impact
	if ground and v.y < -0.3 and kb > 50.0: v = Vector2(v.x, absf(v.y) * 0.8).normalized(); kb *= 0.85
	stun = clampf(kb * 0.36, 7.0, 75.0); push = v * kb * 0.238 * (1.0 + 0.3 * clampf((kb - 90.0) / 60.0, 0.0, 1.0)); vel = Vector2.ZERO; fast = false; helpless = false; ledge = 0; move = ""; mv = {}
	if from: from.combo = from.combo + 1 if from.combo_t > 0 else 1; from.combo_t = int(stun) + 26; from.stats.best = maxi(from.stats.best, from.combo); from.stats.dealt += d; last_by = from.who; if signf(from.pos.x - pos.x) != 0 and kind != "back": face = int(signf(from.pos.x - pos.x))
	if kb > 78.0:
		ground = false; st = "tumble"; f = 0.0; rate = 1.0; play("tumble"); rate = clampf(kb / 110.0, 0.8, 2.2)
	else:
		if push.y > 3.0: ground = false
		st = "hurt"; f = 0.0; rate = 1.0; play("hurt_up" if ang > 65.0 else ("hurt_h" if d >= 6.0 else "hurt_l"))
	jumps = maxi(jumps, 1); used.erase("rise"); used.erase("rocket"); used.erase("puddle"); used.erase("trap"); used.erase("dair"); used.erase("dodge")
	L.jake_state(self, "hurt")
func guard_hit(d: float, dir: int) -> void:
	shield -= d * 1.15
	if shield <= 0.0: _break(); return
	tap_guard = false; st = "guardhit"; f = 0.0; rate = 1.0; stun = 4.0 + d * 0.9; vel.x = dir * (2.0 + d * 0.45); play("guardhit")
func slip(dir: int) -> void:      # both feet go: up, over and onto his back
	ground = false; face = dir; st = "tumble"; f = 0.0; play("tumble"); rate = 1.5; stun = 14.0; vel = Vector2(dir * 3.0, 0); push = Vector2(dir * 1.5, 8.5); tech = 99
func _s_hurt() -> void:
	if f >= stun:
		if ground: act("idle")
		else: _air("fall")
func _s_tumble() -> void:
	rate = move_toward(rate, 0.85, 0.02)
	if int(f) % 3 == 0 and push.length() > 9.0: L.fx.smoke(_mid(), 0.32)
	if f < stun: 
		if cmd.take("dodge"): tech = 0
		return
	_drift(0.75)
	if cmd.take("dodge", 2): tech = 0
	if cmd.peek("jump") or cmd.peek("attack") or cmd.peek("special") or cmd.peek("smash"): _air_actions()
func _s_down() -> void:
	vel.x = move_toward(vel.x, 0.0, 22.0 * DT)
	if f == 1.0: inv = 10
	if f > 20.0 and (cmd.stick.length() > 0.5 or cmd.peek("jump") or cmd.peek("attack") or cmd.peek("dodge")) or f > 50.0:
		if absf(cmd.stick.x) > 0.6: _roll(int(signf(cmd.stick.x))); inv = 20
		else: act("getup"); inv = 24
func _s_getup() -> void:
	vel.x = 0.0
	if f >= (26.0 if who == "hero" else 29.0): act("idle")
func _s_ledge() -> void:
	vel = Vector2.ZERO; push = Vector2.ZERO
	if f < 8.0: return
	if cmd.take("jump"): _off_ledge(Vector2(0, 0)); ground = false; vel = Vector2(face * 2.0, ST.jump); _air("jump"); L.sfx("jump", self); inv = 8; return
	if cmd.peek("attack") or cmd.stick.y > 0.5 or cmd.stick.x * face > 0.6 or cmd.peek("dodge"):
		cmd.take("dodge"); act("ledgeup"); inv = 24; return
	if (cmd.stick.y < -0.6 or cmd.stick.x * face < -0.6) or f > 240.0: _off_ledge(Vector2(-face * 0.2, -0.2)); vel = Vector2.ZERO; _air("fall")
func _off_ledge(o: Vector2) -> void: pos += o; ledge = 0; ledge_cd = 34; jumps = 1; used = {}
func _s_ledgeup() -> void:
	var W: float = L.HALF; var a := Vector2(ledge * (W + 0.34), -body_h() * 0.93); var b := Vector2(ledge * (W - 0.75), 0.0)
	var k := clampf(f / 18.0, 0.0, 1.0); pos = Vector2(lerpf(a.x, b.x, smoothstep(0.35, 1.0, k)), lerpf(a.y, b.y, smoothstep(0.0, 0.7, k))); vel = Vector2.ZERO
	if f >= 24.0: ledge = 0; ledge_cd = 20; ground = true; plat = 0; pos.y = 0.0; act("idle")

func _s_dead() -> void: vel = Vector2.ZERO; push = Vector2.ZERO
func _s_scene() -> void: vel = Vector2.ZERO; push = Vector2.ZERO
func _s_float() -> void:      # back on the hover-tile after a knock-out
	vel = Vector2.ZERO; inv = maxi(inv, 2)
	if f > 40.0 and (cmd.stick.length() > 0.5 or cmd.peek("jump") or cmd.peek("attack") or cmd.peek("special") or cmd.peek("smash") or f > 200.0): inv = 110; jumps = 1; _air("fall"); L.tile_off(self)

# ---------- movement and the stage
func _move() -> void:
	if st in ["ledge", "ledgeup", "dead", "scene", "float"]: return
	if not ground:
		var g: float = ST.grav
		if st == "airdodge": g *= 0.25
		elif st == "parry": g *= 0.35
		elif st == "attack" and move == "rocket" and cf < 28: g *= 0.25
		elif st == "attack" and move in ["puke", "puddle"] and cf < 44: g *= 0.45
		elif st == "attack" and move == "dair" and cf < 12: g *= 0.4
		elif st == "attack" and move == "slam" and cf < 14: g *= 0.4
		vel.y = maxf(vel.y - g * DT, -(ST.ffall if fast else ST.fall) if not (st == "attack" and move == "dair") else -24.0)
	if push != Vector2.ZERO:
		var n := maxf(push.length() - 27.0 * DT, 0.0); push = push.normalized() * n
		if ground: push.x = move_toward(push.x, 0.0, 26.0 * DT)
	var v := vel + push; var from := pos
	pos += v * DT
	if ground:
		var p: Array = L.PLATS[plat]
		if pos.x < p[0] or pos.x > p[1]:
			# he stops at the edge unless he is running, rolling away or being knocked off
			var free := st in ["run", "dash", "hurt", "tumble", "walk", "skid", "idle"] or (st == "attack" and move == "dashatk") or push.length() > 4.0
			if st in ["walk", "idle", "skid", "roll", "guard", "guardhit", "attack", "land", "dodge", "power", "charge", "taunt", "down", "getup", "crouch", "stun", "parry"] and push.length() < 5.0: free = false
			if st == "walk" and plat > 0 and absf(cmd.stick.x) > 0.6: free = true      # he walks off a platform, but not off the roof
			if free:
				ground = false; coyote = 0
				if st in ["hurt", "tumble"]: pass
				else: _air("fall")
			else: pos.x = clampf(pos.x, p[0], p[1]); vel.x = 0.0; push.x = 0.0
		else: pos.y = p[2]
	else:
		if v.y <= 0.0: _try_land(from, v)
		if not ground: _walls(from)
	if not ground and v.y < 3.0 and ledge_cd == 0 and st in ["air", "attack", "airdodge", "tumble"] and not (st == "tumble" and f < stun) and not (st == "attack" and not (move in ["rise", "rocket"]) and cf < 20): _try_ledge()

func _try_land(from: Vector2, v: Vector2) -> void:
	for i in L.PLATS.size():
		var p: Array = L.PLATS[i]
		if pos.x < p[0] or pos.x > p[1] or from.y < p[2] - 0.02 or pos.y > p[2]: continue
		if i > 0 and (drop > 0 or (cmd.stick.y < -0.75 and st == "air")): continue
		pos.y = p[2]; ground = true; plat = i; jumps = 1; var hard := v.y < -17.0 or fast; fast = false; vel.y = 0.0; used = {}
		if st == "tumble":
			if tech < 14:
				push = Vector2.ZERO; inv = 22; L.sfx("tech", self); L.fx.ring(pos, 1.2, Color.WHITE, true)
				if absf(cmd.stick.x) > 0.5: _roll(int(signf(cmd.stick.x)))
				else: act("getup")
				return
			L.sfx("thud", self); L.fx.dust(pos, 0, 12); L.cam_kick(0.18)
			if push.y < -14.0: push.y = -push.y * 0.72; ground = false; f = maxf(0.0, stun - 10.0); L.sfx("land_h", self); return      # driven into the floor: he bounces
			push *= 0.4; vel.x += push.x; push = Vector2.ZERO; act("down"); return
		if st == "hurt": push.y = 0.0; return
		L.fx.dust(pos, 0, 8 if hard else 4); L.sfx("land_h" if hard else "land", self, 0.7)
		if st == "attack" and move == "dair" and mv.get("boom", false): L.quake(self)
		var ll := 4.0
		if st == "attack": ll = float(mv.get("land", 6)) if cf > 4 else 5.0
		elif st == "airdodge": ll = 11.0
		elif helpless: ll = 20.0
		elif hard: ll = 6.0
		helpless = false; push.y = 0.0; act("land", "landh" if ll > 9.0 else "land"); landlag = ll; rate = 1.0
		return

func _walls(from: Vector2) -> void:      # the sides and the underside of the main stage
	var W: float = L.HALF + float(ST.w) * 0.8; var top := -0.05; var bot: float = -L.DEPTH
	if pos.y < top and pos.y + body_h() > bot and absf(pos.x) < W:
		if absf(from.x) >= W - 0.02: pos.x = signf(from.x) * W; vel.x = 0.0; push.x *= -0.55
		elif from.y + body_h() <= bot + 0.1: pos.y = bot - body_h(); vel.y = minf(vel.y, 0.0); push.y = minf(push.y, 0.0)
		else: pos.x = signf(pos.x if pos.x != 0.0 else 1.0) * W

func _try_ledge() -> void:
	if cmd.stick.y < -0.5: return
	for s in [-1, 1]:
		var e := Vector2(float(s) * float(L.HALF), 0.0)
		var d: float = (pos.x - e.x) * float(s)
		if d > -0.05 and d < 1.1 and pos.y < -0.35 and pos.y > -2.35:
			if L.ledge_taken(s, self): continue
			ledge = s; face = -s; pos = Vector2(s * (L.HALF + 0.34), -body_h() * 0.93); vel = Vector2.ZERO; push = Vector2.ZERO; helpless = false; fast = false; jumps = 1; used = {}
			act("ledge"); inv = 34; L.sfx("ledge", self); L.fx.star(e, 0.6, Color("ffe066")); return

# ---------- drawing
func draw_pose(dt: float, frac := 0.0) -> void:
	if hidden: rig.visible = false; return
	rig.visible = true
	var a := A.sample(_cl(), cf)
	if face < 0: a = A.mirror(a)
	if bt < bn: a = A.mix(snap, a, smoothstep(0.0, 1.0, clampf((bt + frac) / bn, 0.0, 1.0)))
	shown = a
	var want := deg_to_rad(lerpf(90.0 - (22.0 if st != "ledge" else 6.0), 16.0, front)) * face
	yaw = lerpf(yaw, want, 1.0 - exp(-dt * 20.0))
	var v := vel + push; var p := pos
	if lag == 0 and not (st in ["ledge", "ledgeup", "dead", "scene", "float"]) and not ground: p += v * DT * frac
	rig.position = Vector3(p.x + (randf_range(-1, 1) * shake if shake > 0.0 else 0.0), p.y, 0.0)
	rig.rotation.y = yaw
	rig.apply(a, dt if lag == 0 else 0.0001, Vector3(0, v.y, v.x * face))
