extends "res://scripts/fight/states/state.gd"
# Hit: nothing works until the stun from the knockback runs out.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	if _meteor_cancel(me): return
	match me.st:
		"hurt": _hurt(me)
		"tumble": _tumble(me)
		"down": _down(me)
		"getup": _getup(me)
		"reset": _reset(me)
# jump (or up + special) just after a meteor smash: out of it, with a flash
func _meteor_cancel(me: Fighter) -> bool:
	if me.meteor <= 0 or me.ground or not me.st in ["hurt", "tumble"]: return false
	var rise: bool = me.cmd.peek("special", 10) and me.cmd.stick.y > 0.5 and not me.used.has("rise")
	if not rise and not (me.cmd.peek("jump", 10) and me.jumps > 0): return false
	me.meteor = 0; me.stun = 0.0; me.push = Vector2.ZERO; me.vel = Vector2.ZERO; me.fast = false
	me.L.sfx("tech", me); me.L.fx.star(me._mid(), 1.6, Color("7fe8ff")); me.L.fx.ring(me._mid(), 2.0, Color.WHITE); me.L.say_at(me._mid() + Vector2(0, 1.4), "METEOR CANCEL!", Color("7fe8ff"))
	if rise: me.cmd.take("special"); me.st = "air"; me._special()
	else: me.cmd.take("jump"); me.jumps -= 1; me.vel = Vector2(me.cmd.stick.x * me.ST.air * me.spd(), me.ST.djump * me.hop()); me._air("djump")
	return true
func _hurt(me: Fighter) -> void:
	if me.f >= me.stun:
		if me.ground: me.act("idle")
		else: me._air("fall")
func _tumble(me: Fighter) -> void:
	me.rate = move_toward(me.rate, 0.85, 0.02)
	if int(me.f) % 3 == 0 and me.push.length() > 9.0: me.L.fx.smoke(me._mid(), 0.32)
	if me.f < me.stun: 
		if me.cmd.take("dodge") and me.cmd.gap >= me.TECH_LOCK: me.tech = 0
		return
	me._drift(0.75)
	if me.try_walljump(): return
	if me.cmd.take("dodge", 2) and me.cmd.gap >= me.TECH_LOCK: me.tech = 0
	if me.cmd.peek("jump") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("smash"): me._air_actions()
func _down(me: Fighter) -> void:
	me.vel.x = move_toward(me.vel.x, 0.0, 22.0 * me.DT)
	if me.f == 1.0: me.inv = 10
	if me.f > 20.0 and (me.cmd.stick.length() > 0.5 or me.cmd.peek("jump") or me.cmd.peek("attack") or me.cmd.peek("dodge")) or me.f > 50.0:
		var s := me.cmd.stick
		if me.cmd.take("attack") or me.cmd.take("smash"): me.attack("getupatk"); me.inv = 18
		elif absf(s.x) > 0.5 and absf(s.x) >= absf(s.y): me._getup_roll(int(signf(s.x))); me.inv = 20
		else: me.act("getup"); me.inv = 24
func _reset(me: Fighter) -> void:      # forced to stand, with nothing safe about it
	me.vel.x = 0.0
	if me.f >= 24.0: me.act("getup")
func _getup(me: Fighter) -> void:
	me.vel.x = 0.0
	if me.f >= float(me.ST.getup): me.act("idle")
