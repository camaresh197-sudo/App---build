extends RefCounted
# Staging of the pillar cutscene from the drop on (22.0 s): sets, crew formations, the hero suit's dance, lip sync and scenes.
# pillar.gd keeps the clock, the cameras' primitive (_set_cam), Jeff's clips, the armour and all of the gameplay; it calls
# build() once, crew() every frame and scene() for every section but Act 1 and S2 (Jeff growing), which still live there.
# Story: the crew rises and dances, Jeff armours up and brags, his rainbow makes them bow; the hero's chair calls his suit, the
# parts fall from the sky and build him in a hangar; he bursts up through the arena floor, trades moves with Jeff, rockets up the
# pillar, squares up - and gets slapped back into the chair, which is where the climb starts.
const Moves := preload("res://scripts/pillar_moves.gd")
const RobotShell := preload("res://scripts/robot_shell.gd")
const BT := 60.0 / 134.4
const TOP := 238.0
const LIPS := "res://data/data_pillar_lips.json"
const SUIT_Z := 15.0            # where the suit stands in the arena (S8), in front of the pillar
const ORDER := ["pelvis", "groin", "torso", "chest_core", "beads", "backpack", "thruster_L", "thruster_R", "neck", "head", "visor", "crest_V", "ear_L", "ear_R",
	"shoulder_L", "shoulder_R", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "fist_L", "fist_R", "thigh_L", "thigh_R", "shin_L", "shin_R", "foot_L", "foot_R"]
# assembly order: the helmet first (from then on he sings in the suit's voice), then from the boots up, the fists last
const STAGE := {"head": 0, "visor": 0, "crest_V": 0, "ear_L": 0, "ear_R": 0, "foot_L": 1, "foot_R": 1, "shin_L": 2, "shin_R": 2, "pelvis": 3, "thigh_L": 3, "thigh_R": 3,
	"groin": 4, "torso": 5, "chest_core": 5, "beads": 5, "neck": 5, "backpack": 6, "thruster_L": 6, "thruster_R": 6, "shoulder_L": 6, "shoulder_R": 6,
	"upperarm_L": 6, "upperarm_R": 6, "forearm_L": 6, "forearm_R": 6, "fist_L": 7, "fist_R": 7}
const PRE := 3.0                                                # beats of the hangar before S5's first word: the helmet has to be on by then
const LAND_B := [-1.0, 3.0, 7.0, 11.0, 14.0, 18.0, 24.0, 33.0]      # beat (from S5) each stage hits home
const HERO_UP := 0.08                                           # the boots' soles
const FLY := 0.46

var L                            # pillar.gd
var bay: Node3D; var bay_mats: Array = []; var bay_roof: MultiMeshInstance3D
var deck: MeshInstance3D; var deck_mat: ShaderMaterial
var beams: Array = []; var beam_mat: ShaderMaterial
var clouds: MeshInstance3D
var bow_arc: MeshInstance3D; var bow_mat: ShaderMaterial
var turd: Node3D; var splat: Node3D
var gas: MeshInstance3D; var gas_mat: ShaderMaterial
var tails: MultiMeshInstance3D
var lips := {}
var meshes := {}                 # suit part -> its mesh nodes
var _fired := {}
var _last_tm := -1.0
var _jaw := -1; var _jfaces: Array = []
var sad := 0.0; var eyes_shut := 0.0      # the outro: Jeff grieves for himself

# ================================================================ sets
static func _sm(code: String) -> ShaderMaterial:
	var s := Shader.new(); s.code = code
	var mt := ShaderMaterial.new(); mt.shader = s
	return mt

