extends RefCounted
# The moves every fighter has, whoever they are (user, 2026-01-02 session: ledge attack, ledge roll, get-up attack). roster.clips() adds them;
# their hits are attacks/shared/*.tres (attack_data.gd falls back to that folder). The ledge roll has no hit: states/ledge_grab.gd.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

# a clip whose keys are each built on the standing pose, except where a whole pose is given
static func _clip(stand: PackedFloat32Array, keys: Array) -> Dictionary:
	var ts := PackedFloat32Array(); var o := {"t": ts, "k": [], "e": [], "loop": false, "in": 2.0, "n": 0.0}
	for q in keys:
		ts.append(float(q[0])); o.k.append(q[1] if q[1] is PackedFloat32Array else A.put(stand, q[1])); o.e.append(q[2] if q.size() > 2 else "s")
	o.t = ts; o.n = float(keys[-1][0])
	return o

static func add(who: String, c: Dictionary) -> void:
	var down: Dictionary = c.down.clip if c.down.has("clip") else c.down
	var up: Dictionary = c.getup.clip if c.getup.has("clip") else c.getup
	var lie: PackedFloat32Array = down.k[-1]      # flat on the floor, in their own way
	var stand: PackedFloat32Array = up.k[-1]
	var low := {"p": V(0, -.54, 0), "pr": V(14, 0, 0), "sp": V(16, 0, 0), "lh": V(.40, -.70, .30), "rh": V(.40, -.70, .30), "lf": V(.16, 0, .22), "rf": V(.16, 0, -.22)}
	var front := {"p": V(0, -.46, .06), "pr": V(-24, 0, 0), "sp": V(-10, 0, 0), "hd": V(20, 0, 0), "lh": V(.52, -.56, -.20), "rh": V(.52, -.56, -.20), "lf": V(.10, .30, 1.18), "al": -18, "rf": V(.16, 0, -.20)}
	var back := {"p": V(0, -.46, -.06), "pr": V(44, 0, 0), "sp": V(20, 0, 0), "hd": V(-40, 0, 0), "lh": V(.40, -.70, .60), "rh": V(.40, -.70, .60), "rf": V(.10, .38, -1.18), "ar": 40, "lf": V(.16, 0, .20)}
	# up off the floor with a kick to each side of them
	c.getupatk = {"hb": [[11, 15], [18, 22]], "end": 36, "sfx": [[9, "whoosh_m"], [16, "whoosh_m"]], "tr": [["LF", 9, 15], ["RF", 16, 22]],
		"clip": _clip(stand, [[0, lie], [8, low, "o"], [11, front, "x"], [15, front], [16, low], [18, back, "x"], [22, back], [27, low], [36, {}]])}
	# off the top of the climb: down on the hands and a long sweeping kick
	c.ledgeatk = {"hb": [[9, 15]], "end": 30, "sfx": [[6, "whoosh_h"]], "tr": [["LF", 6, 15]],
		"clip": _clip(stand, [[0, low], [6, {"p": V(0, -.50, -.10), "pr": V(20, 24, 0), "sp": V(14, 10, 0), "lh": V(.40, -.70, .30), "rh": V(.40, -.70, .30), "lf": V(.40, .14, -.20), "rf": V(.16, 0, .10)}, "o"], [9, front, "x"], [17, front], [22, low], [30, {}]])}
	for m in ["getupatk", "ledgeatk"]: c[m]["hit"] = AttackData.of(who, m)
