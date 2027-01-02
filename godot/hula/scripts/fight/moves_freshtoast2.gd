extends RefCounted
# freshtoast2 (Toast Squirrel): legless bouncing slice of angry toast.
# Crumb class (featherweight): the lightest fighter (weight 68), fast and slippery, springs like a toaster.
#   Jumps: 2-frame toaster squat, spring-pop full hop, Butter Flip double jump (backflip + crumb burst), fluttering fall.
#   Specials: Neutral B Crouton Cannon, Side B Rolling Pinwheel Toast,
#             Up B Toaster Spring Eject (enters a steerable GLIDE after the launch), Down B Melted Butter Bounce-Slam.
#   Normals: all body-based (crust, corners, whole-slice spins) with explicit hb windows (see tools/quickrig/frames.py).
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Jm = preload("res://scripts/fight/moves_jake.gd")
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

const STATS := {
	"weight": 62.0, "walk": 3.8, "run": 14.2, "dash": 15.2, "air": 9.0, "air_acc": 52.0,
	"fric": 40.0, "grav": 39.0, "jump": 20.2, "hop": 13.8, "djump": 19.6,
	"fall": 12.0, "ffall": 21.0, "stride": 2.1, "power": 0.88, "squat": 2.0,
	"getup": 20.0, "voice": 1.18, "scale": 1.25, "h": 1.48, "w": 0.56,
}

