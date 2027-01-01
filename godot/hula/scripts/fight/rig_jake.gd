extends Node3D
# Drives Jake's skeleton from the fight's shared poses (anim.gd), and everything he wears and holds: visor, console, controllers, guns.
const A = preload("res://scripts/fight/anim.gd")
const MID := 1.0
const K := 1.13                # his size next to the hero's numbers (leg length)
var model: Node3D
var ap: AnimationPlayer
const Gut = preload("res://scripts/jake_gut.gd")
const Grips = preload("res://scripts/fight/grips.gd")
var sk: Skeleton3D
var head: MeshInstance3D
var tilt: Node3D
var pts := {}
var solid: Array = []      # the other one's body while they are in a grab (grips.gd): his arms stay out of it
var grip := {}             # channel of a hand (18, 21) -> [world place it holds, how firmly 0..1]
var par := PackedInt32Array()
var H := PackedVector3Array()      # rest joint positions
var RB: Array = []                 # rest bases
var G: Array = []                  # current global transforms, skeleton space
var ix := {}
var bk := {}                       # back of each hand at rest
var props := {}                    # name -> Node3D (Visor, Console, PadL, PadR, GunL, GunR)
var tie := -1.0                   # the frame of his shoe tying (set by fighter.gd), -1 when he is not
var laces := 0.0                  # 0..1: both hands are on the front shoe
var bow := false                  # the bow stays on for as long as the speed does
var across := Vector3(.6, 0, .8)  # "sideways" on the shoe as it reads on screen
var lace_bits: Array = []         # the pieces of string
var straps := {}                   # side -> [loop round the wrist, cord to the controller]
var whip := 0.0                    # m of strap a controller is flung out on (moves with "whip"), which side, and which way
var whip_side := "R"
var whip_dir := 1.0
var hold := {"PadL": "", "PadR": "", "GunL": "", "GunR": "", "Visor": "", "Console": ""}      # where each prop is: "", "hand", "hang", "head", "front", "visor"
var led: Array = []                # the eyes outside the visor
var lit: Array = []                # the game on the sides that face him
var beam: MeshInstance3D           # the red line: where the next shot goes
var glow: Array = []               # the light that throws on his face
var hide_bones := {}               # props of the model that are put away: bone -> scale
var bs := {}
var shapes := {}                   # face shapes wanted now
var _sh := {}
var _ft := 0.0                      # face clock (chewing)
var jaw := 0.0
var fat := 0.0
var gut := 0.0                      # how fat he is to look at: follows Fighter.gut
var _lift := 0.0
static var made: Node3D            # his model with the belly shapes worked out, kept for the next time (0.3 s each)
var gut_shapes: Array = []         # Chili Run's belly, sag, thighs and face (jake_gut.gd) on this body
var _sw := {}                      # cloth springs
var _bv := 0.0
var _bp := 0.0
var _lv := Vector3.ZERO
var ins := 1.0                      # intro: 0 = console in his hands, 1 = in the visor's cradle
var wear := 1.0                     # intro: 0 = visor in his hands, 1 = on his face
var bag := 1.0                      # intro: 0 = what he is pulling out is still in the pouch
var carry := 1.0                    # intro: 0 = held by the pouch hand alone, 1 = by both
var flap := 0.0                     # the pouch lid, 1 = open
var lid: MeshInstance3D
var hole: MeshInstance3D
var _swing := Vector2.ZERO
var _swv := Vector2.ZERO

