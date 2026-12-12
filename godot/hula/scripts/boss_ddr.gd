extends RefCounted
# The boss fight as a dance-arrow rhythm game (user, 2026-12-12: "Make the boss battle a ddr type style").
# Jeff and Patrick still perform the song on the stage (boss.gd's timeline); the bullets are off. Four arrow lanes
# rise under the stage to a row of targets: hit each arrow as it crosses its target. Notes come from the sung words
# (lip-sync word times), so the arrows follow the lyrics; gaps without singing are filled on the beat.
# Hits drain the bar of whoever sings the line; a missed arrow hurts the hero; held words are hold arrows.
# Input: tap a quarter of the screen (left to right = left, down, up, right), or the arrow keys / WASD / DFJK.

var b                                   # boss.gd
var m                                   # main.gd
const DIRS := ["left", "down", "up", "right"]
const ROT := [-PI / 2.0, PI, 0.0, PI / 2.0]       # arrow pointing up, rotated to each lane
const COLS := [Color("ff4fa3"), Color("3b8bff"), Color("3ddc55"), Color("ff9f1a")]
const REC_Y := 222.0                    # the targets' row, just under the stage and the call text
const SPEED := 165.0                    # field units per second the arrows rise
const LANE_W := 42.0
const AR := 15.0                        # arrow half size
const W_PERFECT := 0.05                 # timing windows, s either side
const W_GREAT := 0.10
const W_GOOD := 0.15
const HOLD_MIN := 0.75                  # a sung word at least this long becomes a hold arrow
const MISS_DMG := 4.0
const DROP_DMG := 2.0
const FIRST_T := 1.2                    # no arrows before this (they need ~1 s to rise into view)
const JUDGE := {"PERFECT": [3.0, 300, Color("ffe234")], "GREAT": [2.0, 200, Color("3ddc55")], "GOOD": [1.0, 100, Color("3b8bff")]}

var notes: Array = []                   # {t, lane, len, who, state: 0 waiting / 1 holding / 2 done, res}
var first := 0                          # index of the first note not yet done
var held := [false, false, false, false]
var glow := [0.0, 0.0, 0.0, 0.0]        # target flash after a hit
var touch_lane := {}                    # touch index -> lane
var combo := 0
var max_combo := 0
var counts := {"PERFECT": 0, "GREAT": 0, "GOOD": 0, "MISS": 0, "OK": 0, "NG": 0}
var judge_txt := ""
var judge_t := 0.0
var judge_col := Color.WHITE
var auto := false                       # test: hit every arrow perfectly (shotter boss mode "bot")
var bursts: Array = []                  # {p, c, life}

func _init(boss) -> void:
	b = boss; m = boss.m

# ---------------------------------------------------------------- the chart
func build() -> void:
	notes.clear()
	var hits: Array = []                # [t, len, who]
	for r in m.snd.vic.size():
		var k: String = b.clip_of(r)
		if k == "": continue
		var who := "j" if is_same(b.lips[k].c, b.J) else "p"
		for w in b.lips[k].words:
			var t0: float = b.clip_t0(r) + float(w[1])
			var dur: float = float(w[2]) - float(w[1])
			hits.append([t0, dur - 0.12 if dur >= HOLD_MIN else 0.0, who])
	hits.sort_custom(func(a, c): return a[0] < c[0])
	# fill stretches without singing on the beat (the chorus clips have no word times)
	var filled: Array = []
	var beat: float = b.BEAT
	var prev: float = FIRST_T - beat
	var end_t: float = b.SONG_END - 0.8
	for h in hits + [[end_t + beat, 0.0, "j"]]:
		var tb: float = ceilf((prev + 0.3) / beat) * beat
		while tb < float(h[0]) - 0.3 and tb < end_t:
			if tb >= FIRST_T: filled.append([tb, 0.0, "j" if tb < 8.4 or b._row_at(tb) % 2 == 0 else "p"])
			tb += beat
		if float(h[0]) <= end_t: filled.append(h)
		prev = maxf(prev, float(h[0]) + float(h[1]))
	filled.sort_custom(func(a, c): return a[0] < c[0])
	# lanes: never the same lane three times running; a jump (two arrows) on some row downbeats
	var rng := RandomNumberGenerator.new(); rng.seed = 20261212
	var last := -1; var run := 0; var busy_until := [-1.0, -1.0, -1.0, -1.0]
	var last_t := -9.0
	for h in filled:
		var t0: float = h[0]
		if t0 < FIRST_T or t0 - last_t < 0.18: continue
		var lane := rng.randi_range(0, 3)
		var tries := 0
		while tries < 8 and ((lane == last and run >= 2) or busy_until[lane] > t0 - 0.1):
			lane = rng.randi_range(0, 3); tries += 1
		run = run + 1 if lane == last else 1
		last = lane; last_t = t0
		notes.append({"t": t0, "lane": lane, "len": float(h[1]), "who": h[2], "state": 0, "res": ""})
		busy_until[lane] = t0 + float(h[1])
		var r: int = b._row_at(t0)
		if float(h[1]) == 0.0 and absf(t0 - b.rt(r)) < 0.06 and r % 4 == 0 and rng.randf() < 0.6:
			var l2 := (lane + rng.randi_range(1, 3)) % 4
			if busy_until[l2] < t0 - 0.1:
				notes.append({"t": t0, "lane": l2, "len": 0.0, "who": h[2], "state": 0, "res": ""})