static func clips() -> Dictionary:
	var o: Dictionary = Jm.clips(true, false)
	for k in ["gun", "gunair", "guns2", "rocket", "trap", "lace"]: o.erase(k)
	var S := Jm.stance()

	# ---- legless bouncing locomotion (hops + squash & stretch)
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
		[0, {"dy": 0.0, "sy": 0.80, "pr": V(16, 0, 0)}],
		[5, {"dy": 0.36, "sy": 1.18, "pr": V(8, 0, 6)}, "o"],
		[10, {"dy": 0.0, "sy": 0.80, "pr": V(16, 0, 0)}, "i"],
		[15, {"dy": 0.36, "sy": 1.18, "pr": V(8, 0, -6)}, "o"],
		[20, {"dy": 0.0, "sy": 0.80, "pr": V(16, 0, 0)}, "i"],
	], true, 1)
	o.dash = A.clip(S, [
		[0, {"dy": 0.0, "sy": 0.74, "pr": V(22, 0, 0)}],
		[5, {"dy": 0.38, "sy": 1.22, "pr": V(14, 0, 0)}, "x"],
		[12, {"dy": 0.02, "sy": 0.82, "pr": V(18, 0, 0)}, "o"],
	], false, 1)
	o.skid = A.clip(S, [[0, {"dy": 0.0, "sy": 0.84, "pr": V(-22, 0, 0)}], [12, {"dy": 0.0, "sy": 0.92, "pr": V(-14, 0, 0)}]], false, 1)
	o.crouch = A.clip(S, [[0, {"dy": 0.0, "sy": 0.68, "pr": V(10, 0, 0)}], [12, {"dy": 0.0, "sy": 0.66, "pr": V(12, 0, 0)}]], true, 1)

	# ---- jumps: toaster squat (2f pop), spring launch, Butter Flip double jump, flute-fall, crisp squash landing
	o.squat = A.clip(S, [[0, {"dy": 0.0, "sy": 0.86, "pr": V(4, 0, 0)}], [2, {"dy": 0.0, "sy": 0.64, "pr": V(8, 0, 0)}]], false, 1)
	o.jump = A.clip(S, [[0, {"dy": 0.0, "sy": 1.42, "pr": V(-8, 0, 0)}], [7, {"dy": 0.0, "sy": 1.10, "pr": V(2, 0, 0)}], [20, {"dy": 0.0, "sy": 1.0, "pr": V(6, 0, 0)}]], false, 1)
	o.djump = A.clip(S, [[0, {"sy": 1.24, "fl": V(0, 0, 0)}], [16, {"sy": 1.04, "fl": V(-360, 0, 0)}, "l"], [26, {"sy": 1.0, "fl": V(-360, 0, 0)}]], false, 1)
	o.fall = A.clip(S, [[0, {"sy": 1.05, "pr": V(10, 0, 0)}], [14, {"sy": 1.02, "pr": V(4, 0, 4)}], [28, {"sy": 1.05, "pr": V(10, 0, 0)}], [42, {"sy": 1.02, "pr": V(4, 0, -4)}]], true, 1)
	o.land = A.clip(S, [[0, {"dy": 0.0, "sy": 0.68, "pr": V(10, 0, 0)}], [5, {"dy": 0.0, "sy": 1.08, "pr": V(-4, 0, 0)}, "o"], [10, {"dy": 0.0, "sy": 0.98, "pr": V(2, 0, 0)}]], false, 1)
	o.rollf = A.clip(S, [[0, {"dy": 0.04, "sy": 0.85, "fl": V(0, 0, 0)}], [16, {"dy": 0.14, "sy": 0.95, "fl": V(360, 0, 0)}, "l"], [24, {"dy": 0.0, "sy": 0.88, "fl": V(360, 0, 0)}]], false, 1)
	o.rollb = A.clip(S, [[0, {"dy": 0.04, "sy": 0.85, "fl": V(0, 0, 0)}], [16, {"dy": 0.14, "sy": 0.95, "fl": V(-360, 0, 0)}, "l"], [24, {"dy": 0.0, "sy": 0.88, "fl": V(-360, 0, 0)}]], false, 1)
	# glide: spread flat like a buttered glider, cheeks out like wings, gentle rocking; looped while states/glide.gd runs
	o.glide = A.clip(S, [
		[0, {"fl": V(58, 0, 0), "sy": 1.16, "pr": V(0, 0, 0), "lh": V(0.9, 0.25, 0.05), "rh": V(0.9, 0.25, 0.05)}],
		[14, {"fl": V(64, 0, 4), "sy": 1.08, "lh": V(0.75, 0.35, 0.05), "rh": V(0.75, 0.35, 0.05)}, "s"],
		[28, {"fl": V(58, 0, 0), "sy": 1.16, "lh": V(0.9, 0.25, 0.05), "rh": V(0.9, 0.25, 0.05)}, "s"],
		[42, {"fl": V(64, 0, -4), "sy": 1.08, "lh": V(0.75, 0.35, 0.05), "rh": V(0.75, 0.35, 0.05)}, "s"],
	], true, 3)

	# ---- snappy bouncing normals (hb windows: tools/quickrig/frames.py reads them; attacks/freshtoast2 has the stats)
	# jab1: right-corner croust jab
	o.jab1 = {"hb": [[3, 6]], "sfx": [[3, "whoosh_s"]], "tr": [["RH", 3, 8]],
		"clip": A.clip(S, [[0, {"sy": 0.92, "pr": V(-6, 0, 0)}], [3, {"dy": 0.08, "p": V(0, 0, .16), "pr": V(10, 22, 0), "rh": V(.1, .1, 1.0), "sy": 1.08}, "x"], [8, {"dy": 0.0, "p": V(0, 0, 0), "pr": V(0, 0, 0), "sy": 0.96}], [16, {}]], false, 1)}
	# jab2: left-corner crumb jab
	o.jab2 = {"hb": [[3, 6]], "sfx": [[3, "whoosh_s"]], "tr": [["LH", 3, 8]],
		"clip": A.clip(S, [[0, {"sy": 0.92, "pr": V(-6, 0, 0)}], [3, {"dy": 0.08, "p": V(0, 0, .18), "pr": V(10, -24, 0), "lh": V(.1, .1, 1.0), "sy": 1.10}, "x"], [9, {"dy": 0.0, "p": V(0, 0, 0), "pr": V(0, 0, 0), "sy": 0.96}], [18, {}]], false, 1)}
	# jab3: crust headbutt finisher
	o.jab3 = {"hb": [[4, 8]], "sfx": [[4, "bite"], [5, "whoosh_m"]], "tr": [["HD", 4, 12], ["RH", 4, 12]], "vel": [[4, 4.0, null], [11, 0.0, null]],
		"clip": A.clip(S, [[0, {"sy": 0.80, "pr": V(-16, 0, 0)}], [5, {"dy": 0.22, "p": V(0, 0, .34), "pr": V(30, 0, 0), "rh": V(0, .1, 1.0), "lh": V(0, .1, 1.0), "sy": 1.24}, "x"], [12, {"dy": 0.0, "p": V(0, 0, 0), "sy": 0.88}], [24, {}]], false, 1)}
	# ftilt: buttered backhand (right corner swing)
	o.ftilt = {"hb": [[5, 9]], "sfx": [[5, "whoosh_m"]], "tr": [["RH", 5, 12]],
		"clip": A.clip(S, [[0, {"sy": 0.86, "pr": V(-16, 0, 0)}], [6, {"dy": 0.14, "p": V(0, 0, .34), "pr": V(24, 20, 0), "rh": V(0, .1, 1.0), "sy": 1.18}, "x"], [14, {"dy": 0.0, "p": V(0, 0, 0), "sy": 0.92}], [26, {}]], false, 1)}
	# utilt: toaster pop-up (top crust uppercut)
	o.utilt = {"hb": [[4, 10]], "sfx": [[3, "click"], [4, "whoosh_m"]], "tr": [["HD", 4, 11]],
		"clip": A.clip(S, [[0, {"sy": 0.72}], [4, {"dy": 0.40, "pr": V(-16, 0, 0), "lh": V(0, .95, .2), "rh": V(0, .95, .2), "sy": 1.30}, "x"], [11, {"dy": 0.08, "sy": 0.94}], [22, {}]], false, 1)}
	# dtilt: stale crust poke along the floor
	o.dtilt = {"hb": [[4, 8]], "sfx": [[4, "whoosh_m"]], "tr": [["PE", 4, 11], ["RH", 4, 11]],
		"clip": A.clip(S, [[0, {"sy": 0.68}], [5, {"dy": 0.0, "p": V(0, 0, .32), "pr": V(32, 16, 0), "rh": V(.1, -.3, 1.0), "sy": 0.74}, "x"], [13, {"sy": 0.88}], [22, {}]], false, 1)}
	# dashatk: butter slide (whole toast skids on its buttered side)
	o.dashatk = {"hb": [[5, 12]], "sfx": [[5, "whoosh_h"]], "tr": [["CH", 5, 16]], "vel": [[5, 12.8, 2.4], [16, 3.0, null]],
		"clip": A.clip(S, [[0, {"sy": 0.82, "fl": V(0, 0, 0)}], [6, {"dy": 0.18, "sy": 1.06, "fl": V(40, 0, 0)}, "x"], [16, {"dy": 0.10, "sy": 1.02, "fl": V(70, 0, 0)}, "l"], [30, {"dy": 0.0, "sy": 0.86, "fl": V(0, 0, 0)}]], false, 1)}

	# ---- smashes: chargeable, glowing hot, crisp IASA
	# fsmash: Burnt-Crust Battering Ram
	o.fsmash = {"hb": [[11, 15]], "hold": 10, "smash": true, "iasa": 22, "toast_heat": [3, 20], "sfx": [[11, "whoosh_h"], [13, "bonk"]], "tr": [["HD", 11, 20], ["RH", 11, 20]],
		"clip": A.clip(S, [[0, {}], [10, {"dy": 0.0, "p": V(0, 0, -.18), "pr": V(-24, -18, 0), "sy": 0.74}, "o"], [14, {"dy": 0.14, "p": V(0, 0, .42), "pr": V(32, 12, 0), "rh": V(0, .1, 1.05), "sy": 1.26}, "x"], [22, {"dy": 0.0, "p": V(0, 0, 0), "sy": 0.90}], [36, {}]], false, 2)}
	# usmash: Toaster Pop-Up Uppercut
	o.usmash = {"hb": [[10, 15]], "hold": 9, "smash": true, "iasa": 20, "toast_heat": [2, 18], "sfx": [[10, "click"], [11, "whoosh_h"]], "tr": [["HD", 10, 19]],
		"clip": A.clip(S, [[0, {}], [9, {"dy": 0.0, "sy": 0.64, "pr": V(8, 0, 0)}, "o"], [13, {"dy": 0.62, "sy": 1.38, "pr": V(-14, 0, 0), "lh": V(0, 1.0, .1), "rh": V(0, 1.0, .1)}, "x"], [22, {"dy": 0.10, "sy": 0.92}], [34, {"dy": 0.0, "sy": 1.0}]], false, 2)}
	# dsmash: Butter-Side-Down Slam (pancake spin, hits both sides)
	o.dsmash = {"hb": [[11, 16]], "hold": 9, "smash": true, "iasa": 24, "quake_at": 14, "butter_slam": 14, "sfx": [[10, "whoosh_h"], [14, "thud"]], "tr": [["CH", 10, 20], ["RH", 10, 20], ["LH", 10, 20]],
		"clip": A.clip(S, [[0, {}], [9, {"dy": 0.30, "sy": 0.86, "fl": V(0, 0, 0)}, "o"], [14, {"dy": 0.0, "sy": 0.64, "fl": V(0, 180, 0), "lh": V(.95, 0, 0), "rh": V(.95, 0, 0)}, "x"], [24, {"dy": 0.10, "sy": 1.06, "fl": V(0, 180, 0)}], [38, {"dy": 0.0, "sy": 1.0, "fl": V(0, 360, 0)}]], false, 2)}

	# ---- bouncy aerials
	# nair: Crumb Cyclone (two hits, both sides)
	o.nair = {"hb": [[4, 8], [14, 19]], "land": 8, "air": true, "sfx": [[4, "whoosh_m"], [14, "whoosh_m"]], "tr": [["CH", 4, 22]],
		"clip": A.clip(S, [[0, {"fl": V(0, 0, 0), "sy": 1.0}], [6, {"fl": V(0, 180, 0), "sy": 1.10}, "x"], [18, {"fl": V(0, 540, 0), "sy": 1.06}, "l"], [32, {"fl": V(0, 720, 0), "sy": 1.0}]], false, 1)}
	# fair: Hot Crust Chop (overhead forward swing with the right corner)
	o.fair = {"hb": [[7, 12]], "land": 12, "air": true, "sfx": [[7, "whoosh_h"]], "tr": [["RH", 7, 16], ["HD", 7, 16]],
		"clip": A.clip(S, [[0, {"pr": V(-22, 0, 0), "sy": 0.90}], [8, {"pr": V(40, 16, 0), "rh": V(0, .1, 1.0), "sy": 1.22}, "x"], [18, {"pr": V(12, 0, 0), "sy": 1.0}], [30, {}]], false, 1)}
	# bair: Burnt Backcrust (rear body check behind him)
	o.bair = {"hb": [[6, 11]], "land": 10, "air": true, "back": true, "sfx": [[6, "whoosh_m"]], "tr": [["CH", 6, 14]],
		"clip": A.clip(S, [[0, {"pr": V(18, 0, 0)}], [7, {"pr": V(-34, -18, 0), "sy": 1.18}, "x"], [16, {"sy": 1.0}], [28, {}]], false, 1)}
	# uair: Butter Flip Uppercut (backflip into top crust)
	o.uair = {"hb": [[4, 9]], "land": 5, "air": true, "sfx": [[4, "whoosh_m"]], "tr": [["HD", 4, 11]],
		"clip": A.clip(S, [[0, {"sy": 0.86}], [6, {"pr": V(-26, 0, 0), "rh": V(0, 1.0, .1), "sy": 1.28, "fl": V(-360, 0, 0)}, "x"], [14, {"fl": V(-360, 0, 0), "sy": 1.0}], [22, {"fl": V(-360, 0, 0)}]], false, 1)}
	# dair: Toaster Stomp (upside-down meteor stomp with the bottom crust)
	o.dair = {"hb": [[9, 15]], "land": 14, "air": true, "boom": true, "sfx": [[9, "whoosh_h"], [11, "thud"]], "tr": [["PE", 9, 20]], "vel": [[2, 0.0, 5.5], [10, 0.4, -20.5]],
		"clip": A.clip(S, [[0, {"fl": V(0, 0, 0)}], [8, {"fl": V(180, 0, 0), "sy": 1.12}, "o"], [12, {"fl": V(180, 0, 0), "sy": 1.22}, "x"], [26, {"fl": V(180, 0, 0)}], [36, {"fl": V(360, 0, 0), "sy": 1.0}]], false, 1)}

	# ---- 100% unique specials (B/X)
	# Neutral B: Crouton Cannon (spits a hot bouncing crouton)
	o.neutral = {"any": true, "land": 8, "proj": [10, "toast_crumb"], "sfx": [[4, "bite"], [10, "whoosh_m"]],
		"clip": A.clip(S, [[0, {"sy": 0.84, "pr": V(-14, 0, 0)}], [6, {"sy": 0.78, "pr": V(-20, 0, 0)}, "o"], [10, {"dy": 0.14, "sy": 1.18, "pr": V(18, 0, 0), "p": V(0, 0, .18)}, "x"], [18, {"dy": 0.0, "sy": 0.94}], [28, {}]], false, 1)}
	# Side B: Rolling Pinwheel Toast (spins forward like a bouncing toast wheel)
	o.sspec = {"hb": [[5, 20]], "any": true, "land": 10, "sfx": [[4, "whoosh_h"], [12, "whoosh_m"]], "tr": [["CH", 5, 20]], "vel": [[6, 15.2, 2.6], [20, 3.0, null]],
		"clip": A.clip(S, [[0, {"sy": 0.78, "fl": V(0, 0, 0)}], [6, {"dy": 0.18, "sy": 1.04, "fl": V(120, 0, 0)}, "x"], [20, {"dy": 0.22, "sy": 1.04, "fl": V(720, 0, 0)}, "l"], [34, {"dy": 0.0, "sy": 0.90, "fl": V(720, 0, 0)}]], false, 1)}
	# Up B: Toaster Spring Eject! (pops skyward like a toaster; once the launch ends he GLIDES: states/glide.gd)
	o.rise = {"hb": [[6, 22]], "air": true, "helpless": true, "inv": [1, 6], "toast_heat": [0, 28], "toast_eject": [6, 26],
		"glide": {"len": 75, "fall": 3.2, "speed": 9.5, "acc": 70.0, "min": 5.0},
		"sfx": [[2, "charge"], [6, "click"], [6, "whoosh_h"]], "tr": [["HD", 6, 26], ["CH", 6, 26]], "vel": [[6, null, 26.2]],
		"clip": A.clip(S, [[0, {"sy": 0.74}], [5, {"sy": 0.62, "pr": V(8, 0, 0)}, "o"], [8, {"sy": 1.42, "pr": V(-10, 0, 0), "fl": V(0, 90, 0)}, "x"], [26, {"sy": 1.10, "fl": V(0, 720, 0)}, "l"], [42, {"sy": 1.0, "fl": V(0, 720, 0)}]], false, 1)}
	# Down B: Melted Butter Bounce-Slam (hop, butter slam + quake, springs back up)
	o.dspec = {"hb": [[8, 14]], "any": true, "land": 10, "quake_at": 13, "butter_slam": 13, "sfx": [[4, "whoosh_h"], [13, "splat"], [13, "quake"]], "tr": [["PE", 8, 18]], "vel": [[2, 0.0, 7.5], [9, 0.0, -21.0], [15, 0.0, 9.5]],
		"clip": A.clip(S, [[0, {"sy": 1.15}], [6, {"dy": 0.35, "sy": 1.24, "fl": V(180, 0, 0)}, "o"], [13, {"dy": 0.0, "sy": 0.62, "fl": V(0, 0, 0)}, "x"], [20, {"dy": 0.30, "sy": 1.20}], [32, {"dy": 0.0, "sy": 1.0}]], false, 1)}

	# ---- taunt & win: happy rapid bounce & spin!
	o.taunt = A.clip(S, [[0, {"dy": 0.0, "sy": 0.80}], [6, {"dy": 0.36, "sy": 1.22, "fl": V(0, 180, 0)}, "o"], [12, {"dy": 0.0, "sy": 0.78, "fl": V(0, 360, 0)}], [18, {"dy": 0.36, "sy": 1.22, "fl": V(0, 360, 0)}, "o"], [24, {"dy": 0.0, "sy": 0.84, "fl": V(0, 360, 0)}], [32, {"dy": 0.0, "sy": 1.0, "fl": V(0, 360, 0)}]], false, 3)
	o.win = A.clip(S, [[0, {"dy": 0.0, "sy": 0.82}], [10, {"dy": 0.44, "sy": 1.24, "fl": V(0, 360, 0)}, "b"], [20, {"dy": 0.0, "sy": 0.78, "fl": V(0, 360, 0)}], [30, {"dy": 0.32, "sy": 1.18, "fl": V(0, 360, 0)}], [42, {"dy": 0.0, "sy": 0.96, "fl": V(0, 360, 0)}]], false, 4)
	o.lose = A.clip(S, [[0, {"dy": 0.0, "sy": 0.72, "pr": V(28, 0, 0)}], [24, {"dy": 0.0, "sy": 0.68, "pr": V(36, 0, 0)}]], true, 4)

	for m in o:
		if o[m] is Dictionary and o[m].has("clip"): o[m]["hit"] = AttackData.of("freshtoast2", m)
	return o
