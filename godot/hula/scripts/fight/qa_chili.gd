extends RefCounted
# OUT 0 fight chili [pics]: Jake's chili dogs. Neutral special: 5% better and a quarter fatter a bite, four bites, one back every 20 s; fat = slower, lower jumps; his up special takes half of a full belly off
const DT := 1.0 / 60.0
const WAS_UP := 6.59      # metres, before it depended on his weight
static func _put(L, j, g: float) -> void:
	L.puke.clear(); L.brain.off = true
	for b in L.fighters: b.cmd.buf = {}; b.cmd.held = {}; b.cmd.stick = Vector2.ZERO; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.lag = 0; b.used = {}; b.helpless = false; b.plat = 0; b.ground = true; b.rate = 1.0; b.act("idle")
	L.hero.pos = Vector2(-7, 0); j.pos = Vector2(0, 0); j.face = -1; j.gut = g; j.gut_to = g; j.jumps = 1; j.bites = 4; j.bite_t = 0.0; j.laced = 0.0; j.lace_cd = 0.0
static func _until(q, L, j, st: String, n := 200) -> int:
	for i in n:
		q._go(L, 1)
		if j.st == st: return i + 1
	return n
static func run(q, L, pics: bool) -> void:
	var t0 := Time.get_ticks_msec(); var r = load("res://scripts/fight/rig_jake.gd").new(); L.add_child(r); r.build(L); print("Jake's body takes %d ms to build" % (Time.get_ticks_msec() - t0)); r.free(); t0 = Time.get_ticks_msec(); r = load("res://scripts/fight/rig_jake.gd").new(); L.add_child(r); r.build(L); print("...and %d ms the next time" % (Time.get_ticks_msec() - t0)); r.free()
	L.cut.done_now(); q._go(L, 150); var j = L.jake; var h = L.hero
	_put(L, j, 0.0); j.pct = 50.0; j.cmd.press("special"); q._go(L, 6); j.cmd.held = {}; var dog: bool = float(j.rig.hide_bones.get("prop_chili_dog", 0.0)) > .5; var mv: String = j.move; var took := 7; q._go(L, 10); var early: float = j.gut; took += 10
	while j.st == "attack" and took < 300: q._go(L, 1); took += 1
	q._go(L, 60); q.ck("he fattens gradually", early < .05 and is_equal_approx(j.gut, .25), "%.2f just after the start, %.2f at the end" % [early, j.gut])
	q.ck("X: one chili dog heals 5% and puts a quarter on him", mv == "neutral" and dog and is_equal_approx(j.pct, 45.0) and is_equal_approx(j.gut, .25) and j.bites == 3 and took > 90, "%s dog %s pct %.1f fat %.2f bites %d, %d frames" % [mv, dog, j.pct, j.gut, j.bites, took])
	q.ck("...and he is free again", j.st == "idle", j.st)
	_put(L, j, 0.0); j.pct = 80.0; j.cmd.press("special"); j.cmd.held["special"] = true; q._go(L, 720); var full := [j.pct, j.gut, j.st]
	q.ck("X held: four bites and he is full", is_equal_approx(j.pct, 60.0) and j.gut == 1.0 and j.bites == 0, str(full)); j.cmd.held = {}; q._go(L, 90)
	_put(L, j, 1.0); j.pct = 30.0; j.cmd.press("special"); q._go(L, 60); q.ck("X when he is full: a burp, nothing healed", j.pct == 30.0 and j.gut == 1.0, "%s %.0f" % [j.st, j.pct])
	_put(L, j, 0.0); j.pct = 50.0; j.bites = 0; j.cmd.press("special"); q._go(L, 5); q.ck("no bites left: nothing to eat", j.st != "attack" and j.pct == 50.0, j.st); j.cmd.held = {}
	_put(L, j, 0.0); j.bites = 1; q._go(L, 1195); var b1: int = j.bites; q._go(L, 10); var b2: int = j.bites; q._go(L, 2400); q.ck("one bite back every 20 seconds, never more than four", b1 == 1 and b2 == 2 and j.bites == 4, "%d %d %d" % [b1, b2, j.bites])
	# the guns: side B, flicked or held, both when he is powered up
	for w in [["flick", 0, 0.0, "gun"], ["flick, powered", 0, 300.0, "guns2"], ["held", 40, 0.0, "gun"]]:
		_put(L, j, 0.0); j.powered = w[2]; j.cmd.stick = Vector2(-1, 0); j.cmd.snap = w[1]; j.cmd.press("special"); q._go(L, 2); q.ck("side B, %s: %s" % [w[0], w[3]], j.move == w[3], j.move); j.powered = 0.0; q._go(L, 80)
	var kb := []
	for g in [0.0, .5, 1.0]: _put(L, j, g); j.pct = 80.0; j.hurt(q._atk(12.0, 45.0, 30.0, 90.0), 1, null, ""); kb.append(j.push.length() + j.vel.length()); q._go(L, 120)
	q.ck("the fatter, the less he flies", kb[0] > kb[1] and kb[1] > kb[2], "%s weight now %.0f" % [kb, j.weight()]); j.pct = 0.0
	# the numbers at 0, 50 and 100%
	var rows := []
	for g in [0.0, .5, 1.0]:
		_put(L, j, g); j.pos.x = 6.0
		for i in 60:
			j.cmd.stick = Vector2(-1, 0); if i == 0: j.cmd.dash = 0
			q._go(L, 1)
		var sp: float = absf(j.vel.x); _put(L, j, g); j.cmd.press("jump"); j.cmd.held["jump"] = true; var top := 0.0
		for i in 60: q._go(L, 1); top = maxf(top, j.pos.y)
		_put(L, j, g); j.attack("ftilt"); var fr := _until(q, L, j, "idle"); _put(L, j, g); j.pos = Vector2(0, 0); j.cmd.stick = Vector2(0, 1); j.cmd.press("special"); var up := 0.0
		for i in 60: q._go(L, 1); up = maxf(up, j.pos.y)
		rows.append([sp, top, fr, up]); print("fat %.0f%%: runs %.1f m/s, jumps %.2f m, forward tilt %d frames, up special %.1f m" % [g * 100, sp, top, fr, up])
	q.ck("fatter = slower, lower, longer moves", rows[0][0] > rows[1][0] and rows[1][0] > rows[2][0] and rows[0][1] > rows[1][1] and rows[1][1] > rows[2][1] and rows[0][2] < rows[1][2] and rows[1][2] < rows[2][2], str(rows))
	q.ck("the fatter, the higher his up special: a little lower slim, a fifth higher full", absf(rows[0][3] / WAS_UP - .92) < .03 and absf(rows[2][3] / WAS_UP - 1.2) < .03 and rows[1][3] > rows[0][3], "%.2f %.2f %.2f of what it was" % [rows[0][3] / WAS_UP, rows[1][3] / WAS_UP, rows[2][3] / WAS_UP])
	var wet := []
	for g in [0.0, .5, 1.0]:
		_put(L, j, g); j.attack("rise"); var most := 0
		for i in 45: q._go(L, 1); most = maxi(most, L.puke.drops.size())
		wet.append(most); _until(q, L, j, "idle")
	q.ck("...and the more comes out", wet[0] > 10 and wet[1] > wet[0] * 2 and wet[2] > wet[1] * 1.4, str(wet))
	var seen := []
	_put(L, j, 1.0)
	for i in 2:
		j.cmd.stick = Vector2(0, 1); j.cmd.press("special"); q._go(L, 12)
		if i == 0: q.ck("the up special is brown and wet", L.puke.drops.size() > 60 and L.puke.drops.all(func(d): return d[7]), str(L.puke.drops.size()))
		j.cmd.stick = Vector2.ZERO; _until(q, L, j, "idle"); q._go(L, 10); seen.append(j.gut)
	q.ck("two up specials: 100% fat back to 0", is_equal_approx(seen[0], .5) and seen[1] == 0.0, str(seen))
	_put(L, j, .6); h.pos = Vector2(.1, 0); h.pct = 0.0; j.pos = Vector2(0, 2.6); j.ground = false; j.attack("rise"); q._go(L, 40); q.ck("it hits who is under him", h.pct >= 5.0, "%.0f%%" % h.pct); h.pct = 0.0
	# down special: tying his shoes
	var run_at := func() -> float:
		j.pos = Vector2(6.0, 0); j.face = -1; j.st = "idle"; j.move = ""; j.vel = Vector2.ZERO
		for i in 60:
			j.cmd.stick = Vector2(-1, 0); if i == 0: j.cmd.dash = 0
			q._go(L, 1)
		var v: float = absf(j.vel.x); j.cmd.stick = Vector2.ZERO; q._go(L, 30); return v
	_put(L, j, 0.0); var plain: float = run_at.call(); _put(L, j, 0.0); j.face = 1; j.cmd.stick = Vector2(0, -1); j.cmd.press("special"); q._go(L, 2); j.cmd.stick = Vector2.ZERO; var tying: String = j.move
	var worst := 0.0; var off := 0.0; var sk: Skeleton3D = j.rig.sk
	var at := func(n: String) -> Vector3: return (sk.global_transform * sk.get_bone_global_pose(j.rig.ix[n])).origin
	q._go(L, 10)
	for k in 64:      # every frame of the tying
		q._go(L, 1); j.draw_pose(.016, 0.0); var shoe: Vector3 = sk.global_transform * (j.rig.knot(j.rig._front()) as Vector3)
		if j.move == "lace" and j.cf >= 14.0:
			var ends: Array = j.rig.lace_bits.filter(func(m): return m.visible).map(func(m): return [m.global_transform * Vector3(0, -.5, 0), m.global_transform * Vector3(0, .5, 0)])
			for h_ in ["l", "r"]:
				var f: Vector3 = sk.global_transform * (j.rig.fist(h_) as Vector3); worst = maxf(worst, f.distance_to(shoe))
				var near := 9.0
				for e in ends: near = minf(near, minf(f.distance_to(e[0]), f.distance_to(e[1])))
				off = maxf(off, near)
	q.ck("...with a lace in each hand all the way through", off < .02 and worst < .42, "%.3f m from the string at worst, hands %.2f m from the knot at most" % [off, worst])
	q._go(L, 14); var on: bool = j.laced > 0.0 and j.lace_cd > 980.0; var quick: float = run_at.call()
	q.ck("down special: he ties his shoes and runs 30% faster", tying == "lace" and on and absf(quick / plain - 1.3) < .03, "%s, %.1f then %.1f m/s" % [tying, plain, quick])
	q._go(L, 420); q.ck("...for 7 seconds", j.laced == 0.0 and absf(float(run_at.call()) / plain - 1.0) < .03, "%.0f left" % j.laced)
	j.pos = Vector2(0, 0); j.cmd.stick = Vector2(0, -1); j.cmd.press("special"); q._go(L, 3); j.cmd.stick = Vector2.ZERO; var no: bool = j.move != "lace"
	q._go(L, 1080); j.st = "idle"; j.cmd.stick = Vector2(0, -1); j.cmd.press("special"); q._go(L, 2); j.cmd.stick = Vector2.ZERO
	q.ck("...and not again for 18 seconds", no and j.move == "lace", "refused %s, later %s" % [no, j.move])
	_put(L, j, 0.0); j.cmd.stick = Vector2(0, -1); j.cmd.press("special"); q._go(L, 10); j.cmd.stick = Vector2.ZERO; j.hurt(q._atk(8.0, 30.0, 20.0, 60.0), 1, null, ""); q._go(L, 90)
	q.ck("knocked out of tying them: nothing gained, no wait", j.laced == 0.0 and j.lace_cd == 0.0, "%.0f %.0f" % [j.laced, j.lace_cd])
	_put(L, j, .5); L.puke.clear(); q._go(L, 2)
	if not pics: return
	var cam := Camera3D.new(); cam.fov = 26.0; L.arena.cam.get_parent().add_child(cam); L.vp.size = Vector2i(720, 720)
	if OS.has_environment("CLIP"): await clip(q, L, j, cam); return
	var only := OS.get_environment("ONLY")      # ONLY=up: just the pictures whose name starts with that
	for z in [["slim", 0.0, "idle", 20], ["half", .5, "idle", 20], ["full", 1.0, "idle", 20], ["eat1", .3, "neutral", 9], ["eat2", .3, "neutral", 16], ["eat3", .3, "neutral", 26], ["run", 1.0, "run", 6], ["run2", 1.0, "run", 14], ["walk", 1.0, "walk", 30], ["crouch", 1.0, "crouch", 14], ["jab", 1.0, "jab1", 5], ["smash", 1.0, "fsmash", 18], ["up0", 0.0, "rise", 16], ["up5", .5, "rise", 16], ["up10", 1.0, "rise", 16]]:
		if not String(z[0]).begins_with(only): continue
		_put(L, j, z[1]); h.pos.x = -30.0; j.rig.gut = z[1]; j.face = 1; q._go(L, 30)
		if z[2] in ["neutral", "rise", "jab1", "fsmash"]:
			j.attack(z[2]); q._go(L, z[3])
		elif z[2] != "idle":
			j.st = "scene"; j.play(z[2])
			for i in 6: j.cf = z[3]; j.bt = 99.0; j.draw_pose(DT)
		var c := Vector3(j.global_position.x, j.pos.y + (1.0 if not z[0].begins_with("up") else .4), 0); var d := 6.0 if not z[0].begins_with("up") else 10.0
		for v in [["a", Vector3(.0, .1, 1)], ["b", Vector3(.75, .12, .66)]]:
			cam.look_at_from_position(c + v[1] * d, c, Vector3.UP); cam.current = true; L.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
			await q.m.get_tree().process_frame; await RenderingServer.frame_post_draw; L.vp.get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [q.out, z[0], v[0]], .93)
