extends RefCounted
# Before the fight: who plays, with what, as whom, and against whom. The mode is a row of tabs at the top; under it the fighters are a row of
# portrait tiles. Every human player has a real 2D moving hand cursor (analog stick, WASD/arrows, D-pad, mouse, or touch): hovering a portrait
# previews that fighter; pressing Select (A / Enter / click) locks the cursor on that character; pressing Back (B / Backspace / Esc / right-click)
# deselects and unlocks the cursor so you can pick another one; pressing Start / A again (or tapping FIGHT!) when all humans are locked launches.
const Pad = preload("res://scripts/fight/pad.gd")
const Roster = preload("res://scripts/fight/roster.gd")
const MODES := [["practice", "PRACTICE"], ["coop", "ALL VS JAKE"], ["ffa", "FREE-FOR-ALL"], ["teams", "TEAMS"]]
const TILE_COL := {"hero": Color("ffcf3a"), "jake": Color("ff4a5e"), "patrick": Color("b96bff"), "jeff": Color("ff6fb5"), "mama": Color("5fe06a"), "cannon": Color("a035f2"), "cam": Color("39d0ff")}
const N := Roster.MAX_PLAYERS
const COL_X := [-4.65, -1.55, 1.55, 4.65]
const CURSOR_SPD := 420.0           # px/s for analog stick / held key cursor glide
const DEAD := 0.18
static var quick := false           # the tests go straight in: one player against Jake
static var rematch := false         # they have just fought
static var last := {}               # {mode, seats}: how they sat then
static func seat(who: String, dev: int, team := 0) -> Dictionary: return {"who": who, "dev": dev, "team": team, "ready": false}
var L
var mode := "practice"
var seats: Array = [null, null, null, null]      # each null or a seat()
var models: Array = [null, null, null, null]
var stick_vec := {}                 # source -> Vector2 (live analog stick)
var keys_held := {}                 # keycode -> bool (live keyboard movement)
var tapped: Array = []              # [Rect2, Callable]: what a finger can press, made as it is drawn
var tiles_hit: Array = []           # [Rect2, who]: the portrait tiles, for cursor & finger
var mode_hit: Array = []            # [Rect2, mode_key]: the mode tabs at the top
var note := ""
var note_t := 0.0
var t := 0.0
var portraits := {}                 # who -> Texture2D (or null until loaded)
var hand_pos := [Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999)]
var hand_x := [NAN, NAN, NAN, NAN]  # synced to hand_pos[i].x for layout/QA
var hand_tile := [-1, -1, -1, -1]   # which portrait tile the cursor currently hovers (-1 if none)
var hand_pop := [0.0, 0.0, 0.0, 0.0]
var _tile_cx: Array = []            # centre x of each fighter's tile, in tile order (Roster.LIST keys)
var _tile_w := 122.0
var _tile_y := 70.0
var _tile_h := 140.0
var _rw := 772.0
var _rh := 360.0
var drag_id := -1
var drag_seat := -1
var live_models := false              # only true when qa _portraits() needs 3D rigs in the lobby; normal tile select skips heavy GLB reloads

func open(level) -> void:
	L = level; L.phase = "lobby"
	if last and rematch: mode = last.mode; for i in N: seats[i] = last.seats[i]; if seats[i]: seats[i].ready = false
	if humans().is_empty(): seats[0] = seat("hero", Pad.ANY)
	stick_vec = {}; keys_held = {}
	hand_pos = [Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999)]
	hand_x = [NAN, NAN, NAN, NAN]; hand_tile = [-1, -1, -1, -1]; hand_pop = [0.0, 0.0, 0.0, 0.0]
	for who in Roster.LIST: _portrait(who)      # warm 2D portrait textures once so hovering never hitches
	_layout(L.m._right())
	for i in N:
		_stand(i)
		if seats[i] and seats[i].dev != Pad.CPU: _place_hand_on_who(i)
func jakes() -> bool: return mode in ["practice", "coop"]      # everybody on one side, Jake on the other
func humans() -> Array: return seats.filter(func(q): return q != null and q.dev != Pad.CPU)
func cpus() -> Array: return seats.filter(func(q): return q != null and q.dev == Pad.CPU)
func all_locked() -> bool:
	var h := humans()
	return not h.is_empty() and not h.any(func(q): return not q.ready)

func _place_hand_on_who(i: int) -> void:
	var keys: Array = Roster.LIST.keys()
	if seats[i] == null or _tile_cx.size() != keys.size(): return
	var ti: int = maxi(0, keys.find(seats[i].who))
	hand_pos[i] = Vector2(float(_tile_cx[ti]), _tile_y + _tile_h * .55)
	hand_x[i] = hand_pos[i].x; hand_tile[i] = ti

