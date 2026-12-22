extends RefCounted
# Meshes and materials of the pillar level's gameplay (climb course, projectiles, boss phases). All built once and shared.
const RobotShell := preload("res://scripts/robot_shell.gd")

static var _m := {}              # mesh cache
static var _s := {}              # shader cache

static func sm(code: String) -> ShaderMaterial:
	if not _s.has(code):
		var s := Shader.new(); s.code = code
		_s[code] = s
	var mt := ShaderMaterial.new(); mt.shader = _s[code]
	return mt

static func paint(col: Color, gloss := 0.92, glow := 0.0) -> ShaderMaterial:      # the robots' studio-lit paint in one colour
	var k := "p%s%.2f%.2f" % [col.to_html(), gloss, glow]
	if not _m.has(k):
		var mt := RobotShell.material()
		mt.set_shader_parameter("use_vertex", false)
		mt.set_shader_parameter("paint", Vector3(col.r, col.g, col.b).clamp(Vector3.ZERO, Vector3.ONE))
		mt.set_shader_parameter("gloss", gloss); mt.set_shader_parameter("glow", glow)
		_m[k] = mt
	return _m[k]

static func node(parent: Node, mesh: Mesh, mt: Material, pos := Vector3.ZERO, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.material_override = mt; mi.position = pos; mi.rotation_degrees = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi

static func _merge(parts: Array) -> ArrayMesh:            # [[mesh, transform], ...] -> one surface
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for p in parts: st.append_from(p[0], 0, p[1])
	return st.commit()

static func _sph(r: float, seg := 16) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = seg; s.rings = seg / 2
	return s
static func _cyl(a: float, b: float, h: float, seg := 12, caps := true) -> CylinderMesh:
	var c := CylinderMesh.new(); c.top_radius = a; c.bottom_radius = b; c.height = h; c.radial_segments = seg; c.rings = 1; c.cap_top = caps; c.cap_bottom = caps
	return c
static func _box(v: Vector3) -> BoxMesh:
	var b := BoxMesh.new(); b.size = v
	return b
static func _tor(a: float, b: float, rings := 40, seg := 10) -> TorusMesh:
	var t := TorusMesh.new(); t.inner_radius = a; t.outer_radius = b; t.rings = rings; t.ring_segments = seg
	return t
static func _t(p: Vector3, rot := Vector3.ZERO, sc := Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(rot * (PI / 180.0)).scaled_local(sc), p)

# ---------------------------------------------------------------- meshes
static func note() -> ArrayMesh:                         # a fat quaver, about 1.5 across, centred
	if not _m.has("note"):
		_m["note"] = _merge([[_sph(0.42, 18), _t(Vector3(-0.22, -0.52, 0), Vector3(0, 0, 24), Vector3(1.15, 0.84, 0.80))],
			[_cyl(0.075, 0.085, 1.35, 10), _t(Vector3(0.17, 0.10, 0))],
			[_box(Vector3(0.62, 0.20, 0.13)), _t(Vector3(0.40, 0.66, 0), Vector3(0, 0, -30))],
			[_box(Vector3(0.46, 0.17, 0.12)), _t(Vector3(0.34, 0.34, 0), Vector3(0, 0, -30))]])
	return _m["note"]

static func beamed() -> ArrayMesh:                       # two notes under one beam
	if not _m.has("beamed"):
		_m["beamed"] = _merge([[_sph(0.36, 16), _t(Vector3(-0.55, -0.48, 0), Vector3(0, 0, 24), Vector3(1.15, 0.84, 0.80))],
			[_sph(0.36, 16), _t(Vector3(0.40, -0.36, 0), Vector3(0, 0, 24), Vector3(1.15, 0.84, 0.80))],
			[_cyl(0.07, 0.07, 1.1, 10), _t(Vector3(-0.21, 0.08, 0))], [_cyl(0.07, 0.07, 1.1, 10), _t(Vector3(0.74, 0.20, 0))],
			[_box(Vector3(1.05, 0.24, 0.14)), _t(Vector3(0.265, 0.66, 0), Vector3(0, 0, 7))]])
	return _m["beamed"]

static func turd() -> ArrayMesh:                         # the soft-serve swirl, 1.5 tall
	if not _m.has("turd"):
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var n := 72; var q := 10
		var ring := func(u: float) -> Array:
			var a := u * TAU * 3.15
			var rr := 0.44 * pow(1.0 - u, 0.8); var w := lerpf(0.30, 0.10, u) * (1.0 - smoothstep(0.93, 1.0, u) * 0.96) * smoothstep(-0.03, 0.05, u)
			var c := Vector3(cos(a) * rr, -0.46 + 1.12 * pow(u, 0.92), sin(a) * rr)
			var out := Vector3(cos(a), 0.0, sin(a)); var up := Vector3.UP
			var o: Array = []
			for k in q + 1:
				var b := TAU * float(k) / float(q)
				o.append(c + (out * cos(b) + up * sin(b) * 0.92) * w)
			return o
		for i in n:
			var A: Array = ring.call(float(i) / float(n)); var B: Array = ring.call(float(i + 1) / float(n))
			for k in q:
				for v in [A[k], B[k], B[k + 1], A[k], B[k + 1], A[k + 1]]: st.add_vertex(v)
		st.index(); st.generate_normals()
		_m["turd"] = st.commit()
	return _m["turd"]

static func disc() -> ArrayMesh:                         # vinyl record with a fat label
	if not _m.has("disc"):
		_m["disc"] = _merge([[_cyl(0.72, 0.72, 0.09, 30), _t(Vector3.ZERO)], [_tor(0.66, 0.80, 30, 8), _t(Vector3.ZERO)], [_cyl(0.26, 0.26, 0.16, 20), _t(Vector3.ZERO)]])
	return _m["disc"]

# Jeff's heart: flesh, not machinery (art/jeff_heart.glb, tools/pillar_heart/build_heart.py). UV = ventricle and atrium weight.
# beat = ventricles 0..1, pre = atria (a moment earlier), crush = the fist closing
const HEART := """shader_type spatial;
render_mode unshaded, shadows_disabled;
uniform sampler2D nz : repeat_enable, filter_linear;
uniform float beat = 0.0;
uniform float pre = 0.0;
uniform float crush = 0.0;
uniform float glow = 0.0;
uniform float hit = 0.0;
varying vec3 op;
varying vec3 on;
void vertex() {
	op = VERTEX; on = NORMAL;
	vec3 p = VERTEX;
	vec3 ax = vec3(mix(0.36, -0.02, smoothstep(-1.0, 0.3, op.y)), op.y, 0.06);      // swells about its own axis, vessels and all
	p += (p - ax) * 0.20 * beat * UV.x;
	vec3 ac = op.x < 0.0 ? vec3(-0.52, 0.38, 0.06) : vec3(0.46, 0.45, -0.12);
	p += (p - ac) * 0.24 * pre * UV.y;
	float tw = beat * UV.x * 0.16 * smoothstep(0.4, -1.0, op.y);
	p.xz = mat2(vec2(cos(tw), sin(tw)), vec2(-sin(tw), cos(tw))) * p.xz;
	p.y += 0.07 * beat * smoothstep(-0.2, -1.0, op.y);
	float band = exp(-pow((op.y + 0.12) / 0.42, 2.0));
	float fing = 0.5 + 0.5 * sin(op.y * 17.0);
	p = ax + (p - ax) * (1.0 + crush * (0.34 * (1.0 - band) - band * (0.52 - 0.16 * fing)));
	p.y += crush * 0.16 * (op.y + 0.12);
	VERTEX = p;
}
float n3(vec3 p, vec3 w) { return texture(nz, p.yz).r * w.x + texture(nz, p.xz).r * w.y + texture(nz, p.xy).r * w.z; }
void fragment() {
	vec3 w = abs(normalize(on)); w = w * w; w /= w.x + w.y + w.z;
	vec3 q = vec3(op.x + 0.55 * op.y, op.y * 0.35 - 0.2 * op.x, op.z);      // muscle fibres wind round towards the tip
	float m = n3(op * 0.35, w); float f = n3(q * vec3(1.5, 0.8, 1.5), w);
	vec3 n = normalize(NORMAL + (vec3(dFdx(f), dFdy(f), 0.0) * -2.2));
	vec3 v = normalize(VIEW);
	vec3 base = COLOR.rgb * (0.55 + 0.45 * m + 0.60 * f);
	float key = dot(n, normalize(vec3(-0.45, 0.70, 0.62))); float fill = dot(n, normalize(vec3(0.8, -0.1, 0.45)));
	float d = smoothstep(-0.35, 1.0, key);
	vec3 c = base * (vec3(0.20, 0.13, 0.17) + vec3(1.25, 1.12, 1.05) * d + vec3(0.30, 0.16, 0.30) * max(fill, 0.0));
	c += vec3(0.42, 0.02, 0.02) * base.r * smoothstep(0.55, 0.0, abs(key + 0.05));      // light bleeding through at the shadow's edge
	float wet = 0.35 + 0.65 * smoothstep(0.03, 0.20, COLOR.r);
	vec3 h1 = normalize(normalize(vec3(-0.45, 0.70, 0.62)) + v); vec3 h2 = normalize(normalize(vec3(0.75, 0.35, 0.40)) + v);
	c += vec3(1.0, 0.90, 0.86) * wet * (0.62 * pow(max(dot(n, h1), 0.0), 70.0) + 0.13 * pow(max(dot(n, h1), 0.0), 11.0) + 0.30 * pow(max(dot(n, h2), 0.0), 45.0));
	float fr = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 3.0);
	c += vec3(0.75, 0.22, 0.30) * fr * 0.45 * wet;
	c *= 1.0 + 0.28 * beat + 0.35 * glow;
	ALBEDO = c + vec3(hit);
}"""
static func heart() -> Mesh:                             # 2 units tall, faces +Z
	if not _m.has("heart"):
		var s := (load("res://art/jeff_heart.glb") as PackedScene).instantiate()
		_m["heart"] = (s.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D).mesh; s.free()
	return _m["heart"]
static func heart_mat() -> ShaderMaterial:
	var mt := sm(HEART); mt.set_shader_parameter("nz", noise_tex()); return mt

static func ring() -> ArrayMesh:                         # boost ring, lies flat, 1.75 radius, with four fins
	if not _m.has("ring"):
		var p: Array = [[_tor(1.62, 1.90, 44, 10), _t(Vector3.ZERO)], [_tor(1.38, 1.46, 40, 6), _t(Vector3(0, -0.10, 0))]]
		for k in 8:
			var a := TAU * float(k) / 8.0
			p.append([_box(Vector3(0.16, 0.42, 0.34)), _t(Vector3(sin(a) * 1.76, 0, cos(a) * 1.76), Vector3(0, rad_to_deg(a), 0))])
		_m["ring"] = _merge(p)
	return _m["ring"]

static func sector(r0: float, r1: float, half: float, h: float, seg := 6) -> ArrayMesh:      # slab of a ring centred on +Z; UV = (across 0..1, out 0..1)
	var k := "sec%.2f_%.2f_%.3f_%.2f" % [r0, r1, half, h]
	if not _m.has(k):
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var P := func(i: int, o: int, top: int) -> Vector3:
			var a := lerpf(-half, half, float(i) / float(seg)); var r := r0 if o == 0 else r1
			return Vector3(sin(a) * r, (0.5 if top == 1 else -0.5) * h, cos(a) * r)
		var quad := func(a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2) -> void:
			for e in [[a, ua], [b, ub], [c, uc], [a, ua], [c, uc], [d, ud]]:
				st.set_normal(n); st.set_uv(e[1]); st.add_vertex(e[0])
		for i in seg:
			var u0 := float(i) / float(seg); var u1 := float(i + 1) / float(seg)
			quad.call(P.call(i, 0, 1), P.call(i + 1, 0, 1), P.call(i + 1, 1, 1), P.call(i, 1, 1), Vector3.UP, Vector2(u0, 0), Vector2(u1, 0), Vector2(u1, 1), Vector2(u0, 1))
			quad.call(P.call(i, 1, 0), P.call(i + 1, 1, 0), P.call(i + 1, 0, 0), P.call(i, 0, 0), Vector3.DOWN, Vector2(u0, 1), Vector2(u1, 1), Vector2(u1, 0), Vector2(u0, 0))
			var a := lerpf(-half, half, (float(i) + 0.5) / float(seg)); var nn := Vector3(sin(a), 0, cos(a))
			quad.call(P.call(i, 1, 1), P.call(i + 1, 1, 1), P.call(i + 1, 1, 0), P.call(i, 1, 0), nn, Vector2(u0, 1), Vector2(u1, 1), Vector2(u1, 1), Vector2(u0, 1))
		_m[k] = st.commit()
	return _m[k]

# ---------------------------------------------------------------- materials
const HALO := """shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
instance uniform vec4 col : source_color = vec4(1.0);
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float g = pow(clamp(1.0 - r, 0.0, 1.0), 2.2);
	ALBEDO = col.rgb; ALPHA = g * col.a;
}"""
static func halo(parent: Node3D, size: float, col: Color) -> MeshInstance3D:
	if not _m.has("halo"):
		var q := QuadMesh.new(); q.size = Vector2.ONE; _m["halo"] = q; _m["halomt"] = sm(HALO)
	var qm: QuadMesh = _m["halo"]
	var mi := node(parent, qm if size == 1.0 else _halo_q(size), _m["halomt"])
	mi.set_instance_shader_parameter("col", col)
	return mi
static func _halo_q(s: float) -> QuadMesh:
	var k := "halo%.1f" % s
	if not _m.has(k):
		var q := QuadMesh.new(); q.size = Vector2(s, s); _m[k] = q
	return _m[k]

# the pillar: riveted plates, equaliser windows that play the song, chevrons running up, light seams. All from height and angle
const SHAFT := """shader_type spatial;
render_mode diffuse_lambert, specular_disabled;
uniform float beat = 0.0;
uniform float base = 0.0;
varying vec3 p;
varying vec3 wn;
float h1(vec2 q) { return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
void vertex() { p = VERTEX + vec3(0.0, base, 0.0); wn = NORMAL; }
void fragment() {
	float a = atan(p.x, p.z) / 6.2831853 + 0.5;
	float col = floor(a * 16.0); float cu = fract(a * 16.0);
	float fw = clamp(fwidth(p.y), 0.0001, 10.0); float near = 1.0 - smoothstep(0.03, 0.16, fw); float mid = 1.0 - smoothstep(0.12, 0.8, fw);
	float kind = mod(col, 4.0);                                          // 0 = equaliser, 2 = chevrons, 1 and 3 = armour plate
	// armour plate: 1.6 m plates in brick bond, bevelled, each its own shade, four rivets
	float row = floor(p.y / 1.6 + mod(col, 2.0) * 0.5); float rv = fract(p.y / 1.6 + mod(col, 2.0) * 0.5);
	vec2 e = vec2(min(cu, 1.0 - cu) * 1.77, min(rv, 1.0 - rv) * 1.6);
	float seam = smoothstep(0.02, 0.055, min(e.x, e.y));
	float bev = 1.0 - smoothstep(0.05, 0.14, min(e.x, e.y));
	float id = h1(vec2(col, row));
	vec2 rp = abs(vec2(cu - 0.5, rv - 0.5)) * vec2(1.77, 1.6) - vec2(0.68, 0.60);
	float riv = 1.0 - smoothstep(0.045, 0.065, length(rp));
	vec3 metal = mix(vec3(0.10, 0.13, 0.26), vec3(0.24, 0.17, 0.42), id) * (0.75 + 0.5 * h1(vec2(row, col + 7.0)));
	float brush = 0.92 + 0.08 * sin(p.y * 190.0 + id * 40.0) * near;
	// a studio reflection that slides with the camera
	vec3 n = normalize(NORMAL); vec3 v = normalize(VIEW); vec3 rr = reflect(-v, n); vec3 rw = (INV_VIEW_MATRIX * vec4(rr, 0.0)).xyz;
	float strip = smoothstep(0.52, 0.62, abs(rr.x)) * (1.0 - smoothstep(0.76, 0.86, abs(rr.x)));
	float fr = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 3.0);
	vec3 env = mix(vec3(0.65, 0.28, 0.30), vec3(0.22, 0.32, 0.85), smoothstep(-0.2, 0.8, rw.y)) * 0.55 + vec3(1.0, 0.95, 0.9) * strip * 0.8;
	vec3 em = env * (metal * 1.6 + 0.10 + 0.55 * fr) * brush * mix(1.0, seam, mid) * (0.75 + 0.45 * id);
	em += metal * bev * 0.55 * mid * step(e.y, e.x) * step(0.5, rv);     // lit top bevel
	em = mix(em, env * 0.9 + 0.10, riv * near);
	vec3 alb = metal * mix(1.0, seam, mid);
	if (kind == 0.0) {                                                   // LED equaliser: 4 m columns of cells that jump on the beat
		float cy = p.y / 4.0; float cell = floor(cy); float f = fract(cy);
		float band = floor(cu * 5.0); float lv = 0.30 + 0.62 * h1(vec2(band + col * 5.0, floor(beat))) * exp(-fract(beat) * 1.3) + 0.12 * sin(beat * 6.28 + band + cell);
		vec2 g = vec2(fract(cu * 5.0), fract(f * 16.0)); float led = smoothstep(0.12, 0.2, min(g.x, 1.0 - g.x)) * smoothstep(0.12, 0.22, min(g.y, 1.0 - g.y));
		led = mix(0.6, led, near);
		float on = step(f, lv); vec3 c = mix(vec3(0.15, 0.85, 1.0), vec3(1.0, 0.22, 0.68), smoothstep(0.15, 0.6, f)); c = mix(c, vec3(1.0, 0.86, 0.25), smoothstep(0.65, 0.85, f));
		alb = vec3(0.01); em = (c * (on * 0.95 + 0.05)) * led + vec3(1.0) * fr * 0.10;
		em *= smoothstep(0.03, 0.07, min(cu, 1.0 - cu));
	} else if (kind == 2.0) {                                            // chevrons run up the shaft
		float ch = fract((p.y - abs(cu - 0.5) * 1.6) / 2.4 - beat * 0.25);
		float on = smoothstep(0.02, 0.06, ch) * (1.0 - smoothstep(0.30, 0.36, ch)) * smoothstep(0.10, 0.14, min(cu, 1.0 - cu));
		float run = pow(0.5 + 0.5 * cos(6.2831853 * (p.y / 24.0 - beat * 0.25)), 6.0);
		em = em * 0.5 + mix(vec3(1.0, 0.62, 0.12), vec3(1.0, 0.95, 0.7), run) * on * (0.30 + 0.95 * run) * mix(0.45, 1.0, mid);
		alb *= 0.5;
	}
	float ln = 1.0 - smoothstep(0.012, 0.03, min(cu, 1.0 - cu));          // light seams between the columns
	em += (kind == 1.0 ? vec3(1.0, 0.25, 0.65) : vec3(0.2, 0.75, 1.0)) * ln * (0.35 + 0.65 * exp(-fract(beat) * 2.5)) * mid;
	ALBEDO = alb; EMISSION = em;
}"""

# mirror-tile wall across the shaft: hazard rim, cracks as it takes punches
const WALL := """shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled;
uniform float crack = 0.0;
uniform float hit = 0.0;
uniform float beat = 0.0;
uniform float seed = 0.0;
float h1(vec2 q) { return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
void fragment() {
	vec2 q = vec2((UV.x - 0.5) * mix(2.4, 10.0, UV.y), UV.y * 15.0);
	vec2 c = floor(q / 0.9); vec2 g = fract(q / 0.9); float id = h1(c + seed);
	vec3 n = normalize(NORMAL + vec3(h1(c + 3.0) - 0.5, h1(c + 5.0) - 0.5, 0.0) * 0.55); vec3 r = reflect(-normalize(VIEW), n);
	float sp = pow(clamp(0.5 + 0.5 * sin(r.x * 9.0 + r.y * 13.0 + id * 6.28), 0.0, 1.0), 5.0);
	vec3 tile = mix(vec3(0.16, 0.10, 0.34), vec3(0.95, 0.35, 0.75), id * 0.55) + vec3(0.7, 0.85, 1.0) * sp * 0.9;
	tile *= smoothstep(0.03, 0.10, min(min(g.x, 1.0 - g.x), min(g.y, 1.0 - g.y)));
	float ed = min(min(UV.x, 1.0 - UV.x) * mix(2.4, 10.0, UV.y), min(UV.y, 1.0 - UV.y) * 15.0);
	float hz = step(0.5, fract((q.x + q.y) * 0.55 - beat * 0.5));
	vec3 rim = mix(vec3(0.05, 0.03, 0.05), vec3(1.0, 0.78, 0.10), hz);
	vec3 o = mix(rim, tile, smoothstep(0.50, 0.56, ed));
	if (crack > 0.0) {                                                    // Voronoi-ish cracks from where the fist lands
		vec2 w = vec2(q.x, q.y - 11.8); float ang = atan(w.y, w.x); float rad = length(w);
		float k = abs(fract(ang * 1.75 + h1(vec2(floor(rad * 0.8), seed)) * 1.5) - 0.5); float rg = abs(fract(rad * 0.7 + 0.12 * sin(ang * 5.0)) - 0.5);
		float ln = 1.0 - smoothstep(0.02, 0.07, min(k * rad * 0.35, rg * 0.9));
		o = mix(o, vec3(1.0, 1.0, 1.0), ln * step(rad, 1.5 + 5.0 * crack) * 0.95);
	}
	ALBEDO = o + hit * vec3(1.0, 0.8, 0.9);
}"""

# light beams that hurt: white core, coloured glow, crawling noise. Cylinder with UV.y along it
const BEAM := """shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
instance uniform vec4 col : source_color = vec4(1.0, 0.3, 0.7, 1.0);
void fragment() {
	float e = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float core = smoothstep(0.80, 0.97, e); float gl = pow(e, 2.0);
	float fl = 0.82 + 0.18 * sin(UV.y * 90.0 - TIME * 38.0) * sin(UV.y * 23.0 + TIME * 17.0);
	float end = smoothstep(0.0, 0.04, UV.y) ;
	ALBEDO = mix(col.rgb, vec3(1.0), core * 0.9);
	ALPHA = clamp(gl * 0.75 * fl + core * 0.8, 0.0, 1.0) * col.a;
}"""

# the sky of the climb: a tunnel of aurora ribbons and stars winding up to the stage (seen from inside, one draw call)
const VORTEX := """shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
uniform vec3 lo : source_color = vec3(1.0, 0.4, 0.5);
uniform vec3 mid : source_color = vec3(0.4, 0.1, 0.6);
uniform vec3 hi : source_color = vec3(0.05, 0.03, 0.2);
uniform float climb = 0.0;
uniform float beat = 0.0;
uniform float rush = 0.0;
uniform float alpha = 1.0;
uniform sampler2D nz : repeat_enable, filter_linear;
float h1(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
float vn(vec2 p) { return texture(nz, p).r; }            // 16 x 16 cells, tiles
void fragment() {
	float v = 1.0 - UV.y; float y = v * 9.0 + climb * 0.022;
	float u = fract(UV.x + v * 0.55 + TIME * 0.006);
	float n = vn(vec2(u, y * 0.07 - TIME * 0.003)) * 0.6 + vn(vec2(u * 2.0, y * 0.16 + TIME * 0.005)) * 0.4;
	float rib = pow(smoothstep(0.38, 0.95, n), 1.5);
	float fine = 0.55 + 0.45 * vn(vec2(u * 10.0, y * 0.045 + TIME * 0.012));
	vec3 base = mix(lo, mid, smoothstep(0.0, 0.42, v)); base = mix(base, hi, smoothstep(0.38, 0.95, v));
	vec3 c = base * (0.70 + 0.45 * n) + mix(lo, vec3(0.35, 0.95, 1.0), smoothstep(0.3, 0.8, vn(vec2(u, y * 0.04 + 0.37)))) * rib * fine * (0.85 + 0.30 * exp(-fract(beat) * 3.0));
	vec2 g = vec2(u * 120.0, y * 16.0); vec2 id = vec2(mod(floor(g.x), 120.0), floor(g.y)); vec2 q = fract(g) - 0.5 - (vec2(h1(id), h1(id + 7.0)) - 0.5) * 0.6;
	float st = step(0.80, h1(id + 3.0)); q.y *= mix(1.0, 0.18, rush);
	c += vec3(1.0, 0.92, 0.98) * st * smoothstep(0.13, 0.0, length(q)) * (0.6 + 0.4 * sin(TIME * 4.0 + h1(id) * 40.0)) * smoothstep(0.1, 0.4, v) * (1.0 + rush);
	ALBEDO = c; ALPHA = alpha * smoothstep(0.0, 0.10, v) * (1.0 - smoothstep(0.93, 1.0, v));
}"""

# dance-floor lane: fills outward while it arms, burns when it goes off
const LANE := """shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
uniform float arm = 0.0;
uniform float fire = 0.0;
void fragment() {
	float ed = min(UV.x, 1.0 - UV.x);
	float edge = 1.0 - smoothstep(0.02, 0.07, ed);
	float fill = step(UV.y, arm); float front = exp(-pow((UV.y - arm) * 14.0, 2.0));
	float bars = step(0.5, fract(UV.y * 9.0 - TIME * 3.0 + abs(UV.x - 0.5) * 1.6));
	vec3 c = mix(vec3(1.0, 0.72, 0.10), vec3(1.0, 0.10, 0.22), arm);
	float a = arm > 0.0 ? 0.10 + fill * (0.22 + 0.22 * bars) + front * 0.8 + edge * 0.8 : 0.0;
	ALBEDO = mix(c, vec3(1.0, 0.95, 0.8), fire);
	ALPHA = clamp(a + fire, 0.0, 1.0);
}"""
const CURTAIN := """shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, fog_disabled, cull_disabled;
uniform float fire = 0.0;
varying float y;
void vertex() { y = UV.y; }
void fragment() {
	float up = 1.0 - y;
	float n = 0.5 + 0.5 * sin(UV.x * 60.0 + TIME * 30.0) * sin(UV.x * 23.0 - TIME * 19.0 + up * 8.0);
	ALBEDO = mix(vec3(1.0, 0.25, 0.75), vec3(1.0, 0.95, 0.6), pow(1.0 - up, 2.0));
	ALPHA = fire * pow(1.0 - up, 1.4) * (0.35 + 0.65 * n);
}"""

# hard-light bars of the sound cage
const CAGE := """shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
uniform float beat = 0.0;
uniform float hit = 0.0;
varying float wy;
void vertex() { wy = (MODEL_MATRIX * vec4(VERTEX, 1.0)).y; }
void fragment() {
	float e = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float run = pow(0.5 + 0.5 * sin(wy * 5.0 - beat * 6.2831853), 4.0);
	ALBEDO = mix(vec3(1.0, 0.25, 0.85), vec3(0.8, 0.95, 1.0), run * 0.7 + hit);
	ALPHA = clamp(pow(e, 1.6) * (0.38 + 0.55 * run + hit), 0.0, 1.0);
}"""

# speaker front (UV of a cap or box face): grille, cone that kicks, light ring
const SPEAKER := """shader_type spatial;
render_mode unshaded, shadows_disabled;
uniform float beat = 0.0;
uniform float hp = 1.0;
uniform float hit = 0.0;
uniform vec3 col : source_color = vec3(1.0, 0.3, 0.8);
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float r = length(q); float k = exp(-fract(beat) * 4.0);
	float cone = smoothstep(0.86, 0.80, r); float a = atan(q.y, q.x);
	float lit = 0.10 + 0.35 * clamp(dot(normalize(q + 0.001), vec2(-0.6, -0.8)), 0.0, 1.0) * smoothstep(0.1, 0.7, r);
	vec3 c = vec3(0.10, 0.09, 0.15) + vec3(0.35, 0.33, 0.5) * lit * (0.8 + 0.2 * sin(r * 60.0));
	float cap = 1.0 - smoothstep(0.26 + 0.05 * k, 0.29 + 0.05 * k, r);
	c = mix(c, vec3(0.55, 0.55, 0.75) * (0.4 + 0.9 * clamp(0.6 - q.y - q.x, 0.0, 1.0)), cap);
	float ring = smoothstep(0.80, 0.83, r) * (1.0 - smoothstep(0.93, 0.96, r));
	float life = step(fract(a / 6.2831853 + 0.25), hp);
	vec3 o = mix(vec3(0.05, 0.04, 0.08), c, cone) + col * ring * (0.15 + 1.1 * life) * (0.7 + 0.5 * k);
	ALBEDO = o + hit;
}"""

static func beam(parent: Node3D, r: float, l: float, col: Color, seg := 14) -> MeshInstance3D:      # along Y, centred
	if not _m.has("beammt"): _m["beammt"] = sm(BEAM)
	var k := "beam%.2f_%.1f" % [r, l]
	if not _m.has(k): _m[k] = _cyl(r, r, l, seg, false)
	var mi := node(parent, _m[k], _m["beammt"]); mi.set_instance_shader_parameter("col", col)
	return mi

static func noise_tex() -> ImageTexture:                  # tiling value noise, baked once: cheap on a phone
	if _m.has("nz"): return _m["nz"]
	var r := RandomNumberGenerator.new(); r.seed = 11; var g: Array = []
	for i in 256: g.append(r.randf())
	var im := Image.create(128, 128, false, Image.FORMAT_L8)
	for y in 128:
		for x in 128:
			var i := x / 8; var j := y / 8; var fx := smoothstep(0.0, 1.0, float(x % 8) / 8.0); var fy := smoothstep(0.0, 1.0, float(y % 8) / 8.0)
			var v := lerpf(lerpf(g[j * 16 + i], g[j * 16 + (i + 1) % 16], fx), lerpf(g[((j + 1) % 16) * 16 + i], g[((j + 1) % 16) * 16 + (i + 1) % 16], fx), fy)
			im.set_pixel(x, y, Color(v, v, v))
	_m["nz"] = ImageTexture.create_from_image(im)
	return _m["nz"]

static func batch(parent: Node3D, mesh: Mesh, xf: Array, col: Array, mt: Material = null) -> MultiMeshInstance3D:      # one draw call for many; col = unshaded instance colours
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = not col.is_empty(); mm.mesh = mesh; mm.instance_count = xf.size()
	for i in xf.size():
		mm.set_instance_transform(i, xf[i])
		if not col.is_empty(): mm.set_instance_color(i, col[i])
	if mt == null:
		var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.vertex_color_use_as_albedo = true; m.vertex_color_is_srgb = true; mt = m
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = mt; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi
