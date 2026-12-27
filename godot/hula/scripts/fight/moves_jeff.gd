extends RefCounted
# Jeff's clips and attacks. He shares the pose library (moves_jake.gd) but has his own tall, heavy stats, his own attack
# data (attacks/jeff) and a neutral special of his own: the wide diva slap.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 128.0, "walk": 2.5, "run": 6.9, "dash": 7.8, "air": 5.8, "air_acc": 32.0, "fric": 40.0, "grav": 48.0, "jump": 17.0, "hop": 11.6, "djump": 16.4, "fall": 14.8, "ffall": 22.4, "stride": 2.4, "power": 1.04, "squat": 4.0, "getup": 28.0, "voice": .96, "scale": 0.95, "h": 2.15, "w": 0.46}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips()
	for k in ["gun", "gunair", "guns2"]: o.erase(k)
	var S := Jm.stance()
	# neutral special (X on the spot): the diva slap, a long wind-up and a wide backhand across the other one
	o.neutral = {"sfx": [[5, "whoosh_m"], [11, "whoosh_h"], [13, "slash"]], "tr": [["RH", 8, 16], ["LH", 8, 16]], "vel": [[10, 3.0, null]],
		"clip": A.clip(S, [[0, {}], [7, {"p": V(0, -.08, -.06), "pr": V(0, -70, 0), "sp": V(0, -26, 0), "ch": V(0, -22, 0), "hd": V(2, 26, 0), "rh": V(.70, .30, -.38), "er": 1.2, "lh": V(-.04, .18, .60), "lf": V(.08, 0, .24), "rf": V(.10, 0, -.26)}, "o"], [11, {"p": V(0, -.10, .10), "pr": V(6, -30, 0), "sp": V(6, 24, 0), "ch": V(4, 30, 0), "hd": V(0, 10, 0), "rh": V(-.36, .10, .90), "er": .25, "tr": .8, "lh": V(.42, -.30, -.10), "lf": V(.06, 0, .34), "rf": V(.08, .04, -.2)}, "x"], [15, {"rh": V(-.72, -.06, .66), "pr": V(4, 34, 0), "ch": V(8, 44, 0)}, "o"], [26, {"p": V(0, -.12, .06), "pr": V(2, -26, 0), "sp": V(4, 0, 0), "rh": V(-.05, .02, .48), "er": .6, "tr": .2, "ch": V(8, -4, 0)}], [38, {}]], false, 1.25)}
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("jeff", m)
	return o
