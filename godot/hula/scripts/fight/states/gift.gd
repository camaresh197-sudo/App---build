extends "res://scripts/fight/states/state.gd"
# Drawn in by Trashy Mama's side-B sob: he has no say in it. He runs to her, holds out an ice cream cone, and the
# moment she takes it she yells and blasts him away (level.gift_handoff -> level.mama_yell).
const Fighter = preload("res://scripts/fight/fighter.gd")
const OFFER_X := 2.0         # how far in front of her he stops to hand it over (keep them clearly apart)
const OFFER_HOLD := 6.0      # frames the cone is held out: as soon as his arms are out she yells and blasts him back
func step(me: Fighter) -> void:
	var m = me.gift_to
	if m == null or m.st != "attack" or m.move != "sspec" or m.hidden or m.did.has("yelling") or me.st != "gift":
		me.gift_to = null; me.gift_phase = ""; me.L.end_gift(me); me.act("idle"); return
	if me.gift_phase == "run":
		var tx: float = m.pos.x + m.face * OFFER_X
		var dx: float = tx - me.pos.x
		if absf(dx) > 0.05:
			if me.gift_f >= 170.0:      # safety: never outstay the move's hard frame cap (level.mama_cry only pulls reachable foes)
				me.gift_to = null; me.gift_phase = ""; me.L.end_gift(me); me.act("idle"); return
			me.face = 1 if dx > 0.0 else -1
			var sp: float = maxf(float(me.ST.run) * 1.05, 9.0)
			me.pos.x += signf(dx) * minf(absf(dx), sp * me.DT)
			me.vel = Vector2.ZERO; me.push = Vector2.ZERO
			if me.clip != "run": me.play("run")
			me.rate = clampf(sp / maxf(float(me._cl().get("stride", 1.9)), 0.5), 1.0, 2.6)
			me.gift_f += 1.0
			if int(me.gift_f) % 6 == 0: me.L.fx.dust(me.pos, -me.face, 3)
		else:
			me.gift_phase = "offer"; me.gift_f = 0.0
			me.face = -m.face      # facing her across the cone
			me.vel = Vector2.ZERO
			me.play("grab"); me.rate = 1.0
			me.L.sfx("dash", me, .55)
	elif me.gift_phase == "offer":
		me.vel = Vector2.ZERO; me.push = Vector2.ZERO
		me.cf = 4.0      # hold the arms-out offering pose
		me.rate = 1.0
		me.gift_f += 1.0
		if me.gift_f >= OFFER_HOLD:
			me.L.gift_handoff(me, m)      # the moment he holds the cone out she stops crying, yells and blasts him back
