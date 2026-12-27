extends RefCounted
# Where the hands of the one holding are, on the body of the one held. Drawing only: the rigs reach for these places.
# clip: [[hand ("rh" is the one nearer the camera), place, from, to]] in frames of the state
const ON := {
	"hold": [["rh", "waist", 0, 999], ["lh", "waist", 0, 999]],
	"pummel": [["lh", "waist", 0, 999], ["rh", "waist", 0, 1], ["rh", "waist", 14, 999]],
	"throwf": [["rh", "waist", 0, 2], ["rh", "knee", 7, 9], ["lh", "waist", 0, 7], ["lh", "chest", 11, 16]],
	"throwb": [["rh", "waist", 0, 18], ["lh", "waist", 0, 18]],
	"throwu": [["rh", "waist", 0, 1], ["lh", "waist", 0, 1], ["rh", "seat", 5, 18], ["lh", "leg", 5, 18]],
	"throwd": [["rh", "waist", 0, 4], ["lh", "waist", 0, 4], ["rh", "head", 10, 17], ["lh", "nape", 9, 17]]}
const EASE := 4.0                             # frames from one hold to the next
const HALF_W := {"hero": .15, "jake": .17}    # half a waist
const HEAD_R := {"hero": .20, "jake": .15}    # over the crown: the hero wears a hat

static func grips(me) -> Dictionary:
	if not (me.st in ["hold", "pummel", "throw"]): me.grip_was = {}; return {}
	var o = me.foe; var out := {}
	for hand in ["rh", "lh"]:
		var sum := Vector3.ZERO; var w := 0.0; var key: String = me.clip + hand
		for q in ON.get(me.clip, []):
			if q[0] != hand: continue
			var k := minf(clampf((me.f - q[2]) / EASE + 1.0, 0.0, 1.0), clampf((q[3] - me.f) / EASE + 1.0, 0.0, 1.0))
			if me.st == "hold" and me.held_t < 3: k *= me.held_t / 3.0
			if k <= 0.0: continue
			var at := "%s%s" % [key, q[1]]
			if o.st == "held" or not me.grip_was.has(at): me.grip_was[at] = place(me, o, q[1], hand)
			sum += (me.grip_was[at] as Vector3) * k; w += k
		if w > 0.0: out[18 if (hand == "lh") == (me.face > 0) else 21] = [sum / w, minf(w, 1.0)]
	return out

# a place on his body, in the world, as he is posed now
static func place(me, o, n: String, hand: String) -> Vector3:
	var P: Dictionary = o.rig.pts; var hold: Basis = me.rig.tilt.global_basis.orthonormalized(); var B: Basis = o.rig.tilt.global_basis.orthonormalized()
	var mine: float = (1.0 if (hand == "lh") == (me.face > 0) else -1.0)      # +1: the hand on the +x side of the one holding
	var sd := signf((hold.x * mine).dot(B.x)); if sd == 0.0: sd = 1.0
	var pe: Vector3 = P.PE; var up: Vector3 = (P.CH - pe).normalized(); var side := B.x * sd; var fr := B.z; var knee: Vector3 = P.LK if sd > 0.0 else P.RK
	var p := pe
	match n:
		"waist": p = pe + up * .13 + side * float(HALF_W[o.who]) - fr * .03      # round the side to the small of the back
		"seat": p = pe - up * .13 + fr * .04      # scooped up between the legs, as wrestlers do it
		"leg": p = (pe + side * .09).lerp(knee, .72) + side * .06 + fr * .05
		"knee": p = knee + fr * .07
		"chest": p = P.CH + fr * .13
		"head": p = P.HD + B.y * float(HEAD_R[o.who]) + side * .05
		"nape": p = P.CH + fr * .04 + up * .16 + side * .08
	var sh: Vector3 = me.rig.pts.get("CH", p); var to := p - sh; to.y = 0.0
	return p - to.normalized() * .07 if n != "head" else p - to.normalized() * .04      # the wrist stops short of it: the palm lands there
