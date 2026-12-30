extends "res://scripts/fight/states/state.gd"
# Holding the shield, taking a hit on it, and having it broken.
const Fighter = preload("res://scripts/fight/fighter.gd")
func step(me: Fighter) -> void:
	match me.st:
		"guard": _guard(me)
		"guardhit": _guardhit(me)
		"stun": _stun(me)
		"gdrop": _drop(me)
		"pdash": _pdash(me)
# the hit met a shield raised that instant, and the stick goes towards them: a dash that passes through, open to any move
func _out(me: Fighter) -> bool:
	if 24 - me.psc > me.PDASH_IN or me.psc == 0: return false
	var to := signf(me.foe.pos.x - me.pos.x) if me.foe.pos.x != me.pos.x else float(me.face); var s := me.cmd.stick
	if s.x * to < 0.5 or absf(s.y) > absf(s.x): return false
	me.psc = 0; me.face = int(to); me.run_dir = 0; me.act("pdash", "dash"); me.vel.x = to * me.PDASH; me.inv = maxi(me.inv, int(me.PDASH_END) + 1)
	me.L.sfx("dash", me); me.L.sfx("whoosh_m", me); me.L.fx.dust(me.pos, -me.face, 9); me.L.fx.ring(me._mid(), 1.2, Color("7fe8ff")); me.L.say_at(me._mid() + Vector2(0, 1.7), "PARRY DASH!", Color("7fe8ff"))
	return true
func _pdash(me: Fighter) -> void:
	if int(me.f) % 2 == 0: me.L.fx.smoke(me._mid(), .4)
	var c := me.cmd; var go := false
	for a in ["attack", "smash", "special", "grab", "jump", "gun"]: go = go or c.peek(a)
	if go and me.f >= 2.0:      # out of it with anything, turned to face them, whichever side he is on by now
		var to := signf(me.foe.pos.x - me.pos.x) if me.foe.pos.x != me.pos.x else float(me.face)
		me.face = int(to); me.vel.x *= 0.25; me.st = "idle"
		if absf(c.stick.x) > absf(c.stick.y): c.stick.x = absf(c.stick.x) * to
		if me._ground_actions(): return
		me.st = "pdash"
	if me.f >= me.PDASH_END:
		me.vel.x *= 0.5
		if c.stick.x * me.face > 0.5: me.run_dir = me.face; me.act("run")
		else: me.face = int(signf(me.foe.pos.x - me.pos.x)) if me.foe.pos.x != me.pos.x else me.face; me.act("idle")
func _guard(me: Fighter) -> void:
	if _out(me): return
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT); me.shield -= 0.12
	if me.shield <= 0.0: me._break(); return
	if me.tap_guard and me.dodge_cd > 0 and not me.cmd.down("dodge") and me.f <= me.TAP: me.f = 1.0      # tapped too soon after the last one: it waits its turn
	if me.tap_guard and me.dodge_cd == 0 and not me.cmd.down("dodge") and me.f <= me.TAP: me.dodge_cd = me.DODGE_CD; me.act("dodge"); me.L.sfx("dodge", me); return
	if me.cmd.take("jump"): me.act("squat"); return
	# shield drop: the stick eased down (not pushed) on a platform
	var s := me.cmd.stick
	me.sdrop = me.sdrop + 1 if me.plat > 0 and s.y < -0.35 and s.y > -0.58 and absf(s.x) < 0.5 else 0
	if me.sdrop >= 4: me.sdrop = 0; me.drop = 12; me.ground = false; me._air("fall"); return
	if me.press4 != 0 and me.dodge_cd == 0: me._dir_dodge(me.press4); return
	if me.psc == 0 and not me.L.holding(me) and me.cmd.peek("attack") and not me._smash_gesture(): me.cmd.take("attack"); me.grab(); return      # shield grab: A does it too (but a flicked stick + A is a smash)
	if me.cmd.peek("smash") or me.cmd.peek("attack") or me.cmd.peek("special") or me.cmd.peek("power") or me.cmd.peek("grab"):
		if me._ground_actions(): return
	if not me.cmd.down("dodge") and me.f > 4 and not (me.tap_guard and me.dodge_cd > 0) and me.psc == 0:
		me.act("gdrop", "idle"); me.ps = me.PS_WINDOW      # releasing the shield is a 6-frame parry window too
# the shield coming down: a jump gets out early, but a mistimed release leaves him completely open
func _drop(me: Fighter) -> void:
	if _out(me): return
	me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
	if me.parry_open > 0: return      # no jump, no move, no shield: just punish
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
