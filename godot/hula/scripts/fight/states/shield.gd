extends "res://scripts/fight/states/state.gd"
# Holding the shield, taking a hit on it, and having it broken.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"guard": _guard(me)
		"guardhit": _guardhit(me)
		"stun": _stun(me)
		"gdrop": _drop(me)
func _guard(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT); me.shield -= 0.12
	if me.shield <= 0.0: me._break(); return
	if me.tap_guard and not me.cmd.down("dodge") and me.f <= me.TAP: me.dodge_cd = me.DODGE_CD; me.act("dodge"); me.L.sfx("dodge", me); return
	if me.cmd.take("jump"): me.act("squat"); return
	# shield drop: the stick eased down (not pushed) on a platform
	var s := me.cmd.stick
	me.sdrop = me.sdrop + 1 if me.plat > 0 and s.y < -0.35 and s.y > -0.58 and absf(s.x) < 0.5 else 0
	if me.sdrop >= 4: me.sdrop = 0; me.drop = 12; me.ground = false; me._air("fall"); return
	if me.press4 != 0 and me.dodge_cd == 0: me._dir_dodge(me.press4); return
	if me.psc == 0 and not me.L.holding(me) and me.cmd.take("attack"): me.grab(); return      # shield grab: A does it too
	if me.cmd.peek("smash") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("power") or me.cmd.peek("grab"):
		if me._ground_actions(): return
	if not me.cmd.down("dodge") and me.f > 4: me.act("gdrop", "idle")
# the shield coming down: only a jump gets out early (a powershield skips all of it)
func _drop(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if me.cmd.take("jump"): me.act("squat"); return
	if me.f >= me.DROP_LAG: me.act("idle")
func _guardhit(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 0.7 * me.DT)
	if me.f >= me.stun: me.st = "guard"; me.f = 5.0; me.play("guard")
func _stun(me: Fighter) -> void:
	me.stun -= me.mashed() * me.MASH
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if int(me.f) % 12 == 0: me.L.fx.star(me._mid() + Vector2(randf_range(-0.4, 0.4), 1.0), 0.35, Color("ffe066"))
	if me.f >= me.stun: me.act("idle")
