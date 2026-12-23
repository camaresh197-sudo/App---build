extends RefCounted
# The end of the pillar level (user, 2026-12-22): the hero rips Jeff's heart out and Jeff sings himself to death over it.
# One song (audio/pillar/pillar_outro.ogg, built by tools/pillar_audio/build_outro.py); every cut is timed on its marks. Skippable.
const Fx := preload("res://scripts/pillar_fx.gd")
const Moves := preload("res://scripts/pillar_moves.gd")
const DATA := "res://data/data_pillar_outro.json"
const TOP := 238.0

var L; var S                     # pillar.gd, its `dress` (pillar_show.gd)
var d := {}; var mk := {}
var t := 0.0; var _t0 := 0.0
var az := 0.0; var tc := Vector3.BACK; var rt := Vector3.RIGHT
var p: AudioStreamPlayer
var heart: Node3D; var hmi: MeshInstance3D; var hmt: ShaderMaterial; var hglow: MeshInstance3D
var cables: Array = []; var wires: MeshInstance3D; var wire_mt: Material
var hole: Node3D
var flames: Array = []           # a candle for every dancer
var glit: MultiMeshInstance3D; var gv: Array = []; var glit_t := -1.0
var js := 2.6
var dark := 0.0
var _hb := 0.0
var finished := false

func _init(level) -> void:
	L = level; S = L.dress
	var j = JSON.parse_string(FileAccess.get_file_as_string(DATA)) if FileAccess.file_exists(DATA) else null
	if j is Dictionary: d = j
	mk = d.get("marks", {"grab": 1.65, "rip": 2.85, "beat": 5.0, "song": 8.5714, "bar": 3.5714, "squeeze": 32.97, "pop": 33.77, "fall": 34.02, "over": 35.87, "encore": 37.67, "drop": 38.77, "park": 39.87, "end": 42.77})
	S.lips = d.get("lips", {}); S._fired.clear()
	az = L.fa; tc = Vector3(sin(az), 0, cos(az)); rt = Vector3(cos(az), 0, -sin(az))
	p = AudioStreamPlayer.new(); p.bus = "AnthemVox"; p.volume_db = -1.5; L.add_child(p)
	var f := str(d.get("file", ""))
	if f != "" and ResourceLoader.exists(f): p.stream = load(f); p.play()
	L._armor_set_vis(9); L.play._heart_on(false)
	if L.jap: L.jap.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL      # every pose here is a held frame; bones may be moved on top of it
	heart = Node3D.new(); L.world.add_child(heart)
	hmt = Fx.RobotShell.material(); hmt.set_shader_parameter("use_vertex", false); hmt.set_shader_parameter("paint", Vector3(1.0, 0.03, 0.16)); hmt.set_shader_parameter("gloss", 0.95)
	hmi = Fx.node(heart, Fx.heart(), hmt)
	var gold := Fx.paint(Color("ffc531"), 1.0)                                  # gold valves and a gold band: a showman's heart
	for q in [[-0.42, 0.62, 18.0, 0.20], [0.05, 0.40, -6.0, 0.17], [0.46, 0.66, -22.0, 0.20]]:
		Fx.node(hmi, Fx._cyl(q[3], q[3] * 1.15, 0.5, 16), gold, Vector3(q[0], q[1], 0), Vector3(0, 0, q[2]))
		Fx.node(hmi, Fx._tor(q[3] * 0.72, q[3] * 1.35, 20, 8), gold, Vector3(q[0], q[1], 0) + Vector3(-sin(deg_to_rad(q[2])), cos(deg_to_rad(q[2])), 0) * 0.25, Vector3(0, 0, q[2]))
	var bx: Array = []; var bc: Array = []                                       # rhinestones
	for i in 60:
		var y := 1.0 - 2.0 * (float(i) + 0.5) / 60.0; var a := float(i) * 2.39996; var w := sqrt(1.0 - y * y)
		var n := Vector3(cos(a) * w, y, sin(a) * w); var ax := absf(n.x)
		bx.append(Transform3D(Basis.from_scale(Vector3.ONE * (0.7 + 0.5 * fposmod(float(i) * 0.37, 1.0))), Vector3(n.x * 1.03, n.y * 0.93 + 0.72 * pow(ax, 0.72) * (1.0 - 0.18 * ax) - 0.30, n.z * (0.57 + 0.10 * ax)))); bc.append(Color("ffd6e6") if i % 3 else Color("fff2b0"))
	Fx.batch(hmi, Fx._sph(0.045, 6), bx, bc)
	hglow = Fx.halo(heart, 3.4, Color(1.0, 0.15, 0.35, 0.8)); heart.visible = false
	wire_mt = Fx.paint(Color("7a0a14"), 0.7, 0.15); wires = Fx.node(L.world, ImmediateMesh.new(), wire_mt)
	var ba := BoneAttachment3D.new(); L.jskel.add_child(ba); ba.bone_name = "chest"          # what is left in his chest: a dark hole
	hole = Node3D.new(); ba.add_child(hole); hole.position = Vector3(0.0, 0.03, 0.235); hole.visible = false
	Fx.node(hole, Fx._sph(0.085, 18), L._get_mat(Color("0a0410"), "sky")).scale = Vector3(1.0, 1.0, 0.35)
	Fx.node(hole, Fx._tor(0.075, 0.105, 28, 8), Fx.paint(Color("7a0410"), 0.6, 0.2), Vector3(0, 0, 0.012), Vector3(90, 0, 0))
	for dd in L.dancers:
		var c := Node3D.new(); L.world.add_child(c); c.visible = false
		Fx.node(c, Fx._cyl(0.035, 0.04, 0.24, 8), L._get_mat(Color("fff4dc"), "sky")); Fx.halo(c, 0.9, Color(1.0, 0.72, 0.25, 0.95)).position.y = 0.2; flames.append(c)
	var g := MultiMesh.new(); g.transform_format = MultiMesh.TRANSFORM_3D; g.use_colors = true; g.mesh = Fx._box(Vector3(0.10, 0.10, 0.02)); g.instance_count = 420
	for i in 420:
		var v := Vector3(randfn(0.0, 1.0), randfn(0.3, 1.0), randfn(0.0, 1.0)).normalized() * randf_range(2.0, 9.5); gv.append([v, Vector3(randf(), randf(), randf()).normalized(), randf_range(4.0, 14.0)])
		g.set_instance_color(i, [Color("ff2f6a"), Color("ffd23e"), Color.WHITE, Color("ff9ad0"), Color("7fe9ff")][i % 5])
	glit = MultiMeshInstance3D.new(); glit.multimesh = g; var gm := StandardMaterial3D.new(); gm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; gm.vertex_color_use_as_albedo = true; gm.vertex_color_is_srgb = true; gm.cull_mode = BaseMaterial3D.CULL_DISABLED
	glit.material_override = gm; glit.visible = false; L.world.add_child(glit)

func stop() -> void:
	if p: p.stop()

func seek(v: float) -> void:
	t = v
	if p and p.stream: p.play(v)

func can_skip() -> bool: return t > 1.0 and not finished
func skip() -> void:
	if can_skip(): _end()

