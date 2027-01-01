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
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("patrick", m)
	return o
