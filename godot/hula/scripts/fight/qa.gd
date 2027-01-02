extends RefCounted
# Tests of the platform fight, run through shotter.gd: OUT 0 fight <mode> ...
#   cut "0.5,3.2"            the intro at these seconds           cutvid [LEN]           every intro frame at 30 fps (for a video)           bots SEED SECS EVERY    computer against computer, a picture every so many frames
#   pose hero|jake           the arena with both standing         ui                      the controls screens
#   play                     scripted pad presses, checks what they do
#   party [pics]            the lobby, four controllers, free-for-all, teams, everybody against Jake
#   portraits               render every roster fighter's select-screen portrait to art/fight/portraits/KEY.png (needs a display)
#   cam [pics]              Cam (5'7", weight 100): portrait, full move set and his four specials in the ring
#   sim N                    N quick fights without pictures: who wins, how long, what was used
#   autori                   AUTORI SMASH seated as hero: his move sfx, taunt, hurt/ko, power, win/lose stings (shots for a video)
#   gait [pics]              WHO=autori walks and runs beside the hero: same speed, same step, same joint angles
#   strut [pics] / strutbake Jeff's own walk: foot slide and pictures / write art/jeff_strut.res, the same walk for the shows
const DT := 1.0 / 60.0
const Roster_ = preload("res://scripts/fight/roster.gd")
var m
var out := ""
var _au_clocks: Array = []
var _au_n := 0
func shot(n: String) -> void:
	m.queue_redraw(); await m.get_tree().process_frame; await RenderingServer.frame_post_draw; m.get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [out, n], .93)
func run(a: Array, main) -> void:
	m = main; out = a[0]; var mode: String = a[3]; Lobby_.quick = not mode in ["party", "brawl", "cost", "crowd", "portraits", "mamababy", "cannon", "identity", "tier", "reach", "shipview"]; DirAccess.make_dir_recursive_absolute(out); DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); m.set_process(false); AudioServer.set_bus_mute(0, true)
	if mode == "ui": await _ui(); return
	if mode == "sim": await _sim(int(a[4])); return
	if mode == "tier": _tier(int(a[4]), int(a[5]), int(a[6])); return
	if mode == "reach": _reach(); return
	if mode == "party": await _party(a.size() > 4); return
	if mode == "portraits": await _portraits(a); return
	if mode == "crowd": await _crowd(); return
	if mode == "cost": _cost(); return
	if mode == "brawl": _brawl(int(a[4])); return
	if mode == "shipview": await _shipview(); return
	m.start_run("a2_4b", 0); var L = m.boss; await m.get_tree().process_frame
	print("fight: ", L.qa_info(), " meshes ok, build ms ", Time.get_ticks_msec())
	match mode:
		"cut":
			for ts in (a[4] as String).split(","):
				while L.cut.on and L.cut.t < float(ts): L.tick(1.0 / 30.0)
				L.camera.track(1.0, true) if a.size() > 5 else null
				await shot("c%05.2f" % float(ts))
		"cutvid":      # the whole intro at 30 fps: f00000.jpg, f00001.jpg ... (encode with ffmpeg)
			L.set_meta("scale", 1.0); var nv := 0; var lim: float = float(a[4]) if a.size() > 4 else L.cut.LEN + 0.4
			while L.cut.on and L.cut.t < lim:
				L.tick(1.0 / 30.0)
				if not L.cut.on: break
				await shot("f%05d" % nv); nv += 1
			print("cutvid frames ", nv, " cut t ", L.cut.t)
		"clip":      # from to : every 1/30 s
			var n := 0; var bots: bool = a.size() > 6 and int(a[6]) > 0; L.set_meta("scale", 1.0); var step: int = int(a[7]) if a.size() > 7 else 2
			if bots: L.cut.done_now(); _bot(L, int(a[6]))
			while L.clock < float(a[4]): L.tick(DT)
			while L.clock < float(a[5]) and not L.finished: _go(L, step); await shot("f%05d" % n); n += 1
		"bots":
			L.cut.done_now(); _bot(L, int(a[4])); seed(int(a[4])); var n := 0; var t0 := Time.get_ticks_msec()
			while L.clock < float(a[5]) and not L.finished:
				L.tick(DT); n += 1
				if n % int(a[6]) == 0: await shot("b%05d" % n); print("%05d %s" % [n, L.qa_info()])
			print("ms ", Time.get_ticks_msec() - t0)
		"play": await _play(L)
		"mamababy": await _mamababy(L)
		"cannon": await _cannon(L)
		"spec": await _spec(L)
		"autori": await _autori(L)
		"mamass": await _mamass(L)
		"jeffb": await _jeffb(L)
		"jakejab": await _jakejab(L)
		"vaq": await _vaq(L, int(a[4]) if a.size() > 4 else 0)
		"gait": await preload("res://scripts/fight/qa_gait.gd").run(self, L, a.size() > 4)
		"strut": await preload("res://scripts/fight/qa_gait.gd").solo(self, L, a.size() > 4)
		"kopct": preload("res://scripts/fight/qa_ko.gd").run(self, L)
		"nonsmash": preload("res://scripts/fight/qa_ko.gd").nonsmash(self, L)
		"chili": await preload("res://scripts/fight/qa_chili.gd").run(self, L, a.size() > 4)
		"cam": await preload("res://scripts/fight/qa_cam.gd").run(self, L, a.size() > 4)
		"identity": await _identity(L)
		"strutbake": preload("res://scripts/fight/qa_gait.gd").bake(L)
		"probe": _probe(L, true)
		"edge": await _edge(L)
		"perf": await _perf(L)
		"ends": await _ends(L)
		"set": await _staged(L)
		"grabs": await _grabs(L)
		"fit": _fit(L)
		"hands": _hands(L)
		"airhands": L.cut.done_now(); _go(L, 150); _air_hands(L)
		"tech": _tech(L)
		"glitch": _glitch(L)
func _bot(L, s: int) -> void:
	var b = preload("res://scripts/fight/brain.gd").new(); b.setup(L, L.hero, L.jake, s + 99); b.lv = .55; L.qa_bot = b; L.brain.rng.seed = s
func _sim(n: int) -> void:
	for i in n:
		seed(i * 7 + int(OS.get_environment("SEED")) + 1)      # the same seed plays the same fight
		m.start_run("a2_4b", 0); var L = m.boss; L.set_viewports_frozen(false); L.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED; L.cut.done_now(); _bot(L, i * 7 + int(OS.get_environment("SEED")) + 1); L.puke.rng.seed = i * 7 + 5; L.rng.seed = i * 7 + 9; L.qa_bot.lv = float(OS.get_environment("HLV")) if OS.get_environment("HLV") != "" else .55; L.arena.sun.shadow_enabled = false
		var used := {}; var last := ["", ""]; var ko := []; var k := 0
		while not L.finished and L.clock < 400.0:
			L.tick(DT); k += 1
			for j in 2:
				var b = L.fighters[j]; var key: String = b.move if b.st == "attack" else b.st + ("_AIR" if b.airgrab else "")
				if key != last[j]: last[j] = key; used[b.who + ":" + key] = used.get(b.who + ":" + key, 0) + 1
			if L.hero.stocks * 10 + L.jake.stocks != (ko[-1][0] if ko else 33): ko.append([L.hero.stocks * 10 + L.jake.stocks, int(L.clock)])
			if k % 3000 == 0: await m.get_tree().process_frame
		print("fight %d: %s %.0fs stocks %d-%d dealt %d/%d kos %s" % [i, L.result, L.clock, L.hero.stocks, L.jake.stocks, L.hero.stats.dealt, L.jake.stats.dealt, ko])
		var ks := used.keys(); ks.sort(); var s := ""; for q in ks: s += "%s=%d " % [q, used[q]]
		print("   ", s)
func _ui() -> void:
	m.open_map(); m.map.act = 1; m.map.sel = 4; await shot("map")
	m.start_run("a2_4b", 0); m.boss.cut.done_now(); for i in 200: m.boss.tick(DT)
	await shot("fight"); m.set_paused(true); await shot("pause"); m.controls.open(0)
	for i in 4: m.controls.tab = i; await shot("ui%d" % i)
	m.controls.tab = 0; m.controls.wait = ["pad", "smash", 0]; m.controls.wait_t = 5.0; await shot("wait")
	var e := InputEventJoypadButton.new(); e.button_index = JOY_BUTTON_LEFT_SHOULDER; e.pressed = true; m._input(e); await shot("bound"); print("smash now ", m.controls.live.c.pad.smash, " jump ", m.controls.live.c.pad.jump)
	m.controls.wait = []; Pad_.reset("pad"); m.controls.live.reload()
	for q in [JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_LEFT]: e = InputEventJoypadButton.new(); e.button_index = q; e.pressed = true; m._input(e); await shot("nav%d" % q)
	m.controls.close(); m.set_paused(false); m.menu.open_hub(4); m._end_boss(); m.state = m.S.MENU; await shot("hub")
const Save_ = preload("res://scripts/save.gd")
const Pad_ = preload("res://scripts/fight/pad.gd")
const Lobby_ = preload("res://scripts/fight/lobby.gd")
# press real buttons and look at what the fighter does
func _btn(b: int, on: bool) -> void: var e := InputEventJoypadButton.new(); e.button_index = b; e.pressed = on; m.boss._input(e)
func _ax(x: int, v: float) -> void: var e := InputEventJoypadMotion.new(); e.axis = x; e.axis_value = v; m.boss._input(e)
func _atk(d: float, a: float, base: float, g: float):
	var x = preload("res://scripts/fight/attack_data.gd").new(); x.damage = d; x.launch_angle = a; x.base_knockback = base; x.knockback_growth = g; return x
func _go(L, n: int) -> void: for i in n: L.tick(DT)
func _push(L, v: float, n := 24) -> void: for i in n: _ax(0, v * (i + 1) / n); _go(L, 1)      # eased over, not flicked
func _reset(L) -> void:
	for i in 6: _ax(i, 0.0)
	for i in 15: _btn(i, false)
	L.pad.clear(); L.hero.cmd.buf = {}; L.hero.cmd.held = {}; L.hero.pos = Vector2(-3, 0); L.hero.vel = Vector2.ZERO; L.hero.push = Vector2.ZERO; L.hero.ground = true; L.hero.plat = 0; L.hero.act("idle"); L.hero.lag = 0; L.hero.dodge_cd = 0; L.hero.grab_cd = 0; L.jake.pos = Vector2(7, 0); L.jake.act("scene", "idle"); L.brain.wait = 99999
	if L.phase == "end":
		L.phase = "fight"; L.end_t = 0.0; L.slow = 1.0; L.slow_t = 0.0; L.finished = false; L.final_ko = false; L.result = ""; L.winners = []
	for b in L.fighters:
		b.stocks = 3; b.hidden = false; b.dead_t = 0.0; b.inv = 0
	_go(L, 12)
func ck(n: String, ok: bool, s := "") -> void: print("%s %s %s" % ["PASS" if ok else "FAIL", n, s])
func _play(L) -> void:
	L.cut.done_now(); _go(L, 140); var h = L.hero; Pad_.reset("pad"); Pad_.reset("opt"); L.pad.reload()
	_reset(L); _btn(3, true); _go(L, 12); ck("Y jumps", h.st == "air" and h.pos.y > .5, h.st); var full := 0.0; for i in 40: _go(L, 1); full = maxf(full, h.pos.y)
	_reset(L); _btn(1, true); _go(L, 12); ck("B jumps too", h.st == "air" and h.pos.y > .5, h.st)
	_reset(L); _btn(3, true); _go(L, 1); _btn(3, false); var short := 0.0; for i in 40: _go(L, 1); short = maxf(short, h.pos.y)
	ck("short tap = short hop", short < full * .75 and short > .4, "%.2f %.2f" % [short, full])
	_reset(L); _btn(3, true); _go(L, 14); _btn(3, false); _go(L, 2); _btn(3, true); _go(L, 2); ck("double jump", h.clip == "djump", h.clip)
	_reset(L); _btn(0, true); _go(L, 3); ck("A jab", h.move == "jab1", h.move); _btn(0, false); _go(L, 8); _btn(0, true); _go(L, 3); ck("A A jab2", h.move == "jab2", h.move)
	_reset(L); _ax(0, .5); _go(L, 3); _btn(0, true); _go(L, 3); ck("light stick + A = tilt", h.move == "ftilt", h.move)
	for q in [["fsmash", 1.0, 0.0], ["usmash", 0.0, -1.0], ["dsmash", 0.0, 1.0]]: _reset(L); _ax(0, q[1]); _ax(1, q[2]); _go(L, 1); _btn(0, true); _go(L, 3); ck("flick + A = " + q[0], h.move == q[0], h.move)
	for q in [["ftilt", 0, 1.0], ["utilt", 1, -1.0], ["dtilt", 1, 1.0]]:
		_reset(L)
		for i in 24: _ax(q[1], q[2] * (i + 1) / 24.0); _go(L, 1)
		_btn(0, true); _go(L, 3); ck("eased stick + A = " + q[0], h.move == q[0], h.move)
	_reset(L); _btn(0, true); _go(L, 40); ck("A held stays a jab", h.move != "fsmash", "%s" % h.move)
	_reset(L); var sx0: float = h.pos.x; _ax(0, 1.0); _btn(0, true); _go(L, 3); _ax(0, 0.0); _go(L, 7); _btn(0, false); _go(L, 40)
	ck("fsmash stays planted in place (no slide)", absf(h.pos.x - sx0) < 0.15, "dx=%.2f" % (h.pos.x - sx0))
	_reset(L); L.pad.c.opt.tapjump = true; _ax(1, -1.0); _go(L, 1); _btn(0, true); _go(L, 4)
	ck("up smash works even with tapjump enabled", h.move == "usmash" and h.ground, "%s %s ground=%s" % [h.st, h.move, h.ground])
	L.pad.c.opt.tapjump = false; _btn(0, false); _ax(1, 0.0)
	_reset(L); _ax(0, 1.0); _btn(0, true); _go(L, 60); ck("held smash charges", h.move == "fsmash" and h.charge > 30, "%.0f" % h.charge); _btn(0, false); _go(L, 3); ck("let go = goes", h.charge < 0)
	_reset(L); _ax(3, -1.0); _go(L, 4); ck("right stick up = up smash", h.move == "usmash", h.move)
	_reset(L); _ax(2, 1.0); _btn(2, true); _go(L, 3); var rsx: String = h.st + "/" + h.move; _btn(2, false); _ax(2, 0.0); ck("right stick + special = side special (not a smash)", rsx == "attack/glob", rsx); _go(L, 30); L.puke.clear()
	_reset(L); _btn(3, true); _go(L, 10); _btn(3, false); _ax(2, 1.0); _btn(2, true); _go(L, 3); var rsa: String = h.st + "/" + h.move; _btn(2, false); _ax(2, 0.0); ck("air: right stick + special = side special", rsa == "attack/glob", rsa); _go(L, 60); L.puke.clear()
	_reset(L); _ax(5, 1.0); _go(L, 2); ck("RT = shield at once", h.st == "guard", h.st); _go(L, 24); ck("RT held = stays shielded", h.st == "guard", h.st)
	_reset(L); _ax(5, 1.0); _go(L, 4); _ax(5, 0.0); _go(L, 2); var was: String = h.st; var safe := 0; for i in 30: safe += 1 if h.inv > 0 else 0; _go(L, 1)
	ck("RT tapped dodges, six frames safe", was == "dodge" and safe >= 4 and safe <= 6, "%s %d" % [was, safe])
	_reset(L); _ax(5, 1.0); _go(L, 3); _ax(5, 0.0); _go(L, 8); _btn(0, true); _btn(3, true); _btn(1, true); _go(L, 3); ck("nothing cancels a dodge", h.st == "dodge", "%s %s" % [h.st, h.move])
	for i in 15: _btn(i, false)
	var again := 0      # and the next one: tapped the moment he is out of this one
	for i in 40:
		if h.st != "dodge": break
		_go(L, 1)
	h.cmd.buf = {}; _ax(5, 1.0); _go(L, 3); _ax(5, 0.0)
	for i in 30:
		if h.st == "dodge": break
		_go(L, 1); again += 1
	ck("the next shield dodge comes at once, no cooldown", h.st == "dodge" and again + 3 <= 4, "%s after %d frames" % [h.st, again + 3])
	_reset(L); _ax(0, 1.0); _ax(4, 1.0); _go(L, 4); ck("stick + LT = roll", h.st == "roll", h.st)
	_reset(L); h.meter = 0.0; _btn(9, true); _go(L, 30); ck("LB charges", h.st == "charge" and h.meter > 8, "%s %.0f" % [h.st, h.meter]); h.meter = 99.9; _go(L, 40); ck("full = power up", h.powered > 0, "%s" % h.powered); h.powered = 0.0; L.on_power(h, false)
	_reset(L); _ax(0, 1.0); _go(L, 16); ck("stick hit fast = runs", h.st == "run", h.st)
	_reset(L); var wx: float = h.pos.x; var ran := false; for i in 60: _ax(0, minf(1.0, (i + 1) / 24.0)); _go(L, 1); ran = ran or h.st in ["dash", "run"]
	ck("stick eased over = walks", h.st == "walk" and not ran, "%s %.1f m in 1 s" % [h.st, h.pos.x - wx])
	var paces := []
	for v in [0.3, 0.55, 0.8, 1.0]:
		_reset(L); h.pos = Vector2(-5, 0); _push(L, v); _go(L, 8); var x0: float = h.pos.x; _go(L, 30); paces.append(snappedf((h.pos.x - x0) * 2.0, 0.1)); _ax(0, 0.0); _go(L, 40)
	ck("walking follows the stick", paces[0] > 0.4 and paces[0] < paces[1] and paces[1] < paces[2] and paces[2] < paces[3], str(paces) + " m/s")
	_reset(L); _btn(14, true); _go(L, 20); ck("one press of the d-pad = walks", h.st == "walk", h.st); _reset(L); _btn(14, true); _go(L, 5); _btn(14, false); _go(L, 5); _btn(14, true); _go(L, 3); ck("double tap = dash", h.st == "dash", h.st); _go(L, 20); ck("then run", h.st == "run", h.st)
	h.pos.x = 7.0; _btn(14, false); _ax(0, -1.0); _go(L, 26); ck("turns round running", h.st in ["dash", "run"] and h.face == -1, "%s %d" % [h.st, h.face]); _btn(3, true); _go(L, 4); _btn(3, false); _go(L, 5)
	h.pos.x = 5.0      # a full-speed jump carries ~11 m now: keep the landing and the 10 frames after it on the stage
	for i in 60:
		_go(L, 1)
		if h.ground: break
	_go(L, 10); ck("still runs after a jump", h.st == "run", "%s f %.0f lag %.0f run_dir %d %s stick %s" % [h.st, h.f, h.landlag, h.run_dir, h.pos, h.cmd.stick]); _btn(0, true); _go(L, 2); ck("run + A = dash attack", h.move == "dashatk", h.move); _btn(0, false)
	_ax(0, 0.0); _go(L, 60); _push(L, 1.0); ck("one eased push after that = walks", h.st == "walk", h.st)
	_reset(L); _push(L, 1.0); _ax(0, 0.0); _go(L, 30); _push(L, 1.0); ck("two slow pushes = walks", h.st == "walk", h.st)
	_reset(L); _push(L, 1.0); _ax(0, 0.0); _go(L, 3); _push(L, -1.0); ck("left then right = walks", h.st == "walk", h.st)
	for q in [["air A", Vector2.ZERO, 0, "nair"], ["air fwd A", Vector2(.8, 0), 0, "fair"], ["air back A", Vector2(-.8, 0), 0, "bair"], ["air up A", Vector2(0, -.9), 0, "uair"], ["air down A", Vector2(0, .9), 0, "dair"], ["air side X", Vector2(.8, 0), 2, "glob"], ["air up X", Vector2(0, -.9), 2, "rise"], ["air down X", Vector2(0, .9), 2, "puddle"], ["air X", Vector2.ZERO, 2, "puke"]]:
		_reset(L); h.face = 1; _btn(3, true); _go(L, 12); _btn(3, false); _ax(0, q[1].x); _ax(1, q[1].y); _btn(q[2], true); _go(L, 2); ck(q[0], h.move == q[3], h.move); _go(L, 90); L.puke.clear()
	_reset(L); h.face = 1; _btn(3, true); _go(L, 12); _ax(2, -1.0); _go(L, 2); ck("air right stick back", h.move == "bair", h.move)
	for q in [["X", Vector2.ZERO, "puke"], ["side X", Vector2(1, 0), "glob"], ["up X", Vector2(0, -1), "rise"], ["down X", Vector2(0, 1), "puddle"]]:
		_reset(L); _ax(0, q[1].x); _ax(1, q[1].y); _btn(2, true); _go(L, 3); var mvd: String = h.move; var top := 0.0; for i in 30: _go(L, 1); top = maxf(top, h.pos.y)
		ck("ground " + q[0], mvd == q[2], "%s up %.1f m" % [mvd, top]); _btn(2, false); _go(L, 90); L.puke.clear()
	for q in [["X tapped", Vector2.ZERO, 4, .3], ["X held", Vector2.ZERO, 60, .3], ["side X far away", Vector2(1, 0), 6, 4.5]]:
		L.brain.off = true; _reset(L); for z in L.bullets: z.life = -1.0      # a shot of his still in the air from the last one
		L.jake.act("idle"); L.jake.pos = Vector2(float(q[3]) - 1.5, 0); L.jake.pct = 0.0; L.brain.t = 9999; L.brain.plan = "none"; h.face = 1; _ax(0, q[1].x); _btn(2, true); _go(L, q[2]); _btn(2, false); _go(L, 80); ck("%s: puke hits" % q[0], L.jake.pct >= 3.0, "%.0f%%" % L.jake.pct); L.puke.clear(); L.brain.off = false
	_reset(L); h.face = 1; _ax(1, 1.0); _go(L, 3); _btn(2, true); _go(L, 40); var pud: bool = L.puke.puddle != null; _btn(2, false); _ax(1, 0.0); _go(L, 20); L.jake.act("idle"); L.jake.pos = Vector2(1.0, 0); L.jake.face = -1; L.jake.pct = 0.0; L.brain.t = 9999; L.brain.plan = "none"; var fell := false
	for i in 90: L.jake.pos.x -= .05 if L.jake.ground else 0.0; _go(L, 1); fell = fell or L.jake.st in ["down", "tumble"]
	ck("Jake slips on the puddle", pud and fell and L.puke.puddle == null, L.jake.st); L.brain.t = 0; L.puke.clear()
	_reset(L); L.jake.pos = Vector2(3, 0); h.face = 1; L.bullets = []; L.jake.face = -1; h.attack("puke"); _btn(2, true); _go(L, 14); L.shoot(L.jake, 0); L.bullets[0].p = Vector2(2.4, 1.3); _go(L, 30); ck("puke stops a shot", L.bullets.is_empty() and h.pct < 200, ""); L.puke.clear()
	_reset(L); h.act("hurt", "hurt_l"); h.stun = 40.0; _go(L, 3); _btn(1, true); _btn(0, true); _btn(3, true); _ax(5, 1.0); _go(L, 20); ck("hitstun locks him out", h.st == "hurt", "%s %s" % [h.st, h.move])
	for i in 15: _btn(i, false)
	_ax(5, 0.0); _go(L, 25); h.cmd.buf = {}; _btn(3, true); _go(L, 8); ck("moves again once the stun is over", h.st in ["squat", "air"], h.st)
	var ang := []; var stuns := []
	for sv in [0.0, 1.0]:
		_reset(L); h.pct = 0.0; h.cmd.stick = Vector2(0, sv); h.hurt(_atk(8.0, 45.0, 40.0, 50.0), 1, null, ""); ang.append(rad_to_deg(h.push.angle())); stuns.append(h.stun)
	ck("stick bends the launch", ang[1] - ang[0] > 5.0 and ang[1] - ang[0] < 20.0, "%.0f then %.0f degrees" % ang)
	_reset(L); h.pct = 0.0; h.hurt(_atk(8.0, 45.0, 30.0, 50.0), 1, null, ""); var weak: float = h.stun; _reset(L); h.pct = 90.0; h.hurt(_atk(8.0, 45.0, 30.0, 50.0), 1, null, ""); ck("harder hit = longer stun", h.stun > weak + 4.0, "%.0f then %.0f frames" % [weak, h.stun])
	_reset(L); h.pct = 0.0; _btn(3, true); _go(L, 12); _btn(3, false); _ax(1, -1.0); _btn(2, true); _go(L, 3); var up1: String = h.move; _btn(2, false); _ax(1, 0.0); _go(L, 40); h.hurt(_atk(3.0, 80.0, 40.0, 10.0), 1, null, ""); _go(L, int(h.stun) + 3); h.cmd.buf = {}; _ax(1, -1.0); _btn(2, true); _go(L, 3); ck("a hit in the air gives the up special back", up1 == "rise" and h.move == "rise", "%s then %s %s" % [up1, h.st, h.move]); _go(L, 120); L.puke.clear()
	_reset(L); h.stocks = 3; h.pos = Vector2(30, 3); h.act("scene", "fall"); _go(L, 40); ck("alive well off the screen", h.st == "scene" and h.pos.x - L.camera.view.end.x >= 12.0, "%.0f m past it" % (h.pos.x - L.camera.view.end.x))
	var jk = L.jake; var acts := func(C: Dictionary): return C.keys().filter(func(k): return C[k] is Dictionary and C[k].has("hit") and not k in ["gunair", "guns2"])
	var mine: int = acts.call(h.C).size(); var his: int = acts.call(jk.C).size(); ck("Jake has as many actions as the hero", mine == his and h.C.has("grab") and jk.C.has("grab"), "%d and %d" % [mine, his])
	_reset(L); L.clear_item(); L.brain.t = 9999; jk.act("idle"); jk.pos = Vector2(h.pos.x + 3.0, 0); jk.ground = true; jk.plat = 0; jk.vel = Vector2.ZERO; jk.push = Vector2.ZERO; jk.stun = 0.0; jk.face = -1; jk.lace_cd = 0.0; jk.cmd.buf = {}; jk.cmd.stick = Vector2(0, -1); jk._special(); _go(L, 90); ck("Jake's down special ties his shoes", jk.laced > 0.0 and L.item == null, "%.0f left" % jk.laced); jk.laced = 0.0; jk.lace_cd = 0.0; jk.cmd.stick = Vector2.ZERO
	await _close_up(L)
	var near := _probe(L); var holes: Array = near.keys().filter(func(k): return (k.begins_with("jab1") or k.begins_with("ftilt") or k.begins_with("fsmash") or k.begins_with("dashatk")) and near[k].substr(0, 3) != "xxx")
	ck("no attack passes through him up close", holes.is_empty(), str(holes.map(func(k): return "%s %s" % [k, near[k]])))
	_reset(L); h.pos = Vector2(9.5, 1.2); h.ground = false; h._air("fall"); _go(L, 40); ck("grabs the ledge", h.st == "ledge", "%s %s" % [h.st, h.pos]); _btn(3, true); _go(L, 12); ck("jumps off it", h.st == "air" and h.pos.y > -.6, "%s %s" % [h.st, h.pos])
	# touch
	_reset(L); var R: float = m._right(); var tp := func(n: String) -> Vector2: return L.pad.place(n, R)[0]
	var T := func(i: int, p: Vector2, on: bool) -> void: var e := InputEventScreenTouch.new(); e.index = i; e.position = p; e.pressed = on; L.handle_touch(e, p)
	var D := func(i: int, p: Vector2) -> void: var e := InputEventScreenDrag.new(); e.index = i; e.position = p; L.handle_touch(e, p)
	T.call(0, tp.call("stick"), true); for i in 24: D.call(0, tp.call("stick") + Vector2(60.0 * (i + 1) / 24.0, 0)); _go(L, 1)
	_go(L, 14); ck("thumb stick eased walks", h.st == "walk", h.st); T.call(0, Vector2.ZERO, false)
	_reset(L); T.call(0, tp.call("stick"), true); _go(L, 2); D.call(0, tp.call("stick") + Vector2(60, 0)); _go(L, 4); ck("thumb flick runs", h.st == "dash", h.st); T.call(0, Vector2.ZERO, false)
	_reset(L); T.call(0, tp.call("stick"), true); _go(L, 4); T.call(0, Vector2.ZERO, false); _go(L, 6); T.call(0, tp.call("stick"), true); D.call(0, tp.call("stick") + Vector2(60, 0)); _go(L, 4); ck("tap, then hold the thumb stick = runs", h.st == "dash", h.st); T.call(0, Vector2.ZERO, false)
	_reset(L); T.call(0, tp.call("stick") + Vector2(50, 0), true); _go(L, 4); T.call(0, Vector2.ZERO, false); _go(L, 6); T.call(0, tp.call("stick") + Vector2(50, 0), true); _go(L, 4); ck("two taps at its edge = runs", h.st in ["dash", "walk"] and h.st == "dash", h.st); T.call(0, Vector2.ZERO, false)
	_reset(L); T.call(1, tp.call("attack"), true); _go(L, 2); ck("touch hit", h.move == "jab1", h.move); T.call(1, Vector2.ZERO, false)
	_reset(L); T.call(1, tp.call("attack"), true); _go(L, 3); D.call(1, tp.call("attack") + Vector2(-50, 0)); _go(L, 6); ck("hit dragged left = smash", h.move == "fsmash" and h.face == -1, "%s %d" % [h.move, h.face]); T.call(1, Vector2.ZERO, false)
	_reset(L); T.call(1, tp.call("attack"), true); D.call(1, tp.call("attack") + Vector2(0, -50)); T.call(1, Vector2.ZERO, false); _go(L, 4); ck("hit flicked up = up smash", h.move == "usmash", h.move)
	# the touch smash stick (like a pad's right stick)
	_reset(L); T.call(2, tp.call("sstick") + Vector2(40, 0), true); _go(L, 3); ck("smash stick right = fsmash", h.move == "fsmash", h.move); T.call(2, Vector2.ZERO, false)
	_reset(L); T.call(2, tp.call("sstick") + Vector2(0, -40), true); _go(L, 3); ck("smash stick up = up smash", h.move == "usmash", h.move); T.call(2, Vector2.ZERO, false)
	_reset(L); T.call(2, tp.call("sstick") + Vector2(0, 40), true); _go(L, 3); ck("smash stick down = down smash", h.move == "dsmash", h.move); T.call(2, Vector2.ZERO, false)
	_reset(L); T.call(2, tp.call("sstick"), true); _go(L, 2); D.call(2, tp.call("sstick") + Vector2(-40, 0)); _go(L, 14); ck("smash stick dragged left = fsmash facing left", h.move == "fsmash" and h.face == -1, "%s %d" % [h.move, h.face])
	ck("held smash stick does not charge", h.charge <= 0.0, "%.0f" % h.charge); T.call(2, Vector2.ZERO, false)
	Pad_.conf().opt.rstick = "attack"; _reset(L); T.call(2, tp.call("sstick") + Vector2(30, 0), true); _go(L, 3); ck("smash stick in ATTACK mode = tilt", h.move == "ftilt", h.move); T.call(2, Vector2.ZERO, false); Pad_.reset("opt"); L.pad.reload()
	_reset(L); T.call(2, tp.call("sstick") + Vector2(40, 0), true); T.call(1, tp.call("special"), true); _go(L, 3); ck("touch smash stick + special = side special", h.move == "glob", h.move); T.call(1, Vector2.ZERO, false); T.call(2, Vector2.ZERO, false); _go(L, 30); L.puke.clear()
	_reset(L); T.call(1, tp.call("special"), true); _go(L, 3); ck("touch special", h.move == "puke", h.move); T.call(1, Vector2.ZERO, false); _go(L, 90)
	_reset(L); T.call(1, tp.call("jump"), true); _go(L, 10); ck("touch jump", h.st == "air", h.st); T.call(1, Vector2.ZERO, false)
	_reset(L); T.call(1, tp.call("grab"), true); _go(L, 3); ck("touch grab", h.st == "grab", h.st); T.call(1, Vector2.ZERO, false); _go(L, 40)
	_reset(L); T.call(1, tp.call("dodge"), true); _go(L, 3); ck("touch dodge held = shield", h.st == "guard", h.st); T.call(1, Vector2.ZERO, false); _go(L, 2); ck("touch dodge tapped = dodge", h.st == "dodge", h.st)
	# another button for a move
	Pad_.bind("pad", "smash", 0, "b9"); L.pad.reload(); _reset(L); _btn(9, true); _go(L, 3); _btn(9, false); ck("rebound: LB smashes", h.move == "fsmash", h.move); Pad_.reset("pad"); L.pad.reload()
	_btn(6, true); ck("Menu pauses", m.paused); m.set_paused(false)

