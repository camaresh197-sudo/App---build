extends Node3D
# Trashy Mama's crib: it pops up where she snips the umbilical cord (level.cut_cord). Once the loose baby is thrown
# into it, the birth is finished and she swaps to her post-birth moveset. It stays up until the baby crawls back out
# (Mama's B after the birth), she is knocked out, or the round ends.
const W := 1.16                # long side (x, side-on to the camera)
const D := 0.62                # depth (z)
const TOP := 0.96              # top of the corner posts
const BED := 0.36              # top of the mattress
const CATCH_W := 0.72          # half width of the opening that catches a thrown baby
const CATCH_H := 2.15          # how high above the floor the opening still catches it
var x := 0.0
var y := 0.0
var is_up := false
var t := 0.0
var pop := 0.0
var mobile: Node3D
var mats := {}

func _mat(c: Color, glow := 0.0, rough := .55) -> StandardMaterial3D:
	if mats.has(c): return mats[c]
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough
	if glow > 0.0: m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = glow
	mats[c] = m
	return m

func _box(p: Node3D, size: Vector3, pos: Vector3, c: Color, glow := 0.0) -> MeshInstance3D:
	var b := BoxMesh.new(); b.size = size
	var mi := MeshInstance3D.new(); mi.mesh = b; mi.material_override = _mat(c, glow); mi.position = pos; p.add_child(mi)
	return mi

func _cyl(p: Node3D, r: float, h: float, pos: Vector3, c: Color, rot := Vector3.ZERO, glow := 0.0) -> MeshInstance3D:
	var b := CylinderMesh.new(); b.top_radius = r; b.bottom_radius = r; b.height = h; b.radial_segments = 14; b.rings = 2
	var mi := MeshInstance3D.new(); mi.mesh = b; mi.material_override = _mat(c, glow); mi.position = pos; mi.rotation = rot; p.add_child(mi)
	return mi

func _ball(p: Node3D, r: float, pos: Vector3, c: Color, sc := Vector3.ONE, glow := 0.0) -> MeshInstance3D:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = 18; s.rings = 9
	var mi := MeshInstance3D.new(); mi.mesh = s; mi.material_override = _mat(c, glow); mi.position = pos; mi.scale = sc; p.add_child(mi)
	return mi

func build(_level = null) -> void:
	var wood := Color("f6ecdb")
	var wood_dk := Color("e3d2bb")
	var gold := Color("f5be2e")
	var pink := Color("ff8fbe")
	var hot := Color("ef2a8b")
	var teal := Color("47d8c8")
	var hw := W * .5; var hd := D * .5
	# corner posts with gold ball finials
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			_cyl(self, .046, TOP, Vector3(sx * hw, TOP * .5, sz * hd), wood)
			_ball(self, .060, Vector3(sx * hw, TOP + .045, sz * hd), gold, Vector3.ONE, .18)
	# long sides (facing the camera and the back): rails and little slats
	for sz in [-1.0, 1.0]:
		var z: float = sz * hd
		_box(self, Vector3(W, .075, .065), Vector3(0, TOP - .02, z), wood)
		_box(self, Vector3(W, .065, .060), Vector3(0, BED - .02, z), wood_dk)
		for i in 7:
			var sx: float = -hw + .17 + i * (W - .34) / 6.0
			_cyl(self, .018, TOP - BED - .04, Vector3(sx, (TOP + BED) * .5 - .02, z), wood)
	# head and foot boards: a heart cut-out look with a centre bar
	for sx in [-1.0, 1.0]:
		var xx: float = sx * hw
		_box(self, Vector3(.07, .085, D), Vector3(xx, TOP - .02, 0), wood)
		_box(self, Vector3(.06, .070, D), Vector3(xx, BED - .02, 0), wood_dk)
		for i in 3:
			_cyl(self, .018, TOP - BED - .04, Vector3(xx, (TOP + BED) * .5 - .02, -.18 + i * .18), wood)
	# mattress, pillow and a cosy blanket
	_box(self, Vector3(W - .12, .11, D - .12), Vector3(0, BED - .065, 0), Color("fff7fb"))
	_ball(self, .16, Vector3(-hw + .28, BED + .02, 0), Color("ffd9ea"), Vector3(1.0, .34, 1.1))
	_box(self, Vector3(.50, .055, D - .10), Vector3(hw - .30, BED + .025, 0), hot)
	_box(self, Vector3(.06, .060, D - .10), Vector3(hw - .56, BED + .028, 0), teal)
	_box(self, Vector3(.50, .030, .07), Vector3(hw - .30, BED + .052, .12), pink)
	# little mobile: an arm from the headboard and three dangling hearts that sway
	mobile = Node3D.new(); mobile.position = Vector3(0, TOP + .30, 0); add_child(mobile)
	_cyl(self, .022, .48, Vector3(-hw, TOP + .10, 0), wood_dk, Vector3(0, 0, .35))
	_box(self, Vector3(W * .62, .03, .03), Vector3(-hw + .32, TOP + .28, 0), wood_dk)
	for q in [[-.20, 0.0, pink], [0.0, .04, gold], [.20, 0.0, teal]]:
		var hx: float = q[0]; var ln := .30 - float(q[1])
		_cyl(mobile, .008, ln, Vector3(hx, -ln * .5, 0), wood_dk)
		# a little heart: two balls and a point
		var c: Color = q[2]
		_ball(mobile, .040, Vector3(hx - .026, -ln - .02, 0), c, Vector3.ONE, .22)
		_ball(mobile, .040, Vector3(hx + .026, -ln - .02, 0), c, Vector3.ONE, .22)
		_ball(mobile, .044, Vector3(hx, -ln - .062, 0), c, Vector3(.72, 1.0, .72), .22)
	visible = false
	set_process(false)

func open_at(px: float, py: float) -> void:
	x = px; y = py; is_up = true; pop = 0.0; t = 0.0
	position = Vector3(x, y, 0.0); visible = true; scale = Vector3.ONE * .2

func settle() -> void:
	# the baby lands in it: a little squash-and-stretch bounce
	pop = .55

func close() -> void:
	is_up = false; visible = false

func is_open() -> bool: return is_up and visible

func catches(p: Vector2) -> bool:
	return is_open() and absf(p.x - x) < CATCH_W and p.y > y + 0.02 and p.y < y + CATCH_H

func tick(dt: float, _clock: float) -> void:
	if not visible: return
	t += dt; pop = minf(1.0, pop + dt * 3.2)
	var k: float = 1.0 - pow(1.0 - pop, 3.0)
	var sc: float = .2 + .8 * k + .10 * sin(k * PI)
	scale = Vector3(sc, sc, sc)
	if mobile != null:
		mobile.rotation.y = sin(t * 1.7) * .55
		mobile.rotation.z = sin(t * 1.1) * .07
