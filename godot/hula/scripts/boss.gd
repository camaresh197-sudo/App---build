extends Node
# Boss fight: Jeff and Patrick sing the victory song at the hero (Wren v37, 2026-12-10).
# A fixed 3D arena (no scrolling while the boss is on): the two bosses stand on a neon stage at the top of the screen,
# the hero is at the bottom and fires upward. Everything runs on the song clock (sound.gd beat_t), so every move,
# lip shape and attack lands on its word. The bosses cannot be killed: their bars drain with your hits, but never past a
# floor that follows the song; at the song's end Patrick punches Jeff in the groin (Jeff fades away), then punches
# himself (and fades away). Survive the song to win.
#
# Models: art/jeff_boss.glb (tools/boss_jeff/build_jeff.py), art/patrick.glb (tools/boss_starfish/build_patrick.py).
# Lip sync: data/data_jeff_lipsync.json, data/data_patrick_lipsync.json (frames from each clip file's start).
# QA: shotter.gd "boss" mode runs the whole song with a dodging bot and saves frames (see _boss_run there).
# Field coordinates (main.gd, 772 x 360 logical) map onto the world plane z = 0: U field units per metre, y up.

var m                                  # main.gd
const U := 62.0                        # field units per metre: Jeff (2.25 m with the hat) is 140 units tall
const CAM_D := 12.0                    # camera distance; the fov is set so the plane z = 0 spans the field exactly
const VS := 2.0                        # viewport pixels per field unit
const FOOT_Y := 168.0                  # the stage: bosses' feet
const HERO_TOP := 200.0                # the hero stays below this
const GAP := 0.55                      # metres between the two when they slap or punch (the builders' DUET_GAP)
const BEAT := 0.42                     # the victory song's beat (sound.gd VE * 4)
const SONG_END := 86.52                # the last row's end; the song is stopped here instead of looping
# difficulty (very hard, doable): a small hitbox, short invulnerability after a hit
const HERO_R := 6.0
const DMG := 9.0
const KISS_DMG := 14.0
const IFRAMES := 0.75
const HP_J := 260.0                    # hits for Jeff's bar to reach its floor
const HP_P := 200.0
const JEFF_LINES := ["A0", "A2", "E2", "E3", "E3fin", "D0", "D4", "D6"]
const BEAT_LOOPS := ["dance", "sing"]  # 50 frames, stretched onto 4 beats
const LOOPS := ["idle", "dance", "sing", "walk", "wilt"]
const RAINBOW := [Color("ff3b3b"), Color("ff9f1a"), Color("ffe234"), Color("3ddc55"), Color("3b8bff"), Color("a64dff")]

var vp: SubViewport
var cam: Camera3D
var J := {}
var P := {}
var t := 0.0                           # song time, s (0 = the song's first downbeat)
var started := false
var rows_t: Array = []                 # start time of each victory row
var tl: Array = []                     # [time, Callable] choreography, sorted
var tl_i := 0
var last_beat := -1
var bullets: Array = []
var sparks: Array = []                 # 2D bits: hit sparks, hearts floating up
var emit: Array = []                   # running emitters: {t1, every, next, fn}
var inv := 0.0
var stuck := 0.0
var fire_cd := 0.0
var call_txt := ""
var call_t := 0.0
var lyric := ""
var lyric_words: Array = []
var lyric_t0 := 0.0
var dmg_j := 0.0
var dmg_p := 0.0
var bar_j := 1.0
var bar_p := 1.0
var dead_j := false
var dead_p := false
var won_t := -1.0
var song_ended := false
var lips := {}                         # clip id -> {"who", "data"}
var finale := false
var peace := false                     # from the finale's punch on: no attacks
var hits_taken := 0                    # test stats (shotter boss mode)
var dmg_taken := 0.0
var hit_log: Array = []                # [song time, bullet kind]

# ---------------------------------------------------------------- setup
func _ready() -> void:
	vp = SubViewport.new()
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_2X
	vp.world_3d = World3D.new()
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	cam = Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.fov = rad_to_deg(2.0 * atan((m.FH * 0.5 / U) / CAM_D))
	cam.position = Vector3(0, 0, CAM_D)
	vp.add_child(cam)
	var sun := DirectionalLight3D.new(); sun.light_energy = 1.2; sun.rotation_degrees = Vector3(-35, 25, 0); vp.add_child(sun)
	var rim := DirectionalLight3D.new(); rim.light_energy = 0.6; rim.light_color = Color("ff7ad9"); rim.rotation_degrees = Vector3(-20, -150, 0); vp.add_child(rim)
	var env := Environment.new(); env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("c9b3ff"); env.ambient_light_energy = 0.6
	var we := WorldEnvironment.new(); we.environment = env; vp.add_child(we)
	J = _char("res://art/jeff_boss.glb", "jeff", 2.1)
	P = _char("res://art/patrick.glb", "patrick", 1.6)
	_load_lips("res://data/data_jeff_lipsync.json", J)
	_load_lips("res://data/data_patrick_lipsync.json", P)
	_resize()
	var R: float = m._right()
	J.pos = Vector2(R * 0.5 - 115.0, -60.0)
	P.pos = Vector2(R * 0.5 + 115.0, FOOT_Y)
	P.alpha = 0.0; _set_alpha(P, 0.0); P.node.visible = false
	_base(J, "idle"); _base(P, "idle")
	_rows()
	_timeline()

func _char(path: String, who: String, h: float) -> Dictionary:
	var c := {"who": who, "h": h, "pos": Vector2.ZERO, "mv": [], "alpha": 1.0, "mats": [], "base": "", "shot": "", "shot_end": 0.0,
			  "hold": false, "yaw": 0.0, "face": {}, "clip": "", "clip_t0": 0.0, "fade": [], "flash": 0.0}
	var ps: PackedScene = ResourceLoader.load(path)
	var n: Node3D = ps.instantiate()
	vp.add_child(n)
	c.node = n
	var aps := n.find_children("*", "AnimationPlayer", true, false)
	c.ap = aps[0] if aps.size() > 0 else null
	var meshes := n.find_children("*", "MeshInstance3D", true, false)
	c.mesh = null
	for mi in meshes:
		if (mi as MeshInstance3D).mesh and (mi as MeshInstance3D).mesh.get_blend_shape_count() > 0: c.mesh = mi
	if c.mesh == null and meshes.size() > 0: c.mesh = meshes[0]
	if c.ap:
		for nm in LOOPS:
			if c.ap.has_animation(nm): c.ap.get_animation(nm).loop_mode = Animation.LOOP_LINEAR
	return c