func _end() -> void:
	if finished: return
	finished = true; stop(); L._win()

func bar(k: float) -> float: return float(mk["song"]) + k * float(mk["bar"])

func song_t() -> float: return float(mk["song"])
# his heart beats "I am Jeff and I'm so gay": seven even beats and a rest to the bar (build_outro.py HOOK), until the fist closes
const HOOK := [0.75, 0.75, 1.0, 0.7, 0.8, 0.8, 1.1, 0.0]
func beat_k(ago := 0.0) -> float:
	var at := t - ago
	if at > float(mk["squeeze"]): return 0.0
	var sl := float(mk["bar"]) / 8.0; var x := fposmod((at - song_t()) / sl, 8.0); var i := int(x); var f := (x - float(i)) * sl
	var k: float = HOOK[i] * (minf(1.0, f / 0.035) * exp(-f * 8.5) + 0.35 * (exp(-(f - 0.17) * 14.0) if f > 0.17 else 0.0))
	return minf(k, 1.1)

func _arm(base: String, r: Vector3, l := Vector3.INF) -> Array:      # a key pose with the right (and left) hand somewhere else
	var k: Array = Moves.key(base); k.append(0.0); k[5] = r
	if l != Vector3.INF: k[4] = l
	k[8] = Vector2(Moves._out(k[4]), Moves._out(k[5]))
	return k

func _wire(im: ImmediateMesh, a: Vector3, b: Vector3, sag: float, w: float) -> void:      # hanging cable as a camera-facing ribbon
	var side: Vector3 = (b - a).cross(L.cam.global_position - (a + b) * 0.5).normalized() * w
	im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i in 13:
		var u := float(i) / 12.0; var q := a.lerp(b, u) + Vector3(0, -sag * 4.0 * u * (1.0 - u), 0)
		im.surface_set_normal(L.cam.global_basis.z); im.surface_add_vertex(q - side); im.surface_set_normal(L.cam.global_basis.z); im.surface_add_vertex(q + side)
	im.surface_end()

