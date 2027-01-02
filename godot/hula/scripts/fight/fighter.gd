extends CharacterBody3D
# One fighter (fighter.tscn): movement, damage and stocks, the damage calculator, and the things every state shares.
# What he does in a state is in states/, run by the StateMachine child. He is moved by hand on the z = 0 plane at a
# fixed 60 steps a second (every number of frames is a 60th), so a fight plays the same on any phone.
const A = preload("res://scripts/fight/anim.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")
const Grab = preload("res://scripts/fight/grips.gd")
const Roster = preload("res://scripts/fight/roster.gd")
const DT := 1.0 / 60.0
const SMASH_AT := 0.55          # the stick pushed over this far turns an attack into a smash

# what the player (pad.gd) or the computer (brain.gd) wants this frame
class Cmd:
	# crisp, separate input buffers: attacks 3-5 frames, a little longer for jump/special/drop
	const BUF := 4
	const FRAMES := {"attack": 4, "smash": 4, "special": 5, "grab": 4, "gun": 4, "jump": 5, "dodge": 3, "power": 3, "taunt": 3, "drop": 5}
	var stick := Vector2.ZERO      # y up
	var smash := Vector2.ZERO      # the smash stick or the dragged smash button, y up; zero = let go
	var aim := Vector2.ZERO        # where the smash stick pointed when it was pressed; zero = use the stick
	var dash := 99                 # frames since the stick was thrown the same way twice
	var held := {}
	var buf := {}                  # action -> frames since pressed
	var last := {}                 # the same, but not used up by acting on it
	var gap := 999                 # frames between the last two shield presses (tech and V-cancel lock-out)
	var flick := 99                # frames since the stick was thrown to its edge
	var snap := 99                 # frames since the stick was hit hard (from rest to full at once)
	var full := true               # a fully pushed stick turns an attack into a smash
	var by_flick := false
	var tap_jump := false          # true when buffered jump came from stick-up tapjump rather than a Jump button
	var rstick := false            # the smash stick is held down (it smashes, but unlike a smash button it never charges)
	func press(a: String) -> void:
		if a == "dodge": gap = int(last.get(a, 999))
		buf[a] = 0; last[a] = 0; held[a] = true
	func age() -> void:
		flick += 1; dash += 1; snap += 1
		for a in buf: buf[a] += 1
		for a in last: last[a] += 1
	func _window(a: String, n: int) -> int:
		return n if n >= 0 else int(FRAMES.get(a, BUF))
	func take(a: String, n := -1) -> bool:
		if int(buf.get(a, 99)) <= _window(a, n): buf[a] = 99; return true
		return false
	func peek(a: String, n := -1) -> bool: return int(buf.get(a, 99)) <= _window(a, n)
	func down(a: String) -> bool: return bool(held.get(a, false))

@onready var machine: Node = $StateMachine
@onready var frames: AnimationPlayer = $FrameData      # keys the hitbox shapes and the end of each move
@onready var hitbox: Area3D = $Hitbox
@onready var hurtbox: Area3D = $Hurtbox
var move_over := false          # FrameData sets this on the move's last frame
var L                          # the level: stage, fx, sound
var who := "hero"
var slot := 0                   # his place in level.fighters
var seat := 0                   # the player number, from 0
var team := 0
var human := false              # somebody is holding a controller
var skin := 0                   # which colour he wears
var lives := 3                  # what he starts with
var tough := 1.0                # knockback is divided by this
var hit_by = null               # who hit him last...
var hit_t := 0.0                # ...and when
var rig
var foe
var C: Dictionary
var ST: Dictionary
var moves_script = null         # his moves_*.gd script
var clip_swap := {}             # move key -> other move key while in an alternate form (Mama after the birth)
var cmd := Cmd.new()
var pos := Vector2.ZERO
var vel := Vector2.ZERO
var push := Vector2.ZERO        # knockback, kept apart from his own movement so it can fade
var face := 1
var ground := true
var plat := 0
var st := "idle"
var f := 0.0                    # frames in this state
var clip := "idle"
var cf := 0.0                   # frame of the clip
var rate := 1.0
var haste_acc := 0.5              # part of an extra move frame earned so far (STATS "haste", see step)
var move := ""                  # the attack in progress
var mv: Dictionary = {}
var did := {}                   # hit ids already landed
var pct := 0.0
var stocks := 3
var meter := 0.0
var powered := 0.0              # frames of power left
var laced := 0.0                 # Jake: frames his shoes stay tied (30% quicker)...
var lace_cd := 0.0               # ...and frames until he can tie them again
var shield := 50.0
var inv := 0                    # frames he cannot be hit
var lag := 0                    # hit freeze
var shake := 0.0
var stun := 0.0
var jumps := 1
var used := {}                  # once-per-airtime moves
var helpless := false
var fast := false
var drop := 0                   # frames he falls through platforms
var ledge := 0                  # -1 left, 1 right while hanging
var ledge_cd := 0
var ledge_atk := false          # this climb ends in the ledge attack
var charge := 0.0
var reach := 0.5
var sdir := Vector2.RIGHT       # which way the charged smash goes
var landlag := 0.0
var jab_n := 0
var tech := 99
var coyote := 0
var combo_on = null              # who the run of hits is on
var combo := 0
var combo_t := 0
var dead_t := 0.0
var flips := 0                   # drawing only: turns he makes in the air after an up throw...
var flip_from := 0.0             # ...starting from this lean
var sink := 0.0                  # drawing only: lower than where he stands, for a back flat on the floor
var roll := 0.0                  # and how far the pair has rolled in an air throw
var flip_n := 1.0                # ...over this many frames
var pull := Vector2.ZERO         # where the held one was when caught or thrown, from here
var got := Vector2.ZERO          # how fast he was going when he caught them in the air
var drive := Vector2.ZERO        # the speed the hit he is landing passes on
var mask_lit := false            # the flash of this air dodge has been drawn
var techroll := false            # rolling out of a tech
var slam := false                # being driven into the floor by an air throw: he bounces off it, unless he techs
var jump_lock := 0               # frames without a double jump, after an air grab that found nobody
var airgrab := false             # grabbing, holding or throwing off the ground
var grip_was := {}               # where each hand last held on
var ledge_from := Vector2.ZERO      # where he was when he caught the edge
var trail_on := {}
var sweep := {}              # where each striking limb was a step ago
const DODGE_INV := 6         # frames a roll / air dodge cannot be hit
const SPOT_INV := 6          # frames a shield spot-dodge (down) cannot be hit
const DODGE_CD := 0          # Melee parity: no cooldown between dodges beyond the dodge's own frames
const TAP := 10              # the shield button let go this soon was a dodge
const DI_MAX := 0.26         # how far (radians) the stick bends a launch
# the advanced techniques (docs/FIGHT_MOVES.md), in frames
const PS_WINDOW := 6         # parry: raised or released this close to the hit
const PARRY_WHIFF := 0       # Melee parity: a shield release that does not parry gets no extra lockout
const WHIFF_LAG := 0         # Melee parity: no extra recovery for a missed attack
const LCANCEL := 7           # shield or grab this soon before landing halves an aerial's landing lag
const METEOR_WINDOW := 16    # jump this soon after a meteor smash to recover
const WAVE_LAG := 10         # landing out of an air dodge
const SLIDE := 34            # the wavedash slide
const WALL_JUMPS := 3        # per time in the air, each weaker than the last
const SDI := 0.28            # metres a tap of the stick shifts him during the hit freeze, at most SDI_MAX times
const SDI_MAX := 4
# a hit that more of the same move will follow (up specials, jabs): instead of all that, one quick dash the way the stick is thrown
const NUDGE := [0.42, 0.30, 0.18]      # metres on each frame of it
const JUGGLE := 6             # from this many hits in a row he gets heavier...
const JUGGLE_G := 0.18        # ...by this much of his weight for every one more
const JUGGLE_MAX := 2.6
const ASDI := 0.12           # and as far as the stick is held, as the freeze ends
# a hit dealt at speed takes some of that speed with it
const SWIFT := 6.0            # sideways: faster than this counts (a full run, a dash attack, full drift)...
const SWIFT_UP := 12.0        # ...and rising; falling counts only as a fast fall
const PASS_X := 0.35          # how much of it is passed on
const PASS_UP := 0.2
const PASS_DOWN := 0.75
const FLAT := .66            # how much lower his middle is when he lies on his back
const SLAM_UP := 16.0        # how he comes off the floor from an air slam...
const SLAM_STUN := 34.0      # ...and for how long he can do nothing about it
const TECH_WINDOW := 20      # tech: the shield pressed this soon before landing...
const MASK := 8.0             # frames of an air dodge before anything but his body shows which way it goes
const FEINT := 7              # a smash or a heavy special can still be jumped out of in this many frames; its sound and flash play all the same
const HEAVY := ["puke", "glob", "puddle", "rocket", "gun", "guns2", "gunair"]
const TECH_KEEP := 0.4       # a tech roll keeps this much of the speed he came down with, when he goes the same way...
const TECH_KEEP_MAX := 6.0
const TECH_ROLL_END := 20.0  # ...and it is over sooner: with the stick still held he comes out of it running
const PDASH := 15.0          # parry dash: a powershield, then the stick towards them. How fast...
const PDASH_END := 9.0       # ...how long...
const PDASH_IN := 16         # ...and how soon after the powershield it has to come
const TECH_LOCK := 40        # ...and not pressed already within this long
const DROP_LAG := 15.0       # letting go of the shield
const AUTO_END := 8          # an aerial landing this close to its end lands like nothing
const MASH := 4              # frames each input takes off a grab or a dizzy
const AERIALS := ["nair", "fair", "bair", "uair", "dair"]
const QUICKENED := ["ftilt", "utilt", "dtilt", "dashatk", "fsmash", "usmash", "dsmash", "nair", "fair", "bair", "uair", "dair"]
const HIT_CARRY := 0.25      # a sweetspotted aerial lets this much of the attacker's velocity drift him through the hitlag
const SLIDE_GRAB := 8        # first frames of a wavedash slide: a grab takes the whole slide with it, without friction
const SLIDE_LOCK := 25       # a missed sliding grab locks the shield and spot dodge this long
const SLAM_HOP := 7.0        # the small upward hop a down-throw slam leaves the thrower with
const CARRY_FRIC := 2.5      # m/s²: how slowly a jump keeps its grounded dash speed
const AIR_FRIC := 4.0        # m/s²: how slowly it bleeds off with no stick held
var dodge_cd := 0
var tap_guard := false
var perfect := 0
var run_dir := 0                # keeps running this way as long as the stick stays over, also after a jump
var back_run := false
var let_go := false
# drawing
var yaw := 1.2
var shown := PackedFloat32Array()
var snap := PackedFloat32Array()
var bt := 99.0
var bn := 1.0
var press4 := 0                 # a direction pressed this step: 1 right, -1 left, 2 up, -2 down
var dir_was := 0
var sidestep := false           # a dodge from the shield that steps to the side
var held_t := 0                 # how long he has had them, and how long he can
var hold_max := 0.0
var grab_cd := 0                # frames he cannot be grabbed again
var tdir := "f"                 # which throw
var spin := 0.0                 # drawing only: swung round during the back throw...
var depth := 0.0                # ...and the swung one passes behind
var ps := 0                      # frames left in which the shield just raised or released is a parry
var parry_open := 0              # frames a mistimed parry leaves him open (no shield)
var move_connected := false      # the current attack touched somebody (hit or shield)
var whiff_paid := false          # this move is confirmed to have whiffed
var whiff_extra := 0             # extra recovery frames owed by a whiff
var whiff_lag := 0               # extra whiff recovery frames still to serve
var whiff_end := 0.0             # frame of the move's last active hitbox
var had_active := false          # the hitbox has been live during this move
var hit_fall := false            # hit-fall queued during an aerial's hitlag
var hit_carry := Vector2.ZERO    # velocity carried through the hitlag of a sweetspotted aerial
var aerial_follow := false       # this aerial was cancelled into from another that had just hit
var aerial_cancel_req := false   # an aerial cancel asked for during the hitlag...
var aerial_cancel_dir := Vector2.ZERO      # ...and where the stick pointed
var slide := 0                   # frames of the long slide after a wavedash
var slide_f := 0                 # frames of it he has been free to act in
var slide_grab := false          # this grab took the whole slide with it: no friction
var guard_lock := 0              # frames his shield and spot dodge are locked out (missed sliding grab)
var queued_smash := Vector2.ZERO # a smash asked for during a dodge: it comes out the frame he is free
var meteor := 0                  # hit by a meteor smash: frames left to jump out of it
var dashgrab := false            # grabbed out of a dash: slower to recover
var pivot := false               # this dash is a change of direction
var lcancels := 0
var psc := 0                     # just powershielded: attack out of it at once
var sdrop := 0                   # frames the stick has been eased down in the shield
var angle := 0                   # a forward tilt or smash aimed up (1) or down (-1)
var moon := false                # moonwalking
var mw := 0                      # frames the stick has been eased back in this dash
var turned := false              # this dash began by turning round
var carry := 0.0                 # walking speed kept through that turn
var resets := 0                  # weak hits taken in a row on the floor
var sdi_n := 0
var sdi_was := 0
var string := false              # the hit he is frozen by has more behind it
var nudge := Vector2.ZERO        # which way he is slipping out of it...
var slaps := 0                   # how many of a mashed string of slaps he has taken in a row...
var slaps_t := -9.0              # ...and when the last one was
var nudge_n := -1                # ...and how far along he is; -1 = not yet
var hidden := false
var tap_jumped := false
var gut := 0.0                  # Jake: how fat the chili dogs have made him, 0..1. Slower on foot, in his moves and lower in his jumps; only his up special takes it off
var gut_to := 0.0               # ...and where that is heading: it goes on over a second and a half a bite, not at once
const BITES := 4                # chili dogs he has on him; one comes back every BITE_BACK steps (20 s)
const BITE_BACK := 1200.0
var bites := BITES
var bite_t := 0.0               # how far the next one is, in steps
var tar := 0.0                  # 0..1 how stuck / coated he is (chili, stink, mud): spd() runs slower, fades by itself
var spot := 0.0                 # 1.0 while he stands in his own spotlight (Jeff): a little faster and stronger in it
var hair := 0                   # Cam: furballs stuck to him, 0..3; the third brings the cat
var hair_t := 0.0               # steps of fur left before it falls off
var shirts := 3                 # Patrick: T-shirts loaded in the cannon
var shirt_t := 0.0              # steps until the next shirt is loaded
const SHIRTS := 3
const SHIRT_RELOAD := 150.0
var pat_charge := 0.0           # Patrick stored shit-throw charge (0..1), persists across roll cancels
var posed := []                  # what he was doing when he was last drawn
var front := 0.0                # 1 = turned to the camera
var stats := {"dealt": 0.0, "best": 0, "kos": 0, "smash": 0, "dodges": 0}
var vox_t := -9.0               # L.clock of the last hurt voice line (keeps rapid hits from spamming it)
var gift_to = null              # Mama side-B cry: she drew him in (states/gift.gd)
var gift_phase := ""            # "run" to her, then "offer" the cone
var gift_f := 0.0
var glide_t := 0.0              # frames left of a glide after an up special that carries "glide" (states/glide.gd)
var glide_cfg: Dictionary = {}  # its numbers: len, fall, speed, acc, min
var cheater := false            # secret lobby penalty: stole another human's coin and they never changed it back
var dunce: Node3D = null        # the big CHEATER dunce hat that hangs over his head on his first life

