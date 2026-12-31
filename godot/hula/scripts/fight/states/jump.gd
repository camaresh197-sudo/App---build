extends "res://scripts/fight/states/state.gd"
# The squat before the jump leaves the ground.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, 12.0 * me.DT)
	if me.L.holding(me) and (me.cmd.peek("attack") or me.cmd.peek("grab")): me.cmd.take("attack"); me.cmd.take("grab"); me.L.throw_item(me); me.slide = 20; me.act("toss", "throwf"); return      # jump-cancel throw
	if me.cmd.take("grab"): me.grab(); return
	if me.tap_jumped and me.cmd.stick.y > 0.5 and (me.cmd.peek("smash") or me.cmd.peek("attack")):
		me.cmd.take("smash"); me.cmd.take("attack"); me.tap_jumped = false; me._smash(Vector2(0, 1)); return
	if me.f >= float(me.ST.squat):
		if me.cmd.stick.y > 0.5 and me.cmd.take("special"): me._special(); return
		var sh_smash: bool = not me.tap_jumped and me.cmd.take("smash")
		var sh_atk: bool = not me.tap_jumped and not sh_smash and me.cmd.take("attack")
		var hop := not me.cmd.down("jump") or sh_smash or sh_atk
		me.tap_jumped = false
		me.ground = false; me.vel.y = (me.ST.hop if hop else me.ST.jump) * me.hop()
		var carry: float = maxf(me.ST.air * 1.15, absf(me.vel.x))      # a dash jump keeps its ground speed
		me.vel.x = clampf(me.vel.x + me.cmd.stick.x * 2.0, -carry, carry) * me.spd(); me.jumps = 1; me.fast = false; me.hit_fall = false
		me._air("jump"); me.L.fx.ring(me.pos + Vector2(0, 0.05), 0.9, Color(1, 1, 1, 0.5), true); me.L.fx.dust(me.pos, 0, 6); me.L.sfx("jump", me)
		if sh_smash: me._aerial(me.cmd.aim if me.cmd.aim.length() > 0.2 else me.cmd.stick)
		elif sh_atk: me._aerial(me.cmd.stick)
