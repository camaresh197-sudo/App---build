extends SceneTree
# dump, in head space, every drawn mesh near the head: vertex lines "parent mesh x y z" and face lines
# "F parent mesh a b c" (indices into that mesh's vertex lines). Skinned meshes are baked to the pose. For build_hair.py.
var h
var f := 0
func _initialize() -> void:
	h = preload("res://scripts/hero3d.gd").new(); root.add_child(h)
func _process(_dt: float) -> bool:
	f += 1
	h.pose(0.0)
	if f < 10: return false
	var head: Node3D = h.j.head
	var inv := head.global_transform.affine_inverse()
	var out := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
	for mi in h.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.mesh == null or m.layers == 0 or not m.is_visible_in_tree() or m.name == "medhair": continue
		if m.skeleton != NodePath("") and m.get_node_or_null(m.skeleton) != null and m.skin != null: 
			pass
		var xf := inv * m.global_transform
		var msh: Mesh = m.mesh
		if m.skin != null: msh = m.bake_mesh_from_current_skeleton_pose()
		var aabb: AABB = xf * msh.get_aabb()
		if aabb.position.y > 0.45 or aabb.end.y < -0.45 or absf(aabb.get_center().x) > 0.5: continue
		var par := String(m.get_parent().name)
		var n := 0
		for s in msh.get_surface_count():
			var arr := msh.surface_get_arrays(s)
			var base := n
			for v in arr[Mesh.ARRAY_VERTEX]:
				var p: Vector3 = xf * v
				out.store_line("%s %s %.5f %.5f %.5f" % [par, m.name, p.x, p.y, p.z]); n += 1
			var ix = arr[Mesh.ARRAY_INDEX]
			var nv: int = arr[Mesh.ARRAY_VERTEX].size()
			var tri: Array = []
			if ix != null and ix.size() > 0: tri = Array(ix)
			else: tri = range(nv)
			for k in range(0, tri.size() - 2, 3):     # faces: indices into this mesh's vertex lines, in order
				out.store_line("F %s %s %d %d %d" % [par, m.name, base + int(tri[k]), base + int(tri[k + 1]), base + int(tri[k + 2])])
		print("MESH ", par, "/", m.name, " n=", n, " aabb=", aabb, " skinned=", m.skin != null)
	out.close()
	return true
