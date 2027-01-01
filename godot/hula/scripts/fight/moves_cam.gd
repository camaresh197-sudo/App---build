extends RefCounted
# Cam (Camden + his cat): 5'7" (1.70 m) balanced-weight brawler (weight 100, power 1.0), the middle of the cast.
#   Neutral B: Hairball Hack - he points them out and the cat coughs up a furball across the stage
#   Side B: Alley Rush - a fast dashing clothesline (ground or air)
#   Up B: Cat Hop - spring-legs rising kick for recovery, helpless after
#   Down B: Kitty Quake - hop and two-fisted ground slam that shakes the floor
# The rest of his moveset is his own poses, inspired by the reference clips he was built from:
#   the strutting referee (walk, dash, taunts, win), the skipping kid (run, double jump, skipping kicks)
#   and the big open-hand brawler (jab1-3 open palms, "Over the Top" overhead fsmash, air slap).
#   Everything in moves_cam.gd is keyed on Cam's own showman stance (stance() below); only the shared
#   tumble/ledge/roll clips and the grab helper come from moves_hero.gd.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Hero = preload("res://scripts/fight/moves_hero.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

# balanced all-rounder: middle weight (100), quick on his feet, average jump/fall, neutral power
const STATS := {"weight": 100.0, "walk": 2.7, "run": 11.8, "dash": 13.6, "air": 7.9, "air_acc": 45.0, "fric": 47.0, "grav": 44.5,
	"jump": 18.5, "hop": 12.6, "djump": 17.8, "fall": 13.6, "ffall": 21.2, "stride": 2.143, "run_at": 3.334, "power": 0.94, "squat": 3.0, "getup": 25.0,
	"voice": 1.0, "h": 1.70, "w": 0.33}
# walk/run timings: the baked referee walk covers 1.5 m in 0.70 s (42 frames), the skipping run 2.667 m in 0.80 s (48 frames);
# rig_cam.gd poses him from art/cam_walk.res / cam_run.res; these clips only carry the frame counters and the speeds they are keyed at
const WALK_FRAMES := 42
const RUN_FRAMES := 48

# Cam's showman brawler stance: chest out, hip cocked, left hand resting on his hip, right palm open and beckoning.
# Open hands (gl/gr 0) throughout: he slaps and shoves, he does not punch like the vaquero.
static func stance() -> PackedFloat32Array:
	return A.put(A.blank(), {"p": V(0, -.05, 0), "pr": V(4, -24, 3), "sp": V(-2, 6, -2), "ch": V(-4, 8, 0), "hd": V(-4, -10, 0),
		"lh": V(.28, -.44, .08), "el": 1.05, "tl": -1, "gl": .25,
		"rh": V(-.06, .14, .56), "er": .42, "tr": -1, "gr": 0.0,
		"lf": V(.06, 0, .22), "rf": V(.09, .02, -.24), "al": 0, "ar": 8, "yl": 8, "yr": 30})

