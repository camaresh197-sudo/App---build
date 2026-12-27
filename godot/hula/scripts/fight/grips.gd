extends RefCounted
# Where the hands of the one holding are, on the body of the one held. Drawing only: the rigs reach for these places.
# clip: [[hand ("rh" is the one nearer the camera), place, from, to]] in frames of the state
const ON := {
	"hold": [["rh", "waist", 0, 999], ["lh", "waist", 0, 999]],
	"pummel": [["lh", "waist", 0, 999], ["rh", "waist", 0, 1], ["rh", "waist", 14, 999]],
	"airhold": [["rh", "collar", 0, 999], ["lh", "collar", 0, 999]],
	"airthrowf": [["rh", "collar", 0, 12], ["lh", "collar", 0, 12]], "airthrowb": [["rh", "collar", 0, 15], ["lh", "collar", 0, 15]],
	"airthrowu": [["rh", "collar", 0, 14], ["lh", "collar", 0, 14]], "airthrowd": [["rh", "collar", 0, 13], ["lh", "collar", 0, 13], ["rh", "chest", 15, 16], ["lh", "chest", 15, 16]],
	"throwf": [["rh", "waist", 0, 2], ["rh", "knee", 7, 9], ["lh", "waist", 0, 7], ["lh", "chest", 11, 16]],
	"throwb": [["rh", "waist", 0, 18], ["lh", "waist", 0, 18]],
	"throwu": [["rh", "waist", 0, 1], ["lh", "waist", 0, 1], ["rh", "seat", 5, 18], ["lh", "leg", 5, 18]],
	"throwd": [["rh", "waist", 0, 2], ["lh", "waist", 0, 2], ["rh", "skull", 7, 16], ["lh", "skull", 7, 16]]}
const EASE := 4.0                             # frames from one hold to the next
# half sizes of a body, clothes and all, measured on the meshes (qa.gd "hands"): waist to the side, chest to the front, thigh, knee to the front
const SIZE := {"hero": {"w": .225, "ch": .19, "th": .135, "kn": .08}, "jake": {"w": .215, "ch": .18, "th": .10, "kn": .08}}
const PALM := .035            # half a hand's thickness
const FIST := .12             # wrist to knuckles
const BEND := 1.25            # as far as a wrist turns

static func grips(me) -> Dictionary:
	if not (me.st in ["hold", "pummel", "throw"]): me.grip_was = {}; return {}
	var o = me.foe; var out := {}
	for hand in ["rh", "lh"]:
		var sum := Vector3.ZERO; var dir := Vector3.ZERO; var w := 0.0; var both := 1.0; var n := 0; var key: String = me.clip + hand
		for q in ON.get(me.clip, []):
			if q[0] != hand: continue
			var k := minf(clampf((me.f - q[2]) / EASE + 1.0, 0.0, 1.0), clampf((q[3] - me.f) / EASE + 1.0, 0.0, 1.0))
			if me.st == "hold" and me.held_t < 3: k *= me.held_t / 3.0
			if k <= 0.0: continue
			var at := "%s%s" % [key, q[1]]
			if o.st == "held" or not me.grip_was.has(at): me.grip_was[at] = place(me, o, q[1], hand)
			sum += (me.grip_was[at][0] as Vector3) * k; dir += (me.grip_was[at][1] as Vector3) * k; w += k; n += 1; both = minf(both, k)
		if n > 1: sum += ((me.rig.pts.CH as Vector3) - o.rig.pts.CH).normalized() * .7 * both * w      # on the way from one place to the next: off him, not through him
		if w > 0.0: out[18 if (hand == "lh") == (me.face > 0) else 21] = [sum / w, minf(w, 1.0), dir]
	return out

