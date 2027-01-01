extends RefCounted
# Before the fight: who plays, with what, as whom, and against whom. The mode is a row of tabs at the top; under it the fighters are a row of
# portrait tiles. Every seat has a coin: a human cursor always moves freely (analog stick, WASD/arrows, D-pad, mouse, or touch) and starts holding
# its own coin. Press A on a portrait to drop the coin there: it selects that fighter for the coin's owner. Press A on any resting coin (empty-handed)
# to pick it up, then press A on another portrait to drop it: that changes the coin owner's fighter. CPU coins can be moved the same way, free of charge.
# Picking up another human's coin and changing their fighter is secret cheating: if they don't change it back themselves before the fight starts, the
# thief's fighter is slowed to half speed for its first stock and wears a big CHEATER dunce cap for that first life. Back (B / right-click) takes
# your own coin back into your hand. Start (or FIGHT! / A when all humans have placed their coins and the cursor is not over a coin) launches.
const Pad = preload("res://scripts/fight/pad.gd")
const Roster = preload("res://scripts/fight/roster.gd")
const MODES := [["practice", "PRACTICE"], ["coop", "ALL VS JAKE"], ["ffa", "FREE-FOR-ALL"], ["teams", "TEAMS"]]
const STAGES := [
	{"id": "temple", "name": "TEMPLE ROOF", "sub": "DISCO TEMPLE ROOF - THE ORIGINAL STAGE", "tint": Color("b96bff")},
	{"id": "ship", "name": "STARSHIP", "sub": "DEEP SPACE - A BIGGER ROCKET SHIP LEVEL", "tint": Color("39c8ff")},
]
const LIVES_OPTS := [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, -1]     # selectable lives per fighter (-1 = infinite)
const TILE_COL := {"hero": Color("ffcf3a"), "jake": Color("ff4a5e"), "patrick": Color("b96bff"), "jeff": Color("ff6fb5"), "mama": Color("5fe06a"), "cannon": Color("a035f2"), "cam": Color("39d0ff")}
const N := Roster.MAX_PLAYERS
const COL_X := [-4.65, -1.55, 1.55, 4.65]
const CURSOR_SPD := 420.0           # px/s for analog stick / held key cursor glide
const DEAD := 0.18
const COIN_R := 11.5                # drawn coin radius (px)
const COIN_HIT := 19.0              # how close the cursor / finger must be to press A on a resting coin
const COIN_GAP := 25.0              # spacing between coins resting on the same portrait
const CHEAT_SPEED := 0.5            # speed multiplier for a cheater's first stock

static var quick := false           # the tests go straight in: one player against Jake
static var rematch := false         # they have just fought
static var last := {}               # {mode, seats}: how they sat then
static var lives_sel := 2           # chosen LIVES_OPTS index (default 3 lives); kept for the session
var trig_down := {}                 # seat source + axis -> trigger held, so LT / RT step lives once a press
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
var carrying := [-1, -1, -1, -1]      # human cursor i -> seat whose coin it holds (-1 = empty hand)
var tampered_by := {}                 # victim human seat -> thief human seat (cleared when the victim changes their own fighter)
var tamper_who := {}                  # victim human seat -> fighter the thief picked for them
var stage_page := false               # second step after character select: choose the stage before the fight
var stage_sel := 0                    # card the cursor hand is hovering (STAGES index)
var stage_cards: Array = []           # [Rect2] of the stage cards, rebuilt each draw / layout

func open(level) -> void:
	L = level; L.phase = "lobby"
	carrying = [-1, -1, -1, -1]; tampered_by = {}; tamper_who = {}
	stage_page = false; stage_sel = 0; stage_cards = []
	trig_down = {}
	if last and rematch: mode = last.mode; for i in N: seats[i] = last.seats[i]; if seats[i]: seats[i].ready = false; seats[i].erase("cheater")
	if humans().is_empty(): seats[0] = seat("hero", Pad.ANY)
	stick_vec = {}; keys_held = {}
	hand_pos = [Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999), Vector2(-999, -999)]
	hand_x = [NAN, NAN, NAN, NAN]; hand_tile = [-1, -1, -1, -1]; hand_pop = [0.0, 0.0, 0.0, 0.0]
	# every human starts holding their own coin; CPU coins rest on their fighter's portrait
	for i in N:
		if seats[i] == null: continue
		seats[i].ready = false; seats[i].erase("cheater")
		carrying[i] = i if seats[i].dev != Pad.CPU else -1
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
	if seats[i] == null or seats[i].dev == Pad.CPU: return
	hand_pos[i] = Vector2(clampf(p.x, 14.0, _rw - 14.0), clampf(p.y, 14.0, _rh - 14.0))
	hand_x[i] = hand_pos[i].x
	if not stage_page: _sync_hover(i)
	else: _sync_stage(i)

func _sync_hover(i: int) -> void:
	if seats[i] == null or seats[i].dev == Pad.CPU: return
	var keys: Array = Roster.LIST.keys()
	var who := _tile_who(hand_pos[i])
	var ti: int = keys.find(who) if who != "" else -1
	if ti != hand_tile[i]:
		if ti >= 0 and hand_tile[i] >= 0: hand_pop[i] = maxf(hand_pop[i], 0.55)
		hand_tile[i] = ti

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
		# the cursor is never locked: it always glides with the stick / keys, carrying whatever coin it holds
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

