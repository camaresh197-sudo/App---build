extends RefCounted
# OUT 0 fight cam [pics]: Cam (5'7" balanced brawler) spawns with a portrait, weight 100, and every move a fighter needs:
# neutral B spits a bouncing hairball, side B dashes as a clothesline, up B springs up and turns helpless after, down B slams a quake.
# With a display (pics) it also writes cam_*.jpg shots for review.
const DT := 1.0 / 60.0
const ATTACKS := "res://scripts/fight/attacks/cam/"
static func _clean(L) -> void:
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets = []; L._clear_beams(); L.puke.clear(); L.clear_item(); L.clear_baby()
static func _still(L) -> void:
	for b in L.fighters:
		b.cmd.stick = Vector2.ZERO; b.cmd.smash = Vector2.ZERO; b.cmd.aim = Vector2.ZERO; b.cmd.buf = {}; b.cmd.held = {}
static func run(q, L, pics: bool) -> void:
	q._au_seat(L, [{"who": "cam", "dev": -1, "team": 0, "seat": 0, "skin": 0}])
	var c = L.hero; var j = L.jake; L.brain.off = true; _still(L)
	q._go(L, 30)
	# roster, portrait, height, weight
	var rost = preload("res://scripts/fight/roster.gd")
	var h_portrait := ResourceLoader.exists("res://art/fight/portraits/cam.png")
	var pimg: Texture2D = load("res://art/fight/portraits/cam.png") if h_portrait else null
	q.ck("cam is on the roster with his portrait", rost.LIST.has("cam") and h_portrait and pimg != null and pimg.get_size() == Vector2(320, 320), str(pimg.get_size()) if pimg else "none")
	q.ck("cam is 5'7\" (1.70 m) and balanced weight 100", is_equal_approx(c.body_h(), 1.70) and is_equal_approx(c.weight(), 100.0) and is_equal_approx(rost.of("cam").scale, 0.924), "h=%.2f weight=%.0f scale=%.3f" % [c.body_h(), c.weight(), rost.of("cam").scale])
	q.ck("cam rig is the cam.glb duo rig and the cat rides along", c.rig.who == "cam" and c.rig.MODEL == "res://art/cam.glb" and c.rig.pts.has("CT") and c.rig.pts.has("HD"), str(c.rig.pts.keys()))
	# full move set: normals, smashes, aerials, grabs/throws, four specials; every damaging one has attack data
	var need := ["jab1", "jab2", "jab3", "ftilt", "utilt", "dtilt", "dashatk", "fsmash", "usmash", "dsmash", "nair", "fair", "bair", "uair", "dair",
		"neutral", "sspec", "rise", "dspec", "grab", "hold", "pummel", "throwb", "throwf", "throwu", "throwd", "airthrowb", "airthrowf", "airthrowu", "airthrowd"]
	var missing := []
	for k in need:
		if not c.C.has(k): missing.append(k); continue
		if k == "neutral":
			if not c.C[k].has("proj") or c.C[k].proj[1] != "cam_hairball": missing.append("neutral(proj)")
		elif k in ["grab", "hold"]:
			pass
		elif k in ["pummel", "throwb", "throwf", "throwu", "throwd", "airthrowb", "airthrowf", "airthrowu", "airthrowd"]:
			if not ResourceLoader.exists(ATTACKS + k + ".tres"): missing.append(k + ".tres")
		elif c.C[k].get("hit", []).size() == 0: missing.append(k + "(hit)")
	q.ck("cam has every move a fighter needs, all as attacks", missing.is_empty(), str(missing))
	# the four specials work for real, against Jake in the ring
	_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-4.0, 0.0); j.pos = Vector2(6.2, 0.0); j.act("idle"); j.ground = true; q._go(L, 2)
	c.attack("neutral"); q._go(L, 13)
	var nb: int = L.bullets.size(); var kind := ""
	if nb > 0: kind = str(L.bullets[-1].get("by", null) == c) + " " + str(L.bullets[-1].get("bounces", -1))
	var b0: int = int(L.bullets[-1].get("bounces", -1)) if nb > 0 else -1
	var bounced := false; var bx := 0.0
	for i in 90:
		q._go(L, 1)
		if L.bullets.size() > 0 and int(L.bullets[-1].get("bounces", -1)) != b0: bounced = true; bx = (L.bullets[-1].p as Vector2).x; break
	_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-4.0, 0.0); j.pos = Vector2(0.5, 0.0); j.act("idle"); q._go(L, 2)
	c.attack("neutral"); q._go(L, 50)
	q.ck("neutral B: the cat's hairball fires, bounces once and hurts", nb > 0 and bounced and j.pct > 0.0, "bullets=%d kind=%s bounced=%s at x=%.2f jake=%.0f" % [nb, kind, bounced, bx, j.pct])

	_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-3.0, 0.0); j.pos = Vector2(-0.4, 0.0); j.act("idle"); q._go(L, 2)
	var cx0: float = c.pos.x
	c.attack("sspec"); q._go(L, 18)
	q.ck("side B: Alley Rush dashes forward and hits", c.pos.x > cx0 + 1.0 and j.pct > 0.0, "dx=%.2f jake=%.0f" % [c.pos.x - cx0, j.pct])

	_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-3.0, 0.0); j.pos = Vector2(7.0, 0.0); j.act("idle"); q._go(L, 2)
	c.attack("rise"); q._go(L, 8)
	var vy: float = c.vel.y; var py: float = c.pos.y
	var saw_help := false
	for i in 80:
		q._go(L, 1)
		if c.st == "air" and c.helpless: saw_help = true
	q.ck("up B: Cat Hop launches skyward and goes helpless after", vy > 15.0 and py > 0.5 and saw_help, "vy=%.1f y=%.2f helpless=%s st=%s" % [vy, py, saw_help, c.st])

	_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-1.0, 0.0); j.pos = Vector2(0.7, 0.0); j.act("idle"); q._go(L, 2)
	c.attack("dspec"); q._go(L, 28)
	q.ck("down B: Kitty Quake slams the floor and hurts nearby foes", j.pct > 0.0 and c.st != "attack", "jake=%.0f cam=%s y=%.2f" % [j.pct, c.st, c.pos.y])

	if pics and DisplayServer.get_name() != "headless":
		L.set_viewports_frozen(false); L.camera.track(1.0, true)
		var shots := [["cam_idle", "", 24], ["cam_walk", "walk", 10], ["cam_run", "run", 15],
			["cam_jab1", "jab1", 5], ["cam_jab2", "jab2", 5], ["cam_jab3", "jab3", 9], ["cam_ftilt", "ftilt", 9], ["cam_utilt", "utilt", 6], ["cam_dtilt", "dtilt", 8], ["cam_dashatk", "dashatk", 9],
			["cam_fsmash", "fsmash", 18], ["cam_usmash", "usmash", 15], ["cam_dsmash", "dsmash", 16],
			["cam_nair", "nair", 9], ["cam_fair", "fair", 13], ["cam_bair", "bair", 9], ["cam_uair", "uair", 7], ["cam_dair", "dair", 14],
			["cam_neutral", "neutral", 17], ["cam_sspec", "sspec", 10], ["cam_rise", "rise", 12], ["cam_dspec", "dspec", 15]]
		for s in shots:
			_clean(L); q._au_reset(L, c, j); _still(L); c.pos = Vector2(-1.8, 0.0); j.pos = Vector2(3.6, 0.0); j.act("idle"); q._go(L, 4)
			if s[0] == "cam_rise": c.pos = Vector2(-1.8, 1.2); c.ground = false
			if s[0] in ["cam_nair", "cam_fair", "cam_bair", "cam_uair", "cam_dair"]: c.pos = Vector2(-1.8, 1.6); c.ground = false; c.act("air", "fall"); q._go(L, 1)
			if s[0] in ["cam_walk", "cam_run"]:      # his own baked walk / run, posed at the clip frame s[2]
				c.act(s[1]); c.cf = float(s[2]); c.vel.x = c.face * (1.9 if s[1] == "walk" else 12.4)
				for i in 16: c.draw_pose(q.DT); L._dress(q.DT)
				L.camera.track(1.0, true)
			else:
				if s[1] != "": c.attack(s[1])
				q._go(L, int(s[2])); L.camera.track(1.0, true); q._go(L, 1)
			print("SHOT ", s[0], " st=", c.st, " move=", c.move, " cf=", c.cf, " pos=", c.pos, " j=", j.pos)
			await q.shot(s[0])
			q._go(L, 2)
		q._go(L, 60)
