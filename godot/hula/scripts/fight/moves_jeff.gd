extends RefCounted
# Jeff's unique moveset (fabulous diva superstar from boss.gd / pillar.gd):
#   Neutral X: Diva Backhand Slap   Side X: Blown Heart Kiss   Up X: Diva Backflip Star Leap   Down X: Turd Drop & Stink Cloud
#   Unique smashes (Hip Bump, Stiletto High Kick, Stiletto Stomp), Runway Strut dash attack, Stiletto Spike dair, Vogue uair.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 90.0, "walk": 2.9, "run": 12.8, "dash": 14.2, "air": 7.7, "air_acc": 43.0, "fric": 47.0, "grav": 43.0, "jump": 19.4, "hop": 13.2, "djump": 18.8, "fall": 13.6, "ffall": 21.2, "stride": 2.6, "run_at": 9.75, "power": 0.84, "squat": 3.0, "getup": 24.0, "voice": 1.02, "scale": 0.95, "h": 2.15, "w": 0.46}      # rangely diva: fastest, lightest-but-one, low kill power

# his walk (user, 2026-12-30, from a clip: "This should be Jeff's default walk"): the runway strut. Tall, each foot set down in front of the
# other on one line, the hip thrown out over the leg he stands on, shoulders the other way, arms loose with the hand crossing his waist, head still
static func strut(S: PackedFloat32Array) -> Dictionary:
	var w0 := {"p": V(0, -.075, 0), "pr": V(-3, -20, 0), "sp": V(-4, 10, 0), "ch": V(-5, 18, 0), "hd": V(-5, -4, 0), "lh": V(.27, -.90, -.26), "rh": V(-.08, -.44, .62), "el": .35, "er": .30, "tl": .3, "tr": .45, "gl": .22, "gr": .25, "lf": V(-.15, 0, .36), "rf": V(-.13, .05, -.36), "al": -12, "ar": 40, "yl": 4, "yr": 6}
	var w1 := {"p": V(.085, -.070, 0), "pr": V(-3, -12, 13), "sp": V(-4, 6, -6), "ch": V(-5, 11, -9), "lh": V(.26, -.94, -.10), "rh": V(.05, -.70, .46), "lf": V(-.15, 0, .16), "rf": V(-.05, .13, -.26), "al": 0, "ar": 52}
	var w2 := {"p": V(.105, -.020, 0), "pr": V(-3, 0, 15), "sp": V(-4, 0, -7), "ch": V(-5, 0, -12), "lh": V(.23, -.95, .10), "rh": V(.23, -.95, .06), "lf": V(-.15, 0, 0), "rf": V(-.02, .17, .04), "al": 2, "ar": 26}
	var w3 := {"p": V(.050, -.030, 0), "pr": V(-3, 12, 6), "sp": V(-4, -6, -3), "ch": V(-5, -11, -4), "lh": V(.05, -.70, .46), "rh": V(.27, -.94, -.12), "lf": V(-.14, 0, -.20), "rf": V(-.10, .10, .28), "al": 16, "ar": -8}
	var W := Jm.swap
	return A.clip(S, [[0, w0], [5, w1, "l"], [9, w2, "l"], [14, w3, "l"], [18, W.call(w0), "l"], [23, W.call(w1), "l"], [27, W.call(w2), "l"], [32, W.call(w3), "l"], [36, w0, "l"]], true, 6)

# his run (user, 2026-12-30, from a clip on a treadmill: "This should be his run"): bolt upright on short bouncy steps, heels flicked up behind,
# hips twisting, both arms out wide with limp wrists; the arm over the kicked heel floats up and out while the other drops in front of him
static var P0 := {"p": V(.03, -.09, 0), "pr": V(3, -18, 8), "sp": V(-2, 8, -4), "ch": V(-6, 14, -7), "hd": V(-7, -4, 0), "lh": V(.40, -.24, .50), "rh": V(.82, .16, -.26), "el": .55, "er": .40, "tl": .9, "tr": 1.0, "gl": .12, "gr": .06, "lf": V(-.10, .02, .32), "rf": V(.13, .40, -.56), "al": 6, "ar": 72, "yl": 4, "yr": -16}
static var P1 := {"p": V(.05, -.10, 0), "pr": V(3, -4, 11), "sp": V(-2, 2, -5), "ch": V(-6, 4, -9), "lh": V(.52, -.38, .28), "rh": V(.80, .05, -.14), "lf": V(-.12, 0, -.06), "rf": V(.10, .46, -.44), "al": 8, "ar": 58}
static var P2 := {"p": V(.01, .04, 0), "pr": V(3, 12, 3), "sp": V(-2, -5, -1), "ch": V(-6, -9, -2), "lh": V(.68, -.10, .10), "rh": V(.58, -.18, .28), "lf": V(.02, .20, -.42), "rf": V(-.06, .22, .24), "al": 60, "ar": 14}
static func prance(S: PackedFloat32Array) -> Dictionary:
	return A.clip(S, [[0, P0], [4, P1], [8, P2], [11, Jm.swap(P0)], [15, Jm.swap(P1)], [19, Jm.swap(P2)], [22, P0]], true, 5)
