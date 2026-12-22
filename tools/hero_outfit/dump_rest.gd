extends SceneTree
func arr(v): 
	var o := []; for p in v: o.append([snappedf(p.x,1e-5),snappedf(p.y,1e-5),snappedf(p.z,1e-5)])
	return o
func _initialize():
	var h = load("res://scripts/hero3d.gd").new(); root.add_child(h)
	for k in 3: await process_frame
	h.snap = true; h.pose(0.0); 
	for n in h.rig:
		if n in ["root","pelvis","spine","spine2","chest","neck","neck2","head","hat"] or n.split("_")[0] in ["hip","thigh","knee","shin","ankle","foot","toe","clav","shoulder","uarm","elbow","fore","hand","thumb","thtip","fg0","fg1","fg2","fg3","fh0","fh1","fh2","fh3"]:
			h.j[n].position = h.rig[n].rest; h.j[n].rotation = h.rig[n].rot
			if n != "head": h.j[n].scale = Vector3.ONE
	h.root.rotation = Vector3.ZERO
	for s in [["l",-1.0],["r",1.0]]:
		h.j["shoulder_"+s[0]].rotation = Vector3(0,0,0.70*s[1])
	h._rig_sync()
	await process_frame
	var out := {"joints":{}, "parent":{}, "mesh":{}}
	for n in h.rig:
		var t: Transform3D = h.j[n].global_transform
		out.joints[n] = [t.basis.x.x,t.basis.x.y,t.basis.x.z,t.basis.y.x,t.basis.y.y,t.basis.y.z,t.basis.z.x,t.basis.z.y,t.basis.z.z,t.origin.x,t.origin.y,t.origin.z]
		out.parent[n] = h.rig[n].parent
	for m in h.vp.find_children("*", "MeshInstance3D", true, false):
		if not m.is_visible_in_tree() or m.layers == 0 or m.mesh == null: continue
		var me = m.mesh; var xf: Transform3D = m.global_transform
		var sk: Skeleton3D = m.get_node_or_null(m.skeleton) as Skeleton3D if m.skin != null else null
		var B := []
		if sk != null:
			for k in m.skin.get_bind_count():
				var bi: int = m.skin.get_bind_bone(k)
				if bi < 0: bi = sk.find_bone(m.skin.get_bind_name(k))
				B.append(sk.global_transform * sk.get_bone_global_pose(bi) * m.skin.get_bind_pose(k))
		var V := []; var F := []
		for s in me.get_surface_count():
			var a = me.surface_get_arrays(s); var b0 := V.size()
			if sk != null and a[Mesh.ARRAY_BONES] != null:
				var nb: int = a[Mesh.ARRAY_BONES].size() / a[0].size()
				for i in a[0].size():
					var q := Vector3.ZERO
					for e in nb: 
						var w: float = a[Mesh.ARRAY_WEIGHTS][i * nb + e]
						if w > 0.0: q += (B[a[Mesh.ARRAY_BONES][i * nb + e]] * a[0][i]) * w
					V.append(q)
			else:
				for p in a[0]: V.append(xf * p)
			var ix = a[Mesh.ARRAY_INDEX]
			if ix == null or ix.size() == 0: ix = range(a[0].size())
			for i in ix: F.append(i + b0)
		var vv := PackedVector3Array(V)
		out.mesh[String(m.name)] = {"v": arr(vv), "f": F, "parent": String(m.get_parent().name)}
	var f := FileAccess.open("/tmp/pw/hero/old.json", FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close(); print("ok ", out.mesh.size()); quit()
