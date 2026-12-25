extends RefCounted
# HandCtrl: Godot 4.6 bridge + 3-step calibration + scale-invariant finger-press engine.
# Uses the native Android "HandCtrl" MediaPipe Hands plugin when present (21 points x 2 hands);
# falls back cleanly to keyboard/touch simulation with animated 21-point hand skeletons on
# desktop/headless/older APKs so calibration and gameplay always work.

const CAL_PATH := "user://hand_ctrl_cal.json"

# Standard MediaPipe 21-landmark bone connections
const BONES := [
	[0, 1], [1, 2], [2, 3], [3, 4],       # thumb
	[0, 5], [5, 6], [6, 7], [7, 8],       # index
	[0, 9], [9, 10], [10, 11], [11, 12],  # middle
	[0, 13], [13, 14], [14, 15], [15, 16],# ring
	[0, 17], [17, 18], [18, 19], [19, 20],# pinky
	[5, 9], [9, 13], [13, 17],            # palm ridge
]

# Tip / MCP landmark indices for each finger
const TIPS := {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}
const PIPS := {"thumb": 3, "index": 6, "middle": 10, "ring": 14, "pinky": 18}
const MCPS := {"thumb": 2, "index": 5, "middle": 9, "ring": 13, "pinky": 17}

var plugin = null
var live_camera := false
var cam_ok := false
var cam_err := ""
var cam_fps := 0.0

# Raw latest 21-point hands: { "Left": Array[Vector3], "Right": Array[Vector3] }
var hands := {"Left": [], "Right": []}

