extends RefCounted
# The crouch and crouch jab of fighters made by tools/quickrig (user, 2026-12-30, after Ness ducking Fox's laser): down low,
# hands on his knees. The tool copies this file into scripts/fight/ and points the new fighter's moves at it; the source is
# tools/quickrig/duck.gd. fit() runs at load and sizes the duck to the fighter's own height and knees.
const A = preload("res://scripts/fight/anim.gd")
const HEIGHT := 0.60      # how much of his standing height is left when he ducks

static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

static func pose() -> Dictionary:
	return {"p": V(0, -.58, -.14), "pr": V(12, -28, 0), "sp": V(18, -4, 0), "ch": V(14, 0, 0), "hd": V(4, -10, 0), "lh": V(.06, -.40, .40), "rh": V(.06, -.40, .40), "el": .9, "er": .9, "tl": 1, "tr": 1, "gl": .25, "gr": .25, "lf": V(.08, 0, .04), "rf": V(.10, 0, -.10), "al": 20, "ar": 35, "yl": -6, "yr": 10}

static func crouch(S: PackedFloat32Array) -> Dictionary:
	return A.clip(S, [[0, {}], [5, pose(), "o"], [30, {}]], false, 3)

# a quick poke from the duck that never stands him up: attack while already crouching
static func jab(S: PackedFloat32Array) -> Dictionary:
	var out := {"p": V(0, -.58, .10), "pr": V(14, 6, 0), "sp": V(24, 14, 0), "ch": V(16, 34, 0), "rh": V(-.10, .0, .99), "er": .4, "gr": 1.0}
	return {"sfx": [[3, "slap"]], "tr": [["RH", 4, 9]], "hb": [[5, 8]], "end": 19,
		"clip": A.clip(S, [[0, pose()], [2, {"p": V(0, -.58, -.16), "ch": V(14, -12, 0), "rh": V(.10, -.15, .10), "gr": 1.0}], [5, out, "x"], [9, {}], [18, pose()]], false, 2)}

# how high his hurtbox reaches in this pose
static func _top(f, p: PackedFloat32Array) -> float:
	f.rig.apply(p, f.DT); var t := 0.0
	for q in f.hurtbox.refresh(f.rig.pts): t = maxf(t, maxf(q[0].y, q[1].y) + float(q[2]))
	return t - f.rig.global_position.y

static func _bent(p: PackedFloat32Array, dy: float, lean: float) -> PackedFloat32Array:
	var a := p.duplicate(); a[1] += dy; a[6] += lean; a[9] += lean * 0.6; return a

# every build ducks to the same share of its own standing height: the hips move and, where they would sink into the floor,
# he leans further over; then each hand is brought to its own knee
static func fit(f) -> void:
	var deep: PackedFloat32Array = f.C.crouch.k[1]
	var want := _top(f, f.C.idle.k[0]) * HEIGHT; var low := _top(f, deep)
	var dy := clampf((want - low) / maxf((_top(f, _bent(deep, 0.1, 0.0)) - low) / 0.1, 0.3), -0.04, 0.2)
	var lean := 0.0
	while lean < 0.5 and _top(f, _bent(deep, dy, lean)) > want: lean += 0.03
	var sat := _bent(deep, dy, lean)
	for it in 12:
		f.rig.apply(sat, f.DT)
		var inv: Basis = f.rig.global_basis.orthonormalized().inverse()
		for h in [["LH", "LK", 18, 1.0], ["RH", "RK", 21, -1.0]]:
			var d: Vector3 = inv * ((f.rig.pts[h[1]] as Vector3) - (f.rig.pts[h[0]] as Vector3)) + Vector3(0, .11, .03)
			var v := (A.v3(sat, h[2]) + Vector3(d.x * h[3], d.y, d.z) * 0.8).limit_length(1.0)
			sat[h[2]] = v.x; sat[h[2] + 1] = v.y; sat[h[2] + 2] = v.z
	for n in ["crouch", "cjab"]:
		var m: Dictionary = f.C[n].duplicate(); var c: Dictionary = m.clip.duplicate() if m.has("clip") else m
		var keys := []
		for k in c.k:
			var a: PackedFloat32Array = k
			if a[1] < -0.5:      # only the ducked keys, not the standing one it starts from
				a = _bent(k, dy, lean)
				for h in [18, 21]:
					if A.v3(k, h).is_equal_approx(A.v3(deep, h)):      # a hand that is punching stays where the move puts it
						for i in 3: a[h + i] = sat[h + i]
			keys.append(a)
		c.k = keys
		if m.has("clip"): m.clip = c
		f.C[n] = m