# ---------------------------------------------------------------- input
func press(lane: int) -> void:
	if lane < 0 or lane > 3: return
	held[lane] = true
	var now: float = b.t
	var best := -1; var best_e := 1e9
	for i in range(first, notes.size()):
		var n: Dictionary = notes[i]
		if float(n.t) > now + W_GOOD: break
		if n.state != 0 or n.lane != lane: continue
		var e := absf(float(n.t) - now)
		if e < best_e: best_e = e; best = i
	if best < 0 or best_e > W_GOOD: return     # an empty tap costs nothing
	_judge(notes[best], best_e)

func release(lane: int) -> void:
	if lane < 0 or lane > 3: return
	held[lane] = false

func touch(pos: Vector2, idx: int, down: bool) -> void:
	if down:
		var lane := clampi(int(floor(pos.x / (m._right() / 4.0))), 0, 3)
		touch_lane[idx] = lane; press(lane)
	elif touch_lane.has(idx):
		var lane: int = touch_lane[idx]; touch_lane.erase(idx)
		if not lane in touch_lane.values(): release(lane)

func key(e: InputEventKey) -> void:
	var lane := -1
	match e.physical_keycode:
		KEY_LEFT, KEY_A, KEY_D: lane = 0
		KEY_DOWN, KEY_S, KEY_F: lane = 1
		KEY_UP, KEY_W, KEY_J: lane = 2
		KEY_RIGHT, KEY_K: lane = 3
	if lane < 0: return
	if e.pressed and not e.echo: press(lane)
	elif not e.pressed: release(lane)

# ---------------------------------------------------------------- scoring
func _judge(n: Dictionary, err: float) -> void:
	var res := "PERFECT" if err <= W_PERFECT else ("GREAT" if err <= W_GREAT else "GOOD")
	n.res = res
	counts[res] += 1
	var j: Array = JUDGE[res]
	combo += 1; max_combo = maxi(max_combo, combo)
	m.score += int(j[1]) + mini(combo, 100) * 2
	if n.who == "j": b.dmg_j += float(j[0])
	else: b.dmg_p += float(j[0])
	var c: Dictionary = b.J if n.who == "j" else b.P
	c.flash = 0.12
	glow[n.lane] = 0.18
	bursts.append({"p": Vector2(_lane_x(n.lane), REC_Y), "c": COLS[n.lane], "life": 0.3})
	_show(res, j[2])
	n.state = 1 if float(n.len) > 0.0 else 2
	if combo > 0 and combo % 50 == 0:
		b._call("%d COMBO!" % combo); m.hero3d.arm_kick("cheer", 0.8); m.snd.sfx("power", 0.5)

func _miss(n: Dictionary) -> void:
	n.state = 2; n.res = "MISS"
	counts.MISS += 1
	combo = 0
	_show("MISS", Color("ff3b3b"))
	b.hit_log.append([snappedf(b.t, 0.01), "miss"])
	b._hurt(MISS_DMG)

func _show(s: String, c: Color) -> void:
	judge_txt = s; judge_col = c; judge_t = 0.6

