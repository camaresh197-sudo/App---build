extends CharacterBody3D
# One fighter (fighter.tscn): movement, damage and stocks, the damage calculator, and the things every state shares.
# What he does in a state is in states/, run by the StateMachine child. He is moved by hand on the z = 0 plane at a
# fixed 60 steps a second (every number of frames is a 60th), so a fight plays the same on any phone.
const A = preload("res://scripts/fight/anim.gd")
const Grab = preload("res://scripts/fight/grips.gd")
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
	var last := {}                 # the same, but not used up by acting on it
	var gap := 999                 # frames between the last two shield presses (tech and V-cancel lock-out)
	var flick := 99                # frames since the stick was thrown to its edge
	var snap := 99                 # frames since the stick was hit hard (from rest to full at once)
	var full := true               # a fully pushed stick turns an attack into a smash
	var by_flick := false
	func press(a: String) -> void:
		if a == "dodge": gap = int(last.get(a, 999))
		buf[a] = 0; last[a] = 0; held[a] = true
	func age() -> void:
		flick += 1; dash += 1; snap += 1
		for a in buf: buf[a] += 1
		for a in last: last[a] += 1
	func take(a: String, n := BUF) -> bool:
		if int(buf.get(a, 99)) <= n: buf[a] = 99; return true
		return false
	func peek(a: String, n := BUF) -> bool: return int(buf.get(a, 99)) <= n
	func down(a: String) -> bool: return bool(held.get(a, false))

@onready var machine: Node = $StateMachine
@onready var frames: AnimationPlayer = $FrameData      # keys the hitbox shapes and the end of each move
@onready var hitbox: Area3D = $Hitbox
@onready var hurtbox: Area3D = $Hurtbox
var move_over := false          # FrameData sets this on the move's last frame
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
var dead_t := 0.0
var flips := 0                   # drawing only: turns he makes in the air after an up throw...
var flip_n := 1.0                # ...over this many frames
var pull := Vector2.ZERO         # where the held one was when caught or thrown, from here
var grip_was := {}               # where each hand last held on
var ledge_from := Vector2.ZERO      # where he was when he caught the edge
var trail_on := {}
var sweep := {}              # where each striking limb was a step ago
const DODGE_INV := 6         # frames a roll / air dodge cannot be hit
const SPOT_INV := 6          # frames a shield spot-dodge (down) cannot be hit
const DODGE_CD := 30         # half a second after a dodge before the next one
const TAP := 10              # the shield button let go this soon was a dodge
const DI_MAX := 0.26         # how far (radians) the stick bends a launch
# the advanced techniques (docs/FIGHT_MOVES.md), in frames
const PS_WINDOW := 4         # powershield: raised this close to the hit
const LCANCEL := 7           # shield or grab this soon before landing halves an aerial's landing lag
const METEOR_WINDOW := 16    # jump this soon after a meteor smash to recover
const WAVE_LAG := 10         # landing out of an air dodge
const SLIDE := 34            # the wavedash slide
const WALL_JUMPS := 3        # per time in the air, each weaker than the last
const SDI := 0.28            # metres a tap of the stick shifts him during the hit freeze, at most SDI_MAX times
const SDI_MAX := 4
const ASDI := 0.12           # and as far as the stick is held, as the freeze ends
const TECH_WINDOW := 20      # tech: the shield pressed this soon before landing...
const TECH_LOCK := 40        # ...and not pressed already within this long
const DROP_LAG := 15.0       # letting go of the shield
const AUTO_END := 8          # an aerial landing this close to its end lands like nothing
const MASH := 4              # frames each input takes off a grab or a dizzy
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
var press4 := 0                 # a direction pressed this step: 1 right, -1 left, 2 up, -2 down
var dir_was := 0
var sidestep := false           # a dodge from the shield that steps to the side
var held_t := 0                 # how long he has had them, and how long he can
var hold_max := 0.0
var grab_cd := 0                # frames he cannot be grabbed again
var tdir := "f"                 # which throw
var spin := 0.0                 # drawing only: swung round during the back throw...
var depth := 0.0                # ...and the swung one passes behind
var ps := 0                      # frames left in which the shield just raised is a powershield
var slide := 0                   # frames of the long slide after a wavedash
var meteor := 0                  # hit by a meteor smash: frames left to jump out of it
var dashgrab := false            # grabbed out of a dash: slower to recover
var pivot := false               # this dash is a change of direction
var lcancels := 0
var psc := 0                     # just powershielded: attack out of it at once
var sdrop := 0                   # frames the stick has been eased down in the shield
var angle := 0                   # a forward tilt or smash aimed up (1) or down (-1)
var moon := false                # moonwalking
var mw := 0                      # frames the stick has been eased back in this dash
var turned := false              # this dash began by turning round
var carry := 0.0                 # walking speed kept through that turn
var resets := 0                  # weak hits taken in a row on the floor
var sdi_n := 0
var sdi_was := 0
var hidden := false
var front := 0.0                # 1 = turned to the camera
var stats := {"dealt": 0.0, "best": 0, "kos": 0, "smash": 0, "dodges": 0}