# the two of them a step apart, Jake doing only what the test tells him
func _face_off(L, gap := 1.1, pct := 0.0) -> void:
	_reset(L); L.puke.clear(); L.clear_item(); var h = L.hero; var j = L.jake; L.brain.off = true
	h.pos = Vector2(-1, 0); h.face = 1; h.pct = 0.0; h.inv = 0; h.stocks = 3; j.pos = Vector2(-1 + gap, 0); j.face = -1; j.pct = pct; j.inv = 0; j.stocks = 3; j.lag = 0; j.push = Vector2.ZERO; j.vel = Vector2.ZERO; j.ground = true; j.plat = 0; j.grab_cd = 0; j.cmd.buf = {}; j.cmd.held = {}; j.cmd.stick = Vector2.ZERO; j.act("idle"); _go(L, 6)
func _grabbed(L, pct := 0.0) -> void: _face_off(L, 1.1, pct); _btn(10, true); _go(L, 10); _btn(10, false)
func _close_up(L) -> void:
	var h = L.hero; var j = L.jake
	# the jabs hold him: a shield asked for the moment the first one lands cannot come up before the last
	for who in [h, j]:
		var o = who.foe; _face_off(L); who.jab_n = 1; who.attack("jab1"); var raised := false; var first := -1
		for i in 70:
			if i % 4 == 0: who.cmd.press("attack") if who == j else _btn(0, true)
			if i % 4 == 2 and who == h: _btn(0, false)
			if o.pct > 0.0:
				if first < 0: first = i
				if o == j: j.cmd.held["dodge"] = true; (j.cmd.press("dodge") if i == first else null)
				else: _ax(5, 1.0)
			_go(L, 1); raised = raised or (o.st in ["guard", "guardhit"] and who.move in ["jab1", "jab2", "jab3"] and who.st == "attack" and o.pct < (12.0 if who == h else 11.0))
		ck("no shielding out of %s's jabs" % who.who, not raised and o.pct >= (12.0 if who == h else 11.0), "%.1f%% %s %s" % [o.pct, o.st, raised])
		_btn(0, false); _ax(5, 0.0)
	_face_off(L, 4.0); _btn(10, true); _go(L, 3); var reach: String = h.st; _go(L, 40); ck("RB grabs, and a miss recovers", reach == "grab" and h.st == "idle", "%s then %s" % [reach, h.st])
	_face_off(L); j.cmd.press("dodge"); j.cmd.held["dodge"] = true; _go(L, 3); var sh: String = j.st; _btn(10, true); _go(L, 12); ck("a grab goes through the shield", sh == "guard" and h.st == "hold" and j.st == "held", "%s: %s %s" % [sh, h.st, j.st])
	_face_off(L); _ax(5, 1.0); _go(L, 4); _btn(10, true); _go(L, 12); ck("grab out of the shield", h.st == "hold", h.st)
	_grabbed(L); _btn(0, true); _go(L, 14); _btn(0, false); ck("A gives a light punch while holding", j.pct > 0.5 and j.pct < 2.5 and j.st == "held", "%.1f%% %s %s" % [j.pct, h.st, j.st])
	for q in [["forward", 0, 1.0], ["back", 0, -1.0], ["up", 1, -1.0], ["down", 1, 1.0]]:
		_grabbed(L, 40.0); _ax(q[1], q[2]); _go(L, 3); var t: String = h.clip; var k := Vector2.ZERO; var slam := false
		for i in 40:
			_go(L, 1)
			if k == Vector2.ZERO and j.st in ["hurt", "tumble"]: k = j.push; slam = j.slam
		var went: bool = (k.x > 1.0 if q[0] == "forward" else (k.x < -1.0 if q[0] == "back" else (k.y < -10.0 and slam if q[0] == "down" else k.y > absf(k.x))))
		ck("thrown " + q[0], t == "throw" + q[0][0] and went and j.pct > 44.0, "%s push %s %.0f%%" % [t, k, j.pct])
	# down throw: the meteor ground-slam: driven into the floor, bounces off it (unless he techs), and the thrower hops after him
	_grabbed(L, 0.0); _ax(1, 1.0); _go(L, 3); var drove := false; var bounced := false; var btop := 0.0; var hop := 0.0
	for i in 90:
		_go(L, 1)
		if j.slam and j.push.y < -15.0: drove = true
		if j.used.has("caught") and j.st == "tumble" and j.push.y > 3.0: bounced = true
		if bounced: btop = maxf(btop, j.pos.y)
		hop = maxf(hop, h.pos.y)
	ck("ground down throw drives him into the floor and bounces him", drove and bounced and btop > .8 and btop < 4.0, "drove %s bounced %s up %.1f m" % [drove, bounced, btop])
	ck("...and the thrower hops up to follow", hop > .4, "%.1f m" % hop)
	_grabbed(L, 0.0); _ax(1, 1.0); _go(L, 3)
	for i in 60:
		_go(L, 1)
		if j.slam and int(j.cmd.last.get("dodge", 99)) > 60: j.cmd.last["dodge"] = 999; j.cmd.press("dodge")
		if j.st == "getup": break
	ck("...and he can tech the ground slam", j.st == "getup", j.st); _go(L, 80)
	# how far a ground throw sends him grows with his damage, as in Melee (the down throw's horizontal drive; its slam down is a set speed)
	for q in [["f", 0, 1.0], ["b", 0, -1.0], ["u", 1, -1.0], ["d", 1, 1.0]]:
		var v := []
		for p in [0.0, 60.0, 120.0]:
			_grabbed(L, p); _ax(q[1], q[2]); _go(L, 3); var k := Vector2.ZERO
			for i in 30:
				_go(L, 1)
				if k == Vector2.ZERO and j.st in ["hurt", "tumble"]: k = j.push
			v.append(absf(k.x) if q[0] == "d" else k.length()); _go(L, 40)
		var grew: bool = v.size() == 3 and ((v[1] > v[0] * 1.4 and v[2] > v[1] * 1.3) if q[0] != "d" else (v[1] > v[0] * 1.2 and v[2] > v[1] * 1.15))
		ck("ground throw %s grows with percent" % q[0], grew, str(v))
	var held := []
	for p in [0.0, 60.0, 150.0, 500.0]:
		_face_off(L, 1.1, p); _btn(10, true); var n := 0
		while h.st != "hold" and n < 20: _go(L, 1); n += 1
		_btn(10, false); n = 0
		while j.st == "held" and n < 400: _go(L, 1); n += 1
		held.append(n)
	ck("breaks free, later the more hurt, never very long", held[0] >= 55 and held[0] < held[1] and held[1] < held[2] and held[3] == held[2] and held[2] <= 155, str(held) + " frames")
	_grabbed(L); h.hurt(_atk(3.0, 60.0, 20.0, 10.0), -1, null, ""); _go(L, 3); ck("hit while holding lets him go", j.st != "held", "%s %s" % [h.st, j.st])
	# from the shield, a direction dodges that way
	for q in [["left", 0, -1.0], ["right", 0, 1.0], ["down", 1, 1.0], ["up", 1, -1.0]]:
		_reset(L); _ax(5, 1.0); _go(L, 14); var x0: Vector2 = h.pos; _ax(q[1], q[2]); _go(L, 2); var s: String = h.st; var top := 0.0
		for i in 34: _go(L, 1); top = maxf(top, h.pos.y)
		var dx: float = h.pos.x - x0.x
		var ok: bool = (s == "roll" and dx < -2.0 and dx > -4.0) if q[0] == "left" else ((s == "roll" and dx > 2.0 and dx < 4.0) if q[0] == "right" else ((s == "dodge" and absf(dx) < .1) if q[0] == "down" else (s == "airdodge" and top > .5)))
		ck("shield + %s dodges %s" % [q[0], q[0]], ok, "%s %.2f m up %.2f" % [s, dx, top])
	for q in [["left", 0, -1.0, "roll"], ["right", 0, 1.0, "roll"], ["down", 1, 1.0, "dodge"], ["up", 1, -1.0, "airdodge"]]:
		_reset(L); _ax(q[1], q[2]); _go(L, 1); _ax(5, 1.0); _go(L, 1); ck("stick %s then shield = dodge at once" % q[0], h.st == q[3], h.st)
		_reset(L); _ax(q[1], q[2]); _ax(5, 1.0); _go(L, 1); ck("stick %s with shield = dodge at once" % q[0], h.st == q[3], h.st)
	_reset(L); _ax(1, 1.0); _go(L, 30); var c0: String = h.st; _ax(5, 1.0); _go(L, 1); ck("shield while crouched = spot dodge", c0 == "crouch" and h.st == "dodge", "%s %s" % [c0, h.st])
	# knocked down: a short roll either way, never over the edge
	for q in [[-1.0, -1.0], [1.0, 1.0], [8.3, 1.0], [-8.3, -1.0]]:
		_reset(L); var at: float = q[0] if absf(q[0]) > 2.0 else -3.0; h.pos = Vector2(at, 0); h.act("down"); _go(L, 24); _ax(0, q[1]); _go(L, 2); var s: String = h.st; _ax(0, 0.0); _go(L, 40); var dx: float = h.pos.x - at
		if absf(at) > 8.0: ck("getup roll stops at the edge", s == "roll" and h.ground and absf(h.pos.x) <= 8.61, "%s %.2f" % [s, h.pos.x])
		else: ck("getup roll %s" % ("left" if q[1] < 0 else "right"), s == "roll" and dx * q[1] > .9 and dx * q[1] < 2.0, "%s %.2f m" % [s, dx])
	# under the rounded corner, the up special slides round it and catches the edge
	for q in [[1.0, 7.6, -3.4], [1.0, 8.4, -3.6], [-1.0, 7.6, -3.4], [1.0, 9.3, -4.0]]:
		_reset(L); h.pos = Vector2(q[0] * q[1], q[2]); h.ground = false; h.used = {}; h._air("fall"); h.vel = Vector2.ZERO; _ax(1, -1.0); _btn(2, true); var got := false
		for i in 60:
			_go(L, 1); got = got or h.st == "ledge"
			if got: _ax(1, 0.0)
		ck("up special from under the corner at %.1f, %.1f grabs the ledge" % [q[0] * q[1], q[2]], got, "%s %s" % [h.st, h.pos])
		_btn(2, false); _ax(1, 0.0); L.puke.clear()
	# Jake's up special (the rest of his chili dogs: qa_chili.gd)
	_reset(L); j.pos = Vector2(0.0, 2.0); j.ground = false; j.used = {}; j.vel = Vector2.ZERO; h.pos = Vector2(-4.0, 0.0)
	j.attack("rise"); _go(L, 8); var vy_launch: float = j.vel.y; var wet: int = L.puke.drops.size(); _go(L, 12)
	ck("jake's up special pours and launches him skyward", wet > 3 and vy_launch > 15.0 and j.pos.y > 4.0, "drops=%d vy=%.1f y=%.2f" % [wet, vy_launch, j.pos.y])
	_go(L, 60)
	L.brain.off = false

# the grab, its throws and the stage's rounded end, as pictures: DIR 0 fight grabs
func _grabs(L) -> void:
	L.cut.done_now(); _go(L, 150); var h = L.hero; var j = L.jake
	for who in [h, j]:
		var o = who.foe; var n: String = who.who
		_face_off(L); o.pct = 60.0; o.face = -who.face
		if who == j: h.pos = Vector2(0.5, 0); j.pos = Vector2(-0.6, 0); j.face = 1; h.face = -1
		L.camera.track(1.0, true); who.grab(); _go(L, 5); await shot(n + "_1reach"); _go(L, 14); await shot(n + "_2hold")
		who.cmd.press("attack") if who == j else _btn(0, true); _go(L, 9); await shot(n + "_3pummel"); _btn(0, false); _go(L, 14)
		for d in ["f", "b", "u", "d"]:
			_face_off(L, 1.1, 30.0); h.lag = 0; j.lag = 0
			if who == j: h.pos = Vector2(0.5, 0); j.pos = Vector2(-0.6, 0); j.face = 1; h.face = -1
			who.grab(); _go(L, 20); load("res://scripts/fight/states/grab.gd").start(who, d); for i in 4: _go(L, 4 if i else 5); await shot("%s_t%s%d" % [n, d, i + 1])
			_go(L, 40)
	_face_off(L, 4.0); j.pos = Vector2(3, 0); h.pos = Vector2(8.0, -3.4); h.ground = false; h._air("fall"); L.camera.track(1.0, true)
	await shot("corner_1"); _ax(1, -1.0); _btn(2, true); _go(L, 5); await shot("corner_2"); _go(L, 4); await shot("corner_3"); _go(L, 12); await shot("corner_4")

# how far one body is inside the other, in metres (0 = clear): the held one against the holder's head, hat and trunk
func _ball(a: Vector3, b: Vector3, c: Vector3, r: float) -> float:
	return r - Geometry3D.get_closest_point_to_segment(c, a, b).distance_to(c)
func _inside(t, v) -> Array:
	var T: Dictionary = t.rig.pts; var V: Dictionary = v.rig.pts; var worst := 0.0; var what := ""
	var parts: Array = [["HD", "CH", .14], ["CH", "PE", .18], ["PE", "LK", .10], ["LK", "LF", .08], ["PE", "RK", .10], ["RK", "RF", .08], ["CH", "LE", .07], ["LE", "LH", .06], ["CH", "RE", .07], ["RE", "RH", .06]]
	var targets: Array = [["head", T.HD, T.HD, .19], ["trunk", T.CH, T.PE, .17]]
	if t.who == "hero": for i in 12: var d := Vector3(cos(TAU * i / 12.0), 0, sin(TAU * i / 12.0)) * .42; targets.append(["hat", T.HD + Vector3(0, .2, 0) + d, T.HD + Vector3(0, .2, 0), .07])
	for q in parts:
		for g in targets:
			for k in 7:
				var c: Vector3 = (V[q[0]] as Vector3).lerp(V[q[1]], k / 6.0); var d: float = _ball(g[1], g[2], c, float(g[3]) + float(q[2]))
				if d > worst: worst = d; what = "%s in %s" % [q[0], g[0]]
	if v.who == "hero":      # his hat through the other one's head
		for i in 12:
			var c: Vector3 = V.HD + Vector3(0, .2, 0) + Vector3(cos(TAU * i / 12.0), 0, sin(TAU * i / 12.0)) * .5; var d: float = _ball(T.HD, T.HD, c, .24)
			if d > worst: worst = d; what = "hat in head"
	for q in _arms_own(t):
		if q[0] > worst: worst = q[0]; what = q[1]
	return [worst, what]
# his own arms through his own hat or head
func _arms_own(t) -> Array:
	var T: Dictionary = t.rig.pts; var out: Array = []
	for side in ["L", "R"]:
		for s in [["CH", side + "E", 3], [side + "E", side + "H", 0]]:      # the upper arm from a third out: it starts inside him
			for k in range(s[2], 7):
				var c: Vector3 = (T[s[0]] as Vector3).lerp(T[s[1]], k / 6.0)
				var d: float = .2 - c.distance_to(T.HD)
				if d > 0.0: out.append([d, "own arm in head", "%s%d" % [side, k + (0 if s[2] else 10)]])
	if t.who == "hero":      # the hat as it is drawn: hero3d's own brim and crown, sleeve and fingers against them
		var h = t.rig.h; var hn: Node3D = h.j.hat; var bs: Vector3 = hn.global_basis.get_scale(); var sc := minf(bs.x, minf(bs.y, bs.z))
		for side in ["l", "r"]:
			var g: float = h._arm_gap(side, hn, sc) * sc
			if g < 0.0: out.append([-g, "own arm in hat", side])
	return out
func _fit(L) -> void:
	L.cut.done_now(); _go(L, 150); var h = L.hero; var j = L.jake
	for who in [h, j]:
		var o = who.foe
		for d in ["f", "b", "u", "d"]:
			_face_off(L, 1.1, 30.0); h.lag = 0; j.lag = 0
			if who == j: h.pos = Vector2(0.5, 0); j.pos = Vector2(-0.6, 0); j.face = 1; h.face = -1
			who.grab(); _go(L, 20); var at: String = "hold %.2f" % _inside(who, o)[0]
			who.cmd.stick = Vector2.ZERO
			load("res://scripts/fight/states/grab.gd").start(who, d)
			var worst := 0.0; var what := ""; var gap := 9.0; var off := 0.0
			for i in 48:
				_go(L, 1)
				if d == "d" and who.st == "throw" and who.f >= 8.0 and who.f <= 15.0:      # his head stays between both hands (the brim, if he wears one)
					for q in [["lh", "LH"], ["rh", "RH"]]: off = maxf(off, minf(who.rig.pts.LH.distance_to(load("res://scripts/fight/grips.gd").place(who, o, "skull", q[0])[0]), who.rig.pts.RH.distance_to(load("res://scripts/fight/grips.gd").place(who, o, "skull", q[0])[0])))
				if who.st == "throw" and o.st == "held" and who.f >= 8.0:      # are the hands on them
					for n in ["LH", "RH"]:
						var hp: Vector3 = who.rig.pts[n]
						for s in [["CH", "PE"], ["PE", "LK"], ["PE", "RK"], ["LK", "LF"], ["RK", "RF"]]: gap = minf(gap, Geometry3D.get_closest_point_to_segment(hp, o.rig.pts[s[0]], o.rig.pts[s[1]]).distance_to(hp))
				var q := _inside(who, o)
				if q[0] > worst: worst = q[0]; what = "%s at f%d %s them %.2f,%.2f" % [q[1], i, who.st, (o.pos.x - who.pos.x) * who.face, o.pos.y - who.pos.y]
			ck("%s throws %s clear of himself" % [who.who, d], worst < .05 and (d in ["f", "d"] or gap < .55) and off < .18, "%.2f m %s; %s; hands %.2f off%s" % [worst, what, at, gap, ", %.2f from his head" % off if d == "d" else ""])
			_go(L, 40)
	for who in [h, j]:      # and everything else they do, on their own: worth knowing, not failed
		var bad := ""
		_face_off(L, 6.0)
		for n in who.C:
			if not (who.C[n] is Dictionary): continue
			who.act("scene", n); who.bt = 99.0; var worst := 0.0; var where := ""; var len: float = float(who._cl().n)
			for i in int(len) + 1:
				who.cf = float(i); who.draw_pose(1.0 / 60.0, 0.0)
				for q in _arms_own(who):
					if q[0] > worst: worst = q[0]; where = "f%d %s %s" % [i, q[1], q[2]]
			if worst > .02: bad += "%s %.2f (%s)  " % [n, worst, where]
		print("%s arms through his own hat or head: %s" % [who.who, bad])

# the advanced techniques, with real buttons
func _ready_(L, x := -3.0) -> void: _reset(L); var h = L.hero; h.pos = Vector2(x, 0); h.face = 1; h.pct = 0.0; h.shield = 50.0; h.inv = 0; h.meter = 0.0; h.cmd.last = {}; h.cmd.gap = 999; h.psc = 0; h.slide = 0; L.clear_item(); L.puke.clear(); L.brain.off = true
func _jake(L, x: float, pct := 0.0) -> void:
	var j = L.jake; j.act("idle"); j.pos = Vector2(x, 0); j.face = -1; j.pct = pct; j.ground = true; j.plat = 0; j.inv = 0; j.lag = 0; j.vel = Vector2.ZERO; j.push = Vector2.ZERO; j.cmd.buf = {}; j.cmd.held = {}; j.cmd.last = {}; j.cmd.stick = Vector2.ZERO; j.stocks = 3
func _wavedash(L, dir: float) -> void:
	_btn(3, true); _go(L, 2); _btn(3, false); _go(L, 2); _ax(0, dir * .9); _ax(1, .55); _ax(5, 1.0); _go(L, 3); _ax(5, 0.0); _ax(0, 0.0); _ax(1, 0.0)
func _tech(L) -> void:
	L.cut.done_now(); _go(L, 140); var h = L.hero; var j = L.jake; Pad_.reset("pad"); Pad_.reset("opt"); L.pad.reload()
	_ready_(L); var x0: float = h.pos.x; _wavedash(L, 1.0); var on: bool = h.ground; var sl: int = h.slide; _go(L, 45)
	ck("wavedash: air dodge into the floor slides", on and sl > 0 and h.pos.x - x0 > 1.5 and h.st == "idle", "%.1f m %s" % [h.pos.x - x0, h.st])
	_ready_(L); x0 = h.pos.x; _wavedash(L, -1.0); _go(L, 16); _btn(0, true); _go(L, 2); ck("attack out of the slide", h.st == "attack" and h.pos.x < x0 - 1.0, "%s %s %.1f" % [h.st, h.move, h.pos.x - x0]); _btn(0, false)
	_ready_(L, 7.6); h.face = -1; _wavedash(L, 1.0); _go(L, 14); ck("wavedash backwards off the roof = ledge", h.st == "ledge" and h.ledge == 1, "%s %s" % [h.st, h.pos])
	var lags := []
	for press in [false, true]:
		_ready_(L, 0.0); _btn(3, true); _go(L, 1); _btn(3, false); _go(L, 6); _btn(0, true); _go(L, 2); _btn(0, false); var k := 0
		while not h.ground and k < 90:
			if press and h.vel.y < 0.0 and h.pos.y < .5: _ax(5, 1.0)
			_go(L, 1); k += 1
		lags.append(h.landlag); _ax(5, 0.0); _go(L, 30)
	ck("L-cancel halves landing lag", lags[1] == ceilf(lags[0] * .5) and lags[0] > lags[1], str(lags))
	_ready_(L); h.ground = false; h.pos = Vector2(9.05, -2.45); h.ledge_cd = 90; h.act("idle"); h._air("fall"); _ax(0, -1.0); _go(L, 3); var near: int = h.wall(); _ax(0, 1.0); _go(L, 2); ck("wall jump", near == 1 and h.vel.y > 8.0 and h.vel.x > 3.0, "wall %d vel %s %s" % [near, h.vel, h.pos])
	_ready_(L); h.ground = false; h.pos = Vector2(10.0, -2.45); h.ledge_cd = 90; h.act("idle"); h.hurt(_atk(10, 0, 90, 60), -1, j, ""); _go(L, 1); _ax(5, 1.0); _go(L, 8); ck("wall tech stops the launch", h.st == "air" and h.push == Vector2.ZERO, "%s %s %s" % [h.st, h.push, h.pos])
	_ready_(L, -6.0); _ax(0, 1.0); _go(L, 16); var was: String = h.st; _ax(0, 0.0); _ax(1, 1.0); _go(L, 2); ck("crouch cancels a run", was == "run" and h.st == "crouch", "%s %s" % [was, h.st])
	_ready_(L); _ax(0, 1.0); _go(L, 5); _ax(0, 0.0); _go(L, 9); var st1: String = h.st; _ax(0, 1.0); _go(L, 2); ck("fox trot: let go stands, tap dashes again", st1 == "idle" and h.st == "dash", "%s %s" % [st1, h.st])
	_ready_(L); _ax(0, 1.0); _go(L, 5); _ax(0, -1.0); _go(L, 2); _btn(0, true); _go(L, 2); var at: float = h.pos.x; _go(L, 6); ck("pivot: turn in the dash and attack from a stand", h.st == "attack" and h.face == -1 and absf(h.pos.x - at) < .35, "%s %s %.2f" % [h.move, h.face, h.pos.x - at]); _btn(0, false)
	_jake(L, 7.0); _ready_(L, -6.0); _ax(0, 1.0); _go(L, 6); _btn(10, true); _go(L, 2); var slow: bool = h.st == "grab" and h.dashgrab; _btn(10, false)
	_ready_(L, -6.0); _ax(0, 1.0); _go(L, 6); _btn(3, true); _go(L, 1); _btn(10, true); _go(L, 2); ck("jump-cancelled grab is the standing one", slow and h.st == "grab" and not h.dashgrab, "%s %s %s" % [slow, h.st, h.dashgrab])
	for q in [true, false]:
		_ready_(L); _btn(3, true); _go(L, 12); _btn(3, false); var a = _atk(8, -76, 40, 60); a.meteor = q; L.strike(j, h, a, 1, h._mid()); _go(L, 14); _btn(3, true); _go(L, 3)
		ck("meteor cancel: %s" % ("jump gets him out" if q else "a spike cannot be jumped out of"), (h.st == "air" and h.vel.y > 5.0) == q, "%s %.1f" % [h.st, h.vel.y])
		_btn(3, false); _go(L, 80)
	# however little of a swing reaches him, he is knocked back
	var soft := []; var touched := 0
	for m2 in ["ftilt", "utilt", "fsmash", "jab3", "dashatk"]:
		for i in 14:
			var x: float = .9 + i * .11; _ready_(L, 0.0); h.face = 1; _jake(L, x); j.pct = 30.0; j.push = Vector2.ZERO; j.cmd.stick = Vector2.ZERO; h.attack(m2); var had: float = j.pct
			for k in 34:
				_go(L, 1)
				if j.pct <= had: continue
				touched += 1
				if j.push.length() < 2.0 or not (j.st in ["hurt", "tumble"]): soft.append([m2, snappedf(x, .01), j.st])
				break
			_go(L, 60)
	ck("the edge of an attack knocks him back too", touched > 20 and soft.is_empty(), "%d hits, %s" % [touched, soft])
	var got := []
	for wait in [1, 20]:
		_ready_(L); _ax(5, 1.0); _go(L, wait); var p0: float = h.pos.x; L.strike(j, h, _atk(10, 40, 30, 60), -1, h._mid()); _go(L, 12); got.append([h.shield > 45.0, absf(h.pos.x - p0) < .05]); _ax(5, 0.0); _go(L, 40)
	ck("powershield: just in time costs nothing", got[0][0] and got[0][1] and not got[1][0], str(got))
	_ready_(L); _jake(L, 3.0); j.act("scene", "idle"); j.draw_pose(.016, 0.0); _ax(5, 1.0); _go(L, 1)
	var mi := MeshInstance3D.new(); L.world.add_child(mi); L.bullets.append({"p": h._mid() + Vector2(1.6, 0), "v": Vector2(-17, 0), "by": j, "n": mi, "life": 1.8, "atk": _atk(4, 20, 10, 20)}); _go(L, 4)
	ck("powershield sends a shot back", L.bullets.size() == 1 and L.bullets[0].by == h and L.bullets[0].v.x > 0.0 and h.shield > 45.0, "%d" % L.bullets.size()); _ax(5, 0.0); L.bullets = []; mi.queue_free()
	_ready_(L); _jake(L, 7.0); j.pos = Vector2(-2.2, 0); j.face = -1; L.drop_item(j); _jake(L, 4.0); h.pos = Vector2(L.item.x - .9, 0); h.face = 1; _btn(0, true); _go(L, 3); _btn(0, false); ck("A beside the ball picks it up", L.holding(h), str(L.item.held != null if L.item else null)); _go(L, 6)
	_btn(0, true); _go(L, 2); _btn(0, false); ck("A again throws it", L.item != null and L.item.by == h and L.item.held == null, h.st); _go(L, 50); ck("and it goes off on Jake", j.pct > 0.0 and L.item == null, "%.0f%%" % j.pct)
	_go(L, 60); _ready_(L); _jake(L, -2.2); L.drop_item(j); _jake(L, 2.0); h.pos = Vector2(L.item.x - .9, 0); h.face = 1; _btn(0, true); _go(L, 3); _btn(0, false); _go(L, 6); _btn(0, true); _go(L, 2); _btn(0, false)
	for i in 30:
		if L.item and L.item.by == h and absf(L.item.x - j.pos.x) < 1.6: j.cmd.press("attack")
		_go(L, 1)
		if L.holding(j): break
	ck("pressing attack as it arrives catches it", L.holding(j) and j.pct == 0.0, "%s %.0f%%" % [j.st, j.pct])
	L.clear_item(); _go(L, 40)
	# ledge attack, ledge roll, get-up attack
	var hang := func() -> void: _ready_(L); h.pos = Vector2(9.5, 1.2); h.ground = false; h._air("fall"); _go(L, 40)
	hang.call(); _jake(L, 7.4); _btn(0, true); _go(L, 2); _btn(0, false); _go(L, 60)
	ck("ledge attack: climbs and kicks", j.pct > 0.0 and h.ground and h.ledge == 0, "%.0f%% %s %s" % [j.pct, h.st, h.pos])
	hang.call(); _jake(L, 7.0); h.cmd.press("dodge"); _go(L, 30); var mid: String = h.st; _go(L, 30)
	ck("ledge roll: up and on into the stage, unhurt", mid == "ledgeroll" and h.st == "idle" and h.ground and h.pos.x < 6.2, "%s then %s %s" % [mid, h.st, h.pos])
	for side in [1.0, -1.0]:
		_ready_(L); _jake(L, h.pos.x + side * 1.0); h.act("down"); h.ground = true; _go(L, 24); _btn(0, true); _go(L, 2); _btn(0, false); _go(L, 40)
		ck("get-up attack hits him %s" % ("in front" if side > 0.0 else "behind"), j.pct > 0.0 and h.st == "idle", "%.0f%% %s" % [j.pct, h.st])
	_tech2(L)
