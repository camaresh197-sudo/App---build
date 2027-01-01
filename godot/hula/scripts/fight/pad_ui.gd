extends RefCounted
# The CONTROLS screen: every button of the fight can be moved, on the pad, the keyboard and the touch screen. Also lets a pad or the arrow keys walk
# around main.gd's menus (every _btn there), so nobody has to put the controller down.
const Pad = preload("res://scripts/fight/pad.gd")
const Save = preload("res://scripts/save.gd")
const TABS := ["CONTROLLER", "KEYBOARD", "TOUCH", "OPTIONS"]
var m
var on := false
var tab := 0
var wait := []            # [part, action, slot] while listening for a button
var wait_t := 0.0
var note := ""
var note_t := 0.0
var t_sel := "attack"
var t_drag := -1
var t_off := Vector2.ZERO
var live                  # a Pad, only to show what the sticks do
var pic: Object           # borrowed to draw the touch buttons
var font: Font
# menu walking
var sel := -1
var sel_r := Rect2()
var nav := false
var ax := Vector2.ZERO

func _init(main) -> void: m = main; font = load("res://fonts/game_font.tres")
func open(tb := -1) -> void:
	on = true; wait = []; live = Pad.new(); tab = tb if tb >= 0 else (0 if not Input.get_connected_joypads().is_empty() or not DisplayServer.is_touchscreen_available() else 2); sel = -1
func close() -> void:
	on = false; wait = []; Save.save(); sel = -1
	if m.boss and "pads" in m.boss: for p in m.boss.pads: if p: p.reload()
func tick(dt: float) -> void:
	note_t -= dt
	if not wait.is_empty(): wait_t -= dt; if wait_t <= 0.0: wait = []

# ---------------------------------------------------------------- input. true = taken
func input(e: InputEvent) -> bool:
	if on:
		if not wait.is_empty():
			if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE and wait[0] == "pad": wait = []; return true
			var code := Pad.code_of(e); var want := "k" if wait[0] == "key" else ""
			if code != "" and ((want == "k") == (code[0] == "k")):
				if not (code[0] == "a" and int(code.substr(1, 1)) < 4 and not (wait[1] in ["left", "right", "up", "down"])):      # the sticks stay sticks
					var lost := Pad.bind(wait[0], wait[1], wait[2], code); note = "%s = %s" % [Pad.NAMES[wait[1]], Pad.label(code)]
					if lost != "" and lost != wait[1]: note += "   (swapped with %s)" % Pad.NAMES[lost]
					note_t = 3.0; wait = []; live.reload(); ax = Vector2.ONE * 9.0; return true
			return e is InputEventKey or e is InputEventJoypadButton or e is InputEventJoypadMotion
		live.event(e); live.edges = []
		if tab == 2 and _edit(e): return true
	if e is InputEventScreenTouch: nav = false; return false
	if not on and m.state == m.S.PLAY and not m.paused: return false
	if m.cutscene and m.cutscene.is_active(): return false
	var d := Vector2.ZERO; var ok := false; var back := false
	if e is InputEventJoypadButton and e.pressed:
		match e.button_index:
			JOY_BUTTON_DPAD_LEFT: d.x = -1
			JOY_BUTTON_DPAD_RIGHT: d.x = 1
			JOY_BUTTON_DPAD_UP: d.y = -1
			JOY_BUTTON_DPAD_DOWN: d.y = 1
			JOY_BUTTON_A: ok = true
			JOY_BUTTON_B: back = true
			JOY_BUTTON_START:
				if on: close(); return true
				if m.paused: m.set_paused(false); return true
				ok = true
			JOY_BUTTON_LEFT_SHOULDER, JOY_BUTTON_RIGHT_SHOULDER:
				if on: tab = posmod(tab + (1 if e.button_index == JOY_BUTTON_RIGHT_SHOULDER else -1), 4); sel = -1; return true
	elif e is InputEventJoypadMotion and e.axis <= 1:
		var was := ax
		if e.axis == 0: ax.x = e.axis_value
		else: ax.y = e.axis_value
		if absf(ax.x) > 0.6 and absf(was.x) <= 0.6: d.x = signf(ax.x)
		elif absf(ax.y) > 0.6 and absf(was.y) <= 0.6: d.y = signf(ax.y)
	elif e is InputEventKey and e.pressed:
		match e.keycode:
			KEY_LEFT: d.x = -1
			KEY_RIGHT: d.x = 1
			KEY_UP: d.y = -1
			KEY_DOWN: d.y = 1
			KEY_ENTER: ok = true
			KEY_ESCAPE: if on: close(); return true
	if d != Vector2.ZERO: _walk(d); return true
	if ok:
		if m.buttons.is_empty(): return true
		if sel < 0 or sel >= m.buttons.size(): sel = _first()
		if m.snd: m.snd.sfx("click")
		(m.buttons[sel][1] as Callable).call(); return true
	if back:
		if on: close()
		elif m.paused: m.set_paused(false)
		elif m.state == m.S.MENU and m.map.in_map: m.map.close()
		elif m.state == m.S.MENU and m.menu.in_hub: m.menu.close_hub()
		elif m.state == m.S.OVER: m._back_to_map()
		return true
	return false
