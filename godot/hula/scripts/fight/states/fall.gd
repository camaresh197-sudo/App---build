extends "res://scripts/fight/states/state.gd"
# In the air with nothing else going on.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.coyote += 1
	me._drift(0.6 if me.helpless else 1.0)
	if me.clip != "fall" and me.vel.y < -2.5 and (me.clip != "djump" or me.f > 22.0): me.play("fall")
	if me.try_walljump(): return
	if me.helpless: return
	if me._air_actions(): return
