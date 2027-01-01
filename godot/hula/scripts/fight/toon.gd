extends RefCounted
# Toon (cel) shading for the fight's 3D scene: every lit BaseMaterial3D on the arena and the fighters is wrapped in a
# ShaderMaterial that replaces Godot's smooth lighting with lighting sampled from custom shadow ramps
# (art/fight/toon/ramp_*.png, built by tools/jake_fight/make_toon_ramps.py).
#   - N.L picks the band; cast shadows (ATTENUATION) drop the direct light completely
#   - the left end of the ramp is also the ambient base, so shadows take the ramp's own colour
#   - albedo/emission textures, vertex colour, alpha scissor/blend, cull mode and emission are carried over
# A wrapper keeps the original material in meta "was" so roster.dye() can re-dye and re-wrap it.

const DIR := "res://art/fight/toon/"
const RAMP_FILES := {"default": "ramp_default.png", "skin": "ramp_skin.png", "cloth": "ramp_cloth.png", "metal": "ramp_metal.png", "env": "ramp_env.png"}
# keep in sync with tools/jake_fight/make_toon_ramps.py: used only when the imported PNG is missing
const FALLBACK := {
	"default": [[0.30, "55457f"], [0.55, "7e6fae"], [0.80, "b8abd8"], [1.0, "fff0d6"]],
	"skin": [[0.28, "8a5c66"], [0.52, "b97f7a"], [0.78, "e3ae94"], [1.0, "fff0d4"]],
	"cloth": [[0.36, "4f4179"], [0.68, "8d7fbd"], [1.0, "fff1db"]],
	"metal": [[0.24, "3c3858"], [0.46, "6d6990"], [0.68, "aaa5c8"], [0.86, "ebe4d4"], [1.0, "ffffff"]],
	"env": [[0.32, "544682"], [0.64, "9889c8"], [1.0, "ffefd8"]],
}
const AMBIENT_GAIN := 0.80
const LIGHT_GAIN := 0.30

const SHADER := """shader_type spatial;
render_mode __MODE__;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform bool use_albedo_tex = false;
uniform vec4 albedo_color : source_color = vec4(1.0);
uniform vec4 uv_xform = vec4(1.0, 1.0, 0.0, 0.0);
uniform bool use_vcol = false;
uniform bool vcol_srgb = false;
uniform sampler2D ramp_tex : source_color, filter_linear, repeat_disable;
uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform sampler2D emission_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform bool use_emission_tex = false;
uniform bool emission_mul_albedo = false;
uniform float emission_energy = 0.0;
uniform float ambient_gain = 1.0;
uniform float light_gain = 0.5;
uniform float alpha_cut = 0.5;

void fragment() {
	vec2 uv = UV * uv_xform.xy + uv_xform.zw;
	vec4 a = albedo_color;
	if (use_albedo_tex) { a *= texture(albedo_tex, uv); }
	if (use_vcol) {
		vec3 c = COLOR.rgb;
		if (vcol_srgb) { c = pow(c, vec3(2.2)); }
		a.rgb *= c;
	}
	ALBEDO = a.rgb;
__ALPHA__
	vec3 shadow_col = texture(ramp_tex, vec2(0.02, 0.5)).rgb;
	vec3 em = shadow_col * a.rgb * ambient_gain;
	if (emission_energy > 0.0) {
		vec3 e = emission_color.rgb * emission_energy;
		if (use_emission_tex) { e *= texture(emission_tex, uv).rgb; }
		if (emission_mul_albedo) { e *= a.rgb; }
		em += e;
	}
	EMISSION = em;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	METALLIC = 0.0;
}

void light() {
	float s = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	vec3 band = texture(ramp_tex, vec2(s, 0.5)).rgb;
	DIFFUSE_LIGHT += band * LIGHT_COLOR * ATTENUATION * light_gain;
}
"""

static var _shaders := {}
static var _ramps := {}
static var _wraps := {}      # base material instance id -> Array of wrapper materials (for sync())


