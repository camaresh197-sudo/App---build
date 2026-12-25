extends "res://scripts/fight/states/state.gd"
# The parry, and what a caught hit lets him do next.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	var again: bool = me.parried and (me.cmd.peek("attack") or me.cmd.peek("smash") or me.cmd.peek("special") or me.cmd.peek("jump") or me.cmd.peek("dodge"))
	if me.f < me.PARRY_END and not again: return
	if not me.ground: me._air("fall")
	else:
		me.act("idle")
		if again: me._ground_actions()
