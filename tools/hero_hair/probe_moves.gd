extends SceneTree
# Runs the hero's auto-dance cycle and dumps, every STEP frames, each drawn non-head vertex within 0.3 m of the skull
# in head-bone space: "frame gesture part x y z" (skinned meshes baked to the pose). For check_hair.py.
var h
var f := 0
var out: FileAccess
const STEP := 6
var total := 0
func _initialize() -> void:
	h = preload("res://scripts/hero3d.gd").new(); root.add_child(h)
	h.fixed_dt = 1.0 / 30.0
	h.auto_dance = true
	out = FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
	for c in h.CYC: total += int(float(c[2]) * 30.0)
func _process(_dt: float) -> bool:
	f += 1
	h.pose(f / 30.0 * 3.2)
	if f % STEP == 0:
		var head: Node3D = h.j.head
		var inv := head.global_transform.affine_inverse()
		for mi in h.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			if m.mesh == null or m.layers == 0 or not m.is_visible_in_tree() or m.name == "medhair": continue
			if m.skin == null and _under(m, head): continue          # rigid on the head: built around
			if String(m.get_parent().name) == "neck_skin_skel": continue   # the head and neck skin: built around
			var msh: Mesh = m.mesh
			if m.skin != null: msh = m.bake_mesh_from_current_skeleton_pose()
			var xf := inv * m.global_transform
			var bb: AABB = xf * msh.get_aabb()
			if not bb.grow(0.05).intersects(AABB(Vector3(-0.3, -0.3, -0.33), Vector3(0.6, 0.6, 0.6))): continue
			var nm := String(m.get_parent().name) + "/" + String(m.name)
			for s in msh.get_surface_count():
				for v in msh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX]:
					var p: Vector3 = xf * v
					if absf(p.x) < 0.3 and absf(p.y) < 0.3 and absf(p.z + 0.035) < 0.3:
						out.store_line("%d %s %s %.4f %.4f %.4f" % [f, h.gest_cur, nm, p.x, p.y, p.z])
	if f >= total: out.close(); print("PROBE frames ", f); return true
	return false
func _under(n: Node, a: Node) -> bool:
	var p := n.get_parent()
	while p != null:
		if p == a: return true
		p = p.get_parent()
	return false
