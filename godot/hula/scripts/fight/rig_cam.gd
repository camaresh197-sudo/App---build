extends "res://scripts/fight/rig_glb.gd"
# Cam (man + cat duo) on the DuoRig GLB (tools/fighters/Cam.blend -> art/cam.glb): raw model 1.84 m, scaled to 5'7" (1.70 m) by his
# roster scale (0.924). DuoRig uses UE-style bone names (clavicle_l, neck_01, ball_l, 01 fingers) and carries the cat beside him
# (cat_root, cat_* bones, child of Root). The man is driven by rig_glb like every other fighter; the cat gets her own procedural
# trot/tail/ears/head on top (she stands and trots beside him, never in his way).

func _init() -> void:
	who = "cam"; MODEL = "res://art/cam.glb"; SCHEME = "cam"; MID = 0.920; K = 1.051; HAS_BELLY = false
	SWAY = []
	HIDE = []
	CLEAR = true          # thin man in borrowed guard poses: keep his fists off his own chest
	HYBRID = false

const DYED := {"duo_cloth": ["duo_cloth"]}
func outfit(skin: int = 0) -> void:
	preload("res://scripts/fight/roster.gd").dye("cam", skin, meshes(), DYED)

# DuoRig bone roles (rig_glb's dot/pat/mama schemes do not cover UE names)
func _names() -> void:
	for sd in ["l", "r"]:
		NM["thigh_" + sd] = "thigh_" + sd; NM["calf_" + sd] = "calf_" + sd; NM["foot_" + sd] = "foot_" + sd; NM["ball_" + sd] = "ball_" + sd
		NM["clav_" + sd] = "clavicle_" + sd; NM["upperarm_" + sd] = "upperarm_" + sd; NM["lowerarm_" + sd] = "lowerarm_" + sd; NM["hand_" + sd] = "hand_" + sd
		NM["ftwist_" + sd] = "forearm_twist_" + sd; NM["eye_" + sd] = "eye_" + sd
		for fn in ["thumb", "index", "middle", "ring", "pinky"]:
			for j in 3: NM["%s_%s_%d" % [fn, sd, j + 1]] = "%s_%02d_%s" % [fn, j + 1, sd]
	NM["pelvis"] = "pelvis"; NM["sp1"] = "spine_01"; NM["sp2"] = "spine_02"; NM["sp3"] = "spine_03"
	NM["neck"] = "neck_01"; NM["head"] = "head"; NM["jaw"] = ""; NM["belly"] = "belly"

# his own face shapes (cam.glb has the ARKit-style set on Head/Skin/Teeth_lower/Lashes, brows on Brows, blink on Eyes/EyeCorner)
const CAM_FACES := {
	"calm": {},
	"grin": {"smile": 0.8, "mouthSmileLeft": 0.7, "mouthSmileRight": 0.7},
	"happy": {"smile": 1.0, "mouthSmileLeft": 0.9, "mouthSmileRight": 0.9, "big_grin": 0.5, "eyeSquintLeft": 0.3, "eyeSquintRight": 0.3},
	"angry": {"browDownLeft": 0.85, "browDownRight": 0.85, "angry": 0.8, "smirk": 0.25},
	"yell": {"browDownLeft": 0.8, "browDownRight": 0.8, "jawOpen": 0.8, "v_AA": 0.8, "angry": 0.7},
	"hurt": {"eyeSquintLeft": 0.8, "eyeSquintRight": 0.8, "jawOpen": 0.4, "browDownLeft": 0.4, "browDownRight": 0.4, "v_AA": 0.5, "pout": 0.5},
	"pain": {"eyeSquintLeft": 1.0, "eyeSquintRight": 1.0, "browDownLeft": 0.6, "browDownRight": 0.6, "jawOpen": 0.55, "v_AA": 0.85, "v_OH": 0.35, "pout": 0.35, "angry": 0.85},
	"shock": {"eyeWideLeft": 0.9, "eyeWideRight": 0.9, "browUpLeft": 0.8, "browUpRight": 0.8, "jawOpen": 0.5, "v_OH": 0.5},
	"sad": {"frown": 0.85, "pout": 1.0, "browUpLeft": 0.25, "browUpRight": 0.25},
	"laugh": {"mouthSmileLeft": 0.8, "mouthSmileRight": 0.8, "jawOpen": 0.5, "big_grin": 0.8, "v_AA": 0.4},
	"wacky": {"wacky_excited": 1.0, "eyeWideLeft": 0.7, "eyeWideRight": 0.7, "jawOpen": 0.4},
	"smirk": {"smirk": 0.9, "smile": 0.4},
}
func face(n: String) -> void:
	var m: Dictionary = CAM_FACES.get(n, {})
	if n in ["disgust", "battle_cry", "triumph", "sorrow", "determined"]:
		m = {"disgust": CAM_FACES.hurt, "battle_cry": CAM_FACES.yell, "triumph": CAM_FACES.happy, "sorrow": CAM_FACES.sad, "determined": CAM_FACES.angry}[n]
	shapes = m; jaw = 0.0

# ---- the cat, animated on top of rig_glb's pose (she is all cat_* bones under Root)
var _cat_idx: Array = []
var _cat_G: Dictionary = {}       # bone index -> posed global transform (also feeds rig_glb._points / G)
var _root_i := 0
var _ct := 0.0                    # clock for idle motion
var _cphase := 0.0                # trot cycle
var _cspeed := 0.0                # smoothed ground speed
var _calert := 0.0                # hurt/hiss timer (react)
var _chop := 0.0                  # smoothed vertical velocity

func build(level = null) -> void:
	super.build(level)
	_root_i = ix.get("Root", 0)
	_cat_idx.clear()
	for i in sk.get_bone_count():
		if sk.get_bone_name(i).begins_with("cat_"): _cat_idx.append(i)

