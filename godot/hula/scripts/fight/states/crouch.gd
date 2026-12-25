extends "res://scripts/fight/states/state.gd"
# Ducked, and dropping through a platform.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if me._ground_actions(): return
	if me.plat > 0 and me.cmd.stick.y < -0.8 and me.f > 14.0: me.drop = 12; me.ground = false; me._air("fall"); return
	if me.cmd.stick.y > -0.5: me.act("idle")
