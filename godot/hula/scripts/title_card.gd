extends Node2D
# The title card: a scratched 1970s exploitation poster. He stands beaten up in front of a burning town and sings the title song ("Piece of Shit");
# the painting of each thing he brags about burns into the paper beside him as he sings the line.
# Everything is a function of the song's beat (q = 0..240 through the loop), nothing is stored: any moment can be drawn on its own.
# Noises sit on the beats that tools/title/build_title_song.py gags() plays them on: change one, change the other.
# Child of main, drawn behind it: main draws the buttons on top (hud()). The paintings are made by tools/title/scenes.py + paint_poster.py.
const HP := Vector2i(1380, 1000)     # hero viewport on the title (scaled to the screen; elsewhere hero3d.VW x VH)
const LOOP := 240.0; const BPS := 2.5
const V1 := 16.0; const C1 := 48.0; const BRK := 80.0; const V2 := 96.0; const C2 := 128.0; const BRIDGE := 160.0; const SOLO := 192.0; const C3 := 208.0      # where the sections start, in beats
const PAPER := Color("f1ddb0"); const INK := Color("140a0c")
# [beat it burns in, beat it is gone, painting, side, caption]
const SCENES := [
	[23.4, 33.0, "grandma", -1.0, "YOUR GRANDMA, 81. SHE HAD $14."], [31.4, 41.0, "chuck", 1.0, "CHUCK WOULD LIKE HIS KIDNEY BACK."], [39.4, 48.5, "truck", -1.0, "TWO GOOD TIRES. WORTH IT."],
	[55.6, 64.5, "xmas", 1.0, "MERRY CHRISTMAS, KIDS."],
	[95.4, 105.0, "cake", -1.0, "HE STILL FINISHED IT."], [103.4, 113.0, "judge", 1.0, "SHE SAID IT UNDER OATH."], [111.4, 121.0, "pool", -1.0, "THEY THOUGHT IT WAS THE HEATER."], [119.4, 128.5, "dog", 1.0, "FOUR DOLLARS. HE HAGGLED."],
	[135.6, 144.5, "xmas2", -1.0, "SAME TREE. DIFFERENT YEAR."],
	[159.4, 169.5, "mamahome", 1.0, "SHE WAS HAPPY FOR A MINUTE."], [167.4, 177.0, "teeth", -1.0, "HE LEFT HER THE GUMS."], [175.4, 185.0, "grave", 1.0, "RIGHT BEHIND YOU, DAD."], [183.4, 193.0, "church", -1.0, "HE ASKED FOR A SECOND OPINION."],
	[191.4, 208.5, "saloon", 1.0, "THEY WERE OUT OF PEANUTS."], [215.6, 225.0, "jail", -1.0, "WE JUST HAVE TO WAIT."]]
const SHOTS := [[14.5, 0.13, 0.30], [78.0, 0.17, 0.42], [78.75, 0.86, 0.24], [158.0, 0.83, 0.46], [158.75, 0.11, 0.22], [202.0, 0.15, 0.28], [238.0, 0.12, 0.46], [238.75, 0.88, 0.20]]      # gunshots: [beat, x, y]; each leaves a hole for a while
const NAR := [[1.6, 0.0], [6.4, 0.7]]
var c: Node2D                        # main
var on := false
var open_t := 0.0                    # seconds since the card came up
var q := 0.0
var R := 772.0; var H := 360.0
var FT: Font; var FA: Font; var tx := {}
var bg: ColorRect; var bm: ShaderMaterial; var hero: TextureRect; var hm: ShaderMaterial; var pics: Array = []; var worn: TextureRect
var back: Node2D; var front: Node2D; var film: Node2D
var h3; var _lights: Array = []; var _saved := {}; var fire_l: DirectionalLight3D; var fire_r: DirectionalLight3D; var _low: DirectionalLight3D; var cig: Node3D

