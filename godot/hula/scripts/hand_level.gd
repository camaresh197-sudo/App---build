extends Node
# HandLevel: Dual-thumb front-camera controller 3D sandbox demo.
# Left thumb = analog walk stick; Right thumb = A (down/punch), B (right/jump),
# X (left/spin), Y (up/dash). Uses HandCtrl (MediaPipe Hands 21-point x 2 hands on Android,
# or keyboard/touch simulation with animated skeletons on desktop).
# Mobile-safe GLES3 SubViewport: MSAA_DISABLED, CLEAR_MODE_ALWAYS, no clearcoat, freed on exit.

const HandCtrl = preload("res://scripts/hand_ctrl.gd")

const FW := 772.0
const FH := 360.0
const VP_W := 960
const VP_H := 448

const BTN_COLS := {
	"a": Color("2ecc71"), # green / index = PUNCH
	"b": Color("ff4d79"), # pink-red / middle = JUMP
	"x": Color("38b6ff"), # blue / ring = SPIN
	"y": Color("ffd32a"), # yellow / pinky = DASH
}

const GRAVITY := 24.0
const JUMP_VEL := 9.8
const MOVE_SPEED := 7.2
const DASH_SPEED := 14.5
const PLAYER_R := 0.55

var m
var first_person := false
var hc: HandCtrl = null

# 3D scene nodes (cleaned up in on_finish / _exit_tree)
var vp: SubViewport = null
var root3d: Node3D = null
var cam: Camera3D = null
var player_node: Node3D = null
var body_piv: Node3D = null
var arm_l: Node3D = null
var arm_r: Node3D = null
var leg_l: Node3D = null
var leg_r: Node3D = null
var fist_fx: MeshInstance3D = null
var world_node: Node3D = null

# Player physics state
var p_pos := Vector3(0.0, 0.0, 8.0)
var p_vel := Vector3.ZERO
var p_yaw := PI # facing -Z initially (into the arena)
var grounded := true
var walk_phase := 0.0
var punch_t := 0.0
var punch_side := 1.0
var spin_t := 0.0
var dash_t := 0.0
var punch_hit_done := false
var score := 0
var crates_hit := 0
var shake := 0.0
var status_flash := ""
var status_t := 0.0

# Crude 3D colliders & punchable crates
var blocks: Array = []  # {box: AABB}
var crates: Array = []  # {node: MeshInstance3D, pos: Vector3, vel: Vector3, hit_t: float, home: Vector3}
var pops: Array = []    # {p: Vector3, txt: String, col: Color, life: float}

# Virtual controller geometry (updated each draw from R, H)
var stick_center := Vector2(92.0, 274.0)
var stick_radius := 44.0
var l_rect := Rect2(44.0, 194.0, 68.0, 24.0)
var btn_centers := {}
var btn_radius := 21.0
var cal_btn_rect := Rect2(650.0, 10.0, 108.0, 24.0)
var skip_btn_rect := Rect2(480.0, 108.0, 104.0, 26.0)
var exit_btn_rect := Rect2(14.0, 10.0, 66.0, 24.0)

# Active touch tracking for fallback virtual gamepad
var _stick_tid := -1
var _btn_tids := {}
var _touch_stick := Vector2.ZERO
var _touch_btns := {"a": false, "b": false, "x": false, "y": false, "l": false, "r": false}
var _switched_portrait := false

func _ready() -> void:
	if OS.has_feature("mobile"):
		DisplayServer.screen_set_orientation(DisplayServer.SCREEN_PORTRAIT)
		_switched_portrait = true
	hc = HandCtrl.new()
	hc.start()
	_layout(FW, FH)
	if not hc.calibrated:
		hc.start_calibration()
	# Disable mounted 3D hero subviewport while this level runs
	if m and m.hero3d and is_instance_valid(m.hero3d):
		if m.hero3d.vp:
			m.hero3d.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if m.hero3d.pvp:
			m.hero3d.pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_build_3d_scene()

func _exit_tree() -> void:
	on_finish()

func on_finish() -> void:
	if _switched_portrait and OS.has_feature("mobile"):
		DisplayServer.screen_set_orientation(DisplayServer.SCREEN_LANDSCAPE)
		_switched_portrait = false
	if hc != null:
		hc.stop()
	if vp != null and is_instance_valid(vp):
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		vp.size = Vector2i(2, 2)
		if vp.get_parent():
			vp.get_parent().remove_child(vp)
		vp.free()
	vp = null
	root3d = null
	cam = null
	player_node = null
	blocks.clear()
	crates.clear()
	_stick_tid = -1
	_btn_tids.clear()

func hud_hidden() -> bool:
	return true

