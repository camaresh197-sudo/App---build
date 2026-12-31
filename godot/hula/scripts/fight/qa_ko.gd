extends RefCounted
# OUT 0 fight nonsmash: every attack resource (smashes and non-smashes), hit through the real weigh()/hurt()/_dies() code against a
# hero victim (weight 96, grounded, no DI, fresh hit) at centre x=0 and at the ledge x=8.3. Each attack belongs to a KO tier from
# the Smash data audit: smash attacks (4) centre 125% / ledge ~85%, strong finishers (1) 185%, medium (2) 255%, weak/jab (3) 350%
# on the average weight-100 victim; floors here are for the lighter hero victim. Tiny/linking hits have no tier and are not checked.
# OUT 0 fight kopct: what each neutral special kills at. Fired for real at the hero (weight 96) standing mid stage, no stick to save him;
# the number is the lowest percent at which the level itself sees the launch reaching a blast line (level._dies). "-" = none up to 400.
const WHO := ["jeff", "patrick", "patrick full", "hero", "mama", "cannon"]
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
const LEDGE_X := 8.3
const ATTACKS := "res://scripts/fight/attacks/"
const NONS_DIRS := ["hero", "autori", "jake", "patrick", "mama", "cannon", "jeff", "freshtoast2", "cam", "shared"]
# tier -> [hero-victim KO floors: centre, ledge]; tier 4 = smash attack, 1 = strong finisher, 2 = medium, 3 = weak/jab finisher
const TIER_C := {1: 170.0, 2: 240.0, 3: 330.0, 4: 115.0}
const TIER_L := {1: 110.0, 2: 140.0, 3: 230.0, 4: 75.0}
const TIER_NAME := {1: "strong", 2: "medium", 3: "weak", 4: "smash"}
# attack name -> tier for each attacker folder (kept in step with tools/retune_ko targets; tiny/linking hits omitted)
const TIERS := {
	"autori": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:3 ball_item:2 dair_1:2 dair_2:2 dashatk_1:1 dashatk_2:3 dsmash_1:4 dsmash_2:4 dtilt:3 fair_1:1 fair_2:2 fair_3:2 fsmash_1:4 fsmash_2:1 ftilt:1 jab3:3 nair_1:2 nair_2:3 puke_glob:2 rise_4:1 throwb:1 throwd:3 throwf:2 throwu:2 uair:1 usmash_1:4 usmash_2:4 utilt:2",
	"cam": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:3 dair_1:2 dair_2:2 dashatk_1:1 dashatk_2:3 dsmash_1:4 dsmash_2:4 dtilt:3 fair_1:1 fair_2:2 fsmash_1:4 fsmash_2:1 ftilt:1 hairball:2 jab3:3 nair_1:2 nair_2:3 rise_1:1 sspec_1:1 dspec_1:1 throwb:1 throwd:3 throwf:2 throwu:2 uair:1 usmash_1:4 usmash_2:4 utilt:2",
	"freshtoast2": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair:1 ball_item:2 dair:2 dashatk:1 dsmash:4 dspec:1 dtilt:3 fair:1 fsmash:4 ftilt:1 jab3:3 nair_2:2 rise:1 sspec:1 throwb:1 throwd:3 throwf:2 throwu:2 toast_crumb:2 uair:1 usmash:4 utilt:2",
	"hero": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:3 dair_1:2 dair_2:2 dashatk_1:1 dashatk_2:3 dsmash_1:4 dsmash_2:4 dtilt:3 fair_1:1 fair_2:2 fsmash_1:4 fsmash_2:1 ftilt:1 jab3:3 nair_1:2 nair_2:3 puke_glob:2 rise_4:1 throwb:1 throwd:3 throwf:2 throwu:2 uair:1 usmash_1:4 usmash_2:4 utilt:2",
	"jake": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:1 ball_item:2 dair:2 dashatk_1:1 dashatk_2:3 dsmash_1:4 dsmash_2:4 dtilt:3 fair_1:1 fair_2:1 fair_3:2 fsmash_1:4 fsmash_2:1 ftilt:1 jab3:3 nair_1:2 nair_2:3 rise_3:1 throwb:1 throwd:3 throwf:2 throwu:2 uair:1 usmash_1:4 usmash_2:4 utilt:2",
	"jeff": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:1 ball_item:2 dair:2 dashatk_1:1 dsmash_1:4 dsmash_2:4 dtilt:3 fair_1:1 fair_2:1 fair_3:2 fsmash_1:4 fsmash_2:4 ftilt:1 jab3:3 jeff_confetti:2 jeff_turd:2 kiss:2 nair_1:2 nair_2:3 rise_1:1 throwb:1 throwd:3 throwf:2 throwu:2 uair:1 usmash_1:4 utilt:2",
	"mama": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:1 ball_item:2 dair:2 dashatk_1:1 dsmash_1:4 dspec:1 dtilt:3 fair_1:1 fair_2:1 fair_3:2 fsmash_1:4 fsmash_2:4 ftilt:1 jab3:3 nair_1:2 nair_2:3 rise_1:1 rise_2:1 swaddle:2 throwb:1 throwd:3 throwf:2 throwu:2 twerk_4:3 uair:1 usmash_1:4 usmash_2:4 utilt:2 warp_pop:1",
	"patrick": "airthrowb:1 airthrowd:3 airthrowf:2 airthrowu:2 bair_1:1 bair_2:1 ball_item:2 dair:2 dashatk_1:1 dsmash_1:4 dsmash_2:4 dspec:1 dtilt:3 fair_1:1 fair_2:1 fair_3:2 fsmash_1:4 ftilt:1 jab3:3 nair_1:2 nair_2:3 pat_geyser:2 pat_turd_full:4 rise_1:1 throwb:1 throwd:3 throwf:2 throwu:2 tshirt:2 uair:1 usmash_1:4 usmash_2:4 utilt:2",
	"shared": "power_up_burst:2 proj_default:2",
}
# struck without weigh() in level.gd/states (raw damage, no ST.power); throws also treat the victim as weight 100
const RAW_NAMES := ["ball_item", "gun_shot", "runs", "baby_blast", "baby_cry", "bellyflop_quake", "puke_glob", "puke_drip", "puke_slip",
	"power_up_burst", "yell_blast", "pummel", "proj_default", "kiss", "jeff_turd", "jeff_confetti", "rainbow_beam", "diva_flash",
	"pat_turd", "pat_turd_full", "tshirt", "pat_geyser", "swaddle", "warp_pop", "toast_crumb", "hairball"]
