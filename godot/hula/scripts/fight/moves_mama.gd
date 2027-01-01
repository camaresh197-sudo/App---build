extends RefCounted
# Trashy Mama's unique moveset (sassy pregnant brawler from pillar_mama.gd / baby.gd):
#   Neutral X: Give Birth (baby on fixed-length umbilical cord, real push/pop audio — no vomit!)
#   Side X: Cry for Ice Cream (sob; a nearby foe is forced to hand her a cone; her yell blasts them back)   Up X: Jazz-Hands Shimmy Launch   Down X: Tantrum Heel Stomp Quake
#   Unique smashes (Sassy Shove, Jazz-Hands Uppercut, Low Spin Sweep), High-Knee dashatk, Axe-Kick dair, Hair-Flip uair.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 114.0, "walk": 2.6, "run": 11.0, "dash": 12.1, "air": 6.5, "air_acc": 37.0, "fric": 43.0, "grav": 46.0, "jump": 17.2, "hop": 11.8, "djump": 16.5, "fall": 14.8, "ffall": 22.2, "stride": 1.7, "power": 1.08, "squat": 4.0, "getup": 29.0, "voice": 1.05, "scale": 1.04, "h": 2.0, "w": 0.42}
# After the baby is in the crib: faster on her feet, but her hits are weaker (power scales damage in fighter.weigh)
const STATS_BORN := {"weight": 108.0, "walk": 3.3, "run": 14.0, "dash": 15.4, "air": 7.8, "air_acc": 44.0, "fric": 43.0, "grav": 46.0, "jump": 20.0, "hop": 13.4, "djump": 19.2, "fall": 15.6, "ffall": 24.0, "stride": 1.7, "power": 0.82, "squat": 3.0, "getup": 24.0, "voice": 1.1, "scale": 1.04, "h": 2.0, "w": 0.42}
# Born moveset: B calls the baby back out of the crib, down-B becomes the twerk
const ALT_BORN := {"neutral": "recall", "dspec": "twerk"}

# her walk (user, 2026-12-30, from a clip of a penguin: "Trashy mama should walk like this"): a waddle. Stiff from hips to hat, she rocks over the
# foot she stands on; short flat steps, toes out, arms held off her sides like flippers, the one over the lifted foot tipping up
static func waddle(S: PackedFloat32Array) -> Dictionary:
	var w0 := {"p": V(0, -.030, 0), "pr": V(-3, -7, 0), "sp": V(-3, 0, 0), "ch": V(-3, 0, 0), "hd": V(-3, -4, 0), "lh": V(.84, -.30, .08), "rh": V(.84, -.30, .08), "el": .9, "er": .9, "tl": 1.0, "tr": 1.0, "gl": .08, "gr": .08, "lf": V(-.08, 0, .23), "rf": V(-.08, 0, -.23), "al": -5, "ar": 8, "yl": 30, "yr": 30}
	var w1 := {"p": V(.060, -.030, 0), "pr": V(-3, -6, -10), "sp": V(-3, 0, -6), "ch": V(-3, 0, -3), "hd": V(-3, -4, -7), "lh": V(.76, -.52, .06), "rh": V(.92, -.04, .06), "lf": V(-.08, 0, .102), "rf": V(-.01, .10, -.16), "al": 0, "ar": 6}
	var w2 := {"p": V(.080, -.022, 0), "pr": V(-3, 0, -13), "sp": V(-3, 0, -7), "ch": V(-3, 0, -4), "hd": V(-3, -4, -9), "lh": V(.72, -.58, .05), "rh": V(.92, .04, .05), "lf": V(-.08, 0, 0), "rf": V(.02, .13, .02), "ar": -8}
	var w3 := {"p": V(.045, -.028, 0), "pr": V(-3, 5, -7), "sp": V(-3, 0, -4), "ch": V(-3, 0, -2), "hd": V(-3, -4, -5), "lh": V(.78, -.46, .06), "rh": V(.90, -.12, .06), "lf": V(-.08, 0, -.128), "rf": V(-.03, .06, .20), "al": 3, "ar": -10}
	var w4: Dictionary = Jm.swap(w0)
	return A.clip(S, [[0, w0], [5, w1, "l"], [9, w2, "l"], [14, w3, "l"], [18, w4, "l"], [23, Jm.swap(w1), "l"], [27, Jm.swap(w2), "l"], [32, Jm.swap(w3), "l"], [36, w0, "l"]], true, 6)

