extends Node3D
# Drives freshtoast2 (Toast Squirrel): legless bouncing slice of angry toast with volume-preserving
# squash-and-stretch, rhythmic hops, live 3D eyelid/eye/teeth expressions, and toaster-heat glow.
const A = preload("res://scripts/fight/anim.gd")
const MID := 0.625
const SHADOW := ["Body"]

var model: Node3D
var tilt: Node3D
var squash_node: Node3D
var pts := {}
var solid: Array = []
var grip := {}
var props := {}
var hold := {}

var body_mi: MeshInstance3D
var eye_l: Node3D
var eye_r: Node3D
var lid_ul: Node3D
var lid_ur: Node3D
var lid_ll: Node3D
var lid_lr: Node3D
var nose: Node3D
var teeth: Node3D

var _lid_ul0 := Vector3.ZERO
var _lid_ur0 := Vector3.ZERO
var _eye_l0 := Vector3.ZERO
var _eye_r0 := Vector3.ZERO
var _teeth0 := Vector3.ZERO
var _nose0 := Vector3.ZERO

var _expr := "angry"
var _blink := 0.0
var _bp := 0.0
var _bv := 0.0
var _heat := 0.0
var _skin_mats: Array = []
var _base_colors: Array = []

const SKIN_TINT := [
	Color(1.00, 1.00, 1.00),       # 0: classic golden toast
	Color(0.68, 0.84, 1.12),       # 1: blueberry / blue team toast
	Color(0.76, 1.08, 0.74),       # 2: matcha green toast
	Color(0.96, 0.74, 1.14),       # 3: ube purple toast
	Color(1.18, 0.72, 0.64),       # 4: cinnamon red team toast
	Color(1.14, 1.02, 0.72),       # 5: honey-butter golden twin
]

func build(_level = null) -> void:
	tilt = Node3D.new(); tilt.position.y = MID; add_child(tilt)
	squash_node = Node3D.new(); squash_node.position.y = -MID; tilt.add_child(squash_node)
	model = (load("res://art/freshtoast2.glb") as PackedScene).instantiate()
	squash_node.add_child(model)
	body_mi = model.find_child("Body", true, false) as MeshInstance3D
	eye_l = model.find_child("EyeL", true, false) as Node3D
	eye_r = model.find_child("EyeR", true, false) as Node3D
	lid_ul = model.find_child("LidUpL", true, false) as Node3D
	lid_ur = model.find_child("LidUpR", true, false) as Node3D
	lid_ll = model.find_child("LidLoL", true, false) as Node3D
	lid_lr = model.find_child("LidLoR", true, false) as Node3D
	nose = model.find_child("Nose", true, false) as Node3D
	teeth = model.find_child("Teeth", true, false) as Node3D
	if lid_ul: _lid_ul0 = lid_ul.rotation
	if lid_ur: _lid_ur0 = lid_ur.rotation
	if eye_l: _eye_l0 = eye_l.rotation
	if eye_r: _eye_r0 = eye_r.rotation
	if teeth: _teeth0 = teeth.position
	if nose: _nose0 = nose.position
	# Duplicate toast body & lid materials so each player slot can dye & glow independently
	for mi in meshes():
		if mi.mesh == null: continue
		for s in mi.mesh.get_surface_count():
			var mt = mi.mesh.surface_get_material(s)
			if mt is BaseMaterial3D and mt.resource_name in ["toast_face", "toast_back", "toast_crust", "toast_lid"]:
				var dup := mt.duplicate() as BaseMaterial3D
				mi.set_surface_override_material(s, dup)
				_skin_mats.append(dup)
				_base_colors.append(dup.albedo_color)
	_points(A.blank())

func meshes() -> Array: return model.find_children("*", "MeshInstance3D", true, false)

func outfit(skin: int) -> void:
	var t: Color = SKIN_TINT[clampi(skin, 0, SKIN_TINT.size() - 1)]
	for i in _skin_mats.size():
		var m := _skin_mats[i] as BaseMaterial3D
		var b: Color = _base_colors[i]
		m.albedo_color = Color(b.r * t.r, b.g * t.g, b.b * t.b, b.a)
	face("angry")

func face(kind: String) -> void:
	_expr = kind

func react(_kind: String, strength := 1.0) -> void:
	_bv -= 9.5 * strength
	if _kind == "pain": face("hurt")

func dress(me, L, dt: float) -> void:
	var want := "angry"
	if me.st == "hurt": want = "hurt"
	elif me.st in ["tumble", "held"]: want = "shock"
	elif me.st in ["down", "stun"]: want = "hurt"
	elif me.st in ["power", "charge"] or (me.st == "attack" and (me.mv.get("smash", false) or me.mv.has("toast_heat"))): want = "yell"
	elif me.st == "taunt" or me.clip == "win": want = "grin"
	elif me.st == "float": want = "shock"
	elif me.foe and me.foe.st in ["hurt", "tumble", "dead"]: want = "grin"
	face(want)
	_blink = 1.0 if want in ["angry", "grin"] and fmod(L.clock + me.slot * .7, 3.3) < .11 else 0.0
	# Toaster-heat orange glow during toaster charge / pop-up / smash charge
	var hot := 0.0
	if me.st == "attack":
		if me.mv.has("toast_heat"):
			var th: Array = me.mv.toast_heat
			if me.cf >= th[0] and me.cf <= th[1]: hot = 1.0
		elif me.mv.get("smash", false) and me.charge > 0.0:
			hot = clampf(me.charge / 45.0, 0.15, 1.0)
	elif me.powered > 0.0:
		hot = 0.45
	_heat = move_toward(_heat, hot, dt * 8.0)
	for m in _skin_mats:
		var bm := m as BaseMaterial3D
		if _heat > 0.01:
			bm.emission_enabled = true
			bm.emission = Color("ff6a14")
			bm.emission_energy_multiplier = _heat * 1.15
		else:
			bm.emission_enabled = false

