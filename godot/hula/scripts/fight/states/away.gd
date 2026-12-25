extends "res://scripts/fight/states/state.gd"
# Knocked out, in a cutscene, or riding the respawn tile.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"dead": _dead(me)
		"scene": _scene(me)
		"float": _float(me)
func _dead(me: Fighter) -> void: me.vel = Vector2.ZERO; me.push = Vector2.ZERO
func _scene(me: Fighter) -> void: me.vel = Vector2.ZERO; me.push = Vector2.ZERO
func _float(me: Fighter) -> void:      # back on the hover-tile after a knock-out
	me.vel = Vector2.ZERO; me.inv = maxi(me.inv, 2)
	if me.f > 40.0 and (me.cmd.stick.length() > 0.5 or me.cmd.peek("jump") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("smash") or me.f > 200.0): me.inv = 110; me.jumps = 1; me._air("fall"); me.L.tile_off(me)
