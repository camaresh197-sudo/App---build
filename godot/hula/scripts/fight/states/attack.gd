extends "res://scripts/fight/states/state.gd"
# Any move. FrameData switches its hitbox shapes and says when it is over.
const Fighter = preload("res://scripts/fight/fighter.gd")
# ---------- attacks
const LIFT := Vector2(.96, 1.10)      # Jake's up special: take-off speed when he is slim and when he is full (8% lower and 20% higher than it was)
func step(me: Fighter) -> void:
	var n := int(me.cf); var flying: bool = me.mv.get("air", false) or (me.mv.get("any", false) and not me.ground)
	if me._feint(): return
	# any aerial that has just connected cancels straight into a second aerial
	if me.move_connected and not me.ground and me.mv.get("air", false) and me.move in me.AERIALS:
		if me.aerial_cancel_req:
			var cd: Vector2 = me.aerial_cancel_dir; me.aerial_cancel_req = false; me._aerial(cd, true); return
		if me.cmd.take("smash"): me._aerial(me.cmd.aim if me.cmd.aim.length() > 0.2 else me.cmd.stick, true); return
		if me.cmd.take("attack"): me._aerial(me.cmd.stick, true); return
	# whiff lag: once the last hitbox has switched off without touching anybody, a strong attack owes extra recovery
	if me.strong() and not me.whiff_paid and not me.move_connected:
		if not me.hitbox.live().is_empty(): me.had_active = true
		elif me.had_active and me.cf > me.whiff_end + 0.5:
			me.whiff_paid = true; me.whiff_extra = me.whiff_frames()
	# a hit dragged into a direction, or a jab that is held, turns into a smash
	if not me.cmd.down("attack"): me.let_go = true
	if me.cmd.aim.length() > 0.2 and me.cmd.peek("smash", 2):
		if n < 12 and me.move in ["jab1", "ftilt", "utilt", "dtilt"]: me.cmd.take("smash"); me._smash(me.cmd.aim); return
		if n < 6 and me.move == "nair": me.cmd.take("smash"); me._aerial(me.cmd.aim); return
	if me.mv.get("smash", false) and me.charge >= 0.0 and n >= int(me.mv.hold):
		# the wind-up: hold the button to charge. How far the stick is pushed is how far he goes
		var on: bool = me.cmd.down("attack") or (me.cmd.down("smash") and not me.cmd.rstick)      # the smash stick never charges, a smash button and A do
		var d := me.cmd.smash if me.cmd.smash.length() > 0.25 else me.cmd.stick
		var along := absf(d.x) if me.sdir.x != 0.0 else (d.y * me.sdir.y if me.sdir.y > 0.0 else d.length())
		if on: me.reach = move_toward(me.reach, me._rk(along), 0.09)
		if on and me.charge < 60.0:
			me.charge += 1.0; me.cf = float(me.mv.hold) - me.rate      # exactly on the held frame: past it he is already in the swing
			if int(me.charge) % 6 == 0: me.L.fx.sparkle(me.rig.pts.get(me.nm("RH"), Vector3(me.pos.x, me.pos.y + 1.2, 0)), Color("ffe066") if me.charge < 40 else Color("ff5030"))
			me.shake = 0.004 + me.charge * 0.0001; me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * me.DT)
			return
		me.charge = -maxf(me.charge, 0.001); me.cf = float(me.mv.hold); me.L.stop_sfx("smash_charge"); me.L.sfx("smash_go", me)
	if me.move == "sspec":
		me.L.mama_cry(me, n)
	if me.mv.has("splat") and me.move_connected and not me.did.has("splat"):      # what he hit them with goes everywhere
		me.did["splat"] = true; var sp: Vector3 = me.rig.pts[me.nm("RH")]; me.L.fx.burst(Vector2(sp.x, sp.y), Color(me.mv.splat), 30, 8.0); me.L.sfx("jk_slosh", me, 1.2)
	for s in me.mv.get("sfx", []):
		if me.move == "sspec" and me.did.has("yelling"): break      # her yell clip runs its own sound
		if n == int(s[0]) and int(me.cf - me.rate) < n: me.L.sfx(s[1], me)
	if me.mv.has("spark") and n == int(me.mv.spark) and int(me.cf - me.rate) < n:      # the clap: it goes off between his hands
		var sp: Vector3 = me.rig.pts.get(me.nm("RH"), me.rig.pts.PE)
		me.L.fx.star(Vector2(sp.x, sp.y), 0.45, Color("fff3a0")); me.L.fx.ring(Vector2(sp.x, sp.y), 0.55, Color.WHITE)
	for v in me.mv.get("vel", []):
		if n == int(v[0]) and int(me.cf - me.rate) < n:
			if v[1] != null: me.vel.x = float(v[1]) * me.face * me.spd()
			if v[2] != null: me.vel.y = float(v[2]); if me.vel.y > 0.0: me.ground = false; me.fast = false
	if me.mv.has("pat_charge"):
		var hc: int = int(me.mv.pat_charge)
		if me.pat_charge >= 0.99 and n == 1 and int(me.cf - me.rate) < 1:
			me.cf = float(hc + 1); n = hc + 1      # already fully charged: throw immediately!
		elif n == hc:
			var sx: float = me.cmd.stick.x
			if absf(sx) > 0.55:
				# pause & store energy, perform roll dodge (or air dodge if airborne)
				if me.ground: me._dodge_roll(int(signf(sx)))
				elif not me.used.has("dodge"): me._dir_dodge(2)
				else: me._air("fall")
				return
			if me.cmd.take("dodge"):
				if me.ground: me.act("guard"); me.ps = me.PS_WINDOW
				elif not me.used.has("dodge"): me._dir_dodge(2)
				else: me._air("fall")
				return
			if me.cmd.take("special") or me.cmd.take("attack"):
				me.cf = float(hc + 1); n = hc + 1      # press B/A again to release throw!
			else:
				var was_full: bool = me.pat_charge >= 0.99
				me.pat_charge = minf(1.0, me.pat_charge + 0.55 * me.DT)
				me.cf = float(hc) - me.rate
				me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 2.0 * me.DT) if me.ground else move_toward(me.vel.x, 0.0, 8.0 * me.DT)
				me.shake = 0.003 + me.pat_charge * 0.006
				var hp: Vector3 = me.rig.pts.get(me.nm("RH"), Vector3(me.pos.x, me.pos.y + 1.3, 0))
				if int(me.bt) % 3 == 0:
					me.L.fx.sparkle(hp, Color.from_hsv(fmod(me.bt * .047, 1.0), .8, 1.0) if me.who == "jeff" else (Color("ffd224") if me.pat_charge >= 0.99 else (Color("76a83a") if int(me.bt) % 6 == 0 else Color("6b4226"))))
				if not was_full and me.pat_charge >= 0.99:
					me.L.sfx("jeff_v_max" if me.who == "jeff" else "click", me, 1.1); me.L.fx.ring(Vector2(hp.x, hp.y), 1.3, Color("ffd224"))
				return
	if me.mv.has("lunge"):
		var g: Array = me.mv.lunge
		if n >= g[0] and n < g[1]: me.vel.x = me.face * float(g[2]) * lerpf(0.15, 1.75, me.reach) * (sign(me.sdir.x * me.face) if me.sdir.x != 0.0 else clampf(me.cmd.stick.x * me.face, -1.0, 1.0))
		elif n >= g[1]: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 1.5 * me.DT)
	elif me.ground and me.mv.get("smash", false):
		me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * 3.0 * me.DT)      # stay planted in place on smashes
	elif not flying and n > 2: me.vel.x = move_toward(me.vel.x, 0.0, me.ST.fric * (0.45 if me.move != "dashatk" else 0.12) * me.DT)
	if me.mv.has("inv") and n >= me.mv.inv[0] and n <= me.mv.inv[1]: me.inv = maxi(me.inv, 1)
	for q in me.mv.get("shots", []):
		if n == int(q) and int(me.cf - me.rate) < n: me.L.shoot(me, q)
	if me.mv.has("lace") and n >= int(me.mv.lace) and not me.did.has("laced"):
		me.did["laced"] = true; me.laced = 420.0; me.lace_cd = 1080.0; me.L.fx.ring(me.pos + Vector2(0, .25), 1.2, Color("7fe8ff")); me.L.say_at(me._mid() + Vector2(0, 1.4), "LACED UP!", Color("7fe8ff"))
	if me.mv.has("baby") and n == int(me.mv.baby) and int(me.cf - me.rate) < n: me.L.birth(me)
	if me.mv.has("cut_cord") and n == int(me.mv.cut_cord) and int(me.cf - me.rate) < n: me.L.cut_cord(me)
	if me.mv.has("call_baby") and n == int(me.mv.call_baby) and int(me.cf - me.rate) < n: me.L.call_baby(me)
	if me.mv.has("proj") and n == int(me.mv.proj[0]) and int(me.cf - me.rate) < n: me.L.fire_proj(me, str(me.mv.proj[1]))
	if me.mv.has("quake_at") and n == int(me.mv.quake_at) and int(me.cf - me.rate) < n: me.L.quake(me)
	if me.mv.has("butter_slam") and n == int(me.mv.butter_slam) and int(me.cf - me.rate) < n: me.L.butter_slam(me)
	if me.mv.has("spot_zone") and n == int(me.mv.spot_zone) and int(me.cf - me.rate) < n: me.L.zone("spot", me.pos.x + me.face * 1.6, me.pos.y, me)
	if me.mv.has("diva_flash") and n == int(me.mv.diva_flash) and int(me.cf - me.rate) < n: me.L.diva_flash(me)
	if me.mv.has("rainbow_beam") and n == int(me.mv.rainbow_beam) and int(me.cf - me.rate) < n: me.L.rainbow_beam(me)
	if me.mv.has("pat_geyser") and n == int(me.mv.pat_geyser) and int(me.cf - me.rate) < n:
		me.vel.x = me.cmd.stick.x * 6.5; me.L.pat_geyser(me)
	if me.mv.has("disco_jet"):
		var dj: Array = me.mv.disco_jet
		if n == int(dj[0]) and int(me.cf - me.rate) < n:
			me.vel.x = me.cmd.stick.x * 7.2; me.L.cam_kick(.22)
			me.L.fx.ring(me.pos + Vector2(0, .3), 1.8, Color("ff5fae"), true)
			me.L.fx.burst(me.pos + Vector2(0, .4), Color("ffd224"), 10, 6.8)
		if n >= int(dj[0]) and n <= int(dj[1]) and n % 2 == 0 and int(me.cf - me.rate) < n:
			var cols := [Color("ff5fae"), Color("39d0ff"), Color("ffe234"), Color("c78bff")]
			var dp: Vector3 = me.rig.pts.get("PE", Vector3(me.pos.x, me.pos.y + .7, 0))
			for _i in 2: me.L.fx.add(me.L.fx.G, dp + Vector3(randf_range(-.25, .25), -.15, randf_range(-.15, .15)), Vector3(randf_range(-2.2, 2.2), randf_range(-6.5, -2.5), 0), .34, .22, .20, cols[(n + _i) % cols.size()], 3, randf() * TAU, 1.5, -2.0)
	if me.mv.has("warp"):
		var wp: Array = me.mv.warp; var w0 := int(wp[0]); var w1 := int(wp[1]); var dist := float(wp[2])
		if n == w0 and int(me.cf - me.rate) < n:
			me.L.fx.ring(me._mid(), 1.6, Color("ff5fae")); me.L.fx.burst(me._mid(), Color("ff80c8"), 14, 7.5)
			var wd := me.cmd.stick
			if wd.length() < 0.25 or wd.y < -0.25: wd = Vector2(0.0, 1.0)
			else: wd = Vector2(wd.x, maxf(wd.y, 0.28)).normalized()
			var np: Vector2 = me.pos + wd * dist
			np.x = clampf(np.x, -11.5, 11.5)
			np.y = maxf(np.y, 0.25 if absf(np.x) < me.L.HALF else -3.2)
			me.pos = np; me.vel = Vector2.ZERO; me.ground = false; me.fast = false; me.hidden = true
		elif n >= w0 and n < w1:
			me.vel = Vector2.ZERO; me.hidden = true
		elif n == w1 and int(me.cf - me.rate) < n:
			me.hidden = false; me.vel = Vector2(me.cmd.stick.x * 3.5, 5.2)
			me.L.mama_warp_pop(me)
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
	if me.mv.has("eat"):      # a bite: 5% better, a quarter fatter. Held down, he takes the next one
		var e: Array = me.mv.eat
		if n == int(e[0]) and int(me.cf - me.rate) < n and me.gut_to < .999 and me.bites > 0:
			me.bites -= 1; me.pct = maxf(me.pct - 5.0, 0.0); me.gut_to = minf(me.gut_to + .25, 1.0)
			var mp: Vector3 = me.rig.pts.get("HD", Vector3(me.pos.x, me.pos.y + 1.5, 0.2))
			for _i in 9: me.L.fx.add(me.L.fx.H, mp + Vector3(me.face * .14, -.08, .15), Vector3(randf_range(-.8, .8) + me.face * .9, randf_range(.3, 1.5), randf_range(-.2, .5)), .45, .045, 0.0, [Color("73290e"), Color("d9a25a"), Color("a8431a")][_i % 3], 0, 0.0, .6, -7.5)
			for _i in 4: me.L.fx.rise_dot(me.pos + Vector2(randf_range(-.4, .4), randf_range(.4, 1.4)), Color("7dff8a"))
		if n == int(e[2]) and int(me.cf - me.rate) < n and me.cmd.down("special") and me.gut_to < .999 and me.bites > 0: me.cf = float(e[1])
	if me.mv.has("runs"):      # everything he ate, straight down: it carries him up and takes half of a full belly with it. The fatter, the more, the longer and the higher
		var cj: Array = me.mv.runs
		if n == int(cj[0]) and int(me.cf - me.rate) < n:
			me.vel.x = me.cmd.stick.x * 6.5; me.L.cam_kick(.22 + .2 * me.gut); me.did["load"] = me.gut; me.vel.y *= lerpf(LIFT.x, LIFT.y, me.gut)
			me.gut_to = maxf(me.gut_to - .5, 0.0)
			me.L.fx.ring(me.pos + Vector2(0, .25), 1.6, Color("7a4a20"), true)
		var ld: float = me.did.get("load", 0.0)
		if n >= int(cj[0]) and n <= int(lerpf(cj[1], cj[2], ld)): me.L.puke.runs(me, int(lerpf(3.0, 22.0, ld)), ld)
	if me.mv.has("toast_eject"):
		var te: Array = me.mv.toast_eject
		if n == int(te[0]) and int(me.cf - me.rate) < n:
			me.vel.x = me.cmd.stick.x * 7.0; me.L.cam_kick(.24)
			me.L.fx.ring(me.pos + Vector2(0, .25), 1.9, Color("ff7a18"), true)
			me.L.fx.ring(me.pos + Vector2(0, .35), 1.2, Color("ffe234"), true)
			me.L.fx.burst(me.pos + Vector2(0, .35), Color("ff8c28"), 12, 7.2)
		if n >= int(te[0]) and n <= int(te[1]) and n % 2 == 0 and int(me.cf - me.rate) < n:
			var tp: Vector3 = me.rig.pts.get("PE", Vector3(me.pos.x, me.pos.y + .5, 0)) + Vector3(0, -.18, 0)
			for _i in 3:
				var tc := Color("ff6a14") if _i == 0 else (Color("ffe234") if _i == 1 else Color("e89238"))
				me.L.fx.add(me.L.fx.G, tp + Vector3(randf_range(-.22, .22), 0, randf_range(-.10, .10)), Vector3(randf_range(-2.0, 2.0), randf_range(-8.5, -4.2), randf_range(-.3, .3)), .28, .18, .22, tc, 0, 0.0, 1.1, -5.0)
			me.L.fx.smoke(Vector2(tp.x, tp.y), .22)
	if flying and not (me.move in ["rise", "rocket", "sspec"] and n < 30): me._drift(0.85)
	# slap after slap for as long as the button keeps being pressed: a press any time during one brings the next
	if me.mv.has("chain"):
		if me.cmd.take("attack"): me.did["mash"] = true
		if n >= int(me.mv.chain[1]) and me.did.has("mash"): me.attack(me.mv.chain[0]); return
	# a quick starter: holding or tapping attack again carries it straight into the next move (rapid jab)
	if me.mv.has("rapid") and n >= int(me.mv.rapid[1]) and (me.cmd.down("attack") or me.cmd.take("attack")):
		me.attack(str(me.mv.rapid[0])); return
	# a flurry: loops its frames while attack is held or tapped, each time round the hits can land again;
	# let go for flurry_gap frames and the finisher comes out (mid-loop if the loop has a "finish")
	if me.mv.has("flurry"):
		if not me.did.has("mash"): me.did["mash"] = me.f      # just came out: it may run one loop before stopping
		if me.cmd.down("attack") or me.cmd.take("attack"): me.did["mash"] = me.f
		var idle_f: float = me.f - float(me.did.mash)
		var fg: float = float(me.mv.get("flurry_gap", 4))
		if n >= int(me.mv.flurry[1]):
			if idle_f <= fg:
				me.cf = float(me.mv.flurry[0]); me.did = {"mash": me.did.mash}; me.sweep = {}; return      # start the loop over: its hits and hitlag play again
			elif me.mv.has("finish"): me.attack(str(me.mv.finish)); return
		elif me.mv.has("finish") and idle_f > fg: me.attack(str(me.mv.finish)); return
	var s := me.cmd.stick
	if me.move in ["jab1", "jab2"] and n >= 7:      # jab cancel: shield, duck or turn before the last hit (Melee)
		if me.cmd.down("dodge") or me.cmd.peek("dodge", 8):      # holding shield (or pressing it early) cancels the moment the hitbox is off
			me.cmd.buf["dodge"] = 99; me.act("guard"); me.ps = me.PS_WINDOW; return
		if s.y < -0.62 and absf(s.x) < 0.6: me.act("crouch"); return
		if s.x * me.face < -0.6: me.face = -me.face; me.act("idle"); return
	if me.move == "dashatk" and n <= 5 and me.cmd.take("grab"):      # boost grab: the grab takes the lunge with it
		var v: float = me.vel.x; me.grab(); me.dashgrab = true; me.vel.x = v; return
	# jab string
	if me.move == "jab1" and n >= 8 and me.cmd.take("attack"): me.attack("jab2"); return
	if me.move == "jab2" and n >= 9 and me.C.has("jab3") and me.cmd.take("attack"): me.attack("jab3"); return
	# jab3 IASA: barely any delay after the 3rd hit before you can act or move again ("iasa": 0 = none, stays committed to the end)
	var ji: int = int(me.mv.get("iasa", 14 if me.who == "hero" else 16))
	if me.ground and me.move == "jab3" and ji > 0 and n >= ji:
		if me._ground_actions(): return
		if absf(s.x) > 0.15 or (s.y < -0.55 and absf(s.x) < 0.6):
			me.act("idle"); me._steer(); return
	# smash IASA: return control right after the active swing instead of waiting through endlag
	if me.ground and me.mv.get("smash", false) and me.charge < 0.0:
		var iasa: int = int(me.mv.get("iasa", maxi(20, int(me.frames.get_animation(me.move).length * 60.0) - 24)))
		if me.whiff_paid: iasa += me.whiff_extra      # a whiffed smash stays committed for its extra recovery
		if n >= iasa and me.whiff_lag == 0:
			me.whiff_extra = 0      # the extra whiff recovery was served through the extended IASA, not twice at the end
			if me._ground_actions(): return
			if absf(s.x) > 0.15 or (s.y < -0.55 and absf(s.x) < 0.6):
				me.act("idle"); me._steer(); return
	if me.move == "sspec" and me.did.has("yelling"):
		if n >= int(me.mv.get("yell", 28)): me.move_over = true      # yell clip ran its course
	elif me.move == "sspec" and me.did.get("ss_wait", false) and me.mv.has("max") and n >= int(me.mv.max) - int(me.mv.get("yell", 28)):
		me.move_over = true      # hard cap: wait + yell never runs past the move's max frames (175), hit or miss
	elif me.move == "sspec" and me.did.get("ss_wait", false):
		me.move_over = false      # the clip's own end marker (frames track) must not release her while she still waits on the cone
	elif me.mv.has("end") and n >= int(me.mv.end): me.move_over = true      # shorter follow-through than the full clip (Melee-parity lockouts)
	if me.move_over:
		if me.whiff_paid and me.whiff_extra > 0 and me.whiff_lag == 0:
			me.whiff_lag = me.whiff_extra; me.whiff_extra = 0
		if me.whiff_lag > 0:
			me.whiff_lag -= 1
			return      # hold the recovery pose for the extra whiff frames
		if me.mv.get("helpless", false): me.helpless = true
		if not me.ground and me.aerial_follow and not me.move_connected: me.helpless = true      # the follow-up missed: helpless special-fall
		if me.ground:
			var jabbed: bool = me.move == "cjab"
			me.act("crouch" if me.move in ["dtilt", "cjab"] and me.cmd.stick.y < -0.6 else "idle")
			if jabbed and me.st == "crouch": me.cf = 6.0      # already down: not up and into the duck again
		elif me.mv.has("glide"): me._start_glide(me.mv.glide if me.mv.glide is Dictionary else {})
		else: me._air("fall")
