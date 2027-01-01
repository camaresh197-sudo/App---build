extends RefCounted
# Patrick's unique moveset (heavy starfish showman from boss.gd):
#   Neutral B: Chargeable Shit Throw   Side B: T-Shirt Cannon   Up B: Mud-Geyser Catapult   Down B: Heavy Belly Ram
#   Unique smashes (The Groin Punch fsmash, Starfish Clap usmash, Double Booty Spank dsmash), Shoulder Tackle dashatk, Starfish Meteor dair, Pointy Headbutt uair.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 124.0, "walk": 2.8, "run": 10.0, "dash": 11.4, "air": 6.1, "air_acc": 34.0, "fric": 42.0, "grav": 47.0, "jump": 17.6, "hop": 12.0, "djump": 17.0, "fall": 14.6, "ffall": 22.0, "stride": 2.2, "power": 1.12, "squat": 4.0, "getup": 30.0, "voice": .92, "scale": 1.05, "h": 2.0, "w": 0.44}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips(false, false)      # Jake's old jabs: his rapid jab is his alone
	for k in ["gun", "gunair", "guns2", "rocket", "lace"]: o.erase(k)
	o.jab3["end"] = 28      # same 28-frame jab finisher as Jake (clip sheet runs longer)
	var S := Jm.stance()
	Jm.jog(o, S)      # not Jake's sprint
	o.walk = Jm.shuffle(S)      # not Jake's silly walk
	# ---- snappy up-attacks
	o.utilt = {"hb": [[5, 11]], "sfx": [[3, "whoosh_m"], [5, "bonk"]], "tr": [["HD", 4, 11]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.32, .04), "pr": V(20, 0, 0), "sp": V(18, 0, 0), "hd": V(18, 0, 0), "lh": V(.52, -.24, -.20), "rh": V(.52, -.24, -.20), "sy": .92}, "o"], [6, {"p": V(0, .10, .06), "pr": V(-16, 0, 0), "sp": V(-18, 0, 0), "hd": V(-36, 0, 0), "lh": V(.68, .22, -.24), "rh": V(.68, .22, -.24), "sy": 1.10}, "x"], [11, {"p": V(0, .06, .04), "sy": 1.0}], [24, {}]], false, 1)}
	o.uair = {"hb": [[5, 12]], "land": 6, "air": true, "sfx": [[3, "whoosh_m"], [5, "bonk"]], "tr": [["HD", 4, 12]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.06, 0), "pr": V(16, 0, 0), "sp": V(16, 0, 0), "hd": V(16, 0, 0), "lh": V(.62, .12, -.12), "rh": V(.62, .12, -.12), "sy": .94}, "o"], [6, {"p": V(0, .14, .04), "pr": V(-20, 0, 0), "sp": V(-22, 0, 0), "hd": V(-38, 0, 0), "lh": V(.84, .32, -.18), "rh": V(.84, .32, -.18), "lf": V(.20, .12, .08), "rf": V(.20, .12, -.08), "sy": 1.12}, "x"], [12, {"sy": 1.0}], [26, {}]], false, 1)}
	# ---- heavy starfish shoulder tackle (replaces Jake's belly slide)
	o.dashatk = {"hb": [[7, 18]], "sfx": [[4, "whoosh_h"], [7, "bonk"]], "tr": [["RH", 5, 18]], "vel": [[4, 11.4, null], [19, 2.5, null]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.16, -.04), "pr": V(14, -48, 0), "sp": V(12, -20, 0), "rh": V(.36, -.10, .28), "lh": V(.42, -.16, -.20)}, "o"], [8, {"p": V(0, -.12, .28), "pr": V(22, 54, 10), "sp": V(18, 28, 0), "ch": V(10, 32, 0), "hd": V(12, -28, 0), "rh": V(.12, .08, .54), "lh": V(.52, -.20, -.32), "lf": V(.10, 0, .44), "rf": V(.12, .08, -.28), "sy": 1.05}, "x"], [18, {"p": V(0, -.14, .26), "sy": 1.0}], [32, {}]], false, 1)}
	# ---- starfish meteor drop (spreads arms & legs wide like a star!)
	o.dair = {"hb": [[11, 27]], "land": 18, "air": true, "boom": true, "sfx": [[9, "whoosh_h"], [12, "bonk"]], "tr": [["LH", 10, 26], ["RH", 10, 26]], "vel": [[2, 0.0, 5.8], [11, 0.5, -20.0]],
		"clip": A.clip(S, [[0, {}], [8, {"p": V(0, .06, 0), "pr": V(-18, 0, 0), "sp": V(-14, 0, 0), "lh": V(.86, .52, 0), "rh": V(.86, .52, 0), "lf": V(.36, .18, 0), "rf": V(.36, .18, 0), "sy": 1.08}, "o"], [12, {"p": V(0, -.04, 0), "pr": V(22, 0, 0), "sp": V(16, 0, 0), "hd": V(28, 0, 0), "lh": V(.95, .36, .08), "rh": V(.95, .36, .08), "lf": V(.46, .04, .04), "rf": V(.46, .04, -.04), "sy": 1.0}, "x"], [28, {}], [42, {}]], false, 1)}
	# ---- unique smashes (planted in place, no old voice clips)
	# fsmash: The Groin Punch
	o.fsmash = {"hb": [[16, 24]], "hold": 13, "smash": true, "iasa": 34, "sfx": [[14, "whoosh_h"], [16, "bonk"]], "tr": [["RH", 14, 24]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, -.26, -.12), "pr": V(14, -68, 0), "sp": V(16, -24, 0), "rh": V(.44, -.42, -.52), "er": 1.1, "lh": V(-.06, .12, .68), "lf": V(.08, 0, .30), "rf": V(.10, 0, -.32)}, "o"], [13, {"p": V(0, -.34, -.18), "pr": V(18, -76, 0), "rh": V(.42, -.50, -.60)}], [17, {"p": V(0, -.16, .28), "pr": V(-8, 52, 0), "sp": V(-6, 26, 0), "ch": V(-4, 28, 0), "hd": V(-6, -12, 0), "rh": V(-.04, -.12, 1.02), "er": .8, "tr": 1.0, "lh": V(.42, -.24, -.30), "lf": V(.08, 0, .50), "rf": V(.06, .08, -.28), "sy": 1.08}, "x"], [24, {"rh": V(-.12, -.02, .96), "sy": 1.0}], [42, {}]], false, 2)}
	# usmash: Starfish Overhead Thunder Clap
	o.usmash = {"hb": [[12, 20], [12, 20]], "hold": 10, "smash": true, "iasa": 30, "sfx": [[11, "whoosh_h"], [13, "slap"]], "tr": [["LH", 11, 20], ["RH", 11, 20]],
		"clip": A.clip(S, [[0, {}], [10, {"p": V(0, -.34, 0), "pr": V(16, 0, 0), "sp": V(16, 0, 0), "lh": V(.92, .05, .04), "rh": V(.92, .05, -.04), "sy": .92}, "o"], [13, {"p": V(0, .08, .02), "pr": V(-12, 0, 0), "sp": V(-14, 0, 0), "hd": V(-28, 0, 0), "lh": V(.04, .98, .10), "rh": V(.04, .98, .10), "el": 1.1, "er": 1.1, "sy": 1.12}, "x"], [20, {"sy": 1.0}], [32, {"p": V(0, -.18, 0), "lh": V(.55, .12, .25), "rh": V(.55, .12, .25)}], [44, {}]], false, 2)}
	# dsmash: Double Booty Spank
	o.dsmash = {"hb": [[11, 18], [18, 26]], "hold": 9, "smash": true, "iasa": 34, "sfx": [[10, "whoosh_h"], [12, "slap"], [19, "slap"]], "tr": [["RH", 10, 24], ["LH", 10, 24]],
		"clip": A.clip(S, [[0, {}], [9, {"p": V(0, -.28, 0), "pr": V(12, -52, 0), "sp": V(12, -20, 0), "rh": V(.68, .18, -.40), "lh": V(.68, .18, .40), "sy": .92}, "o"], [12, {"p": V(0, -.30, .14), "pr": V(14, 42, 0), "sp": V(14, 24, 0), "rh": V(-.16, -.10, .94), "lh": V(.62, -.04, -.52), "sy": 1.04}, "x"], [19, {"p": V(0, -.30, -.12), "pr": V(14, -56, 0), "sp": V(14, -26, 0), "lh": V(-.16, -.10, -.92), "rh": V(.62, -.04, .48)}], [28, {"sy": 1.0}], [44, {}]], false, 2)}
	# ---- specials (B/X): 100% Patrick, zero old voice clips
	# Neutral B: Chargeable Shit Throw (winds arm back storing energy; Left/Right roll-cancels & keeps charge; B again throws!)
	o.neutral = {"end": 36, "any": true, "land": 8, "pat_charge": 10, "proj": [14, "pat_turd_charged"], "sfx": [[4, "whoosh_m"], [13, "whoosh_h"]],
		"clip": A.clip(S, [[0, {}], [10, {"p": V(0, -.14, -.12), "pr": V(-14, -72, 0), "sp": V(-16, -28, 0), "rh": V(.52, .68, -.54), "er": 1.25, "lh": V(-.08, .22, .66), "lf": V(.10, .10, .30), "sy": .94}, "o"], [14, {"p": V(0, -.16, .24), "pr": V(24, 50, 0), "sp": V(24, 22, 0), "hd": V(8, -10, 0), "rh": V(-.10, .36, .98), "er": .45, "lh": V(.42, -.30, -.22), "lf": V(.08, 0, .48), "sy": 1.06}, "x"], [24, {"rh": V(-.16, -.10, .82), "sy": 1.0}], [34, {}]], false, 1)}
	# Side B: T-Shirt Cannon
	o.sspec = {"end": 34, "any": true, "land": 10, "proj": [14, "tshirt"], "sfx": [[5, "draw"]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, -.14, -.06), "pr": V(4, -24, 0), "sp": V(4, -8, 0), "lh": V(-.04, .18, .72), "rh": V(.12, .06, .34), "lf": V(.10, 0, .30), "rf": V(.12, 0, -.30)}, "o"], [14, {"p": V(0, -.18, -.16), "pr": V(-14, -18, 0), "sp": V(-16, -6, 0), "hd": V(-10, -8, 0), "lh": V(-.04, .30, .80), "rh": V(.10, .16, .42), "sy": 1.05}, "x"], [22, {"p": V(0, -.12, -.06), "sy": 1.0}], [36, {}]], false, 1)}
	# Up B: Mud-Geyser Bomb Catapult — detonates a pressurized mud geyser underneath, lobbing dual globs & somersaulting skyward!
	o.rise = {"hb": [[6, 23]], "land": 20, "air": true, "helpless": true, "inv": [1, 5], "pat_geyser": 5, "sfx": [[2, "fart"], [5, "splat"], [5, "quake"]], "tr": [["HD", 5, 24], ["LH", 5, 24], ["RH", 5, 24]], "vel": [[5, null, 25.5]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.44, 0), "pr": V(28, 0, 0), "sp": V(24, 0, 0), "lh": V(.42, -.52, .12), "rh": V(.42, -.52, -.12), "sy": .84}, "o"], [7, {"p": V(0, .12, 0), "pr": V(-10, 0, 0), "sp": V(-12, 0, 0), "hd": V(-24, 0, 0), "hk": .2, "lh": V(.96, .46, 0), "rh": V(.96, .46, 0), "lf": V(.46, .08, .06), "rf": V(.46, .08, -.06), "fl": V(0, 0, 45), "sy": 1.14}, "x"], [24, {"fl": V(0, 0, 360), "lh": V(.90, .40, 0), "rh": V(.90, .40, 0), "sy": 1.02}, "l"], [42, {"fl": V(0, 0, 360), "hk": 1.0, "sy": 1.0}]], false, 1)}
	# Down B: Heavy Belly Ram
	o.dspec = {"hb": [[13, 30]], "end": 40, "belly": [8, 34], "sfx": [[6, "whoosh_h"], [13, "bonk"], [20, "slide"]], "vel": [[9, 4.5, null], [14, 10.6, null], [28, 1.0, null], [36, 0.0, null]],
		"clip": A.clip(S, [[0, {}], [8, {"p": V(0, -.30, -.12), "pr": V(16, -14, 0), "sp": V(14, 0, 0), "ch": V(6, 0, 0), "hd": V(-4, -8, 0), "lh": V(.60, -.45, .10), "rh": V(.60, -.45, -.10), "lf": V(.16, 0, .12), "rf": V(.18, 0, -.14), "sy": .90}, "o"], [14, {"p": V(0, -.06, .28), "pr": V(-22, 0, 0), "sp": V(-24, 0, 0), "ch": V(-10, 0, 0), "hd": V(10, -6, 0), "lh": V(.72, .25, -.34), "rh": V(.72, .25, -.34), "lf": V(.08, 0, .36), "rf": V(.08, .06, -.22), "sy": 1.08}, "x"], [28, {"p": V(0, -.04, .28), "pr": V(-26, 0, 0), "sp": V(-26, 0, 0)}, "l"], [36, {"p": V(0, -.14, .10), "pr": V(6, -20, 0), "sp": V(8, 0, 0), "sy": 1.0}], [46, {}]], false, 1.25)}
	# ---- taunt & win: Floss / Starfish disco point from boss.gd
	o.taunt = A.clip(S, [[0, {}], [8, {"p": V(.10, -.08, 0), "pr": V(0, 0, 14), "lh": V(.42, -.38, .36), "rh": V(-.34, -.36, -.26)}, "b"], [18, {"p": V(-.10, -.08, 0), "pr": V(0, 0, -14), "lh": V(-.34, -.36, -.26), "rh": V(.42, -.38, .36)}], [28, {"p": V(.10, -.08, 0), "pr": V(0, 0, 14), "lh": V(.42, -.38, .36), "rh": V(-.34, -.36, -.26)}], [40, {}]], false, 3)
	o.win = A.clip(S, [[0, {}], [10, {"p": V(0, -.06, 0), "pr": V(-8, -16, 10), "rh": V(.28, .88, .30), "lh": V(.40, -.40, .16)}, "b"], [22, {"p": V(0, -.12, 0), "pr": V(6, 14, -10), "rh": V(.40, -.40, .16), "lh": V(.28, .88, .30)}], [36, {"pr": V(-8, -16, 10), "rh": V(.28, .88, .30), "lh": V(.40, -.40, .16)}], [52, {}]], false, 4)
	_own(S, o)
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("patrick", m)
	return o

