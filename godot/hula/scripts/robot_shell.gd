extends RefCounted
# Shared look for the pillar robots (Robot Jeff and the hero's suit): one shader with a built-in studio reflection, because the
# pillar level has no reflection probes and plain metal renders black there. COLOR = paint, UV.x = gloss, UV.y = own light.
const CODE := """shader_type spatial;
render_mode diffuse_lambert, specular_disabled;
uniform vec3 paint = vec3(1.0);
uniform bool use_vertex = true;
uniform float gloss = 0.7;
uniform float glow = 0.0;
uniform float glow_gain = 1.0;
uniform float pulse = 0.0;
uniform float refl = 1.0;
uniform vec3 warm : source_color = vec3(1.0, 0.48, 0.30);
uniform vec3 cool : source_color = vec3(0.42, 0.55, 1.0);
uniform vec3 rim_col : source_color = vec3(1.0, 0.45, 0.85);
uniform float rim = 0.5;
uniform float hit = 0.0;
uniform float fly = 0.0;
uniform float fly_len = 2.2;
varying vec3 vcol;
varying vec2 mg;
void vertex() {
	vcol = use_vertex ? COLOR.rgb : paint;
	mg = use_vertex ? UV : vec2(gloss, glow);
	if (fly > 0.0) {
		float h = UV2.x;
		float a = clamp(fly * 1.5 - (1.0 - h) * 0.5, 0.0, 1.0);
		a = a * a;
		vec3 d = normalize(vec3((UV2.y == 0.0 ? sin(h * 40.0) : UV2.y) * (0.8 + h), sin(h * 77.0) * 0.8 + 0.4, 0.9 + 0.8 * cos(h * 53.0)));
		VERTEX += d * fly_len * (0.7 + 0.6 * h) * a;
	}
}
void fragment() {
	vec3 n = normalize(NORMAL);
	vec3 v = normalize(VIEW);
	vec3 r = (INV_VIEW_MATRIX * vec4(reflect(-v, n), 0.0)).xyz;
	vec3 rv = reflect(-v, n);
	float up = r.y;
	// studio: dark floor, warm horizon, cool sky, two soft boxes and a thin strip light that follow the camera
	vec3 s = mix(vec3(0.03, 0.02, 0.06), warm * 0.85, smoothstep(-0.55, -0.02, up));
	s = mix(s, vec3(0.10, 0.07, 0.20), smoothstep(-0.02, 0.10, up));
	s = mix(s, cool * 0.75, smoothstep(0.10, 0.85, up));
	float box = smoothstep(0.52, 0.60, rv.y) * (1.0 - smoothstep(0.86, 0.93, rv.y)) * smoothstep(-0.62, -0.50, rv.x) * (1.0 - smoothstep(0.02, 0.16, rv.x));
	float strip = smoothstep(0.70, 0.74, rv.x) * (1.0 - smoothstep(0.82, 0.86, rv.x)) * smoothstep(-0.6, -0.2, rv.y);
	s += vec3(1.0, 0.97, 0.92) * (box * 1.5 + strip * 0.8);
	float f = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 3.0);
	float g = mg.x;
	float metal = smoothstep(0.86, 1.0, g);
	vec3 tint = mix(vec3(0.16 + 0.5 * f), vcol * 1.25 + 0.05, metal);
	ALBEDO = vcol * mix(1.0, 0.42, metal);
	vec3 e = s * tint * g * refl;
	e += vcol * mg.y * glow_gain * (1.0 + 0.6 * pulse);
	e += rim_col * f * rim * (0.35 + 0.65 * g) * (1.0 - min(mg.y, 1.0));
	EMISSION = e + vec3(hit);
}
"""
static var _sh: Shader

static func shader() -> Shader:
	if _sh == null:
		_sh = Shader.new(); _sh.code = CODE
	return _sh

static func material() -> ShaderMaterial:
	var mt := ShaderMaterial.new(); mt.shader = shader()
	return mt

