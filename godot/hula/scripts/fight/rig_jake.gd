extends Node3D
# Drives Jake's skeleton from the fight's shared poses (anim.gd), and everything he wears and holds: visor, console, controllers, guns.
const A = preload("res://scripts/fight/anim.gd")
const MID := 1.0
const K := 1.13                # his size next to the hero's numbers (leg length)
var model: Node3D
var ap: AnimationPlayer
const Grips = preload("res://scripts/fight/grips.gd")
const OldRest = preload("res://scripts/fight/jake_rest_old.gd")      # old Jake rest skeleton: the clip maths numbers stay identical
var sk: Skeleton3D
var head: MeshInstance3D
var tilt: Node3D
var pts := {}
var solid: Array = []      # the other one's body while they are in a grab (grips.gd): his arms stay out of it
var grip := {}             # channel of a hand (18, 21) -> [world place it holds, how firmly 0..1]
var par := PackedInt32Array()
var H := PackedVector3Array()      # rest joint positions (old Rig, drives the clip maths)
var RB: Array = []                 # rest bases (old)
var G: Array = []                  # current global transforms, skeleton space (old Rig)
var ix := {}
var names_old := []                # old bone order
# the 2-5 Jake (jake_i2m_apose.glb) has its own rest pose/proportions: the clip maths runs in the old
# rig's space, then the world-space turn deltas are solved onto the new skeleton and its own rest ties
var Hn := PackedVector3Array()     # new rest joint positions
var RBn: Array = []                # new rest bases
var Gn: Array = []                 # new current global transforms
var ixn := {}
var parn := PackedInt32Array()
var bkn := {}                      # back of each hand at rest (new rest)
var face_meshes := []              # [[MeshInstance3D, {shape: idx}], ...]
var POUCH_D := Vector3.ZERO        # old -> new rest shift of the hip pack
var align := {}                    # bone name -> rest-direction alignment (new A-pose rest -> old rest)
var dog_off := Vector3.ZERO         # old dog rest offset in the fist -> new rest offset
var bk := {}                       # back of each hand at rest
var props := {}                    # name -> Node3D (Visor, Console, PadL, PadR, GunL, GunR)
var straps := {}                   # side -> [loop round the wrist, cord to the controller]
var hold := {"PadL": "", "PadR": "", "GunL": "", "GunR": "", "Visor": "", "Console": ""}      # where each prop is: "", "hand", "hang", "head", "front", "visor"
var led: Array = []                # the eyes outside the visor
var lit: Array = []                # the game on the sides that face him
var beam: MeshInstance3D           # the red line: where the next shot goes
var glow: Array = []               # the light that throws on his face
var hide_bones := {}               # props of the model that are put away: bone -> scale
var bs := {}
var shapes := {}                   # face shapes wanted now
var _sh := {}
var _ft := 0.0                     # face clock (chew pulses)
var jaw := 0.0
var fat := 0.0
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
	model = (load("res://art/jake_i2m_apose.glb") as PackedScene).instantiate(); model.position.y = -MID; tilt.add_child(model)
	ap = _find(model, "AnimationPlayer") as AnimationPlayer; if ap: ap.active = false
	sk = _find(model, "Skeleton3D") as Skeleton3D
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var sm := {}
		for i in mi.mesh.get_blend_shape_count(): sm[String(mi.mesh.get_blend_shape_name(i))] = i
		if not sm.is_empty(): face_meshes.append([mi, sm])
		if String(mi.name) == "FX": mi.visible = false
	# new rest (what the mesh is bound in)
	for i in sk.get_bone_count():
		var g := sk.get_bone_global_rest(i); ixn[sk.get_bone_name(i)] = i; parn.append(sk.get_bone_parent(i)); Hn.append(g.origin); RBn.append(g.basis.orthonormalized()); Gn.append(g)
	for sd in ["l", "r"]:
		var upn := (Hn[ixn["index_01_" + sd]] - Hn[ixn["hand_" + sd]]).cross(Hn[ixn["pinky_01_" + sd]] - Hn[ixn["hand_" + sd]]).normalized()
		bkn[sd] = upn if upn.y > 0.0 else -upn
	# old rest (the clip maths keeps its numbers): baked from the old jake.glb so it is not loaded any more
	for i in OldRest.NAMES.size():
		var bn: String = OldRest.NAMES[i]
		var b0 := Basis(Vector3(OldRest.BASIS[i * 9], OldRest.BASIS[i * 9 + 1], OldRest.BASIS[i * 9 + 2]), Vector3(OldRest.BASIS[i * 9 + 3], OldRest.BASIS[i * 9 + 4], OldRest.BASIS[i * 9 + 5]), Vector3(OldRest.BASIS[i * 9 + 6], OldRest.BASIS[i * 9 + 7], OldRest.BASIS[i * 9 + 8]))
		var g := Transform3D(b0, Vector3(OldRest.POS[i * 3], OldRest.POS[i * 3 + 1], OldRest.POS[i * 3 + 2]))
		ix[bn] = i; par.append(OldRest.PARENT[i]); H.append(g.origin); RB.append(g.basis.orthonormalized()); G.append(g); names_old.append(bn)
	for sd in ["l", "r"]:
		var up := (H[ix["index_01_" + sd]] - H[ix["hand_" + sd]]).cross(H[ix["pinky_01_" + sd]] - H[ix["hand_" + sd]]).normalized()
		bk[sd] = up if up.y > 0.0 else -up
	POUCH_D = Hn[ixn["prop_fanny_pack"]] - H[ix["prop_fanny_pack"]]
	_arm_align()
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
	for q in [[Vector3(.158, .013, .152), Color("a8905e")], [Vector3(.128, .007, .112), Color("120c08")]]:      # rounded: a lid and a dark mouth
		var bm := CylinderMesh.new(); bm.top_radius = .5; bm.bottom_radius = .5; bm.height = 1.0; bm.radial_segments = 24; bm.rings = 0; var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = .85
		var mi := MeshInstance3D.new(); mi.mesh = bm; mi.material_override = m; sk.add_child(mi)
		if lid == null: lid = mi
		else: hole = mi
	# the kit's props are sized for the old rig; the 2-5 head is the same width, keep k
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
		Q["thigh_" + sd] = fr(r[2], pl) * fr(H[cf] - H[th], b0).transposed(); Q["calf_" + sd] = fr(r[3], pl) * fr(H[ft] - H[cf], b0).transposed()
		Q["foot_" + sd] = Basis(Vector3.UP, yw - 0.18 * s) * Basis(Vector3.RIGHT, a[36 + o]); Q["ball_" + sd] = (Q["foot_" + sd] as Basis) * Basis(Vector3.RIGHT, -clampf(a[36 + o], 0.0, 0.8) * 0.8 if lf.y < 0.14 else 0.1)
		# arm
		var hv := A.v3(a, q[2]); hv.x *= s
		Q["clavicle_" + sd] = cb * Basis(Vector3(0, 0, 1), s * clampf(hv.y * 0.30 + 0.05, -0.04, 0.4)) * Basis(Vector3.UP, -s * clampf(hv.z * 0.2, -0.2, 0.22))
	_solve(Q, off, S)
	for q in [[1.0, "l", 18, 0], [-1.0, "r", 21, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[3]
		var hv := A.v3(a, q[2]); hv.x *= s
		var ua: int = ix["upperarm_" + sd]; var la: int = ix["lowerarm_" + sd]; var ha: int = ix["hand_" + sd]
		var d0 := H[la] - H[ua]; var d1 := H[ha] - H[la]; var l1 := d0.length(); var l2 := d1.length(); var h0: Vector3 = (G[ua] as Transform3D).origin
		if grip.has(q[2]): hv = hv.lerp((sk.global_transform.affine_inverse() * (grip[q[2]][0] as Vector3) - h0) / (l1 + l2), grip[q[2]][1])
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
	# old rig first (the clip maths runs in its numbers), then the same poses rest-aligned onto the 2-5 Jake
	var offn := off.duplicate()
	if not dog_off.is_zero_approx(): offn["prop_chili_dog"] = dog_off
	_solve_new(_solve(Q, off, S), offn, S)
	_props(dt, vel); _face(dt); _points()

func _twist_only(base: Basis, to: Basis, ax: Vector3) -> Basis:      # the part of the wrist's turn that is about the forearm
	var q := (base.inverse() * to).get_rotation_quaternion(); var p := ax * Vector3(q.x, q.y, q.z).dot(ax); var t := Quaternion(p.x, p.y, p.z, q.w)
	return base * Basis(t.normalized()) if t.length() > 0.001 else base

func _solve(Q: Dictionary, off: Dictionary, S: Dictionary) -> Array:
	var D: Array = []; D.resize(par.size())
	for i in par.size():
		var n: String = names_old[i]; var p: int = par[i]; var d: Basis; var x: Vector3
		if p < 0: d = Q.get(n, Basis.IDENTITY); x = H[i] + (off.get(n, Vector3.ZERO) as Vector3)
		else: d = Q[n] if Q.has(n) else D[p]; x = (G[p] as Transform3D).origin + (D[p] as Basis) * (H[i] - H[p] + (off.get(n, Vector3.ZERO) as Vector3))
		D[i] = d
		var b: Basis = d * (RB[i] as Basis)
		if S.has(n): b = b.scaled_local(S[n] if S[n] is Vector3 else Vector3.ONE * float(S[n]))
		G[i] = Transform3D(b, x)
	return D

# The 2-5 Jake is a different rest pose (A-pose, other proportions and bone rolls), so the old deltas cannot go
# straight onto it. Most bones take the old turn delta directly on their own rest (the clip maths runs in the old
# rig's numbers); bones whose rest direction differs from the old rig (arm chain, fingers) first get a rest-aligned
# frame `align[n]` (new rest direction -> old rest direction) so the limb points the old way.
func _solve_new(Dold: Array, off: Dictionary, S: Dictionary) -> void:
	var D: Array = []; D.resize(parn.size())
	for i in parn.size():
		var n := sk.get_bone_name(i); var p := parn[i]; var d: Basis; var x: Vector3
		var oi: int = ix.get(n, -1)
		if p < 0:
			d = Dold[oi] if oi >= 0 else Basis.IDENTITY
			x = Hn[i] + (off.get(n, Vector3.ZERO) as Vector3)
		else:
			var od: Basis = Dold[oi] if oi >= 0 else (D[p] as Basis)
			d = od * (align.get(n, Basis.IDENTITY) as Basis)
			x = (Gn[p] as Transform3D).origin + (D[p] as Basis) * (Hn[i] - Hn[p] + (off.get(n, Vector3.ZERO) as Vector3))
		D[i] = d
		var b: Basis = d * (RBn[i] as Basis)
		if S.has(n): b = b.scaled_local(S[n] if S[n] is Vector3 else Vector3.ONE * float(S[n]))
		Gn[i] = Transform3D(b, x)
	for i in parn.size():
		var p := parn[i]; var t: Transform3D = Gn[i] if p < 0 else (Gn[p] as Transform3D).affine_inverse() * (Gn[i] as Transform3D)
		sk.set_bone_pose(i, t)

# rest-direction alignment for the arm chain (new A-pose rest -> old rest): bone name -> world rotation
func _arm_align() -> void:
	align.clear()
	for sd in ["l", "r"]:
		var uo := (H[ix["lowerarm_" + sd]] - H[ix["upperarm_" + sd]]).normalized(); var un := (Hn[ixn["lowerarm_" + sd]] - Hn[ixn["upperarm_" + sd]]).normalized()
		align["upperarm_" + sd] = Basis(Quaternion(un, uo))
		var co := (H[ix["upperarm_" + sd]] - H[ix["clavicle_" + sd]]).normalized(); var cnn := (Hn[ixn["upperarm_" + sd]] - Hn[ixn["clavicle_" + sd]]).normalized()
		align["clavicle_" + sd] = Basis(Quaternion(cnn, co))
		var fo := (H[ix["hand_" + sd]] - H[ix["lowerarm_" + sd]]).normalized(); var fn := (Hn[ixn["hand_" + sd]] - Hn[ixn["lowerarm_" + sd]]).normalized()
		align["lowerarm_" + sd] = Basis(Quaternion(fn, fo)); align["forearm_twist_" + sd] = align["lowerarm_" + sd]
		# hand frame (finger direction + thumb side): new rest -> old rest
		var f0: Vector3 = (H[ix["middle_01_" + sd]] - H[ix["hand_" + sd]]).normalized(); var t0: Vector3 = (H[ix["index_01_" + sd]] - H[ix["pinky_01_" + sd]])
		t0 = (t0 - f0 * t0.dot(f0)).normalized()
		var f1: Vector3 = (Hn[ixn["middle_01_" + sd]] - Hn[ixn["hand_" + sd]]).normalized(); var t1: Vector3 = (Hn[ixn["index_01_" + sd]] - Hn[ixn["pinky_01_" + sd]])
		t1 = (t1 - f1 * t1.dot(f1)).normalized()
		var ah := Basis(t0, f0, t0.cross(f0)) * Basis(t1, f1, t1.cross(f1)).transposed()
		align["hand_" + sd] = ah
		# the dog: the 2-5 dog prop is a 1/1.42 copy of the old one; map its rest frame (new rest world -> old rest world,
		# principal axes, long axis = the sausage) so it sits and points in the fist exactly as the old rig's dog did
		if sd == "r":
			align["prop_chili_dog"] = Basis(Vector3(-1.05408, 0.95034, 0.04677), Vector3(-0.76944, -0.89243, 0.79243), Vector3(0.55973, 0.56288, 1.17740))
			dog_off = Vector3(-0.00715, 0.01291, 0.03995)
		for fnm in ["thumb", "index", "middle", "ring", "pinky"]:
			for jn in 3:
				var bn := "%s_0%d_%s" % [fnm, jn + 1, sd]
				if not (ix.has(bn) and ixn.has(bn)): continue
				var bo := H[ix[bn]]; var bnn := Hn[ixn[bn]]
				var do := (H[ix["%s_0%d_%s" % [fnm, jn + 2, sd]]] - bo) if jn < 2 else (bo - H[ix["%s_0%d_%s" % [fnm, jn, sd]]])
				var dn := (Hn[ixn["%s_0%d_%s" % [fnm, jn + 2, sd]]] - bnn) if jn < 2 else (bnn - Hn[ixn["%s_0%d_%s" % [fnm, jn, sd]]])
				align[bn] = Basis(Quaternion(dn.normalized(), do.normalized()))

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
	for b in ["glute_l", "glute_r", "pec_l", "pec_r"]: S[b] = 1.0 + 0.5 * f + _bp * 0.3

func _hand(sd: String) -> Array:      # fist centre, finger direction, back of hand, thumb side
	var hi: int = ixn["hand_" + sd]; var g: Transform3D = Gn[hi]; var D := g.basis * (RBn[hi] as Basis).transposed()
	var d2 := (Hn[ixn["middle_01_" + sd]] - Hn[hi]); var f := (D * d2).normalized(); var b := (D * (bkn[sd] as Vector3)).normalized()
	var th := D * (Hn[ixn["index_01_" + sd]] - Hn[ixn["pinky_01_" + sd]]); th = (th - f * th.dot(f)).normalized()
	return [g.origin + f * d2.length() * 0.92 - b * 0.036, f, b, th]

func _props(dt: float, vel: Vector3) -> void:
	var hg: Transform3D = Gn[ixn["head"]]; var HD := hg.basis * (RBn[ixn["head"]] as Basis).transposed()
	var eye := (Hn[ixn["eye_l"]] + Hn[ixn["eye_r"]]) * 0.5
	var face_t := Transform3D(HD, hg.origin + HD * (eye - Hn[ixn["head"]] + Vector3(0, 0.004, 0.045)))
	var hl := _hand("l"); var hr := _hand("r")
	var front := Transform3D.IDENTITY; var up := (hl[3] + hr[3] as Vector3).normalized(); var ax := (hl[0] - hr[0] as Vector3).normalized(); if ax.length() < 0.5: ax = Vector3.RIGHT
	up = (up - ax * up.dot(ax)).normalized(); front = Transform3D(Basis(ax, up, ax.cross(up)), ((hl[0] as Vector3) + (hr[0] as Vector3)) * 0.5)
	if carry < 1.0: front = Transform3D(Basis.IDENTITY, (hl[0] as Vector3) + Vector3(0, .07, .02)).interpolate_with(front.orthonormalized(), carry)
	# the pouch on his left hip: its lid, the dark inside, and where things come from
	var fb: int = ixn["prop_fanny_pack"]; var PD := (Gn[fb] as Transform3D).basis * (RBn[fb] as Basis).transposed()
	var at := func(q: Vector3) -> Vector3: return (Gn[fb] as Transform3D).origin + PD * (q + POUCH_D - Hn[fb])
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

# a held controller sits inside the curl of the fingers, long side across them, its face to the thumb
func _grip(sd: String) -> Transform3D:
	var at := func(n: String) -> Vector3: return (Gn[ixn[n + "_" + sd]] as Transform3D).origin
	var mid := Vector3.ZERO
	for fn in ["index", "middle", "ring", "pinky"]: mid += (at.call(fn + "_01") as Vector3) + (at.call(fn + "_03") as Vector3)
	mid /= 8.0
	var y: Vector3 = ((at.call("index_02") as Vector3) - (at.call("pinky_02") as Vector3)).normalized()
	var z: Vector3 = (at.call("thumb_03") as Vector3) - mid; var reach := z - y * z.dot(y); z = reach.normalized()
	return Transform3D(Basis(y.cross(z), y, z), mid + reach * .22)

func _strap(sd: String) -> void:
	var n := "PadL" if sd == "l" else "PadR"; var on: bool = hold[n] in ["hand", "hang", "behind"]; var loop: MeshInstance3D = straps[sd][0]; var cord: MeshInstance3D = straps[sd][1]
	loop.visible = on; cord.visible = on
	if not on: return
	var w: Vector3 = (Gn[ixn["hand_" + sd]] as Transform3D).origin; var u: Vector3 = (w - (Gn[ixn["lowerarm_" + sd]] as Transform3D).origin).normalized()
	var c := w + u * .004; var side := u.cross(Vector3.UP if absf(u.y) < .9 else Vector3.RIGHT).normalized()
	loop.transform = Transform3D(Basis(side, u, side.cross(u)), c)
	var pad: Node3D = props[n]; var end: Vector3 = pad.transform * Vector3(0, -.069, -.006)      # the clasp on the controller's heel
	var out := end - c; out -= u * out.dot(u); var from := c + out.normalized() * .033
	var d := end - from; var len := maxf(d.length(), .001); var dy := d / len; var dx := dy.cross(Vector3.UP if absf(dy.y) < .9 else Vector3.RIGHT).normalized()
	cord.transform = Transform3D(Basis(dx, dy * len, dx.cross(dy)), (from + end) * .5)

func _face(dt: float) -> void:
	_ft += dt
	for n in shapes:
		if not _sh.has(n): _sh[n] = 0.0
	for n in _sh:
		_sh[n] = lerpf(_sh[n], float(shapes.get(n, 0.0)), 1.0 - exp(-dt * (42.0 if n == "blink" else 16.0)))
		var v: float = _sh[n]
		if n == "chew": v *= 0.30 + 0.70 * (0.5 + 0.5 * sin(_ft * TAU * 2.4))      # keep chewing: chew shape pulses instead of freezing
		for fm in face_meshes:
			var sm: Dictionary = fm[1]
			if sm.has(n): (fm[0] as MeshInstance3D).set_blend_shape_value(sm[n], v)

# the 2-5 Jake's own shapes: 9 expressions on Jake_APose (angry, happy, sad, shock, smug, hurt, blink, yell, fat_face),
# the mouth cavity on Jake_Mouth (jawOpen, yell, chew) and the lids on Jake_Eyelids (blink, blink_L, blink_R)
const FACES := {
	"calm": {"smug": 0.35}, "grin": {"happy": 0.8, "smug": 0.25}, "angry": {"angry": 0.85},
	"yell": {"yell": 0.9, "angry": 0.45, "jawOpen": 0.55}, "hurt": {"hurt": 0.9, "blink": 0.5},
	"shock": {"shock": 1.0, "jawOpen": 0.45}, "chew": {"chew": 0.42, "happy": 0.85, "smug": 0.2}, "sad": {"sad": 1.0},
	"laugh": {"happy": 0.9, "jawOpen": 0.5}, "smug": {"smug": 0.8}, "happy": {"happy": 0.9}, "blink": {"blink": 1.0}}
func face(n: String) -> void:
	shapes = FACES.get(n, {}); jaw = 0.0
func react(_n: String, _s: float) -> void: pass

func _points() -> void:
	var T := sk.global_transform
	for q in [["LH", "middle_01_l"], ["RH", "middle_01_r"], ["LF", "ball_l"], ["RF", "ball_r"], ["LK", "calf_l"], ["RK", "calf_r"], ["LE", "lowerarm_l"], ["RE", "lowerarm_r"], ["HD", "head"], ["CH", "spine_03"], ["PE", "pelvis"], ["BE", "belly"]]: pts[q[0]] = T * (Gn[ixn[q[1]]] as Transform3D).origin
	pts["HD"] += (T.basis * Vector3(0, 0.09, 0.03)); pts["CH"] += T.basis * Vector3(0, 0.15, 0.05)
	for n in ["GunL", "GunR"]: pts[n] = (props[n] as Node3D).global_transform * Vector3(0, 0.06, 0.2)
func meshes() -> Array: return model.find_children("*", "MeshInstance3D", true, false)

# as he comes to the fight: everything of his in its place, and his coat in this colour
const SHADOW := ["Jake_APose", "Jake_Hands", "Jake_Props"]      # all that throws one when there is a crowd (the 2-5 model's mesh nodes)
const DYED := {"coat": ["jake_apose_mat"]}      # the jacket is in the one A-pose atlas (tools/jake_fight/dye.py)
func outfit(skin: int) -> void:
	hold = {"PadL": "hand", "PadR": "hand", "GunL": "", "GunR": "", "Visor": "head", "Console": "head"}; hide_bones = {"prop_chili_dog": 0.0, "prop_console": 0.0}; ins = 1.0; wear = 1.0; bag = 1.0; carry = 1.0; flap = 0.0; screen("angry")
	screen("angry"); preload("res://scripts/fight/roster.gd").dye("jake", skin, meshes(), DYED)
# what hangs off him this frame, and what his face makes of it
func dress(me, L, dt: float) -> void:
	# his hands: a controller hangs by its strap while a gun is out
	var gn: String = ""; var foe = me.foe; var dog := false; var jet := false
	if me.st == "attack" and me.mv.has("gun"): var q: Array = me.mv.draw; if me.cf >= q[0] and me.cf < q[1]: gn = me.mv.gun
	if me.st == "attack" and me.mv.has("chili_dog"): var cd: Array = me.mv.chili_dog; dog = me.cf >= cd[0] and me.cf < cd[1]
	if me.st == "attack" and me.mv.has("chili_jet"): var cj: Array = me.mv.chili_jet; jet = me.cf >= cj[0] and me.cf <= cj[1]
	if not L.cut.on:
		for s in ["L", "R"]: var k: String = me.nm("Gun" + s).right(1); hold["Gun" + k] = "hand" if s in gn else ""; hold["Pad" + k] = "hang" if s in gn or dog or me.st in ["grab", "hold", "pummel", "throw"] else "hand"      # hands free to grab or chomp a chili dog
		hide_bones["prop_chest_pistol"] = 0.0 if gn != "" else 1.0
		hide_bones["prop_chili_dog"] = 1.0 if dog else 0.0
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
		elif me.move == "trap": want = "smug"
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
	# red line: where the next shot goes
	beam.visible = false
	if me.st == "attack" and me.mv.has("aim") and me.cf >= me.mv.aim[0] and me.cf < me.mv.aim[1] and gn != "":
		var g0: Vector3 = pts.get(me.nm("GunR"), Vector3.ZERO); var d := Vector2(me.face, 0) if me.move != "gunair" else Vector2(me.face, -.42).normalized(); var len := 20.0
		if d.y < 0.0: len = minf(20.0, g0.y / -d.y) if absf(g0.x + d.x * g0.y / -d.y) < L.HALF else 20.0
		beam.visible = int(L.clock * (12.0 + me.cf * .6)) % 3 != 0; beam.global_transform = Transform3D(Basis.from_euler(Vector3(0, 0, d.angle())) * Basis.from_scale(Vector3(len, 1.0 + me.cf * .03, 1.0)), g0 + Vector3(d.x, d.y, 0) * len * .5)
