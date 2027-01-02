extends RefCounted
# The computer at the controls (Jake's, or anybody's): looks at the fight with a small delay, then pushes the same buttons a player has. lv 0..1 is how sharp he is.
var me
var foe
var L
var lv := 0.5
var rng := RandomNumberGenerator.new()
var plan := ""
var t := 0            # frames left of the plan
var wait := 30
var gun_cd := 300
var see: Array = []    # what the foe was doing, a few frames ago
var react_done := ""
var hold := 0
var way := 0.0
var keep := 0.0      # how long he means to hold somebody before the throw

func setup(level, a, b, seed_n: int) -> void: L = level; me = a; foe = b; rng.seed = seed_n
func _p(x: float) -> bool: return rng.randf() < x

var off := false     # the tests hold him still
var dummy := false   # 2-1 practice stage: stand still on stage, only recover if knocked off
func step() -> void:
	if off: return
	if foe != me.foe: foe = me.foe; see = []; plan = ""; t = 0; react_done = ""      # somebody else is nearer now
	var c = me.cmd; c.stick = Vector2.ZERO; c.smash = Vector2.ZERO
	for k in ["jump", "attack", "special", "smash", "dodge", "power", "gun", "grab"]: c.held[k] = false
	c.full = false
	if dummy:
		if me.st in ["dead", "scene", "hurt", "stun", "held"]: return
		if me.st == "float":
			if me.f > 40.0: c.stick.y = -1.0
			return
		if me.st == "down":
			if me.f > 18.0:
				if _p(0.08 * lv): c.press("attack")
				elif _p(0.5): c.press("jump")
			return
		if me.st == "ledge":
			if me.f > 16.0: c.stick.y = 1.0
			return
		var Wd: float = L.HALF
		if not me.ground and absf(me.pos.x) > Wd - 0.2:
			var home_d := -signf(me.pos.x); c.stick.x = home_d
			if me.st in ["air", "tumble"]:
				if me.pos.y < 0.4 and me.vel.y < 0.0:
					if me.jumps > 0: c.press("jump"); c.held["jump"] = true
					elif me.pos.y < -1.6 and not me.used.has("rise") and absf(me.pos.x) < Wd + 16.0: c.stick = Vector2(home_d * 0.5, 0.86); c.press("special")
					elif me.pos.y < -2.2 and not me.used.has("rise"): c.stick = Vector2(home_d * 0.5, 0.86); c.press("special")
		return
	see.append([foe.pos, Vector2.ZERO if foe.masked() else foe.vel, foe.st, foe.move, foe.cf, foe.ground])
	var lagf := int(lerpf(17.0, 7.0, lv)); while see.size() > lagf: see.pop_front()
	var s: Array = see[0]; var fp: Vector2 = s[0]
	gun_cd -= 1; wait -= 1
	var d: Vector2 = fp - me.pos; var ax := absf(d.x); var side := signf(d.x) if d.x != 0.0 else 1.0
	# he knows the tricks too, as often as he is sharp
	if me.st == "held" and foe.airgrab:
		if foe.held_t == 3 and foe.st == "hold" and _p(.12 + .35 * lv): c.press("grab")      # sometimes quick enough to break it
		return
	if me.st in ["held", "stun"] and _p(0.03 + 0.12 * lv): c.press("attack"); return      # mashing out
	if me.meteor == 8 and not me.ground and _p(0.6 * lv): c.press("jump"); return
	if me.st == "attack" and me.mv.get("air", false) and me.vel.y < 0.0 and me.pos.y < 0.45 and me.pos.y > 0.0 and _p(0.3 * lv): c.press("dodge"); return
	if L.item and L.item.by and L.item.by.team != me.team and me.pos.distance_to(Vector2(L.item.x, L.item.y - 1.0)) < 2.2 and _p(0.1 * lv): c.press("attack"); return
	if L.holding(me) and not me.busy() and ax < 6.0 and _p(0.08): c.stick = Vector2(side, 0); c.press("attack"); return
	# Mama's baby line: snip the cord, pick the baby up and throw it into the crib, later call it back in
	if L.holding_baby(me) and not me.busy():
		var cr = L.crib
		var tx: float = cr.x if cr != null and cr.is_open() else me.pos.x + side * 3.0
		var bd: float = tx - me.pos.x
		c.stick = Vector2(signf(bd) if absf(bd) > 0.5 else 0.0, 0.18)
		if absf(bd) < 4.6 and absf(bd) > 0.5 and _p(.22): c.press("attack")
		elif _p(.02): c.stick = Vector2(side, .2); c.press("attack")
		return
	if me.who == "mama" and not me.busy() and L.baby != null and L.baby.active and L.baby.mom == me:
		if L.baby.stage == 2:
			var bx: float = L.baby.p.x - me.pos.x
			c.stick = Vector2(signf(bx) if absf(bx) > 0.45 else 0.0, 0.0)
			if absf(bx) < 0.95 and _p(.35): c.press("attack")
			return
		if L.baby.stage == 1 and me.ground and not me.busy() and _p(.03):
			c.stick = Vector2(0, -1); c.press("special"); return
		if L.baby.stage == 5 and L.crib != null and L.crib.is_open() and _p(.004):
			c.press("special"); return
	# got him: a few light punches, then throw him at the nearer edge
	if me.st in ["hold", "pummel"]:
		if me.held_t <= 1: keep = float(rng.randi_range(10, 62))
		if me.held_t >= (minf(keep, me.hold_max - 8.0) if not me.airgrab else minf(keep * .3, 14.0)):
			var out_side := signf(me.pos.x) if absf(me.pos.x) > 1.0 else float(me.face)
			c.stick = Vector2(0, 1) if foe.pct > 100.0 and absf(me.pos.x) < 4.0 else Vector2(out_side, 0)
			if me.airgrab and absf(me.pos.x) < 6.5 and foe.pct < 100.0: c.stick = Vector2(0, -1) if int(keep) % 2 else Vector2(0, 1)      # over the stage: slam him, or up and after him
		elif me.st == "hold" and me.held_t % 6 == 3: c.press("attack")
		return
	if me.psc > 10 and me.st in ["guard", "gdrop"] and ax < 3.5 and _p(.05 + .12 * lv): c.stick = Vector2(side, 0); c.held["dodge"] = true; return      # a perfect shield, and straight at him
	if me.st == "pdash": c.press("attack" if _p(.6) else "grab"); return
	if me.lag > 0 and me.string and me.nudge_n < 0 and _p(.03 + .07 * lv): c.stick = Vector2(-side, rng.randf_range(-.6, .6)); return      # slips out of a string now and then
	if me.st in ["dead", "scene", "down", "reset", "hurt", "stun", "held"]:
		if me.st == "down" and me.f > 12.0: c.stick.x = -side if _p(0.5) else side; c.press("jump")
		plan = ""; return
	if me.st == "float":
		if me.f > 60.0: c.stick.y = -1.0
		return
	if me.st == "tumble":
		if me.pos.y < 1.0 and me.vel.y + me.push.y < 0.0 and me.pos.y > 0.0 and _p(0.06 + 0.22 * lv): c.press("dodge")
		c.stick = Vector2(-signf(me.pos.x), 0.7).normalized()
		if me.f < me.stun: return
	if me.st == "ledge":
		if me.f > 20.0 + 30.0 * (1.0 - lv):
			if _p(0.18): c.press("jump")
			elif _p(0.16): c.press("attack")
			elif _p(0.12): c.press("dodge")
			elif _p(0.3): c.stick.y = 1.0
		return
	# off the stage: get back
	var W: float = L.HALF
	if not me.ground and absf(me.pos.x) > W - 0.2:
		var home := -signf(me.pos.x); c.stick.x = home
		if me.st in ["air", "tumble"]:
			if me.pos.y < 0.4 and me.vel.y < 0.0:
				if me.jumps > 0: c.press("jump"); c.held["jump"] = true
				elif me.pos.y < -1.6 and not me.used.has("rise") and absf(me.pos.x) < W + 16.0: c.stick = Vector2(home * 0.5, 0.86); c.press("special")
				elif me.pos.y < -2.2 and not me.used.has("rise"): c.stick = Vector2(home * 0.5, 0.86); c.press("special")
		return
	# a swing is coming: get out of the way or cover up
	if s[2] == "attack" and me.st in ["idle", "walk", "run", "dash", "crouch", "skid", "guard"] and ax < 3.6 and absf(d.y) < 2.4:
		var key := "%s%d" % [s[3], int(foe.stats.smash)]
		if key != react_done:
			react_done = key
			if _p(0.16 + 0.5 * lv): plan = "cover" if _p(0.45) else ("roll" if _p(0.45) else "back"); t = 20
	if s[2] == "attack" and me.st == "air" and ax < 2.4 and absf(d.y) < 2.0 and not me.used.has("dodge") and _p(0.02 * lv): c.press("dodge"); return
	if s[2] != "attack": react_done = ""
	# a shield is no good against a grab
	if foe.st in ["guard", "guardhit"] and ax < 1.35 and absf(d.y) < 0.6 and me.ground and me.st in ["idle", "walk", "run", "crouch", "skid"] and _p(0.02 + 0.1 * lv): me.face = int(side); c.press("grab"); return
	# a held smash must be let go
	# only a feint, and mostly when it has drawn a shield or a dodge out of him: then down on top of him
	# a held charge (Patrick's and Jeff's neutral B): let it go when full, or early if they walk into range
	if me.st == "attack" and me.mv.has("pat_charge") and me.cf <= float(me.mv.pat_charge) and (me.pat_charge >= 0.99 or (ax < 4.0 and _p(0.06 * lv))): c.press("special"); return
	if me.st == "attack" and me.mv.get("smash", false) and me.ground and me.cf >= 3.0 and me.cf < 6.0 and ax < 3.5 and _p((.30 if foe.st in ["guard", "dodge", "roll"] else .02) * lv): c.press("jump"); c.stick.x = side; plan = "jumpin"; t = 30; return
	if me.st == "attack" and me.mv.get("smash", false):
		if hold > 0: hold -= 1; c.held["smash"] = true
		c.stick = Vector2(me.face * clampf(ax / 3.2, 0.2, 1.0), 0.0) if me.sdir.x != 0.0 else me.sdir
		return
	if me.st == "attack" and me.move == "jab1" and me.cf > 7.0 and ax < 2.0: c.press("attack"); return
	if me.st == "attack" and me.move == "jab2" and me.cf > 8.0 and ax < 2.2: c.press("attack"); return
	if me.busy(): return
	if t > 0:
		t -= 1
		match plan:
			"cover": c.held["dodge"] = true; if me.st != "guard" and me.st != "dodge": c.press("dodge")
			"roll": c.stick.x = side if _p(0.5) else -side; c.flick = 0; c.press("dodge"); t = 0
			"back": c.stick.x = -side; if t == 18: c.dash = 0
			"wait": c.stick.x = way * 0.45
			"jumpin":
				c.stick.x = side
				if me.ground: c.press("jump"); c.held["jump"] = true
				elif me.vel.y < 6.0 and ax < 2.2 and absf(d.y) < 2.6: _air_hit(d, side); t = 0
			"up":
				c.stick.x = clampf(d.x * 0.7, -1.0, 1.0)
				if me.ground: c.press("jump"); c.held["jump"] = true
				elif me.vel.y < 1.0 and me.jumps > 0 and d.y > 2.2: c.press("jump"); c.held["jump"] = true
				elif d.y < 3.0 and d.y > -0.5 and ax < 1.7: _air_hit(d, side); t = 0
			"go": _go(d, ax, side)
			"power": c.held["power"] = true; if me.st != "charge": c.press("power")
		return
	# in the air with nothing planned
	if not me.ground:
		c.stick.x = clampf(d.x * 0.5, -1.0, 1.0)
		if wait <= 0 and ax < 1.9 and absf(d.y) < 2.4: _air_hit(d, side); wait = 16
		elif gun_cd <= 0 and ax > 5.0 and me.pos.y > 1.6 and _p(0.02): c.stick = Vector2(side, 0) if me.C.has("gunair") else Vector2.ZERO; c.press("special"); gun_cd = 360
		return
	# pick something new
	var out: bool = foe.st in ["dead", "float"] or foe.inv > 40
	if me.meter >= 100.0 and ax > 2.0 and me.powered <= 0.0: c.press("power"); return
	if out:
		if foe.st == "dead" and me.ground and me.st != "taunt" and _p(0.3): c.press("taunt"); return
		if me.meter < 100.0 and me.powered <= 0.0: plan = "power"; t = 50
		else: way = -signf(me.pos.x); plan = "wait"; t = 24
		return
	# Cannon Mama: fire the cannonball baby at mid range whenever no shot of hers is out
	if me.who == "cannon" and me.ground and absf(d.y) < 1.8 and ax > 2.0 and ax < 10.0 and foe.st != "ledge" \
			and (L.baby == null or not L.baby.active or L.baby.mom != me) and _p(0.06 + 0.10 * lv):
		me._turn_to(foe.pos.x); c.press("special"); gun_cd = 45; wait = 46; return
	if me.C.get("neutral", {}).has("eat"):      # Jake: eats when he is hurt and left alone, and gets rid of it when he is fat and somebody is near
		if me.gut >= .5 and ax < 1.6 and _p(.05 + .08 * lv): c.stick = Vector2(0, 1); c.press("special"); wait = 30; return
		if gun_cd <= 0 and ax > 4.6 and me.pct >= 15.0 and me.gut_to < .75 and me.bites > 0 and _p(.5): c.press("special"); gun_cd = rng.randi_range(240, 420); return
		if gun_cd <= 0 and ax > 4.6 and absf(d.y) < 1.3 and foe.st != "ledge": c.stick = Vector2(side, 0); c.press("special"); gun_cd = int(lerpf(430.0, 250.0, lv)) + rng.randi_range(0, 120); return
	elif gun_cd <= 0 and ax > 4.6 and absf(d.y) < 1.3 and foe.st != "ledge": me._turn_to(foe.pos.x); c.press("special"); gun_cd = int(lerpf(430.0, 250.0, lv)) + rng.randi_range(0, 120); return
	if absf(d.y) < 1.2 and ax > 3.0 and ax < 5.6 and _p(0.10) and not me.C.has("gun"): c.stick = Vector2(side, 0); c.press("special"); wait = 30; return
	if absf(d.y) < 1.2 and (ax < 2.0 if me.C.has("puddle") else ax > 1.8 and ax < 4.5 and me.L.item == null) and _p(0.07): c.stick = Vector2(0, -1); c.press("special"); wait = 30; return
	if d.y > 2.0:
		plan = "up"; t = 48
		if _p(0.35 - 0.25 * lv): plan = "wait"; way = side; t = 20
	elif ax > 3.4:
		if _p(0.26): plan = "jumpin"; t = 44
		elif _p(0.10 + 0.2 * (1.0 - lv)): plan = "wait"; way = 1.0 if _p(0.5) else -1.0; t = 26
		else: plan = "go"; t = 34
	else: plan = "go"; t = 22