# ---------------------------------------------------------------- coins
func _coin_holder(owner: int) -> int:      # which human cursor carries this seat's coin (-1 = resting on its portrait)
	for i in N:
		if seats[i] and seats[i].dev != Pad.CPU and carrying[i] == owner: return i
	return -1

func _rest_coin_pos(owner: int) -> Vector2:
	if seats[owner] == null or _tile_cx.is_empty(): return Vector2(-999, -999)
	var keys: Array = Roster.LIST.keys()
	var ti: int = keys.find(seats[owner].who)
	if ti < 0 or ti >= _tile_cx.size(): return Vector2(-999, -999)
	var same: Array = []
	for k in N:
		if seats[k] and _coin_holder(k) < 0 and seats[k].who == seats[owner].who: same.append(k)
	var j: int = same.find(owner); var n: int = same.size()
	return Vector2(float(_tile_cx[ti]) + (float(j) - float(n - 1) * .5) * COIN_GAP, _tile_y + _tile_h - 38.0)

func _coin_at(p: Vector2) -> int:          # nearest resting coin under p, -1 if none
	var best := -1; var bd := COIN_HIT
	for k in N:
		if seats[k] == null or _coin_holder(k) >= 0: continue
		var d: float = _rest_coin_pos(k).distance_to(p)
		if d <= bd: bd = d; best = k
	return best

func _pick_coin(picker: int, owner: int) -> bool:
	if seats[picker] == null or seats[picker].dev == Pad.CPU: return false
	if seats[owner] == null or carrying[picker] != -1 or _coin_holder(owner) >= 0: return false
	carrying[picker] = owner
	if seats[owner].dev != Pad.CPU: seats[owner].ready = false
	hand_pop[picker] = maxf(hand_pop[picker], .9); L.sfx("click", null, .8)
	return true

func _drop_coin(picker: int, who: String) -> bool:
	var owner: int = carrying[picker]
	if owner < 0 or seats[owner] == null: carrying[picker] = -1; return false
	if jakes() and not Roster.of(who).coop:
		_say("JAKE IS WHO YOU FIGHT HERE"); L.sfx("fall_out", null, .5); return false
	var old_who: String = seats[owner].who
	carrying[picker] = -1
	seats[owner].who = who
	var is_cpu: bool = seats[owner].dev == Pad.CPU
	if not is_cpu: seats[owner].ready = true
	if owner == picker:
		# the owner moving their own coin: a real change from what a thief picked clears the cheat
		if tampered_by.has(picker) and who != String(tamper_who.get(picker, who)):
			tampered_by.erase(picker); tamper_who.erase(picker)
	elif not is_cpu:
		# someone else dropped a human's coin on a different fighter: secret tampering until battle starts
		if old_who != who:
			tampered_by[owner] = picker; tamper_who[owner] = who
	if old_who != who: _stand(owner)
	hand_pop[picker] = maxf(hand_pop[picker], .7); L.sfx("click")
	return true

# ---------------------------------------------------------------- what they can do
func join(src: int) -> void:
	var i := seats.find(null)
	if i < 0:      # a computer gives up its place
		for k in N: if seats[k].dev == Pad.CPU: i = k
	if i < 0: _say("FOUR PLAYERS IS FULL"); return
	if seats[i] != null: leave(i)
	hand_x[i] = NAN; hand_tile[i] = -1; hand_pos[i] = Vector2(-999, -999)
	seats[i] = seat("hero" if jakes() else Roster.names()[i % Roster.names().size()], src, i % 2)
	carrying[i] = i; seats[i].ready = false
	L.sfx("respawn"); _stand(i); _place_hand_on_who(i)
func leave(i: int) -> void:
	if seats[i] == null: return
	# a coin they are holding goes back to its owner's portrait (and re-arms that owner's selection)
	var held: int = carrying[i]
	carrying[i] = -1
	if held >= 0 and held != i and seats[held] and seats[held].dev != Pad.CPU and _coin_holder(held) < 0:
		seats[held].ready = true
	# a coin of theirs that somebody else is holding leaves with them
	for c in N:
		if carrying[c] == i: carrying[c] = -1
	if tampered_by.has(i): tampered_by.erase(i); tamper_who.erase(i)
	for v in tampered_by.keys():
		if tampered_by[v] == i: tampered_by.erase(v); tamper_who.erase(v)
	seats[i] = null; hand_x[i] = NAN; hand_tile[i] = -1; hand_pos[i] = Vector2(-999, -999); L.sfx("fall_out", null, .6); _stand(i)
func add_cpu() -> void:
	if jakes(): _say("JAKE IS THE COMPUTER'S FIGHTER HERE"); return
	var i := seats.find(null)
	if i < 0: for k in N: if seats[k].dev == Pad.CPU: leave(k)
	if i < 0: return
	seats[i] = seat("jake" if i % 2 else "hero", Pad.CPU, i % 2); carrying[i] = -1; L.sfx("respawn"); _stand(i)