const NOISE := "float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p) { vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
"
# the town: the painting, with every flame in it alive. open = the picture burning into black paper when the card first comes up
const TOWN := "shader_type canvas_item;
uniform sampler2D tex : filter_linear; uniform sampler2D fire : filter_linear, repeat_disable; uniform float tm = 0.0; uniform float hit = 0.0; uniform float asp = 2.14; uniform float open = 1.0; uniform float flash = 0.0;
" + NOISE + "void fragment() {
	vec2 uv = UV; float pa = 1.8667; if (asp > pa) uv.y = (uv.y - 0.62) * pa / asp + 0.62; else uv.x = (uv.x - 0.5) * asp / pa + 0.5;
	vec3 a = texture(tex, uv).rgb; float hot = smoothstep(0.62, 0.9, a.r) * smoothstep(0.30, 0.62, a.r - a.b);      // the rooms behind the windows flicker, the houses stand still
	float n = vn(vec2(uv.x * 26.0, uv.y * 11.0 + tm * 5.0)); float n2 = vn(vec2(uv.x * 60.0 + 9.0, uv.y * 24.0 + tm * 9.0)); float n3 = vn(vec2(uv.x * 9.0 + 31.0, uv.y * 5.0 + tm * 2.6));
	vec3 f1 = texture(fire, uv + vec2((n2 - 0.5) * 0.010 + (n3 - 0.5) * 0.016, (n - 0.40) * 0.040)).rgb; vec3 f2 = texture(fire, uv + vec2((n - 0.5) * 0.014, (n2 - 0.35) * 0.028 + 0.012 * n3)).rgb;      // two licks of the same fire, always changing places
	vec3 fl = mix(max(f1, f2), f1 + f2 * 0.35, 0.5) * (1.35 + 0.50 * n3 + 0.30 * hit);
	float gl = 0.75 + 0.25 * n3 + 0.15 * hit; vec3 col = a * (1.26 + hot * (0.30 * n + 0.22 * hit - 0.14)); col += vec3(0.20, 0.040, 0.010) * gl * smoothstep(0.05, 0.62, uv.y) * (1.0 - smoothstep(0.62, 0.95, uv.y)) * (1.0 - a.r); col = col + fl * (1.0 - 0.45 * col);      // the air over the street glows col *= 0.95 + 0.10 * hit;
	float r = length((UV - vec2(0.5, 0.55)) * vec2(asp, 1.0)); float e = open * 2.1 - r - 0.55 * vn(UV * vec2(asp, 1.0) * 7.0) - 0.15 * vn(UV * vec2(asp, 1.0) * 31.0); float s = smoothstep(0.0, 0.05, e);
	col = mix(vec3(0.02, 0.012, 0.012), col, s) + vec3(1.0, 0.36, 0.05) * smoothstep(0.10, 0.0, abs(e - 0.02)) * step(open, 0.999) * 1.4; COLOR = vec4(mix(col, vec3(1.0, 0.93, 0.78), flash), 1.0);
}"
# one painting burning in, and later burning out again
const BURN := "shader_type canvas_item;
uniform float k = 0.0; uniform float o = 0.0; uniform float seed = 0.0;
" + NOISE + "void fragment() {
	vec4 t = texture(TEXTURE, UV); vec2 p = UV * vec2(4.0, 3.0) + seed; float n = 0.62 * vn(p * 1.4) + 0.26 * vn(p * 4.0) + 0.12 * vn(p * 13.0); float d = length((UV - 0.5) * vec2(1.0, 0.9));
	float e1 = k * 1.45 - (n * 0.55 + d * 0.95); float e2 = (n * 0.75 + (0.7 - d) * 0.35 + 0.05) - o * 1.35; float e = min(e1, e2); float g = smoothstep(0.11, 0.0, e) * step(0.0, e) * step(0.001, k) * (1.0 - step(0.999, k) * step(o, 0.001));
	vec3 col = mix(t.rgb, vec3(0.05, 0.02, 0.015), smoothstep(0.16, 0.06, e) * step(e2, e1) * step(0.001, o)); col += vec3(1.0, 0.38, 0.06) * g * 1.5; COLOR = vec4(col, t.a * step(0.0, e));
}"
# him, painted: soft dabs only where nothing happens, the drawing kept (lace, stubble, eyes), a thin ink line round him, then the printer's five inks. The viewport is premultiplied
const PAINT := "shader_type canvas_item; render_mode blend_premul_alpha;
uniform vec2 px = vec2(0.002); uniform float flash = 0.0; uniform float dark = 0.0; uniform float tm = 0.0;
" + NOISE + "void fragment() {
	vec2 w = UV + (vec2(vn(UV * 60.0 + tm), vn(UV * 60.0 + 40.0 - tm)) - 0.5) * px * 0.7; vec4 c0 = texture(TEXTURE, w); vec4 m = c0 * 2.0; float v = 0.0; float l0 = dot(c0.rgb, vec3(0.35, 0.45, 0.2)); float amin = c0.a; float amax = c0.a;
	for (int i = 0; i < 8; i++) { float a = float(i) * 0.7854 + 0.3; vec4 c = texture(TEXTURE, w + vec2(cos(a), sin(a)) * px * (i % 2 == 0 ? 1.0 : 1.9)); float l = dot(c.rgb, vec3(0.35, 0.45, 0.2)); float k = exp(-abs(l - l0) * 9.0); m += c * k; v += k; amin = min(amin, c.a); amax = max(amax, c.a); }
	m /= 2.0 + v; vec4 best = m + (c0 - m) * 0.62; best = clamp(best + (c0 - m) * 0.55, vec4(0.0), vec4(1.0)); best.a = c0.a;
	float a = best.a * smoothstep(1.0, 0.90, UV.y); vec3 c = best.rgb / max(best.a, 0.001); float l = dot(c, vec3(0.33)); c = l + (c - l) * 1.14; c = clamp(c, 0.0, 1.0); c = mix(c, c * c * (3.0 - 2.0 * c), 0.45); c = vec3(0.070, 0.045, 0.05) + c * (vec3(1.0, 0.95, 0.83) - vec3(0.070, 0.045, 0.05)); c *= 1.0 - 0.75 * (1.0 - smoothstep(0.0, 0.9, amin));
	float br = vn(vec2(dot(UV, vec2(0.8, 0.6)) * 40.0, dot(UV, vec2(-0.6, 0.8)) * 420.0)); c *= 0.965 + 0.07 * br; c = mix(c, vec3(1.0, 0.93, 0.78), flash) * (1.0 - dark); COLOR = vec4(c * a, a);
}"