func _load_lips(path: String, c: Dictionary) -> void:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return
	var d = JSON.parse_string(f.get_as_text())
	if typeof(d) != TYPE_DICTIONARY: return
	for k in d.clips:
		lips[k] = {"c": c, "fps": float(d.fps), "shapes": d.shapes, "frames": d.clips[k].frames, "words": d.clips[k].get("words", []), "text": d.clips[k].get("text", "")}

func _resize() -> void:
	var sz := Vector2i(int(m._right() * VS), int(m.FH * VS))
	if vp.size != sz: vp.size = sz

func _rows() -> void:
	rows_t.clear()
	var acc := 0.0
	for r in m.snd.vic.size():
		rows_t.append(acc)
		acc += (8.0 if int(m.snd.vic[r][17]) == 1 else 16.0) * 0.105

func rt(r: int) -> float:
	return rows_t[r] if r < rows_t.size() else 999.0

# the clip on a row (sound.gd _vox_key), its file start on the song clock, and its words' start times
func clip_of(r: int) -> String:
	if r >= m.snd.vic.size(): return ""
	var B: Array = m.snd.vic[r]
	if int(B[11]) == 1: return ""
	var k: String = m.snd._vox_key(String(B[6]), int(B[7]))
	if int(B[13]) == 1 and k == "E3" and lips.has("E3fin"): k = "E3fin"
	return k if lips.has(k) else ""
func clip_t0(r: int) -> float:
	return rt(r) - 0.14            # the clip's 0.15 s lead-in: its file starts just before the row
func word_t(r: int, i: int) -> float:
	var k := clip_of(r)
	if k == "": return rt(r)
	var ws: Array = lips[k].words
	return clip_t0(r) + float(ws[clampi(i, 0, ws.size() - 1)][1])

func at(time: float, fn: Callable) -> void:
	tl.append([time, fn])

