extends "res://scripts/fight/states/state.gd"
# Spot dodge, roll and air dodge: six safe frames, and nothing cancels them.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"dodge": _dodge(me)
		"roll": _roll(me)
		"airdodge": _airdodge(me)
# ---------- defence
func _dodge(me: Fighter) -> void:
	if me.sidestep: me.vel.x *= 0.88
	else: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if me.f == 2.0: me.inv = maxi(me.inv, me.DODGE_INV)
	if me.f >= 23.0: me.act("guard" if me.cmd.down("dodge") else "idle")
func _roll(me: Fighter) -> void:
	if me.f <= 5.0 and me.L.holding(me) and (me.cmd.peek("attack") or me.cmd.peek("grab")): me.cmd.take("attack"); me.cmd.take("grab"); me.L.throw_item(me); me.slide = 25; me.act("toss", "throwf"); return      # glide toss
	if me.f == 2.0: me.inv = maxi(me.inv, me.DODGE_INV)
	me.vel.x *= 0.965
	if int(me.f) % 5 == 0: me.L.fx.dust(me.pos, 0, 1)
	if me.f >= 26.0:
		if me.clip == "rollf": me.face = -me.face; me.snap = me.shown; me.bt = 0.0; me.bn = 7.0
		me.vel.x *= 0.3; me.st = "idle"; me.f = 0.0; me.act("idle")
func _airdodge(me: Fighter) -> void:
	if me.f == 2.0: me.inv = maxi(me.inv, me.DODGE_INV)
	me.vel *= 0.955
	if me.f >= 30.0: me._air("fall")