func _key_vec() -> Vector2:
	var x := float(keys_held.get(KEY_D, false) or keys_held.get(KEY_RIGHT, false)) - float(keys_held.get(KEY_A, false) or keys_held.get(KEY_LEFT, false))
	var y := float(keys_held.get(KEY_S, false) or keys_held.get(KEY_DOWN, false)) - float(keys_held.get(KEY_W, false) or keys_held.get(KEY_UP, false))
	var v := Vector2(x, y)
	return v.normalized() if v.length() > 1.0 else v

func _move_cursor_to(i: int, p: Vector2) -> void:
	if seats[i] == null or seats[i].dev == Pad.CPU or seats[i].ready: return
	hand_pos[i] = Vector2(clampf(p.x, 14.0, _rw - 14.0), clampf(p.y, 14.0, _rh - 14.0))
	hand_x[i] = hand_pos[i].x
	_sync_hover(i)

func _sync_hover(i: int) -> void:
	if seats[i] == null or seats[i].dev == Pad.CPU: return
	var keys: Array = Roster.LIST.keys()
	var who := _tile_who(hand_pos[i])
	var ti: int = keys.find(who) if who != "" else -1
	if ti != hand_tile[i]:
		if ti >= 0 and hand_tile[i] >= 0: hand_pop[i] = maxf(hand_pop[i], 0.55)
		hand_tile[i] = ti
	if not seats[i].ready and who != "" and who != seats[i].who:
		if not (jakes() and not Roster.of(who).coop):
			seats[i].who = who; hand_pop[i] = maxf(hand_pop[i], 0.7); L.sfx("click", null, .55); _stand(i)

func tick(dt: float) -> void:
	t += dt; note_t -= dt
	for i in N:
		if hand_pop[i] > 0.0: hand_pop[i] = maxf(0.0, hand_pop[i] - dt * 4.5)
	var keys: Array = Roster.LIST.keys()
	if _tile_cx.size() != keys.size(): return
	for i in N:
		if seats[i] == null or seats[i].dev == Pad.CPU:
			hand_tile[i] = -1; hand_x[i] = NAN; continue
		if is_nan(hand_x[i]) or hand_pos[i].x < -100.0:
			_place_hand_on_who(i)
		if seats[i].ready:
			# locked onto the chosen portrait: smoothly settle on its tile and ignore movement
			var ti: int = keys.find(seats[i].who)
			if ti >= 0:
				hand_tile[i] = ti
				var target := Vector2(float(_tile_cx[ti]), _tile_y + _tile_h * .55)
				hand_pos[i] = hand_pos[i].lerp(target, 1.0 - exp(-dt * 18.0))
				hand_x[i] = hand_pos[i].x
			continue
		var v := Vector2.ZERO
		var dev: int = seats[i].dev
		if dev >= 0:
			v = stick_vec.get(dev, Vector2.ZERO)
		else:
			v = _key_vec()
			if dev == Pad.ANY:
				for sv in stick_vec.values():
					if (sv as Vector2).length() > v.length(): v = sv
		if v.length() > DEAD:
			var mag := clampf((v.length() - DEAD) / (1.0 - DEAD), 0.0, 1.0)
			_move_cursor_to(i, hand_pos[i] + v.normalized() * mag * CURSOR_SPD * dt)
		else:
			hand_x[i] = hand_pos[i].x

func _say(s: String) -> void: note = s; note_t = 2.5
func _find(src: int) -> int:
	for i in N: if seats[i] and seats[i].dev == src: return i
	return -1

# ---------------------------------------------------------------- the ones standing there
func _stand(i: int) -> void:
	if models[i]: L.fighters.erase(models[i]); models[i].queue_free(); models[i] = null
	if seats[i] == null: return
	if jakes() and not Roster.of(seats[i].who).coop: seats[i].who = Roster.names(true)[0]
	seats[i]["seat"] = i; seats[i]["skin"] = _skin(i)
	if not live_models: return
	var b = L.enlist(seats[i], i); models[i] = b; L.fighters.append(b)
	b.pos = Vector2(COL_X[i], 0); b.face = 1; b.front = 1.0; b.yaw = .28; b.act("scene", "idle"); b.cf = i * 7.0
	L.fx.ring(b._mid(), 1.8, Roster.COL[i])

func _skin(i: int) -> int:
	if mode == "teams": return Roster.TEAM_SKIN[seats[i].team]
	return Roster.TWIN_SKIN if i == 0 and jakes() and seats[i].who == Roster.BOSS else i
func _dress() -> void:
	for i in N:
		if seats[i] == null: continue
		var sk := _skin(i); seats[i]["skin"] = sk
		if models[i] and models[i].skin != sk: models[i].skin = sk; models[i].rig.outfit(sk)

# ---------------------------------------------------------------- what they can do
func join(src: int) -> void:
	var i := seats.find(null)
	if i < 0:      # a computer gives up its place
		for k in N: if seats[k].dev == Pad.CPU: i = k
	if i < 0: _say("FOUR PLAYERS IS FULL"); return
	hand_x[i] = NAN; hand_tile[i] = -1; hand_pos[i] = Vector2(-999, -999)
	seats[i] = seat("hero" if jakes() else Roster.names()[i % Roster.names().size()], src, i % 2); L.sfx("respawn"); _stand(i); _place_hand_on_who(i)
