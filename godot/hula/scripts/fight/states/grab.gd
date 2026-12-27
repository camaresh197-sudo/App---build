extends "res://scripts/fight/states/state.gd"
# The grab: reach, hold, light punches while holding, the four throws, and being held.
const Fighter = preload("res://scripts/fight/fighter.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const ON := [6.0, 9.0]        # the frames the hands can catch
const MISS := 28.0            # a grab that found nobody
const DASH_MISS := 14.0       # ...and this much longer out of a dash (jump-cancel it to avoid that)
const REACH := 1.45
const GAP := {"hero": .45, "jake": .40}      # how far in front the held one stands: as long as the arms are
const OUT := {"hero": .97, "jake": .78}      # and how far the throws take them out first: room to swing, and for the hat
const PULL := 7.0             # frames to drag them in
const HOLD_MIN := 60.0        # frames before the held one breaks out: one second fresh...
const HOLD_MAX := 150.0       # ...and two and a half at the very most
const HOLD_PCT := 0.6         # frames more for each percent of damage on them
const PUMMEL := 18.0          # one light punch
const Grips = preload("res://scripts/fight/grips.gd")
const HELD_BY := ["hold", "pummel", "throw"]
# each throw: when they are let go, when the thrower is free, and where they are carried to meanwhile [frame, forward of OUT, up]; the first is wherever they are held.
# Nothing goes over the head: the sombrero is in the way. The back throw swings them round behind instead.
const THROWS := {"f": {"rel": 16, "end": 34, "path": [[0, 0.0, 0.0], [7, .20, 0.0], [9, .20, 0.0], [12, .14, 0.0], [16, .52, .12]]},
	"b": {"rel": 18, "end": 36},
	"u": {"rel": 18, "end": 38, "path": [[0, 0.0, 0.0], [5, .08, 0.0], [12, .09, .25], [15, .12, .55], [18, .10, .95]]},
	"d": {"rel": 16, "end": 38, "path": [[0, 0.0, 0.0], [7, .20, .30], [12, .38, .14], [16, .38, 0.0]]}}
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
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 0.6 * me.DT)
	if me.f >= ON[0] and me.f <= ON[1] and _can(me, me.foe): _catch(me, me.foe); return
	if me.f >= MISS + (DASH_MISS if me.dashgrab else 0.0): me.act("idle")

func _can(me: Fighter, o: Fighter) -> bool:
	if o.grab_cd > 0 or o.st in ["dead", "scene", "float", "ledge", "ledgeup", "tumble", "down", "getup", "reset", "held"] + HELD_BY: return false
	var d: float = (o.pos.x - me.pos.x) * me.face
	if d < -0.3 or d > REACH or absf(o.pos.y - me.pos.y) > 0.9: return false
	if o.inv > 0: o.dodged(); return false
	return true

# a shield does not stop it
func _catch(me: Fighter, o: Fighter) -> void:
	me.L.stop_sfx("charge"); me.L.stop_sfx("smash_charge")
	var p: Array = me.L.PLATS[me.plat]; var want: float = me.pos.x + me.face * GAP[me.who]      # both stay on the floor
	me.pos.x += clampf(want, p[0], p[1]) - want
	var off := Vector2((o.pos.x - me.pos.x) * me.face, o.pos.y - me.pos.y)
	o.act("held"); o.stun = 0.0; o.vel = Vector2.ZERO; o.push = Vector2.ZERO; o.fast = false; o.helpless = false; o.ground = true; o.plat = me.plat; o.face = -me.face
	me.act("hold"); me.vel = Vector2.ZERO; me.push = Vector2.ZERO; me.held_t = 0; me.hold_max = clampf(HOLD_MIN + o.pct * HOLD_PCT, HOLD_MIN, HOLD_MAX)
	me.pull = off; me.L.sfx("land", me); me.L.fx.star(o._mid(), 0.7, Color.WHITE)

func _carry(me: Fighter, x: float, y: float) -> void:
	var o: Fighter = me.foe; o.pos = me.pos + Vector2(x * me.face, y); o.vel = Vector2.ZERO; o.push = Vector2.ZERO

# dragged in from where they were caught, up against him
func _in(me: Fighter) -> void:
	var at: Vector2 = me.pull.lerp(Vector2(GAP[me.who], 0.0), smoothstep(0.0, 1.0, minf(float(me.held_t + 1) / PULL, 1.0))); _carry(me, at.x, at.y)