static func _shader(cull: String, alpha: String) -> Shader:
	var key := cull + "|" + alpha
	if not _shaders.has(key):
		var mode := cull + ", ambient_light_disabled"
		var lines := ""
		if alpha == "scissor":
			lines = "\tALPHA = a.a;\n\tALPHA_SCISSOR_THRESHOLD = alpha_cut;"
		elif alpha == "blend":
			lines = "\tALPHA = a.a;"
		var sh := Shader.new()
		sh.code = SHADER.replace("__MODE__", mode).replace("__ALPHA__", lines)
		_shaders[key] = sh
	return _shaders[key] as Shader


static func ramp_tex(kind: String) -> Texture2D:
	if not RAMP_FILES.has(kind):
		kind = "default"
	if not _ramps.has(kind):
		var path := DIR + String(RAMP_FILES[kind])
		var t: Texture2D = null
		if ResourceLoader.exists(path):
			t = load(path) as Texture2D
		if t == null:
			# procedural fallback when the PNGs are not imported yet (same plateaus as the art files)
			var w := 64
			var img := Image.create(w, 4, false, Image.FORMAT_RGBA8)
			var bands: Array = FALLBACK[kind]
			for x in w:
				var u := float(x) / float(w - 1)
				var col := Color(String(bands[bands.size() - 1][1]))
				for b in bands:
					if u <= float(b[0]):
						col = Color(String(b[1]))
						break
				for y in 4:
					img.set_pixel(x, y, col)
			t = ImageTexture.create_from_image(img)
		_ramps[kind] = t
	return _ramps[kind] as Texture2D


# which shadow ramp a material wears
static func pick_ramp(m: BaseMaterial3D, kind: String) -> String:
	var hay := m.resource_name.to_lower()
	if m.albedo_texture != null:
		hay += " " + m.albedo_texture.resource_path.to_lower()
	if m.metallic >= 0.5 or _has(hay, ["metal", "steel", "gold", "iron", "chrome", "visor", "gear"]):
		return "metal"
	if _has(hay, ["skin", "body", "face", "head", "lip", "mouth", "tongue", "teeth", "fur", "whisker", "brow", "lash"]):
		return "skin"
	if _has(hay, ["cloth", "hair", "cap", "hat", "suit", "outfit", "coat", "shirt", "pants", "jeans", "vest", "belt", "strap", "shoe", "boot"]):
		return "cloth"
	return kind if RAMP_FILES.has(kind) else "default"


static func _has(hay: String, words: Array) -> bool:
	for w in words:
		if hay.contains(String(w)):
			return true
	return false


# build a toon wrapper for a plain BaseMaterial3D (returns null when the material should be left alone)
static func wrap_mat(m: BaseMaterial3D, kind := "default") -> ShaderMaterial:
	if m == null or m.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
		return null
	var cull := "cull_back"
	if m.cull_mode == BaseMaterial3D.CULL_FRONT:
		cull = "cull_front"
	elif m.cull_mode == BaseMaterial3D.CULL_DISABLED:
		cull = "cull_disabled"
	var alpha := "opaque"
	if m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR or m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_HASH:
		alpha = "scissor"
	elif m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA or m.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS:
		alpha = "blend"
	var sm := ShaderMaterial.new()
	sm.shader = _shader(cull, alpha)
	sm.resource_name = m.resource_name
	sm.set_meta("toon", true)
	sm.set_meta("was", m)
	sm.set_meta("ramp_kind", kind)
	_fill(sm, m, kind)
	if not _wraps.has(m.get_instance_id()):
		_wraps[m.get_instance_id()] = []
	var live: Array = (_wraps[m.get_instance_id()] as Array).filter(func(x): return x != null and is_instance_valid(x))
	live.append(sm)
	_wraps[m.get_instance_id()] = live
	return sm