func tick(dt: float) -> void:
	if finished: return
	t += dt
	if p and p.playing and not p.stream_paused:
		var at := p.get_playback_position() + AudioServer.get_time_since_last_mix()
		if absf(at - t) > 0.10 and not OS.has_feature("movie") and L.get_meta("noclock", false) == false: t = at
	if t >= float(mk["end"]) - 0.03: _end(); return
	var grab: float = mk["grab"]; var rip: float = mk["rip"]; var song: float = mk["song"]; var pop: float = mk["pop"]; var fall: float = mk["fall"]
	S.gameplay(L.beat_of_outro(t), t, 238.0, false)
	S.parts(9); L._void(false); L.jeff.visible = true
	S.sad = 0.0; S.eyes_shut = 0.0
	# he loses his power with his heart: the giant shrinks to the hero's size
	js = lerpf(2.6, 1.72, smoothstep(rip, rip + 0.9, t)); L._set_jscale(js)
	var jz := 0.6 if t > float(mk["beat"]) - 0.12 else 0.0                              # his singing mark: he gets there behind the cut to the heart
	L.jeff.position = Vector3(0, DECK, 0) + tc * jz; L.jeff.rotation = Vector3(0, az, 0)
	var sp := Vector3(0, TOP, 0) + tc * 3.9 - rt * 0.25; var syaw := az + PI; var sk: Array
	var hand := "fist_R"; var hs := 0.30; var b := (t - song) / (float(mk["bar"]) / 4.0)      # b = half-time beats
	dark = 0.0
	var cam_p: Vector3; var cam_t: Vector3; var fov := 42.0; var roll := 0.0
	var C := Vector3(0, TOP, 0)
	var hrip := _heart_socket()
	if t < rip:                                                                      # ---- he reaches in
		var u := smoothstep(grab - 0.14, grab, t); var tug := clampf((t - grab) / (rip - grab), 0.0, 1.0)
		L._jhold("pillar_stagger", 0.5 + 0.05 * tug); hrip = _heart_socket()
		if L.play.heart_mi: L.play.heart_mi.position.z = 0.17 * tug * tug
		sp = C + tc * 1.76 - rt * 0.63                                                  # one spot from the first frame to the heart's close-up: only his arm moves (user, 2026-12-23: no gliding, walking or warping)
		var hit := _arm("ptfwd", Vector3(-.05, .10, .84)); var cock := _arm("wind", Vector3(.62, .10, -.50)); var rest := _arm("rest", (Moves.key("rest") as Array)[5])
		for q in [rest, cock]: q[6] = hit[6]; q[7] = hit[7]                              # feet planted: the wind-up is all hips, shoulders and arm
		sk = Moves.mix(rest, cock, smoothstep(0.30, 1.10, t))                           # arms down, then he hauls the fist back...
		var deep := cock.duplicate(); deep[0] = (cock[0] as Vector3) + Vector3(-.03, -.12, -.06); deep[2] = (cock[2] as Vector3) + Vector3(-6, 2, 0); deep[5] = Vector3(.86, .16, -.56)
		sk = Moves.mix(Moves.mix(sk, deep, smoothstep(0.95, grab - 0.14, t)), hit, u)  # ...sinks into it, and lets go
		S.suit(sp, syaw, sk, 1.25, {}, Vector3.ZERO); S.face("angry", t)
		_grip = L.play.heart_mi.global_position + tc * 0.34
		if u > 0.0: _touch(sp, syaw, sk, _grip, u)
		S.sad = 0.6 * u
		heart.visible = false; L.play._heart_on(true); L.play.heart_mi.scale = Vector3.ONE * (0.15 + 0.03 * beat_k() + 0.05 * tug)
		L.play.heart_mt.set_shader_parameter("glow", 0.5 + 0.5 * tug); (L.play.heart.get_node("glow") as MeshInstance3D).set_instance_shader_parameter("col", Color(1.0, 0.2, 0.4, 0.7 + 0.3 * tug))
		if t < grab + 0.08: cam_p = C + rt * (5.6 - 0.7 * t) + tc * 2.6 + Vector3(0, 1.5, 0); cam_t = C + tc * 1.6 + Vector3(0, 1.8, 0); fov = 41.0
		else: cam_p = hrip + rt * (3.3 - 0.6 * tug) + tc * 0.55 + Vector3(0, 0.10, 0) + S.jit(0.03 * tug); cam_t = hrip + tc * 0.35 + Vector3(0, 0.15, 0); fov = 44.0; roll = 0.06
		if S.once("in", t, grab): S.shake(0.6); L._flash_v = 0.6; L._spark_at(hrip, Color("ff5f8a"), 26)
		if t > grab and fposmod(t, 0.12) < dt: L._spark_at(hrip, Color("c40018"), 7)
	elif t < song:                                                                   # ---- and rips it out
		var u := t - rip
		L.play._heart_on(false); hole.visible = true; heart.visible = true
		_mixclip("pillar_stagger", 0.55, "groin_hit", 0.95, smoothstep(0.25, 0.60, u))
		_sway(0.8); S.sad = 1.0
		sp = C + tc * 1.76 - rt * 0.63
		sk = Moves.mix(_arm("ptfwd", Vector3(-.05, .10, .84)), _arm("flex", Vector3(.36, .92, .16), Vector3(-.36, -.42, .14)), smoothstep(0.0, 0.42, u))
		var yw := syaw + PI * 0.80 * smoothstep(0.7, 1.15, u)
		S.suit(sp, yw, sk, 1.25, {}, Vector3.ZERO); S.face("smug", t)
		if u < 0.3 and _grip != Vector3.ZERO: _touch(sp, yw, sk, _grip, 1.0 - smoothstep(0.0, 0.3, u))
		var k := smoothstep(0.1, 1.9, u)                                                # the same side view, easing back as the heart goes up
		cam_p = C + rt * (3.8 + 1.5 * k) + tc * (2.6 + 0.9 * k) + Vector3(0, 1.0 + 0.2 * k, 0); cam_t = C + tc * (1.8 - 0.8 * k) + Vector3(0, 2.0 + 0.1 * k, 0); fov = 50.0
		if S.once("rip", t, rip): S.shake(0.9); L._flash_v = 0.9; L._spark_at(hrip, Color("ff2f5a"), 40); L._spark_at(hrip, Color("a00014"), 26)
		if t > float(mk["beat"]) - 0.12:                                                # one bar of nothing but his heart, loud: "I am Jeff and I'm so gay"
			var q := (t - float(mk["beat"])) / float(mk["bar"]); dark = 0.75 * smoothstep(-0.03, 0.05, q) * (1.0 - smoothstep(0.93, 1.0, q)); var n := beat_k()
			sp = C + tc * 0.75 - rt * 2.05; S.suit(sp, az - 0.15, sk, 1.25, {}, Vector3.ZERO); var hp: Vector3 = S.part_pos(hand) + Vector3(0, 0.30, 0)
			if q < 0.5: cam_p = hp + tc * (3.0 - 0.5 * q) + rt * 0.5 + Vector3(0, 0.05, 0); cam_t = hp + Vector3(0, 0.16, 0); fov = 40.0 - 2.6 * n
			else:                                                                         # and he cannot help it: he nods along
				_nod2(16.0 * n); var h: Vector3 = S._jbone("head"); S.suit(sp, az + 0.5, sk, 1.25, {}, Vector3.ZERO)
				cam_p = h + tc * 4.3 + rt * 0.5 + Vector3(0, 0.35, 0); cam_t = h - rt * 0.85 + Vector3(0, 0.62, 0); fov = 50.0 - 1.2 * n
			roll = 0.0
	elif t < pop:                                                                    # ---- the ballad
		heart.visible = true; hole.visible = true; S.sad = 1.0
		var br := int(floor((t - song) / float(mk["bar"]))); var u := fposmod(t - song, float(mk["bar"])) / float(mk["bar"])
		dark = smoothstep(bar(1.9), bar(2.4), t)
		sp = C + tc * 3.0 - rt * 2.5; var sya := az - 0.9
		var bored: Array = Moves.mix(_arm("hips", Vector3(.42, .10, .46)), _arm("shrug", Vector3(.46, .14, .42), Vector3(-.36, -.42, .14)), 0.5 + 0.5 * sin(t * 1.1))
		sk = bored
		var head: Vector3 = S._jbone("head"); var hd := Vector3(0, 0.12 * js, 0)
		var kneel := 0.0; var wob := 1.0; var dip := 0.0
		var stand := func(x: float) -> float: return 0.10 * maxf(0.0, sin(x * 1.55)) * maxf(0.0, sin(x * 0.63 + 0.6)) + 0.03      # now and then a knee gives way
		match br:
			0:                                                                       # "My heart! My big gay beating heart!" on his knees, reaching for it
				_clip("groin_hit", 1.0 + 0.10 * sin(t * 2.0)); cam_p = head + tc * (2.6 - 0.5 * u) + rt * 0.75 + Vector3(0, -0.10, 0); cam_t = head + hd * 0.4; fov = 40.0
				sp = C + tc * 0.75 - rt * 2.05; sya = az + 1.15; sk = _arm("hips", Vector3(.10, .12, .74)); fov = 50.0
				cam_t = cam_t - rt * 0.55 + Vector3(0, 0.05, 0); cam_p += tc * 0.5
			1:                                                                       # "I was a legend! I was a work of art!" up on his feet, hand to his brow
				_clip("woe", 0.6 + 2.2 * u); dip = stand.call(t); cam_p = C + tc * (7.4 - 0.9 * u) + rt * (1.3 - 2.0 * u) + Vector3(0, 0.9, 0); cam_t = C + Vector3(0, 1.75, 0) - rt * 0.8; fov = 48.0; sp = C + tc * 0.9 - rt * 3.1; sya = az + 1.0
			2:                                                                       # "Dim the lights and play my song": they do
				_clip("sing", 0.45 + 0.5 * u); dip = stand.call(t); cam_p = C + tc * (5.8 - 0.6 * u) - rt * (1.9 - 1.0 * u) + Vector3(0, 2.0, 0); cam_t = C + tc * 0.5 + Vector3(0, 2.05, 0); fov = 44.0; sp = C + tc * 1.8 + rt * 3.2; sya = az + 0.9
			3:                                                                       # "bury me in my sparkly thong!"
				_clip("hat_tip", clampf(1.45 * u, 0.0, 1.4)); wob = 0.8; cam_p = head + tc * (2.9 - 0.5 * u) - rt * 0.5 + Vector3(0, 0.05, 0); cam_t = head + hd * 0.3 - Vector3(0, 0.15, 0); fov = 40.0; roll = 0.05
			4:
				if u < 0.40:                                                          # "Tell Patrick..."
					_clip("duo_console", 0.8 + 2.0 * u); wob = 0.9; cam_p = head + tc * 2.2 + rt * 0.8; cam_t = head + hd * 0.4; fov = 38.0
				else:                                                                 # "...he can't have my shoes!"
					_clip("pillar_point", 0.9 + 0.5 * (u - 0.4)); cam_p = C + tc * (0.6 + 2.6 - 0.5 * u) + rt * 0.7 + Vector3(0, 0.45, 0); cam_t = C + tc * 0.7 + Vector3(0, 0.30 + 0.5 * smoothstep(0.7, 1.0, u), 0); fov = 40.0
					if fposmod(t, 0.3) < dt: L._spark_at(C + tc * 0.9 + rt * randf_range(-0.4, 0.4) + Vector3(0, 0.25, 0), Color("ffe9a0"), 4)
			5:                                                                       # "So cold... so gay..." his knees give out, and he never gets up again
				_clip("wilt", 0.6 + 2.0 * minf(u, 0.4)); S.eyes_shut = 0.55; wob = 1.35; var kd := clampf((u - 0.36) / 0.15, 0.0, 1.0); kneel = kd * kd; dip = 0.05 + 0.10 * smoothstep(0.15, 0.34, u) * (1.0 - kneel)
				if S.once("knees", t, bar(5.51)): S.shake(0.45); _puff(C + tc * 0.3)
				cam_p = C + tc * 6.6 + rt * (0.4 - 0.5 * u) + Vector3(0, 1.75, 0); cam_t = C + tc * 1.8 - rt * 0.75 + Vector3(0, 1.98, 0); fov = 48.0
				sp = C + tc * 1.5 - rt * 2.2; sya = az - 0.35; sk = Moves.mix(_arm("hips", Vector3(.30, .26, .52)), _arm("hands", Vector3(.30, .30, .56), Vector3(-.36, -.42, .14)), 0.5 + 0.5 * sin(t * 2.4))
			_:                                                                       # "Gayness... never... DIES!"
				var v := clampf((t - bar(6)) / (pop - bar(6)), 0.0, 1.0); var up := smoothstep(0.30, 0.50, v); kneel = 1.0; wob = 1.0 - 0.35 * up      # on his knees: hand to his brow, then both arms to heaven
				_mixclip("woe", 1.0 + 1.2 * minf(v, 0.5), "sing", 0.6, up)
				var orbit := -0.9 + 1.7 * v; var r := 4.3 + 2.6 * up
				cam_p = C + (tc * cos(orbit) + rt * sin(orbit)) * r + Vector3(0, 0.6 + 3.2 * smoothstep(0.35, 1.0, v), 0); cam_t = C + tc * 0.4 + Vector3(0, 1.45 + 0.15 * up, 0); fov = 48.0; S.eyes_shut = up * 0.9
				sp = C - tc * 1.2 - rt * 3.4; sya = az + 0.7
				if fposmod(t, 0.45) < dt: L._spark_at(C + Vector3(randf_range(-6, 6), randf_range(4, 8), randf_range(-6, 0)), Color.from_hsv(randf(), 0.7, 1.0), 22)
				if t > float(mk["squeeze"]) - 0.35:                                   # enough. he looks at the heart in his hand
					var q := smoothstep(float(mk["squeeze"]), pop, t); sya = az - 0.25; sk = _arm("fist", Vector3(.26, .34, .56), Vector3(-.36, -.42, .14)); hs = 0.30 * (1.0 - 0.45 * q)
					S.suit(sp, sya, sk, 1.25, {}, Vector3.ZERO); var hp: Vector3 = S.part_pos(hand)
					cam_p = hp + tc * 2.2 + rt * 0.6 + Vector3(0, 0.1, 0) + S.jit(0.03 * q); cam_t = hp + Vector3(0, 0.22, 0) - rt * 0.05; fov = 44.0
		if br > 0:
			_legs(kneel, dip)
		_sway(wob); L.jeff.rotation = Vector3(0, az, 0) ; L.jeff.rotate_object_local(Vector3.BACK, 0.045 * wob * sin(t * 2.3 + 0.6)); L.jeff.rotate_object_local(Vector3.RIGHT, 0.03 * wob * sin(t * 1.7))
		S.suit(sp, sya, sk, 1.25, {}, Vector3.ZERO)
		S.face("smug" if br < 2 else ("wink" if br == 3 and u > 0.6 else "ready"), t, 1.0)
	else:                                                                             # ---- pop
		heart.visible = false; hole.visible = true
		dark = 1.0 - smoothstep(float(mk["over"]) - 0.5, float(mk["over"]) + 0.6, t)
		sp = C + tc * 2.0 - rt * 3.0; var sya := az - 0.25
		var kt := t - fall
		if t < float(mk["over"]) - 0.25:                                              # still on his knees; he tips over them, flat on his face
			var fd := clampf((kt - 0.08) / 0.77, 0.0, 1.0); fd = pow(fd, 2.4)
			if kt > 0.85: fd = 1.0 - 0.07 * sin(PI * clampf((kt - 0.85) / 0.28, 0.0, 1.0))
			_mixclip("sing", 0.6, "knockout", 1.85, smoothstep(0.35, 0.9, fd)); _legs(1.0, 0.0, fd); var nd := smoothstep(0.75, 1.0, fd); _nod(NOD.x * nd, NOD.y * nd)
			if kt < 0.5: _sway(0.8 * (1.0 - smoothstep(0.0, 0.5, kt)))
		elif t < float(mk["encore"]) - 0.15 or t > float(mk["drop"]) + 0.28: _lie(); _nod(NOD.x, NOD.y)
		else: _lift_head(smoothstep(0.0, 0.22, t - float(mk["encore"]) + 0.15) * (1.0 - smoothstep(0.0, 0.26, t - float(mk["drop"]))))
		S.sad = 1.0 if t < float(mk["encore"]) - 0.2 else 0.0; S.eyes_shut = 1.0 if t < float(mk["encore"]) - 0.1 or t > float(mk["drop"]) else 0.0
		if S.once("pop", t, pop): S.shake(0.8); L._flash_v = 0.9; glit_t = 0.0; glit.visible = true; glit.position = _hp; _burst(_hp)
		if S.once("thud", t, fall + 0.85): S.shake(0.9); L._ring_burst(t, 1.0, 5.0, 0.6, Color("ff9ad0"), C + tc * 1.5); _puff(C + tc * 1.8)
		if S.once("thud2", t, float(mk["drop"]) + 0.25): S.shake(0.5); _puff(C + tc * 2.0)
		if t < float(mk["over"]) - 0.25:                                              # side on, low and close: his whole fall, the hero behind him
			var u := (t - pop) / (float(mk["over"]) - 0.25 - pop); sk = _arm("fist", Vector3(.30, .30, .56), Vector3(-.36, -.42, .14))
			cam_p = C + rt * 4.6 + tc * (3.3 - 0.4 * u) + Vector3(0, 1.0 - 0.2 * u, 0); cam_t = C + tc * 1.55 + Vector3(0, 1.35 - 0.75 * smoothstep(0.35, 0.75, u), 0); fov = 46.0
		elif t < float(mk["encore"]) - 0.2:                                            # "Show's over."
			sk = Moves.at("dust dust2 dust dust2", (t - float(mk["over"])) / 0.45, true); cam_p = sp + tc * 3.0 + rt * 0.9 + Vector3(0, 1.9, 0); cam_t = sp + Vector3(0, 2.35, 0); fov = 40.0; S.face("smug", t)
		elif t < float(mk["park"]) - 0.15:                                             # "...Encore?"
			sk = Moves.key("rest"); sk.append(0.0); var h: Vector3 = S._jbone("head"); h.y = TOP + 0.45; cam_p = h + tc * 2.7 + rt * 0.7 + Vector3(0, 0.55, 0); cam_t = h + Vector3(0, 0.16, 0); fov = 42.0; sya = az + 0.5
		elif t < float(mk["end"]) - 2.45:                                              # "Huh... so where do I put this thing?"
			sk = Moves.at("look - shrug - wag wag2 shrug", (t - float(mk["park"])) / 0.40, false); cam_p = sp + tc * 4.3 + rt * 0.6 + Vector3(0, 1.7, 0); cam_t = sp + Vector3(0, 1.9, 0); fov = 42.0; S.face("surprise", t)
		else:                                                                           # curtain call: one foot up, everybody cheers
			var u := (t - float(mk["end"]) + 2.45) / 2.45; sp = C + tc * 2.5 - rt * 2.1; sya = az + 0.1
			sk = Moves.at("crouch flexs - flex", u * 2.45 / 0.5, false); cam_p = C + tc * (7.5 + 5.0 * u) + rt * 1.2 + Vector3(0, 1.3 + 2.4 * u, 0); cam_t = C + tc * 1.0 + Vector3(0, 1.7, 0); fov = 50.0; S.face("wink", t)
			if fposmod(t, 0.3) < dt: L._spark_at(C + Vector3(randf_range(-7, 7), randf_range(4, 8), randf_range(-6, 0)), Color.from_hsv(randf(), 0.8, 1.0), 26)
		if t < float(mk["over"]) - 0.25: S.face("smug", t)
		S.suit(sp, sya, sk, 1.25, {}, Vector3.ZERO)
	S.jeff_mouth(t)
	# the heart sits in his fist, beating
	if heart.visible:
		var sq: float = 1.0 - hs / 0.30; var toc: Vector3 = L.cam.global_position - S.part_pos(hand); toc.y = 0.0
		var hp: Vector3 = S.part_pos(hand) + Vector3(0, 0.46, 0) + toc.normalized() * 0.16; var k := beat_k(); _hp = hp      # the tip in his fist, the rest standing clear of his arm
		var gr := smoothstep(float(mk["squeeze"]) - 0.35, float(mk["squeeze"]), t); hp += Vector3(0, -0.07 * gr, 0) - rt * 0.10 * gr - toc.normalized() * 0.02 * gr      # and into the fist for the end
		if t < rip + 0.25: hp = hrip.lerp(hp, smoothstep(0.0, 0.25, t - rip))
		heart.position = hp; heart.rotation = Vector3(0, atan2(L.cam.global_position.x - hp.x, L.cam.global_position.z - hp.z) + 0.35 * sin(t * 1.3), 0.1 * sin(t * 2.1))
		hmi.scale = Vector3(1.0 - 0.45 * sq, 1.0 + 0.5 * sq, 1.0 - 0.3 * sq) * 0.36 * (1.0 + 0.20 * k)
		hmt.set_shader_parameter("glow", 0.35 + 0.9 * k + 1.5 * sq); hglow.set_instance_shader_parameter("col", Color(1.0, 0.15 + 0.5 * sq, 0.35, 0.40 + 0.4 * k + 0.2 * sq))
	var im := wires.mesh as ImmediateMesh; im.clear_surfaces()
	if t > grab and t < rip:                                                             # his heart on its vessels, coming out
		for i in 7: _wire(im, L.play.heart_mi.global_position + Vector3(0, 0.22 * sin(float(i) * 2.4), 0) + rt * 0.16 * cos(float(i) * 2.4), hrip + Vector3(0, 0.30 * sin(float(i) * 2.4), 0) + rt * 0.24 * cos(float(i) * 2.4), 0.03, 0.028)
	if heart.visible and t < rip + 0.32:                                                # stretched to breaking
		for i in 5:
			var a := heart.position + Vector3(sin(float(i) * 2.1) * 0.16, -0.22, 0.06 * cos(float(i) * 3.0))
			_wire(im, a, hrip + Vector3(sin(float(i) * 1.7) * 0.08, cos(float(i) * 2.3) * 0.08, 0), 0.05, 0.022)
	_crew(b)
	_lights(dt)
	if glit_t >= 0.0:
		glit_t += dt; var g := glit.multimesh
		for i in g.instance_count:
			var q: Array = gv[i]; var dr := (1.0 - exp(-1.6 * glit_t)) / 1.6; var pos: Vector3 = (q[0] as Vector3) * dr + Vector3(0, -0.55 * glit_t * glit_t * 0.55, 0); pos.y = maxf(pos.y, TOP + 0.09 - glit.position.y)
			g.set_instance_transform(i, Transform3D(Basis(q[1], glit_t * float(q[2])) * Basis.from_scale(Vector3.ONE * (1.0 - smoothstep(5.0, 8.0, glit_t))), pos))
	_blood(dt)
	L._update_fx_rings(t)
	if cam_p == Vector3.ZERO: cam_p = C + tc * 8.0 + Vector3(0, 2, 0); cam_t = C + Vector3(0, 1.6, 0)
	L._set_cam(cam_p, cam_t, fov, roll)
	L._flash_v = maxf(0.0, L._flash_v - dt * 3.2)

