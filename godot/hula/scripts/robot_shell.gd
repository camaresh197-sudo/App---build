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
