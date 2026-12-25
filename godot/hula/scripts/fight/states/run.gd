extends "res://scripts/fight/states/state.gd"
# The first burst, running and skidding to a stop.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"dash": _dash(me)
		"run": _run(me)
		"skid": _skid(me)
func _dash(me: Fighter) -> void:
	if me._ground_actions(): return
	var s := me.cmd.stick
	if absf(s.x) > 0.6 and signf(s.x) != me.face and me.cmd.flick < 5: me._dash(-me.face); return
	if me.f >= 11.0:
		if absf(s.x) > 0.6 and signf(s.x) == me.face: me.act("run")
		else: me.act("skid")
func _run(me: Fighter) -> void:
	if me._ground_actions(): return
	var s := me.cmd.stick
	if absf(s.x) < 0.5 or signf(s.x) != me.face:
		me.act("skid"); me.back_run = absf(s.x) > 0.5; me.L.fx.dust(me.pos, me.face, 4); return
	me.vel.x = move_toward(me.vel.x, me.face * me.ST.run * me.spd() * clampf(absf(s.x) + 0.05, 0.75, 1.0), 60.0 * me.DT)
	me.rate = absf(me.vel.x) / 7.2
	if int(me.f) % 11 == 0: me.L.fx.dust(me.pos, -me.face, 2)
	if int(me.cf) % 11 == 1: me.L.sfx("step", me, 0.35)
func _skid(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 0.95 * me.DT)
	if me._ground_actions(): return
	var over := absf(me.cmd.stick.x) > 0.5; var d := int(signf(me.cmd.stick.x))
	if over and me.cmd.dash < 6: me._dash(d); return
	if over and d != me.face and me.f < 9.0: me.back_run = true      # thrown straight across: he turns round and keeps running
	if me.back_run and over and d != me.face and me.f > 4.0: me._dash(d); return
	if me.f >= 12.0: me.act("idle")
