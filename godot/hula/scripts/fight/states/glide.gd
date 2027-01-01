extends "res://scripts/fight/states/state.gd"
# Glide after an up special that carries a "glide" entry (freshtoast2's Toaster Spring Eject):
# sails through the air like a slice of toast on a buttered slide. The stick steers left and right;
# let go and he keeps gliding the way he was going. Jump or down drops out of it. It also ends on its
# timer, on landing and on grabbing the ledge; helpless when it ends in the air (set by attack.gd).
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	var g: Dictionary = me.glide_cfg
	var sp: float = float(g.get("speed", 9.5)); var acc: float = float(g.get("acc", 70.0))
	var s := me.cmd.stick
	if absf(s.x) > 0.2:
		me.vel.x = move_toward(me.vel.x, s.x * sp, acc * me.DT)
	elif absf(me.vel.x) > 0.05:
		var keep: float = maxf(float(g.get("min", 5.0)), minf(absf(me.vel.x), sp))
		me.vel.x = move_toward(me.vel.x, signf(me.vel.x) * keep, acc * 0.4 * me.DT)
	else:
		me.vel.x = move_toward(me.vel.x, 0.0, acc * 0.4 * me.DT)
	# buttered pinball: attack or smash out of the glide straight into an aerial
	if me.cmd.take("smash"): me._aerial(me.cmd.aim if me.cmd.aim.length() > 0.2 else me.cmd.stick); return
	if me.cmd.take("attack"): me._aerial(me.cmd.stick); return
	me.glide_t -= 1.0
	if int(me.glide_t) % 5 == 0: me.L.fx.sparkle(Vector3(me.pos.x - signf(me.vel.x) * 0.45, me.pos.y + 0.75, 0.2), Color("ffe234"))
	if me.cmd.take("jump") or s.y < -0.72 or me.glide_t <= 0.0:
		me.helpless = true
		me._air("fall"); return