func leave(i: int) -> void: seats[i] = null; hand_x[i] = NAN; hand_tile[i] = -1; hand_pos[i] = Vector2(-999, -999); L.sfx("fall_out", null, .6); _stand(i)
func add_cpu() -> void:
	if jakes(): _say("JAKE IS THE COMPUTER'S FIGHTER HERE"); return
	var i := seats.find(null)
	if i < 0: for k in N: if seats[k].dev == Pad.CPU: leave(k)
	if i < 0: return
	seats[i] = seat("jake" if i % 2 else "hero", Pad.CPU, i % 2); L.sfx("respawn"); _stand(i)
func swap(i: int, d: int) -> void:
	if seats[i] == null or seats[i].ready: return
	var to := Roster.next(seats[i].who, d, jakes())
	if to == seats[i].who: _say("ONLY ONE FIGHTER TO CHOOSE HERE SO FAR"); return
	seats[i].who = to; L.sfx("click"); _stand(i)
	if seats[i].dev != Pad.CPU: _place_hand_on_who(i); hand_pop[i] = 1.0
# move cursor onto a tile and preview that fighter (does not lock yet; call select() or click-lock to lock)
func pick(i: int, who: String) -> void:
	if seats[i] == null or seats[i].ready: return
	if jakes() and not Roster.of(who).coop: _say("JAKE IS WHO YOU FIGHT HERE"); L.sfx("fall_out", null, .5); return
	var keys: Array = Roster.LIST.keys()
	var ti: int = keys.find(who)
	if ti >= 0 and ti < _tile_cx.size():
		hand_pos[i] = Vector2(float(_tile_cx[ti]), _tile_y + _tile_h * .55)
		hand_x[i] = hand_pos[i].x; hand_tile[i] = ti
	if who == seats[i].who: hand_pop[i] = 1.0; return
	seats[i].who = who; hand_pop[i] = 1.0; L.sfx("click"); _stand(i)
func team(i: int) -> void:
	if mode == "teams" and not seats[i].ready: seats[i].team = 1 - int(seats[i].team); L.sfx("click"); _dress()
func set_mode(k: String) -> void:
	if k == mode: return
	mode = k; L.sfx("click"); for q in seats: if q: q.ready = false
	if jakes(): for i in N: if seats[i] and seats[i].dev == Pad.CPU: leave(i)
	for i in N:
		if seats[i] and jakes() and not Roster.of(seats[i].who).coop: _stand(i); _place_hand_on_who(i)
	_dress()
	if not jakes() and humans().size() == 1 and cpus().is_empty(): add_cpu()
func _turn_mode(d: int) -> void:
	var i := 0
	for k in MODES.size(): if MODES[k][0] == mode: i = k
	set_mode(MODES[posmod(i + d, MODES.size())][0])
func _finger(i: int) -> void:      # his READY / FIGHT / DESELECT button, pressed on the screen
	if seats[i] == null: return
	if seats[i].dev == Pad.ANY and humans().size() > 1: seats[i].dev = Pad.LOCAL
	if seats[i].ready:
		if all_locked(): try_start()
		else: deselect(i)
	else:
		lock_seat(i)
func lock_seat(i: int) -> void:
	if seats[i] == null or seats[i].ready: return
	seats[i].ready = true; hand_pop[i] = 1.0; _place_hand_on_who(i); L.sfx("count")
func deselect(i: int) -> void:
	if seats[i] == null or not seats[i].ready: return
	seats[i].ready = false; hand_pop[i] = 0.8; L.sfx("click")
func select_at_cursor(i: int) -> void:
	if seats[i] == null: return
	if seats[i].ready:
		if all_locked(): try_start()
		return
	var mk := _mode_at(hand_pos[i])
	if mk != "": set_mode(mk); return
	var who := _tile_who(hand_pos[i])
	if who != "":
		if jakes() and not Roster.of(who).coop: _say("JAKE IS WHO YOU FIGHT HERE"); L.sfx("fall_out", null, .5); return
		if seats[i].who != who: seats[i].who = who; _stand(i)
		lock_seat(i)
		return
	# if cursor is over a bottom button, activate it
	for q in tapped:
		if (q[0] as Rect2).has_point(hand_pos[i]): (q[1] as Callable).call(); return
	_say("MOVE THE HAND OVER A FIGHTER TO SELECT"); L.sfx("fall_out", null, .4)
func ready(i: int) -> void:
	if seats[i] == null: return
	if seats[i].ready:
		if all_locked(): try_start()
		else: deselect(i)
	else:
		select_at_cursor(i)