func swap(i: int, d: int) -> void:
	if seats[i] == null or seats[i].ready: return
	var human: bool = seats[i].dev != Pad.CPU
	if human and carrying[i] != i: return      # left/right only cycles your own fighter while your own coin is in hand
	var to := Roster.next(seats[i].who, d, jakes())
	if to == seats[i].who: _say("ONLY ONE FIGHTER TO CHOOSE HERE SO FAR"); return
	seats[i].who = to
	if human and tampered_by.has(i) and to != String(tamper_who.get(i, to)):
		tampered_by.erase(i); tamper_who.erase(i)
	L.sfx("click"); _stand(i)
	if human: _place_hand_on_who(i); hand_pop[i] = 1.0
# move cursor onto a tile and preview that fighter (does not place a coin; call select_at_cursor() / release a touch to place it)
func pick(i: int, who: String) -> void:
	if seats[i] == null or seats[i].ready: return
	if jakes() and not Roster.of(who).coop: _say("JAKE IS WHO YOU FIGHT HERE"); L.sfx("fall_out", null, .5); return
	var keys: Array = Roster.LIST.keys()
	var ti: int = keys.find(who)
	if ti >= 0 and ti < _tile_cx.size():
		hand_pos[i] = Vector2(float(_tile_cx[ti]), _tile_y + _tile_h * .55)
		hand_x[i] = hand_pos[i].x; hand_tile[i] = ti
	if who == seats[i].who: hand_pop[i] = 1.0; return
	seats[i].who = who; hand_pop[i] = 1.0
	if tampered_by.has(i) and who != String(tamper_who.get(i, who)):
		tampered_by.erase(i); tamper_who.erase(i)
	L.sfx("click"); _stand(i)
func team(i: int) -> void:
	if mode == "teams" and not seats[i].ready: seats[i].team = 1 - int(seats[i].team); L.sfx("click"); _dress()
func set_mode(k: String) -> void:
	if k == mode: return
	mode = k; L.sfx("click")
	for i in N:
		if seats[i]:
			seats[i].ready = false; seats[i].erase("cheater")
			carrying[i] = i if seats[i].dev != Pad.CPU else -1
	tampered_by = {}; tamper_who = {}
	if jakes(): for i in N: if seats[i] and seats[i].dev == Pad.CPU: leave(i)
	for i in N:
		if seats[i] and jakes() and not Roster.of(seats[i].who).coop:
			_stand(i); _place_hand_on_who(i)
	_dress()
	if not jakes() and humans().size() == 1 and cpus().is_empty(): add_cpu()
func _turn_mode(d: int) -> void:
	var i := 0
	for k in MODES.size(): if MODES[k][0] == mode: i = k
	set_mode(MODES[posmod(i + d, MODES.size())][0])
# lives per fighter: 1..10, then infinite (-1); the arrows / LT / RT (or - and + keys) step through them
func lives() -> int: return int(LIVES_OPTS[clampi(lives_sel, 0, LIVES_OPTS.size() - 1)])
func lives_text() -> String:
	var v := lives()
	return "∞" if v < 0 else str(v)
func step_lives(d: int) -> void:
	lives_sel = posmod(lives_sel + d, LIVES_OPTS.size()); L.sfx("click", null, .6)
func _return_coin(i: int) -> void:      # put the coin in hand back on its owner's portrait, selection unchanged
	if seats[i] == null or carrying[i] < 0: return
	var owner: int = carrying[i]; carrying[i] = -1
	if seats[owner] and seats[owner].dev != Pad.CPU and _coin_holder(owner) < 0: seats[owner].ready = true
	hand_pop[i] = maxf(hand_pop[i], .8); L.sfx("click")
func _finger(i: int) -> void:      # his READY / FIGHT / DESELECT button, pressed on the screen
	if seats[i] == null: return
	if seats[i].dev == Pad.ANY and humans().size() > 1: seats[i].dev = Pad.LOCAL
	if seats[i].ready and carrying[i] < 0:
		if all_locked(): try_start()
		else: deselect(i)
	else:
		select_at_cursor(i)
func lock_seat(i: int) -> void:      # place the coin in hand on the portrait under the cursor
	if seats[i] == null or seats[i].ready or carrying[i] < 0: return
	var who := _tile_who(hand_pos[i])
	if who != "": _drop_coin(i, who)
func deselect(i: int) -> void:
	if seats[i] == null or seats[i].dev == Pad.CPU: return
	if carrying[i] >= 0: _return_coin(i); return
	if not seats[i].ready: return
	# take your own coin back into your hand (the cursor stays free)
	if _coin_holder(i) < 0:
		carrying[i] = i; seats[i].ready = false; hand_pop[i] = 0.8; L.sfx("click")
func select_at_cursor(i: int) -> void:
	if seats[i] == null: return
	var p: Vector2 = hand_pos[i]
	var mk := _mode_at(p)
	if mk != "": set_mode(mk); return
	var who := _tile_who(p)
	if carrying[i] >= 0:
		if who != "": _drop_coin(i, who); return
		_say("DROP THE COIN ON A FIGHTER"); L.sfx("fall_out", null, .4); return
	# empty hand: A on a resting coin picks it up
	var ci := _coin_at(p)
	if ci >= 0: _pick_coin(i, ci); return
	if who != "":
		if all_locked(): try_start(); return
		_say("PRESS A ON A COIN TO PICK IT UP"); L.sfx("fall_out", null, .4); return
	# if cursor is over a bottom button, activate it
	for q in tapped:
		if (q[0] as Rect2).has_point(p): (q[1] as Callable).call(); return
	_say("PLACE YOUR COIN ON A FIGHTER"); L.sfx("fall_out", null, .4)