static func takeoff(S: PackedFloat32Array) -> Dictionary:      # the burst before it: up on his toes, arms thrown out
	return A.clip(S, [[0, {"p": V(0, -.16, -.05), "pr": V(12, -10, 0), "sp": V(6, 0, 0), "hd": V(-4, -4, 0), "lh": V(.45, -.50, -.20), "rh": V(.45, -.50, -.20), "tl": .9, "tr": .9, "gl": .15, "gr": .15, "lf": V(-.02, .06, .30), "rf": V(0, .05, -.44), "ar": 50, "al": -4}], [5, {"p": V(0, -.04, .05), "pr": V(5, 0, 4), "sp": V(0, 0, 0), "lh": V(.74, .12, .10), "rh": V(.74, .16, .0), "lf": V(-.06, .04, .22), "rf": V(.06, .40, -.30)}, "o"], [11, P0]], false, 2)

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips(true, false)
	for k in ["gun", "gunair", "guns2", "rocket", "lace"]: o.erase(k)
	var S := Jm.stance()
	o.walk = strut(S); o.run = prance(S); o.dash = takeoff(S)
	# neutral combo (user, 2026-12-31, two clips): first two hits like the cartoon (hand raised high and slapped down over the top, the other held out
	# limp; then the same hand comes back up from behind and flicks across backhand), third the slap fight: both hands, over and over while the button
	# is mashed: jab3 (right hand) and jab4 (left) go into each other. "chain": [next move, frame it may start] (states/attack.gd)
	o.jab1 = {"hb": [[5, 8]], "sfx": [[2, "whoosh_s"]], "tr": [["RH", 3, 9]], "vel": [[3, 2.6, null]],
		"clip": A.clip(S, [[0, {}], [3, {"pr": V(-2, -24, 6), "sp": V(-4, -8, -4), "hd": V(-6, 14, 8), "rh": V(.24, .80, .10), "er": .9, "wr": 45, "gr": 0.0, "lh": V(.70, .16, -.20), "el": 1.3, "wl": -70, "gl": .1}, "o"],
			[5, {"p": V(0, -.10, .12), "pr": V(6, 16, -4), "sp": V(10, 8, 0), "ch": V(6, 10, 0), "hd": V(-8, -6, -6), "rh": V(-.22, .10, 1.10), "er": .4, "wr": 0, "lf": V(.06, 0, .34)}, "i"],
			[9, {"p": V(0, -.13, .12), "pr": V(10, 30, -6), "sp": V(18, 12, 0), "rh": V(-.45, -.45, .65), "wr": -40}, "o"], [19, {}]], false, 1)}
	o.jab2 = {"hb": [[5, 8]], "sfx": [[2, "whoosh_s"]], "tr": [["RH", 3, 9]], "vel": [[3, 2.6, null]],
		"clip": A.clip(S, [[0, {"p": V(0, -.13, .10), "pr": V(10, 30, -6), "sp": V(18, 12, 0), "rh": V(-.45, -.45, .65), "er": .5, "wr": -40, "gr": 0.0, "lh": V(.60, .10, -.20), "wl": -60}],
			[3, {"p": V(0, -.12, .08), "pr": V(8, 36, -6), "sp": V(10, 14, 0), "rh": V(-.75, .10, .35), "er": 1.1, "wr": -60}, "o"],
			[5, {"p": V(0, -.10, .16), "pr": V(2, -8, 4), "sp": V(4, -4, 0), "ch": V(2, -6, 0), "hd": V(-6, 6, 6), "rh": V(.04, .16, 1.20), "er": .4, "wr": 50, "rf": V(.08, .05, -.2), "lf": V(.06, 0, .34), "ar": 40}, "i"],
			[9, {"rh": V(.35, .18, 1.00), "wr": 65, "pr": V(2, -20, 6)}, "o"], [21, {}]], false, 1)}
	# (user, same day: "too stiff", then "Don't have him move his whole body that much. It's hiding the slaps gayness", then "His arms are too high and
	# it looks more like he is dancing"). As in the clip: elbows low and out in front, only the forearms paddle, one hand always up while the other is
	# down, never both up; he leans away from it with his face turned aside. Hands stay between chest and chin
	var slap := {"gr": 0.0, "gl": 0.0, "er": .15, "el": .15, "lf": V(.06, 0, .32), "rf": V(.09, 0, -.24), "tr": .8, "tl": .8}
	var right := slap.merged({"p": V(.015, -.10, .02), "pr": V(-5, -4, -2), "sp": V(-5, 3, -2), "ch": V(-2, 3, 0), "hd": V(-10, -24, 9),
		"rh": V(-.24, -.16, .96), "wr": -50, "lh": V(-.12, .16, .56), "wl": 45})
	var left := slap.merged({"p": V(-.015, -.085, .02), "pr": V(-5, -14, 2), "sp": V(-5, -3, 2), "ch": V(-2, -3, 0), "hd": V(-13, -30, 13),
		"lh": V(-.24, -.16, .96), "wl": -50, "rh": V(-.12, .16, .56), "wr": 45})
	# user's numbers: out on frame 2, 16 frames in all, 14 a slap when mashed, "Push back seperate you after 5 hits" ("shove": [which hit, m/s], fighter.hurt),
	# 2% each (the .tres says 2.13: STATS.power takes it down to 2)
	# Each starts as the hands pass each other; then the slapping hand flops on down while the other one waits, limp, by his face
	var mid := slap.merged({"p": V(0, -.092, .02), "pr": V(-5, -9, 0), "sp": V(-5, 0, 0), "ch": V(-2, 0, 0), "hd": V(-11, -27, 11),
		"rh": V(-.18, .06, .82), "wr": 0, "lh": V(-.18, .06, .82), "wl": 0})
	var right2 := right.merged({"p": V(.02, -.075, .0), "hd": V(-15, -30, 5), "rh": V(-.28, -.26, .90), "wr": -68, "lh": V(-.10, .20, .52), "wl": 66}, true)
	var left2 := left.merged({"p": V(-.02, -.07, .0), "hd": V(-17, -23, 16), "lh": V(-.28, -.26, .90), "wl": -68, "rh": V(-.10, .20, .52), "wr": 66}, true)
	for q in [["jab3", "jab4", "RH", right, right2], ["jab4", "jab3", "LH", left, left2]]:
		o[q[0]] = {"hb": [[2, 5]], "end": 16, "chain": [q[1], 14], "shove": [5, 13.0], "sfx": [[2, "slap"]], "tr": [[q[2], 1, 9]],
			"clip": A.clip(S, [[0, mid], [2, q[3]], [4, q[3]], [8, q[4]], [11, q[4]], [14, mid], [21, {}]], false, 1)}
	# ---- snappy up-attacks
	o.utilt = {"hb": [[4, 10]], "sfx": [[3, "whoosh_m"], [5, "slap"]], "tr": [["RH", 3, 10]],
		"clip": A.clip(S, [[0, {}], [3, {"p": V(0, -.26, .02), "pr": V(12, -38, 0), "sp": V(12, -10, 0), "rh": V(.22, -.56, .24), "lh": V(.36, -.32, .12)}, "o"], [5, {"p": V(0, .06, .06), "pr": V(-10, 30, 0), "sp": V(-14, 14, 0), "ch": V(-8, 12, 0), "hd": V(-22, 0, 8), "rh": V(-.06, .96, .34), "er": .4, "lh": V(.42, -.34, .06), "sy": 1.07}, "x"], [10, {"rh": V(-.20, .94, .18), "sy": 1.0}], [22, {}]], false, 1)}
	o.uair = {"hb": [[5, 11]], "land": 5, "air": true, "sfx": [[3, "whoosh_m"]], "tr": [["RF", 3, 12]],
		"clip": A.clip(S, [[0, {}], [3, {"pr": V(8, -20, 0), "sp": V(12, 0, 0), "rf": V(.05, .36, -.10), "lf": V(.04, .34, .16), "lh": V(.45, .35, .1), "rh": V(.45, .35, -.1)}, "o"], [5, {"pr": V(-34, 24, 0), "sp": V(-20, 8, 0), "hd": V(-20, 0, 0), "rf": V(-.04, .98, .58), "ar": -45, "lf": V(.04, .16, -.18), "lh": V(.60, .42, .05), "rh": V(.58, .38, -.05), "sy": 1.06}, "x"], [11, {"rf": V(-.10, .94, .22), "pr": V(-38, 36, 0), "sy": 1.0}], [25, {"pr": V(4, -22, 0), "sp": V(4, 0, 0), "lh": V(.7, .4, .2), "rh": V(.7, .3, 0)}]], false, 1)}
	# ---- runway catwalk strut slap (replaces Jake's belly slide)
	o.dashatk = {"hb": [[7, 16]], "spot_zone": 7, "sfx": [[4, "whoosh_m"], [7, "slap"]], "tr": [["RH", 5, 16]], "vel": [[4, 11.2, null], [17, 2.5, null]],      # the runway strut leaves his spotlight on the stage
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.06, .04), "pr": V(-6, -54, 8), "sp": V(-6, -18, 0), "rh": V(.66, .28, -.28), "lh": V(.38, -.36, .10), "lf": V(.06, .10, .34)}, "o"], [8, {"p": V(0, -.02, .18), "pr": V(4, 34, -10), "sp": V(4, 22, 0), "ch": V(2, 26, 0), "hd": V(-6, -10, 6), "rh": V(-.28, .22, .94), "er": .35, "tr": .9, "lh": V(.48, -.24, -.22), "lf": V(.06, 0, .46), "rf": V(.08, .08, -.28)}, "x"], [16, {"rh": V(-.54, .14, .78), "pr": V(6, 44, -6)}], [30, {}]], false, 1)}
	# ---- stiletto heel dive spike (replaces Jake's belly flop)
	o.dair = {"hb": [[9, 21]], "land": 14, "air": true, "sfx": [[7, "whoosh_h"], [11, "slap"]], "tr": [["RF", 8, 22]], "vel": [[2, 0.0, 5.2], [10, 1.5, -18.0]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, .06, 0), "pr": V(-14, -20, 0), "sp": V(-10, 0, 0), "rf": V(.04, .56, .24), "lf": V(.05, .44, -.10), "lh": V(.55, .48, .10), "rh": V(.55, .48, -.10)}, "o"], [10, {"p": V(0, .0, .04), "pr": V(18, 12, 0), "sp": V(16, 0, 0), "hd": V(24, 0, 0), "rf": V(-.02, -.16, .24), "ar": -50, "lf": V(.08, .48, -.22), "lh": V(.62, .56, -.10), "rh": V(.62, .56, -.15), "sy": 1.08}, "x"], [22, {"rf": V(-.02, -.14, .20)}], [36, {"sy": 1.0}]], false, 1)}
	# ---- unique smashes (planted in place)
	# fsmash (user, 2026-12-31, with a clip of a lunging slap: "change the smash slap to that"): points at them, winds the straight arm way back,
	# hunched over (the pose held while charging), then throws his whole body into one slap and follows it down across himself
	o.fsmash = {"hb": [[13, 22], [13, 22]], "end": 38, "hold": 11, "smash": true, "iasa": 32, "sfx": [[12, "whoosh_h"], [14, "slap"], [12, "jeff_smash"]], "tr": [["RH", 12, 24]],
		"clip": A.clip(S, [[0, {}],
			[3, {"p": V(0, -.04, .04), "pr": V(0, -10, 0), "sp": V(4, -4, 0), "hd": V(-6, 8, 0), "rh": V(-.22, .06, 1.20), "er": .5, "wr": 0, "gr": .1, "lh": V(-.55, -.10, .55)}, "o"],
			[6, {"rh": V(-.22, .08, 1.24)}],
			[11, {"p": V(0, -.22, -.16), "pr": V(12, -58, -6), "sp": V(18, -18, -4), "ch": V(8, -16, 0), "hd": V(-22, 62, 6), "rh": V(.45, .62, -1.30), "er": .6, "tr": 0, "wr": -20, "gr": 0.0, "lh": V(-.15, -.05, .75), "el": .8, "gl": .2, "lf": V(.06, 0, .30), "rf": V(.12, 0, -.34)}, "o"],
			[14, {"p": V(0, -.14, .24), "pr": V(8, 8, 0), "sp": V(14, 10, 0), "ch": V(4, 10, 0), "hd": V(-12, -4, 0), "rh": V(-.20, .10, 1.45), "wr": 0, "lh": V(.45, -.20, .20), "lf": V(.06, 0, .54), "rf": V(.10, .05, -.34), "ar": 40}, "i"],
			[18, {"p": V(0, -.24, .34), "pr": V(16, 48, 8), "sp": V(28, 24, 6), "ch": V(10, 20, 0), "hd": V(-4, -40, -10), "rh": V(-1.15, -.45, .65), "wr": -20, "lh": V(.75, .10, -.55), "rf": V(.10, .16, -.30), "ar": 55}, "l"],
			[26, {"p": V(0, -.26, .34), "pr": V(18, 56, 8), "rh": V(-1.10, -.60, .40)}, "o"],
			[42, {"p": V(0, -.075, 0), "pr": V(2, -30, 0), "sp": V(4, -6, 0), "ch": V(4, -4, 0), "hd": V(0, -12, 0), "lh": V(.10, -.20, .40), "rh": V(.0, -.20, .40), "wr": 0}]], false, 2)}
	# usmash: Stiletto Overhead High Kick
	o.usmash = {"hb": [[11, 19]], "hold": 9, "smash": true, "iasa": 29, "sfx": [[10, "whoosh_h"], [11, "slap"]], "tr": [["RF", 10, 20]],
		"clip": A.clip(S, [[0, {}], [9, {"p": V(0, -.36, .0), "pr": V(18, -28, 0), "sp": V(18, 0, 0), "lh": V(.30, -.46, .20), "rh": V(.30, -.46, -.20), "sy": .92}, "o"], [12, {"dy": .22, "p": V(0, .06, .06), "pr": V(-38, 22, 0), "sp": V(-22, 10, 0), "hd": V(-26, 0, 0), "rf": V(-.04, 1.05, .44), "ar": -56, "lf": V(.06, 0, .08), "lh": V(.58, .34, -.12), "rh": V(.58, .34, -.18), "sy": 1.10}, "x"], [19, {"dy": .12, "rf": V(-.08, 1.00, .14), "sy": 1.0}], [28, {"dy": 0.0, "p": V(0, -.14, 0), "rf": V(.06, .18, .12)}], [42, {}]], false, 2)}
	# dsmash: Stiletto Stomp Split
	o.dsmash = {"hb": [[11, 22], [11, 22]], "hold": 8, "smash": true, "iasa": 33, "quake_at": 13, "sfx": [[9, "whoosh_h"], [13, "thud"], [12, "jeff_slap"]], "tr": [["RF", 10, 22], ["LF", 10, 22]],
		"clip": A.clip(S, [[0, {}], [8, {"p": V(0, -.10, 0), "pr": V(-10, -24, 0), "sp": V(-8, 0, 0), "rf": V(.10, .62, .22), "lh": V(.50, .44, .12), "rh": V(.50, .44, -.12), "sy": 1.06}, "o"], [12, {"p": V(0, -.48, .02), "pr": V(14, 0, 0), "sp": V(12, 0, 0), "hd": V(-6, 0, 0), "lf": V(.42, 0, .38), "rf": V(.42, 0, -.38), "lh": V(.64, .16, .20), "rh": V(.64, .16, -.20), "sy": .88}, "x"], [22, {"p": V(0, -.46, .02), "sy": .94}], [32, {"p": V(0, -.18, 0), "sy": 1.0}], [44, {}]], false, 2)}
	# ---- specials (B/X): 100% Jeff
	#  anim.gd comment: tl tr wrist twist 0 thumb up, 1 palm down, -1 palm up; wl wr wrist bend deg (+ hand tips back, palm pushes forward)
	# Neutral B: Rainbow Wrist Beam, chargeable like a charge shot ("pat_charge": B starts, B or A again fires, left/right rolls and keeps it) — right arm thrust straight out, left hand planted on his hip, a rainbow laser blasts from his right wrist!
	o.neutral = {"any": true, "land": 8, "end": 53, "pat_charge": 5, "rainbow_beam": 8, "sfx": [[3, "whoosh_s"], [8, "jeff_v_iamjeff"], [8, "rainbow_beam"]], "tr": [["RH", 5, 10]],
		"clip": A.clip(S, [[0, {}], [5, {"p": V(0, -.13, -.03), "pr": V(4, -42, -6), "sp": V(2, -12, -4), "ch": V(4, -12, -4), "hd": V(0, -8, 6), "rh": V(-.16, .14, -.28), "er": .95, "tr": .4, "wr": 30, "gr": .3, "lh": V(.34, -.34, .04), "el": 1.35, "gl": .35, "sy": .95}, "o"], [8, {"p": V(0, -.03, .07), "pr": V(-4, 18, 6), "sp": V(-6, 6, 2), "ch": V(-6, 8, 4), "hd": V(-4, -6, 8), "rh": V(-.02, .04, .99), "er": .45, "tr": .42, "wr": 88, "gr": .02, "lh": V(.34, -.36, .01), "el": 1.8, "tl": .15, "gl": .35, "sy": 1.04}, "x"], [34, {"p": V(0, -.04, .07), "rh": V(-.02, .06, .99), "lh": V(.34, -.36, .01), "hd": V(-4, -6, 8), "sy": 1.0}, "l"], [53, {}]], false, 1.2)}
	# Side B: Blown Heart Kiss projectile
	o.sspec = {"any": true, "land": 8, "proj": [12, "kiss"], "sfx": [[4, "whoosh_s"], [8, "jeff_taunt"]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, -.06, .02), "pr": V(-6, -24, 0), "sp": V(-8, 6, 0), "hd": V(-6, -12, 8), "rh": V(-.04, .46, .28), "er": 1.2, "tr": -.5, "lh": V(.38, -.42, .08)}, "o"], [12, {"p": V(0, -.04, .12), "pr": V(-8, 8, 0), "sp": V(-6, 12, 0), "hd": V(-10, -4, 6), "rh": V(-.06, .34, .92), "er": .2, "tr": .6, "lh": V(.40, -.44, -.04), "sy": 1.04}, "x"], [20, {"rh": V(-.04, .30, .86), "sy": 1.0}], [32, {}]], false, 1)}
	# Up B: Disco Confetti Cannon-Vault — fires a downward rainbow confetti cannonball & backflips skyward in a disco star trail!
	o.rise = {"hb": [[7, 23]], "land": 18, "air": true, "helpless": true, "inv": [1, 5], "disco_jet": [5, 26], "proj": [5, "jeff_confetti"], "sfx": [[2, "whoosh_h"], [5, "cannon"], [7, "jeff_taunt"]], "tr": [["RF", 5, 26], ["LF", 5, 26]], "vel": [[5, null, 25.0]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.36, 0), "pr": V(24, -12, 0), "sp": V(22, 0, 0), "lh": V(.34, -.46, -.28), "rh": V(.34, -.46, -.28), "sy": .9}, "o"], [8, {"p": V(0, .08, 0), "pr": V(-16, 0, 0), "sp": V(-16, 0, 0), "hk": .3, "fl": V(-80, 0, 0), "rf": V(-.02, .80, .54), "lf": V(.04, .48, -.20), "lh": V(.62, .48, .05), "rh": V(.62, .48, -.05), "sy": 1.08}, "x"], [18, {"fl": V(-220, 0, 0), "rf": V(-.02, .84, .42)}, "l"], [28, {"fl": V(-360, 0, 0), "hk": 1.0, "sy": 1.0}, "o"], [42, {"fl": V(-360, 0, 0)}]], false, 1)}
	# Down X: Jeff's Infamous Turd Drop & Stink Cloud (from boss.gd E1!)
	o.dspec = {"any": true, "land": 10, "proj": [14, "jeff_turd"], "sfx": [[4, "jeff_shit"]],
		"clip": A.clip(S, [[0, {}], [6, {"p": V(0, -.34, -.04), "pr": V(32, -140, 0), "sp": V(24, 0, 0), "hd": V(-18, 40, 0), "lh": V(.32, -.42, .22), "rh": V(.32, -.42, -.22), "sy": .92}, "o"], [14, {"p": V(0, -.44, -.08), "pr": V(44, -155, 0), "sp": V(32, 0, 0), "hd": V(-26, 48, 0), "lh": V(.36, -.52, .28), "rh": V(.36, -.52, -.28), "sy": .86}, "x"], [24, {"p": V(0, -.26, -.02), "pr": V(20, -80, 0), "sy": .98}, "o"], [36, {}]], false, 1)}
	# ---- taunt & win: Vogue & blow kiss
	o.taunt = A.clip(S, [[0, {}], [8, {"p": V(0, -.04, .02), "pr": V(-6, -24, 0), "hd": V(-4, -14, 8), "lh": V(.20, .42, .34), "rh": V(.20, .42, .30), "el": 1.1, "er": 1.1}, "o"], [20, {"rh": V(-.06, .34, .88), "lh": V(.38, -.44, .08), "hd": V(-8, 10, -6)}], [38, {}]], false, 3)
	o.win = A.clip(S, [[0, {}], [10, {"p": V(0, -.04, .04), "pr": V(-10, -20, 8), "sp": V(-10, 10, 0), "hd": V(-6, -18, 10), "lh": V(.38, -.44, .12), "rh": V(.16, .46, .32)}, "b"], [24, {"pr": V(-8, 18, -8), "rh": V(-.04, .36, .84), "hd": V(-4, 16, -8)}], [42, {"pr": V(-10, -20, 8), "rh": V(.18, .44, .34)}], [56, {}]], false, 4)
	_own(S, o)
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("jeff", m)
	o.neutral["hit"] = []      # the rainbow beam is the hit; the wrist has no melee hitbox of its own
	return o