func try_start() -> void:
	if humans().any(func(q): return not q.ready): return
	var why := ""; var all := seats.filter(func(q): return q != null)
	if not jakes() and all.size() < 2: why = "NOBODY TO FIGHT: ADD A COMPUTER OR ANOTHER PLAYER"
	elif mode == "teams" and all.all(func(q): return q.team == all[0].team): why = "BOTH TEAMS NEED SOMEBODY"
	if why: _say(why); for q in humans(): q.ready = false
	else: go()
func go() -> void:
	last = {"mode": mode, "seats": seats.duplicate()}; var them := []; var ready_ := []
	for i in N: if seats[i]: them.append(seats[i]); ready_.append(models[i])
	var h := humans()
	if h.size() == 1: h[0].dev = Pad.ANY      # alone he may pick up whatever he likes
	L.sfx("go"); L.begin(mode, them, ready_)

# ---------------------------------------------------------------- input
func input(e: InputEvent) -> void:
	if t < .25: return      # the press that opened this
	var src := Pad.source(e); var do := ""
	if e is InputEventJoypadButton and e.pressed:
		do = {JOY_BUTTON_A: "ok", JOY_BUTTON_START: "start", JOY_BUTTON_B: "back", JOY_BUTTON_X: "swapcpu", JOY_BUTTON_Y: "cpu", JOY_BUTTON_LEFT_SHOULDER: "mode-", JOY_BUTTON_RIGHT_SHOULDER: "mode+",
			JOY_BUTTON_DPAD_LEFT: "left", JOY_BUTTON_DPAD_RIGHT: "right", JOY_BUTTON_DPAD_UP: "up", JOY_BUTTON_DPAD_DOWN: "up"}.get(e.button_index, "")
	elif e is InputEventJoypadMotion and e.axis <= 1:
		var v: Vector2 = stick_vec.get(src, Vector2.ZERO)
		if e.axis == 0: v.x = e.axis_value
		else: v.y = e.axis_value
		stick_vec[src] = v
		# claim Pad.ANY seat on first stick deflection so P1 can move the hand immediately
		if v.length() > 0.35 and _find(src) < 0:
			var free := _find(Pad.ANY)
			if free >= 0: seats[free].dev = src
		return
	elif e is InputEventKey and not e.echo:
		if e.keycode in [KEY_A, KEY_LEFT, KEY_D, KEY_RIGHT, KEY_W, KEY_UP, KEY_S, KEY_DOWN]:
			keys_held[e.keycode] = e.pressed
			if e.pressed and _find(src) < 0:
				var free := _find(Pad.ANY)
				if free >= 0: seats[free].dev = src
			return
		if e.pressed:
			do = {KEY_ENTER: "ok", KEY_SPACE: "ok", KEY_J: "ok", KEY_BACKSPACE: "back", KEY_ESCAPE: "back", KEY_C: "cpu", KEY_X: "swapcpu", KEY_Q: "mode-", KEY_E: "mode+"}.get(e.keycode, "")
	if do: act(src, do)
func act(src: int, do: String) -> void:
	var i := _find(src)
	if i < 0:
		var free := _find(Pad.ANY)      # the first to press anything is player 1
		if free >= 0: seats[free].dev = src; i = free
		elif do in ["ok", "start"]: join(src); return
		else: return
	match do:
		"ok": select_at_cursor(i)
		"start":
			if all_locked(): try_start()
			else: select_at_cursor(i)
		"back":
			if seats[i].ready: deselect(i)
			elif humans().size() > 1: leave(i)
			else: L.m._back_to_map.call_deferred()
		"left": swap(i, -1)
		"right": swap(i, 1)
		"up": team(i)
		"cpu": add_cpu()
		"swapcpu": for k in range(N - 1, -1, -1): if seats[k] and seats[k].dev == Pad.CPU: swap(k, 1); return
		"mode-": _turn_mode(-1)
		"mode+": _turn_mode(1)
func hover_mouse(pos: Vector2) -> void:
	var i := touch_seat()
	if i >= 0: _move_cursor_to(i, pos)
func right_click() -> void:
	for dev in [Pad.LOCAL, Pad.ANY]:
		for i in N:
			if seats[i] and seats[i].dev == dev and seats[i].ready:
				deselect(i); return
func tap(p: Vector2) -> void:
	for q in tapped: if (q[0] as Rect2).has_point(p): (q[1] as Callable).call(); return
# the hand on the touch screen / mouse: the screen's own player (or the first pad-less one) still choosing
func touch_seat() -> int:
	for dev in [Pad.LOCAL, Pad.ANY]:
		for i in N:
			if seats[i] and seats[i].dev == dev and not seats[i].ready: return i
	return -1
func _fit(s: String, size: int, room: float) -> int:      # a long name is set smaller, not spilled over the next tile
	var w: float = L.font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	return size if w <= room else maxi(8, int(size * room / w))
func _tile_who(p: Vector2) -> String:
	for q in tiles_hit:
		if (q[0] as Rect2).has_point(p): return q[1]
	return ""
func _mode_at(p: Vector2) -> String:
	for q in mode_hit:
		if (q[0] as Rect2).has_point(p): return q[1]
	return ""