func set_viewports_frozen(on: bool) -> void:
	if vp != null and is_instance_valid(vp):
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS

func tap(_pos: Vector2) -> bool:
	return false

func look_by(_rel: Vector2) -> void:
	pass

func _layout(R: float, H: float) -> void:
	var portrait := H > R * 1.05
	if portrait:
		stick_radius = 40.0
		btn_radius = 19.0
		stick_center = Vector2(maxf(62.0, R * 0.22), H - 102.0)
		l_rect = Rect2(stick_center.x - 34.0, stick_center.y - stick_radius - 36.0, 68.0, 24.0)
		var rc := Vector2(minf(R - 66.0, R * 0.76), H - 102.0)
		var off := 36.0
		btn_centers = {
			"a": rc + Vector2(0.0, off),     # bottom = PUNCH
			"b": rc + Vector2(off, 0.0),     # right = JUMP
			"x": rc + Vector2(-off, 0.0),    # left = SPIN
			"y": rc + Vector2(0.0, -off),    # top = DASH
		}
		cal_btn_rect = Rect2(R - 98.0, 10.0, 88.0, 24.0)
		var cw := minf(R - 20.0, 400.0)
		skip_btn_rect = Rect2(R * 0.5 + cw * 0.5 - 104.0, 114.0, 94.0, 26.0)
		exit_btn_rect = Rect2(10.0, 10.0, 54.0, 24.0)
	else:
		stick_radius = 44.0
		btn_radius = 21.0
		stick_center = Vector2(92.0, H - 86.0)
		l_rect = Rect2(44.0, H - 166.0, 68.0, 24.0)
		var rc := Vector2(R - 104.0, H - 96.0)
		var off := 42.0
		btn_centers = {
			"a": rc + Vector2(0.0, off),     # bottom = PUNCH
			"b": rc + Vector2(off, 0.0),     # right = JUMP
			"x": rc + Vector2(-off, 0.0),    # left = SPIN
			"y": rc + Vector2(0.0, -off),    # top = DASH
		}
		cal_btn_rect = Rect2(R - 122.0, 10.0, 108.0, 24.0)
		skip_btn_rect = Rect2(R * 0.5 + 94.0, 108.0, 104.0, 26.0)
		exit_btn_rect = Rect2(14.0, 10.0, 66.0, 24.0)

# ---------- Crude 3D World Construction ----------

func _mat(col: Color, rough := 0.78, emit := false) -> StandardMaterial3D:
	var sm := StandardMaterial3D.new()
	sm.albedo_color = col
	sm.roughness = rough
	if emit:
		sm.emission_enabled = true
		sm.emission = col
		sm.emission_energy_multiplier = 1.6
	return sm

func _add_box(pos: Vector3, sz: Vector3, col: Color, collide := true, rough := 0.8) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = sz
	mi.mesh = bm
	mi.material_override = _mat(col, rough)
	mi.position = pos
	world_node.add_child(mi)
	if collide:
		blocks.append(AABB(pos - sz * 0.5, sz))
	return mi