func apply(a: PackedFloat32Array, dt: float, vel := Vector3.ZERO) -> void:
	super.apply(a, dt, vel)
	_cat(dt, vel)

func react(n: String, _s: float) -> void:
	if n == "pain": _calert = 0.65

func _cat(dt: float, vel: Vector3) -> void:
	dt = clampf(dt, 0.0, 0.05)
	_ct += dt
	var sp := Vector2(vel.z, vel.x).length()
	_cspeed = lerpf(_cspeed, sp, 1.0 - exp(-8.0 * dt))
	_chop = lerpf(_chop, vel.y, 1.0 - exp(-10.0 * dt))
	_calert = maxf(_calert - dt, 0.0)
	var run := clampf(_cspeed / 5.0, 0.0, 1.0)
	if _cspeed > 0.35: _cphase += dt * (4.0 + _cspeed * 2.1)
	var bob := absf(sin(_cphase)) * 0.045 * run + sin(_ct * 2.0) * 0.006 * (1.0 - run)
	var stride := sin(_cphase) * 0.055 * run
	var yaw := sin(_ct * 0.7) * 0.10 * (1.0 - run) - clampf(vel.x, -1.0, 1.0) * 0.15
	var pitch := 0.10 * run + clampf(_chop, -12.0, 12.0) * 0.012 + (0.20 if _calert > 0.0 else 0.0)
	var D := {}
	D["cat_root"] = Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, pitch)
	# spine bob and gallop
	D["cat_spine_2"] = Basis(Vector3.RIGHT, sin(_cphase * 2.0) * 0.05 * run)
	D["cat_chest"] = Basis(Vector3.RIGHT, -sin(_cphase * 2.0) * 0.06 * run)
	# trotting paws: alternate diagonal pairs
	if _cat_idx.has(ix.get("cat_thigh_l", -1)):
		var sw := sin(_cphase) * 0.55 * run; var sw2 := sin(_cphase + PI) * 0.55 * run
		D["cat_thigh_l"] = Basis(Vector3.RIGHT, sw); D["cat_thigh_r"] = Basis(Vector3.RIGHT, sw2)
		D["cat_shin_l"] = Basis(Vector3.RIGHT, -maxf(sw, 0.0) * 0.7); D["cat_shin_r"] = Basis(Vector3.RIGHT, -maxf(sw2, 0.0) * 0.7)
		if _cat_idx.has(ix.get("cat_upperarm_l", -1)):
			D["cat_upperarm_l"] = Basis(Vector3.RIGHT, sw2 * 0.75); D["cat_upperarm_r"] = Basis(Vector3.RIGHT, sw * 0.75)
	# tail: lazy sway at rest, streaming behind when he runs, stiff and up when she is startled
	var wag_a := 0.16 + 0.22 * run + (0.35 if _calert > 0.0 else 0.0)
	var lift := 0.05 + 0.14 * run + (0.35 if _calert > 0.0 else 0.0)
	for k in 8:
		var nm := "cat_tail_%d" % (k + 1)
		if not ix.has(nm): continue
		D[nm] = Basis(Vector3.UP, sin(_ct * 2.6 - k * 0.55) * wag_a * (0.45 + 0.08 * k)) * Basis(Vector3.RIGHT, -lift * (0.35 + 0.10 * k))
	# ears: twitch now and then, flatten when hurt
	if ix.has("cat_ear_l"):
		var tw := sin(_ct * 17.0) * 0.12 * maxf(sin(_ct * 0.9 + 1.3), 0.0) * (1.0 - run)
		var flat := -_calert * 0.8 - run * 0.12
		D["cat_ear_l"] = Basis(Vector3.FORWARD, -tw + flat * 0.5) * Basis(Vector3.RIGHT, flat * 0.3)
		D["cat_ear_r"] = Basis(Vector3.FORWARD, tw - flat * 0.5) * Basis(Vector3.RIGHT, flat * 0.3)
	# head: glances up at him now and then, opens her mouth to hiss when he is hit
	if ix.has("cat_head"):
		D["cat_head"] = Basis(Vector3.UP, sin(_ct * 0.9) * 0.22 * (1.0 - run) + yaw * -0.5) * Basis(Vector3.RIGHT, -0.08 * run - _calert * 0.25)
	if ix.has("cat_jaw"):
		D["cat_jaw"] = Basis(Vector3.RIGHT, -_calert * 0.5 - run * 0.10)
	# solve just the cat subtree, under Root at its rest global pose
	var DD := {_root_i: Basis.IDENTITY}
	var GG := {_root_i: Transform3D(RB[_root_i], H[_root_i])}
	var off := Vector3(0.0, bob, stride)
	for i in _cat_idx:
		var n := sk.get_bone_name(i); var p := par[i]
		var d: Basis = D.get(n, Basis.IDENTITY)
		var pd: Basis = DD.get(p, Basis.IDENTITY)
		var base: Transform3D = GG.get(p, GG[_root_i])
		var x: Vector3 = base.origin + pd * (H[i] - H[p] + (off if n == "cat_root" else Vector3.ZERO))
		var g := Transform3D(d * (RB[i] as Basis), x)
		DD[i] = d; GG[i] = g; _cat_G[i] = g
		sk.set_bone_pose(i, base.affine_inverse() * g)
		G[i] = g       # rig_glb._points reads G
	_points()

func _points() -> void:
	super._points()
	if ix.has("cat_head"):
		var T := sk.global_transform
		var at: Transform3D = _cat_G.get(ix["cat_head"], G[ix["cat_head"]])
		pts["CT"] = T * at.origin