func setup(level, n: String, r, moves) -> void:      # call once he is in the tree
	L = level; who = n; name = n.capitalize(); rig = r; C = preload("res://scripts/fight/roster.gd").clips(n); ST = moves.STATS.duplicate(); moves_script = moves
	rig.reparent(self, false); hurtbox.size = Roster.of(n).body
	frames.add_animation_library("", Roster.frames(n))
	if C.has("cjab"): load("res://scripts/fight/duck.gd").fit(self)      # fighters made by tools/quickrig
	shown = A.sample(C.idle, 0.0); snap = shown

func nm(n: String) -> String:      # facing left the pose is mirrored, so what the move calls his right hand is his left one
	if face > 0: return n
	if n.begins_with("Gun"): return "GunL" if n == "GunR" else "GunR"
	return ("R" if n[0] == "L" else "L") + n[1] if n in ["LH", "RH", "LF", "RF", "LK", "RK", "LE", "RE"] else n
func spd() -> float: return (1.16 if powered > 0.0 else 1.0) * (1.3 if laced > 0.0 else 1.0) * (1.0 - .42 * gut) * (1.0 - .40 * tar) * (1.15 if spot > 0.0 else 1.0) * (0.5 if cheater and stocks == lives else 1.0)
func gut_stage() -> int: return mini(3, int(floor(gut * 4.0 + 0.01)))      # Jake: 0..3 full chili dogs in him
func armor_kb() -> float:      # knockback his current move shrugs off without flinching (Mama's belly stomp, Jake's gulped-down smashes)
	if st != "attack": return 0.0
	if mv.has("armor"): return float(mv.armor)
	if who == "jake" and mv.get("smash", false) and gut_stage() >= 2: return 25.0 + 15.0 * gut_stage()
	return 0.0
func hop() -> float: return 1.0 - .30 * gut      # take-off speed: at 100% fat he gets half as high
func _hasted(m: String) -> bool: return not (m.begins_with("jab") or m == "nair")      # user: "don't touch his nair"
func weight() -> float: return ST.weight * (1.12 if powered > 0.0 else 1.0) * (1.0 + .30 * gut)      # Jake: 97, up to 126 when he is full (Patrick, the heaviest, is 124)
func mv_full() -> bool: return gut_to >= .999 and ground and C.neutral.has("eat")      # not another bite goes in
func move_name(m: String) -> String: return str(clip_swap.get(m, m))
func set_form(alt: Dictionary, stats) -> void:      # switch to another form's moves and numbers ({} = his normal ones)
	clip_swap = alt
	if stats != null: ST = stats.duplicate()
