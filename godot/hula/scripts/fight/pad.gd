extends RefCounted
# Controls for the platform fight: Xbox pad, keyboard and touch, all of it the player's to change (pad_ui.gd). Saved in Save.data.opt.fight.
# A binding is a short code: "b0" pad button 0, "a4+" pad axis 4 pushed to plus, "k32" the key with that code.
const Save = preload("res://scripts/save.gd")
const ACTS := ["jump", "attack", "special", "smash", "dodge", "grab", "power", "taunt"]
const NAMES := {"jump": "JUMP", "attack": "ATTACK", "special": "SPECIAL", "smash": "SMASH", "dodge": "DODGE / GUARD", "grab": "GRAB", "power": "POWER UP", "taunt": "TAUNT", "left": "LEFT", "right": "RIGHT", "up": "UP", "down": "DOWN", "pause": "PAUSE"}
# the user's scheme: A attack (stick pushed over + A = smash), X special, Y and B jump, RB grab, LB power
const PAD := {"jump": ["b3", "b1"], "grab": ["b10", ""], "attack": ["b0", ""], "special": ["b2", ""], "smash": ["", ""], "dodge": ["a5+", "a4+"], "power": ["b9", ""], "taunt": ["b8", ""], "pause": ["b6", ""], "left": ["b13", ""], "right": ["b14", ""], "up": ["b11", ""], "down": ["b12", ""]}
const PAD2 := {"jump": ["b0", ""], "grab": ["b10", ""], "attack": ["b2", ""], "special": ["b1", ""], "smash": ["b3", ""], "dodge": ["a5+", "a4+"], "power": ["b9", ""], "taunt": ["b8", ""], "pause": ["b6", ""], "left": ["b13", ""], "right": ["b14", ""], "up": ["b11", ""], "down": ["b12", ""]}
const PAD3 := {"jump": ["b9", ""], "grab": ["b10", ""], "attack": ["a5+", ""], "special": ["a4+", ""], "smash": ["", ""], "dodge": ["b1", ""], "power": ["b7", ""], "taunt": ["b8", ""], "pause": ["b6", ""], "left": ["b13", ""], "right": ["b14", ""], "up": ["b11", ""], "down": ["b12", ""]}
const KEYS := {"jump": ["k32", ""], "grab": ["k79", ""], "attack": ["k74", ""], "special": ["k75", ""], "smash": ["k85", ""], "dodge": ["k76", "k4194325"], "power": ["k73", ""], "taunt": ["k84", ""], "pause": ["k4194305", ""], "left": ["k65", "k4194319"], "right": ["k68", "k4194321"], "up": ["k87", "k4194320"], "down": ["k83", "k4194322"]}
const PRESETS := {"XBOX": PAD, "CLASSIC": PAD2, "TRIGGERS": PAD3}
const OPTS := {"smash_mode": "flick", "rstick": "smash", "swap": false, "tapjump": false, "dead": 0.18, "rumble": true, "op": 0.55, "size": 1.0}
# on screen: how far each button sits from its corner (right-hand side for buttons, left for the stick), and its size
const TOUCH := {"stick": [104.0, 262.0, 1.0], "sstick": [172.0, 156.0, 0.85], "attack": [58.0, 256.0, 1.25], "special": [128.0, 306.0, 1.0], "jump": [140.0, 232.0, 1.0], "dodge": [208.0, 300.0, 0.95], "grab": [214.0, 226.0, 0.95], "power": [64.0, 170.0, 0.9]}
const NAME_B := {0: "A", 1: "B", 2: "X", 3: "Y", 4: "VIEW", 5: "XBOX", 6: "MENU", 7: "LS CLICK", 8: "RS CLICK", 9: "LB", 10: "RB", 11: "D-PAD UP", 12: "D-PAD DOWN", 13: "D-PAD LEFT", 14: "D-PAD RIGHT", 15: "SHARE", 16: "P1", 17: "P2", 18: "P3", 19: "P4"}
const NAME_A := {"a4+": "LT", "a5+": "RT", "a0-": "LS LEFT", "a0+": "LS RIGHT", "a1-": "LS UP", "a1+": "LS DOWN", "a2-": "RS LEFT", "a2+": "RS RIGHT", "a3-": "RS UP", "a3+": "RS DOWN"}

