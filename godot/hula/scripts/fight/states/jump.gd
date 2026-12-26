extends "res://scripts/fight/states/state.gd"
# The squat before the jump leaves the ground.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, 12.0 * me.DT)
	if me.L.holding(me) and (me.cmd.peek("attack") or me.cmd.peek("grab")): me.cmd.take("attack"); me.cmd.take("grab"); me.L.throw_item(me); me.slide = 20; me.act("toss", "throwf"); return      # jump-cancel throw
	if me.cmd.take("grab"): me.grab(); return
	if me.f >= (3.0 if me.who == "hero" else 4.0):
		if me.cmd.stick.y > 0.5 and (me.cmd.take("smash") or ((me.cmd.full or (me.cmd.by_flick and me.cmd.snap < 9)) and me.cmd.take("attack"))): me._smash(me.cmd.stick * Vector2(0, 1)); return      # up smash out of the crouch before a jump
		if me.cmd.stick.y > 0.5 and me.cmd.take("special"): me._special(); return
		var hop := not me.cmd.down("jump")
		me.ground = false; me.vel.y = (me.ST.hop if hop else me.ST.jump); me.vel.x = clampf(me.vel.x + me.cmd.stick.x * 2.0, -me.ST.air * 1.15, me.ST.air * 1.15) * me.spd(); me.jumps = 1; me.fast = false
		me._air("jump"); me.L.fx.ring(me.pos + Vector2(0, 0.05), 0.9, Color(1, 1, 1, 0.5), true); me.L.fx.dust(me.pos, 0, 6); me.L.sfx("jump", me)