func _init(main: Node2D) -> void:
	c = main; show_behind_parent = true; visible = false

func _sh(code: String) -> ShaderMaterial: var s := Shader.new(); s.code = code; var m := ShaderMaterial.new(); m.shader = s; return m
func _ready() -> void:
	FT = load("res://fonts/game_font.tres"); FA = load("res://fonts/game_font.tres")
	for n in ["town", "town_fire", "grandma", "chuck", "truck", "xmas", "xmas2", "cake", "judge", "pool", "dog", "mamahome", "teeth", "grave", "church", "saloon", "jail", "title", "rating", "stamp", "ride", "options", "stains", "puke", "hole"]: tx[n] = load("res://art/title/%s.webp" % n)
	bm = _sh(TOWN); bm.set_shader_parameter("tex", tx.town); bm.set_shader_parameter("fire", tx.town_fire); bg = ColorRect.new(); bg.material = bm; bg.mouse_filter = Control.MOUSE_FILTER_IGNORE; add_child(bg)
	back = Node2D.new(); add_child(back); back.draw.connect(_draw_back)
	for i in 2: var t := TextureRect.new(); t.material = _sh(BURN); t.mouse_filter = Control.MOUSE_FILTER_IGNORE; t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; add_child(t); pics.append(t)      # one a side
	hm = _sh(PAINT); hero = TextureRect.new(); hero.material = hm; hero.mouse_filter = Control.MOUSE_FILTER_IGNORE; hero.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; add_child(hero)
	front = Node2D.new(); add_child(front); front.draw.connect(_draw_front)
	worn = TextureRect.new(); worn.texture = tx.stains; worn.mouse_filter = Control.MOUSE_FILTER_IGNORE; worn.expand_mode = TextureRect.EXPAND_IGNORE_SIZE; add_child(worn)
	film = Node2D.new(); add_child(film); film.draw.connect(_draw_film)
	for n in [bg, back, hero, front, worn] + pics: n.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS

# ---------- on / off ----------
func set_on(v: bool) -> void:
	if v == on: return
	on = v; visible = v
	h3 = c.hero3d
	if h3 == null: return
	if v:
		open_t = 0.0; _saved = {"size": h3.vp.size, "cam": h3.cam.transform, "fov": h3.cam.fov, "yaw": h3.yaw, "lights": []}
		h3.vp.size = Vector2i(Vector2(HP) * clampf(get_window().size.y / float(HP.y), 0.6, 1.0))      # no more pixels than the screen shows
		h3.yaw = 0.0; h3.x_secs = 0.22; h3.cam.fov = 16.5; h3.cam.look_at_from_position(Vector3(0.0, 1.34, 3.55), Vector3(0, 1.45, 0))
		for n in h3.vp.get_children():      # his daylight goes out: the town is the light
			if n is DirectionalLight3D:
				_saved.lights.append([n, n.light_energy, n.light_color])
				if n.rotation_degrees.y > 0.0:      # the key (hero3d sun): warm firelight on his face
					n.light_energy *= 0.92; n.light_color = Color("fff0e2")
				else:      # the fill: cool, so the hat and shadows stay blue against all that orange
					n.light_energy *= 0.95; n.light_color = Color("9a98c8")
			elif n is WorldEnvironment: _saved["env"] = [n.environment, n.environment.ambient_light_color, n.environment.ambient_light_energy]; n.environment.ambient_light_color = Color("66647c"); n.environment.ambient_light_energy = 0.55
		fire_l = _sun(Color("ff7a1e"), Vector3(-16, 163, 0)); fire_r = _sun(Color("ff5a14"), Vector3(-12, -165, 0)); _low = _sun(Color("ffd2a4"), Vector3(24, 24, 0)); h3.beat_up(true); _smoke_one(); hero.texture = h3.tex()
	else:
		h3.vp.size = _saved.size; h3.cam.transform = _saved.cam; h3.cam.fov = _saved.fov; h3.yaw = _saved.yaw; h3.x_secs = h3.X_SECS; h3.sing = -1.0; h3.cue = 0.0; h3.cue2 = 0.0; h3.gaze = Vector2.ZERO
		for l in _saved.lights: l[0].light_energy = l[1]; l[0].light_color = l[2]
		if _saved.has("env"): _saved.env[0].ambient_light_color = _saved.env[1]; _saved.env[0].ambient_light_energy = _saved.env[2]
		for n in _lights: n.queue_free()
		_lights = []; cig = null; h3.beat_up(false); h3.gesture("hula"); h3.mood("grin")
func _sun(col: Color, rot: Vector3) -> DirectionalLight3D:
	var l := DirectionalLight3D.new(); l.light_color = col; l.rotation_degrees = rot; h3.vp.add_child(l); _lights.append(l); return l
func _smoke_one() -> void:      # a bent cigarette in the corner of his mouth
	cig = Node3D.new(); (h3.j.head as Node3D).add_child(cig); _lights.append(cig); cig.position = Vector3(0.030, -0.082, 0.128); cig.rotation = Vector3(1.32, 0.45, 0)
	for e in [[0.052, 0.0, Color("efe6d2"), 0.0], [0.022, -0.033, Color("c98a3c"), 0.0], [0.010, 0.030, Color("ff5a14"), 3.0]]:
		var mi := MeshInstance3D.new(); var cy := CylinderMesh.new(); cy.top_radius = 0.0046; cy.bottom_radius = 0.0046; cy.height = e[0]; mi.mesh = cy; mi.position.y = e[1]; var m := StandardMaterial3D.new(); m.albedo_color = e[2]; m.emission_enabled = e[3] > 0.0; m.emission = e[2]; m.emission_energy_multiplier = e[3]; mi.material_override = m; cig.add_child(mi)

