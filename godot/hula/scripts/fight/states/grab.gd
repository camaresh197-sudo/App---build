extends "res://scripts/fight/states/state.gd"
# The grab: reach, hold, light punches while holding, the four throws, and being held.
const Fighter = preload("res://scripts/fight/fighter.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const ON := [6.0, 9.0]        # the frames the hands can catch
const MISS := 28.0            # a grab that found nobody
const DASH_MISS := 14.0       # ...and this much longer out of a dash (jump-cancel it to avoid that)
const REACH := 1.45
const Roster = preload("res://scripts/fight/roster.gd")
const PULL := 7.0             # frames to drag them in
const HOLD_MIN := 60.0        # frames before the held one breaks out: one second fresh...
const HOLD_MAX := 150.0       # ...and two and a half at the very most
const HOLD_PCT := 0.6         # frames more for each percent of damage on them
const PUMMEL := 18.0          # one light punch
const AIR_MISS := 30.0        # an air grab that found nobody
const AIR_HOLD := 24.0        # frames to pick a direction in the air: no holding on, no punches
const AIR_HELD_STICK := 7.0   # a stick that was already pushed counts from here; a new push at once
const AIR_END := 13.0         # after an air throw he is free this soon: time to follow it up
const AIR_BREAK := 8.0        # frames after the catch in which the caught one's own grab button breaks it, nothing lost
const NO_JUMP := 24           # a missed air grab keeps the double jump from him this much longer
const SLAM_H := 2.6           # a floor or platform this close under them: the down throw drives him into it
const SLAM_V := 21.0          # how fast
const Grips = preload("res://scripts/fight/grips.gd")
# Thrown in the air the two roll as one about the one who threw: [frame, how far round (degrees, up and back over him), how far apart].
const AIR_GAP := .62
const AIR := {"f": [[0, 0, .62], [5, 14, .66], [12, 14, .66], [16, 6, 1.08]], "b": [[0, 0, .62], [5, 30, .66], [14, 140, .66], [18, 180, 1.08]],
	"u": [[0, 0, .62], [5, 24, .66], [14, 84, .66], [18, 88, 1.08]], "d": [[0, 0, .62], [4, 14, .62], [13, -90, .58], [16, -90, .92]]}
const HELD_BY := ["hold", "pummel", "throw"]
# each throw: when they are let go, when the thrower is free, and where they are carried to meanwhile [frame, forward of OUT, up]; the first is wherever they are held.
# Nothing goes over the head: the sombrero is in the way. The back throw swings them round behind instead.
const THROWS := {"f": {"rel": 16, "end": 34, "path": [[0, 0.0, 0.0], [7, .20, 0.0], [9, .20, 0.0], [12, .14, 0.0], [16, .52, .12]]},
	"b": {"rel": 18, "end": 36},
	"u": {"rel": 18, "end": 38, "path": [[0, 0.0, 0.0], [5, .08, 0.0], [12, .09, .25], [15, .12, .55], [18, .10, .95]]},
	"d": {"rel": 16, "end": 38, "head": true, "path": [[0, 0.0, 0.0], [5, .07, .04], [8, .12, .03], [10, .40, .04], [12, .72, .06], [13, .71, .05], [14, .72, .04], [15, .30, .02], [16, .12, 0.0]]}}      # "head": he is turned about his head, which stays this far in front, between the hands
const KNEE := 8.0            # the forward throw knocks his knee from under him on this frame
const FLIP_PCT := 30.0       # an up throw turns him over once, and once more for every so many percent
const FLIP_MAX := 8
const SWING := [3.0, 18.0]      # the frames of the back throw's half turn

func step(me: Fighter) -> void:
	match me.st:
		"grab": _grab(me)
		"hold": _hold(me)
		"pummel": _pummel(me)
		"throw": _throw(me)
		"held": _held(me)

func _grab(me: Fighter) -> void:
	if me.airgrab: me._drift(0.6)
	elif not me.slide_grab: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 0.6 * me.DT)      # a sliding grab keeps its whole speed, no friction
	if me.f >= ON[0] and me.f <= ON[1]:
		var o = _nearest(me)
		if o:
			if _both(me, o): _clank(me, o)
			else: _catch(me, o)
			return
	if me.airgrab:
		if me.f >= AIR_MISS: me.jump_lock = NO_JUMP; me._air("fall")
		return
	if me.f >= MISS + (DASH_MISS if me.dashgrab else 0.0):
		if me.slide_grab: me.slide_grab = false; me.guard_lock = Fighter.SLIDE_LOCK; me.dodge_cd = maxi(me.dodge_cd, Fighter.SLIDE_LOCK)      # missed: shield and spot dodge locked out
		me.act("idle")

