extends RefCounted
# Before the fight: who plays, with what, as whom, and against whom. Every controller that presses A sits down in the next of four places; the keyboard
# and the touch screen are one player between them. They stand on the roof as they choose, and those same fighters then fight.
const Pad = preload("res://scripts/fight/pad.gd")
const Roster = preload("res://scripts/fight/roster.gd")
const MODES := [["practice", "PRACTICE"], ["coop", "ALL VS JAKE"], ["ffa", "FREE-FOR-ALL"], ["teams", "TEAMS"]]
const N := Roster.MAX_PLAYERS
const COL_X := [-4.65, -1.55, 1.55, 4.65]
static var quick := false           # the tests go straight in: one player against Jake
static var rematch := false         # they have just fought
static var last := {}               # {mode, seats}: how they sat then
static func seat(who: String, dev: int, team := 0) -> Dictionary: return {"who": who, "dev": dev, "team": team, "ready": false}
var L
var mode := "practice"
var seats: Array = [null, null, null, null]      # each null or a seat()
var models: Array = [null, null, null, null]
var stick := {}                     # source -> where its stick was
var tapped: Array = []              # [Rect2, Callable]: what a finger can press, made as it is drawn
var note := ""
var note_t := 0.0
var t := 0.0

func open(level) -> void:
	L = level; L.phase = "lobby"
	if last and rematch: mode = last.mode; for i in N: seats[i] = last.seats[i]; if seats[i]: seats[i].ready = false
	if humans().is_empty(): seats[0] = seat("hero", Pad.ANY)
	for i in N: _stand(i)
func jakes() -> bool: return mode in ["practice", "coop"]      # everybody on one side, Jake on the other
func humans() -> Array: return seats.filter(func(q): return q != null and q.dev != Pad.CPU)
func cpus() -> Array: return seats.filter(func(q): return q != null and q.dev == Pad.CPU)
func tick(dt: float) -> void: t += dt; note_t -= dt
func _say(s: String) -> void: note = s; note_t = 2.5
func _find(src: int) -> int:
	for i in N: if seats[i] and seats[i].dev == src: return i
	return -1

# ---------------------------------------------------------------- the ones standing there
func _stand(i: int) -> void:
	if models[i]: L.fighters.erase(models[i]); models[i].queue_free(); models[i] = null
	if seats[i] == null: return
	if jakes() and not Roster.of(seats[i].who).coop: seats[i].who = Roster.names(true)[0]
	seats[i]["seat"] = i; seats[i]["skin"] = _skin(i); var b = L.enlist(seats[i], i); models[i] = b; L.fighters.append(b)
	b.pos = Vector2(COL_X[i], 0); b.face = 1; b.front = 1.0; b.yaw = .28; b.act("scene", "idle"); b.cf = i * 7.0
	L.fx.ring(b._mid(), 1.8, Roster.COL[i])

func _skin(i: int) -> int:
	if mode == "teams": return Roster.TEAM_SKIN[seats[i].team]
	return Roster.TWIN_SKIN if i == 0 and jakes() and seats[i].who == Roster.BOSS else i
func _dress() -> void:
	for i in N: if seats[i] and models[i] and models[i].skin != _skin(i): seats[i]["skin"] = _skin(i); models[i].skin = _skin(i); models[i].rig.outfit(_skin(i))

# ---------------------------------------------------------------- what they can do
func join(src: int) -> void:
	var i := seats.find(null)
	if i < 0:      # a computer gives up its place
		for k in N: if seats[k].dev == Pad.CPU: i = k
	if i < 0: _say("FOUR PLAYERS IS FULL"); return
	seats[i] = seat("hero" if jakes() else Roster.names()[i % Roster.names().size()], src, i % 2); L.sfx("respawn"); _stand(i)
func leave(i: int) -> void: seats[i] = null; L.sfx("fall_out", null, .6); _stand(i)
func add_cpu() -> void:
	if jakes(): _say("JAKE IS THE COMPUTER'S FIGHTER HERE"); return
	var i := seats.find(null)
	if i < 0: for k in N: if seats[k].dev == Pad.CPU: leave(k)
	if i < 0: return
	seats[i] = seat("jake" if i % 2 else "hero", Pad.CPU, i % 2); L.sfx("respawn"); _stand(i)
func swap(i: int, d: int) -> void:
	if seats[i].ready: return
	var to := Roster.next(seats[i].who, d, jakes())
	if to == seats[i].who: _say("ONLY ONE FIGHTER TO CHOOSE HERE SO FAR"); return
	seats[i].who = to; L.sfx("click"); _stand(i)
func team(i: int) -> void:
	if mode == "teams" and not seats[i].ready: seats[i].team = 1 - int(seats[i].team); L.sfx("click"); _dress()