static func _fill(sm: ShaderMaterial, m: BaseMaterial3D, kind: String) -> void:
	sm.set_shader_parameter("use_albedo_tex", m.albedo_texture != null)
	sm.set_shader_parameter("albedo_tex", m.albedo_texture if m.albedo_texture != null else ramp_tex("default"))
	sm.set_shader_parameter("albedo_color", m.albedo_color)
	sm.set_shader_parameter("uv_xform", Vector4(m.uv1_scale.x, m.uv1_scale.y, m.uv1_offset.x, m.uv1_offset.y))
	sm.set_shader_parameter("use_vcol", m.vertex_color_use_as_albedo)
	sm.set_shader_parameter("vcol_srgb", m.vertex_color_is_srgb)
	sm.set_shader_parameter("ramp_tex", ramp_tex(pick_ramp(m, kind)))
	sm.set_shader_parameter("ambient_gain", AMBIENT_GAIN)
	sm.set_shader_parameter("light_gain", LIGHT_GAIN)
	sm.set_shader_parameter("alpha_cut", m.alpha_scissor_threshold if m.alpha_scissor_threshold > 0.0 else 0.5)
	var ee := 0.0
	var et: Texture2D = null
	var mul := false
	if m.emission_enabled:
		ee = m.emission_energy_multiplier
		et = m.emission_texture
		mul = m.emission_operator == BaseMaterial3D.EMISSION_OP_MULTIPLY
	sm.set_shader_parameter("emission_color", m.emission if m.emission_enabled else Color(0, 0, 0, 1))
	sm.set_shader_parameter("emission_energy", ee)
	sm.set_shader_parameter("use_emission_tex", et != null)
	sm.set_shader_parameter("emission_tex", et if et != null else ramp_tex("default"))
	sm.set_shader_parameter("emission_mul_albedo", mul)


# after code mutated a wrapped material's own properties (albedo colour, emission...), push them into its wrappers
static func sync(m: BaseMaterial3D) -> void:
	if m == null or not _wraps.has(m.get_instance_id()):
		return
	for sm in _wraps[m.get_instance_id()]:
		if sm != null and is_instance_valid(sm):
			var kind: String = String(sm.get_meta("ramp_kind", "default"))
			_fill(sm, m, kind)


static func _wrap_mesh(mi: MeshInstance3D, kind: String) -> int:
	var n := 0
	if mi.mesh == null:
		return 0
	var mo := mi.material_override
	if mo != null:
		if mo is BaseMaterial3D and not mo.has_meta("toon"):
			var tm: ShaderMaterial = wrap_mat(mo as BaseMaterial3D, kind)
			if tm != null:
				mi.material_override = tm
				n += 1
		return n
	for s in mi.mesh.get_surface_count():
		var ov := mi.get_surface_override_material(s)
		var base: Material = ov if ov != null else mi.mesh.surface_get_material(s)
		if base is BaseMaterial3D and not base.has_meta("toon"):
			var tm2: ShaderMaterial = wrap_mat(base as BaseMaterial3D, kind)
			if tm2 != null:
				mi.set_surface_override_material(s, tm2)
				n += 1
	return n


# wrap every lit BaseMaterial3D in the subtree (MeshInstance3D and MultiMeshInstance3D)
static func apply(root: Node, kind := "default") -> int:
	var n := 0
	if root == null:
		return 0
	for nd in root.find_children("*", "MeshInstance3D", true, false):
		n += _wrap_mesh(nd as MeshInstance3D, kind)
	for nd in root.find_children("*", "MultiMeshInstance3D", true, false):
		var mm := nd as MultiMeshInstance3D
		if mm.multimesh == null or mm.multimesh.mesh == null:
			continue
		var mo := mm.material_override
		if mo != null:
			if mo is BaseMaterial3D and not mo.has_meta("toon"):
				var tm: ShaderMaterial = wrap_mat(mo as BaseMaterial3D, kind)
				if tm != null:
					mm.material_override = tm
					n += 1
			continue
		var me: Mesh = mm.multimesh.mesh
		var dup: Mesh = me.duplicate()
		var changed := false
		for s in dup.get_surface_count():
			var bm := dup.surface_get_material(s)
			if bm is BaseMaterial3D and not bm.has_meta("toon"):
				var tm2: ShaderMaterial = wrap_mat(bm as BaseMaterial3D, kind)
				if tm2 != null:
					dup.surface_set_material(s, tm2)
					changed = true
					n += 1
		if changed:
			mm.multimesh.mesh = dup
	return n