# ---------------------------------------------------------------- the choreography (one block per section of the song)
func _timeline() -> void:
	tl.clear()
	var R: float = m._right()
	var cx := R * 0.5
	var home_j := Vector2(cx - 115.0, FOOT_Y)
	var home_p := Vector2(cx + 115.0, FOOT_Y)
	var duo_j := Vector2(cx - GAP * U * 0.5, FOOT_Y)
	var duo_p := Vector2(cx + GAP * U * 0.5, FOOT_Y)
	# every sung line: the singer's lips and "sing" body, the caption, and HEART SHADES / STAR SPIN on the words
	for r in rows_t.size():
		var k := clip_of(r)
		if k == "": continue
		var c: Dictionary = lips[k].c
		var rr := r
		at(clip_t0(r), func(): _sing(c, rr))
		if is_same(c, J):
			for i in lips[k].words.size():
				var ii: int = i
				at(word_t(r, i) + 0.05, func(): _heart_shades(1.0 + (0.15 if finale else 0.0)))
		else:
			at(clip_t0(r) + 0.2, func(): _star_spin(rt(rr + 2) - 0.3, 3 if rr >= 19 else 2))
	# intro: Jeff drops onto the stage, lands with a STILETTO STOMP and tips his hat
	at(0.0, func(): _move(J, Vector2(home_j.x, -60.0), home_j, 0.0, 1.45, true); _call("JEFF"))
	at(1.45, func(): m.shake = 0.3; _stomp(J, 18, 90.0); _shot(J, "hat_tip"))
	# A0 "I am Jeff and I'm so gay": a vogue on "gay"
	at(word_t(1, 6), func(): _shot(J, "dance", 0.1, 1.0, 0.0, 1.2); _cape_fan(7, 110.0))
	# A2 "I like Jake's mom, cuz of Jake": hat tip on "mom", RAINBOW CAPE on the beats
	at(word_t(3, 3), func(): _shot(J, "hat_tip"))
	# Patrick materializes over the two bars before his first word, whole as he starts to sing
	at(clip_t0(5) - 2.4, func(): P.node.visible = true; _fade(P, 0.0, 1.0, 2.35); _hearts_at(P, 6); _call("PATRICK"))
	# A4 "Jake's mom plays with Jeff all day": points at Jeff on "Jeff"; Jeff blushes and waves back
	at(word_t(5, 4) - 0.2, func(): _shot(P, "point"); _look(P, -1))
	at(word_t(5, 4) + 0.1, func(): _blush(J, 2.5); _shot(J, "wave"); _hearts_at(J, 5))
	# A6 "To make Jeff feel proud and gay": Jeff struts on "proud", vogues on "gay"
	at(word_t(7, 4), func(): _base(J, "dance"); _blush(J, 2.0))
	at(word_t(7, 6), func(): _cape_fan(9, 120.0); _call("RAINBOW CAPE"))
	# hold: they come together for the chorus
	_chorus(9, duo_j, duo_p, false)
	at(rt(18), func(): _move(J, J.pos, home_j, rt(18), rt(19)); _move(P, P.pos, home_p, rt(18), rt(19)); _base(J, "idle"); _base(P, "idle"))
	# verse C, Patrick's: TAPE TRAP at each line, STAR SPIN; Jeff reacts
	for r in [19, 21, 23, 25]:
		at(rt(r), func(): _tape(3))
	at(word_t(19, 3) - 0.2, func(): _shot(J, "hat_tip"); _blush(J, 2.0))
	at(rt(21), func(): _stomp(J, 20, 95.0))
	at(word_t(23, 6) - 0.65, func(): _shot(J, "blow_kiss"))
	at(word_t(23, 6), func(): _kiss(J))
	# "What a shame hes so straight": Jeff's double take lands on "straight"
	at(word_t(25, 5) - 0.9, func(): _shot(J, "double_take"))
	at(word_t(25, 5) + 0.15, func(): _surprise(J, 1.5); _stomp(J, 24, 105.0); m.shake = 0.25)
	_chorus(27, duo_j, duo_p, false)
	# verse D: they stay close
	at(rt(36), func(): _move(J, J.pos, duo_j + Vector2(-14, 0), rt(36), rt(37)); _move(P, P.pos, duo_p + Vector2(14, 0), rt(36), rt(37)); _base(J, "idle"); _base(P, "idle"))
	# D0 "I lost my limp dick and balls": Jeff wilts, his hearts go limp and drop
	at(rt(37), func(): _shot(J, "wilt", 0.25, 1.0, 0.0, 0.0, true); _sad(J, 3.2))
	at(word_t(37, 3), func(): _limp_hearts(10))
	at(word_t(37, 6), func(): _limp_hearts(10); J.hold = false)
	# D2 "Stuck deep in Jakes ass": Patrick slides in and slaps Jeff's ass on "ass"
	at(rt(39), func(): _move(J, J.pos, duo_j, rt(39), rt(39) + 0.5); _move(P, P.pos, duo_p, rt(39), rt(39) + 0.5); _tape(2))
	at(word_t(39, 4) - 0.3, func(): _slap(P, J))
	# D4 "Oh woah is me": Jeff swoons, tears rain; Patrick blows him a kiss
	at(rt(41), func(): _shot(J, "woe", 0.2, 1.0, 0.0, 0.0, true); _sad(J, 3.3); _tears(3.2))
	at(word_t(41, 2), func(): _shot(P, "blow_kiss"); _look(P, -1))
	at(word_t(41, 2) + 0.65, func(): _kiss(P); _hearts_at(J, 6); J.hold = false)
	# D6 "Fucking retard im gay Jeff": angry, then points at Patrick on "gay", stomps on "Jeff"
	at(rt(43), func(): _face(J, "brow_angry", 0.9, 1.2))
	at(word_t(43, 3) - 0.2, func(): _shot(J, "point"); _blush(J, 2.0); _hearts_at(J, 6))
	at(word_t(43, 4), func(): _stomp(J, 24, 105.0); m.shake = 0.2)
	# final chorus: everything faster
	at(rt(44) + 0.8, func(): finale = true)
	_chorus(44, duo_j, duo_p, true)
	# "I'm dead from dick on this day": Patrick turns to Jeff and punches him in the groin on "dick"
	var hit_t := word_t(51, 3)
	at(word_t(51, 1), func(): _clear_bullets(); _base(J, "idle"); _base(P, "idle"); P.yaw = -PI * 0.5)
	at(hit_t - 0.4, func(): _shot(P, "punch", 0.12, 1.0, 0.0, 0.0, true))
	at(hit_t, _groin_hit)
	at(hit_t + 0.9, func(): _fade(J, 1.0, 0.0, 1.6); dead_j = true)
	# then he turns to the front and does the same to himself on the song's last hit
	at(rt(53) - 1.0, func(): P.yaw = 0.0; P.hold = false; _base(P, "idle"))
	at(rt(53) - 0.4, func(): _shot(P, "self_punch", 0.1, 1.0, 0.0, 0.0, true))
	at(rt(53), func(): _face(P, "surprised", 1.0, 9.0); _face(P, "tongue_out", 0.8, 9.0); m.shake = 0.5; _stars_burst(P.pos + Vector2(0, -40)))
	at(rt(53) + 0.8, func(): _fade(P, 1.0, 0.0, 1.6); dead_p = true)
	at(rt(53) + 3.0, func(): won_t = t)
	tl.sort_custom(func(a, b): return a[0] < b[0])

func _groin_hit() -> void:
	_shot(J, "groin_hit", 0.05, 1.0, 0.0, 0.0, true); _call("GROIN PUNCH!"); m.shake = 0.5
	_face(J, "peek", 1.0, 9.0); _face(J, "open", 0.7, 9.0); _face(J, "brow_sad", 1.0, 9.0); _stars_burst(J.pos + Vector2(0, -60))
func _come_together(dj: Vector2, dp: Vector2, t0: float, t1: float) -> void:
	_move(J, J.pos, dj, t0, t1); _move(P, P.pos, dp, t0, t1)
	_look(J, 1); _look(P, -1); _hearts_at(J, 4); _hearts_at(P, 4)

# one chorus: the hold row before it brings them together; 8 bars, a line every two. Patrick sings E0, E1; Jeff E2, E3.
func _chorus(hold_row: int, duo_j: Vector2, duo_p: Vector2, fin: bool) -> void:
	var r0 := hold_row + 1
	at(rt(hold_row), _come_together.bind(duo_j, duo_p, rt(hold_row), rt(r0)))
	at(rt(r0), func(): _base(J, "dance"); _base(P, "dance"); _call("BOOTY SLAP"))
	# E0 "Jeff is gay so gay": Patrick slaps Jeff's ass on both "gay"s
	for i in [2, 4]:
		at(word_t(r0, i) - 0.3, func(): _slap(P, J))
	# E1 "Jeff shit his pants today": Patrick points at him, Jeff does a double take; DROOL RAIN
	at(word_t(r0 + 2, 1) - 0.2, func(): _shot(P, "point"))
	at(word_t(r0 + 2, 2) - 0.5, func(): _shot(J, "double_take"))
	at(rt(r0 + 2), func(): _drool(rt(r0 + 4) - 0.2, 0.21 if fin else 0.3); _call("DROOL RAIN"))
	# E2 "I suck on dick all day": Jeff blows Patrick a kiss on "suck", Patrick throws one back on "day"
	at(word_t(r0 + 4, 1) - 0.65, func(): _shot(J, "blow_kiss"))
	at(word_t(r0 + 4, 1), func(): _kiss(J); _blush(P, 2.5); _call("BLOWN KISS"))
	at(word_t(r0 + 4, 5) - 0.65, func(): _shot(P, "blow_kiss"))
	at(word_t(r0 + 4, 5), func(): _kiss(P); _blush(J, 2.5))
	# E3 "Gay gay gay fuck im so gay" (fin: E3fin, handled by the finale): Jeff slaps Patrick on each "gay", Patrick slaps back
	if not fin:
		for i in [0, 1, 2]:
			at(word_t(r0 + 6, i) - 0.3, func(): _slap(J, P))
		at(word_t(r0 + 6, 6) - 0.3, func(): _slap(P, J))