func setup(level, n: String, r, moves) -> void:      # call once he is in the tree
	L = level; who = n; name = n.capitalize(); rig = r; C = moves.clips(); ST = moves.STATS
	rig.reparent(self, false); hurtbox.size = 1.0 if n == "hero" else 1.12
	frames.add_animation_library("", load("res://scripts/fight/frames_%s.tres" % n))
	shown = A.sample(C.idle, 0.0); snap = shown

func nm(n: String) -> String:      # facing left the pose is mirrored, so what the move calls his right hand is his left one
	if face > 0: return n
	if n.begins_with("Gun"): return "GunL" if n == "GunR" else "GunR"
	return ("R" if n[0] == "L" else "L") + n[1] if n in ["LH", "RH", "LF", "RF", "LK", "RK", "LE", "RE"] else n
func spd() -> float: return 1.16 if powered > 0.0 else 1.0
func body_h() -> float: return float(ST.h)
func act(s: String, c := "", r := 1.0) -> void:
	hitbox.clear(); move_over = false; tap_guard = false; sidestep = false; spin = 0.0; depth = 0.0; st = s; f = 0.0; move = ""; mv = {}; rate = r; charge = 0.0
	play(c if c != "" else s)
func play(c: String, r := -1.0) -> void:
	if r >= 0.0: rate = r
	if not C.has(c): push_error("fight: no clip " + c); return
	clip = c; cf = 0.0; flips = 0; snap = shown.duplicate(); bt = 0.0
	for i in [15, 16, 17]: snap[i] = wrapf(snap[i], -PI, PI)      # a turned body goes on the short way, never unwinds
	bn = maxf(_cl().get("in", 3.0), 0.01)
func _cl() -> Dictionary:
	var c: Dictionary = C[clip]
	return c.clip if c.has("clip") else c

func attack(m: String) -> void:
	angle = 0; sweep = {}; tap_guard = false; st = "attack"; f = 0.0; move = m; mv = C[m]; did = {}; charge = 0.0; rate = 1.0; landlag = 0.0; let_go = false
	play(m)
	hitbox.arm(mv.get("hit", [])); move_over = false; frames.play(m); _key()
	if mv.get("smash", false): stats.smash += 1
func _key() -> void: frames.seek((int(cf) + 0.5) / 60.0, true)      # the hitboxes follow the pose's frame, held smashes and all
func busy() -> bool: return st in ["gdrop", "reset", "toss", "grab", "hold", "pummel", "throw", "held", "attack", "hurt", "tumble", "down", "getup", "dodge", "roll", "airdodge", "guardhit", "stun", "ledge", "ledgeup", "power", "dead", "scene", "squat", "land"]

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
		if st in ["hurt", "tumble"] and f == 0.0: _sdi()
		return
	shake = 0.0
	var d4 := dir4(cmd.stick, dir_was)
	press4 = d4 if d4 != dir_was else 0
	dir_was = d4
	if grab_cd > 0: grab_cd -= 1
	if ps > 0: ps -= 1
	if slide > 0: slide -= 1
	if psc > 0: psc -= 1
	if meteor > 0: meteor -= 1
	if inv > 0: inv -= 1
	if drop > 0: drop -= 1
	if powered > 0.0:
		powered -= 1.0
		if powered <= 0.0: L.on_power(self, false)
	if dodge_cd > 0 and not (st in ["dodge", "roll", "airdodge"]): dodge_cd -= 1
	f += rate; bt += 1.0
	if clip in ["flipped", "slammed", "shoved"] and f >= flip_n and st == "tumble": play("tumble")
	if st != "guard" and st != "guardhit" and st != "stun": shield = minf(50.0, shield + 0.10)
	machine.step(self)
	_move()
	cf += rate      # a held smash is put back on its frame by _s_attack
	if st == "attack": _key()
	if ground and st != "attack": used = {}

