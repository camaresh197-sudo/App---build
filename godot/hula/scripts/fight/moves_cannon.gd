extends RefCounted
# Cannon Mama: the same moves, stats and clips as Trashy Mama (moves_mama.gd), with two differences:
# her neutral X sits her down leaning back with her legs spread and fires the baby out between them like a cannonball
# (baby.gd stage 9), with a wet gush of discharge; the baby then explodes on the first solid or fighter it hits
# (attacks/cannon/baby_blast.tres).
const M = preload("res://scripts/fight/moves_mama.gd")
const A = preload("res://scripts/fight/anim.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
const STATS = M.STATS
const STATS_BORN = M.STATS_BORN
const ALT_BORN = M.ALT_BORN

static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

static func clips() -> Dictionary:
	var o: Dictionary = M.clips()
	var S := Jm.stance()
	var n: Dictionary = o.neutral.duplicate()
	n["baby"] = 24
	n["sfx"] = [[8, "birth_push"], [16, "birth_push"], [22, "birth_push"], [24, "birth_pop"]]
	# sits down, leans back on her hands, spreads her legs wide and fires it out from between them
	n["clip"] = A.clip(S, [
		[0, {}],
		[3, {"p": V(0, -.28, .02), "pr": V(-14, -4, 0), "sp": V(-6, 0, 0), "ch": V(4, 0, 0), "hd": V(8, -8, 0), "hk": .5, "lh": V(.28, -.46, -.16), "rh": V(.28, -.46, -.16), "el": .8, "er": .8, "tl": -.2, "tr": -.2, "gl": .2, "gr": .2, "lf": V(.22, .04, .28), "rf": V(.22, .04, .24), "al": 6, "ar": 6, "yl": 32, "yr": 44, "sy": .96}, "o"],
		[7, {"p": V(0, -.66, -.08), "pr": V(-38, -4, 0), "sp": V(-12, 0, 0), "ch": V(8, 0, 0), "hd": V(22, -4, 0), "hk": .7, "lh": V(.34, -.86, -.40), "rh": V(.34, -.86, -.40), "el": 1.0, "er": 1.0, "tl": -.4, "tr": -.4, "gl": .15, "gr": .15, "lf": V(.38, .08, .42), "rf": V(.38, .08, .38), "al": 8, "ar": 8, "yl": 54, "yr": 60, "sy": .94}, "b"],
		[9, {"p": V(0, -.69, -.08), "pr": V(-42, -4, 0), "sy": .93}, "o"],
		[14, {"p": V(0, -.66, -.07), "pr": V(-46, -2, 0), "sp": V(-8, 0, 0), "ch": V(12, 0, 0), "hd": V(28, -4, 0), "hk": .6, "lf": V(.44, .12, .46), "rf": V(.44, .12, .42), "yl": 66, "yr": 68, "sy": .91}, "i"],
		[18, {"p": V(0, -.65, -.05), "pr": V(-42, -2, 0), "sp": V(-6, 0, 0), "ch": V(8, 0, 0), "hd": V(22, -4, 0), "hk": .75, "lf": V(.42, .08, .43), "rf": V(.42, .08, .39), "yl": 60, "yr": 64, "sy": .94}, "o"],
		[22, {"p": V(0, -.67, -.02), "pr": V(-50, -2, 0), "sp": V(-6, 0, 0), "ch": V(14, 0, 0), "hd": V(32, -4, 0), "hk": .5, "lf": V(.48, .16, .48), "rf": V(.48, .16, .44), "yl": 70, "yr": 72, "sy": .90}, "i"],
		[24, {"p": V(0, -.60, .03), "pr": V(-56, -2, 0), "sp": V(-12, 0, 0), "ch": V(4, 0, 0), "hd": V(26, 0, 0), "hk": .5, "lh": V(.38, -.78, -.50), "rh": V(.38, -.78, -.50), "lf": V(.54, .14, .50), "rf": V(.54, .14, .46), "yl": 76, "yr": 78, "sy": .89}, "x"],
		[27, {"p": V(0, -.65, -.01), "pr": V(-46, -2, 0), "sp": V(-8, 0, 0), "ch": V(0, 0, 0), "hd": V(14, -4, 0), "hk": .7, "lf": V(.46, .08, .46), "rf": V(.46, .08, .42), "yl": 66, "yr": 68, "sy": .94}, "o"],
		[33, {"p": V(0, -.66, -.06), "pr": V(-34, -4, 0), "sp": V(-6, 0, 0), "ch": V(-4, 0, 0), "hd": V(8, -8, 0), "hk": .85, "lh": V(.34, -.82, -.36), "rh": V(.34, -.82, -.36), "el": .95, "er": .95, "lf": V(.38, .06, .40), "rf": V(.38, .06, .36), "yl": 54, "yr": 58, "sy": .96}, "s"],
		[41, {"p": V(0, -.28, 0), "pr": V(-16, -10, 0), "sp": V(-4, -2, 0), "ch": V(0, 0, 0), "hd": V(6, -10, 0), "hk": .8, "lh": V(.12, -.32, .00), "rh": V(.08, -.32, .00), "el": .6, "er": .65, "tl": .1, "tr": .1, "gl": .5, "gr": .5, "lf": V(.18, .02, .26), "rf": V(.18, .02, -.18), "al": 0, "ar": 4, "yl": 30, "yr": 42, "sy": 1.0}, "o"],
		[44, {"p": V(0, -.09, 0), "pr": V(2, -30, 0), "sp": V(4, -6, 0), "ch": V(8, -4, 0), "hd": V(6, -14, 0), "hk": 1.0, "lh": V(-.02, .02, .58), "rh": V(-.08, -.02, .46), "el": .45, "er": .5, "tl": .1, "tr": .1, "gl": .85, "gr": .85, "lf": V(.08, 0, .22), "rf": V(.10, 0, -.22), "al": 0, "ar": 4, "yl": 10, "yr": 40, "sy": 1.0}, "s"],
		[52, {}]], false, 1.5)
	o.neutral = n
	return o