# ---------------------------------------------------------------- per-frame
func tick(dt: float) -> void:
	_resize()
	if not started:
		started = true
	t = m.snd.now - m.snd.beat_t
	if not song_ended and t >= SONG_END - 0.25:
		song_ended = true
		m.snd.end_song()
	while tl_i < tl.size() and tl[tl_i][0] <= t:
		(tl[tl_i][1] as Callable).call(); tl_i += 1
	var b := int(floor(t / BEAT))
	if b != last_beat and t >= 0.0:
		last_beat = b; _on_beat(b)
	for e in emit:
		while t >= e.next and e.next < e.t1:
			(e.fn as Callable).call(); e.next += e.every
	emit = emit.filter(func(e): return e.next < e.t1)
	_hero(dt)
	_bullets(dt)
	for c in [J, P]: _update_char(c, dt)
	for s in sparks:
		s.p += s.v * dt; s.life -= dt; s.v.y += s.get("g", 0.0) * dt
	sparks = sparks.filter(func(s): return s.life > 0.0)
	call_t -= dt
	_bars()
	if won_t >= 0.0 and t >= won_t and m.state == m.S.PLAY:
		m._finish(true)

# the beat: background attacks by section (special moves are in the timeline)
func _on_beat(b: int) -> void:
	if dead_j or t > word_t(51, 1) - 0.1: return
	var r := _row_at(t)
	var B: Array = m.snd.vic[r]
	var sec := String(B[6]); var inb := int(round((t - rt(r)) / BEAT))   # beat in the row, 0-3
	var fin := int(B[13]) == 1
	var spd := 1.15 if fin else 1.0
	if sec == "v-A":
		if inb == 0 and r >= 3: _cape_fan(5 if r < 5 else 7, 105.0)
		if inb == 2 and r >= 5: _stomp(J, 14, 80.0)
	elif sec == "v-B":
		if inb == 0: _cape_fan(9 if fin else 7, 115.0 * spd)
		if inb == 2 and int(B[7]) % 2 == 1: _stomp(J if int(B[7]) % 4 == 1 else P, 22 if fin else 18, 95.0 * spd)
		if fin and inb == 3: _cape_fan(5, 140.0)
	elif sec == "v-C":
		if inb == 2: _cape_fan(5, 100.0)
	elif sec == "v-D":
		if inb == 0 and int(B[7]) % 2 == 1: _stomp(P, 16, 90.0)

func _row_at(tm: float) -> int:
	var r := 0
	while r + 1 < rows_t.size() and rows_t[r + 1] <= tm + 0.001: r += 1
	return r

# ---------------------------------------------------------------- characters
func _update_char(c: Dictionary, dt: float) -> void:
	if c.mv.size() == 4:
		var u := clampf((t - float(c.mv[2])) / maxf(0.001, float(c.mv[3]) - float(c.mv[2])), 0.0, 1.0)
		var e := 1.0 - pow(1.0 - u, 3.0) if c.get("drop", false) else u * u * (3.0 - 2.0 * u)
		c.pos = (c.mv[0] as Vector2).lerp(c.mv[1], e)
		if u >= 1.0: c.mv = []; c.drop = false
	var R: float = m._right()
	var nd: Node3D = c.node
	nd.position = Vector3((c.pos.x - R * 0.5) / U, (m.FH * 0.5 - c.pos.y) / U, 0.0)
	nd.rotation.y = lerp_angle(nd.rotation.y, float(c.yaw), 1.0 - pow(0.001, dt))
	if c.shot != "" and not c.hold and t >= c.shot_end:
		c.shot = ""
		if c.ap and c.base != "": _play(c, c.base, 0.25)
	if c.fade.size() == 4:
		var u3 := clampf((t - float(c.fade[2])) / maxf(0.001, float(c.fade[3])), 0.0, 1.0)
		var a := lerpf(float(c.fade[0]), float(c.fade[1]), u3)
		_set_alpha(c, a)
		if u3 >= 1.0:
			c.fade = []
			if a >= 0.999: _clear_alpha(c)
			if a <= 0.001: nd.visible = false
	_face_update(c)

func _play(c: Dictionary, name: String, blend := 0.2, speed := 1.0) -> void:
	if c.ap == null or not c.ap.has_animation(name): return
	if name in BEAT_LOOPS: speed = (c.ap.get_animation(name).length / (4.0 * BEAT))
	c.ap.play(name, blend, speed)
	if name in BEAT_LOOPS:   # land the loop's beats on the song's
		c.ap.seek(fposmod(t, 4.0 * BEAT) * speed, true)

func _base(c: Dictionary, name: String) -> void:
	c.base = name
	if c.shot == "": _play(c, name)

# a one-shot: plays, then returns to the base loop (hold = stay on its last frame)
func _shot(c: Dictionary, name: String, blend := 0.12, speed := 1.0, from := 0.0, dur := 0.0, hold := false) -> void:
	if c.ap == null or not c.ap.has_animation(name) or c.get("dead_anim", false): return
	c.ap.play(name, blend, speed)
	if from > 0.0: c.ap.seek(from, true)
	var ln: float = c.ap.get_animation(name).length
	c.shot = name
	c.shot_end = t + (dur if dur > 0.0 else (ln - from) / speed)
	c.hold = hold
	if name in ["groin_hit", "self_punch"]: c.dead_anim = true