# smash DI: each new direction tapped during the freeze shifts him; what is still held when it ends shifts him once more
func _sdi() -> void:
	var d := dir4(cmd.stick, sdi_was)
	if d != sdi_was and d != 0 and sdi_n < SDI_MAX: sdi_n += 1; _shift(cmd.stick.normalized() * SDI)
	sdi_was = d
	if lag == 0 and cmd.stick.length() > 0.3: _shift(cmd.stick * ASDI)
func _shift(v: Vector2) -> void:
	if ground: v.y = 0.0
	var to := pos + v
	if not ground and absf(to.x) < L.HALF and pos.y >= 0.0: to.y = maxf(to.y, 0.0)      # never through the floor
	pos = to
func mashed() -> int:      # inputs made this step
	var n := 1 if press4 != 0 else 0
	for a in ["attack", "special", "jump", "dodge", "grab"]: n += 1 if int(cmd.last.get(a, 99)) == 1 else 0
	return n

# which of the four ways a stick points, 0 = none; once one is held it takes less to keep it
func dir4(s: Vector2, was: int) -> int:
	if s.length() < (0.4 if was != 0 else 0.6): return 0
	if absf(s.x) >= absf(s.y): return int(signf(s.x))
	return 2 if s.y > 0.0 else -2

func grab() -> void:
	if absf(cmd.stick.x) > 0.2: face = int(signf(cmd.stick.x))
	dashgrab = st in ["dash", "run"]; act("grab"); L.sfx("whoosh_s", self)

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
	if L.holding(self) and (cmd.peek("attack") or cmd.peek("grab")): cmd.take("attack"); cmd.take("grab"); L.throw_item(self); act("toss", "throwf"); return true
	if cmd.peek("attack") and L.can_take(self): cmd.take("attack"); L.take_item(self); return true
	if cmd.take("grab"): grab(); return true
	if cmd.take("attack"):
		if plat > 0 and s.y < -0.55 and absf(s.x) < 0.75: drop = 14; ground = false; _air("fall"); return true
		var going: bool = st == "run" or (st == "dash" and f > 7.0)
		if not going and ((cmd.full and s.length() > SMASH_AT) or (cmd.by_flick and cmd.snap < 9 and s.length() > SMASH_AT)): _smash(s); return true
		if st in ["run", "dash"]: attack("dashatk"); return true
		if s.length() < 0.28:
			jab_n = 1; attack("jab1"); return true
		if absf(s.y) > absf(s.x) * 0.9: attack("utilt" if s.y > 0.0 else "dtilt"); return true
		if signf(s.x) != face: face = int(signf(s.x))
		attack("ftilt"); angle = int(signf(s.y)) if absf(s.y) > 0.25 else 0; return true
	if cmd.take("taunt"): act("taunt"); vel.x = 0.0; return true
	if cmd.peek("dodge"):
		cmd.take("dodge")
		if dodge_cd == 0 and absf(s.x) > 0.5 and absf(s.x) >= absf(s.y): _dodge_roll(int(signf(s.x)))
		elif dodge_cd == 0 and s.length() > 0.6 and absf(s.y) > absf(s.x): _dir_dodge(2 if s.y > 0.0 else -2)      # stick already there: no shield first
		else: act("guard"); tap_guard = dodge_cd == 0; ps = PS_WINDOW      # the shield is up at once; let go quickly and it was a dodge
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
		attack("fsmash"); sdir = Vector2(face, 0); angle = int(signf(d.y)) if absf(d.y) > 0.25 else 0
	reach = _rk(d.length()); charge = 0.0

func _rk(l: float) -> float: return clampf((l - 0.3) / 0.66, 0.0, 1.0)      # stick to range

func _dodge_roll(d: int) -> void: dodge_cd = DODGE_CD; _roll(d)
# from the shield, a direction pressed: left and right roll that way, up hops, down spot-dodges (6 safe frames + cooldown)
func _dir_dodge(d: int) -> void:
	dodge_cd = DODGE_CD
	if d == 2: act("airdodge"); ground = false; used["dodge"] = 1; vel = Vector2(0, 5.5); fast = false; L.sfx("dodge", self)
	elif d == -2: act("dodge"); vel.x = 0.0; L.sfx("dodge", self)
	else: _roll(d)
