extends SceneTree
func _initialize():
	var h = load("res://scripts/hero3d.gd").new(); root.add_child(h)
	for k in 3: await process_frame
	h.snap = true; h.set_expr("neutral", true); h.pose(0.0); await process_frame
	var o := {}
	for nm in ["head"]:
		var a = h.fr[nm].mesh.surface_get_arrays(0); var v := []; var u := []; var c := []
		for p in a[0]: v.append([p.x, p.y, p.z])
		for p in a[Mesh.ARRAY_TEX_UV]: u.append([p.x, p.y])
		for p in a[Mesh.ARRAY_COLOR]: c.append([p.r, p.g, p.b])
		o = {"v": v, "uv": u, "c": c}
	for n in ["bi_l","bm_l","bo_l","bi_r","bm_r","bo_r"]:
		var t: Transform3D = h.j.head.global_transform.affine_inverse() * h.fr[n].global_transform; o[n] = var_to_str(t)
	var hh = h.j.head.find_child("medhair", false, false); var ha = hh.mesh.surface_get_arrays(0); var hv := []; var hn := []
	for p in ha[0]: hv.append([p.x,p.y,p.z])
	for p in ha[1]: hn.append([p.x,p.y,p.z])
	o.hair = {"v": hv, "n": hn, "f": Array(ha[Mesh.ARRAY_INDEX])}
	var f := FileAccess.open("/tmp/pw/hero/head.json", FileAccess.WRITE); f.store_string(JSON.stringify(o)); f.close()
	for m in h.vp.find_children("*", "MeshInstance3D", true, false):
		if m.is_visible_in_tree() and m.layers != 0 and h.j.head.is_ancestor_of(m): print(m.name, " ", m.get_parent().name, " ", m.position, " mat ", m.get_active_material(0).get_class() if m.mesh and m.mesh.get_surface_count() else "-")
	print("ok"); quit()