func _sing(c: Dictionary, r: int) -> void:
	var k := clip_of(r)
	c.clip = k; c.clip_t0 = clip_t0(r)
	if c.base == "idle": c.sang = true; _base(c, "sing")
	lyric = lips[k].text; lyric_words = lips[k].words; lyric_t0 = c.clip_t0

func _move(c: Dictionary, from: Vector2, to: Vector2, t0: float, t1: float, drop := false) -> void:
	c.mv = [from, to, t0, t1]; c.drop = drop

func _look(c: Dictionary, side: int) -> void:
	c.yaw = 0.3 * side
	var r := t + 1.6
	c.face["look"] = [side, r]

func _face(c: Dictionary, shape: String, w: float, secs: float) -> void:
	c.face[shape] = [w, t + secs]
func _blush(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "blush", 1.0, secs); _face(J, "smile", 0.8, secs)
	else: _face(P, "smile", 1.0, secs); _face(P, "derp", 0.4, secs)
func _sad(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "brow_sad", 1.0, secs); _face(J, "frown", 0.8, secs)
	else: _face(P, "frown", 1.0, secs)
func _surprise(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "peek", 1.0, secs); _face(J, "brow_up_L", 1.0, secs); _face(J, "brow_up_R", 1.0, secs)
	else: _face(P, "surprised", 1.0, secs)

func _face_update(c: Dictionary) -> void:
	var mi: MeshInstance3D = c.mesh
	if mi == null or mi.mesh == null: return
	var n: int = mi.mesh.get_blend_shape_count()
	var w := PackedFloat32Array(); w.resize(n)
	# lips: the clip's frame, interpolated
	if c.clip != "" and lips.has(c.clip):
		var L: Dictionary = lips[c.clip]
		var ft := (t - float(c.clip_t0)) * float(L.fps)
		var fr: Array = L.frames
		if ft >= 0.0 and ft < fr.size() - 1:
			var i := int(ft); var f := ft - i
			var a: Array = fr[i]; var bb: Array = fr[i + 1]
			for s in L.shapes.size():
				var idx := mi.find_blend_shape_by_name(L.shapes[s])
				if idx >= 0: w[idx] = lerpf(float(a[s]), float(bb[s]), f)
		elif ft >= fr.size() - 1:
			c.clip = ""
			if c.get("sang", false):
				c.sang = false
				if c.base == "sing": _base(c, "idle")
	# reactions on top
	for k in c.face.keys():
		var v: Array = c.face[k]
		if t > float(v[1]): c.face.erase(k); continue
		if k == "look":
			var nm := "look_right" if int(v[0]) < 0 else "look_left"
			var li := mi.find_blend_shape_by_name(nm)
			if li >= 0: w[li] = maxf(w[li], 0.7)
			continue
		var idx2 := mi.find_blend_shape_by_name(k)
		if idx2 >= 0: w[idx2] = maxf(w[idx2], float(v[0]) * clampf((float(v[1]) - t) / 0.3, 0.0, 1.0))
	for i2 in n: mi.set_blend_shape_value(i2, w[i2])

# fading: every surface gets a transparent copy of its material while the fade runs
func _fade(c: Dictionary, a0: float, a1: float, secs: float) -> void:
	c.fade = [a0, a1, t, secs]
func _set_alpha(c: Dictionary, a: float) -> void:
	c.alpha = a
	for mi in (c.node as Node).find_children("*", "MeshInstance3D", true, false):
		var msh: MeshInstance3D = mi
		if msh.mesh == null: continue
		for s in msh.mesh.get_surface_count():
			var mt = msh.get_surface_override_material(s)
			if mt == null:
				var src = msh.mesh.surface_get_material(s)
				if src == null or not (src is BaseMaterial3D): continue
				mt = (src as BaseMaterial3D).duplicate()
				(mt as BaseMaterial3D).transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
				msh.set_surface_override_material(s, mt)
				c.mats.append([msh, s, float((src as BaseMaterial3D).albedo_color.a)])
			var col: Color = (mt as BaseMaterial3D).albedo_color
			col.a = a * _orig_a(c, msh, s); (mt as BaseMaterial3D).albedo_color = col
func _orig_a(c: Dictionary, msh: MeshInstance3D, s: int) -> float:
	for e in c.mats:
		if e[0] == msh and e[1] == s: return float(e[2])
	return 1.0
func _clear_alpha(c: Dictionary) -> void:
	for e in c.mats: (e[0] as MeshInstance3D).set_surface_override_material(int(e[1]), null)
	c.mats = []

# ---------------------------------------------------------------- abilities
func _call(s: String) -> void:
	call_txt = s; call_t = 1.3

func eye(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(1.84 if is_same(c, J) else 1.42) * U)
func mouth(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(1.7 if is_same(c, J) else 1.3) * U)
func butt(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(0.92 if is_same(c, J) else 0.62) * U)
func core() -> Vector2:
	return m.player + Vector2(0, 4)

func _b(p: Vector2, v: Vector2, kind: String, r := 5.0, col := Color.WHITE, extra := {}) -> void:
	if peace: return
	var d := {"p": p, "v": v, "k": kind, "r": r, "c": col, "life": 12.0, "spin": randf() * TAU}
	d.merge(extra)
	bullets.append(d)

# HEART SHADES (Jeff): two hearts from his heart shades, aimed at the hero, on every word he sings
func _heart_shades(spd := 1.0) -> void:
	if dead_j: return
	var o := eye(J)
	var a := (core() - o).angle()
	for s in [-1, 1]:
		_b(o + Vector2(7 * s, 0), Vector2.from_angle(a + s * 0.12) * 165.0 * spd, "heart", 6.0, Color("ff4fa3"))
# RAINBOW CAPE (Jeff): a fan of six colours swept off his cape toward the hero
func _cape_fan(n: int, spd: float) -> void:
	if dead_j: return
	var o: Vector2 = J.pos + Vector2(0, -0.9 * U)
	var a: float = (core() - o).angle()
	var spread := deg_to_rad(80.0)
	for i in n:
		var u := (float(i) / maxf(1.0, n - 1.0)) - 0.5
		_b(o, Vector2.from_angle(a + u * spread) * spd, "orb", 5.0, RAINBOW[i % RAINBOW.size()])