func _build_3d_scene() -> void:
	vp = SubViewport.new()
	vp.size = Vector2i(VP_W, VP_H)
	vp.transparent_bg = false
	vp.handle_input_locally = false
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)

	root3d = Node3D.new()
	vp.add_child(root3d)

	# Simple bright sky environment
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("5ec4ff")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("dceeff")
	env.ambient_light_energy = 0.72
	env.fog_enabled = true
	env.fog_light_color = Color("8bd3ff")
	env.fog_density = 0.012
	var we := WorldEnvironment.new()
	we.environment = env
	root3d.add_child(we)

	# Key sun light (no expensive shadow map needed for crude sandbox)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48.0, 32.0, 0.0)
	sun.light_energy = 1.35
	root3d.add_child(sun)

	cam = Camera3D.new()
	cam.fov = 58.0
	cam.near = 0.2
	cam.far = 140.0
	root3d.add_child(cam)

	world_node = Node3D.new()
	root3d.add_child(world_node)

	# Checkerboard arena ground (8x8 crude tiles)
	var tile_sz := 6.0
	for gx in range(-4, 4):
		for gz in range(-4, 4):
			var c := Color("4a9e52") if (gx + gz) % 2 == 0 else Color("3c8744")
			_add_box(Vector3((gx + 0.5) * tile_sz, -0.25, (gz + 0.5) * tile_sz), Vector3(tile_sz, 0.5, tile_sz), c, false, 0.92)

	# Perimeter walls
	var w_col := Color("8d99ae")
	_add_box(Vector3(0, 1.5, -24.5), Vector3(50, 3, 1), w_col, true)
	_add_box(Vector3(0, 1.5, 24.5), Vector3(50, 3, 1), w_col, true)
	_add_box(Vector3(-24.5, 1.5, 0), Vector3(1, 3, 50), w_col, true)
	_add_box(Vector3(24.5, 1.5, 0), Vector3(1, 3, 50), w_col, true)

	# Stepped platforms you can jump onto
	_add_box(Vector3(-7.0, 0.55, 0.0), Vector3(4.5, 1.1, 4.5), Color("d99b52"), true)
	_add_box(Vector3(-7.0, 1.15, -5.0), Vector3(4.5, 2.3, 4.5), Color("c47d3b"), true)
	_add_box(Vector3(-1.5, 1.75, -8.5), Vector3(6.5, 3.5, 4.0), Color("e07a5f"), true)
	_add_box(Vector3(8.5, 0.65, -2.0), Vector3(5.0, 1.3, 5.0), Color("6d9dc5"), true)
	_add_box(Vector3(11.0, 1.4, 5.0), Vector3(4.0, 2.8, 4.0), Color("4e7ca3"), true)

	# Tall landmark pillars
	_add_box(Vector3(-14.0, 3.5, -14.0), Vector3(2.2, 7.0, 2.2), Color("e9c46a"), true)
	_add_box(Vector3(14.0, 4.5, -14.0), Vector3(2.2, 9.0, 2.2), Color("e76f51"), true)
	_add_box(Vector3(-15.0, 2.5, 10.0), Vector3(2.5, 5.0, 2.5), Color("2a9d8f"), true)

	# Punchable crates scattered around the map
	var crate_spots := [
		Vector3(0.0, 0.6, 2.0),
		Vector3(2.4, 0.6, -1.5),
		Vector3(-2.6, 0.6, -1.0),
		Vector3(0.0, 0.6, -4.5),
		Vector3(-7.0, 1.7, 0.0),
		Vector3(8.5, 1.9, -2.0),
		Vector3(5.2, 0.6, 4.2),
		Vector3(-4.5, 0.6, 5.0),
		Vector3(-1.5, 4.1, -8.5),
	]
	for sp in crate_spots:
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(1.15, 1.15, 1.15)
		mi.mesh = bm
		mi.material_override = _mat(Color("ffbe0b"), 0.55)
		mi.position = sp
		world_node.add_child(mi)
		crates.append({"node": mi, "pos": sp, "vel": Vector3.ZERO, "hit_t": 0.0, "home": sp})

	_build_player_rig()
	_update_camera(1.0)

func _part(parent: Node3D, pos: Vector3, sz: Vector3, col: Color, emit := false) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = sz
	mi.mesh = bm
	mi.material_override = _mat(col, 0.5, emit)
	mi.position = pos
	parent.add_child(mi)
	return mi

func _build_player_rig() -> void:
	player_node = Node3D.new()
	player_node.position = p_pos
	root3d.add_child(player_node)

	body_piv = Node3D.new()
	player_node.add_child(body_piv)

	# Crude chunky hero character
	_part(body_piv, Vector3(0.0, 1.05, 0.0), Vector3(0.72, 0.85, 0.42), Color("2ec4b6")) # torso
	_part(body_piv, Vector3(0.0, 1.78, 0.0), Vector3(0.56, 0.56, 0.56), Color("ffcdb2")) # head
	_part(body_piv, Vector3(0.0, 1.82, 0.27), Vector3(0.42, 0.16, 0.08), Color("1d3557")) # visor
	_part(body_piv, Vector3(0.0, 2.12, 0.0), Vector3(0.74, 0.14, 0.74), Color("e63946")) # brim hat!

	# Legs
	leg_l = Node3D.new(); leg_l.position = Vector3(-0.20, 0.62, 0.0); body_piv.add_child(leg_l)
	_part(leg_l, Vector3(0.0, -0.31, 0.0), Vector3(0.24, 0.62, 0.26), Color("3a506b"))
	leg_r = Node3D.new(); leg_r.position = Vector3(0.20, 0.62, 0.0); body_piv.add_child(leg_r)
	_part(leg_r, Vector3(0.0, -0.31, 0.0), Vector3(0.24, 0.62, 0.26), Color("3a506b"))

	# Arms
	arm_l = Node3D.new(); arm_l.position = Vector3(-0.52, 1.36, 0.0); body_piv.add_child(arm_l)
	_part(arm_l, Vector3(0.0, -0.28, 0.0), Vector3(0.22, 0.60, 0.22), Color("2ec4b6"))
	_part(arm_l, Vector3(0.0, -0.58, 0.0), Vector3(0.26, 0.26, 0.26), Color("ffcdb2"))
	arm_r = Node3D.new(); arm_r.position = Vector3(0.52, 1.36, 0.0); body_piv.add_child(arm_r)
	_part(arm_r, Vector3(0.0, -0.28, 0.0), Vector3(0.22, 0.60, 0.22), Color("2ec4b6"))
	_part(arm_r, Vector3(0.0, -0.58, 0.0), Vector3(0.26, 0.26, 0.26), Color("ffcdb2"))

	# Bright punch burst sphere
	fist_fx = MeshInstance3D.new()
	var sph := SphereMesh.new()
	sph.radius = 0.42
	sph.height = 0.84
	fist_fx.mesh = sph
	fist_fx.material_override = _mat(Color("ffe600"), 0.2, true)
	fist_fx.visible = false
	body_piv.add_child(fist_fx)