# ---------- small tools ----------
static func sp(u: float, f := 1.0, d := 1.3) -> float: return exp(-d * u) * sin(TAU * f * u) if u > 0.0 else 0.0      # a knock that rings and dies, u in beats
static func ss(a: float, b: float, x: float) -> float: return smoothstep(a, b, x)
static func hs(n: float) -> float: return fposmod(sin(n * 12.9898) * 43758.5453, 1.0)
static func slam(u: float) -> float: return 1.0 + 1.5 * pow(1.0 - clampf(u / 0.35, 0.0, 1.0), 2.0) + 0.05 * sp(u - 0.35, 1.4, 2.5)      # how big something is while it is being nailed on
func first() -> bool: return (c.snd.beat_pos() < LOOP) if c.snd.is_playing() else open_t < LOOP / BPS
func chorus() -> float:      # beats into the chorus, or -1
	for s: float in [C1, C2, C3]: if q >= s and q < s + 32.0: return q - s
	return -1.0

func _process(dt: float) -> void:
	if not on: return
	open_t += dt; q = fposmod((c.snd.beat_pos() if c.snd.is_playing() else open_t * BPS) + 1.0e-4, LOOP); R = c._right(); H = c._vis_h()
	var hit := pow(1.0 - fposmod(q, 1.0), 2.5); var fr := floorf(open_t * 12.0)      # the film runs at 12 pictures a second
	var fl := 0.0; var shake := 0.0
	for s in SHOTS: var u: float = q - s[0]; if u >= 0.0: shake += 7.0 * exp(-3.0 * u); fl = maxf(fl, 0.42 * exp(-9.0 * u))
	var ch := chorus()
	if q >= SOLO and q < C3: shake += (4.0 if fposmod(q - SOLO, 4.0) < 3.0 else 0.0) * exp(-4.0 * fposmod(q, 1.0))      # every punch lands
	for b in [1.0, 3.0, 17.0, 19.0]: if ch >= b: shake += 6.0 * exp(-3.5 * (ch - b)); fl = maxf(fl, 0.10 * exp(-9.0 * (ch - b)))
	if first():
		for n in NAR: if q >= n[0] + 0.35: shake += 9.0 * exp(-3.0 * (q - n[0] - 0.35))
	bg.position = Vector2(-14, -14); bg.size = Vector2(R + 28, H + 28); bm.set_shader_parameter("asp", R / H); bm.set_shader_parameter("tm", fr / 12.0); bm.set_shader_parameter("hit", hit); bm.set_shader_parameter("flash", fl); bm.set_shader_parameter("open", ss(-0.4, 5.5, q) if first() else 1.0)
	position = Vector2(sin(q * 61.0), cos(q * 47.0)) * shake + Vector2(hs(fr) - 0.5, hs(fr + 50.0) - 0.5) * 0.9      # knocks, and the print weaving in the gate
	worn.position = Vector2(-4, -4); worn.size = Vector2(R + 8, H + 8)
	if h3: _act(hit, fr, fl)
	_paintings(); back.queue_redraw(); front.queue_redraw(); film.queue_redraw()