func _nearest(me: Fighter):      # of everybody he could catch now
	var best = null
	for o in me.L.foes(me):
		if _can(me, o) and (best == null or o.pos.distance_squared_to(me.pos) < best.pos.distance_squared_to(me.pos)): best = o
	return best
func _can(me: Fighter, o: Fighter) -> bool:
	if me.airgrab:      # only somebody who is off the ground too; one who is tumbling will do
		if me.ground or o.ground or o.used.has("caught") or (o.st == "tumble" and o.f < 6.0): return false
	if o.grab_cd > 0 or o.st in ["dead", "scene", "float", "ledge", "ledgeup", "ledgeroll", "down", "getup", "reset", "held"] + HELD_BY or (o.st == "tumble" and not me.airgrab): return false
	var d: float = (o.pos.x - me.pos.x) * me.face
	if d < -0.3 or d > REACH or absf(o.pos.y - me.pos.y) > 0.9: return false
	if o.inv > 0 and not (me.airgrab and o.st == "airdodge" and o.inv <= o.DODGE_INV): o.dodged(); return false      # an air grab goes through an air dodge
	return true

# both reaching for each other in the air on the same frame (the lower slot is always stepped first)
func _both(me: Fighter, o: Fighter) -> bool:
	return me.airgrab and o.st == "grab" and o.airgrab and o.face == -me.face and o.f + (1.0 if me.slot < o.slot else 0.0) >= ON[0] and o.f <= ON[1]
func _apart(me: Fighter, o: Fighter, v: float, cd: int, s: String) -> void:      # both let go, nobody hurt
	var side := signf(o.pos.x - me.pos.x) if o.pos.x != me.pos.x else float(me.face)
	for w in [me, o]:
		w.spin = 0.0; w.depth = 0.0; w._air("fall"); w.fast = false; w.helpless = false; w.vel = Vector2(0, 4.0); w.push = Vector2(side * (v if w == o else -v), 0.0); w.grab_cd = cd
	var at := (me._mid() + o._mid()) * .5
	me.L.sfx("tech", o); me.L.fx.star(at, 1.2, Color("9fe8ff")); me.L.fx.ring(at, 1.6, Color.WHITE); me.L.cam_kick(.15); me.L.say_at(at + Vector2(0, 1.6), s, Color("7fe8ff"))
func _clank(me: Fighter, o: Fighter) -> void:
	_apart(me, o, 7.0, 20, "CLANK!")
	for w in [me, o]: w.used.erase("dodge"); w.dodge_cd = 0      # one more air dodge each, to put themselves right
# the caught one pressed grab in time
func _broken(me: Fighter) -> bool:
	var n: float = me.held_t + (me.f if me.st == "throw" else 0.0)
	if n > AIR_BREAK or float(me.foe.cmd.last.get("grab", 99)) > n: return false
	me.foe.cmd.buf["grab"] = 99      # spent: it is not a grab of his own as well
	_apart(me, me.foe, 6.0, 30, "GRAB BREAK!"); return true