func _tap_shield(L) -> void: _ax(5, 1.0); _go(L, 1)
func _tech2(L) -> void:
	var h = L.hero; var j = L.jake
	_air_grabs(L)
	_air_rules(L)
	_swift(L)
	_feel(L)
	_feel2(L)
	_strings(L)
	_techs(L)
	_feints(L)
	_masks(L)
	var moved := []
	for tap in [false, true]:
		_ready_(L, 0.0); L.strike(j, h, _atk(12, 40, 20, 20), 1, h._mid()); var x0: float = h.pos.x
		for i in 3:
			if tap: _ax(0, -1.0)
			_go(L, 1); _ax(0, 0.0); _go(L, 1)
		moved.append(h.pos.x - x0); _go(L, 60)
	ck("smash DI shifts him in the freeze", moved[1] < moved[0] - .5, "%.2f %.2f" % moved)
	_ready_(L, 0.0); _jake(L, 1.0); h.face = 1; _btn(10, true); _go(L, 10); _btn(10, false); var t0: int = h.held_t
	for i in 6: j.cmd.press("attack"); _go(L, 2)
	ck("mashing wears a grab down", h.st in ["hold", "pummel"] and h.held_t - t0 >= 30 or j.st != "held", "%s %d" % [h.st, h.held_t - t0]); _go(L, 200)
	_ready_(L, 0.0); h.attack("nair"); var len: float = h.frames.get_animation("nair").length * 60.0; h.ground = false; h.pos = Vector2(0, .05); h.vel = Vector2(0, -6); h.cf = len - 5.0; _go(L, 1); ck("auto-cancel: late in an aerial, no lag", h.st == "land" and h.landlag == 4.0, "%s %.0f" % [h.st, h.landlag])
	var ys := []; var dm := []
	for v in [0.0, -.5]:
		_ready_(L, 0.0); _jake(L, 7.0); _push(L, .7, 16); _ax(1, v); _go(L, 4); _btn(0, true); _go(L, 2); var top := -9.0
		for i in 14: _go(L, 1); h.draw_pose(.016, 0.0); top = maxf(top, h.rig.pts.RF.y)
		ys.append(top); dm.append(h.angle); _btn(0, false); _go(L, 30)
	ck("tilt aimed up reaches higher", dm == [0, 1] and ys[1] > ys[0] + .08, "%s %.2f %.2f" % [dm, ys[0], ys[1]])
	var st := []
	for duck in [false, true]:
		_ready_(L, 0.0); if duck: _ax(1, 1.0)
		_go(L, 4); L.strike(j, h, _atk(10, 40, 40, 60), 1, h._mid()); st.append(h.stun); _go(L, 90)
	ck("crouch cancel", st[1] < st[0] * .8, "%.1f %.1f" % st)
	var pu := []
	for v in [false, true]:
		_ready_(L, 0.0); _btn(3, true); _go(L, 12); _btn(3, false); h.dodge_cd = 99
		if v: _tap_shield(L)
		_go(L, 1); L.strike(j, h, _atk(10, 40, 40, 60), 1, h._mid()); pu.append(h.push.length()); _go(L, 90)
	ck("V-cancel takes a little off", pu[1] < pu[0] * .97, "%.2f %.2f" % pu)
	_ready_(L, 0.0); _jake(L, 7.0); _btn(0, true); _go(L, 2); _btn(0, false); _go(L, 7); _tap_shield(L); _go(L, 2); ck("jab cancel into the shield", h.st == "guard", "%s %s" % [h.st, h.move])
	_ready_(L, 0.0); h.act("down"); _go(L, 14); L.strike(j, h, _atk(4, 40, 10, 10), 1, h._mid()); _go(L, 8); var r1: String = h.st; _go(L, 24); ck("a weak hit on the floor locks him", r1 == "reset" and h.st == "getup" and h.inv == 0, "%s then %s inv %d" % [r1, h.st, h.inv])
	_ready_(L, -2.0); _jake(L, 7.0); _ax(0, 1.0); _go(L, 4); _ax(0, -.45); _go(L, 3); var mx: float = h.pos.x; _ax(0, -1.0); _go(L, 12)
	ck("moonwalk: slides back, still facing forward", h.moon and h.face == 1 and h.pos.x < mx - .3, "%s %d %.2f" % [h.st, h.face, h.pos.x - mx])
	_ready_(L, 7.4); _ax(0, 1.0); _go(L, 5); _ax(0, 0.0); _go(L, 14); ck("teeter: let go by the edge and stop on it", h.ground and h.pos.x <= 8.61 and h.st == "idle", "%s %.2f" % [h.st, h.pos.x])
	_ready_(L, 0.0); h.plat = 1; h.pos = Vector2(-2.8, 2.75); h.act("land", "land"); h.landlag = 20.0; h.vel = Vector2(8, 0); _go(L, 3); ck("ledge cancel: slide off, lag gone", h.st == "air", "%s %s" % [h.st, h.pos])
	_ready_(L, -6.0); _jake(L, 7.0); _ax(0, 1.0); _go(L, 14); _btn(0, true); _go(L, 2); _btn(0, false); var mv1: String = h.move; _btn(10, true); _go(L, 2); ck("boost grab out of a dash attack", mv1 == "dashatk" and h.st == "grab" and h.vel.x > 3.0, "%s %s %.1f" % [mv1, h.st, h.vel.x])
	_ready_(L, 0.0); _jake(L, 7.0); h.face = 1; _ax(0, -1.0); _go(L, 1); _ax(0, 0.0); _go(L, 12); ck("flick back and let go = turn on the spot", h.face == -1 and h.st == "idle" and absf(h.pos.x) < .6, "%d %s %.2f" % [h.face, h.st, h.pos.x])
	for roll in [false, true]:
		_ready_(L, -4.0); _jake(L, 7.0); j.pos = Vector2(-4.8, 0); j.face = 1; L.drop_item(j); _jake(L, 7.0); h.pos = Vector2(L.item.x - .9, 0); _btn(0, true); _go(L, 3); _btn(0, false); _go(L, 8)
		if roll: _ax(0, 1.0); _ax(4, 1.0); _go(L, 2)
		else: _btn(3, true); _go(L, 1)
		_btn(0, true); _go(L, 2); ck("%s: the ball goes, he keeps moving" % ("glide toss" if roll else "jump-cancel throw"), L.item != null and L.item.by == h and h.st == "toss", "%s" % h.st); _btn(0, false); _go(L, 60)
	_ready_(L, 0.0); _jake(L, 7.0); _ax(5, 1.0); _go(L, 8); _btn(0, true); _go(L, 2); ck("A in the shield grabs", h.st == "grab", h.st); _btn(0, false)
	_ready_(L, 0.0); _ax(5, 1.0); _go(L, 14); _ax(5, 0.0); _go(L, 2); var g1: String = h.st; _btn(3, true); _go(L, 2); ck("shield drop lag, a jump gets out", g1 == "gdrop" and h.st in ["squat", "air"], "%s %s" % [g1, h.st])
	_ready_(L, -4.0); h.plat = 1; h.pos = Vector2(-4.0, 2.75); _ax(5, 1.0); _go(L, 8); _ax(1, .5); _go(L, 8); ck("shield drop through a platform", h.pos.y < 2.7 and h.st == "air", "%s %.2f" % [h.st, h.pos.y])
	_ready_(L, 0.0); _ax(5, 1.0); _go(L, 14); h.shield = 4.0; var p0: float = h.pct; L.strike(j, h, _atk(8, 40, 20, 30), 1, h.pos + Vector2(0, .1)); ck("a worn shield can be poked", h.pct > p0, "%s %.0f" % [h.st, h.pct]); _go(L, 60)
	_ready_(L, 0.0); _jake(L, 7.0); _ax(5, 1.0); _go(L, 1); L.strike(j, h, _atk(8, 40, 20, 30), 1, h._mid()); _go(L, 6); _btn(0, true); _go(L, 3); ck("powershield cancel: A jabs at once", h.st == "attack" and h.move == "jab1", "%s %s" % [h.st, h.move]); _btn(0, false)
	_ready_(L, 0.0); _ax(5, 1.0); _go(L, 8); h.shield = .5; var up := 0.0
	for i in 200: _go(L, 1); up = maxf(up, h.pos.y)
	ck("a broken shield throws him up", up > 1.0 and h.ground, "%.1f %s" % [up, h.st]); _reset(L)

# staged moments
func _staged(L) -> void:
	L.cut.done_now(); _go(L, 150); var h = L.hero; var j = L.jake
	_reset(L); j.pos.x = 2.5; j.st = "idle"; j.face = -1; j.attack("gun"); _go(L, 20); print(j.st, j.move, j.cf); await shot("s01_aim"); _go(L, 14); await shot("s02_shot"); _go(L, 8); await shot("s03_shot")
	_reset(L); j.pos.x = 1.0; _ax(0, .9); _btn(0, true); for i in 5: _go(L, 10); print(h.st, " ", h.move, " ", h.cf, " ", h.pos, " ", h.charge); 
	await shot("s04_charge"); _btn(0, false); for i in 4: _go(L, 3); await shot("s05_%d" % i)
	_reset(L); _ax(5, 1.0); _go(L, 40); await shot("s06_guard"); j.pos.x = -1.6; j.face = -1; j.st = "idle"; j.attack("fsmash"); _go(L, 24); await shot("s07_guardhit")
	_reset(L); j.pos.x = -1.0; h.meter = 100.0; _btn(9, true); _go(L, 24); await shot("s08_power"); _go(L, 10); await shot("s09_power")
	_btn(9, false); _go(L, 50); h.attack("rise"); h.ground = false; _go(L, 12); await shot("s10_rise")
	_reset(L); j.pos.x = 0.5; j.act("power"); _go(L, 34); await shot("s11_jakepower"); _go(L, 30); j.attack("guns2"); _go(L, 30); await shot("s12_guns2")
	_reset(L); h.pos.x = 5.0; h.pct = 160.0; j.pos.x = 3.6; j.face = 1; j.st = "idle"; j.attack("fsmash"); _go(L, 26); await shot("s13_smashed"); _go(L, 10); await shot("s14_fly"); _go(L, 14); await shot("s15_fly"); _go(L, 14); await shot("s16_ko")
	_go(L, 100); await shot("s17_back"); L.jake.stocks = 1; L.jake.pct = 150.0; _reset(L); L.jake.pos.x = -1.6; L.jake.st = "idle"; _ax(0, 1.0); _btn(0, true); _go(L, 40); _btn(0, false); _go(L, 8); await shot("s18_finish"); _go(L, 60); await shot("s19_fly"); _go(L, 60); await shot("s20_game"); _go(L, 160); await shot("s21_win"); _go(L, 260); await shot("s22_over")

# the four specials close up: DIR 0 fight spec
func _spec(L) -> void:
	L.cut.done_now(); _go(L, 150); L.set_meta("scale", 1.0); var h = L.hero
	for q in ["puke", "glob", "rise", "puddle"]:
		_reset(L); h.face = 1; L.jake.pos.x = -.6 if q == "puke" else 1.6; L.jake.act("idle"); L.brain.t = 9999; L.brain.plan = "none"; _btn(2, true); h.attack(q)
		for i in 14: _go(L, 4); await shot("%s_%02d" % [q, i]) if OS.get_environment("Q") in ["", q] else null
		_btn(2, false); _go(L, 100); L.puke.clear()
func _au_reset(L, au, jk) -> void:
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets = []; L._clear_beams(); L.puke.clear(); L.clear_item()
	for b in L.fighters:
		b.st = "idle"; b.f = 0.0; b.rate = 1.0; b.move = ""; b.mv = {}; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.ground = true; b.plat = 0; b.inv = 0; b.hidden = false; b.pct = 0.0; b.stocks = 3; b.charge = -1.0; b.used = {}; b.stun = 0.0; b.hit_by = null; b.powered = 0.0; b.act("idle")
	au.pos = Vector2(-2.4, 0); au.face = 1; au.jumps = 1
	jk.pos = Vector2(1.8, 0); jk.face = -1; jk.jumps = 1
	L.phase = "fight"; L.slow = 1.0; L.slow_t = 0.0
	_go(L, 6)
func _au_go(L, ticks: int, every := 2) -> void:
	for i in ticks:
		L.tick(DT)
		if (i % every == every - 1) and DisplayServer.get_name() != "headless":
			var nm := "a%05d" % _au_n
			await shot(nm)
			_au_clocks.append(L.clock)
			_au_n += 1
func _au_has(L, from: int, n: String) -> bool:
	for e in L.snd_events.slice(from):
		if e[1] == n: return true
	return false
func _au_seat(L, seats: Array) -> void:
	for b in L.fighters:
		b.rig.queue_free(); b.queue_free()
	L.fighters = []; L.bullets = []; L.winners = []; L.final_ko = false
	L.begin("coop" if seats.size() == 1 else "ffa", seats)
	L.snd_log = true; L.end_t = 0.0; L.finished = false; L.set_meta("scale", 1.0)      # clock keeps running: one timeline for the QA video + its audio mix
	_go(L, 140)
# AUTORI SMASH as hero: every move's sfx, the taunt takes, hurt / ko / power voice and the win / lose stings.
# Env QA_SHOTS=0 or headless: checks only (no frames). Frames go to OUT/a%05d.jpg + audio_events.json for the QA video.
func _autori(L) -> void:
	_au_clocks = []; _au_n = 0
	_au_seat(L, [{"who": "autori", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}])
	var au = L.hero; var jk = L.jake; var t0: float
	var hc: Dictionary = preload("res://scripts/fight/moves_hero.gd").clips(); var off := []
	for k in hc: if not au.C.has(k) or au.C[k].get("hit", []).size() != hc[k].get("hit", []).size() or str(au.C[k].get("vel", [])) != str(hc[k].get("vel", [])) or au.C[k].get("end", 0) != hc[k].get("end", 0): off.append(k)
	ck("autori has the vaquero's moveset, move for move", off.is_empty() and au.C.size() == hc.size() + 1 and au.ST.run == preload("res://scripts/fight/moves_hero.gd").STATS.run and au.ST.weight == 96.0, "%s %d/%d" % [off, au.C.size(), hc.size()])
	ck("autori is the hero", au.who == "autori" and jk.who == Roster_.BOSS and L.phase == "fight", "%s vs %s %s" % [au.who, jk.who, L.phase])
	L.brain.off = true
	var scenes: Array = [
		["TAUNT", func(): au.act("taunt"), 54, ["autori_v_taunt"]],
		["TAUNT 2", func(): au.act("taunt"), 54, ["autori_v_taunt"]],
		["TAUNT 3", func(): au.act("taunt"), 54, ["autori_v_taunt"]],
		["NEUTRAL X - BRING IT UP", func(): au.attack("puke"), 50, []],
		["SIDE X - THE GLOB", func(): au.attack("glob"), 40, []],
		["UP X - ROCKET UP", func(): au.attack("rise"), 46, ["autori_v_arriba"]],
		["DOWN X - PUDDLE", func(): au.attack("puddle"), 44, ["autori_v_ijole"]],
		["FSMASH", func(): au.attack("fsmash"), 48, ["autori_v_ole"]],
		["USMASH", func(): au.attack("usmash"), 40, ["autori_v_upa"]],
		["POWER UP", func(): au.meter = 100.0; au.act("power"), 40, ["autori_v_aguas"]],
		["HURT", func(): jk.attack("jab1"), 30, ["autori_v_ay"]],
	]
	for sc in scenes:
		_au_reset(L, au, jk)
		if sc[0] == "HURT": jk.pos = Vector2(au.pos.x + 0.85, 0); jk.face = -1
		var from: int = L.snd_events.size()
		(sc[1] as Callable).call()
		await _au_go(L, int(sc[2]))
		var got: Array = []
		for want in sc[3]:
			if _au_has(L, from, want): got.append(want)
		ck("autori audio: %s" % sc[0], got.size() == (sc[3] as Array).size(), "played %s" % str(got))
	# lose: last stock, alone against Jake -> KO voice, then the sad-trumpet lose sting at the bow
	_au_reset(L, au, jk); var from2: int = L.snd_events.size()
	au.stocks = 1; L._ko(au)
	await _au_go(L, 260)      # bow at end_t 1.9 s + room for the full SoulX lose sting
	ck("autori audio: KO voice", _au_has(L, from2, "autori_v_ko"), str(L.snd_events.slice(from2)))
	ck("autori audio: LOSE sting", _au_has(L, from2, "autori_lose") and L.result == "lose", "result %s" % L.result)
	# win (coop ending): Jake's last stock -> mariachi win sting at the bow
	_au_seat(L, [{"who": "autori", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}])
	au = L.hero; jk = L.jake; L.brain.off = true; _au_reset(L, au, jk); var from3: int = L.snd_events.size()
	jk.stocks = 1; L._ko(jk)
	await _au_go(L, 260)
	ck("autori audio: WIN sting", _au_has(L, from3, "autori_win") and L.result == "win", "result %s" % L.result)
	# win (versus ending, _ending_vs): same sting path for non-coop modes
	_au_seat(L, [{"who": "autori", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}, {"who": "jake", "dev": Pad_.CPU, "team": 1, "seat": 1, "skin": 0}])
	au = L.hero; jk = L.jake; if L.brains.size() > 0: L.brains[0].off = true
	_au_reset(L, au, jk); var from4: int = L.snd_events.size()
	jk.stocks = 1; L._ko(jk)
	await _au_go(L, 260)
	ck("autori audio: WIN sting (versus ending)", _au_has(L, from4, "autori_win") and L.result == "win", "result %s" % L.result)
	if _au_clocks.size() > 0:
		var js := {"fps": 30, "frames": _au_clocks.size(), "clocks": _au_clocks, "events": L.snd_events}
		var fh := FileAccess.open(out + "/audio_events.json", FileAccess.WRITE)
		if fh: fh.store_string(JSON.stringify(js)); fh.close()
		print("autori frames ", _au_clocks.size(), " events ", L.snd_events.size())
func _ma_reset(L, mx: float, mface: int, jx: float, jface: int) -> void:
	L.brain.off = true
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets = []
	for b in L.fighters:
		b.st = "idle"; b.f = 0.0; b.rate = 1.0; b.move = ""; b.mv = {}; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.ground = true; b.plat = 0; b.inv = 0; b.hidden = false; b.pct = 0.0; b.stocks = 3; b.charge = -1.0; b.used = {}; b.stun = 0.0; b.hit_by = null; b.powered = 0.0; b.gift_to = null; b.gift_phase = ""; b.gift_f = 0.0; b.did = {}; b.cmd = b.Cmd.new(); b.act("idle")
	L.clear_gift()
	var mm = L.hero; var jk = L.jake
	mm.pos = Vector2(mx, 0.0); mm.face = mface; mm.jumps = 1
	jk.pos = Vector2(jx, 0.0); jk.face = jface; jk.jumps = 1
	L.phase = "fight"; L.slow = 1.0; L.slow_t = 0.0; L.words = []
	_go(L, 4)
	L.camera.track(1.0, true)
# Trashy Mama side B (Cry for Ice Cream): she sobs; a foe in range is forced to rush over and hand her a cone; she
# takes it, yells at him and the yell blasts him back. Out of range nobody comes and she just cries it out.
# The AI brain is off (the forced gift state is what moves Jake). Frames go to OUT/a%05d.jpg + audio_events.json.
func _mamass(L) -> void:
	_au_clocks = []; _au_n = 0
	_au_seat(L, [{"who": "mama", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}])
	var mm = L.hero; var jk = L.jake; L.brain.off = true
	ck("mama is the hero and Jake is held still", mm.who == "mama" and jk.who == Roster_.BOSS and L.phase == "fight", "%s vs %s %s" % [mm.who, jk.who, L.phase])
	# [label, mama x, mama face, jake x, ticks to capture, expect gift]
	var scenes: Array = [
		["mid range", -2.6, 1, 3.0, 110, true],
		["close range", -1.2, 1, 2.2, 110, true],
		["out of range", -4.6, 1, 4.6, 90, false],
		["mirrored", 2.4, -1, -3.0, 110, true],
		["max range", -3.0, 1, 3.5, 110, true],
	]
	for sc in scenes:
		_ma_reset(L, sc[1], sc[2], sc[3], -int(sc[2]))
		var from: int = L.snd_events.size()
		var gift_seen := false; var offered := false; var yelled := false; var knocked := false; var moved := false
		var min_sep := 99.0; var offer_wait := 0; var move_frames := 0; var blast := 0.0; var hit_x := 0.0
		var jx0: float = jk.pos.x
		mm.attack("sspec")
		for i in int(sc[4]):
			L.tick(DT)
			if mm.st == "attack" and mm.move == "sspec": move_frames += 1
			if jk.st == "gift": gift_seen = true
			if jk.st == "gift" and jk.gift_phase == "offer":
				offered = true
				min_sep = minf(min_sep, absf(jk.pos.x - mm.pos.x))      # he must stop clear of her, not in her face
				if not yelled: offer_wait += 1                          # frames he holds the cone out before she yells
			if mm.clip == "sspec_yell": yelled = true
			if yelled and jk.st in ["hurt", "tumble"]:
				knocked = true
				if hit_x == 0.0: hit_x = jk.pos.x
			if absf(jk.pos.x - jx0) > 1.5: moved = true
			if hit_x != 0.0: blast = maxf(blast, absf(jk.pos.x - hit_x))      # how far the yell pushed him from where he stood
			if (i % 2) == 1 and DisplayServer.get_name() != "headless":
				var nm := "a%05d" % _au_n
				await shot(nm)
				_au_clocks.append(L.clock)
				_au_n += 1
		var ctrl: bool = not (mm.st == "attack" and mm.move == "sspec")      # control back within the 175 frames, hit or miss
		if bool(sc[5]):
			ck("mama side B (%s): cries, Jake stops clear of her and holds out a cone, she yells right then and knocks him back with sound (whole move <= 175 frames, then control back)" % sc[0], gift_seen and offered and min_sep >= 1.7 and offer_wait >= 1 and offer_wait <= 10 and yelled and knocked and jk.pct >= 10.0 and move_frames > 0 and move_frames <= 175 and ctrl and blast <= 3.2 and _au_has(L, from, "mama_cry") and _au_has(L, from, "mama_yell") and _au_has(L, from, "hit_h"),
				"gift=%s offer=%s sep=%.2f hold=%d frames=%d ctrl=%s yell=%s knocked=%s blast=%.2fm jake=%.0f%% moved=%s" % [gift_seen, offered, min_sep, offer_wait, move_frames, ctrl, yelled, knocked, blast, jk.pct, moved])
		else:
			ck("mama side B (%s): nobody in range, she just cries and nobody is knocked back" % sc[0], not gift_seen and not yelled and jk.pct == 0.0 and absf(jk.pos.x - jx0) < 0.2 and ctrl and move_frames <= 175 and _au_has(L, from, "mama_cry") and not _au_has(L, from, "mama_yell"),
				"gift=%s ctrl=%s frames=%d yell=%s jake=%.0f%% dx=%.2f" % [gift_seen, ctrl, move_frames, yelled, jk.pct, jk.pos.x - jx0])
	# a pulled foe hit on the way to her: fine if the move ends early - no yell, no stuck cone, control comes back
	_ma_reset(L, -2.6, 1, 3.0, -1)
	var from2: int = L.snd_events.size()
	mm.attack("sspec")
	for i in 30:
		L.tick(DT)
		if jk.st == "gift" and jk.gift_phase == "run" and jk.gift_f >= 2.0: break
	var in_run: bool = jk.st == "gift" and jk.gift_phase == "run"
	var run_frames := 0; var yl2 := false
	for i in 90:
		if i == 0: L.strike(mm, jk, _atk(8, 20, 10, 20), 1, jk._mid())
		L.tick(DT)
		if mm.st == "attack" and mm.move == "sspec": run_frames += 1
		if mm.clip == "sspec_yell": yl2 = true
	var ctrl2: bool = not (mm.st == "attack" and mm.move == "sspec")
	ck("mama side B: a foe hit while running to her ends the move early - no yell, no stuck cone, control back", in_run and not yl2 and ctrl2 and run_frames <= 175 and not _au_has(L, from2, "mama_yell") and L.gifts.is_empty() and jk.gift_to == null,
		"run=%s yell=%s ctrl=%s frames=%d gifts=%d gift_to=%s" % [in_run, yl2, ctrl2, run_frames, L.gifts.size(), str(jk.gift_to)])
	L.clear_gift()
	if _au_clocks.size() > 0:
		var js := {"fps": 30, "frames": _au_clocks.size(), "clocks": _au_clocks, "events": L.snd_events}
		var fh := FileAccess.open(out + "/audio_events.json", FileAccess.WRITE)
		if fh: fh.store_string(JSON.stringify(js)); fh.close()
		print("mamass frames ", _au_clocks.size(), " events ", L.snd_events.size())
func _jeffb(L) -> void:
	_au_clocks = []; _au_n = 0
	_au_seat(L, [{"who": "jeff", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}])
	var jf = L.hero; var jk = L.jake; L.brain.off = true
	ck("jeff is the hero", jf.who == "jeff" and L.phase == "fight", "%s vs %s %s" % [jf.who, jk.who, L.phase])
	_au_reset(L, jf, jk)
	L.words = []
	var from: int = L.snd_events.size()
	jf.attack("neutral")
	var beam_at := -1; var hit_at := -1; var pose := ""
	var rh_fwd := 0.0; var lh_hip := 0.0; var hand_up := 0.0
	for i in 36:
		if i == 2: jf.cmd.press("special")      # tapped again: fires the charge shot at once
		L.tick(DT)
		if beam_at < 0 and L.beams.size() > 0: beam_at = i + 1
		if hit_at < 0 and jk.pct > 0.0: hit_at = i + 1
		if i == 7:
			var rh: Vector3 = jf.rig.pts.get(jf.nm("RH"), Vector3.ZERO); var lh: Vector3 = jf.rig.pts.get(jf.nm("LH"), Vector3.ZERO)
			rh_fwd = (rh.x - jf.pos.x) * jf.face; lh_hip = Vector2(lh.x - jf.pos.x, lh.y - (jf.pos.y + 1.02)).length()
			var hi: int = jf.rig._b("hand_r"); var wp: Vector3 = jf.rig.sk.global_transform * (jf.rig.G[hi] as Transform3D).origin
			hand_up = (rh - wp).normalized().y
			var ei: int = jf.rig._b("lowerarm_r"); var ep: Vector3 = jf.rig.sk.global_transform * (jf.rig.G[ei] as Transform3D).origin
			var kv := (rh - wp).normalized(); var fv := (wp - ep).normalized()
			pose = "rh_fwd=%.2f lh_hip=%.2f hand_up=%.2f kf=%.2f ku=%.2f ff=%.2f fu=%.2f rh=%s lh=%s" % [rh_fwd, lh_hip, hand_up, kv.x * jf.face, kv.y, fv.x * jf.face, fv.y, str(rh), str(lh)]
		if DisplayServer.get_name() != "headless" and i in [2, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 20, 26, 32, 40]:
			await shot("j%02d" % (i + 1))
	ck("jeff neutral B fires rainbow beam from right wrist", beam_at == 8, "beam at frame %d" % beam_at)
	ck("jeff neutral B beam hits Jake across the stage", hit_at > 0 and jk.pct >= 8.0, "hit frame %d pct %.1f" % [hit_at, jk.pct])
	ck("jeff neutral B pose: right arm out, left hand on hip", rh_fwd > 0.55 and lh_hip < 0.65, pose)
	ck("jeff neutral B wrist: hand cocked up at the wrist, palm pushed forward", hand_up > 0.8, pose)
	ck("jeff neutral B plays the 'I am Jeff' voice + beam sfx", _au_has(L, from, "rainbow_beam") and _au_has(L, from, "jeff_v_iamjeff"), str(L.snd_events.slice(from)))
	# whiff length (Jake behind him, no hitlag): how many frames the move locks him
	_au_reset(L, jf, jk)
	jk.pos = Vector2(-4.0, 0.0)
	for i in 4: L.tick(DT)
	jf.attack("neutral")
	var n_whiff := 0
	for i in 60:
		if i == 2: jf.cmd.press("special")
		L.tick(DT)
		if jf.st == "attack": n_whiff = i + 1
	ck("jeff neutral B tapped twice lasts 52 frames", n_whiff == 52, "attack ticks %d" % n_whiff)
	# held: it charges to full, says so, and the big shot hits far harder
	L._clear_beams(); _au_reset(L, jf, jk); jk.pos = Vector2(3.0, 0.0); jk.pct = 0.0
	for i in 4: L.tick(DT)
	var from2: int = L.snd_events.size()
	jf.attack("neutral")
	for i in 130: L.tick(DT)
	ck("jeff neutral B held charges to full and waits", jf.st == "attack" and jf.pat_charge >= 0.99 and L.beams.is_empty() and _au_has(L, from2, "jeff_v_max"), "%s charge %.2f %s" % [jf.st, jf.pat_charge, str(L.snd_events.slice(from2))])
	jf.cmd.press("special")
	for i in 20: L.tick(DT)
	ck("jeff neutral B full shot does 28% and uses up the charge", jk.pct >= 27.0 and jk.pct <= 29.0 and jf.pat_charge < 0.01, "pct %.1f charge %.2f" % [jk.pct, jf.pat_charge])
	print("JEFFB %s" % L.qa_info())
	L._clear_beams()
	# the neutral combo: two slaps and then as many as the button asks for, the fifth of them ending it
	var minds: Array = L.brains; var pad = L.pads[L.jake.slot]; L.brains = []; L.pads[L.jake.slot] = null      # he just stands there: on his own he would run straight back in
	for at in [0.5, 1.0, 1.3]:
		for pc in [0.0, 120.0]:
			_au_reset(L, L.hero, L.jake); L.hero.pos = Vector2(0, 0); L.hero.face = 1; L.jake.pos = Vector2(at, 0); L.jake.face = -1; L.jake.pct = pc
			L.hero.attack("jab1"); var said := ["jab1"]; var took := 0; var lp: float = pc; var loose := false; var after := 0
			for i in 200:
				if i % 7 == 0: L.hero.cmd.press("attack")
				L.jake.cmd.stick = Vector2.ZERO; L.jake.cmd.buf = {}
				await _au_go(L, 1)
				if L.hero.move != "" and L.hero.move != said[-1]: said.append(L.hero.move)
				if L.jake.pct != lp:
					if L.hero.move in ["jab3", "jab4"]:
						took += 1
						if absf(L.jake.pct - lp - 2.0) > .01: loose = true      # two percent each
					lp = L.jake.pct
				if took in range(1, 5) and not L.jake.st in ["hurt", "tumble"]: loose = true
				if took >= 5: after += 1
			ck("jeff combo from %.1f m at %d%%: 2 slaps, 5 mashed ones of 2%% that hold, then out of reach" % [at, pc], took == 5 and not loose and said.slice(0, 5) == ["jab1", "jab2", "jab3", "jab4", "jab3"] and after > 60 and L.hero.move in ["jab3", "jab4"], "%d hits, loose %s, %.2f m apart, %s %s" % [took, loose, absf(L.jake.pos.x - L.hero.pos.x), L.jake.st, said.slice(0, 5)])
	ck("jeff flurry: laughing", L.hero.rig.jaw > .3, "jaw %.2f" % L.hero.rig.jaw)
	await _au_go(L, 40); ck("jeff flurry: stops when the mashing stops", L.hero.st != "attack", "%s %s" % [L.hero.st, L.hero.move])
	_au_reset(L, L.hero, L.jake); L.hero.pos = Vector2(0, 0); L.hero.face = 1; L.jake.pos = Vector2(1.0, 0); L.jake.pct = 0.0; L.hero.attack("jab3"); var first := 0
	for i in 12:
		await _au_go(L, 1)
		if first == 0 and L.jake.pct > 0.0: first = i + 1
	_au_reset(L, L.hero, L.jake); L.jake.pos.x = 9.0; L.hero.attack("jab3"); var long := 0
	while L.hero.st == "attack" and long < 60: await _au_go(L, 1); long += 1
	L.hero.attack("jab3"); var on := []; var lit := false
	for i in 40:
		L.hero.cmd.press("attack"); await _au_go(L, 1); var now: bool = not L.hero.hitbox.live().is_empty()
		if now and not lit: on.append(i)
		lit = now
	L.brains = minds; L.pads[L.jake.slot] = pad; ck("jeff flurry: hits on frame 2, 16 in all, 14 a slap when mashed", first == 2 and long - 1 == 16 and on.size() >= 3 and on[1] - on[0] == 14 and on[2] - on[1] == 14, "hit %d, alone %d, hits at %s" % [first, long - 1, on])
	_au_reset(L, L.hero, L.jake); L.hero.pos = Vector2(0, 0); L.hero.face = 1; L.jake.pos = Vector2(1.2, 0); L.jake.face = -1; L.jake.pct = 0.0
	L.hero.attack("fsmash"); var back := 0.0; var reach := 0.0
	for i in 40:
		await _au_go(L, 1)
		var x: float = (L.hero.rig.pts["RH"] as Vector3).x - L.hero.pos.x      # hand ahead (+) or behind (-) of him
		if L.hero.cf >= 9.0 and L.hero.cf <= 11.0: back = minf(back, x)
		if L.hero.cf >= 13.0 and L.hero.cf <= 16.0: reach = maxf(reach, x)
	ck("jeff side smash: arm wound far back, then thrown far forward", back < -.45 and reach > .6, "back %.2f, out %.2f m" % [back, reach])
	ck("jeff side smash: the lunging slap lands", L.jake.pct >= 14.0, "pct %.1f" % L.jake.pct)


# ---------- Jake's rapid jab (user numbers): jab 1 hits on frame 2; holding or tapping attack carries it into the
# flurry, a hit every 3 frames; stop and the belly-bump finisher comes out, hitting on frame 3, 35 frames in all,
# -22 on shield. Everything is measured in ticks from the move's first frame (frame 1 = the tick it starts).
func _jab_clear(L, jf, jk, gap := 9.0) -> void:
	_btn(0, false); _ax(5, 0.0)
	_au_reset(L, jf, jk)
	if L.pad: L.pad.clear(); L.pad.reload()
	for b in [jf, jk]:
		b.cmd.buf = {}; b.cmd.held = {}; b.cmd.stick = Vector2.ZERO; b.lag = 0; b.stun = 0.0; b.shield = 50.0; b.pct = 0.0; b.inv = 0; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.act("idle")
	jf.pos = Vector2(0.0, 0.0); jf.face = 1; jk.pos = Vector2(gap, 0.0); jk.face = -1
	if L.brain: L.brain.off = true