# ---------- him ----------
var mouth := Vector2.ZERO      # on the screen
var tip := Vector2.ZERO
func _act(hit: float, fr: float, fl: float) -> void:
	var mv := "guard"; var md := "numb"; var cue := 0.0; var cue2 := 0.0; var ch := chorus(); var gz := Vector2.ZERO
	var jab := func(b: float) -> float: var u: float = q - b; return ss(-0.32, 0.0, u) * (1.0 - ss(0.25, 0.8, u))
	if q < V1: md = "determined"
	elif q < C1 or (q >= V2 and q < C2):      # he looks at what he did, then at you
		for s in SCENES: if q >= s[0] + 1.0 and q < s[0] + 4.0: gz = Vector2(-float(s[3]) * 0.9, 0.05)
		var v := fposmod(q - (V1 if q < C1 else V2), 32.0); md = "cocky" if fposmod(v, 8.0) > 5.6 else ("numb" if v < 16.0 else "smug")
		if q < V2 and v > 3.6 and v < 7.6: mv = "thumb"
		if q >= V2 and v > 11.6 and v < 15.6: mv = "thumb"; md = "proud"
	elif ch >= 0.0:
		var b := fposmod(ch, 16.0); md = "battle_cry"
		if b < 4.0: var o := q - ch + floorf(ch / 16.0) * 16.0; cue = jab.call(o + 1.0); cue2 = jab.call(o + 3.0)
		elif b < 7.6: mv = "thumb" if ch < 16.0 else "strong"; md = "proud"
		elif ch < 16.0: md = "smug" if b < 14.5 else "relief"; gz = Vector2(-0.8 if q < BRK else 0.8, -0.2)
		elif b >= 9.0: mv = "birds"; md = "fierce"
		if q >= C3:      # the last time round he means it
			if b >= 4.0 and b < 7.6: mv = "glory"; md = "triumph"
			elif ch >= 8.0 and ch < 16.0: mv = "strong" if b > 12.0 else "guard"; md = "gloat" if b < 12.0 else "haughty"
	elif q >= BRIDGE and q < SOLO:      # the slow part: he is very sorry. he is not
		var u := q - BRIDGE; mv = "mourn"; md = "sob" if fposmod(u, 16.0) < 7.0 else "guilty"; cue = ss(12.6, 13.2, u) * (1.0 - ss(15.0, 15.7, u)) + ss(28.4, 29.0, u); gz = Vector2(0.0, 0.5 * (1.0 - cue))
		if cue > 0.5: md = "devious" if u < 20.0 else "smug"
		if u > 21.0 and u < 23.8: md = "wince"      # at the grave: a problem
		elif u >= 23.8 and u < 26.0: md = "relief"
	elif q >= SOLO and q < C3: mv = "brawl"; md = "roar" if fposmod(q - SOLO, 4.0) < 2.6 else "manic"
	else:                # the break: he came, he saw
		var u := q - BRK; mv = "puke"; cue = ss(7.2, 8.4, u) * (1.0 - ss(11.2, 12.4, u)); md = "cocky" if u < 4.0 else ("numb" if u < 6.6 else ("disgust" if u < 11.5 else "relief")); if u < 6.4 or u > 13.0: mv = "guard"
		if u >= 4.0 and u < 6.4: gz = Vector2(0.9 * sin(u * 2.4), 0.0)
	h3.cue = cue; h3.cue2 = cue2; h3.gesture(mv); h3.mood(md); h3.sing = maxf(c.snd.title_mouth(), ss(8.0, 8.5, q - BRK) * (1.0 - ss(11.2, 11.8, q - BRK)) if q > BRK and q < V2 else 0.0); h3.gaze = gz + Vector2(0.12 * sin(open_t * 1.1), 0.03)
	var f1 := hs(fr * 1.7); var f2 := hs(fr * 2.3 + 7.0); fire_l.light_energy = 1.55 + 0.7 * f1 + 0.6 * hit; fire_r.light_energy = 1.35 + 0.7 * f2 + 0.4 * hit; _low.light_energy = 0.50 + 0.12 * f1      # the low one looks in under the hat brim
	h3.set_cos(int(c.Save.data.eq.hat), int(c.Save.data.eq.hoop), c.Save.defs.cos); h3.pose(open_t * 3.2)
	var hh := H * 0.93; var sz := Vector2(hh * HP.x / HP.y, hh); hero.size = sz; hero.pivot_offset = Vector2(sz.x * 0.5, sz.y); hero.position = Vector2(R * 0.5 - sz.x * 0.5, H * 0.86 - sz.y); hero.scale = Vector2.ONE * (1.0 + 0.012 * hit)
	hm.set_shader_parameter("px", Vector2(1.15 / sz.x, 1.15 / sz.y)); hm.set_shader_parameter("tm", fr * 0.37); hm.set_shader_parameter("flash", fl * 0.8); hm.set_shader_parameter("dark", (1.0 - ss(3.0, 7.0, q)) * 0.93 if first() else 0.0)
	mouth = _on_screen(h3.j.head, Vector3(0, -0.075, 0.12)); tip = _on_screen(cig, Vector3(0, 0.035, 0))
func _on_screen(n: Node3D, off: Vector3) -> Vector2:
	var v: Vector2 = h3.cam.unproject_position(n.to_global(off)) / Vector2(h3.vp.size); return hero.get_transform() * (v * hero.size)

# ---------- the paintings ----------
func _pic(s: Array) -> Rect2:      # where a painting hangs
	var tall := H / R > 0.6; var w := minf(R * 0.340, H * 0.74); var sz := Vector2(w, w * 0.75); var d: float = s[3]; return Rect2(Vector2(R * 0.5 + d * (R * 0.5 - w * 0.5 - 6.0), H * (0.295 if not tall else 0.30)) - sz * 0.5, sz)
func _paintings() -> void:
	for i in 2:
		var t: TextureRect = pics[i]; t.visible = false
		for s in SCENES:
			if (float(s[3]) > 0.0) != (i == 1) or q < s[0] or q > s[1]: continue
			var r := _pic(s); t.visible = true; t.texture = tx[s[2]]; t.size = r.size; t.position = r.position; t.pivot_offset = r.size * 0.5; t.rotation = float(s[3]) * 0.035; t.scale = Vector2.ONE * (1.0 + 0.08 * (1.0 - ss(0.0, 0.5, q - s[0]))); var m := t.material as ShaderMaterial; m.set_shader_parameter("k", clampf((q - s[0]) / 1.5, 0.0, 1.0)); m.set_shader_parameter("o", clampf((q - s[1] + 1.6) / 1.6, 0.0, 1.0)); m.set_shader_parameter("seed", float(s[0]))