func ready(i: int) -> void:
	if seats[i] == null: return
	select_at_cursor(i)
func try_start() -> void:
	if humans().any(func(q): return not q.ready): return
	var why := ""; var all := seats.filter(func(q): return q != null)
	if not jakes() and all.size() < 2: why = "NOBODY TO FIGHT: ADD A COMPUTER OR ANOTHER PLAYER"
	elif mode == "teams" and all.all(func(q): return q.team == all[0].team): why = "BOTH TEAMS NEED SOMEBODY"
	if why:
		_say(why)
		for i in N:
			if seats[i] and seats[i].dev != Pad.CPU:
				if carrying[i] >= 0: _return_coin(i)
				if seats[i].ready: deselect(i)
	else: _open_stage_page()
# ---------------------------------------------------------------- stage select (after the fighters are locked, before the fight)
func _stage_layout(R: float, H: float) -> Array:
	var n := STAGES.size(); var gap := 28.0
	var cw: float = minf(330.0, (R - 90.0 - gap * float(n - 1)) / float(n)); var ch: float = minf(H - 148.0, 360.0)
	var tot: float = cw * n + gap * float(n - 1); var x0: float = R * .5 - tot * .5; var y0: float = 76.0
	var out: Array = []
	for i in n: out.append(Rect2(x0 + i * (cw + gap), y0, cw, ch))
	return out
func _stage_card_center(k: int) -> Vector2:
	if stage_cards.is_empty(): stage_cards = _stage_layout(_rw, _rh)
	return (stage_cards[clampi(k, 0, stage_cards.size() - 1)] as Rect2).get_center()
func _stage_at(p: Vector2) -> int:
	for i in stage_cards.size():
		if (stage_cards[i] as Rect2).has_point(p): return i
	return -1
func _sync_stage(i: int) -> void:
	if seats[i] == null or seats[i].dev == Pad.CPU: return
	var k := _stage_at(hand_pos[i])
	if k >= 0 and k != stage_sel:
		stage_sel = k; hand_pop[i] = maxf(hand_pop[i], .55); L.sfx("click", null, .6)
func _open_stage_page() -> void:
	stage_page = true; stage_sel = 0; stage_cards = _stage_layout(_rw, _rh)
	var j := 0
	for i in N:
		if seats[i] and seats[i].dev != Pad.CPU:
			carrying[i] = i      # each human takes their coin back in hand to drop it on a stage
			hand_pos[i] = _stage_card_center(0) + Vector2(j * 22.0 - 10.0, j * 14.0 - 6.0); hand_x[i] = hand_pos[i].x; hand_tile[i] = -1; hand_pop[i] = 0.9; j += 1
	L.sfx("click")
func _close_stage_page() -> void:
	stage_page = false
	for i in N:
		if seats[i] and seats[i].dev != Pad.CPU:
			carrying[i] = -1; _place_hand_on_who(i)
	L.sfx("fall_out", null, .5)
func _confirm_stage(owner: int) -> void:
	var k := _stage_at(hand_pos[owner]) if owner >= 0 else -1
	if k < 0: k = stage_sel
	stage_sel = k
	go(String(STAGES[k].id))
func go(stage := "") -> void:
	if stage != "":
		for k in STAGES.size():
			if String(STAGES[k].id) == stage: stage_sel = k
	var stage_id: String = String(STAGES[clampi(stage_sel, 0, STAGES.size() - 1)].id)
	for i in N:
		if seats[i]: seats[i].erase("cheater")
	# secret penalty: the thief who moved another human's coin walks out with it if that human never changed it back themselves
	for victim in tampered_by.keys():
		var thief: int = int(tampered_by[victim])
		if seats[victim] == null or seats[thief] == null: continue
		if thief == victim or seats[thief].dev == Pad.CPU or seats[victim].dev == Pad.CPU: continue
		if seats[victim].who == String(tamper_who.get(victim, "")):
			seats[thief]["cheater"] = true
	last = {"mode": mode, "seats": seats.duplicate()}; var them := []; var ready_ := []
	for i in N: if seats[i]: them.append(seats[i]); ready_.append(models[i])
	var h := humans()
	if h.size() == 1: h[0].dev = Pad.ANY      # alone he may pick up whatever he likes
	L.sfx("go"); L.begin(mode, them, ready_, stage_id, lives())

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
	elif e is InputEventJoypadMotion and e.axis >= 4:      # LT / RT: lives down / up, one step a press
		var tk: String = "%d:%d" % [src, int(e.axis)]; var down: bool = e.axis_value > 0.5
		if down and not bool(trig_down.get(tk, false)): act(src, "lives+" if int(e.axis) == 5 else "lives-")
		trig_down[tk] = down
		return
	elif e is InputEventKey and not e.echo:
		if e.keycode in [KEY_A, KEY_LEFT, KEY_D, KEY_RIGHT, KEY_W, KEY_UP, KEY_S, KEY_DOWN]:
			keys_held[e.keycode] = e.pressed
			if e.pressed and _find(src) < 0:
				var free := _find(Pad.ANY)
				if free >= 0: seats[free].dev = src
			return
		if e.pressed:
			do = {KEY_ENTER: "ok", KEY_SPACE: "ok", KEY_J: "ok", KEY_BACKSPACE: "back", KEY_ESCAPE: "back", KEY_C: "cpu", KEY_X: "swapcpu", KEY_Q: "mode-", KEY_E: "mode+", KEY_MINUS: "lives-", KEY_KP_SUBTRACT: "lives-", KEY_EQUAL: "lives+", KEY_KP_ADD: "lives+"}.get(e.keycode, "")
	if do: act(src, do)
