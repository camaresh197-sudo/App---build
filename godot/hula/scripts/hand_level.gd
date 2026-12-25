extends Node
# HandLevel: Full-finger front-camera controller level ("FINGER ARCADE").
# Uses HandCtrl (MediaPipe Hands 21-point x 2 hands on Android via native plugin,
# or keyboard/touch simulation with animated 21-point skeletons on desktop/headless).
# Pure crisp 2D CanvasItem rendering — zero extra SubViewports, runs at 60+ FPS alongside camera ML.

const HandCtrl = preload("res://scripts/hand_ctrl.gd")

const ROUND_LEN := 60.0
const FW := 772.0
const FH := 360.0

const BTN_COLS := {
	"a": Color("2ecc71"), # green / index
	"b": Color("ff4d79"), # pink-red / middle
	"x": Color("38b6ff"), # blue / ring
	"y": Color("ffd32a"), # yellow / pinky
}

var m
var first_person := false
var hc: HandCtrl = null

# Gameplay state
var elapsed := 0.0
var score := 0
var combo := 0
var max_combo := 0
var hits_taken := 0
var ship := Vector2(386.0, 185.0)
var ship_vel := Vector2.ZERO
var shield_t := 0.0
var emp_t := 0.0
var turbo_t := 0.0
var fire_cd := 0.0
var shake := 0.0
var done := false
var spawn_t := 0.4
var bg_scroll := 0.0
var status_flash := ""
var status_t := 0.0

var bolts: Array = []    # {p, v, col, life}
var targets: Array = []  # {p, v, btn, r, hp, max_hp, rot, pulse}
var bursts: Array = []   # {p, r, max_r, col, life, max_life, ring}
var pops: Array = []     # {p, txt, col, life}

# Virtual controller geometry (updated each draw from R, H)
var stick_center := Vector2(92.0, 268.0)
var stick_radius := 44.0
var l_rect := Rect2(38.0, 198.0, 62.0, 24.0)
var btn_centers := {}
var btn_radius := 21.0
var cal_btn_rect := Rect2(648.0, 10.0, 110.0, 24.0)
var skip_btn_rect := Rect2(326.0, 248.0, 120.0, 30.0)
var exit_btn_rect := Rect2(14.0, 10.0, 66.0, 24.0)

# Active touch tracking for fallback virtual gamepad
var _stick_tid := -1
var _btn_tids := {} # touch_id -> "a"|"b"|"x"|"y"|"l"
var _touch_stick := Vector2.ZERO
var _touch_btns := {"a": false, "b": false, "x": false, "y": false, "l": false, "r": false}

func _ready() -> void:
	hc = HandCtrl.new()
	hc.start()
	_layout(FW, FH)
	# First time: guide the user through the 3-step finger calibration
	if not hc.calibrated:
		hc.start_calibration()
	# Disable any mounted 3D hero subviewport while this pure 2D camera level runs
	if m and m.hero3d and is_instance_valid(m.hero3d):
		if m.hero3d.vp:
			m.hero3d.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if m.hero3d.pvp:
			m.hero3d.pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED

func _exit_tree() -> void:
	on_finish()

func on_finish() -> void:
	if hc != null:
		hc.stop()
	_stick_tid = -1
	_btn_tids.clear()

func hud_hidden() -> bool:
	return true

func set_viewports_frozen(_on: bool) -> void:
	pass

func tap(_pos: Vector2) -> bool:
	return false

func look_by(_rel: Vector2) -> void:
	pass