var _hp := Vector3.ZERO

var _grip := Vector3.ZERO    # where his fist last held the heart, so the pull starts from there
func _touch(sp: Vector3, yaw: float, k: Array, at: Vector3, w: float) -> void:      # move the fist, and only the fist, until it is AT the point
	var q := k.duplicate(); var inv := Basis(Vector3.UP, yaw + float(k[9])).inverse(); var to: Vector3 = S.part_pos("fist_R").lerp(at, w)      # w = how far from the pose's own fist to the point
	for i in 6:
		var h: Vector3 = (q[5] as Vector3) + inv * (to - S.part_pos("fist_R")) * 0.7 / 1.25
		h.y = minf(h.y, maxf(0.22, (k[5] as Vector3).y)); q[5] = h                                              # any higher and suit_globals swings it out round the hat brim
		S.suit(sp, yaw, q, 1.25, {}, Vector3.ZERO)

func _lift_head(w: float) -> void:                  # flat on his face: only his head comes up for one more word, then drops
	_lie(); _nod(NOD.x * (1.0 - w), NOD.y * (1.0 - w)); var sk: Skeleton3D = L.jskel
	for q in [["neck", 36.0, 24.0], ["head", 42.0, 30.0]]:                # [bone, up, turned to the audience]
		var b: int = sk.find_bone(q[0])
		if b < 0: continue
		var side: Vector3 = (sk.get_bone_global_pose(b).basis.inverse() * Vector3.RIGHT).normalized()      # his left-right axis, seen from the bone
		sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * Quaternion(side, -deg_to_rad(float(q[1]) * w)))
		var up: Vector3 = (sk.get_bone_global_pose(b).basis.inverse() * Vector3.UP).normalized()
		sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * Quaternion(up, -deg_to_rad(float(q[2]) * w)))