func _hold(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.foe.st != "held": me.act("idle"); return
	_in(me); me.held_t += 1
	if me.held_t >= me.hold_max: _break(me); return
	if _toss(me): return
	if me.cmd.take("attack") or me.cmd.take("grab"): me.act("pummel")

func _toss(me: Fighter) -> bool:      # a direction pressed: throw them that way
	var d: int = me.press4
	if me.cmd.take("smash") and me.cmd.aim.length() > 0.2: d = me.dir4(me.cmd.aim, 0)
	if d == 0: return false
	var t := "u" if d == 2 else ("d" if d == -2 else ("f" if d == me.face else "b"))
	start(me, t)
	return true
static func start(me: Fighter, t: String) -> void:
	me.pull = Vector2((me.foe.pos.x - me.pos.x) * me.face, me.foe.pos.y - me.pos.y); me.act("throw", "throw" + t); me.tdir = t; me.L.sfx("whoosh_m", me); me.foe.play("flung" + t)

func _pummel(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.foe.st != "held": me.act("idle"); return
	var o: Fighter = me.foe; _in(me); me.held_t += 1
	if me.held_t >= me.hold_max: _break(me); return
	if me.f == 8.0:
		var a = AttackData.of(me.who, "pummel")[0].duplicate(); a.damage *= 1.22 if me.powered > 0.0 else 1.0; a.at = o._mid() + Vector2(0, 0.25)
		o.pct = minf(o.pct + a.damage, 999.0); o.lag = 3; o.rig.react("pain", 0.3); me.stats.dealt += a.damage; me.L.hit_landed.emit(me, o, a)
		me.L.sfx("hit_l", me, 0.7); me.L.fx.hit(a.at, "l", Vector2(me.face, 0), me.L.pcol(me))
	if me.f > 8.0 and _toss(me): return
	if me.f >= PUMMEL: me.st = "hold"; me.f = 0.0; me.play("hold")

# held too long: they twist free and both are shoved apart
func _break(me: Fighter) -> void:
	var o: Fighter = me.foe; var s := me.face
	o.act("idle"); o.push = Vector2(s * 4.5, 0.0); o.inv = 12; o.grab_cd = 50
	me.act("hurt", "hurt_l"); me.stun = 20.0; me.push = Vector2(-s * 4.0, 0.0)
	me.L.sfx("tech", o); me.L.fx.ring(o._mid(), 1.4, Color.WHITE); me.L.say_at(o._mid() + Vector2(0, 1.4), "BROKE FREE!", Color.WHITE)

func _throw(me: Fighter) -> void:
	me.vel.x = 0.0
	var q: Dictionary = THROWS[me.tdir]; var o: Fighter = me.foe
	if me.f <= float(q.rel):
		if o.st != "held": me.act("idle"); return
		if me.tdir == "b": _swing(me, o)
		else:
			var path: Array = q.path; var i := 1
			while i < path.size() - 1 and me.f > float(path[i][0]): i += 1
			var a: Array = path[i - 1]; var b: Array = path[i]; var k := clampf((me.f - a[0]) / float(b[0] - a[0]), 0.0, 1.0)
			var from := me.pull if i == 1 else Vector2(OUT[me.who] + a[1], a[2])
			var at := from.lerp(Vector2(OUT[me.who] + b[1], b[2]), smoothstep(0.0, 1.0, k) if i == 1 else k); _carry(me, at.x, at.y)
		if me.tdir == "f" and me.f == KNEE:
			var k: Vector3 = Grips.place(me, o, "knee", "rh"); me.L.sfx("hit_l", me, .8); me.L.fx.hit(Vector2(k.x, k.y), "l", Vector2(me.face, 0), me.L.pcol(me)); o.rig.react("pain", .4)
		if me.f == float(q.rel): _release(me, o)
		return
	if me.f >= float(q.end): me.act("idle")

# both turn about the thrower, the held one on the far side
func _swing(me: Fighter, o: Fighter) -> void:
	var a := PI * smoothstep(0.0, 1.0, clampf((me.f - SWING[0]) / (SWING[1] - SWING[0]), 0.0, 1.0)); var r: float = lerpf(me.pull.x, maxf(OUT[me.who] + 0.06, 0.94), smoothstep(0.0, 9.0, me.f))
	_carry(me, r * cos(a), 0.3 * sin(a)); o.depth = -r * sin(a); me.spin = a * me.face; o.spin = me.spin

func _release(me: Fighter, o: Fighter) -> void:
	var a = AttackData.of(me.who, "throw" + me.tdir)[0].duplicate(); a.damage *= 1.22 if me.powered > 0.0 else 1.0
	var dir: int = me.face * (-1 if me.tdir == "b" else 1)
	o.ground = false; o.grab_cd = 45
	if me.tdir == "b":      # he ends up facing where they went
		for w in [me, o]: w.yaw = wrapf(w.yaw + w.spin, -PI, PI); w.spin = 0.0; w.depth = 0.0
		me.face = -me.face; me.snap = me.shown; me.bt = 0.0; me.bn = 5.0
	var was: float = o.pct; var at: Vector2 = o._mid()
	if me.tdir == "d":
		var hd: Vector3 = o.rig.pts.HD; at = Vector2(hd.x, o.L.PLATS[me.plat][2] + .1)
		me.L.sfx("thud", o, 1.3); me.L.sfx("land_h", me); me.L.fx.dust(Vector2(at.x, at.y - .1), 0, 14); me.L.fx.ring(at, 1.3, Color.WHITE, true); me.L.cam_kick(.4)
	me.L.strike(me, o, a, dir, at)
	if not (o.st in ["hurt", "tumble"]): return
	if me.tdir == "u": o.play("flipped", 1.0); o.bt = 99.0; o.flips = mini(1 + int(was / FLIP_PCT), FLIP_MAX); o.flip_n = maxf(o.stun - 1.0, 12.0)
	elif me.tdir == "f": o.play("shoved", 1.0); o.bt = 99.0; o.flip_n = maxf(o.stun - 1.0, 12.0)
	elif me.tdir == "d": o.play("slammed", 1.0); o.bt = 99.0; o.flip_n = maxf(o.stun - 1.0, 12.0)

func _held(me: Fighter) -> void:
	me.vel = Vector2.ZERO; me.push = Vector2.ZERO
	if me.foe.st in HELD_BY: me.foe.held_t += me.mashed() * me.MASH; return      # mashing gets him out sooner
	# something else got the one holding him
	if me.pos.y > float(me.L.PLATS[me.plat][2]) + 0.05: me.ground = false; me._air("fall")
	else: me.act("idle")