func _getup_roll(d: int) -> void: _roll(d); vel.x = d * 5.4      # short, and it stops at the edge
func _roll(d: int) -> void:
	var fwd := d == face
	act("roll", "rollf" if fwd else "rollb"); vel.x = d * 9.6 * spd(); L.sfx("roll", self); L.fx.dust(pos, -d, 5)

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
	turned = d != face; carry = vel.x if st == "walk" else 0.0; moon = false; mw = 0
	face = d; run_dir = d; back_run = false; pivot = false; act("dash"); vel.x = d * ST.dash * spd(); L.fx.dust(pos, -d, 6); L.sfx("dash", self)

# ---------- in the air
func _air(c: String) -> void: hitbox.clear(); st = "air"; f = 0.0; move = ""; mv = {}; rate = 1.0; play(c)
func _drift(k := 1.0) -> void:
	var s := cmd.stick
	if absf(s.x) > 0.2: vel.x = move_toward(vel.x, s.x * ST.air * spd() * k, ST.air_acc * DT * k)
	else: vel.x = move_toward(vel.x, 0.0, 9.0 * DT)
	if s.y < -0.7 and cmd.flick < 6 and vel.y < 2.0 and not fast: fast = true; vel.y = -ST.ffall; L.fx.star(pos + Vector2(0, 1.0), 0.5, Color.WHITE)
func _air_actions() -> bool:
	var s := cmd.stick
	if L.holding(self) and (cmd.peek("attack") or cmd.peek("grab")): cmd.take("attack"); cmd.take("grab"); L.throw_item(self); play("throwf"); return true
	if cmd.peek("grab") and L.can_take(self, true): cmd.take("grab"); L.take_item(self); return true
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

func active() -> Array:      # [shape index, AttackData] of the hitboxes on this step
	if st != "attack" or lag > 0: return []
	return hitbox.live().filter(func(q): return not did.has(q[1].id))

# ---------- being struck: the hurtbox found it, this works out what it does
func weigh(by, atk) -> Dictionary:      # worked out before anything lands: being hit himself must not change it
	by.did[atk.id] = true
	var dir := 1 if pos.x >= by.pos.x else -1
	if not atk.either_side: dir = by.face * (-1 if by.mv.get("back", false) else 1)
	var smash: bool = by.mv.get("smash", false)
	var ch: float = absf(by.charge) / 60.0 if smash else 0.0
	var near: float = lerpf(1.10, 1.0, by.reach) if smash else 1.0      # a short smash hits a little harder than a long one
	var x = atk.duplicate()
	x.damage = atk.damage * (1.0 + 0.05 * by.angle) * (1.0 + .42 * ch) * near * (1.22 if by.powered > 0.0 else 1.0) * (1.0 if by.who == "hero" else 1.08)
	x.knockback_growth = atk.knockback_growth * (1.0 + .12 * ch)
	return {"x": x, "dir": dir, "how": "back" if by.mv.get("back", false) else ""}
func take_hit(by, w: Dictionary, where: Vector2) -> void:
	if inv > 0: dodged(); return
	L.strike(by, self, w.x, w.dir, where, w.how)
func dodged() -> void:      # something went through him: early in a dodge that is a perfect one
	if not (st in ["dodge", "roll", "airdodge"] and f < 12.0 and perfect == 0): return
	perfect = 40; meter = minf(100.0, meter + 14.0); stats.dodges += 1; L.sfx("perfect", self)
	if who == "hero": L.slow = .35; L.slow_t = .45; L.say_at(_mid() + Vector2(0, 1.4), "PERFECT DODGE!", Color("7fe8ff")); L.fx.ring(_mid(), 2.2, Color("7fe8ff"))

func _break() -> void:
	act("stun"); ground = false; vel = Vector2(0, 13.0); shield = 20.0; stun = 150.0; L.sfx("shield_break", self); L.fx.burst(_mid(), Color("66d0ff"), 26, 9.0); L.say("GUARD BROKEN!", Color("66d0ff"))