func _layout(R: float, H: float) -> void:
	stick_center = Vector2(92.0, H - 86.0)
	stick_radius = 44.0
	l_rect = Rect2(44.0, H - 166.0, 68.0, 24.0)
	var rc := Vector2(R - 96.0, H - 88.0)
	var off := 36.0
	btn_centers = {
		"a": rc + Vector2(0.0, off),     # bottom (index/pinch)
		"b": rc + Vector2(off, 0.0),     # right (middle)
		"x": rc + Vector2(-off, 0.0),    # left (ring)
		"y": rc + Vector2(0.0, -off),    # top (pinky)
	}
	cal_btn_rect = Rect2(R - 122.0, 10.0, 108.0, 24.0)
	skip_btn_rect = Rect2(R * 0.5 + 94.0, 108.0, 104.0, 26.0)
	exit_btn_rect = Rect2(14.0, 10.0, 66.0, 24.0)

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
		"a": _touch_btns["a"] or Input.is_key_pressed(KEY_J) or Input.is_key_pressed(KEY_Z) or Input.is_key_pressed(KEY_SPACE),
		"b": _touch_btns["b"] or Input.is_key_pressed(KEY_K) or Input.is_key_pressed(KEY_X),
		"x": _touch_btns["x"] or Input.is_key_pressed(KEY_U) or Input.is_key_pressed(KEY_C),
		"y": _touch_btns["y"] or Input.is_key_pressed(KEY_I) or Input.is_key_pressed(KEY_V),
		"l": _touch_btns["l"] or Input.is_key_pressed(KEY_Q) or Input.is_key_pressed(KEY_SHIFT),
		"r": _touch_btns["r"],
	}
	hc.set_sim_input(sv, bs)

func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	var R: float = m._right() if m else FW
	var H: float = m._vis_h() if m else FH
	_layout(R, H)

	# Handle calibration buttons first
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
					_flash("CALIBRATION READY", 1.2)
					return true
				# Tapping anywhere during calibration advances timer smoothly
				hc.cal_timer += 1.5
				return true
			if cal_btn_rect.has_point(pos):
				hc.start_calibration()
				return true

			# Check right-hand virtual A/B/X/Y buttons
			for k in btn_centers:
				var c: Vector2 = btn_centers[k]
				if pos.distance_to(c) <= btn_radius + 14.0:
					_btn_tids[tid] = k
					_touch_btns[k] = true
					return true
			# Check L trigger
			if l_rect.grow(8.0).has_point(pos):
				_btn_tids[tid] = "l"
				_touch_btns["l"] = true
				return true
			# Check left-hand analog stick zone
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
	var d := pos - stick_center
	_touch_stick = (d / stick_radius).limit_length(1.0)

func _flash(txt: String, dur := 0.9) -> void:
	status_flash = txt
	status_t = dur