func _jakejab(L) -> void:
	_au_clocks = []; _au_n = 0
	_au_seat(L, [{"who": "jake", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}])
	var jf = L.hero; var jk = L.jake; L.brain.off = true
	Pad_.reset("pad"); Pad_.reset("opt"); if L.pad: L.pad.reload()
	ck("jake is the hero", jf.who == "jake" and L.phase == "fight", "%s vs %s %s" % [jf.who, jk.who, L.phase])
	var pics: bool = DisplayServer.get_name() != "headless"
	# --- frame data alone, nobody in reach: no hitlag on the attack's frame clock
	_jab_clear(L, jf, jk)
	jf.attack("jab1"); var h1 := -1
	for i in 8:
		L.tick(DT)
		if h1 < 0 and jf.move == "jab1" and not jf.hitbox.live().is_empty(): h1 = i + 1
	ck("jake jab 1 hits on frame 2", h1 == 2, "hit frame %d" % h1)
	# a single tap is just the poke: no flurry, no finisher
	_jab_clear(L, jf, jk); _btn(0, true); L.tick(DT); _btn(0, false)
	var seen_tap := []
	for i in 30:
		L.tick(DT)
		if jf.move != "" and (seen_tap.is_empty() or seen_tap[-1] != jf.move): seen_tap.append(jf.move)
	ck("jake jab 1 tapped once stays a single poke", seen_tap == ["jab1"] and jf.st == "idle", str(seen_tap))
	# the flurry: hold attack and it loops, hits every 3 move frames
	_jab_clear(L, jf, jk)
	jf.attack("jab2"); _btn(0, true)
	var on := []; var lit := false
	for i in 30:
		L.tick(DT)
		var now: bool = not jf.hitbox.live().is_empty()
		if now and not lit: on.append(i + 1)
		lit = now
	var gaps := []
	for i in range(1, on.size()): gaps.append(on[i] - on[i - 1])
	ck("jake flurry hits every 3 frames while attack is held", jf.move == "jab2" and on.size() >= 8 and gaps.all(func(g): return g == 3), "hits at %s" % [on])
	# let go: the finisher comes out right away
	_btn(0, false); var fin := -1
	for i in 20:
		L.tick(DT)
		if fin < 0 and jf.move == "jab3": fin = i + 1
	ck("...let go and the finisher comes out", fin > 0 and fin <= 8, "after %d ticks" % fin)
	# finisher alone: hit on frame 3, 35 frames in all
	_jab_clear(L, jf, jk)
	jf.attack("jab3"); var f3 := -1; var long3 := 0
	while jf.st == "attack" and long3 < 80:
		L.tick(DT); long3 += 1
		if f3 < 0 and jf.move == "jab3" and not jf.hitbox.live().is_empty(): f3 = long3
	ck("jake finisher hits on frame 3 and runs 35 frames in all", f3 == 3 and long3 - 1 == 35, "hit frame %d, %d frames" % [f3, long3 - 1])
	# finisher on shield: the defender's shieldstun runs out 22 frames before Jake can act again
	_jab_clear(L, jf, jk, 1.0)
	jk.act("guard"); jk.cmd.held["dodge"] = true; jk.cmd.buf = {}; jk.shield = 50.0; jk.stun = 0.0
	jf.attack("jab3")
	var hit_i := -1; var atk_out := -1; var def_out := -1
	for i in 100:
		L.tick(DT)
		if hit_i < 0 and jk.st == "guardhit": hit_i = i
		if hit_i >= 0:
			if atk_out < 0 and jf.st != "attack": atk_out = i
			if def_out < 0 and jk.st != "guardhit": def_out = i
	ck("jake finisher lands on the shield", hit_i >= 0, "guardhit at tick %d" % hit_i)
	ck("jake finisher on shield is -22", atk_out >= 0 and def_out >= 0 and def_out - atk_out == -22, "defender free %d, attacker free %d: %+d frames" % [def_out, atk_out, def_out - atk_out])
	# the whole string on a standing victim, real pad: hold attack -> jab 1, flurry (victim held throughout), release -> finisher
	_jab_clear(L, jf, jk, 1.0)
	var moves := []; var hits := []; var prev := 0.0; var loose := false
	_btn(0, true)
	for i in 60:
		L.tick(DT)
		if jf.move != "" and (moves.is_empty() or moves[-1] != jf.move): moves.append(jf.move)
		if jk.pct != prev: hits.append([i, jf.move, snappedf(jk.pct - prev, .01)]); prev = jk.pct
		if jk.pct > 0.0 and not jk.st in ["hurt", "tumble"]: loose = true
		if pics: await shot("j%02d" % i)
	_btn(0, false)
	for i in 45:
		L.tick(DT)
		if jf.move != "" and (moves.is_empty() or moves[-1] != jf.move): moves.append(jf.move)
		if jk.pct != prev: hits.append([60 + i, jf.move, snappedf(jk.pct - prev, .01)]); prev = jk.pct
		if pics: await shot("j%02d" % (60 + i))
	var fl := hits.filter(func(q): return q[1] == "jab2"); var fg := []
	for i in range(1, fl.size()): fg.append(fl[i][0] - fl[i - 1][0])
	ck("jake rapid jab: jab 1 into the flurry, the victim held the whole time", moves == ["jab1", "jab2", "jab3"] and not loose and fl.size() >= 5 and hits[-1][1] == "jab3", "moves %s, %d hits, held %s" % [moves, hits.size(), not loose])
	ck("...the flurry lands every 3 frames plus its 4 hitlag", fg.size() >= 4 and fg.all(func(g): return g == 7), "flurry hit gaps %s (ticks), hits %s" % [fg, str(hits)])
	ck("...the finisher lands for 8%+ at the end", absf(float(hits[-1][2]) - 8.64) < .05, "finisher dealt %.2f" % float(hits[-1][2]))
	print("JAKEJAB %s" % L.qa_info())

func _perf(L) -> void:
	L.cut.done_now(); _bot(L, 3); _go(L, 200); var ti := 0; var tr := 0; var k := 0
	for i in 40:
		var a := Time.get_ticks_usec(); L.tick(DT); ti += Time.get_ticks_usec() - a; var b := Time.get_ticks_usec(); L.hero.rig.apply(L.hero.shown, DT, Vector3.ZERO); L.jake.rig.apply(L.jake.shown, DT, Vector3.ZERO); tr += Time.get_ticks_usec() - b; m.queue_redraw(); await m.get_tree().process_frame; k += 1
	for q in [["objects", Viewport.RENDER_INFO_OBJECTS_IN_FRAME], ["prims", Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME], ["draws", Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME]]: print(q[0], " main ", L.vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, q[1]), " shadow ", L.vp.get_render_info(Viewport.RENDER_INFO_TYPE_SHADOW, q[1]))
	print("tick us ", ti / k, " of which rigs ", tr / k); var by := {}
	for n in L.world.find_children("*", "MeshInstance3D", true, false) + L.world.find_children("*", "MultiMeshInstance3D", true, false):
		if not n.is_visible_in_tree(): continue
		var me: Mesh = n.mesh if n is MeshInstance3D else n.multimesh.mesh; var c: int = 1 if n is MeshInstance3D else n.multimesh.instance_count; var t := 0
		if me == null: continue
		for s in me.get_surface_count():
			if not (me is ArrayMesh): t += 100; continue
			var ix2: int = me.surface_get_array_index_len(s); t += (ix2 if ix2 > 0 else me.surface_get_array_len(s)) / 3
		by[String(n.name) + "|" + String(n.get_parent().name) + "|" + str(me.get_instance_id() % 10000)] = [t * c, c, me.get_surface_count()]
	var ks := by.keys(); ks.sort_custom(func(x, y): return by[x][0] > by[y][0])
	for q in ks.slice(0, 16): print(q, " ", by[q])
# where every second of the intro and the ends goes, small and quick: DIR 0 fight ends
func _ends(L) -> void:
	L.set_meta("scale", 1.0); L.cut.done_now(); _go(L, 150); var h = L.hero; var j = L.jake; var win: bool = OS.get_environment("LOSE") == ""
	_reset(L); var o = j if win else h; o.stocks = 1; o.pct = 170.0; (h if win else j).pos.x = 4.0; o.pos.x = 5.4; o.st = "idle"; (h if win else j).face = 1; (h if win else j).attack("fsmash"); L.brain.me.cmd.held["smash"] = false
	var n := 0
	while m.state == m.S.PLAY and n < 60: _go(L, 9); await shot("e%03d" % n); n += 1
	await shot("e999"); print(L.qa_info(), " stars ", m.run_stars, " hp ", m.hp, " won ", m.won)

# how far out the knock-out lines are, and what the camera shows there: DIR 0 fight edge
func _edge(L) -> void:
	L.cut.done_now(); _go(L, 150); L.set_meta("scale", 1.0); var h = L.hero; var Z: Rect2 = L.BLAST
	ck("knock-out lines match Melee Battlefield", absf(Z.position.x + 19.56) < .02 and absf(Z.end.x - 19.56) < .02 and absf(Z.end.y - 25.15) < .02 and absf(Z.position.y + 13.68) < .02, str(Z))
	for q in [["left", Vector2(Z.position.x + .4, 3)], ["right", Vector2(Z.end.x - .4, 3)], ["top", Vector2(0, Z.end.y - 1.4)], ["bottom", Vector2(10.5, Z.position.y - .6)]]:
		_reset(L); L.jake.pos = Vector2.ZERO; h.stocks = 3; h.hidden = false; h.pos = q[1]; h.act("scene", "fall"); for i in 60: _go(L, 1)
		if DisplayServer.get_name() != "headless": await shot(q[0]); var inside: bool = h.st != "dead" and Z.has_point(h.pos + Vector2(0, 1)); h.pos += (q[1] as Vector2 - Z.get_center()).normalized() * 3.0; h.st = "air"; h.ground = false; h.act("hurt", "tumble"); h.stun = 9.0; _go(L, 2); ck("knocked out " + q[0], inside and h.st == "dead", str(q[1]))
# every attack against Jake standing still, near to far, drawing every step (60 fps) or every third one (a slow phone)
func _probe(L, say := false) -> Dictionary:
	L.cut.done_now(); _go(L, 150); L.brain.off = true; var h = L.hero; var jk = L.jake; var out := {}
	for draws in [1, 3]:
		for q in [["jab1", 0.0], ["ftilt", 0.0], ["utilt", 0.0], ["dtilt", 0.0], ["fsmash", 0.0], ["usmash", 0.0], ["dsmash", 0.0], ["dashatk", 0.0], ["nair", .5], ["fair", .5], ["bair", .5], ["uair", .5], ["dair", .9]]:
			var row := ""
			for d in [0.05, 0.3, 0.7, 1.1, 1.5, 1.9]:
				for b in [h, jk]: b.hidden = false; b.stocks = 3; b.pct = 0.0; b.inv = 0; b.lag = 0; b.push = Vector2.ZERO; b.vel = Vector2.ZERO; b.plat = 0; b.cmd.buf = {}; b.cmd.held = {}; b.cmd.stick = Vector2.ZERO; b.act("idle"); b.ground = true
				h.pos = Vector2(-2, q[1]); h.face = 1; jk.pos = Vector2(-2 + d * (-1.0 if q[0] == "bair" else 1.0), 0); jk.face = -int(h.face)
				if q[1] > 0.0: h.ground = false; h.st = "air"; h.vel.y = 9.0
				for i in 8: L.tick(DT)      # let both be drawn where they stand
				h.pos = Vector2(-2, q[1]); h.vel = Vector2(0, 9.0 if q[1] > 0.0 else 0.0); jk.pos = Vector2(-2 + d * (-1.0 if q[0] == "bair" else 1.0), 0); jk.pct = 0.0; h.attack(q[0])
				for i in 24: L.acc = 0.0; L.tick(DT * draws)
				row += "x" if jk.pct > 0.0 else "."
			out["%s@%d" % [q[0], draws]] = row
			if say: print("%-8s %d  %s" % [q[0], draws, row])
	L.brain.off = false
	return out

# the faults of the 2026-12-27 audit, one check each
func _clean(L) -> void:
	L.clear_item(); L.bullets = []; L.puke.clear()
	for b in L.fighters: b.hidden = false; b.stocks = 3; b.pct = 0.0; b.inv = 0; b.lag = 0; b.push = Vector2.ZERO; b.vel = Vector2.ZERO; b.plat = 0; b.dodge_cd = 0; b.ledge = 0; b.ledge_cd = 0; b.cmd.buf = {}; b.cmd.last = {}; b.cmd.held = {}; b.cmd.stick = Vector2.ZERO; b.ground = true; b.act("idle")
func _glitch(L) -> void:
	L.cut.done_now(); _go(L, 150); L.brain.off = true; var h = L.hero; var j = L.jake; var both := 0
	for off in range(-1, 4):
		_clean(L); h.pos = Vector2(-.5, 0); h.face = 1; j.pos = Vector2(.5, 0); j.face = -1; _go(L, 6)
		if off >= 0: j.attack("jab1"); _go(L, off); h.attack("jab1")
		else: h.attack("jab1"); _go(L, -off); j.attack("jab1")
		_go(L, 14); if h.pct > 0.0 and j.pct > 0.0: both += 1
	ck("hits on the same frame both land", both > 0, str(both))
	_clean(L); h.pos = Vector2(3, 0); j.pos = Vector2(-5, 0); j.face = 1; _go(L, 4); j.attack("gun"); var a := []
	for i in 90:
		_go(L, 1); if L.bullets.size() == 2: h.inv = 3; a.append(L.bullets[1].p.x)
	var hang := 0; for i in range(1, a.size()): if absf(a[i] - a[i - 1]) < .01: hang += 1
	ck("a dodged shot does not stop the next", a.size() > 10 and hang == 0, "%d of %d" % [hang, a.size()])
	var back := []
	for hz in [60.0, 59.0, 90.0, 120.0]:
		_clean(L); h._air("fall"); h.ground = false; h.pos = Vector2(40, 0); var t := 0.0
		for i in 9: if h.st != "dead": L.tick(1.0 / hz)
		while h.st == "dead" and t < 5.0: L.tick(1.0 / hz); t += 1.0 / hz
		back.append(snappedf(t, .01))
	ck("back after a knock-out in the same time at any frame rate", back.min() > 1.05 and back.max() < 1.25, str(back))
	for who in [h, j]:
		for from in [Vector2(9.6, -.5), Vector2(8.7, -2.2), Vector2(9.6, -2.2)]:
			_clean(L); who.foe.pos = Vector2(-4, 0); who._air("fall"); who.ground = false; who.pos = from; var was: Vector2 = who.pos; var most := 0.0
			for i in 12: L.tick(DT); most = maxf(most, who.pos.distance_to(was)); was = who.pos
			ck("%s is pulled to the edge, not put there" % who.who, who.st == "ledge" and most < .5 and who.pos.distance_to(who.ledge_at()) < .01, "%.2f m a step" % most)
	_clean(L); h.pos = Vector2(-2, 0); j.pos = Vector2(0, 0); h.face = 1; _go(L, 3); h.attack("dashatk"); var side := true
	for i in 40: L.tick(DT); side = side and h.pos.x < j.pos.x
	ck("he does not go through him", side)
	for who in [h, j]:
		for n in ["fsmash", "usmash", "dsmash"]:      # a charge is one still pose
			_clean(L); who.pos = Vector2(-6, 0); who.foe.pos = Vector2(6, 0); who._smash(Vector2(who.face, 0) if n == "fsmash" else (Vector2(0, 1) if n == "usmash" else Vector2(0, -1))); who.cmd.held["smash"] = true; var a0 := PackedFloat32Array(); var drift := 0.0
			L.brain.off = true; h.cmd.held["smash"] = true
			for i in 45:
				who.cmd.held["smash"] = true; who.cmd.press("smash") if false else null; L.pad.down["b0"] = true; L.tick(DT)
				if i == 30: a0 = who.shown
				elif i > 30: for k in a0.size(): drift = maxf(drift, absf(who.shown[k] - a0[k]))
			L.pad.down = {}; who.cmd.held = {}; ck("%s %s charge stands still" % [who.who, n], who.charge > 25.0 and drift < .001, "charge %.0f drift %.4f" % [who.charge, drift]); _go(L, 60)
	for who in [h, j]:
		var turns := []
		for p in [0.0, 45.0, 100.0, 400.0]:
			_clean(L); who.pos = Vector2(-1, 0); who.foe.pos = Vector2(0.1, 0); who.face = 1; who.foe.face = -1; who.foe.grab_cd = 0; who.foe.pct = p; who.grab(); _go(L, 20)
			var off := 0.0; for n in ["LH", "RH"]: off = maxf(off, (who.rig.pts[n] as Vector3).distance_to((who.foe.rig.pts.PE as Vector3).lerp(who.foe.rig.pts.CH, .4)))
			if p == 0.0: ck("%s holds him by the waist" % who.who, who.st == "hold" and off < .36, "%.2f m from the middle of it" % off)
			if p == 0.0:
				var bend := 0.0
				for k in ["L", "R"]: var q: Dictionary = who.rig.pts; var sh: Vector3 = (q.CH as Vector3) + ((q[k + "E"] as Vector3) - q.CH).normalized() * .16; bend = maxf(bend, rad_to_deg((sh - q[k + "E"]).angle_to(q[k + "H"] - q[k + "E"])))
				ck("%s holds him against his body, elbows bent" % who.who, absf(who.foe.pos.x - who.pos.x) < .5 and bend < 135.0, "%.2f m apart, straightest elbow %.0f deg" % [absf(who.foe.pos.x - who.pos.x), bend])
			load("res://scripts/fight/states/grab.gd").start(who, "u"); var f := 0; for i in 30: _go(L, 1); f = maxi(f, who.foe.flips)
			turns.append(f); _go(L, 60)
		ck("%s's up throw turns him over more with damage" % who.who, turns[0] == (2 if who.who == "hero" else 1) and turns[1] > turns[0] and turns[2] > turns[1] and turns[3] == 8, str(turns))
	_clean(L); h.stocks = 1; j.stocks = 1; h.ground = false; h._air("fall"); h.pos = Vector2(12, -12); j.pos = Vector2(33, 0); j.ground = false; j._air("fall")
	for i in 700: if not L.finished: L.tick(DT)
	ck("the winner cannot lose a life", L.result == "win" and h.stocks == 1 and not h.hidden and m.hp == 30.0, "%s %d %s" % [L.result, h.stocks, m.hp])

# hands and forearms against the other one's body as it is drawn, through every grab and throw
func _hands(L) -> void:
	L.cut.done_now(); _go(L, 150); var H = load("res://scripts/fight/qa_hands.gd").new(L); var only := OS.get_environment("WHO")
	for who in [L.hero, L.jake]:
		if only != "" and who.who != only: continue
		var o = who.foe
		for d in ["hold", "pummel", "f", "b", "u", "d"]:
			_face_off(L, 1.1, 30.0); L.hero.lag = 0; L.jake.lag = 0
			if who == L.jake: L.hero.pos = Vector2(0.5, 0); L.jake.pos = Vector2(-0.6, 0); L.jake.face = 1; L.hero.face = -1
			who.grab(); _go(L, 0 if d == "hold" else 20); who.cmd.stick = Vector2.ZERO
			if d == "pummel": who.act("pummel")
			elif d != "hold": load("res://scripts/fight/states/grab.gd").start(who, d)
			var worst := 0.0; var what := ""; var line := ""; var looked := 0
			for i in 30:
				_go(L, 1)
				if i % 2 or not (who.st in ["hold", "pummel", "throw"]): continue
				looked += int(o.st == "held")
				for pr in [[who, o], [o, who]]:
					var r: Array = H.test(pr[0], pr[1])
					if r.is_empty(): continue
					line += "\n    f%d %s " % [i, pr[0].who]; for z in r: line += "%.2f %s %s; " % z
					if r[0][0] > worst: worst = r[0][0]; what = "%s's %s at f%d" % [pr[0].who, r[0][1], i]
			ck("%s %s: no hand inside a body" % [who.who, d], worst < .025 and looked > 4, "%.3f m %s (%d frames held)" % [worst, what, looked])
			if OS.get_environment("SAY") != "": print("  ", line)
			_go(L, 60)

# the same for the grab and throws off the ground
func _air_hands(L) -> void:
	var H = load("res://scripts/fight/qa_hands.gd").new(L); var only := OS.get_environment("WHO")
	for who in [L.hero, L.jake]:
		if only != "" and who.who != only: continue
		var o = who.foe
		for d in ["hold", "f", "b", "u", "d"]:
			_air_up(L); for w in L.fighters: w.pos.y = 9.0
			if who == L.jake: L.hero.pos.x = 1.0; L.hero.face = -1; L.jake.pos.x = 0.0; L.jake.face = 1
			who.cmd.press("grab"); _go(L, 8 if d == "hold" else 12); var worst := 0.0; var what := ""; var looked := 0; var far := 0.0; var line := ""
			if d != "hold": load("res://scripts/fight/states/grab.gd").start(who, d)
			for i in 20:
				_go(L, 1)
				if o.st != "held": break
				if i % 2: continue
				looked += 1; var r: Array = H.test(who, o); r.append_array(H.test(o, who)); r.sort_custom(func(x, y): return x[0] > y[0])
				if not r.is_empty(): line += "\n    f%d " % i; for z in r: line += "%.2f %s %s; " % z
				if not r.is_empty() and r[0][0] > worst: worst = r[0][0]; what = "%s at f%d" % [r[0][1], i]
				if i in [6, 8, 10]:
					for n in ["lh", "rh"]: var at: Vector3 = load("res://scripts/fight/grips.gd").place(who, o, "collar", n)[0]; far = maxf(far, minf(who.rig.pts.LH.distance_to(at), who.rig.pts.RH.distance_to(at)))
			ck("%s in the air, %s: hands on him, not in him" % [who.who, d], worst < .03 and looked > 5 and far < .18, "%.3f m %s, %.2f m from his shoulders at most (%d frames)" % [worst, what, far, looked])
			if OS.get_environment("SAY") != "": print("  ", line)
			_go(L, 90)

# grabs in the air, with the grab button and the stick
func _air_up(L, foe_air := true) -> void:
	_ready_(L, 0.0); L.pad.down = {}; var h = L.hero; var j = L.jake
	for w in [h, j]: w.act("idle"); w.grab_cd = 0; w.pct = 20.0; w.lag = 0; w.vel = Vector2.ZERO; w.push = Vector2.ZERO; w.jumps = 1; w.inv = 0; w.used = {}; w.stocks = 3; w.hidden = false
	h.pos = Vector2(0, 3.2 if foe_air else 0.7); h.ground = false; h._air("fall"); h.vel.y = 4.0 if foe_air else 0.0
	j.pos = Vector2(1.0, 3.2 if foe_air else 0.0); j.face = -1; j.ground = not foe_air
	if foe_air: j._air("fall"); j.vel.y = 4.0
	h.cmd.last = {}; h.cmd.stick = Vector2.ZERO
func _air_grabs(L) -> void:
	var h = L.hero; var j = L.jake
	_air_up(L); j.used["rise"] = 1; h.used["rise"] = 1; _btn(10, true); _go(L, 10); _btn(10, false)
	ck("air grab catches him in the air", h.st == "hold" and j.st == "held" and not h.ground and not j.ground, h.st + " " + j.st)
	ck("...and gives him his up special back", not j.used.has("rise") and h.used.has("rise"))
	var y: float = h.pos.y; _go(L, 6); ck("they hang there", absf(h.pos.y - y) < .02 and j.st == "held", "%.2f" % (h.pos.y - y))
	var p0: float = j.pct; _btn(0, true); _go(L, 3); _btn(0, false); ck("no punches in an air hold", h.st == "hold" and j.pct == p0, h.st); _go(L, 18)
	ck("not thrown: he breaks out", j.st == "air" and h.st == "hurt" and not j.ground, "%s %s after %d" % [h.st, j.st, h.held_t]); _go(L, 90)
	_air_up(L, false); _btn(10, true); _go(L, 10); _btn(10, false); ck("an air grab does not take someone on the ground", j.st != "held" and h.st in ["grab", "land"], h.st + " " + j.st); _go(L, 60)
	ck("a missed one ends", h.st == "idle", h.st)
	_air_up(L); h.pos.y = 7.0; h.vel.y = 16.0; j.pos.x = 5.0; _btn(10, true); _go(L, 33); _btn(10, false); ck("after a miss he falls as usual", h.st == "air" and not h.airgrab, h.st); _go(L, 90)
	for q in [["f", 0, 1.0], ["b", 0, -1.0], ["u", 1, -1.0], ["d", 1, 1.0]]:
		_air_up(L); _btn(10, true); _go(L, 10); _btn(10, false); _ax(q[1], q[2]); _go(L, 2); _ax(q[1], 0.0); var ok: bool = h.st == "throw" and h.tdir == q[0]
		for i in 30:
			if j.st != "held": break
			_go(L, 1)
		_go(L, 1); var v: Vector2 = j.push; var good: bool = {"f": v.x > 2.0, "b": v.x < -2.0, "u": v.y > 4.0, "d": v.y < -4.0}[q[0]]
		ck("air throw " + q[0], ok and good and not h.ground and j.pct > 20.0, "%s %s" % [h.tdir, v]); _go(L, 100); ck("...and he lands free", h.st in ["idle", "land"], h.st)
	_air_up(L); _ax(0, 1.0); _btn(10, true); _go(L, 24); _btn(10, false); _ax(0, 0.0); ck("a stick already held throws him too", h.tdir == "f" and h.st == "throw", h.st); _go(L, 100)
	_air_up(L); h.pos.y = 1.2; j.pos.y = 1.2; h.vel.y = 0.0; j.vel.y = 0.0; j.push = Vector2(3, 4); j.act("tumble"); j.f = 10.0; j.stun = 40.0; _btn(10, true); _go(L, 9); _btn(10, false); ck("one who is tumbling can be caught", j.st == "held", j.st); _go(L, 100)

# what an air grab beats, what beats it, and what comes of it
func _catch_air(L) -> void: _air_up(L); L.hero.cmd.press("grab"); _go(L, 7)
func _air_rules(L) -> void:
	var h = L.hero; var j = L.jake; var G = load("res://scripts/fight/states/grab.gd")
	var got := []
	for lead in [1, 3, 5, 12]:      # his dodge starts so many frames before the hands arrive
		_air_up(L); h.cmd.press("grab")
		for i in 9:
			if i == 6 - lead or (lead > 6 and i == 0): j.act("airdodge"); if lead > 6: j.f = lead - 6.0
			_go(L, 1)
		got.append(j.st)
	ck("air grab goes through an air dodge at any point", got.count("held") == 4, str(got)); _go(L, 90)
	_air_up(L); j.inv = 60; h.cmd.press("grab"); _go(L, 9); ck("...but not through other safe frames", j.st != "held", j.st); _go(L, 90)
	# a throw break
	for q in [[3, true], [7, true], [12, false]]:
		_catch_air(L); _go(L, int(q[0]) - 1); var p: float = j.pct; j.cmd.press("grab"); _go(L, 2); var x: float = absf(h.pos.x - j.pos.x); _go(L, 8 if q[1] else 1)
		ck("grab pressed %d frames after the catch %s" % [q[0], "breaks it" if q[1] else "is too late"], (j.st == "air" and h.st == "air" and j.pct == p and absf(h.pos.x - j.pos.x) > x) if q[1] else (j.st == "held"), "%s %s" % [h.st, j.st]); _go(L, 100)
	_catch_air(L); _go(L, 2); G.start(h, "f"); _go(L, 2); j.cmd.press("grab"); _go(L, 2); ck("a quick throw can still be broken", j.st == "air" and h.st == "air" and j.pct == 20.0, h.st + " " + j.st); _go(L, 100)
	# both at once
	_air_up(L); for w in [h, j]: w.used["dodge"] = 1; w.cmd.press("grab")
	_go(L, 7); ck("two air grabs on one frame clank", h.st == "air" and j.st == "air" and h.push.x < -3.0 and j.push.x > 3.0 and not h.used.has("dodge") and not j.used.has("dodge") and h.pct == 20.0 and j.pct == 20.0, "%s %s %s %s" % [h.st, j.st, h.push, j.push]); _go(L, 100)
	_air_up(L); h.cmd.press("grab"); _go(L, 1); j.cmd.press("grab"); _go(L, 7); var a1: String = h.st + j.st; _go(L, 100)
	_air_up(L); j.cmd.press("grab"); _go(L, 1); h.cmd.press("grab"); _go(L, 7); ck("...a frame sooner wins, whoever it is", a1 == "holdheld" and j.st == "hold" and h.st == "held", "%s %s%s" % [a1, h.st, j.st]); _go(L, 100)
	# a miss
	_air_up(L); h.pos.y = 12.0; h.vel.y = 18.0; j.pos.x = 6.0; h.cmd.press("grab"); _go(L, 34); h.cmd.press("jump"); _go(L, 2); var no: bool = h.jumps == 1 and h.st == "air"; _go(L, 24); h.cmd.press("jump"); _go(L, 2)
	ck("a miss keeps his double jump from him a while", no and h.jumps == 0, "%s %d %s" % [no, h.jumps, h.st]); _go(L, 120)
	_air_up(L); h.pos.y = .8; h.vel.y = -4.0; j.pos.x = 6.0; h.cmd.press("grab"); var lagn := 0; for i in 60: _go(L, 1); lagn += 1 if h.st == "land" else 0
	ck("landing with a missed one costs him", lagn >= 17, "%d frames" % lagn)
	# the slam, on the floor and on a soft platform
	for q in [[1.6, 0, "the floor"], [-1.0, 1, "a platform"]]:
		var P: Array = L.PLATS[q[1]]; _air_up(L); var y: float = float(P[2]) + 1.3; var mx: float = (float(P[0]) + float(P[1])) * .5 if q[1] else 0.0
		h.pos = Vector2(mx - .5, y); j.pos = Vector2(mx + .5, y); h.vel = Vector2(4, 1); j.vel.y = 1.0; h.cmd.press("grab"); _go(L, 8); G.start(h, "d"); var up := -9.0; var free := 0; var hit := false; var again := true
		for i in 120:
			_go(L, 1)
			if j.used.has("caught") and not j.slam and j.st == "tumble" and j.push.y > 3.0: hit = true
			if hit: up = maxf(up, j.pos.y - float(P[2])); free += 1 if h.st in ["air", "land", "idle"] and j.st == "tumble" and j.f < j.stun else 0
			if hit and not j.ground and j.used.has("caught") == false: again = false
		ck("air down throw bounces him off " + q[2], hit and up > .8 and up < 4.0 and free >= 12, "%.1f m up, %d frames to follow it" % [up, free]); ck("...and he cannot be air grabbed out of it", again)
		_air_up(L); h.pos = Vector2(mx - .5, y); j.pos = Vector2(mx + .5, y); h.cmd.press("grab"); _go(L, 8); G.start(h, "d")
		for i in 60:
			_go(L, 1)
			if j.slam and i % 1 == 0 and int(j.cmd.last.get("dodge", 99)) > 60: j.cmd.last["dodge"] = 999; j.cmd.press("dodge")
			if j.st == "getup": break
		ck("...and he can tech it", j.st == "getup", j.st); _go(L, 100)
	# percent
	for d in ["f", "b", "u", "d"]:
		var v := []; var st := []
		for p in [0.0, 60.0, 120.0]:
			_air_up(L); h.pos.y = 9.0; j.pos.y = 9.0; j.pct = p; h.cmd.press("grab"); _go(L, 8); G.start(h, d); for i in 25: if j.st == "held": _go(L, 1)
			v.append(j.push.length()); st.append(int(j.stun)); j.lag = 0; h.lag = 0; _go(L, 160)
		ck("air throw %s grows with percent" % d, v[1] > v[0] * 1.4 and v[2] > v[1] * 1.3, "%.0f %.0f %.0f m/s, stun %s" % (v + [st]))
	var ko := []
	for p in range(20, 260, 10):
		_air_up(L); h.pos = Vector2(8.6, 2.0); j.pos = Vector2(9.6, 2.0); j.pct = p; h.cmd.press("grab"); _go(L, 8); G.start(h, "f"); for i in 25: if j.st == "held": _go(L, 1)
		if L._dies(j): ko.append(p); break
		L.pad.down = {}; h.pos = Vector2.ZERO; j.pos = Vector2(4, 0); h.ground = true; j.ground = true; h.act("idle"); j.act("idle"); h.push = Vector2.ZERO; j.push = Vector2.ZERO
	ck("a forward air throw off the edge finishes at high percent, not low", ko.size() == 1 and ko[0] >= 70 and ko[0] <= 200, str(ko))
	L.hero.stocks = 3; L.jake.stocks = 3