# ---------- being hit
func _mid() -> Vector2: return pos + Vector2(0, body_h() * 0.52)
func hurt(atk, dir: int, from, kind: String) -> void:      # the damage calculator: percent, launch and stun
	spin = 0.0; depth = 0.0; slide = 0; L.drop_held(self)
	meteor = METEOR_WINDOW if atk.meteor and not ground else 0
	sdi_n = 0; sdi_was = dir_was; moon = false
	var d: float = atk.damage; var ang: float = atk.launch_angle; var base: float = atk.base_knockback; var growth: float = atk.knockback_growth
	pct = minf(pct + d, 999.0)
	var w: float = ST.weight * (1.12 if powered > 0.0 else 1.0)
	var kb := base + growth * 0.01 * ((pct * 0.1 + pct * d * 0.05) * (200.0 / (w + 100.0)) * 1.4 + 18.0)
	if st == "charge": kb *= 1.2; L.stop_sfx("charge")
	if st == "attack" and mv.get("smash", false) and charge > 0.0: L.stop_sfx("smash_charge")
	if st == "crouch": kb *= 0.67      # crouch cancel
	if not ground and st in ["air", "airdodge"] and int(cmd.last.get("dodge", 99)) <= 3 and cmd.gap >= TECH_LOCK: kb *= 0.95      # V-cancel
	var a := deg_to_rad(ang)
	# the victim's own stick bends the angle a little
	var v := Vector2(cos(a) * dir, sin(a)); var s := cmd.stick
	if s.length() > 0.25: v = v.rotated(clampf(v.cross(s), -1.0, 1.0) * DI_MAX)      # DI: the stick at the moment of impact
	if ground and v.y < -0.3 and kb > 50.0: v = Vector2(v.x, absf(v.y) * 0.8).normalized(); kb *= 0.85
	stun = maxf(clampf(kb * 0.36, 7.0, 75.0), atk.min_stun); push = v * kb * 0.238 * (1.0 + 0.3 * clampf((kb - 90.0) / 60.0, 0.0, 1.0)); vel = Vector2.ZERO; fast = false; helpless = false; ledge = 0; move = ""; mv = {}
	if from: from.combo = from.combo + 1 if from.combo_t > 0 else 1; from.combo_t = int(stun) + 26; from.stats.best = maxi(from.stats.best, from.combo); from.stats.dealt += d; last_by = from.who; if signf(from.pos.x - pos.x) != 0 and kind != "back": face = int(signf(from.pos.x - pos.x))
	if st in ["down", "reset"] and d <= 7.0 and kb < 80.0 and resets < 3:      # a lock: a weak hit keeps him on the floor
		resets += 1; ground = true; push = Vector2(dir * 1.5, 0); st = "reset"; f = 0.0; rate = 1.0; play("down"); L.jake_state(self, "hurt"); return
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
func _off_ledge(o: Vector2) -> void: pos += o; ledge = 0; ledge_cd = 34; jumps = 1; used = {}

# ---------- the walls: the sides of the main stage
func wall() -> int:      # -1 / 1: which side of the stage is beside him, 0 = none within reach
	if ground or pos.y >= -0.05 or pos.y + body_h() <= -L.DEPTH: return 0
	var W: float = L.edge_x(minf(pos.y + body_h(), -0.05)) + float(ST.w) * 0.8
	if absf(pos.x) > W + 0.22 or absf(pos.x) < L.HALF - L.ROUND: return 0
	return int(signf(pos.x))
func try_walljump() -> bool:      # the stick flicked away from the wall as he touches it
	var s := wall(); var n := int(used.get("walljump", 0))
	if s == 0 or n >= WALL_JUMPS or cmd.stick.x * s < 0.7 or cmd.flick > 7: return false
	walljump(s); return true
func walljump(s: int) -> void:
	var n := int(used.get("walljump", 0)); used["walljump"] = n + 1
	face = s; fast = false; helpless = false; push = Vector2.ZERO; vel = Vector2(s * ST.air * 1.1, ST.djump * (0.92 - 0.14 * n))
	_air("jump"); L.sfx("jump", self); L.fx.dust(pos + Vector2(-s * 0.3, 0.6), s, 7); L.fx.ring(pos + Vector2(-s * 0.3, 0.6), 0.8, Color.WHITE, true)
func _wall_tech(s: int) -> void:      # s: the side to face away to, 0 = the underside
	var up := cmd.stick.y > 0.5 or cmd.peek("jump"); tech = 99; inv = 14; push = Vector2.ZERO; vel = Vector2.ZERO; stun = 0.0
	L.sfx("tech", self); L.fx.ring(pos + Vector2(0, 0.8), 1.2, Color.WHITE, true)
	if up and s != 0: cmd.take("jump"); walljump(s)
	else: _air("fall")

