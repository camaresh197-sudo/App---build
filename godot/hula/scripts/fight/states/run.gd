extends "res://scripts/fight/states/state.gd"
# The first burst, running and skidding to a stop.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"dash": _dash(me)
		"run": _run(me)
		"skid": _skid(me)
func _ducked(me: Fighter) -> bool:      # down during a dash or run cancels it
	if me.cmd.stick.y >= -0.62 or absf(me.cmd.stick.x) >= 0.6: return false
	me.vel.x *= 0.35; me.run_dir = 0; me.act("crouch"); return true
# the stick eased back, then pushed: he slides backwards still facing the way he was
func _moonwalk(me: Fighter, s: Vector2) -> bool:
	var back := -s.x * me.face
	if not me.moon:
		if me.f <= 8.0 and back > 0.12 and back < 0.65: me.mw += 1; return me.mw >= 3 and me.f < 10.0
		if me.mw < 3 or back < 0.75: return false
		me.moon = true; me.f = 1.0; me.L.sfx("slide", me, 0.5)
	me.vel.x = move_toward(me.vel.x, -me.face * me.ST.dash * 0.9 * me.spd(), 190.0 * me.DT)
	if me.f >= 16.0 or back < 0.3: me.moon = false; me.slide = 10; me.run_dir = 0; me.act("idle")
	return true
func _dash(me: Fighter) -> void:
	var pivot: bool = me.pivot and me.f <= 6.0
	if me._ground_actions():
		if pivot and me.st != "dash": me.vel.x = 0.0; me.dashgrab = false      # he stops dead and does it from where he stands
		return
	if _ducked(me): return
	var s := me.cmd.stick
	if _moonwalk(me, s): return
	if me.turned and me.f <= 2.0 and absf(s.x) < 0.3:      # flicked back and let go: just the turn
		me.vel.x = me.carry; me.slide = 10 if absf(me.carry) > 0.5 else 0; me.run_dir = 0; me.act("idle"); return
	if absf(s.x) > 0.55 and signf(s.x) != me.face and (me.cmd.flick < 6 or absf(s.x) > 0.75): me._dash(-me.face); me.pivot = true; return
	if absf(s.x) < 0.3 and me.f >= 4.0: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 1.6 * me.DT)
	if me.f >= 11.0:
		if absf(s.x) > 0.6 and signf(s.x) == me.face: me.act("run")
		elif absf(s.x) < 0.3: me.vel.x *= 0.45; me.run_dir = 0; me.act("idle")      # let go: he stands, free to dash again (the fox trot)
		else: me.act("skid")
func _run(me: Fighter) -> void:
	if me._ground_actions() or _ducked(me): return
	var s := me.cmd.stick
	if absf(s.x) < 0.5 or signf(s.x) != me.face:
		me.act("skid"); me.back_run = absf(s.x) > 0.5; me.L.fx.dust(me.pos, me.face, 4); return
	me.vel.x = move_toward(me.vel.x, me.face * me.ST.run * me.spd() * clampf(absf(s.x) + 0.05, 0.75, 1.0), 60.0 * me.DT)
	me.rate = absf(me.vel.x) / float(me.ST.get("run_at", 7.2))      # m/s at which the clip plays as it is keyed
	if int(me.f) % 11 == 0: me.L.fx.dust(me.pos, -me.face, 2)
	if int(me.cf) % 11 == 1: me.L.sfx("step", me, 0.35)
func _skid(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 2.4 * me.DT)
	if me._ground_actions(): return
	var over := absf(me.cmd.stick.x) > 0.5; var d := int(signf(me.cmd.stick.x))
	if over and me.cmd.dash < 6: me._dash(d); return
	if over and d != me.face and me.f < 6.0: me.back_run = true      # thrown straight across: he turns round and keeps running
	if me.back_run and over and d != me.face and me.f >= 2.0: me._dash(d); return
	if me.f >= 7.0: me.act("idle")