func _add(parent: Node, mesh: Mesh, pos: Vector3, mt: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.position = pos; mi.rotation_degrees = rot; mi.material_override = mt
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi

static func _cylm(rt: float, rb: float, h: float, seg := 32, caps := true) -> CylinderMesh:
	var c := CylinderMesh.new(); c.top_radius = rt; c.bottom_radius = rb; c.height = h; c.radial_segments = seg; c.rings = 1
	c.cap_top = caps; c.cap_bottom = caps
	return c

func build(level) -> void:
	L = level
	if FileAccess.file_exists(LIPS):
		var js = JSON.parse_string(FileAccess.get_file_as_string(LIPS))
		if js is Dictionary: lips = js
	_build_stage()
	_build_bay()
	_build_props()

func _build_stage() -> void:
	# LED dance floor: rings of tiles that light up on the beat
	deck_mat = _sm("""shader_type spatial;
render_mode unshaded, shadows_disabled;
uniform float beat = 0.0;
uniform float gain = 1.0;
uniform vec4 tint = vec4(1.0);
varying vec2 p;
void vertex() { p = VERTEX.xz; }
float h(vec2 q) { return fract(sin(dot(q, vec2(12.9, 78.2))) * 43758.5); }
void fragment() {
	float r = length(p); float a = atan(p.x, p.y) / 6.2831853 + 0.5;
	float ring = floor(r / 0.92); float n = max(ring * 6.0, 1.0);
	float cell = floor(a * n);
	vec2 g = vec2(fract(r / 0.92), fract(a * n));
	float w = 0.92 * 6.2831853 * (ring + 0.5) / n;
	float edge = smoothstep(0.03, 0.07, min(g.x, 1.0 - g.x)) * smoothstep(0.03, 0.07, min(g.y, 1.0 - g.y) * w);
	float b = floor(beat); float f = fract(beat);
	float wave = exp(-pow(ring - f * 11.0, 2.0) * 0.9) * (mod(b, 2.0) < 0.5 ? 1.0 : 0.45);
	float tw = step(0.80, h(vec2(cell + ring * 31.0, b))) * exp(-f * 2.2);
	float k = mod(ring + floor(beat / 8.0), 3.0);
	vec3 c = k < 0.5 ? vec3(1.0, 0.22, 0.60) : (k < 1.5 ? vec3(0.20, 0.72, 1.0) : vec3(0.52, 0.26, 1.0));
	vec3 col = mix(vec3(0.05, 0.04, 0.13), c, 0.10 + 0.55 * wave + 0.38 * tw);
	ALBEDO = mix(vec3(0.015, 0.012, 0.04), col, edge) * gain * tint.rgb;
}""")
	deck = _add(L.stage_grp, _cylm(8.62, 8.62, 0.02, 56), Vector3(0, TOP + 0.066, 0), deck_mat)
	deck.visible = false
	# light beams: thin, soft edged, swinging from the back rim
	beam_mat = _sm("""shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
instance uniform vec4 col : source_color = vec4(1.0);
varying float hgt;
void vertex() { hgt = UV.y; }
void fragment() {
	float e = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float v = 1.0 - clamp(hgt * 2.0, 0.0, 1.0);
	ALBEDO = col.rgb;
	ALPHA = col.a * pow(e, 1.8) * pow(1.0 - v, 1.7);
}""")
	var cone := _cylm(1.25, 0.10, 30.0, 20, false)
	for i in 10:
		var piv := Node3D.new(); L.stage_grp.add_child(piv)
		var an := PI + (float(i) - 4.5) * 0.30
		piv.position = Vector3(sin(an) * 8.7, TOP - 0.2, cos(an) * 8.7)
		var mi := _add(piv, cone, Vector3(0, 15.0, 0), beam_mat)
		mi.set_instance_shader_parameter("col", Color([Color("ff5fae"), Color("3bd6ff"), Color("ffd23a"), Color("a070ff")][i % 4], 0.30))
		piv.visible = false
		beams.append(piv)
	# a sea of sunset clouds under the platform
	var nz := FastNoiseLite.new(); nz.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; nz.frequency = 0.012; nz.fractal_octaves = 4
	var nt := NoiseTexture2D.new(); nt.width = 256; nt.height = 256; nt.seamless = true; nt.noise = nz
	var cm := _sm("""shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
uniform sampler2D n : repeat_enable, filter_linear_mipmap;
uniform float dim = 1.0;
uniform vec4 tint = vec4(1.0);
varying vec3 wp;
void vertex() { wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 q = wp.xz;
	float a = texture(n, q * 0.0042 + vec2(TIME * 0.004, 0.0)).r;
	float b = texture(n, q * 0.0125 - vec2(0.0, TIME * 0.006)).r;
	float d = a * 0.65 + b * 0.35;
	float far = clamp(length(q) / 420.0, 0.0, 1.0);
	float lit = clamp((d - 0.35) * 2.4 + (b - texture(n, q * 0.0125 + vec2(0.02, 0.03)).r) * 1.4, 0.0, 1.0);
	vec3 c = mix(vec3(0.20, 0.09, 0.34), vec3(1.0, 0.52, 0.50), lit);
	c = mix(c, vec3(1.0, 0.80, 0.56), smoothstep(0.65, 1.0, lit));
	ALBEDO = mix(c, vec3(1.0, 0.50, 0.24), smoothstep(0.35, 1.0, far) * 0.85) * dim * tint.rgb;
	ALPHA = mix(smoothstep(0.30, 0.52, d), 1.0, smoothstep(0.2, 0.7, far)) * smoothstep(1.0, 0.86, length(q) / 440.0) * 0.96;
}""")
	cm.set_shader_parameter("n", nt)
	var pl := PlaneMesh.new(); pl.size = Vector2(880, 880)
	clouds = _add(L.world, pl, Vector3(0, TOP - 22.0, 0), cm)
	clouds.visible = false
	# rainbow over the stage, drawn from one end to the other by `prog`
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 72:
		var u0 := float(i) / 72.0; var u1 := float(i + 1) / 72.0
		for q in [[u0, 0.0], [u1, 0.0], [u1, 1.0], [u0, 0.0], [u1, 1.0], [u0, 1.0]]:
			var rr := lerpf(7.4, 11.0, q[1]); var aa: float = PI * float(q[0])
			st.set_uv(Vector2(q[0], q[1])); st.add_vertex(Vector3(-cos(aa) * rr * 1.12, sin(aa) * rr, 0))
	bow_mat = _sm("""shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
uniform float prog = 0.0;
uniform float beat = 0.0;
void fragment() {
	float k = floor((1.0 - UV.y) * 7.0);
	vec3 c = clamp(abs(fract(vec3(k * 0.135) + vec3(0.0, 0.667, 0.333)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
	c = mix(c, vec3(1.0), 0.12 + 0.5 * exp(-fract(beat) * 4.0) * step(0.75, fract(UV.x * 5.0 - beat * 0.5)));
	float tip = exp(-abs(UV.x - prog) * 26.0);
	ALBEDO = c + vec3(tip);
	ALPHA = step(UV.x, prog) * smoothstep(0.0, 0.04, UV.y) * smoothstep(1.0, 0.96, UV.y) * 0.92;
}""")
	bow_arc = _add(L.stage_grp, st.commit(), Vector3(0, TOP - 0.6, -6.2), bow_mat)
	bow_arc.visible = false

func _build_bay() -> void:
	# the hangar under the arena: lit floor, equaliser walls, scanner rings, a roof of twelve plates
	bay = Node3D.new(); bay.name = "Bay"; bay.visible = false
	L.vp.add_child(bay)
	var fl := _sm("""shader_type spatial;
render_mode unshaded, shadows_disabled;
uniform float beat = 0.0;
varying vec2 p;
void vertex() { p = VERTEX.xz; }
void fragment() {
	float r = length(p); float a = atan(p.x, p.y);
	float f = fract(beat);
	vec3 col = vec3(0.020, 0.024, 0.060) + vec3(0.05, 0.07, 0.17) * exp(-r * 0.35);
	vec2 g = abs(fract(p * 0.8) - 0.5);
	col += vec3(0.05, 0.10, 0.22) * smoothstep(0.47, 0.5, max(g.x, g.y));
	for (int i = 0; i < 4; i++) {
		float R = 1.7 + 1.55 * float(i);
		float ln = smoothstep(0.075, 0.03, abs(r - R));
		float gl = exp(-abs(r - R) * 5.0) * 0.22;
		vec3 c = i % 2 == 0 ? vec3(0.18, 0.80, 1.0) : vec3(1.0, 0.30, 0.62);
		col += c * (ln + gl) * (0.45 + 0.75 * exp(-f * 4.0) * (mod(floor(beat) + float(i), 2.0)));
	}
	float hz = step(0.5, fract(a * 6.0 / 3.14159 + r * 0.6)) * step(1.25, r) * step(r, 1.55);
	col = mix(col, vec3(0.95, 0.66, 0.10), hz * 0.8);
	ALBEDO = col;
}""")
	_add(bay, _cylm(10.0, 10.0, 0.1, 48), Vector3(0, -0.05, 0), fl)
	var wl := _sm("""shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled;
uniform float beat = 0.0;
float h(float x) { return fract(sin(x * 91.7) * 4375.5); }
void fragment() {
	float u = UV.x * 72.0; float v = (1.0 - UV.y * 2.0) * 10.0;
	float c = floor(u); float fu = fract(u);
	vec3 col = mix(vec3(0.030, 0.034, 0.085), vec3(0.075, 0.050, 0.150), clamp(v / 10.0, 0.0, 1.0));
	col *= 0.75 + 0.35 * step(0.04, fract(v * 0.55)) * step(0.05, fract(u / 6.0));
	float f = fract(beat);
	float lv = 0.8 + (1.4 + 2.6 * h(c + floor(beat) * 3.0)) * (0.35 + 0.65 * exp(-f * 3.0));
	float seg = step(0.22, fract(v * 4.0)) * step(0.16, fu) * step(fu, 0.84);
	vec3 bc = mix(vec3(0.12, 0.72, 1.0), vec3(1.0, 0.24, 0.62), clamp(v / 4.2, 0.0, 1.0));
	bool post = mod(c, 12.0) < 1.0;
	if (post) { float s = smoothstep(0.5, 0.0, abs(fu - 0.5)); col += vec3(1.0, 0.86, 0.66) * (0.35 * s + 0.75 * step(0.40, 1.0 - abs(fu - 0.5) * 2.0)); }
	else col += bc * seg * (v < lv ? 0.55 : 0.05) * step(0.25, v);
	col += vec3(0.95, 0.5, 0.12) * step(7.2, v) * step(v, 7.5) * 0.8;
	ALBEDO = col;
}""")
	_add(bay, _cylm(9.6, 9.6, 10.0, 60, false), Vector3(0, 5.0, 0), wl)
	bay_mats = [fl, wl]
	for i in 3:
		var tm := TorusMesh.new(); tm.inner_radius = 1.95 + 0.25 * float(i); tm.outer_radius = tm.inner_radius + 0.07; tm.rings = 48; tm.ring_segments = 6
		var mt := StandardMaterial3D.new(); mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt.albedo_color = [Color("3bd6ff"), Color("ff5fae"), Color("ffd23a")][i]
		var r := _add(bay, tm, Vector3.ZERO, mt); r.name = "Scan%d" % i
	var wedge := SurfaceTool.new(); wedge.begin(Mesh.PRIMITIVE_TRIANGLES)
	var a0 := -PI / 12.0
	for i in 4:
		var x0 := a0 + float(i) * PI / 24.0; var x1 := x0 + PI / 24.0
		for q in [Vector3.ZERO, Vector3(sin(x1), 0, cos(x1)) * 9.6, Vector3(sin(x0), 0, cos(x0)) * 9.6]:
			wedge.set_uv(Vector2(q.length() / 9.6, 0)); wedge.add_vertex(q)
	var rm := _sm("""shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
varying vec2 p;
void vertex() { p = vec2(length(VERTEX.xz), atan(VERTEX.x, VERTEX.z)); }
void fragment() {
	float e = step(abs(p.y), 0.245) * step(0.10, fract(p.x * 0.55));
	vec3 c = mix(vec3(0.02), vec3(0.10, 0.10, 0.19), e);
	c += vec3(0.95, 0.62, 0.12) * step(8.2, p.x) * step(0.5, fract(p.y * 12.0)) * 0.7;
	c += vec3(0.3, 0.9, 1.0) * smoothstep(0.05, 0.0, abs(p.x - 4.4)) * 0.8;
	ALBEDO = c;
}""")
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = wedge.commit(); mm.instance_count = 12
	bay_roof = MultiMeshInstance3D.new(); bay_roof.multimesh = mm; bay_roof.material_override = rm
	bay_roof.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; bay_roof.extra_cull_margin = 40.0
	L.vp.add_child(bay_roof)
	bay_roof.visible = false

func _build_props() -> void:
	turd = Node3D.new(); turd.name = "Turd"; turd.visible = false; L.world.add_child(turd)
	var br := RobotShell.material(); br.set_shader_parameter("use_vertex", false); br.set_shader_parameter("paint", Color("5a3413")); br.set_shader_parameter("gloss", 0.75)
	br.set_shader_parameter("rim", 0.15)
	for q in [[0.78, 0.0, 0.26], [0.60, 0.40, 0.23], [0.40, 0.74, 0.19]]:
		var t := TorusMesh.new(); t.inner_radius = maxf(0.02, float(q[0]) - 2.0 * float(q[2])); t.outer_radius = q[0]; t.rings = 28; t.ring_segments = 12
		var mi := _add(turd, t, Vector3(0, q[1], 0), br); mi.scale = Vector3(1, 1.05, 1)
	var c := _cylm(0.0, 0.30, 0.55, 16); _add(turd, c, Vector3(0, 0.98, 0), br, Vector3(0, 0, -14))
	_add(turd, _cylm(0.5, 0.6, 0.5, 18), Vector3(0, 0.15, 0), br)
	for s in [-1.0, 1.0]:
		L._sph(turd, 0.17, Vector3(0.21 * s, 0.52, 0.52), Color.WHITE, "sky", 12)
		L._sph(turd, 0.08, Vector3(0.21 * s, 0.52, 0.66), Color("101018"), "sky", 10)
	splat = Node3D.new(); splat.name = "Splat"; splat.visible = false; L.world.add_child(splat)
	var rng := RandomNumberGenerator.new(); rng.seed = 41
	for i in 13:
		var an := rng.randf() * TAU; var r := 0.0 if i == 0 else rng.randf_range(0.8, 2.4)
		var s := SphereMesh.new(); s.radius = 1.3 if i == 0 else rng.randf_range(0.2, 0.62); s.height = s.radius * 2.0; s.radial_segments = 16; s.rings = 8
		var mi := _add(splat, s, Vector3(sin(an) * r, 0.02, cos(an) * r), br); mi.scale = Vector3(1, 0.22, 1)
	gas_mat = _sm("""shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
uniform float power = 1.0;
void fragment() {
	float v = clamp(UV.y * 2.0, 0.0, 1.0);
	float n = sin(v * 26.0 - TIME * 46.0) * 0.5 + 0.5;
	float e = abs(dot(normalize(NORMAL), normalize(VIEW)));
	ALBEDO = mix(vec3(1.0, 0.92, 0.55), mix(vec3(1.0, 0.45, 0.10), vec3(0.45, 1.0, 0.25), smoothstep(0.35, 0.9, v)), smoothstep(0.0, 0.35, v));
	ALPHA = (1.0 - v) * (0.55 + 0.35 * n) * pow(e, 1.3) * power;
}""")
	gas = _add(L.world, _cylm(0.16, 1.5, 1.0, 22, false), Vector3.ZERO, gas_mat)
	gas.visible = false
	var tm := MultiMesh.new(); tm.transform_format = MultiMesh.TRANSFORM_3D; tm.mesh = _cylm(0.02, 0.5, 1.0, 10, false); tm.instance_count = ORDER.size()
	var tmat := _sm("""shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
void fragment() {
	float v = clamp(UV.y * 2.0, 0.0, 1.0);
	float e = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	ALBEDO = mix(vec3(1.0, 0.25, 0.10), vec3(1.0, 0.86, 0.50), v * v);
	ALPHA = v * pow(e, 1.4) * 0.85;
}""")
	tails = MultiMeshInstance3D.new(); tails.multimesh = tm; tails.material_override = tmat; tails.visible = false
	tails.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; tails.extra_cull_margin = 300.0
	L.vp.add_child(tails)

func props_off() -> void:
	for n in [deck, clouds, bow_arc, turd, splat, gas, tails, bay, bay_roof]:
		if n != null: n.visible = false
	for b in beams: b.visible = false

# gameplay: everything of the show goes away
# the real hero, standing in the hangar while the suit is built round him (borrowed from the chair; stop() gives him back)
var _hero_home := false
func hero_stand(k: Array, lift: float, tm: float, fists := 0.0, helmet := false) -> void:      # in dance pose k; the suit's parts ride on the same joints
	var h = L._seat_h3d; var pv: Node3D = L.seat_hero
	if h == null or pv == null: return
	if pv.get_parent() != bay:
		pv.get_parent().remove_child(pv); bay.add_child(pv); _hero_home = false
	pv.visible = true; pv.position = Vector3(0, lift, 0); pv.rotation = Vector3(0, PI + float(k[9]), 0)      # (his rig is built facing the seat's way)
	h.pose(0.0, 0.0, 0.0)
	var J := Moves.hero_joints(k)
	for nm in J["loc"]: (h.j[nm] as Node3D).basis = J["loc"][nm]
	(h.j["pelvis"] as Node3D).position = J["p"]
	if helmet: (h.j["head"] as Node3D).scale = Vector3.ONE * 0.3      # his head and hat are inside the helmet now
	for sd in ["l", "r"]:
		for nm in ["thigh_", "shin_", "foot_", "toe_", "uarm_", "fore_", "hand_"]: (h.j[nm + sd] as Node3D).rotation = Vector3.ZERO
		var c := -lerpf(0.35, 1.45, fists)
		for f in 4:
			(h.j["fg%d_%s" % [f, sd]] as Node3D).rotation = Vector3(c, 0, (f - 1.5) * 0.12 * (1.0 - fists))
			(h.j["fh%d_%s" % [f, sd]] as Node3D).rotation = Vector3(c * 1.15, 0, 0)
	h._rig_sync()
	h._neck_skin_sync()

func hero_sit() -> void:
	var h = L._seat_h3d; var pv: Node3D = L.seat_hero
	if h == null or pv == null or _hero_home: return
	if pv.get_parent() != L.seat_lift:
		pv.get_parent().remove_child(pv); L.seat_lift.add_child(pv)
	pv.visible = false; pv.rotation = Vector3.ZERO; pv.position = Vector3(0, L.SEAT_HERO_DY, L.SEAT_HERO_DZ)
	h.look = Vector2.ZERO; h.talk = 0.0
	(h.j["head"] as Node3D).scale = Vector3.ONE
	for nm in ["spine", "spine2", "chest", "neck", "neck2", "clav_l", "clav_r"]: (h.j[nm] as Node3D).rotation = Vector3.ZERO
	h.pose(0.0)
	for sd in ["l", "r"]:
		var d := -1.0 if sd == "l" else 1.0
		(h.j["hip_" + sd] as Node3D).rotation = Vector3(-1.50, 0.0, -0.05 * d)
		(h.j["knee_" + sd] as Node3D).rotation = Vector3(1.50, 0.0, 0.0)
		(h.j["ankle_" + sd] as Node3D).rotation = Vector3.ZERO
	(h.j["pelvis"] as Node3D).rotation = Vector3.ZERO
	(h.j["pelvis"] as Node3D).position = Vector3(0.0, 0.82, 0.0)
	h._rig_sync()
	_hero_home = true

# seated, but awake: turns and tips his head (S4). hero_sit() puts it straight again
func hero_glance(yaw: float, pitch: float) -> void:
	var h = L._seat_h3d
	if h == null or L.seat_hero == null: return
	(h.j["head"] as Node3D).rotation = Vector3(pitch, yaw, 0.0)
	h._rig_sync()

func stop() -> void:
	props_off()
	hero_sit()
	if L.seat_hero:                                              # the crash ends on the last frame: his hat would fill the climb view
		L.seat_hero.visible = false; L.seat_hero.position = Vector3(0, L.SEAT_HERO_DY, L.SEAT_HERO_DZ)
	for n in [deck, clouds, bow_arc, gas, tails, bay, bay_roof, splat, turd]:
		if n != null and is_instance_valid(n): n.queue_free()
	for b in beams: b.queue_free()
	for n in _fp: n.queue_free()
	if sky_props: sky_props.queue_free(); sky_props = null
	_fp = []
	beams = []; deck = null; clouds = null; bow_arc = null; gas = null; tails = null; bay = null; bay_roof = null; splat = null; turd = null
	for mi in _jfaces:
		for bi in (mi as MeshInstance3D).get_blend_shape_count(): mi.set_blend_shape_value(bi, 0.0)
	if _jaw >= 0 and L.jskel: L.jskel.set_bone_pose_rotation(_jaw, L.jskel.get_bone_rest(_jaw).basis.get_rotation_quaternion())

func _stage_look(beat: float, cloudy := true, beam := 1.0) -> void:
	deck.visible = true; deck_mat.set_shader_parameter("beat", beat)
	clouds.visible = cloudy
	for i in beams.size():
		var b: Node3D = beams[i]
		b.visible = beam > 0.0
		var sg := -1.0 if i < 5 else 1.0
		var sw := sin(PI * beat * 0.25 + float(i % 5) * 0.55)
		b.rotation = Vector3(-0.30 - 0.16 * cos(PI * beat * 0.125 + float(i)), 0, sg * (0.16 + 0.34 * sw))

# ================================================================ helpers
func once(id: String, tm: float, t0: float) -> bool:              # true in the first frame after t0 (never when a jump landed long after it)
	if tm < t0 or _fired.has(id): return false
	_fired[id] = true
	return tm < t0 + 0.4

func shake(v: float) -> void:
	if L.m.get("shake") != null: L.m.shake = maxf(L.m.shake, v)

func flash(tm: float, t0: float, a: float, d := 0.18) -> void:
	if tm >= t0 and tm < t0 + d: L._flash_v = maxf(L._flash_v, a * (1.0 - (tm - t0) / d))

static func pop(x: float, k := 6.0) -> float: return exp(-x * k) if x >= 0.0 else 0.0
static func jit(a: float) -> Vector3: return Vector3(randf_range(-1, 1), randf_range(-1, 1), 0.0) * a

func lip(who: String, t: float) -> Vector2:                       # x = how open, y = how round
	for ln in lips.get(who, []):
		var i := (t - float(ln["t"])) * 30.0
		var o: Array = ln["o"]
		if i < 0.0 or i >= float(o.size() - 1): continue
		var a := int(i); var f := i - float(a)
		return Vector2(lerpf(o[a], o[a + 1], f), lerpf(ln["r"][a], ln["r"][a + 1], f))
	return Vector2.ZERO

# Jeff's mouth from the vocal takes: face shapes while he is himself, the shell's jaw when he is the robot. Called after his clip.
func jeff_mouth(t: float, v := Vector2(-1.0, 0.0)) -> void:
	if L.jskel == null: return
	if _jaw < 0:
		_jaw = L.jskel.find_bone("jaw")
		for mi in L.jbody:
			if (mi as MeshInstance3D).find_blend_shape_by_name("jawOpen") >= 0: _jfaces.append(mi)
	if v.x < 0.0: v = lip("jeff", t)
	if _jaw >= 0:
		var r: Quaternion = L.jskel.get_bone_rest(_jaw).basis.get_rotation_quaternion()
		L.jskel.set_bone_pose_rotation(_jaw, r * Quaternion(Vector3.RIGHT, deg_to_rad((13.0 if L.jbody_on else 24.0) * v.x)))
	if not L.jbody_on: return
	var bl := 1.0 - absf(clampf(fposmod(t, 3.4) / 0.09 - 1.0, -1.0, 1.0))
	var w := {"jawOpen": 0.62 * v.x * (1.0 - 0.35 * v.y), "mouthFunnel": 0.75 * v.x * v.y, "mouthPucker": 0.35 * v.x * v.y, "mouthLowerDownLeft": 0.28 * v.x, "mouthLowerDownRight": 0.28 * v.x,
		"mouthUpperUpLeft": 0.18 * v.x, "mouthUpperUpRight": 0.18 * v.x, "mouthStretchLeft": 0.25 * v.x * (1.0 - v.y), "mouthStretchRight": 0.25 * v.x * (1.0 - v.y),
		"mouthSmileLeft": 0.35 * (1.0 - v.x) * (1.0 - sad), "mouthSmileRight": 0.35 * (1.0 - v.x) * (1.0 - sad), "mouthFrownLeft": 0.7 * sad, "mouthFrownRight": 0.7 * sad, "browInnerUp": 0.9 * sad,
		"eyeBlinkLeft": maxf(bl, eyes_shut), "eyeBlinkRight": maxf(bl, eyes_shut), "browOuterUpLeft": 0.5 * v.x, "browOuterUpRight": 0.3 * v.x}
	for mi in _jfaces:
		for k in w:
			var bi: int = (mi as MeshInstance3D).find_blend_shape_by_name(k)
			if bi >= 0: mi.set_blend_shape_value(bi, w[k])

# ---------------------------------------------------------------- the suit
func _suit_meshes() -> void:
	if not meshes.is_empty() or L.suit == null: return
	for n in L.suit.find_children("*", "MeshInstance3D", true, false):
		var p: Node = n
		while p != null and not L.suit_parts.has(String(p.name)): p = p.get_parent()
		if p == null: continue
		var nm := String(p.name)
		if not meshes.has(nm): meshes[nm] = []
		meshes[nm].append(n)

func parts(upto: int, only := {}) -> void:                        # which assembly stages show (children keep showing when a parent is hidden)
	_suit_meshes()
	L.suit.visible = true
	for nm in meshes:
		var on := int(STAGE.get(nm, 0)) <= upto
		for mi in meshes[nm]: (mi as MeshInstance3D).layers = 1 if on else 0
	for nm in L.suit_parts: (L.suit_parts[nm] as Node3D).visible = true

func put(g: Dictionary) -> void:                                  # part transforms in the suit root's space -> nodes
	for nm in ORDER:
		if not g.has(nm) or not L.suit_parts.has(nm): continue
		var pn := str(L.suit_par.get(nm, ""))
		(L.suit_parts[nm] as Node3D).transform = (g[pn] as Transform3D).affine_inverse() * (g[nm] as Transform3D) if g.has(pn) else g[nm]

# stand the suit at pos, facing yaw (0 = +Z, the camera), in pose k; age[stage] = seconds since a stage started flying in
func suit(pos: Vector3, yaw: float, k: Array, sc := 1.0, ages := {}, tilt := Vector3.ZERO, own := 1.0) -> void:      # own: 0 = worn on the hero's body at his size, 1 = the suit's full size
	L.suit.scale = Vector3.ONE
	var b := Basis.from_euler(Vector3(0, yaw + PI + float(k[9]), 0))
	if tilt != Vector3.ZERO: b = Basis.from_euler(tilt) * b
	L.suit.transform = Transform3D(b.scaled(Vector3.ONE * sc), pos)
	var g := Moves.suit_globals(k, L.suit_rest, L.suit_par, ORDER)
	if own < 1.0:
		var wg := Moves.worn_globals(k, L.suit_rest, L.suit_par, ORDER)
		for nm in wg:
			var x: Transform3D = wg[nm]; var y: Transform3D = g[nm]
			g[nm] = Transform3D(Basis(x.basis.x.lerp(y.basis.x, own), x.basis.y.lerp(y.basis.y, own), x.basis.z.lerp(y.basis.z, own)), x.origin.lerp(y.origin, own))
	for st in ages:
		var age: float = ages[st]
		if age > FLY + 0.25: continue
		var i := 0
		for nm in ORDER:
			i += 1
			if int(STAGE[nm]) != int(st) or not g.has(nm): continue
			var h := fposmod(float(i) * 0.618, 1.0)
			var u := clampf((age - h * 0.13) / FLY, 0.0, 1.0)
			var e := 1.0 - pow(1.0 - clampf(u / 0.62, 0.0, 1.0), 2.4)
			var sd := 1.0 if i % 2 == 0 else -1.0
			var off := Vector3(sd * (2.6 + 1.6 * h), 1.2 + 1.8 * h, -2.8 - 1.2 * h) * (1.0 - e)
			var tw := Vector3((1.0 - h) * 2.8, sd * 3.4, h * 2.6)
			if int(st) == 0: off = Vector3(0, 1.7 * (1.0 - e), 0); tw = Vector3.ZERO      # the helmet comes straight down over his head
			if int(st) == 4: off = Vector3(0, -0.25, -2.4) * (1.0 - e); tw = Vector3(0, 0, 3.0)      # the groin guard flies straight in from the front and locks on the belt
			var f := lerpf(0.3, 1.2, e)
			if u > 0.62: f = 1.0 + 0.22 * exp(-4.4 * (u - 0.62) / 0.38) * cos((u - 0.62) / 0.38 * PI * 2.2)
			if u >= 1.0: f = 1.0
			var t: Transform3D = g[nm]
			g[nm] = Transform3D(t.basis * Basis.from_euler(tw * (1.0 - e)) * Basis.from_scale(Vector3.ONE * f), t.origin + off)
	put(g)

func face(f: String, t: float, power := 1.0, k := 0.35) -> void:
	var v := lip("suit", t)
	var bl := 1.0 - absf(clampf(fposmod(t, 2.9) / 0.07 - 1.0, -1.0, 1.0))
	RobotShell.suit_face(L.suit_rig, f, bl, v.x, power, k)

func gl(k: float) -> void: L._glow_set(true, k)

func part_pos(nm: String) -> Vector3: return (L.suit_parts[nm] as Node3D).global_position

func spot(p: Vector3, at: Vector3, e := 8.0) -> void:
	L.spot.visible = true; L.spot.light_energy = e
	L.spot.position = p; L.spot.look_at(at, Vector3.UP)

# the loose parts as a swarm of meteors around c, flying along fw
func swarm(c: Vector3, fw: Vector3, spread: float, sc: float, tm: float, tail: float, stretch := 1.0) -> void:
	parts(9)
	L.suit.transform = Transform3D.IDENTITY
	tails.visible = true
	var side := fw.cross(Vector3(0.3, 1, 0.2)).normalized(); var up := side.cross(fw).normalized()
	var g := {}
	var tb := Basis(Quaternion(Vector3.DOWN, -fw)) if absf(fw.dot(Vector3.DOWN)) < 0.999 else Basis.IDENTITY
	for i in ORDER.size():
		var nm: String = ORDER[i]
		var h := fposmod(float(i) * 0.618, 1.0); var h2 := fposmod(float(i) * 0.755, 1.0)
		var a := TAU * h + tm * (1.4 + 1.6 * h2)
		var r := spread * (0.25 + 0.75 * h2)
		var p := c + (side * cos(a) + up * sin(a)) * r - fw * (h * 2.0 - 1.0) * spread * stretch
		g[nm] = Transform3D(Basis.from_euler(Vector3(tm * (3.0 + 4.0 * h), tm * (2.0 + 5.0 * h2), h * 6.0)).scaled(Vector3.ONE * sc), p)
		tails.multimesh.set_instance_transform(i, Transform3D(tb * Basis.from_scale(Vector3(sc * 0.8, tail, sc * 0.8)), p - fw * tail * 0.5))
	put(g)

# ================================================================ the crew
const PAIR := [1, 0, 2, 3, 1, 0, 2, 3]            # dancer slot -> place in the formation, counted out from Jeff (the mama and the hybrid stand second)
func _form(nm: String, i: int) -> Array:          # -> [x, z, yaw]
	var k := float(PAIR[i]); var s := 1.0 if i < 4 else -1.0
	var x := 0.0; var z := 0.0; var yaw := 0.0
	match nm:
		"v": x = 2.5 + 1.30 * k; z = -1.0 - 1.25 * k; yaw = -0.05
		"line": x = 1.35 + 1.80 * k; z = -2.7 - 0.12 * k * k; yaw = -0.04 * k
		"wings": x = 3.7 + 0.95 * k; z = 0.7 - 1.75 * k; yaw = -0.22
		"arc":
			var a := 2.55 - 0.42 * k
			x = sin(a) * 6.7; z = cos(a) * 6.7; yaw = -0.25
		"ring":
			var a2 := 0.55 + 0.68 * k
			x = sin(a2) * 6.4; z = cos(a2) * 6.4; yaw = atan2(-x, -z)
		_: x = 3.0 + k * 1.2; z = -1.0 - k
	return [x * s, z, yaw * s]

# block (8 beats) -> [formation, move]; the steps follow what Jeff dances in the same block
const CREW := [["v", "groove"], ["v", "disco"], ["line", "vogue"], ["line", "hype"],            # S1
	["v", "groove"], ["v", "vogue"], ["wings", "run"], ["wings", "cheer"],                      # S2
	["wings", "sway"], ["wings", "cheer"], ["arc", "point"], ["arc", "bows"],                    # S3
	["v", "hype"], ["v", "hype"], ["v", "hype"], ["v", "hype"],                                 # S4
	["v", "groove"], ["v", "disco"], ["v", "robot"], ["v", "vogue"], ["v", "groove"], ["v", "run"], ["v", "robot"], ["v", "sway"],
	["v", "groove"], ["v", "disco"], ["v", "vogue"], ["v", "hype"],                             # S7
	["v", "groove"], ["line", "disco"], ["line", "vogue"], ["v", "hype"],                       # S8
	["wings", "hype"], ["arc", "cheer"], ["line", "sway"], ["line", "cheer"]]                     # S9

func crew(beat: float, tm: float) -> void:
	var blk := clampi(int(floor(beat / 8.0)), 0, CREW.size() - 1)
	var cb: Array = CREW[blk]
	var DS = L.DancerScript
	for i in L.dancers.size():
		var dd: Dictionary = L.dancers[i]
		var root: Node3D = dd["root"]
		var kind := str(dd.get("kind", ""))
		var k := float(PAIR[i % 8]); var s := 1.0 if i < 4 else -1.0
		var f := _form(cb[0], i)
		var pos := Vector3(f[0], TOP, f[1]); var yaw: float = f[2]; var tilt := 0.0; var roll := 0.0
		var move: String = cb[1]; var lag := 0.0
		if beat < 6.0:                                            # S1: they come up through the floor on lifts, pair by pair
			var e := Moves.spring((beat - 0.5 - 0.75 * k) * 0.75)
			pos.y -= 3.3 * (1.0 - e)
		if blk == 2: lag = 0.5 * k                                # canon: the vogue frames run outward along the line
		if blk == 9: root.set_meta("bb", -1.0)
		if blk == 9 and s < 0.0 and kind != "mama":               # S3b: the blast throws his left side off their feet
			var b := beat - 72.0 - 2.3 - 0.12 * k
			if b > 0.0:
				var u := clampf(b / 3.2, 0.0, 1.0)
				pos += Vector3(s * (1.9 + 0.5 * k), 0, -1.0 + 0.5 * k) * (1.0 - pow(1.0 - u, 2.0))
				pos.y += maxf(0.0, 4.2 * b * (1.0 - b / 2.6))
				tilt = -(TAU + 1.45) * smoothstep(0.0, 2.7, b); roll = s * 0.8 * sin(b * 2.0) * (1.0 - u)
				pos.y += 0.25 * smoothstep(2.0, 2.7, b)
				root.set_meta("bb", b)
		if blk == 11:                                             # S3d: the bow runs out from Jeff in a ripple
			yaw = atan2(-pos.x, -pos.z - 1.0) * 0.55
			var bb := beat - 88.0 - 3.0 - 0.45 * k
			move = "crownup bow - - - - -"
			if kind in ["mama", "hybrid", "goofy"]: tilt = 0.62 * Moves.spring(bb)
			lag = -100.0                                          # own clock below
			root.set_meta("bb", bb)
		root.position = pos
		root.scale = Vector3.ONE * float(dd["sc"]) * 1.2
		root.rotation = Vector3(tilt, yaw, roll)
		if kind == "mama": L.MamaScript.tick(dd, beat, tm)
		elif kind == "hybrid": L.HybridScript.tick(dd, beat, tm)
		elif kind == "goofy": L.GoofyScript.tick(dd, beat, tm)
		else:
			var p: Array
			if blk == 11: p = Moves.at(move, float(root.get_meta("bb")) + 1.0, false)
			else:
				p = Moves.at(move, beat - lag)
				var w := smoothstep(7.4, 8.0, beat - float(blk) * 8.0)
				if blk == 9 and float(root.get_meta("bb")) > 0.0:
					p = Moves.mix(p, Moves.at("tum tum2 tum tum2 -", float(root.get_meta("bb")), false), smoothstep(0.0, 0.4, float(root.get_meta("bb"))))
				if w > 0.0 and blk + 1 < CREW.size() and blk != 9 and blk != 10: p = Moves.mix(p, Moves.at(CREW[blk + 1][1], beat), w)
			if s < 0.0: p = Moves.mirror(p)                       # the two sides mirror each other
			root.rotation.y += float(p[9])
			Moves.crew_apply(dd, p)
			DS.sync(dd, beat)
			Moves.crew_hips(dd)

# ---- gameplay dressing: the same stage and crew carry on into the duel (a second instance built by pillar.gd)
const DUEL_MOVES := ["groove", "disco", "vogue", "hype", "run", "cheer", "point", "sway"]
func gameplay(beat: float, tm: float, climb_h: float, climbing: bool) -> void:
	_stage_look(beat, false, 1.0)
	clouds.visible = climbing and climb_h > TOP - 120.0
	clouds.position.y = TOP - 44.0 if climbing else TOP - 22.0
	if not climbing: clouds.visible = true
	bow_arc.visible = false
	(clouds.material_override as ShaderMaterial).set_shader_parameter("dim", 0.55 if climbing else 1.0)   # hazards stay readable
	_sky_props_tick(tm, climb_h, climbing)

func duel_crew(beat: float, tm: float, az: float, cheer := false) -> void:
	var blk := int(floor(beat / 8.0))
	var move: String = DUEL_MOVES[posmod(blk, DUEL_MOVES.size())]
	for i in L.dancers.size():
		var dd: Dictionary = L.dancers[i]
		var root: Node3D = dd["root"]
		var kind := str(dd.get("kind", ""))
		var k := float(PAIR[i % 8]); var s := 1.0 if i < 4 else -1.0
		var a := az + PI + s * (0.30 + 0.27 * k)
		if cheer: move = "cheer"
		var pos := Vector3(sin(a) * 6.9, TOP, cos(a) * 6.9)
		root.position = pos
		root.scale = Vector3.ONE * float(dd["sc"]) * 1.2
		root.rotation = Vector3(0, az, 0)                          # facing the player
		if kind == "mama": L.MamaScript.tick(dd, beat, tm)
		elif kind == "hybrid": L.HybridScript.tick(dd, beat, tm)
		elif kind == "goofy": L.GoofyScript.tick(dd, beat, tm)
		else:
			var p := Moves.at(move, beat)
			var w := smoothstep(7.4, 8.0, beat - float(blk) * 8.0)
			if w > 0.0: p = Moves.mix(p, Moves.at(DUEL_MOVES[posmod(blk + 1, DUEL_MOVES.size())], beat), w)
			if s < 0.0: p = Moves.mirror(p)
			root.rotation.y += float(p[9])
			Moves.crew_apply(dd, p)
			L.DancerScript.sync(dd, beat)
			Moves.crew_hips(dd)

# the finisher: the suit comes back for that slap, uppercuts him, lands and takes the applause
func finisher(ft: float, az: float, tm: float) -> void:
	if L.suit == null or not is_instance_valid(L.suit): return
	parts(9)
	var tc := Vector3(sin(az), 0, cos(az))                        # toward the camera
	var rt := Vector3(cos(az), 0, -sin(az))                       # screen right
	var hit := Vector3(0, TOP + 0.7, 0) + tc * 1.9 + rt * 0.35
	var land := Vector3(0, TOP, 0) + tc * 2.3 - rt * 2.1
	if L.jeff and ft > 0.42: L.jeff.position.z = -1.7 * (1.0 - exp(-(ft - 0.42) * 7.0))      # it moves him
	if ft < 0.42:
		var u := pow(ft / 0.42, 1.5)
		var p0 := tc * 5.2 + rt * 1.8 + Vector3(0, TOP - 3.0, 0)
		suit(p0.lerp(hit, u), az + PI, Moves.at("flyfist - -", u, false), 1.1, {}, Vector3.ZERO)
		L._flames_set(true, Vector3(0, -1, 0), 1.8, 1.2, 0.2)
		face("angry", tm)
	elif ft < 1.7:
		var u := (ft - 0.42) / 1.28
		var p := hit.lerp(land, smoothstep(0.0, 1.0, u)) + Vector3(0, 1.9 * sin(PI * u), 0)
		suit(p, lerp_angle(az + PI, az, smoothstep(0.2, 0.8, u)), Moves.at("flyfist - fly -", u * 3.0, false), 1.1)
		if ft < 0.9: L._flames_set(true, Vector3(0, -1, 0), 1.2, 1.0, 0.2)
		else: L._flames_off()
		face("smug", tm)
	else:
		var b := (ft - 1.7) / BT
		suit(land, az + 0.15, Moves.at("crouch flex flexs ~flexs boxc ~boxc flex ptfwd", b, false), 1.1)
		face("wink" if ft > 2.9 else "smug", tm)
		L._flames_off()

# things to pass on the way up: quarter-height rings, party balloons, the show's blimp, a mirror ball
var sky_props: Node3D = null
var _blimp: Node3D
var _mirror: Node3D
var _fw := -1
func _batch(parent: Node3D, mesh: Mesh, xf: Array, col: Array) -> void:     # one draw call for a swarm of like pieces
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.mesh = mesh
	mm.instance_count = xf.size()
	for i in xf.size():
		mm.set_instance_transform(i, xf[i]); mm.set_instance_color(i, col[i])
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; parent.add_child(mi)

func _build_sky_props() -> void:
	sky_props = Node3D.new(); L.world.add_child(sky_props)
	var cols := [Color("ff4fa3"), Color("ffd23e"), Color("39d5ff"), Color("8cff6a"), Color("b86bff")]
	for i in 3:
		var y := 61.0 + 59.0 * float(i)
		L._tor(sky_props, 6.4, 6.9, Vector3(0, y, 0), cols[i])
		for q in 4:
			var a := PI * 0.5 * float(q) + 0.4
			var lb := Label3D.new(); lb.text = "%d M" % (60 * (i + 1)); lb.font_size = 160; lb.pixel_size = 0.012
			lb.billboard = BaseMaterial3D.BILLBOARD_ENABLED; lb.modulate = cols[i]; lb.outline_size = 36
			lb.position = Vector3(sin(a) * 7.6, y + 0.4, cos(a) * 7.6); sky_props.add_child(lb)
	var bx: Array = []; var bc: Array = []
	for i in 18:
		var a := float(i) * 2.4
		var bp := Vector3(sin(a) * (11.0 + float(i % 4) * 3.0), 48.0 + float(i) * 4.3, cos(a) * (11.0 + float(i % 4) * 3.0))
		var col: Color = cols[i % cols.size()]
		for q in 3:
			var o := Vector3(0.9 * float(q - 1), 0.5 * float(q % 2), 0.3 * float(q % 2))
			bx.append(Transform3D(Basis.from_scale(Vector3(1.0, 1.25, 1.0)), bp + o)); bc.append(cols[(i + q) % cols.size()])
		L._box(sky_props, Vector3(0.04, 2.2, 0.04), bp + Vector3(0, -1.7, 0), col, Vector3.ZERO, "neon")
	var sm := SphereMesh.new(); sm.radius = 0.62; sm.height = 1.24; sm.radial_segments = 10; sm.rings = 5
	_batch(sky_props, sm, bx, bc)
	_blimp = Node3D.new(); sky_props.add_child(_blimp); _blimp.position.y = 152.0
	var hull := Node3D.new(); _blimp.add_child(hull); hull.position = Vector3(22.0, 0, 0)
	L._sph(hull, 3.0, Vector3.ZERO, Color("ff5fa8"), "sky", 18, Vector3(1.0, 1.0, 2.5))
	for q in 3:
		var fa := TAU * float(q) / 3.0
		L._box(hull, Vector3(0.18, 2.4, 2.0), Vector3(sin(fa) * 2.2, cos(fa) * 2.2, -6.2), Color("ffd23e"), Vector3(0, 0, -rad_to_deg(fa)), "sky")
	L._box(hull, Vector3(1.4, 0.8, 2.6), Vector3(0, -3.2, 0.5), Color("39d5ff"), Vector3.ZERO, "sky")
	for sx in [-1.0, 1.0]:
		var lb := Label3D.new(); lb.text = "THE JEFF AND\nPATRICK SHOW"; lb.font_size = 150; lb.pixel_size = 0.0085
		lb.outline_size = 40; lb.position = Vector3(float(sx) * 3.2, 0, 0); lb.rotation.y = float(sx) * PI * 0.5; hull.add_child(lb)
	_mirror = Node3D.new(); sky_props.add_child(_mirror); _mirror.position = Vector3(-13.0, 202.0, -9.0)
	L._sph(_mirror, 3.0, Vector3.ZERO, Color("6a6f9a"), "sky", 20)
	var tx: Array = []; var tc: Array = []
	for i in 90:                                                   # mirror tiles on a golden-angle spiral
		var y := 1.0 - 2.0 * (float(i) + 0.5) / 90.0
		var a := float(i) * 2.39996
		var n := Vector3(cos(a) * sqrt(1.0 - y * y), y, sin(a) * sqrt(1.0 - y * y))
		var c: Color = Color("ffffff") if i % 7 == 0 else (cols[i % cols.size()].lightened(0.45) if i % 3 == 0 else Color("b9c2ee"))
		tx.append(Transform3D(Basis.looking_at(n, Vector3.UP if absf(n.y) < 0.95 else Vector3.RIGHT), n * 3.02)); tc.append(c)
	var tm := BoxMesh.new(); tm.size = Vector3(0.55, 0.55, 0.08)
	_batch(_mirror, tm, tx, tc)

func _sky_props_tick(tm: float, climb_h: float, climbing: bool) -> void:
	if sky_props == null: _build_sky_props()
	sky_props.visible = climbing
	if not climbing: return
	_blimp.rotation.y = 0.13 * tm + 1.2
	_mirror.rotation.y = 0.5 * tm
	# fireworks over the stage for the last stretch
	var k := int(floor(tm / 0.9))
	if climb_h > 170.0 and k != _fw:
		_fw = k
		var a := float(k) * 2.4
		L._spark_at(Vector3(sin(a) * 14.0, TOP + 6.0 + 5.0 * float(k % 3), cos(a) * 14.0), Color.from_hsv(fmod(float(k) * 0.27, 1.0), 0.8, 1.0), 26)

# first person: you are in the suit. Its forearms and fists sit in view; each shot throws the next fist
var _fp: Array = []
var _fp_side := 0
var _fp_last := 0.0
var _fp_punch := [0.0, 0.0]
func fp_hands(on: bool, fire: float, dt: float, t: float, climb_v: float, guard: bool) -> void:
	if _fp.is_empty():
		for sd in ["L", "R"]:
			var src: Node3D = L.suit_parts.get("forearm_" + sd)
			if src == null: return
			var n: Node3D = src.duplicate()
			L.cam.add_child(n)
			for mi in n.find_children("*", "MeshInstance3D", true, false):
				(mi as MeshInstance3D).layers = 1; (mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_fp.append(n)
	if fire > _fp_last + 0.05:
		_fp_side = 1 - _fp_side; _fp_punch[_fp_side] = 1.0
	_fp_last = fire
	for i in 2:
		var n: Node3D = _fp[i]
		n.visible = on
		_fp_punch[i] = maxf(0.0, _fp_punch[i] - dt * 5.0)
		var x := -1.0 if i == 0 else 1.0
		var jab: float = sin(PI * _fp_punch[i])
		# climbing: hand over hand on the lift rails
		var bob := sin(t * 7.0 + (PI if i == 1 else 0.0)) * 0.06 * clampf(absf(climb_v) * 0.25, 0.0, 1.0)
		var p := Vector3(x * (0.92 - 0.42 * jab), -0.78 + bob + 0.34 * jab, -1.05 - 0.75 * jab)
		var rx := 1.95 + 0.2 * jab
		if guard: p = Vector3(x * 0.34, -0.50, -1.0); rx = 2.75
		n.transform = Transform3D(Basis.from_euler(Vector3(rx, x * (0.32 - 0.25 * jab), 0)), p)

# ================================================================ scenes
# Act 1 close coverage once the pillar has arrived (pillar.gd still plays the rise, the lights and Jeff's clips)
func _jbone(nm: String) -> Vector3:
	var sk: Skeleton3D = L.jskel
	var i := sk.find_bone(nm) if sk else -1
	return sk.global_transform * sk.get_bone_global_pose(i).origin if i >= 0 else Vector3(0, TOP + 2.2, 0)

func act1(tm: float) -> void:
	if tm < 10.3 or L.jeff == null: return
	L._fog_v = 0.0
	var h := _jbone("head")
	var up := 0.0
	if tm < L.mk_getup:                                                   # flat out: is he dead?
		var u: float = (tm - 10.3) / (L.mk_getup - 10.3)
		cam(h + Vector3(1.5 - 0.3 * u, 0.55, 2.0 - 0.45 * u), h + Vector3(0, 0.05, 0), 40.0, 0.06)
	elif tm < 13.2:                                                       # no: up he gets
		var u: float = smoothstep(L.mk_getup, 13.2, tm)
		cam(Vector3(-3.4 + 0.9 * u, TOP + 0.7 + 0.5 * u, 4.6 - 0.4 * u), Vector3(0, lerpf(h.y, TOP + 1.8, 0.5), 0.3), 44.0)
	elif tm < 14.6:
		var u: float = (tm - 13.2) / 1.4
		cam(Vector3(0.9 - 0.2 * u, TOP + 1.5, 6.4 - 0.7 * u), Vector3(0, TOP + 1.8, 0), 40.0)
	elif tm < 17.4:                                                       # "I'm not dead, mother fucker" straight down the lens
		var u: float = (tm - 14.6) / 2.8
		cam(h + Vector3(0.45 - 0.25 * u, -0.12, 1.75 - 0.25 * u), h + Vector3(0, -0.06, 0), 38.0, -0.04)
		flash(tm, 14.6, 0.35, 0.16)
	elif tm < 20.5:                                                       # "I'm gayest of all": from the floor, he towers
		var u: float = (tm - 17.4) / 3.1
		cam(Vector3(2.0 - 1.2 * u, TOP + 0.35, 4.6 - 0.8 * u), Vector3(0, TOP + 1.95, 0), 48.0, 0.05 * (1.0 - u))
		flash(tm, 17.4, 0.3, 0.14)
	else:                                                                 # crane up and away into the drop
		var u: float = smoothstep(20.5, L.mk_drop, tm)
		cam(Vector3(0.8, TOP + 0.35, 3.8).lerp(Vector3(0.5, TOP + 6.5, 14.0), u), Vector3(0, TOP + 1.9 - 0.6 * u, 0), 48.0 + 8.0 * u)

func scene(tm: float) -> bool:
	if L.suit == null or not is_instance_valid(L.suit): return false
	if tm < _last_tm - 0.05 or tm > _last_tm + 1.5: _fired.clear()
	_last_tm = tm
	props_off()
	if tm < L.mk_s5 - PRE * BT or tm >= L.mk_s6 + 4.0 * BT: hero_sit()
	var done := true
	if tm < L.mk_s1: done = false
	elif tm < L.mk_s2: s1(tm, (tm - L.mk_s1) / BT)
	elif tm < L.mk_s3:
		_stage_look((tm - L.mk_s1) / BT); done = false
	elif tm < L.mk_s4: s3(tm, (tm - L.mk_s3) / BT)
	elif tm < L.mk_s5 - PRE * BT: s4(tm, (tm - L.mk_s4) / BT)
	elif tm < L.mk_s6: s5(tm, (tm - L.mk_s5) / BT)
	elif tm < L.mk_s7: s6(tm, (tm - L.mk_s6) / BT)
	elif tm < L.mk_s8: s7(tm, (tm - L.mk_s7) / BT)
	elif tm < L.mk_s9: s8(tm, (tm - L.mk_s8) / BT)
	elif tm < L.mk_end: s9(tm, (tm - L.mk_s9) / BT)
	else: done = false
	return done

func _on_stage(sc: float, robot: bool) -> void:
	L._void(false)
	L.suit.visible = false
	L._park_seat()
	L._set_jscale(sc)
	if robot: L._armor_stage(4)
	else: L._robot_set(false)
	L.jeff.position = Vector3(0, TOP, 0); L.jeff.rotation = Vector3.ZERO
	L._aim_stage_spot(Vector3(0, 0, 1))

func cam(p: Vector3, t: Vector3, fov: float, roll := 0.0) -> void: L._set_cam(p, t, fov, roll)

# ---- S1: the crew rises round Jeff and the show starts
func s1(tm: float, b: float) -> void:
	_on_stage(L.JSCALE_SMALL, false)
	if L.seat_lift: L.seat_lift.visible = false
	_stage_look(b)
	var te := b * BT
	L._petal_v = 0.35
	flash(tm, L.mk_s1 + 8.0 * BT, 0.3); flash(tm, L.mk_s1 + 16.0 * BT, 0.3); flash(tm, L.mk_s1 + 23.0 * BT, 0.3)
	for i in 4:
		if once("lift%d" % i, tm, L.mk_s1 + (0.9 + 0.75 * float(i)) * BT):
			L._sfx("clank", 0.45); L._jring(tm, 2.0 + float(i), 6.0 + float(i), 0.5, [L.C_PINK, L.C_CYAN, L.C_YEL, L.C_PINK][i])
	if b < 8.0:                                                   # crane down onto the stage while the crew comes up
		var u := smoothstep(0.0, 1.0, b / 7.0)
		L._jdance("pillar_dance_groove", te)
		L._jface(Vector3(0.5, TOP + 3.4, 13.0), 1.0, true)
		cam(Vector3(lerpf(-4.5, 0.3, u), TOP + lerpf(6.4, 1.9, u), lerpf(11.5, 8.6, u)), Vector3(0, TOP + lerpf(1.0, 1.9, u), -1.0), lerpf(58.0, 52.0, u))
	elif b < 16.0:                                                # tracking shot along the front of the V
		var u2 := (b - 8.0) / 8.0
		L._jdance("pillar_dance_disco", te)
		L._jface(Vector3(0.0, TOP + 3.0, 13.0), 1.0, true)
		cam(Vector3(lerpf(4.6, -4.2, smoothstep(0.0, 1.0, u2)), TOP + 1.35, 7.2), Vector3(lerpf(0.5, -0.4, u2), TOP + 1.75, -0.8), 52.0)
	elif b < 23.0:                                                # close-up: he points at you
		var u3 := (b - 16.0) / 7.0
		L._jdance("pillar_point", te, 0.25)
		L._jface(Vector3(1.0, TOP + 2.7, 5.0), 1.0, true)
		cam(Vector3(1.1 - 0.35 * u3, TOP + 3.10, 3.9 - 0.35 * u3), Vector3(0, TOP + 2.66, 0), 38.0)
	else:                                                         # from the lip, low: the whole line hits it together
		var u4 := (b - 23.0) / 9.0
		L._jdance("pillar_dance_vogue" if b < 24.0 else "pillar_dance_hype", te, 0.2)
		L._jface(Vector3(-0.6, TOP + 2.4, 11.0), 1.0, true)
		cam(Vector3(-2.2 + 1.8 * u4, TOP + 0.6, 7.9 - 1.0 * u4), Vector3(0, TOP + 1.9, -0.8), 56.0 + 3.0 * pop(fposmod(b, 2.0) * BT))

# ---- S3: four brags, four gags
func s3(tm: float, b: float) -> void:
	_on_stage(L.JSCALE, true)
	var tb: float = (tm - L.mk_s1) / BT
	var ts := tb * BT
	flash(tm, L.mk_s3 + 8.0 * BT, 0.35); flash(tm, L.mk_s3 + 16.0 * BT, 0.35); flash(tm, L.mk_s3 + 24.0 * BT, 0.35)
	if b < 8.0:
		# "I am ten feet TALL TALL TALL!": he shoots up on every "tall"
		_stage_look(tb)
		var gr := 0.0
		for q in [2.06, 2.82, 3.72]:
			gr += Moves.spring(b - float(q) + 0.12)
			if once("tall%s" % q, tm, L.mk_s3 + float(q) * BT):
				L._sfx("thud", 0.9); L._sfx("clank", 0.7); shake(0.3); L._jring(tm, 2.0, 8.6, 0.6, L.C_YEL)
		var sc: float = L.JSCALE * (1.0 + 0.17 * gr)
		L._set_jscale(sc)
		L._jdance("pillar_dance_vogue", ts)
		L._jface(Vector3(1.5, TOP + 2.0, 12.0), 1.0, true)
		var h := 1.76 * sc
		L._petal_v = 0.3
		cam(Vector3(2.4 - 0.25 * b, TOP + 0.55, 9.2 + 0.4 * gr), Vector3(0, TOP + h * 0.56 + 0.25 * gr, 0), 60.0, 0.015 * gr)
	elif b < 16.0:
		# "Eat my robot anus!": tail-pipe check, and the crew behind him finds out
		var c := b - 8.0
		_stage_look(tb)
		L._jplay("pillar_shit", 0.2, 0.9)
		L._jface(Vector3(12.0, TOP + 2.0, 3.5), 1.0, true)
		var t0: float = L.mk_s3 + 10.3 * BT
		var pw := smoothstep(0.0, 0.10, tm - t0) * (1.0 - smoothstep(0.95, 1.35, tm - t0))
		if once("blast", tm, t0):
			L._sfx("boost", 1.0); L._sfx("whoosh", 0.9); L._sfx("thud", 0.9); shake(0.6)
			L._popup(Vector3(-3.4, TOP + 3.0, 0.5), "PFFFRRRT!", L.C_GRN)
			L._jring(tm, 1.5, 9.0, 0.6, L.C_GRN)
		flash(tm, t0, 0.35, 0.2)
		if pw > 0.01:
			var fw: Vector3 = L.jeff.global_basis.z.normalized()
			var st := Vector3(0, TOP + 1.75, 0) - fw * 1.0
			var dir := (-fw + Vector3(0, 0.12, 0)).normalized()
			var ln := 10.0 * pw
			gas.visible = true; gas_mat.set_shader_parameter("power", pw)
			gas.transform = Transform3D(Basis(Quaternion(Vector3.UP, -dir)) * Basis.from_scale(Vector3(1.5, ln, 1.5)), st + dir * ln * 0.5)
		var u := smoothstep(0.0, 1.0, c / 8.0)
		cam(Vector3(lerpf(0.6, -1.6, u), TOP + 1.7, lerpf(6.4, 7.4, u)) + jit(0.10 * pw), Vector3(lerpf(-0.6, -2.2, u), TOP + 1.95, -0.6), 58.0, 0.03 * pw)
	elif b < 24.0:
		# "Try to climb, I'll shit you right down!": he drops one down the shaft at the hero's chair
		var c := b - 16.0
		if c < 2.9:
			_stage_look(tb, true, 0.0)
			L._jdance("pillar_point", ts)
			L.jeff.position = Vector3(0, TOP, 5.6)
			L._jface(Vector3(0.0, TOP - 20.0, 30.0), 1.0, true)
			var u := smoothstep(0.0, 1.0, c / 2.9)
			cam(Vector3(3.4, TOP + 7.0 - 0.6 * u, 1.4 + 1.0 * u), Vector3(-0.6, TOP - 2.0 - 2.0 * u, 11.0), 60.0)
			L._speed_v = 0.2
		elif c < 5.0:
			var u := (c - 2.9) / 2.1
			var y := lerpf(TOP - 6.0, 70.0, pow(u, 1.35))
			turd.visible = true
			clouds.visible = true
			turd.position = Vector3(-0.6 * u, y, 13.2); turd.rotation = Vector3(2.6 * u, 5.0 * u, 0.5); turd.scale = Vector3.ONE * 1.25
			L._speed_v = 0.7
			cam(Vector3(2.2, y + 2.9, 16.6), Vector3(-0.6 * u - 0.2, y - 0.1, 13.0), 58.0, 0.25 * u)
			if once("fall", tm, L.mk_s3 + 18.9 * BT): L._sfx("whoosh", 1.0)
		else:
			var t0: float = L.mk_s3 + 21.7 * BT
			var a := tm - t0
			var hit := Vector3(-3.3, 0.0, 11.4)
			L.seat_hero.visible = true
			if a < 0.0:
				turd.visible = true; turd.position = hit + Vector3(0, -a * 60.0, 0); turd.scale = Vector3.ONE * 1.25; turd.rotation = Vector3(0, 3.0, 0)
			else:
				splat.visible = true; splat.position = hit
				var e := Moves.spring(a * 3.0)
				splat.scale = Vector3(e, 1.0 + 2.5 * pop(a, 9.0), e) * 0.95
				turd.visible = true; turd.position = hit + Vector3(0, 0.15, 0); turd.rotation = Vector3(0, 2.75, 0)      # it survives, a bit flatter
				var q := 0.72 + 0.5 * exp(-a * 5.0) * sin(a * 18.0)
				turd.scale = Vector3(1.5 - 0.35 * q, q, 1.5 - 0.35 * q) * 1.1
			if once("splat", tm, t0):
				L._sfx("thud", 1.0); L._sfx("splat", 1.0); shake(0.7)
				L._popup(hit + Vector3(0, 2.0, 0), "SPLAT!", Color("c98a3a"))
				for i in 3: L._spark_at(hit + Vector3(0, 0.6, 0), Color("6b3f16"), 16)
			L.seat_lift.position += Vector3(0, 0.55 * pop(a, 5.0) * absf(sin(a * 16.0)), 0)
			cam(Vector3(0.7 - 0.12 * (c - 5.0), 1.75, 9.3) + jit(0.16 * pop(a, 6.0)), Vector3(-1.25, 1.15, 12.6), 66.0, 0.04 * pop(a, 5.0) * sin(a * 40.0))
	else:
		# "I could shit a rainbow, bow down!"
		var c := b - 24.0
		_stage_look(tb)
		bow_arc.visible = true
		bow_mat.set_shader_parameter("prog", smoothstep(1.6, 3.6, c) * 1.02); bow_mat.set_shader_parameter("beat", tb)
		if once("rain", tm, L.mk_s3 + 25.9 * BT): L._sfx("power", 0.9); L._sfx("spark", 0.7)
		if once("bow", tm, L.mk_s3 + 27.2 * BT): L._sfx("thud", 0.7); shake(0.2)
		L._jdance("pillar_clap_sing" if c < 3.0 else "pillar_dance_hype", ts)
		L._jface(Vector3(0.0, TOP + 3.0, 12.0), 1.0, true)
		L._petal_v = 0.6
		var u := smoothstep(0.0, 1.0, c / 8.0)
		cam(Vector3(1.2 - 1.2 * u, TOP + 1.3 + 1.2 * u, 11.4 + 2.6 * u), Vector3(0, TOP + 3.5 + 0.6 * u, -1.0), 62.0)

# ---- S4: the chair calls the suit; its parts fall out of the sky and dive into the arena
func s4(tm: float, b: float) -> void:
	_on_stage(L.JSCALE_SMALL, false)
	flash(tm, L.mk_s4 + 8.0 * BT, 0.4); flash(tm, L.mk_s4 + 16.0 * BT, 0.4, 0.12); flash(tm, L.mk_s4 + 20.0 * BT, 0.4)
	if b < 8.0:
		# red alert at the chair, one punch-in per GO
		L.seat_hero.visible = true
		if b < 4.0: hero_glance(0.75 * sin(PI * b * 0.75), 0.05)                       # what's that noise?
		else: hero_glance(0.1 * sin(tm * 9.0), -0.45 * Moves.spring(b - 4.2))          # oh. UP there
		var al := 0.5 + 0.5 * cos(TAU * b * 0.5)
		for q in 4:
			if once("alarm%d" % q, tm, L.mk_s4 + float(q) * 2.0 * BT): L._sfx("alarm" if q < 2 else "charge", 0.7)
		if once("call", tm, L.mk_s4 + 0.2 * BT): L._popup(Vector3(1.5, 3.3, 12.5), "SUIT CALL!", L.C_YEL)
		L.fill.light_energy = 0.9 + 1.0 * al
		L._rocket_v = 0.0
		L.alert_v = 0.17 * al
		var pin := 0.0
		for g in [0.2, 0.8, 1.4]: pin += smoothstep(float(g), float(g) + 0.16, b)
		if b < 4.0: cam(Vector3(1.1 - 0.1 * pin, 1.55, 9.35), Vector3(0.0, 1.45, 13.0), 58.0 - 3.5 * pin, 0.012 * pin)
		else:
			var u := (b - 4.0) / 4.0
			L.seat_lift.position.y += 0.05 * absf(sin(tm * 30.0)) * u
			cam(Vector3(-1.2 + 0.3 * u, 2.05, 10.3 + 0.3 * u) + jit(0.02 * u), Vector3(0.0, 1.62, 13.2), 42.0)
	elif b < 16.0:
		# outside, looking up the tower: meteors come down along it
		var c := b - 8.0
		if L.seat_lift: L.seat_lift.visible = false
		for q in 2:
			if once("met%d" % q, tm, L.mk_s4 + (8.2 + 3.0 * float(q)) * BT): L._sfx("whoosh", 0.8); L._sfx("boost", 0.5)
		var u := c / 8.0
		var y := lerpf(236.0, 96.0, pow(u, 1.1))
		swarm(Vector3(9.0 - 4.0 * u, y, 15.0 + 3.0 * u), Vector3(-0.10, -1.0, 0.05).normalized(), 7.5, 4.2 - 1.8 * u, tm, 15.0, 3.0)
		cam(Vector3(15.0 - 3.0 * u, 84.0, 34.0) + jit(0.06 * u), Vector3(3.0, lerpf(150.0, 116.0, smoothstep(0.0, 1.0, u)), 6.0), 60.0, 0.03 * sin(tm))
	elif b < 20.0:
		# the GO! GO! GO! card: Jeff in front, whole and centred; the mama yells along behind him, never in front of him (user)
		var tg := (b - 16.0) * BT
		_stage_look((tm - L.mk_s1) / BT)
		L._jdance("pillar_dance_hype", tm - L.mk_s1)
		if L._mama_ready():
			var mr: Node3D = L.dancers[L.TRASHY_IDX]["root"]
			mr.position = Vector3(-2.35, TOP, -1.5); mr.rotation = Vector3(0, 0.25, 0)
			for i in L.dancers.size():                              # the rest of the crew stays clear of the two of them
				if i != L.TRASHY_IDX: (L.dancers[i]["root"] as Node3D).position += Vector3(0.6 if i < 4 else -2.2, 0, -1.6)
		var pin := 0.0
		for gt in [0.06, 0.31, 0.58]: pin += smoothstep(float(gt), float(gt) + 0.07, tg)
		var jh: float = 1.74 * L.JSCALE_SMALL
		cam(Vector3(-0.35, TOP + jh * 0.62, 6.3 - 0.22 * pin), Vector3(-0.35, TOP + jh * 0.58, 0.0), 41.0, 0.015 * (pin - 1.5))
		L._petal_v = 0.5
	else:
		# ride with them: round the pillar, down, and into the floor
		var c := b - 20.0
		var u := clampf(c / (11.8 - PRE), 0.0, 1.0)
		var sp := _dive(u); var fw := (_dive(minf(u + 0.01, 1.0)) - _dive(maxf(u - 0.01, 0.0))).normalized()
		if L.seat_lift: L.seat_lift.visible = false
		swarm(sp, fw, 2.3 - 1.0 * u, 1.7, tm, 5.0, 1.0)
		L._speed_v = 0.35
		if once("dive", tm, L.mk_s4 + 20.0 * BT): L._sfx("whoosh", 1.0); L._sfx("boost", 0.8)
		var ad := -0.75 + 1.5 * u
		var rad := Vector3(sin(ad), 0, cos(ad)); var tang := Vector3(cos(ad), 0, -sin(ad))
		var cf := (tang * 0.72 - rad * 0.58).normalized()
		cam(sp - cf * 7.2 + rad * 2.2 + Vector3(0, 3.4, 0), sp + cf * 3.0 - rad * 1.0 + Vector3(0, -2.0, 0), 66.0, 0.10 * sin(u * 4.0))
		L._flash_v = maxf(L._flash_v, smoothstep(0.94, 1.0, u))

static func _dive(u: float) -> Vector3:
	var a := -0.75 + 1.5 * u
	return Vector3(sin(a) * 15.0, lerpf(118.0, 1.5, pow(u, 1.15)), cos(a) * 15.0)

func _in_bay(tm: float, scan := 1.0) -> void:
	L._void(true)
	bay.visible = true
	var tb: float = (tm - L.mk_s1) / BT
	for mt in bay_mats: (mt as ShaderMaterial).set_shader_parameter("beat", tb)
	for i in 3:
		var r: Node3D = bay.get_node("Scan%d" % i)
		r.visible = scan > 0.0
		r.position.y = 0.12 + (0.50 + 0.48 * sin(PI * tb * 0.25 + float(i) * 1.1)) * scan        # below the face
	bay_roof.visible = true
	_roof(-1.0, Vector3(0, 9.6, 0), 1.0)

func _roof(age: float, at: Vector3, sc: float) -> void:           # twelve plates; age >= 0: blown outward and up
	for i in 12:
		var a := TAU * float(i) / 12.0
		var out := Vector3(sin(a), 0, cos(a))
		var b := Basis(Vector3.UP, a)
		var p := Vector3.ZERO
		if age >= 0.0:
			var h := fposmod(float(i) * 0.618, 1.0)
			p = out * (5.0 + 7.0 * h) * age + Vector3(0, (9.0 + 9.0 * h) * age - 13.0 * age * age, 0)
			b = Basis(out.cross(Vector3.UP).normalized(), -(2.0 + 5.0 * h) * age) * b
		bay_roof.multimesh.set_instance_transform(i, Transform3D(b.scaled(Vector3.ONE * sc), at + p * sc))

func _clank(tm: float, st: int, pos: Vector3, txt := "CLANK!") -> void:
	L._sfx("clank", 1.0); shake(0.28)
	L._spark_at(pos, [L.C_CYAN, L.C_ORG, L.C_YEL, L.C_PINK][st % 4], 18)
	L._popup(pos + Vector3(0.95 if st % 2 == 0 else -0.95, 0.35, 0.4), txt, L.C_YEL)
	L._suit_ring(tm, [L.C_CYAN, L.C_ORG, L.C_YEL, L.C_PINK][st % 4])

# state of the assembly at a beat counted from S5: [last stage shown, {stage: age}], with the clank of every landing
func _build_state(tm: float, b5: float) -> Array:
	var up := -1; var ages := {}
	for st in LAND_B.size():
		var t0: float = L.mk_s5 + float(LAND_B[st]) * BT - 0.41
		if tm < t0: continue
		up = st; ages[st] = tm - t0
		if once("land%d" % st, tm, t0 + 0.38):
			_clank(tm, st, Vector3(0, [1.7, 0.15, 0.4, 0.8, 0.8, 1.2, 1.35, 0.9][st], 0.35), "SUIT UP!" if st == 7 else "CLANK!")
		flash(tm, t0 + 0.38, 0.32)
	return [up, ages]

func _kick(b5: float) -> float:                                   # camera kick of the latest landing
	var v := 0.0
	for q in LAND_B:
		if b5 >= float(q): v = pop((b5 - float(q)) * BT, 8.0)
	return v

# ---- S5: the hangar. The hero dances; every part locks onto the limb it belongs to and moves with it from then on
const S5A := "look - rest rest crownup - hands shrug - rest - knee ~knee stomp boxb - step ~step clap ~clap shrug - hips ptup ~ptup boxb - - flex flexs ~flexs boxc ~boxc flex ptfwd"
func s5(tm: float, b: float) -> void:
	_in_bay(tm, 0.06)
	gl(0.22)
	var bs := _build_state(tm, b)
	parts(bs[0])
	var ks := Moves.at(S5A, b + PRE, false)
	var kick := _kick(b)
	var up := HERO_UP * Moves.spring((b - float(LAND_B[1])) * 0.9)                  # the boots lift him by their soles
	suit(Vector3(0, up, 0), 0.0, ks, 1.0, bs[1], Vector3.ZERO, 0.0)
	hero_stand(ks, up, tm, smoothstep(24.6, 25.0, b), b >= float(LAND_B[0]) - 0.02)
	face("wide" if b < 2.0 else ("ready" if b < 12.0 else ("happy" if b < 24.0 else "smug")), tm, smoothstep(-0.9, -0.2, b))      # the eyes light up as it locks
	spot(Vector3(2.4, 5.4, 4.6), Vector3(0, 1.1, 0))
	var sh := jit(0.08 * kick)
	var fk := 5.0 * kick
	if b < 2.0:                                                                      # the helmet, then his first words out of it
		var u := (b + PRE) / (2.0 + PRE)
		cam(Vector3(0.7 - 0.5 * u, 1.50, 2.5 - 0.25 * u) + sh, Vector3(0, 1.55, 0), 44.0 + fk)
	elif b < 6.0:                                                                    # the boots
		var u := (b - 2.0) / 4.0
		cam(Vector3(0.9 - 0.5 * u, 0.95, 3.7 - 0.4 * u) + sh, Vector3(0, 0.88, 0), 46.0 + fk)
	elif b < 12.0:                                                                   # low: shins, and he tries them out
		var u := (b - 6.0) / 6.0
		cam(Vector3(-1.9 + 0.9 * u, 0.70, 3.3) + sh, Vector3(0, 0.75 + 0.2 * u, 0), 48.0 + fk)
	elif b < 15.0:                                                                   # the groin guard locks on the belt
		var u := (b - 12.0) / 3.0
		cam(Vector3(1.0 - 0.4 * u, 0.95, 2.6 - 0.2 * u) + sh, Vector3(0, 1.0, 0), 46.0 + fk)
	elif b < 18.0:                                                                   # steps back and shows it
		var u := (b - 12.0) / 6.0
		cam(Vector3(1.7 - 0.7 * u, 1.2, 3.3) + sh, Vector3(0, 1.0, 0), 46.0 + fk)
	elif b < 24.0:                                                                   # the chest closes round him
		var u := (b - 18.0) / 6.0
		cam(Vector3(-0.9 + 0.6 * u, 1.45, 2.9 - 0.2 * u) + sh, Vector3(0, 1.28, 0), 44.0 + fk)
	else:                                                                            # arms on: he shows them off
		var u := (b - 24.0) / 8.0
		var a := lerpf(0.7, -0.35, smoothstep(0.0, 1.0, u))
		cam(Vector3(sin(a) * 3.7, 1.0 + 0.2 * u, cos(a) * 3.7) + sh, Vector3(0, 1.08, 0), 46.0 + fk)
	flash(tm, L.mk_s5 + 12.0 * BT, 0.15); flash(tm, L.mk_s5 + 18.0 * BT, 0.15)

static func step_f(e: float, x: float) -> float: return 1.0 if x >= e else 0.0

# ---- S6: fists, legs, he stands up to full height, a spin, and the chorus in front of the sunburst
const S6A := "hands - fist ~fist rest hips flexs ~flexs land crouch charge stomp hips salute crouch *flex"
const S6B := "stepup clap ~stepup ~clap roof ~roof crouch jump flex flexs ~flexs flex ptfwd ~ptfwd boxc *flex"
func s6(tm: float, b: float) -> void:
	if b < 16.0:
		_in_bay(tm, 0.06 * (1.0 - smoothstep(4.0, 7.0, b)))
		gl(0.30)
		var bs := _build_state(tm, b + 32.0)
		parts(bs[0])
		var ks := Moves.at(S6A, b, false)
		var own := 0.0
		for q in [8.0, 9.0, 10.0, 11.0]:                              # "watch it grow": four ratchets from his size up to full height
			own += 0.25 * Moves.spring(b - float(q) + 0.2)
			if once("grow%s" % q, tm, L.mk_s6 + float(q) * BT): L._sfx("clank", 0.8); L._suit_ring(tm, L.C_CYAN)
		var sp := 0.0
		if b >= 12.0: sp = TAU * 3.0 * smoothstep(12.6, 16.0, b)
		var up := HERO_UP * maxf(0.0, 1.0 - own)
		suit(Vector3(0, up, 0), sp, ks, 1.0, bs[1], Vector3.ZERO, own if b < 12.0 else 1.0)
		if b + 32.0 < float(LAND_B[7]) - 0.02: hero_stand(ks, up, tm, 1.0, true)
		else: hero_sit()
		face("happy" if b < 4.0 else ("angry" if b < 8.0 else ("wide" if b < 12.0 else "smug")), tm)
		spot(Vector3(2.2, 5.0, 4.6), Vector3(0, 1.3, 0))
		var k := _kick(b + 32.0)
		flash(tm, L.mk_s6 + 8.0 * BT, 0.2); flash(tm, L.mk_s6 + 12.0 * BT, 0.2)
		if b < 4.0: cam(Vector3(0.5 - 0.3 * b, 1.35, 3.0 - 0.1 * b) + jit(0.08 * k), Vector3(0, 1.25, 0), 44.0 + 5.0 * k)
		elif b < 8.0: cam(Vector3(1.2 - 0.12 * (b - 4.0), 0.6, 3.3) + jit(0.10 * k), Vector3(0, 1.0, 0), 48.0 + 6.0 * k)
		elif b < 12.0: cam(Vector3(-0.8, 0.45, 4.0), Vector3(0, 1.25, 0), 50.0)      # held still, so the growth shows
		else:
			var u := (b - 12.0) / 4.0
			cam(Vector3(0.3, 1.5, 5.6 - 0.7 * u), Vector3(0, 1.45, 0), 46.0, 0.05 * u)
			L._speed_v = 0.0
			L._flash_v = maxf(L._flash_v, smoothstep(0.82, 1.0, u) * 0.9)
	else:
		var c := b - 16.0
		_sunburst(tm, c, L.mk_s6 + 16.0 * BT)
		suit(Vector3(0, 0.02, 0), 0.0, Moves.at(S6B, c, false))
		face("smug" if c < 4.0 else ("happy" if c < 8.0 else ("wink" if fposmod(c, 4.0) < 2.0 else "smug")), tm)
		# the camera walks with the dance: wide, then low for the guns
		if c < 8.0: cam(Vector3(1.1 * sin(c * 0.45), 1.35, 5.5 - 0.10 * c), Vector3(0, 1.42, 0), 47.0 + 2.5 * pop(fposmod(c, 2.0) * BT))
		else:
			var d := c - 8.0
			cam(Vector3(-1.5 + 0.28 * d, 0.75 + 0.05 * d, 4.7 - 0.05 * d), Vector3(0, 1.5, 0), 47.0 + 2.5 * pop(fposmod(d, 2.0) * BT), -0.03 + 0.008 * d)

func _sunburst(tm: float, c: float, t0: float) -> void:
	L._void(true)
	parts(9)
	gl(0.42)
	L._burst_v = 0.62
	L._petal_v = 0.6
	L._line_pop = maxf(pop(c * BT, 3.6), pop((c - 8.0) * BT, 3.6))
	L.fill.light_energy = 0.55
	spot(Vector3(2.4, 5.4, 4.8), Vector3(0, 1.45, 0))
	flash(tm, t0, 0.9, 0.4); flash(tm, t0 + 8.0 * BT, 0.3)
	if once("sun%d" % int(t0), tm, t0): L._sfx("power", 0.8)

# ---- S7: check list, one part per two beats, then up through the roof
func s7(tm: float, b: float) -> void:
	if b < 24.0:
		_in_bay(tm, 0.0)
		gl(0.30)
		parts(9)
	if b < 16.0:
		var i := int(b / 2.0); var c := b - 2.0 * float(i)
		if once("cut%d" % i, tm, L.mk_s7 + float(i) * 2.0 * BT): L._sfx("whoosh" if i % 2 == 0 else "clank", 0.7)
		flash(tm, L.mk_s7 + float(i) * 2.0 * BT, 0.4, 0.12)
		var ks := Moves.at("hips fist rest salute rest stomp crouch flex hips look flex flexs hips ~stomp look sky", b, false)
		suit(Vector3.ZERO, 0.0, ks)
		face(["angry", "wink", "angry", "ready", "ready", "smug", "angry", "wide"][i], tm)
		spot(Vector3(2.2, 4.8, 4.6), Vector3(0, 1.4, 0))
		var z := 1.0 - 0.10 * c
		match i:
			0: cam(part_pos("fist_R") + Vector3(0.7, 0.10, 1.5) * z, part_pos("fist_R"), 40.0, 0.06)
			1: cam(part_pos("visor") + Vector3(-0.35, 0.05, 1.25) * z, part_pos("visor") + Vector3(0, 0.02, 0), 40.0, -0.04)
			2: cam(part_pos("foot_L") + Vector3(-0.9, 0.15, 1.5) * z, part_pos("foot_L") + Vector3(0.2, 0.15, 0), 46.0, 0.05)
			3: cam(part_pos("chest_core") + Vector3(0.45, -0.25, 1.35) * z, part_pos("chest_core"), 42.0, -0.05)
			4: cam(part_pos("backpack") + Vector3(-1.0, 0.45, -2.0) * z, part_pos("backpack"), 44.0, 0.05)
			5: cam(part_pos("fist_L") + Vector3(-0.8, -0.35, 1.7) * z, part_pos("fist_L") + Vector3(0.15, -0.15, 0), 44.0, -0.06)
			6: cam(Vector3(1.3, 0.30, 3.7) * z, Vector3(0, 1.5, 0), 52.0, 0.06)
			_: cam(Vector3(-0.9, 0.4, 3.9) * z, Vector3(0.1, 1.75, 0), 54.0, -0.03)
		if i == 4: L._flames_set(true, Vector3(0, -1, -0.5), 0.5 + 0.25 * c, 0.9, 0.4)
	elif b < 23.0:
		# crouch and charge
		var c := b - 16.0
		var w := smoothstep(0.0, 6.0, c)
		var ks := Moves.at("crouch charge - - - - - -", c, false)
		ks[0] += Vector3(0, -0.10 * w, 0) + jit(0.012 * w)
		suit(Vector3.ZERO, 0.12 * sin(tm * 6.0) * w * 0.3, ks)
		face("angry", tm)
		spot(Vector3(1.4, 3.8, 4.6), Vector3(0, 1.0, 0))
		L._flames_set(true, Vector3(0, -1.0, -0.15), lerpf(0.5, 2.0, w), 1.3, 0.9)
		if once("wind", tm, L.mk_s7 + 17.0 * BT): L._sfx("charge", 0.9)
		if once("ign", tm, L.mk_s7 + 22.0 * BT):
			L._sfx("boost", 0.9); shake(0.35); L._suit_ring(tm, L.C_ORG); L._spark_at(Vector3(0, 0.2, 0.3), L.C_YEL, 22)
		flash(tm, L.mk_s7 + 22.0 * BT, 0.4)
		cam(Vector3(0.9 - 0.5 * w, 0.8, 4.6 - 0.7 * w) + jit(0.02 * w), Vector3(0, 1.05, 0), 48.0 + 3.0 * w, 0.012 * sin(tm * 34.0) * w)
	elif b < 25.0:
		# launch, seen from the hangar floor: he takes the roof with him
		var tl := (b - 23.0) * BT
		if b >= 24.0:
			_in_bay(tm, 0.0); gl(0.30); parts(9)
		var y := 7.0 * tl + 16.0 * tl * tl
		var th := 0.52                                                    # he reaches the roof
		suit(Vector3(0, y, 0), 0.0, Moves.at("charge flyfist - -", b - 23.0 + 0.4, false))
		face("angry", tm)
		L._flames_set(true, Vector3(0, -1, -0.1), 2.6, 1.6, 0.12)
		if once("go", tm, L.mk_s7 + 23.0 * BT):
			L._sfx("punchfire", 1.0); shake(0.6); L._suit_ring(tm, L.C_YEL)
		if once("roof", tm, L.mk_s7 + 23.0 * BT + th): L._sfx("thud", 1.0); L._sfx("clank", 1.0); shake(0.9)
		flash(tm, L.mk_s7 + 23.0 * BT + th, 0.5, 0.2)
		if tl > th: _roof(tl - th, Vector3(0, 9.6, 0), 1.0)
		spot(Vector3(1.4, y + 3.0, 4.6), Vector3(0, y + 1.0, 0))
		cam(Vector3(1.6, 0.5, 4.4) + jit(0.08), Vector3(0, 1.5 + y * 0.92, 0), 58.0, 0.06 * tl)
	else:
		# and comes up through the arena floor in front of the pillar
		var a := (b - 25.0) * BT
		_arena()
		parts(9)
		gl(0.25)
		var y := _hang(a)
		var hole := Vector3(0, 0.2, SUIT_Z)
		bay_roof.visible = a > 0.08 and a < 2.6
		_roof(maxf(0.0, a - 0.10), hole, 0.34)
		if once("floor", tm, L.mk_s7 + 25.0 * BT + 0.10):
			L._sfx("thud", 1.0); L._sfx("whoosh", 0.9); shake(0.9)
			for i in 3: L._spark_at(hole + Vector3(0, 0.5, 0), [L.C_ORG, L.C_YEL, L.C_CYAN][i], 20)
			L._ring_burst(tm, 1.0, 13.0, 0.8, L.C_ORG, hole, 0.25, false)
		flash(tm, L.mk_s7 + 25.0 * BT, 0.35, 0.12)
		suit(Vector3(0, y, SUIT_Z), 2.0 * TAU * smoothstep(0.3, 2.0, a), Moves.at("flyfist - - tum jump jump -", b - 25.0, false))
		face("happy", tm)
		if a < 1.4: L._flames_set(true, Vector3(0, -1, 0), 2.4, 1.5, 0.12)
		var cy := lerpf(1.0, 2.4, smoothstep(0.0, 1.2, a))
		cam(Vector3(8.2, cy, SUIT_Z + 3.4) + jit(0.12 * pop(a - 0.1, 3.0)), Vector3(0, maxf(1.2, y * 0.93 + 1.1), SUIT_Z), 47.0, -0.03)

static func _hang(a: float) -> float: return 10.0 * a - 2.8 * a * a      # up through the floor, a long hang, down on beat 1 of S8

func _arena() -> void:
	L._void(false)
	L._set_jscale(L.JSCALE); L._armor_stage(4)
	L.jeff.position = Vector3(0, TOP, 0); L.jeff.rotation = Vector3.ZERO
	if L.seat_lift: L.seat_lift.visible = false
	L.sun.light_energy = 1.2; L.fill.light_energy = 0.9
	L._aim_stage_spot(Vector3(0, 0, 1))

# ---- S8: the dance-off. The suit on the arena floor, Jeff answers from the top
const S8A := "jump land - rest flex sky ptfwd ~ptfwd"
const S8B := "wag2 wag wag2 wag dust dust2 dust hips"
const S8C := "stepup ~stepup roof ~roof ptup ~ptup crouch *flex"
const S8D := "stomp ~stomp crownup crownon charge - fly -"
func s8(tm: float, b: float) -> void:
	var tb: float = (tm - L.mk_s1) / BT
	for q in [8, 12, 16, 20, 24]: flash(tm, L.mk_s8 + float(q) * BT, 0.32, 0.14)
	var P := Vector3(0, 0, SUIT_Z)
	if (b >= 12.0 and b < 16.0) or (b >= 20.0 and b < 24.0):
		# Jeff's answer, with the whole crew
		_on_stage(L.JSCALE, true)
		_stage_look(tb)
		L._petal_v = 0.4
		var c := b - (12.0 if b < 16.0 else 20.0)
		if b < 16.0:
			L._jdance("pillar_dance_disco", tm - L.mk_s1)
			L._jface(Vector3(1.0, TOP + 2.0, 12.0), 1.0, true)
			cam(Vector3(-2.4 + 0.4 * c, TOP + 0.9, 8.4), Vector3(0, TOP + 2.7, 0), 58.0)
		else:
			L._jdance("pillar_dance_spin", tm - L.mk_s1)
			L._jface(Vector3(0.0, TOP + 4.0, 12.0), 1.0, true)
			cam(Vector3(3.0 - 0.6 * c, TOP + 4.6 - 0.35 * c, 8.2), Vector3(0, TOP + 2.6, 0), 56.0)
		return
	_arena()
	parts(9)
	gl(0.22)
	if b < 8.0:
		# lands on beat 1, stands up, points at the top of the pillar
		var y := maxf(0.0, _hang((7.0 + b) * BT)) if b < 1.0 else 0.0
		suit(P + Vector3(0, y, 0), 0.0, Moves.at(S8A, b, false))
		face("angry" if b < 3.0 else "smug", tm)
		var a := (b - 1.0) * BT
		if once("dn", tm, L.mk_s8 + BT):
			L._sfx("thud", 1.0); L._sfx("clank", 0.9); shake(0.9)
			L._ring_burst(tm, 1.0, 15.0, 0.8, L.C_YEL, P, 0.25, false)
			for i in 2: L._spark_at(P + Vector3(0, 0.3, 0.4), [L.C_ORG, L.C_YEL][i], 20)
		flash(tm, L.mk_s8 + BT, 0.5)
		if b < 4.0: cam(P + Vector3(1.9 - 0.2 * b, 0.55, 5.6 - 0.25 * b) + jit(0.16 * pop(a, 5.0)), P + Vector3(0, 1.1 + 0.6 * y, 0), 56.0, 0.03)
		else: cam(P + Vector3(-1.7 + 0.2 * (b - 4.0), 0.7, 4.9), P + Vector3(0, 1.75, 0), 54.0)
	elif b < 12.0:
		var c := b - 8.0
		suit(P, 0.10, Moves.at(S8B, c * 2.0, false))                      # half-beat finger wags: "I'm not impressed"
		face("smug" if c < 2.0 else "wink", tm)
		cam(P + Vector3(0.9 - 0.2 * c, 2.05, 3.0 - 0.1 * c), P + Vector3(0.05, 1.95, 0), 46.0)
	elif b < 20.0:
		# reverse angle: he dances for the stands
		var c := b - 16.0
		suit(P, PI, Moves.at("stepup clapup ~stepup ~clapup", c, false))
		face("happy", tm)
		cam(P + Vector3(-2.2 + 1.1 * c, 0.9 + 0.15 * c, -5.8), P + Vector3(0, 1.9, 0), 56.0)
	else:
		# crown on, crouch, gone
		var c := b - 24.0
		var tl := maxf(0.0, (c - 6.0) * BT)
		var y := 8.0 * tl + 26.0 * tl * tl
		var ks := Moves.at(S8D, c, false)
		suit(P + Vector3(0, y, 0), 0.0, ks)
		face("smug" if c < 4.0 else "angry", tm)
		if c > 4.0: L._flames_set(true, Vector3(0, -1, 0), lerpf(0.5, 2.6, smoothstep(4.0, 6.2, c)), 1.5, 0.5 * (1.0 - smoothstep(5.8, 6.2, c)) + 0.1)
		if once("th", tm, L.mk_s8 + 24.3 * BT): L._banner("THRUSTERS ON!", Color("ff6a1f"), 1.5); L._sfx("charge", 0.8)
		if once("up", tm, L.mk_s8 + 30.0 * BT):
			L._sfx("punchfire", 1.0); L._sfx("boost", 0.9); shake(0.7)
			L._ring_burst(tm, 1.0, 15.0, 0.8, L.C_ORG, P, 0.25, false)
		flash(tm, L.mk_s8 + 30.0 * BT, 0.4)
		if c < 6.0: cam(P + Vector3(1.6 - 0.3 * c, 0.75, 5.4 - 0.12 * c) + jit(0.03 * smoothstep(4.0, 6.0, c)), P + Vector3(0, 1.65 - 0.25 * smoothstep(4.0, 5.0, c), 0), 54.0)
		else: cam(P + Vector3(1.4, 0.5, 5.6) + jit(0.06), P + Vector3(0, 1.4 + y * 0.9, -0.8 * tl), 62.0, 0.05 * tl)

# ---- S9: liftoff, Jeff sees him coming, shits off the edge and takes out the thrusters, and he drops into the lift seat.
# He never reaches the top: that is the level the player still has to climb.
func s9(tm: float, b: float) -> void:
	var tb: float = (tm - L.mk_s1) / BT
	parts(9)
	var hit := 26.3
	if (b >= 8.0 and b < 11.0) or (b >= 20.0 and b < 25.6):
		# the top, far above: Jeff at the lip
		_on_stage(L.JSCALE, true)
		_stage_look(tb)
		L.jeff.position = Vector3(0, TOP, 6.2)
		var ts: float = tm - L.mk_s1
		var jh: float = 1.72 * L.JSCALE
		L._petal_v = 0.25
		if b < 11.0:                                                  # "what is that noise": he looks over the edge
			L._jdance("pillar_beckon", ts)
			L._jface(Vector3(0, TOP - 6.0, 16.0), 1.0, true)
			cam(Vector3(5.6 - 0.3 * (b - 8.0), TOP + 2.0, 13.4), Vector3(0, TOP + 2.6, 5.6), 52.0, 0.05)
		elif b < 23.4:                                                # makes good on S3: squats out over the lip, aimed at the hero
			L.jeff.position = Vector3(0, TOP, L.STAGE_R - 0.25); L.jeff.rotation.y = -0.571   # the clip's squat is yawed 33 deg: this levels the boots and aims the rear
			L._jplay("pillar_shit", 0.0, 0.0)
			L.jap.seek(clampf(tm - (L.mk_s9 + 20.0 * BT), 0.0, 1.3), true)      # and holds the deepest squat
			L._jface(Vector3(4.0, TOP - 12.0, SUIT_Z), 1.0, true)
			var dz := 0.0                                             # BOTH boots on the deck, heels just inside the rim
			for n in ["foot.L", "foot.R"]:
				var f := _jbone(n)
				dz = minf(dz, sqrt(maxf(0.0, pow(L.STAGE_R - 0.45, 2.0) - f.x * f.x)) - f.z)
			L.jeff.position.z += dz
			var sl := 22.0
			var a := maxf(0.0, (b - sl) * BT)
			var anus := (_jbone("glute.L") + _jbone("glute.R")) * 0.5 + Vector3(0, -0.30, 0.10)
			if b >= 21.4:                                             # comes out, then drops toward him
				var sc := 0.75 * smoothstep(21.4, sl, b)
				turd.visible = true; turd.scale = Vector3.ONE * sc
				turd.position = anus + Vector3(0, -1.1 * sc - 11.0 * a * a, 3.5 * a)
				turd.rotation = Vector3(a * 3.0, a * 5.0, 0)
			if once("drop", tm, L.mk_s9 + sl * BT):
				L._sfx("splat", 1.0); L._sfx("whoosh", 1.0); shake(0.6)
				L._popup(anus + Vector3(0, -0.4, 1.3), "PLOP!", L.C_YEL)
			cam(Vector3(10.5, TOP + 0.7, 10.8), Vector3(0.0, TOP + 0.9, 9.3), 46.0, -0.03)
		else:                                                         # "Get off my stage, bitch!"
			L._jdance("pillar_point", ts)
			L._jface(Vector3(1.0, TOP, 14.0), 1.0, true)
			var u := (b - 23.4) / 2.2
			cam(Vector3(1.3 - 0.4 * u, TOP + jh - 1.9, 12.0 - 0.5 * u), Vector3(0, TOP + jh - 0.45, 6.2), 42.0, 0.03)
	elif b < 28.0:
		_arena(); parts(9)
		gl(0.22)
		L._petal_v = 0.0
		var y := _lift_y(minf(b, hit))
		var c := Vector3(0.0, y, SUIT_Z)
		var out := Vector3(0, 0, 1)
		if b < hit:
			# rising: fist up, shouting at the top of the pillar
			var ks := Moves.at("fly - flyfist - fly - ~flyfist -", b, false) if b < 16.0 else Moves.at("flyfist - ~flyfist -", b, false)
			suit(c, PI, ks)
			face("angry", tm)
			L._flames_set(true, Vector3(0, -1, 0), 2.0, 1.3, 0.12)
			L._speed_v = 0.3
			if b >= 25.6:                                             # here it comes
				var u := (b - 25.6) / (hit - 25.6)
				turd.visible = true; turd.scale = Vector3.ONE * 1.3
				turd.position = c + Vector3(0, 2.4 + 16.0 * (1.0 - u * u), 0.2); turd.rotation = Vector3(u * 8.0, u * 11.0, 0)
				face("sad", tm)
				cam(c + Vector3(2.6, -0.6, 6.4), c + Vector3(0, 3.0, 0), 62.0, 0.06)
			elif b < 8.0:
				cam(c + Vector3(4.6, 1.0, 4.2), c + Vector3(0, 1.3, -0.4), 52.0, 0.08)
			elif b < 16.0:                                            # from below
				cam(c + Vector3(-2.6, -4.2, 4.4), c + Vector3(0, 1.8, -0.6), 56.0, -0.08)
			else:                                                     # "Die, you idol!"
				var u := clampf((b - 16.0) / 4.0, 0.0, 1.0)
				cam(c + Vector3(1.0, 3.6 - 0.4 * u, -1.6 + 0.3 * u) + Vector3(1.2, 0, 3.0), c + Vector3(0, 1.7, 0), 46.0, 0.04)
		else:
			# direct hit: thrusters clogged, straight back down where he came from
			var u := (b - hit) / (28.0 - hit)
			y = lerpf(_lift_y(hit), 9.0, pow(u, 1.6))
			c = Vector3(0.9 * sin(u * 6.0) * (1.0 - u), y, SUIT_Z)
			var ks := Moves.at("tum tum2", b * 2.0)
			suit(c, PI, ks, 1.0, {}, Vector3(0.5 * sin(u * 7.0), 0, 0.7 * sin(u * 9.0)))
			face("sad", tm)
			if fposmod(tm * 7.0, 1.0) < 0.35:
				L._flames_set(true, Vector3(0, -1, 0), 0.6, 1.0, 0.3)
				L._spark_at(c + Vector3(0, 1.6, 0.4), Color("8a8a9a"), 4)
			else: L._flames_off()
			turd.visible = true; turd.position = c + Vector3(0, 2.55, 0.1); turd.rotation = Vector3(0, 0.4, 0.15)
			turd.scale = Vector3(1.4, 0.7, 1.4)
			L._speed_v = 0.7
			cam(c + Vector3(2.4, 1.8 + 1.6 * u, 6.2), c + Vector3(0, 1.2 - 1.0 * u, 0), 58.0, 0.25 * u)
			if once("splat", tm, L.mk_s9 + hit * BT):
				L._sfx("splat", 1.0); L._sfx("thud", 1.0); L._sfx("spark", 0.9); shake(1.0)
				L._popup(c + Vector3(1.4, 2.8, 0.6), "SPLAT!", L.C_YEL)
				for i in 2: L._spark_at(c + Vector3(0, 2.4, 0.5), [Color("7a4a22"), Color("8a8a9a")][i], 24)
				L._sfx("whoosh", 1.0)
	else:
		# CRASH into the chair he started from: the suit holds, the thrusters don't. So he takes the lift.
		_arena(); parts(9)
		L._park_seat()
		L.seat_lift.visible = true; L.seat_hero.visible = false
		var t0: float = L.mk_s9 + 28.0 * BT
		var a := tm - t0
		var o: Vector3 = L.seat_lift.position
		if once("crash", tm, t0):
			L._sfx("thud", 1.0); L._sfx("clank", 1.0); shake(1.0)
			L._popup(o + Vector3(1.4, 3.2, 0), "CRASH!", L.C_YEL)
			L._ring_burst(tm, 1.0, 12.0, 0.7, L.C_YEL, o, 0.25, false)
			for i in 3: L._spark_at(o + Vector3(0, 1.0, -0.6), [L.C_ORG, L.C_YEL, Color("8a8a9a")][i], 20)
		if once("dead", tm, t0 + 1.15):
			L._sfx("spark", 1.0)
			L._banner("THRUSTERS OFFLINE. TAKE THE LIFT!", Color("ff6a1f"), 1.6)
		flash(tm, t0, 0.8, 0.25)
		var drop := maxf(0.0, -a) * 60.0
		var bn := 0.30 * pop(a, 4.0) * absf(sin(a * 11.0)) if a > 0.0 else 0.0
		L.seat_lift.position.y += -0.12 * pop(a, 7.0) * cos(a * 30.0) if a > 0.0 else 0.0
		var ks: Array
		var k_w := smoothstep(0.15, 0.45, a) * (1.0 - smoothstep(1.0, 1.25, a))        # "Ow! My ass!"
		ks = Moves.mix(Moves.at("sit", 0.0, true), Moves.at("sitow", 0.0, true), k_w)
		if a > 1.15: ks = Moves.mix(ks, Moves.at("sitlook", 0.0, true), smoothstep(1.15, 1.45, a))
		suit(o + Vector3(0, 0.02 + drop + bn, 0.12), PI, ks, 0.78)
		face("sad" if a < 1.15 else "angry", tm, 0.35 + 0.65 * step_f(0.25, fposmod(tm * 5.0, 1.0)) if a < 0.6 else 1.0)
		if a > 0.3 and fposmod(tm * 9.0, 1.0) < 0.2: L._spark_at(o + Vector3(0.45 * signf(sin(tm * 23.0)), 1.2, 0.7), Color("8a8a9a"), 3)
		var u := clampf(a / 1.8, 0.0, 1.0)
		cam((o + Vector3(1.7 - 0.8 * u, 1.55 + 0.25 * u, -4.1 + 0.3 * u)) + jit(0.16 * pop(a, 6.0)), o + Vector3(0.0, 1.15 + 0.25 * smoothstep(1.2, 1.7, a), 0.1), 47.0, 0.05 * pop(a, 5.0) * sin(a * 40.0))
	L._flash_v = maxf(L._flash_v, smoothstep(0.0, 1.0, (tm - (L.mk_end - 0.40)) / 0.38))

static func _lift_y(b: float) -> float:                          # picks up where S8 leaves him; a third of the way up at most
	return 26.0 + 1.7 * b