static func conf() -> Dictionary:      # the saved scheme, filled in with defaults
	var o: Dictionary = Save.data.opt
	if not o.has("fight") or not (o.fight is Dictionary): o["fight"] = {}
	var c: Dictionary = o.fight
	if int(c.get("v", 1)) < 2: c.erase("key"); c.erase("touch")      # the first scheme had other buttons
	if int(c.get("v", 1)) < 3: c.erase("pad"); c["v"] = 3      # B was a second jump, now it parries
	if int(c.get("v", 1)) < 4:      # a pushed stick is a tilt now; only a flicked one smashes
		if c.has("opt") and c.opt.get("smash_mode") == "full": c.opt["smash_mode"] = "flick"
		c["v"] = 4
	if int(c.get("v", 1)) < 5:      # the parry is gone: RB grabs, B jumps again
		c.erase("pad")
		for part in ["key", "touch"]:
			if c.has(part) and (c[part] as Dictionary).has("parry"): c[part]["grab"] = c[part].parry; c[part].erase("parry")
		c["v"] = 5
	for q in [["pad", PAD], ["key", KEYS], ["opt", OPTS], ["touch", TOUCH]]:
		if not c.has(q[0]): c[q[0]] = (q[1] as Dictionary).duplicate(true)
		for k in q[1]:
			if not (c[q[0]] as Dictionary).has(k): c[q[0]][k] = q[1][k].duplicate() if q[1][k] is Array else q[1][k]
	return c
static func reset(part: String, preset := "XBOX") -> void:
	var c := conf()
	match part:
		"pad": c["pad"] = (PRESETS[preset] as Dictionary).duplicate(true)
		"key": c["key"] = KEYS.duplicate(true)
		"touch": c["touch"] = TOUCH.duplicate(true)
		"opt": c["opt"] = OPTS.duplicate(true)
	Save.save()
static func label(code: String) -> String:
	if code == "": return "-"
	if code[0] == "b": return NAME_B.get(int(code.substr(1)), "BUTTON " + code.substr(1))
	if code[0] == "a": return NAME_A.get(code, "AXIS " + code.substr(1))
	return OS.get_keycode_string(int(code.substr(1))).to_upper()
static func code_of(e: InputEvent) -> String:      # what was pressed, "" = nothing worth binding
	if e is InputEventJoypadButton and e.pressed: return "b%d" % e.button_index
	if e is InputEventJoypadMotion and absf(e.axis_value) > 0.6: return "a%d%s" % [e.axis, "+" if e.axis_value > 0.0 else "-"]
	if e is InputEventKey and e.pressed and not e.echo: return "k%d" % (e.keycode if e.keycode != 0 else e.physical_keycode)
	return ""
# give an action a new button; whatever had it before gets the old one in exchange, so nothing is left without a button
static func bind(part: String, act: String, slot: int, code: String) -> String:
	var t: Dictionary = conf()[part]; var old: String = t[act][slot]; var lost := ""
	for k in t:
		for i in 2:
			if t[k][i] == code and code != "" and not (k == act and i == slot): t[k][i] = old if k != act else ""; lost = k
	t[act][slot] = code; Save.save()
	return lost

# ---------------------------------------------------------------- the live state
var c: Dictionary
var down := {}                 # code -> held
var edges: Array = []          # actions pressed since the last step
var axes := {}
var used := "touch"            # what the player touched last: "pad" | "key" | "touch"
var dev := 0
const ANY := -2                # `only`: every controller, the keyboard and the screen (one player)
const LOCAL := -1              # the keyboard and the screen
const CPU := -3                # nobody (a seat in the lobby)
var only := ANY                # 0 and up: this controller and nothing else
var t_stick := Vector2.ZERO    # touch, y up
var t_id := -1
var t_from := Vector2.ZERO
var t_at := Vector2.ZERO
var t_btn := {}                # finger -> [action, start, now, dragged off]
var t_hold := {}
var t_smash := Vector2.ZERO
var t_last := Vector2.ZERO
var t_ss := Vector2.ZERO       # the touch smash stick (the right stick on a pad), y up
var t_sid := -1
var t_sfrom := Vector2.ZERO
var t_sat := Vector2.ZERO
var ls := Vector2.ZERO
var rs := Vector2.ZERO
var _was := Vector2.ZERO
var _rwas := false
var _far := 99
var _tap := 0.0                # running = the stick thrown the same way twice
var _tap_t := 99
var _arm := true
var _over := 0.0
var t_run := false             # the same on the touch stick: a tap, then hold
var _t_tap := 99
var _hard := 99
var _t_short := false
var by_code := {}

func _init(who := ANY) -> void:
	only = who; reload()
	if only >= 0: used = "pad"; dev = only
func reload() -> void:
	c = conf(); by_code = {}
	for p in ["pad", "key"]:
		for a in c[p]:
			for code in c[p][a]:
				if code != "": by_code[code] = by_code.get(code, []) + [a]
func clear() -> void: down = {}; edges = []; axes = {}; t_btn = {}; t_hold = {}; t_id = -1; t_stick = Vector2.ZERO; t_smash = Vector2.ZERO; t_ss = Vector2.ZERO; t_sid = -1; _tap = 0.0; _tap_t = 99; _t_tap = 99; t_run = false

static func source(e: InputEvent) -> int:      # which player's hands it came from
	return e.device if e is InputEventJoypadButton or e is InputEventJoypadMotion else LOCAL