# ---------- movement and the stage
func _move() -> void:
	if st in ["ledge", "ledgeup", "dead", "scene", "float", "held"]: return
	if not ground:
		var g: float = ST.grav
		if st == "airdodge": g *= 0.25
		elif st == "attack" and move == "rocket" and cf < 28: g *= 0.25
		elif st == "attack" and move in ["puke", "puddle"] and cf < 44: g *= 0.45
		elif st == "attack" and move == "dair" and cf < 12: g *= 0.4
		vel.y = maxf(vel.y - g * DT, -(ST.ffall if fast else ST.fall) if not (st == "attack" and move == "dair") else -24.0)
	if push != Vector2.ZERO:
		var n := maxf(push.length() - 27.0 * DT, 0.0); push = push.normalized() * n
		if ground: push.x = move_toward(push.x, 0.0, 26.0 * DT)
	var v := vel + push; var from := pos
	pos += v * DT
	if ground:
		var p: Array = L.PLATS[plat]
		if (pos.x < p[0] or pos.x > p[1]) and slide > 0 and plat == 0 and vel.x * face < 0.0 and st in ["land", "idle"]:
			var side := int(signf(pos.x))
			if not L.ledge_taken(side, self): slide = 0; ground = false; grab_ledge(side); return
		if pos.x < p[0] or pos.x > p[1]:
			# he stops at the edge unless he is running, rolling away or being knocked off
			var free := st in ["run", "dash", "hurt", "tumble", "walk", "skid", "idle"] or (st == "attack" and move == "dashatk") or push.length() > 4.0
			if st in ["walk", "idle", "skid", "roll", "guard", "guardhit", "attack", "land", "dodge", "power", "charge", "taunt", "down", "getup", "crouch", "stun", "grab", "hold", "pummel", "throw"] and push.length() < 5.0: free = false
			if st == "walk" and plat > 0 and absf(cmd.stick.x) > 0.6: free = true      # he walks off a platform, but not off the roof
			if st == "land" and absf(vel.x) > 2.0 and push.length() < 5.0: free = true      # ledge cancel: slid off, no landing lag
			var teeter: bool = st in ["dash", "run", "skid"] and absf(cmd.stick.x) < 0.3 and push.length() < 5.0      # let go by the edge: he stops on it
			if teeter: free = false
			if free:
				ground = false; coyote = 0
				if st in ["hurt", "tumble"]: pass
				else: _air("fall")
			else:
				pos.x = clampf(pos.x, p[0], p[1]); vel.x = 0.0; push.x = 0.0
				if teeter: run_dir = 0; act("idle")
		else: pos.y = p[2]
	else:
		if v.y <= 0.0: _try_land(from, v)
		if not ground: _walls(from)
	var rising := st == "attack" and move == "rise"      # the up special catches the edge on its way up
	if not ground and (v.y < 3.0 or rising) and ledge_cd == 0 and st in ["air", "attack", "airdodge", "tumble"] and not (st == "tumble" and f < stun) and not (st == "attack" and not (move in ["rise", "rocket"]) and cf < 20): _try_ledge()

func _try_land(from: Vector2, v: Vector2) -> void:
	for i in L.PLATS.size():
		var p: Array = L.PLATS[i]
		if pos.x < p[0] or pos.x > p[1] or from.y < p[2] - 0.02 or pos.y > p[2]: continue
		if i > 0 and (drop > 0 or (cmd.stick.y < -0.75 and st == "air")): continue
		pos.y = p[2]; ground = true; plat = i; jumps = 1; var hard := v.y < -17.0 or fast; fast = false; vel.y = 0.0; used = {}
		if st == "stun": return      # still dizzy
		resets = 0
		if st == "tumble":
			if tech < TECH_WINDOW:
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
		if st == "attack":
			ll = float(mv.get("land", 6)) if cf > 4 else 5.0
			if mv.get("air", false) and cf >= frames.get_animation(move).length * 60.0 - AUTO_END: ll = 4.0      # auto-cancel
			if mv.get("air", false) and cf > 4 and (cmd.peek("dodge", LCANCEL) or cmd.peek("grab", LCANCEL)):
				cmd.take("dodge"); cmd.take("grab"); ll = ceilf(ll * 0.5); lcancels += 1; L.sfx("click", self); L.fx.ring(pos + Vector2(0, 0.1), 0.8, Color("9fe8ff"), true)
		elif st == "airdodge":
			ll = WAVE_LAG
			if absf(vel.x) > 1.5: slide = SLIDE; L.fx.dust(pos, -int(signf(vel.x)), 6); L.sfx("slide", self, 0.5)
		elif helpless: ll = 20.0
		elif hard: ll = 6.0
		helpless = false; push.y = 0.0; act("land", "landh" if ll > 9.0 else "land"); landlag = ll; rate = 1.0
		return

