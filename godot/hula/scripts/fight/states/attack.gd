extends "res://scripts/fight/states/state.gd"
# Any move. FrameData switches its hitbox shapes and says when it is over.
const Fighter = preload("res://scripts/fight/fighter.gd")
# ---------- attacks
func step(me: Fighter) -> void:
	var n := int(me.cf); var flying: bool = me.mv.get("air", false) or (me.mv.get("any", false) and not me.ground)
	if me._feint(): return
	# a hit dragged into a direction, or a jab that is held, turns into a smash
	if not me.cmd.down("attack"): me.let_go = true
	if me.cmd.aim.length() > 0.2 and me.cmd.peek("smash", 2):
		if n < 12 and me.move in ["jab1", "ftilt", "utilt", "dtilt"]: me.cmd.take("smash"); me._smash(me.cmd.aim); return
		if n < 6 and me.move == "nair": me.cmd.take("smash"); me._aerial(me.cmd.aim); return
	if me.mv.get("smash", false) and me.charge >= 0.0 and n >= int(me.mv.hold):
		# the wind-up: hold the button to charge. How far the stick is pushed is how far he goes
		var on: bool = me.cmd.down("smash") or me.cmd.smash.length() > 0.4 or me.cmd.down("attack")
		var d := me.cmd.smash if me.cmd.smash.length() > 0.25 else me.cmd.stick
		var along := absf(d.x) if me.sdir.x != 0.0 else (d.y * me.sdir.y if me.sdir.y > 0.0 else d.length())
		if on: me.reach = move_toward(me.reach, me._rk(along), 0.09)
		if on and me.charge < 60.0:
			me.charge += 1.0; me.cf = float(me.mv.hold) - me.rate      # exactly on the held frame: past it he is already in the swing
			if int(me.charge) % 6 == 0: me.L.fx.sparkle(me.rig.pts.get(me.nm("RH"), Vector3(me.pos.x, me.pos.y + 1.2, 0)), Color("ffe066") if me.charge < 40 else Color("ff5030"))
			me.shake = 0.004 + me.charge * 0.0001; me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
			return
		me.charge = -maxf(me.charge, 0.001); me.cf = float(me.mv.hold); me.L.stop_sfx("smash_charge"); me.L.sfx("smash_go", me)
	for s in me.mv.get("sfx", []):
		if n == int(s[0]) and int(me.cf - me.rate) < n: me.L.sfx(s[1], me)
	for v in me.mv.get("vel", []):
		if n == int(v[0]) and int(me.cf - me.rate) < n:
			if v[1] != null: me.vel.x = float(v[1]) * me.face * me.spd()
			if v[2] != null: me.vel.y = float(v[2]); if me.vel.y > 0.0: me.ground = false; me.fast = false
	if me.mv.has("lunge"):
		var g: Array = me.mv.lunge
		if n >= g[0] and n < g[1]: me.vel.x = me.face * float(g[2]) * lerpf(0.15, 1.75, me.reach) * (sign(me.sdir.x * me.face) if me.sdir.x != 0.0 else clampf(me.cmd.stick.x * me.face, -1.0, 1.0))
		elif n >= g[1]: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 1.5 * me.DT)
	elif not flying and n > 2: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * (0.45 if me.move != "dashatk" else 0.12) * me.DT)
	if me.mv.has("inv") and n >= me.mv.inv[0] and n <= me.mv.inv[1]: me.inv = maxi(me.inv, 1)
	for q in me.mv.get("shots", []):
		if n == int(q) and int(me.cf - me.rate) < n: me.L.shoot(me, q)
	if me.mv.has("trap") and n == int(me.mv.trap) and int(me.cf - me.rate) < n: me.L.drop_item(me)
	if me.mv.has("baby") and n == int(me.mv.baby) and int(me.cf - me.rate) < n: me.L.birth(me)
	if me.mv.has("proj") and n == int(me.mv.proj[0]) and int(me.cf - me.rate) < n: me.L.fire_proj(me, str(me.mv.proj[1]))
	if me.mv.has("quake_at") and n == int(me.mv.quake_at) and int(me.cf - me.rate) < n: me.L.quake(me)
	if me.mv.has("puke"):
		if n >= me.mv.puke[0] and n <= me.mv.puke[1]:
			match me.move:
				"puke": me.L.puke.stream(me, 6.0 + me.cmd.stick.y * 38.0, 11.5)
				"rise": me.L.puke.stream(me, -84.0, 13.0, 11)
				"puddle": me.L.puke.stream(me, -66.0, 7.5)
				"glob": if int(me.cf - me.rate) < n: me.L.puke.glob(me)
		if me.move == "puke" and n >= 24 and n < 44 and not me.cmd.down("special"): me.cf = 44.0      # keeps coming while the button is held
		if me.move == "puddle" and n == 22 and int(me.cf - me.rate) < n: me.L.puke.make_puddle(me, me.pos.x + me.face * .85, me.pos.y)
		if me.move == "rise" and n == 3 and int(me.cf - me.rate) < n: me.vel.x = me.cmd.stick.x * 6.5
	if me.mv.has("chili_dog") and n == 2 and int(me.cf - me.rate) < n:
		var mp: Vector3 = me.rig.pts.get("HD", Vector3(me.pos.x, me.pos.y + 1.5, 0.2))
		for _i in 8: me.L.fx.add(me.L.fx.H, mp + Vector3(me.face * .12, -.05, .15), Vector3(randf_range(-.8, .8) + me.face * .9, randf_range(.3, 1.5), randf_range(-.2, .5)), .45, .045, 0.0, Color("73290e") if _i % 2 == 0 else Color("ffd224"), 0, 0.0, .6, -7.5)
	if me.mv.has("chili_jet"):
		var cj: Array = me.mv.chili_jet
		if n == int(cj[0]) and int(me.cf - me.rate) < n:
			me.vel.x = me.cmd.stick.x * 6.5; me.L.cam_kick(.22)
			me.L.fx.ring(me.pos + Vector2(0, .25), 1.6, Color("ff4818"), true)
			me.L.fx.burst(me.pos + Vector2(0, .35), Color("cc2808"), 10, 6.5)
			me.L.fx.burst(me.pos + Vector2(0, .35), Color("ffd224"), 7, 5.5)
		if n >= int(cj[0]) and n <= int(cj[1]) and n % 2 == 0 and int(me.cf - me.rate) < n:
			var jp: Vector3 = me.rig.pts.get("PE", Vector3(me.pos.x, me.pos.y + .7, 0)) + Vector3(0, -.18, 0)
			for _i in 3:
				var c := Color("ff5814") if _i == 0 else (Color("cc2808") if _i == 1 else Color("ffd224"))
				me.L.fx.add(me.L.fx.G, jp + Vector3(randf_range(-.18, .18), 0, randf_range(-.12, .12)), Vector3(randf_range(-1.6, 1.6), randf_range(-9.5, -5.5), randf_range(-.4, .4)), .28, .22, .35, c, 0, 0.0, 1.2, -4.0)
			me.L.fx.smoke(Vector2(jp.x, jp.y), .26)
	if flying and not (me.move in ["rise", "rocket", "sspec"] and n < 30): me._drift(0.85)
	var s := me.cmd.stick
	if me.move in ["jab1", "jab2"] and n >= 7:      # jab cancel: shield, duck or turn before the last hit
		if me.cmd.take("dodge"): me.act("guard"); me.ps = me.PS_WINDOW; return
		if s.y < -0.62 and absf(s.x) < 0.6: me.act("crouch"); return
		if s.x * me.face < -0.6: me.face = -me.face; me.act("idle"); return
	if me.move == "dashatk" and n <= 5 and me.cmd.take("grab"):      # boost grab: the grab takes the lunge with it
		var v: float = me.vel.x; me.grab(); me.dashgrab = true; me.vel.x = v; return
	# jab string
	if me.move == "jab1" and n >= 8 and me.cmd.take("attack"): me.attack("jab2"); return
	if me.move == "jab2" and n >= 9 and me.cmd.take("attack"): me.attack("jab3"); return
	# smash IASA: return control right after the follow-through instead of freezing through long endlag
	if me.ground and me.mv.get("smash", false) and me.charge < 0.0:
		var iasa: int = int(me.mv.get("iasa", maxi(26, int(me.frames.get_animation(me.move).length * 60.0) - 18)))
		if n >= iasa:
			if me._ground_actions(): return
			if absf(s.x) > 0.35 or (s.y < -0.62 and absf(s.x) < 0.6):
				me.act("idle"); me._steer(); return
	if me.move_over:
		if me.mv.get("helpless", false): me.helpless = true
		if me.ground: me.act("crouch" if me.move == "dtilt" and me.cmd.stick.y < -0.6 else "idle")
		else: me._air("fall")