func event(e: InputEvent) -> bool:      # true = it was one of ours
	if only != ANY and source(e) != only: return false
	if e is InputEventJoypadMotion:
		dev = e.device; axes[e.axis] = e.axis_value
		if absf(e.axis_value) > 0.4: used = "pad"
		for s in ["+", "-"]: _key("a%d%s" % [e.axis, s], (e.axis_value if s == "+" else -e.axis_value) > (0.35 if e.axis >= 4 else 0.6))
		return true
	if e is InputEventJoypadButton: dev = e.device; used = "pad"; return _key("b%d" % e.button_index, e.pressed)
	if e is InputEventKey and not e.echo: 
		var ok := _key("k%d" % (e.keycode if e.keycode != 0 else e.physical_keycode), e.pressed)
		if ok: used = "key"
		return ok
	return false
func _key(code: String, on: bool) -> bool:
	if not by_code.has(code): return false
	if on and not down.get(code, false):
		for a in by_code[code]: edges.append(a)
	down[code] = on
	return true
func act_down(a: String) -> bool:
	for p in ["pad", "key"]:
		for code in c[p].get(a, []):
			if code != "" and down.get(code, false): return true
	return t_hold.has(a)
static func _dead(v: Vector2, d: float) -> Vector2:
	var l := v.length()
	return Vector2.ZERO if l < d else v / l * clampf((l - d) / (0.94 - d), 0.0, 1.0)

# hand this frame's wishes to the fighter
func feed(cmd) -> void:
	var o: Dictionary = c.opt; var dz: float = o.dead
	var L := Vector2(axes.get(0, 0.0), -axes.get(1, 0.0)); var R := Vector2(axes.get(2, 0.0), -axes.get(3, 0.0))
	if o.swap: var x := L; L = R; R = x
	ls = _dead(L, dz); rs = _dead(R, maxf(dz, 0.3))
	var s := ls
	var k := Vector2(float(act_down("right")) - float(act_down("left")), float(act_down("up")) - float(act_down("down")))
	if k != Vector2.ZERO: s = k.normalized() * (0.55 if only < 0 and Input.is_key_pressed(KEY_CTRL) else 1.0) if absf(k.x) + absf(k.y) > 1.0 else k * (0.55 if only < 0 and Input.is_key_pressed(KEY_CTRL) else 1.0)
	if t_stick.length() > 0.12: s = t_stick
	# thrown to the edge = a flick (dash, smash, drop through); snapping straight across also counts as a reversal flick
	_far += 1
	if s.length() < 0.35: _far = 0
	var rev: bool = s.length() > 0.7 and _was.length() > 0.5 and _was.dot(s) < -0.2
	if (s.length() > 0.8 and (_was.length() <= 0.8 or _was.dot(s) < 0.2) and _far < 9) or rev:
		cmd.flick = 0
	_hard += 1
	if s.length() < 0.2: _hard = 0
	if (s.length() > 0.8 and (_was.length() <= 0.8 or _was.dot(s) < 0.2) and _hard <= HARD) or (rev and absf(s.x) > absf(s.y)):      # hit fast: a smash with attack, otherwise he runs
		cmd.snap = 0
		if k == Vector2.ZERO and absf(s.x) > absf(s.y): cmd.dash = 0      # (keys are always instant, so they run by double tap)
	var had_jump_btn: bool = "jump" in edges
	# stick up jumps from wherever the stick was (a run held to the side included); it needs a fresh push up, not a flick to centre first
	if o.tapjump and not had_jump_btn and s.y > TAP_Y and _was.y <= TAP_Y:
		edges.append("jump"); cmd.tap_jump = true
	elif had_jump_btn or s.y <= 0.5:
		cmd.tap_jump = false
	_was = s; cmd.stick = s; cmd.full = o.smash_mode == "full"; cmd.by_flick = o.smash_mode == "flick"
	_tap_t += 1; _t_tap += 1
	if absf(s.x) < 0.35: _arm = true; _over = 0.0
	if absf(s.x) > 0.6 and absf(s.x) > absf(s.y) and (_arm or signf(s.x) != _over):
		var d := signf(s.x); _arm = false; _over = d
		if (d == _tap and _tap_t <= 20) or t_run: cmd.dash = 0; _tap = 0.0; t_run = false
		else: _tap = d
		_tap_t = 0
	cmd.smash = Vector2.ZERO
	var r := rs if o.rstick != "off" else Vector2.ZERO
	if o.rstick != "off" and t_ss.length() > 0.25: r = t_ss
	cmd.rstick = o.rstick == "smash" and r.length() > 0.5
	if r.length() > 0.5:
		if o.rstick == "smash": cmd.smash = r
		if not _rwas:
			if o.rstick == "smash": cmd.press("smash"); cmd.aim = r
			else: cmd.stick = r * 0.6; cmd.press("attack")
	_rwas = r.length() > 0.5
	if t_smash.length() > 0.2: cmd.smash = t_smash
	if t_last != Vector2.ZERO: cmd.smash = t_last; t_last = Vector2.ZERO
	for a in ACTS:
		cmd.held[a] = act_down(a) or (a == "smash" and _rwas and o.rstick == "smash") or (a == "jump" and o.tapjump and s.y > 0.6)
	for a in edges:
		if a in ACTS: cmd.press(a)
		if a == "smash": cmd.aim = cmd.smash if cmd.smash.length() > 0.2 else Vector2.ZERO
	edges = []