# Current finger curl values (0.0 = straight/open, 1.0 = pressed/curled)
var curl_l := {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
var curl_r := {"thumb": 0.0, "index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
var pinch_r := 0.0

# Left analog stick (-1..1) from left thumb relative to neutral anchor
var stick := Vector2.ZERO
# Right thumb pad vector (-1..1) from right thumb relative to neutral anchor (drives A/B/X/Y)
var r_stick := Vector2.ZERO

# Virtual controller button states + rising-edge pulses
var btn := {
	"a": false, "b": false, "x": false, "y": false,
	"l": false, "r": false,
	"d_left": false, "d_right": false, "d_up": false, "d_down": false,
}
var just_pressed := {
	"a": false, "b": false, "x": false, "y": false,
	"l": false, "r": false,
	"d_left": false, "d_right": false, "d_up": false, "d_down": false,
}

# Calibration data (persisted in user://hand_ctrl_cal.json)
var calibrated := false
var cal := {
	"base_r": {"thumb": 0.15, "index": 0.15, "middle": 0.15, "ring": 0.15, "pinky": 0.15},
	"base_l": {"thumb": 0.15, "index": 0.15, "middle": 0.15, "ring": 0.15, "pinky": 0.15},
	"press_thr": {"a": 0.34, "b": 0.36, "x": 0.36, "y": 0.36, "l": 0.36, "r": 0.36},
	"l_thumb_origin": [0.0, 0.0],
	"r_thumb_origin": [0.0, 0.0],
	"stick_range": 0.38,
	"r_stick_range": 0.34,
	"stick_dead": 0.18,
}

# Guided calibration state
var cal_step := -1          # -1=done/idle, 0=hold both thumbs neutral, 1=sweep left thumb, 2=sweep right thumb
var cal_timer := 0.0
var _sim_t := 0.0
var _sim_hold := {"a": false, "b": false, "x": false, "y": false, "l": false, "r": false}
var _sim_stick := Vector2.ZERO
var _sim_r_stick := Vector2.ZERO
var _peak_r := {"index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
var _peak_stick := 0.0
var _peak_r_stick := 0.0
var _prev_btn := {}

func _init() -> void:
	if Engine.has_singleton("HandCtrl"):
		plugin = Engine.get_singleton("HandCtrl")
		live_camera = true
	load_calibration()

func start() -> bool:
	if live_camera and plugin != null:
		return bool(plugin.call("start"))
	cam_ok = false
	cam_err = "sim"
	return true

func stop() -> void:
	if live_camera and plugin != null:
		plugin.call("stop")

func start_calibration() -> void:
	cal_step = 0
	cal_timer = 0.0
	_peak_r = {"index": 0.0, "middle": 0.0, "ring": 0.0, "pinky": 0.0}
	_peak_stick = 0.0
	_peak_r_stick = 0.0

func skip_calibration() -> void:
	cal_step = -1
	calibrated = true
	save_calibration()

func set_sim_input(svec: Vector2, btns: Dictionary) -> void:
	_sim_stick = svec.limit_length(1.0)
	for k in _sim_hold:
		_sim_hold[k] = bool(btns.get(k, false))

func poll(dt: float) -> void:
	_sim_t += dt
	for k in btn:
		_prev_btn[k] = btn[k]
		just_pressed[k] = false

	if live_camera and plugin != null:
		var raw_s := String(plugin.call("get_json"))
		var parsed = JSON.parse_string(raw_s)
		if parsed is Dictionary:
			var d: Dictionary = parsed
			cam_ok = bool(d.get("ok", false))
			cam_err = String(d.get("err", ""))
			cam_fps = float(d.get("fps", 0.0))
			hands["Left"] = []
			hands["Right"] = []
			var hs: Array = d.get("hands", [])
			for h in hs:
				if not (h is Dictionary): continue
				var side := String(h.get("side", "Right"))
				var lms: Array = h.get("lm", [])
				var arr: Array = []
				for p in lms:
					if p is Array and p.size() >= 3:
						arr.append(Vector3(float(p[0]), float(p[1]), float(p[2])))
				if arr.size() == 21:
					hands[side] = arr
		_compute_features_from_landmarks()
	else:
		_build_simulated_hands()
		_compute_features_from_sim()

	if cal_step >= 0:
		_tick_calibration(dt)

	_apply_buttons_with_hysteresis()
	for k in btn:
		just_pressed[k] = bool(btn[k]) and not bool(_prev_btn.get(k, false))

func _compute_features_from_landmarks() -> void:
	var hl: Array = hands["Left"]
	var hr: Array = hands["Right"]
	if hr.size() == 21:
		var sc_r := maxf(0.04, (hr[0] as Vector3).distance_to(hr[9] as Vector3))
		for fn in TIPS:
			curl_r[fn] = _finger_curl(hr, String(fn), sc_r)
		pinch_r = clampf(1.0 - (hr[4] as Vector3).distance_to(hr[8] as Vector3) / (sc_r * 0.95), 0.0, 1.0)
		var r_orig_arr: Array = cal.get("r_thumb_origin", [0.0, 0.0])
		var r_orig := Vector2(float(r_orig_arr[0]), float(r_orig_arr[1]))
		var r_rel := _thumb_rel(hr, sc_r)
		var r_delta := r_rel - r_orig
		var r_rng := maxf(0.16, float(cal.get("r_stick_range", 0.34)))
		var dead := float(cal.get("stick_dead", 0.18))
		var rv := r_delta / r_rng
		if rv.length() < dead:
			r_stick = Vector2.ZERO
		else:
			r_stick = rv.normalized() * clampf((rv.length() - dead) / (1.0 - dead), 0.0, 1.0)
	if hl.size() == 21:
		var sc_l := maxf(0.04, (hl[0] as Vector3).distance_to(hl[9] as Vector3))
		for fn in TIPS:
			curl_l[fn] = _finger_curl(hl, String(fn), sc_l)
		var orig_arr: Array = cal["l_thumb_origin"]
		var orig := Vector2(float(orig_arr[0]), float(orig_arr[1]))
		var rel := _thumb_rel(hl, sc_l)
		var delta := rel - orig
		var rng_k := maxf(0.18, float(cal.get("stick_range", 0.38)))
		var dead := float(cal.get("stick_dead", 0.18))
		var v := delta / rng_k
		if v.length() < dead:
			stick = Vector2.ZERO
		else:
			stick = v.normalized() * clampf((v.length() - dead) / (1.0 - dead), 0.0, 1.0)

func _finger_curl(lm: Array, fn: String, sc: float) -> float:
	var tip: Vector3 = lm[int(TIPS[fn])]
	var mcp: Vector3 = lm[int(MCPS[fn])]
	if fn == "thumb":
		# Thumb curl = thumb tip pulled toward pinky MCP (17)
		var ref: Vector3 = lm[17]
		var d_ref := tip.distance_to(ref) / sc
		return clampf(1.0 - (d_ref - 0.35) / 0.85, 0.0, 1.0)
	var d_tip := tip.distance_to(mcp) / sc
	var d_wrist := tip.distance_to(lm[0] as Vector3) / sc
	# Open finger ~ 1.05..1.25 * sc from MCP; curled ~ 0.38..0.58 * sc
	var c1 := clampf(1.0 - (d_tip - 0.38) / 0.72, 0.0, 1.0)
	var c2 := clampf(1.0 - (d_wrist - 0.85) / 0.95, 0.0, 1.0)
	return clampf(c1 * 0.72 + c2 * 0.28, 0.0, 1.0)

func _thumb_rel(lm: Array, sc: float) -> Vector2:
	var tip: Vector3 = lm[4]
	var anchor: Vector3 = lm[5] # index MCP makes a rock-solid relative stick anchor
	return Vector2((tip.x - anchor.x) / sc, (tip.y - anchor.y) / sc)

func _compute_features_from_sim() -> void:
	stick = _sim_stick
	# Map simulated A/B/X/Y presses onto right thumb stick direction
	var rs := Vector2.ZERO
	if _sim_hold["a"]: rs.y += 1.0  # down = A (Punch)
	if _sim_hold["b"]: rs.x += 1.0  # right = B (Jump)
	if _sim_hold["x"]: rs.x -= 1.0  # left = X (Spin)
	if _sim_hold["y"]: rs.y -= 1.0  # up = Y (Dash)
	_sim_r_stick = rs.limit_length(1.0)
	r_stick = r_stick.lerp(_sim_r_stick, 0.55)
	curl_r["thumb"] = clampf(r_stick.length(), 0.0, 1.0)
	curl_r["index"] = 0.14
	curl_r["middle"] = 0.14
	curl_r["ring"] = 0.14
	curl_r["pinky"] = 0.14
	pinch_r = 0.0
	curl_l["index"] = lerpf(curl_l["index"], 0.90 if _sim_hold["l"] else 0.14, 0.45)
	curl_l["thumb"] = clampf(stick.length(), 0.0, 1.0)

func _build_simulated_hands() -> void:
	hands["Left"] = _make_sim_hand(Vector2(0.24, 0.62), -1.0, curl_l, stick)
	hands["Right"] = _make_sim_hand(Vector2(0.76, 0.62), 1.0, curl_r, r_stick)

func _make_sim_hand(wrist: Vector2, side_s: float, curls: Dictionary, th_vec: Vector2) -> Array:
	var pts: Array = []
	pts.resize(21)
	var bob := sin(_sim_t * 2.2 + side_s) * 0.008
	var w := Vector3(wrist.x, wrist.y + bob, 0.0)
	pts[0] = w
	# Thumb (1..4)
	var tx_dir := -side_s * 0.08 + th_vec.x * 0.055
	var ty_dir := -0.09 + th_vec.y * 0.055
	pts[1] = w + Vector3(-side_s * 0.032, -0.03, 0.0)
	pts[2] = w + Vector3(-side_s * 0.058, -0.07, 0.0)
	pts[3] = pts[2] + Vector3(tx_dir * 0.55, ty_dir * 0.55, 0.0)
	pts[4] = pts[2] + Vector3(tx_dir, ty_dir, 0.0)
	# 4 fingers
	var specs := [
		["index", 5, -side_s * 0.044, 0.165],
		["middle", 9, -side_s * 0.014, 0.185],
		["ring", 13, side_s * 0.016, 0.172],
		["pinky", 17, side_s * 0.046, 0.140],
	]
	for sp in specs:
		var fn: String = String(sp[0])
		var idx0: int = int(sp[1])
		var ox: float = float(sp[2])
		var flen: float = float(sp[3])
		var c: float = float(curls.get(fn, 0.12))
		var mcp := w + Vector3(ox, -0.115, 0.0)
		var ext := 1.0 - c * 0.68
		pts[idx0] = mcp
		pts[idx0 + 1] = mcp + Vector3(ox * 0.10, -flen * 0.42 * ext, 0.0)
		pts[idx0 + 2] = mcp + Vector3(ox * 0.14, -flen * 0.72 * (1.0 - c * 0.85), 0.0)
		pts[idx0 + 3] = mcp + Vector3(ox * 0.16, -flen * (1.0 - c * 1.12), 0.0)
	return pts

func _tick_calibration(dt: float) -> void:
	cal_timer += dt
	if cal_step == 0:
		# Step 0: both thumbs neutral (~1.4s auto-capture)
		if cal_timer >= 1.4:
			for fn in TIPS:
				cal["base_r"][fn] = curl_r[fn]
				cal["base_l"][fn] = curl_l[fn]
			var hl: Array = hands["Left"]
			if hl.size() == 21:
				var sc_l := maxf(0.04, (hl[0] as Vector3).distance_to(hl[9] as Vector3))
				var r := _thumb_rel(hl, sc_l)
				cal["l_thumb_origin"] = [r.x, r.y]
			var hr: Array = hands["Right"]
			if hr.size() == 21:
				var sc_r := maxf(0.04, (hr[0] as Vector3).distance_to(hr[9] as Vector3))
				var rr := _thumb_rel(hr, sc_r)
				cal["r_thumb_origin"] = [rr.x, rr.y]
			cal_step = 1
			cal_timer = 0.0
	elif cal_step == 1:
		# Step 1: sweep LEFT thumb to calibrate walk stick range
		var hl: Array = hands["Left"]
		if hl.size() == 21:
			var sc_l := maxf(0.04, (hl[0] as Vector3).distance_to(hl[9] as Vector3))
			var oa: Array = cal["l_thumb_origin"]
			var d := _thumb_rel(hl, sc_l) - Vector2(float(oa[0]), float(oa[1]))
			_peak_stick = maxf(_peak_stick, d.length())
		if cal_timer >= 2.8:
			if _peak_stick > 0.16:
				cal["stick_range"] = clampf(_peak_stick * 0.85, 0.22, 0.65)
			cal_step = 2
			cal_timer = 0.0
	elif cal_step == 2:
		# Step 2: sweep RIGHT thumb to calibrate A/B/X/Y action pad
		var hr: Array = hands["Right"]
		if hr.size() == 21:
			var sc_r := maxf(0.04, (hr[0] as Vector3).distance_to(hr[9] as Vector3))
			var oa: Array = cal.get("r_thumb_origin", [0.0, 0.0])
			var d := _thumb_rel(hr, sc_r) - Vector2(float(oa[0]), float(oa[1]))
			_peak_r_stick = maxf(_peak_r_stick, d.length())
		if cal_timer >= 2.8:
			if _peak_r_stick > 0.14:
				cal["r_stick_range"] = clampf(_peak_r_stick * 0.82, 0.20, 0.60)
			cal_step = -1
			calibrated = true
			save_calibration()

func _commit_right_thresholds() -> void:
	var map_fn := {"a": "index", "b": "middle", "x": "ring", "y": "pinky"}
	for b in map_fn:
		var pk := float(_peak_r[map_fn[b]])
		cal["press_thr"][b] = clampf(pk * 0.56, 0.26, 0.55) if pk > 0.28 else 0.36

func _apply_buttons_with_hysteresis() -> void:
	# Dual-thumb controls:
	# - Left thumb = stick (walk + D-pad)
	# - Right thumb = r_stick (A=down/punch, B=right/jump, X=left/spin, Y=up/dash)
	if live_camera and plugin != null:
		var on_thr := 0.42
		var off_thr := 0.28
		btn["a"] = (r_stick.y >= off_thr) if btn["a"] else (r_stick.y >= on_thr)
		btn["b"] = (r_stick.x >= off_thr) if btn["b"] else (r_stick.x >= on_thr)
		btn["x"] = (r_stick.x <= -off_thr) if btn["x"] else (r_stick.x <= -on_thr)
		btn["y"] = (r_stick.y <= -off_thr) if btn["y"] else (r_stick.y <= -on_thr)
		btn["l"] = (float(curl_l["thumb"]) - float(cal["base_l"]["thumb"])) >= 0.45
		btn["r"] = (float(curl_r["thumb"]) - float(cal["base_r"]["thumb"])) >= 0.45
	else:
		# Desktop/touch fallback allows simultaneous button presses
		btn["a"] = bool(_sim_hold["a"]) or (r_stick.y >= 0.45)
		btn["b"] = bool(_sim_hold["b"]) or (r_stick.x >= 0.45)
		btn["x"] = bool(_sim_hold["x"]) or (r_stick.x <= -0.45)
		btn["y"] = bool(_sim_hold["y"]) or (r_stick.y <= -0.45)
		btn["l"] = bool(_sim_hold["l"])
		btn["r"] = bool(_sim_hold["r"])

	btn["d_left"] = stick.x < -0.42
	btn["d_right"] = stick.x > 0.42
	btn["d_up"] = stick.y < -0.42
	btn["d_down"] = stick.y > 0.42

func save_calibration() -> void:
	var f := FileAccess.open(CAL_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(cal))
		f.close()

func load_calibration() -> void:
	if not FileAccess.file_exists(CAL_PATH): return
	var f := FileAccess.open(CAL_PATH, FileAccess.READ)
	if f == null: return
	var parsed = JSON.parse_string(f.get_as_text())
	f.close()
	if parsed is Dictionary:
		for k in cal:
			if parsed.has(k): cal[k] = parsed[k]
		calibrated = true

# Draw both 21-point hand skeletons mirrored inside `rect` with glowing active thumb tips
func draw_skeleton(ci: CanvasItem, rect: Rect2, alpha := 0.85) -> void:
	for side in ["Left", "Right"]:
		var lm: Array = hands[side]
		if lm.size() != 21: continue
		var base_col := Color("00f5ff") if side == "Left" else Color("ff44cc")
		for b in BONES:
			var p0: Vector3 = lm[int(b[0])]
			var p1: Vector3 = lm[int(b[1])]
			var a := Vector2(rect.position.x + p0.x * rect.size.x, rect.position.y + p0.y * rect.size.y)
			var c := Vector2(rect.position.x + p1.x * rect.size.x, rect.position.y + p1.y * rect.size.y)
			ci.draw_line(a, c, Color(base_col.r, base_col.g, base_col.b, alpha * 0.72), 2.2)
		for i in 21:
			var p: Vector3 = lm[i]
			var sp := Vector2(rect.position.x + p.x * rect.size.x, rect.position.y + p.y * rect.size.y)
			var active := false
			if side == "Right":
				active = (i == 4 and (btn["a"] or btn["b"] or btn["x"] or btn["y"] or r_stick.length() > 0.30))
			else:
				active = (i == 4 and (stick.length() > 0.25 or btn["l"]))
			var rad := 7.0 if active else (4.2 if i == 4 else (3.0 if i in [8, 12, 16, 20] else 2.0))
			var col := Color("ffe600") if active else base_col
			ci.draw_circle(sp, rad, Color(col.r, col.g, col.b, alpha))