# STILETTO STOMP (either): a ring from the feet, with one random gap
func _stomp(c: Dictionary, n: int, spd: float) -> void:
	if (is_same(c, J) and dead_j) or (is_same(c, P) and (dead_p or P.alpha < 0.5)): return
	var gap := randi() % n
	var off := randf() * TAU
	for i in n:
		if i == gap or i == (gap + 1) % n: continue
		var a := off + TAU * i / n
		_b(c.pos + Vector2(0, -6), Vector2.from_angle(a) * spd, "orb", 4.5, Color("ffd1f0") if is_same(c, J) else Color("d980ff"))
	_call("STILETTO STOMP" if is_same(c, J) else "STARFISH STOMP")
# STAR SPIN (Patrick): spiral arms of stars from his head while he sings
func _star_spin(until: float, arms: int) -> void:
	var st := {"a": randf() * TAU, "arms": arms}
	_call("STAR SPIN")
	emit.append({"t1": until, "every": 0.105 * 2.0, "next": t, "fn": _star_tick.bind(st)})
func _star_tick(st: Dictionary) -> void:
	if dead_p or P.alpha < 0.9: return
	st.a += 0.42
	for k in int(st.arms):
		var a: float = float(st.a) + TAU * k / float(st.arms)
		_b(eye(P), Vector2.from_angle(a) * (95.0 if not finale else 110.0), "star", 5.5, Color("ffe066"))
# TAPE TRAP (Patrick): clear strips drift down; touching one glues the hero (slow, no damage)
func _tape(n: int) -> void:
	if dead_p or P.alpha < 0.5: return
	var R: float = m._right()
	for i in n:
		var x := randf_range(60.0, R - 60.0)
		_b(Vector2(x, FOOT_Y - 10 - randf() * 30.0), Vector2(randf_range(-12, 12), randf_range(48, 64)), "tape", 18.0, Color(0.85, 0.95, 1.0, 0.55), {"ang": randf_range(-0.4, 0.4)})
	_call("TAPE TRAP")
# DROOL RAIN (Patrick): drops off his buck teeth, falling under gravity
func _drool(until: float, every: float) -> void:
	emit.append({"t1": until, "every": every, "next": t, "fn": _drool_tick})
func _drool_tick() -> void:
	if dead_p: return
	for k in 2:
		_b(mouth(P), Vector2(randf_range(-110, 110), randf_range(-60, 10)), "drop", 4.5, Color("bfefff"), {"g": 160.0})
# BLOWN KISS (either): a big slow heart that homes on the hero; shoot it 6 times to pop it
func _kiss(c: Dictionary) -> void:
	var o := mouth(c)
	_b(o, (core() - o).normalized() * 70.0, "kiss", 12.0, Color("ff2e88"), {"hp": 6.0, "home": 2.6, "dmg": KISS_DMG})
	_hearts_at(c, 3)
# BOOTY SLAP (duet): one slaps the other's butt; a ring of hearts bursts from the slap
func _slap(who: Dictionary, on: Dictionary) -> void:
	if peace or (is_same(who, J) and dead_j) or (is_same(who, P) and dead_p): return
	_shot(who, "slap", 0.08, 1.0, 0.1)
	at_now(0.3, _slap_land.bind(on))
func _slap_land(on: Dictionary) -> void:
	if peace: return
	_shot(on, "slapped", 0.06); _blush(on, 2.0); _hearts_at(on, 4)
	var o := butt(on)
	var n := 22 if finale else 18
	var off := randf() * TAU
	for i in n:
		_b(o, Vector2.from_angle(off + TAU * i / n) * (115.0 if finale else 100.0), "heart", 5.5, RAINBOW[i % RAINBOW.size()])
# limp hearts (D0): hearts that fall out of his shades and drop
func _limp_hearts(n: int) -> void:
	for i in n:
		_b(eye(J), Vector2(randf_range(-120, 120), randf_range(-70, -20)), "heart", 5.5, Color("ff8fc8"), {"g": 140.0})
# tears (D4): a curtain of tear drops across the screen with gaps
func _tears(secs: float) -> void:
	emit.append({"t1": t + secs, "every": 0.21, "next": t, "fn": _tear_tick})
	_call("TEAR RAIN")
func _tear_tick() -> void:
	var R: float = m._right()
	var gap := randf_range(80.0, R - 80.0)
	for i in 9:
		var x := R * (float(i) + randf()) / 9.0
		if absf(x - gap) < 50.0: continue
		_b(Vector2(x, -10), Vector2(0, 120 + randf() * 30.0), "drop", 4.0, Color("7fd0ff"))
func _clear_bullets() -> void:
	peace = true
	for bl in bullets: _hearts(bl.p, 1)
	bullets.clear(); emit.clear()

func at_now(delay: float, fn: Callable) -> void:
	tl.insert(tl_i, [t + delay, fn])
	# keep order: the new event sits before later ones
	var i := tl_i
	while i + 1 < tl.size() and tl[i][0] > tl[i + 1][0]:
		var tmp = tl[i]; tl[i] = tl[i + 1]; tl[i + 1] = tmp; i += 1

func _hearts_at(c: Dictionary, n: int) -> void:
	_hearts(c.pos + Vector2(0, -(c.h + 0.1) * U), n)
func _hearts(p: Vector2, n: int) -> void:
	for i in n:
		sparks.append({"p": p + Vector2(randf_range(-14, 14), 0), "v": Vector2(randf_range(-20, 20), randf_range(-60, -30)), "life": 1.2, "k": "heart", "c": Color("ff5fae")})
func _stars_burst(p: Vector2) -> void:
	for i in 16:
		sparks.append({"p": p, "v": Vector2.from_angle(TAU * i / 16.0) * randf_range(60, 120), "life": 0.8, "k": "star", "c": Color("fff36b")})