func apply(a: PackedFloat32Array, dt: float, vel := Vector3.ZERO) -> void:
	# Spring wobble on hits/landings
	_bv += (-140.0 * _bp - 16.0 * _bv) * dt
	_bp = clampf(_bp + _bv * dt, -0.25, 0.25)

	# Pose channels (already in radians from anim.gd): pelvis offset p (0..2), pelvis rot pr (3..5), spine rot sp (6..8), flip fl (15..17), stretch sy (41), dy (42)
	var px := a[0]; var py := a[1]; var pz := a[2]
	var rx := a[3] * 0.65 + a[6] * 0.45 + a[15]
	var ry := a[4] * 0.55 + a[7] * 0.35 + a[16]
	var rz := a[5] * 0.65 + a[8] * 0.45 + a[17]
	# Subtle velocity lean into bounce direction
	rx += clampf(vel.z * 0.016, -0.22, 0.22)

	var sy := clampf(a[41] + _bp * 0.45 + clampf(vel.y * 0.008, -0.10, 0.14), 0.62, 1.48)
	var sxz := 1.0 / sqrt(maxf(sy, 0.45))

	# Keep feet/base grounded at y=0 while squashing, plus bounce offset dy + py
	var lift := maxf(0.0, a[42] + py * 0.7) if a[42] >= 0.0 else (a[42] + py * 0.7)
	tilt.position = Vector3(px * 0.6, MID + lift, pz * 0.55)
	tilt.rotation = Vector3(rx, ry, rz)
	squash_node.scale = Vector3(sxz, sy, sxz)
	squash_node.position = Vector3(0.0, -MID * sy, 0.0)

	_animate_face(dt)
	_points(a)

func _animate_face(dt: float) -> void:
	var k := 1.0 - exp(-dt * 18.0)
	var ul_r := _lid_ul0; var ur_r := _lid_ur0
	var eye_s := Vector3.ONE
	var teeth_y := _teeth0.y
	var nose_s := Vector3.ONE
	match _expr:
		"angry":
			pass
		"yell":
			ul_r = _lid_ul0 + Vector3(-0.18, 0.0, -0.16)
			ur_r = _lid_ur0 + Vector3(-0.18, 0.0, +0.16)
			eye_s = Vector3(1.06, 1.08, 1.06)
			teeth_y = _teeth0.y - 0.024
			nose_s = Vector3(1.08, 1.08, 1.12)
		"hurt":
			ul_r = _lid_ul0 + Vector3(0.45, 0.0, +0.25)
			ur_r = _lid_ur0 + Vector3(0.45, 0.0, -0.25)
			eye_s = Vector3(0.92, 0.78, 0.92)
			teeth_y = _teeth0.y - 0.014
		"shock":
			ul_r = _lid_ul0 + Vector3(-0.52, 0.0, +0.35)
			ur_r = _lid_ur0 + Vector3(-0.52, 0.0, -0.35)
			eye_s = Vector3(1.12, 1.14, 1.10)
			teeth_y = _teeth0.y - 0.020
		"grin":
			ul_r = _lid_ul0 + Vector3(-0.12, 0.0, +0.22)
			ur_r = _lid_ur0 + Vector3(-0.12, 0.0, -0.22)
			teeth_y = _teeth0.y - 0.010
	if _blink > 0.5:
		ul_r.x += 0.65; ur_r.x += 0.65
	if lid_ul: lid_ul.rotation = lid_ul.rotation.lerp(ul_r, k)
	if lid_ur: lid_ur.rotation = lid_ur.rotation.lerp(ur_r, k)
	if eye_l: eye_l.scale = eye_l.scale.lerp(eye_s, k)
	if eye_r: eye_r.scale = eye_r.scale.lerp(eye_s, k)
	if teeth: teeth.position.y = lerpf(teeth.position.y, teeth_y, k)
	if nose: nose.scale = nose.scale.lerp(nose_s, k)

func _points(a: PackedFloat32Array) -> void:
	var T := squash_node.global_transform
	var pe := T * Vector3(0.0, 0.36, 0.0)
	var ch := T * Vector3(0.0, 0.65, 0.0)
	var hd := T * Vector3(0.0, 1.00, 0.04)
	var mo := T * Vector3(0.0, 0.515, 0.24)
	# Map limb anchors onto toast cheeks / corners + extend smoothly on attack reach (a[18..23])
	var lh_loc := Vector3(-0.48 - maxf(0.0, a[18]) * 0.22, 0.58 + a[19] * 0.36, 0.14 + a[20] * 0.55)
	var rh_loc := Vector3(+0.48 + maxf(0.0, a[21]) * 0.22, 0.58 + a[22] * 0.36, 0.14 + a[23] * 0.55)
	pts["PE"] = pe
	pts["CH"] = ch
	pts["HD"] = hd
	pts["MO"] = mo
	pts["LH"] = T * lh_loc
	pts["RH"] = T * rh_loc
	pts["LE"] = T * Vector3(-0.36, 0.58, 0.06)
	pts["RE"] = T * Vector3(+0.36, 0.58, 0.06)
	pts["LF"] = T * Vector3(-0.24, 0.08, 0.05)
	pts["RF"] = T * Vector3(+0.24, 0.08, 0.05)
	pts["LK"] = T * Vector3(-0.26, 0.24, 0.04)
	pts["RK"] = T * Vector3(+0.26, 0.24, 0.04)
	pts["BE"] = T * Vector3(0.0, 0.42, 0.18)
