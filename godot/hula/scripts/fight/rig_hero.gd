extends Node3D
# Drives the code-built hero (hero3d.gd) from the fight's shared poses (anim.gd).
const A = preload("res://scripts/fight/anim.gd")
const Grips = preload("res://scripts/fight/grips.gd")
const HIP := 0.834
const MID := 0.92          # the point he flips about
const ARM := 0.3
const BRIM_GAP := 0.03      # metres kept between an arm and the sombrero
var h                      # hero3d
var tilt: Node3D           # the flip pivot
var pts := {}              # joint -> world position, filled by apply()
var _hs := Vector4.ZERO    # hair and hat springs: hair back, hair side, hat nod, hat lean
var _hv := Vector4.ZERO
var hoop: Node3D
var hat_held := ""      # "LH"/"RH": the sombrero is off his head and in that hand (moves with "hat")
var hat_fly := 0.0     # m the thrown sombrero is above his head (moves with "toss")
var hat_back := 0.0     # 0..1: sombrero shoved back off his brow, out of the punching arm's way (moves with "hat_back")
var corkscrew := 0.0   # rad round his own long axis (moves with "spin")
var glow: Array = []
var solid: Array = []      # the other one's body while they are in a grab (grips.gd): his arms stay out of it
var grip := {}             # channel of a hand (18, 21) -> [world place it holds, how firmly 0..1]

func build(L) -> void:
	hoop = Node3D.new(); hoop.top_level = true; add_child(hoop); hoop.visible = false      # his hula hoop, while he is powered up
	for i in 24: var tm := CapsuleMesh.new(); tm.radius = .045; tm.height = .30; tm.radial_segments = 8; tm.rings = 2; var a := TAU * i / 24.0; var mi: MeshInstance3D = L.arena.put(hoop, tm, L.arena.mat(Color.WHITE, .3, 0.0, Color("ff3fa8") if i % 2 else Color("35e8ff"), 1.0), Vector3(cos(a), 0, sin(a)) * .98, Vector3.ZERO, Vector3.ONE, false); mi.basis = Basis(Quaternion(Vector3.UP, Vector3(-sin(a), 0, cos(a))))
	tilt = Node3D.new(); tilt.position.y = MID; add_child(tilt)
	h = load("res://scripts/hero3d.gd").new(); add_child(h)
	h.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED; h.vp.msaa_3d = Viewport.MSAA_DISABLED; h.vp.size = Vector2i(2, 2)
	h.pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED; h.pvp.msaa_3d = Viewport.MSAA_DISABLED; h.pvp.size = Vector2i(2, 2)
	h.portrait_on = false; h.process_mode = Node.PROCESS_MODE_DISABLED; h.back = false; h.yaw = 0.0
	for nd in [h.root, h.rig_scene]:
		if nd != null and nd.get_parent() != null: nd.get_parent().remove_child(nd); tilt.add_child(nd); (nd as Node3D).position = Vector3(0, -MID, 0)
	if h.hoop_node: h.hoop_node.visible = false
	if h.hoop_glb: h.hoop_glb.visible = false

func _rel(nd: Node3D) -> Transform3D:      # the node in the root's frame
	var t := nd.transform; var p := nd.get_parent() as Node3D
	while p != h.root and p != null: t = p.transform * t; p = p.get_parent() as Node3D
	return t