# a shield does not stop it
func _catch(me: Fighter, o: Fighter) -> void:
	me.L.stop_sfx("charge"); me.L.stop_sfx("smash_charge")
	var air: bool = me.airgrab; me.foe = o; o.foe = me      # until it is over these two have eyes for nobody else
	if not air:
		var p: Array = me.L.PLATS[me.plat]; var want: float = me.pos.x + me.face * Roster.of(me.who).gap      # both stay on the floor
		me.pos.x += clampf(want, p[0], p[1]) - want
	var off := Vector2((o.pos.x - me.pos.x) * me.face, o.pos.y - me.pos.y)
	me.got = me.vel + me.push
	o.act("held"); o.stun = 0.0; o.vel = Vector2.ZERO; o.push = Vector2.ZERO; o.fast = false; o.helpless = false; o.ground = not air; o.plat = me.plat; o.face = -me.face
	if air: o.used.erase("rise"); o.used["caught"] = 1; o.inv = 0      # caught in the air: his up special is his again, and not twice before he lands
	me.act("hold", "airhold" if air else "hold"); if air: o.play("airheld")
	me.vel = Vector2.ZERO; me.push = Vector2.ZERO; me.held_t = 0; me.hold_max = clampf(HOLD_MIN + o.pct * HOLD_PCT, HOLD_MIN, HOLD_MAX)
	me.pull = off; me.L.sfx("grip", me); me.L.fx.star(o._mid(), 0.7, Color.WHITE)
	if not air and me.who == "cam": me.L.cat_pounce(me, o, me.L.rng.randi_range(8, 22))      # landing a grab: the cat pounces on the held foe

func _carry(me: Fighter, x: float, y: float) -> void:
	var o: Fighter = me.foe; o.pos = me.pos + Vector2(x * me.face, y); o.vel = Vector2.ZERO; o.push = Vector2.ZERO

# dragged in from where they were caught, up against him
func _in(me: Fighter) -> void:
	var at: Vector2 = me.pull.lerp(Vector2(AIR_GAP if me.airgrab else float(Roster.of(me.who).gap), 0.0), smoothstep(0.0, 1.0, minf(float(me.held_t + 1) / PULL, 1.0))); _carry(me, at.x, at.y)

