extends "res://scripts/fight/rig_glb.gd"
# Patrick on the GLB skeleton (patrick.glb): 1.84 m, mohawk and tail, belly that swells for his belly moves.

func _init() -> void:
	who = "patrick"; MODEL = "res://art/patrick.glb"; SCHEME = "pat"; MID = 0.92; K = 1.05; HAS_BELLY = true
	SWAY = ["mohawk_1", "mohawk_2", "mohawk_3", "tail_1", "tail_2", "tail_3", "pendant", "arm_tip.L", "arm_tip.R"]

# the wink (back air, "wink" in moves_patrick.gd): his blink shape barely moves, so a closed lid goes over one eye
var lid: Node3D
const EYE := Vector3(.063, .225, .128)      # the eye's front, from the head bone
func dress(me, L, dt: float) -> void:
	super.dress(me, L, dt)
	var w: bool = me.st == "attack" and me.mv.has("wink") and me.cf >= float(me.mv.wink[0]) and me.cf <= float(me.mv.wink[1])
	if w and lid == null: lid = _make_lid()
	if lid:
		lid.visible = w
		if w: lid.transform = (G[_b("head")] as Transform3D) * Transform3D(Basis(), EYE)

func _make_lid() -> Node3D:
	var n := Node3D.new(); sk.add_child(n)
	var skin := StandardMaterial3D.new(); skin.albedo_color = Color("7a1f8c"); skin.roughness = .8
	var line := StandardMaterial3D.new(); line.albedo_color = Color("1c0626"); line.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var ball := SphereMesh.new(); ball.radius = .052; ball.height = .104
	var a := MeshInstance3D.new(); a.mesh = ball; a.material_override = skin; a.scale = Vector3(1.0, 1.0, .35); n.add_child(a)
	for i in 5:      # the closed lash line, a smile of a curve
		var seg := BoxMesh.new(); seg.size = Vector3(.022, .011, .008); var b := MeshInstance3D.new(); b.mesh = seg; b.material_override = line
		var t: float = (i - 2) / 2.0; b.position = Vector3(t * .038, -.012 * (1.0 - t * t), .022); b.rotation.z = t * .55; n.add_child(b)
	return n