func accuracy() -> float:
	var tot: int = counts.PERFECT + counts.GREAT + counts.GOOD + counts.MISS
	if tot == 0: return 1.0
	return (counts.PERFECT * 1.0 + counts.GREAT * 0.7 + counts.GOOD * 0.4) / float(tot)

func grade() -> String:
	var a := accuracy()
	if counts.MISS == 0 and counts.GOOD == 0 and counts.GREAT == 0 and counts.PERFECT > 0: return "AAA"
	if a >= 0.95: return "AA"
	if a >= 0.85: return "A"
	if a >= 0.7: return "B"
	if a >= 0.55: return "C"
	return "D"

# ---------------------------------------------------------------- per frame
func tick(dt: float) -> void:
	var now: float = b.t
	judge_t -= dt
	for i in 4: glow[i] = maxf(0.0, glow[i] - dt)
	for bu in bursts: bu.life -= dt
	bursts = bursts.filter(func(bu): return bu.life > 0.0)
	if auto: _auto(now)
	for i in range(first, notes.size()):
		var n: Dictionary = notes[i]
		if float(n.t) > now + 0.5: break
		if n.state == 0 and now - float(n.t) > W_GOOD:
			_miss(n)
		elif n.state == 1:
			var t_end: float = float(n.t) + float(n.len)
			if now >= t_end:
				n.state = 2; counts.OK += 1; m.score += 150
				glow[n.lane] = 0.18; _show("OK!", Color("ffe234"))
				if n.who == "j": b.dmg_j += 1.5
				else: b.dmg_p += 1.5
			elif not held[n.lane] and now < t_end - 0.1:
				n.state = 2; counts.NG += 1; combo = 0
				_show("NG", Color("ff3b3b")); b._hurt(DROP_DMG)
	while first < notes.size() and notes[first].state == 2: first += 1

func _auto(now: float) -> void:
	for i in range(first, notes.size()):
		var n: Dictionary = notes[i]
		if float(n.t) > now: break
		if n.state == 0: press(n.lane)
	for l in 4:
		var keep := false
		for i in range(first, notes.size()):
			var n: Dictionary = notes[i]
			if float(n.t) > now: break
			if n.state == 1 and n.lane == l: keep = true
		if not keep: held[l] = false

# ---------------------------------------------------------------- drawing
func _lane_x(l: int) -> float:
	return m._right() * 0.5 + (l - 1.5) * LANE_W

func _arrow(p: Vector2, lane: int, s: float, col: Color, outline := false, width := 2.0) -> void:
	var pts := PackedVector2Array([Vector2(0, -1), Vector2(0.95, -0.05), Vector2(0.42, -0.05), Vector2(0.42, 0.9),
		Vector2(-0.42, 0.9), Vector2(-0.42, -0.05), Vector2(-0.95, -0.05)])
	var q := PackedVector2Array()
	for v in pts: q.append(p + (v * s).rotated(ROT[lane]))
	if outline:
		q.append(q[0]); m.draw_polyline(q, col, width, true)
	else:
		m.draw_colored_polygon(q, col)