func tick(dt: float) -> void:
	if done or hc == null:
		return
	var R: float = m._right() if m else FW
	var H: float = m._vis_h() if m else FH
	_layout(R, H)

	_gather_sim_input()
	hc.poll(dt)

	var slow := 0.45 if hc.btn["l"] else 1.0
	var gdt := dt * slow
	bg_scroll += gdt * (120.0 if turbo_t > 0.0 else 58.0)
	shake = maxf(0.0, shake - dt * 3.5)
	if status_t > 0.0:
		status_t = maxf(0.0, status_t - dt)

	# Pause arena combat during guided 3-step calibration
	if hc.cal_step >= 0:
		return

	elapsed += dt
	if elapsed >= ROUND_LEN:
		_finish_round()
		return

	# Timers
	fire_cd = maxf(0.0, fire_cd - dt)
	shield_t = maxf(0.0, shield_t - dt)
	emp_t = maxf(0.0, emp_t - dt)
	turbo_t = maxf(0.0, turbo_t - dt)

	# Steer ship with Left Thumb Stick / D-Pad
	var spd := 370.0 if turbo_t > 0.0 else 255.0
	ship_vel = ship_vel.lerp(hc.stick * spd, clampf(dt * 12.0, 0.0, 1.0))
	ship += ship_vel * gdt
	ship.x = clampf(ship.x, 42.0, R - 42.0)
	ship.y = clampf(ship.y, 64.0, H - 52.0)

	# Action A (Index / Pinch): Neon Laser Bolt
	if (hc.just_pressed["a"] or (hc.btn["a"] and fire_cd <= 0.0)):
		fire_cd = 0.14
		var aim := Vector2(0.0, -1.0)
		var b_spd := 620.0
		bolts.append({"p": ship + Vector2(0.0, -16.0), "v": aim * b_spd, "col": BTN_COLS["a"], "life": 0.9})
		bolts.append({"p": ship + Vector2(-9.0, -8.0), "v": Vector2(-0.08, -1.0).normalized() * b_spd, "col": BTN_COLS["a"], "life": 0.75})
		bolts.append({"p": ship + Vector2(9.0, -8.0), "v": Vector2(0.08, -1.0).normalized() * b_spd, "col": BTN_COLS["a"], "life": 0.75})
		if m and m.snd: m.snd.play_sfx("shoot") if m.snd.has_method("play_sfx") else null

	# Action B (Middle Finger): Shield Pulse
	if hc.just_pressed["b"] and shield_t <= 0.05:
		shield_t = 0.65
		bursts.append({"p": ship, "r": 18.0, "max_r": 96.0, "col": BTN_COLS["b"], "life": 0.45, "max_life": 0.45, "ring": true})
		_aoe_hit(ship, 96.0, "b")

	# Action X (Ring Finger): EMP Shockwave
	if hc.just_pressed["x"] and emp_t <= 0.1:
		emp_t = 1.05
		shake = maxf(shake, 0.25)
		bursts.append({"p": ship, "r": 24.0, "max_r": 185.0, "col": BTN_COLS["x"], "life": 0.55, "max_life": 0.55, "ring": true})
		_aoe_hit(ship, 185.0, "x")

	# Action Y (Pinky Finger): Turbo Burst
	if hc.just_pressed["y"] and turbo_t <= 0.1:
		turbo_t = 0.9
		shake = maxf(shake, 0.18)
		bursts.append({"p": ship, "r": 14.0, "max_r": 115.0, "col": BTN_COLS["y"], "life": 0.4, "max_life": 0.4, "ring": true})
		_aoe_hit(ship, 115.0, "y")

	# Spawn incoming button-coded targets
	spawn_t -= gdt
	if spawn_t <= 0.0:
		var prog := clampf(elapsed / ROUND_LEN, 0.0, 1.0)
		spawn_t = lerpf(1.05, 0.44, prog)
		var keys := ["a", "b", "x", "y"]
		var bk: String = keys[randi() % keys.size()]
		var tx := randf_range(76.0, R - 76.0)
		var ty := -22.0
		var vy := randf_range(68.0, 118.0) + prog * 45.0
		var vx := randf_range(-24.0, 24.0)
		targets.append({
			"p": Vector2(tx, ty), "v": Vector2(vx, vy),
			"btn": bk, "r": 19.0, "rot": randf() * TAU, "pulse": randf() * TAU
		})

	# Update bolts
	for i in range(bolts.size() - 1, -1, -1):
		var b: Dictionary = bolts[i]
		b["p"] = (b["p"] as Vector2) + (b["v"] as Vector2) * gdt
		b["life"] = float(b["life"]) - gdt
		var hit := false
		for j in range(targets.size() - 1, -1, -1):
			var tg: Dictionary = targets[j]
			if (b["p"] as Vector2).distance_to(tg["p"] as Vector2) <= float(tg["r"]) + 8.0:
				_score_target(j, "a")
				hit = true
				break
		if hit or float(b["life"]) <= 0.0 or (b["p"] as Vector2).y < -30.0:
			bolts.remove_at(i)

	# Update targets
	for i in range(targets.size() - 1, -1, -1):
		var tg: Dictionary = targets[i]
		tg["p"] = (tg["p"] as Vector2) + (tg["v"] as Vector2) * gdt
		tg["rot"] = float(tg["rot"]) + gdt * 1.8
		tg["pulse"] = float(tg["pulse"]) + gdt * 5.0
		var tp: Vector2 = tg["p"]
		if tp.distance_to(ship) < float(tg["r"]) + 14.0:
			if turbo_t > 0.0 or shield_t > 0.0:
				_score_target(i, "y" if turbo_t > 0.0 else "b")
			else:
				targets.remove_at(i)
				combo = 0
				hits_taken += 1
				shake = maxf(shake, 0.4)
				pops.append({"p": ship + Vector2(0, -18), "txt": "HIT!", "col": Color("ff4757"), "life": 0.7})
			continue
		if tp.y > H + 34.0 or tp.x < -30.0 or tp.x > R + 30.0:
			targets.remove_at(i)
			combo = 0

	# Update bursts & popups
	for i in range(bursts.size() - 1, -1, -1):
		var br: Dictionary = bursts[i]
		br["life"] = float(br["life"]) - dt
		var k := 1.0 - clampf(float(br["life"]) / float(br["max_life"]), 0.0, 1.0)
		br["r"] = lerpf(16.0, float(br["max_r"]), k)
		if float(br["life"]) <= 0.0:
			bursts.remove_at(i)

	for i in range(pops.size() - 1, -1, -1):
		var pp: Dictionary = pops[i]
		pp["p"] = (pp["p"] as Vector2) + Vector2(0.0, -34.0) * dt
		pp["life"] = float(pp["life"]) - dt
		if float(pp["life"]) <= 0.0:
			pops.remove_at(i)