func body_h() -> float: return float(ST.h)
func act(s: String, c := "", r := 1.0) -> void:
	if not (s in ["hold", "throw"]): airgrab = false
	ledge_atk = false; slam = false; techroll = false; roll = 0.0; hit_carry = Vector2.ZERO; aerial_follow = false; aerial_cancel_req = false; aerial_cancel_dir = Vector2.ZERO; slide_grab = false; queued_smash = Vector2.ZERO
	hitbox.clear(); move_over = false; haste_acc = 0.5; tap_guard = false; sidestep = false; spin = 0.0; depth = 0.0; st = s; f = 0.0; move = ""; mv = {}; rate = r; charge = 0.0
	glide_t = 0.0; glide_cfg = {}
	whiff_paid = false; whiff_extra = 0; whiff_lag = 0; had_active = false; hit_fall = false; parry_open = 0
	play(c if c != "" else s)
func play(c: String, r := -1.0) -> void:
	if r >= 0.0: rate = r
	if not C.has(c): push_error("fight: no clip " + c); return
	clip = c; cf = 0.0; flips = 0; snap = shown.duplicate(); bt = 0.0
	for i in [15, 16, 17]: snap[i] = wrapf(snap[i], -PI, PI)      # a turned body goes on the short way, never unwinds
	bn = maxf(_cl().get("in", 3.0), 0.01)
func _cl() -> Dictionary:
	var c: Dictionary = C[clip]
	return c.clip if c.has("clip") else c

func attack(m: String) -> void:
	angle = 0; sweep = {}; haste_acc = 0.5; tap_guard = false; st = "attack"; f = 0.0; move = m; mv = C[m]; did = {}; charge = 0.0; rate = 1.0 if m == "rise" else 1.0 - .35 * gut; landlag = 0.0; let_go = false
	move_connected = false; whiff_paid = false; whiff_extra = 0; whiff_lag = 0; had_active = false; hit_fall = false; parry_open = 0
	hit_carry = Vector2.ZERO; aerial_follow = false; aerial_cancel_req = false; aerial_cancel_dir = Vector2.ZERO; queued_smash = Vector2.ZERO
	whiff_end = _last_active(m) if strong() else 0.0
	play(m)
	if m in QUICKENED: cf = float(ST.get("quick", 0.0))      # a fighter with "quick" skips that much of every wind-up
	hitbox.arm(mv.get("hit", [])); move_over = false; frames.play(m); _key()
	if mv.get("smash", false): stats.smash += 1
	if big():
		if mv.get("smash", false): L.sfx("smash_charge", self, 0.6)
		L.fx.star(_mid() + Vector2(-face * 0.35, 0.45), 0.8, Color("ffe066") if mv.get("smash", false) else Color("ff9df0"))
func masked() -> bool: return st == "airdodge" and f < MASK
func big() -> bool: return mv.get("smash", false) or move in HEAVY
# strong attacks tracked for whiff recovery: smashes, the five aerials and dash attack
func strong() -> bool: return mv.get("smash", false) or move in ["nair", "fair", "bair", "uair", "dair", "dashatk"]
func whiff_frames() -> int: return 7 if who == "jake" and mv.get("smash", false) else WHIFF_LAG      # Melee parity: an attack that misses pays no extra frames; Jake's smashes are a poker all-in: 7 extra frames if they whiff
# last frame any of the move's hitbox shapes is switched on (FrameData keeps this in the animation tracks)
func _last_active(m: String) -> float:
	if not frames.has_animation(m): return 0.0
	var a: Animation = frames.get_animation(m)
	var last := 0.0
	for i in a.get_track_count():
		var p := str(a.track_get_path(i))
		if p.contains("Hitbox/Hit") and p.ends_with(":disabled"):
			for k in a.track_get_key_count(i):
				if not bool(a.track_get_key_value(i, k)): last = maxf(last, a.track_get_key_time(i, k))
	return last * 60.0
# the wind-up was a lie: a jump out of it, a hop if the button is only tapped
func _feint() -> bool:
	if not big() or cf >= FEINT or cf >= float(mv.get("hold", 99)) or not cmd.peek("jump") or float(cmd.last.get("jump", 99)) > f: return false
	if not ground and (jumps <= 0 or jump_lock > 0): return false
	if move in ["glob", "rocket"]: used.erase("rocket")
	used.erase(move)
	if not mv.get("smash", false) and mv.get("sfx", []).size() > 0 and cf < float(mv.sfx[0][0]): L.sfx(mv.sfx[0][1], self)      # its first sound is heard even if he is out before it
	if ground: cmd.take("jump"); act("squat"); return true
	_air("fall"); return _air_actions()
func _key() -> void: frames.seek((int(cf) + 0.5) / 60.0, true)      # the hitboxes follow the pose's frame, held smashes and all
func busy() -> bool: return st in ["ledgeroll", "pdash", "gdrop", "reset", "toss", "grab", "hold", "pummel", "throw", "held", "attack", "hurt", "tumble", "down", "getup", "dodge", "roll", "airdodge", "guardhit", "stun", "ledge", "ledgeup", "power", "dead", "scene", "squat", "gift", "land"]

func step() -> void:
	cmd.age(); tech += 1
	# Melee buffers the dodge's follow-up: a smash asked for during it comes out the frame he is free (a held item goes with a glide toss first)
	if st in ["dodge", "roll"] and lag == 0 and not L.holding(self) and not L.holding_baby(self):
		if cmd.peek("smash"):
			var sd: Vector2 = cmd.aim if cmd.aim.length() > 0.2 else cmd.stick
			if cmd.take("smash"): queued_smash = sd if sd.length() > 0.2 else Vector2(face, 0)
		if queued_smash == Vector2.ZERO and cmd.peek("attack"):
			if _smash_gesture(): cmd.take("attack"); queued_smash = cmd.stick if cmd.stick.length() > 0.2 else Vector2(face, 0)
			elif int(cmd.buf.get("attack", 99)) <= 4: cmd.buf["attack"] = 1      # a plain A waits for the last frame too
	elif st not in ["dodge", "roll"]: queued_smash = Vector2.ZERO
	if cmd.stick.x * run_dir < 0.35: run_dir = 0
	if ledge_cd > 0: ledge_cd -= 1
	if combo_t > 0:
		combo_t -= 1
		if combo_t == 0: combo = 0
	if perfect > 0: perfect -= 1
	if tar > 0.0: tar = maxf(0.0, tar - DT * 0.5)
	if hair_t > 0.0:
		hair_t -= 1.0
		if hair_t <= 0.0: hair = 0
	if who == "patrick" and shirts < SHIRTS:
		shirt_t += 1.0
		if shirt_t >= SHIRT_RELOAD: shirt_t = 0.0; shirts += 1
	if lag > 0:
		lag -= 1; shake = 0.05 if lag > 0 else 0.0
		if hit_carry != Vector2.ZERO: _shift(hit_carry * DT)
		if st in ["hurt", "tumble"] and f == 0.0:
			if string: _nudge()
			else: _sdi()
		if st == "attack" and not ground and mv.get("air", false):
			if cmd.stick.y < -0.5: hit_fall = true
			if move_connected and move in AERIALS:
				if cmd.take("smash"): aerial_cancel_req = true; aerial_cancel_dir = cmd.aim if cmd.aim.length() > 0.2 else cmd.stick
				elif cmd.take("attack"): aerial_cancel_req = true; aerial_cancel_dir = cmd.stick
		if lag == 0:
			hit_carry = Vector2.ZERO
			if hit_fall: _hit_fall()
		return
	shake = 0.0
	var d4 := dir4(cmd.stick, dir_was)
	press4 = d4 if d4 != dir_was else 0
	dir_was = d4
	if grab_cd > 0: grab_cd -= 1
	if jump_lock > 0: jump_lock -= 1
	if ps > 0:
		ps -= 1
		if ps == 0 and st == "gdrop" and parry_open == 0: parry_open = PARRY_WHIFF      # let go at the wrong time: wide open
	elif parry_open > 0: parry_open -= 1
	if guard_lock > 0: guard_lock -= 1
	if slide > 0:
		slide -= 1
		if st != "land": slide_f += 1      # only the frames he is free to act in count as the grab window
	else: slide_f = 0
	if psc > 0: psc -= 1
	if gut != gut_to: gut = move_toward(gut, gut_to, DT * (.17 if gut_to > gut else 1.5))
	if bites < BITES:
		bite_t += 1.0
		if bite_t >= BITE_BACK: bite_t = 0.0; bites += 1; if C.has("neutral") and C.neutral.has("eat"): L.sfx("draw", self, .6)
	if meteor > 0: meteor -= 1
	if inv > 0: inv -= 1
	if drop > 0: drop -= 1
	if lace_cd > 0.0: lace_cd -= 1.0
	if laced > 0.0:
		laced -= 1.0
		if ground and absf(vel.x) > 4.0 and int(laced) % 6 == 0: L.fx.dust(pos, -int(signf(vel.x)), 2)
	if powered > 0.0:
		powered -= 1.0
		if powered <= 0.0: L.on_power(self, false)
	if dodge_cd > 0 and not (st in ["dodge", "roll", "airdodge"]): dodge_cd -= 1
	f += rate; bt += 1.0
	if airgrab and not (st in ["grab", "hold", "throw"]): airgrab = false
	if clip in ["flipped", "slammed", "airslam", "shoved"] and f >= flip_n and st == "tumble": play("tumble")
	if st != "guard" and st != "guardhit" and st != "stun": shield = minf(50.0, shield + 0.10)
	if st == "dead": pat_charge = 0.0
	if hidden and st != "dead" and st != "scene" and not (st == "attack" and mv.has("warp")): hidden = false
	if pat_charge > 0.15 and st != "dead" and int(bt) % (4 if pat_charge >= 0.99 else 8) == 0:
		L.fx.sparkle(rig.pts.get(nm("RH"), Vector3(pos.x, pos.y + 1.2, 0)), Color.from_hsv(fmod(bt * .047, 1.0), .8, 1.0) if who == "jeff" else (Color("ffd224") if pat_charge >= 0.99 else Color("76a83a")))
	machine.step(self)
	_move()
	cf += rate      # a held smash is put back on its frame by _s_attack
	if st == "attack": _key()
	# "haste": moves that much faster (not the jab, the neutral air or the throws), as a whole extra frame now and then, so nothing timed on a frame is skipped
	if float(ST.get("haste", 1.0)) > 1.0 and st in ["attack", "grab", "pummel"] and not (st == "attack" and (not _hasted(move) or charge > 0.0)):
		haste_acc += float(ST.haste) - 1.0
		if haste_acc >= 0.999:
			haste_acc -= 1.0; f += rate; machine.step(self); cf += rate
			if st == "attack": _key()
	if ground and st != "attack": used = {}