func _clip(nm: String, at: float) -> void: L._jhold(nm, at)

# ---- his body: a held clip, plus knees that give way, a drunken sway and a fall, all on top of the clip
func _mixclip(a: String, at_a: float, b: String, at_b: float, w: float) -> void:
	if w <= 0.0: _clip(a, at_a); return
	if w >= 1.0: _clip(b, at_b); return
	_clip(a, at_a); var sk: Skeleton3D = L.jskel; var q: Array = []; var o: Array = []
	for i in sk.get_bone_count(): q.append(sk.get_bone_pose_rotation(i)); o.append(sk.get_bone_pose_position(i))
	_clip(b, at_b)
	for i in sk.get_bone_count():
		sk.set_bone_pose_rotation(i, (q[i] as Quaternion).slerp(sk.get_bone_pose_rotation(i), w)); sk.set_bone_pose_position(i, (o[i] as Vector3).lerp(sk.get_bone_pose_position(i), w))

func _set_global(sk: Skeleton3D, b: int, x: Transform3D) -> void:
	var l: Transform3D = sk.get_bone_global_pose(sk.get_bone_parent(b)).affine_inverse() * x
	sk.set_bone_pose_rotation(b, l.basis.get_rotation_quaternion())

const NOD := Vector2(14.0, 14.0)                            # cheek on the floor
const LIE := 0.195                                         # hip height when he lies flat (model units)
func _nod(neck: float, head: float) -> void:               # degrees down, about his own left-right axis
	var sk: Skeleton3D = L.jskel
	for q in [["neck", neck], ["head", head], ["hat", -0.8 * neck]]:      # the brim gives way, or it would cut into the floor
		var b := sk.find_bone(q[0]); var side := (sk.get_bone_global_pose(b).basis.inverse() * Vector3.RIGHT).normalized()
		sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * Quaternion(side, deg_to_rad(float(q[1]))))
	var ht := sk.find_bone("hat")                          # and it is pushed up his head, clear of the gold ring (from its rest: no clip moves this bone, so adding to the pose would pile up)
	sk.set_bone_pose_position(ht, sk.get_bone_rest(ht).origin + sk.get_bone_global_pose(sk.get_bone_parent(ht)).basis.inverse() * Vector3(0, 0.065 * neck / NOD.x, 0))

