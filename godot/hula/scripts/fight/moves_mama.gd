extends RefCounted
# Trashy Mama's clips and attacks. Her own stats and attack data (attacks/mama) and her own moves: the pose library
# comes from moves_jake.gd, her neutral special is the baby (out of her cooch, crying at the other one - level.gd baby.gd).
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 100.0, "walk": 2.7, "run": 8.6, "dash": 9.4, "air": 6.9, "air_acc": 40.0, "fric": 46.0, "grav": 45.0, "jump": 18.2, "hop": 12.5, "djump": 17.5, "fall": 14.4, "ffall": 21.5, "stride": 2.4, "power": 1.0, "squat": 3.0, "getup": 27.0, "voice": 1.0, "scale": 1.04, "h": 2.0, "w": 0.42}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips()
	for k in ["gun", "gunair", "guns2"]: o.erase(k)
	var S := Jm.stance()
	# neutral special (X on the spot): the baby. She arches back in pain, drops into a wide braced squat, bears down twice
	# (gasping between pushes) and it tumbles out between her legs on the second one; she stays low until it is out,
	# wipes her brow, reaches for it, then gets up with a hand on her hip and a smirk. Bump stays flat while it is out.
	o.neutral = {"baby": 24, "sfx": [[5, "heave"], [15, "heave"], [22, "heave"], [25, "puke"]],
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
	# her win: hands on hips, a sassy head roll
	o.win = A.clip(S, [[0, {}], [10, {"p": V(0, -.06, .04), "pr": V(-8, -18, 0), "sp": V(-10, 8, 0), "ch": V(-6, 12, 0), "hd": V(-4, -22, 8), "lh": V(.34, -.44, .18), "rh": V(.34, -.44, .14), "el": 1.0, "er": 1.0}, "b"], [22, {"hd": V(-2, 18, -8), "ch": V(-6, -8, 0)}], [34, {"hd": V(-4, -22, 8), "ch": V(-6, 12, 0)}], [46, {"hd": V(-2, 18, -8), "ch": V(-6, -8, 0)}], [58, {}]], false, 4)
	# her taunt: blows a kiss down at them
	o.taunt = A.clip(S, [[0, {}], [8, {"p": V(0, -.10, .04), "pr": V(4, -16, 0), "sp": V(6, 10, 0), "ch": V(6, 8, 0), "hd": V(8, -12, 6), "rh": V(-.02, .46, .26), "er": 1.3, "tr": -.5, "lh": V(.36, -.46, .12)}, "b"], [18, {"rh": V(.22, .50, .60), "er": .5, "tr": .25, "hd": V(6, -6, 4)}, "o"], [30, {"rh": V(-.04, .24, .90), "er": .3, "tr": .6}], [44, {}]], false, 3)
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("mama", m)
	return o