# smash DI: each new direction tapped during the freeze shifts him; what is still held when it ends shifts him once more
func _sdi() -> void:
	var d := dir4(cmd.stick, sdi_was)
	if d != sdi_was and d != 0 and sdi_n < SDI_MAX: sdi_n += 1; _shift(cmd.stick.normalized() * SDI)
	sdi_was = d
	if lag == 0 and cmd.stick.length() > 0.3: _shift(cmd.stick * ASDI)
# whoever hit him goes along if he holds the stick the same way: he has read it
func _nudge() -> void:
	var d := dir4(cmd.stick, sdi_was)
	if nudge_n < 0 and d != 0 and d != sdi_was:
		nudge = cmd.stick.normalized(); nudge_n = 0
		if ground: nudge = Vector2(signf(nudge.x) if absf(nudge.x) > 0.3 else 0.0, 0.0)
		if nudge != Vector2.ZERO: L.sfx("whoosh_s", self); L.fx.smoke(_mid(), .5); L.fx.star(_mid() - Vector2(nudge) * .5, .7, Color("9fe8ff"))
	sdi_was = d
	while nudge_n >= 0 and nudge_n < NUDGE.size():
		var go: Vector2 = nudge * float(NUDGE[nudge_n]); nudge_n += 1; _shift(go)
		var by = _by(); if by.st == "attack" and by.cmd.stick.length() > 0.4 and by.cmd.stick.normalized().dot(nudge) > 0.7: by._shift(go)
		if lag > 0: break      # the rest of it at once if the freeze is over
# hit after hit after hit: he comes down sooner each time
func _by(): return hit_by if hit_by else foe
func heavy() -> float:
	if not (st in ["hurt", "tumble"]) or _by().combo < JUGGLE or _by().combo_t <= 0: return 1.0
	return minf(1.0 + JUGGLE_G * (_by().combo - JUGGLE + 1), JUGGLE_MAX)
func _shift(v: Vector2) -> void:
	if ground: v.y = 0.0
	var to := pos + v
	if not ground and absf(to.x) < L.HALF and pos.y >= 0.0: to.y = maxf(to.y, 0.0)      # never through the floor
	pos = to
func mashed() -> int:      # inputs made this step
	var n := 1 if press4 != 0 else 0
	for a in ["attack", "special", "jump", "dodge", "grab"]: n += 1 if int(cmd.last.get(a, 99)) == 1 else 0
	return n

# which of the four ways a stick points, 0 = none; once one is held it takes less to keep it
func dir4(s: Vector2, was: int) -> int:
	if s.length() < (0.4 if was != 0 else 0.6): return 0
	if absf(s.x) >= absf(s.y): return int(signf(s.x))
	return 2 if s.y > 0.0 else -2

func grab() -> void:
	if absf(cmd.stick.x) > 0.2: face = int(signf(cmd.stick.x))
	dashgrab = st in ["dash", "run"]; act("grab", "grab" if ground else "airgrab"); airgrab = not ground; fast = false; L.sfx("whoosh_s", self)

# ---------- what he can do from the ground
func _ground_actions() -> bool:
	var s := cmd.stick
	if cmd.take("power"):
		if meter >= 100.0: act("power"); inv = 60; vel = Vector2.ZERO; L.sfx("power_up", self); return true
		act("charge"); L.sfx("charge", self); return true
	if cmd.peek("jump") and not cmd.tap_jump and (cmd.peek("attack", 1) or cmd.peek("smash", 1)):
		cmd.take("jump"); tap_jumped = false; act("squat"); return true      # Jump button + Attack/Smash together: instant short-hop aerial
	if cmd.take("special") and _special():
		cmd.take("smash")      # smash stick + special: the special takes the smash stick's way, and the smash press is used up
		return true
	if cmd.take("smash"):
		if cmd.tap_jump: cmd.take("jump")
		_smash(cmd.aim if cmd.aim.length() > 0.2 else (s if s.length() > 0.2 else Vector2(face, 0) * 0.3)); return true
	if cmd.take("gun") and C.has("gun"):
		if foe: _turn_to(foe.pos.x)
		attack("guns2" if powered > 0.0 else "gun"); return true
	if L.holding_baby(self) and (cmd.peek("attack") or cmd.peek("grab")):
		cmd.take("attack"); cmd.take("grab"); L.throw_baby(self); act("toss", "throwf"); return true
	if L.holding(self) and (cmd.peek("attack") or cmd.peek("grab")): cmd.take("attack"); cmd.take("grab"); L.throw_item(self); act("toss", "throwf"); return true
	if cmd.peek("attack") and L.can_take_baby(self): cmd.take("attack"); L.take_baby(self); return true
	if cmd.peek("attack") and L.can_take(self): cmd.take("attack"); L.take_item(self); return true
	if cmd.take("grab"):
		var sliding: bool = slide > 0 and slide_f < SLIDE_GRAB and absf(vel.x) > 1.5
		grab()
		if sliding: slide_grab = true
		return true
	if cmd.take("attack"):
		if cmd.tap_jump and s.y > 0.5: cmd.take("jump")
		if st == "crouch" and s.y < -0.55 and absf(s.x) < 0.6 and C.has("cjab"): attack("cjab"); return true      # ducked already: the crouch jab (a light push down with attack is still dtilt)
		if plat > 0 and s.y < -0.55 and absf(s.x) < 0.75: drop = 14; ground = false; _air("fall"); return true
		var going: bool = st == "run" or (st == "dash" and f > 7.0)
		var up_flick: bool = s.y > SMASH_AT and absf(s.y) > absf(s.x) * 1.05
		if (not going or up_flick) and _smash_gesture(): _smash(s); return true
		if st in ["run", "dash"]: attack("dashatk"); return true
		if s.length() < 0.28:
			jab_n = 1; attack("jab1"); return true
		if absf(s.y) > absf(s.x) * 0.9: attack("utilt" if s.y > 0.0 else "dtilt"); return true
		if signf(s.x) != face: face = int(signf(s.x))
		attack("ftilt"); angle = int(signf(s.y)) if absf(s.y) > 0.25 else 0; return true
	if cmd.take("taunt"):
		act("taunt"); vel.x = 0.0
		if who == "jake": L.sfx("jk_burp", self)
		return true
	if cmd.peek("dodge"):
		cmd.take("dodge")
		if guard_lock > 0: return true      # a missed sliding grab: shield and dodge stay locked out
		if dodge_cd == 0 and absf(s.x) > 0.5 and absf(s.x) >= absf(s.y): _dodge_roll(int(signf(s.x)))
		elif dodge_cd == 0 and s.length() > 0.6 and absf(s.y) > absf(s.x): _dir_dodge(2 if s.y > 0.0 else -2)      # stick already there: no shield first
		else: act("guard"); tap_guard = true; ps = PS_WINDOW      # the shield is up at once; let go quickly and it was a dodge
		return true
	if cmd.peek("jump"):
		cmd.take("jump"); tap_jumped = cmd.tap_jump; act("squat"); return true
	return false

func _turn_to(x: float) -> void:
	if absf(x - pos.x) > 0.1: face = 1 if x > pos.x else -1