func _lie() -> void: _clip("knockout", 1.85); _legs(1.0, 0.0, 1.0)

# kneel 0..1 = standing .. on both knees; dip = metres the knees give way (feet stay put); fall 0..1 = from the knees flat onto his face
func _legs(kneel: float, dip: float, fall := 0.0) -> void:
	if kneel <= 0.0 and dip <= 0.001: return
	var sk: Skeleton3D = L.jskel; var hips := sk.find_bone("hips"); var ank: Array = []
	for s in ["L", "R"]: ank.append(sk.get_bone_global_pose(sk.find_bone("foot." + s)).origin)
	var rk := sk.get_bone_global_rest(sk.find_bone("shin.L")).origin; var l1 := (sk.get_bone_global_rest(sk.find_bone("thigh.L")).origin - rk).length(); var l2 := (sk.get_bone_global_rest(sk.find_bone("foot.L")).origin - rk).length()
	var h: Transform3D = sk.get_bone_global_pose(hips); var off: float = h.origin.y - sk.get_bone_global_pose(sk.find_bone("thigh.L")).origin.y
	var ky := 0.085; var hp := h.origin - Vector3(0, dip, 0)
	hp = hp.lerp(Vector3(h.origin.x * 0.3, l1 * 0.985 + ky + off, 0.02), kneel)
	var hb := h.basis.get_rotation_quaternion().slerp(sk.get_bone_global_rest(hips).basis.get_rotation_quaternion(), 0.8 * kneel)
	if fall > 0.0:                                          # hips swing over the knees, which stay where they are
		var a := fall * deg_to_rad(88.0); var kn := Vector3(hp.x, ky, 0.02); var r := Quaternion(Vector3.RIGHT, a)
		hp = kn + r * (hp - kn); hp.y = lerpf(hp.y, LIE, smoothstep(0.35, 1.0, fall)) + 0.05 * sin(PI * fall); hb = (r * hb).slerp(h.basis.get_rotation_quaternion(), smoothstep(0.5, 1.0, fall))      # ends in the knockout pose, chest on the floor
	sk.set_bone_pose_position(hips, sk.get_bone_global_pose(sk.get_bone_parent(hips)).affine_inverse() * hp)
	_set_global(sk, hips, Transform3D(Basis(hb), hp))
	for i in 2:
		var s: String = ["L", "R"][i]; var th := sk.find_bone("thigh." + s); var sh := sk.find_bone("shin." + s); var ft := sk.find_bone("foot." + s)
		var a0: Vector3 = sk.get_bone_global_pose(th).origin; var fb := sk.get_bone_global_pose(ft).basis.get_rotation_quaternion() if kneel <= 0.0 else Quaternion.IDENTITY
		var a1: Vector3 = (ank[i] as Vector3).lerp(Vector3(signf((ank[i] as Vector3).x) * 0.15, ky + 0.03, 0.02 - l2 * 0.985), kneel) + Vector3(0, 0.10 * sin(PI * kneel), 0)
		var d := a1 - a0; var ln := clampf(d.length(), 0.05, (l1 + l2) * 0.999); var n := d.normalized()
		var x := (l1 * l1 - l2 * l2 + ln * ln) / (2.0 * ln); var y := sqrt(maxf(0.0, l1 * l1 - x * x))
		var pole := Vector3(0.12 * signf(a1.x), -1.0, 1.0); pole = (pole - n * pole.dot(n)).normalized()
		var k := a0 + n * x + pole * y; a1 = a0 + n * ln
		var g0 := sk.get_bone_global_rest(th); var g1 := sk.get_bone_global_rest(sh); var g2 := sk.get_bone_global_rest(ft)
		_set_global(sk, th, Transform3D(Basis(Quaternion((g1.origin - g0.origin).normalized(), (k - a0).normalized()) * g0.basis.get_rotation_quaternion()), a0))
		_set_global(sk, sh, Transform3D(Basis(Quaternion((g2.origin - g1.origin).normalized(), (a1 - k).normalized()) * g1.basis.get_rotation_quaternion()), k))
		var flat := Quaternion(Vector3.RIGHT, deg_to_rad(150.0) * kneel) * g2.basis.get_rotation_quaternion()
		if kneel <= 0.0: flat = g2.basis.get_rotation_quaternion()
		_set_global(sk, ft, Transform3D(Basis(flat), a1))

func _nod2(a: float) -> void:                              # a nod on top of whatever he is doing
	var sk: Skeleton3D = L.jskel
	for q in [["neck", 0.5], ["head", 1.0], ["chest", 0.25]]:
		var b := sk.find_bone(q[0]); var side := (sk.get_bone_global_pose(b).basis.inverse() * Vector3.RIGHT).normalized()
		sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * Quaternion(side, deg_to_rad(a * float(q[1]))))

func _sway(a: float) -> void:                              # light-headed: every joint of the spine a little later than the one below, the head last
	var sk: Skeleton3D = L.jskel; var i := 0
	for nm in ["spine", "chest", "neck", "head"]:
		var b := sk.find_bone(nm); var ph := float(i) * 0.75; i += 1; var k: float = [0.7, 0.8, 0.9, 1.5][i - 1]
		var inv := sk.get_bone_global_pose(b).basis.inverse()
		var z := (inv * Vector3.BACK).normalized(); var x := (inv * Vector3.RIGHT).normalized()
		sk.set_bone_pose_rotation(b, sk.get_bone_pose_rotation(b) * Quaternion(z, a * k * 0.17 * (sin(t * 2.3 - ph) + 0.35 * sin(t * 3.7 - ph))) * Quaternion(x, a * k * 0.11 * sin(t * 1.7 - ph + 1.0)))

