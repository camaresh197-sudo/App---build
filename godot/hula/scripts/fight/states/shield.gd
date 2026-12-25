extends "res://scripts/fight/states/state.gd"
# Holding the shield, taking a hit on it, and having it broken.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"guard": _guard(me)
		"guardhit": _guardhit(me)
		"stun": _stun(me)
func _guard(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT); me.shield -= 0.12
	if me.shield <= 0.0: me._break(); return
	if me.tap_guard and not me.cmd.down("dodge") and me.f <= me.TAP: me.dodge_cd = me.DODGE_CD; me.act("dodge"); me.L.sfx("dodge", me); return
	if me.cmd.take("jump"): me.act("squat"); return
	if absf(me.cmd.stick.x) > 0.75 and me.cmd.flick < 6 and me.dodge_cd == 0: me._dodge_roll(int(signf(me.cmd.stick.x))); return
	if me.cmd.peek("smash") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("power"):
		if me._ground_actions(): return
	if not me.cmd.down("dodge") and me.f > 4: me.act("idle")
func _guardhit(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 0.7 * me.DT)
	if me.f >= me.stun: me.st = "guard"; me.f = 5.0; me.play("guard")
func _stun(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if int(me.f) % 12 == 0: me.L.fx.star(me._mid() + Vector2(randf_range(-0.4, 0.4), 1.0), 0.35, Color("ffe066"))
	if me.f >= me.stun: me.act("idle")