# X: on the spot, to the side, up and down; the same four on the ground and in the air
func _special() -> bool:
	var s := cmd.stick
	if s.length() < 0.35 and cmd.smash.length() >= 0.35: s = cmd.smash      # the smash stick picks the way too (C-stick / gold stick + special)
	if s.length() < 0.35:
		if C.has("neutral"):
			if bites <= 0 and C.neutral.has("eat"): L.sfx("click", self); return false      # none left
			if mv_full(): act("taunt"); vel.x = 0.0; L.sfx("jk_burp", self); return true
			if foe and not clip_swap.has("neutral"): _turn_to(foe.pos.x)
			attack(move_name("neutral")); return true
		if C.has("gun"):
			if foe: _turn_to(foe.pos.x)
			attack("gunair" if not ground else ("guns2" if powered > 0.0 else "gun")); return true
		attack("puke"); return true
	if absf(s.y) > absf(s.x) * 0.95:
		if s.y < 0.0 and L.down_special(self): return true
		if s.y < 0.0 and C.has("lace"):      # Jake ties his shoes: on the floor only, and not again for a while
			if not ground: return false
			if lace_cd > 0.0: L.sfx("click", self); return false
			if absf(s.x) > 0.25: face = int(signf(s.x))
			attack("lace"); fast = false; return true
		var m := "rise" if s.y > 0.0 else ("dspec" if C.has("dspec") else ("puddle" if C.has("puddle") else "dair"))
		if used.has(m): return false
		used[m] = 1
		if absf(s.x) > 0.25: face = int(signf(s.x))
		attack(move_name(m)); fast = false; if m == "rise": push *= 0.3
		return true
	if C.has("gun"):      # Jake: his gun, both when he is powered up
		face = int(signf(s.x)); attack("gunair" if not ground else ("guns2" if powered > 0.0 else "gun")); return true
	var sm := "sspec" if C.has("sspec") else ("glob" if C.has("glob") else "rocket")
	if who == "patrick" and sm == "sspec" and shirts <= 0:      # walking armory: the shirt cannon is empty; wait for the reload
		L.sfx("click", self); L.say_at(_mid() + Vector2(0, 1.5), "NO SHIRTS!", Color("ffe234")); return false
	if used.has("rocket"): return false
	used["rocket"] = 1; face = int(signf(s.x)); attack(move_name(sm)); fast = false; push *= 0.3
	return true

# a flicked stick (or a fully pushed one) with the attack button: a smash, not a tilt
func _smash_gesture() -> bool:
	var s := cmd.stick
	return s.length() > SMASH_AT and (cmd.full or (cmd.by_flick and cmd.snap < 9))
# the smash he asked for while in a dodge, if any: the dodge hands straight over to it
func _dodge_smash() -> bool:
	if queued_smash == Vector2.ZERO: return false
	var d: Vector2 = queued_smash; queued_smash = Vector2.ZERO
	cmd.buf["attack"] = 99; cmd.buf["smash"] = 99
	_smash(d); return true

func _smash(d: Vector2) -> void:
	vel.x = 0.0      # stay planted in place on smashes instead of sliding
	if absf(d.y) > absf(d.x) * 1.05: attack("usmash" if d.y > 0.0 else "dsmash"); sdir = Vector2(0, signf(d.y))
	else:
		if absf(d.x) > 0.2: face = int(signf(d.x))
		attack("fsmash"); sdir = Vector2(face, 0); angle = int(signf(d.y)) if absf(d.y) > 0.25 else 0
	reach = _rk(d.length()); charge = 0.0

func _rk(l: float) -> float: return clampf((l - 0.3) / 0.66, 0.0, 1.0)      # stick to range

func _dodge_roll(d: int) -> void: dodge_cd = DODGE_CD; _roll(d)
# from the shield, a direction pressed: left and right roll that way, up hops, down spot-dodges (6 safe frames + cooldown)
func _dir_dodge(d: int) -> void:
	dodge_cd = DODGE_CD
	if d == 2: act("airdodge"); ground = false; used["dodge"] = 1; vel = Vector2(0, 5.5); fast = false; L.sfx("dodge", self)
	elif d == -2: act("dodge"); vel.x = 0.0; L.sfx("dodge", self)
	else: _roll(d)
func _getup_roll(d: int) -> void: _roll(d); vel.x = d * 5.4      # short, and it stops at the edge
func _roll(d: int) -> void:
	var fwd := d == face
	act("roll", "rollf" if fwd else "rollb"); vel.x = d * 9.6 * spd(); L.sfx("roll", self); L.fx.dust(pos, -d, 5)

const WALK_AT := 0.08      # the slightest push walks
const WALK_MIN := 0.55     # m/s at that push; full stick is 1.35 x the fighter's walk
func _steer() -> void:
	var s := cmd.stick
	if s.y < -0.62 and absf(s.x) < 0.6:
		if plat > 0 and cmd.flick < 5 and s.y < -0.8: drop = 12; ground = false; _air("fall"); return
		if st != "crouch": act("crouch")
		return
	var ax := absf(s.x)
	if ax < WALK_AT:
		if st != "idle": act("idle")
		return
	var d := int(signf(s.x))
	if cmd.dash < 6 and ax > 0.5: _dash(d); return
	if d != face: face = d; snap = shown; bt = 0.0; bn = 7.0
	if run_dir == d and ax > 0.5: act("run"); return
	var wk := "walk_born" if C.has("walk_born") and float(rig.belly_flat) > .5 else "walk"      # Mama waddles only while the baby is in her
	if st != "walk": act("walk", wk)
	elif clip != wk: var at := cf; play(wk); cf = at
	var tr: float = 2.2 if vel.x * d < 0.0 else 1.0
	vel.x = move_toward(vel.x, d * lerpf(WALK_MIN, ST.walk * 1.35, clampf((ax - WALK_AT) / (1.0 - WALK_AT), 0.0, 1.0)) * spd(), ST.fric * tr * DT)      # as fast as the stick is held
	rate = clampf(absf(vel.x) / float(_cl().get("stride", ST.stride)), 0.22, 2.2)
func _dash(d: int) -> void:
	turned = d != face; carry = vel.x if st == "walk" else 0.0; moon = false; mw = 0
	face = d; run_dir = d; back_run = false; pivot = false; act("dash"); vel.x = d * ST.dash * spd(); L.fx.dust(pos, -d, 6); L.sfx("dash", self)

# ---------- in the air
func _air(c: String) -> void:
	hitbox.clear(); st = "air"; f = 0.0; move = ""; mv = {}; rate = 1.0; play(c)
	whiff_paid = false; whiff_extra = 0; whiff_lag = 0; had_active = false; hit_fall = false
	hit_carry = Vector2.ZERO; aerial_follow = false; aerial_cancel_req = false; aerial_cancel_dir = Vector2.ZERO; queued_smash = Vector2.ZERO
	glide_t = 0.0; glide_cfg = {}
func _start_glide(cfg: Dictionary) -> void:      # an up special that carries "glide": sail through the air instead of just falling
	_air("glide")
	st = "glide"
	glide_cfg = cfg; glide_t = float(cfg.get("len", 75))
	L.fx.ring(pos, 1.2, Color("ffe234"), true); L.fx.burst(pos + Vector2(0, 0.5), Color("e8b25a"), 8, 4.8); L.sfx("whoosh_m", self)
# fast-fall queued during the hitlag of a landed aerial: starts the moment the freeze ends
func _hit_fall() -> void:
	hit_fall = false
	if ground or st != "attack" or not mv.get("air", false): return
	fast = true; vel.y = minf(vel.y, -float(ST.ffall)); L.fx.star(pos + Vector2(0, 1.0), 0.5, Color.WHITE)
func _drift(k := 1.0) -> void:
	var s := cmd.stick
	if absf(s.x) > 0.2:
		var want: float = s.x * ST.air * spd() * k
		if signf(vel.x) == signf(want) and absf(vel.x) > absf(want): vel.x = move_toward(vel.x, want, CARRY_FRIC * DT)      # dash speed carries, only easing off slowly
		else: vel.x = move_toward(vel.x, want, ST.air_acc * DT * k)
	else: vel.x = move_toward(vel.x, 0.0, AIR_FRIC * DT)
	if s.y < -0.7 and cmd.flick < 6 and vel.y < 2.0 and not fast: fast = true; vel.y = -ST.ffall; L.fx.star(pos + Vector2(0, 1.0), 0.5, Color.WHITE)
func _air_actions() -> bool:
	var s := cmd.stick
	if L.holding_baby(self) and (cmd.peek("attack") or cmd.peek("grab")): cmd.take("attack"); cmd.take("grab"); L.throw_baby(self); play("throwf"); return true
	if L.holding(self) and (cmd.peek("attack") or cmd.peek("grab")): cmd.take("attack"); cmd.take("grab"); L.throw_item(self); play("throwf"); return true
	if cmd.peek("grab") and L.can_take(self, true): cmd.take("grab"); L.take_item(self); return true
	if cmd.take("grab"): grab(); return true
	if cmd.take("special") and _special():
		cmd.take("smash")
		return true
	if cmd.take("smash"): _aerial(cmd.aim if cmd.aim.length() > 0.2 else s); return true
	if cmd.take("gun") and C.has("gunair"):
		if foe: _turn_to(foe.pos.x)
		attack("gunair"); return true
	if cmd.take("attack"): _aerial(s); return true
	if cmd.peek("dodge") and not used.has("dodge") and dodge_cd == 0:
		cmd.take("dodge"); used["dodge"] = 1; dodge_cd = DODGE_CD; act("airdodge"); fast = false
		if s.length() > 0.35: vel = s.normalized() * 9.5; push *= 0.2
		else: vel.y = maxf(vel.y, 1.0)
		L.sfx("dodge", self); return true
	if cmd.peek("jump") and jumps > 0 and jump_lock == 0:
		cmd.take("jump"); jumps -= 1; fast = false; vel.y = ST.djump * hop()
		var dj: float = cmd.stick.x * ST.air * spd()
		if absf(cmd.stick.x) > 0.2:
			if signf(vel.x) == signf(dj) and absf(vel.x) > absf(dj): dj = vel.x      # carried speed survives the double jump too
		else: dj = vel.x * 0.8
		vel.x = dj; push *= 0.4
		_air("djump"); L.fx.ring(pos, 1.0, Color("7fe8ff"), true); L.sfx("djump", self)
		if who == "freshtoast2": L.fx.burst(pos + Vector2(0, 0.5), Color("e8b25a"), 8, 5.0); L.fx.burst(pos + Vector2(0, 0.5), Color("ffe234"), 4, 3.4)      # Butter Flip crumb burst
		return true
	return false
