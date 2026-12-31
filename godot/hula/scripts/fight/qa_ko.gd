extends RefCounted
# OUT 0 fight kopct: what each neutral special kills at. Fired for real at the hero (weight 96) standing mid stage, no stick to save him;
# the number is the lowest percent at which the level itself sees the launch reaching a blast line (level._dies). "-" = none up to 400.
const WHO := ["jeff", "autori", "autori near", "patrick", "patrick full", "hero", "mama", "cannon"]
static func shot(q, L, a, v, pct: float, full: bool, gap := 1.2) -> Array:
	L.practice = true      # no stocks lost: a match that ends would swallow every shot after it
	L.puke.clear(); L.clear_baby(); L.clear_item(); L.bullets = []; L._clear_beams(); q._go(L, 90); L.puke.clear(); L.clear_baby(); L.bullets = []; L._clear_beams()
	for b in [a, v]: b.hidden = false; b.dead_t = 0.0; b.stun = 0.0; b.powered = 0.0
	for b in [a, v]: b.cmd.buf = {}; b.cmd.held = {}; b.cmd.stick = Vector2.ZERO; b.vel = Vector2.ZERO; b.push = Vector2.ZERO; b.lag = 0; b.used = {}; b.helpless = false; b.plat = 0; b.ground = true; b.rate = 1.0; b.inv = 0; b.shield = 100.0; b.act("idle")
	a.pos = Vector2(-gap, 0); a.face = 1; v.pos = Vector2(0, 0); v.face = -1; v.pct = pct; a.pat_charge = 1.0 if full else 0.0
	var got := [0.0, false]      # hardest hit: damage, and whether that one kills
	var cb := func(by, o, atk) -> void:
		if o == v and atk.damage >= got[0]: got[0] = atk.damage; got[1] = got[1] or L._dies(o)
	L.hit_landed.connect(cb)
	a.attack(a.move_name("neutral") if a.C.has("neutral") else "puke")
	for i in 150:
		q._go(L, 1)
		if got[0] > 0.0 and i > 40: break
	L.hit_landed.disconnect(cb)
	if got[0] == 0.0 and pct > 0.0: print("KO MISSED at %d%% (%s)" % [int(pct), a.who])
	return got
static func run(q, L) -> void:
	L.cut.done_now(); if L.brain: L.brain.off = true
	for name_ in (Array(OS.get_environment("ONLY").split(",")) if OS.has_environment("ONLY") else WHO):
		var who: String = String(name_).get_slice(" ", 0); var full: bool = String(name_).ends_with("full"); var gap: float = {"patrick": 2.0, "autori near": .6}.get(name_, 1.2)
		q._au_seat(L, [{"who": who, "dev": -1, "team": 0, "seat": 0, "skin": 0}, {"who": "hero", "dev": 7, "team": 1, "seat": 1, "skin": 0}])
		L.cut.done_now(); if L.brain: L.brain.off = true; q._go(L, 200)
		var a = L.fighters[0]; var v = L.fighters[1]
		if OS.has_environment("SWEEP"):      # SWEEP=1: the launch itself at a spread of percents
			if OS.get_environment("SWEEP") == name_:
				for p in range(0, 141, 10):
					var g := shot(q, L, a, v, float(p), full, gap); print("KO at %d%%: dmg %.1f kills %s  stun %.0f push %s pos %s" % [p, g[0], g[1], v.stun, v.push, v.pos])
			continue
		var one := shot(q, L, a, v, 0.0, full, gap); var lo := 0.0; var hi := 401.0
		while hi - lo > 1.0:
			var mid: float = floorf((lo + hi) * .5)
			if shot(q, L, a, v, mid, full, gap)[1]: hi = mid
			else: lo = mid
		print("KO %-13s hardest hit %.1f%%, kills from %s" % [name_, one[0], "-" if hi > 400.0 else "%d%%" % int(hi)])