func _aoe_hit(center: Vector2, rad: float, pressed_btn: String) -> void:
	for j in range(targets.size() - 1, -1, -1):
		var tg: Dictionary = targets[j]
		if center.distance_to(tg["p"] as Vector2) <= rad + float(tg["r"]):
			_score_target(j, pressed_btn)

func _score_target(idx: int, pressed_btn: String) -> void:
	var tg: Dictionary = targets[idx]
	targets.remove_at(idx)
	var match_bonus := (String(tg["btn"]) == pressed_btn)
	combo += 1
	max_combo = maxi(max_combo, combo)
	var pts := (150 if match_bonus else 75) + mini(combo, 12) * 15
	score += pts
	var col: Color = BTN_COLS.get(String(tg["btn"]), Color.WHITE)
	bursts.append({"p": tg["p"], "r": 8.0, "max_r": 46.0 if match_bonus else 32.0, "col": col, "life": 0.34, "max_life": 0.34, "ring": true})
	var label := ("MATCH +%d" % pts) if match_bonus else ("+%d" % pts)
	pops.append({"p": tg["p"], "txt": label, "col": Color("ffe600") if match_bonus else col, "life": 0.65})

func _finish_round() -> void:
	done = true
	on_finish()
	if m:
		m.score = score
		m.won = true
		m.run_stars = 3 if score >= 2400 else (2 if score >= 1100 else 1)
		m.state = m.S.OVER
		m._save_run()

func qa_info() -> String:
	return "cal_step=%d cal=%s live=%s score=%d combo=%d targets=%d elapsed=%.1f" % [
		hc.cal_step if hc else -9,
		str(hc.calibrated if hc else false),
		str(hc.live_camera if hc else false),
		score, combo, targets.size(), elapsed
	]

# ---------- Drawing ----------

func draw_bg(R: float) -> void:
	if m == null: return
	var H: float = m._vis_h()
	# Deep cyber-arcade gradient backdrop
	m.draw_rect(Rect2(0, 0, R, H), Color("07091a"))
	m.draw_rect(Rect2(0, 0, R, H * 0.45), Color(0.08, 0.04, 0.22, 0.55))
	# Perspective neon grid lines
	var grid_col := Color(0.0, 0.85, 1.0, 0.10)
	var step := 48.0
	var off := fmod(bg_scroll, step)
	var y := off
	while y < H:
		m.draw_line(Vector2(0, y), Vector2(R, y), grid_col, 1.0)
		y += step
	var x := 0.0
	while x < R:
		m.draw_line(Vector2(x, 0), Vector2(x, H), Color(1.0, 0.25, 0.80, 0.07), 1.0)
		x += 64.0