func apply(a: PackedFloat32Array, dt: float, vel := Vector3.ZERO) -> void:
	var j: Dictionary = h.j; var root: Node3D = h.root
	tilt.basis = Basis.from_euler(Vector3(a[15], a[16], a[17]), EULER_ORDER_YXZ) * Basis(Vector3.UP, corkscrew)
	var sy := clampf(a[41], 0.6, 1.5); tilt.scale = Vector3(1.0 / sqrt(sy), sy, 1.0 / sqrt(sy)); tilt.position.y = MID * sy + a[42]
	root.rotation = Vector3.ZERO; root.position = Vector3(0, -MID, 0)
	var pel: Node3D = j.pelvis
	pel.position = Vector3(a[0], HIP + a[1], a[2]); pel.basis = A.eul(a, 3)
	var sp := A.eul(a, 6, 0.5); (j.spine as Node3D).basis = sp; (j.spine2 as Node3D).basis = sp
	var ch: Node3D = j.chest; ch.basis = A.eul(a, 9)
	var cb := pel.basis * sp * sp * ch.basis
	var want := A.eul(a, 12)
	var rel := want.get_rotation_quaternion().slerp((cb.inverse() * want).get_rotation_quaternion(), clampf(a[40], 0.0, 1.0))
	var ang := rel.get_angle(); if ang > PI: ang -= TAU
	if absf(ang) > 1.35: rel = Quaternion(rel.get_axis(), clampf(ang, -1.35, 1.35))
	(j.neck as Node3D).quaternion = Quaternion.IDENTITY.slerp(rel, 0.25); (j.neck2 as Node3D).quaternion = Quaternion.IDENTITY.slerp(rel, 0.3); (j.head as Node3D).quaternion = Quaternion.IDENTITY.slerp(rel, 0.45)
	_hair(dt, vel, cb)      # before the arms: they have to know where the hat is
	for q in [[1.0, "r", 18, 24, 0], [-1.0, "l", 21, 27, 1]]:
		var s: float = q[0]; var sd: String = q[1]; var o: int = q[4]
		# leg
		var hip: Node3D = j["hip_" + sd]; var pb := pel.basis; var hp := pel.position + pb * hip.position
		var lf := A.v3(a, q[3]); var tgt := Vector3(s * (h.FOOT_X + lf.x), h.FOOT_Y + lf.y, lf.z)
		var yw: float = a[38 + o] * s
		var r := A.reach(hp, tgt, h.L1, h.L2, Vector3(sin(yw) + s * 0.12, 0.0, cos(yw)))
		var yv: Vector3 = -(r[2] as Vector3); var kd := (tgt - hp).normalized(); var pl := (Vector3(sin(yw) + s * 0.12, 0, cos(yw)))
		pl = (pl - kd * pl.dot(kd)).normalized(); var zv := (pl - yv * pl.dot(yv)).normalized()
		var hb := Basis(yv.cross(zv).normalized(), yv, zv); hip.basis = pb.inverse() * hb
		var kn: Node3D = j["knee_" + sd]; var bend := acos(clampf((r[2] as Vector3).dot(r[3]), -1.0, 1.0)); kn.rotation = Vector3(bend, 0, 0)
		var ank: Node3D = j["ankle_" + sd]; ank.basis = (hb * Basis(Vector3.RIGHT, bend)).inverse() * Basis(Vector3.UP, yw) * Basis(Vector3.RIGHT, a[36 + o])
		for n in ["thigh_", "shin_", "foot_"]: (j[n + sd] as Node3D).rotation = Vector3.ZERO
		(j["toe_" + sd] as Node3D).rotation = Vector3(-clampf(a[36 + o], 0.0, 1.0) * 0.55 if lf.y < 0.12 else 0.12, 0, 0)
		# arm
		var hv := A.v3(a, q[2]); hv.x *= s
		var cl: Node3D = j["clav_" + sd]; cl.rotation = Vector3(0, -s * clampf(hv.z * 0.22, -0.2, 0.25), s * clampf(hv.y * 0.32 + 0.05, -0.05, 0.42))
		if grip.has(q[2]):
			var sp0 := _rel(cl) * (j["shoulder_" + sd] as Node3D).position; hv = hv.lerp((root.global_transform.affine_inverse() * (grip[q[2]][0] as Vector3) - sp0) / (ARM * 2.0), grip[q[2]][1])
		var tw: float = -s * (a[32 + o] + 1.0) * PI * 0.5
		(j["fore_" + sd] as Node3D).rotation = Vector3(0, tw * 0.5, 0)
		(j["hand_" + sd] as Node3D).rotation = Vector3(0, tw * 0.5, 0)
		var g: float = clampf(a[34 + o], 0.0, 1.0)
		for f in 4:
			(j["fg%d_%s" % [f, sd]] as Node3D).rotation = Vector3(-g * 1.5 - 0.12, 0, (f - 1.5) * 0.12 * (1.0 - g))
			(j["fh%d_%s" % [f, sd]] as Node3D).rotation = Vector3(-g * 1.7 - 0.1, 0, 0)
		(j["thumb_" + sd] as Node3D).rotation = Vector3(-g * 0.75, 0, 0.7 * s * (1.0 - g * 0.55)); (j["thtip_" + sd] as Node3D).rotation = Vector3(-g * 0.9, 0, 0)
		var hn: Node3D = j["hand_" + sd]; var hr := hn.basis; var gi: Basis = root.global_basis.inverse()
		for it in 7:
			hn.basis = hr; _arm(sd, s, hv, a[30 + o])      # after the fingers: they are part of what has to clear
			if grip.has(q[2]): hn.global_basis = Basis(Grips.wrist(-hn.global_basis.y, grip[q[2]][2], grip[q[2]][1])) * hn.global_basis
			if solid.is_empty() or it == 6: break
			var w := hn.global_position; var e: Vector3 = (j["elbow_" + sd] as Node3D).global_position; var see := [[w, .045], [w.lerp(e, .33), .05], [w.lerp(e, .66), .055]]
			for f in [0, 3]: see.append([(j["fg%d_%s" % [f, sd]] as Node3D).global_position, .03]); see.append([(j["fh%d_%s" % [f, sd]] as Node3D).global_position, .025]); see.append([(j["fh%d_%s" % [f, sd]] as Node3D).global_transform * Vector3(0, -.04, 0), .02])
			var out := Grips.push(solid, see)
			if out.length() < .003: break
			hv += gi * out / (ARM * 2.0)
		h._hand_web(sd)
	if hat_held != "": _hat_in_hand()
	elif hat_fly > 0.0:      # thrown: straight up off his head, spinning flat
		var hat: Node3D = h.j.hat; var sc := hat.global_basis.get_scale()
		hat.global_transform = Transform3D(Basis(Vector3.UP, hat_fly * 11.0).scaled_local(sc), hat.global_position + Vector3(0, hat_fly, 0))
	h.face_update(); h._rig_sync(); h._neck_skin_sync()
	if (hat_held != "" or hat_fly > 0.15) and h.fit_top: h.fit_top.visible = true; h.fit_top.layers = 1      # his hair shows while the hat is off
	_points()
	if hat_held != "" or hat_fly > 0.0: pts["HT"] = (h.j.hat as Node3D).global_position
	else: pts.erase("HT")

