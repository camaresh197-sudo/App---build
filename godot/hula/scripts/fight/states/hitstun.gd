extends "res://scripts/fight/states/state.gd"
# Hit: nothing works until the stun from the knockback runs out.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"hurt": _hurt(me)
		"tumble": _tumble(me)
		"down": _down(me)
		"getup": _getup(me)
func _hurt(me: Fighter) -> void:
	if me.f >= me.stun:
		if me.ground: me.act("idle")
		else: me._air("fall")
func _tumble(me: Fighter) -> void:
	me.rate = move_toward(me.rate, 0.85, 0.02)
	if int(me.f) % 3 == 0 and me.push.length() > 9.0: me.L.fx.smoke(me._mid(), 0.32)
	if me.f < me.stun: 
		if me.cmd.take("dodge"): me.tech = 0
		return
	me._drift(0.75)
	if me.cmd.take("dodge", 2): me.tech = 0
	if me.cmd.peek("jump") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("smash"): me._air_actions()
func _down(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, 22.0 * me.DT)
	if me.f == 1.0: me.inv = 10
	if me.f > 20.0 and (me.cmd.stick.length() > 0.5 or me.cmd.peek("jump") or me.cmd.peek("attack") or me.cmd.peek("dodge")) or me.f > 50.0:
		var s := me.cmd.stick
		if absf(s.x) > 0.5 and absf(s.x) >= absf(s.y): me._getup_roll(int(signf(s.x))); me.inv = 20
		else: me.act("getup"); me.inv = 24
func _getup(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.f >= (26.0 if me.who == "hero" else 29.0): me.act("idle")
