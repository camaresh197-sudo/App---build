extends "res://scripts/fight/states/state.gd"
# Touching down.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * (0.35 if me.slide > 0 else 0.8) * me.DT)
	if me.f >= me.landlag:
		if me._ground_actions(): return
		me.act("idle"); me._steer()