func act(src: int, do: String) -> void:
	if stage_page:
		var hi := _find(src)
		if hi < 0:
			for k in N:
				if seats[k] and seats[k].dev != Pad.CPU: hi = k; break
		if hi < 0: return
		match do:
			"ok", "start": _confirm_stage(hi)
			"back": _close_stage_page()
			"left", "mode-": hand_pos[hi] = _stage_card_center(posmod(stage_sel - 1, STAGES.size())) + Vector2(hi * 8.0, 0); hand_x[hi] = hand_pos[hi].x; stage_sel = posmod(stage_sel - 1, STAGES.size()); hand_pop[hi] = 0.8; L.sfx("click", null, .6)
			"right", "mode+": hand_pos[hi] = _stage_card_center(posmod(stage_sel + 1, STAGES.size())) + Vector2(hi * 8.0, 0); hand_x[hi] = hand_pos[hi].x; stage_sel = posmod(stage_sel + 1, STAGES.size()); hand_pop[hi] = 0.8; L.sfx("click", null, .6)
		return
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
		"lives-": step_lives(-1)
		"lives+": step_lives(1)
func hover_mouse(pos: Vector2) -> void:
	var i := touch_seat()
	if i >= 0: _move_cursor_to(i, pos)
func right_click() -> void:
	if stage_page: _close_stage_page(); return
	for dev in [Pad.LOCAL, Pad.ANY]:
		for i in N:
			if seats[i] and seats[i].dev == dev and seats[i].ready:
				deselect(i); return
func tap(p: Vector2) -> void:
	for q in tapped: if (q[0] as Rect2).has_point(p): (q[1] as Callable).call(); return
# the hand on the touch screen / mouse: the screen's own player (or the first pad-less one); the cursor is never locked
func touch_seat() -> int:
	for dev in [Pad.LOCAL, Pad.ANY]:
		for i in N:
			if seats[i] and seats[i].dev == dev: return i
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
# a finger / click: press on a button taps it; press / drag on portraits moves the free cursor (an empty hand grips a resting coin right away),
# and releasing over a portrait drops whatever coin the cursor holds there (selecting that fighter for the coin's owner)
func touch(e: InputEvent, pos: Vector2) -> void:
	if stage_page:
		if e is InputEventScreenTouch:
			if e.pressed:
				drag_id = e.index; drag_seat = touch_seat(); var ck := _stage_at(pos)
				if ck >= 0 and drag_seat >= 0:
					var was: int = stage_sel
					_move_cursor_to(drag_seat, pos); hand_pop[drag_seat] = maxf(hand_pop[drag_seat], .5)
					if ck == was:      # tapping the stage already picked starts it; tapping another one only picks it (no accidental start)
						stage_sel = ck; _confirm_stage(drag_seat); drag_id = -1; drag_seat = -1
					return
				tap(pos)
				if stage_page and drag_seat >= 0: _move_cursor_to(drag_seat, pos)
			elif e.index == drag_id:
				drag_id = -1; drag_seat = -1
		elif e is InputEventScreenDrag and e.index == drag_id and drag_seat >= 0: _move_cursor_to(drag_seat, pos)
		return
	if e is InputEventScreenTouch:
		if e.pressed:
			drag_id = e.index; drag_seat = touch_seat(); var who := _tile_who(pos)
			if who != "":
				if drag_seat >= 0:
					_move_cursor_to(drag_seat, pos); hand_pop[drag_seat] = maxf(hand_pop[drag_seat], .5)
					if carrying[drag_seat] == -1:
						var ci := _coin_at(pos)
						if ci >= 0: _pick_coin(drag_seat, ci)
				return
			drag_seat = -1; tap(pos)
		elif e.index == drag_id:
			if drag_seat >= 0 and seats[drag_seat] and carrying[drag_seat] >= 0:
				var who := _tile_who(hand_pos[drag_seat])
				if who != "": _drop_coin(drag_seat, who)
			drag_id = -1; drag_seat = -1
	elif e is InputEventScreenDrag and e.index == drag_id and drag_seat >= 0:
		_move_cursor_to(drag_seat, pos)
func unplugged(dev: int) -> void: var i := _find(dev); if i >= 0: leave(i)