# puts the shell GLB (five skinned groups with the same bone names) on a character's own skeleton; returns [[mesh, group], ...]
static func attach(path: String, skel: Skeleton3D) -> Array:
	var out: Array = []
	if skel == null or not ResourceLoader.exists(path): return out
	var sc: Node = (load(path) as PackedScene).instantiate()
	for n in sc.find_children("grp*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var gi := int(String(mi.name).substr(3, 1))
		mi.get_parent().remove_child(mi)
		mi.owner = null
		skel.add_child(mi)
		mi.skeleton = NodePath("..")
		mi.transform = Transform3D.IDENTITY
		mi.material_override = material()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.extra_cull_margin = 3.0
		out.append([mi, gi, Transform3D.IDENTITY])
	sc.queue_free()
	return out

# ---------------------------------------------------------------- the hero's suit: LED eyes and an LED mouth on black glass
const LED := """shader_type spatial;
render_mode unshaded;
uniform float open = 1.0;
uniform float tilt = 0.0;
uniform float arc = 0.0;
uniform float wide = 0.0;
uniform float wink = 0.0;
uniform float mouth = 0.0;
uniform float shape = 0.5;
uniform float power = 1.0;
uniform float smile = 0.5;
uniform vec3 led : source_color = vec3(0.25, 0.92, 1.0);
float eye(vec2 p, float o, float s) {
	p.y -= tilt * p.x * s;
	float w = 0.36 + 0.04 * wide;
	float h = mix(0.03, 0.33 + 0.08 * wide, o);
	float box = length(max(abs(p) - vec2(w - 0.09, max(h - 0.09, 0.0)), 0.0)) - min(0.09, h);
	float ring = abs(length(vec2(p.x, p.y + 0.16) * vec2(1.0, 1.15)) - 0.26) - 0.055;
	ring = max(ring, -(p.y + 0.02));
	float cut = p.y - (0.20 - 0.55 * abs(tilt)) + tilt * s * p.x * 1.4;
	box = max(box, tilt > 0.05 ? cut : -1.0);
	return mix(box, ring, smoothstep(0.4, 0.6, arc));
}
void fragment() {
	vec3 col = vec3(0.012, 0.014, 0.03);
	float a = 0.0;
	if (UV.x < 1.5) {
		vec2 p = vec2((UV.x - 0.5) * 2.86, UV.y - 0.5);
		float s = p.x > 0.0 ? 1.0 : -1.0;
		float d = eye(vec2(p.x - s * 0.60, p.y), s > 0.0 ? open : open * (1.0 - wink), s);
		a = smoothstep(0.02, -0.02, d) + 0.35 * exp(-max(d, 0.0) * 14.0);
	} else {
		float x = (UV.x - 2.5) * 2.0;
		float y = (UV.y - 0.5) * 2.0;
		float seg = abs(fract((x + 1.0) * 6.5) - 0.5);
		float k = floor((x + 1.0) * 6.5);
		float env = 1.0 - pow(abs(x), mix(3.5, 1.6, shape));
		float hgt = 0.10 + mouth * env * (0.75 + 0.25 * sin(k * 2.3 + TIME * 30.0));
		float yc = y + smile * 0.55 * (0.4 - x * x) * (1.0 - mouth);
		a = step(seg, 0.36) * smoothstep(hgt + 0.10, hgt, abs(yc));
	}
	a *= 0.86 + 0.14 * step(0.35, fract(UV.y * (UV.x < 1.5 ? 22.0 : 9.0)));
	vec3 r = reflect(-normalize(VIEW), normalize(NORMAL));
	col += vec3(0.30, 0.34, 0.5) * smoothstep(0.35, 0.75, r.y) * 0.5;
	ALBEDO = mix(col, led * 0.92 + vec3(0.06) * a, clamp(a * power, 0.0, 1.0));
}
"""
const FACES := {   # open, tilt, arc, wide, smile
	"ready": [0.85, 0.10, 0.0, 0.0, 0.6], "angry": [0.80, 0.45, 0.0, 0.0, -0.5], "happy": [1.0, 0.0, 1.0, 0.0, 1.0],
	"wide": [1.0, 0.0, 0.0, 1.0, 0.0], "wink": [0.9, 0.0, 0.0, 0.0, 1.0], "smug": [0.42, 0.12, 0.0, 0.0, 0.9], "sad": [0.7, -0.35, 0.0, 0.3, -0.8]}

static func dress_suit(suit: Node3D) -> Dictionary:
	var rig := {"mats": [], "led": null, "f": [0.85, 0.1, 0.0, 0.0, 0.6]}
	for n in suit.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.name == "visor":
			var sh := Shader.new(); sh.code = LED
			var lm := ShaderMaterial.new(); lm.shader = sh
			mi.material_override = lm; rig["led"] = lm
	var mt := material()
	mt.set_shader_parameter("rim_col", Color(1.0, 0.75, 0.45))
	mt.set_shader_parameter("warm", Color(1.0, 0.62, 0.36))
	for n in suit.find_children("*", "MeshInstance3D", true, false):
		if n.name != "visor": (n as MeshInstance3D).material_override = mt
	rig["mats"].append(mt)
	return rig

# face: a FACES name; mouth 0..1 (sung level); power 0..1 (eyes switching on); k = how fast the face changes (1 = at once)
static func suit_face(rig: Dictionary, face: String, blink: float, mouth: float, power := 1.0, k := 1.0) -> void:
	var lm: ShaderMaterial = rig.get("led")
	if lm == null: return
	var want: Array = FACES.get(face, FACES["ready"])
	var f: Array = rig["f"]
	for i in 5: f[i] = lerpf(float(f[i]), float(want[i]), k)
	lm.set_shader_parameter("open", float(f[0]) * (1.0 - blink)); lm.set_shader_parameter("tilt", f[1]); lm.set_shader_parameter("arc", f[2])
	lm.set_shader_parameter("wide", f[3]); lm.set_shader_parameter("smile", f[4]); lm.set_shader_parameter("wink", 0.9 if face == "wink" else 0.0)
	lm.set_shader_parameter("mouth", mouth); lm.set_shader_parameter("power", power)