func rumble(w: float, s: float, t: float) -> void:
	if not c.opt.rumble: return
	if used == "pad": Input.start_joy_vibration(dev, clampf(w, 0, 1), clampf(s, 0, 1), t)
	elif used == "touch" and OS.has_feature("mobile") and Save.data.opt.vibe: Input.vibrate_handheld(int(t * 500.0 * clampf(s + w, 0.2, 1.0)))

# ---------------------------------------------------------------- touch
const TAP_Y := 0.68      # stick up this far is a tap jump (a keyboard's up-plus-side diagonal is 0.707)
const HARD := 5      # steps from resting to full that count as hitting the stick fast
const BR := 27.0      # button radius
const SR := 52.0      # how far the thumb stick travels
func place(n: String, right: float) -> Array:      # centre, scale
	var q: Array = c.touch[n]; var k: float = float(q[2]) * float(c.opt.size)
	return [Vector2(q[0] if n == "stick" else right - q[0], q[1]), k]
func touch(e: InputEvent, p: Vector2, right: float) -> bool:
	if e is InputEventScreenTouch:
		if e.pressed:
			used = "touch"
			for a in ["attack", "special", "jump", "dodge", "grab", "power"]:
				var q := place(a, right)
				if p.distance_to(q[0]) < BR * q[1] * 1.28: _grab(a, e.index, p)
				if t_btn.has(e.index): return true
			if p.x < right * 0.45 and t_id == -1:
				t_run = _t_short and _t_tap <= 24; _t_tap = 0; t_id = e.index; var h := place("stick", right); t_from = p if p.distance_to(h[0]) > SR * 1.1 * h[1] else h[0]; t_at = p; _stick(right)
				if t_stick.length() > 0.35: _hard = 99      # a thumb landing off centre is not a flick
				return true
			if c.opt.rstick != "off" and t_sid == -1:
				var q := place("sstick", right)
				if p.distance_to(q[0]) < SR * q[1] * 1.25:
					t_sid = e.index; t_sfrom = p if p.distance_to(q[0]) > SR * q[1] * 1.05 else q[0]; t_sat = p; _sstick(right); return true
			return false
		if e.index == t_id: t_id = -1; t_stick = Vector2.ZERO; _t_short = _t_tap <= 13; t_run = false; return true
		if e.index == t_sid: t_sid = -1; t_ss = Vector2.ZERO; return true
		if t_btn.has(e.index):
			var a: String = t_btn[e.index][0]; t_btn.erase(e.index); t_hold.erase(a)
			if a == "attack": t_last = t_smash if "smash" in edges else Vector2.ZERO; t_smash = Vector2.ZERO
			return true
	elif e is InputEventScreenDrag:
		if e.index == t_id: t_at = p; _stick(right); return true
		if e.index == t_sid: t_sat = p; _sstick(right); return true
		if t_btn.has(e.index):
			var b: Array = t_btn[e.index]; b[2] = p
			if b[0] == "attack":      # drag off the button: a smash, its direction and its range
				var d: Vector2 = (p - b[1]) / 62.0; t_smash = Vector2(d.x, -d.y).limit_length(1.0)
				if t_smash.length() > 0.3 and not b[3]: b[3] = true; edges.append("smash")
			return true
	return false
func _grab(a: String, i: int, p: Vector2) -> void:
	t_btn[i] = [a, p, p, false]; t_hold[a] = true; edges.append(a)
	if a == "attack": t_smash = Vector2.ZERO
func _stick(right: float) -> void:
	var k: float = place("stick", right)[1]; var d := (t_at - t_from) / (SR * k)
	if d.length() > 1.25: t_from = t_at - d.normalized() * SR * k * 1.25      # the base follows a thumb that runs past the edge
	t_stick = _dead(Vector2(d.x, -d.y).limit_length(1.0), 0.14)
func _sstick(right: float) -> void:
	var k: float = place("sstick", right)[1]; var d := (t_sat - t_sfrom) / (SR * k)
	if d.length() > 1.25: t_sfrom = t_sat - d.normalized() * SR * k * 1.25
	t_ss = _dead(Vector2(d.x, -d.y).limit_length(1.0), 0.14)
