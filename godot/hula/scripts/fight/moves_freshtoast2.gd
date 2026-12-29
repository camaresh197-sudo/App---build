extends RefCounted
# freshtoast2 (Toast Squirrel): legless bouncing slice of angry toast!
#   Locomotion: rhythmic hops & volume-preserving squash-and-stretch (no legs!)
#   Neutral B: Crouton Spit (bouncing toasted crumb projectile)
#   Side B: Rolling Pinwheel Toast   Up B: Toaster Spring Eject!   Down B: Melted Butter Bounce-Slam
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

const STATS := {
	"weight": 94.0, "walk": 3.4, "run": 12.2, "dash": 13.4, "air": 7.6, "air_acc": 44.0,
	"fric": 48.0, "grav": 44.0, "jump": 18.8, "hop": 13.2, "djump": 18.2,
	"fall": 13.8, "ffall": 21.5, "stride": 2.3, "power": 1.02, "squat": 3.0,
	"getup": 24.0, "voice": 1.18, "scale": 1.25, "h": 1.48, "w": 0.56,
}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips()
	for k in ["gun", "gunair", "guns2", "rocket", "trap"]: o.erase(k)
	var S := Jm.stance()

	# ---- legless bouncing locomotion (hops + squash & stretch!)
	o.idle = A.clip(S, [
		[0, {"dy": 0.0, "sy": 0.96, "pr": V(4, 0, 0)}],
		[12, {"dy": 0.08, "sy": 1.05, "pr": V(-3, 0, 2)}, "s"],
		[24, {"dy": 0.0, "sy": 0.95, "pr": V(4, 0, 0)}, "s"],
		[36, {"dy": 0.08, "sy": 1.05, "pr": V(-3, 0, -2)}, "s"],
		[48, {"dy": 0.0, "sy": 0.96, "pr": V(4, 0, 0)}, "s"],
	], true, 2)
	o.walk = A.clip(S, [
		[0, {"dy": 0.0, "sy": 0.84, "pr": V(12, 0, 0)}],
		[6, {"dy": 0.24, "sy": 1.14, "pr": V(-6, 0, 4)}, "o"],
		[12, {"dy": 0.0, "sy": 0.84, "pr": V(12, 0, 0)}, "i"],
		[18, {"dy": 0.24, "sy": 1.14, "pr": V(-6, 0, -4)}, "o"],
		[24, {"dy": 0.0, "sy": 0.84, "pr": V(12, 0, 0)}, "i"],
	], true, 1)
	o.run = A.clip(S, [
		[0, {"dy": 0.0, "sy": 0.78, "pr": V(18, 0, 0)}],
		[5, {"dy": 0.36, "sy": 1.18, "pr": V(8, 0, 6)}, "o"],
		[10, {"dy": 0.0, "sy": 0.78, "pr": V(18, 0, 0)}, "i"],
		[15, {"dy": 0.36, "sy": 1.18, "pr": V(8, 0, -6)}, "o"],
		[20, {"dy": 0.0, "sy": 0.78, "pr": V(18, 0, 0)}, "i"],
	], true, 1)
	o.dash = A.clip(S, [
		[0, {"dy": 0.0, "sy": 0.74, "pr": V(22, 0, 0)}],
		[5, {"dy": 0.38, "sy": 1.22, "pr": V(14, 0, 0)}, "x"],
		[12, {"dy": 0.02, "sy": 0.82, "pr": V(18, 0, 0)}, "o"],
	], false, 1)
	o.skid = A.clip(S, [[0, {"dy": 0.0, "sy": 0.84, "pr": V(-22, 0, 0)}], [12, {"dy": 0.0, "sy": 0.92, "pr": V(-14, 0, 0)}]], false, 1)
	o.crouch = A.clip(S, [[0, {"dy": 0.0, "sy": 0.68, "pr": V(10, 0, 0)}], [12, {"dy": 0.0, "sy": 0.66, "pr": V(12, 0, 0)}]], true, 1)
	o.squat = A.clip(S, [[0, {"dy": 0.0, "sy": 0.72, "pr": V(12, 0, 0)}], [4, {"dy": 0.0, "sy": 0.66, "pr": V(14, 0, 0)}]], false, 1)
	o.jump = A.clip(S, [[0, {"dy": 0.0, "sy": 1.26, "pr": V(-8, 0, 0)}], [10, {"dy": 0.0, "sy": 1.06, "pr": V(4, 0, 0)}], [24, {"dy": 0.0, "sy": 0.98, "pr": V(8, 0, 0)}]], false, 1)
	o.djump = A.clip(S, [[0, {"sy": 1.20, "fl": V(0, 0, 0)}], [14, {"sy": 1.05, "fl": V(360, 0, 0)}, "l"], [24, {"sy": 1.0, "fl": V(360, 0, 0)}]], false, 1)
	o.fall = A.clip(S, [[0, {"sy": 1.04, "pr": V(10, 0, 0)}], [18, {"sy": 1.08, "pr": V(14, 0, 0)}]], true, 1)
	o.land = A.clip(S, [[0, {"dy": 0.0, "sy": 0.70, "pr": V(10, 0, 0)}], [5, {"dy": 0.0, "sy": 1.06, "pr": V(-4, 0, 0)}, "o"], [10, {"dy": 0.0, "sy": 0.98, "pr": V(2, 0, 0)}]], false, 1)
	o.rollf = A.clip(S, [[0, {"dy": 0.04, "sy": 0.85, "fl": V(0, 0, 0)}], [16, {"dy": 0.14, "sy": 0.95, "fl": V(360, 0, 0)}, "l"], [24, {"dy": 0.0, "sy": 0.88, "fl": V(360, 0, 0)}]], false, 1)
	o.rollb = A.clip(S, [[0, {"dy": 0.04, "sy": 0.85, "fl": V(0, 0, 0)}], [16, {"dy": 0.14, "sy": 0.95, "fl": V(-360, 0, 0)}, "l"], [24, {"dy": 0.0, "sy": 0.88, "fl": V(-360, 0, 0)}]], false, 1)

	# ---- snappy bouncing normals (with instant jab3 recovery!)
	o.jab1 = {"sfx": [[3, "whoosh_s"]], "tr": [["RH", 3, 10]],
		"clip": A.clip(S, [[0, {"sy": 0.90}], [4, {"dy": 0.14, "p": V(0, 0, .24), "pr": V(18, 28, 0), "rh": V(.2, .1, 1.0), "sy": 1.12}, "x"], [10, {"dy": 0.0, "sy": 0.96}], [18, {}]], false, 1)}
	o.jab2 = {"sfx": [[3, "whoosh_s"]], "tr": [["LH", 3, 10]],
		"clip": A.clip(S, [[0, {"sy": 0.90}], [4, {"dy": 0.16, "p": V(0, 0, .28), "pr": V(18, -32, 0), "lh": V(.2, .1, 1.0), "sy": 1.14}, "x"], [11, {"dy": 0.0, "sy": 0.96}], [20, {}]], false, 1)}
	o.jab3 = {"sfx": [[4, "bite"], [5, "whoosh_m"]], "tr": [["HD", 4, 13], ["RH", 4, 13]], "vel": [[4, 5.0, null], [12, 0.0, null]],
		"clip": A.clip(S, [[0, {"sy": 0.78, "pr": V(-14, 0, 0)}], [6, {"dy": 0.28, "p": V(0, 0, .38), "pr": V(28, 0, 0), "rh": V(0, .1, 1.0), "lh": V(0, .1, 1.0), "sy": 1.24}, "x"], [13, {"dy": 0.0, "sy": 0.86}], [22, {}]], false, 1)}
	o.ftilt = {"sfx": [[4, "whoosh_m"]], "tr": [["RH", 4, 13]],
		"clip": A.clip(S, [[0, {"sy": 0.86, "pr": V(-16, 0, 0)}], [6, {"dy": 0.16, "p": V(0, 0, .36), "pr": V(26, 18, 0), "rh": V(0, .1, 1.0), "sy": 1.18}, "x"], [14, {"dy": 0.0, "sy": 0.92}], [26, {}]], false, 1)}
	o.utilt = {"sfx": [[3, "whoosh_m"]], "tr": [["HD", 3, 11]],
		"clip": A.clip(S, [[0, {"sy": 0.72}], [5, {"dy": 0.42, "pr": V(-18, 0, 0), "lh": V(0, .95, .2), "rh": V(0, .95, .2), "sy": 1.30}, "x"], [12, {"dy": 0.08, "sy": 0.94}], [22, {}]], false, 1)}
	o.dtilt = {"sfx": [[4, "whoosh_m"]], "tr": [["RH", 4, 12]],
		"clip": A.clip(S, [[0, {"sy": 0.68}], [6, {"dy": 0.0, "p": V(0, 0, .34), "pr": V(32, 22, 0), "rh": V(0, -.3, 1.0), "sy": 0.74}, "x"], [14, {"sy": 0.88}], [24, {}]], false, 1)}
	o.dashatk = {"sfx": [[4, "whoosh_h"]], "tr": [["CH", 5, 18]], "vel": [[4, 12.6, 2.2], [18, 3.0, null]],
		"clip": A.clip(S, [[0, {"sy": 0.82, "fl": V(0, 0, 0)}], [6, {"dy": 0.24, "sy": 1.08, "fl": V(120, 0, 0)}, "x"], [18, {"dy": 0.16, "sy": 1.02, "fl": V(360, 0, 0)}, "l"], [30, {"dy": 0.0, "sy": 0.86, "fl": V(360, 0, 0)}]], false, 1)}

	# ---- unique smashes (planted in place, glowing hot, crisp IASA)
	# fsmash: Burnt-Crust Battering Ram
	o.fsmash = {"hold": 11, "smash": true, "iasa": 22, "toast_heat": [4, 22], "sfx": [[12, "whoosh_h"], [14, "bonk"]], "tr": [["RH", 12, 22], ["HD", 12, 22]],
		"clip": A.clip(S, [[0, {}], [11, {"dy": 0.0, "p": V(0, 0, -.20), "pr": V(-24, -20, 0), "sy": 0.76}, "o"], [15, {"dy": 0.16, "p": V(0, 0, .42), "pr": V(34, 16, 0), "rh": V(0, .1, 1.05), "sy": 1.24}, "x"], [24, {"dy": 0.0, "sy": 0.90}], [40, {}]], false, 2)}
	# usmash: Toaster Pop-Up Uppercut!
	o.usmash = {"hold": 9, "smash": true, "iasa": 20, "toast_heat": [2, 20], "sfx": [[10, "click"], [11, "whoosh_h"]], "tr": [["HD", 10, 20]],
		"clip": A.clip(S, [[0, {}], [9, {"dy": 0.0, "sy": 0.64, "pr": V(8, 0, 0)}, "o"], [13, {"dy": 0.68, "sy": 1.38, "pr": V(-14, 0, 0), "lh": V(0, 1.0, .1), "rh": V(0, 1.0, .1)}, "x"], [22, {"dy": 0.10, "sy": 0.92}], [36, {"dy": 0.0, "sy": 1.0}]], false, 2)}
	# dsmash: Butter-Side-Down Slam!
	o.dsmash = {"hold": 9, "smash": true, "iasa": 23, "quake_at": 14, "sfx": [[10, "whoosh_h"], [14, "thud"]], "tr": [["CH", 10, 22], ["RH", 10, 22], ["LH", 10, 22]],
		"clip": A.clip(S, [[0, {}], [9, {"dy": 0.34, "sy": 0.86, "fl": V(0, 0, 0)}, "o"], [14, {"dy": 0.0, "sy": 0.66, "fl": V(90, 0, 0), "lh": V(.95, 0, 0), "rh": V(.95, 0, 0)}, "x"], [24, {"dy": 0.12, "sy": 1.08, "fl": V(0, 0, 0)}], [38, {"dy": 0.0, "sy": 1.0}]], false, 2)}

	# ---- bouncy aerials
	o.nair = {"land": 8, "air": true, "sfx": [[4, "whoosh_m"]], "tr": [["CH", 4, 22]],
		"clip": A.clip(S, [[0, {"fl": V(0, 0, 0)}], [6, {"fl": V(0, 120, 0), "sy": 1.08}, "x"], [22, {"fl": V(0, 720, 0), "sy": 1.0}, "l"], [34, {"fl": V(0, 720, 0)}]], false, 1)}
	o.fair = {"land": 10, "air": true, "sfx": [[6, "whoosh_h"]], "tr": [["RH", 6, 16]],
		"clip": A.clip(S, [[0, {"pr": V(-22, 0, 0), "sy": 0.90}], [8, {"pr": V(42, 18, 0), "rh": V(0, .1, 1.0), "sy": 1.22}, "x"], [18, {"pr": V(12, 0, 0), "sy": 1.0}], [32, {}]], false, 1)}
	o.bair = {"land": 10, "air": true, "back": true, "sfx": [[5, "whoosh_m"]], "tr": [["RH", 5, 14]],
		"clip": A.clip(S, [[0, {"pr": V(18, 0, 0)}], [7, {"pr": V(-38, -24, 0), "rh": V(.3, 0, -.95), "sy": 1.18}, "x"], [16, {"sy": 1.0}], [30, {}]], false, 1)}
	o.uair = {"land": 5, "air": true, "sfx": [[3, "whoosh_m"]], "tr": [["HD", 4, 12]],
		"clip": A.clip(S, [[0, {"sy": 0.86}], [6, {"pr": V(-28, 0, 0), "rh": V(0, 1.0, .1), "sy": 1.28, "fl": V(-360, 0, 0)}, "x"], [14, {"fl": V(-360, 0, 0), "sy": 1.0}], [24, {"fl": V(-360, 0, 0)}]], false, 1)}
	o.dair = {"land": 14, "air": true, "boom": true, "sfx": [[8, "whoosh_h"], [11, "thud"]], "tr": [["PE", 9, 24]], "vel": [[2, 0.0, 5.5], [10, 0.4, -20.5]],
		"clip": A.clip(S, [[0, {"fl": V(0, 0, 0)}], [8, {"fl": V(180, 0, 0), "sy": 1.12}, "o"], [12, {"fl": V(180, 0, 0), "sy": 1.22}, "x"], [28, {"fl": V(180, 0, 0)}], [38, {"fl": V(360, 0, 0), "sy": 1.0}]], false, 1)}

	# ---- 100% unique specials (B/X)
	# Neutral B: Crouton Spit (bouncing crispy crouton/crumb projectile, no auto-lock!)
	o.neutral = {"any": true, "land": 8, "proj": [10, "toast_crumb"], "sfx": [[4, "bite"], [10, "whoosh_m"]],
		"clip": A.clip(S, [[0, {"sy": 0.84, "pr": V(-14, 0, 0)}], [6, {"sy": 0.78, "pr": V(-20, 0, 0)}, "o"], [10, {"dy": 0.14, "sy": 1.18, "pr": V(18, 0, 0), "p": V(0, 0, .18)}, "x"], [18, {"dy": 0.0, "sy": 0.94}], [28, {}]], false, 1)}
	# Side B: Rolling Pinwheel Toast (spins forward rapidly like a bouncing toast wheel!)
	o.sspec = {"any": true, "land": 10, "sfx": [[4, "whoosh_h"], [12, "whoosh_m"]], "tr": [["CH", 6, 22]], "vel": [[6, 14.2, 2.8], [22, 3.5, null]],
		"clip": A.clip(S, [[0, {"sy": 0.78, "fl": V(0, 0, 0)}], [6, {"dy": 0.18, "sy": 1.04, "fl": V(120, 0, 0)}, "x"], [22, {"dy": 0.22, "sy": 1.04, "fl": V(720, 0, 0)}, "l"], [32, {"dy": 0.0, "sy": 0.90, "fl": V(720, 0, 0)}]], false, 1)}
	# Up B: Toaster Spring Eject! (glows bright orange-hot like a toaster, DING!, rockets skyward!)
	o.rise = {"land": 18, "air": true, "helpless": true, "inv": [1, 6], "toast_heat": [0, 28], "toast_eject": [6, 26], "sfx": [[2, "charge"], [6, "click"], [6, "whoosh_h"]], "tr": [["HD", 6, 26], ["CH", 6, 26]], "vel": [[6, null, 26.2]],
		"clip": A.clip(S, [[0, {"sy": 0.74}], [5, {"sy": 0.62, "pr": V(8, 0, 0)}, "o"], [8, {"sy": 1.42, "pr": V(-10, 0, 0), "fl": V(0, 90, 0)}, "x"], [26, {"sy": 1.10, "fl": V(0, 720, 0)}, "l"], [42, {"sy": 1.0, "fl": V(0, 720, 0)}]], false, 1)}
	# Down B: Melted Butter Bounce-Slam (dives down, butter-quake splat, springs right back up!)
	o.dspec = {"any": true, "land": 10, "quake_at": 13, "butter_slam": 13, "sfx": [[4, "whoosh_h"], [13, "splat"], [13, "quake"]], "tr": [["PE", 8, 18]], "vel": [[2, 0.0, 7.5], [9, 0.0, -21.0], [15, 0.0, 9.5]],
		"clip": A.clip(S, [[0, {"sy": 1.15}], [6, {"dy": 0.35, "sy": 1.24, "fl": V(180, 0, 0)}, "o"], [13, {"dy": 0.0, "sy": 0.62, "fl": V(0, 0, 0)}, "x"], [20, {"dy": 0.30, "sy": 1.20}], [32, {"dy": 0.0, "sy": 1.0}]], false, 1)}

	# ---- taunt & win: happy rapid bounce & spin!
	o.taunt = A.clip(S, [[0, {"dy": 0.0, "sy": 0.80}], [6, {"dy": 0.36, "sy": 1.22, "fl": V(0, 180, 0)}, "o"], [12, {"dy": 0.0, "sy": 0.78, "fl": V(0, 360, 0)}], [18, {"dy": 0.36, "sy": 1.22, "fl": V(0, 360, 0)}, "o"], [24, {"dy": 0.0, "sy": 0.84, "fl": V(0, 360, 0)}], [32, {"dy": 0.0, "sy": 1.0, "fl": V(0, 360, 0)}]], false, 3)
	o.win = A.clip(S, [[0, {"dy": 0.0, "sy": 0.82}], [10, {"dy": 0.44, "sy": 1.24, "fl": V(0, 360, 0)}, "b"], [20, {"dy": 0.0, "sy": 0.78, "fl": V(0, 360, 0)}], [30, {"dy": 0.32, "sy": 1.18, "fl": V(0, 360, 0)}], [42, {"dy": 0.0, "sy": 0.96, "fl": V(0, 360, 0)}]], false, 4)
	o.lose = A.clip(S, [[0, {"dy": 0.0, "sy": 0.72, "pr": V(28, 0, 0)}], [24, {"dy": 0.0, "sy": 0.68, "pr": V(36, 0, 0)}]], true, 4)

	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("freshtoast2", m)
	return o