func _walls(from: Vector2) -> void:      # the sides and the underside of the main stage, its lower corners rounded off
	var hw: float = float(ST.w) * 0.8; var top := -0.05; var bot: float = -L.DEPTH
	if pos.y >= top or pos.y + body_h() <= bot or absf(pos.x) >= L.HALF + hw: return
	var W: float = L.edge_x(minf(pos.y + body_h(), top)) + hw      # how far out the stage reaches beside him
	if absf(pos.x) >= W: return
	var s := signf(pos.x) if pos.x != 0.0 else 1.0
	var teching := st == "tumble" and tech < TECH_WINDOW
	if absf(pos.x) <= L.HALF - L.ROUND and from.y + body_h() <= bot + 0.1:
		pos.y = bot - body_h(); vel.y = minf(vel.y, 0.0); push.y = minf(push.y, 0.0)
		if teching: _wall_tech(0)
		return
	pos.x = s * W      # beside it, or up under the curve: out and round
	if teching: _wall_tech(int(s)); return
	if vel.x * s < 0.0: vel.x = 0.0
	if push.x * s < 0.0: push.x *= -0.55

func _try_ledge() -> void:
	if cmd.stick.y < -0.5: return
	var rising := st == "attack" and move == "rise" and vel.y + push.y >= 3.0
	for s in [-1, 1]:
		var e := Vector2(float(s) * float(L.HALF), 0.0)
		var d: float = (pos.x - e.x) * float(s)
		if d > (-float(L.ROUND) if rising else -0.05) and d < 1.1 and pos.y < (-0.9 if rising else -0.35) and pos.y > -2.35:
			if L.ledge_taken(s, self): continue
			grab_ledge(s); return
func ledge_at() -> Vector2: return Vector2(ledge * (L.HALF + 0.34), -body_h() * 0.93)
func grab_ledge(s: int) -> void:
	ledge = s; face = -s; ledge_from = pos; vel = Vector2.ZERO; push = Vector2.ZERO; helpless = false; fast = false; jumps = 1; used = {}
	act("ledge"); inv = 34; L.sfx("ledge", self); L.fx.star(Vector2(float(s) * float(L.HALF), 0.0), 0.6, Color("ffe066"))

# ---------- drawing
func draw_pose(dt: float, frac := 0.0) -> void:
	if hidden: rig.visible = false; return
	rig.visible = true
	var a := A.sample(_cl(), cf)
	if face < 0: a = A.mirror(a)
	if angle != 0 and st == "attack" and move in ["ftilt", "fsmash"]:      # whatever is reaching out goes up or down with the aim
		for o in [18, 21, 24, 27]:
			if a[o + 2] > 0.45: a[o + 1] += angle * 0.22
	if bt < bn: a = A.mix(snap, a, smoothstep(0.0, 1.0, clampf((bt + frac) / bn, 0.0, 1.0)))
	if flips > 0: a[15] = lerpf(deg_to_rad(-62.0), -TAU * flips, clampf((f + frac) / flip_n, 0.0, 1.0))
	shown = a
	var want := deg_to_rad(lerpf(90.0 - (22.0 if st != "ledge" else 6.0), 16.0, front)) * face
	yaw = lerp_angle(yaw, want, 1.0 - exp(-dt * 20.0))
	var v := vel + push; var p := pos
	if lag == 0 and not (st in ["ledge", "ledgeup", "dead", "scene", "float"]) and not ground: p += v * DT * frac
	position = Vector3(p.x, p.y, depth); rig.position = Vector3(randf_range(-1, 1) * shake if shake > 0.0 else 0.0, 0.0, 0.0)
	rig.rotation.y = yaw + spin
	rig.grip = Grab.grips(self)
	rig.apply(a, dt if lag == 0 else 0.0001, Vector3(0, v.y, v.x * face))