# the attacker's speed goes into the launch
func _swift_hit(L, m: String, v: Vector2, quick := false, foe_air := true) -> Vector2:
	_air_up(L); var h = L.hero; var j = L.jake; j.ground = not foe_air; j.pct = 40.0; h.ground = m in ["dashatk", "fsmash", "jab1"]; h.attack(m); h.vel = v; h.fast = quick
	j.take_hit(h, j.weigh(h, load("res://scripts/fight/attack_data.gd").of("hero", m)[0]), j._mid()); var out: Vector2 = j.push; j.lag = 0; h.lag = 0; _go(L, 100); return out
func _swift(L) -> void:
	var f0 := _swift_hit(L, "fair", Vector2.ZERO); var f1 := _swift_hit(L, "fair", Vector2(3, -13)); var f2 := _swift_hit(L, "fair", Vector2(0, -21), true); var f3 := _swift_hit(L, "fair", Vector2(7.4, 0)); var f4 := _swift_hit(L, "fair", Vector2(0, -21), true, false)
	ck("a slow hit is just the move", f1.is_equal_approx(f0), "%s %s" % [f0, f1])
	ck("a fast-falling aerial drives him down", f2.y < f0.y - 9.0 and f2.y < 0.0 and absf(f2.x - f0.x) < .1, "%s to %s" % [f0, f2])
	ck("...but not into the floor he stands on", f4.y >= 0.0, str(f4))
	ck("full drift sends him further along", f3.x > f0.x + 2.0 and absf(f3.y - f0.y) < .1, "%s to %s" % [f0, f3])
	var d0 := _swift_hit(L, "dashatk", Vector2.ZERO); var d1 := _swift_hit(L, "dashatk", Vector2(11.5, 0)); ck("a dash attack at full speed launches him flatter", d1.x > d0.x + 3.5 and absf(atan2(d1.y, d1.x)) < absf(atan2(d0.y, d0.x)), "%s to %s" % [d0, d1])
	var b0 := _swift_hit(L, "bair", Vector2.ZERO); var b1 := _swift_hit(L, "bair", Vector2(-b0.x, 0).normalized() * 20.0); ck("backing away weakens it, never turns it round", b1.x * b0.x > 0.0 and absf(b1.x) < absf(b0.x), "%s to %s" % [b0, b1])
	var s0 := _swift_hit(L, "fsmash", Vector2.ZERO); var s1 := _swift_hit(L, "fsmash", Vector2(15, 0)); ck("the lunge of a smash is not counted twice", s0.is_equal_approx(s1), "%s %s" % [s0, s1])
	var r0 := _swift_hit(L, "rise", Vector2.ZERO); var r1 := _swift_hit(L, "rise", Vector2(0, 24.5)); ck("nor the climb of an up special", r0.is_equal_approx(r1), "%s %s" % [r0, r1])
	_ready_(L, -4.0); L.hero.pos = Vector2(-4, 0); L.jake.pos = Vector2(0, 0); L.jake.act("idle"); L.jake.pct = 40.0; L.hero.run_dir = 1; _ax(0, 1.0); L.hero.cmd.dash = 0; _go(L, 14); _btn(0, true); _go(L, 2); _btn(0, false); _ax(0, 0.0); var was := Vector2.ZERO; var mv: String = L.hero.move
	for i in 30:
		if L.jake.st in ["hurt", "tumble"]: was = L.jake.push; break
		_go(L, 1)
	ck("...and it happens in a real run-up", mv == "dashatk" and was.x > d0.x + 2.0, "%s %s" % [mv, was]); _go(L, 100)

# the feel pass: dash speed carries into a jump, Melee-parity lockouts (no whiff surcharge), and parry timing matters both ways
func _feel(L) -> void:
	var h = L.hero; var j = L.jake
	_ready_(L, -5.0); _jake(L, 7.0); _ax(0, 1.0); _go(L, 4); var ground_v: float = h.vel.x
	_btn(3, true); _go(L, 1); _btn(3, false)
	var k := 0
	while h.st != "air" and k < 8: _go(L, 1); k += 1
	var air_v: float = h.vel.x
	_go(L, 8); var drift_v: float = h.vel.x
	ck("a dash jump carries the ground speed", h.st == "air" and ground_v > 9.5 and air_v > 9.0 and drift_v > 8.7, "ground %.2f air %.2f after 8 %.2f" % [ground_v, air_v, drift_v])
	_btn(3, true); _go(L, 1); _btn(3, false); _go(L, 1)
	ck("...and the double jump keeps it", h.clip == "djump" and h.vel.x > 8.7, "%s %.2f" % [h.clip, h.vel.x])
	_ax(0, 0.0); _go(L, 90)
	var lock := []
	for far in [20.0, 1.2]:
		_ready_(L, 0.0); _jake(L, far); j.ground = true; j.plat = 0; j.vel = Vector2.ZERO
		h.attack("fsmash"); _go(L, 16)
		var out_at := -1.0; var paid := false; var touched := false
		for i in 60:
			paid = paid or h.whiff_paid; touched = touched or h.move_connected
			var before: float = h.cf
			_btn(3, true); _go(L, 1); _btn(3, false)
			if h.st != "attack": out_at = before + 1.0; break
		lock.append([out_at, paid, touched]); _go(L, 60)
	ck("a smash frees him at its IASA on hit and on whiff alike", not lock[0][2] and lock[1][2] and lock[0][0] <= 36.0 and lock[1][0] <= 36.0 and absf(lock[0][0] - lock[1][0]) <= 1.5, str(lock))
	_ready_(L, 0.0); _jake(L, 1.0); _ax(5, 1.0); _go(L, 14); _ax(5, 0.0); _go(L, 2)
	var was: String = h.st
	L.strike(j, h, _atk(8, 40, 20, 30), -1, h._mid())
	ck("a shield let go in time still parries", was == "gdrop" and h.st == "guard" and h.pct == 0.0 and j.lag >= 12 and h.meter >= 10.0, "%s -> %s pct %.0f lag %d meter %.0f" % [was, h.st, h.pct, j.lag, h.meter]); _go(L, 60)
	_ready_(L, 0.0); _jake(L, 1.0); _ax(5, 1.0); _go(L, 14); _ax(5, 0.0); _go(L, 9); _btn(3, true); _go(L, 2); _btn(3, false)
	var out_now: bool = h.st in ["squat", "air"]
	L.strike(j, h, _atk(8, 40, 20, 30), -1, h._mid())
	ck("a mistimed shield release can jump out at once (no lockout)", out_now and h.pct > 0.0, "%s pct %.0f" % [h.st, h.pct]); _go(L, 60)

# combat feel 2: sweetspot hitlag drift, chaining an aerial on hit, the wavedash grab, and Melee input details
func _feel2(L) -> void:
	var h = L.hero; var j = L.jake; var AD = load("res://scripts/fight/attack_data.gd")
	# a sweetspotted aerial keeps a quarter of the attacker's speed through the hitlag; a sour hit does not
	for sweet in [true, false]:
		_air_up(L); h.vel = Vector2(8.0, 0.0); h.push = Vector2.ZERO; h.attack("fair")
		var pick = null
		for q in AD.of("hero", "fair"):
			if q.sweet == sweet: pick = q; break
		L.strike(h, j, pick, 1, j._mid())
		var lag: int = h.lag; var x0: float = h.pos.x; _go(L, lag); var dx: float = h.pos.x - x0
		if sweet: ck("a sweetspot aerial drifts him through the hitlag", lag >= 4 and dx > 0.12 and dx < 0.5, "%.2f m over %d frozen frames" % [dx, lag])
		else: ck("...a sour hit does not", lag >= 4 and absf(dx) < 0.02, "%.2f m over %d frozen frames" % [dx, lag])
		_go(L, 100)
	# an aerial that hits chains straight into another; if that one whiffs he is helpless
	_air_up(L); h.pos = Vector2(0, 12.0); h.vel = Vector2(8.0, 0.0); h.push = Vector2.ZERO; h.attack("fair")
	var sw = null
	for q in AD.of("hero", "fair"):
		if q.sweet: sw = q; break
	L.strike(h, j, sw, 1, j._mid())
	j.pos = Vector2(8.0, 12.0); j.vel = Vector2.ZERO; j.push = Vector2.ZERO
	_btn(0, true); _go(L, 2); _btn(0, false)
	var chained := false
	for i in 20:
		h.pos.y = 12.0; h.vel.y = 0.0; _go(L, 1)
		if h.move == "nair" and h.aerial_follow: chained = true; break
	ck("an aerial that hits cancels into a second aerial", chained and h.st == "attack", "%s follow %s" % [h.move, h.aerial_follow])
	var help := false
	for i in 80:
		h.pos.y = 12.0; h.vel.y = 0.0; j.pos = Vector2(8.0, 12.0); j.vel = Vector2.ZERO; _go(L, 1)
		help = help or (h.helpless and not h.ground)
	ck("...a follow-up that misses leaves him helpless", chained and help, "helpless %s st %s" % [help, h.st])
	_go(L, 120)
	# a grab in the first frames of the wavedash slide keeps the whole slide (no friction); a miss locks shield and spot dodge
	_ready_(L, -1.0); _jake(L, 8.0); _wavedash(L, 1.0)
	var w := 0
	while h.st != "idle" and w < 20: _go(L, 1); w += 1
	_btn(10, true); _go(L, 1); _btn(10, false)
	var grabbed: bool = h.st == "grab" and h.slide_grab; var v0: float = h.vel.x
	_go(L, 5); var v1: float = h.vel.x
	ck("a grab out of the wavedash slide keeps the whole slide", grabbed and v0 > 4.0 and absf(v1 - v0) < 0.15, "%s %.2f -> %.2f" % [h.st, v0, v1])
	_go(L, 24)
	ck("...a missed sliding grab locks his shield out", h.st == "idle" and h.guard_lock > 0, "%s lock %d" % [h.st, h.guard_lock])
	# Melee input details: push up out of a run to jump, hold shield through a roll to keep it up, buffer a smash out of a dodge
	L.pad.c.opt.tapjump = true
	_ready_(L, -6.0); _jake(L, 6.0); _ax(0, 1.0); _go(L, 14); var running: String = h.st
	_ax(0, 0.8); _ax(1, -1.0); _go(L, 7)
	ck("stick up during a run jumps", running == "run" and h.st in ["squat", "air"] and (h.st == "squat" or h.vel.x > 7.0), "%s -> %s %.1f" % [running, h.st, h.vel.x])
	_ax(0, 0.0); _ax(1, 0.0)
	L.pad.c.opt.tapjump = false; _go(L, 90)
	_ready_(L, 0.0); _ax(5, 1.0); _go(L, 4); _ax(0, 1.0); _go(L, 2); var rolling: String = h.st
	_ax(0, 0.0); _go(L, 28)
	ck("letting a roll end while still holding shield brings it back up", rolling == "roll" and h.st == "guard" and h.cmd.down("dodge"), "%s -> %s" % [rolling, h.st])
	_ax(5, 0.0); _go(L, 30)
	_ready_(L, 0.0); _jake(L, 6.0); _ax(5, 1.0); _go(L, 4); _ax(1, 1.0); _go(L, 2)
	_ax(1, 0.0); _ax(5, 0.0); _ax(0, 1.0); _btn(0, true); _go(L, 1); _btn(0, false)
	var fired := ""
	for i in 30:
		_go(L, 1)
		if h.st == "attack": fired = h.move; break
	ck("a smash asked for during a spot dodge comes out when it ends", fired == "fsmash", fired)
	_ax(0, 0.0); _go(L, 60)

# slipping out of a string in the freeze, and getting heavier the longer one goes on
func _riser(L, tap: Vector2, read := Vector2.ZERO, at := 1) -> Array:
	L.puke.rng.seed = 7      # the same drops each time
	_air_up(L); var h = L.hero; var j = L.jake; h.face = 1; j.pos = Vector2(.45, 4.2); h.pos = Vector2(0, 3.2); j.vel = Vector2.ZERO; h.attack("rise"); var hits := 0; var p: float = j.pct; var x0 := 0.0; var moved := 0.0; var froze := 0; var log := ""
	for i in 45:
		var fresh: bool = j.lag > 0
		froze = froze + 1 if fresh else 0
		j.cmd.stick = tap if fresh and froze >= at else Vector2.ZERO; _ax(0, read.x if fresh and froze >= at else 0.0)
		if j.nudge_n < 0: x0 = j.pos.x
		_go(L, 1)
		log += " %d:%.2f/%d/%d" % [i, j.pos.x, j.lag, j.nudge_n]
		if fresh and j.nudge_n >= 0: moved = maxf(moved, absf(j.pos.x - x0))
		if j.pct > p: hits += 1; p = j.pct
	j.cmd.stick = Vector2.ZERO; _ax(0, 0.0); if OS.get_environment("SAY") != "": print(log)
	_go(L, 100); return [hits, moved]
func _strings(L) -> void:
	var h = L.hero; var j = L.jake; var AD = load("res://scripts/fight/attack_data.gd")
	var a := _riser(L, Vector2.ZERO); var b := _riser(L, Vector2(1, 0)); var c := _riser(L, Vector2(1, 0), Vector2(1, 0)); var d := _riser(L, Vector2(1, 0), Vector2(-1, 0))
	ck("a multi-hit move holds one who does nothing", a[0] >= 3, str(a)); ck("a throw of the stick in the freeze slips him out", b[0] < a[0] and b[1] > .8, "%s of %s" % [b, a]); ck("...unless the attacker reads it", c[0] > b[0], str(c)); ck("...a wrong read does not help", d[0] <= b[0], str(d))
	for q in [["jab1", true], ["jab3", false], ["fair", false], ["rise", true]]:
		_air_up(L); h.ground = q[0].begins_with("jab"); h.attack(q[0]); j.take_hit(h, j.weigh(h, AD.of("hero", q[0])[0]), j._mid()); ck("%s %s" % [q[0], "can be slipped" if q[1] else "is taken with DI as before"], j.string == q[1]); j.lag = 0; h.lag = 0; _go(L, 90)
	var top := []; var g := []
	for n in [1, 5, 6, 9, 14, 40]:
		_air_up(L); h.pos = Vector2(-6, 0); h.ground = true; h.act("idle"); j.pos = Vector2(4, 6); j.pct = 60.0; h.combo = n - 1; h.combo_t = 200; h.attack("uair"); j.take_hit(h, j.weigh(h, AD.of("hero", "uair")[0]), j._mid()); h.act("idle"); g.append(snappedf(j.heavy(), .01)); var y: float = j.pos.y; var m2 := 0.0; j.lag = 0
		for i in 60: _go(L, 1); m2 = maxf(m2, j.pos.y - y)
		top.append(snappedf(m2, .1)); _go(L, 60)
	ck("five hits in a row change nothing", g[0] == 1.0 and g[1] == 1.0 and top[0] == top[1], "%s %s" % [g, top]); ck("from the sixth he gets heavier each time", g[2] > 1.0 and g[3] > g[2] and g[4] > g[3] and g[5] <= 2.6 and top[2] < top[1] and top[3] < top[2] and top[4] < top[3], str(top))
	_go(L, 200); ck("...and is himself again when it ends", j.heavy() == 1.0)

# out of a tech with the stick, and out of a perfect shield
func _fall_tech(L, x: float, v: float, hold := true, foe_x := 9.0) -> Dictionary:
	_ready_(L, 0.0); var h = L.hero; var j = L.jake; h.act("idle"); j.act("idle"); h.plat = 0; j.plat = 0; j.push = Vector2.ZERO; j.pos = Vector2(foe_x, 0); j.ground = true; h.pos = Vector2(0, 1.2); h.ground = false; h.vel = Vector2.ZERO
	h.hurt(_atk(8, -30 if v != 0.0 else -90, 80, 10), 1 if v >= 0.0 else -1, j, ""); h.lag = 0; h.push = Vector2(v, -8.0); h.st = "tumble"; h.f = 0.0; h.stun = 60.0; h.cmd.gap = 999; h.cmd.last = {}; h.tech = 0; h.cmd.stick = Vector2.ZERO; _ax(0, x)
	var out := {"st": "", "v": 0.0, "end": "", "n": 0, "x": 0.0}; var x0 := 0.0
	for i in 60:
		_go(L, 1)
		if out.st == "" and h.ground: out.st = h.st; out.v = h.vel.x; x0 = h.pos.x
		elif out.st != "" and out.end == "":
			out.n += 1; out.x = h.pos.x - x0
			if h.st != out.st: out.end = h.st
			if not hold and out.n == 10: _ax(0, 0.0)
	_ax(0, 0.0); _go(L, 60); return out
func _techs(L) -> void:
	var h = L.hero; var j = L.jake
	var n := _fall_tech(L, 0.0, 0.0); var a := _fall_tech(L, 1.0, 0.0); var b := _fall_tech(L, 1.0, 12.0); var c := _fall_tech(L, -1.0, 12.0); var e := _fall_tech(L, .45, 0.0); var g := _fall_tech(L, 1.0, 0.0, false)
	ck("a tech with no stick stands up on the spot", n.st == "getup" and absf(n.v) < .1, str(n)); ck("a tech roll carries the speed he came down with", a.st == "roll" and b.st == "roll" and b.v > a.v + 2.5 and b.x > a.x + .8, "%s %s" % [a, b])
	ck("...against it he just rolls", c.st == "roll" and c.v < -8.0 and c.v > -12.0, str(c)); ck("...a small push is a short one", e.st == "roll" and e.v < a.v - 2.0, str(e)); ck("...stick held: out of it running", a.end == "dash" and a.n <= 21, str(a)); ck("...let go: he stands", g.end == "idle", str(g))
	var x := _fall_tech(L, 1.0, 0.0, false, 1.6); ck("...and it goes through him, to come up behind facing him", h.face == -1 and h.pos.x > j.pos.x, "%.1f %.1f %s" % [h.pos.x, j.pos.x, x])
	var got := []
	for q in [Vector2.ZERO, Vector2(1, 0), Vector2(1, .6), Vector2(-1, 0)]:
		_ready_(L); h.ground = false; h.pos = Vector2(10.0, -2.45); h.ledge_cd = 90; h.act("idle"); h.hurt(_atk(10, 0, 90, 60), -1, j, ""); h.lag = 0; _go(L, 1); h.cmd.gap = 999; h.tech = 0; _ax(0, q.x); _ax(1, -q.y)
		for i in 12:
			_go(L, 1)
			if h.st == "air": break
		got.append([h.st, h.vel.snapped(Vector2(.1, .1))]); _ax(0, 0.0); _ax(1, 0.0); _go(L, 90)
	ck("a wall tech goes where the stick points", got.all(func(z): return z[0] == "air") and absf(got[0][1].x) < 1.0 and got[1][1].x > 9.0 and got[2][1].x > 6.0 and got[2][1].y > 6.0 and absf(got[3][1].x) < 1.0, str(got))
	# parry dash
	for q in [["held", 1.0, 1.0, ""], ["attack", 1.0, 1.0, "b0"], ["none", 0.0, 1.0, ""], ["away", -1.0, 1.0, ""], ["late shield", 1.0, 8.0, ""]]:
		_ready_(L, 0.0); j.act("idle"); h.plat = 0; j.plat = 0; j.ground = true; j.vel = Vector2.ZERO; j.push = Vector2.ZERO; j.pos = Vector2(1.0, 0); j.face = -1; j.pct = 0.0; h.dodge_cd = 0; _go(L, 2); h.pos = Vector2.ZERO; j.pos = Vector2(1.0, 0); _ax(5, 1.0); _go(L, int(q[2])); L.strike(j, h, _atk(8, 40, 20, 30), -1, h._mid()); j.attack("ftilt"); j.lag = 9; _go(L, 3); _ax(0, q[1]); var seen := false; var hit := false
		for i in 40:
			_go(L, 1); seen = seen or h.st == "pdash"
			if h.st == "pdash" and h.f == 5.0 and q[3] != "": _btn(0, true)
			hit = hit or j.pct > 0.0
			if i == 11: _btn(0, false); _ax(0, 0.0); _ax(5, 0.0)
		var want: bool = q[0] in ["held", "attack"]; ck("parry dash: %s" % q[0], seen == want and (not want or (h.pct == 0.0 and h.pos.x > j.pos.x if q[0] == "held" else hit)), "%s %s x %.1f / %.1f hit %s" % [seen, h.st, h.pos.x, j.pos.x, hit]); _go(L, 60)

# a smash or a heavy special jumped out of while it is still only a wind-up
func _feints(L) -> void:
	var h = L.hero; var j = L.jake; var out := {}
	for q in [["fsmash", 3, false], ["fsmash", 3, true], ["usmash", 4, false], ["dsmash", 4, false], ["puke", 4, false], ["glob", 4, false], ["fsmash", 12, false], ["puke", 12, false], ["ftilt", 3, false], ["fair", 3, false]]:
		_ready_(L, 0.0); h.act("idle"); h.plat = 0; j.act("idle"); j.pos = Vector2(1.3, 0); j.plat = 0; j.pct = 0.0; h.used = {}; h.jumps = 1; h.sdir = Vector2(1, 0)
		if q[0] == "fair": h.ground = false; h.pos.y = 4.0; j.pos.x = 7.0
		for c in L.chans: c.stop()
		h.attack(q[0]); _go(L, q[1]); _btn(3, true)
		if not q[2]: _go(L, 1); _btn(3, false)
		var top := 0.0; var left := 0
		for i in 40:
			_go(L, 1); top = maxf(top, h.pos.y)
			if h.st != "attack" and left == 0: left = i + 1
		_btn(3, false); out["%s%d%s" % [q[0], q[1], "full" if q[2] else ""]] = [left, snappedf(top, .1), j.pct, h.used.has(q[0]) or h.used.has("rocket")]; _go(L, 60)
	for k in ["fsmash3", "usmash4", "dsmash4", "puke4", "glob4"]: ck("feint: %s is jumped out of" % k, out[k][0] in [1, 2] and out[k][1] > .5 and out[k][2] == 0.0 and not out[k][3], str(out[k]))
	ck("...a tap hops, a hold jumps", out["fsmash3full"][1] > out["fsmash3"][1] + .6, "%s %s" % [out["fsmash3"], out["fsmash3full"]]); ck("...too late and he is in it", not out["fsmash12"][0] in [1, 2, 3] and not out["puke12"][0] in [1, 2, 3] and out["fsmash12"][2] > 0.0, "%s %s" % [out["fsmash12"], out["puke12"]]); ck("...light moves cannot", out["ftilt3"][0] > 8 and out["fair3"][0] > 5, "%s %s" % [out["ftilt3"], out["fair3"]])
	_air_up(L); h.vel = Vector2.ZERO; h.attack("puddle"); h.used["puddle"] = 1; _go(L, 4); _btn(3, true); _go(L, 3); var once: int = h.jumps; _btn(3, false); ck("...in the air it takes the double jump and gives the special back", h.st == "air" and once == 0 and h.vel.y > 5.0 and not h.used.has("puddle"), "%s %d %s" % [h.st, once, h.used]); _go(L, 100)
	_air_up(L); h.vel = Vector2.ZERO; h.jumps = 0; h.attack("puddle"); _go(L, 4); _btn(3, true); _go(L, 3); _btn(3, false); ck("...no jump left, no feint", h.st == "attack", h.st); _go(L, 100)
	var lit := false; _ready_(L, 0.0); h.act("idle"); j.pos = Vector2(5, 0)
	for c in L.chans: c.stop(); c.set_meta("n", "")
	h.attack("fsmash"); _go(L, 3); _btn(3, true); _go(L, 1); _btn(3, false); _go(L, 4)
	for c in L.chans: lit = lit or c.get_meta("n", "") == "smash_charge"
	ck("...the wind-up is still heard", lit and h.st == "air", h.st); _go(L, 80)

# an air dodge gives its direction away late
func _masks(L) -> void:
	var h = L.hero; var j = L.jake; var got := []
	for v in [Vector2(1, 0), Vector2(-1, 0), Vector2(0, -1), Vector2.ZERO]:
		_air_up(L); j.pos = Vector2(-7, 0); j.ground = true; h.pos = Vector2(0, 7.5); h.vel = Vector2.ZERO; h.dodge_cd = 0; h.used = {}; _ax(0, v.x); _ax(1, -v.y); _go(L, 1); L.puffs = 0; h.cmd.press("dodge"); var early := 0; var late := 0; var seen := 0; var blind := true; var x0: Vector2 = h.pos
		for i in 24:
			_go(L, 1)
			if h.st != "airdodge": continue
			seen += 1; L.brain.see.clear(); L.brain.off = false; L.brain.step(); L.brain.off = true
			if h.f < 8.0: early = L.puffs; blind = blind and (L.brain.see.is_empty() or L.brain.see[-1][1] == Vector2.ZERO)
			else: late = L.puffs
		_ax(0, 0.0); _ax(1, 0.0); got.append([early, late, seen > 10, blind, snappedf(h.pos.distance_to(x0), .1)]); _go(L, 60)
	ck("air dodge: no line for the first 8 frames", got.all(func(q): return q[0] == 0 and q[2]), str(got)); ck("...then it shows, if he went anywhere", got[0][1] > 1 and got[1][1] > 1 and got[2][1] > 0 and got[3][1] == 0, str(got)); ck("...Jake cannot tell which way either until then", got.all(func(q): return q[3]), str(got))

# ---------------------------------------------------------------- more than one player
func _pb(dev: int, b: int, on := true) -> void: var e := InputEventJoypadButton.new(); e.device = dev; e.button_index = b; e.pressed = on; m.boss._input(e)
func _pa(dev: int, x: int, v: float) -> void: var e := InputEventJoypadMotion.new(); e.device = dev; e.axis = x; e.axis_value = v; m.boss._input(e)
func _tap(dev: int, b: int) -> void: _pb(dev, b); _pb(dev, b, false)
func _lobby(devs: Array, how: int) -> Object:      # a new lobby with these controllers in it, `how` presses of RB
	m.start_run("a2_0", 0); var L = m.boss; L.set_viewports_frozen(false); _go(L, 20)
	for d in devs: _tap(d, JOY_BUTTON_DPAD_UP if d == devs[0] else JOY_BUTTON_A)
	for i in how + 1: if devs: _tap(devs[0], JOY_BUTTON_RIGHT_SHOULDER)
	return L
func _all_bots(L, sd: int) -> void:      # the computer plays every seat
	for b in L.fighters: if b.human: var c = preload("res://scripts/fight/brain.gd").new(); c.setup(L, b, b.foe, sd + b.slot); c.lv = .6; L.brains.append(c); L.pads[b.slot] = null; b.human = false
	for i in L.brains.size(): L.brains[i].rng.seed = sd * 13 + i