func set_mode(k: String) -> void:
	if k == mode: return
	mode = k; L.sfx("click"); for q in seats: if q: q.ready = false
	if jakes(): for i in N: if seats[i] and seats[i].dev == Pad.CPU: leave(i)
	for i in N:
		if seats[i] and jakes() and not Roster.of(seats[i].who).coop: _stand(i)
	_dress()
	if not jakes() and humans().size() == 1 and cpus().is_empty(): add_cpu()
func _turn_mode(d: int) -> void:
	var i := 0
	for k in MODES.size(): if MODES[k][0] == mode: i = k
	set_mode(MODES[posmod(i + d, MODES.size())][0])
func _finger(i: int) -> void:      # his button, pressed on the screen
	if seats[i].dev == Pad.ANY and humans().size() > 1: seats[i].dev = Pad.LOCAL
	ready(i)
func ready(i: int) -> void:
	seats[i].ready = not seats[i].ready; L.sfx("count" if seats[i].ready else "click"); try_start()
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
		do = {JOY_BUTTON_A: "ok", JOY_BUTTON_START: "ok", JOY_BUTTON_B: "back", JOY_BUTTON_X: "swapcpu", JOY_BUTTON_Y: "cpu", JOY_BUTTON_LEFT_SHOULDER: "mode-", JOY_BUTTON_RIGHT_SHOULDER: "mode+",
			JOY_BUTTON_DPAD_LEFT: "left", JOY_BUTTON_DPAD_RIGHT: "right", JOY_BUTTON_DPAD_UP: "up", JOY_BUTTON_DPAD_DOWN: "up"}.get(e.button_index, "")
	elif e is InputEventJoypadMotion and e.axis <= 1:
		var k := src * 2 + int(e.axis); var was: float = stick.get(k, 0.0); stick[k] = e.axis_value
		if absf(e.axis_value) > .6 and absf(was) <= .6: do = "up" if e.axis == 1 else ("right" if e.axis_value > 0 else "left")
	elif e is InputEventKey and e.pressed and not e.echo:
		do = {KEY_ENTER: "ok", KEY_SPACE: "ok", KEY_J: "ok", KEY_BACKSPACE: "back", KEY_C: "cpu", KEY_X: "swapcpu", KEY_Q: "mode-", KEY_E: "mode+", KEY_A: "left", KEY_LEFT: "left", KEY_D: "right", KEY_RIGHT: "right", KEY_W: "up", KEY_S: "up", KEY_UP: "up", KEY_DOWN: "up"}.get(e.keycode, "")
	if do: act(src, do)
func act(src: int, do: String) -> void:
	var i := _find(src)
	if i < 0:
		var free := _find(Pad.ANY)      # the first to press anything is player 1
		if free >= 0: seats[free].dev = src; i = free
		elif do == "ok": join(src); return
		else: return
	match do:
		"ok": ready(i)
		"back":
			if seats[i].ready: seats[i].ready = false; L.sfx("click")
			elif humans().size() > 1: leave(i)
			else: L.m._back_to_map.call_deferred()
		"left": swap(i, -1)
		"right": swap(i, 1)
		"up": team(i)
		"cpu": add_cpu()
		"swapcpu": for k in range(N - 1, -1, -1): if seats[k] and seats[k].dev == Pad.CPU: swap(k, 1); return
		"mode-": _turn_mode(-1)
		"mode+": _turn_mode(1)
func tap(p: Vector2) -> void:
	for q in tapped: if (q[0] as Rect2).has_point(p): (q[1] as Callable).call(); return
func unplugged(dev: int) -> void: var i := _find(dev); if i >= 0: leave(i)