# ---------------------------------------------------------------- the hero, bullets, damage
func _hero(dt: float) -> void:
	var R: float = m._right()
	var k := 1.0 - pow(0.00001 if stuck <= 0.0 else 0.2, dt)
	m.player = m.player.lerp(m.target, k)
	m.player = m.player.clamp(Vector2(24, HERO_TOP), Vector2(R - 24, m.FH - 16))
	stuck = maxf(0.0, stuck - dt)
	inv = maxf(0.0, inv - dt)
	m.hp = minf(m.hp + float(m.deck.st.regen) * dt, float(m.deck.st.max_hp))
	m.deck.tick_shield(dt)
	fire_cd -= dt
	if fire_cd <= 0.0 and m.state == m.S.PLAY:
		fire_cd = 0.22
		var n: int = 1 + int(m.deck.st.extra)
		for i in n:
			var off: float = (i - (n - 1) / 2.0) * 9.0
			m.shots.append({"p": m.player + Vector2(off, -30), "v": Vector2(0, -560), "d": float(m.deck.st.dmg)})
		m.snd.sfx("shoot", 0.6)

func _bullets(dt: float) -> void:
	var R: float = m._right()
	var c := core()
	for s in m.shots:
		s.p += s.v * dt
		for bl in bullets:
			if bl.k == "kiss" and s.p.distance_to(bl.p) < bl.r + 4.0:
				bl.hp -= float(s.get("d", 1.0)); s.p.y = -9999
				if bl.hp <= 0.0: bl.life = 0.0; _hearts(bl.p, 5); m.score += 5
		for cc in [J, P]:
			if is_same(cc, P) and (P.alpha < 0.6 or dead_p): continue
			if is_same(cc, J) and dead_j: continue
			var hb := Rect2(cc.pos.x - 22.0, cc.pos.y - cc.h * U * 0.95, 44.0, cc.h * U * 0.95)
			if hb.has_point(s.p):
				var d: float = float(s.get("d", 1.0))
				if randf() < float(m.deck.st.crit): d *= 2.0
				if is_same(cc, J): dmg_j += d
				else: dmg_p += d
				m.score += 1
				sparks.append({"p": s.p, "v": Vector2(randf_range(-40, 40), randf_range(20, 60)), "life": 0.25, "k": "spark", "c": Color("fff7c2")})
				s.p.y = -9999
				m.snd.sfx("hit", 0.5)
				break
	m.shots = m.shots.filter(func(s): return s.p.y > -40.0)
	for bl in bullets:
		bl.life -= dt
		if bl.has("home") and bl.home > 0.0:
			bl.home -= dt
			var want: Vector2 = (c - bl.p).normalized() * bl.v.length()
			bl.v = bl.v.lerp(want, minf(1.0, dt * 1.8))
		if bl.has("g"): bl.v.y += float(bl.g) * dt
		bl.p += bl.v * dt
		bl.spin += dt * 3.0
		if bl.k == "tape":
			var lp: Vector2 = (c - bl.p).rotated(-float(bl.ang))
			if absf(lp.x) < bl.r + HERO_R and absf(lp.y) < 5.0 + HERO_R:
				if stuck <= 0.0: m.snd.sfx("hurt", 0.5); _call("STUCK!")
				stuck = 1.4; bl.life = 0.0
			continue
		if inv <= 0.0 and bl.p.distance_to(c) < bl.r * 0.8 + HERO_R:
			bl.life = 0.0
			hit_log.append([snappedf(t, 0.01), bl.k])
			_hurt(float(bl.get("dmg", DMG)))
	bullets = bullets.filter(func(bl): return bl.life > 0.0 and bl.p.x > -40.0 and bl.p.x < R + 40.0 and bl.p.y < m.FH + 40.0 and bl.p.y > -120.0)

func _hurt(d: float) -> void:
	if int(m.deck.st.shield) > 0:
		m.deck.st.shield -= 1; inv = IFRAMES; return
	m.hp -= d; inv = IFRAMES; hits_taken += 1; dmg_taken += d
	if has_meta("god"): m.hp = maxf(m.hp, 1.0)   # test harness: count the hits, never die
	m.shake = 0.25; m.snd.sfx("hurt"); m.hero3d.react("pain", 0.6); m.hero3d.arm_kick("flinch", 0.5)

# the bars: your hits drain them, but never past a floor that follows the song (they cannot really be hurt)
func _bars() -> void:
	var fj := 0.05 + 0.95 * pow(clampf(1.0 - t / 80.0, 0.0, 1.0), 1.15)
	var fp := 0.05 + 0.95 * pow(clampf(1.0 - (t - 8.4) / 72.0, 0.0, 1.0), 1.15)
	var tj := 0.0 if dead_j else maxf(1.0 - dmg_j / HP_J, fj)
	var tp := 0.0 if dead_p else maxf(1.0 - dmg_p / HP_P, fp)
	bar_j = lerpf(bar_j, tj, 0.08)
	bar_p = lerpf(bar_p, tp, 0.08)

# ---------------------------------------------------------------- drawing (main.gd calls these)
func draw_bg(R: float) -> void:
	var h: float = m._vis_h()
	# a still disco stage in the sky: no scrolling during the fight
	for i in int(ceil(h / 10.0)):
		var u := clampf(i / 35.0, 0.0, 1.0)
		m.draw_rect(Rect2(0, i * 10, R, 10), Color("2a0f3d").lerp(Color("7a2a6e"), u))
	for k in 40:
		var sx := fmod(k * 97.3, R); var sy := fmod(k * 53.1, m.FH - 40.0)
		var tw := 0.4 + 0.6 * absf(sin(t * 2.0 + k))
		m.draw_circle(Vector2(sx, sy), 1.2, Color(1, 1, 1, 0.5 * tw))
	for k in 3:   # spotlights sweeping on the beat
		var a := sin(t * 0.9 + k * 2.1) * 0.35
		var top := Vector2(R * (0.2 + 0.3 * k), -10)
		var bot := Vector2(R * 0.5 + tan(a) * 260.0, FOOT_Y + 6)
		var cols: Array = [Color(1, 0.3, 0.7, 0.10), Color(0.5, 0.4, 1, 0.10), Color(1, 0.9, 0.3, 0.08)]
		var col: Color = cols[k]
		m.draw_colored_polygon(PackedVector2Array([top, bot + Vector2(-55, 0), bot + Vector2(55, 0)]), col)
	# the neon stage the bosses stand on
	var x0 := R * 0.5 - 230.0; var x1 := R * 0.5 + 230.0
	m.draw_colored_polygon(PackedVector2Array([Vector2(x0, FOOT_Y), Vector2(x1, FOOT_Y), Vector2(x1 - 30, FOOT_Y + 16), Vector2(x0 + 30, FOOT_Y + 16)]), Color("3b1550"))
	var pulse := 0.6 + 0.4 * absf(sin(t * PI / BEAT))
	m.draw_line(Vector2(x0, FOOT_Y), Vector2(x1, FOOT_Y), Color(1, 0.35, 0.8, pulse), 2.5)
	m.draw_line(Vector2(x0 + 30, FOOT_Y + 16), Vector2(x1 - 30, FOOT_Y + 16), Color(0.6, 0.5, 1, 0.6), 1.5)

