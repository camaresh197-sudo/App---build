extends "res://scripts/fight/states/state.gd"
# Charging the meter, powering up, taunting.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"charge": _charge(me)
		"power": _power(me)
		"taunt": _taunt(me)
		"toss": _toss(me)
# ---------- the power button
func _charge(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT); me.meter = minf(100.0, me.meter + 0.42)
	if int(me.f) % 4 == 0: me.L.fx.rise_dot(me.pos + Vector2(randf_range(-0.7, 0.7), 0.05), me.L.pcol(me))
	if me.cmd.peek("jump") or me.cmd.peek("dodge") or me.cmd.peek("attack") or me.cmd.peek("special"):
		me.L.stop_sfx("charge")
		if me._ground_actions(): return
	if not me.cmd.down("power") and me.f > 6.0: me.L.stop_sfx("charge"); me.act("idle")
	elif me.meter >= 100.0: me.L.stop_sfx("charge"); me.act("power"); me.inv = 60; me.L.sfx("power_up", me)
func _power(me: Fighter) -> void:
	me.vel.x = 0.0; me.inv = maxi(me.inv, 2)
	if int(me.f) == 25:
		me.meter = 0.0; me.powered = 600.0; me.L.on_power(me, true); me.vox("vox_power")
	if me.f >= 54.0: me.act("idle")
func _toss(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * (0.35 if me.slide > 0 else 1.0) * me.DT)
	if me.f >= 18.0: me.act("idle")
func _taunt(me: Fighter) -> void:
	if me.f <= 1.0: me.vox("vox_taunt")
	if me.f >= 42.0: me.act("idle")
