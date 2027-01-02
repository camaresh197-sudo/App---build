extends "res://scripts/fight/states/state.gd"
# Hanging from the edge and climbing up.
const Fighter = preload("res://scripts/fight/fighter.gd")
const REACH_T := 6.0      # frames from catching the edge to hanging from it
func step(me: Fighter) -> void:
	match me.st:
		"ledge": _ledge(me)
		"ledgeup": _ledgeup(me)
		"ledgeroll": _ledgeroll(me)
func _ledge(me: Fighter) -> void:
	me.vel = Vector2.ZERO; me.push = Vector2.ZERO
	if me.f <= REACH_T: me.pos = me.ledge_from.lerp(me.ledge_at(), smoothstep(0.0, 1.0, me.f / REACH_T))      # pulled in to the edge, not put there
	if me.f < 8.0: return
	if me.cmd.take("jump"): me._off_ledge(Vector2(0, 0)); me.ground = false; me.vel = Vector2(me.face * 2.0, me.ST.jump * me.hop()); me._air("jump"); me.L.sfx("jump", me); me.inv = 8; return
	# attack = climb and kick, shield = roll on past, up or towards the stage = just climb
	if me.cmd.take("attack") or me.cmd.take("smash"): me.act("ledgeup"); me.ledge_atk = true; me.inv = 24; return
	if me.cmd.take("dodge"): me.act("ledgeroll", "ledgeup"); me.inv = 34; me.L.sfx("roll", me); return
	if me.cmd.stick.y > 0.5 or me.cmd.stick.x * me.face > 0.6: me.act("ledgeup"); me.inv = 24; return
	if (me.cmd.stick.y < -0.6 or me.cmd.stick.x * me.face < -0.6) or me.f > 240.0: me._off_ledge(Vector2(-me.face * 0.2, -0.2)); me.vel = Vector2.ZERO; me._air("fall")
func _ledgeup(me: Fighter) -> void:
	_climb(me)
	if me.ledge_atk and me.f >= 18.0: _on_stage(me); me.attack("ledgeatk")
	elif me.f >= 24.0: _on_stage(me); me.act("idle")
func _ledgeroll(me: Fighter) -> void:      # the same climb, then a roll on into the stage
	var side := me.ledge if me.ledge != 0 else int(signf(me.pos.x))
	if me.f <= 18.0: _climb(me)
	else:
		if me.ledge != 0: _on_stage(me); me.st = "ledgeroll"; me.play("rollf")
		me.pos.x = side * lerpf(me.L.HALF - 0.75, me.L.HALF - 3.4, smoothstep(18.0, 38.0, me.f)); me.vel = Vector2.ZERO
	if me.f >= 42.0: me.act("idle")
func _climb(me: Fighter) -> void:
	var W: float = me.L.HALF; var a := Vector2(me.ledge * (W + 0.34), -me.body_h() * 0.93); var b := Vector2(me.ledge * (W - 0.75), 0.0)
	var k := clampf(me.f / 18.0, 0.0, 1.0); me.pos = Vector2(lerpf(a.x, b.x, smoothstep(0.35, 1.0, k)), lerpf(a.y, b.y, smoothstep(0.0, 0.7, k))); me.vel = Vector2.ZERO
func _on_stage(me: Fighter) -> void:
	me.ledge = 0; me.ledge_cd = 20; me.ground = true; me.plat = 0; me.pos.y = 0.0