func draw_field(R: float) -> void:
	m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, m.FH), false)
	for s in sparks:
		var a := clampf(s.life * 2.0, 0.0, 1.0)
		if s.k == "heart": _heart(s.p, 5.0, Color(s.c, a))
		elif s.k == "star": _star(s.p, 5.0, s.life * 6.0, Color(s.c, a))
		else: m.draw_circle(s.p, 2.0, Color(s.c, a))
	for s in m.shots: m.draw_rect(Rect2(s.p - Vector2(2, 8), Vector2(4, 16)), Color(1, 0.9, 0.3))
	for bl in bullets:
		match bl.k:
			"heart": _heart(bl.p, bl.r, bl.c)
			"kiss":
				_heart(bl.p, bl.r + 2.0 + sin(t * 10.0), Color(1, 1, 1, 0.8)); _heart(bl.p, bl.r, bl.c)
			"star": _star(bl.p, bl.r + 1.0, bl.spin, bl.c)
			"tape":
				var xf := Transform2D(float(bl.ang), bl.p)
				m.draw_set_transform_matrix(xf)
				m.draw_rect(Rect2(-bl.r, -5, bl.r * 2.0, 10), bl.c)
				m.draw_rect(Rect2(-bl.r, -5, bl.r * 2.0, 10), Color(1, 1, 1, 0.8), false, 1.0)
				m.draw_set_transform(Vector2.ZERO)
			_:
				m.draw_circle(bl.p, bl.r + 1.5, Color(bl.c, 0.35)); m.draw_circle(bl.p, bl.r, bl.c); m.draw_circle(bl.p, bl.r * 0.45, Color(1, 1, 1, 0.9))
	var blink := inv > 0.0 and int(t * 20.0) % 2 == 0
	if not blink: m._hero(m.player, m.t)
	if stuck > 0.0: m.draw_rect(Rect2(m.player - Vector2(26, 6), Vector2(52, 12)), Color(0.85, 0.95, 1.0, 0.45))
	m.draw_circle(core(), HERO_R + 1.5, Color(0, 0, 0, 0.5))
	m.draw_circle(core(), HERO_R - 1.0, Color("7dffb0"))

func draw_hud(R: float) -> void:
	var f := ThemeDB.fallback_font
	var w := 200.0
	var y := 30.0
	_bar(Vector2(R * 0.5 - w - 8, y), w, bar_j, "JEFF", Color("ff4fa3"))
	if P.node.visible or dead_p: _bar(Vector2(R * 0.5 + 8, y), w, bar_p, "PATRICK", Color("b44dff"))
	if call_t > 0.0:
		var a := clampf(call_t, 0.0, 1.0)
		var tw := f.get_string_size(call_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x
		m.draw_string(f, Vector2(R * 0.5 - tw * 0.5 + 2, 72), call_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color(0, 0, 0, a * 0.6))
		m.draw_string(f, Vector2(R * 0.5 - tw * 0.5, 70), call_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color(1, 0.85, 0.3, a))
	# the line being sung, word by word, at the foot of the screen
	if lyric != "" and t - lyric_t0 < 3.6:
		var x := 0.0
		var widths: Array = []
		for wd in lyric_words: widths.append(f.get_string_size(String(wd[0]) + " ", HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x)
		var tot := 0.0
		for v in widths: tot += v
		x = R * 0.5 - tot * 0.5
		for i in lyric_words.size():
			var on := t - lyric_t0 >= float(lyric_words[i][1])
			m.draw_string(f, Vector2(x, m.FH - 6), String(lyric_words[i][0]), HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("ffd32a") if on else Color(1, 1, 1, 0.45))
			x += widths[i]

func _bar(p: Vector2, w: float, v: float, label: String, col: Color) -> void:
	var f := ThemeDB.fallback_font
	m.draw_rect(Rect2(p, Vector2(w, 10)), Color(0, 0, 0, 0.5))
	m.draw_rect(Rect2(p, Vector2(w * clampf(v, 0.0, 1.0), 10)), col)
	m.draw_rect(Rect2(p, Vector2(w, 10)), Color(1, 1, 1, 0.5), false, 1.0)
	m.draw_string(f, p + Vector2(0, -3), label, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color.WHITE)

func _heart(p: Vector2, r: float, col: Color) -> void:
	m.draw_circle(p + Vector2(-r * 0.5, -r * 0.2), r * 0.55, col)
	m.draw_circle(p + Vector2(r * 0.5, -r * 0.2), r * 0.55, col)
	m.draw_colored_polygon(PackedVector2Array([p + Vector2(-r, 0), p + Vector2(r, 0), p + Vector2(0, r * 1.05)]), col)
func _star(p: Vector2, r: float, rot: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for i in 10:
		var rr := r if i % 2 == 0 else r * 0.45
		pts.append(p + Vector2.from_angle(rot + TAU * i / 10.0) * rr)
	m.draw_colored_polygon(pts, col)