# ---------- drawing ----------
func txt(n: CanvasItem, f: Font, p: Vector2, s: String, size: int, col: Color, al := 1, sh := 1.5, rot := 0.0, sc := 1.0) -> void:      # al: 0 left, 1 middle, 2 right
	var w := f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x; n.draw_set_transform(p, rot, Vector2(sc, sc)); var o := Vector2(-w * 0.5 * al, size * 0.36)
	n.draw_string_outline(f, o + Vector2(sh, sh), s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, maxi(3, size / 6), Color(INK, col.a)); n.draw_string(f, o, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, col); n.draw_set_transform(Vector2.ZERO)
func tex(n: CanvasItem, t: String, p: Vector2, w: float, rot := 0.0, sc := 1.0, col := Color.WHITE) -> void:
	var s: Vector2 = (tx[t] as Texture2D).get_size(); var z := Vector2(w, w * s.y / s.x); n.draw_set_transform(p, rot, Vector2(sc, sc)); n.draw_texture_rect(tx[t], Rect2(-z * 0.5, z), false, col); n.draw_set_transform(Vector2.ZERO)

var glow: GradientTexture2D; var vig: GradientTexture2D
func _draw_back() -> void:      # the dark he stands in, shadows under the paintings, and sparks going up behind him
	if glow == null: glow = GradientTexture2D.new(); glow.fill = GradientTexture2D.FILL_RADIAL; glow.fill_from = Vector2(0.5, 0.5); glow.fill_to = Vector2(1.0, 0.5); glow.gradient = Gradient.new(); glow.gradient.set_color(0, Color(0.03, 0.01, 0.02, 0.86)); glow.gradient.set_color(1, Color(0.03, 0.01, 0.02, 0.0))
	back.draw_texture_rect(glow, Rect2(R * 0.5 - H * 0.85, -H * 0.35, H * 1.70, H * 1.45), false)
	for s in SCENES:      # the painting's own torn-paper silhouette, dropped as a soft shadow that fades with the burn
		if q < s[0] or q > s[1]: continue
		var r := _pic(s); var rot: float = float(s[3]) * 0.035; var k_in := clampf((q - s[0]) / 1.5, 0.0, 1.0); var o_out := clampf((q - s[1] + 1.6) / 1.6, 0.0, 1.0)
		back.draw_set_transform(r.get_center(), rot, Vector2.ONE * (1.0 + 0.08 * (1.0 - ss(0.0, 0.5, q - s[0]))))
		back.draw_texture_rect(tx[s[2]], Rect2(-r.size * 0.5 + Vector2(5, 7) * (1.0 - o_out), r.size), false, Color(0.025, 0.01, 0.01, 0.50 * ss(0.0, 0.45, k_in) * (1.0 - ss(0.0, 1.0, o_out))))
		back.draw_set_transform(Vector2.ZERO)
	for i in 60:
		var sd := float(i); var sp_ := 0.10 + 0.16 * hs(sd * 3.1); var u := fposmod(open_t * sp_ + hs(sd), 1.0); var p := Vector2(R * hs(sd * 7.7) + 26.0 * sin(open_t * (0.7 + hs(sd * 2.0)) + sd * 5.0), H * (0.98 - u * 1.05)); var a := (1.0 - u) * ss(0.0, 0.1, u) * (0.6 + 0.4 * sin(open_t * 21.0 + sd * 9.0)); if first(): a *= ss(0.0, 5.0, q)
		var rad := (0.7 + 1.5 * hs(sd * 5.3)) * minf(1.0, H / 360.0)
		if rad > 1.2: back.draw_circle(p, rad * 2.2, Color(1.0, 0.42, 0.10, a * 0.09))
		back.draw_circle(p, rad, Color(1.0, 0.45 + 0.35 * hs(sd * 4.4), 0.12, a))