func build(L) -> void:
	beam = MeshInstance3D.new(); var bx := BoxMesh.new(); bx.size = Vector3(1, .035, .035); beam.mesh = bx; beam.material_override = L.arena.mat(Color(1, .1, .1), .3, 0, Color("ff2020"), 4.0); beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; beam.visible = false; beam.top_level = true; add_child(beam)
	tilt = Node3D.new(); tilt.position.y = MID; add_child(tilt)
	if made == null:
		made = (load("res://art/jake_model.glb") as PackedScene).instantiate(); var list := Gut.build(made, _find(made, "Skeleton3D") as Skeleton3D)
		for g in list: g[0] = made.get_path_to(g[0])
		made.set_meta("gut", list)
	model = made.duplicate(); model.position.y = -MID; tilt.add_child(model)
	for g in made.get_meta("gut"): var own: Array = g.duplicate(); own[0] = model.get_node(g[0]); gut_shapes.append(own)
	ap = _find(model, "AnimationPlayer") as AnimationPlayer; if ap: ap.active = false
	sk = _find(model, "Skeleton3D") as Skeleton3D
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.find_blend_shape_by_name("angry") >= 0:
			head = mi
			for i in mi.mesh.get_blend_shape_count(): bs[String(mi.mesh.get_blend_shape_name(i))] = i
		if String(mi.name) == "FX": mi.visible = false
	for i in sk.get_bone_count():
		var g := sk.get_bone_global_rest(i); ix[sk.get_bone_name(i)] = i; par.append(sk.get_bone_parent(i)); H.append(g.origin); RB.append(g.basis.orthonormalized()); G.append(g)
	for sd in ["l", "r"]:
		var up := (H[ix["index_01_" + sd]] - H[ix["hand_" + sd]]).cross(H[ix["pinky_01_" + sd]] - H[ix["hand_" + sd]]).normalized()
		bk[sd] = up if up.y > 0.0 else -up
	var kit := (load("res://art/fight/jake_fight_kit.glb") as PackedScene).instantiate()
	for q in [["Visor", "Visor"], ["Console", "Console"], ["PadL", "PadL"], ["PadR", "PadR"], ["GunL", "Gun"], ["GunR", "Gun"]]:
		var src := kit.find_child(q[1], true, false) as MeshInstance3D; var mi := MeshInstance3D.new(); mi.name = q[0]; mi.mesh = src.mesh; mi.visible = false; sk.add_child(mi); props[q[0]] = mi
	kit.free()
	var red := StandardMaterial3D.new(); red.albedo_color = Color("b52233"); red.roughness = .75
	for sd in ["l", "r"]:
		var loop := TorusMesh.new(); loop.inner_radius = .0275; loop.outer_radius = .0375; loop.rings = 24; loop.ring_segments = 8
		var cord := CylinderMesh.new(); cord.top_radius = .0042; cord.bottom_radius = .0042; cord.height = 1.0; cord.radial_segments = 6; cord.rings = 0
		var two := []
		for q in [loop, cord]:
			var mi := MeshInstance3D.new(); mi.mesh = q; mi.material_override = red; mi.visible = false; sk.add_child(mi); two.append(mi)
		straps[sd] = two
	var white := StandardMaterial3D.new(); white.albedo_color = Color("f4f1e8"); white.roughness = .7; white.emission_enabled = true; white.emission = Color("f4f1e8"); white.emission_energy_multiplier = .25
	for i in 34:      # his shoelaces
		var mi := MeshInstance3D.new(); mi.material_override = white; mi.visible = false; sk.add_child(mi); lace_bits.append(mi)
		var c := CylinderMesh.new(); c.top_radius = .0065; c.bottom_radius = .0065; c.height = 1.0; c.radial_segments = 6; c.rings = 0; mi.mesh = c
	for q in [[Vector3(.158, .013, .152), Color("a8905e")], [Vector3(.128, .007, .112), Color("120c08")]]:      # rounded: a lid and a dark mouth
		var bm := CylinderMesh.new(); bm.top_radius = .5; bm.bottom_radius = .5; bm.height = 1.0; bm.radial_segments = 24; bm.rings = 0; var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = .85
		var mi := MeshInstance3D.new(); mi.mesh = bm; mi.material_override = m; sk.add_child(mi)
		if lid == null: lid = mi
		else: hole = mi
	for q in [["Visor", 0.92], ["Console", 0.92], ["PadL", 1.1], ["PadR", 1.1], ["GunL", 1.25], ["GunR", 1.25]]: (props[q[0]] as Node3D).set_meta("k", q[1])
	var sh := Shader.new(); sh.code = "shader_type spatial;\nrender_mode unshaded;\nuniform sampler2D tex : source_color, filter_linear;\nuniform vec2 grid = vec2(1.0, 1.0);\nuniform vec2 cell = vec2(0.0, 0.0);\nuniform float on = 1.0;\nvoid fragment(){ float gl = on * (0.95 + 0.05 * sin(TIME * 47.0)); vec3 c = texture(tex, (clamp(UV, 0.0, 1.0) + cell) / grid).rgb; ALBEDO = mix(vec3(0.012, 0.013, 0.02), c * 1.3, gl); }"
	for nm in ["Console"]:      # the only thing with a screen; the Visor is just the straps that hold it
		var mi := props[nm] as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var m0 := mi.mesh.surface_get_material(s); var rn := String(m0.resource_name) if m0 else ""
			if rn in ["kit_led", "kit_game"]:
				var m := ShaderMaterial.new(); m.shader = sh; m.set_shader_parameter("tex", (m0 as BaseMaterial3D).albedo_texture); mi.set_surface_override_material(s, m)
				if rn == "kit_led": m.set_shader_parameter("grid", Vector2(4, 4)); led.append(m)
				else: lit.append(m)
		var l := OmniLight3D.new(); l.light_color = Color("7fd8ff"); l.omni_range = .24; l.omni_attenuation = 1.2; l.light_energy = 0.0; l.position = Vector3(0, -.012, -.04); mi.add_child(l); glow.append(l)
	for b in ["coat_b_1", "coat_b_2", "coat_l_1", "coat_l_2", "coat_r_1", "coat_r_2", "hair_front", "lanyard_1", "lanyard_2"]: _sw[b] = [Vector2.ZERO, Vector2.ZERO]

func _find(n: Node, c: String) -> Node:
	if n.is_class(c): return n
	for k in n.get_children():
		var r := _find(k, c)
		if r: return r
	return null

const LED := {"boot": 0, "angry": 1, "hurt": 2, "happy": 3, "aim": 4, "gg": 5, "fire": 6, "low": 7, "calm": 8, "blink": 9, "yell": 10, "shock": 11, "sad": 12, "smug": 13, "dizzy": 14}
func screen(n: String, on := 1.0) -> void:
	var i: int = LED.get(n, 1)
	for m in led: m.set_shader_parameter("cell", Vector2(i % 4, i / 4)); m.set_shader_parameter("on", on)
	game(on)
func game(on: float) -> void:      # the sides facing him; the intro lights these before the eyes come on
	for m in lit: m.set_shader_parameter("on", on)
	for l in glow: l.light_energy = .55 * on

static func fr(x: Vector3, y: Vector3) -> Basis:      # x along x, y as near as it can be
	x = x.normalized(); y = (y - x * y.dot(x)).normalized()
	return Basis(x, y, x.cross(y))