# ---------- Input ----------

func _gather_sim_input() -> void:
	var sv := _touch_stick
	var kb := Vector2.ZERO
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT): kb.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT): kb.x += 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP): kb.y -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN): kb.y += 1.0
	if kb.length_squared() > 0.01:
		sv = kb.normalized()

	var bs := {
		"a": _touch_btns["a"] or Input.is_key_pressed(KEY_J) or Input.is_key_pressed(KEY_Z),
		"b": _touch_btns["b"] or Input.is_key_pressed(KEY_K) or Input.is_key_pressed(KEY_SPACE),
		"x": _touch_btns["x"] or Input.is_key_pressed(KEY_U) or Input.is_key_pressed(KEY_X),
		"y": _touch_btns["y"] or Input.is_key_pressed(KEY_I) or Input.is_key_pressed(KEY_SHIFT),
		"l": _touch_btns["l"] or Input.is_key_pressed(KEY_Q),
		"r": _touch_btns["r"],
	}
	hc.set_sim_input(sv, bs)

func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	var R: float = m._right() if m else FW
	var H: float = m._vis_h() if m else FH
	_layout(R, H)

	if e is InputEventScreenTouch or (e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT):
		var pressed: bool = e.pressed
		var tid: int = e.index if e is InputEventScreenTouch else 99
		if pressed:
			if exit_btn_rect.has_point(pos):
				on_finish()
				if m: m.open_map()
				return true
			if hc.cal_step >= 0:
				if skip_btn_rect.has_point(pos):
					hc.skip_calibration()
					_flash("READY! WALK, JUMP & PUNCH", 1.2)
					return true
				hc.cal_timer += 1.5
				return true
			if cal_btn_rect.has_point(pos):
				hc.start_calibration()
				return true
			for k in btn_centers:
				if pos.distance_to(btn_centers[k]) <= btn_radius + 14.0:
					_btn_tids[tid] = k
					_touch_btns[k] = true
					return true
			if l_rect.grow(8.0).has_point(pos):
				_btn_tids[tid] = "l"
				_touch_btns["l"] = true
				return true
			if pos.x < R * 0.48 and pos.y > H * 0.36:
				_stick_tid = tid
				_update_touch_stick(pos)
				return true
		else:
			if tid == _stick_tid:
				_stick_tid = -1
				_touch_stick = Vector2.ZERO
				return true
			if _btn_tids.has(tid):
				var bk: String = String(_btn_tids[tid])
				_btn_tids.erase(tid)
				_touch_btns[bk] = false
				return true
	elif e is InputEventScreenDrag or (e is InputEventMouseMotion and _stick_tid == 99):
		var tid: int = e.index if e is InputEventScreenDrag else 99
		if tid == _stick_tid:
			_update_touch_stick(pos)
			return true
	return false

func _update_touch_stick(pos: Vector2) -> void:
	_touch_stick = ((pos - stick_center) / stick_radius).limit_length(1.0)

func _flash(txt: String, dur := 0.9) -> void:
	status_flash = txt
	status_t = dur

# ---------- Tick & 3D Physics ----------

func _ground_height_at(x: float, z: float, cur_y: float) -> float:
	var best := 0.0
	for b in blocks:
		var a: AABB = b
		if x + PLAYER_R * 0.6 > a.position.x and x - PLAYER_R * 0.6 < a.end.x and z + PLAYER_R * 0.6 > a.position.z and z - PLAYER_R * 0.6 < a.end.z:
			if a.end.y <= cur_y + 0.35 and a.end.y > best:
				best = a.end.y
	return best

func _resolve_xz(old_p: Vector3, new_p: Vector3) -> Vector3:
	var res := new_p
	for b in blocks:
		var a: AABB = b
		# Only block horizontally if player overlaps box vertically
		if new_p.y + 1.8 > a.position.y + 0.15 and old_p.y < a.end.y - 0.35:
			var ex := a.grow(PLAYER_R)
			if res.x > ex.position.x and res.x < ex.end.x and res.z > ex.position.z and res.z < ex.end.z:
				var dx_l := absf(res.x - ex.position.x)
				var dx_r := absf(ex.end.x - res.x)
				var dz_t := absf(res.z - ex.position.z)
				var dz_b := absf(ex.end.z - res.z)
				var mn := minf(minf(dx_l, dx_r), minf(dz_t, dz_b))
				if mn == dx_l: res.x = ex.position.x
				elif mn == dx_r: res.x = ex.end.x
				elif mn == dz_t: res.z = ex.position.z
				else: res.z = ex.end.z
	return res

func tick(dt: float) -> void:
	if hc == null:
		return
	var R: float = m._right() if m else FW
	var H: float = m._vis_h() if m else FH
	_layout(R, H)

	_gather_sim_input()
	hc.poll(dt)

	shake = maxf(0.0, shake - dt * 3.5)
	if status_t > 0.0:
		status_t = maxf(0.0, status_t - dt)

	if hc.cal_step >= 0:
		_update_camera(dt)
		return

	# Timers
	punch_t = maxf(0.0, punch_t - dt)
	spin_t = maxf(0.0, spin_t - dt)
	dash_t = maxf(0.0, dash_t - dt)

	# Trigger PUNCH (A / index / pinch)
	if hc.just_pressed["a"] and punch_t <= 0.04:
		punch_t = 0.28
		punch_side = -punch_side
		punch_hit_done = false
		_check_punch_hits(2.2, 11.0, "POW!")

	# Trigger SPIN PUNCH (X / ring)
	if hc.just_pressed["x"] and spin_t <= 0.05:
		spin_t = 0.42
		_check_punch_hits(3.2, 14.0, "SPIN!")

	# Trigger DASH (Y / pinky)
	if hc.just_pressed["y"] and dash_t <= 0.05:
		dash_t = 0.28
		_flash("DASH!", 0.45)

	# Movement from Left Thumb Stick / D-Pad
	var mv := Vector2(hc.stick.x, hc.stick.y)
	var spd := DASH_SPEED if dash_t > 0.0 else (MOVE_SPEED * (0.55 if hc.btn["l"] else 1.0))
	var wish := Vector3(mv.x, 0.0, mv.y) * spd
	if wish.length_squared() > 0.05:
		p_vel.x = lerpf(p_vel.x, wish.x, clampf(dt * 14.0, 0.0, 1.0))
		p_vel.z = lerpf(p_vel.z, wish.z, clampf(dt * 14.0, 0.0, 1.0))
		var target_yaw := atan2(wish.x, wish.z)
		p_yaw = lerp_angle(p_yaw, target_yaw, clampf(dt * 12.0, 0.0, 1.0))
		walk_phase += dt * wish.length() * 1.9
	else:
		p_vel.x = lerpf(p_vel.x, 0.0, clampf(dt * 12.0, 0.0, 1.0))
		p_vel.z = lerpf(p_vel.z, 0.0, clampf(dt * 12.0, 0.0, 1.0))

	# JUMP (B / middle finger)
	if hc.just_pressed["b"] and grounded:
		p_vel.y = JUMP_VEL
		grounded = false

	# Integrate gravity & movement
	p_vel.y -= GRAVITY * dt
	var old_p := p_pos
	var next_p := p_pos + p_vel * dt
	next_p = _resolve_xz(old_p, next_p)
	var gh := _ground_height_at(next_p.x, next_p.z, old_p.y)
	if next_p.y <= gh:
		next_p.y = gh
		p_vel.y = 0.0
		grounded = true
	else:
		grounded = false
	p_pos = next_p

	# Animate crude 3D rig
	if player_node:
		player_node.position = p_pos
		var extra_spin := (spin_t / 0.42) * TAU if spin_t > 0.0 else 0.0
		body_piv.rotation.y = p_yaw + extra_spin
		var moving := Vector2(p_vel.x, p_vel.z).length()
		var swing := sin(walk_phase) * clampf(moving / 6.0, 0.0, 1.0) * 0.72
		leg_l.rotation.x = swing if grounded else -0.38
		leg_r.rotation.x = -swing if grounded else 0.25
		arm_l.rotation.x = -swing * 0.8
		arm_r.rotation.x = swing * 0.8

		# Punch arm thrust + yellow fist burst
		if punch_t > 0.0:
			var k := sin((punch_t / 0.28) * PI)
			var p_arm: Node3D = arm_r if punch_side > 0.0 else arm_l
			p_arm.rotation.x = -1.55 * k
			fist_fx.visible = k > 0.35
			fist_fx.position = Vector3(0.45 * punch_side, 1.25, 1.15 * k)
			fist_fx.scale = Vector3.ONE * (0.65 + k * 0.85)
		elif spin_t > 0.0:
			arm_l.rotation.z = -1.45
			arm_r.rotation.z = 1.45
			fist_fx.visible = true
			fist_fx.position = Vector3(0.0, 1.2, 0.9)
			fist_fx.scale = Vector3.ONE * 1.1
		else:
			arm_l.rotation.z = 0.0
			arm_r.rotation.z = 0.0
			fist_fx.visible = false

	# Update punchable crates
	for cr in crates:
		var cv: Vector3 = cr["vel"]
		var cp: Vector3 = cr["pos"]
		if cv.length_squared() > 0.01 or cp.y > float(cr["home"].y) + 0.02:
			cv.y -= GRAVITY * 0.85 * dt
			cp += cv * dt
			var ch := _ground_height_at(cp.x, cp.z, cp.y) + 0.575
			if cp.y < ch:
				cp.y = ch
				cv.y = absf(cv.y) * 0.32 if absf(cv.y) > 1.5 else 0.0
				cv.x *= 0.78
				cv.z *= 0.78
			# Keep inside walls
			cp.x = clampf(cp.x, -23.0, 23.0)
			cp.z = clampf(cp.z, -23.0, 23.0)
			cr["pos"] = cp
			cr["vel"] = cv
		if float(cr["hit_t"]) > 0.0:
			cr["hit_t"] = maxf(0.0, float(cr["hit_t"]) - dt)
		var nd: MeshInstance3D = cr["node"]
		nd.position = cr["pos"]
		var sm := nd.material_override as StandardMaterial3D
		if sm:
			sm.albedo_color = Color("ffe600") if float(cr["hit_t"]) > 0.0 else Color("ffbe0b")

	for i in range(pops.size() - 1, -1, -1):
		var pp: Dictionary = pops[i]
		pp["p"] = (pp["p"] as Vector3) + Vector3(0.0, 2.2, 0.0) * dt
		pp["life"] = float(pp["life"]) - dt
		if float(pp["life"]) <= 0.0:
			pops.remove_at(i)

	_update_camera(dt)

