extends "res://scripts/fight/states/state.gd"
# Standing.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * (0.35 if me.slide > 0 else 1.85) * me.DT)
	if me._ground_actions(): return
	if me.slide > 0 and absf(me.cmd.stick.x) < me.WALK_AT and me.cmd.stick.y > -0.62: return      # sliding: nothing to steer
	me._steer()