func _draw_front() -> void:
	var hit := pow(1.0 - fposmod(q, 1.0), 2.5); var F1 := first(); var tall := H / R > 0.6; var ch := chorus()
	# the poster's edges fall into shadow: the eye goes to him and the name
	if vig == null:
		vig = GradientTexture2D.new(); vig.fill = GradientTexture2D.FILL_RADIAL; vig.fill_from = Vector2(0.5, 0.5); vig.fill_to = Vector2(1.0, 0.5); vig.width = 128; vig.height = 128
		vig.gradient = Gradient.new(); vig.gradient.offsets = PackedFloat32Array([0.0, 0.64, 0.88, 1.0]); vig.gradient.colors = PackedColorArray([Color(0.04, 0.015, 0.02, 0.0), Color(0.04, 0.015, 0.02, 0.0), Color(0.04, 0.015, 0.02, 0.10), Color(0.04, 0.015, 0.02, 0.50)])
	front.draw_texture_rect(vig, Rect2(R * 0.5 - R * 0.725, H * 0.5 - H * 0.725, R * 1.45, H * 1.45), false)
	# his smoke
	if not (q > BRK + 7.0 and q < V2) and not (F1 and q < 6.0):
		for i in 16:
			var u := fposmod(open_t * 0.42 + i / 16.0, 1.0); var p := tip + Vector2(13.0 * sin(open_t * 1.3 + u * 5.0) * u + 10.0 * u, -100.0 * u); front.draw_circle(p, 1.1 + 7.0 * u, Color(0.88, 0.82, 0.76, 0.15 * (1.0 - u) * ss(0.0, 0.06, u)))
	# everybody points at him
	if ch >= 0.0 and fposmod(ch, 16.0) < 4.6:
		var b := fposmod(ch, 16.0); var u := fposmod(b, 2.0) if b < 4.0 else b - 2.0; var w := minf(R * 0.29, H * 0.62); tex(front, "stamp", Vector2(R * 0.5 - minf(R * 0.335, H * 0.72), H * 0.33), w, 0.03 * sp(u, 1.5, 2.0) + (0.05 if b >= 2.0 else -0.03), (0.72 + 0.28 * slam(u)) * (1.0 - ss(4.2, 4.6, b)))
	# he puked
	var pk := q - BRK - 8.4
	if pk > 0.0 and pk < 9.0:
		if pk < 3.4:
			for i in 60:
				var t0 := i * 0.052; var u := (pk - t0) / 0.75
				if u < 0.0 or u > 1.0: continue
				var to := Vector2(R * (0.5 + 0.34 * (hs(i * 3.7) - 0.5)), H * (0.62 + 0.30 * hs(i * 5.9))); var p := mouth.lerp(to, u) + Vector2(0, -24.0 * sin(PI * u) + 40.0 * u * u * hs(i * 1.3)); var r := lerpf(2.5, 15.0, u * u) * (0.6 + 0.7 * hs(i * 9.1)); front.draw_circle(p + Vector2(0, r * 0.22), r, Color("6f5a14")); front.draw_circle(p, r * 0.92, Color("b89a2c")); front.draw_circle(p - Vector2(r, r) * 0.28, r * 0.30, Color("e6d680"))
		var gone := ss(4.8, 8.6, pk); tex(front, "puke", Vector2(R * 0.5, H * (0.66 + 0.30 * gone * gone)), minf(R * 0.80, H * 1.72), 0.04, (ss(0.35, 0.9, pk) * 0.55 + 0.45 * ss(0.8, 3.2, pk)) if pk < 3.2 else 1.0, Color(1, 1, 1, ss(0.35, 0.5, pk) * (1.0 - gone)))
	# the top line: said out loud in the break
	var ty := H * 0.075 if not tall else H * 0.055; var fs := int(clampf(R / 27.0, 20.0, 34.0)); var parts := ["HE CAME.", "HE SAW.", "HE PUKED."]; var at_ := [BRK + 1.0, BRK + 5.0, BRK + 12.1]; var tw := 0.0; var ws := []
	for s in parts: var w := FA.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x; ws.append(w); tw += w
	var x := R * 0.5 - (tw + fs * 1.0) * 0.5; var al := ss(9.0, 10.0, q) if F1 else 1.0
	for i in 3:
		var u: float = q - at_[i]; var brk := q >= BRK and q < V2; var show := (al if not brk else (1.0 if u >= 0.0 else 0.0)); var k := slam(u) if brk and u >= 0.0 else 1.0
		if show > 0.01: txt(front, FA, Vector2(x + ws[i] * 0.5, ty), parts[i], fs, Color(PAPER, show), 1, 2.0, 0.0, k)
		x += ws[i] + fs * 0.5
	# the name, nailed on; then the small print
	var nw := minf(R * 0.86, H * 1.78); var ny := H * 0.66; var u1: float = q - NAR[0][0]; var u2: float = q - NAR[1][0]
	if not F1 or u1 >= 0.0: tex(front, "title", Vector2(R * 0.5, ny + 6.0), nw, 0.0, (slam(u1) if F1 and u1 < 3.0 else 1.0) * (1.0 + 0.012 * hit))
	if not F1 or u2 >= 0.0: tex(front, "rating", Vector2(R * 0.5, H * 0.905), minf(R * 0.31, H * 0.72), -0.012, slam(u2) if F1 and u2 < 3.0 else 1.0)
	# what it says under each painting
	for s in SCENES:
		var u: float = q - s[0] - 1.3
		if u < 0.0 or q > float(s[1]) - 1.2: continue
		var r := _pic(s); var cs := int(clampf(r.size.x / 21.0, 9.0, 17.0)); var full: String = s[4]; var w := FT.get_string_size(full, HORIZONTAL_ALIGNMENT_LEFT, -1, cs).x; var p := Vector2(clampf(r.get_center().x, w * 0.5 + 12.0, R - w * 0.5 - 12.0), r.end.y - H * 0.055); var rot: float = float(s[3]) * 0.02
		front.draw_set_transform(p, rot); front.draw_rect(Rect2(-w * 0.5 - 7, -cs * 0.72, w + 14, cs * 1.36), Color(INK, 0.55)); front.draw_rect(Rect2(-w * 0.5 - 8, -cs * 0.80, w + 14, cs * 1.36), PAPER); front.draw_string(FT, Vector2(-w * 0.5 - 1, cs * 0.33), full.substr(0, int(u * 16.0)), HORIZONTAL_ALIGNMENT_LEFT, -1, cs, INK); front.draw_set_transform(Vector2.ZERO)
	for s in SHOTS: var u: float = q - s[0]; if u >= 0.0 and u < 7.0: tex(front, "hole", Vector2(R * float(s[1]), H * float(s[2])), 34.0, float(s[1]) * 9.0, 1.0, Color(1, 1, 1, 1.0 - ss(5.5, 7.0, u)))
	# embers and ash drifting through the light, in front of everything
	var k := minf(1.6, H / 360.0); var up := (ss(0.0, 5.0, q) if F1 else 1.0)
	for i in 18:
		var sd := float(i) + 100.0; var per := 2.8 + 2.6 * hs(sd * 1.9); var u := fposmod(open_t / per + hs(sd * 4.7), 1.0)
		var p := Vector2(R * (0.03 + 0.94 * hs(sd * 2.3)) + 18.0 * u * sin(open_t * (1.1 + hs(sd * 3.3)) + sd * 2.0), H * (1.05 - u * 1.14))
		if absf(p.x - R * 0.5) < R * 0.30: continue      # keep them off his face and the name
		var fl := 0.50 + 0.50 * sin(open_t * (8.0 + 8.0 * hs(sd * 5.1)) + sd * 3.0); var a := up * ss(0.0, 0.10, u) * (1.0 - ss(0.80, 1.0, u)) * fl; var rad := (0.6 + 1.0 * hs(sd * 6.1)) * k
		front.draw_circle(p, rad * 2.2, Color(1.0, 0.44, 0.10, 0.08 * a)); front.draw_circle(p, rad, Color(1.0, 0.70 + 0.22 * hs(sd * 4.4), 0.34, 0.62 * a))
	for i in 14:
		var sd := float(i) + 300.0; var u := fposmod(open_t * (0.045 + 0.05 * hs(sd * 2.7)) + hs(sd * 5.3), 1.0)
		var p := Vector2(R * hs(sd * 3.1) + 24.0 * sin(open_t * 0.8 + sd), H * (u * 1.12 - 0.06))
		if absf(p.x - R * 0.5) < R * 0.30: continue
		var a := up * ss(0.0, 0.10, u) * (1.0 - ss(0.88, 1.0, u)) * (0.14 + 0.16 * hs(sd * 1.7))
		front.draw_circle(p, (0.7 + 1.1 * hs(sd * 4.3)) * k, Color(0.90, 0.84, 0.76, a))

