extends "res://scripts/fight/states/state.gd"
# Walking, as fast as the stick is held.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	if me._ground_actions(): return
	me._steer()