func _party(pics: bool) -> void:
	var Lob = Lobby_; Lob.last = {}; Lob.rematch = false; var L = _lobby([0], -1)
	ck("the test level opens on the lobby, one player in it", L.lobby != null and L.phase == "lobby" and L.lobby.humans().size() == 1, L.phase)
	ck("the first cursor starts holding its own coin", L.lobby.carrying[0] == 0 and not L.lobby.seats[0].ready and L.lobby._coin_holder(0) == 0, "carry %s ready %s" % [str(L.lobby.carrying), str(L.lobby.seats[0].ready)])
	_tap(0, JOY_BUTTON_A); ck("placing your coin on the fighter selects and confirms him", L.lobby != null and L.lobby.seats[0].ready and L.lobby.seats[0].who == "hero" and L.lobby.carrying[0] == -1 and L.lobby._coin_holder(0) == -1, str(L.lobby.seats[0]))
	var placed_x: float = L.lobby.hand_pos[0].x; _pa(0, 0, 1.0); for i in 10: L.tick(DT)
	_pa(0, 0, 0.0); ck("the cursor is not locked after placing: the hand still moves with the stick while the coin stays put", L.lobby.hand_pos[0].x > placed_x + 20.0 and L.lobby.seats[0].ready and L.lobby.seats[0].who == "hero" and L.lobby._coin_holder(0) == -1, "x %.1f -> %.1f who %s" % [placed_x, L.lobby.hand_pos[0].x, L.lobby.seats[0].who])
	_tap(0, JOY_BUTTON_B); ck("B takes your own coin back in hand and un-confirms him", L.lobby != null and not L.lobby.seats[0].ready and L.lobby.carrying[0] == 0, "ready %s carry %s" % [str(L.lobby.seats[0].ready), str(L.lobby.carrying)])
	var moved_x: float = L.lobby.hand_pos[0].x; _pa(0, 0, 1.0); for i in 12: L.tick(DT)
	_pa(0, 0, 0.0); ck("free cursor moves with stick and does not select on hover", L.lobby.hand_pos[0].x > moved_x + 40.0 and L.lobby.seats[0].who == "hero", "x %.1f -> %.1f who %s" % [moved_x, L.lobby.hand_pos[0].x, L.lobby.seats[0].who])
	var tile2: Vector2 = (L.lobby.tiles_hit[2][0] as Rect2).get_center(); L.lobby._move_cursor_to(0, tile2); L.tick(DT)
	_tap(0, JOY_BUTTON_A); ck("A drops the held coin on the portrait under the cursor", L.lobby.seats[0].ready and L.lobby.seats[0].who == "patrick" and L.lobby.carrying[0] == -1, "%s ready %s" % [L.lobby.seats[0].who, str(L.lobby.seats[0].ready)])
	_tap(0, JOY_BUTTON_A); ck("A again (all confirmed) opens the stage select page", L.lobby != null and L.lobby.stage_page and L.lobby.stage_sel == 0, "%s" % L.phase)
	_tap(0, JOY_BUTTON_START); ck("start on the stage page starts practice with Jake on the temple roof", L.lobby == null and L.solo and L.practice and L.brain.dummy and not L.cut.on and L.fighters.size() == 2 and L.pads[0].only == Pad_.ANY and L.hero.who == "patrick" and L.name_of(L.hero) == "YOU" and L.stage_id == "temple", "%s %s %s" % [L.phase, L.hero.who, L.stage_id])
	# a finger: SELECT then FIGHT on the screen, then the same player picks up a controller
	Lob.last = {}; L = _lobby([], 0); m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame; var R: float = m._right()
	var f := InputEventScreenTouch.new(); f.pressed = true; f.index = 0; var at := Vector2(L.to_screen(Vector2(-4.65, 0), R).x, m.FH - 21.0); L.handle_touch(f, at)
	m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame
	L.handle_touch(f, Vector2(R * .5, L.lobby._tile_y + L.lobby._tile_h + 30.0)); ck("SELECT then TAP TO FIGHT on the screen opens the stage select", L.lobby != null and L.lobby.stage_page, "%s at %s" % [L.phase, at]); m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame
	var ship_c: Vector2 = (L.lobby.stage_cards[1] as Rect2).get_center()
	var fu := InputEventScreenTouch.new(); fu.pressed = false; fu.index = 0
	L.handle_touch(f, ship_c); ck("tapping the other stage card picks it instead of starting the first stage", L.lobby != null and L.lobby.stage_page and L.lobby.stage_sel == 1 and L.phase == "lobby", "%s sel %d" % [L.phase, L.lobby.stage_sel if L.lobby else -1]); L.handle_touch(fu, ship_c)
	ck("...letting go does not start it either", L.lobby != null and L.lobby.stage_page and L.lobby.stage_sel == 1, "")
	L.handle_touch(f, ship_c); ck("tapping the picked stage again starts that stage (not the first one)", L.lobby == null and L.pads[0].only == Pad_.ANY and L.stage_id == "ship", "%s %s" % [L.phase, L.stage_id]); L.cut.done_now(); _go(L, 150)
	var px: float = L.hero.pos.x; _pa(4, 0, 1.0); _go(L, 20); _pa(4, 0, 0.0); ck("alone he can still pick up any controller", L.hero.pos.x > px + .5, "")
	Lob.last = {}; L = _lobby([0], 1); L.lobby.leave(1); L.lobby.join(Pad_.LOCAL); ck("the screen can sit down beside a controller", L.lobby.humans().size() == 2 and L.lobby.seats[1].dev == Pad_.LOCAL, ""); _tap(0, JOY_BUTTON_A); L.lobby._finger(1); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); ck("...and they fight, one pad each", L.lobby == null and L.pads[0].only == 0 and L.pads[1].only == Pad_.LOCAL and L.pad == L.pads[1], ""); _go(L, 150)
	px = L.fighters[1].pos.x; _pa(0, 0, 1.0); _go(L, 20); _pa(0, 0, 0.0); ck("...the controller does not move the one on the screen", absf(L.fighters[1].pos.x - px) < .01, "")
	# the tile select screen: the cursor holds its coin; press / drag under the hand, release drops the coin on that portrait and confirms it;
	# the cursor stays free afterwards, the tabs at the top switch the mode
	Lob.last = {}; Lob.rematch = false; L = _lobby([], 0); m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame; var lob = L.lobby
	ck("the portraits are a row of tiles, one per fighter", lob.tiles_hit.size() == preload("res://scripts/fight/roster.gd").LIST.size(), str(lob.tiles_hit.size()))
	var tap := InputEventScreenTouch.new(); tap.pressed = true; tap.index = 0; var rel := InputEventScreenTouch.new(); rel.pressed = false; rel.index = 0
	L.handle_touch(tap, (lob.tiles_hit[3][0] as Rect2).get_center()); L.tick(DT)
	ck("pressing a portrait moves the free hand there with its coin, not selecting yet", lob.hand_tile[0] == 3 and lob.carrying[0] == 0 and lob.seats[0].who == "hero" and not lob.seats[0].ready, "%s tile %d carry %d" % [lob.seats[0].who, lob.hand_tile[0], lob.carrying[0]])
	L.handle_touch(rel, Vector2.ZERO); L.tick(DT)
	ck("releasing drops the coin: takes Jeff and confirms him", lob.seats[0].who == "jeff" and lob.models[0] == null and lob.hand_tile[0] == 3 and lob.seats[0].ready and lob.carrying[0] == -1 and lob.hand_pop[0] > 0.0, "%s tile %d ready %s" % [lob.seats[0].who, lob.hand_tile[0], str(lob.seats[0].ready)])
	lob.deselect(0); ck("B/deselect takes the coin back into hand", not lob.seats[0].ready and lob.carrying[0] == 0, "ready %s carry %d" % [str(lob.seats[0].ready), lob.carrying[0]])
	var sw0 := Time.get_ticks_usec()
	for _k in 20: lob.swap(0, 1)
	var sw_ms := float(Time.get_ticks_usec() - sw0) / 1000.0
	ck("rapid character switches have no 3D reload lag (<15ms for 20 switches)", sw_ms < 15.0 and lob.models[0] == null, "%.2f ms" % sw_ms)
	L.handle_touch(tap, (lob.tiles_hit[0][0] as Rect2).get_center()); L.tick(DT)
	var drag := InputEventScreenDrag.new(); drag.index = 0; L.handle_touch(drag, (lob.tiles_hit[4][0] as Rect2).get_center()); L.tick(DT)
	L.handle_touch(rel, Vector2.ZERO); L.tick(DT)
	ck("drag across tiles and release: drops the coin on Mama and confirms her", lob.seats[0].who == "mama" and lob.hand_tile[0] == 4 and lob.seats[0].ready and lob.carrying[0] == -1, "%s tile %d ready %s" % [lob.seats[0].who, lob.hand_tile[0], str(lob.seats[0].ready)])
	var mx: float = lob.hand_pos[0].x; lob._move_cursor_to(0, lob.hand_pos[0] + Vector2(40.0, 0.0)); L.tick(DT)
	ck("the cursor is still free after confirming: it moves while Mama stays picked", lob.hand_pos[0].x > mx + 30.0 and lob.seats[0].who == "mama" and lob.seats[0].ready, "x %.1f -> %.1f who %s" % [mx, lob.hand_pos[0].x, lob.seats[0].who])
	lob.deselect(0); ck("deselect takes the coin back again", not lob.seats[0].ready and lob.carrying[0] == 0, "ready %s carry %d" % [str(lob.seats[0].ready), lob.carrying[0]])
	var R2: float = m._right(); var tabw := 124.0; var tx0 := R2 * .5 - tabw * 2.0 - 12.0
	m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame
	L.handle_touch(tap, Vector2(tx0 + 3 * (tabw + 8.0) + tabw * .5, 22.0)); ck("the mode tabs at the top switch the mode", lob.mode == "teams", lob.mode)
	L.handle_touch(tap, Vector2(tx0 + tabw * .5, 22.0)); ck("...all the way back: practice", lob.mode == "practice", lob.mode)
	L.handle_touch(tap, (lob.tiles_hit[1][0] as Rect2).get_center()); L.tick(DT); L.handle_touch(rel, Vector2.ZERO); L.tick(DT)
	ck("Jake's portrait can be picked in practice too, as the gold twin", lob.seats[0].who == "jake" and int(lob.seats[0].skin) == 5 and lob.hand_tile[0] == 1 and lob.seats[0].ready, "%s skin %d tile %d" % [lob.seats[0].who, int(lob.seats[0].skin), lob.hand_tile[0]])
	m.start_run("a2_4b", 0); L = m.boss; ck("the real level: no lobby, one player, Jake and his intro", not L.test and not L.practice and L.lobby == null and L.solo and L.cut.on and L.fighters.size() == 2 and not L.brain.dummy and L.pads[0].only == Pad_.ANY and L.jake.lives == 3, L.phase); _go(L, 60)
	# somebody plays Jake
	for how in [-1, 0]:
		Lob.last = {}; Lob.rematch = false; L = _lobby([0], how); _tap(0, JOY_BUTTON_DPAD_RIGHT); ck("Jake can be chosen in %s" % L.lobby.mode, L.lobby.seats[0].who == "jake" and int(L.lobby.seats[0].skin) == 5, str(L.lobby.seats[0]))
		if pics: await _pic(L, "lobby_jake%d" % (how + 1))
		_tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); ck("...and he goes in, in another coat", L.lobby == null and not L.cut.on and L.hero.who == "jake" and L.jake.who == "jake" and L.hero.skin != L.jake.skin and L.hero.human, L.phase); _go(L, 150); L.brain.off = true
		if pics: await _pic(L, "jake_jake%d" % (how + 1))
		L.hero.pct = 20.0; _tap(0, 2); _go(L, 160); ck("...X eats a chili dog", is_equal_approx(L.hero.pct, 15.0) and is_equal_approx(L.hero.gut, .25), "%.1f%% fat %.2f" % [L.hero.pct, L.hero.gut])
		var p0: float = L.jake.pct; _ax(0, 1.0); _tap(0, 2); var shots := 0
		for q in 60: _go(L, 1); shots = maxi(shots, L.bullets.size() + int(L.jake.pct > p0))      # point blank they land at once
		_ax(0, 0.0); ck("...side X fires his gun", shots > 0, "%d" % shots); _go(L, 60); L.hero.pos = Vector2(-.5, 0); L.jake.pos = Vector2(.5, 0); L.hero.face = 1; L.hero.act("idle"); L.jake.act("idle"); L.jake.pct = 0.0; L.jake.inv = 0; _tap(0, 0); _go(L, 20); ck("...and A hits the other one", L.jake.pct > 0.0, "%.0f%%" % L.jake.pct)
		if how == 0: L.jake.stocks = 1; L.jake.pos = Vector2(40, 0); L.jake.ground = false; _go(L, 220); ck("...and he can win", L.phase == "end" and L.winners == [L.hero], L.phase); if pics: await _pic(L, "jake_wins")
	# four controllers
	L = _lobby([3, 0, 5, 1], 1); var lb = L.lobby
	ck("four controllers take four places in the order they press", lb.seats.map(func(q): return q.dev) == [3, 0, 5, 1], str(lb.seats)); _tap(7, JOY_BUTTON_A); ck("a fifth has no place", lb._find(7) < 0 and lb.note != "", lb.note)
	var was: String = lb.seats[1].who; _tap(0, JOY_BUTTON_DPAD_RIGHT); ck("left and right change the fighter, only his own", lb.seats[1].who != was and lb.seats[0].who == "hero", "%s" % lb.seats[1].who); _tap(0, JOY_BUTTON_DPAD_LEFT)
	if pics: await _pic(L, "lobby4")
	_tap(5, JOY_BUTTON_B); ck("B leaves", lb.seats[2] == null and lb.humans().size() == 3, ""); _tap(5, JOY_BUTTON_A); ck("...and A is back in", lb.seats[2] != null and lb.seats[2].dev == 5, "")
	for d in [3, 0, 5]: _tap(d, JOY_BUTTON_A)
	ck("it waits for the last one", L.lobby != null, ""); _tap(1, JOY_BUTTON_A); _tap(1, JOY_BUTTON_START); ck("everybody locked + start opens the stage select page", L.lobby != null and lb.stage_page and lb.carrying[0] == 0 and lb.stage_sel == 0, "page %s carry %d sel %d" % [str(lb.stage_page), lb.carrying[0], lb.stage_sel]); if pics: await _pic(L, "stage_select")
	_tap(1, JOY_BUTTON_START); ck("...and picking a stage: free-for-all, no cutscene", L.lobby == null and L.mode == "ffa" and L.phase == "ready" and L.fighters.size() == 4 and L.brains.is_empty() and L.stage_id == "temple", L.phase); _go(L, 150)
	var F: Array = L.fighters; ck("four sides, each his own", L.foes(F[0]).size() == 3 and L.standing().size() == 4, "")
	var x0: Array = F.map(func(b): return b.pos.x); _pa(5, 0, 1.0); _go(L, 12); _pa(5, 0, 0.0); ck("each controller moves its own fighter and nobody else", F[2].pos.x > x0[2] + .5 and absf(F[0].pos.x - x0[0]) < .01 and absf(F[1].pos.x - x0[1]) < .01 and absf(F[3].pos.x - x0[3]) < .01, str(F.map(func(b): return b.pos.x)))
	_pb(3, 3); _go(L, 12); _pb(3, 3, false); ck("...and jumps its own", not F[0].ground and F[1].ground and F[2].ground and F[3].ground, ""); _go(L, 90)
	# one swing through two people
	for b in F: b.act("idle"); b.vel = Vector2.ZERO; b.pct = 0.0; b.inv = 0; b.plat = 0; b.ground = true
	F[0].pos = Vector2(0, 0); F[0].face = 1; F[1].pos = Vector2(1.0, 0); F[2].pos = Vector2(1.25, 0); F[3].pos = Vector2(-6, 0); _pa(3, 0, 1.0); _pb(3, 0); _go(L, 2); _pb(3, 0, false); _go(L, 40); _pa(3, 0, 0.0)
	ck("one smash hits both of them, once each", F[1].pct > 0.0 and is_equal_approx(F[1].pct, F[2].pct) and F[0].pct == 0.0 and F[3].pct == 0.0, str(F.map(func(b): return b.pct))); _go(L, 120)
	# a grab, and a third man
	for b in F: b.act("idle"); b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.pct = 0.0; b.inv = 0; b.grab_cd = 0; b.ground = true; b.lag = 0; b.plat = 0; b.pos.y = 0.0
	F[0].pos.x = -3.0; F[1].pos.x = 0.0; F[2].pos.x = 1.0; F[3].pos.x = 6.0; F[1].face = 1; _tap(0, 10); _go(L, 20)
	ck("the one he grabs is the one in front of him", F[1].st == "hold" and F[2].st == "held" and F[1].foe == F[2] and F[2].foe == F[1], "%s %s" % [F[1].st, F[2].st])
	F[0].pos.x = -1.1; F[0].face = 1; _tap(3, 0); _go(L, 14); ck("somebody else hits him: he lets go", F[1].st != "hold" and F[2].st != "held" and F[1].pct > 0.0, "%s %s" % [F[1].st, F[2].st]); _go(L, 90)
	# out, one after the other
	for i in [1, 2]: F[i].stocks = 1; F[i].hit_by = F[0]; F[i].hit_t = L.clock; F[i].pos = Vector2(40, 0); F[i].ground = false; _go(L, 2)
	ck("two out, the fight goes on", L.phase == "fight" and F[0].stats.kos == 2, "%s %d" % [L.phase, F[0].stats.kos]); if pics: _go(L, 20); await _pic(L, "ffa_out")
	F[3].stocks = 1; F[3].pos = Vector2(-40, 0); F[3].ground = false; _go(L, 2); ck("the last one standing wins", L.phase == "end" and L.winners == [F[0]], L.phase); _go(L, 300); if pics: await _pic(L, "ffa_win")
	_tap(3, 0); for i in 3: await m.get_tree().process_frame
	L = m.boss; ck("then back to the lobby, everybody where he sat", L.lobby != null and L.lobby.mode == "ffa" and L.lobby.seats.map(func(q): return q.dev) == [3, 0, 5, 1] and not L.lobby.seats[0].ready, L.phase)
	# teams
	Lob.last = {}; L = _lobby([0, 1], 2); lb = L.lobby; ck("teams: two against each other", lb.mode == "teams" and lb.seats[0].team != lb.seats[1].team, ""); _tap(1, JOY_BUTTON_DPAD_UP); _tap(0, JOY_BUTTON_A); _tap(1, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); ck("not all on one side", L.lobby != null and lb.note != "", lb.note)
	_tap(0, JOY_BUTTON_Y); _tap(0, JOY_BUTTON_Y); ck("Y adds computers", lb.cpus().size() == 2, ""); lb.seats[2].team = 1; lb.seats[3].team = 1; if pics: await _pic(L, "lobby_teams")
	_tap(0, JOY_BUTTON_A); _tap(1, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L, 150); F = L.fighters; for c in L.brains: c.off = true
	ck("two on two", L.mode == "teams" and L.foes(F[0]) == [F[2], F[3]] and L.brains.size() == 2, str(F.map(func(b): return b.team)))
	for b in F: b.act("idle"); b.pct = 0.0; b.inv = 0
	F[0].pos = Vector2(0, 0); F[0].face = 1; F[1].pos = Vector2(1.0, 0); F[2].pos = Vector2(1.25, 0); F[3].pos = Vector2(-6, 0); _pa(0, 0, 1.0); _pb(0, 0); _go(L, 2); _pb(0, 0, false); _go(L, 40); _pa(0, 0, 0.0)
	ck("friends cannot hurt each other", F[1].pct == 0.0 and F[2].pct > 0.0, str(F.map(func(b): return b.pct)))
	for i in [2, 3]: F[i].stocks = 1; F[i].pos = Vector2(40, 0); F[i].ground = false; _go(L, 2)
	ck("a team wins together", L.phase == "end" and L.winners == [F[0], F[1]], L.phase); _go(L, 300); if pics: await _pic(L, "teams_win")
	# together against Jake
	Lob.last = {}; Lob.rematch = false; L = _lobby([0, 1, 2, 3], 0); if pics: await _pic(L, "lobby_coop")
	for d in 4: _tap(d, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START)
	_tap(0, JOY_BUTTON_START)
	ck("four against Jake: the intro plays", L.mode == "coop" and L.cut.on and L.fighters.size() == 5 and L.jake.who == "jake" and L.jake.lives == 6 and not L.jake.human, "%d" % L.jake.lives); L.cut.done_now(); if pics: _go(L, 8); await _pic(L, "coop_ready")
	_go(L, 150); F = L.fighters; ck("everybody is there when it is over", F.all(func(b): return not b.hidden), "")
	# a controller goes
	L._on_joy(2, false); ck("a controller goes: the game waits", m.paused and L.lost.has(2), str(L.lost)); m.set_paused(false); _pb(9, 0); _pb(9, 0, false); ck("...another one takes his place", L.pads[2].only == 9 and L.lost.is_empty(), str(L.pads[2].only)); L.brain.off = true; F[2].act("idle"); L.pads[2].edges = []; F[2].cmd.buf = {}; x0 = [F[2].pos.x]; _pa(9, 0, -1.0); _go(L, 20); _pa(9, 0, 0.0); ck("...and plays him", F[2].pos.x < x0[0] - .5, "")
	F[0].stocks = 1; F[0].pos = Vector2(40, 0); F[0].ground = false; _go(L, 2); ck("player 1 out, the others fight on", L.phase == "fight", L.phase)
	L.jake.stocks = 1; L.jake.pos = Vector2(40, 0); L.jake.ground = false; _go(L, 2); ck("Jake down: all of them win", L.phase == "end" and L.result == "win" and L.winners.size() == 4, L.result); _go(L, 215); if pics: await _pic(L, "coop_win")
	_tap(1, 0); for i in 3: await m.get_tree().process_frame
	ck("...and back to the lobby", m.boss.lobby != null and m.boss.lobby.mode == "coop" and m.boss.lobby.humans().size() == 4, ""); Lob.last = {}; Lob.rematch = false
	# stage select: the new bigger space rocket ship stage
	Lob.last = {}; Lob.rematch = false; L = _lobby([0], 0); var lbs = L.lobby
	_tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START)
	ck("start opens the stage select page with the coin back in hand", L.lobby != null and lbs.stage_page and lbs.stage_sel == 0 and lbs.carrying[0] == 0, "page=%s sel=%d carry=%d" % [str(lbs.stage_page), lbs.stage_sel, lbs.carrying[0]])
	_tap(0, JOY_BUTTON_B)
	ck("B backs out of the stage select to the fighters", L.lobby != null and not lbs.stage_page and lbs.carrying[0] == -1, "")
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_DPAD_RIGHT)
	ck("right moves the hand and picks the starship card", lbs.stage_sel == 1, "sel %d" % lbs.stage_sel)
	if pics: await _pic(L, "stage_ship")
	_tap(0, JOY_BUTTON_START); _go(L, 30)
	ck("picking the ship starts the bigger space stage", L.lobby == null and L.stage_id == "ship" and L.arena != null and L.arena.get_script().resource_path == "res://scripts/fight/arena_ship.gd" and is_equal_approx(L.HALF, 13.0) and L.PLATS.size() == 5 and L.BLAST.size.x > 40.0, "stage=%s half %.1f plats %d blast %s" % [L.stage_id, L.HALF, L.PLATS.size(), str(L.BLAST)])
	ck("the ship hull is a walkable floor", L.hero.ground and absf(L.hero.pos.y) < 0.05 and absf(L.hero.pos.x) <= L.HALF, "pos %s ground %s" % [str(L.hero.pos), str(L.hero.ground)])
	if pics: await _pic(L, "ship_fight")
	L.hero.pos = Vector2(0.0, 4.3); L.hero.ground = false; L.hero.vel = Vector2.ZERO; L.hero.push = Vector2.ZERO; L.hero._air("fall"); _go(L, 40)
	ck("a ship hover platform catches a falling fighter", L.hero.ground and absf(L.hero.pos.y - 3.3) < 0.08, "pos %s ground %s" % [str(L.hero.pos), str(L.hero.ground)])
	L.cut.done_now(); L.jake.pos = Vector2(12.0, 0.0); L.hero.pos = Vector2(-12.0, 0.0); L.jake.act("idle"); L.hero.act("idle"); _go(L, 2)
	if pics: await _pic(L, "ship_wide")
	L.hero.pos = Vector2(-8.2, 0.0); L.jake.pos = Vector2(-5.0, 0.0); _go(L, 2)
	if pics: await _pic(L, "ship_circles")
	Lob.last = {}; Lob.rematch = false
	# Unique specials & up-specials: Patrick charge-throw + roll-cancel store, mud geyser, Jeff confetti vault, Mama teleport
	L = _lobby([0, 1, 2, 3], 1); var lb2 = L.lobby
	lb2.pick(0, "patrick"); lb2.pick(1, "jeff"); lb2.pick(2, "mama"); lb2.pick(3, "jake")
	for d in 4: _tap(d, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L, 150)
	var pat = L.fighters[0]; var jeff = L.fighters[1]; var mama = L.fighters[2]; var jk = L.fighters[3]
	pat.pos = Vector2(-5.0, 0.0); pat.ground = true; pat.act("idle"); pat.face = 1
	jeff.pos = Vector2(5.5, 0.0); mama.pos = Vector2(7.0, 0.0); jk.pos = Vector2(-7.5, 0.0)
	pat.attack("neutral"); _go(L, 35)
	var ch1: float = pat.pat_charge
	_pa(0, 0, 1.0); _go(L, 3); _pa(0, 0, 0.0)
	var rolled: bool = pat.st == "roll" and pat.pat_charge >= ch1 - 0.01 and pat.pat_charge > 0.2
	_go(L, 35); pat.act("idle")
	var nb0: int = L.bullets.size(); pat.attack("neutral"); _go(L, 12); _pb(0, 2); _go(L, 2); _pb(0, 2, false); _go(L, 6)
	var threw_charged: bool = L.bullets.size() > nb0 and pat.pat_charge < 0.05
	ck("patrick B charges shit throw, left/right roll-cancels keeping charge, B throws charged", ch1 > 0.2 and rolled and threw_charged, "ch=%.2f roll=%s threw=%s rem=%.2f nb=%d" % [ch1, rolled, threw_charged, pat.pat_charge, L.bullets.size() - nb0])
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets.clear()
	pat.act("idle"); pat.pos = Vector2(-5.0, 0.0); pat.ground = true; pat.face = 1; pat.used = {}; pat.cmd.buf = {}; pat.cmd.held = {}; _go(L, 2)
	_pa(0, 2, 1.0); _pb(0, 2); _go(L, 2); _pb(0, 2, false); _pa(0, 2, 0.0); _go(L, 1)
	var psm: String = pat.st + "/" + pat.move
	_go(L, 16)
	ck("patrick smash stick + special = side B T-Shirt Cannon", psm == "attack/sspec" and L.bullets.size() >= 1, "%s bullets=%d" % [psm, L.bullets.size()])
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets.clear()
	pat.pos = Vector2(-2.0, 1.5); pat.ground = false; pat.used = {}; pat.attack("rise"); _go(L, 7)
	ck("patrick up B mud geyser spawns dual globs & catapults skyward", L.bullets.size() >= 2 and pat.vel.y > 15.0, "globs=%d vy=%.1f" % [L.bullets.size(), pat.vel.y])
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets.clear()
	jeff.pos = Vector2(2.0, 1.5); jeff.ground = false; jeff.used = {}; jeff.attack("rise"); _go(L, 7)
	ck("jeff up B disco confetti vault fires confetti & backflips skyward", L.bullets.size() >= 1 and jeff.vel.y > 15.0, "proj=%d vy=%.1f" % [L.bullets.size(), jeff.vel.y])
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets.clear()
	mama.pos = Vector2(0.0, 1.0); mama.ground = false; mama.used = {}; mama.attack("rise"); _go(L, 10)
	var mid_warp: bool = mama.hidden and mama.pos.y > 5.0
	_go(L, 10); var popped: bool = not mama.hidden and mama.pos.y > 5.0
	ck("mama up B heart-kiss teleports (vanishes, warps up, reappears)", mid_warp and popped, "mid=%s pop=%s y=%.2f" % [mid_warp, popped, mama.pos.y])
	# Side B: Trashy Mama cries; Jake, close enough to hear, is forced to rush over and hand her an ice cream; she yells and knocks him back
	mama.hidden = false; mama.act("idle"); mama.pos = Vector2(-5.0, 0.0); mama.vel = Vector2.ZERO; mama.ground = true; mama.face = 1; mama.used = {}; mama.cmd.buf = {}; mama.cmd.held = {}; mama.pct = 0.0
	jk.act("idle"); jk.pos = Vector2(0.0, 0.0); jk.vel = Vector2.ZERO; jk.ground = true; jk.pct = 0.0; jk.inv = 0; jk.gift_to = null; jk.gift_phase = ""; jk.did = {}
	L.clear_gift(); _go(L, 2)
	_pa(2, 0, 1.0); _pb(2, 2); _go(L, 2); _pb(2, 2, false); _pa(2, 0, 0.0); _go(L, 1)
	var msm: String = mama.st + "/" + mama.move
	var gs := false; var off := false; var yl := false; var kn := false; var jx0: float = jk.pos.x
	for i in 240:
		_go(L, 1)
		if jk.st == "gift": gs = true
		if jk.st == "gift" and jk.gift_phase == "offer": off = true; jx0 = jk.pos.x
		if mama.clip == "sspec_yell": yl = true
		if yl and jk.st in ["hurt", "tumble"]: kn = true
	ck("mama left/right + special = side B cry; foe in range is forced to rush over with ice cream", msm == "attack/sspec" and gs and off, "%s gift=%s offer=%s" % [msm, gs, off])
	ck("...she yells at him and knocks him back", yl and kn and jk.pct >= 10.0 and absf(jk.pos.x - jx0) > 1.0, "yell=%s knocked=%s jake=%.0f dx=%.2f" % [yl, kn, jk.pct, jk.pos.x - jx0])
	L.clear_gift()
	# freshtoast2: spawns, fires bouncing crouton projectile, rockets skyward on Toaster Spring Eject
	Lob.last = {}; Lob.rematch = false
	var L3 = _lobby([0, 1], 1); var lb3 = L3.lobby
	lb3.pick(0, "freshtoast2"); lb3.pick(1, "jake")
	for d in 2: _tap(d, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L3, 150)
	var ft = L3.fighters[0]; var j3 = L3.fighters[1]
	ft.pos = Vector2(-4.0, 0.0); ft.face = 1; ft.ground = true; ft.act("idle"); j3.pos = Vector2(7.0, 0.0); j3.act("idle")
	var nb_ft: int = L3.bullets.size(); ft.attack("neutral"); _go(L3, 12)
	var fired_crumb: bool = L3.bullets.size() > nb_ft and int(L3.bullets[-1].get("bounces", 0)) == 2
	var bounced := false
	for _i in 45:
		_go(L3, 1)
		if L3.bullets.size() > nb_ft and int(L3.bullets[-1].get("bounces", 0)) < 2: bounced = true; break
	for q in L3.bullets: (q.n as Node).queue_free()
	L3.bullets.clear()
	ft.pos = Vector2(-1.5, 0.0); ft.face = 1; ft.ground = true; ft.act("idle")
	j3.pos = Vector2(0.0, 0.0); j3.pct = 0.0; j3.inv = 0; j3.act("idle")
	ft.attack("sspec"); _go(L3, 18)
	var sspec_hit: bool = j3.pct > 0.0
	ft.lag = 0; ft.vel = Vector2.ZERO; ft.pos = Vector2(-1.0, 1.0); ft.ground = false; ft.used = {}; ft._air("fall"); ft.attack("rise"); _go(L3, 8)
	ck("freshtoast2 spawns, crouton bounces, sspec hits, and toaster eject launches skyward", ft.who == "freshtoast2" and fired_crumb and bounced and sspec_hit and ft.vel.y > 16.0, "who=%s crumb=%s bounce=%s sspec=%.1f vy=%.1f" % [ft.who, fired_crumb, bounced, j3.pct, ft.vel.y])
	# Up B's launch ends in a steerable glide (states/glide.gd) that times out into a helpless fall
	j3.pos = Vector2(9.0, 0.0); j3.act("idle")
	_go(L3, 40)
	var glided: bool = ft.st == "glide"
	_ax(0, 1.0); _go(L3, 20)
	var gl_vx: float = ft.vel.x; var gl_vy: float = ft.vel.y
	_ax(0, -1.0); _go(L3, 20); _ax(0, 0.0)
	var gl_end := ""
	for _i in 120:
		_go(L3, 1)
		if ft.st != "glide": gl_end = ft.st; break
	ck("toaster eject ends in a steerable glide, then times out helpless", glided and gl_vx > 5.0 and gl_vy > -4.5 and gl_end == "air" and ft.helpless, "glide=%s vx=%.1f vy=%.1f end=%s helpless=%s" % [glided, gl_vx, gl_vy, gl_end, ft.helpless])
	# down B is the butter bounce-slam, on the floor and in the air (not Jake's shoe tying)
	var downs := []
	for on_floor in [true, false]:
		ft.lag = 0; ft.helpless = false; ft.used = {}; ft.vel = Vector2.ZERO; ft.push = Vector2.ZERO; ft.pos = Vector2(-4.0, 0.0 if on_floor else 3.0); ft.ground = on_floor
		if on_floor: ft.act("idle")
		else: ft._air("fall")
		ft.cmd.buf = {}; ft.cmd.stick = Vector2(0, -1); ft.cmd.press("special"); _go(L3, 3); ft.cmd.stick = Vector2.ZERO; downs.append(ft.move); _go(L3, 60)
	ck("freshtoast2 down B butter-slams on the floor and in the air", downs == ["dspec", "dspec"], str(downs))
	# coins: CPU coins drag around free; moving another human's coin is secret cheating unless they change it themselves before the bell
	Lob.last = {}; Lob.rematch = false; L = _lobby([0, 5], 1); var lobc = L.lobby
	ck("ffa lobby: two humans hold their own coins", lobc.carrying[0] == 0 and lobc.carrying[1] == 1 and not lobc.seats[0].ready and not lobc.seats[1].ready, str(lobc.carrying))
	_tap(0, JOY_BUTTON_A); _tap(5, JOY_BUTTON_A)
	ck("both humans place their coins on their portraits", lobc.seats[0].ready and lobc.seats[1].ready and lobc.carrying[0] == -1 and lobc.carrying[1] == -1, "")
	_tap(0, JOY_BUTTON_Y); ck("Y adds a CPU seat whose coin rests on its portrait", lobc.seats[2] != null and lobc.seats[2].dev == Pad_.CPU and lobc.carrying[2] == -1 and lobc._coin_holder(2) == -1 and lobc.seats[2].who == "hero", str(lobc.seats[2]))
	if pics: await _pic(L, "coin_lobby")
	lobc._move_cursor_to(0, lobc._rest_coin_pos(2)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	ck("A on a resting CPU coin picks it up into the free hand", lobc.carrying[0] == 2 and lobc._coin_holder(2) == 0, "carry %d" % lobc.carrying[0])
	lobc._move_cursor_to(0, Vector2(lobc._tile_cx[4], lobc._tile_y + lobc._tile_h * .55)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	ck("dropping the CPU coin on Mama moves the CPU's fighter: no penalty", lobc.seats[2].who == "mama" and lobc.carrying[0] == -1 and lobc.seats[0].ready and lobc.tampered_by.is_empty(), "%s carry %d tamper %s" % [lobc.seats[2].who, lobc.carrying[0], str(lobc.tampered_by)])
	lobc._move_cursor_to(0, lobc._rest_coin_pos(1)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	ck("picking up another human's coin takes it out of their locked state", lobc.carrying[0] == 1 and not lobc.seats[1].ready and lobc._coin_holder(1) == 0, "carry %d ready %s" % [lobc.carrying[0], str(lobc.seats[1].ready)])
	lobc._move_cursor_to(0, Vector2(lobc._tile_cx[2], lobc._tile_y + lobc._tile_h * .55)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	ck("dropping it elsewhere changes their fighter and records the secret tamper", lobc.seats[1].who == "patrick" and lobc.seats[1].ready and lobc.carrying[0] == -1 and lobc.tampered_by.get(1, -1) == 0 and lobc.tamper_who.get(1, "") == "patrick", "%s tamper %s" % [lobc.seats[1].who, str(lobc.tampered_by)])
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); ck("battle starts with the victim still on the thief's pick", L.lobby == null and L.hero.who == "hero" and L.fighters[1].who == "patrick", L.phase)
	var cf = L.fighters[0]; _go(L, 2)
	ck("the thief's first life: half speed", cf.cheater and is_equal_approx(cf.spd(), 0.5) and L.fighters[1].cheater == false and L.fighters[2].cheater == false, "cheat %s spd %.2f" % [str(cf.cheater), cf.spd()])
	ck("...and a white DUNCE paper cap over his head for that first life", cf.dunce != null and cf.dunce.visible and cf.dunce.get_child_count() >= 2 and String((cf.dunce.get_child(1) as Label3D).text).replace("\n", "") == "DUNCE", "dunce %s vis %s kids %d st %s hid %s stocks %d lives %d phase %s" % [str(cf.dunce), str(cf.dunce.visible) if cf.dunce else "none", cf.dunce.get_child_count() if cf.dunce else 0, cf.st, str(cf.hidden), cf.stocks, cf.lives, L.phase])
	if pics: _go(L, 20); await _pic(L, "cheater_hat")
	cf.stocks = cf.lives - 1; _go(L, 1)
	ck("his second stock: speed and cap both gone (only one stock punished)", is_equal_approx(cf.spd(), 1.0) and not cf.dunce.visible, "spd %.2f vis %s" % [cf.spd(), str(cf.dunce.visible)])
	# if the victim changes their fighter themselves before the fight, the thief walks free
	Lob.last = {}; Lob.rematch = false; L = _lobby([0, 5], 1); lobc = L.lobby
	_tap(0, JOY_BUTTON_A); _tap(5, JOY_BUTTON_A)
	lobc._move_cursor_to(0, lobc._rest_coin_pos(1)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	lobc._move_cursor_to(0, Vector2(lobc._tile_cx[2], lobc._tile_y + lobc._tile_h * .55)); L.tick(DT); _tap(0, JOY_BUTTON_A)
	ck("theft again in a fresh lobby", lobc.tampered_by.get(1, -1) == 0 and lobc.seats[1].who == "patrick", str(lobc.tampered_by))
	lobc._move_cursor_to(1, lobc._rest_coin_pos(1)); L.tick(DT); _tap(5, JOY_BUTTON_A)
	ck("the victim picks their own coin back up", lobc.carrying[1] == 1 and not lobc.seats[1].ready, "carry %d" % lobc.carrying[1])
	lobc._move_cursor_to(1, Vector2(lobc._tile_cx[4], lobc._tile_y + lobc._tile_h * .55)); L.tick(DT); _tap(5, JOY_BUTTON_A)
	ck("victim changing their own pick clears the tamper", lobc.seats[1].who == "mama" and lobc.tampered_by.is_empty() and lobc.seats[1].ready, "%s %s" % [lobc.seats[1].who, str(lobc.tampered_by)])
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L, 2)
	ck("so the thief is NOT punished: full speed, no dunce cap", L.fighters[0].cheater == false and not is_equal_approx(L.fighters[0].spd(), 0.5) and L.fighters[0].dunce == null, "cheat %s spd %.2f" % [str(L.fighters[0].cheater), L.fighters[0].spd()])
	# lives selector: 1..10 and infinite, chosen in the lobby and kept for the fight
	Lob.last = {}; Lob.rematch = false; Lob.lives_sel = 2; L = _lobby([0], 0); var lbl = L.lobby
	ck("lives selector starts at 3", lbl.lives() == 3 and lbl.lives_text() == "3", lbl.lives_text())
	_pa(0, 5, 1.0); ck("RT steps lives up once", lbl.lives() == 4, lbl.lives_text())
	for i in 3: _pa(0, 5, 1.0)
	ck("...holding the trigger does not repeat", lbl.lives() == 4, lbl.lives_text())
	_pa(0, 5, 0.0); _pa(0, 4, 1.0); ck("LT steps it back down", lbl.lives() == 3, lbl.lives_text()); _pa(0, 4, 0.0)
	lbl.step_lives(-1); lbl.step_lives(-1); ck("down to one life", lbl.lives() == 1 and lbl.lives_text() == "1", lbl.lives_text())
	lbl.step_lives(-1); ck("one more: infinite", lbl.lives() == -1 and lbl.lives_text() == "∞", lbl.lives_text())
	lbl.step_lives(1); ck("and round again to one", lbl.lives() == 1, lbl.lives_text())
	m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame
	if pics: await _pic(L, "lives_one")
	_tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START)
	ck("one-life pick opens the stage page", L.lobby != null and lbl.stage_page, "")
	_tap(0, JOY_BUTTON_START)
	ck("one life each in the fight", L.lobby == null and L.lives_set == 1 and L.hero.lives == 1 and L.jake.lives == 1 and L.hero.stocks == 1 and L.jake.stocks == 1, "%d/%d" % [L.hero.lives, L.jake.lives])
	L.cut.done_now(); _go(L, 150); L.hero.pos = Vector2(40.0, 0.0); L.hero.ground = false; _go(L, 3)
	ck("with one life a single fall ends it", L.phase == "end" and L.result == "lose", L.phase)
	Lob.last = {}; Lob.rematch = false; Lob.lives_sel = 2; L = _lobby([0], 0); lbl = L.lobby
	lbl.step_lives(-3); ck("steps wrap round to infinite", lbl.lives() == -1 and lbl.lives_text() == "∞", lbl.lives_text())
	m.queue_redraw(); await m.get_tree().process_frame; await m.get_tree().process_frame
	if pics: await _pic(L, "lives_inf")
	_tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
	ck("infinite lives in the fight", L.lobby == null and L.lives_set == -1 and L.hero.lives == L.ENDLESS and L.jake.lives == L.ENDLESS and L.hero.stocks == L.ENDLESS, "%d %d" % [L.hero.lives, L.jake.lives])
	L.cut.done_now(); _go(L, 150); L.hero.pos = Vector2(40.0, 0.0); L.hero.ground = false; _go(L, 3)
	ck("infinite lives: a fall costs one of a million and the fight goes on", L.phase == "fight" and L.hero.stocks == L.ENDLESS - 1 and L.jake.stocks == L.ENDLESS, "%s %d" % [L.phase, L.hero.stocks])
	# coop: Jake still gets one extra life per extra player on top of the chosen amount
	Lob.last = {}; Lob.rematch = false; Lob.lives_sel = 2; L = _lobby([0, 1], 0); lbl = L.lobby; lbl.step_lives(-1)
	_tap(0, JOY_BUTTON_A); _tap(1, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
	ck("coop two players at two lives: Jake has three", L.lobby == null and L.hero.lives == 2 and L.fighters[1].lives == 2 and L.jake.lives == 3, "%d %d" % [L.fighters[1].lives, L.jake.lives])
	Lob.lives_sel = 2; Lob.last = {}; Lob.rematch = false
	await _identity(L)
# pictures of the rocket ship stage itself, from the fight camera and from outside: "shipview"
func _shipview() -> void:
	Lobby_.last = {}; Lobby_.rematch = false; var L = _lobby([0], 0)
	_tap(0, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_DPAD_RIGHT); _tap(0, JOY_BUTTON_START); _go(L, 5)
	L.set_viewports_frozen(false); L.cut.done_now(); L.jake.pos = Vector2(4.0, 0.0); L.hero.pos = Vector2(-4.0, 0.0); _go(L, 20)
	await _pic(L, "ship_start")
	L.hero.pos = Vector2(12.0, 0.0); L.jake.pos = Vector2(-12.0, 0.0); _go(L, 2)
	await _pic(L, "ship_full")
	var cam := Camera3D.new(); cam.fov = 30.0; cam.far = 300.0; L.world.add_child(cam)
	var k := 0
	for q in [[Vector3(0, 1.5, 34.0), Vector3(0, 1.0, 0)], [Vector3(-8.0, 1.5, 15.0), Vector3(-8.0, 0.3, 0)], [Vector3(4.0, 3.0, 26.0), Vector3(4.0, 1.0, 0)]]:
		cam.look_at_from_position(q[0], q[1]); cam.current = true
		for i in 2: await m.get_tree().process_frame
		await shot("ship_cam%d" % k); k += 1
func _pic(L, n: String) -> void:
	L.set_viewports_frozen(false); L.camera.track(1.0, true); for b in L.fighters: b.draw_pose(DT)
	await shot(n)
# The select-screen portraits: one bust of each fighter on the lobby stage, as a square PNG (needs a display: run without --headless).
func _portraits(a: Array = []) -> void:
	var Roster_ = preload("res://scripts/fight/roster.gd")
	var only: String = a[4] if a.size() > 4 else ""      # optional: just this one fighter's portrait
	var dir := ProjectSettings.globalize_path("res://art/fight/portraits"); DirAccess.make_dir_recursive_absolute(dir)
	Lobby_.last = {}; Lobby_.rematch = false; m.start_run("a2_0", 0); var L = m.boss; var lb = L.lobby
	L.set_viewports_frozen(false); lb.mode = "ffa"; lb.live_models = true; L.fx.visible = false
	# who: [how far the camera stands, how far above (+) or below (-) his head the middle of the picture is]
	var framing := {"hero": [1.95, 0.05], "jake": [1.62, -0.05], "patrick": [1.66, -0.06], "jeff": [1.85, 0.02], "mama": [1.58, -0.06], "cannon": [1.58, -0.06], "freshtoast2": [3.85, -0.38], "cam": [1.62, -0.04]}
	var cam := Camera3D.new(); cam.fov = 26.0; cam.near = .05; cam.far = 200.0; L.world.add_child(cam)
	for who in Roster_.LIST:
		if only != "" and who != only: continue
		lb.seats[0] = lb.seat(who, Pad_.LOCAL); lb._stand(0)
		for i in 24: L.tick(DT)
		var b = lb.models[0]; b.rig.rotation.y = 0.12
		var hd: Vector3 = b.rig.pts.get("HD", Vector3(b.pos.x, 1.55, 0))
		var fr: Array = framing.get(who, [1.62, -0.06])
		cam.current = true; cam.look_at_from_position(Vector3(hd.x + 0.06, hd.y + fr[1], hd.z + fr[0]), Vector3(hd.x, hd.y + fr[1], hd.z), Vector3.UP)
		L.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		for i in 3: await m.get_tree().process_frame
		var img: Image = L.vp.get_texture().get_image(); var sz: Vector2i = img.get_size(); var side: int = mini(sz.y, sz.x)
		var out_img := img.get_region(Rect2i((sz.x - side) / 2, 0, side, side)); out_img.resize(320, 320, Image.INTERPOLATE_LANCZOS)
		var path := "%s/%s.png" % [dir, who]; out_img.save_png(path)
		print("portrait ", who, " hd ", hd, " img ", sz, " -> ", path)
	lb.seats[0] = null; lb._stand(0); L.fx.visible = true; cam.queue_free(); L.arena.cam.current = true
# N whole fights of four computers: nothing may break, somebody must win
func _brawl(n: int) -> void:
	for i in n:
		seed(i + 1); Lobby_.last = {}; var how: int = int(OS.get_environment("HOW")); var L = _lobby([0, 1, 2, 3], how); for d in 4: _tap(d, JOY_BUTTON_A)
		_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
		L.cut.done_now(); L.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED; L.rng.seed = i; L.puke.rng.seed = i; _all_bots(L, i + 3); var t0 := Time.get_ticks_msec(); var worst := 0
		while L.phase != "end" and L.clock < 400.0: var u := Time.get_ticks_usec(); var was: Array = L.fighters.map(func(b): return b.st + ":" + b.move); L.tick(DT); u = Time.get_ticks_usec() - u; worst = maxi(worst, u); if u > 60000: print("spike %.0f ms at %.2f %s -> %s" % [u / 1000.0, L.clock, was, L.fighters.map(func(b): return b.st + ":" + b.move)])
		print("%s brawl %s %d: %s after %.0f s, lives %s, dealt %s, kos %s; %.2f ms a step, worst %.1f" % ["PASS" if L.phase == "end" else "FAIL", L.mode, i, L.winners.map(func(b): return L.name_of(b)), L.clock, L.fighters.map(func(b): return b.stocks), L.fighters.map(func(b): return int(b.stats.dealt)), L.fighters.map(func(b): return b.stats.kos), (Time.get_ticks_msec() - t0) / (L.clock * 60.0), worst / 1000.0])

# every fighter against every other, computer against computer, from both sides: "tier <reps> <part> <parts>" (tools run the parts side by side)
func _tier(reps: int, part: int, parts: int) -> void:
	var who: Array = preload("res://scripts/fight/roster.gd").names(); var i := -1; var n := 0
	for r in reps:
		for a in who:
			for b in who:
				if a == b: continue
				i += 1
				if i % parts != part: continue
				if i < int(OS.get_environment("FROM")): continue
				if OS.get_environment("ONLY") != "" and not OS.get_environment("ONLY") in [a, b]: continue
				if int(OS.get_environment("MAX")) > 0 and n >= int(OS.get_environment("MAX")): return      # memory piles up with every match: run in batches
				n += 1
				seed(i + 1); Lobby_.last = {}; Lobby_.rematch = false; var L = _lobby([0, 1], 1)
				L.lobby.pick(0, a); L.lobby.pick(1, b); for d in 2: _tap(d, JOY_BUTTON_A)
				_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
				L.cut.done_now(); L.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED; L.rng.seed = i; L.puke.rng.seed = i; _all_bots(L, i + 3)
				var t0 := Time.get_ticks_msec(); var big: float = DT * float(maxi(1, int(OS.get_environment("FAST"))))
				var k := 0
				while L.phase != "end" and L.clock < 240.0 and k < 20000: L.tick(big); k += 1
				if L.phase != "end" and L.clock < 240.0: print("STUCK %s %s phase=%s finished=%s frozen=%s clock=%.1f" % [a, b, L.phase, L.finished, L.frozen, L.clock]); continue
				print("TOOK %.1f s for %.0f s of fight" % [(Time.get_ticks_msec() - t0) / 1000.0, L.clock])
				var x = L.fighters[0]; var y = L.fighters[1]
				print("TIER %s %s %d %d %d %d %d %d" % [x.who, y.who, x.stocks, y.stocks, int(x.stats.dealt), int(y.stats.dealt), int(x.pct), int(y.pct)])

# where a step's time goes with everybody in it: "cost"
func _cost() -> void:
	for how in [["two", 1], ["five", 4]]:
		seed(3); Lobby_.quick = how[1] == 1; Lobby_.last = {}; Lobby_.rematch = false; var L
		if how[1] == 1: m.start_run("a2_4b", 0); L = m.boss
		else: L = _lobby([0, 1, 2, 3], 0); for d in 4: _tap(d, JOY_BUTTON_A); _tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
		L.cut.done_now(); L.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED; _all_bots(L, 5); _go(L, 160); var spikes := []; var t0 := Time.get_ticks_usec()
		for i in 1200:
			var u := Time.get_ticks_usec(); L.tick(DT); u = Time.get_ticks_usec() - u
			if u > 40000: spikes.append([i, u / 1000, L.fighters.map(func(b): return b.st + ":" + b.move)])
		var all := (Time.get_ticks_usec() - t0) / 1200.0; var T := {}
		for q in [["draw_pose", func(): for b in L.fighters: b.draw_pose(DT)], ["state step", func(): for b in L.fighters: b.step()], ["hits", func(): L._hits()], ["puke", func(): L.puke.step(); L.puke.show_all()], ["dress", func(): L._dress(DT)], ["fx", func(): L.fx.tick(DT)], ["arena", func(): L.arena.tick(DT, L.beat)], ["brains", func(): for c in L.brains: c.step()]]:
			var u := Time.get_ticks_usec(); for i in 100: q[1].call()
			T[q[0]] = snappedf((Time.get_ticks_usec() - u) / 100000.0, .01)
		print("%s: %.2f ms a step; %s; spikes %s" % [how[0], all / 1000.0, T, spikes])

# what the graphics chip is given with two and with five of them, and what each fighter's parts weigh: "crowd"
func _crowd() -> void:
	for n in [1, 4]:
		Lobby_.last = {}; Lobby_.rematch = false; var L = _lobby(range(n), 0); for d in n: _tap(d, JOY_BUTTON_A)
		L.cut.done_now(); L.set_viewports_frozen(false); _go(L, 150); L.brain.off = true; await shot("crowd%d" % n); await shot("crowd%d" % n)
		print("%d fighters: draws %d + shadow %d, triangles %d + shadow %d" % [L.fighters.size(), L.vp.get_render_info(0, 2), L.vp.get_render_info(1, 2), L.vp.get_render_info(0, 1), L.vp.get_render_info(1, 1)])
		if n > 1:
			for z in [1.0, 3.0, 6.0, 10.0]: L.vp.mesh_lod_threshold = z; await shot("lod%d" % z); await shot("lod%d" % z); print("  lod %.0f: triangles %d + shadow %d, shadows from %s" % [z, L.vp.get_render_info(0, 1), L.vp.get_render_info(1, 1), L.hero.rig.meshes().filter(func(x): return x.cast_shadow and x.is_visible_in_tree() and x.layers != 0).map(func(x): return String(x.name))])
		for b in [L.hero, L.jake]:
			var by := []
			for mi in b.rig.meshes():
				if not mi.is_visible_in_tree() or mi.layers == 0 or mi.mesh == null: continue
				var t := 0; for s in mi.mesh.get_surface_count(): var k: int = mi.mesh.surface_get_array_index_len(s) if mi.mesh is ArrayMesh else 300; t += k / 3
				by.append([t, String(mi.name), mi.cast_shadow])
			by.sort_custom(func(x, y): return x[0] > y[0]); print("  ", b.who, " ", by.size(), " meshes, ", by.reduce(func(a, x): return a + x[0], 0), " triangles: ", by.slice(0, 8))

func _mamababy(_L) -> void:
	var Lob = Lobby_
	Lob.last = {}; Lob.rematch = false
	var L2 = _lobby([0, 1, 2, 3], 1); var lb = L2.lobby
	lb.pick(0, "mama"); lb.pick(1, "jake"); lb.pick(2, "hero"); lb.pick(3, "patrick")
	for d in 4: _tap(d, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L2, 60)
	L2.cut.done_now(); _go(L2, 140)
	var mama = L2.fighters[0]; var jk = L2.fighters[1]
	L2.fighters[2].pos = Vector2(-7.5, 0.0); L2.fighters[3].pos = Vector2(7.5, 0.0)
	mama.pos = Vector2(-3.0, 0.0); mama.face = 1; mama.ground = true; mama.act("idle")
	jk.pos = Vector2(6.0, 0.0); jk.face = -1; jk.ground = true; jk.act("idle")
	_go(L2, 5)
	# 1. neutral X gives birth, moveset stays pregnant
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false)
	ck("mama neutral X starts birth", mama.st == "attack" and mama.move == "neutral", "%s %s" % [mama.st, mama.move])
	_go(L2, 55)
	ck("baby born on cord; moveset still pregnant", L2.baby != null and L2.baby.active and L2.baby.stage == 1 and mama.clip_swap.is_empty() and absf(float(mama.ST.power) - 1.08) < 0.001 and mama.rig.belly_flat > 0.5,
		"stage=%s swap=%s power=%s flat=%s" % [L2.baby.stage if L2.baby else -9, mama.clip_swap, mama.ST.power, mama.rig.belly_flat])
	_pa(0, 0, -.5); _go(L2, 14); ck("no waddle once the baby is out", mama.st == "walk" and mama.clip == "walk_born", "%s %s" % [mama.st, mama.clip])
	_pa(0, 0, 0.0); _go(L2, 12); mama.pos.x = -3.0; mama.vel = Vector2.ZERO; mama.face = 1; mama.act("idle")
	# 2. down X cuts the cord and spawns the crib
	_pa(0, 1, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 1, 0.0)
	ck("down X on the cord starts cordcut", mama.st == "attack" and mama.move == "cordcut", "%s %s" % [mama.st, mama.move])
	_go(L2, 12)
	ck("cord cut: loose baby, open crib, moveset unchanged", L2.baby.stage == 2 and L2.crib != null and L2.crib.is_open() and mama.clip_swap.is_empty(),
		"stage=%s crib=%s swap=%s" % [L2.baby.stage, L2.crib != null and L2.crib.is_open(), mama.clip_swap])
	_go(L2, 22)
	if DisplayServer.get_name() != "headless": await shot("mama_crib")
	# 3. pick up the baby with A
	_pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false)
	ck("A picks up the loose baby", L2.holding_baby(mama), "stage=%s held=%s" % [L2.baby.stage, L2.baby.held])
	# 4. throw it toward the crib with A + stick toward crib
	var toward := signf(L2.crib.x - mama.pos.x)
	_pa(0, 0, toward); _pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false); _pa(0, 0, 0.0)
	_go(L2, 25)
	ck("thrown baby lands in the crib: faster/weaker moveset", L2.baby.stage == 5 and not mama.clip_swap.is_empty() and absf(float(mama.ST.power) - 0.82) < 0.001 and float(mama.ST.run) > 12.0,
		"stage=%s swap=%s power=%s run=%s flat=%s p=%s vel=%s crib=%s,%s" % [L2.baby.stage, mama.clip_swap, mama.ST.power, mama.ST.run, mama.rig.belly_flat, L2.baby.p, L2.baby.vel, L2.crib.x if L2.crib else -99, L2.crib.y if L2.crib else -99])
	# 5. down X after birth is the twerk and hits
	_go(L2, 20); mama.pos = Vector2(-3.0, 0.0); mama.vel = Vector2.ZERO; mama.push = Vector2.ZERO; mama.act("idle"); mama.face = 1
	jk.pos = Vector2(-2.1, 0.0); jk.vel = Vector2.ZERO; jk.push = Vector2.ZERO; jk.pct = 0.0; jk.act("idle"); jk.ground = true
	_pa(0, 1, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 1, 0.0)
	var twk: bool = mama.move == "twerk"
	if DisplayServer.get_name() != "headless":
		_go(L2, 9); await shot("mama_twerk"); _go(L2, 39)
	else:
		_go(L2, 48)
	ck("post-birth down X is twerk and hits", twk and jk.pct > 0.0, "move=%s jk pct=%.1f" % [mama.move, jk.pct])
	# 6. neutral X after birth: call the baby back out of the crib and inside her -> pregnant again
	jk.pos = Vector2(6.0, 0.0); jk.act("idle"); jk.pct = 0.0; jk.push = Vector2.ZERO
	_go(L2, 10); mama.pos = Vector2(-3.0, 0.0); mama.act("idle")
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false)
	ck("post-birth neutral X starts recall", mama.st == "attack" and mama.move == "recall", "%s %s" % [mama.st, mama.move])
	_go(L2, 100)
	ck("baby crawls out of crib and back inside: pregnant again", (not L2.baby.active) and mama.clip_swap.is_empty() and absf(float(mama.ST.power) - 1.08) < 0.001 and (L2.crib == null or not L2.crib.is_open()) and mama.rig.belly_flat < 0.5,
		"baby=%s swap=%s power=%s crib=%s flat=%s" % [L2.baby.active, mama.clip_swap, mama.ST.power, L2.crib != null and L2.crib.is_open(), mama.rig.belly_flat])
	mama.act("idle"); _pa(0, 0, -.5); _go(L2, 14); ck("she waddles again with the baby back in her", mama.st == "walk" and mama.clip == "walk", "%s %s" % [mama.st, mama.clip]); _pa(0, 0, 0.0); _go(L2, 12)
	# 7. 2.5 s without picking the baby up: it crawls back inside her
	mama.pos = Vector2(2.0, 0.0); mama.face = 1; mama.act("idle")
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _go(L2, 62)
	_pa(0, 1, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 1, 0.0); _go(L2, 12)
	_go(L2, 65)
	ck("loose baby still waiting under 2.5 s", L2.baby.stage == 2 and L2.baby.loose_t > 0.0, "stage=%s t=%.2f" % [L2.baby.stage, L2.baby.loose_t])
	_go(L2, 70)
	_go(L2, 15)
	ck("after 2.5 s the baby starts crawling back inside her", L2.baby.stage in [6, 7], "stage=%s" % L2.baby.stage)
	_go(L2, 90)
	ck("...and she is pregnant again, crib gone", (not L2.baby.active) and mama.clip_swap.is_empty() and (L2.crib == null or not L2.crib.is_open()), "baby=%s crib=%s" % [L2.baby.active, L2.crib != null and L2.crib.is_open()])
	# 8. thrown off the stage: the baby turns Superman (pose + shockwave rings), flies back into her and re-pregnates her
	mama.pos = Vector2(7.6, 0.0); mama.face = 1; mama.act("idle"); jk.pos = Vector2(0.0, 0.0); jk.act("idle")
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _go(L2, 62)
	_pa(0, 1, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 1, 0.0); _go(L2, 12)
	_go(L2, 22)
	_pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false)
	_pa(0, 0, 1.0); _pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false); _pa(0, 0, 0.0)
	var seen_super := false; var pose_ok := false; var wave_ok := false; var shots := 0
	for i in 150:
		_go(L2, 1)
		if L2.baby == null or not L2.baby.active: break
		if L2.baby.stage == 8:
			seen_super = true
			if absf(L2.baby.root.rotation.x - PI * 0.5) < 0.06 and absf(L2.baby.arm_r.rotation.x + 2.18) < 0.25 \
					and L2.baby.leg_r.rotation.x > 1.0 and L2.baby.leg_l.rotation.x > 1.0:
				pose_ok = true
			if L2.baby.super_wave.size() >= 2 and L2.baby.super_wave[0].visible and L2.baby.super_wave[0].material_override.albedo_color.a > 0.0:
				wave_ok = true
			if DisplayServer.get_name() != "headless" and shots < 4 and L2.camera.view.grow(-1.5).has_point(L2.baby.p) and i % 2 == 0:
				await shot("mama_superman_%d" % shots); shots += 1
	if DisplayServer.get_name() != "headless": await shot("mama_slam")
	ck("thrown off the stage: baby turns Superman, shockwave around it, flies into mama -> pregnant again",
		seen_super and pose_ok and wave_ok and not L2.baby.active and mama.clip_swap.is_empty() \
		and absf(float(mama.ST.power) - 1.08) < 0.001 and (L2.crib == null or not L2.crib.is_open()),
		"super=%s pose=%s wave=%s baby=%s swap=%s power=%s crib=%s" % [seen_super, pose_ok, wave_ok, L2.baby.active, mama.clip_swap, mama.ST.power, L2.crib != null and L2.crib.is_open()])
	# 9. KO while in the crib resets her to pregnant
	mama.pos = Vector2(2.0, 0.0); mama.face = 1; mama.act("idle"); jk.pos = Vector2(6.0, 0.0); jk.act("idle")
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _go(L2, 62)
	_pa(0, 1, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 1, 0.0); _go(L2, 12)
	_go(L2, 22)
	_pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false)
	_pa(0, 0, 1.0); _pb(0, JOY_BUTTON_A, true); _go(L2, 2); _pb(0, JOY_BUTTON_A, false); _pa(0, 0, 0.0); _go(L2, 25)
	var born_ok: bool = not mama.clip_swap.is_empty()
	L2._ko(mama); _go(L2, 5)
	ck("KO after the birth resets her to the pregnant moveset", born_ok and mama.clip_swap.is_empty() and (L2.crib == null or not L2.crib.is_open()), "born=%s swap=%s" % [born_ok, mama.clip_swap])
	# 10. side B: left/right + special cries; a foe in range rushes over with ice cream, she yells and knocks him back
	mama.act("idle"); mama.pos = Vector2(-4.0, 0.0); mama.face = 1; mama.vel = Vector2.ZERO; mama.ground = true; mama.used = {}; mama.cmd.buf = {}; mama.cmd.held = {}
	jk.act("idle"); jk.pos = Vector2(1.6, 0.0); jk.face = -1; jk.vel = Vector2.ZERO; jk.ground = true; jk.pct = 0.0; jk.inv = 0; jk.gift_to = null; jk.gift_phase = ""; jk.did = {}
	L2.clear_gift(); _go(L2, 4)
	var jx0: float = jk.pos.x
	_pa(0, 0, 1.0); _pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false); _pa(0, 0, 0.0)
	_go(L2, 1); var msm: String = mama.st + "/" + mama.move
	var gs := false; var off := false; var yl := false; var kn := false
	for i in 240:
		_go(L2, 1)
		if jk.st == "gift": gs = true
		if jk.st == "gift" and jk.gift_phase == "offer": off = true
		if mama.clip == "sspec_yell": yl = true
		if yl and jk.st in ["hurt", "tumble"]: kn = true
	ck("mama left/right + special = side B cry; foe in range is forced to rush over with ice cream", msm == "attack/sspec" and gs and off, "%s gift=%s offer=%s" % [msm, gs, off])
	ck("...she yells at him and knocks him back", yl and kn and jk.pct >= 10.0 and absf(jk.pos.x - jx0) > 1.5, "yell=%s knocked=%s jake=%.0f dx=%.2f" % [yl, kn, jk.pct, jk.pos.x - jx0])
	L2.clear_gift()
	Lob.last = {}; Lob.rematch = false