func _walk(d: Vector2) -> void:      # the nearest button that way
	nav = true
	if m.buttons.is_empty(): sel = -1; return
	if sel < 0 or sel >= m.buttons.size(): sel = _first(); return
	var a: Vector2 = (m.buttons[sel][0] as Rect2).get_center(); var best := 1e9; var hit := sel
	for i in m.buttons.size():
		if i == sel: continue
		var v: Vector2 = (m.buttons[i][0] as Rect2).get_center() - a; var along := v.dot(d); var side := absf(v.dot(Vector2(d.y, d.x)))
		if along < 4.0: continue
		var s := along + side * 2.4
		if s < best: best = s; hit = i
	sel = hit; sel_r = m.buttons[sel][0]
func _first() -> int:      # the big green one if there is one, else the first
	var b := 0; var area := 0.0
	for i in m.buttons.size(): var r: Rect2 = m.buttons[i][0]; if r.get_area() > area and r.size.x < 400: area = r.get_area(); b = i
	sel_r = m.buttons[b][0]; return b
func draw_sel() -> void:
	if not nav or (m.state == m.S.PLAY and not m.paused and not on) or m.buttons.is_empty(): return
	if sel < 0 or sel >= m.buttons.size() or (m.buttons[sel][0] as Rect2) != sel_r:      # the screen changed
		sel = -1
		for i in m.buttons.size(): if m.buttons[i][0] == sel_r: sel = i
		if sel < 0: sel = _first()
	var k := 1.0 + sin(Time.get_ticks_msec() * 0.008) * 1.0; m.draw_rect((m.buttons[sel][0] as Rect2).grow(3.0 + k), Color("fff2a0"), false, 3.0)

func _edit(e: InputEvent) -> bool:      # drag the touch buttons about
	var R: float = m._right()
	if e is InputEventScreenTouch:
		var p: Vector2 = m._to_field(e.position)
		if e.pressed:
			for a in ["power", "attack", "special", "jump", "dodge", "grab", "stick", "sstick"]:
				var q: Array = live.place(a, R)
				if p.distance_to(q[0]) < (Pad.SR if a in ["stick", "sstick"] else Pad.BR) * q[1] * 1.1: t_sel = a; t_drag = e.index; t_off = q[0] - p; return true
		elif e.index == t_drag: t_drag = -1; Save.save(); return true
	elif e is InputEventScreenDrag and e.index == t_drag:
		var p: Vector2 = (m._to_field(e.position) + t_off).clamp(Vector2(26, 100), Vector2(R - 26, m.FH - 26)); var q: Array = live.c.touch[t_sel]; q[0] = p.x if t_sel == "stick" else R - p.x; q[1] = p.y; return true
	return false