const FLIP := Basis(Vector3(-1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, -1))      # attached to the console the controllers face the way its screen does
func apply(a: PackedFloat32Array, dt: float, vel := Vector3.ZERO) -> void:
	if gut > 0.0:      # there is a belly in the way: he bends and squats less, and his feet and knees go out round it
		a = a.duplicate(); var less := 1.0 - .6 * gut
		if a[1] < 0.0: a[1] *= less
		for i in [3, 6, 9]: if a[i] > 0.0: a[i] *= less
		a[24] += .08 * gut; a[27] += .08 * gut; a[38] += .45 * gut; a[39] += .45 * gut
	var push := 0.0      # a raised thigh carries the belly
	tilt.basis = Basis.from_euler(Vector3(a[15], a[16], a[17]), EULER_ORDER_YXZ)
	var sy := clampf(a[41], 0.6, 1.5); tilt.scale = Vector3(1.0 / sqrt(sy), sy, 1.0 / sqrt(sy)); tilt.position.y = MID * sy + a[42]
	var Q := {}      # bone -> turn away from rest (skeleton space); the others ride their parent
	var S := {}      # bone -> scale
	var off := {}
	var pb := A.eul(a, 3); Q["pelvis"] = pb; off["pelvis"] = A.v3(a, 0) * K
	var sp := A.eul(a, 6, 0.5); Q["spine_01"] = pb * sp; Q["spine_02"] = pb * sp * sp; var cb := pb * sp * sp * A.eul(a, 9); Q["spine_03"] = cb
	var want := A.eul(a, 12); var rel := want.get_rotation_quaternion().slerp((cb.inverse() * want).get_rotation_quaternion(), clampf(a[40], 0.0, 1.0))
	var ang := rel.get_angle(); if ang > PI: ang -= TAU
	if absf(ang) > 1.3: rel = Quaternion(rel.get_axis(), clampf(ang, -1.3, 1.3))
	Q["neck_01"] = cb * Basis(Quaternion.IDENTITY.slerp(rel, 0.4)); Q["head"] = cb * Basis(rel)
	Q["jaw"] = (Q["head"] as Basis) * Basis(Vector3.RIGHT, jaw)
	_solve(Q, off, S)
	for q in [[1.0, "l", 18, 24, 0], [-1.0, "r", 21, 27, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[4]
		var th: int = ix["thigh_" + sd]; var cf: int = ix["calf_" + sd]; var ft: int = ix["foot_" + sd]
		var lf := A.v3(a, q[3]) * K; var tgt := Vector3(H[ft].x + s * (lf.x + 0.03), H[ft].y + lf.y, H[ft].z + lf.z)
		var yw: float = (a[38 + o] + 0.18) * s; var pole := Vector3(sin(yw) + s * 0.14, 0.0, cos(yw))
		var hp: Vector3 = (G[th] as Transform3D).origin
		var r := A.reach(hp, tgt, H[cf].distance_to(H[th]), H[ft].distance_to(H[cf]), pole); var u := (tgt - hp).normalized(); var pl := (pole - u * pole.dot(u)).normalized(); var b0 := Vector3(s * 0.10, 0, 1)
		push = maxf(push, (pb.inverse() * (r[2] as Vector3)).z)
		Q["thigh_" + sd] = fr(r[2], pl) * fr(H[cf] - H[th], b0).transposed(); Q["calf_" + sd] = fr(r[3], pl) * fr(H[ft] - H[cf], b0).transposed()
		Q["foot_" + sd] = Basis(Vector3.UP, yw - 0.18 * s) * Basis(Vector3.RIGHT, a[36 + o]); Q["ball_" + sd] = (Q["foot_" + sd] as Basis) * Basis(Vector3.RIGHT, -clampf(a[36 + o], 0.0, 0.8) * 0.8 if lf.y < 0.14 else 0.1)
		# arm
		var hv := A.v3(a, q[2]); hv.x *= s
		Q["clavicle_" + sd] = cb * Basis(Vector3(0, 0, 1), s * clampf(hv.y * 0.30 + 0.05, -0.04, 0.4)) * Basis(Vector3.UP, -s * clampf(hv.z * 0.2, -0.2, 0.22))
	_solve(Q, off, S)
	_lift = lerpf(_lift, clampf(push * 1.25, 0.0, 1.0), clampf(dt * 14.0, 0.0, 1.0))
	for q in [[1.0, "l", 18, 0], [-1.0, "r", 21, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[3]
		var hv := A.v3(a, q[2]); hv.x *= s
		var ua: int = ix["upperarm_" + sd]; var la: int = ix["lowerarm_" + sd]; var ha: int = ix["hand_" + sd]
		var d0 := H[la] - H[ua]; var d1 := H[ha] - H[la]; var l1 := d0.length(); var l2 := d1.length(); var h0: Vector3 = (G[ua] as Transform3D).origin
		if grip.has(q[2]): hv = hv.lerp((sk.global_transform.affine_inverse() * (grip[q[2]][0] as Vector3) - h0) / (l1 + l2), grip[q[2]][1])
		if laces > 0.0:      # to the laces themselves, whatever his size and however much belly is in the way
			var shoe := knot(_front()) + _lace_hand("l" if s > 0.0 else "r") + Vector3(0, .02, .1)
			var wrist: Vector3 = shoe + (h0 - shoe).normalized() * (H[ix["middle_01_" + sd]] - H[ha]).length()      # the knuckles land on it
			hv = hv.lerp((wrist - h0) / (l1 + l2), laces)
		var ep := A.elbow(a[30 + o], s); var r: Array = A.reach(h0, h0 + hv * (l1 + l2), l1, l2, ep)
		if not solid.is_empty():      # the arm goes round the other one's body
			var g0 := sk.global_transform; var gb := g0.basis.inverse(); var len: float = (H[ix["middle_01_" + sd]] - H[ha]).length()
			for it in 6:
				var fd: Vector3 = r[3]
				if grip.has(q[2]): fd = Grips.wrist(fd, gb * (grip[q[2]][2] as Vector3), grip[q[2]][1]) * fd
				var w: Vector3 = r[1]; var e: Vector3 = r[0]; var tip: float = len + .09 * (1.0 - .6 * clampf(a[34 + o], 0.0, 1.0))
				var out := Grips.push(solid, [[g0 * w, .045], [g0 * w.lerp(e, .33), .05], [g0 * w.lerp(e, .66), .055], [g0 * (w + fd * len), .045], [g0 * (w + fd * tip), .035]])
				if out.length() < .003: break
				hv += gb * out / (l1 + l2); r = A.reach(h0, h0 + hv * (l1 + l2), l1, l2, ep)
		var hin: Vector3 = (r[4] as Vector3)      # the elbow's hinge; at rest it is the normal of his bent arm
		var hin0 := d0.cross(d1).normalized(); var flip := -1.0
		hin *= flip
		Q["upperarm_" + sd] = fr(r[2], hin) * fr(d0, hin0).transposed(); Q["lowerarm_" + sd] = fr(r[3], hin) * fr(d1, hin0).transposed()
		var d2 := H[ix["middle_01_" + sd]] - H[ha]; var back: Vector3 = bk[sd]
		var tw: float = a[32 + o] * PI * 0.5 * s
		var f: Vector3 = r[3]; var outw: Vector3 = -hin * s      # palm in, thumb up: the back of the hand looks outward, along the hinge
		var bh := outw.rotated(f, tw)
		if grip.has(q[2]): var wq: Quaternion = Grips.wrist(f, sk.global_transform.basis.inverse() * (grip[q[2]][2] as Vector3), grip[q[2]][1]); f = wq * f; bh = wq * bh
		var hb := fr(f, bh) * fr(d2, back).transposed()
		Q["hand_" + sd] = hb
		var half := ((Q["lowerarm_" + sd] as Basis).get_rotation_quaternion()).slerp(hb.get_rotation_quaternion(), 0.5)
		Q["forearm_twist_" + sd] = Basis(_twist_only(Q["lowerarm_" + sd], Basis(half), d1.normalized()))
		var g: float = clampf(a[34 + o], 0.0, 1.0)
		for fn in ["thumb", "index", "middle", "ring", "pinky"]:
			var acc := hb; var gg := g
			if fn == "index" and hold["Gun" + sd.to_upper()] == "hand": gg = 0.45
			for jn in 3:
				var bi: int = ix["%s_0%d_%s" % [fn, jn + 1, sd]]
				var nx: Vector3 = H[ix["%s_0%d_%s" % [fn, jn + 2, sd]]] - H[bi] if jn < 2 else H[bi] - H[ix["%s_0%d_%s" % [fn, jn, sd]]]
				var axs := nx.cross(-back) if fn != "thumb" else nx.cross((H[ix["pinky_01_" + sd]] - H[ix["thumb_01_" + sd]]).normalized() - back * 0.8)
				acc = acc * Basis(axs.normalized(), deg_to_rad(([76, 88, 56] if fn != "thumb" else [16, 34, 46])[jn] * gg)); Q["%s_0%d_%s" % [fn, jn + 1, sd]] = acc
	_cloth(Q, off, S, dt, vel, a)
	for b in hide_bones: S[b] = maxf(float(hide_bones[b]), 0.001)
	_solve(Q, off, S)
	for i in par.size():
		var p := par[i]; var t: Transform3D = G[i] if p < 0 else (G[p] as Transform3D).affine_inverse() * (G[i] as Transform3D)
		sk.set_bone_pose(i, t)
	_props(dt, vel); _face(dt); _points()

func _twist_only(base: Basis, to: Basis, ax: Vector3) -> Basis:      # the part of the wrist's turn that is about the forearm
	var q := (base.inverse() * to).get_rotation_quaternion(); var p := ax * Vector3(q.x, q.y, q.z).dot(ax); var t := Quaternion(p.x, p.y, p.z, q.w)
	return base * Basis(t.normalized()) if t.length() > 0.001 else base

func _solve(Q: Dictionary, off: Dictionary, S: Dictionary) -> void:
	var D: Array = []; D.resize(par.size())
	for i in par.size():
		var n := sk.get_bone_name(i); var p := par[i]; var d: Basis; var x: Vector3
		if p < 0: d = Q.get(n, Basis.IDENTITY); x = H[i] + (off.get(n, Vector3.ZERO) as Vector3)
		else: d = Q[n] if Q.has(n) else D[p]; x = (G[p] as Transform3D).origin + (D[p] as Basis) * (H[i] - H[p] + (off.get(n, Vector3.ZERO) as Vector3))
		D[i] = d
		var b: Basis = d * (RB[i] as Basis)
		if S.has(n): b = b.scaled_local(S[n] if S[n] is Vector3 else Vector3.ONE * float(S[n]))
		G[i] = Transform3D(b, x)

# belly, coat tails, fringe and straps lag behind him
func _cloth(Q: Dictionary, off: Dictionary, S: Dictionary, dt: float, vel: Vector3, a: PackedFloat32Array) -> void:
	var st := clampf(dt, 0.001, 0.05) / 3.0; var pel: Basis = Q["pelvis"]
	var v := (pel.inverse() * vel).limit_length(13.0)
	var acc := (vel - _lv) / maxf(dt, 0.004); _lv = vel
	for b in _sw:
		var up: bool = b == "hair_front"; var k := 1.0 if String(b).ends_with("_1") else 0.75
		var tg := Vector2(clampf(v.z * 0.085, -0.25, 1.15) * k, clampf(-v.x * 0.05, -0.4, 0.4)) + Vector2(clampf(-v.y * 0.055, -0.2, 0.9), 0.0) * k
		if String(b).begins_with("coat_l") or String(b).begins_with("coat_r"):
			tg.x = clampf(tg.x, -0.9, 0.25) if false else tg.x * 0.55; tg.y += (0.12 + absf(v.y) * 0.02) * (1.0 if "_l_" in b else -1.0)
			var lift: float = maxf(a[24 + 2 + (0 if "_l_" in b else 3)], 0.0) + maxf(a[24 + 1 + (0 if "_l_" in b else 3)], 0.0)      # a raised thigh pushes the front tail up
			tg.x -= minf(lift * 0.9, 1.0)
		if up: tg = Vector2(-v.z * 0.03 - v.y * 0.02, 0.0)
		var q: Array = _sw[b]; var x: Vector2 = q[0]; var y: Vector2 = q[1]
		for _i in 3: y += ((tg - x) * (170.0 if not up else 300.0) - y * 11.0) * st; x += y * st
		q[0] = x; q[1] = y
		var pr := sk.get_bone_name(par[ix[b]]); var base: Basis = Q.get(pr, pel)
		Q[b] = base * Basis(Vector3.RIGHT, x.x) * Basis(Vector3(0, 0, 1), x.y)
	for _i in 3: _bv += (-_bp * 420.0 - _bv * 9.0 - clampf(acc.y, -90.0, 90.0) * 0.11) * st; _bp += _bv * st
	_bp = clampf(_bp, -0.16, 0.16)
	var f := fat
	S["belly"] = Vector3(1.0 + 1.3 * f - _bp * 0.4, 1.0 + 1.45 * f + _bp * 0.5, 1.0 + 1.2 * f + _bp); off["belly"] = Vector3(0, -0.04 * f + _bp * 0.09, 0.17 * f)
	for b in ["glute_l", "glute_r", "pec_l", "pec_r"]: S[b] = 1.0 + 0.5 * f + 0.25 * gut + _bp * 0.3 * (1.0 + gut)

func _hand(sd: String) -> Array:      # fist centre, finger direction, back of hand, thumb side
	var hi: int = ix["hand_" + sd]; var g: Transform3D = G[hi]; var D := g.basis * (RB[hi] as Basis).transposed()
	var d2 := (H[ix["middle_01_" + sd]] - H[hi]); var f := (D * d2).normalized(); var b := (D * (bk[sd] as Vector3)).normalized()
	var th := D * (H[ix["index_01_" + sd]] - H[ix["pinky_01_" + sd]]); th = (th - f * th.dot(f)).normalized()
	return [g.origin + f * d2.length() * 0.92 - b * 0.036, f, b, th]

func _props(dt: float, vel: Vector3) -> void:
	var hg: Transform3D = G[ix["head"]]; var HD := hg.basis * (RB[ix["head"]] as Basis).transposed()
	var eye := (H[ix["eye_l"]] + H[ix["eye_r"]]) * 0.5
	var face_t := Transform3D(HD, hg.origin + HD * (eye - H[ix["head"]] + Vector3(0, 0.004, 0.045)))
	var hl := _hand("l"); var hr := _hand("r")
	var front := Transform3D.IDENTITY; var up := (hl[3] + hr[3] as Vector3).normalized(); var ax := (hl[0] - hr[0] as Vector3).normalized(); if ax.length() < 0.5: ax = Vector3.RIGHT
	up = (up - ax * up.dot(ax)).normalized(); front = Transform3D(Basis(ax, up, ax.cross(up)), ((hl[0] as Vector3) + (hr[0] as Vector3)) * 0.5)
	if carry < 1.0: front = Transform3D(Basis.IDENTITY, (hl[0] as Vector3) + Vector3(0, .07, .02)).interpolate_with(front.orthonormalized(), carry)
	# the pouch on his left hip: its lid, the dark inside, and where things come from
	var fb: int = ix["prop_fanny_pack"]; var PD := (G[fb] as Transform3D).basis * (RB[fb] as Basis).transposed()
	var at := func(q: Vector3) -> Vector3: return (G[fb] as Transform3D).origin + PD * (q - H[fb])
	var lb := PD.orthonormalized() * Basis(Vector3.RIGHT, .19 - flap * 2.0)      # the top of the bag falls away to the front
	lid.transform = Transform3D(lb * Basis.from_scale(Vector3(.158, .013, .152)), (at.call(Vector3(.217, .966, .055)) as Vector3) + lb * Vector3(0, 0, .076))
	hole.visible = flap > .05; hole.transform = Transform3D(PD.orthonormalized() * Basis(Vector3.RIGHT, .19) * Basis.from_scale(Vector3(.128, .007, .112)), at.call(Vector3(.217, .954, .128)))
	# a controller let go of swings from its wrist strap
	_swv += ((Vector2(-vel.z, vel.x) * 0.10 - _swing) * 90.0 - _swv * 5.0) * clampf(dt, 0.0, 0.033); _swing = (_swing + _swv * clampf(dt, 0.0, 0.033)).limit_length(1.4)
	for n in props:
		var mi := props[n] as MeshInstance3D; var w: String = hold.get(n, ""); mi.visible = w != ""
		if w == "": continue
		var k: float = mi.get_meta("k"); var t := Transform3D.IDENTITY; var hh: Array = hl if String(n).ends_with("L") else hr
		match w:
			"hand":
				if String(n).begins_with("Pad"): t = _grip("l" if String(n).ends_with("L") else "r")
				elif String(n).begins_with("Gun"): t = Transform3D(Basis((hh[3] as Vector3).cross(hh[1]).normalized(), hh[3], hh[1]), hh[0])
				else: t = front
			"hang": t = Transform3D(Basis(Vector3.RIGHT, _swing.x) * Basis(Vector3(0, 0, 1), PI + _swing.y), (hh[0] as Vector3) - (hh[1] as Vector3) * 0.10); t.origin += t.basis.y * 0.20
			"whip":      # flung straight out ahead on its strap, heel towards his wrist
				var WB := sk.global_transform.basis; var ahead := (WB.orthonormalized().inverse() * Vector3(whip_dir, 0.0, 0.0)).normalized(); var across := ahead.cross(Vector3.UP if absf(ahead.y) < .9 else Vector3.RIGHT).normalized()
				t = Transform3D(Basis(across, ahead, across.cross(ahead)), (G[ix["hand_" + ("l" if String(n).ends_with("L") else "r")]] as Transform3D).origin + ahead * ((whip + .1) / WB.get_scale().x)); k *= 1.35
			"behind": t = Transform3D(Basis(Vector3(0, 0, 1), PI * .75), (hh[0] as Vector3) + HD * Vector3(-.07, -.03, -.16))      # that hand is on top of his head: its pad hangs round the back
			"head": t = face_t * Transform3D(Basis.IDENTITY, Vector3(0, .002, .066)) if n == "Console" else face_t
			"headL": t = face_t * Transform3D(FLIP, Vector3(0.128, 0.002, 0.066))
			"headR": t = face_t * Transform3D(FLIP, Vector3(-0.128, 0.002, 0.066))
			"front": t = front
			"frontL": t = front * Transform3D(FLIP, Vector3(0.128, 0.0, 0.0))
			"frontR": t = front * Transform3D(FLIP, Vector3(-0.128, 0.0, 0.0))
		if w.begins_with("front"):      # held out in front of him: the visor on its way to his face, the console and its controllers on their way into it
			var side := 0.128 if w == "frontL" else (-0.128 if w == "frontR" else 0.0)
			var con: bool = n != "Visor"
			var a := front * Transform3D(Basis.IDENTITY, Vector3(side, 0.03, 0.0)); var b := face_t * Transform3D(Basis.IDENTITY, Vector3(side, 0.002, 0.066 if con else 0.0))
			if w in ["frontL", "frontR"]: a.basis = a.basis * FLIP; b.basis = b.basis * FLIP
			var u := ins if con else wear
			t = Transform3D(Basis(a.basis.orthonormalized().get_rotation_quaternion().slerp(b.basis.orthonormalized().get_rotation_quaternion(), u)), a.origin.lerp(b.origin, u))
			if bag < 1.0: t.origin = (at.call(Vector3(.22, .93, .12)) as Vector3).lerp(t.origin, bag); k *= lerpf(.2, 1.0, bag)
		mi.transform = Transform3D(t.basis * Basis.from_scale(Vector3.ONE * k), t.origin)
	for sd in ["l", "r"]: _strap(sd)
	_laces()

func _front() -> String:
	return "l" if (G[ix["ball_l"]] as Transform3D).origin.z > (G[ix["ball_r"]] as Transform3D).origin.z else "r"

func knot(front: String) -> Vector3:      # the top of that shoe, where the laces are
	return (G[ix["foot_" + front]] as Transform3D).origin.lerp((G[ix["ball_" + front]] as Transform3D).origin, .6) + Vector3(0, .05, 0)

# the tie, copied from the user's clip (the two-loop knot), in 75 frames: a lace lies out to each side; a hand takes each (13), holds
# them out wide (20-32), the two loops meet over the knot (46) and pass each other (60), and both pull the bow out (64-70).
const HANDS := [[7, .15, -.04], [13, .16, -.04], [21, .18, .03], [33, .18, .03], [38, .17, .06], [46, .05, .08], [53, .025, .07], [60, -.03, .08], [63, -.015, .08], [69, .16, .07], [72, .16, .07]]      # [frame, out to his side, up] from the knot

func _lace_hand(sd: String) -> Vector3:
	var x: float = HANDS[0][1]; var y: float = HANDS[0][2]
	for n in range(1, HANDS.size()):
		if tie <= HANDS[n - 1][0]: break
		var u := smoothstep(float(HANDS[n - 1][0]), float(HANDS[n][0]), tie); x = lerpf(HANDS[n - 1][1], HANDS[n][1], u); y = lerpf(HANDS[n - 1][2], HANDS[n][2], u)
	var s := 1.0 if sd == "l" else -1.0
	var pass_by := smoothstep(46.0, 56.0, tie) - smoothstep(63.0, 68.0, tie)      # one goes in front of the other
	return across * (x * s) + Vector3(0, y + .025 * pass_by * s, .035 * pass_by * s)

func _loop(k: Vector3, tip: Vector3, w: float) -> Array:
	var d := tip - k; var side := d.cross(across.cross(Vector3.UP)).normalized() * w
	return [k, k + d * .35 + side * .8, k + d * .75 + side, tip, k + d * .75 - side, k + d * .35 - side * .8, k]

func fist(sd: String) -> Vector3:      # the middle of the closed hand: a string that ends here is held, not just touching
	var at := func(n: String) -> Vector3: return (G[ix[n + "_" + sd]] as Transform3D).origin
	return ((at.call("index_02") as Vector3) + (at.call("thumb_02") as Vector3) + (at.call("middle_01") as Vector3) * 2.0) * .25

func _tail(k: Vector3, x: float) -> Array:      # the spare lace of a tied bow: out from the knot and just over the side of the shoe
	return [k, k + across * (x * .055) + Vector3(0, -.008, .045), k + across * (x * .085) + Vector3(0, -.045, .065)]

func _laces() -> void:
	var k := knot(_front()); var lines: Array = []
	var rest := func(x: float) -> Vector3: return k + across * x + Vector3(0, .035, 0)
	for x in [1.0, -1.0]:
		if tie >= 0.0:      # he holds them till he is done
			var f: Vector3 = fist("l" if x > 0.0 else "r")
			var mid: Vector3 = k + across * (x * .09) + Vector3(0, -.035, .04); var end: Vector3 = k + across * (x * .21) + Vector3(0, 0, .06); end.y = .012
			if tie < 13.0: lines.append([k, mid, end])      # untied, lying out to the side
			else:
				var w := .032 * smoothstep(36.0, 46.0, tie)      # the lace doubles into a loop on his fingers
				if w > .002:      # a small loop; past it the lace runs on to his fist
					var tip := k + (f - k).limit_length(.095)
					lines.append(_loop(k, tip, w))
					if tip.distance_to(f) > .001: lines.append([tip, f])
				else: lines.append([k, f])
				var hang: Vector3 = f + across * (x * .04) + Vector3(0, -.06, .02); hang.y = maxf(hang.y, .012)
				lines.append([f, hang])      # the one spare end on this side: past his fist until he lets go
		elif bow:
			lines.append(_loop(k, rest.call(x * .072), .025)); lines.append(_tail(k, x))
	var n := 0
	for line in lines:
		for i in line.size() - 1:
			var m: MeshInstance3D = lace_bits[n]; n += 1; m.visible = true; _rod(m, line[i], line[i + 1])
	for i in range(n, lace_bits.size()): (lace_bits[i] as MeshInstance3D).visible = false

func _rod(mi: MeshInstance3D, from: Vector3, to: Vector3) -> void:
	var d := to - from; var len := maxf(d.length(), .001); var dy := d / len; var dx := dy.cross(Vector3.UP if absf(dy.y) < .9 else Vector3.RIGHT).normalized()
	mi.transform = Transform3D(Basis(dx, dy * len, dx.cross(dy)), (from + to) * .5)

# a held controller sits inside the curl of the fingers, long side across them, its face to the thumb
func _grip(sd: String) -> Transform3D:
	var at := func(n: String) -> Vector3: return (G[ix[n + "_" + sd]] as Transform3D).origin
	var mid := Vector3.ZERO
	for fn in ["index", "middle", "ring", "pinky"]: mid += (at.call(fn + "_01") as Vector3) + (at.call(fn + "_03") as Vector3)
	mid /= 8.0
	var y: Vector3 = ((at.call("index_02") as Vector3) - (at.call("pinky_02") as Vector3)).normalized()
	var z: Vector3 = (at.call("thumb_03") as Vector3) - mid; var reach := z - y * z.dot(y); z = reach.normalized()
	return Transform3D(Basis(y.cross(z), y, z), mid + reach * .22)

func _strap(sd: String) -> void:
	var n := "PadL" if sd == "l" else "PadR"; var on: bool = hold[n] in ["hand", "hang", "behind", "whip"]; var loop: MeshInstance3D = straps[sd][0]; var cord: MeshInstance3D = straps[sd][1]
	loop.visible = on; cord.visible = on
	if not on: return
	var w: Vector3 = (G[ix["hand_" + sd]] as Transform3D).origin; var u: Vector3 = (w - (G[ix["lowerarm_" + sd]] as Transform3D).origin).normalized()
	var c := w + u * .004; var side := u.cross(Vector3.UP if absf(u.y) < .9 else Vector3.RIGHT).normalized()
	loop.transform = Transform3D(Basis(side, u, side.cross(u)), c)
	var pad: Node3D = props[n]; var end: Vector3 = pad.transform * Vector3(0, -.069, -.006)      # the clasp on the controller's heel
	var out := end - c; out -= u * out.dot(u); var from := c + out.normalized() * .033
	var d := end - from; var len := maxf(d.length(), .001); var dy := d / len; var dx := dy.cross(Vector3.UP if absf(dy.y) < .9 else Vector3.RIGHT).normalized()
	cord.transform = Transform3D(Basis(dx, dy * len, dx.cross(dy)), (from + end) * .5)

func _face(dt: float) -> void:
	if head == null: return
	for n in shapes:
		if not _sh.has(n): _sh[n] = 0.0
	_ft += dt
	for n in _sh:
		_sh[n] = lerpf(_sh[n], float(shapes.get(n, 0.0)), 1.0 - exp(-dt * (42.0 if String(n).begins_with("blink") else 16.0)))
		if bs.has(n): head.set_blend_shape_value(bs[n], _sh[n] * ((0.30 + 0.70 * (0.5 + 0.5 * sin(_ft * TAU * 2.4))) if n == "chew" else 1.0))      # keeps chewing

const FACES := {
	"calm": {"smirk": 0.5}, "grin": {"big_grin": 0.8, "browDownLeft": 0.3, "browDownRight": 0.3}, "angry": {"angry": 0.8, "browDownLeft": 0.8, "browDownRight": 0.8, "v_EE": 0.35},
	"yell": {"angry": 0.6, "jawOpen": 0.8, "browDownLeft": 0.9, "browDownRight": 0.9, "v_AA": 0.4}, "hurt": {"shocked": 0.5, "eyeSquintLeft": 0.9, "eyeSquintRight": 0.9, "jawOpen": 0.4, "frown": 0.5},
	"shock": {"shocked": 1.0, "eyeWideLeft": 0.8, "eyeWideRight": 0.8, "browUpLeft": 1.0, "browUpRight": 1.0}, "chew": {"chew": 1.0, "smile": 0.4}, "sad": {"frown": 1.0, "browUpLeft": 0.6, "browUpRight": 0.6}, "laugh": {"wacky_excited": 0.7, "big_grin": 0.6, "jawOpen": 0.5},
	"smug": {"smirk": 0.9, "browDownLeft": 0.35, "browUpRight": 0.4, "eyeSquintLeft": 0.3}, "happy": {"smile": 0.8, "eyeSquintLeft": 0.25, "eyeSquintRight": 0.25}, "blink": {"blink_L": 1.0, "blink_R": 1.0}}
func face(n: String) -> void:
	shapes = FACES.get(n, {}); jaw = 0.32 if n in ["yell", "laugh"] else (0.22 if n in ["shock", "hurt"] else 0.0)
func react(_n: String, _s: float) -> void: pass

func _points() -> void:
	var T := sk.global_transform
	for q in [["LH", "middle_01_l"], ["RH", "middle_01_r"], ["LF", "ball_l"], ["RF", "ball_r"], ["LK", "calf_l"], ["RK", "calf_r"], ["LE", "lowerarm_l"], ["RE", "lowerarm_r"], ["HD", "head"], ["CH", "spine_03"], ["PE", "pelvis"], ["BE", "belly"]]: pts[q[0]] = T * (G[ix[q[1]]] as Transform3D).origin
	pts["HD"] += (T.basis * Vector3(0, 0.09, 0.03)); pts["CH"] += T.basis * Vector3(0, 0.15, 0.05)
	for n in ["GunL", "GunR"]: pts[n] = (props[n] as Node3D).global_transform * Vector3(0, 0.06, 0.2)
	pts["WH"] = (props["Pad" + whip_side] as Node3D).global_transform.origin if whip > 0.0 else pts["RH"]      # the whipped controller
	pts["WM"] = (pts["WH"] + pts["RH"]) * .5      # ...and half way down its strap
func meshes() -> Array: return model.find_children("*", "MeshInstance3D", true, false)

# as he comes to the fight: everything of his in its place, and his coat in this colour
const SHADOW := ["Body", "Head"]      # all that throws one when there is a crowd
const DYED := {"coat": ["jake_cloth"]}      # jacket, shirt and jeans share one sheet; only the jacket is dyed (tools/jake_fight/dye.py)
func outfit(skin: int) -> void:
	hold = {"PadL": "hand", "PadR": "hand", "GunL": "", "GunR": "", "Visor": "head", "Console": "head"}; hide_bones = {"prop_chili_dog": 0.0, "prop_console": 0.0}; ins = 1.0; wear = 1.0; bag = 1.0; carry = 1.0; flap = 0.0; screen("angry")
	screen("angry"); preload("res://scripts/fight/roster.gd").dye("jake", skin, meshes(), DYED)
# what hangs off him this frame, and what his face makes of it
func dress(me, L, dt: float) -> void:
	# his hands: a controller hangs by its strap while a gun is out
	var gn: String = ""; var foe = me.foe; var dog := false; var jet := false
	if me.st == "attack" and me.mv.has("gun"): var q: Array = me.mv.draw; if me.cf >= q[0] and me.cf < q[1]: gn = me.mv.gun
	if me.st == "attack" and me.mv.has("chili_dog"): var cd: Array = me.mv.chili_dog; dog = me.cf >= cd[0] and me.cf < cd[1]
	var thr: Dictionary = me.C.get(me.clip, {}) if me.st in ["pummel", "throw"] else {}      # a throw of his own may use a chili dog or a controller
	if thr.has("chili_dog"): var td: Array = thr.chili_dog; dog = me.cf >= td[0] and me.cf < td[1]
	whip = 0.0      # "whip": [out from, fully out, back by, metres]
	if me.st == "attack" and me.mv.has("whip"):
		var wq: Array = me.mv.whip
		if me.cf > wq[0] and me.cf < wq[2]: whip = float(wq[3]) * (smoothstep(wq[0], wq[1], me.cf) - smoothstep(lerpf(wq[1], wq[2], .5), wq[2], me.cf)); whip_side = me.nm("GunR").right(1); whip_dir = float(me.face)
	if me.st == "attack" and me.mv.has("runs"): var cj: Array = me.mv.runs; jet = me.cf >= cj[0] and me.cf <= cj[1]
	if not L.cut.on:
		for s in ["L", "R"]: var k: String = me.nm("Gun" + s).right(1); hold["Gun" + k] = "hand" if s in gn else ""; hold["Pad" + k] = "" if me.clip == "lace" else ("hang" if s in gn or dog or (me.st == "attack" and me.mv.get("free", false)) or (me.st in ["grab", "hold", "pummel", "throw"] and k != (me.nm("Gun" + str(thr.pad)).right(1) if thr.has("pad") else "")) else "hand")
		if whip > 0.01: hold["Pad" + whip_side] = "whip"      # hands free to grab or chomp a chili dog
		hide_bones["prop_chest_pistol"] = 0.0 if gn != "" else 1.0
		hide_bones["prop_chili_dog"] = float(me.mv.get("dog_size", thr.get("dog_size", 1.0))) if dog else 0.0      # bigger when he hits with it
		# the eyes on the visor follow how the fight is going for him
		var want := "calm"; var near: float = absf(foe.pos.x - me.pos.x)
		if me.st == "hurt": want = "hurt"
		elif me.st == "tumble": want = "shock"
		elif me.st in ["down", "stun"]: want = "dizzy"
		elif gn != "": want = "aim"
		elif jet: want = "fire"
		elif dog: want = "happy"
		elif me.st == "held": want = "shock"
		elif me.st in ["hold", "pummel", "throw"]: want = "smug"
		elif me.move == "lace": want = "smug"
		elif me.st == "taunt" or me.clip == "win": want = "gg" if L.phase == "end" and int(L.clock * 1.4) % 3 < 2 else "happy"
		elif me.st == "float": want = "sad"
		elif me.st in ["power", "charge"] or (me.st == "attack" and me.mv.get("smash", false)): want = "yell"
		elif me.powered > 0.0: want = "fire"
		elif foe.st == "dead": want = "happy"
		elif foe.st in ["hurt", "tumble", "down", "stun"]: want = "smug"
		elif foe.st == "charge" and near < 3.5: want = "shock"
		elif me.pct > 110.0: want = "low" if int(L.clock * 1.5) % 2 == 0 else "sad"
		elif me.st == "attack" or near < 2.6: want = "angry"
		if want in ["calm", "angry", "smug"] and fmod(L.clock, 3.1) < .12: want = "blink"
		if L.phase != "end" or L.end_t < 1.9 or me in L.winners: screen(want)
		face("hurt" if want == "hurt" else ("chew" if dog else ("yell" if jet or me.st in ["power", "charge"] or (me.st == "attack" and me.mv.get("smash", false)) else ("grin" if want in ["happy", "gg", "aim"] else "angry"))))
	# belly swells for his belly moves
	var bl: Array = me.mv.get("belly", []) if me.st == "attack" else []
	fat = move_toward(fat, .42 if bl and me.cf >= bl[0] and me.cf <= bl[1] else 0.0, dt * 6.0)
	gut = move_toward(gut, me.gut, dt * (.9 if me.gut > gut else 1.6)); var step := sin(TAU * me.cf / 24.0) if me.st == "run" else (sin(TAU * me.cf / 72.0) if me.st == "walk" else 0.0)
	Gut.apply(gut_shapes, gut * 1.25 + _bp * .5 * gut, (gut * gut - _bp * 4.0 * gut) * (1.0 - .95 * _lift) - .35 * gut * _lift, step * .8 * gut)      # the bigger, the more it hangs and swings
	# red line: where the next shot goes
	beam.visible = false
	if me.st == "attack" and me.mv.has("aim") and me.cf >= me.mv.aim[0] and me.cf < me.mv.aim[1] and gn != "":
		var g0: Vector3 = pts.get(me.nm("GunR"), Vector3.ZERO); var d := Vector2(me.face, 0) if me.move != "gunair" else Vector2(me.face, -.42).normalized(); var len := 20.0
		if d.y < 0.0: len = minf(20.0, g0.y / -d.y) if absf(g0.x + d.x * g0.y / -d.y) < L.HALF else 20.0
		beam.visible = int(L.clock * (12.0 + me.cf * .6)) % 3 != 0; beam.global_transform = Transform3D(Basis.from_euler(Vector3(0, 0, d.angle())) * Basis.from_scale(Vector3(len, 1.0 + me.cf * .03, 1.0)), g0 + Vector3(d.x, d.y, 0) * len * .5)