func _aerial(s: Vector2, follow := false) -> void:
	if s.length() < 0.3: attack("nair")
	elif absf(s.y) > absf(s.x) * 0.95: attack("uair" if s.y > 0.0 else "dair")
	elif signf(s.x) == face: attack("fair")
	else: attack("bair")
	aerial_follow = follow

func active() -> Array:      # [shape index, AttackData] of the hitboxes on this step
	if st != "attack" or lag > 0: return []
	var them: Array = L.foes(self)
	return hitbox.live().filter(func(q): return them.any(func(o): return not struck(o, q[1].id)))
func struck(o, id) -> bool: return did.has([o.slot, id])      # each hit of a move lands once on everybody

# ---------- being struck: the hurtbox found it, this works out what it does
func weigh(by, atk) -> Dictionary:      # worked out before anything lands: being hit himself must not change it
	by.did[[slot, atk.id]] = true
	var dir := 1 if pos.x >= by.pos.x else -1
	if not atk.either_side: dir = by.face * (-1 if by.mv.get("back", false) else 1)
	var smash: bool = by.mv.get("smash", false)
	var ch: float = absf(by.charge) / 60.0 if smash else 0.0
	var near: float = lerpf(1.10, 1.0, by.reach) if smash else 1.0      # a short smash hits a little harder than a long one
	var x = atk.duplicate()
	x.damage = atk.damage * (1.0 + 0.05 * by.angle) * (1.0 + .42 * ch) * near * (1.22 if by.powered > 0.0 else 1.0) * float(by.ST.power)
	x.knockback_growth = atk.knockback_growth * (1.0 + .12 * ch)
	# Jake the poker: a smash that catches somebody already open (endlag, hitstun, landing, getup) is a read: +25% damage, +20% growth
	var read: bool = by.who == "jake" and by.mv.get("smash", false) and (st in ["hurt", "tumble", "land", "down", "getup", "dodge", "roll", "guardhit", "stun"] or stun > 0.0)
	if read: x.damage *= 1.25; x.knockback_growth *= 1.2
	if by.spot > 0.0: x.damage *= 1.1      # Jeff on his own runway
	return {"x": x, "dir": dir, "how": "back" if by.mv.get("back", false) else "", "drive": by.momentum(), "read": read}
func take_hit(by, w: Dictionary, where: Vector2) -> void:
	if inv > 0: dodged(); return
	by.drive = w.drive; L.strike(by, self, w.x, w.dir, where, w.how); by.drive = Vector2.ZERO
func dodged() -> void:      # something went through him: early in a dodge that is a perfect one
	if not (st in ["dodge", "roll", "airdodge"] and f < 12.0 and perfect == 0): return
	perfect = 40; meter = minf(100.0, meter + 14.0); stats.dodges += 1; L.sfx("perfect", self)
	if human:
		if L.solo: L.slow = .35; L.slow_t = .45      # time slows only for somebody who plays alone
		L.say_at(_mid() + Vector2(0, 1.4), "PERFECT DODGE!", Color("7fe8ff")); L.fx.ring(_mid(), 2.2, Color("7fe8ff"))

func _break() -> void:
	act("stun"); ground = false; vel = Vector2(0, 13.0); shield = 20.0; stun = 150.0; L.sfx("shield_break", self); L.fx.burst(_mid(), Color("66d0ff"), 26, 9.0); L.say("GUARD BROKEN!", Color("66d0ff"))

# what his own speed adds to a hit: not the speed the move itself gives him, that is in its numbers already
func momentum() -> Vector2:
	if st != "attack": return Vector2.ZERO
	var v := vel
	if mv.has("lunge") or (ground and mv.get("smash", false)): v.x = 0.0      # planted smashes do not pass on their slide
	for q in mv.get("vel", []):
		if q[1] != null and move != "dashatk": v.x = 0.0
		if q[2] != null: v.y = 0.0
	var out := Vector2(v.x * PASS_X if absf(v.x) > SWIFT else 0.0, 0.0)
	if not ground: out.y = v.y * PASS_DOWN if fast and v.y < -float(ST.fall) else (v.y * PASS_UP if v.y > SWIFT_UP else 0.0)
	return out

# ---------- being hit
func _mid() -> Vector2: return pos + Vector2(0, body_h() * 0.52)
func vox(k: String, vol := 1.0) -> void:      # the fighter's own voice line, when his move table names one
	if ST.has(k): L.sfx(ST[k], self, vol)
func hurt(atk, dir: int, from, kind: String) -> void:      # the damage calculator: percent, launch and stun
	spin = 0.0; depth = 0.0; roll = 0.0; slide = 0; slam = false; L.drop_held(self)
	meteor = METEOR_WINDOW if atk.meteor and not ground else 0
	sdi_n = 0; sdi_was = dir_was; moon = false; nudge_n = -1; string = false
	if from and from.st == "attack" and kind in ["", "back"]:
		string = from.move in ["jab1", "jab2"] or from.mv.has("chain")
		for q in AttackData.of(from.who, from.move): if q.id > atk.id: string = true
	var d: float = atk.damage; var ang: float = atk.launch_angle; var base: float = atk.base_knockback; var growth: float = atk.knockback_growth
	pct = minf(pct + d, 999.0)
	var w: float = 100.0 if from != null and from.st == "throw" else weight()      # Melee: every throw treats the victim as weight 100
	var kb := base + growth * 0.01 * ((pct * 0.1 + pct * d * 0.05) * (200.0 / (w + 100.0)) * 1.4 + 18.0) / tough
	if st == "charge": kb *= 1.2; L.stop_sfx("charge")
	if st == "attack" and mv.get("smash", false) and charge >= 0.0: L.stop_sfx("smash_charge")
	if st == "crouch": kb *= 0.67      # crouch cancel
	if not ground and st in ["air", "airdodge"] and int(cmd.last.get("dodge", 99)) <= 3 and cmd.gap >= TECH_LOCK: kb *= 0.95      # V-cancel
	if armor_kb() > 0.0 and kb <= armor_kb() and kind in ["", "back"]:
		lag = 4; L.sfx("bonk", self, .6); L.fx.ring(_mid(), 0.9, Color("ffd166")); L.say_at(_mid() + Vector2(0, 1.35), "ARMOR!", Color("ffd166"))
		if from: from.stats.dealt += d
		return      # armoured: the hit lands, the damage goes on, but he is not moved out of his move
	var a := deg_to_rad(ang)
	# the victim's own stick bends the angle a little
	var v := Vector2(cos(a) * dir, sin(a)); var s := cmd.stick
	if s.length() > 0.25 and not string: v = v.rotated(clampf(v.cross(s), -1.0, 1.0) * DI_MAX)      # DI: the stick at the moment of impact
	if ground and v.y < -0.3 and kb > 50.0: v = Vector2(v.x, absf(v.y) * 0.8).normalized(); kb *= 0.85
	stun = maxf(clampf(kb * 0.36, 7.0, 75.0), atk.min_stun); push = v * kb * 0.238 * (1.0 + 0.3 * clampf((kb - 90.0) / 60.0, 0.0, 1.0)); vel = Vector2.ZERO; fast = false; helpless = false; ledge = 0; move = ""; mv = {}
	if from and from.drive != Vector2.ZERO:
		var add: Vector2 = from.drive; from.drive = Vector2.ZERO
		if add.x * push.x < 0.0: add.x = signf(add.x) * minf(absf(add.x), absf(push.x) * 0.5)      # slows it, never turns it round
		if ground: add.y = maxf(add.y, 0.0)      # the floor is in the way
		push += add
	if from and from.st == "attack" and from.mv.has("shove"):
		slaps = slaps + 1 if L.clock - slaps_t < .6 else 1; slaps_t = L.clock
		if slaps >= int(from.mv.shove[0]): slaps = 0; push = Vector2(dir * float(from.mv.shove[1]), 0.0)      # enough: this one sends him sliding out of reach
	if from: hit_t = L.clock; from.combo = from.combo + 1 if from.combo_t > 0 and from.combo_on == self else 1; hit_by = from; from.combo_on = self; from.combo_t = int(stun) + 26; from.stats.best = maxi(from.stats.best, from.combo); from.stats.dealt += d; if signf(from.pos.x - pos.x) != 0 and kind != "back": face = int(signf(from.pos.x - pos.x))
	if st in ["down", "reset"] and d <= 7.0 and kb < 80.0 and resets < 3:      # a lock: a weak hit keeps him on the floor
		resets += 1; ground = true; push = Vector2(dir * 1.5, 0); st = "reset"; f = 0.0; rate = 1.0; play("down"); return
	if kb > 78.0:
		ground = false; st = "tumble"; f = 0.0; rate = 1.0; play("tumble"); rate = clampf(kb / 110.0, 0.8, 2.2)
	else:
		if push.y > 3.0: ground = false
		st = "hurt"; f = 0.0; rate = 1.0; play("hurt_up" if ang > 65.0 else ("hurt_h" if d >= 6.0 else "hurt_l"))
	if L.clock - vox_t > 0.45: vox_t = L.clock; vox("vox_hurt", .85)
	jumps = maxi(jumps, 1); used.erase("rise"); used.erase("rocket"); used.erase("puddle"); used.erase("trap"); used.erase("dair"); used.erase("dodge")