# ---------------------------------------------------------------- drawing
func tx(x: float, y: float, s: String, z: int, c: Color, al := 0) -> void:
	var w := font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, z).x; m.draw_string(font, Vector2(x - (w * .5 if al == 1 else (w if al == 2 else 0.0)), y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, z, c)
func btn(r: Rect2, s: String, fn: Callable, z := 13, c := Color("2b2546"), hot := false) -> void:
	m.buttons.append([r, fn]); m.draw_rect(r, c if not hot else Color("d8295a")); m.draw_rect(r, Color(1, 1, 1, .22 if not hot else .8), false, 1.2); tx(r.get_center().x, r.get_center().y + z * .38, s, z, Color.WHITE, 1)
func draw() -> void:
	m.buttons.clear(); var R: float = m._right(); var H: float = m._vis_h(); var ox := (R - 740.0) * .5
	m.draw_rect(Rect2(0, 0, R, H), Color(.045, .03, .10, .97 if tab != 2 else .93))
	tx(ox + 4, 33, "CONTROLS", 25, Color("ffcf3a"))
	for i in 4: var j := i; btn(Rect2(ox + 128 + i * 122, 8, 116, 32), TABS[i], func(): tab = j; wait = []; sel = -1, 13, Color("2b2546"), tab == i)
	btn(Rect2(ox + 636, 8, 100, 32), "DONE", close, 15, Color("1f9d57"))
	match tab:
		0: _pad(ox)
		1: _keys(ox)
		2: _touch(R, ox)
		3: _opts(ox)
	if note_t > 0.0 and wait.is_empty(): tx(R * .5, 352, note, 13, Color("8dffa0"), 1)
	if not wait.is_empty():
		var r := Rect2(R * .5 - 190, 130, 380, 96); m.draw_rect(r, Color(.09, .05, .17, .98)); m.draw_rect(r, Color("ffcf3a"), false, 2.0); tx(R * .5, 170, "PRESS A %s FOR" % ("KEY" if wait[0] == "key" else "BUTTON"), 18, Color.WHITE, 1); tx(R * .5, 204, Pad.NAMES[wait[1]], 26, Color("ffcf3a"), 1)
func _slot(part: String, a: String, i: int, r: Rect2) -> void:
	var code: String = live.c[part][a][i]; var lit: bool = code != "" and live.down.get(code, false)
	btn(r, Pad.label(code), func(): wait = [part, a, i]; wait_t = 6.0, 12, Color("231d3c") if not lit else Color("b8861a"), wait == [part, a, i])
func _pad(ox: float) -> void:
	tx(ox + 6, 62, "TAP A SLOT, THEN PRESS THE BUTTON YOU WANT", 11, Color("9aa3c7")); var y := 70.0
	for a in ["attack", "special", "jump", "grab", "smash", "dodge", "power", "taunt", "pause"]:
		m.draw_rect(Rect2(ox, y, 330, 25), Color(1, 1, 1, .045)); tx(ox + 10, y + 18, Pad.NAMES[a], 13, Color.WHITE)
		for i in 2: _slot("pad", a, i, Rect2(ox + 150 + i * 90, y + 1.5, 86, 22))
		y += 27.0
	var x := ox; for p in Pad.PRESETS: var q: String = p; btn(Rect2(x, 314, 104, 26), "PRESET: " + q, func(): Pad.reset("pad", q); live.reload(); note = q + " LAYOUT"; note_t = 2.0, 11, Color("3a2a66")); x += 113.0
	_picture(Vector2(ox + 540, 196))
func _picture(c: Vector2) -> void:      # the pad, with what each button does written next to it; lights up when pressed
	var body := Color("1b1830"); var rim := Color(1, 1, 1, .35); var pts := PackedVector2Array()
	for q in [[-96, -52], [-60, -66], [60, -66], [96, -52], [122, 16], [130, 70], [104, 92], [72, 52], [40, 36], [-40, 36], [-72, 52], [-104, 92], [-130, 70], [-122, 16]]: pts.append(c + Vector2(q[0], q[1]))
	var sm := PackedVector2Array(); var n := pts.size()
	for i in n: for k in 6: sm.append(pts[i].cubic_interpolate(pts[(i + 1) % n], pts[(i - 1 + n) % n], pts[(i + 2) % n], k / 6.0))
	m.draw_colored_polygon(sm, body); sm.append(sm[0]); m.draw_polyline(sm, rim, 1.6, true)
	var B := {"b0": [Vector2(66, 4), Color("5fd35a"), "A"], "b1": [Vector2(86, -16), Color("ff5148"), "B"], "b2": [Vector2(46, -16), Color("4fa8ff"), "X"], "b3": [Vector2(66, -36), Color("ffcf3a"), "Y"], "b4": [Vector2(-20, -16), Color("9aa3c7"), ""], "b6": [Vector2(20, -16), Color("9aa3c7"), ""], "b8": [Vector2(36, 20), Color("9aa3c7"), ""], "b7": [Vector2(-66, -20), Color("9aa3c7"), ""]}
	for k in ["b0", "b1", "b2", "b3", "b4", "b6"]:
		var on2: bool = live.down.get(k, false); m.draw_circle(c + B[k][0], 9.0 if k in ["b0", "b1", "b2", "b3"] else 5.0, (B[k][1] as Color) if on2 else (B[k][1] as Color).darkened(.45)); tx((c + B[k][0]).x, (c + B[k][0]).y + 5, B[k][2], 12, Color.WHITE, 1)
	m.draw_circle(c + Vector2(0, -46), 8, Color(1, 1, 1, .5))
	for q in [[Vector2(-66, -20), live.ls, "b7"], [Vector2(36, 20), live.rs, "b8"]]:
		m.draw_circle(c + q[0], 17, Color(0, 0, 0, .5)); m.draw_arc(c + q[0], 17, 0, TAU, 28, rim, 1.2, true); m.draw_circle(c + q[0] + Vector2(q[1].x, -q[1].y) * 8.0, 11, Color("6b62a0") if not live.down.get(q[2], false) else Color("ffcf3a"))
	for q in [["b11", Vector2(0, -9)], ["b12", Vector2(0, 9)], ["b13", Vector2(-9, 0)], ["b14", Vector2(9, 0)]]: m.draw_rect(Rect2(c + Vector2(-36, 20) + q[1] - Vector2(5, 5), Vector2(10, 10)), Color("ffcf3a") if live.down.get(q[0], false) else Color("4a4470"))
	for q in [["b9", Rect2(-92, -80, 50, 12)], ["b10", Rect2(42, -80, 50, 12)], ["a4+", Rect2(-88, -104, 40, 18)], ["a5+", Rect2(48, -104, 40, 18)]]: var r: Rect2 = q[1]; r.position += c; m.draw_rect(r, Color("ffcf3a") if live.down.get(q[0], false) else Color("3a3460")); m.draw_rect(r, rim, false, 1.0); tx(r.get_center().x, r.get_center().y + 5, Pad.NAME_A.get(q[0], Pad.NAME_B.get(int((q[0] as String).substr(1)), "")), 10, Color.WHITE, 1)
	for q in [["b3", Vector2(136, -46), 0, Vector2(76, -38)], ["b1", Vector2(136, -20), 0, Vector2(96, -16)], ["b0", Vector2(136, 6), 0, Vector2(76, 4)], ["b2", Vector2(136, 32), 0, Vector2(52, -8)], ["a5+", Vector2(94, -92), 0, Vector2.ZERO], ["b10", Vector2(98, -70), 0, Vector2.ZERO], ["a4+", Vector2(-94, -92), 2, Vector2.ZERO], ["b9", Vector2(-98, -70), 2, Vector2.ZERO]]:
		var s: String = _who(q[0]); if s == "": continue
		tx(c.x + q[1].x, c.y + q[1].y + 5, s, 12, Color("ffe9a8"), q[2])
		if q[0] == "b2": m.draw_polyline(PackedVector2Array([c + Vector2(50, -8), c + Vector2(56, 16), c + q[1] - Vector2(4, 0)]), Color(1, .9, .6, .35), 1.0, true)
		elif q[3] != Vector2.ZERO: m.draw_line(c + q[3], c + q[1] - Vector2(4, 0), Color(1, .9, .6, .35), 1.0, true)
	tx(c.x - 66, c.y + 118, "MOVE" if not live.c.opt.swap else {"smash": "SMASH", "attack": "ATTACK", "off": ""}[live.c.opt.rstick], 12, Color("ffe9a8"), 1); tx(c.x + 36, c.y + 118, "MOVE" if live.c.opt.swap else {"smash": "SMASH", "attack": "ATTACK", "off": ""}[live.c.opt.rstick], 12, Color("ffe9a8"), 1); m.draw_line(c + Vector2(-66, -2), c + Vector2(-66, 104), Color(1, .9, .6, .3), 1.0, true); m.draw_line(c + Vector2(36, 38), c + Vector2(36, 104), Color(1, .9, .6, .3), 1.0, true)
	if Input.get_connected_joypads().is_empty(): tx(c.x, c.y + 142, "NO CONTROLLER CONNECTED", 11, Color("ff7a7a"), 1)
	live.feed(preload("res://scripts/fight/fighter.gd").Cmd.new())
func _who(code: String) -> String:
	var o := PackedStringArray()
	for a in live.by_code.get(code, []): if live.c.pad.has(a): o.append((Pad.NAMES[a] as String).split(" /")[0])
	return ", ".join(o)
func _keys(ox: float) -> void:
	tx(ox + 6, 62, "TAP A SLOT, THEN PRESS THE KEY YOU WANT.  DOUBLE TAP LEFT OR RIGHT TO RUN.  HOLD CTRL FOR LIGHT ATTACKS", 11, Color("9aa3c7")); var i := 0
	for a in ["left", "right", "up", "down", "pause", "attack", "special", "jump", "grab", "smash", "dodge", "power", "taunt"]:
		var x := ox + (0.0 if i < 5 else 380.0); var y := 72.0 + (i if i < 5 else i - 5) * 33.0; m.draw_rect(Rect2(x, y, 356, 31), Color(1, 1, 1, .045)); tx(x + 10, y + 21, Pad.NAMES[a], 14, Color.WHITE)
		for k in 2: _slot("key", a, k, Rect2(x + 152 + k * 101, y + 2, 97, 27))
		i += 1
	btn(Rect2(ox, 314, 150, 26), "RESET KEYS", func(): Pad.reset("key"); live.reload(), 11, Color("3a2a66"))
func _touch(R: float, ox: float) -> void:
	var o: Dictionary = live.c.opt; var q: Array = live.c.touch[t_sel]
	tx(R * .5, 60, "DRAG A BUTTON TO MOVE IT", 12, Color("cfd6ff"), 1)
	var x := R * .5 - 130.0
	for w in [["THIS BUTTON", 70.0, func(d): q[2] = clampf(float(q[2]) + d * .1, .6, 1.8), "%d%%" % int(round(float(q[2]) * 100.0))], ["ALL BUTTONS", 102.0, func(d): o.size = clampf(float(o.size) + d * .05, .7, 1.4), "%d%%" % int(round(float(o.size) * 100.0))], ["OPACITY", 134.0, func(d): o.op = clampf(float(o.op) + d * .05, .1, 1.0), "%d%%" % int(round(float(o.op) * 100.0))]]:
		var y: float = w[1]; var fn: Callable = w[2]; tx(x, y + 19, w[0], 13, Color.WHITE); btn(Rect2(x + 118, y, 34, 27), "-", func(): fn.call(-1.0), 16); tx(x + 184, y + 19, w[3], 14, Color("ffcf3a"), 1); btn(Rect2(x + 216, y, 34, 27), "+", func(): fn.call(1.0), 16)
	btn(Rect2(R * .5 - 75, 168, 150, 26), "RESET LAYOUT", func(): Pad.reset("touch"); live.reload(), 11, Color("3a2a66"))
	draw_touch(R, t_sel)
func draw_touch(R: float, edit: String) -> void:
	var S = load("res://scripts/fight/touch_art.gd"); S.paint(m, live, R, edit, 1.0, font)
func _opts(ox: float) -> void:
	var o: Dictionary = live.c.opt; var y := 58.0
	var rows := [["SMASH ATTACKS", "smash_mode", [["full", "STICK + ATTACK"], ["flick", "FLICK + ATTACK"], ["off", "OWN BUTTON"]], "How an attack turns into a smash"], ["RIGHT STICK", "rstick", [["smash", "SMASH"], ["attack", "ATTACK"], ["off", "OFF"]], "Push further = the smash reaches further"], ["STICKS", "swap", [[false, "LEFT MOVES"], [true, "RIGHT MOVES"]], ""], ["TAP UP TO JUMP", "tapjump", [[false, "OFF"], [true, "ON"]], ""], ["RUMBLE", "rumble", [[true, "ON"], [false, "OFF"]], ""]]
	for w in rows:
		m.draw_rect(Rect2(ox, y, 520, 44), Color(1, 1, 1, .045)); tx(ox + 10, y + (20 if w[3] != "" else 27), w[0], 14, Color.WHITE); m.draw_string(ThemeDB.fallback_font, Vector2(ox + 10, y + 36), w[3], HORIZONTAL_ALIGNMENT_LEFT, 200, 8, Color("9aa3c7")); var n: int = w[2].size(); var bw := 300.0 / n; var k := 0; var key: String = w[1]
		for v in w[2]: var val = v[0]; btn(Rect2(ox + 214 + k * bw, y + 6, bw - 5, 32), v[1], func(): o[key] = val, 11 if n > 2 else 12, Color("231d3c"), typeof(o[key]) == typeof(val) and o[key] == val); k += 1
		y += 49.0
	tx(ox + 10, 326, "DEAD ZONE", 14, Color.WHITE); btn(Rect2(ox + 214, 308, 40, 28), "-", func(): o.dead = clampf(float(o.dead) - .02, .04, .5), 16); tx(ox + 300, 328, "%d%%" % int(round(float(o.dead) * 100.0)), 15, Color("ffcf3a"), 1); btn(Rect2(ox + 346, 308, 40, 28), "+", func(): o.dead = clampf(float(o.dead) + .02, .04, .5), 16); btn(Rect2(ox + 414, 308, 100, 28), "DEFAULTS", func(): Pad.reset("opt"); live.reload(), 11, Color("3a2a66"))
	# what the stick is really doing
	live.feed(preload("res://scripts/fight/fighter.gd").Cmd.new()); var c := Vector2(ox + 634, 160)
	m.draw_circle(c, 74, Color(0, 0, 0, .45)); m.draw_arc(c, 74, 0, TAU, 60, Color(1, 1, 1, .5), 1.5, true); m.draw_circle(c, 74.0 * float(o.dead), Color(1, 1, 1, .10)); m.draw_arc(c, 74 * (float(o.dead) + .55 * (.94 - float(o.dead))), 0, TAU, 60, Color(1, .35, .3, .7), 1.5, true)
	var raw := Vector2(live.axes.get(0, 0.0), live.axes.get(1, 0.0)); if o.swap: raw = Vector2(live.axes.get(2, 0.0), live.axes.get(3, 0.0))
	m.draw_circle(c + raw.limit_length(1.0) * 74.0, 9, Color("ffcf3a")); tx(c.x, 256, "STICK TEST", 13, Color.WHITE, 1); tx(c.x, 274, "past the red ring: attack = smash", 10, Color("ff9a90"), 1)
