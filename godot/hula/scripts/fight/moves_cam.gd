extends RefCounted
# Cam (Camden + his cat): 5'7" (1.70 m) balanced-weight brawler (weight 100, power 1.0), the middle of the cast.
#   Neutral B: Hairball Hack - he points them out and the cat coughs up a furball across the stage
#   Side B: Alley Rush - a fast dashing clothesline (ground or air)
#   Up B: Cat Hop - spring-legs rising kick for recovery, helpless after
#   Down B: Kitty Quake - hop and two-fisted ground slam that shakes the floor
# Normals, smashes, aerials and grabs use the shared human pose set (moves_hero.gd's clips, Cam's own frame data and attacks/cam/*.tres).
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Hero = preload("res://scripts/fight/moves_hero.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

# balanced all-rounder: middle weight (100), quick on his feet, average jump/fall, neutral power
const STATS := {"weight": 100.0, "walk": 2.7, "run": 12.4, "dash": 13.6, "air": 7.3, "air_acc": 45.0, "fric": 47.0, "grav": 44.5,
	"jump": 18.5, "hop": 12.6, "djump": 17.8, "fall": 13.6, "ffall": 21.2, "stride": 2.4, "power": 1.0, "squat": 3.0, "getup": 25.0,
	"voice": 1.0, "h": 1.70, "w": 0.33}

static func clips() -> Dictionary:
	var o: Dictionary = Hero.clips()
	for k in ["puke", "glob", "puddle"]: o.erase(k)
	var S := Hero.stance()
	Hero.grabs(S, o, 0.0)      # no sombrero brim: he holds them in close

	# ---- Neutral B: Hairball Hack (the cat spits a furball; he points the way)
	o.neutral = {"any": true, "land": 8, "proj": [12, "cam_hairball"], "sfx": [[3, "click"], [11, "whoosh_m"]],
		"clip": A.clip(S, [
			[0, {}],
			[4, {"p": V(0, -.16, -.02), "pr": V(10, -18, 0), "sp": V(10, -4, 0), "ch": V(4, -6, 0), "hd": V(6, -10, 0), "lh": V(.06, .04, .52), "rh": V(.06, .02, .46), "el": .5, "er": .55, "lf": V(.09, 0, .20), "rf": V(.10, .02, -.22)}, "o"],
			[10, {"p": V(0, -.08, .06), "pr": V(6, 16, 0), "sp": V(4, 8, 0), "ch": V(2, 10, 0), "hd": V(-2, -14, 0), "rh": V(-.05, .12, 1.0), "er": .8, "tr": 0, "gr": .1, "lh": V(-.10, .06, .34), "el": .7}, "x"],
			[16, {"rh": V(-.02, .16, 1.02), "ch": V(2, 14, 0)}],
			[22, {"p": V(0, -.10, .02), "pr": V(6, 4, 0), "rh": V(.0, .08, .62), "er": .5, "ch": V(4, 0, 0)}],
			[32, {}]], false, 2)}

	# ---- Side B: Alley Rush (low dashing clothesline)
	o.sspec = {"hb": [[5, 14]], "any": true, "land": 10, "sfx": [[3, "whoosh_m"], [6, "whoosh_h"]], "tr": [["RH", 5, 15], ["CH", 5, 15]],
		"vel": [[4, 13.0, null], [14, 3.0, null]],
		"clip": A.clip(S, [
			[0, {}],
			[4, {"p": V(0, -.20, -.04), "pr": V(24, -16, 0), "sp": V(16, 0, 0), "ch": V(6, -4, 0), "hd": V(-4, -10, 0), "lh": V(.18, -.25, .30), "rh": V(-.14, .04, .58), "el": .7, "er": .35, "lf": V(.06, .02, .28), "rf": V(.05, .04, -.38), "ar": 40, "al": -12}, "o"],
			[8, {"p": V(0, -.10, .12), "pr": V(28, 6, 0), "sp": V(12, 6, 0), "ch": V(4, 10, 0), "hd": V(2, -18, 0), "rh": V(-.04, .18, 1.0), "er": 0.75, "tr": .4, "lh": V(.22, -.18, -.30), "el": .8, "lf": V(-.02, .04, .36), "rf": V(-.02, .10, -.42), "al": 46, "ar": 8}, "x"],
			[14, {"p": V(0, -.14, .10), "pr": V(22, 10, 0), "rh": V(.04, .16, .96)}],
			[22, {"p": V(0, -.10, 0), "pr": V(8, -8, 0), "sp": V(6, 0, 0), "rh": V(-.10, .04, .5), "er": .5, "lh": V(.1, 0, .3), "el": .6, "lf": V(.06, 0, .20), "rf": V(.08, .02, -.22), "al": 0, "ar": 16}],
			[32, {}]], false, 2)}

	# ---- Up B: Cat Hop (spring up with a rising kick; helpless after)
	o.rise = {"hb": [[5, 12]], "air": true, "helpless": true, "inv": [1, 5], "land": 18, "end": 30, "sfx": [[2, "whoosh_m"], [4, "whoosh_h"]],
		"tr": [["RF", 4, 14], ["LH", 4, 12]], "vel": [[4, null, 23.0]],
		"clip": A.clip(S, [
			[0, {}],
			[3, {"p": V(0, -.24, 0), "pr": V(20, -10, 0), "sp": V(16, 0, 0), "hd": V(-4, -10, 0), "lh": V(.12, -.35, -.30), "rh": V(.12, -.35, -.30), "el": .6, "er": .6, "lf": V(.08, 0, .16), "rf": V(.10, .02, -.16), "sy": .93}, "o"],
			[7, {"p": V(0, .05, .02), "pr": V(-8, -12, 0), "sp": V(-10, 0, 0), "ch": V(-4, 0, 0), "hd": V(-10, -8, 0), "lh": V(.05, .32, .40), "rh": V(-.06, .26, .30), "el": 1.1, "er": 1.1, "lf": V(0, .20, -.10), "rf": V(.04, .42, .20), "sy": 1.05}, "x"],
			[14, {"p": V(0, .05, .02), "pr": V(-14, 8, 0), "sp": V(-6, 0, 0), "rf": V(.04, .62, .28), "lf": V(0, .25, -.18), "lh": V(.18, .10, .32), "rh": V(-.18, .12, .30)}],
			[22, {"pr": V(-4, 0, 0), "rf": V(.04, .38, .12), "lf": V(0, .18, -.10)}],
			[30, {}]], false, 2)}

	# ---- Down B: Kitty Quake (hop, two-fisted ground slam + quake)
	o.dspec = {"hb": [[10, 16]], "any": true, "land": 14, "quake_land": true, "sfx": [[2, "whoosh_m"], [6, "whoosh_h"], [12, "thud"]],
		"tr": [["PE", 9, 18], ["LH", 9, 16], ["RH", 9, 16]], "vel": [[2, 0.0, 7.5], [9, 0.0, -17.0]],
		"clip": A.clip(S, [
			[0, {}],
			[4, {"p": V(0, -.30, -.02), "pr": V(18, -14, 0), "sp": V(16, 0, 0), "hd": V(-4, -8, 0), "lh": V(.10, -.30, -.32), "rh": V(.10, -.30, -.32), "el": .7, "er": .7, "lf": V(.10, 0, .20), "rf": V(.10, .02, -.20), "sy": .90}, "o"],
			[8, {"p": V(0, .06, .02), "pr": V(-6, -10, 0), "sp": V(-4, 0, 0), "hd": V(-12, -8, 0), "lh": V(-.04, .46, .30), "rh": V(-.04, .46, .30), "el": 1.1, "er": 1.1, "lf": V(0, .40, .10), "rf": V(0, .38, -.12), "sy": 1.05}, "x"],
			[12, {"p": V(0, -.32, 0), "pr": V(26, -8, 0), "sp": V(20, 0, 0), "ch": V(10, 0, 0), "hd": V(16, 0, 0), "lh": V(.02, -.42, .52), "rh": V(.02, -.42, .52), "el": .1, "er": .1, "lf": V(.12, 0, .22), "rf": V(.12, .02, -.22), "sy": .88}, "x"],
			[20, {"p": V(0, -.24, 0), "pr": V(16, -10, 0), "sp": V(14, 0, 0), "hd": V(4, -8, 0), "lh": V(.08, -.20, .42), "rh": V(.08, -.20, .42)}],
			[32, {}]], false, 2)}

	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("cam", m)
	return o