func guard_hit(d: float, dir: int, own := 0.0) -> void:
	shield -= d * 1.15
	if shield <= 0.0: _break(); return
	tap_guard = false; st = "guardhit"; f = 0.0; rate = 1.0; stun = own if own > 0.0 else maxf(1.0, floorf((d + 4.45) / 2.235)); vel.x = dir * (2.0 + d * 0.45); play("guardhit")      # Melee shieldstun, or the move's own shield_stun frames
func slip(dir: int) -> void:      # both feet go: up, over and onto his back
	ground = false; face = dir; st = "tumble"; f = 0.0; play("tumble"); rate = 1.5; stun = 14.0; vel = Vector2(dir * 3.0, 0); push = Vector2(dir * 1.5, 8.5); tech = 99
func _off_ledge(o: Vector2) -> void: pos += o; ledge = 0; ledge_cd = 34; jumps = 1; used = {}

# ---------- the walls: the sides of the main stage
func wall() -> int:      # -1 / 1: which side of the stage is beside him, 0 = none within reach
	if ground or pos.y >= -0.05 or pos.y + body_h() <= -L.DEPTH: return 0
	var W: float = L.edge_x(minf(pos.y + body_h(), -0.05)) + float(ST.w) * 0.8
	if absf(pos.x) > W + 0.22 or absf(pos.x) < L.HALF - L.ROUND: return 0
	return int(signf(pos.x))
func try_walljump() -> bool:      # the stick flicked away from the wall as he touches it
	var s := wall(); var n := int(used.get("walljump", 0))
	if s == 0 or n >= WALL_JUMPS or cmd.stick.x * s < 0.7 or cmd.flick > 7: return false
	walljump(s); return true
func walljump(s: int) -> void:
	var n := int(used.get("walljump", 0)); used["walljump"] = n + 1
	face = s; fast = false; helpless = false; push = Vector2.ZERO; vel = Vector2(s * ST.air * 1.1, ST.djump * (0.92 - 0.14 * n))
	_air("jump"); L.sfx("jump", self); L.fx.dust(pos + Vector2(-s * 0.3, 0.6), s, 7); L.fx.ring(pos + Vector2(-s * 0.3, 0.6), 0.8, Color.WHITE, true)
# which way and how far the stick is pushed, and the speed he came in with
func _tech_roll(was: float) -> void:
	var d := int(signf(cmd.stick.x)); var k := clampf(absf(cmd.stick.x), 0.3, 1.0)
	_roll(d); vel.x = d * (9.6 * spd() * lerpf(0.65, 1.1, (k - 0.3) / 0.7) + minf(maxf(was * d, 0.0) * TECH_KEEP, TECH_KEEP_MAX)); techroll = true
# off a wall or the underside: a jump, or away in any direction the stick is held, with some of the speed he hit it at
func _wall_tech(s: int) -> void:      # s: the side to face away to, 0 = the underside
	var was: float = (vel + push).length(); var to := cmd.stick.limit_length(1.0)
	if s != 0 and to.x * s < 0.0: to.x = 0.0      # not into it
	if s == 0: to.y = minf(to.y, 0.0)
	var up: bool = (cmd.stick.y > 0.5 and absf(cmd.stick.x) < 0.35) or cmd.peek("jump"); tech = 99; inv = 14; push = Vector2.ZERO; vel = Vector2.ZERO; stun = 0.0
	L.sfx("tech", self); L.fx.ring(pos + Vector2(0, 0.8), 1.2, Color.WHITE, true)
	if up and s != 0: cmd.take("jump"); walljump(s)
	else:
		_air("fall")
		if to.length() > 0.3:
			var go := 9.5 + minf(was * 0.25, 5.0); vel = Vector2(to.x * go, to.y * (float(ST.djump) * 0.92 if to.y > 0.0 else go))
			if absf(to.x) > 0.3: face = int(signf(to.x))
			L.fx.dust(pos + Vector2(-s * 0.3, 0.6), s if s != 0 else face, 7)

# ---------- movement and the stage
func _move() -> void:
	if st in ["ledge", "ledgeup", "ledgeroll", "dead", "scene", "float", "held"]: return
	if airgrab and foe.st == "held" and st in ["hold", "throw"]: vel = Vector2.ZERO; push = Vector2.ZERO; return      # they hang there for that moment
	if not ground:
		var hv := heavy(); var g: float = ST.grav * hv
		if st == "glide": g *= 0.26      # glide: floats out gentle and slow
		elif st == "airdodge": g *= 0.25
		elif st == "attack" and move == "rocket" and cf < 28: g *= 0.25
		elif st == "attack" and move in ["puke", "puddle"] and cf < 44: g *= 0.45
		elif st == "attack" and move == "dair" and cf < 12: g *= 0.4
		var cap: float = -24.0 if st == "attack" and move == "dair" else (-(float(glide_cfg.get("fall", 3.2))) if st == "glide" else -((ST.ffall if fast else ST.fall) * hv))
		vel.y = maxf(vel.y - g * DT, cap)
	if push != Vector2.ZERO:
		var n := maxf(push.length() - 27.0 * DT, 0.0); push = push.normalized() * n
		if ground: push.x = move_toward(push.x, 0.0, 26.0 * DT)
	var v := vel + push; var from := pos
	pos += v * DT
	if ground:
		var p: Array = L.PLATS[plat]
		if (pos.x < p[0] or pos.x > p[1]) and slide > 0 and plat == 0 and vel.x * face < 0.0 and st in ["land", "idle"]:
			var side := int(signf(pos.x))
			if not L.ledge_taken(side, self): slide = 0; ground = false; grab_ledge(side); return
		if pos.x < p[0] or pos.x > p[1]:
			# he stops at the edge unless he is running, rolling away or being knocked off
			var free := st in ["run", "dash", "hurt", "tumble", "walk", "skid", "idle"] or (st == "attack" and move == "dashatk") or push.length() > 4.0
			if st in ["walk", "idle", "skid", "roll", "pdash", "guard", "guardhit", "attack", "land", "dodge", "power", "charge", "taunt", "down", "getup", "crouch", "stun", "grab", "hold", "pummel", "throw"] and push.length() < 5.0: free = false
			if st == "walk" and plat > 0 and absf(cmd.stick.x) > 0.6: free = true      # he walks off a platform, but not off the roof
			if st == "land" and absf(vel.x) > 2.0 and push.length() < 5.0: free = true      # ledge cancel: slid off, no landing lag
			var teeter: bool = st in ["dash", "run", "skid"] and absf(cmd.stick.x) < 0.3 and push.length() < 5.0      # let go by the edge: he stops on it
			if teeter: free = false
			if free:
				ground = false; coyote = 0
				if st in ["hurt", "tumble"]: pass
				else: _air("fall")
			else:
				pos.x = clampf(pos.x, p[0], p[1]); vel.x = 0.0; push.x = 0.0
				if teeter: run_dir = 0; act("idle")
		else: pos.y = p[2]
	else:
		if v.y <= 0.0: _try_land(from, v)
		if not ground: _walls(from)
	var rising := st == "attack" and move == "rise"      # the up special catches the edge on its way up
	if not ground and (v.y < 3.0 or rising) and ledge_cd == 0 and st in ["air", "glide", "attack", "airdodge", "tumble"] and not (st == "tumble" and f < stun) and not (st == "attack" and not (move in ["rise", "rocket"]) and cf < 20): _try_ledge()