func _solve(sd: String, s: float, hv: Vector3, out: float) -> void:
	var j: Dictionary = h.j; var cl: Node3D = j["clav_" + sd]; var ct := _rel(cl); var sh: Node3D = j["shoulder_" + sd]; var sp0 := ct * sh.position
	var ra := A.reach(sp0, sp0 + hv * ARM * 2.0, ARM, ARM, A.elbow(out, s))
	var ay: Vector3 = -(ra[2] as Vector3); var u: Vector3 = hv.normalized(); var ep := A.elbow(out, s); ep = (ep - u * ep.dot(u)).normalized()
	var az := -(ep - ay * ep.dot(ay)).normalized(); var ab := Basis(ay.cross(az).normalized(), ay, az)
	sh.basis = ct.basis.inverse() * ab
	(j["uarm_" + sd] as Node3D).rotation = Vector3.ZERO
	(j["elbow_" + sd] as Node3D).rotation = Vector3(-acos(clampf((ra[2] as Vector3).dot(ra[3]), -1.0, 1.0)), 0, 0)

# the arm goes round the sombrero, not through it: the hand is taken out wide, then down, as little as clears the brim
func _arm(sd: String, s: float, hv: Vector3, out: float) -> void:
	_solve(sd, s, hv, out)
	var hat: Node3D = h.j.hat
	if not hat.visible or hat_held != "" or hat_back > 0.0 or hat_fly > 0.0: return
	var bs := hat.global_basis.get_scale(); var sc := minf(bs.x, minf(bs.y, bs.z))
	var keep := BRIM_GAP / sc
	if h._arm_gap(sd, hat, sc) >= keep: return
	var wide := Vector3(s * maxf(absf(hv.x), 0.75), hv.y, hv.z); var low := Vector3(wide.x, minf(hv.y, -0.3), maxf(hv.z, 0.3))
	var lo := 0.0; var hi := 1.0
	for i in 7:
		var k := (lo + hi) * 0.5
		_solve(sd, s, hv.lerp(wide, k * 2.0) if k < 0.5 else wide.lerp(low, k * 2.0 - 1.0), out)
		if h._arm_gap(sd, hat, sc) >= keep: hi = k
		else: lo = k
	_solve(sd, s, hv.lerp(wide, hi * 2.0) if hi < 0.5 else wide.lerp(low, hi * 2.0 - 1.0), out)

