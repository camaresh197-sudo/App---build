extends "res://scripts/fight/states/state.gd"
# Standing.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if me._ground_actions(): return
	me._steer()