func _check_punch_hits(radius: float, impulse: float, label: String) -> void:
	var fwd := Vector3(sin(p_yaw), 0.0, cos(p_yaw))
	var hit_center := p_pos + Vector3(0.0, 1.0, 0.0) + fwd * 1.15
	var hit_any := false
	for cr in crates:
		var cp: Vector3 = cr["pos"]
		if cp.distance_to(hit_center) <= radius:
			var dir := (cp - p_pos)
			dir.y = 0.0
			dir = dir.normalized() if dir.length_squared() > 0.01 else fwd
			cr["vel"] = dir * impulse + Vector3(0.0, 6.2, 0.0)
			cr["hit_t"] = 0.25
			score += 100
			crates_hit += 1
			hit_any = true
			pops.append({"p": cp + Vector3(0.0, 1.2, 0.0), "txt": label, "col": Color("ffe600"), "life": 0.75})
	if hit_any:
		shake = maxf(shake, 0.28)
		_flash("%s +100" % label, 0.55)

func _update_camera(dt: float) -> void:
	if cam == null:
		return
	var target_cam := p_pos + Vector3(0.0, 4.6, 8.6)
	var look_at_p := p_pos + Vector3(0.0, 1.35, -1.2)
	cam.position = cam.position.lerp(target_cam, clampf(dt * 7.5, 0.0, 1.0))
	if shake > 0.0:
		cam.position += Vector3(randf_range(-1, 1), randf_range(-1, 1), 0.0) * shake * 0.25
	cam.look_at(look_at_p, Vector3.UP)

func qa_info() -> String:
	return "cal_step=%d pos=(%.2f,%.2f,%.2f) ground=%s punch=%.2f score=%d hits=%d" % [
		hc.cal_step if hc else -9,
		p_pos.x, p_pos.y, p_pos.z,
		str(grounded), punch_t, score, crates_hit
	]

# ---------- Drawing ----------

func draw_bg(R: float) -> void:
	if m == null: return
	var H: float = m._vis_h()
	var portrait := H > R * 1.05
	if vp != null and is_instance_valid(vp):
		var want_sz := Vector2i(480, 854) if portrait else Vector2i(VP_W, VP_H)
		if vp.size != want_sz:
			vp.size = want_sz
		if cam != null:
			cam.fov = 66.0 if portrait else 58.0
		m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, H), false)
	else:
		m.draw_rect(Rect2(0, 0, R, H), Color("5ec4ff"))