# the sombrero held by the brim, crown forward, just past the knuckles
func _hat_in_hand() -> void:
	var hat: Node3D = h.j.hat; var k: Node3D = h.j["fh1_" + ("r" if hat_held == "LH" else "l")]
	var sc := hat.global_basis.get_scale(); var rb: Basis = h.root.global_basis.orthonormalized()
	hat.global_transform = Transform3D((rb * Basis(Vector3.RIGHT, 1.25)).scaled_local(sc), k.global_position + rb * Vector3(0, .02, .20))

# the hair and the hat are thrown about by how fast he moves
func _hair(dt: float, vel: Vector3, cb: Basis) -> void:
	var v := (cb.inverse() * vel).limit_length(14.0)
	var tg := Vector4(clampf(v.z * 0.075, -0.5, 1.0), clampf(-v.x * 0.05, -0.5, 0.5), clampf(-0.10 - absf(v.z) * 0.012 + v.y * 0.014, -0.34, 0.12), clampf(v.x * 0.015, -0.2, 0.2))
	var st := clampf(dt, 0.001, 0.05) / 4.0
	for _i in 4:
		_hv += ((tg - _hs) * Vector4(150, 150, 420, 420) - _hv * Vector4(9, 9, 19, 19)) * st; _hs += _hv * st
	for q in [["hair_l", 1.0], ["hair_r", -1.0]]: (h.j[q[0]] as Node3D).rotation = Vector3(_hs.x, 0, _hs.y + 0.07 * float(q[1]))
	var hat: Node3D = h.j.hat
	hat.rotation = Vector3(_hs.z, 0, _hs.w); hat.position = Vector3(0, 0.07 + h.HAT_LIFT, h.HAT_BACK); hat.scale = h.HAT_FIT
	if hat_back > 0.0: hat.rotation.x -= 1.15 * hat_back; hat.position += Vector3(0, -.05, -.13) * hat_back

func _points() -> void:
	var j: Dictionary = h.j
	for q in [["LH", "fh1_r"], ["RH", "fh1_l"], ["LF", "toe_r"], ["RF", "toe_l"], ["LK", "knee_r"], ["RK", "knee_l"], ["LE", "elbow_r"], ["RE", "elbow_l"], ["HD", "head"], ["CH", "chest"], ["PE", "pelvis"]]: pts[q[0]] = (j[q[1]] as Node3D).global_position
	var hb: Basis = (j.head as Node3D).global_basis; pts["MO"] = (j.head as Node3D).global_position + hb * Vector3(0, -.07, .13)
	pts["HD"] += (j.head as Node3D).global_basis.y * 0.08

func gape(k: float) -> void: h.sing = k      # mouth wide open; -1 = as the face wants it
func face(n: String) -> void: h.mood(n)
func react(n: String, s: float) -> void: h.react(n, s)
func meshes() -> Array: return tilt.find_children("*", "MeshInstance3D", true, false)

const SHADOW := ["outfit", "sombrero"]      # all that throws one when there is a crowd
const DYED := {"suit": ["outfit", "hat_trim"]}
func outfit(skin: int) -> void: preload("res://scripts/fight/roster.gd").dye("hero", skin, meshes(), DYED, ["hat_felt"])
# what hangs off him this frame, and what his face makes of it
func dress(me, L, _dt: float) -> void:
	hoop.visible = me.powered > 0.0 and not me.hidden
	if hoop.visible:
		var k: float = L.clock * 16.0; var c: Vector3 = pts.get("PE", Vector3.ZERO)
		hoop.global_transform = Transform3D(Basis.from_euler(Vector3(sin(k) * .18, L.clock * 9.0, cos(k) * .18)).scaled(Vector3.ONE * .72), c + Vector3(cos(k) * .10, .05, sin(k) * .10))
	if L.cut.on: return
	var sick: bool = me.st == "attack" and me.mv.has("sick"); gape(1.0 if sick and me.cf >= me.mv.sick[0] and me.cf <= me.mv.sick[1] else -1.0)
	face("disgust" if sick else ("pain" if me.st in ["hurt", "tumble", "down", "stun", "held"] else ("battle_cry" if me.st in ["power", "charge"] or (me.st == "attack" and me.mv.get("smash", false)) else ("triumph" if me.clip == "win" else ("sorrow" if me.clip == "lose" else "determined")))))