func draw(R: float) -> void:
	var x0 := _lane_x(0) - LANE_W * 0.5; var x1 := _lane_x(3) + LANE_W * 0.5
	var top := REC_Y - AR - 8.0
	m.draw_rect(Rect2(x0 - 4, top, x1 - x0 + 8, m.FH - top), Color(0.04, 0.02, 0.1, 0.55))
	for l in range(1, 4):
		var lx := x0 + l * LANE_W
		m.draw_line(Vector2(lx, top), Vector2(lx, m.FH), Color(1, 1, 1, 0.07), 1.0)
	for l in 4:   # a lane lights up while it is held
		if held[l]: m.draw_rect(Rect2(x0 + l * LANE_W, top, LANE_W, m.FH - top), Color(COLS[l], 0.10))
	# the beat line: a flash across the targets on every beat
	var ph: float = fposmod(float(b.t), float(b.BEAT)) / float(b.BEAT)
	m.draw_line(Vector2(x0, REC_Y), Vector2(x1, REC_Y), Color(1, 1, 1, 0.25 * (1.0 - ph)), 2.0)
	# the targets
	for l in 4:
		var p := Vector2(_lane_x(l), REC_Y)
		var pressed: bool = held[l]
		var g: float = glow[l] / 0.18
		if g > 0.0: _arrow(p, l, AR * (1.0 + 0.35 * g), Color(COLS[l], 0.45 * g))
		_arrow(p, l, AR * (0.92 if pressed else 1.0), Color(1, 1, 1, 0.12 if not pressed else 0.3))
		_arrow(p, l, AR * (0.92 if pressed else 1.0), Color(1, 1, 1, 0.8 if pressed else 0.5), true, 2.0)
	# the arrows, latest drawn first so the nearest sits on top
	var now: float = b.t
	for i in range(notes.size() - 1, first - 1, -1):
		var n: Dictionary = notes[i]
		var y: float = REC_Y + (float(n.t) - now) * SPEED
		if y > m.FH + AR * 2.0: continue
		if n.state == 2 and n.res != "MISS": continue
		var col: Color = COLS[n.lane]
		var lx := _lane_x(n.lane)
		if float(n.len) > 0.0:
			var y_end: float = REC_Y + (float(n.t) + float(n.len) - now) * SPEED
			var y_head := maxf(y, REC_Y) if n.state == 1 else y
			var hcol := col if n.state != 2 else Color(0.4, 0.4, 0.4)
			m.draw_rect(Rect2(lx - AR * 0.5, y_head, AR, maxf(0.0, y_end - y_head)), Color(hcol, 0.55 if n.state == 1 else 0.4))
			m.draw_rect(Rect2(lx - AR * 0.5, y_head, AR, maxf(0.0, y_end - y_head)), Color(hcol.lightened(0.4), 0.8), false, 1.5)
			m.draw_circle(Vector2(lx, y_end), AR * 0.5, Color(hcol, 0.8))
			if n.state == 1: y = REC_Y
		if n.state == 2:   # a missed arrow keeps rising, greyed
			if y < top - AR: continue
			col = Color(0.35, 0.35, 0.4, 0.7)
		_arrow(Vector2(lx, y), n.lane, AR, Color(0, 0, 0, 0.35))
		_arrow(Vector2(lx, y), n.lane, AR * 0.86, col)
		_arrow(Vector2(lx, y), n.lane, AR * 0.86, Color(1, 1, 1, 0.75), true, 1.5)
	for bu in bursts:
		var a: float = bu.life / 0.3
		m.draw_arc(bu.p, AR + (1.0 - a) * 16.0, 0.0, TAU, 24, Color(bu.c, a), 2.5)

func draw_hud(R: float) -> void:
	var f := ThemeDB.fallback_font
	var cx := R * 0.5
	if judge_t > 0.0:
		var a := clampf(judge_t / 0.3, 0.0, 1.0)
		var sz := 22 + int(4.0 * clampf((judge_t - 0.45) / 0.15, 0.0, 1.0))
		var tw := f.get_string_size(judge_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x
		m.draw_string(f, Vector2(cx - tw * 0.5 + 2, 282), judge_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, Color(0, 0, 0, a * 0.6))
		m.draw_string(f, Vector2(cx - tw * 0.5, 280), judge_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, Color(judge_col, a))
	if combo >= 4:
		var s := "%d COMBO" % combo
		var tw2 := f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		m.draw_string(f, Vector2(cx - tw2 * 0.5, 300), s, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.85))
	# accuracy, top right under the score
	m.draw_string(f, Vector2(R - 130, 42), "%d%%  %s" % [int(round(accuracy() * 100.0)), grade()], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color("9aa3c7"))
	# the tap zones: a small arrow in each quarter of the screen, lit while held
	for l in 4:
		var p := Vector2(R * (l + 0.5) / 4.0, m.FH - 16.0)
		if absf(p.x - _lane_x(l)) < LANE_W * 2.5: continue   # the middle zones sit under the highway: no icon needed there
		_arrow(p, l, 9.0, Color(COLS[l], 0.55 if held[l] else 0.2))
		_arrow(p, l, 9.0, Color(1, 1, 1, 0.5), true, 1.0)

func summary() -> String:
	return "%s  %d%%  max combo %d  (perfect %d  great %d  good %d  miss %d  holds %d/%d)" % [grade(), int(round(accuracy() * 100.0)), max_combo,
		counts.PERFECT, counts.GREAT, counts.GOOD, counts.MISS, counts.OK, counts.OK + counts.NG]