# a place on his body, in the world, as he is posed now: [where the wrist goes, which way the fingers lie (zero: on along the arm)]
static func place(me, o, n: String, hand: String) -> Array:
	var P: Dictionary = o.rig.pts; var Z: Dictionary = SIZE[o.who]; var hold: Basis = me.rig.tilt.global_basis.orthonormalized(); var B: Basis = o.rig.tilt.global_basis.orthonormalized()
	var mine: float = (1.0 if (hand == "lh") == (me.face > 0) else -1.0)      # +1: the hand on the +x side of the one holding
	var sd := signf((hold.x * mine).dot(B.x)); if sd == 0.0: sd = 1.0
	var pe: Vector3 = P.PE; var up: Vector3 = (P.CH - pe).normalized(); var side := B.x * sd; var fr := side.cross(up).normalized() * sd; var knee: Vector3 = P.LK if sd > 0.0 else P.RK; var foot: Vector3 = P.LF if sd > 0.0 else P.RF
	var from: Vector3 = me.rig.pts.get("CH", pe)
	match n:
		"waist": return [pe + up * (.27 if o.who == "jake" and sd > 0.0 else .16) + side * (float(Z.w) + PALM) + fr * .03, -fr - side * .25]      # flat along his side, the fingers behind him
		"seat": var c := pe - up * .13 + fr * .10; return [c + (fr * .8 - B.y * .6).normalized() * FIST, Vector3.ZERO]      # scooped up from under, as wrestlers do it
		"leg":
			var hip := pe + side * .09; var ax := (knee - hip).normalized(); var out := (side - ax * side.dot(ax)).normalized()
			return [hip.lerp(knee, .6) + out * (float(Z.th) + PALM) + ax.cross(out).normalized() * -sd * .02, -fr]
		"knee": var c := knee + (from - knee).normalized() * float(Z.kn); return [c + (from - c).normalized() * FIST, Vector3.ZERO]
		"chest": var c: Vector3 = P.CH + fr * float(Z.ch); return [c + (from + Vector3.UP * .1 - c).normalized() * FIST, Vector3.ZERO]
		"collar": return [(P.CH as Vector3) + side * .15 + up * .06 + fr * (float(Z.ch) + PALM), up - fr * .3 + side * .2]      # a fist of his shirt at each shoulder
		"skull":      # his head between both hands; the sombrero by its brim, so that no arm goes through it
			if o.who == "hero": var hat: Vector3 = o.rig.h.j.hat.global_basis.y.normalized(); var near: Vector3 = from - P.HD; near = (near - hat * near.dot(hat) - side * near.dot(side)).normalized(); return [P.HD + hat * .20 + near * .47 + side * .26, -near]      # by the near edge
			return [P.HD + side * .15 - (P.HD - from).normalized() * .05, Vector3.ZERO]
	return [pe, Vector3.ZERO]

# turn a hand (its fingers point along `now`) towards where the grip wants them
static func wrist(now: Vector3, want: Vector3, k: float) -> Quaternion:
	if want.length() < .01 or k <= 0.0: return Quaternion.IDENTITY
	var a := now.normalized(); var b := want.normalized(); var ax := a.cross(b)
	return Quaternion(ax.normalized(), minf(a.angle_to(b), BEND) * minf(k, 1.0)) if ax.length() > .001 else Quaternion.IDENTITY

# His body as tubes [from, to, side axis, half width, to the front, to the back], in the world, for arms that must stay outside it.
const TUBE := {"hero": [.235, .20, .16], "jake": [.225, .20, .19]}
static func body(o) -> Array:
	var P: Dictionary = o.rig.pts
	if P.is_empty(): return []
	var x: Vector3 = o.rig.tilt.global_basis.x.normalized(); var pe: Vector3 = P.PE; var up: Vector3 = (P.CH - pe).normalized(); var T: Array = TUBE[o.who]
	var out := [[pe - up * .12, P.CH + up * .16, x, T[0], T[1], T[2]], [P.CH + up * .16, P.HD, x, .10, .10, .11]]
	var wide: float = .145 if o.who == "hero" else .125
	for s in [[1.0, P.LK, P.LF], [-1.0, P.RK, P.RF]]: out.append([pe + x * .10 * float(s[0]) - up * .06, s[1], x, wide, .13, .13]); out.append([s[1], s[2], x, wide - .035, .10, .10])
	if o.who == "jake": var c := pe + x * .26 + x.cross(up) * .06; out.append([c - up * .08, c + up * .07, x, .11, .14, .12])      # the pouch on his hip
	return out

# the way out for the deepest of these points [where, how thick]: zero when all are clear
static func push(tubes: Array, pts: Array) -> Vector3:
	var best := Vector3.ZERO
	for q in pts:
		var c: Vector3 = q[0]
		for t in tubes:
			var a: Vector3 = t[0]; var ab: Vector3 = (t[1] as Vector3) - a; var k: float = (c - a).dot(ab) / maxf(ab.length_squared(), .0001)
			if k < 0.0 or k > 1.0: continue
			var d := c - a - ab * k; var u := ab.normalized(); var x: Vector3 = t[2]; x = (x - u * x.dot(u)).normalized(); var z := x.cross(u); var dx := d.dot(x); var dz := d.dot(z)
			var n := pow(pow(absf(dx) / (float(t[3]) + float(q[1])), 3.0) + pow(absf(dz) / (float(t[4] if dz > 0.0 else t[5]) + float(q[1])), 3.0), 1.0 / 3.0)      # squarer than an ellipse, as a jacket is
			if n >= 1.0: continue
			if n < .15: d = z * float(t[4]) * .15 + x * dx; n = .15
			var p := d * (1.0 / n - 1.0)
			if p.length() > best.length(): best = p
	return best