func draw_field(R: float) -> void:
	if m == null or hc == null: return
	var H: float = m._vis_h()
	_layout(R, H)
	var f: Font = ThemeDB.fallback_font

	# Live mirrored 21-point hand skeletons in the background playfield
	hc.draw_skeleton(m, Rect2(0, 0, R, H), 0.48 if hc.cal_step < 0 else 0.90)

	# Bursts / shockwaves
	for br in bursts:
		var k := clampf(float(br["life"]) / float(br["max_life"]), 0.0, 1.0)
		var col: Color = br["col"]
		m.draw_arc(br["p"], float(br["r"]), 0.0, TAU, 36, Color(col.r, col.g, col.b, k * 0.85), 3.0 + k * 2.5)

	# Bolts
	for b in bolts:
		var p: Vector2 = b["p"]
		var col: Color = b["col"]
		m.draw_line(p, p + Vector2(0, 14), Color(col.r, col.g, col.b, 0.95), 4.0)
		m.draw_circle(p, 3.6, Color.WHITE)

	# Incoming targets coded to A/B/X/Y
	for tg in targets:
		var tp: Vector2 = tg["p"]
		var bk: String = String(tg["btn"])
		var col: Color = BTN_COLS.get(bk, Color.WHITE)
		var rad: float = float(tg["r"]) + sin(float(tg["pulse"])) * 1.8
		m.draw_circle(tp, rad + 3.0, Color(col.r, col.g, col.b, 0.22))
		m.draw_circle(tp, rad, Color(0.06, 0.08, 0.18, 0.92))
		m.draw_arc(tp, rad, 0.0, TAU, 24, col, 2.8)
		m.draw_string(f, tp + Vector2(-6.5, 6.0), bk.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 16, col)

	# Player neon ship / cursor
	var s_col := Color("ffe600") if turbo_t > 0.0 else (Color("ff4d79") if shield_t > 0.0 else Color("00f5ff"))
	if shield_t > 0.0:
		m.draw_arc(ship, 26.0, 0.0, TAU, 28, Color(1.0, 0.30, 0.50, 0.72), 3.0)
	var tri := PackedVector2Array([
		ship + Vector2(0, -18),
		ship + Vector2(15, 13),
		ship + Vector2(0, 6),
		ship + Vector2(-15, 13),
	])
	m.draw_colored_polygon(tri, Color(s_col.r, s_col.g, s_col.b, 0.88))
	m.draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[3], tri[0]]), Color.WHITE, 2.0)

	# Floating score pops
	for pp in pops:
		var k := clampf(float(pp["life"]) / 0.65, 0.0, 1.0)
		var pc: Color = pp["col"]
		m.draw_string(f, pp["p"] + Vector2(-24, 0), String(pp["txt"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color(pc.r, pc.g, pc.b, k))

func draw_hud(R: float) -> void:
	if m == null or hc == null: return
	var H: float = m._vis_h()
	_layout(R, H)
	var f: Font = ThemeDB.fallback_font

	# Top bar
	m.draw_rect(Rect2(0, 0, R, 42), Color(0.03, 0.04, 0.10, 0.72))
	# Exit button
	m.draw_rect(exit_btn_rect, Color(0.18, 0.22, 0.36, 0.88))
	m.draw_rect(exit_btn_rect, Color("8899cc"), false, 1.2)
	m.draw_string(f, exit_btn_rect.position + Vector2(14, 16), "MAP", HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color.WHITE)

	# Score / timer / combo
	var rem := maxf(0.0, ROUND_LEN - elapsed)
	m.draw_string(f, Vector2(96, 26), "SCORE %d" % score, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("ffe600"))
	m.draw_string(f, Vector2(R * 0.5 - 32, 26), "%02d:%02d" % [int(rem) / 60, int(rem) % 60], HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color.WHITE)
	if combo > 1:
		m.draw_string(f, Vector2(R * 0.5 + 48, 26), "%dx" % combo, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color("00f5ff"))

	# Mode badge (live camera vs sim)
	var mode_txt := "CAM LIVE %d FPS" % int(hc.cam_fps) if (hc.live_camera and hc.cam_ok) else "SIM / TOUCH"
	m.draw_string(f, Vector2(R - 238, 25), mode_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("2ecc71") if (hc.live_camera and hc.cam_ok) else Color("ff9f43"))

	# Recalibrate button
	m.draw_rect(cal_btn_rect, Color(0.16, 0.12, 0.34, 0.92))
	m.draw_rect(cal_btn_rect, Color("00f5ff"), false, 1.4)
	m.draw_string(f, cal_btn_rect.position + Vector2(16, 16), "CALIBRATE", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color("00f5ff"))

	# Virtual Controller Overlay (always visible so player sees finger presses live)
	_draw_virtual_pad(f)

	# Guided 3-step calibration overlay
	if hc.cal_step >= 0:
		_draw_calibration_overlay(R, H, f)
	elif status_t > 0.0:
		m.draw_string(f, Vector2(R * 0.5 - 70, H * 0.5 - 12), status_flash, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("ffe600"))

func _draw_virtual_pad(f: Font) -> void:
	# Left L trigger pill
	var l_on: bool = bool(hc.btn["l"])
	m.draw_rect(l_rect, Color("00f5ff") if l_on else Color(0.08, 0.12, 0.24, 0.65))
	m.draw_rect(l_rect, Color("00f5ff"), false, 1.6)
	m.draw_string(f, l_rect.position + Vector2(14, 16), "L SLOW", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("060814") if l_on else Color("00f5ff"))

	# Left Analog Stick / D-Pad ring
	m.draw_circle(stick_center, stick_radius, Color(0.05, 0.09, 0.20, 0.58))
	m.draw_arc(stick_center, stick_radius, 0.0, TAU, 36, Color(0.0, 0.96, 1.0, 0.68), 2.0)
	# D-pad cross ticks
	m.draw_line(stick_center + Vector2(-stick_radius + 6, 0), stick_center + Vector2(stick_radius - 6, 0), Color(0, 0.96, 1.0, 0.22), 1.5)
	m.draw_line(stick_center + Vector2(0, -stick_radius + 6), stick_center + Vector2(0, stick_radius - 6), Color(0, 0.96, 1.0, 0.22), 1.5)
	var puck := stick_center + hc.stick * (stick_radius - 14.0)
	m.draw_circle(puck, 15.0, Color(0.0, 0.96, 1.0, 0.85 if hc.stick.length() > 0.15 else 0.48))
	m.draw_arc(puck, 15.0, 0.0, TAU, 24, Color.WHITE, 1.6)

	# Right Face Buttons A / B / X / Y
	var hints := {"a": "IDX", "b": "MID", "x": "RNG", "y": "PNK"}
	for k in btn_centers:
		var c: Vector2 = btn_centers[k]
		var on: bool = bool(hc.btn[k])
		var col: Color = BTN_COLS[k]
		var rad := btn_radius + (3.5 if on else 0.0)
		m.draw_circle(c, rad, Color(col.r, col.g, col.b, 0.92 if on else 0.28))
		m.draw_arc(c, rad, 0.0, TAU, 24, Color.WHITE if on else col, 2.4 if on else 1.8)
		m.draw_string(f, c + Vector2(-5.5, 5.0), k.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("060814") if on else Color.WHITE)
		m.draw_string(f, c + Vector2(-9.5, rad + 11.0), hints[k], HORIZONTAL_ALIGNMENT_LEFT, -1, 8, Color(col.r, col.g, col.b, 0.85))

func _draw_calibration_overlay(R: float, _H: float, f: Font) -> void:
	var card := Rect2(R * 0.5 - 216.0, 50.0, 432.0, 96.0)
	m.draw_rect(card, Color(0.04, 0.06, 0.15, 0.88))
	m.draw_rect(card, Color("00f5ff"), false, 1.8)

	var titles := [
		"STEP 1/3: HOLD BOTH HANDS NEUTRAL",
		"STEP 2/3: CURL RIGHT FINGERS (A/B/X/Y)",
		"STEP 3/3: MOVE LEFT THUMB AROUND",
	]
	var subs := [
		"Keep palms open facing the front camera",
		"Index=A   Middle=B   Ring=X   Pinky=Y",
		"Sweep your left thumb to set the D-Pad stick",
	]
	var dur := 1.4 if hc.cal_step == 0 else (3.2 if hc.cal_step == 1 else 2.8)
	var pct := clampf(hc.cal_timer / dur, 0.0, 1.0)
	var idx := clampi(hc.cal_step, 0, 2)

	m.draw_string(f, card.position + Vector2(16, 20), "FINGER CONTROLLER CALIBRATION", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("00f5ff"))
	m.draw_string(f, card.position + Vector2(16, 40), titles[idx], HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color.WHITE)
	m.draw_string(f, card.position + Vector2(16, 56), subs[idx], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("cbd5e1"))

	# Progress bar
	var bar := Rect2(card.position + Vector2(16, 66), Vector2(284, 14))
	m.draw_rect(bar, Color(0.12, 0.16, 0.30))
	m.draw_rect(Rect2(bar.position, Vector2(bar.size.x * pct, bar.size.y)), Color("2ecc71"))
	m.draw_rect(bar, Color.WHITE, false, 1.0)

	# Skip button
	m.draw_rect(skip_btn_rect, Color(0.20, 0.24, 0.38))
	m.draw_rect(skip_btn_rect, Color("ffd32a"), false, 1.4)
	m.draw_string(f, skip_btn_rect.position + Vector2(16, 17), "SKIP / PLAY", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color("ffd32a"))