# her walk while her belly is flat (user, 2026-12-31: "Trashy mama should lose her waddle walk when she gives birth"): light on her feet, tall and
# brisk, long steps, hips swinging over the leg she stands on, arms swinging against the legs. "stride" is the ground it covers at rate 1
static func sashay(S: PackedFloat32Array) -> Dictionary:
	var w0 := {"p": V(0, -.070, 0), "pr": V(2, -13, 0), "sp": V(-1, 6, 0), "ch": V(-4, 11, 0), "hd": V(-2, -4, 0), "lh": V(.24, -.84, -.36), "rh": V(.10, -.62, .50), "el": .35, "er": .25, "tl": .2, "tr": .2, "gl": .25, "gr": .25, "lf": V(-.08, 0, .34), "rf": V(-.08, .05, -.34), "al": -14, "ar": 40, "yl": 8, "yr": 8}
	var w1 := {"p": V(.050, -.060, 0), "pr": V(2, -7, 8), "sp": V(-1, 3, -5), "ch": V(-4, 6, -4), "lh": V(.24, -.90, -.18), "rh": V(.16, -.78, .32), "lf": V(-.08, 0, .15), "rf": V(-.03, .13, -.24), "al": 0, "ar": 48}
	var w2 := {"p": V(.062, -.022, 0), "pr": V(2, 0, 10), "sp": V(-1, 0, -6), "ch": V(-4, 0, -5), "lh": V(.23, -.93, .06), "rh": V(.23, -.93, .06), "lf": V(-.08, 0, 0), "rf": V(-.02, .14, .04), "al": 2, "ar": 22}
	var w3 := {"p": V(.030, -.030, 0), "pr": V(2, 8, 4), "sp": V(-1, -4, -2), "ch": V(-4, -7, -2), "lh": V(.16, -.78, .32), "rh": V(.24, -.90, -.18), "lf": V(-.08, 0, -.19), "rf": V(-.06, .08, .27), "al": 16, "ar": -8}
	var c := A.clip(S, [[0, w0], [5, w1, "l"], [9, w2, "l"], [14, w3, "l"], [18, Jm.swap(w0), "l"], [23, Jm.swap(w1), "l"], [27, Jm.swap(w2), "l"], [32, Jm.swap(w3), "l"], [36, w0, "l"]], true, 6)
	c.stride = 2.5; return c

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips(false, false)      # Jake's old jabs: his rapid jab is his alone
	for k in ["gun", "gunair", "guns2", "rocket", "lace"]: o.erase(k)
	o.jab3["end"] = 28      # same 28-frame jab finisher as Jake (clip sheet runs longer)
	var S := Jm.stance()
	Jm.jog(o, S)      # not Jake's sprint
	o.walk = waddle(S); o.walk_born = sashay(S)
	# ---- snappy up-attacks
	o.utilt = {"hb": [[4, 10]], "sfx": [[3, "whoosh_m"], [5, "slap"]], "tr": [["LH", 3, 10]],
		"clip": A.clip(S, [[0, {}], [3, {"p": V(0, -.26, .02), "pr": V(12, -24, 0), "sp": V(12, 8, 0), "lh": V(.14, -.58, .20), "rh": V(.36, -.44, .12)}, "o"], [5, {"p": V(0, .06, .06), "pr": V(-10, -40, 0), "sp": V(-14, -10, 0), "hd": V(-22, -6, 8), "lh": V(-.04, .95, .36), "rh": V(.36, -.44, .12), "sy": 1.07}, "x"], [10, {"lh": V(-.12, .94, .18), "sy": 1.0}], [23, {}]], false, 1)}
	o.uair = {"hb": [[5, 11]], "land": 5, "air": true, "sfx": [[3, "whoosh_m"], [5, "slap"]], "tr": [["RH", 3, 12], ["LH", 3, 12]],
		"clip": A.clip(S, [[0, {}], [3, {"p": V(0, -.04, 0), "pr": V(12, -30, 0), "sp": V(12, 0, 0), "rh": V(.34, -.30, .24), "lh": V(.34, -.30, .24)}, "o"], [5, {"p": V(0, .08, .04), "pr": V(-14, 24, 0), "sp": V(-16, 12, 0), "hd": V(-32, 0, 8), "rh": V(-.06, .96, .28), "lh": V(.18, .92, .12), "sy": 1.08}, "x"], [11, {"rh": V(-.16, .92, .06), "sy": 1.0}], [25, {}]], false, 1)}
	# ---- running high-knee / hip ram (replaces Jake's belly slide)
	o.dashatk = {"hb": [[7, 16]], "sfx": [[4, "whoosh_m"], [7, "slap"]], "tr": [["RK", 5, 16]], "vel": [[4, 11.4, null], [17, 2.2, null]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.12, 0), "pr": V(14, -22, 0), "rf": V(.04, .34, -.14), "lh": V(.34, -.36, .16), "rh": V(.42, .10, -.20)}, "o"], [8, {"p": V(0, .06, .20), "pr": V(-16, 26, 0), "sp": V(-8, 10, 0), "rf": V(-.02, .68, .54), "ar": 52, "lf": V(.04, .12, -.34), "rh": V(-.04, .30, .74), "lh": V(.46, -.28, -.16), "sy": 1.05}, "x"], [16, {"rf": V(-.04, .60, .48), "sy": 1.0}], [30, {}]], false, 1)}
	# ---- double-stomp axe kick (replaces Jake's belly flop)
	o.dair = {"hb": [[9, 21]], "land": 14, "air": true, "sfx": [[7, "whoosh_h"], [11, "thud"]], "tr": [["RF", 8, 22], ["LF", 8, 22]], "vel": [[2, 0.0, 5.4], [10, 0.5, -18.5]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, .08, 0), "pr": V(-18, 0, 0), "rf": V(.08, .60, .24), "lf": V(.08, .56, .20), "lh": V(.52, .48, .12), "rh": V(.52, .48, -.12)}, "o"], [10, {"p": V(0, -.04, .04), "pr": V(22, 0, 0), "sp": V(18, 0, 0), "hd": V(26, 0, 0), "rf": V(.04, -.16, .20), "lf": V(.04, -.16, .12), "lh": V(.58, .54, -.16), "rh": V(.58, .54, -.16), "sy": 1.08}, "x"], [22, {}], [36, {"sy": 1.0}]], false, 1)}
	# ---- unique smashes (planted in place)
	# fsmash: Double-Handed Sassy Shove & Hair-Flip Slap
	o.fsmash = {"hb": [[13, 22], [13, 22]], "hold": 11, "smash": true, "iasa": 32, "sfx": [[12, "whoosh_h"], [14, "slap"]], "tr": [["RH", 12, 22], ["LH", 12, 22]],
		"clip": A.clip(S, [[0, {}], [6, {"p": V(0, -.12, -.12), "pr": V(6, -64, 0), "sp": V(6, -24, 0), "lh": V(.42, .18, -.32), "rh": V(.48, .24, -.44), "hd": V(0, 16, 8)}, "o"], [11, {"p": V(0, -.18, -.18), "pr": V(8, -72, 0), "rh": V(.52, .26, -.52)}], [14, {"p": V(0, -.14, .26), "pr": V(14, 42, 0), "sp": V(12, 20, 0), "hd": V(-10, -24, -10), "rh": V(-.06, .16, .98), "lh": V(.08, .14, .92), "er": .7, "el": .7, "lf": V(.08, 0, .48), "rf": V(.08, .08, -.28), "sy": 1.06}, "x"], [22, {"rh": V(-.20, .10, .92), "sy": 1.0}], [38, {}]], false, 2)}
	# usmash: Overhead Jazz-Hands Pop
	o.usmash = {"hb": [[11, 19], [11, 19]], "hold": 9, "smash": true, "iasa": 29, "sfx": [[10, "whoosh_h"], [12, "slap"]], "tr": [["LH", 10, 20], ["RH", 10, 20]],
		"clip": A.clip(S, [[0, {}], [9, {"p": V(0, -.36, 0), "pr": V(16, -16, 0), "sp": V(16, 0, 0), "lh": V(.44, -.44, .18), "rh": V(.44, -.44, .14), "sy": .92}, "o"], [12, {"p": V(0, .08, .04), "pr": V(-14, 0, 0), "sp": V(-16, 0, 0), "hd": V(-30, 0, 0), "lh": V(.32, .96, .20), "rh": V(.32, .96, .20), "gl": .0, "gr": .0, "sy": 1.12}, "x"], [19, {"lh": V(.42, .92, .12), "rh": V(.42, .92, .12), "sy": 1.0}], [30, {"p": V(0, -.16, 0)}], [42, {}]], false, 2)}
	# dsmash: Low Sassy Spin Sweep
	o.dsmash = {"hb": [[11, 24]], "hold": 9, "smash": true, "iasa": 34, "sfx": [[10, "whoosh_h"], [17, "whoosh_m"]], "tr": [["RF", 10, 24], ["LF", 10, 24]],
		"clip": A.clip(S, [[0, {}], [9, {"p": V(0, -.40, 0), "pr": V(16, -50, 0), "sp": V(16, -14, 0), "lh": V(.36, -.44, .16), "rh": V(.36, -.44, -.16), "sy": .92}, "o"], [12, {"p": V(0, -.44, .02), "pr": V(10, 20, 0), "rf": V(.04, .08, .92), "ar": -10, "lf": V(.12, 0, -.12), "fl": V(0, 60, 0)}, "x"], [24, {"fl": V(0, 360, 0), "rf": V(.04, .08, .88)}, "l"], [32, {"fl": V(0, 360, 0), "p": V(0, -.20, 0), "sy": 1.0}, "o"], [44, {"fl": V(0, 360, 0)}]], false, 2)}
	# ---- specials (X): 100% Trashy Mama
	# Neutral X: Give Birth (authentic strain & arrival pop — ZERO throw-up sound!)
	o.neutral = {"end": 44, "baby": 24, "sfx": [[5, "birth_push"], [15, "birth_push"], [22, "birth_push"], [24, "birth_pop"]],
		"clip": A.clip(S, [[0, {}],
			[4, {"p": V(0, -.14, .05), "pr": V(-10, -22, 0), "sp": V(-12, -4, 0), "ch": V(-8, 0, 0), "hd": V(-22, -8, 6), "hk": .35, "lh": V(.44, -.30, -.16), "el": 1.0, "tl": .8, "rh": V(.44, -.30, -.16), "er": 1.0, "tr": .8, "gl": .2, "gr": .2, "lf": V(.14, 0, .22), "rf": V(.16, 0, -.22), "yl": 26, "yr": 34, "sy": 1.02}, "o"],
			[8, {"p": V(0, -.48, 0), "pr": V(14, -20, 0), "sp": V(12, -2, 0), "ch": V(10, 0, 0), "hd": V(8, -16, 0), "hk": .7, "lh": V(.44, -.50, .18), "el": 1.0, "tl": .5, "rh": V(.44, -.50, .14), "er": 1.0, "tr": .5, "gl": .45, "gr": .45, "lf": V(.34, 0, .26), "rf": V(.34, .02, -.22), "ar": 0, "yl": 46, "yr": 46, "sy": .93}, "i"],
			[10, {"p": V(0, -.52, .01), "sy": .91}, "o"],
			[12, {"p": V(0, -.45, -.01), "pr": V(12, -20, 0), "sp": V(6, -2, 0), "ch": V(4, 0, 0), "hd": V(-6, -14, 0), "hk": .8, "lh": V(.44, -.48, .16), "rh": V(.44, -.48, .12), "sy": .95}, "s"],
			[15, {"p": V(0, -.54, -.03), "pr": V(14, -18, 0), "sp": V(13, -2, 0), "ch": V(10, 0, 0), "hd": V(20, -12, 0), "hk": .35, "lh": V(.42, -.50, .20), "rh": V(.42, -.50, .16), "el": 1.05, "er": 1.05, "gl": .8, "gr": .8, "sy": .89}, "i"],
			[17, {"p": V(0, -.56, -.03), "sp": V(15, -2, 0), "hd": V(23, -12, 0), "sy": .87}, "l"],
			[19, {"p": V(0, -.45, 0), "pr": V(10, -20, 0), "sp": V(2, -2, 0), "ch": V(-2, 0, 0), "hd": V(-12, -14, 4), "hk": .8, "lh": V(.42, -.46, .16), "rh": V(.42, -.46, .12), "el": .85, "er": .85, "tl": .5, "tr": .5, "gl": .3, "gr": .3, "sy": .96}, "o"],
			[22, {"p": V(0, -.56, -.04), "pr": V(16, -18, 0), "sp": V(16, -2, 0), "ch": V(12, 0, 0), "hd": V(22, -10, 0), "hk": .3, "lh": V(.44, -.52, .22), "rh": V(.44, -.52, .18), "el": 1.1, "er": 1.1, "gl": .8, "gr": .8, "sy": .88}, "i"],
			[24, {"p": V(0, -.58, -.05), "pr": V(18, -18, 0), "sp": V(18, -2, 0), "ch": V(14, 0, 0), "hd": V(26, -10, 0), "sy": .86}, "o"],
			[26, {"p": V(0, -.59, -.05), "ch": V(16, 0, 0), "hd": V(28, -10, 0), "sy": .85}, "l"],
			[28, {"p": V(0, -.55, -.02), "pr": V(14, -20, 0), "sp": V(10, -2, 0), "ch": V(7, 0, 0), "hd": V(16, -14, 0), "hk": .6, "sy": .90, "lh": V(.44, -.50, .20), "rh": V(.44, -.50, .16)}, "o"],
			[33, {"p": V(0, -.50, .02), "pr": V(12, -24, 0), "sp": V(8, -4, 0), "ch": V(5, 0, 0), "hd": V(34, -18, 0), "hk": .9, "lh": V(.42, -.46, .16), "el": .9, "rh": V(.10, -.52, .34), "er": .5, "tr": -.6, "gl": .5, "gr": .2, "sy": .94}, "s"],
			[37, {"p": V(0, -.54, .03), "pr": V(8, -22, 0), "sp": V(0, -4, 0), "ch": V(-4, 0, 0), "hd": V(8, -10, -6), "hk": .25, "lh": V(.12, .30, .20), "el": 1.4, "tl": -.5, "gl": .15, "rh": V(.34, -.46, .24), "er": .8, "tr": .4, "gr": .3, "sy": .96}, "o"],
			[45, {"p": V(0, -.24, -.01), "pr": V(8, -24, 0), "sp": V(6, -4, 0), "ch": V(4, 0, 0), "hd": V(20, -16, 0), "hk": .5, "lh": V(.40, -.36, .04), "el": 1.0, "tl": .6, "gl": .5, "rh": V(.30, -.36, .28), "er": .6, "tr": .3, "gr": .4, "lf": V(.18, 0, .24), "rf": V(.18, 0, -.22), "yl": 24, "yr": 34, "sy": .99}, "s"],
			[52, {"p": V(0, -.07, .03), "pr": V(-4, -26, 0), "sp": V(-4, 6, 0), "ch": V(-2, 8, 0), "hd": V(24, -16, 4), "hk": .3, "lh": V(.30, -.42, .12), "el": 1.1, "tl": .7, "gl": .7, "rh": V(.26, -.36, .26), "er": .55, "tr": .2, "gr": .3, "lf": V(.10, 0, .22), "rf": V(.12, 0, -.22), "yl": 12, "yr": 36, "sy": 1.0}, "b"],
			[58, {"hd": V(20, -22, 6), "rh": V(.30, -.40, .24), "er": .8, "tr": -.4}, "s"],
			[66, {"p": V(0, -.09, 0), "pr": V(2, -30, 0), "sp": V(4, -6, 0), "ch": V(8, -4, 0), "hd": V(6, -14, 0), "hk": 1.0, "lh": V(-.02, .02, .58), "rh": V(-.08, -.02, .46), "el": .45, "er": .5, "tl": .1, "tr": .1, "gl": .85, "gr": .85, "lf": V(.08, 0, .22), "rf": V(.10, 0, -.22), "ar": 4, "yl": 10, "yr": 40, "sy": 1.0}, "s"]], false, 1.1)}
	# Side X: Cry for Ice Cream — she sobs into her hands. Any foe in range is drawn to rush over and hand her an ice
	# cream; the moment she takes it she yells at them and the yell blasts them back. cry: [first, last] frames the sob
	# reaches out; yell: frames her yell clip runs (sspec_yell) before she recovers; max: whole move (cry/wait + yell)
	# is capped at 175 frames, hit or miss, and she gets control back then.
	o.sspec = {"end": 48, "max": 175, "any": true, "land": 10, "cry": [2, 147], "yell": 28, "sfx": [[3, "mama_cry"]],
		"clip": A.clip(S, [[0, {}],
			[6, {"p": V(0, -.16, .02), "pr": V(16, -4, 0), "sp": V(14, 0, 0), "ch": V(10, 4, 0), "hd": V(20, -6, 4), "lh": V(.02, .40, .18), "rh": V(.02, .38, .16), "el": 1.15, "er": 1.15, "gl": .15, "gr": .15, "hk": .3, "sy": .97}, "o"],
			[11, {"p": V(0, -.21, .03), "sp": V(17, 0, 2), "ch": V(13, -3, 0), "hd": V(24, 6, -4), "el": 1.22, "er": 1.2, "sy": .94}, "o"],
			[16, {"p": V(0, -.15, .01), "sp": V(13, 0, -2), "ch": V(9, 2, 0), "hd": V(17, -8, 3), "lh": V(.03, .43, .20), "rh": V(.01, .40, .17), "el": 1.1, "er": 1.14, "sy": .98}, "o"],
			[21, {"p": V(0, -.20, .03), "pr": V(18, 4, 0), "sp": V(17, 0, 2), "ch": V(12, 3, 0), "hd": V(25, 7, -3), "el": 1.24, "er": 1.22, "sy": .94}, "o"],
			[27, {"p": V(0, -.15, .01), "pr": V(15, -4, 0), "sp": V(13, 0, -2), "ch": V(9, -3, 0), "hd": V(18, -6, 3), "lh": V(.02, .42, .18), "rh": V(.02, .40, .16), "el": 1.1, "er": 1.12, "sy": .98}, "o"],
			[33, {"p": V(0, -.20, .03), "sp": V(17, 0, 2), "ch": V(12, 0, 0), "hd": V(24, 2, 0), "el": 1.22, "er": 1.2, "sy": .94}, "o"],
			[40, {"p": V(0, -.15, .01), "sp": V(12, 0, 0), "ch": V(8, 0, 0), "hd": V(16, 0, 0), "el": 1.08, "er": 1.1}, "o"],
			[48, {"p": V(0, -.19, .02), "sp": V(16, 0, 1), "ch": V(11, 0, 0), "hd": V(23, 2, 0), "el": 1.2, "er": 1.18, "sy": .95}, "o"]], false, 3)}
	# her yell when the offered cone is handed over: pulls back, then leans in and blasts them away
	o.sspec_yell = A.clip(S, [[0, {}],
		[4, {"p": V(0, -.10, -.04), "pr": V(12, 0, 0), "sp": V(12, 0, 0), "ch": V(8, 0, 0), "hd": V(-14, 0, 0), "lh": V(.12, .10, .44), "rh": V(.12, .10, .40), "el": 1.3, "er": 1.3, "gl": .6, "gr": .6, "sy": .96}, "o"],
		[8, {"p": V(0, -.02, .10), "pr": V(-16, 0, 0), "sp": V(-18, 0, 0), "ch": V(-12, 0, 0), "hd": V(20, 0, 0), "lh": V(.52, -.06, .52), "rh": V(.52, -.06, .48), "el": .55, "er": .55, "gl": .1, "gr": .1, "hk": .8, "sy": 1.05}, "x"],
		[16, {"p": V(0, 0.0, .12), "pr": V(-18, 0, 0), "sp": V(-20, 0, 0), "ch": V(-14, 0, 0), "hd": V(24, 4, 2), "lh": V(.58, -.10, .48), "rh": V(.58, -.10, .44), "el": .45, "er": .45, "gl": .1, "gr": .1}, "o"],
		[22, {"p": V(0, -.03, .08), "pr": V(-10, 0, 0), "sp": V(-12, 0, 0), "ch": V(-8, 0, 0), "hd": V(14, 0, 0), "lh": V(.50, -.18, .30), "rh": V(.50, -.18, .26), "el": .7, "er": .7}],
		[30, {}]], false, 2)
	# Up B: Heart-Kiss Teleport — blows a kiss, vanishes in pink hearts, blinks in aimed direction, and pops out with a shockwave!
	o.rise = {"hb": [[6, 23], [6, 23]], "end": 42, "land": 18, "air": true, "helpless": true, "inv": [1, 18], "warp": [8, 16, 5.8], "sfx": [[2, "moan"], [8, "whoosh_h"], [16, "slap"]], "tr": [["LH", 16, 26], ["RH", 16, 26]],
		"clip": A.clip(S, [[0, {}], [5, {"p": V(0, -.06, .02), "pr": V(-6, -18, 0), "hd": V(-6, -12, 8), "rh": V(-.02, .46, .26), "er": 1.2, "lh": V(.38, -.42, .08), "sy": .94}, "o"], [16, {"p": V(0, .10, 0), "pr": V(-14, 0, 0), "sp": V(-14, 0, 0), "hd": V(-18, 0, 8), "lh": V(.84, .64, .18), "rh": V(.84, .64, -.18), "gl": .0, "gr": .0, "sy": 1.12}, "x"], [26, {"lh": V(.68, .50, .12), "rh": V(.68, .50, -.12), "sy": 1.0}, "o"], [38, {}]], false, 1)}
	# Down X: Tantrum Heel Stomp Quake
	o.dspec = {"hb": [[12, 18]], "armor": 45, "land": 10, "quake_at": 13, "sfx": [[5, "whoosh_m"], [13, "quake"], [13, "thud"]], "tr": [["RF", 8, 18]],      # pregnant down-B: belly armor (born form loses it: twerk has none)
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, -.04, 0), "pr": V(-10, -16, 0), "lh": V(.36, -.44, .16), "rh": V(.36, -.44, .12), "rf": V(.10, .58, .22), "sy": 1.06}, "o"], [13, {"p": V(0, -.36, .04), "pr": V(14, -14, 0), "sp": V(14, 0, 0), "hd": V(14, -10, 0), "lh": V(.42, -.42, .18), "rh": V(.42, -.42, .14), "rf": V(.12, 0, .26), "lf": V(.12, 0, -.20), "sy": .88}, "x"], [22, {"p": V(0, -.20, .02), "sy": .98}], [34, {}]], false, 1)}
	# Down X while the baby is out on the cord: snip the umbilical cord (level.cut_cord spawns the crib)
	o.cordcut = {"end": 25, "cut_cord": 8, "sfx": [[4, "whoosh_s"], [8, "click"], [10, "whoosh_s"]],
		"clip": A.clip(S, [[0, {}],
			[4, {"p": V(0, -.12, .02), "pr": V(14, -8, 0), "sp": V(10, 0, 0), "ch": V(8, 0, 0), "hd": V(24, -6, 0), "lh": V(.26, -.34, .34), "rh": V(.30, -.34, .36), "el": .9, "er": .9, "hk": .5}, "o"],
			[8, {"p": V(0, -.18, .04), "pr": V(22, -6, 0), "sp": V(14, 0, 0), "ch": V(10, -8, 0), "hd": V(28, 6, 0), "lh": V(.12, -.42, .46), "rh": V(.04, -.38, .50), "el": 1.1, "er": .5, "gl": .6, "gr": .6}, "x"],
			[10, {"lh": V(.28, -.36, .40), "rh": V(-.06, -.34, .48), "gl": .1, "gr": .1}, "o"],
			[20, {"p": V(0, -.04, 0), "pr": V(4, -6, 0), "sp": V(2, 0, 0), "ch": V(0, 0, 0), "hd": V(6, 0, 0), "lh": V(.30, -.40, .12), "rh": V(.30, -.40, .20), "gl": .85, "gr": .85, "hk": 1.0}],
			[28, {}]], false, 1)}
	# Born B: pats her lap and calls the baby out of the crib to crawl back inside her (level.call_baby)
	o.recall = {"end": 40, "call_baby": 8, "sfx": [[3, "whoosh_s"], [9, "slap"]],
		"clip": A.clip(S, [[0, {}],
			[5, {"p": V(0, -.14, .02), "pr": V(12, -6, 0), "sp": V(8, 0, 0), "ch": V(6, 0, 0), "hd": V(18, 0, 0), "lh": V(.26, -.46, .22), "rh": V(.26, -.46, .22), "el": .6, "er": .6, "gl": .3, "gr": .3, "lf": V(.10, 0, .14), "rf": V(.10, 0, -.10), "hk": .4}, "o"],
			[9, {"lh": V(.22, -.56, .20), "rh": V(.22, -.56, .20), "p": V(0, -.18, .02)}, "x"],
			[13, {"p": V(0, -.08, .02), "pr": V(4, -4, 0), "sp": V(-4, 8, 0), "ch": V(-4, 10, 0), "hd": V(6, -12, 6), "lh": V(.52, .10, .30), "rh": V(.52, .10, .30), "el": .5, "er": .5, "gl": 0.0, "gr": 0.0, "hk": .8}, "b"],
			[20, {"lh": V(.24, .04, .46), "rh": V(.24, .04, .46), "er": .9, "el": .9}, "o"],
			[26, {"lh": V(.52, .10, .30), "rh": V(.52, .10, .30), "el": .5, "er": .5}, "o"],
			[34, {"p": V(0, -.04, 0), "pr": V(2, -4, 0), "sp": V(0, 0, 0), "ch": V(2, 0, 0), "hd": V(14, -14, 4), "lh": V(.18, -.10, .34), "rh": V(.18, -.10, .34), "el": .7, "er": .7, "gl": .2, "gr": .2, "hk": .6}],
			[42, {}]], false, 2.0)}
	# Born Down X: Twerk (four bouncing hip pops, hits on both sides)
	o.twerk = {"hb": [[9, 12], [16, 19], [23, 26], [30, 34]], "end": 47, "sfx": [[7, "whoosh_s"], [9, "slap"], [16, "whoosh_s"], [23, "whoosh_s"], [30, "slap"]],
		"clip": A.clip(S, [[0, {}],
			[5, {"p": V(0, -.16, -.02), "pr": V(30, -8, 0), "sp": V(10, 2, 0), "ch": V(8, 4, 0), "hd": V(4, 10, 4), "hk": .8, "lh": V(.26, -.42, .26), "rh": V(.26, -.42, .26), "el": .7, "er": .7, "lf": V(.14, 0, .12), "rf": V(.14, 0, -.12), "yl": 24, "yr": 34}, "o"],
			[9, {"p": V(0, -.14, -.10), "pr": V(34, -16, 0), "sp": V(8, 8, 0), "ch": V(4, 10, 0), "hd": V(0, 14, 6), "sy": 1.08, "hk": .7}, "x"],
			[13, {"p": V(0, -.27, -.01), "pr": V(46, -4, 0), "sp": V(15, 2, 0), "ch": V(10, 2, 0), "sy": .93}, "o"],
			[16, {"p": V(0, -.14, -.11), "pr": V(34, -18, 0), "sp": V(8, 10, 0), "ch": V(4, 12, 0), "hd": V(0, 16, 6), "sy": 1.09}, "x"],
			[20, {"p": V(0, -.28, -.01), "pr": V(47, -4, 0), "sp": V(15, 2, 0), "ch": V(10, 2, 0), "sy": .93}, "o"],
			[23, {"p": V(0, -.14, -.11), "pr": V(34, -18, 0), "sp": V(8, 10, 0), "ch": V(4, 12, 0), "hd": V(0, 16, 6), "sy": 1.09}, "x"],
			[27, {"p": V(0, -.29, 0), "pr": V(48, -4, 0), "sp": V(16, 2, 0), "ch": V(10, 2, 0), "sy": .92}, "o"],
			[30, {"p": V(0, -.10, -.13), "pr": V(30, -20, 0), "sp": V(4, 12, 0), "ch": V(0, 14, 0), "hd": V(-6, 18, 8), "sy": 1.14, "lf": V(.18, 0, .12), "rf": V(.18, 0, -.12)}, "x"],
			[34, {"p": V(0, -.27, -.01), "pr": V(46, -4, 0), "sp": V(15, 2, 0), "ch": V(10, 2, 0), "sy": .94, "hd": V(0, 10, 4)}, "o"],
			[40, {"p": V(0, -.10, 0), "pr": V(14, -6, 0), "sp": V(4, 2, 0), "ch": V(2, 2, 0), "hd": V(2, 4, 0), "lh": V(.32, -.42, .10), "rh": V(.32, -.40, .12), "lf": V(.08, 0, .04), "rf": V(.08, 0, -.04), "yl": 10, "yr": 16, "sy": 1.0}],
			[50, {}]], false, 1.5)}
	# her win: hands on hips, a sassy head roll
	o.win = A.clip(S, [[0, {}], [10, {"p": V(0, -.06, .04), "pr": V(-8, -18, 0), "sp": V(-10, 8, 0), "ch": V(-6, 12, 0), "hd": V(-4, -22, 8), "lh": V(.34, -.44, .18), "rh": V(.34, -.44, .14), "el": 1.0, "er": 1.0}, "b"], [22, {"hd": V(-2, 18, -8), "ch": V(-6, -8, 0)}], [34, {"hd": V(-4, -22, 8), "ch": V(-6, 12, 0)}], [46, {"hd": V(-2, 18, -8), "ch": V(-6, -8, 0)}], [58, {}]], false, 4)
	# her taunt: blows a kiss down at them
	o.taunt = A.clip(S, [[0, {}], [8, {"p": V(0, -.10, .04), "pr": V(4, -16, 0), "sp": V(6, 10, 0), "ch": V(6, 8, 0), "hd": V(8, -12, 6), "rh": V(-.02, .46, .26), "er": 1.3, "tr": -.5, "lh": V(.36, -.46, .12)}, "b"], [18, {"rh": V(.22, .50, .60), "er": .5, "tr": .25, "hd": V(6, -6, 4)}, "o"], [30, {"rh": V(-.04, .24, .90), "er": .3, "tr": .6}], [44, {}]], false, 3)
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("mama", m)
	return o