func _try_land(from: Vector2, v: Vector2) -> void:
	for i in L.PLATS.size():
		var p: Array = L.PLATS[i]
		if pos.x < p[0] or pos.x > p[1] or from.y < p[2] - 0.02 or pos.y > p[2]: continue
		if i > 0 and (drop > 0 or (cmd.stick.y < -0.75 and st == "air")): continue
		pos.y = p[2]; ground = true; plat = i; jumps = 1; var hard := v.y < -17.0 or fast; fast = false; vel.y = 0.0; used = {}
		if st == "stun": return      # still dizzy
		resets = 0
		if st == "tumble":
			if tech < TECH_WINDOW or (slam and int(cmd.last.get("dodge", 99)) < TECH_WINDOW and cmd.gap >= TECH_LOCK):
				slam = false; push = Vector2.ZERO; inv = 22; L.sfx("tech", self); L.fx.ring(pos, 1.2, Color.WHITE, true)
				if absf(cmd.stick.x) > 0.3: _tech_roll(v.x)
				else: act("getup")
				return
			L.sfx("thud", self); L.fx.dust(pos, 0, 12); L.cam_kick(0.18)
			if slam:
				slam = false; used["caught"] = 1; sink = -FLAT; lag = 5; L.cam_kick(0.35); L.sfx("land_h", self); L.fx.ring(pos + Vector2(0, .1), 1.3, Color.WHITE, true)
				push = Vector2(clampf(push.x, -5.0, 5.0), SLAM_UP); ground = false; f = 0.0; stun = SLAM_STUN; flip_n = SLAM_STUN - 1.0; return
			if push.y < -14.0: push.y = -push.y * 0.72; ground = false; f = maxf(0.0, stun - 10.0); L.sfx("land_h", self); return      # driven into the floor: he bounces
			push *= 0.4; vel.x += push.x; push = Vector2.ZERO; act("down"); return
		if st == "hurt": push.y = 0.0; return
		L.fx.dust(pos, 0, 8 if hard else 4); L.sfx("land_h" if hard else "land", self, 0.7)
		if st == "attack" and ((move == "dair" and mv.get("boom", false)) or mv.get("quake_land", false)): L.quake(self)
		var ll := 4.0
		if st == "attack":
			ll = float(mv.get("land", 6)) if cf > 4 else 5.0
			if mv.get("air", false) and cf >= frames.get_animation(move).length * 60.0 - AUTO_END: ll = 4.0      # auto-cancel
			if whiff_paid: ll += float(whiff_lag if whiff_lag > 0 else whiff_extra)      # a whiffed strong aerial pays its recovery on landing
			if mv.get("air", false) and cf > 4 and (cmd.peek("dodge", LCANCEL) or cmd.peek("grab", LCANCEL)):
				cmd.take("dodge"); cmd.take("grab"); ll = ceilf(ll * 0.5); lcancels += 1; L.sfx("click", self); L.fx.ring(pos + Vector2(0, 0.1), 0.8, Color("9fe8ff"), true)
			if _hasted(move): ll /= float(ST.get("haste", 1.0))
		elif st == "airdodge":
			ll = WAVE_LAG
			if absf(vel.x) > 1.5: slide = SLIDE; slide_f = 0; L.fx.dust(pos, -int(signf(vel.x)), 6); L.sfx("slide", self, 0.5)
		elif st == "glide": ll = 6.0      # a glide sets down softly
		elif st == "grab": ll = 18.0      # an air grab that found nobody
		elif helpless: ll = 20.0
		elif hard: ll = 4.0      # Melee parity: a hard landing is the same 4 frames as any normal landing
		helpless = false; push.y = 0.0; act("land", "landh" if ll > 9.0 else "land"); landlag = ll; rate = 1.0
		return

func _walls(from: Vector2) -> void:      # the sides and the underside of the main stage, its lower corners rounded off
	var hw: float = float(ST.w) * 0.8; var top := -0.05; var bot: float = -L.DEPTH
	if pos.y >= top or pos.y + body_h() <= bot or absf(pos.x) >= L.HALF + hw: return
	var W: float = L.edge_x(minf(pos.y + body_h(), top)) + hw      # how far out the stage reaches beside him
	if absf(pos.x) >= W: return
	var s := signf(pos.x) if pos.x != 0.0 else 1.0
	var teching := st == "tumble" and tech < TECH_WINDOW
	if absf(pos.x) <= L.HALF - L.ROUND and from.y + body_h() <= bot + 0.1:
		pos.y = bot - body_h(); vel.y = minf(vel.y, 0.0); push.y = minf(push.y, 0.0)
		if teching: _wall_tech(0)
		return
	pos.x = s * W      # beside it, or up under the curve: out and round
	if teching: _wall_tech(int(s)); return
	if vel.x * s < 0.0: vel.x = 0.0
	if push.x * s < 0.0: push.x *= -0.55

func _try_ledge() -> void:
	if cmd.stick.y < -0.5: return
	var rising := st == "attack" and move == "rise" and vel.y + push.y >= 3.0
	for s in [-1, 1]:
		var e := Vector2(float(s) * float(L.HALF), 0.0)
		var d: float = (pos.x - e.x) * float(s)
		if d > (-float(L.ROUND) if rising else -0.05) and d < 1.1 and pos.y < (-0.9 if rising else -0.35) and pos.y > -2.35:
			if L.ledge_taken(s, self): continue
			grab_ledge(s); return
func ledge_at() -> Vector2: return Vector2(ledge * (L.HALF + 0.34), -body_h() * 0.93)
func grab_ledge(s: int) -> void:
	ledge = s; face = -s; ledge_from = pos; vel = Vector2.ZERO; push = Vector2.ZERO; helpless = false; fast = false; jumps = 1; used = {}
	act("ledge"); inv = 34; L.sfx("ledge", self); L.fx.star(Vector2(float(s) * float(L.HALF), 0.0), 0.6, Color("ffe066"))

# ---------- drawing
func draw_pose(dt: float, frac := 0.0) -> void:
	if hidden: rig.visible = false; return
	rig.visible = true
	if L.fighters.size() > 2 and dt < DT * .6 and posed == [clip, cf, st, face, pos]:      # a crowd: he has just been posed for the hits of this step; only slide him along
		var q := pos + ((vel + push) * DT * frac if lag == 0 and st in ["air", "glide", "tumble", "airdodge"] and not ground else Vector2.ZERO); position = Vector3(q.x, q.y, depth); return
	posed = [clip, cf, st, face, pos]
	var a := A.sample(_cl(), cf)
	a = A.mirror(a) if face < 0 else a.duplicate()      # a copy: what follows must not get into the clip itself
	if angle != 0 and st == "attack" and move in ["ftilt", "fsmash"]:      # whatever is reaching out goes up or down with the aim
		for o in [18, 21, 24, 27]:
			if a[o + 2] > 0.45: a[o + 1] += angle * 0.22
	if airgrab and not (st in ["grab", "hold", "throw"]): airgrab = false      # over, however it ended
	if bt < bn: a = A.mix(snap, a, smoothstep(0.0, 1.0, clampf((bt + frac) / bn, 0.0, 1.0)))
	if clip != "airslam": sink = 0.0
	elif lag == 0: sink = move_toward(sink, -FLAT if slam else 0.0, dt * (24.0 if slam else 5.0))
	a[42] += sink; a[15] += roll
	if flips > 0: a[15] = lerpf(flip_from, -TAU * flips, clampf((f + frac) / flip_n, 0.0, 1.0))
	shown = a
	var want := deg_to_rad(lerpf(90.0 - (22.0 if st != "ledge" else 6.0), 16.0, front)) * face
	if st in ["hold", "pummel", "held"] or (st == "throw" and foe.st == "held"): want = face * PI * 0.5      # chest to chest
	if clip == "lace": want = deg_to_rad(14.0) * face      # turned to us, or his own back hides the laces
	yaw = lerp_angle(yaw, want, 1.0 - exp(-dt * 20.0))
	var v := vel + push; var p := pos
	if lag == 0 and not (st in ["ledge", "ledgeup", "ledgeroll", "dead", "scene", "float"]) and not ground: p += v * DT * frac
	position = Vector3(p.x, p.y, depth); rig.position = Vector3(randf_range(-1, 1) * shake if shake > 0.0 else 0.0, 0.0, 0.0)
	rig.rotation.y = yaw + spin
	rig.grip = Grab.grips(self); rig.solid = Grab.body(foe) if st in ["hold", "pummel", "throw", "held"] else []
	# tool-made fighters copy the vaquero joint for joint, except where their own body decides: the duck, and hands on somebody else
	if rig.get("HYBRID"): rig.gait = move_toward(rig.gait, 0.0 if clip in ["crouch", "cjab"] or not rig.grip.is_empty() or not rig.solid.is_empty() else 1.0, dt * 10.0)
	if rig.get("laces") != null:
		rig.bow = laced > 0.0
		rig.tie = cf if clip == "lace" else -1.0; rig.across = Vector3(.97, 0, .24 * face)
		rig.laces = clampf((cf - 1.0) / 9.0, 0.0, 1.0) if clip == "lace" else 0.0
	if rig.get("hat_held") != null:      # what the move does with the sombrero, and a corkscrew round his own axis
		var src: Dictionary = mv if st == "attack" else (C.get(clip, {}) if st in ["throw", "pummel"] else {})
		var held: Array = src.get("hat", []); var sp: Array = src.get("spin", [])
		rig.hat_held = nm("LH") if held and cf >= held[0] and cf < held[1] else ""
		var hb: Array = src.get("hat_back", []); rig.hat_back = float(hb[2] if hb.size() > 2 else 1.0) if not hb.is_empty() and cf >= hb[0] and cf < hb[1] else 0.0
		var ts: Array = src.get("toss", [])
		rig.hat_fly = float(ts[2]) * sin(PI * (cf - ts[0]) / float(ts[1] - ts[0])) if ts and cf > ts[0] and cf < ts[1] else 0.0
		rig.corkscrew = TAU * sp[2] * face * clampf((cf + frac - sp[0]) / float(sp[1] - sp[0]), 0.0, 1.0) if sp and cf < sp[1] else 0.0
	rig.apply(a, dt if lag == 0 else 0.0001, Vector3(0, v.y, v.x * face))