func _draw_film() -> void:      # hairs, scratches and dirt, new ones on every picture
	var f := floorf(open_t * 12.0); film.draw_rect(Rect2(-14, -14, R + 28, H + 28), Color(0.10, 0.03, 0.0, 0.05 * hs(f * 1.9)))
	for i in 3:
		if hs(f * 0.31 + i * 17.0) > 0.45: continue
		var x := R * hs(floorf(f / (7.0 + i * 5.0)) * 3.3 + i * 11.0) + 2.0 * hs(f + i); film.draw_line(Vector2(x, -10), Vector2(x + 2.0, H + 10), Color(1.0, 0.92, 0.75, 0.10 + 0.16 * hs(f + i * 3.0)), 0.8)
	for i in 9:
		var s := f * 7.0 + i; if hs(s) > 0.5: continue
		var p := Vector2(R * hs(s * 1.3), H * hs(s * 2.1)); film.draw_circle(p, 0.5 + 1.4 * hs(s * 3.9), Color(0.05, 0.02, 0.02, 0.7) if i % 3 else Color(1.0, 0.94, 0.8, 0.6))
	if hs(floorf(f / 4.0) * 5.7) > 0.86: var p := Vector2(R * hs(f * 0.5), H * hs(f * 0.7)); film.draw_arc(p, 9.0 + 12.0 * hs(f), 0.5, 2.6 + hs(f) * 2.0, 14, Color(0.04, 0.02, 0.02, 0.75), 0.9)

# ---------- the buttons (drawn by main, on top) ----------
func hud(t: float) -> void:
	var m = c.menu; var hit := pow(1.0 - fposmod(q, 1.0), 2.5); var x := 12.0 + maxf(0.0, R - 772.0) * 0.08; var rw := minf(R * 0.245, H * 0.56); var ow := rw * 0.66; var a := Rect2(x, H - rw * 0.4107 - 10.0, rw, rw * 0.4107); var o := Rect2(R - x - ow, H - ow * 0.5 - 18.0, ow, ow * 0.5)
	c.buttons.append([Rect2(a.position - Vector2(0, 24), Vector2(150, 24)), m._secret_tap]); c.buttons.append([Rect2(R * 0.18, H * 0.52, R * 0.64, H * 0.25), m._cheat_tap]); c.buttons.append([a.grow(4), c.open_map]); c.buttons.append([o.grow(6), func(): m.open_hub(0)])
	tex(c, "ride", a.get_center(), rw, -0.030, 1.0 + 0.035 * hit); tex(c, "options", o.get_center(), ow, 0.035)
	txt(c, FT, Vector2(a.position.x + 6.0, a.position.y - 9.0), "$%d   RUNS %d" % [c.Save.data.gold, c.Save.data.stats.runs], 13, PAPER, 0); var vf := FileAccess.open("res://version.txt", FileAccess.READ); txt(c, FT, Vector2(R - x - 4.0, H - 9.0), "UPDATE " + (vf.get_as_text().strip_edges() if vf else "DEV"), 9, Color(PAPER, 0.85), 2, 1.0)
	if t - m.cheat_msg_t < 3.0 and m.cheat_msg != "": txt(c, FA, Vector2(R * 0.5, H * 0.80), m.cheat_msg, 18, Color("ffd45a"))