static func _raw(fn: String) -> bool:
	var b := fn.get_basename()
	return b in RAW_NAMES or b.begins_with("throw") or b.begins_with("airthrow")
static func _dies_from(L, a, v, atk: Resource, raw: bool, thr: bool, pct: float, x: float) -> bool:
	# fresh attacker and victim, hit straight to the right from the middle / ledge of the stage
	a.st = "idle"; a.move = ""; a.mv = {}; a.charge = 0.0; a.powered = 0.0; a.angle = 0; a.vel = Vector2.ZERO; a.push = Vector2.ZERO; a.drive = Vector2.ZERO
	a.pos = Vector2(x - 1.2, 0.0); a.face = 1; a.did = {}; a.combo = 0; a.combo_t = 0; a.combo_on = null
	v.st = "idle"; v.move = ""; v.mv = {}; v.pos = Vector2(x, 0.0); v.face = -1; v.pct = pct; v.ground = true; v.plat = 0; v.vel = Vector2.ZERO; v.push = Vector2.ZERO
	v.gut = 0.0; v.gut_to = 0.0; v.powered = 0.0; v.inv = 0; v.tough = 1.0; v.resets = 0; v.slaps = 0; v.hit_by = null; v.hit_t = -999.0; v.laced = 0.0
	v.cmd.stick = Vector2.ZERO; v.cmd.last = {}; v.cmd.held = {}; v.cmd.buf = {}
	var x_atk: Resource
	if raw: x_atk = atk.duplicate()
	else:
		var w: Dictionary = v.weigh(a, atk); x_atk = w.x
	if thr: a.st = "throw"
	v.hurt(x_atk, 1, a, "")
	return L._dies(v)
static func _ko_pct(L, a, v, atk: Resource, raw: bool, thr: bool, x: float) -> float:
	var lo := 0.0; var hi := 999.0
	if not _dies_from(L, a, v, atk, raw, thr, hi, x): return -1.0
	for _i in 16:
		if lo >= hi: break
		var mid: float = floorf((lo + hi) * .5)
		if _dies_from(L, a, v, atk, raw, thr, mid, x): hi = mid
		else: lo = mid + 1.0
	return hi
static func nonsmash(q, L) -> void:
	L.practice = true
	if L.brain: L.brain.off = true
	var bad := 0; var total := 0
	for who in NONS_DIRS:
		var dir := DirAccess.open(ATTACKS + who)
		if dir == null: continue
		var tiers := {}
		for it in str(TIERS.get(who, "")).split(" ", false):
			var kv := it.split(":"); tiers[kv[0]] = int(kv[1])
		if tiers.is_empty(): continue
		var seat: String = "hero" if who == "shared" else who
		q._au_seat(L, [{"who": seat, "dev": -1, "team": 0, "seat": 0, "skin": 0}, {"who": "hero", "dev": 7, "team": 1, "seat": 1, "skin": 0}])
		L.cut.done_now(); if L.brain: L.brain.off = true; q._go(L, 60)
		var a = L.fighters[0]; var v = L.fighters[1]
		var fails := 0; var n := 0
		for fn in dir.get_files():
			if not fn.ends_with(".tres"): continue
			var name_ := fn.get_basename()
			if not tiers.has(name_): continue
			var tier: int = tiers[name_]
			var atk: Resource = load(ATTACKS + who + "/" + fn)
			var raw := _raw(fn); var thr: bool = fn.begins_with("throw") or fn.begins_with("airthrow")
			var kc := _ko_pct(L, a, v, atk, raw, thr, 0.0)
			var kl := _ko_pct(L, a, v, atk, raw, thr, LEDGE_X)
			var ok_c: bool = kc >= float(TIER_C[tier])
			# downward hits (spikes) often cannot kill off the side on the ground; skip their ledge floor
			var ok_l: bool = kl >= float(TIER_L[tier]) or (kl < 0.0 and atk.launch_angle < 0.0)
			var ok: bool = ok_c and ok_l
			n += 1
			if not ok: fails += 1
			print("KO %-4s %-10s %-22s %-5s centre %-4s ledge %-4s %s" % [TIER_NAME[tier], who, fn, "raw" if raw else "weigh",
				"-" if kc < 0.0 else "%d%%" % int(kc), "-" if kl < 0.0 else "%d%%" % int(kl), "ok" if ok else "BELOW TIER"])
		total += n; bad += fails
		q.ck("%s: smashes and non-smashes KO at their tier percent" % who, fails == 0, "%d moves, %d below tier" % [n, fails])
	print("ATTACK KO: %d moves checked, %d below tier" % [total, bad])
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