# ---- blood: cartoon-red squirts on every beat his chest still thinks it has a heart
const DECK := TOP + 0.078                                   # the show deck lies this far above TOP; he has to rest on it, not in it
const DROPS := 620; const SPLATS := 260
var drops: MultiMeshInstance3D; var dq: Array = []; var di := 0
var splats: MultiMeshInstance3D; var sq: Array = []; var si := 0
var jet: MeshInstance3D; var pool: MeshInstance3D; var _em := 0.0; var _gush_t := -9.0
const POOL := """shader_type spatial;
render_mode depth_draw_never, shadows_disabled, specular_disabled, unshaded;
uniform sampler2D nz : repeat_enable, filter_linear;
uniform float r = 0.0;
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 p = UV * 2.0 - 1.0; float n = texture(nz, wp.xz * 0.045).r * 0.6 + texture(nz, wp.zx * 0.11 + 0.3).r * 0.4;
	float e = r * (0.62 + 0.55 * n) - length(p); float a = smoothstep(0.0, 0.012, e);
	float rim = 1.0 - smoothstep(0.0, 0.05, e); float gl = smoothstep(0.66, 0.74, texture(nz, wp.xz * 0.07 + vec2(0.2, 0.6)).r) * smoothstep(0.05, 0.15, e);
	ALBEDO = mix(vec3(0.42, 0.0, 0.03), vec3(0.16, 0.0, 0.01), rim) + vec3(1.0, 0.35, 0.35) * gl * 0.35; ALPHA = a;
}"""
func _blood_make() -> void:
	var red := Fx.paint(Color("8c0010"), 0.35, 0.35)
	for w in 2:
		var g := MultiMesh.new(); g.transform_format = MultiMesh.TRANSFORM_3D; g.mesh = Fx._sph(1.0, 8) if w == 0 else Fx._cyl(1.0, 1.0, 0.012, 14); g.instance_count = DROPS if w == 0 else SPLATS
		for i in g.instance_count: g.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), Vector3(0, -50, 0)))
		var mi := MultiMeshInstance3D.new(); mi.multimesh = g; mi.material_override = red if w == 0 else L._get_mat(Color("6e0010"), "sky"); mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.extra_cull_margin = 400.0; L.world.add_child(mi)
		if w == 0: drops = mi
		else: splats = mi
	for i in DROPS: dq.append([Vector3.ZERO, Vector3.ZERO, 0.0])
	for i in SPLATS: sq.append([Vector3.ZERO, 0.0, 0.0, 0.0])
	var pm := Fx.sm(POOL); pm.set_shader_parameter("nz", Fx.noise_tex()); var pl := PlaneMesh.new(); pl.size = Vector2(6, 6)
	pool = Fx.node(L.world, pl, pm); pool.visible = false
	var jm := StandardMaterial3D.new(); jm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; jm.albedo_color = Color("98000f"); jm.cull_mode = BaseMaterial3D.CULL_DISABLED
	jet = Fx.node(L.world, ImmediateMesh.new(), jm); jet.extra_cull_margin = 100.0

func _drop(at: Vector3, v: Vector3, s: float) -> void:
	dq[di] = [at + v * randf() * 0.045, v, s]; di = (di + 1) % DROPS      # spread over the frame, or each frame spits one clump

func _burst(at: Vector3) -> void:                          # it was full
	for i in 240:
		var v := Vector3(randfn(0, 1), randfn(0.35, 1), randfn(0, 1)).normalized() * randf_range(1.5, 6.5); _drop(at, v, randf_range(0.015, 0.05))

func _blood(dt: float) -> void:
	if drops == null: _blood_make()
	var rip: float = mk["rip"]; var pop: float = mk["pop"]; var fl: float = mk["fall"]
	if t < rip: return
	var o := _heart_socket(); var fw := hole.global_basis.z.normalized(); var k := beat_k()
	var rate := (170.0 + 620.0 * clampf(k, 0.0, 1.0)) * (1.0 - 0.45 * smoothstep(bar(5.0), pop, t)) * (1.0 - smoothstep(fl + 0.6, fl + 1.4, t))
	if t < rip + 0.7: rate = 800.0
	_em += rate * minf(dt, 0.05)
	while _em >= 1.0:
		_em -= 1.0
		var j := Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1))
		if randf() < 0.22: _drop(o + j * 0.05 + Vector3(0, -0.12, 0), fw * 0.6 + j * 0.12, randf_range(0.014, 0.034))      # runs down his front
		else: _drop(o + j * 0.03, (fw + Vector3(0, 0.42, 0)) * (1.6 + 3.0 * clampf(k, 0.0, 1.0)) * randf_range(0.8, 1.1) + j * 0.22, randf_range(0.012, 0.030) if randf() < 0.85 else randf_range(0.03, 0.045))
	if heart.visible and randf() < dt * 14.0: _drop(heart.position + Vector3(randf_range(-0.1, 0.1), -0.3, 0), Vector3(0, -0.3, 0), 0.04)      # and the heart drips
	var g := drops.multimesh; var fy := TOP + 0.125
	for i in DROPS:
		var q: Array = dq[i]
		if q[2] <= 0.0: continue
		var v: Vector3 = q[1] + Vector3(0, -9.8 * dt, 0); var p2: Vector3 = q[0] + v * dt; q[0] = p2; q[1] = v
		if p2.y <= fy or p2.y < TOP - 6.0:
			if Vector2(p2.x, p2.z).length() < 8.6: sq[si] = [Vector3(p2.x, fy + 0.0004 * float(si % 9), p2.z), float(q[2]) * randf_range(2.0, 5.0), 0.0, randf() * TAU]; si = (si + 1) % SPLATS
			q[2] = 0.0; g.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), Vector3(0, -50, 0))); continue
		if p2.distance_to(L.cam.global_position) < 1.8: g.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), p2)); continue      # not on the lens
		var n := v.normalized(); var up := Vector3.UP if absf(n.y) < 0.95 else Vector3.RIGHT
		g.set_instance_transform(i, Transform3D(Basis.looking_at(n, up) * Basis.from_scale(Vector3(0.8, 0.8, 1.3 + 0.5 * v.length()) * float(q[2])), p2))
	g = splats.multimesh
	for i in SPLATS:
		var q: Array = sq[i]
		if q[1] <= 0.0: continue
		if q[2] < 1.0: q[2] = minf(1.0, float(q[2]) + dt * 9.0)
		elif q[2] > 1.5: continue
		else: q[2] = 2.0
		var s: float = float(q[1]) * minf(1.0, float(q[2])); g.set_instance_transform(i, Transform3D(Basis(Vector3.UP, float(q[3])) * Basis.from_scale(Vector3(s * 1.25, 1.0, s * 0.85)), q[0]))
	var im := jet.mesh as ImmediateMesh; im.clear_surfaces()
	var live := (1.0 - smoothstep(fl + 0.35, fl + 0.7, t)) * (1.0 - 0.35 * smoothstep(bar(5.0), pop, t))
	if live > 0.02:                                             # two solid streams inside the spray, thick where the beat pushed
		for w in 2:
			im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
			for i in 30:
				var ag := float(i) * 0.03; var kk := 0.35 + 0.35 * sin((t - ag - song_t()) * TAU / (float(mk["bar"]) / 8.0) + 1.2) if w == 0 else 0.0      # smooth: a jump in speed would kink the stream
				var v0 := (fw + Vector3(0, 0.42, 0)) * (1.5 + 2.9 * kk) if w == 0 else fw * 0.55
				var q2 := o + v0 * ag + Vector3(0, -4.9 * ag * ag - (0.10 if w else 0.0), 0) + Vector3(sin(ag * 19.0 - t * 23.0), 0, cos(ag * 17.0 - t * 19.0)) * 0.035 * ag * 3.0
				if q2.y < fy or q2.distance_to(L.cam.global_position) < 2.0: break      # never across the lens
				var sd: Vector3 = (v0 + Vector3(0, -9.8 * ag, 0)).cross(L.cam.global_position - q2).normalized() * live * (0.030 + 0.055 * kk + 0.02 * sin(ag * 40.0 - t * 30.0)) * (1.0 - 0.6 * ag)
				im.surface_set_normal(Vector3.UP); im.surface_add_vertex(q2 - sd); im.surface_set_normal(Vector3.UP); im.surface_add_vertex(q2 + sd)
			im.surface_end()
	pool.visible = true
	var down := smoothstep(fl + 0.6, fl + 0.9, t); var c := Vector3(0, TOP + 0.121, 0) + tc * lerpf(1.35, 2.05, down)
	pool.position = c
	(pool.material_override as ShaderMaterial).set_shader_parameter("r", 0.10 + 0.24 * smoothstep(rip, bar(3.0), t) + 0.16 * smoothstep(bar(3.0), pop, t) + 0.42 * smoothstep(fl + 0.7, fl + 4.0, t))