func _hold(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.foe.st != "held" or me.foe.foe != me: me.act("idle"); return
	_in(me); me.held_t += 1
	if me.airgrab:      # throw him now or he is gone
		if _broken(me): return
		if not _toss(me) and me.held_t >= AIR_HOLD: _break(me)
		return
	if me.held_t >= me.hold_max: _break(me); return
	if _toss(me): return
	if me.cmd.take("attack") or me.cmd.take("grab"): me.act("pummel")

func _toss(me: Fighter) -> bool:      # a direction pressed: throw them that way
	var d: int = me.press4
	if d == 0 and me.airgrab and me.held_t >= AIR_HELD_STICK: d = me.dir4(me.cmd.stick, 0)
	if me.cmd.take("smash") and me.cmd.aim.length() > 0.2: d = me.dir4(me.cmd.aim, 0)
	if d == 0: return false
	var t := "u" if d == 2 else ("d" if d == -2 else ("f" if d == me.face else "b"))
	start(me, t)
	return true
static func start(me: Fighter, t: String) -> void:
	me.pull = Vector2((me.foe.pos.x - me.pos.x) * me.face, me.foe.pos.y - me.pos.y); var air := "air" if me.airgrab else ""; me.act("throw", air + "throw" + t); me.tdir = t; me.L.sfx("whoosh_m", me); var vc: String = me.C.get("throw" + t, {}).get("throw", {}).get("victim", "") if air == "" else ""; me.foe.play(vc if me.foe.C.has(vc) else air + "flung" + t)

func _pummel(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.foe.st != "held" or me.foe.foe != me: me.act("idle"); return
	var o: Fighter = me.foe; _in(me); me.held_t += 1
	if me.held_t >= me.hold_max: _break(me); return
	if me.f == 8.0:
		var a = AttackData.of(me.who, "pummel")[0].duplicate(); a.damage *= 1.22 if me.powered > 0.0 else 1.0; a.at = o._mid() + Vector2(0, 0.25)
		o.pct = minf(o.pct + a.damage, 999.0); o.lag = 3; o.rig.react("pain", 0.3); me.stats.dealt += a.damage; me.L.hit_landed.emit(me, o, a)
		me.L.sfx("slap" if me.who == "jeff" else "hit_l", me, 0.7); me.L.fx.hit(a.at, "l", Vector2(me.face, 0), me.L.pcol(me))
	if me.f > 8.0 and _toss(me): return
	if me.f >= PUMMEL: me.st = "hold"; me.f = 0.0; me.play("hold")

# held too long: they twist free and both are shoved apart
func _break(me: Fighter) -> void:
	var o: Fighter = me.foe; var s := me.face
	if me.airgrab: o._air("fall"); o.vel.y = 5.0; me.vel.y = 3.0
	else: o.act("idle")
	o.push = Vector2(s * 4.5, 0.0); o.inv = 12; o.grab_cd = 50
	me.act("hurt", "hurt_l"); me.stun = 20.0; me.push = Vector2(-s * 4.0, 0.0)
	me.L.sfx("tech", o); me.L.fx.ring(o._mid(), 1.4, Color.WHITE); me.L.say_at(o._mid() + Vector2(0, 1.4), "BROKE FREE!", Color.WHITE)

func _throw(me: Fighter) -> void:
	me.vel.x = 0.0
	var q: Dictionary = THROWS[me.tdir].merged(me.C.get(me.clip, {}).get("throw", {}), true); var o: Fighter = me.foe      # a fighter's own throw may change it
	if me.f <= float(q.rel):
		if o.st != "held" or o.foe != me: me.act("idle"); return
		if me.airgrab and _broken(me): return
		if me.airgrab: _round(me, o)
		elif me.tdir == "b" and not q.has("path"): _swing(me, o)
		elif q.has("whirl"): _whirl(me, o, q)
		else:
			var path: Array = q.path; var i := 1
			while i < path.size() - 1 and me.f > float(path[i][0]): i += 1
			var out: float = Roster.of(me.who).head if q.has("head") else Roster.of(me.who).out; var a: Array = path[i - 1]; var b: Array = path[i]; var k := clampf((me.f - a[0]) / float(b[0] - a[0]), 0.0, 1.0)
			var from := me.pull if i == 1 else Vector2(out + a[1], a[2])
			var at := from.lerp(Vector2(out + b[1], b[2]), smoothstep(0.0, 1.0, k) if i == 1 else k); _carry(me, at.x, at.y)
		if q.has("over") and not me.airgrab: o.roll = -PI * smoothstep(float(q.over[0]), float(q.over[1]), me.f)      # a suplex: they go over upside down
		if me.tdir == "f" and me.f == KNEE and not me.airgrab and not q.has("no_knee"):
			var k: Vector3 = Grips.place(me, o, "knee", "rh")[0]; me.L.sfx("hit_l", me, .8); me.L.fx.hit(Vector2(k.x, k.y), "l", Vector2(me.face, 0), me.L.pcol(me)); o.rig.react("pain", .4)
		if q.has("hit") and me.f == float(q.hit[0]) and not me.airgrab:      # a blow on the way (the first of two face slams)
			var hd: Vector3 = o.rig.pts.HD; var a = AttackData.of(me.who, "throwd")[0].duplicate(); a.damage = float(q.hit[1]) * (1.22 if me.powered > 0.0 else 1.0) * throw_mul(me); a.at = Vector2(hd.x, hd.y)
			o.pct = minf(o.pct + a.damage, 999.0); me.stats.dealt += a.damage; me.lag = 4; o.lag = 4; o.rig.react("pain", .4); me.L.hit_landed.emit(me, o, a)      # its own damage number
			me.L.sfx("thud", o, 1.0); me.L.fx.dust(Vector2(hd.x, me.pos.y), 0, 8); me.L.fx.hit(Vector2(hd.x, hd.y), "m", Vector2(me.face, 0), me.L.pcol(me)); me.L.cam_kick(.2)
		if me.f == float(q.rel):
			if q.has("whirl"): me.spin = 0.0; o.spin = 0.0; o.depth = 0.0
			_release(me, o)
			if q.has("splat"):      # what he slammed them with goes everywhere
				var sp: Vector3 = o.rig.pts.HD; me.L.fx.burst(Vector2(sp.x, maxf(sp.y, me.pos.y + .1)), Color(q.splat), 28, 7.0); me.L.sfx("jk_slosh", o, 1.2)
		return
	if not me.ground: me._drift(0.6)
	if me.airgrab or me.roll != 0.0:      # he rolls on, all the way round or back, until he is upright
		var k := clampf((me.f - float(q.rel)) / AIR_END, 0.0, 1.0); me.roll = 0.0 if me.ground else lerpf(-deg_to_rad(float(AIR[me.tdir][-1][1])), -TAU if me.tdir == "b" else 0.0, k)
	if me.f >= (float(q.end) if me.ground or not me.airgrab else float(q.rel) + AIR_END):
		if me.tdir == "b" and me.airgrab: me.face = -me.face      # round to where they went
		me.roll = 0.0
		if me.ground and me.tdir == "d":      # the slam pops him up a little to follow it
			me.ground = false; me.vel = Vector2(0.0, Fighter.SLAM_HOP); me.fast = false; me._air("jump"); me.L.sfx("jump", me, .8)
		elif me.ground: me.act("idle")
		else: me._air("fall")

# the pair rolling in the air, as stiff as one body: nothing of one gets into the other on the way
func _round(me: Fighter, o: Fighter) -> void:
	var K: Array = AIR[me.tdir]; var i := 1
	while i < K.size() - 1 and me.f > float(K[i][0]): i += 1
	var a: Array = K[i - 1]; var b: Array = K[i]; var k := smoothstep(0.0, 1.0, clampf((me.f - a[0]) / float(b[0] - a[0]), 0.0, 1.0))
	var t := deg_to_rad(lerpf(a[1], b[1], k)); var mine: float = me.rig.MID; var his: float = o.rig.MID
	var v := Vector2(lerpf(a[2], b[2], k), his - mine).rotated(t); v.y += mine - his
	if i == 1: v = me.pull.lerp(v, k)
	me.roll = -t; o.roll = t
	var lie: float = me.FLAT * clampf(-t / (PI * .5), 0.0, 1.0)
	for p in me.L.PLATS:      # room for him underneath, laid flat: they rise together
		if me.pos.x > p[0] and me.pos.x < p[1] and me.pos.y >= p[2] - .05 and me.pos.y + v.y < p[2] + .02 - lie: me.pos.y = p[2] + .02 - lie - v.y
	_carry(me, v.x, v.y)

# the heavy spin: wheeled round and round him, higher each turn, before they are heaved up. "whirl": [from, to, turns, how high]
func _whirl(me: Fighter, o: Fighter, q: Dictionary) -> void:
	var w: Array = q.whirl; var k := clampf((me.f - w[0]) / float(w[1] - w[0]), 0.0, 1.0); var a: float = TAU * w[2] * smoothstep(0.0, 1.0, k)
	var r: float = lerpf(me.pull.x, maxf(Roster.of(me.who).out + 0.06, 0.94), smoothstep(0.0, 6.0, me.f))
	_carry(me, r * cos(a), float(w[3]) * k * k + 0.2 * sin(a) * k); o.depth = -r * sin(a); me.spin = a * me.face; o.spin = me.spin

# both turn about the thrower, the held one on the far side
func _swing(me: Fighter, o: Fighter) -> void:
	var a := PI * smoothstep(0.0, 1.0, clampf((me.f - SWING[0]) / (SWING[1] - SWING[0]), 0.0, 1.0)); var r: float = lerpf(me.pull.x, maxf(Roster.of(me.who).out + 0.06, 0.94), smoothstep(0.0, 9.0, me.f))
	_carry(me, r * cos(a), 0.3 * sin(a)); o.depth = -r * sin(a); me.spin = a * me.face; o.spin = me.spin

static func throw_mul(me: Fighter) -> float: return 1.45 if me.who == "mama" and me.clip_swap.has("dspec") else 1.0      # born form: "throw" x1.45
func _release(me: Fighter, o: Fighter) -> void:
	var a = AttackData.of(me.who, ("airthrow" if me.airgrab else "throw") + me.tdir)[0].duplicate(); a.damage *= 1.22 if me.powered > 0.0 else 1.0
	a.damage *= throw_mul(me)      # Mama's born form throws 45% harder
	var dir: int = me.face * (-1 if me.tdir == "b" else 1)
	o.ground = false; o.grab_cd = 45
	if me.tdir == "b" and not me.airgrab and not me.C.get(me.clip, {}).get("throw", {}).has("path"):      # he ends up facing where they went
		for w in [me, o]: w.yaw = wrapf(w.yaw + w.spin, -PI, PI); w.spin = 0.0; w.depth = 0.0
		me.face = -me.face; me.snap = me.shown; me.bt = 0.0; me.bn = 5.0
	var air: bool = me.airgrab
	var slam := false
	if air:      # what speed he came in with goes on: some with him, some with the one he throws
		me.vel = Vector2(clampf(me.got.x * .5, -5.0, 5.0), Fighter.SLAM_HOP if me.tdir == "d" else 3.0)
		if me.tdir == "u": me.jumps = maxi(me.jumps, 1)      # up after them: his double jump again
		if me.tdir == "d":
			var was_y: float = o.pos.y; slam = _under(me, o); o.sink = minf(was_y - o.pos.y, 0.0)
	elif me.tdir == "d":
		slam = _under(me, o)      # the meteor ground-slam: floor under them = driven into it
	var was: float = o.pct; var at: Vector2 = o._mid()
	if me.tdir == "d" and not air:
		var hd: Vector3 = o.rig.pts.HD; at = Vector2(hd.x, o.L.PLATS[me.plat][2] + .1)
		me.L.sfx("thud", o, 1.3); me.L.sfx("land_h", me); me.L.fx.dust(Vector2(at.x, at.y - .1), 0, 14); me.L.fx.ring(at, 1.3, Color.WHITE, true); me.L.cam_kick(.4)
	me.L.strike(me, o, a, dir, at)
	if not (o.st in ["hurt", "tumble"]): return
	if air: o.push.x += clampf(me.got.x * .4, -4.0, 4.0)
	if slam:
		o.st = "tumble"; o.f = 0.0; o.stun = maxf(o.stun, 40.0); o.push = Vector2(o.push.x + me.face * 1.5, -SLAM_V); o.meteor = 0
		o.play("airslam" if air else "slammed", 1.0); o.bt = 99.0; o.flip_n = 40.0; o.slam = true; return
	o.flip_from = deg_to_rad(float(AIR.u[-1][1]) - 360.0) if air else deg_to_rad(-62.0)
	if me.tdir == "u": o.play("flipped", 1.0); o.bt = 99.0; var uq: Dictionary = me.C.get(me.clip, {}).get("throw", {}); o.flips = mini(int(uq.get("flips_min", 1)) + int(was / float(uq.get("flip_pct", FLIP_PCT))), FLIP_MAX); o.flip_n = maxf(o.stun - 1.0, 12.0)
	elif me.tdir == "f": o.play("shoved", 1.0); o.bt = 99.0; o.flip_n = maxf(o.stun - 1.0, 12.0)
	elif me.tdir == "d" and not air: o.play("slammed", 1.0); o.bt = 99.0; o.flip_n = maxf(o.stun - 1.0, 12.0)

func _under(me: Fighter, o: Fighter) -> bool:      # is there a floor close under him
	for p in me.L.PLATS:
		if o.pos.x > p[0] and o.pos.x < p[1] and o.pos.y >= p[2] - me.FLAT - .05 and o.pos.y - p[2] < SLAM_H: o.pos.y = maxf(o.pos.y, p[2] + .02); return true
	return false

func _held(me: Fighter) -> void:
	me.vel = Vector2.ZERO; me.push = Vector2.ZERO
	if me.foe.st in HELD_BY and me.foe.foe == me: me.foe.held_t += me.mashed() * me.MASH; return      # mashing gets him out sooner
	# something else got the one holding him
	if not me.ground or me.pos.y > float(me.L.PLATS[me.plat][2]) + 0.05: me.ground = false; me._air("fall")
	else: me.act("idle")