# Cannon Mama: palette clone of Trashy Mama, neutral X fires the baby like a cannonball that explodes on solids or fighters
func _cannon(_L) -> void:
	var Lob = Lobby_
	var Roster_ = preload("res://scripts/fight/roster.gd")
	Lob.last = {}; Lob.rematch = false
	var L2 = _lobby([0, 1, 2, 3], 1); var lb = L2.lobby
	lb.pick(0, "cannon"); lb.pick(1, "jake"); lb.pick(2, "hero"); lb.pick(3, "patrick")
	for d in 4: _tap(d, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); _go(L2, 60)
	L2.cut.done_now(); _go(L2, 140)
	var cm = L2.fighters[0]; var jk = L2.fighters[1]
	ck("cannon is a roster fighter and can be picked", cm.who == "cannon" and Roster_.LIST.has("cannon") and lb.tiles_hit.size() == Roster_.LIST.size(), "who=%s tiles=%d" % [cm.who, lb.tiles_hit.size()])
	# her three albedo sheets are the cannon palette
	var tex := {}
	for mi in cm.rig.meshes():
		var m := mi as MeshInstance3D
		if m.mesh == null: continue
		for s in m.mesh.get_surface_count():
			var mt = m.get_surface_override_material(s) if m.get_surface_override_material(s) else m.mesh.surface_get_material(s)
			if mt is ShaderMaterial and mt.has_meta("was"): mt = mt.get_meta("was")      # the toon wrapper keeps the base material
			if mt is BaseMaterial3D and String(mt.resource_name) in ["mama_body", "mama_head", "mama_acc"]:
				var tx: Texture2D = (mt as BaseMaterial3D).albedo_texture
				tex[String(mt.resource_name)] = tx.resource_path if tx != null else ""
	ck("her body, head and accessories wear the cannon palette", tex.size() == 3 and tex.values().all(func(p): return p.contains("palettes/cannon_")), str(tex))
	# 1. neutral X: baby is fired as a violet cannonball; hitting the other fighter sets it off
	cm.pos = Vector2(-3.0, 0.0); cm.face = 1; cm.vel = Vector2.ZERO; cm.push = Vector2.ZERO; cm.ground = true; cm.plat = 0; cm.act("idle")
	jk.pos = Vector2(3.2, 0.0); jk.face = -1; jk.vel = Vector2.ZERO; jk.push = Vector2.ZERO; jk.ground = true; jk.plat = 0; jk.pct = 0.0; jk.inv = 0; jk.act("idle")
	L2.fighters[2].pos = Vector2(6.8, 0.0); L2.fighters[2].vel = Vector2.ZERO; L2.fighters[2].act("idle")
	L2.fighters[3].pos = Vector2(7.8, 0.0); L2.fighters[3].vel = Vector2.ZERO; L2.fighters[3].act("idle")
	_go(L2, 6)
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false)
	ck("cannon neutral X starts the neutral special", cm.st == "attack" and cm.move == "neutral", "%s %s" % [cm.st, cm.move])
	var spawned := false; var violet := false; var flat_shot := 0.0; var blasted := false; var mid_shot := false; var boom_shot := false; var launch_shot := false
	for i in 150:
		_go(L2, 1)
		if L2.baby != null and L2.baby.active:
			if not spawned and L2.baby.stage == 9 and L2.baby.cannon:
				spawned = true; flat_shot = cm.rig.belly_flat
				if DisplayServer.get_name() != "headless" and not launch_shot:
					await shot("cannon_launch"); launch_shot = true
				for mi in L2.baby.find_children("*", "MeshInstance3D", true, false):
					var mm := (mi as MeshInstance3D).material_override as StandardMaterial3D
					if mm != null and (mm.albedo_color.is_equal_approx(Color("9531e0")) or mm.albedo_color.is_equal_approx(Color("a035f2")) or mm.albedo_color.is_equal_approx(Color("2d3880"))):
						violet = true
			if DisplayServer.get_name() != "headless" and not mid_shot and L2.baby.p.x > 0.2:
				await shot("cannon_shot"); mid_shot = true
		elif spawned and not blasted:
			blasted = true
			if DisplayServer.get_name() != "headless" and not boom_shot:
				_go(L2, 12); await shot("cannon_boom"); boom_shot = true
			break
	ck("neutral X fires the baby as a violet cannonball (stage 9, belly down)", spawned and violet and flat_shot > 0.5, "spawn=%s violet=%s flat=%.2f" % [spawned, violet, flat_shot])
	ck("cannonball hits the fighter it touches and explodes: he takes damage, she is pregnant again", blasted and jk.pct > 0.0 and not L2.baby.active and int(L2.baby.blasts) == 1 and cm.rig.belly_flat < 0.1,
		"blast=%s jk=%.1f blasts=%s flat=%.2f" % [blasted, jk.pct, L2.baby.blasts, cm.rig.belly_flat])
	# 2. everybody out of the way (up on the platforms): it lands on the stage floor and explodes there
	var plats := [[6.8, 0.0, 0], [4.5, 2.75, 2], [5.5, 2.75, 2], [0.0, 5.35, 3]]      # x, y, platform
	var who_list := [cm, jk, L2.fighters[2], L2.fighters[3]]
	for i in 4:
		var b = who_list[i]; b.pos = Vector2(plats[i][0], plats[i][1]); b.vel = Vector2.ZERO; b.push = Vector2.ZERO
		b.ground = true; b.plat = int(plats[i][2]); b.lag = 0; b.act("idle")
	cm.pos = Vector2(-3.0, 0.0); cm.face = 1; cm.plat = 0
	_go(L2, 12)
	cm.pos = Vector2(-3.0, 0.0); cm.vel = Vector2.ZERO; cm.push = Vector2.ZERO; cm.face = 1; cm.ground = true; cm.plat = 0; cm.act("idle")
	var jk_before: float = jk.pct
	_pb(0, JOY_BUTTON_X, true); _go(L2, 2); _pb(0, JOY_BUTTON_X, false)
	var spawned2 := false; var solid_blast := false; var last_p := Vector2.ZERO
	for i in 150:
		_go(L2, 1)
		if L2.baby != null and L2.baby.active:
			if L2.baby.stage == 9 and L2.baby.cannon: spawned2 = true
			last_p = L2.baby.p
		elif spawned2 and not solid_blast:
			solid_blast = true
			if DisplayServer.get_name() != "headless": _go(L2, 12); await shot("cannon_floor")
			break
	ck("with nobody in the way the cannonball lands on the stage floor and explodes", spawned2 and solid_blast and int(L2.baby.blasts) == 1 and last_p.x > 2.0 and last_p.y < 1.2 and absf(jk.pct - jk_before) < 0.01 and cm.rig.belly_flat < 0.1,
		"spawn=%s blast=%s at=%s blasts=%s jk=%.1f->%.1f flat=%.2f" % [spawned2, solid_blast, last_p, L2.baby.blasts, jk_before, jk.pct, cm.rig.belly_flat])
	Lob.last = {}; Lob.rematch = false