# ---------------------------------------------------------------- picture
func _box(r: Rect2, c: Color, edge := Color.TRANSPARENT) -> void:
	var k := 7.0; var m = L.m; m.draw_colored_polygon(PackedVector2Array([r.position + Vector2(k, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(k, 0), Vector2(r.position.x, r.end.y)]), c)
	if edge.a > 0.0: m.draw_line(Vector2(r.position.x, r.end.y), r.end - Vector2(k, 0), edge, 2.5)
func _press(r: Rect2, f: Callable) -> void: tapped.append([r.grow(5.0), f])
func _arrow(p: Vector2, d: float, c: Color) -> void: L.m.draw_colored_polygon(PackedVector2Array([p + Vector2(8 * d, 0), p + Vector2(-5 * d, -8), p + Vector2(-5 * d, 8)]), c)
func draw(R: float, H: float) -> void:
	tapped = []; var touch: bool = DisplayServer.is_touchscreen_available() and Input.get_connected_joypads().is_empty(); var alone := humans().size() == 1
	L.m.draw_rect(Rect2(0, 0, R, 62), Color(.04, .01, .09, .62)); L.m.draw_rect(Rect2(0, H - 92, R, 92), Color(.04, .01, .09, .55))
	var w := 124.0; var x0 := R * .5 - w * 2.0 - 12.0
	for i in MODES.size():
		var r := Rect2(x0 + i * (w + 8.0), 8, w, 28); var on: bool = MODES[i][0] == mode; var k: String = MODES[i][0]
		_box(r, Color("ffcf3a") if on else Color(.18, .10, .30, .9)); L.txt(r.get_center() + Vector2(0, 7), MODES[i][1], 18, Color(.10, .03, .14) if on else Color(1, 1, 1, .8), 1, 0); _press(r, set_mode.bind(k))
	L.txt(Vector2(x0 - 22, 28), "LB", 13, Color(1, 1, 1, .7), 1, 3); L.txt(Vector2(R - x0 + 22, 28), "RB", 13, Color(1, 1, 1, .7), 1, 3)
	var what: String = {"practice": "ENDLESS LIVES, AND A JAKE WHO ONLY STANDS THERE", "coop": "EVERYBODY AGAINST JAKE. HE GETS TOUGHER WITH EACH EXTRA PLAYER", "ffa": "EVERYBODY AGAINST EVERYBODY. LAST ONE STANDING WINS", "teams": "RED AGAINST BLUE. PUSH UP OR DOWN TO CHANGE SIDES"}[mode]
	L.txt(Vector2(R * .5, 54), note if note_t > 0.0 else what, 13, Color("ff8a6a") if note_t > 0.0 else Color(1, .9, .6), 1, 4)
	for i in N:
		var x: float = L.to_screen(Vector2(COL_X[i], 0), R).x; var c: Color = Roster.COL[i]; var q = seats[i]; var y := H - 84.0; var hw: float = minf(82.0, (L.to_screen(Vector2(COL_X[1], 0), R).x - L.to_screen(Vector2(COL_X[0], 0), R).x) * .5 - 7.0)
		if q == null:
			var dim := Color(1, 1, 1, .45 + .25 * sin(t * 4.0 + i)); L.txt(Vector2(x, y + 18), "PLAYER %d" % (i + 1), 15, Color(c, .8), 1, 4); L.txt(Vector2(x, y + 36), "PRESS A", 13, dim, 1, 4)
			var both: bool = _find(Pad.LOCAL) < 0 and _find(Pad.ANY) < 0 and DisplayServer.is_touchscreen_available()
			if both: var b := Rect2(x - hw, y + 44, hw * (1.0 if not jakes() else 2.0) - 3, 24); _box(b, Color(.18, .10, .30, .9)); L.txt(b.get_center() + Vector2(0, 5), "JOIN", 13, Color.WHITE, 1, 0); _press(b, join.bind(Pad.LOCAL))
			if not jakes(): var b := Rect2(x + 3 if both else x - hw * .6, y + 44, hw - 3 if both else hw * 1.2, 24); _box(b, Color(.18, .10, .30, .9)); L.txt(b.get_center() + Vector2(0, 5), "+ COMPUTER", 12, Color.WHITE, 1, 0); _press(b, add_cpu)
			continue
		var cpu: bool = q.dev == Pad.CPU; var side: Color = Roster.TEAM[q.team] if mode == "teams" else c
		_box(Rect2(x - hw, y, hw * 2.0, 46), Color(.05, .02, .10, .8), side); L.txt(Vector2(x, y + 18), "COMPUTER" if cpu else "PLAYER %d" % (i + 1), 13, side, 1, 3); L.txt(Vector2(x, y + 40), Roster.of(q.who).name, 21, Color.WHITE, 1, 4)
		if Roster.names(jakes()).size() > 1 and not q.ready:
			for d in [-1, 1]: _arrow(Vector2(x + d * (hw - 14), y + 32), d, side); _press(Rect2(x + (hw - 34 if d > 0 else -hw), y, 34, 46), swap.bind(i, d))
		if mode == "teams": var tr := Rect2(x - hw * .55, y - 26, hw * 1.1, 21); _box(tr, Color(side, .85)); L.txt(tr.get_center() + Vector2(0, 5), Roster.TEAM_NAME[q.team], 12, Color.WHITE, 1, 3); _press(tr, team.bind(i))
		var br := Rect2(x - hw * .7, y + 51, hw * 1.4, 24)
		if cpu: _box(br, Color(.18, .10, .30, .9)); L.txt(br.get_center() + Vector2(0, 5), "REMOVE", 12, Color(1, 1, 1, .8), 1, 0); _press(br, leave.bind(i))
		else:
			var mine: bool = q.dev in [Pad.ANY, Pad.LOCAL]; var s := "READY!" if q.ready else ("FIGHT!" if alone else "READY?"); var pulse := .75 + .25 * sin(t * 6.0)
			_box(br, Color("5fe06a") if q.ready else Color(side, pulse)); L.txt(br.get_center() + Vector2(0, 6), s if touch or q.ready else "A: " + s, 15, Color(.06, .03, .10), 1, 0)
			if mine: _press(br, _finger.bind(i))
	if not touch: L.txt(Vector2(R * .5, H - 3), "LB / RB: MODE     LEFT / RIGHT: FIGHTER     Y: ADD COMPUTER     X: ITS FIGHTER     B: BACK", 10, Color(1, 1, 1, .6), 1, 2)
