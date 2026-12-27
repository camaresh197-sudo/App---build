extends RefCounted
# Patrick's clips and attacks. He shares the pose library (moves_jake.gd) but has his own heavy stats, his own attack
# data (attacks/patrick) and a neutral special of his own: the belly ram.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)
const STATS := {"weight": 122.0, "walk": 2.8, "run": 7.2, "dash": 8.2, "air": 6.1, "air_acc": 34.0, "fric": 42.0, "grav": 47.0, "jump": 17.6, "hop": 12.0, "djump": 17.0, "fall": 14.6, "ffall": 22.0, "stride": 2.2, "power": 1.06, "squat": 4.0, "getup": 28.0, "voice": .92, "scale": 1.05, "h": 2.0, "w": 0.44}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips()
	for k in ["gun", "gunair", "guns2"]: o.erase(k)
	var S := Jm.stance()
	# neutral special (X on the spot): the belly ram, a heavy wind-up then all of him through the other one
	o.neutral = {"belly": [8, 48], "sfx": [[9, "whoosh_h"], [17, "whoosh_h"], [27, "slide"]], "vel": [[10, 4.0, null], [17, 9.5, null], [38, 0.5, null], [46, 0.0, null]],
		"clip": A.clip(S, [[0, {}], [9, {"p": V(0, -.30, -.12), "pr": V(16, -14, 0), "sp": V(14, 0, 0), "ch": V(6, 0, 0), "hd": V(-4, -8, 0), "lh": V(.60, -.45, .10), "rh": V(.60, -.45, -.10), "lf": V(.16, 0, .12), "rf": V(.18, 0, -.14), "sy": .90}, "o"], [16, {"p": V(0, -.06, .26), "pr": V(-22, 0, 0), "sp": V(-24, 0, 0), "ch": V(-10, 0, 0), "hd": V(10, -6, 0), "lh": V(.72, .25, -.34), "rh": V(.72, .25, -.34), "lf": V(.08, 0, .36), "rf": V(.08, .06, -.22), "sy": 1.06}, "x"], [34, {"p": V(0, -.04, .28), "pr": V(-26, 0, 0), "sp": V(-26, 0, 0)}, "l"], [44, {"p": V(0, -.14, .10), "pr": V(6, -20, 0), "sp": V(8, 0, 0), "ch": V(6, 0, 0), "hd": V(6, -12, 0), "lh": V(0, -.02, .52), "rh": V(-.06, -.04, .44), "lf": V(.06, 0, .26), "rf": V(.08, 0, -.24), "sy": 1.0}], [56, {}]], false, 1.3)}
	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("patrick", m)
	return o
