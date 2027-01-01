extends "res://scripts/fight/rig_glb.gd"
# Jeff on his boss skeleton (jeff_boss.glb): 2.17 m, hat, glasses, cape and plume; the stain and drool meshes stay hidden.

func _init() -> void:
	who = "jeff"; MODEL = "res://art/jeff_boss.glb"; SCHEME = "dot"; MID = 1.08; K = 1.15; HAS_BELLY = false
	SWAY = ["cape.0", "cape.1", "cape.2", "plume", "mullet.1", "mullet.2", "earring.L", "earring.R", "tongue.1", "tongue.2"]
	HIDE = ["Jeff_stain", "Jeff_drool"]

# props for his own moves (moves_jeff.gd): the thong in his hand for the forward tilt ("thong") and what drops out on the back air ("oops")
var thong: Node3D
var orb: Node3D
var mess: Node3D
func dress(me, L, dt: float) -> void:
	super.dress(me, L, dt)
	var on := func(k: String) -> bool: return me.st == "attack" and me.mv.has(k) and me.cf >= float(me.mv[k][0]) and me.cf <= float(me.mv[k][1])
	var t: bool = on.call("thong"); var m: bool = on.call("oops")
	if t and thong == null: thong = _make_thong()
	if m and mess == null: mess = _make_mess()
	# neutral B charging: the rainbow ball at his wrist grows with it
	var ch: bool = me.st == "attack" and me.mv.has("pat_charge") and me.pat_charge > 0.02 and me.cf <= float(me.mv.pat_charge)
	if ch and orb == null: orb = _make_orb()
	if orb:
		orb.visible = ch
		if ch:
			var full: bool = me.pat_charge >= 0.99
			var r: float = .10 + .34 * me.pat_charge + (.04 * sin(me.bt * .9) if full else 0.0)
			orb.transform = Transform3D(Basis(Vector3(.3, 1, 0).normalized(), me.bt * .35).scaled(Vector3.ONE * r), (G[_b("hand_r")] as Transform3D).origin)
			(orb.get_child(0) as MeshInstance3D).material_override.albedo_color = Color.from_hsv(fmod(me.bt * .03, 1.0), .55, 1.0, .85)
	if thong:
		thong.visible = t
		if t:
			var h: Vector3 = (G[_b("hand_r")] as Transform3D).origin; var e: Vector3 = (G[_b("lowerarm_r")] as Transform3D).origin
			var dir := (h - e).normalized()
			thong.transform = Transform3D(Basis(Vector3(0, 0, 1), clampf(dir.x * -.5, -.5, .5)), h + dir * .12)
	if mess:
		mess.visible = m
		if m:
			var hips: Transform3D = G[_b("pelvis")]
			var k: float = (me.cf - float(me.mv.oops[0])) / 15.0
			for i in mess.get_child_count():
				var c: Node3D = mess.get_child(i); var u := clampf(k * 1.6 - i * .14, 0.0, 1.0)
				c.visible = u > 0.0
				var back := -Vector3(hips.basis.z.x, 0.0, hips.basis.z.z).normalized()
				c.position = hips.origin + back * (.30 + (.36 + .09 * i) * u) + Vector3((i % 3 - 1) * .05 * u, -.10 - .80 * u * u, 0)

func _mat(c: String, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = Color(c); m.roughness = rough; return m

# the charge ball: a glowing core inside turning rainbow rings
func _make_orb() -> Node3D:
	var n := Node3D.new(); sk.add_child(n)
	var core := SphereMesh.new(); core.radius = .7; core.height = 1.4
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var a := MeshInstance3D.new(); a.mesh = core; a.material_override = m; n.add_child(a)
	var i := 0
	for c in ["ff1f2e", "ff7a00", "ffe600", "1fd83f", "00c8ff", "a020ff"]:
		var t := TorusMesh.new(); t.inner_radius = .86; t.outer_radius = 1.0
		var q := StandardMaterial3D.new(); q.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; q.albedo_color = Color(c)
		var r := MeshInstance3D.new(); r.mesh = t; r.material_override = q; r.rotation = Vector3(i * .52, i * 1.05, i * .3); n.add_child(r); i += 1
	return n

# a hot pink thong held by the waistband: the band stretched wide, the little triangle hanging under it
func _make_thong() -> Node3D:
	var n := Node3D.new(); sk.add_child(n); var pink := _mat("ff2fa0", .45); pink.emission_enabled = true; pink.emission = Color("8a0050")
	var band := TorusMesh.new(); band.inner_radius = .20; band.outer_radius = .235
	var a := MeshInstance3D.new(); a.mesh = band; a.material_override = pink; a.scale = Vector3(1.25, 1.0, .42); a.rotation.x = PI / 2.0; a.position = Vector3(0, -.08, 0); n.add_child(a)
	var pouch := PrismMesh.new(); pouch.size = Vector3(.24, .24, .04)
	var b := MeshInstance3D.new(); b.mesh = pouch; b.material_override = pink; b.position = Vector3(0, -.28, 0); b.rotation.z = PI; n.add_child(b)
	return n

func _make_mess() -> Node3D:
	var n := Node3D.new(); sk.add_child(n); var brown := _mat("5a3415", .35)
	for i in 6:
		var s := SphereMesh.new(); var r := .15 - .012 * i; s.radius = r; s.height = r * 2.0
		var q := MeshInstance3D.new(); q.mesh = s; q.material_override = brown; q.scale = Vector3(1.0, .8 + .1 * (i % 3), 1.0); n.add_child(q)
	return n

