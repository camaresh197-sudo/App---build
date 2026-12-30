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
	if me.f == 2.0: me.inv = maxi(me.inv, me.SPOT_INV)
	if me.f >= 22.0:      # Melee spot dodge: 22 frames total, then straight into what he asked for (or his held shield)
		if me._dodge_smash(): return
		me.act("guard" if me.cmd.down("dodge") else "idle")
func _roll(me: Fighter) -> void:
	if me.f <= 5.0 and me.L.holding(me) and (me.cmd.peek("attack") or me.cmd.peek("grab")): me.cmd.take("attack"); me.cmd.take("grab"); me.L.throw_item(me); me.slide = 25; me.act("toss", "throwf"); return      # glide toss
	if me.f == 2.0: me.inv = maxi(me.inv, me.DODGE_INV)
	me.vel.x *= 0.965
	if me.techroll and me.f >= me.TECH_ROLL_END:
		var d := int(signf(me.vel.x))
		if absf(me.cmd.stick.x) > 0.5: me.vel.x *= 0.5; me.snap = me.shown; me._dash(int(signf(me.cmd.stick.x)))      # on into a run, either way
		else: me.face = int(signf(me.foe.pos.x - me.pos.x)) if me.foe.pos.x != me.pos.x else d; me.vel.x *= 0.4; me.act("idle")
		return
	if int(me.f) % 5 == 0: me.L.fx.dust(me.pos, 0, 1)
	if me.f >= 26.0:
		if me._dodge_smash(): return
		if me.clip == "rollf": me.face = -me.face; me.snap = me.shown; me.bt = 0.0; me.bn = 7.0
		me.vel.x *= 0.3
		me.act("guard" if me.cmd.down("dodge") and me.guard_lock == 0 else "idle")      # still holding shield: it is back up, no re-press
func _airdodge(me: Fighter) -> void:
	if me.f == 2.0: me.inv = maxi(me.inv, me.DODGE_INV)
	me.vel *= 0.955
	if me.f >= 30.0: me._air("fall")