func draw_field(R: float) -> void:
	if m == null or hc == null: return
	var H: float = m._vis_h()
	var portrait := H > R * 1.05
	_layout(R, H)
	var f: Font = ThemeDB.fallback_font

	# Floating 3D-projected hit popups
	if cam != null and vp != null:
		for pp in pops:
			var wp: Vector3 = pp["p"]
			if cam.is_position_behind(wp): continue
			var sp := cam.unproject_position(wp)
			var sx := sp.x / float(vp.size.x) * R
			var sy := sp.y / float(vp.size.y) * H
			var k := clampf(float(pp["life"]) / 0.75, 0.0, 1.0)
			var pc: Color = pp["col"]
			m.draw_string(f, Vector2(sx - 20, sy), String(pp["txt"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(pc.r, pc.g, pc.b, k))

	# Live mirrored 21-point hand skeletons (lower band in portrait where thumbs sit)
	var skel_rect := Rect2(0, H * 0.42, R, H * 0.56) if portrait else Rect2(0, 0, R, H)
	hc.draw_skeleton(m, skel_rect, 0.44 if hc.cal_step < 0 else 0.90)

func draw_hud(R: float) -> void:
	if m == null or hc == null: return
	var H: float = m._vis_h()
	var portrait := H > R * 1.05
	_layout(R, H)
	var f: Font = ThemeDB.fallback_font

	# Top bar
	m.draw_rect(Rect2(0, 0, R, 42), Color(0.03, 0.05, 0.12, 0.72))
	m.draw_rect(exit_btn_rect, Color(0.18, 0.22, 0.36, 0.88))
	m.draw_rect(exit_btn_rect, Color("8899cc"), false, 1.2)
	m.draw_string(f, exit_btn_rect.position + Vector2(10 if portrait else 14, 16), "MAP", HORIZONTAL_ALIGNMENT_LEFT, -1, 11 if portrait else 12, Color.WHITE)

	m.draw_string(f, Vector2(72 if portrait else 96, 26), "SCORE %d" % score, HORIZONTAL_ALIGNMENT_LEFT, -1, 14 if portrait else 15, Color("ffe600"))
	if not portrait:
		m.draw_string(f, Vector2(R * 0.5 - 88, 26), "3D SANDBOX: WALK / JUMP / PUNCH", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color.WHITE)

	var mode_txt := "CAM %d FPS" % int(hc.cam_fps) if (hc.live_camera and hc.cam_ok) else "SIM/TOUCH"
	if portrait:
		m.draw_string(f, Vector2(R * 0.5 - 26, 56), mode_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("2ecc71") if (hc.live_camera and hc.cam_ok) else Color("ff9f43"))
	else:
		m.draw_string(f, Vector2(R - 238, 25), mode_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("2ecc71") if (hc.live_camera and hc.cam_ok) else Color("ff9f43"))

	m.draw_rect(cal_btn_rect, Color(0.16, 0.12, 0.34, 0.92))
	m.draw_rect(cal_btn_rect, Color("00f5ff"), false, 1.4)
	m.draw_string(f, cal_btn_rect.position + Vector2(10 if portrait else 16, 16), "CALIBRATE", HORIZONTAL_ALIGNMENT_LEFT, -1, 10 if portrait else 11, Color("00f5ff"))

	_draw_virtual_pad(f)

	if hc.cal_step >= 0:
		_draw_calibration_overlay(R, H, f)
	elif status_t > 0.0:
		m.draw_string(f, Vector2(R * 0.5 - 56, 78), status_flash, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("ffe600"))

func _draw_virtual_pad(f: Font) -> void:
	var l_on: bool = bool(hc.btn["l"])
	m.draw_rect(l_rect, Color("00f5ff") if l_on else Color(0.08, 0.12, 0.24, 0.65))
	m.draw_rect(l_rect, Color("00f5ff"), false, 1.6)
	m.draw_string(f, l_rect.position + Vector2(14, 16), "L SLOW", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("060814") if l_on else Color("00f5ff"))

	m.draw_circle(stick_center, stick_radius, Color(0.05, 0.09, 0.20, 0.58))
	m.draw_arc(stick_center, stick_radius, 0.0, TAU, 36, Color(0.0, 0.96, 1.0, 0.68), 2.0)
	m.draw_line(stick_center + Vector2(-stick_radius + 6, 0), stick_center + Vector2(stick_radius - 6, 0), Color(0, 0.96, 1.0, 0.22), 1.5)
	m.draw_line(stick_center + Vector2(0, -stick_radius + 6), stick_center + Vector2(0, stick_radius - 6), Color(0, 0.96, 1.0, 0.22), 1.5)
	var puck := stick_center + hc.stick * (stick_radius - 14.0)
	m.draw_circle(puck, 14.0, Color(0.0, 0.96, 1.0, 0.85 if hc.stick.length() > 0.15 else 0.48))
	m.draw_arc(puck, 14.0, 0.0, TAU, 24, Color.WHITE, 1.6)

	var hints := {"a": "PUNCH", "b": "JUMP", "x": "SPIN", "y": "DASH"}
	var r_pad_c: Vector2 = (btn_centers["a"] + btn_centers["b"] + btn_centers["x"] + btn_centers["y"]) * 0.25
	# Right thumb stick guide ring behind A/B/X/Y
	m.draw_circle(r_pad_c, 22.0, Color(0.12, 0.06, 0.16, 0.45))
	m.draw_arc(r_pad_c, 22.0, 0.0, TAU, 28, Color(1.0, 0.27, 0.80, 0.55), 1.6)
	var r_puck := r_pad_c + hc.r_stick * 20.0
	m.draw_circle(r_puck, 8.5, Color(1.0, 0.90, 0.0, 0.90 if hc.r_stick.length() > 0.2 else 0.55))
	m.draw_arc(r_puck, 8.5, 0.0, TAU, 18, Color.WHITE, 1.4)

	for k in btn_centers:
		var c: Vector2 = btn_centers[k]
		var on: bool = bool(hc.btn[k])
		var col: Color = BTN_COLS[k]
		var rad := btn_radius + (3.2 if on else 0.0)
		m.draw_circle(c, rad, Color(col.r, col.g, col.b, 0.92 if on else 0.34))
		m.draw_arc(c, rad, 0.0, TAU, 24, Color.WHITE if on else col, 2.4 if on else 1.8)
		m.draw_string(f, c + Vector2(-5.5, 5.0), k.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color("060814") if on else Color.WHITE)
		m.draw_string(f, c + Vector2(-13.5, rad + 10.5), hints[k], HORIZONTAL_ALIGNMENT_LEFT, -1, 8, Color.WHITE)

func _draw_calibration_overlay(R: float, _H: float, f: Font) -> void:
	var cw := minf(R - 20.0, 432.0)
	var card := Rect2(R * 0.5 - cw * 0.5, 62.0 if (_H > R * 1.05) else 50.0, cw, 96.0)
	m.draw_rect(card, Color(0.04, 0.06, 0.15, 0.88))
	m.draw_rect(card, Color("00f5ff"), false, 1.8)

	var titles := [
		"STEP 1/3: HOLD BOTH THUMBS NEUTRAL",
		"STEP 2/3: MOVE LEFT THUMB (WALK)",
		"STEP 3/3: MOVE RIGHT THUMB (A/B/X/Y)",
	]
	var subs := [
		"Rest both thumbs relaxed in front of camera",
		"Sweep left thumb to set walk stick range",
		"Down=Punch  Right=Jump  Left=Spin  Up=Dash",
	]
	var dur := 1.4 if hc.cal_step == 0 else 2.8
	var pct := clampf(hc.cal_timer / dur, 0.0, 1.0)
	var idx := clampi(hc.cal_step, 0, 2)

	m.draw_string(f, card.position + Vector2(14, 19), "DUAL-THUMB CALIBRATION", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("00f5ff"))
	m.draw_string(f, card.position + Vector2(14, 38), titles[idx], HORIZONTAL_ALIGNMENT_LEFT, -1, 12 if cw < 390.0 else 14, Color.WHITE)
	m.draw_string(f, card.position + Vector2(14, 54), subs[idx], HORIZONTAL_ALIGNMENT_LEFT, -1, 9 if cw < 390.0 else 10, Color("cbd5e1"))

	var bar_w := maxf(120.0, cw - 134.0)
	var bar := Rect2(card.position + Vector2(14, 66), Vector2(bar_w, 14))
	m.draw_rect(bar, Color(0.12, 0.16, 0.30))
	m.draw_rect(Rect2(bar.position, Vector2(bar.size.x * pct, bar.size.y)), Color("2ecc71"))
	m.draw_rect(bar, Color.WHITE, false, 1.0)

	skip_btn_rect = Rect2(card.end.x - 108.0, card.position.y + 60.0, 96.0, 26.0)
	m.draw_rect(skip_btn_rect, Color(0.20, 0.24, 0.38))
	m.draw_rect(skip_btn_rect, Color("ffd32a"), false, 1.4)
	m.draw_string(f, skip_btn_rect.position + Vector2(14, 17), "SKIP / PLAY", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("ffd32a"))