# ---- Jeff's own moves (user's list, 2027-01-01: docs/STATE_jeff_moveset.md); they replace the ones shared with Jake
static func _own(S: PackedFloat32Array, o: Dictionary) -> void:
	# forward tilt 8/33: the thong slap. Whipped out from his hip, wound up over his shoulder and cracked across them ("thong": frames it is in his hand)
	o.ftilt = {"hb": [[8, 13]], "end": 31, "thong": [3, 22], "sfx": [[5, "whoosh_m"], [8, "slap"]], "tr": [["RH", 5, 13]], "vel": [[5, 2.4, null]],
		"clip": A.clip(S, [[0, {}], [3, {"pr": V(4, -20, 0), "rh": V(.30, -.62, .10), "lh": V(.40, -.30, .10), "gr": .8}, "o"], [5, {"p": V(0, -.08, -.12), "pr": V(-10, -48, 0), "sp": V(-10, -16, 0), "hd": V(-8, 40, 6), "rh": V(.55, .62, -.55), "er": .8, "gr": .9, "lh": V(-.10, -.05, .70)}, "o"],
			[8, {"p": V(0, -.14, .20), "pr": V(10, 22, 0), "sp": V(14, 14, 0), "ch": V(6, 8, 0), "hd": V(-14, -12, -6), "rh": V(-.14, .02, 1.22), "er": .2, "wr": 30, "lf": V(.06, 0, .44), "rf": V(.09, 0, -.28)}, "i"],
			[13, {"pr": V(14, 40, 0), "rh": V(-.75, -.35, .70), "wr": -30}, "o"], [22, {"pr": V(6, 10, 0), "rh": V(-.20, -.40, .40)}], [31, {}]], false, 1)}
	# down tilt 7/23: down into the splits, the front heel sweeping round from the side
	var split := {"p": V(0, -.62, 0), "pr": V(2, -10, 0), "sp": V(-4, 0, 0), "hd": V(-6, -6, 6), "lh": V(.62, -.20, -.10), "rh": V(.62, .10, -.10), "wl": -60, "wr": -60, "lf": V(.10, .02, .98), "rf": V(.08, .04, -1.05), "ar": 45}
	o.dtilt = {"hb": [[7, 12]], "end": 21, "sfx": [[4, "whoosh_m"]], "tr": [["LF", 4, 12]],
		"clip": A.clip(S, [[0, {}], [4, split.merged({"pr": V(4, -42, 0), "lf": V(.98, .10, .30)}, true), "o"], [7, split.merged({"pr": V(0, 4, 0), "lf": V(.18, .12, 1.24), "al": -24}, true), "i"],
			[12, split.merged({"pr": V(0, 26, 0), "lf": V(-.42, .10, 1.05)}, true), "o"], [16, split], [21, {}]], false, 1)}
	# neutral air 6/49: the gay slap, thrown out on a limp wrist and left there (strong early, weak late)
	var out := {"p": V(0, .02, .10), "pr": V(6, 14, -8), "sp": V(8, 10, -6), "hd": V(-14, -30, 14), "rh": V(-.04, .10, 1.24), "er": .15, "wr": -62, "gr": 0.0, "lh": V(.30, .06, .24), "el": 1.4, "wl": -70, "gl": .05, "lf": V(.06, .30, .10), "rf": V(.08, .46, -.46), "al": 25, "ar": 55}
	o.nair = {"hb": [[6, 12], [12, 32]], "end": 47, "land": 12, "air": true, "sfx": [[3, "whoosh_m"], [6, "slap"]], "tr": [["RH", 3, 14]],
		"clip": A.clip(S, [[0, {}], [3, {"pr": V(-6, -44, 6), "sp": V(-6, -14, 0), "rh": V(.62, .46, -.20), "er": 1.1, "wr": 40, "gr": 0.0, "lh": V(.20, .10, .55)}, "o"], [6, out, "i"],
			[12, out.merged({"wr": -75, "hd": V(-16, -34, 18)}, true)], [22, out.merged({"wr": -52}, true)], [32, out.merged({"wr": -70, "rh": V(-.06, .04, 1.18)}, true)], [40, {"rh": V(.20, -.30, .60)}], [47, {}]], false, 2)}
	# forward air 11/40: two cat scratches, right then left
	o.fair = {"hb": [[11, 14], [18, 21]], "end": 38, "land": 14, "air": true, "sfx": [[9, "whoosh_s"], [11, "slap"], [16, "whoosh_s"], [18, "slap"]], "tr": [["RH", 8, 15], ["LH", 15, 22]],
		"clip": A.clip(S, [[0, {}], [8, {"pr": V(-8, -30, 0), "sp": V(-10, -10, 0), "hd": V(-10, 10, 0), "rh": V(.46, .72, .30), "er": 1.2, "wr": 55, "gr": .35, "lh": V(.30, .10, .50), "lf": V(.06, .34, .10), "rf": V(.06, .28, -.24)}, "o"],
			[11, {"pr": V(12, 20, 0), "sp": V(14, 12, 0), "rh": V(-.28, -.14, 1.18), "wr": -45}, "i"], [15, {"rh": V(-.50, -.50, .60), "lh": V(.46, .72, .30), "el": 1.2, "wl": 55, "gl": .35, "pr": V(-2, 30, 0)}, "o"],
			[18, {"pr": V(12, -28, 0), "sp": V(14, -12, 0), "lh": V(-.28, -.14, 1.18), "wl": -45, "rh": V(.24, -.30, .40)}, "i"], [23, {"lh": V(-.50, -.52, .58)}, "o"], [38, {}]], false, 2)}
	# back air 7/30 (10 on landing): turns his back on them, hands spread his cheeks (through the shorts), and it all comes out ("oops": the gag's frames)
	var bent := {"p": V(0, .0, -.40), "pr": V(50, 62, 0), "sp": V(20, -4, 0), "hd": V(-52, -112, 8), "lh": V(.26, -.20, -.62), "rh": V(.26, -.20, -.62), "el": .9, "er": .9, "gl": 0.0, "gr": 0.0, "lf": V(.14, .18, .06), "rf": V(.14, .12, -.12), "al": 30, "ar": 30}
	o.bair = {"hb": [[7, 13]], "end": 28, "land": 10, "air": true, "back": true, "oops": [7, 22], "sfx": [[5, "jeff_shit"], [9, "jeff_v_oops"]], "tr": [],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, 0, .14), "pr": V(-6, -14, 0), "lh": V(.40, -.30, -.30), "rh": V(.40, -.30, -.30)}, "o"], [7, bent, "x"],
			[10, bent.merged({"lh": V(.50, -.22, -.56), "rh": V(.50, -.22, -.56)}, true)], [18, bent.merged({"lh": V(.50, -.22, -.56), "rh": V(.50, -.22, -.56), "hd": V(-56, -122, 14)}, true)], [28, {}]], false, 1)}
	# ---- holds and throws
	var hold := {"p": V(0, -.08, .02), "pr": V(-2, -8, 0), "sp": V(0, 0, 0), "hd": V(-8, -10, 8), "lh": V(-.06, -.04, .80), "rh": V(.30, -.34, .20), "el": .9, "er": 1.2, "gl": .9, "gr": 0.0, "wr": -55, "lf": V(.14, 0, .16), "rf": V(.14, .02, -.24)}
	# holding: one hand in their collar, the other reaching round to slap their backside
	o.pummel = A.clip(S, [[0, hold], [5, {"pr": V(-4, -34, 0), "sp": V(-4, -14, 0), "rh": V(.70, -.10, -.20), "er": .6, "wr": 20}, "o"], [8, {"p": V(0, -.18, .10), "pr": V(14, 30, 0), "sp": V(16, 22, 0), "ch": V(6, 12, 0), "rh": V(-.34, -.66, 1.02), "er": .2, "wr": -20}, "i"], [12, {}], [18, hold]], false, 2)
	# forward: both hands, "get away"
	o.throwf = A.clip(S, [[0, hold], [7, {"pr": V(-8, -10, 0), "sp": V(-12, 0, 0), "hd": V(-16, -20, 10), "lh": V(.16, .02, .40), "rh": V(.16, .02, .40), "el": 1.4, "er": 1.4, "wl": -60, "wr": -60, "gl": 0.0}, "o"],
		[12, {"p": V(0, -.12, .24), "pr": V(14, 0, 0), "sp": V(14, 0, 0), "hd": V(-20, 34, -8), "lh": V(.10, .04, 1.24), "rh": V(.10, .04, 1.24), "el": .2, "er": .2, "wl": 75, "wr": 75}, "x"], [24, {}], [34, {}]], false, 2)
	o.throwf["throw"] = {"rel": 13, "end": 32, "no_knee": true, "path": [[0, 0.0, 0.0], [7, -.08, 0.0], [12, .36, .04]]}
	o.throwf["grip"] = [["lh", "waist", 0, 11], ["rh", "waist", 0, 11]]
	# back: a dance spin, and lets them fly behind him
	var swing := {"lh": V(.06, -.02, 1.10), "rh": V(.06, -.02, 1.10), "el": .3, "er": .3, "gl": .9, "gr": .9, "wr": 0, "lf": V(.04, .12, .05), "rf": V(0, 0, 0), "al": 50}
	o.throwb = A.clip(S, [[0, hold], [5, swing.merged({"p": V(0, -.14, 0), "fl": V(0, 0, 0)}, true), "o"], [10, swing.merged({"p": V(0, 0, 0), "fl": V(0, 150, 0)}, true), "l"], [17, swing.merged({"fl": V(0, 360, 0)}, true), "l"],
		[22, {"fl": V(0, 540, 0), "lh": V(.80, .20, .30), "rh": V(.20, .40, .90), "wr": -60, "hd": V(-14, -20, 12)}, "o"], [38, {"fl": V(0, 720, 0)}]], false, 2)
	o.throwb["throw"] = {"rel": 20, "end": 38, "path": [[0, 0.0, 0.0], [5, .10, .12], [9, -.30, .34], [13, -1.10, .44], [16, -.20, .52], [18, .30, .56], [20, -1.20, .60]]}
	o.throwb["grip"] = [["lh", "waist", 0, 18], ["rh", "waist", 0, 18]]
	# up: tossed up, and he blows them a kiss
	o.throwu = A.clip(S, [[0, hold], [7, {"p": V(0, -.42, .02), "pr": V(14, 0, 0), "sp": V(14, 0, 0), "lh": V(.10, -.50, .66), "rh": V(.10, -.50, .66)}, "o"], [13, {"p": V(0, .10, .06), "pr": V(-14, 0, 0), "sp": V(-16, 0, 0), "hd": V(-30, 0, 0), "lh": V(.24, .95, .36), "rh": V(.24, .95, .36), "el": .3, "er": .3, "gl": 0.0}, "x"],
		[20, {"hd": V(-26, -10, 8), "sp": V(-10, 6, 0), "lh": V(.40, -.42, .10), "rh": V(-.18, .44, .30), "er": 1.4, "wr": -20}], [26, {"hd": V(-30, 8, -6), "rh": V(-.04, .62, .90), "er": .4, "wr": 55}, "o"], [40, {}]], false, 2)
	o.throwu["throw"] = {"rel": 14, "end": 38, "path": [[0, 0.0, 0.0], [7, .04, .20], [11, -.10, .80], [14, -.22, 1.50]]}
	o.throwu["grip"] = [["lh", "waist", 0, 11], ["rh", "waist", 0, 11]]
	# down: a ballroom dip, then drops them
	var dip := {"p": V(0, -.40, .14), "pr": V(28, 8, 0), "sp": V(30, 6, 0), "ch": V(10, 0, 0), "hd": V(6, -16, 14), "lh": V(-.10, -.50, .86), "rh": V(.58, .66, -.30), "er": .4, "wr": 60, "gr": 0.0, "lf": V(.10, 0, .52), "rf": V(.12, 0, -.40), "ar": 50}
	o.throwd = A.clip(S, [[0, hold], [9, dip, "o"], [17, dip.merged({"hd": V(-4, -34, 10)}, true)], [21, {"p": V(0, -.05, 0), "pr": V(-8, -10, 0), "sp": V(-10, 0, 0), "hd": V(-14, -24, 10), "lh": V(.74, .20, .34), "rh": V(.74, .20, .34), "wl": -60, "wr": -60, "gl": 0.0}, "x"], [40, {}]], false, 2)
	o.throwd["throw"] = {"rel": 21, "end": 40, "victim": "down", "path": [[0, 0.0, 0.0], [9, -.10, 0.0], [17, -.10, 0.0], [21, .02, -.02]]}
	o.throwd["grip"] = [["lh", "waist", 0, 18]]