# ---------------------------------------------------------------- picture
func _box(r: Rect2, c: Color, edge := Color.TRANSPARENT) -> void:
	var k := 7.0; var m = L.m; m.draw_colored_polygon(PackedVector2Array([r.position + Vector2(k, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(k, 0), Vector2(r.position.x, r.end.y)]), c)
	if edge.a > 0.0: m.draw_line(Vector2(r.position.x, r.end.y), r.end - Vector2(k, 0), edge, 2.5)
func _press(r: Rect2, f: Callable) -> void: tapped.append([r.grow(5.0), f])
# lives selector (top left): - and + arrows step between 1, 2, ... 10 and infinite; LT / RT and the - / + keys do the same
func _lives_box() -> void:
	var m = L.m; var lr := Rect2(12.0, 40.0, 150.0, 24.0)
	_box(lr, Color(.18, .10, .30, .9), Color(1, 1, 1, .25))
	var ml := Rect2(lr.position.x, lr.position.y, 24.0, lr.size.y); var pl := Rect2(lr.end.x - 24.0, lr.position.y, 24.0, lr.size.y)
	_box(ml, Color(.30, .16, .40, .95)); L.txt(ml.get_center() + Vector2(0, 6), "-", 18, Color.WHITE, 1, 0); _press(ml, step_lives.bind(-1))
	_box(pl, Color(.30, .16, .40, .95)); L.txt(pl.get_center() + Vector2(0, 6), "+", 18, Color.WHITE, 1, 0); _press(pl, step_lives.bind(1))
	L.txt(Vector2(lr.position.x + 38.0, lr.position.y + 17.0), "LIVES", 11, Color(1, 1, 1, .75), 0, 3)
	L.txt(Vector2(lr.end.x - 52.0, lr.position.y + 19.0), lives_text(), 18, Color("ffcf3a"), 1, 0)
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
# a coin: silver milled-edge coin with a beaded rim and a plain face, each player/CPU slightly tinted
func _coin_tint(owner: int) -> Color:
	var q: Dictionary = seats[owner]
	var base := Color("c9cdd4")
	var col: Color = Color(.52, .56, .66) if q.dev == Pad.CPU else (Roster.TEAM[q.team] if mode == "teams" else Roster.COL[owner])
	return base.lerp(col, .26 if q.dev == Pad.CPU else .22)
func _coin_icon(p: Vector2, owner: int, s := 1.0, glow := false) -> void:
	var m = L.m
	var q: Dictionary = seats[owner]
	var cpu: bool = q.dev == Pad.CPU
	var col := _coin_tint(owner)
	var lit := col.lightened(.45); var dim := col.darkened(.48)
	if glow: m.draw_circle(p + Vector2(0, 1.5) * s, (COIN_R + 4.5) * s, Color(.04, .02, .08, .35))
	m.draw_circle(p + Vector2(1.2, 2.2) * s, (COIN_R + 1.2) * s, Color(0, 0, 0, .45))
	# milled edge: alternating light/dark ridges around the rim
	m.draw_circle(p, (COIN_R + 0.4) * s, dim)
	var n := 32
	for i in n:
		var a := TAU * float(i) / float(n)
		var c := cos(a); var sn := sin(a)
		m.draw_line(p + Vector2(c, sn) * (COIN_R - 1.3) * s, p + Vector2(c, sn) * (COIN_R + 0.1) * s, lit if i % 2 == 0 else dim, 1.15 * s, true)
	# raised rim band and inner face
	m.draw_circle(p, (COIN_R - 1.4) * s, col.darkened(.12))
	m.draw_arc(p, (COIN_R - 2.3) * s, PI * 1.05, PI * 1.82, 12, lit, 1.1 * s, true)
	m.draw_circle(p, (COIN_R - 3.0) * s, col.lightened(.16))
	# beaded ring just inside the rim
	var beads := 16
	for i in beads:
		var a := TAU * float(i) / float(beads) + PI / float(beads)
		var bp := p + Vector2(cos(a), sin(a)) * (COIN_R - 4.1) * s
		m.draw_circle(bp, 1.15 * s, dim)
		m.draw_circle(bp, 0.8 * s, lit)
	# plain face with a soft highlight arc
	m.draw_circle(p, (COIN_R - 5.4) * s, col.lightened(.24))
	m.draw_arc(p, (COIN_R - 7.0) * s, PI * 1.08, PI * 1.72, 10, Color(1, 1, 1, .55), 1.1 * s, true)
	var tag: String = "CPU" if cpu else "P%d" % (owner + 1)
	L.txt(p + Vector2(0, 2.8 * s), tag, 7 if cpu else 8, dim.darkened(.30), 1, 0)
# coins resting on their owners' portraits (carried coins are drawn in the cursor hand)
func _coins() -> void:
	for k in N:
		if seats[k] == null: continue
		if _coin_holder(k) < 0: _coin_icon(_rest_coin_pos(k), k, 1.0, true)
func _hands() -> void:
	for s in N:
		if seats[s] == null or seats[s].dev == Pad.CPU: continue
		if is_nan(hand_x[s]) or hand_pos[s].x < -100.0: _place_hand_on_who(s)
		var col: Color = Roster.TEAM[seats[s].team] if mode == "teams" else Roster.COL[s]
		var bob := sin(t * 3.8 + s * 1.7) * 1.5
		var hp: Vector2 = hand_pos[s] + Vector2(0.0, bob)
		_hand(hp, col, 0.94, hand_pop[s], false, "P%d" % (s + 1))
		if carrying[s] >= 0: _coin_icon(hp + Vector2(-14.0, 17.0) * 0.94, carrying[s], 1.05, true)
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
# ---------------------------------------------------------------- stage select page
func _draw_stage_page(R: float, H: float, touch: bool) -> void:
	var m = L.m
	m.draw_rect(Rect2(0, 0, R, H), Color(.025, .012, .07, .97))
	for i in 60: m.draw_circle(Vector2(fposmod(i * 197.3 + 31.0, R), fposmod(i * 83.7 + 11.0, H * .8)), 1.0 + (i % 3) * .5, Color(1, 1, 1, .12 + .10 * (0.5 + 0.5 * sin(t * 2.0 + i * 1.7))))
	L.txt(Vector2(R * .5, 38), "CHOOSE YOUR STAGE", 28, Color("ffcf3a"), 1, 0)
	L.txt(Vector2(R * .5, 60), "DROP YOUR COIN ON A STAGE     A / START: FIGHT     B: BACK", 12, Color(1, .9, .6), 1, 3)
	for i in STAGES.size(): _stage_card(i, stage_cards[i], i == stage_sel)
	var bw := 150.0; var by := H - 76.0
	var back_r := Rect2(R * .5 - bw - 10.0, by, bw, 30.0); _box(back_r, Color(.26, .14, .34, .95), Color(.8, .7, .9, .6)); L.txt(back_r.get_center() + Vector2(0, 7), "BACK", 16, Color.WHITE, 1, 0)
	_press(back_r, _close_stage_page)
	var go_r := Rect2(R * .5 + 10.0, by, bw, 30.0); _box(go_r, Color("5fe06a"), Color.WHITE); L.txt(go_r.get_center() + Vector2(0, 7), "FIGHT!", 17, Color(.05, .02, .10), 1, 0)
	_press(go_r, func(): _confirm_stage(touch_seat()))
	_hands()
	if not touch: L.txt(Vector2(R * .5, H - 16), "STICK / MOUSE: MOVE HAND     A: DROP COIN ON STAGE     B: BACK     START: FIGHT", 10, Color(1, 1, 1, .6), 1, 2)
func _stage_card(k: int, r: Rect2, active: bool) -> void:
	var m = L.m; var q: Dictionary = STAGES[k]; var acc: Color = q.tint
	if active:
		m.draw_colored_polygon(_slant(r.grow(7.0), 10.0), Color(acc.r, acc.g, acc.b, .30 + .10 * sin(t * 5.0)))
	m.draw_colored_polygon(_slant(Rect2(r.position + Vector2(3.0, 5.0), r.size), 10.0), Color(0, 0, 0, .45))
	m.draw_colored_polygon(_slant(r, 10.0), Color(.07, .035, .15, .98))
	var art := Rect2(r.position.x + 8.0, r.position.y + 8.0, r.size.x - 16.0, r.size.y - 90.0)
	m.draw_rect(art, Color(.02, .01, .06, 1.0))
	if String(q.id) == "ship": _card_ship(art)
	else: _card_temple(art)
	m.draw_rect(art, Color(acc, .55), false, 2.0)
	var ny := art.end.y + 24.0
	L.txt(Vector2(r.get_center().x, ny), q.name, 26, Color.WHITE if active else Color(1, 1, 1, .8), 1, 0)
	L.txt(Vector2(r.get_center().x, ny + 20.0), q.sub, 10, Color(acc, .95), 1, 2)

	var pts := _slant(r, 10.0); pts.append(pts[0]); m.draw_polyline(pts, acc if active else Color(acc, .45), 4.0 if active else 2.0, true)
	if active: L.txt(Vector2(r.get_center().x, r.end.y - 8.0), "SELECTED", 13, Color(acc), 1, 4)
func _card_temple(a: Rect2) -> void:
	var m = L.m
	for i in 6: m.draw_rect(Rect2(a.position.x, a.position.y + a.size.y * i / 6.0, a.size.x, a.size.y / 6.0 + 1.0), Color(.16 + .02 * i, .05 + .01 * i, .26 + .02 * i, 1.0))
	var cx := a.get_center().x; var sy := a.position.y + a.size.y * .68
	m.draw_circle(Vector2(a.position.x + a.size.x * .75, a.position.y + a.size.y * .26), a.size.y * .13, Color("f6d48a"))
	m.draw_rect(Rect2(a.position.x + 12.0, sy, a.size.x - 24.0, 30.0), Color("6a5c86"))
	m.draw_rect(Rect2(a.position.x + 12.0, sy + 30.0, a.size.x - 24.0, 14.0), Color("41365c"))
	m.draw_line(Vector2(a.position.x + 16.0, sy + 30.0), Vector2(a.end.x - 16.0, sy + 30.0), Color("ff3fa8"), 3.0)
	for i in 9: m.draw_circle(Vector2(a.position.x + 28.0 + i * (a.size.x - 56.0) / 8.0, sy + 11.0), 3.0, Color("e8b040"))
	for q in [[.30, 128.0, 20.0, Color("35e8ff")], [.70, 236.0, 20.0, Color("35e8ff")], [.50, 180.0, 58.0, Color("ff3fa8")]]:
		var px: float = a.position.x + q[1]; var py: float = sy - q[2]
		m.draw_rect(Rect2(px - 22.0, py, 44.0, 8.0), Color("41365c")); m.draw_line(Vector2(px - 20.0, py + 8.0), Vector2(px + 20.0, py + 8.0), q[3], 2.0)
func _card_ship(a: Rect2) -> void:
	var m = L.m
	m.draw_rect(a, Color(.03, .025, .10, 1.0))
	for i in 26: m.draw_circle(Vector2(a.position.x + fposmod(i * 53.7, a.size.x), a.position.y + fposmod(i * 37.3, a.size.y * .8)), 1.1, Color(1, 1, 1, .45))
	var cx := a.get_center().x; var cy := a.position.y + a.size.y * .52
	# ringed planet top right
	var pc := Vector2(a.end.x - 42.0, a.position.y + 32.0)
	m.draw_circle(pc, 13.0, Color("e88c4a")); m.draw_arc(pc, 21.0, PI * .1, PI * .9, 16, Color("e8d8c8"), 2.0, true); m.draw_arc(pc, 21.0, PI * 1.1, PI * 1.9, 16, Color("e8d8c8", .5), 2.0, true)
	# motion lines behind the ship (left)
	for q in [[a.position.x + 8.0, a.position.y + a.size.y * .18, 34.0], [a.position.x + 14.0, a.position.y + a.size.y * .30, 22.0], [a.position.x + 6.0, a.position.y + a.size.y * .86, 30.0]]:
		m.draw_line(Vector2(q[0], q[1]), Vector2(q[0] + q[2], q[1] - 3.0), Color("4c6bff"), 2.5, true)
	# rocket hull: long capsule pointing right
	var hx0 := a.position.x + a.size.x * .40; var hx1 := a.end.x - 22.0; var hh := a.size.y * .30
	var body := PackedVector2Array()
	for i in 25:
		var u := float(i) / 24.0; var ang := PI * .5 + PI * u
		body.append(Vector2((hx0 + hx1) * .5 + cos(ang) * ((hx1 - hx0) * .5), cy + sin(ang) * hh))
	var hull_rect := Rect2(hx0, cy - hh, hx1 - hx0 - hh, hh * 2.0)
	m.draw_rect(hull_rect, Color("d8d8ea"))
	m.draw_circle(Vector2(hx1 - hh, cy), hh, Color("d8d8ea"))
	m.draw_circle(Vector2(hx0 + hh, cy), hh, Color("d8d8ea"))
	# nose cone red
	var nose := PackedVector2Array([Vector2(hx1 - 4.0, cy - hh * .72), Vector2(hx1 + 22.0, cy), Vector2(hx1 - 4.0, cy + hh * .72)])
	m.draw_colored_polygon(nose, Color("f04a58"))
	# fins
	m.draw_colored_polygon(PackedVector2Array([Vector2(hx0 + 6.0, cy - hh), Vector2(hx0 - 16.0, cy - hh - 20.0), Vector2(hx0 + 20.0, cy - hh)]), Color("f04a58"))
	m.draw_colored_polygon(PackedVector2Array([Vector2(hx0 + 6.0, cy + hh), Vector2(hx0 - 16.0, cy + hh + 20.0), Vector2(hx0 + 20.0, cy + hh)]), Color("f04a58"))
	for i in 4: m.draw_circle(Vector2(hx0 + 44.0 + i * 30.0, cy - 2.0), 5.0, Color("35e8ff") if i % 2 == 0 else Color("ff3fa8"))
	m.draw_line(Vector2(hx0 + 26.0, cy + hh * .55), Vector2(hx1 - 10.0, cy + hh * .55), Color("f04a58"), 2.5)
	# the two circles left of the ship with the doorway between them (the way inside the ship)
	var cx1 := a.position.x + a.size.x * .27; var rr := a.size.y * .20
	var up := Vector2(cx1, cy - rr * 1.05); var dn := Vector2(cx1, cy + rr * 1.25)
	for q in [[up, Color("35e8ff")], [dn, Color("ff3fa8")]]:
		m.draw_circle(q[0], rr, Color("22204a")); m.draw_arc(q[0], rr, 0.0, TAU, 32, Color("e8b040"), 3.5, true)
		m.draw_arc(q[0], rr * .72, 0.0, TAU, 28, q[1], 2.0, true); m.draw_circle(q[0], rr * .2, q[1])
	# glowing doorway in the gap between the two circles
	var dr := Rect2(cx1 - 8.0, cy - 9.0, 16.0, 16.0)
	m.draw_rect(dr.grow(2.0), Color("e8b040")); m.draw_rect(dr, Color("ffb347"))
	m.draw_arc(Vector2(cx1, cy - 9.0), 8.0, PI, TAU, 10, Color("e8b040"), 2.0, true)
func draw(R: float, H: float) -> void:
	tapped = []; _rw = R; _rh = H; _layout(R); stage_cards = _stage_layout(R, H)
	var m = L.m
	var touch: bool = DisplayServer.is_touchscreen_available() and Input.get_connected_joypads().is_empty()
	if stage_page:
		_draw_stage_page(R, H, touch); return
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
	_lives_box()
	var what: String = {"practice": "A JAKE WHO ONLY STANDS THERE", "coop": "EVERYBODY AGAINST JAKE. HE GETS TOUGHER WITH EACH EXTRA PLAYER", "ffa": "EVERYBODY AGAINST EVERYBODY. LAST ONE STANDING WINS", "teams": "RED AGAINST BLUE. PUSH UP OR DOWN TO CHANGE SIDES"}[mode]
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
	_coins(); _hands()
	if not touch: L.txt(Vector2(R * .5, H - 3), "STICK / MOUSE: MOVE HAND     A: DROP / PICK UP COIN     B: TAKE BACK COIN     START: FIGHT     LB / RB: MODE     LT / RT OR - +: LIVES     Y: +CPU", 10, Color(1, 1, 1, .6), 1, 2)