# ---- his move list (user, 2027-01-01; frames are startup/FAF: hb = startup, end = FAF - 2). Holds and throws: Wren's ideas the user kept.
static func _own(S: PackedFloat32Array, o: Dictionary) -> void:
	# jab: two slow, lumbering punches (5/24, 4/28), the second one sends them off. No third.
	o.jab1 = {"hb": [[5, 8]], "end": 22, "sfx": [[2, "whoosh_m"]], "tr": [["LH", 3, 9]], "vel": [[3, 2.2, null]],
		"clip": A.clip(S, [[0, {}], [3, {"p": V(0, -.10, -.08), "pr": V(-4, -14, 0), "sp": V(-8, 14, 0), "lh": V(.52, .22, -.22), "rh": V(.10, .10, .40)}, "o"], [5, {"p": V(0, -.14, .14), "pr": V(12, -58, 0), "sp": V(10, -20, 0), "ch": V(8, -14, 0), "lh": V(-.06, .10, 1.0), "el": .6, "gl": 1, "lf": V(.08, 0, .36)}, "x"], [11, {"lh": V(-.08, .02, .94)}], [22, {}]], false, 1)}
	o.jab2 = {"hb": [[4, 7]], "end": 26, "sfx": [[2, "whoosh_h"], [4, "bonk"]], "tr": [["RH", 2, 9]], "vel": [[2, 3.0, null]],
		"clip": A.clip(S, [[0, {"p": V(0, -.12, .10), "pr": V(8, -50, 0)}], [2, {"p": V(0, -.14, -.02), "pr": V(-2, -70, 0), "sp": V(-8, -22, 0), "rh": V(.58, .26, -.34), "er": 1.2}, "o"], [4, {"p": V(0, -.18, .24), "pr": V(20, 34, 0), "sp": V(18, 22, 0), "ch": V(10, 22, 0), "rh": V(-.04, .08, 1.0), "er": .6, "gr": 1, "lh": V(.44, -.24, -.16), "lf": V(.08, 0, .46)}, "x"], [13, {"rh": V(-.04, -.06, .92), "pr": V(24, 40, 0)}], [26, {}]], false, 1)}
	o.erase("jab3")
	# forward tilt 7/34: leaning into them, head first
	o.ftilt = {"hb": [[7, 13]], "end": 32, "sfx": [[4, "whoosh_m"], [7, "bonk"]], "tr": [["HD", 4, 13]], "vel": [[5, 3.4, null]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, -.10, -.22), "pr": V(-22, -14, 0), "sp": V(-26, 0, 0), "ch": V(-10, 0, 0), "hd": V(-28, 0, 0), "lh": V(.46, -.30, .10), "rh": V(.46, -.30, -.10)}, "o"], [7, {"p": V(0, -.28, .52), "pr": V(52, -4, 0), "sp": V(40, 0, 0), "ch": V(24, 0, 0), "hd": V(28, -4, 0), "lh": V(.44, -.24, -.80), "rh": V(.44, -.24, -.80), "lf": V(.10, 0, .66), "rf": V(.12, 0, -.24)}, "x"], [15, {"p": V(0, -.30, .54)}], [32, {}]], false, 1)}
	# down tilt 7/28: down on his hands, one kick to the front, one to the back
	var low := {"p": V(0, -.52, 0), "pr": V(6, 0, 0), "sp": V(10, 0, 0), "lh": V(.56, -.62, .12), "rh": V(.56, -.62, -.12), "lf": V(.14, 0, .20), "rf": V(.14, 0, -.20)}
	o.dtilt = {"hb": [[7, 11], [15, 19]], "end": 26, "sfx": [[5, "whoosh_m"], [13, "whoosh_m"]], "tr": [["LF", 5, 11], ["RF", 13, 19]],
		"clip": A.clip(S, [[0, {"p": V(0, -.34, 0)}], [4, low, "o"], [7, {"p": V(0, -.50, .06), "pr": V(-26, 0, 0), "sp": V(-12, 0, 0), "hd": V(18, 0, 0), "lf": V(.10, .30, 1.20), "al": -20}, "x"], [11, {}], [13, low, "o"], [15, {"p": V(0, -.46, -.06), "pr": V(46, 0, 0), "sp": V(22, 0, 0), "hd": V(-40, 0, 0), "lh": V(.40, -.70, .62), "rh": V(.40, -.70, .62), "rf": V(.10, .40, -1.20), "ar": 40}, "x"], [19, {}], [26, {}]], false, 1)}
	# neutral air 9/39: he turns to us and cartwheels, spread out like the starfish he is
	var star := {"fl": V(0, 82, 0), "p": V(0, 0, 0), "pr": V(0, 0, 0), "sp": V(0, 0, 0), "ch": V(0, 0, 0), "hd": V(-4, 0, 0), "lh": V(.78, .62, 0), "rh": V(.78, .62, 0), "el": 1, "er": 1, "gl": 0, "gr": 0, "lf": V(.52, .26, 0), "rf": V(.52, .26, 0), "al": 20, "ar": 20, "sy": 1.06}
	var at := func(z: float) -> Dictionary: var d: Dictionary = star.duplicate(); d["fl"] = V(0, 82, z); return d
	o.nair = {"hb": [[9, 14], [14, 27]], "end": 37, "land": 8, "air": true, "sfx": [[7, "whoosh_h"], [18, "whoosh_m"]], "tr": [["LH", 9, 28], ["RH", 9, 28]],
		"clip": A.clip(S, [[0, {}], [6, {"p": V(0, 0, 0), "fl": V(0, 82, 20), "pr": V(14, 0, 0), "sp": V(18, 0, 0), "lh": V(.2, -.2, .4), "rh": V(.2, -.2, .4), "lf": V(.1, .36, .16), "rf": V(.1, .36, .16), "sy": .9}, "o"], [9, at.call(0.0), "x"], [15, at.call(-140.0), "l"], [21, at.call(-270.0), "l"], [27, at.call(-360.0), "o"], [31, {"fl": V(0, 40, -360)}], [37, {"fl": V(0, 0, -360)}]], false, 1)}
	# forward air 16/50: both fists locked over his head and hammered down: a spike
	o.fair = {"hb": [[16, 21], [16, 21]], "end": 48, "land": 16, "air": true, "sfx": [[13, "whoosh_h"], [16, "bonk"]], "tr": [["RH", 13, 22], ["LH", 13, 22]],
		"clip": A.clip(S, [[0, {}], [12, {"p": V(0, .06, -.06), "pr": V(-18, -8, 0), "sp": V(-22, 0, 0), "ch": V(-12, 0, 0), "hd": V(-10, 0, 0), "lh": V(-.06, 1.35, -.22), "rh": V(-.06, 1.35, -.22), "el": 1.1, "er": 1.1, "gl": 1, "gr": 1, "lf": V(.14, .34, -.16), "rf": V(.14, .28, -.34)}, "o"], [16, {"p": V(0, -.02, .10), "pr": V(34, -8, 0), "sp": V(30, 0, 0), "ch": V(16, 0, 0), "lh": V(-.14, -.34, .90), "rh": V(-.14, -.34, .90), "el": .4, "er": .4, "lf": V(.14, .34, -.06), "rf": V(.14, .42, -.30)}, "x"], [21, {"pr": V(48, -8, 0), "sp": V(36, 0, 0), "lh": V(-.14, -.90, .34), "rh": V(-.14, -.90, .34)}], [32, {"lh": V(-.06, -.92, .30), "rh": V(-.06, -.92, .30)}], [48, {}]], false, 2)}
	# back air 7/30: butt first, backwards, and a wink over his shoulder ("wink": rig_glb.gd)
	o.bair = {"hb": [[7, 13]], "end": 28, "land": 10, "air": true, "back": true, "wink": [6, 22], "sfx": [[4, "whoosh_m"], [7, "bonk"]], "tr": [["PE", 4, 13]],
		"clip": A.clip(S, [[0, {}], [4, {"p": V(0, 0, .16), "pr": V(-8, -20, 0), "sp": V(-10, 0, 0), "lh": V(.4, -.1, .4), "rh": V(.4, -.1, .4), "lf": V(.08, .30, .10), "rf": V(.08, .24, -.04)}, "o"], [7, {"p": V(0, .02, -.48), "pr": V(48, -14, 0), "sp": V(22, -6, 0), "ch": V(2, -8, 0), "hd": V(-52, -55, 0), "lh": V(.54, -.10, .62), "rh": V(.54, -.02, .52), "lf": V(.10, .16, .02), "rf": V(.10, .10, -.14), "al": 30, "ar": 30}, "x"], [18, {"p": V(0, .02, -.46)}], [28, {}]], false, 1)}
	# ---- holds and throws
	var hold := {"p": V(0, -.10, .02), "pr": V(2, -6, 0), "sp": V(2, 0, 0), "hd": V(-4, -4, 0), "lh": V(.22, -.22, .74), "rh": V(.22, -.22, .74), "el": 1.0, "er": 1.0, "gl": .5, "gr": .5, "tl": 0, "tr": 0, "lf": V(.16, 0, .14), "rf": V(.16, .02, -.28)}
	# holding: a bear hug, squeezed
	o.pummel = A.clip(S, [[0, hold], [5, {"sp": V(-6, 0, 0), "lh": V(.40, -.16, .66), "rh": V(.40, -.16, .66)}, "o"], [8, {"p": V(0, -.14, .06), "sp": V(12, 0, 0), "ch": V(10, 0, 0), "hd": V(8, 0, 0), "lh": V(-.10, -.20, .62), "rh": V(-.10, -.20, .62), "sy": .95}, "x"], [12, {}], [18, hold]], false, 2)
	# forward: pulled in, then bounced off the belly
	o.throwf = A.clip(S, [[0, hold], [7, {"p": V(0, -.22, -.18), "pr": V(14, -6, 0), "sp": V(20, 0, 0), "lh": V(.24, -.24, .52), "rh": V(.24, -.24, .52)}, "o"], [11, {}], [15, {"p": V(0, -.04, .30), "pr": V(-22, -4, 0), "sp": V(-22, 0, 0), "ch": V(-10, 0, 0), "hd": V(8, 0, 0), "lh": V(.80, .22, -.22), "rh": V(.80, .22, -.22), "gl": 0, "gr": 0, "lf": V(.14, 0, .42)}, "x"], [22, {"p": V(0, -.08, .22)}], [34, {}]], false, 2)
	o.throwf["throw"] = {"rel": 16, "end": 34, "no_knee": true, "path": [[0, 0.0, 0.0], [7, -.14, 0.0], [11, -.18, 0.0], [16, .38, .10]]}
	o.throwf["grip"] = [["rh", "waist", 0, 11], ["lh", "waist", 0, 11]]
	# back: a suplex, up and over behind him ("over": they turn upside down on the way, grab.gd)
	o.throwb = A.clip(S, [[0, hold], [6, {"p": V(0, -.36, .04), "pr": V(16, 0, 0), "sp": V(18, 0, 0), "lh": V(.14, -.34, .66), "rh": V(.14, -.34, .66)}, "o"], [11, {"p": V(0, -.04, -.04), "pr": V(-16, 0, 0), "sp": V(-20, 0, 0), "ch": V(-12, 0, 0), "lh": V(.10, .80, .34), "rh": V(.10, .80, .34)}], [17, {"p": V(0, -.28, -.16), "pr": V(-42, 0, 0), "sp": V(-34, 0, 0), "ch": V(-18, 0, 0), "hd": V(-24, 0, 0), "lh": V(.18, .72, -.64), "rh": V(.18, .72, -.64)}, "x"], [24, {}], [40, {}]], false, 2)
	o.throwb["throw"] = {"rel": 17, "end": 40, "over": [6, 17], "path": [[0, 0.0, 0.0], [6, -.12, .10], [11, -.80, 1.55], [14, -1.35, 1.35], [17, -1.75, .55]]}
	o.throwb["grip"] = [["rh", "waist", 0, 12], ["lh", "waist", 0, 12]]
	# up: down low, then the head comes up under them
	o.throwu = A.clip(S, [[0, hold], [8, {"p": V(0, -.54, .02), "pr": V(20, 0, 0), "sp": V(28, 0, 0), "hd": V(22, 0, 0), "lh": V(.52, -.54, .10), "rh": V(.52, -.54, .10), "sy": .88}, "o"], [15, {"p": V(0, .10, .10), "pr": V(-10, 0, 0), "sp": V(-14, 0, 0), "ch": V(-8, 0, 0), "hd": V(-30, 0, 0), "lh": V(.62, -.30, -.30), "rh": V(.62, -.30, -.30), "sy": 1.08}, "x"], [24, {}], [38, {}]], false, 2)
	o.throwu["throw"] = {"rel": 17, "end": 38, "path": [[0, 0.0, 0.0], [8, .06, .36], [12, -.20, .70], [17, -.28, 1.30]]}
	o.throwu["grip"] = [["rh", "waist", 0, 7], ["lh", "waist", 0, 7]]
	# down: flung flat, then he hops up and sits on them
	o.throwd = A.clip(S, [[0, hold], [6, {"p": V(0, -.46, .06), "pr": V(24, 0, 0), "sp": V(28, 0, 0), "lh": V(.10, -.60, .70), "rh": V(.10, -.60, .70)}, "o"], [10, {"p": V(0, -.36, 0), "pr": V(8, 0, 0), "sp": V(6, 0, 0), "lh": V(.6, -.3, -.2), "rh": V(.6, -.3, -.2)}], [16, {"p": V(0, .70, .45), "pr": V(-6, 0, 0), "sp": V(-8, 0, 0), "lh": V(.7, .6, .1), "rh": V(.7, .6, .1), "lf": V(.22, .90, .95), "rf": V(.22, .90, .75)}, "o"], [22, {"p": V(0, -.46, .82), "pr": V(-14, 0, 0), "sp": V(-6, 0, 0), "lh": V(.72, -.20, -.30), "rh": V(.72, -.20, -.30), "lf": V(.30, .06, 1.55), "rf": V(.30, .06, 1.40), "al": -30, "ar": -30, "sy": .88}, "x"], [30, {"sy": 1.0}], [44, {}]], false, 2)
	o.throwd["throw"] = {"rel": 22, "end": 44, "victim": "down", "path": [[0, 0.0, 0.0], [6, .16, 0.0], [10, .18, 0.0], [22, .18, 0.0]]}
	o.throwd["grip"] = [["rh", "waist", 0, 6], ["lh", "waist", 0, 6]]