static func clips() -> Dictionary:
	var o: Dictionary = Hero.clips()      # shared body clips: hurt, tumble, dodge, rolls, ledge, tech, getup, stun
	var S := stance()
	for k in ["puke", "glob", "puddle"]: o.erase(k)

	# ---- his own idle, footing and attitude (all keyed on Cam's stance)
	o.idle = A.clip(S, [[0, {}],
		[16, {"p": V(.012, -.068, .006), "pr": V(4, -28, 5), "sp": V(-3, 6, -3), "ch": V(-5, 9, 1), "hd": V(-2, -6, 3), "rh": V(-.03, .11, .59), "lh": V(.30, -.42, .08)}],
		[32, {"p": V(-.008, -.042, 0), "pr": V(4, -22, 1), "sp": V(-1, 6, 0), "ch": V(-3, 8, 0), "hd": V(-5, -12, 0), "rh": V(-.09, .17, .53), "lh": V(.27, -.46, .08)}],
		[48, {"p": V(.01, -.064, .006), "pr": V(4, -27, 4), "sp": V(-2, 6, -2), "ch": V(-5, 9, 1), "hd": V(-3, -7, 2), "rh": V(-.04, .12, .58), "lh": V(.29, -.43, .08)}],
		[64, {}]], true, 7)
	o.face = A.clip(S, [[0, {}],
		[25, {"rh": V(.10, .22, .50), "er": .8, "tr": -1, "hd": V(-4, 6, 4), "pr": V(4, -20, 4)}],
		[50, {"rh": V(-.10, .20, .52), "hd": V(-4, -14, -2), "pr": V(4, -26, 2)}],
		[75, {"rh": V(.10, .22, .50), "hd": V(-4, 6, 4), "pr": V(4, -20, 4)}],
		[100, {}]], true, 7)
	o.taunt = A.clip(S, [[0, {}],
		[8, {"rh": V(.10, .20, .50), "er": .85, "tr": -1, "pr": V(4, -18, 5), "ch": V(-4, 14, 0), "hd": V(-4, 8, 5)}],
		[14, {"rh": V(-.12, .06, .44), "er": .55, "pr": V(4, -26, 2)}],
		[20, {"rh": V(.10, .20, .50), "er": .85, "pr": V(4, -18, 5)}],
		[26, {"rh": V(-.12, .06, .44), "er": .55, "pr": V(4, -26, 2)}],
		[38, {}]], false, 4)
	o.win = A.clip(S, [[0, {}],
		[10, {"p": V(0, -.24, 0), "pr": V(14, -14, 0), "sp": V(10, 6, 0), "ch": V(4, 4, 0), "hd": V(8, -8, 0), "rh": V(.30, -.30, .30), "er": .9, "lh": V(.40, -.20, .10), "el": 1.1}, "o"],
		[18, {"p": V(0, .02, 0), "pr": V(-8, -30, 4), "sp": V(-12, 0, 0), "ch": V(-8, 8, 0), "hd": V(-18, -12, 0), "rh": V(.55, .50, .20), "er": 1.3, "lh": V(.60, .30, .05), "el": 1.3, "sy": 1.08}, "b"],
		[34, {"p": V(0, -.02, 0), "pr": V(0, -30, 8), "sp": V(-4, -8, 6), "hd": V(-10, 0, 8), "rh": V(.62, .40, .10), "lh": V(.38, -.42, .05), "el": 1.05, "er": 1.1, "sy": 1.0}],
		[48, {"pr": V(0, -30, -6), "sp": V(-4, 8, -6), "rh": V(.40, .56, .18), "lh": V(.62, .40, .08)}],
		[62, {}]], false, 4)
	o.lose = A.clip(S, [[0, {"p": V(0, -.42, -.02), "pr": V(18, -18, 0), "sp": V(30, 0, 0), "ch": V(14, 0, 0), "hd": V(40, -8, 0), "hk": .6, "lh": V(.12, -.78, .30), "rh": V(.12, -.80, .28), "el": .4, "er": .4, "gl": .2, "gr": .2, "lf": V(.06, 0, .26), "rf": V(.08, .02, -.38), "ar": 70}],
		[40, {"p": V(0, -.45, -.02), "sp": V(33, 0, 0), "hd": V(44, -8, 0)}],
		[80, {"p": V(0, -.42, -.02), "sp": V(30, 0, 0), "hd": V(40, -8, 0)}]], true, 4)
	o.walk = A.clip(S, [[0, {}], [WALK_FRAMES, {}]], true, 4)
	o.walk["stride"] = 1.5 / (WALK_FRAMES / 60.0)      # m/s the baked walk is keyed at (foot speed matches the ground at any stick)
	o.run = A.clip(S, [[0, {}], [RUN_FRAMES, {}]], true, 4)      # ST.run_at = 2.667 / (48/60) m/s: the run clip's own ground speed
	o.dash = A.clip(S, [[0, {"p": V(0, -.16, -.06), "pr": V(26, -8, 0), "sp": V(12, 0, 0), "lh": V(.16, -.44, -.50), "rh": V(.16, -.44, -.50), "el": .9, "er": .9, "lf": V(-.02, .06, .34), "rf": V(0, .05, -.46), "ar": 50, "al": -10}],
		[5, {"p": V(0, -.10, .08), "pr": V(24, 8, 0), "lf": V(-.04, .02, .20), "rf": V(-.04, .36, -.2), "rh": V(-.05, -.15, .62), "lh": V(.22, -.30, -.30)}],
		[11, {"p": V(0, -.05, 0), "pr": V(4, -24, 3), "sp": V(-2, 6, -2), "ch": V(-4, 8, 0), "lf": V(.06, 0, .22), "rf": V(.09, .02, -.24), "ar": 8, "al": 0, "lh": V(.28, -.44, .08), "rh": V(-.06, .14, .56), "el": 1.05, "er": .42}]], false, 2)
	o.skid = A.clip(S, [[0, {}], [4, {"p": V(0, -.18, -.12), "pr": V(-12, -24, 0), "sp": V(4, -4, 0), "hd": V(4, -12, 0), "lh": V(.55, -.05, .15), "rh": V(.60, -.10, -.20), "el": 1.0, "er": 1.0, "lf": V(0, 0, .48), "rf": V(.05, 0, -.02), "al": -22, "ar": 20}, "o"], [12, {"p": V(0, -.15, -.06)}]], false, 2)
	o.crouch = A.clip(S, [[0, {}], [5, {"p": V(0, -.38, -.02), "pr": V(20, -26, 0), "sp": V(16, -4, 0), "hd": V(-4, -12, 0), "lh": V(.16, -.34, .24), "rh": V(-.02, -.02, .50), "el": 1.0, "er": .5, "lf": V(.12, 0, .22), "rf": V(.12, .06, -.22), "ar": 40}, "o"], [26, {"p": V(0, -.40, -.02), "sp": V(18, -4, 0)}], [48, {"p": V(0, -.38, -.02), "sp": V(16, -4, 0)}]], false, 3)
	o.squat = A.clip(S, [[0, {}], [3, {"p": V(0, -.32, -.03), "pr": V(24, -16, 0), "sp": V(16, 0, 0), "hd": V(-12, -8, 0), "lh": V(.32, -.26, -.26), "rh": V(.34, -.24, -.28), "el": 1.0, "er": 1.0, "gl": 0.0, "gr": 0.0, "sy": .93}, "o"]], false, 1.5)
	o.jump = A.clip(S, [[0, {"p": V(0, .02, .02), "pr": V(4, -14, 0), "sp": V(-4, 0, 0), "ch": V(-4, 0, 0), "hd": V(-12, -10, 0), "lh": V(.46, .36, .20), "rh": V(.40, .40, .18), "el": 1.0, "er": 1.0, "lf": V(0, .34, .20), "rf": V(0, -.04, -.10), "al": 30, "ar": 62, "sy": 1.08}],
		[9, {"p": V(0, .03, 0), "pr": V(8, -16, 0), "lh": V(.56, .26, .14), "rh": V(.54, .24, .12), "lf": V(.02, .40, .24), "rf": V(.02, .16, -.16), "ar": 50, "sy": 1.0}],
		[22, {"pr": V(6, -20, 0), "lh": V(.60, .16, .10), "rh": V(.60, .14, .06), "lf": V(.03, .30, .16), "rf": V(.05, .22, -.14)}]], false, 2)
	o.djump = A.clip(S, [[0, {"p": V(0, .0, 0), "pr": V(8, -10, 0), "sp": V(4, 0, 0), "hd": V(-6, -6, 0), "lh": V(.50, .30, .10), "rh": V(.42, .34, .12), "lf": V(0, .52, .16), "rf": V(0, .30, .04), "al": 30, "ar": 20, "fl": V(0, 0, 0)}],
		[5, {"lf": V(0, .34, .06), "rf": V(0, .56, .20), "fl": V(0, 90, 0), "lh": V(.56, .26, .08), "rh": V(.56, .26, .08)}, "o"],
		[17, {"fl": V(0, 360, 0)}, "l"],
		[21, {"fl": V(0, 360, 0), "pr": V(6, -20, 0), "sp": V(6, 0, 0), "hd": V(8, -12, 0), "lh": V(.62, .26, .18), "rh": V(.62, .20, 0), "lf": V(.03, .28, .16), "rf": V(.05, .18, -.14), "al": 26, "ar": 42, "sy": 1.0}, "o"]], false, 2)
	o.fall = A.clip(S, [[0, {"p": V(0, .02, 0), "pr": V(6, -20, 0), "sp": V(4, 0, 0), "hd": V(10, -12, 0), "lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "el": 1.0, "er": 1.0, "gl": 0.0, "gr": 0.0, "lf": V(.04, .20, .18), "rf": V(.05, .12, -.18), "al": 26, "ar": 42, "yl": 6, "yr": 20}],
		[8, {"lh": V(.64, .38, .14), "rh": V(.62, .34, -.06), "lf": V(.04, .22, .16)}],
		[16, {"lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "lf": V(.04, .20, .18)}]], true, 8)
	o.land = A.clip(S, [[0, {"p": V(0, -.20, 0), "pr": V(18, -24, 0), "sp": V(14, 0, 0), "lh": V(.50, -.10, .10), "rh": V(.46, -.14, .14), "el": 1.0, "er": 1.0, "lf": V(.10, 0, .20), "rf": V(.12, .02, -.2), "ar": 20, "sy": .92}], [3, {"p": V(0, -.28, 0), "sy": .96}, "o"], [9, {"sy": 1.0, "p": V(0, -.12, 0)}]], false, 1.5)
	o.guard = A.clip(S, [[0, {"p": V(0, -.16, -.04), "pr": V(12, -34, 0), "sp": V(14, -4, 0), "ch": V(8, 0, 0), "hd": V(12, -8, 0), "lh": V(-.20, .26, .44), "rh": V(-.26, .24, .42), "el": .3, "er": .3, "tl": 0, "tr": 0, "gl": 0.0, "gr": 0.0, "lf": V(.08, 0, .26), "rf": V(.10, .02, -.28)}], [20, {"p": V(0, -.17, -.04)}], [40, {"p": V(0, -.16, -.04)}]], true, 2)
	o.charge = A.clip(S, [[0, {"p": V(0, -.22, 0), "pr": V(8, -24, 0), "sp": V(10, 0, 0), "ch": V(4, 0, 0), "hd": V(4, -10, 0), "lh": V(.20, -.34, .26), "rh": V(.12, -.30, .34), "el": .7, "er": .7, "gl": .4, "gr": .4, "lf": V(.18, 0, .10), "rf": V(.20, 0, -.12), "yl": 20, "yr": 36, "ar": 0}],
		[3, {"p": V(.01, -.225, 0), "lh": V(.21, -.32, .26), "rh": V(.11, -.31, .34)}, "l"],
		[6, {"p": V(-.01, -.22, 0), "lh": V(.19, -.35, .27), "rh": V(.13, -.29, .34)}, "l"],
		[9, {"p": V(0, -.22, 0), "lh": V(.20, -.34, .26), "rh": V(.12, -.30, .34)}, "l"]], true, 6)
	o.power = A.clip(S, [[0, {"p": V(0, -.18, 0), "pr": V(10, -20, 0), "sp": V(8, 0, 0), "ch": V(4, 0, 0), "hd": V(2, -10, 0), "lh": V(.26, -.42, .10), "rh": V(-.10, .06, .58), "el": 1.05, "er": .35, "gl": .2, "gr": 0.0, "lf": V(.12, 0, .12), "rf": V(.14, .02, -.14), "ar": 0}], [14, {"p": V(0, -.20, 0)}], [20, {"p": V(0, -.18, 0)}], [26, {}]], false, 2)

	# ---- ground normals: open-hand slaps and skipping kicks (hit bones match attacks/cam/*.tres)
	# jab1: left open-palm poke ("talk to the hand" jab)
	o.jab1 = {"hb": [[4, 7]], "sfx": [[2, "whoosh_s"]], "tr": [["LH", 2, 8]], "vel": [[2, 2.6, null]],
		"clip": A.clip(S, [[0, {}], [2, {"pr": V(8, -40, 0), "sp": V(4, -10, 0), "lh": V(.16, -.06, .22), "rh": V(.05, .10, .42), "gr": 0.0, "lf": V(.05, 0, .24)}, "o"],
			[4, {"p": V(0, -.075, .12), "pr": V(10, -56, 0), "sp": V(6, -12, 0), "ch": V(4, -16, 0), "hd": V(0, 8, 0), "lh": V(-.10, .12, 1.0), "el": .42, "tl": 0, "gl": 0.0, "rh": V(.24, -.26, .10), "er": .9, "lf": V(.05, 0, .36)}, "x"],
			[8, {"lh": V(-.09, .11, .94), "gl": 0.0}], [17, {}]], false, 1)}
	# jab2: right open-hand backhand slap across the face
	o.jab2 = {"hb": [[4, 7]], "sfx": [[2, "whoosh_s"]], "tr": [["RH", 2, 8]], "vel": [[2, 2.6, null]],
		"clip": A.clip(S, [[0, {"p": V(0, -.075, .06), "pr": V(10, -36, 0)}], [2, {"pr": V(8, -14, 0), "sp": V(2, -8, 0), "rh": V(.30, .22, -.22), "er": 1.05, "tr": 0, "gr": 0.0, "lh": V(.18, -.05, .30)}, "o"],
			[4, {"p": V(0, -.085, .15), "pr": V(12, 28, 0), "sp": V(8, 12, 0), "ch": V(6, 16, 0), "hd": V(-2, -10, 0), "rh": V(-.14, .12, 1.0), "er": .5, "tr": -.2, "gr": 0.0, "lh": V(.24, -.30, .06), "el": .95, "lf": V(.05, 0, .34), "rf": V(.05, .04, -.20), "ar": 46, "yr": 20}, "x"],
			[8, {"rh": V(-.12, .11, .95)}], [19, {}]], false, 1)}
	# jab3: skipping-kid snap kick (high front kick, open arms for balance)
	o.jab3 = {"hb": [[8, 12]], "end": 23, "sfx": [[5, "whoosh_m"]], "tr": [["RF", 5, 13]], "vel": [[4, 4.0, null]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.06, .02), "pr": V(6, 16, 0), "sp": V(2, 4, 0), "rf": V(.06, .46, .10), "ar": 30, "yr": 0, "lh": V(.30, .10, .20), "rh": V(.25, -.10, .15), "el": .7, "er": .8, "gl": 0.0, "gr": 0.0}, "o"],
			[8, {"p": V(0, -.02, .10), "pr": V(-24, 30, 0), "sp": V(-10, 0, 0), "ch": V(-4, 0, 0), "hd": V(4, -8, 0), "rf": V(-.06, .92, .84), "ar": -52, "lf": V(.02, .03, .14), "al": 16, "lh": V(.52, .22, -.10), "rh": V(.40, .10, -.28), "el": 1.0, "er": 1.0, "gl": 0.0, "gr": 0.0, "sy": 1.04, "hk": 1.0}, "x"],
			[12, {"rf": V(-.06, .90, .82)}],
			[17, {"p": V(0, -.08, .04), "pr": V(4, 0, 0), "rf": V(-.02, .30, .18), "ar": 10, "sy": 1.0}],
			[24, {}]], false, 1)}
	# ftilt: showman heel kick (little skip, then a level boot to the chest, arms flung behind)
	o.ftilt = {"hb": [[8, 12]], "sfx": [[5, "whoosh_m"]], "tr": [["RF", 5, 13]], "vel": [[4, 3.4, null]],
		"clip": A.clip(S, [[0, {}], [5, {"p": V(0, -.06, .02), "pr": V(6, 30, 8), "sp": V(4, 0, 6), "rf": V(.14, .54, -.08), "ar": 60, "yr": 30, "lh": V(.36, .14, -.18), "rh": V(.24, -.05, .26), "el": .9, "er": .8, "gl": 0.0, "gr": 0.0}, "o"],
			[8, {"p": V(0, -.02, .10), "pr": V(-22, 52, 16), "sp": V(-10, 0, 8), "ch": V(-2, -6, 0), "hd": V(4, -8, 0), "rf": V(-.06, .80, .94), "ar": 62, "yr": 0, "lh": V(.56, .10, -.30), "rh": V(.38, -.20, -.40), "lf": V(.02, .02, .10), "yl": 50, "hk": 1.0, "sy": 1.03}, "x"],
			[13, {"rf": V(-.14, .76, .88), "pr": V(-20, 62, 16)}],
			[21, {"p": V(0, -.10, .02), "pr": V(6, 14, 0), "rf": V(.06, .26, .16), "ar": 20, "yl": 20, "sy": 1.0}],
			[31, {}]], false, 1)}
	# utilt: palm-up showman uppercut (coil down, then flick him skyward with the right palm)
	o.utilt = {"hb": [[4, 10]], "sfx": [[3, "whoosh_m"]], "tr": [["RH", 3, 10]],
		"clip": A.clip(S, [[0, {}], [3, {"p": V(0, -.26, .02), "pr": V(16, -40, 0), "sp": V(16, -10, 0), "ch": V(4, 0, 0), "hd": V(10, -12, 0), "rh": V(.10, -.66, .12), "er": .25, "tr": -1, "gr": 0.0, "lh": V(.26, -.30, .14), "el": 1.0, "lf": V(.06, 0, .20)}, "o"],
			[5, {"p": V(0, .03, .08), "pr": V(-8, 22, 0), "sp": V(-12, 12, 0), "ch": V(-8, 8, 0), "hd": V(-26, -6, 0), "rh": V(-.10, .92, .34), "er": .32, "tr": -1, "gr": 0.0, "lh": V(.36, -.20, .10), "lf": V(.05, 0, .20), "rf": V(.04, .10, -.10), "ar": 50, "sy": 1.06}, "x"],
			[10, {"rh": V(-.18, .90, .14), "sy": 1.0}], [22, {}]], false, 1)}
	# dtilt: toe-tap sweep (crouched, right boot brushes the floor along the stage)
	o.dtilt = {"hb": [[6, 10]], "sfx": [[4, "whoosh_m"]], "tr": [["RF", 4, 11]],
		"clip": A.clip(S, [[0, {"p": V(0, -.40, 0)}], [4, {"p": V(0, -.44, -.04), "pr": V(6, -18, 0), "sp": V(18, 0, 0), "hd": V(-4, -10, 0), "lh": V(.36, -.10, -.16), "el": .9, "rh": V(.34, -.20, .18), "er": .8, "gl": 0.0, "gr": 0.0, "rf": V(.10, .10, -.10), "lf": V(.10, 0, .16), "al": 0, "ar": 20}, "o"],
			[7, {"p": V(0, -.46, -.06), "pr": V(-16, 36, 0), "sp": V(16, 8, 0), "rf": V(-.04, .05, .94), "ar": -22, "yr": -6, "lf": V(.12, .04, .02), "al": 34, "lh": V(.46, .10, -.28), "rh": V(.40, -.16, .20)}, "x"],
			[11, {"rf": V(-.10, .04, .90)}],
			[19, {"p": V(0, -.40, 0), "pr": V(16, -20, 0), "rf": V(.10, .04, -.16), "ar": 30, "lh": V(.30, -.35, .10), "rh": V(0, .10, .5), "er": .6, "el": .9}],
			[27, {"p": V(0, -.05, 0), "pr": V(4, -24, 3), "sp": V(-2, 6, -2), "ch": V(-4, 8, 0), "lh": V(.28, -.44, .08), "el": 1.05, "rh": V(-.06, .14, .56), "er": .42, "gl": .25, "lf": V(.06, 0, .22), "rf": V(.09, .02, -.24), "al": 0, "ar": 8, "yr": 30, "yl": 8}]], false, 1)}
	# dashatk: skip-knee strut (knee pops up again and again as he skips forward, both arms flung back like a showman)
	o.dashatk = {"hb": [[7, 11], [11, 19]], "sfx": [[4, "whoosh_m"]], "tr": [["RK", 4, 18]], "vel": [[4, 11.5, null], [19, 5.0, null]],
		"clip": A.clip(S, [[0, {}], [5, {"p": V(0, -.08, 0), "pr": V(16, -10, 0), "sp": V(8, 0, 0), "rh": V(.34, .22, -.10), "er": .9, "lh": V(.34, .20, -.14), "el": .9, "gl": 0.0, "gr": 0.0, "rf": V(0, .3, -.2), "lf": V(.06, 0, .10)}, "o"],
			[8, {"p": V(0, .14, .10), "pr": V(-14, 26, 0), "sp": V(4, 8, 0), "ch": V(0, 8, 0), "hd": V(0, -8, 0), "rf": V(-.04, .62, .22), "ar": 60, "yr": 0, "lf": V(.03, .10, -.34), "al": 66, "lh": V(.50, .26, -.20), "rh": V(.30, .10, .22)}, "x"],
			[18, {"p": V(0, .10, .10)}],
			[25, {"p": V(0, -.24, .04), "pr": V(16, -10, 0), "rf": V(.06, 0, .30), "ar": -8, "lf": V(.06, .04, -.26), "al": 40, "lh": V(.30, -.20, .20), "rh": V(.10, .05, .5)}],
			[38, {}]], false, 1)}

	# ---- smashes: chargeable, hold on "hold" while the button is down; the stick sets how far he steps in
	# fsmash: "Over the Top" - he aims with his left hand and brings the right palm crashing down like a big showman slap.
	# Wind-up: right arm straight up overhead, back arched (the brawler reference); release: whole body comes over the top.
	o.fsmash = {"hb": [[17, 20], [20, 23]], "hold": 12, "smash": true, "iasa": 32, "sfx": [[13, "whoosh_h"]], "tr": [["RH", 13, 24]],
		"clip": A.clip(S, [[0, {}],
			[6, {"p": V(0, -.10, -.12), "pr": V(4, -22, -4), "sp": V(2, -8, 0), "ch": V(-2, -10, 0), "hd": V(0, -6, 0), "rh": V(.30, .70, -.30), "er": 1.25, "tr": 0, "gr": 0.0, "lh": V(-.02, .26, .78), "el": .35, "tl": 0, "gl": 0.0, "lf": V(.05, 0, .28), "rf": V(.08, .02, -.28), "ar": 0, "sy": 1.03}, "o"],
			[12, {"p": V(0, -.16, -.18), "pr": V(2, -30, -6), "sp": V(-6, -14, 0), "rh": V(.34, .86, -.36), "er": 1.35, "lh": V(-.04, .24, .82), "lf": V(.05, .02, .28)}],
			[15, {"p": V(0, -.14, .0), "pr": V(12, -12, 0), "sp": V(10, 0, 0), "ch": V(4, 0, 0), "rh": V(.10, .84, .06), "er": 1.2, "tr": .2, "lh": V(0, .10, .5)}, "i"],
			[17, {"p": V(0, -.20, .26), "pr": V(20, 46, 0), "sp": V(20, 22, 0), "ch": V(12, 26, 0), "hd": V(-4, -4, 0), "rh": V(-.10, .06, 1.0), "er": .85, "tr": 1.0, "gr": 0.0, "lh": V(.26, -.30, -.28), "el": .9, "lf": V(.05, 0, .50), "rf": V(.03, .10, -.30), "ar": 56, "yr": 10, "al": 0, "sy": 1.02}, "x"],
			[26, {"p": V(0, -.24, .26), "pr": V(24, 54, 0), "sp": V(22, 18, 0), "ch": V(10, 20, 0), "rh": V(-.30, -.10, .88), "er": .75, "tr": .9, "sy": 1.0}, "o"],
			[38, {"p": V(0, -.14, .08), "pr": V(12, 4, 0), "sp": V(8, 4, 0), "ch": V(2, 2, 0), "hd": V(-4, -8, 0), "rh": V(.10, -.20, .42), "er": .6, "tr": -.4, "lh": V(.22, -.36, .10), "el": 1.0, "gl": .2, "lf": V(.05, 0, .32), "rf": V(.08, .02, -.24), "ar": 24}],
			[52, {}]], false, 2)}
	# usmash: "Showstopper" - he bows low, then springs into a full backflip with both legs scissored wide (hits both feet)
	o.usmash = {"hb": [[13, 19], [13, 19]], "hold": 9, "smash": true, "iasa": 28, "sfx": [[10, "whoosh_h"]], "tr": [["RF", 10, 22], ["LF", 10, 22]], "hop": 1.0,
		"clip": A.clip(S, [[0, {}],
			[9, {"p": V(0, -.40, 0), "pr": V(22, -18, 0), "sp": V(24, 0, 0), "ch": V(8, 0, 0), "hd": V(-8, -8, 0), "lh": V(-.14, -.36, .34), "rh": V(-.14, -.36, .34), "el": .55, "er": .55, "gl": .3, "gr": .3, "lf": V(.08, 0, .16), "rf": V(.10, .02, -.18), "sy": .93}, "o"],
			[12, {"dy": .30, "p": V(0, .10, 0), "pr": V(-12, 0, 0), "sp": V(-14, 0, 0), "ch": V(-6, 0, 0), "hd": V(-28, -4, 0), "hk": .4, "lh": V(.72, .26, .0), "rh": V(.72, .26, .0), "el": 1.1, "er": 1.1, "gl": 0.0, "gr": 0.0, "tl": 0, "tr": 0, "lf": V(.02, .12, .26), "rf": V(.02, .12, -.04), "fl": V(-45, 0, 0), "sy": 1.09}, "x"],
			[18, {"dy": .52, "p": V(0, .06, 0), "pr": V(-8, 0, 0), "sp": V(-8, 0, 0), "fl": V(-195, 0, 0), "lf": V(.02, .16, .34), "rf": V(.02, .10, -.08), "al": 40, "ar": 50, "lh": V(.74, .20, 0), "rh": V(.74, .20, 0), "sy": 1.0}, "l"],
			[27, {"dy": .12, "fl": V(-360, 0, 0), "p": V(0, -.10, 0), "pr": V(8, -12, 0), "sp": V(10, 0, 0), "hk": 1.0, "hd": V(6, -8, 0), "lf": V(.06, .20, .2), "rf": V(.08, .16, .0), "lh": V(.50, .10, .2), "rh": V(.44, .06, .10), "el": .9, "er": .9}, "l"],
			[32, {"dy": 0.0, "p": V(0, -.38, 0), "pr": V(22, -20, 0), "sp": V(16, 0, 0), "lf": V(.10, 0, .2), "rf": V(.12, .02, -.2), "al": 0, "ar": 20, "lh": V(.36, -.34, .24), "rh": V(.30, -.36, .14), "el": 1.0, "er": 1.0, "sy": .96}, "o"],
			[50, {"fl": V(-360, 0, 0)}]], false, 2)}
	# dsmash: "Breakspin" - a breakdance floor-spin, arms flung out like a top, both boots sweeping low round him (720)
	o.dsmash = {"hb": [[12, 27], [12, 27]], "hold": 8, "smash": true, "iasa": 34, "sfx": [[9, "whoosh_h"], [17, "whoosh_m"]], "tr": [["RF", 9, 28], ["LF", 9, 28]],
		"clip": A.clip(S, [[0, {}],
			[8, {"p": V(0, -.38, 0), "pr": V(26, -36, 0), "sp": V(22, -10, 0), "hd": V(8, 0, 0), "lh": V(.14, -.56, .30), "rh": V(.40, .20, -.40), "el": 1.0, "er": 1.0, "gl": .2, "gr": .2, "lf": V(.10, 0, .18), "rf": V(.10, .02, -.2)}, "o"],
			[12, {"dy": .16, "p": V(0, -.20, 0), "pr": V(8, 0, 0), "sp": V(0, 0, 0), "ch": V(0, 0, 0), "hd": V(0, 0, 0), "hk": .1, "lh": V(.76, .18, -.10), "rh": V(.76, .18, .10), "el": 1.0, "er": 1.0, "gl": 0.0, "gr": 0.0, "tl": 0, "tr": 0, "lf": V(.64, .12, .06), "rf": V(.64, .12, -.06), "al": 20, "ar": 20, "yl": 30, "yr": 30, "fl": V(0, 80, 12), "sy": 1.04}, "x"],
			[28, {"fl": V(0, 650, 12)}, "l"],
			[36, {"dy": 0.0, "fl": V(0, 720, 0), "p": V(0, -.36, 0), "pr": V(24, -26, 0), "sp": V(16, 0, 0), "hk": 1.0, "lf": V(.12, 0, .2), "rf": V(.14, .02, -.2), "al": 0, "ar": 20, "yl": 8, "yr": 40, "lh": V(.34, -.34, .34), "rh": V(.30, -.36, .20), "el": 1.0, "er": 1.0}, "o"],
			[52, {"p": V(0, -.10, 0)}]], false, 2)}

	# ---- aerials (hit bones match attacks/cam/*.tres)
	# nair: "Twirl" - two full skipping twirls, arms spread, right boot out
	o.nair = {"hb": [[6, 11], [11, 25]], "land": 8, "air": true, "sfx": [[4, "whoosh_m"], [12, "whoosh_s"]], "tr": [["RF", 4, 25]],
		"clip": A.clip(S, [[0, {}],
			[4, {"p": V(0, 0, 0), "pr": V(4, -44, 0), "sp": V(8, -16, 0), "ch": V(2, -8, 0), "rf": V(0, .5, .1), "lf": V(0, .4, .05), "lh": V(.10, .10, .44), "rh": V(.10, .10, .40), "el": .8, "er": .8, "gl": 0.0, "gr": 0.0, "hk": .4, "fl": V(0, -50, 0)}, "o"],
			[7, {"pr": V(-6, 0, 10), "sp": V(0, 0, 6), "rf": V(.10, .76, .74), "ar": 60, "yr": 0, "lf": V(.04, .34, -.12), "al": 50, "lh": V(.72, .16, .06), "rh": V(.72, .16, -.06), "el": 1.05, "er": 1.05, "fl": V(0, 60, 0), "sy": 1.04}, "x"],
			[25, {"fl": V(0, 760, 0), "sy": 1.0}, "l"],
			[38, {"hk": 1.0, "pr": V(6, -22, 0), "sp": V(4, 0, 0), "ch": V(0, 0, 0), "rf": V(.05, .12, -.18), "lf": V(.04, .20, .18), "lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "el": 1.0, "er": 1.0, "fl": V(0, 720, 0), "al": 26, "ar": 42}, "o"]], false, 1)}
	# fair: "Flying Slap" - right arm straight up overhead in the air, then the palm comes over the top across his face
	o.fair = {"hb": [[11, 15], [15, 19]], "land": 14, "air": true, "sfx": [[8, "whoosh_h"]], "tr": [["RH", 8, 20]],
		"clip": A.clip(S, [[0, {}],
			[8, {"p": V(0, 0, -.04), "pr": V(-18, -36, 0), "sp": V(-22, -10, 0), "ch": V(-14, -8, 0), "hd": V(2, -8, 0), "rh": V(.26, .86, -.30), "er": 1.3, "tr": 0, "gr": 0.0, "lh": V(-.04, .55, .30), "el": .5, "gl": 0.0, "lf": V(.04, .24, -.10), "rf": V(.05, .30, -.34), "al": 50, "ar": 60, "sy": 1.03}, "o"],
			[12, {"p": V(0, 0, .06), "pr": V(26, 18, 0), "sp": V(24, 10, 0), "ch": V(14, 12, 0), "hd": V(-4, -8, 0), "rh": V(-.10, .34, .95), "er": .9, "tr": .6, "gr": 0.0, "lh": V(.30, -.20, -.28), "lf": V(.03, .34, .24), "rf": V(.04, .20, -.12)}, "x"],
			[17, {"rh": V(-.24, -.58, .80), "pr": V(36, 22, 0), "sp": V(26, 12, 0), "ch": V(14, 12, 0), "lf": V(.03, .44, .26), "rf": V(.04, .36, .02)}],
			[28, {}],
			[42, {"pr": V(6, -22, 0), "sp": V(4, 0, 0), "ch": V(0, 0, 0), "rh": V(.64, .24, -.04), "lh": V(.66, .30, .16), "lf": V(.04, .20, .18), "rf": V(.05, .12, -.18), "el": 1.0, "er": 1.0, "tr": 0, "tl": 0, "al": 26, "ar": 42}, "o"]], false, 1)}
	# bair: "Turning Heel" - he spins his back to them and whips the left boot up behind him, arms thrown forward
	o.bair = {"hb": [[8, 12], [12, 15]], "land": 10, "air": true, "back": true, "sfx": [[5, "whoosh_m"]], "tr": [["LF", 5, 16]],
		"clip": A.clip(S, [[0, {}],
			[5, {"pr": V(22, -56, 0), "sp": V(18, -12, 0), "hd": V(0, -70, 0), "lf": V(0, .46, .10), "rf": V(0, .30, .10), "lh": V(0, -.10, .5), "rh": V(.10, -.10, .4), "gl": 0.0, "gr": 0.0}, "o"],
			[8, {"p": V(0, 0, .06), "pr": V(54, -32, 0), "sp": V(-8, -10, 0), "hd": V(-10, -80, 0), "lf": V(-.02, .94, -.84), "al": 94, "yl": 0, "rf": V(.02, .42, .16), "ar": 40, "lh": V(.10, -.42, .72), "rh": V(.36, -.28, .50), "el": 1.0, "er": 1.0}, "x"],
			[15, {"lf": V(-.02, .90, -.82)}],
			[23, {"pr": V(14, -22, 0), "sp": V(4, 0, 0), "hd": V(6, -14, 0), "lf": V(.04, .30, -.10), "al": 20}],
			[34, {"pr": V(6, -22, 0), "sp": V(4, 0, 0), "lf": V(.04, .20, .18), "rf": V(.05, .12, -.18), "al": 26, "ar": 42, "lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "el": 1.0, "er": 1.0}, "o"]], false, 1)}
	# uair: "Skip Flip" - a forward somersault with the right boot kicking out the top (opposite of the vaquero's backflip)
	o.uair = {"hb": [[5, 11]], "land": 5, "air": true, "sfx": [[3, "whoosh_m"]], "tr": [["RF", 3, 12]],
		"clip": A.clip(S, [[0, {}],
			[3, {"pr": V(10, 0, 0), "sp": V(-10, 0, 0), "lf": V(0, .5, .2), "rf": V(0, .3, -.1), "fl": V(30, 0, 0), "hk": .5, "lh": V(.30, .10, .30), "rh": V(.30, .10, .30), "el": .9, "er": .9, "gl": 0.0, "gr": 0.0}, "o"],
			[5, {"pr": V(-8, 10, 0), "sp": V(-10, 0, 0), "rf": V(-.02, .74, .64), "ar": 30, "lf": V(.02, .32, -.06), "fl": V(70, 0, 0), "lh": V(.60, .16, -.16), "rh": V(.60, .10, -.22), "hk": 1.0}, "x"],
			[11, {"fl": V(195, 0, 0), "rf": V(-.02, .66, .68)}, "l"],
			[18, {"fl": V(360, 0, 0), "rf": V(.05, .2, -.1), "lf": V(.04, .3, .18), "hk": 1.0}, "o"],
			[25, {"pr": V(6, -22, 0), "sp": V(4, 0, 0), "lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "fl": V(360, 0, 0)}]], false, 1)}
	# dair: "Tap-Dance Stomp" - a quick shuffle of the feet in mid-air, then both heels driven straight down (spike)
	o.dair = {"hb": [[12, 27], [12, 27]], "land": 18, "air": true, "sfx": [[9, "whoosh_h"]], "tr": [["RF", 9, 27], ["LF", 9, 27]], "vel": [[3, 0.0, 5.0], [11, 1.0, -19.0]],
		"clip": A.clip(S, [[0, {}],
			[8, {"p": V(0, .06, 0), "pr": V(14, -8, 0), "sp": V(20, 0, 0), "hd": V(28, -4, 0), "lf": V(-.04, .68, .18), "rf": V(-.04, .62, .04), "al": 10, "ar": 20, "lh": V(.42, .50, .06), "rh": V(.42, .44, -.06), "el": 1.0, "er": 1.0, "gl": 0.0, "gr": 0.0}, "o"],
			[11, {"p": V(0, .02, 0), "pr": V(2, -4, 0), "sp": V(6, 0, 0), "ch": V(2, 0, 0), "hd": V(16, 0, 0), "lf": V(-.04, -.05, .08), "rf": V(-.04, -.05, -.02), "al": 0, "ar": 0, "lh": V(.72, .40, -.06), "rh": V(.72, .40, -.06), "el": 1.1, "er": 1.1, "sy": 1.1}, "x"],
			[28, {"sy": 1.05}],
			[44, {"sy": 1.0, "lf": V(.04, .2, .18), "rf": V(.05, .12, -.18), "lh": V(.66, .30, .16), "rh": V(.64, .24, -.04), "al": 26, "ar": 42}]], false, 1)}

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

	Hero.grabs(S, o, 0.0)      # no sombrero brim: he holds them in close
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("cam", m)
	return o