func _air_hit(d: Vector2, side: float) -> void:
	var c = me.cmd
	if not foe.ground and absf(d.x) < 1.35 and absf(d.y) < .9 and not foe.used.has("caught") and _p(.30 + .25 * lv): c.stick = Vector2.ZERO; me.face = int(side); c.press("grab")
	elif d.y > 1.1 and absf(d.x) < 1.5: c.stick = Vector2(0, 1); c.press("attack")
	elif d.y < -1.2 and absf(d.x) < 1.1 and _p(0.5): c.stick = Vector2(0, -1); c.press("attack")
	elif int(side) == me.face: c.stick = Vector2(side, 0) if _p(0.65) else Vector2.ZERO; c.press("attack")
	else: c.stick = Vector2(side, 0); c.press("attack")

func _go(d: Vector2, ax: float, side: float) -> void:
	var c = me.cmd
	if ax > 2.1:
		c.stick.x = side
		if me.st in ["idle", "walk"] and ax > 2.7: c.dash = 0
		if me.st == "run" and ax < 3.6 and _p(0.10): c.press("attack"); t = 0; wait = 20
		return
	if wait > 0:
		c.stick.x = side * 0.3 if ax > 1.4 else 0.0
		if ax < 0.9 and _p(0.05): plan = "back"; t = 12
		return
	wait = int(lerpf(34.0, 10.0, lv)) + rng.randi_range(0, 18); t = 0
	var punish: bool = foe.st in ["land", "stun", "down", "getup", "skid"] or (foe.st == "attack" and foe.cf > 22.0)
	var kill: bool = foe.pct > 75.0
	if foe.st in ["guard", "guardhit"] and ax < 1.5 and absf(d.y) < 1.0 and _p(.2 + .6 * lv): c.stick = Vector2.ZERO; me.face = int(side); c.press("grab"); return      # hiding does not help
	if d.y > 1.0 and ax < 1.4:
		c.stick = Vector2(0, 0.6)
		if kill and _p(0.4): c.stick.y = 1.0; hold = rng.randi_range(0, 8); c.press("smash")
		else: c.press("attack")
	elif foe.st == "stun": hold = 40; c.stick.x = side; c.press("smash")
	elif (punish and _p(0.7)) or (kill and _p(0.38)) or _p(0.14):
		hold = rng.randi_range(0, 16)
		if signf(foe.vel.x) == side and ax < 1.0: c.stick = Vector2(0, -1)
		else: c.stick.x = side
		c.press("smash")
	elif ax < 1.4 and _p(0.16): c.stick = Vector2.ZERO; me.face = int(side); c.press("grab")
	elif _p(0.42): c.stick = Vector2.ZERO; me.face = int(side); c.press("attack")
	elif _p(0.35): c.stick = Vector2(0, -0.6); c.press("attack")
	else: c.stick = Vector2(side * 0.55, 0); c.press("attack")