# ---- per-fighter identity: each one's unique mechanic does what its name says (MOVE_UNIQUENESS item 5)
func _ident_start(a: String, b: String) -> Array:
	var Lob = Lobby_
	Lob.last = {}; Lob.rematch = false
	var L = _lobby([0, 1], 1)
	L.lobby.pick(0, a); L.lobby.pick(1, b)
	_tap(0, JOY_BUTTON_A); _tap(1, JOY_BUTTON_A)
	_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START)
	_go(L, 60); L.cut.done_now(); _go(L, 140)
	for c in L.brains: c.off = true
	return [L, L.fighters[0], L.fighters[1]]

func _ident_reset(L, x, y) -> void:
	for q in L.bullets: (q.n as Node).queue_free()
	L.bullets = []; L._clear_beams(); L.clear_zones(); L.puke.clear(); L.clear_item()
	if L.baby != null and L.baby.active: L.clear_baby()
	for b in L.fighters:
		b.set_form({}, b.moves_script.STATS)
		b.st = "idle"; b.f = 0.0; b.rate = 1.0; b.move = ""; b.mv = {}; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.ground = true; b.plat = 0; b.inv = 0; b.hidden = false
		b.pct = 0.0; b.stocks = 3; b.charge = -1.0; b.used = {}; b.stun = 0.0; b.hit_by = null; b.powered = 0.0; b.gut = 0.0; b.gut_to = 0.0
		b.tar = 0.0; b.spot = 0.0; b.hair = 0; b.hair_t = 0.0; b.shirts = 3; b.shirt_t = 0.0; b.drop = 0; b.grab_cd = 0; b.lag = 0; b.ledge = 0; b.ledge_cd = 0; b.jumps = 1; b.fast = false; b.helpless = false; b.did = {}
		b.cmd.buf = {}; b.cmd.stick = Vector2.ZERO; b.cmd.aim = Vector2.ZERO
		b.act("idle")
	x.foe = y; y.foe = x
	x.pos = Vector2(-3.0, 0.0); x.face = 1; x.vel = Vector2.ZERO; x.push = Vector2.ZERO
	y.pos = Vector2(3.0, 0.0); y.face = -1; y.vel = Vector2.ZERO; y.push = Vector2.ZERO
	L.phase = "fight"; L.slow = 1.0; L.slow_t = 0.0
	_go(L, 4)

func _identity(_L) -> void:
	var AD = preload("res://scripts/fight/attack_data.gd")
	var Grab = preload("res://scripts/fight/states/grab.gd")
	var MamaMoves = preload("res://scripts/fight/moves_mama.gd")
	var weak = AD.of("hero", "jab1")[0].duplicate(); weak.damage = 3.0; weak.base_knockback = 5.0; weak.knockback_growth = 60.0; weak.min_stun = 0.0; weak.effect = "l"
	var strong = weak.duplicate(); strong.base_knockback = 300.0
	# --- Vaquero: puddle zone, 2 slips, 9 s, coats the foe
	var q := _ident_start("hero", "jake"); var L = q[0]; var h = q[1]; var o = q[2]
	_ident_reset(L, h, o)
	L.puke.make_puddle(h, 0.0, 0.0)
	var pd = L.puke.puddle
	ck("identity vaquero: puddle holds 2 slips for 9 s", pd != null and int(pd.get("uses", 0)) == 2 and absf(float(pd.t) - 9.0) < 0.01, str(pd))
	o.pos = Vector2(0.0, 0.0); o.ground = true; o.act("idle"); o.tar = 0.0; _go(L, 1)
	ck("identity vaquero: a slip coats the foe (tar ~1, slower) and the puddle is still there", o.st == "tumble" and o.tar > 0.9 and L.puke.puddle != null and int(L.puke.puddle.get("uses", 0)) == 1 and o.spd() < 0.7, "st=%s tar=%.2f puddle=%s spd=%.2f" % [o.st, o.tar, str(L.puke.puddle), o.spd()])
	_go(L, 20); o.act("idle"); o.pos = Vector2(0.0, 0.0); o.vel = Vector2.ZERO; o.push = Vector2.ZERO; o.ground = true; o.inv = 0; _go(L, 1)
	ck("identity vaquero: the second slip uses the puddle up", L.puke.puddle == null, str(L.puke.puddle))
	# --- Jake: gut stages, smash armor at 2+, 7-frame whiff, READ bonus
	q = _ident_start("jake", "hero"); L = q[0]; var jk = q[1]; var hh = q[2]
	_ident_reset(L, jk, hh)
	jk.gut = 0.0; var s0: int = jk.gut_stage(); jk.gut = 0.36; var s1: int = jk.gut_stage(); jk.gut = 0.87; var s3: int = jk.gut_stage()
	ck("identity jake: gut is 4 stages (0..3); full gut slows him and lowers his hop", s0 == 0 and s1 == 1 and s3 == 3 and jk.spd() < 0.70 and jk.hop() < 0.80, "%d %d %d spd=%.2f hop=%.2f" % [s0, s1, s3, jk.spd(), jk.hop()])
	jk.attack("fsmash"); var ak: float = jk.armor_kb()
	L.strike(hh, jk, weak, 1, jk._mid(), "", false)
	ck("identity jake: full gut armours smashes (kb <= 25+15*stage): weak hit lands, no stun", s3 == 3 and is_equal_approx(ak, 70.0) and jk.st == "attack" and jk.pct > 0.0, "armor=%.1f st=%s pct=%.1f" % [ak, jk.st, jk.pct])
	L.strike(hh, jk, strong, 1, jk._mid(), "", false)
	ck("identity jake: a strong hit breaks through the armor", jk.st != "attack", jk.st)
	_ident_reset(L, jk, hh)
	jk.attack("fsmash"); var wf: int = jk.whiff_frames(); jk.act("idle"); hh.attack("fsmash"); var wf0: int = hh.whiff_frames(); hh.act("idle")
	ck("identity jake: a whiffed smash owes 7 extra frames (other fighters 0)", wf == 7 and wf0 == 0, "%d %d" % [wf, wf0])
	jk.attack("fsmash"); jk.gut = 0.0; jk.spot = 0.0
	hh.st = "idle"; hh.did = {}; var wi: Dictionary = hh.weigh(jk, weak)
	hh.st = "land"; hh.did = {}; var wo: Dictionary = hh.weigh(jk, weak)
	var wid = wi.x; var wod = wo.x
	ck("identity jake: a smash on an open foe (endlag) is a READ: x1.25 damage, x1.2 growth", bool(wo.get("read", false)) and not bool(wi.get("read", false)) and absf(wod.damage / maxf(wid.damage, 0.001) - 1.25) < 0.02 and absf(wod.knockback_growth / maxf(wid.knockback_growth, 0.001) - 1.2) < 0.02, "dmg %.2f->%.2f read %s/%s" % [wid.damage, wod.damage, str(wi.get("read", false)), str(wo.get("read", false))])
	jk.act("idle"); hh.act("idle"); hh.did = {}
	# --- Jeff: ranged glass cannon, stink zone, runway spotlight
	q = _ident_start("jeff", "hero"); L = q[0]; var jf = q[1]; var h2 = q[2]
	_ident_reset(L, jf, h2)
	ck("identity jeff: ranged glass cannon stats (light 84, power .84, fast run >= 12.8, jump >= 19.4)", is_equal_approx(jf.weight(), 84.0) and is_equal_approx(float(jf.ST.power), 0.84) and float(jf.ST.run) >= 12.8 and float(jf.ST.jump) >= 19.4, "w=%.0f p=%.2f run=%.1f jump=%.1f" % [jf.weight(), jf.ST.power, jf.ST.run, jf.ST.jump])
	L.zone("stink", 1.5, 0.0, jf); h2.pos = Vector2(1.5, 0.0); h2.ground = true; h2.act("idle"); h2.tar = 0.0; _go(L, 2)
	ck("identity jeff: a foe standing in stink is slowed (tar, spd < .85)", h2.tar > 0.5 and h2.spd() < 0.85 and L.zones.any(func(z): return z.kind == "stink" and z.by == jf), "tar=%.2f spd=%.2f" % [h2.tar, h2.spd()])
	_ident_reset(L, jf, h2); jf.pos = Vector2(-2.0, 0.0); jf.face = 1; L.fire_proj(jf, "jeff_turd"); _go(L, 80)
	ck("identity jeff: down-B turd leaves a stink zone where it lands", L.zones.any(func(z): return z.kind == "stink" and z.by == jf), str(L.zones.map(func(z): return z.kind)))
	_ident_reset(L, jf, h2); jf.pos = Vector2(-3.0, 0.0); jf.face = 1; jf.attack("dashatk"); _go(L, 12)
	var sp_ok: bool = L.zones.any(func(z): return z.kind == "spot" and z.by == jf)
	ck("identity jeff: dash attack (runway strut) leaves his spotlight; inside it he is faster (x1.15)", sp_ok and jf.spot > 0.5 and is_equal_approx(jf.spd(), 1.15), "zone=%s spot=%.1f spd=%.2f" % [str(sp_ok), jf.spot, jf.spd()])
	# --- Cam: fur stacks -> cat pounce, grab also calls the cat
	q = _ident_start("cam", "hero"); L = q[0]; var cm = q[1]; var h3 = q[2]
	_ident_reset(L, cm, h3)
	ck("identity cam: erratic stats (power .94, airborne 7.9, run 11.8, weight 100)", is_equal_approx(cm.weight(), 100.0) and is_equal_approx(float(cm.ST.power), 0.94) and float(cm.ST.air) >= 7.9 and float(cm.ST.run) <= 11.8, "w=%.0f p=%.2f air=%.1f run=%.1f" % [cm.weight(), cm.ST.power, cm.ST.air, cm.ST.run])
	L.hairball_hit(cm, h3); L.hairball_hit(cm, h3)
	ck("identity cam: furballs stick in stacks up to 3 (2 so far, no cat yet, 5 s timer)", h3.hair == 2 and h3.hair_t > 290.0 and L.cats.is_empty(), "hair=%d t=%.0f cats=%d" % [h3.hair, h3.hair_t, L.cats.size()])
	L.hairball_hit(cm, h3)
	var c0: Dictionary = L.cats[0] if not L.cats.is_empty() else {}
	ck("identity cam: the 3rd furball brings the cat after a random 4..18 frame beat", h3.hair == 0 and L.cats.size() == 1 and int(c0.get("t", -1)) >= 4 and int(c0.get("t", 99)) <= 18, "cats=%d t=%d" % [L.cats.size(), int(c0.get("t", -1))])
	cm.pos = Vector2(-3.0, 0.0); cm.face = 1; cm.act("idle"); h3.pos = Vector2(1.0, 0.0); h3.ground = true; h3.pct = 0.0; h3.inv = 0; h3.act("idle")
	_go(L, int(c0.get("t", 1)))
	var spawned: bool = L.bullets.any(func(b): return b.get("home", false) and b.by == cm)
	_go(L, 40)
	ck("identity cam: the cat pounces as a homing shot and bites", spawned and h3.pct > 0.0 and not L.bullets.any(func(b): return b.get("home", false)), "spawn=%s pct=%.1f" % [str(spawned), h3.pct])
	_ident_reset(L, cm, h3)
	cm.pos = Vector2(-2.0, 0.0); cm.face = 1; cm.act("idle"); h3.pos = Vector2(-0.9, 0.0); h3.ground = true; h3.act("idle")
	cm.grab(); for i in 14:
		_go(L, 1)
		if cm.st == "hold": break
	ck("identity cam: landing a grab schedules a cat pounce (8..22 frames)", cm.st == "hold" and L.cats.size() == 1 and int(L.cats[0].t) >= 7 and int(L.cats[0].t) <= 21, "%s cats=%d t=%d" % [cm.st, L.cats.size(), int(L.cats[0].t) if L.cats else -1])
	# --- Mama: pregnant down-B armor, born form twerk + throws x1.45, reset
	q = _ident_start("mama", "hero"); L = q[0]; var mm = q[1]; var h4 = q[2]
	_ident_reset(L, mm, h4)
	mm.attack("dspec"); var am: float = mm.armor_kb()
	L.strike(h4, mm, weak, 1, mm._mid(), "", false)
	ck("identity mama: pregnant down-B belly armour (45) shrugs off a weak hit", is_equal_approx(am, 45.0) and mm.st == "attack" and mm.pct > 0.0, "armor=%.1f st=%s pct=%.1f" % [am, mm.st, mm.pct])
	mm.act("idle"); mm.pct = 0.0
	mm.set_form(mm.moves_script.ALT_BORN, mm.moves_script.STATS_BORN)
	mm.attack(mm.move_name("dspec")); var am0: float = mm.armor_kb(); var tm: float = Grab.throw_mul(mm)
	ck("identity mama: born form loses the armor (down-B twerk) and throws x1.45, faster", am0 == 0.0 and mm.move == "twerk" and is_equal_approx(tm, 1.45) and float(mm.ST.run) > 13.0, "move=%s armor=%.1f mul=%.2f run=%.1f" % [mm.move, am0, tm, mm.ST.run])
	mm.act("idle"); L._reset_mama(mm)
	ck("identity mama: back to pregnant stats (jump 17.2, power 1.08, throws x1.0)", mm.clip_swap.is_empty() and is_equal_approx(float(mm.ST.jump), 17.2) and is_equal_approx(float(mm.ST.power), 1.08) and is_equal_approx(Grab.throw_mul(mm), 1.0), "jump=%.1f power=%.2f mul=%.2f" % [mm.ST.jump, mm.ST.power, Grab.throw_mul(mm)])
	# --- Cannon: own artillery stats, recoil both ways, own form reset
	q = _ident_start("cannon", "hero"); L = q[0]; var cn = q[1]; var h5 = q[2]
	_ident_reset(L, cn, h5)
	ck("identity cannon: her own artillery stats (heavier 118, jump 16.6, power 1.14, not Mama's run)", is_equal_approx(cn.weight(), 118.0) and is_equal_approx(float(cn.ST.jump), 16.6) and is_equal_approx(float(cn.ST.power), 1.14) and not is_equal_approx(float(cn.ST.run), float(MamaMoves.STATS.run)), "w=%.0f jump=%.1f power=%.2f run=%.1f" % [cn.weight(), cn.ST.jump, cn.ST.power, cn.ST.run])
	cn.pos = Vector2(0.0, 0.0); cn.face = 1; cn.ground = true; cn.vel = Vector2.ZERO; cn.act("idle"); L.birth(cn)
	ck("identity cannon: firing on the ground kicks her back (recoil)", cn.vel.x <= -6.5, "vel=%s" % str(cn.vel))
	L.clear_baby(); _go(L, 6)
	cn.pos = Vector2(0.0, 4.0); cn.ground = false; cn.face = 1; cn.vel = Vector2(0.0, -2.0); cn.act("air", "fall"); L.birth(cn)
	ck("identity cannon: firing in the air kicks her up (recoil recovery)", cn.vel.y >= 5.0, "vel.y=%.1f" % cn.vel.y)
	L.clear_baby()
	cn.set_form(cn.moves_script.ALT_BORN, cn.moves_script.STATS_BORN); var born_c: float = float(cn.ST.power)
	L._reset_mama(cn)
	ck("identity cannon: reset returns Cannon to her own numbers, not Mama's", born_c < 0.9 and absf(float(cn.ST.power) - 1.14) < 0.001 and absf(float(cn.ST.jump) - 16.6) < 0.001, "born power=%.2f reset power=%.2f jump=%.1f" % [born_c, cn.ST.power, cn.ST.jump])
	# --- FreshToast2: butter slick, glide cancel into aerials, glass pinball stats
	q = _ident_start("freshtoast2", "hero"); L = q[0]; var ft = q[1]; var h6 = q[2]
	_ident_reset(L, ft, h6)
	ck("identity freshtoast2: pinball stats (lightest 62, run 14.2, air 9.0, power .88, jump 20.2)", is_equal_approx(ft.weight(), 62.0) and is_equal_approx(float(ft.ST.run), 14.2) and is_equal_approx(float(ft.ST.air), 9.0) and is_equal_approx(float(ft.ST.power), 0.88) and is_equal_approx(float(ft.ST.jump), 20.2), "w=%.0f run=%.1f air=%.1f power=%.2f jump=%.1f" % [ft.weight(), ft.ST.run, ft.ST.air, ft.ST.power, ft.ST.jump])
	ft.pos = Vector2(0.0, 0.0); ft.ground = true; ft.act("idle"); L.butter_slam(ft)
	ck("identity freshtoast2: down-B butter slam leaves a butter slick on the floor", L.zones.any(func(z): return z.kind == "butter" and z.by == ft), str(L.zones.map(func(z): return z.kind)))
	h6.pos = Vector2(0.0, 0.0); h6.face = 1; h6.ground = true; h6.vel = Vector2(4.0, 0.0); h6.st = "run"; h6.clip = "run"; h6.inv = 0
	L._zone_step()
	ck("identity freshtoast2: a foe running over the butter slips", h6.st == "tumble", h6.st)
	_ident_reset(L, ft, h6)
	var gcfg: Dictionary = ft.C["rise"].get("glide", {})
	ft.pos = Vector2(-2.0, 5.0); ft.ground = false; ft.used = {}; ft.vel = Vector2(2.0, -1.0); ft._start_glide(gcfg)
	ft.cmd.stick = Vector2.ZERO; ft.cmd.aim = Vector2.ZERO; ft.cmd.buf = {}; ft.cmd.press("attack"); _go(L, 1)
	var ga: bool = ft.st == "attack" and ft.move == "nair"
	ft.pos = Vector2(-2.0, 5.0); ft.ground = false; ft._air("fall"); ft._start_glide(gcfg)
	ft.cmd.stick = Vector2.ZERO; ft.cmd.aim = Vector2(0.0, 1.0); ft.cmd.buf = {}; ft.cmd.press("smash"); _go(L, 1)
	ck("identity freshtoast2: glide cancels straight into an aerial on attack / smash (nair, uair)", ga and ft.st == "attack" and ft.move == "uair", "nair=%s next=%s %s" % [str(ga), ft.move, ft.st])
	ft.cmd.aim = Vector2.ZERO
	# --- Patrick: 3 shirts, reload, empty click, mud zone
	q = _ident_start("patrick", "hero"); L = q[0]; var pt = q[1]; var h7 = q[2]
	_ident_reset(L, pt, h7)
	ck("identity patrick: walking armory stats (heaviest 134, slow 9.4, low jump 16.8, power 1.12 kept so his tiers hold)", is_equal_approx(pt.weight(), 134.0) and is_equal_approx(float(pt.ST.run), 9.4) and is_equal_approx(float(pt.ST.jump), 16.8) and is_equal_approx(float(pt.ST.power), 1.12), "w=%.0f run=%.1f jump=%.1f power=%.2f" % [pt.weight(), pt.ST.run, pt.ST.jump, pt.ST.power])
	L.fire_proj(pt, "tshirt")
	ck("identity patrick: side-B spends one of his 3 shirts", pt.shirts == 2, "shirts=%d" % pt.shirts)
	pt.shirts = 0; pt.used = {}; pt.ground = true; pt.cmd.stick = Vector2(1.0, 0.0); var empty_ok: bool = pt._special(); pt.cmd.stick = Vector2.ZERO
	ck("identity patrick: an empty shirt cannon just clicks (no side-B comes out)", not empty_ok and pt.st != "attack", "ok=%s st=%s" % [str(empty_ok), pt.st])
	pt.act("idle"); pt.shirts = 0; pt.shirt_t = 0.0; _go(L, 151)
	ck("identity patrick: one shirt reloads after 150 steps", pt.shirts == 1, "shirts=%d" % pt.shirts)
	_ident_reset(L, pt, h7); pt.pos = Vector2(0.0, 0.0); pt.ground = true; pt.act("idle"); L.zone("mud", 0.0, 0.0, pt)
	h7.pos = Vector2(0.0, 0.0); h7.ground = true; h7.act("idle"); h7.tar = 0.0; _go(L, 2)
	ck("identity patrick: mud zone slows a foe standing in it", h7.tar > 0.5 and h7.spd() < 0.85 and L.zones.any(func(z): return z.kind == "mud" and z.by == pt), "tar=%.2f spd=%.2f" % [h7.tar, h7.spd()])
	_ident_reset(L, pt, h7); pt.pos = Vector2(0.0, 0.0); pt.ground = true; pt.act("idle"); L.pat_geyser(pt)
	ck("identity patrick: up-B mud geyser leaves a mud pile where it erupts", L.zones.any(func(z): return z.kind == "mud" and z.by == pt), str(L.zones.map(func(z): return z.kind)))
	_ident_reset(L, pt, h7); pt.pos = Vector2(-2.0, 0.0); pt.face = 1; pt.ground = true; pt.act("idle"); h7.pos = Vector2(1.0, 0.0); h7.ground = true; h7.act("idle"); pt.pat_charge = 1.0
	L.fire_proj(pt, "pat_turd_charged"); _go(L, 60)
	ck("identity patrick: a fully charged turd splats a foe and leaves mud at the impact", L.zones.any(func(z): return z.kind == "mud" and z.by == pt) and h7.pct > 0.0, "zones=%s pct=%.1f" % [str(L.zones.map(func(z): return z.kind)), h7.pct])
	L.clear_zones(); L.clear_item()

# how far every attack gets, in metres from where he stands: "reach" (tools/fight_score reads the lines)
func _reach() -> void:
	for w in preload("res://scripts/fight/roster.gd").names():
		Lobby_.last = {}; Lobby_.rematch = false; var L = _lobby([0, 1], 1)
		L.lobby.pick(0, w); L.lobby.pick(1, "hero"); for d in 2: _tap(d, JOY_BUTTON_A)
		_tap(0, JOY_BUTTON_START); _tap(0, JOY_BUTTON_START); L.cut.done_now(); _go(L, 150)
		var b = L.fighters[0]; var o = L.fighters[1]
		for mv in ["jab1", "ftilt", "utilt", "dtilt", "dashatk", "fsmash", "usmash", "dsmash", "nair", "fair", "bair", "uair", "dair"]:
			var air: bool = mv.ends_with("air")
			o.pos = Vector2(8.0, 0.0); o.inv = 9999; b.pos = Vector2(-2.0, 3.0 if air else 0.0); b.face = 1; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.lag = 0; b.used = {}; b.ground = not air
			if air: b._air("fall")
			else: b.act("idle")
			b.attack(mv); b.reach = 1.0; b.charge = -1.0; var front := 0.0; var back := 0.0; var up := 0.0; var big := 0.0; var first := -1
			for i in 90:
				_go(L, 1)
				if b.st != "attack" or b.move != mv: break
				for q in b.active():
					var at: String = b.nm(q[1].bone)
					if not b.rig.pts.has(at): continue
					if first < 0: first = i + 1
					var x: float = (b.rig.pts[at].x - b.pos.x) * b.face; var r: float = q[1].radius
					front = maxf(front, x + r); back = maxf(back, r - x); up = maxf(up, b.rig.pts[at].y - b.pos.y + r); big = maxf(big, r)
			print("REACH %s %s %.3f %.3f %.3f %.3f %d" % [w, mv, front, back, up, big, first])

# the vaquero's own attacks: first hit frame and first actionable frame as the user gave them; "OUT 0 fight vaq 2" also takes a picture every 2nd frame
func _vaq(L, every: int) -> void:
	_au_clocks = []; _au_n = 0
	var pk := OS.get_environment("WHO") == "patrick"
	var jf := OS.get_environment("WHO") == "jeff"
	_au_seat(L, [{"who": "patrick" if pk else ("jeff" if jf else "hero"), "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}] + ([{"who": "hero", "dev": 7, "team": 1, "seat": 1, "skin": 0}] if pk or jf else []))
	var jk := OS.get_environment("WHO") == "jake"; var nm := "jake" if jk else "vaquero"; var h = L.jake if jk else L.hero; var o = L.hero if jk else L.jake
	if pk or jf: nm = "patrick" if pk else "jeff"; h = L.fighters[0]; o = L.fighters[1]
	if L.brain: L.brain.off = true; if L.cut.on: L.cut.done_now()
	Pad_.reset("pad"); Pad_.reset("opt"); if L.pad: L.pad.reload()
	var want := {"jab1": [3, 17], "jab2": [3, 19], "jab3": [8, 33], "ftilt": [5, 26], "utilt": [6, 33], "dtilt": [6, 24], "dashatk": [13, 43], "fsmash": [15, -1], "usmash": [12, -1], "dsmash": [9, -1], "nair": [5, -1], "fair": [9, -1], "bair": [7, -1], "uair": [5, -1], "dair": [11, -1]}
	if jk: want = {"ftilt": [7, 27], "dtilt": [5, 24], "fsmash": [9, 43], "nair": [7, 24], "fair": [11, 36], "bair": [7, 31]}      # the move list's frames, 10% faster (the nair as listed)
	if pk: want = {"jab1": [5, 24], "jab2": [4, 28], "ftilt": [7, 34], "dtilt": [7, 28], "nair": [9, 39], "fair": [16, 50], "bair": [7, 30]}
	if jf: want = {"ftilt": [8, 33], "dtilt": [7, 23], "nair": [6, 49], "fair": [11, 40], "bair": [7, 30]}
	for mv in want:
		if OS.get_environment("ONLY") != "" and not mv in OS.get_environment("ONLY").split(","): continue
		_jab_clear(L, h, o); o.pos.x = 9.0; h.pos = Vector2(-2.0, 0.0); h.vel = Vector2.ZERO; h.face = 1; h.act("idle"); _go(L, 20)
		if mv.ends_with("air"): h.pos.y = 3.2; h.ground = false; h.used = {}; h._air("fall")
		h.attack(mv); var first := -1; var faf := -1
		for i in 70:
			if mv.ends_with("air") and h.st == "attack": h.pos.y = 3.2      # held up where the camera has him
			L.tick(DT)
			if first < 0 and h.move == mv and not h.hitbox.live().is_empty():
				first = i + 1
				if OS.get_environment("WHERE") != "": for p in ["RF", "LF", "RE", "RH", "WH"]: if h.rig.pts.has(p): print("WHERE ", mv, " ", p, " ", h.rig.pts[p] - h.rig.pts.PE)
			if every > 0 and i % every == 0: L.camera.track(1.0, true); var sn: String = "v_%s_%02d" % [mv, i + 1]; await shot(sn); var c3: Camera3D = L.vp.get_camera_3d(); if c3: var pp: Vector2 = c3.unproject_position(h.rig.pts.PE) / Vector2(L.vp.size); print("AT %s %.4f %.4f" % [sn, pp.x, pp.y])
			if h.st != "attack" or h.move != mv: faf = i + 2; 
			if h.st != "attack" or h.move != mv: break
		ck("%s %s hits on frame %d, free on %d" % [nm, mv, want[mv][0], want[mv][1]], first == want[mv][0] and (want[mv][1] < 0 or faf == want[mv][1]), "hit %d, free %d" % [first, faf])
	for t in ["pummel", "f", "b", "u", "d"]:
		if OS.get_environment("ONLY") != "" and not ("t" + t) in OS.get_environment("ONLY").split(","): continue
		_jab_clear(L, h, o, 9.0); h.pos = Vector2(-1.5, 0.0); h.vel = Vector2.ZERO; h.face = 1; h.act("idle"); o.pos = Vector2(-0.6, 0.0); o.pct = 40.0; _go(L, 20); o.pos = Vector2(-0.8, 0.0); o.face = -1
		h.grab(); var n := 0
		while h.st != "hold" and n < 30: L.tick(DT); n += 1
		if h.st != "hold": ck(nm + " grab for " + t, false, h.st); continue
		_go(L, 10)
		var was: float = o.pct
		if t == "pummel": h.act("pummel")
		else: preload("res://scripts/fight/states/grab.gd").start(h, t)
		var i := 0
		while i < 80 and h.st in ["pummel", "throw"]:
			L.tick(DT)
			if every > 0 and i % every == 0: L.camera.track(1.0, true); var sn: String = "v_t%s_%02d" % [t, i + 1]; await shot(sn); var c3: Camera3D = L.vp.get_camera_3d(); if c3: var pp: Vector2 = c3.unproject_position(h.rig.pts.PE) / Vector2(L.vp.size); print("AT %s %.4f %.4f" % [sn, pp.x, pp.y])
			i += 1
		for j in 24:
			L.tick(DT)
			if every > 0 and j % every == 0: L.camera.track(1.0, true); var sn: String = "v_t%s_%02d" % [t, i + j + 1]; await shot(sn); var c3: Camera3D = L.vp.get_camera_3d(); if c3: var pp: Vector2 = c3.unproject_position(h.rig.pts.PE) / Vector2(L.vp.size); print("AT %s %.4f %.4f" % [sn, pp.x, pp.y])
		ck("%s %s does its damage" % [nm, "pummel" if t == "pummel" else "throw " + t], o.pct > was, "%.1f -> %.1f, thrower free after %d" % [was, o.pct, i])