# a finger / click: press on a button taps it, press / drag on portraits moves the cursor & previews, releasing on a portrait locks it!
func touch(e: InputEvent, pos: Vector2) -> void:
	if e is InputEventScreenTouch:
		if e.pressed:
			drag_id = e.index; drag_seat = touch_seat(); var who := _tile_who(pos)
			if who != "":
				if drag_seat >= 0: _move_cursor_to(drag_seat, pos); hand_pop[drag_seat] = 1.0
				return
			drag_seat = -1; tap(pos)
		elif e.index == drag_id:
			if drag_seat >= 0 and seats[drag_seat] and not seats[drag_seat].ready:
				var who := _tile_who(hand_pos[drag_seat])
				if who != "" and not (jakes() and not Roster.of(who).coop):
					lock_seat(drag_seat)
			drag_id = -1; drag_seat = -1
	elif e is InputEventScreenDrag and e.index == drag_id and drag_seat >= 0:
		_move_cursor_to(drag_seat, pos)
func unplugged(dev: int) -> void: var i := _find(dev); if i >= 0: leave(i)

# ---------------------------------------------------------------- picture
func _box(r: Rect2, c: Color, edge := Color.TRANSPARENT) -> void:
	var k := 7.0; var m = L.m; m.draw_colored_polygon(PackedVector2Array([r.position + Vector2(k, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(k, 0), Vector2(r.position.x, r.end.y)]), c)
	if edge.a > 0.0: m.draw_line(Vector2(r.position.x, r.end.y), r.end - Vector2(k, 0), edge, 2.5)
func _press(r: Rect2, f: Callable) -> void: tapped.append([r.grow(5.0), f])
func _layout(R: float) -> void:
	_rw = R
	var n := Roster.LIST.size(); var gap := 10.0
	_tile_w = clampf((minf(R - 40.0, 650.0) - gap * (n - 1)) / n, 70.0, 122.0)
	_tile_y = 70.0; _tile_h = 140.0
	var total: float = _tile_w * n + gap * (n - 1)
	_tile_cx.clear(); tiles_hit.clear(); mode_hit.clear()
	var keys: Array = Roster.LIST.keys()
	for k in n:
		var cx: float = R * .5 - total * .5 + _tile_w * .5 + k * (_tile_w + gap)
		_tile_cx.append(cx)
		tiles_hit.append([Rect2(cx - _tile_w * .5, _tile_y, _tile_w, _tile_h).grow(3.0), keys[k]])
	var mw := 124.0; var mx0 := R * .5 - mw * 2.0 - 12.0
	for i in MODES.size():
		mode_hit.append([Rect2(mx0 + i * (mw + 8.0), 8, mw, 28).grow(3.0), MODES[i][0]])
func _portrait(who: String) -> Texture2D:
	if not portraits.has(who):
		var p := "res://art/fight/portraits/%s.png" % who
		portraits[who] = load(p) as Texture2D if ResourceLoader.exists(p) else null
	return portraits[who]
static func _slant(r: Rect2, k := 7.0) -> PackedVector2Array:
	return PackedVector2Array([r.position + Vector2(k, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(k, 0), Vector2(r.position.x, r.end.y)])
func _limb(a: Vector2, b: Vector2, w: float, c: Color) -> void:
	var m = L.m; m.draw_line(a, b, c, w, true); m.draw_circle(a, w * .5, c); m.draw_circle(b, w * .5, c)
# pointing glove (unlocked cursor) or closed clenched glove (locked cursor): tip p is the cursor hotspot
func _hand_shape(p: Vector2, s: float, fill: Color, cuff: Color, outline: bool, locked: bool) -> void:
	var o := 1.7 if outline else 0.0
	if locked:
		L.m.draw_circle(p + Vector2(1.0, 13.0) * s, (8.6 + o) * s, fill)                                  # clenched fist
		for k in 4: L.m.draw_circle(p + Vector2(-4.5 + k * 3.8, 7.5 + (k % 2) * 1.2) * s, (3.2 + o) * s, fill)
		_limb(p + Vector2(-5.5, 13.5) * s, p + Vector2(-1.0, 11.0) * s, (4.4 + o * 2.0) * s, fill)        # thumb tucked over
		_limb(p + Vector2(1.0, 22.0) * s, p + Vector2(1.2, 28.0) * s, (13.6 + o * 2.0) * s, fill if outline else cuff)
	else:
		_limb(p + Vector2(0, 2.0) * s, p + Vector2(1.2, 12.5) * s, (5.0 + o * 2.0) * s, fill)            # index finger
		L.m.draw_circle(p + Vector2(2.6, 21.0) * s, (7.6 + o) * s, fill)                                  # palm
		L.m.draw_circle(p + Vector2(7.0, 15.4) * s, (3.9 + o) * s, fill)                                  # curled fingers
		L.m.draw_circle(p + Vector2(9.8, 18.6) * s, (3.7 + o) * s, fill)
		L.m.draw_circle(p + Vector2(10.2, 22.4) * s, (3.4 + o) * s, fill)
		_limb(p + Vector2(-3.0, 21.5) * s, p + Vector2(-8.0, 16.5) * s, (4.8 + o * 2.0) * s, fill)        # thumb
		_limb(p + Vector2(2.0, 30.0) * s, p + Vector2(2.2, 36.5) * s, (14.0 + o * 2.0) * s, fill if outline else cuff)
func _hand(p: Vector2, col: Color, s := 1.0, pop := 0.0, locked := false, tag := "") -> void:
	var m = L.m
	p.y += sin(clampf(pop, 0.0, 1.0) * PI) * 4.5 * s
	if locked:
		# locked token ring under the clenched hand
		m.draw_circle(p + Vector2(1.0, 12.0) * s, 16.0 * s, Color(col.r, col.g, col.b, .28))
		m.draw_arc(p + Vector2(1.0, 12.0) * s, 16.0 * s, 0.0, TAU, 24, col, 2.5, true)
	_hand_shape(p + Vector2(1.6, 2.4) * s, s, Color(0, 0, 0, .34), Color(0, 0, 0, .34), false, locked)
	_hand_shape(p, s, Color(.06, .02, .10), col, true, locked)
	_hand_shape(p, s, Color(.99, .97, .93), col, false, locked)
	if not locked:
		m.draw_line(p + Vector2(5.8, 15.0) * s, p + Vector2(5.6, 22.0) * s, Color(.60, .55, .60, .8), 1.2 * s, true)
		m.draw_line(p + Vector2(8.3, 17.6) * s, p + Vector2(8.0, 23.2) * s, Color(.60, .55, .60, .8), 1.2 * s, true)
	if tag != "":
		L.txt(p + Vector2(2.0, 26.5 if locked else 35.0) * s, tag, 9, Color(.06, .02, .10), 1, 0)
func _hands() -> void:
	for s in N:
		if seats[s] == null or seats[s].dev == Pad.CPU: continue
		if is_nan(hand_x[s]) or hand_pos[s].x < -100.0: _place_hand_on_who(s)
		var col: Color = Roster.TEAM[seats[s].team] if mode == "teams" else Roster.COL[s]
		var locked: bool = bool(seats[s].ready)
		var bob := 0.0 if locked else sin(t * 3.8 + s * 1.7) * 1.5
		_hand(hand_pos[s] + Vector2(0.0, bob), col, 0.94, hand_pop[s], locked, "P%d" % (s + 1))
# one portrait tile: tinted body, the face, the nameplate, the badges of who stands on it; dimmed with a padlock if the mode does not allow him
func _tile(k: int, who: String, r: Rect2) -> void:
	var m = L.m; var accent: Color = TILE_COL.get(who, Color(String(Roster.of(who).get("col", "ffcf3a"))))
	var open_: bool = not (jakes() and not Roster.of(who).coop)
	var sacks: Array = []
	var has_locked := false
	for s in N:
		if seats[s] and seats[s].who == who:
			sacks.append(s)
			if seats[s].ready: has_locked = true
	var hot: bool = not sacks.is_empty(); var kk := 7.0
	var rr := Rect2(r.position.x, r.position.y - (4.0 if hot else 0.0), r.size.x, r.size.y)
	if hot:
		m.draw_colored_polygon(_slant(rr.grow(5.0), kk), Color(accent.r, accent.g, accent.b, .28 if has_locked else .18 + .08 * sin(t * 5.0 + k)))
	m.draw_colored_polygon(_slant(Rect2(rr.position + Vector2(2.5, 4.5), rr.size), kk), Color(0, 0, 0, .42))
	var base: Color = Color(accent.r * .34 + .03, accent.g * .34 + .02, accent.b * .34 + .06, 1.0) if open_ else Color(.13, .11, .17, 1.0)
	m.draw_colored_polygon(_slant(rr, kk), base)
	var ps: float = rr.size.x - 10.0; var p0 := Vector2(rr.position.x + 5.0, rr.position.y + 5.0)
	var tex := _portrait(who)
	if tex: m.draw_texture_rect(tex, Rect2(p0.x, p0.y, ps, ps), false, Color(1, 1, 1, 1) if open_ else Color(.42, .42, .50, 1))
	else:
		m.draw_rect(Rect2(p0.x, p0.y, ps, ps), Color(.08, .04, .14, 1)); L.txt(Vector2(p0.x + ps * .5, p0.y + ps * .68), Roster.of(who).name.left(1), int(ps * .55), Color(accent, .75 if open_ else .25), 1, 0)
	# nameplate
	var ny: float = p0.y + ps + 2.0
	m.draw_rect(Rect2(rr.position.x + 3.0, ny, rr.size.x - 6.0, rr.end.y - ny - 2.0), Color(.03, .01, .07, .58))
	L.txt(Vector2(rr.position.x + rr.size.x * .5, ny + 16.0), Roster.of(who).name, _fit(Roster.of(who).name, 14, rr.size.x - 8.0), Color(1, 1, 1, .96) if open_ else Color(1, 1, 1, .38), 1, 4)
	# outline
	var edge: Color = (Color("5fe06a") if has_locked else (accent.lerp(Color.WHITE, .35) if hot else Color(accent, .55))) if open_ else Color(.45, .42, .5, .55)
	var pts := _slant(rr, kk); pts.append(pts[0]); m.draw_polyline(pts, edge, 3.5 if has_locked else (3.0 if hot else 2.0), true)
	if not open_:
		var cc := p0 + Vector2(ps * .5, ps * .46)
		m.draw_rect(Rect2(p0.x, p0.y, ps, ps), Color(.04, .02, .08, .46))
		m.draw_rect(Rect2(cc.x - 9.0, cc.y - 1.0, 18.0, 14.0), Color(.90, .88, .92, .92))
		m.draw_arc(cc + Vector2(0, -2.0), 6.5, PI, TAU, 12, Color(.90, .88, .92, .92), 2.6, true)
		m.draw_circle(cc + Vector2(0, 5.5), 1.8, Color(.15, .10, .20))
	# the seats that took him: little tags in their colour
	for j in sacks.size():
		var s: int = sacks[j]; var q: Dictionary = seats[s]
		var col: Color = Roster.TEAM[q.team] if mode == "teams" else Roster.COL[s]
		var label: String = "CPU" if q.dev == Pad.CPU else ("P%d OK" % (s + 1) if q.ready else "P%d" % (s + 1))
		var bw: float = (36.0 if q.ready else (30.0 if label == "CPU" else 23.0)); var bx: float = rr.position.x + 6.0 + j * 30.0; var by: float = rr.position.y + 7.0
		m.draw_rect(Rect2(bx - 1.0, by - 1.0, bw + 2.0, 14.0), Color(.04, .02, .08, .85))
		m.draw_rect(Rect2(bx + 1.0, by, bw - 2.0, 12.0), Color("5fe06a") if q.ready else col)
		L.txt(Vector2(bx + bw * .5, by + 9.5), label, 10, Color(.07, .03, .12), 1, 0)
func draw(R: float, H: float) -> void:
	tapped = []; _rw = R; _rh = H; _layout(R)
	var m = L.m
	var touch: bool = DisplayServer.is_touchscreen_available() and Input.get_connected_joypads().is_empty()
	# the select screen: a dark hall behind the mode tabs, a purple band of light for the tiles
	m.draw_rect(Rect2(0, 62, R, H - 62), Color(.045, .015, .105, .93))
	m.draw_rect(Rect2(0, 0, R, 62), Color(.04, .01, .09, .72))
	for k in 3: m.draw_rect(Rect2(0, _tile_y - 8.0 + k * 4.0, R, 4.0), Color(.36, .18, .62, .07 + k * .035))
	m.draw_rect(Rect2(0, _tile_y - 8.0, R, _tile_h + 16.0), Color(.28, .12, .52, .16))
	var w := 124.0; var x0 := R * .5 - w * 2.0 - 12.0
	for i in MODES.size():
		var r := Rect2(x0 + i * (w + 8.0), 8, w, 28); var on: bool = MODES[i][0] == mode; var k: String = MODES[i][0]
		_box(r, Color("ffcf3a") if on else Color(.18, .10, .30, .9)); L.txt(r.get_center() + Vector2(0, 7), MODES[i][1], 18, Color(.10, .03, .14) if on else Color(1, 1, 1, .8), 1, 0); _press(r, set_mode.bind(k))
	L.txt(Vector2(x0 - 22, 28), "LB", 13, Color(1, 1, 1, .7), 1, 3); L.txt(Vector2(R - x0 + 22, 28), "RB", 13, Color(1, 1, 1, .7), 1, 3)
	var what: String = {"practice": "ENDLESS LIVES, AND A JAKE WHO ONLY STANDS THERE", "coop": "EVERYBODY AGAINST JAKE. HE GETS TOUGHER WITH EACH EXTRA PLAYER", "ffa": "EVERYBODY AGAINST EVERYBODY. LAST ONE STANDING WINS", "teams": "RED AGAINST BLUE. PUSH UP OR DOWN TO CHANGE SIDES"}[mode]
	L.txt(Vector2(R * .5, 54), note if note_t > 0.0 else what, 13, Color("ff8a6a") if note_t > 0.0 else Color(1, .9, .6), 1, 4)
	# the portrait tiles
	var keys: Array = Roster.LIST.keys()
	for k in keys.size():
		var who: String = keys[k]
		var r := Rect2(float(_tile_cx[k]) - _tile_w * .5, _tile_y, _tile_w, _tile_h)
		_tile(k, who, r)
	# ready-to-fight banner when all human cursors are locked
	if all_locked():
		var bw := minf(R - 60.0, 440.0); var br_go := Rect2(R * .5 - bw * .5, _tile_y + _tile_h + 14.0, bw, 34.0)
		var pulse := .82 + .18 * sin(t * 7.0)
		_box(br_go, Color("5fe06a").lerp(Color("ffcf3a"), 1.0 - pulse), Color.WHITE)
		L.txt(br_go.get_center() + Vector2(0, 7), "TAP TO FIGHT!   (B: DESELECT)" if touch else "READY TO FIGHT!   A / START: GO     B: DESELECT", 16, Color(.05, .02, .10), 1, 0)
		_press(br_go, try_start)
	# the seats along the bottom
	for i in N:
		var x: float = L.to_screen(Vector2(COL_X[i], 0), R).x; var c: Color = Roster.COL[i]; var q = seats[i]; var y := H - 84.0; var hw: float = minf(82.0, (L.to_screen(Vector2(COL_X[1], 0), R).x - L.to_screen(Vector2(COL_X[0], 0), R).x) * .5 - 7.0)
		if q == null:
			var dim := Color(1, 1, 1, .45 + .25 * sin(t * 4.0 + i)); L.txt(Vector2(x, y + 18), "PLAYER %d" % (i + 1), 15, Color(c, .8), 1, 4); L.txt(Vector2(x, y + 36), "PRESS A", 13, dim, 1, 4)
			var both: bool = _find(Pad.LOCAL) < 0 and _find(Pad.ANY) < 0 and DisplayServer.is_touchscreen_available()
			if both: var b := Rect2(x - hw, y + 44, hw * (1.0 if not jakes() else 2.0) - 3, 24); _box(b, Color(.18, .10, .30, .9)); L.txt(b.get_center() + Vector2(0, 5), "JOIN", 13, Color.WHITE, 1, 0); _press(b, join.bind(Pad.LOCAL))
			if not jakes(): var b := Rect2(x + 3 if both else x - hw * .6, y + 44, hw - 3 if both else hw * 1.2, 24); _box(b, Color(.18, .10, .30, .9)); L.txt(b.get_center() + Vector2(0, 5), "+ COMPUTER", 12, Color.WHITE, 1, 0); _press(b, add_cpu)
			continue
		var cpu: bool = q.dev == Pad.CPU; var side: Color = Roster.TEAM[q.team] if mode == "teams" else c
		_box(Rect2(x - hw, y, hw * 2.0, 46), Color(.05, .02, .10, .8), Color("5fe06a") if q.ready else side); L.txt(Vector2(x, y + 18), "COMPUTER" if cpu else "PLAYER %d" % (i + 1), 13, side, 1, 3); L.txt(Vector2(x, y + 40), Roster.of(q.who).name, 21, Color.WHITE, 1, 4)
		if mode == "teams": var tr := Rect2(x - hw * .55, y - 26, hw * 1.1, 21); _box(tr, Color(side, .85)); L.txt(tr.get_center() + Vector2(0, 5), Roster.TEAM_NAME[q.team], 12, Color.WHITE, 1, 3); _press(tr, team.bind(i))
		var br := Rect2(x - hw * .7, y + 51, hw * 1.4, 24)
		if cpu: _box(br, Color(.18, .10, .30, .9)); L.txt(br.get_center() + Vector2(0, 5), "REMOVE", 12, Color(1, 1, 1, .8), 1, 0); _press(br, leave.bind(i))
		else:
			var mine: bool = q.dev in [Pad.ANY, Pad.LOCAL]
			if q.ready:
				var half_w: float = hw * .88
				var br_l := Rect2(x - half_w, y + 51, half_w - 2.0, 24)
				var br_r := Rect2(x + 2.0, y + 51, half_w - 2.0, 24)
				_box(br_l, Color(.26, .14, .34, .95)); L.txt(br_l.get_center() + Vector2(0, 5), "BACK" if touch else "B: BACK", 12, Color(1, 1, 1, .9), 1, 0)
				_box(br_r, Color("5fe06a")); L.txt(br_r.get_center() + Vector2(0, 5), "FIGHT!" if all_locked() else "LOCKED", 12, Color(.06, .03, .10), 1, 0)
				if mine: _press(br_l, deselect.bind(i)); _press(br_r, _finger.bind(i))
			else:
				var pulse := .75 + .25 * sin(t * 6.0)
				_box(br, Color(side, pulse)); L.txt(br.get_center() + Vector2(0, 6), "SELECT" if touch else "A: SELECT", 14, Color(.06, .03, .10), 1, 0)
				if mine: _press(br, _finger.bind(i))
	_hands()
	if not touch: L.txt(Vector2(R * .5, H - 3), "STICK / MOUSE: MOVE HAND     A / CLICK: LOCK FIGHTER     B / BACKSPACE: DESELECT     START: FIGHT     LB / RB: MODE     Y: +CPU", 10, Color(1, 1, 1, .6), 1, 2)