func _heart_socket() -> Vector3:
	return hole.global_position if hole and hole.is_inside_tree() else Vector3(0, TOP + 2.4, 0)

func _puff(c: Vector3) -> void:
	for i in 5: L._spark_at(c + Vector3(randf_range(-1, 1), 0.15, randf_range(-1, 1)), Color("ffd0e6"), 12)

func _crew(b: float) -> void:                               # they stand round him with candles and sway; at the end they cheer
	var after: bool = t > float(mk["end"]) - 2.5; var sing: bool = t > bar(1.5) and t < float(mk["pop"])
	for i in L.dancers.size():
		var dd: Dictionary = L.dancers[i]; var root: Node3D = dd["root"]; var kind := str(dd.get("kind", ""))
		var s := 1.0 if i % 2 == 0 else -1.0; var a: float = az + PI + s * (0.34 + 0.36 * float(i / 2))
		root.position = Vector3(sin(a) * 6.7, TOP, cos(a) * 6.7); root.scale = Vector3.ONE * float(dd["sc"]) * 1.2
		root.rotation = Vector3(0, atan2(-root.position.x + tc.x * 1.0, -root.position.z + tc.z * 1.0), 0)
		var bt: float = b if not after else b * 2.0
		if kind == "mama": L.MamaScript.tick(dd, bt * 0.5, t)
		elif kind == "hybrid": L.HybridScript.tick(dd, bt * 0.5, t)
		elif kind == "goofy": L.GoofyScript.tick(dd, bt * 0.5, t)
		else:
			var k: Array = Moves.at("cheer" if after else "sway", bt, true) if after or not sing else Moves.mix(_arm("roof", Vector3(.22, .70, .30)), Moves.mirror(_arm("roof", Vector3(.22, .70, .30))), 0.5 + 0.5 * sin(PI * 0.5 * bt))
			if not sing and not after: k = Moves.key("hands"); k.append(0.0)
			Moves.crew_apply(dd, k); L.DancerScript.sync(dd, bt); Moves.crew_hips(dd)
		var c: Node3D = flames[i]; c.visible = sing and dark > 0.2
		if c.visible: c.position = root.position + Vector3(0, 2.62 * float(dd["sc"]), 0) + (Vector3(0, TOP, 0) - root.position).normalized() * 0.42 + rt * 0.25 * sin(PI * 0.5 * bt); c.scale = Vector3.ONE * (1.0 + 0.15 * sin(t * 21.0 + float(i) * 2.0))

func _lights(_dt: float) -> void:                              # "dim the lights": the show goes dark round one spotlight
	L.env.ambient_light_energy = lerpf(0.6, 0.22, dark); L.sun.light_energy = lerpf(1.35, 0.22, dark); L.fill.light_energy = lerpf(0.9, 0.16, dark)
	L.sky_mat.sky_top_color = Color("120106").lerp(Color("02020a"), dark); L.sky_mat.sky_horizon_color = Color("ff3a26").lerp(Color("2a1050"), dark); L.sky_mat.ground_horizon_color = Color("a80d1c").lerp(Color("180a30"), dark)
	S.clouds.material_override.set_shader_parameter("tint", Color(0.95, 0.35, 0.32).lerp(Color(0.16, 0.12, 0.34), dark)); S.deck_mat.set_shader_parameter("tint", Color(1.3, 0.35, 0.45).lerp(Color(0.30, 0.22, 0.50), dark))
	for bm in S.beams: bm.visible = dark < 0.5
	L.stage_spot.visible = true; L.stage_spot.light_energy = 5.5 + 5.0 * dark
	var j: Vector3 = L.jeff.position; S.spot(j + tc * 3.5 + Vector3(0, 8.5, 0), j + Vector3(0, 1.4, 0), 4.0 + 9.0 * dark)

# ---------------------------------------------------------------- 2D: letterbox, captions, last card
func draw(R: float) -> void:
	var m = L.m; var H: float = m.FH; var cx := R * 0.5
	var k := smoothstep(0.0, 0.5, t) * (1.0 - smoothstep(float(mk["end"]) - 0.4, float(mk["end"]), t)); var bh := 30.0 * k
	m.draw_rect(Rect2(0, 0, R, bh), Color.BLACK); m.draw_rect(Rect2(0, H - bh, R, bh), Color.BLACK)
	for s in L.sparks:
		var q: Vector3 = L._proj(s.w)
		if q.z > 0.0: var al := clampf(float(s.t) / 0.35, 0.0, 1.0); m.draw_circle(Vector2(q.x, q.y) + s.p, 2.4 * al + 0.8, Color(s.col.r, s.col.g, s.col.b, al))
	if L._flash_v > 0.01: m.draw_rect(Rect2(0, 0, R, H), Color(1.0, 0.9, 0.94, minf(0.9, L._flash_v)))
	for c in d.get("captions", []):
		var a := smoothstep(float(c["t"]) - 0.05, float(c["t"]) + 0.12, t) * (1.0 - smoothstep(float(c["t"]) + float(c["d"]) - 0.15, float(c["t"]) + float(c["d"]) + 0.05, t))
		if a <= 0.01: continue
		var jf: bool = c["who"] == "jeff"; L._out_text(str(c["text"]), cx, H - 40.0, 21 if jf else 19, Color(1.0, 0.72, 0.88, a) if jf else Color(0.65, 0.95, 1.0, a), 1)
	var e: float = t - float(mk["end"]) + 2.2
	if e > 0.0:
		var z := 1.0 + 0.5 * exp(-e * 9.0); L._out_text("JEFF IS DEAD", cx, 92.0, int(44.0 * z), Color(1.0, 0.35, 0.55, smoothstep(0.0, 0.12, e)), 1)
		L._out_text("(RIP the beloved gay fag)", cx, 117.0, 16, Color(1, 1, 1, smoothstep(0.25, 0.4, e)), 1)