# the same with CLIP=1: he eats himself full, tries to run and jump, and gets rid of it, as pictures
static func clip(q, L, j, cam) -> void:
	_put(L, j, 0.0); L.hero.pos.x = 30.0; j.rig.gut = 0.0; j.face = 1; j.pct = 60.0; var k := 0
	for i in 620:
		j.cmd.stick = Vector2.ZERO; j.cmd.held = {}
		if i == 5: j.cmd.press("special")
		if i < 340: j.cmd.held["special"] = true
		elif i >= 410 and i < 450: 
			j.cmd.stick = Vector2(1, 0)
			if i == 410: j.cmd.dash = 0
		elif i == 470: j.cmd.press("jump")
		elif i == 525 or i == 600: j.cmd.stick = Vector2(0, 1); j.cmd.press("special")
		q._go(L, 1)
		if i % 2 or (i > 110 and i < 290): continue      # the middle of the meal is left out
		cam.fov = 34.0; cam.look_at_from_position(Vector3(j.pos.x + 2.6, 2.0 + j.pos.y * .7, 9.0), Vector3(j.pos.x, 1.2 + j.pos.y * .7, 0), Vector3.UP); cam.current = true; L.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		await q.m.get_tree().process_frame; await RenderingServer.frame_post_draw; L.vp.get_texture().get_image().save_jpg("%s/clip_%03d.jpg" % [q.out, k], .9); k += 1
