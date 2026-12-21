extends RefCounted
# The boss fight's hall as real 3D geometry (Wren v47). User: "the hero is sitting in a seat in the audience down and
# away from an elevated stage", "At least do 10m", "down and away. Not just straight down", and "that space between them
# should actually exist because I'm eventually going to let the hero move": so the floor, the rows of seats, the crowd,
# the floating round stage (v49; was a 10 m tower, LED wall, proscenium and speaker towers), the raked stands and the
# walls are meshes in the boss viewport's world (metres: hall floor y 0, the bosses' line z 0, +z toward the seats), not
# shapes painted on the 2D overlay. Research: docs/research/boss_hall.md.
#
# Lighting: the bosses keep their own sun and rim (layer 1); the hall is on layer 2, lit by the stage's coloured lights,
# the ambient and its own glowing parts. Fog sells the distance.

var B                                   # boss.gd (its constants: DECK, EDGE, STAGE_X, rows...)
var root: Node3D
var fan_mat: ShaderMaterial
var lip_mat: ShaderMaterial
var neon_mats: Array = []
var screen_mat: ShaderMaterial
var strobe_lights: Array = []           # v50: two thin beams, one per boss ({light, who})
var fans: Array = []                    # v49: every fan {w: seat position, row, fi, ai, pi (multimesh indices, -1 none), alive}
var fan_mm: MultiMesh
var arm_mm: MultiMesh
var phone_mm: MultiMesh
const HALL_X := 40.0                    # side walls (v49: 22; the stands' wings reach 34 m out to each side)
const HALL_H := 40.0                    # v48: room over the big screen and the raised header
const SCR_W := 28.0                     # v48 the big screen, 16:9, its bottom SCR_Y0 over the deck: the bosses stand in front
const SCR_Y0 := 6.0                     # of its lower third (their heads reach about deck + 12 on it from the hero's seat)
const STROBE_MAX_HZ := 3.0              # photosensitivity: flashes stay at or under 3 a second (one per beat is 2.4)
const BACK_Z := -17.0                   # wall behind the stage (v50 user: "Back wall past the seats isn't really needed. I am trying to eliminate
                                       # empty space": was -30; the stage's rim is at -13 and the screen at -6.75)
const BACK_HALF := 30.0                 # half width of that wall; the side walls taper to it from the end of the seat wings
const REAR_Z := 52.0                    # the horseshoe wall's far point behind the last row (v50: was a flat wall at 38)
const ROOF_EDGE := 35.0                 # y of the roof's top chord at the wall; it rises ROOF_RISE toward the hub (a crown, not a flat lid)
const ROOF_RISE := 3.0
const HALL_R := 52.0                    # v50 (user: "Why is it so square? The stadium is a horseshoe, not a box"): the hall's wall is a
                                       # horseshoe of this radius round the stage's centre, closed by the flat wall behind the stage
# v49 the stands (boss.gd EDGE, ROW0, ROW_P, ROW_RISE, ROWS, HERO_ROW): arcs round the stage's centre from one side to
# the other (a horseshoe facing it), steps of solid concrete down to the floor; radial aisles split them into
# AISLES + 1 blocks, the hero's block centred on him
const ST_SPAN := 200.0                  # deg of arc, centred on the hero (the wings come a little past level with the stage's centre)
const AISLES := 10
const AISLE_W := 1.1                    # m
const HALL_LAYER := 2
# v49 (user: "The stage should look like this a bit. Those empty spaces are glass. Also, each ring has spinning stage
# lights ... multiple spotlights pointing at the singers. The screen should be elevated above the stage. The scaffolding
# should be gone and the stage should be floating. A slight Bob up and down to show it is hovering"): a round deck of
# black steel rings and spokes with glass in every cell (the hero, under it, sees the lights through it), centred
# behind the bosses' line so its front edge runs just past their toes; no tower under it. A light ring hangs under each
# steel ring and turns; spots on floating pods and two follow spots from the back track the singers. The stage, the
# screen and everything on them hover (float_root); the room and the hero's camera move by -hover instead, so the
# bosses, their props and their flights keep their stage coordinates (boss.gd _fp_plane).
const ST_R := 13.0                      # the stage's radius
const ST_CZ := 0.0                      # its centre's z: on the bosses' line (v49, user markup: "Center on stage"; was -9, front
                                       # edge 4 m in front of them, for "Wouldn't you be able to see Jeff and patricks feet thru
                                       # it?" from the floor; the hero now looks at the deck from a metre over it)
const ST_RINGS := [1.0, 3.2, 6.4, 9.6, 13.0]
const ST_SPOKES := [8, 16, 28, 36]      # spokes between each ring and the next
const ST_DEPTH := 0.5
# v49 (user: "Glass is see thru. Wouldn't you be able to see Jeff and patricks feet thru it?"): the outer rim was 0.8 m
# deep; from the seats (about 19 deg up) its depth hid the deck up to 2.3 m behind its front, and the bosses stand 1.5 m
# behind it. At 0.3 m it hides 0.9 m, so their soles show through the glass from below.
const ST_RIM_D := 0.3
const RING_LIGHTS := [4, 6, 10, 14]      # moving heads under rings 2-5
const HOVER_A := 0.12                   # m
const HOVER_T := 4.6                    # s a bob
const LIGHT_COLS := [Color("ff2a3a"), Color("2aff6a"), Color("3a6bff"), Color("ffe23a"), Color("ff3ad8"), Color("ffffff"), Color("3afff0"), Color("ff8a2a")]
var hover := 0.0
var rise_def := 0.0                    # v54 intro: m the stage still has to lift (the room and camera ride this much higher)
var dark := 0.0                        # v54 intro: 1 = the stage is unlit (the colour of its shaft)
var panel_on := 0.0                    # v55 intro: the screen shows its countdown card, so it is lit whatever `dark` says
var lid_open := 1.0                    # v55 intro: 0 = the shaft's lid is shut, 1 = slid open (and gone once the stage has passed)
var spot_k := 1.0                      # v55 intro: 0 = every spot off (none on the spot where the bosses will stand), 1 = on
var rig: Node3D                        # the screen, its truss and the spot pods (hidden while the stage is still deep in the shaft)
var lid_l: Node3D
var lid_r: Node3D
var base: Node3D
var float_root: Node3D
var cur: Node3D                          # where _add / _multi put things
var ring_piv: Array = []                 # one pivot per light ring (turns)
var heads: Array = []                    # {piv: beam pivot, tilt, ph}
var spots: Array = []                    # {piv: cone pivot, light: SpotLight3D, who: "J"/"P", off}
var dots_mm: MultiMesh
# v56 Pillar of Jeff reuse: build the same stadium WITHOUT the duet's floating stage / screen / spots, with a breakable
# roof cap over the centre (radius PILLAR_HOLE_R) and the lowest PILLAR_INNER_ROWS seating rows left out so the arena
# floor + the pillar's seat-lift orbit (r 17.5) stay clear. boss.gd leaves this false (its hall is untouched).
const PILLAR_HOLE_R := 21.0
const PILLAR_INNER_ROWS := 6
var pillar_mode := false
var crowd_lite := false             # anthem level (set before build): cheaper crowd, see _seats()
var roof_cap_root: Node3D            # breakable inner roof cap (skin + cap trusses/ribs); hidden by the Pillar after the roof break

func build(parent: Node, b) -> void:
	B = b
	base = Node3D.new(); base.name = "Hall"; parent.add_child(base)
	root = Node3D.new(); root.name = "Room"; base.add_child(root)
	float_root = Node3D.new(); float_root.name = "Float"; base.add_child(float_root)
	if pillar_mode:
		# Pillar arena: the Jeff & Patrick duet hall shell only (room walls/floor, roof + trusses with the centre hole,
		# steep horseshoe stands full of fans, coloured hall wash). No floating stage/shaft/screen/spots (the Pillar has its own).
		cur = root; _room(); _seats(); _lights(); _pillar_rim_rubble()
		cur = root
		return
	cur = root; _room(); _shaft(); _lid(); _seats(); _lights()
	cur = float_root; _stage()
	# v55 (user: "Don't make the led screen attached to the platform"): the screen, its truss and the pods hang from the room
	# (the roof steel), not from the stage, so they stay put while the stage rises; _lid_tick keeps them bobbing as before
	rig = Node3D.new(); rig.name = "Rig"; root.add_child(rig)
	cur = rig; _screen(); _spots()
	cur = root

func tick(t: float) -> void:
	var beat: float = B.BEAT
	if fan_mat: fan_mat.set_shader_parameter("song_t", t)
	if pillar_mode:
		# pillar arena: fans bob on the beat via the shader; no stage rig, no hover, no strobes
		return
	var pulse := 0.6 + 0.4 * absf(sin(t * PI / beat))
	lip_mat.set_shader_parameter("glow", 1.2 + 0.9 * pulse)
	for m in neon_mats: (m as ShaderMaterial).set_shader_parameter("beat", (0.8 + 0.5 * pulse) * (1.0 - dark))
	screen_mat.set_shader_parameter("dim", 1.0 - dark * (1.0 - panel_on))
	screen_mat.set_shader_parameter("song_t", t)
	# v49 the hover: the room (and boss.gd's camera) go down as the stage would go up
	# Use the tick time, not wall time: fast/offline (--fixed-fps) renders must keep the same motion.
	var now := t
	hover = HOVER_A * sin(now * TAU / HOVER_T) - rise_def
	root.position.y = -hover
	if rig != null: rig.position.y = HOVER_A * sin(now * TAU / HOVER_T)     # = the old fixed-in-the-world place once the stage is up
	_lid_tick()
	# v50 (user: "Those lights shouldn't circle. They should just have the spotlights move around the arena"): the fixtures
	# under the stage stay put; only each head's beam sweeps round the arena (yaw, alternate ways per ring) and in and out
	for h in heads:
		var pv := h.piv as Node3D
		pv.rotation.x = float(h.tilt) + 0.35 * sin(now * 0.9 + float(h.ph))
		pv.rotation.y = float(h.ph) + now * float(h.spd)
	_spots_tick(now)
	for i in hop: _place_fan(i, 0.35 + 0.3 * absf(sin(t * 9.0 + i)))
	# v48 the strobes: a hard white flash on the beat, decaying in 70 ms. The panels flash every beat; the two thin beams
	# on the bosses only on the second half of every 4 bars (it would wear on the eyes all song)
	var bt := fposmod(t, beat); var b := int(floor(t / beat))
	var f := clampf(1.0 - bt / 0.07, 0.0, 1.0) if t >= 0.0 and beat >= 1.0 / STROBE_MAX_HZ else 0.0
	var sf := 1.2 * f if (b / 4) % 4 >= 2 else 0.0
	for sb in strobe_lights:
		var sl: SpotLight3D = sb.light
		sl.visible = sf > 0.0
		sl.light_energy = sf
		if sf > 0.0:
			var c: Dictionary = B.J if sb.who == "J" else B.P
			if not (c.node as Node3D).visible: c = B.J
			var tgt := (c.node as Node3D).global_position + Vector3(0, float(c.h) * float(B.BOSS_S) * 0.6, 0)
			var dir := tgt - sl.global_position
			if dir.length() > 0.5: sl.global_transform = Transform3D(Basis.looking_at(dir.normalized(), Vector3.UP), sl.global_position)

# is any part of the big screen quad in the main camera's view?  Used to skip the close-up
# viewport while the hero looks down or sideways, when the feed cannot be seen (the last
# texture stays on the material for the frame the screen comes back).
func screen_in_view(cam: Camera3D) -> bool:
	if cam == null or not cam.is_inside_tree(): return true
	var vp := cam.get_viewport()
	if vp == null: return true
	var sz := Vector2(vp.size)
	var y0: float = _scr_y0()
	var h := SCR_W * 9.0 / 16.0
	var z: float = B.STAGE_BACK + 0.26
	for iy in 5:                            # bottom row first: the default view shows the screen's lower part
		var wy := lerpf(y0 - 0.6, y0 + h + 0.6, iy / 4.0)
		for ix in 5:
			var w := Vector3(lerpf(-SCR_W * 0.5 - 0.6, SCR_W * 0.5 + 0.6, ix / 4.0), wy, z)
			if cam.is_position_behind(w): continue
			var p := cam.unproject_position(w)
			if p.x >= -80.0 and p.y >= -80.0 and p.x <= sz.x + 80.0 and p.y <= sz.y + 80.0: return true
	return false

# ---------------------------------------------------------------- helpers
func _mat(col: Color, rough := 0.9, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = rough; m.metallic = metal
	return m
func _glow(col: Color, energy := 2.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col; m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = energy
	return m
func _hall_layer() -> int:
	return 1 if pillar_mode else HALL_LAYER
func _add(mesh: Mesh, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.position = pos; mi.rotation = rot
	mi.material_override = mat; mi.layers = _hall_layer()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cur.add_child(mi)
	return mi
func _box(size: Vector3, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var bm := BoxMesh.new(); bm.size = size
	return _add(bm, pos, mat, rot)
func _multi(mesh: Mesh, xf: Array, mat: Material, custom := []) -> MultiMeshInstance3D:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = custom.size() > 0
	mm.mesh = mesh; mm.instance_count = xf.size()
	for i in xf.size():
		mm.set_instance_transform(i, xf[i])
		if custom.size() > 0: mm.set_instance_custom_data(i, custom[i])
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = mat; mi.layers = _hall_layer()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cur.add_child(mi)
	return mi
# A MultiMesh is frustum-culled as one box, so a single 3,500-fan ring is never culled even when the camera
# (26 deg vertical fov in the boss fight) only sees the seats straight ahead. The old 8 angular sectors were still
# one wedge x all 35 rows: the camera sits inside the ring, so every wedge's AABB straddled it and all 6 fan/seat
# batches were submitted in the default view (the 8x1 split culled nothing). Split by azimuth x radial band instead
# (16 sectors x 4 bands = 64 cells, rows 1-9 / 10-21 / 22-28 / 29-35): the default view now submits ~11% of the
# crowd, and every instance keeps its exact transform, custom data and material. Returns [[MMI, [instance ids]], ...].
const SECTORS := 16
const RBANDS := 4
const CELLS := SECTORS * RBANDS
func _cell_of(xf: Transform3D) -> int:
	var o := xf.origin
	var a := atan2(o.x, o.z - ST_CZ)
	var sec := clampi(int(floor((a + PI) / TAU * SECTORS)), 0, SECTORS - 1)
	var r := sqrt(o.x * o.x + (o.z - ST_CZ) * (o.z - ST_CZ))
	var r0: float = B.EDGE + B.ROW0
	var rp: float = B.ROW_P
	var low_end: float = r0 + (float(B.ROWS) - 1.0) * rp
	var up0: float = low_end + rp + float(B.UP_GAP)
	var b1: float = r0 + 8.5 * rp                 # rows 1-9 -> 10
	var b2: float = up0 - 0.5                     # lower back + concourse -> upper tier
	var b3: float = up0 + 6.5 * rp                # upper rows 22-28 -> 29-35
	var band := 0
	if r >= b3: band = 3
	elif r >= b2: band = 2
	elif r >= b1: band = 1
	if pillar_mode:
		# Pillar's cameras see the whole bowl (Act 1 wide / climb looking up): use 4 azimuth sectors x 2 radial bands = 8 cells
		# instead of 64 -> ~8x fewer MultiMeshInstance nodes to traverse per frame, still culled front/back
		var sec4 := clampi(int(floor((a + PI) / TAU * 4.0)), 0, 3)
		return (4 if band >= 2 else 0) + sec4
	return band * SECTORS + sec
func _multi_split(mesh: Mesh, xf: Array, mat: Material, custom: Array = []) -> Array:
	var parts: Array = []
	for _i in CELLS: parts.append({"xf": [], "cu": [], "id": []})
	for i in xf.size():
		var p: Dictionary = parts[_cell_of(xf[i])]
		p.xf.append(xf[i]); p.id.append(i)
		if custom.size() > 0: p.cu.append(custom[i])
	var out: Array = []
	for p in parts:
		if p.xf.is_empty(): continue
		out.append([_multi(mesh, p.xf, mat, p.cu), p.id])
	return out
# fill global-instance -> [multimesh, local index] maps for the fan batches
func _slots(chunks: Array) -> Dictionary:
	var d := {}
	for ch in chunks:
		var mm: MultiMesh = (ch[0] as MultiMeshInstance3D).multimesh
		var ids: Array = ch[1]
		for li in ids.size(): d[int(ids[li])] = [mm, li]
	return d
# one mesh from several primitive meshes, each placed by its transform
func _combine(parts: Array) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for p in parts: st.append_from(p[0], 0, p[1])
	st.generate_normals()
	return st.commit()
func _bx(size: Vector3) -> BoxMesh:
	var bm := BoxMesh.new(); bm.size = size; return bm
func _xf(pos: Vector3, rot := Vector3.ZERO) -> Transform3D:
	return Transform3D(Basis.from_euler(rot), pos)
func _hash(a: float, b: float) -> float:
	return fposmod(sin(a * 12.9898 + b * 78.233) * 43758.5453, 1.0)

# ---------------------------------------------------------------- the room
func _hz(th: float, r: float, y: float) -> Vector3:      # a point on the horseshoe: th from the hero's side (+z), r from the stage's centre
	return Vector3(r * sin(th), y, ST_CZ + r * cos(th))
# the hall's outline, as the wall frame's column positions (x, z) in order round it: the horseshoe arc over the seat wings
# (a column every 10 deg), then straight walls tapering in behind the stage and across its back, columns about 8.5 m apart.
# Every roof truss runs to one of these, so the roof and the wall are joined at the columns
func _bpts() -> Array:
	var rf := HALL_R - 0.5
	var pts: Array = []
	var thw := deg_to_rad(ST_SPAN * 0.5)
	var na := int(round(2.0 * thw / deg_to_rad(10.0)))
	for i in na + 1:
		var th := -thw + 2.0 * thw * i / na
		pts.append(Vector2(rf * sin(th), ST_CZ + rf * cos(th)))
	var ep: Vector2 = pts[na]; var em: Vector2 = pts[0]
	var cp := Vector2(BACK_HALF - 0.5, BACK_Z + 0.5); var cm := Vector2(-(BACK_HALF - 0.5), BACK_Z + 0.5)
	var n1 := maxi(1, int(round(ep.distance_to(cp) / 8.5)))
	for i in range(1, n1): pts.append(ep.lerp(cp, float(i) / n1))
	pts.append(cp)
	var n2 := maxi(2, int(round(cp.distance_to(cm) / 8.5)))
	for i in range(1, n2): pts.append(cp.lerp(cm, float(i) / n2))
	pts.append(cm)
	var n3 := maxi(1, int(round(cm.distance_to(em) / 8.5)))
	for i in range(1, n3): pts.append(cm.lerp(em, float(i) / n3))
	return pts
func _room() -> void:
	var floor_m := _mat(Color("1c1024"), 0.75)
	var fc := CylinderMesh.new(); fc.top_radius = HALL_R + 0.5; fc.bottom_radius = HALL_R + 0.5; fc.height = 0.2; fc.radial_segments = 96
	_add(fc, Vector3(0, -0.1, ST_CZ), floor_m)
	var wall := _mat(Color("1a0d24"), 1.0); wall.cull_mode = BaseMaterial3D.CULL_DISABLED
	var bp := _bpts(); var nbp := bp.size()
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var wh := ROOF_EDGE + 0.5
	for k in nbp:
		var q0: Vector2 = bp[k]; var q1: Vector2 = bp[(k + 1) % nbp]
		var o0 := q0 * (1.0 + 0.5 / maxf(q0.length(), 1.0)); var o1 := q1 * (1.0 + 0.5 / maxf(q1.length(), 1.0))     # 0.5 m behind the frame
		var p00 := Vector3(o0.x, 0.0, o0.y); var p01 := Vector3(o0.x, wh, o0.y); var p10 := Vector3(o1.x, 0.0, o1.y); var p11 := Vector3(o1.x, wh, o1.y)
		for v in [p00, p01, p10, p10, p01, p11]: st.add_vertex(v)
	st.generate_normals()
	_add(st.commit(), Vector3.ZERO, wall)
	var sc: Array = []
	for k in range(0, nbp, 2):                                             # wall sconces
		var q: Vector2 = bp[k]
		var th := atan2(q.x, q.y - ST_CZ)
		var inw := -q.normalized() * 0.35
		sc.append(Transform3D(Basis.from_euler(Vector3(0, th, 0)), Vector3(q.x + inw.x, 24.6, q.y + inw.y)))
	_multi_split(_bx(Vector3(0.3, 0.5, 0.12)), sc, _glow(Color(1.0, 0.7, 0.4), 1.6))
	for sd in [-1.0, 1.0]:
		var ex := _box(Vector3(0.9, 0.35, 0.1), _hz(sd * PI * 0.5, HALL_R - 0.35, 27.0), _glow(Color(0.2, 1.0, 0.35), 2.0))
		ex.rotation.y = sd * PI * 0.5
	var roof := _mat(Color("0e0614"), 1.0); roof.cull_mode = BaseMaterial3D.CULL_DISABLED
	if pillar_mode:
		# roof skin: outer annulus only (from the breakable hole radius to the wall); the inner cap is a separate node
		var oc := CylinderMesh.new(); oc.top_radius = PILLAR_HOLE_R; oc.bottom_radius = HALL_R + 0.5; oc.height = ROOF_RISE + 0.6
		oc.radial_segments = 96; oc.cap_top = false; oc.cap_bottom = false
		_add(oc, Vector3(0, ROOF_EDGE + 0.5 + (ROOF_RISE) * 0.5, ST_CZ), roof)
	else:
		var cc := CylinderMesh.new(); cc.top_radius = 5.0; cc.bottom_radius = HALL_R + 0.5; cc.height = ROOF_RISE + 0.6; cc.radial_segments = 96; cc.cap_top = false; cc.cap_bottom = false
		_add(cc, Vector3(0, ROOF_EDGE + 0.5 + (ROOF_RISE) * 0.5, ST_CZ), roof)      # the roof's skin: a shallow cone over the trusses
	_ceiling(); _wall_frames()

# ---------------------------------------------------------------- v50 real-arena scaffolding
# one steel member (a thin box) from a to b, w thick, as a multimesh instance transform
func _beam(a: Vector3, b: Vector3, w: float) -> Transform3D:
	var d := b - a; var L := d.length()
	var up := Vector3.RIGHT if absf(d.normalized().y) > 0.9 else Vector3.UP
	var bs := Basis.looking_at(d / L, up)
	return Transform3D(Basis(bs.x * w, bs.y * w, bs.z * L), (a + b) * 0.5)
# a Warren box-truss seen from the side: top and bottom chords, a vertical at each node, alternating diagonals
func _truss(out: Array, p0: Vector3, p1: Vector3, depth: float, panel: float, w: float) -> void:
	var n := maxi(2, int(round((p1 - p0).length() / panel)))
	var dn := Vector3(0, -depth, 0)
	out.append(_beam(p0, p1, w * 1.6)); out.append(_beam(p0 + dn, p1 + dn, w * 1.6))
	for i in n + 1:
		var t := p0.lerp(p1, float(i) / n)
		out.append(_beam(t, t + dn, w))
		if i < n:
			var t2 := p0.lerp(p1, float(i + 1) / n)
			if i % 2 == 0: out.append(_beam(t, t2 + dn, w))
			else: out.append(_beam(t + dn, t2, w))
# v50 (user: "Wall and ceiling scaffolding like real stadiums", Haiku research): primary box trusses across the hall at
# about 17 m centres, 3 m deep (span/25), the roof's own steel hard under the ceiling; under them a rigging grid of
# lighter trusses every 10 m running the other way, 1 m below the primaries' bottom chords. Dark matte steel, as arenas
# paint their ceilings so the ducts disappear
const CEIL_STEEL := Color("453e5e")
func _roof_y(r: float) -> float:                         # the roof's top-chord height at radius r (v50: a crown, highest at the hub)
	return ROOF_EDGE + ROOF_RISE * (1.0 - clampf((r - 5.0) / (HALL_R - 0.5 - 5.0), 0.0, 1.0))
func _ceiling() -> void:
	var steel := _mat(CEIL_STEEL, 0.55, 0.3)
	var out: Array = []
	var bp := _bpts(); var n := bp.size()
	var rr_ := []; var th_ := []
	for q in bp:
		rr_.append((q as Vector2 - Vector2(0.0, ST_CZ)).length()); th_.append(atan2(q.x, q.y - ST_CZ))
	# one radial roof truss to every wall column (Sphere / Stadium Australia pattern): the even ones are primaries from the hub
	# ring, the odd ones shorter secondaries from the first rigging ring. Each rests on its column head on a bearing shoe
	for k in n:
		var q: Vector2 = bp[k]; var re: float = rr_[k]; var th: float = th_[k]
		var r0 := 5.0 if k % 2 == 0 else 14.0
		if re > r0 + 4.0: _truss(out, _hz(th, r0, _roof_y(r0)), Vector3(q.x, _roof_y(re), q.y), 3.0, 2.7, 0.18)
		out.append(_beam(Vector3(q.x, ROOF_EDGE - 3.4, q.y), Vector3(q.x, ROOF_EDGE - 2.8, q.y), 0.7))
		# the perimeter ring beam along the wall, joining the heads
		var q2: Vector2 = bp[(k + 1) % n]
		_truss(out, Vector3(q.x, _roof_y(re), q.y), Vector3(q2.x, _roof_y(rr_[(k + 1) % n]), q2.y), 3.0, 2.7, 0.18)
	if not pillar_mode:
		# the hub: a compression ring joining the primaries (pillar_mode: that ring is part of the breakable roof cap)
		var prim: Array = []
		for k in range(0, n, 2): prim.append(k)
		for m in prim.size():
			var k0: int = prim[m]; var k1: int = prim[(m + 1) % prim.size()]
			_truss(out, _hz(th_[k0], 5.0, _roof_y(5.0)), _hz(th_[k1], 5.0, _roof_y(5.0)), 3.0, 2.7, 0.18)
	# the rigging grid: rings hung 1 m under the radials, a node at each radial, a hanger at each crossing; a chord is
	# only built when both its ends are inside the walls (pillar_mode: ring 14 is inside the hole -> cap only)
	for rr in [14.0, 28.0, 41.0]:
		var ry := _roof_y(rr) - 4.0
		for k in n:
			var k1 := (k + 1) % n
			if float(rr_[k]) < rr + 1.0 or float(rr_[k1]) < rr + 1.0: continue
			_truss(out, _hz(th_[k], rr, ry), _hz(th_[k1], rr, ry), 1.4, 1.5, 0.12)
			if k % 2 == 0 or rr > 14.0: out.append(_beam(_hz(th_[k], rr, ry + 1.0), _hz(th_[k], rr, ry), 0.12))
	if not pillar_mode:
		_multi_split(_bx(Vector3(1, 1, 1)), out, steel)
		return
	# pillar_mode: beams whose midpoint is inside the hole radius go into the breakable cap; the rest stay as the outer roof
	var outer: Array = []; var inner: Array = []
	for t in out:
		var tf: Transform3D = t
		var hx := tf.origin.x; var hz := tf.origin.z - ST_CZ
		if sqrt(hx * hx + hz * hz) < PILLAR_HOLE_R: inner.append(t)
		else: outer.append(t)
	# ragged torn hole rim (always outside the cap): a broken ring beam + bent truss stubs + hanging roof panels round the hole
	var rng := RandomNumberGenerator.new(); rng.seed = 56147
	var rim_y := _roof_y(PILLAR_HOLE_R) - 1.5
	for k in 36:
		var a0 := TAU * float(k) / 36.0; var a1 := TAU * float(k + 1) / 36.0
		outer.append(_beam(Vector3(sin(a0) * (PILLAR_HOLE_R + 0.25), rim_y + rng.randf_range(-0.25, 0.2), ST_CZ + cos(a0) * (PILLAR_HOLE_R + 0.25)),
			Vector3(sin(a1) * (PILLAR_HOLE_R + 0.25), rim_y + rng.randf_range(-0.25, 0.2), ST_CZ + cos(a1) * (PILLAR_HOLE_R + 0.25)), 0.55))
	for k in 22:
		var a := TAU * float(k) / 22.0 + rng.randf_range(-0.1, 0.1)
		var r0b := PILLAR_HOLE_R - rng.randf_range(0.2, 1.4)
		var p0 := Vector3(sin(a) * r0b, rim_y + rng.randf_range(-0.2, 0.5), ST_CZ + cos(a) * r0b)
		var ln := rng.randf_range(1.4, 3.8)
		var twist := rng.randf_range(-0.9, 0.9)
		var p1 := p0 + Vector3(sin(a) * cos(twist) * ln, -sin(twist) * ln - 0.5, cos(a) * cos(twist) * ln)
		outer.append(_beam(p0, p1, rng.randf_range(0.16, 0.4)))
	var panels: Array = []
	for k in 24:
		var a := TAU * float(k) / 24.0 + rng.randf_range(-0.09, 0.09)
		var rp := PILLAR_HOLE_R + rng.randf_range(-1.2, 0.9)
		panels.append(Transform3D(Basis.from_euler(Vector3(rng.randf_range(-0.5, 0.5), -a, rng.randf_range(0.4, 1.2))), Vector3(sin(a) * rp, _roof_y(rp) - rng.randf_range(0.6, 1.6), ST_CZ + cos(a) * rp)))
	_multi_split(_bx(Vector3(1.0, 0.12, 1.0)), panels, _mat(Color("1a1026"), 0.95))
	_multi_split(_bx(Vector3(1, 1, 1)), outer, steel)
	# the breakable cap node: inner trusses + hub ring + inner skin + ribs (hidden as one node when the pillar punches through)
	roof_cap_root = Node3D.new(); roof_cap_root.name = "RoofCap"; root.add_child(roof_cap_root)
	cur = roof_cap_root
	_multi_split(_bx(Vector3(1, 1, 1)), inner, steel)
	_pillar_cap_skin(steel)
	cur = root

func _pillar_cap_skin(steel: Material) -> void:
	# shallow cone cap from the roof hub to the hole radius, matching the outer roof skin slope, + hub ring and cap ribs
	var roof := _mat(Color("110a1a"), 1.0); roof.cull_mode = BaseMaterial3D.CULL_DISABLED
	var y_hi := ROOF_EDGE + 0.5 + ROOF_RISE + 0.3
	var y_lo := ROOF_EDGE + 0.5 + ROOF_RISE * 0.5 - 0.35
	var c := CylinderMesh.new(); c.top_radius = 0.35; c.bottom_radius = PILLAR_HOLE_R; c.height = y_hi - y_lo
	c.radial_segments = 64; c.cap_top = true; c.cap_bottom = true
	_add(c, Vector3(0, (y_hi + y_lo) * 0.5, ST_CZ), roof)
	var ribs: Array = []
	var n := 40
	for k in n:
		var a0 := TAU * float(k) / n; var a1 := TAU * float(k + 1) / n
		ribs.append(_beam(_hz(a0, 5.0, _roof_y(5.0) - 0.2), _hz(a1, 5.0, _roof_y(5.0) - 0.2), 0.42))
	for k in 16:
		var a := TAU * float(k) / 16.0
		ribs.append(_beam(_hz(a, 5.0, _roof_y(5.0) - 0.15), _hz(a, PILLAR_HOLE_R - 0.3, _roof_y(PILLAR_HOLE_R - 0.3) - 0.1), 0.3))
	# a hung ring of warm lamp beads under the cap (stage rig look, dies with the cap)
	var beads: Array = []
	for k in 24:
		var a := TAU * float(k) / 24.0
		beads.append(_xf(_hz(a, 9.5, _roof_y(9.5) - 2.2)))
	_multi_split(_bx(Vector3(1, 1, 1)), ribs, steel)
	_multi_split(_bx(Vector3(0.55, 0.55, 0.55)), beads, _glow(Color(1.0, 0.72, 0.4), 1.6))

func _pillar_rim_rubble() -> void:
	# dark broken concrete/steel wedges at the floor edge of the lowest remaining row (hides the seam of the inner cut rows)
	var rng := RandomNumberGenerator.new(); rng.seed = 9921
	var chunks: Array = []
	var r := 20.6
	for k in 18:
		var a := TAU * float(k) / 18.0 + rng.randf_range(-0.08, 0.08)
		chunks.append(Transform3D(Basis.from_euler(Vector3(rng.randf_range(-0.3, 0.3), -a, rng.randf_range(-0.2, 0.2))).scaled(Vector3(rng.randf_range(1.6, 3.4), rng.randf_range(0.5, 1.2), rng.randf_range(0.8, 1.6))), Vector3(sin(a) * r, 0.45, ST_CZ + cos(a) * r)))
	_multi_split(_bx(Vector3(1, 1, 1)), chunks, _mat(Color("16101f"), 0.95))

# v50 walls (Haiku research: 6.5-8.5 m column bays, horizontal girt bands, X bracing in alternate bays, dark steel, a
# catwalk high up): exposed steel columns every ~8 m up each wall, girts every 5 m, an X in alternate bays on alternate
# bands, a catwalk with a handrail at 31 m. `n` points inward; `t` runs along the wall
func _wall_frame(out: Array, o: Vector3, t: Vector3, n: Vector3, length: float, bay: float) -> void:
	var nb := maxi(2, int(round(length / bay))); var bw := length / nb
	var h := ROOF_EDGE - 3.25
	for i in nb + 1:
		var c := o + t * (bw * i)
		out.append(_beam(c, c + Vector3(0, h, 0), 0.5))
	for k in 6:
		var y := 5.0 * (k + 1)
		out.append(_beam(o + Vector3(0, y, 0), o + t * length + Vector3(0, y, 0), 0.26))
		if k % 2 == 0:
			for i in nb:
				if (i + k / 2) % 2 == 0:
					var a0 := o + t * (bw * i); var a1 := o + t * (bw * (i + 1))
					out.append(_beam(a0 + Vector3(0, y, 0), a1 + Vector3(0, y + 5.0, 0), 0.14))
					out.append(_beam(a1 + Vector3(0, y, 0), a0 + Vector3(0, y + 5.0, 0), 0.14))
	# the catwalk: a thin deck and its handrail, standing off the wall
	var cw := o + n * 0.9
	out.append(_beam(cw + Vector3(0, 30.6, 0), cw + t * length + Vector3(0, 30.6, 0), 1.4))
	var ch := cw + n * 0.65
	out.append(_beam(ch + Vector3(0, 31.7, 0), ch + t * length + Vector3(0, 31.7, 0), 0.07))
	for i in nb * 2 + 1:
		var c2 := ch + t * (length * i / float(nb * 2))
		out.append(_beam(c2 + Vector3(0, 30.6, 0), c2 + Vector3(0, 31.7, 0), 0.07))
func _wall_frames() -> void:
	var steel := _mat(Color("453e5e"), 0.55, 0.3)
	var out: Array = []
	var bp := _bpts(); var n := bp.size()
	var h := ROOF_EDGE - 3.25
	var panels: Array = []; var strips: Array = []
	for i in n:
		var a: Vector2 = bp[i]; var b: Vector2 = bp[(i + 1) % n]
		out.append(_beam(Vector3(a.x, 0.0, a.y), Vector3(a.x, h, a.y), 0.5))
		var t := (b - a).normalized()
		var nm := Vector2(-t.y, t.x)
		if nm.dot(-(a + b) * 0.5) < 0.0: nm = -nm                          # toward the stage's centre
		for k in 6:
			var y := 5.0 * (k + 1)
			out.append(_beam(Vector3(a.x, y, a.y), Vector3(b.x, y, b.y), 0.26))
			if k % 2 == 0 and (i + k / 2) % 2 == 0:
				out.append(_beam(Vector3(a.x, y, a.y), Vector3(b.x, y + 5.0, b.y), 0.14))
				out.append(_beam(Vector3(b.x, y, b.y), Vector3(a.x, y + 5.0, a.y), 0.14))
		# the catwalk by the roof line, standing off the wall, with its handrail
		var c0 := a + nm * 0.9; var c1 := b + nm * 0.9; var r0 := a + nm * 1.55; var r1 := b + nm * 1.55
		out.append(_beam(Vector3(c0.x, 30.6, c0.y), Vector3(c1.x, 30.6, c1.y), 1.4))
		out.append(_beam(Vector3(r0.x, 31.7, r0.y), Vector3(r1.x, 31.7, r1.y), 0.07))
		out.append(_beam(Vector3(r0.x, 30.6, r0.y), Vector3(r0.x, 31.7, r0.y), 0.07))
		var pa := a + nm * 0.35; var pb := b + nm * 0.35
		panels.append([Vector3(pa.x, 28.0, pa.y), Vector3(pb.x, 28.0, pb.y), i % 2])
		var sa := a + nm * 0.25; var sb := b + nm * 0.25
		strips.append(_beam(Vector3(sa.x, 25.8, sa.y), Vector3(sb.x, 25.8, sb.y), 0.12))
	for sh in [0, 1]:
		var px: Array = []
		for pn in panels:
			if int(pn[2]) != sh: continue
			var a3: Vector3 = pn[0]; var b3: Vector3 = pn[1]
			var d := b3 - a3; var L := d.length() - 0.7
			var bs := Basis.looking_at(d.normalized(), Vector3.UP)
			px.append(Transform3D(Basis(bs.x * 0.25, bs.y * 3.6, bs.z * L), (a3 + b3) * 0.5))
		_multi_split(_bx(Vector3(1, 1, 1)), px, _mat(Color("2a2048") if sh == 0 else Color("1d1738"), 0.9))
	_multi_split(_bx(Vector3(1, 1, 1)), strips, _glow(Color(1.0, 0.72, 0.4), 1.8))
	_multi_split(_bx(Vector3(1, 1, 1)), out, steel)

# ---------------------------------------------------------------- v49 the floating stage
func _ring_xf(r: float, a: float, y: float) -> Transform3D:      # a beam's centre on a circle, its length along the tangent
	return _xf(Vector3(r * cos(a), y, ST_CZ + r * sin(a)), Vector3(0, -a - PI * 0.5, 0))
func _cone(len: float, r0: float, r1: float, col: Color) -> MeshInstance3D:
	# an additive light shaft along -Z from its node: r0 at the source, r1 at len
	var cy := CylinderMesh.new(); cy.top_radius = r1; cy.bottom_radius = r0; cy.height = len; cy.cap_top = false; cy.cap_bottom = false
	cy.radial_segments = 16; cy.rings = 1
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.albedo_color = col
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_receive_shadows = true
	var mi := MeshInstance3D.new(); mi.mesh = cy; mi.material_override = m; mi.layers = _hall_layer()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.rotation = Vector3(-PI * 0.5, 0, 0); mi.position = Vector3(0, 0, -len * 0.5)
	return mi

# v50 (user: "the space from the stage to hole should be a cylinder that matches the style of the stage. Not glass but the same
# blue color of the middle of the stage... leave a small amount of space so the stage can still float", then "the tower should
# match that style that the stage was", then "I want the scaffolding. Also, that is too bright"): scaffolding in the
# stage's own near-black steel (rings, posts, X bracing; the photo and the gasometer) over a dark wall ("not see thru"), no glow, floor to
# SHAFT_GAP under the deck. It belongs to the room, so the stage's bob shows the gap
const SHAFT_GAP := 0.8
const SHAFT_R := 13.55                  # user: "very very slightly wider than the stage. Just enough so it can float up out of it":
                                       # the frame's centre; its wall (13.36) clears the deck's rim lip (13.3) by 0.06 m ("less than 0.1m around")
const SHAFT_POSTS := 36                 # as many as the stage's outer spokes
const SHAFT_BANDS := 4                  # horizontal steel rings up the wall
func _shaft() -> void:
	var D: float = B.DECK
	var top := D - ST_DEPTH - SHAFT_GAP
	var steel := _mat(Color("141019"), 0.35, 0.7)
	# "Like that but not see thru": a dark wall just inside the frame, the stage's own near-black violet, so the scaffolding
	# is solid from outside
	var wall := StandardMaterial3D.new(); wall.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; wall.albedo_color = Color(0.09, 0.07, 0.24)
	var cy := CylinderMesh.new(); cy.top_radius = SHAFT_R - 0.19; cy.bottom_radius = SHAFT_R - 0.19; cy.height = top
	cy.cap_top = false; cy.cap_bottom = false; cy.radial_segments = 72; cy.rings = 1
	_add(cy, Vector3(0, top * 0.5, ST_CZ), wall)
	var rr := SHAFT_R
	var px: Array = []
	for i in SHAFT_POSTS:
		var a := (i + 0.5) * TAU / SHAFT_POSTS
		px.append(_xf(Vector3(rr * cos(a), top * 0.5, ST_CZ + rr * sin(a)), Vector3(0, -a - PI * 0.5, 0)))
	_multi_split(_bx(Vector3(0.24, top, 0.34)), px, steel)
	var bx: Array = []
	var n := maxi(12, int(TAU * rr / 0.7)); var seg := TAU * rr / n * 1.04
	for b in SHAFT_BANDS + 1:
		var y := 0.17 + (top - 0.34) * float(b) / float(SHAFT_BANDS)
		for i in n:
			var a2 := (i + 0.5) * TAU / n
			bx.append(Transform3D(_ring_xf(rr, a2, y).basis, _ring_xf(rr, a2, y).origin))
	_multi_split(_bx(Vector3(seg, 0.34, 0.4)), bx, steel)
	# X bracing in every cell (the gasometer picture), alternating ways, so the shaft reads as open scaffolding
	var br: Array = []
	var by0 := 0.17; var bdy := (top - 0.34) / float(SHAFT_BANDS)
	for b in SHAFT_BANDS:
		for i in SHAFT_POSTS:
			var a0 := (i + 0.5) * TAU / SHAFT_POSTS; var a1 := (i + 1.5) * TAU / SHAFT_POSTS
			var p0 := Vector3(rr * cos(a0), by0 + bdy * b, ST_CZ + rr * sin(a0))
			var p1 := Vector3(rr * cos(a1), by0 + bdy * (b + 1), ST_CZ + rr * sin(a1))
			if (i + b) % 2 == 1:
				p0.y = by0 + bdy * (b + 1); p1.y = by0 + bdy * b
			var d := p1 - p0
			br.append(Transform3D(Basis.looking_at(d.normalized(), Vector3.UP), (p0 + p1) * 0.5))
	var blen := Vector3(rr * (cos(0.0) - cos(TAU / SHAFT_POSTS)), bdy, rr * sin(TAU / SHAFT_POSTS)).length()
	_multi_split(_bx(Vector3(0.1, 0.1, blen)), br, steel)

# v55 (user: "Have a non lit, same colors and style as pillar, open up for the stage"): the shaft's lid, two half discs of the
# shaft's own near-black steel and violet wall with girders across, shut while the ten second timer runs. It parts when the
# timer hits 0 (lid_open 0..1: the halves slide out along x), the stage rises through, and the halves sink out of sight.
const LID_T := 0.35
func _lid_half(sgn: float) -> Node3D:
	var D: float = B.DECK
	var top := D - ST_DEPTH - SHAFT_GAP
	var R := SHAFT_R + 0.2
	var n := 36
	var half := Node3D.new(); half.position = Vector3(0, 0, ST_CZ); half.rotation.y = 0.0 if sgn > 0.0 else PI
	root.add_child(half)
	var prev := cur; cur = half
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in n:
		var a0 := -PI * 0.5 + PI * float(i) / n; var a1 := -PI * 0.5 + PI * float(i + 1) / n
		var p0 := Vector3(R * cos(a0), 0, R * sin(a0)); var p1 := Vector3(R * cos(a1), 0, R * sin(a1))
		var u := Vector3(0, LID_T, 0)
		for v in [Vector3.ZERO + u, p1 + u, p0 + u,  Vector3.ZERO, p0, p1,  p0, p0 + u, p1 + u,  p0, p1 + u, p1]: st.add_vertex(v + Vector3(0, top, 0))
	for v in [Vector3(0, 0, -R), Vector3(0, LID_T, -R), Vector3(0, LID_T, R),  Vector3(0, 0, -R), Vector3(0, LID_T, R), Vector3(0, 0, R)]: st.add_vertex(v + Vector3(0, top, 0))
	var wall := StandardMaterial3D.new(); wall.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; wall.albedo_color = Color(0.09, 0.07, 0.24)
	wall.cull_mode = BaseMaterial3D.CULL_DISABLED
	_add(st.commit(), Vector3.ZERO, wall)
	var steel := _mat(Color("141019"), 0.35, 0.7)
	var xs: Array = []
	var yb := top + LID_T + 0.08
	var nb := 18                                                   # the rim band round the arc, as the shaft's bands
	var seg := PI * R / nb * 1.06
	for i in nb:
		var a := -PI * 0.5 + PI * (float(i) + 0.5) / nb
		xs.append(_xf(Vector3((R - 0.2) * cos(a), yb, (R - 0.2) * sin(a)), Vector3(0, -a - PI * 0.5, 0)))
	_multi_split(_bx(Vector3(seg, 0.2, 0.4)), xs, steel)
	var gx: Array = []                                             # girders across (along z) and the spine along x
	for gxp in [0.12, R * 0.3, R * 0.58, R * 0.84]:
		var hl := sqrt(maxf(R * R - gxp * gxp, 0.1)) * 2.0 - 0.4
		gx.append(_xf(Vector3(gxp, yb + 0.06, 0)))
		gx[gx.size() - 1] = Transform3D(Basis.IDENTITY.scaled(Vector3(1, 1, hl)), Vector3(gxp, yb + 0.06, 0))
	_multi_split(_bx(Vector3(0.3, 0.2, 1.0)), gx, steel)
	_add(_bx(Vector3(R - 0.3, 0.2, 0.3)), Vector3((R - 0.3) * 0.5, yb + 0.06, 0), steel)
	cur = prev
	return half
func _lid() -> void:
	lid_l = _lid_half(-1.0); lid_r = _lid_half(1.0)
func _lid_tick() -> void:
	if lid_l == null: return
	var done := lid_open >= 1.0 and rise_def < 0.2                   # the stage has passed: the halves are gone
	lid_l.visible = not done; lid_r.visible = not done
	if done: return
	var sh := (SHAFT_R + 0.5) * clampf(lid_open, 0.0, 1.0)
	var sink := 9.0 * smoothstep(0.55, 0.98, 1.0 - rise_def / float(B.DECK)) if lid_open >= 1.0 else 0.0
	# local +x is outwards on both halves (the left one is turned round)
	lid_r.position = Vector3(sh, -sink, ST_CZ); lid_l.position = Vector3(-sh, -sink, ST_CZ)

func _stage() -> void:
	var D: float = B.DECK
	var steel := _mat(Color("141019"), 0.35, 0.7)
	var yb := D - ST_DEPTH * 0.5
	# the rings: short straight pieces round each circle; the outer one deeper, its outer face carrying the LED dots
	var rx: Array = []
	for k in ST_RINGS.size():
		var r: float = ST_RINGS[k]
		var n := maxi(12, int(TAU * r / 0.7)); var seg := TAU * r / n * 1.04
		for i in n: rx.append(_ring_xf(r, (i + 0.5) * TAU / n, yb))
		var w := 0.34 if k == ST_RINGS.size() - 1 else 0.22
		var dp := ST_RIM_D if k == ST_RINGS.size() - 1 else ST_DEPTH
		var y := D - dp * 0.5
		_multi(_bx(Vector3(seg, dp, w)), rx.map(func(x): return Transform3D(x.basis, Vector3(x.origin.x, y, x.origin.z))), steel)
		rx.clear()
	# the spokes between rings, more toward the rim (the cells stay about the same size)
	var sp: Array = []
	for k in ST_SPOKES.size():
		var r0: float = ST_RINGS[k]; var r1: float = ST_RINGS[k + 1]; var n: int = ST_SPOKES[k]
		var sx: Array = []
		for i in n:
			var a := (i + 0.5 * (k % 2)) * TAU / n
			sx.append(_xf(Vector3((r0 + r1) * 0.5 * cos(a), yb, ST_CZ + (r0 + r1) * 0.5 * sin(a)), Vector3(0, -a, 0)))
		_multi(_bx(Vector3(r1 - r0, ST_DEPTH * 0.8, 0.14)), sx, steel)
	# the hub and the glass: one clear disc the bosses stand on, faintly tinted and lit, seen through from below
	var hub := CylinderMesh.new(); hub.top_radius = ST_RINGS[0]; hub.bottom_radius = ST_RINGS[0]; hub.height = ST_DEPTH
	_add(hub, Vector3(0, yb, ST_CZ), steel)
	# v49 (user: "Maybe it's because the glass isn't see thru like real glass"; Haiku research, bank W310): it was metallic
	# with a purple glow, a solid lit plate from below. Now clear low-iron laminated glass: a faint blue-green tint, no
	# metal, glassy highlights, about 4% reflection seen straight on rising to ~half at grazing (Fresnel), so from the seats
	# (about 25 deg up) it is mostly see-through and the bosses' soles show. (Its rim is inside the outer steel ring.)
	var gsh := Shader.new()
	gsh.code = """shader_type spatial;
render_mode blend_mix, cull_disabled, depth_draw_never, specular_schlick_ggx;
uniform vec3 tint = vec3(0.80, 0.93, 0.88);
void fragment() {
	float f = pow(1.0 - abs(dot(NORMAL, VIEW)), 4.0);
	// v49 stands: seen from a metre over the deck the glass is at a grazing angle, where it showed as a dark plate;
	// real glass there mirrors the bright room, so the grazing sheen is light and a little lit, not dark
	ALBEDO = tint * mix(0.25, 0.55, f);
	METALLIC = 0.0; ROUGHNESS = 0.05; SPECULAR = 0.7;
	ALPHA = mix(0.06, 0.32, f);
	vec3 wp = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float sheen = 0.5 + 0.5 * sin(wp.x * 0.35 + wp.z * 0.2 + TIME * 0.6);
	EMISSION = vec3(0.45, 0.8, 0.85) * f * (0.25 + 0.35 * sheen);
}"""
	var glass := ShaderMaterial.new(); glass.shader = gsh
	var gd := CylinderMesh.new(); gd.top_radius = ST_R; gd.bottom_radius = ST_R; gd.height = 0.04; gd.radial_segments = 96
	_add(gd, Vector3(0, D - 0.02, ST_CZ), glass)
	# a glowing seam round the rim's top and bottom (pulses on the beat)
	# v50 (user: a soft neon ring, rainbow round it, "spinning"): the colours turn round the rim, glowing and a little soft-edged
	var lsh := Shader.new()
	lsh.code = """shader_type spatial;
render_mode unshaded, cull_disabled;
uniform float glow = 2.0;
vec3 hue(float h) { vec3 k = clamp(abs(fract(h + vec3(0.0, 2.0/3.0, 1.0/3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0); return k; }
varying vec3 lp;
void vertex() { lp = VERTEX; }
void fragment() {
	float a = atan(lp.z, lp.x) / 6.28318;
	float soft = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.6);
	ALBEDO = hue(a - TIME * 0.18) * glow * (0.55 + 0.45 * soft);
}"""
	lip_mat = ShaderMaterial.new(); lip_mat.shader = lsh
	var tr := TorusMesh.new(); tr.inner_radius = ST_R + 0.1; tr.outer_radius = ST_R + 0.3; tr.rings = 128; tr.ring_segments = 12
	_add(tr, Vector3(0, D - 0.02, ST_CZ), lip_mat)
	_add(tr, Vector3(0, D - ST_RIM_D, ST_CZ), lip_mat)
	# v50 (user, two neon-ring pictures: "The rest of it. A design similar to these"): concentric neon lines on the deck and
	# under it at every ring inside the rim, blue outside to violet to pink in the middle, each with a bright arc running
	# round it (alternate ways) over a soft glow, so the glass reads as looking down a tunnel of rings
	var nsh := Shader.new()
	nsh.code = """shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform vec3 col = vec3(0.2, 0.5, 1.0);
uniform float spd = 0.5;
uniform float base = 0.7;
uniform float arc_gain = 1.6;
uniform float beat = 1.0;
varying vec3 lp;
void vertex() { lp = VERTEX; }
void fragment() {
	float a = atan(lp.z, lp.x);
	float arc = pow(0.5 + 0.5 * cos(a - TIME * spd), 4.0);
	float soft = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.8);
	ALBEDO = col * (base + arc_gain * arc) * soft * beat;
}"""
	var nring: Array = []
	for k in 4:
		var rr: float = ST_RINGS[k]
		var f := float(k) / 3.0                                        # 0 = outermost of these (blue) .. 1 = centre (pink)
		var cc := Color(0.15, 0.45, 1.0).lerp(Color(0.55, 0.3, 1.0), clampf(f * 2.0, 0.0, 1.0)).lerp(Color(1.0, 0.35, 0.85), clampf(f * 2.0 - 1.0, 0.0, 1.0))
		for halo in [false, true]:
			var m := ShaderMaterial.new(); m.shader = nsh
			m.set_shader_parameter("col", Vector3(cc.r, cc.g, cc.b) * (0.22 if halo else 1.0))
			m.set_shader_parameter("spd", (0.5 + 0.1 * k) * (1.0 if k % 2 == 0 else -1.0))
			var tw := 0.2 if halo else 0.035
			var t := TorusMesh.new(); t.inner_radius = rr - tw; t.outer_radius = rr + tw; t.rings = 96; t.ring_segments = 8 if not halo else 12
			_add(t, Vector3(0, D + 0.03, ST_CZ), m)
			_add(t, Vector3(0, D - ST_DEPTH - 0.03, ST_CZ), m)
			nring.append(m)
	neon_mats = nring
	# the LED dots on the rim's outer face, chasing (tick)
	var nd := 120
	var dm := MultiMesh.new(); dm.transform_format = MultiMesh.TRANSFORM_3D; dm.use_colors = true; dm.mesh = _sphere(0.11); dm.instance_count = nd
	for i in nd:
		var a := i * TAU / nd
		dm.set_instance_transform(i, _xf(Vector3((ST_R + 0.2) * cos(a), D - ST_RIM_D * 0.5, ST_CZ + (ST_R + 0.2) * sin(a))))
		dm.set_instance_color(i, LIGHT_COLS[i % LIGHT_COLS.size()])
	var dmat := _glow(Color(1, 1, 1), 2.6); dmat.vertex_color_use_as_albedo = true
	var dmi := MultiMeshInstance3D.new(); dmi.multimesh = dm; dmi.material_override = dmat; dmi.layers = HALL_LAYER
	dmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	dmi.free(); dots_mm = null          # v50 (user: "You can get rid of the colored dots"): the rim's LED dots are gone
	# v50 (user: "The under stage spotlights are all pointed down into the open space. That's a waste of resources... remove
	# the under spotlights for now"): no moving heads or deck lenses; the neon rings above are the stage's lights
	# v50 (user: "get rid of that"): the lift glow rings and the blue light under the hub are gone

# ---------------------------------------------------------------- v48 the big screen and its strobes, v49 floating over the stage's back
# the screen's bottom edge over the stage: SCR_Y0 over the deck, plus the level's own SCR_RAISE if it has one (anthem, user
# 2026-12-21: "raise the big screen a little bit so its lower part is above where the top of his head is")
func _scr_y0() -> float:
	var up = B.get("SCR_RAISE")
	return float(B.DECK) + SCR_Y0 + (float(up) if up != null else 0.0)
func _screen() -> void:
	var D: float = B.DECK; var SB: float = B.STAGE_BACK
	var h := SCR_W * 9.0 / 16.0; var y0 := _scr_y0(); var z := SB + 0.25
	# the frame: a black bezel a little bigger than the picture, a glowing edge round it
	_box(Vector3(SCR_W + 0.8, h + 0.8, 0.3), Vector3(0, y0 + h * 0.5, z - 0.17), _mat(Color("060309"), 0.6))
	var edge := _glow(Color(1.0, 0.35, 0.8), 2.2)
	for sy in [-1.0, 1.0]: _box(Vector3(SCR_W + 0.8, 0.1, 0.1), Vector3(0, y0 + h * 0.5 + sy * (h * 0.5 + 0.4), z), edge)
	for sx in [-1.0, 1.0]: _box(Vector3(0.1, h + 0.8, 0.1), Vector3(sx * (SCR_W * 0.5 + 0.4), y0 + h * 0.5, z), edge)
	screen_mat = ShaderMaterial.new(); screen_mat.shader = _screen_shader()
	if B.close_vp: screen_mat.set_shader_parameter("feed", B.close_vp.get_texture())
	var q := QuadMesh.new(); q.size = Vector2(SCR_W, h)
	_add(q, Vector3(0, y0 + h * 0.5, z + 0.01), screen_mat)
	# v50 (user: "nothing is really supporting the monitor"; Haiku research: a screen like this is flown from the roof steel on a
	# truss frame by chain hoists with bridle cables and safety cables): a top fly truss and a bottom truss tied by side columns
	# and bays of bracing, all behind the picture, and six hoist points up to the roof trusses, each with a V bridle, a motor
	# block and a safety line (the roof sways the other way as the room bobs, hence the apex inside the roof chord)
	var sup: Array = []
	var xt := SCR_W * 0.5 + 0.7
	var ytop := y0 + h + 0.9; var ybot := y0 - 0.9
	var zb := z - 0.55
	_truss(sup, Vector3(-xt, ytop, zb), Vector3(xt, ytop, zb), 1.2, 2.0, 0.1)
	_truss(sup, Vector3(-xt, ybot + 1.2, zb), Vector3(xt, ybot + 1.2, zb), 1.2, 2.0, 0.1)
	for sx in [-xt, xt]: sup.append(_beam(Vector3(sx, ybot, zb), Vector3(sx, ytop, zb), 0.35))
	var bays := 4
	for bi in bays + 1:
		var bx := -xt + 2.0 * xt * bi / bays
		sup.append(_beam(Vector3(bx, ybot, zb), Vector3(bx, ytop - 1.2, zb), 0.18))
		if bi < bays:
			var bx2 := -xt + 2.0 * xt * (bi + 1) / bays
			if bi % 2 == 0: sup.append(_beam(Vector3(bx, ybot, zb), Vector3(bx2, ytop - 1.2, zb), 0.1))
			else: sup.append(_beam(Vector3(bx, ytop - 1.2, zb), Vector3(bx2, ybot, zb), 0.1))
	var motors: Array = []
	for hx in [-12.0, -7.2, -2.4, 2.4, 7.2, 12.0]:
		var apy := _roof_y(Vector2(hx, zb - ST_CZ).length()) - 3.0 + 0.4
		sup.append(_beam(Vector3(hx - 1.2, ytop, zb), Vector3(hx, apy, zb), 0.16))
		sup.append(_beam(Vector3(hx + 1.2, ytop, zb), Vector3(hx, apy, zb), 0.16))
		sup.append(_beam(Vector3(hx + 0.45, ytop, zb + 0.2), Vector3(hx + 0.45, apy, zb + 0.2), 0.08))
		motors.append(Transform3D(Basis(), Vector3(hx, apy - 0.2, zb)))
	_multi(_bx(Vector3(1, 1, 1)), sup, _mat(CEIL_STEEL, 0.5, 0.4))
	_multi(_bx(Vector3(0.7, 0.9, 0.7)), motors, _mat(Color("15121c"), 0.5, 0.6))
	# v50 (user: "The monitor flood lights are not needed"): the strobe bars and panels over and under the screen, and the cyan rings under them, are gone
	# v50 (user: "The light should be thinner and not so bright it changes the bosses colors. One for each of Patrick and Jeff"):
	# instead of one hall-wide flood, two thin white beams, one on each boss, dim enough to leave their colours alone; they
	# no longer light the hall (so the tower's steel does not pop)
	for who in ["J", "P"]:
		var sl := SpotLight3D.new(); sl.light_color = Color(1.0, 1.0, 1.0); sl.light_energy = 0.0
		sl.spot_range = 60.0; sl.spot_angle = 5.0; sl.spot_attenuation = 0.6; sl.light_cull_mask = 1; sl.shadow_enabled = false
		sl.position = Vector3(-3.0 if who == "J" else 3.0, D + 12.0, -3.0)
		cur.add_child(sl); strobe_lights.append({"light": sl, "who": who})

# ---------------------------------------------------------------- v49 spots on the singers
# four on floating pods over the stage's front, two follow spots from the back of the hall; each a real SpotLight3D on
# the bosses (layer 1) and a visible shaft in the fog (layer 2), aimed every frame at the singer's chest
func _spots() -> void:
	var D: float = B.DECK
	var pod := _mat(Color("0c0a10"), 0.4, 0.6)
	var defs := [[Vector3(-9.0, D + 15.0, 4.0), "J", Color(1.0, 0.55, 0.85)], [Vector3(9.0, D + 15.0, 4.0), "P", Color(0.55, 0.7, 1.0)],
				 [Vector3(-4.0, D + 18.0, 7.0), "P", Color(1.0, 0.9, 0.55)], [Vector3(4.0, D + 18.0, 7.0), "J", Color(0.7, 1.0, 0.8)],
				 [Vector3(-7.0, 29.0, REAR_Z - 2.0), "J", Color(1.0, 0.97, 0.9)], [Vector3(7.0, 29.0, REAR_Z - 2.0), "P", Color(1.0, 0.97, 0.9)]]
	for i in defs.size():
		var d: Array = defs[i]
		var back := i >= 4
		if i < 2: continue                                                 # v51 (user: "Just the ones attached to the monitor"): the two pods at the screen's top corners are gone; the two middle pods and the back follow spots stay
		var par: Node3D = root if back else rig
		if not back:                                                       # the pod: a dark drum with a lift ring under it
			var cy := CylinderMesh.new(); cy.top_radius = 0.6; cy.bottom_radius = 0.5; cy.height = 0.5
			var pm := MeshInstance3D.new(); pm.mesh = cy; pm.material_override = pod; pm.position = d[0] + Vector3(0, 0.45, 0); pm.layers = HALL_LAYER
			par.add_child(pm)
			var lt := TorusMesh.new(); lt.inner_radius = 0.42; lt.outer_radius = 0.5; lt.rings = 24; lt.ring_segments = 6
			var lm := MeshInstance3D.new(); lm.mesh = lt; lm.material_override = _glow(Color(0.35, 0.9, 1.0), 2.5); lm.position = d[0] + Vector3(0, 0.15, 0); lm.layers = HALL_LAYER
			par.add_child(lm)
		var piv := Node3D.new(); piv.position = d[0]; par.add_child(piv)
		var c: Color = d[2]
		var shaft := _cone(1.0, 0.012, 0.07, Color(c.r, c.g, c.b, 0.06 if back else 0.08))
		piv.add_child(shaft)
		var lens := MeshInstance3D.new(); lens.mesh = _sphere(0.22); lens.material_override = _glow(c, 4.0); lens.layers = HALL_LAYER
		lens.position = d[0]; par.add_child(lens)
		var sl := SpotLight3D.new(); sl.light_color = c; sl.light_energy = 5.0 if back else 7.0; sl.spot_range = 60.0
		sl.spot_angle = 7.0; sl.spot_attenuation = 0.3; sl.light_cull_mask = 1; sl.shadow_enabled = false
		par.add_child(sl); sl.position = d[0]
		spots.append({"piv": piv, "light": sl, "who": d[1], "par": par, "shaft": shaft, "lens": lens, "e": sl.light_energy})
func _spots_tick(now: float) -> void:
	for s in spots:
		var on: bool = spot_k > 0.001                                       # v55: dark until the bosses are on their marks
		(s.light as SpotLight3D).visible = on; (s.shaft as MeshInstance3D).visible = on; (s.lens as MeshInstance3D).visible = on
		if not on: continue
		(s.light as SpotLight3D).light_energy = float(s.e) * spot_k
		(s.shaft as MeshInstance3D).transparency = 1.0 - spot_k
		var c: Dictionary = B.J if s.who == "J" else B.P
		if not (c.node as Node3D).visible: c = B.J                         # Patrick away: everyone on Jeff
		var n: Node3D = c.node
		var tgt := n.global_position + Vector3(0, float(c.h) * float(B.BOSS_S) * 0.6, 0)
		tgt += Vector3(0.25 * sin(now * 1.3 + float((s.light as Node3D).position.x)), 0.2 * sin(now * 0.9), 0)   # a hand-held wobble
		var piv: Node3D = s.piv
		var src := piv.global_position
		var dir := tgt - src
		var L := dir.length()
		if L < 0.5: continue
		piv.global_transform = Transform3D(Basis.looking_at(dir / L, Vector3.UP).scaled(Vector3.ONE * L), src)
		var sl: SpotLight3D = s.light
		sl.global_transform = Transform3D(Basis.looking_at(dir / L, Vector3.UP), src)

# ---------------------------------------------------------------- the seats and the crowd
func _seats() -> void:
	var seat := _combine([[_bx(Vector3(0.48, 0.1, 0.42)), _xf(Vector3(0, 0.45, -0.22))],           # cushion
						  [_bx(Vector3(0.48, 0.52, 0.07)), _xf(Vector3(0, 0.66, 0), Vector3(-0.12, 0, 0))],   # back, leaning back
						  [_bx(Vector3(0.48, 0.07, 0.12)), _xf(Vector3(0, 0.93, 0.03))],          # padded top roll
						  [_bx(Vector3(0.06, 0.62, 0.36)), _xf(Vector3(0.25, 0.31, -0.16))]])     # armrest and leg
	var fan: ArrayMesh
	var arm: ArrayMesh
	if crowd_lite:
		# anthem level: the shared hall is already culled to 64 cells / 8x4 heads (S124); the singer's level cuts the
		# crowd further: torso + one 6x3 head sphere (no neck box, no lap box, no arm batch) -> 60 tris/fan vs 116 (+arm 12)
		fan = _combine([[_bx(Vector3(0.4, 0.5, 0.26)), _xf(Vector3(0, 0.78, -0.25))],
						[_sphere(0.125, 6, 3), _xf(Vector3(0, 1.16, -0.25))]])
	else:
		fan = _combine([[_bx(Vector3(0.4, 0.5, 0.26)), _xf(Vector3(0, 0.78, -0.25))],                # torso
							 [_bx(Vector3(0.12, 0.1, 0.12)), _xf(Vector3(0, 1.07, -0.25))],               # neck
							 [_sphere(0.115, 8, 4), _xf(Vector3(0, 1.22, -0.25))],                         # head (8x4 = 80-tri sphere)
							 [_bx(Vector3(0.36, 0.14, 0.42)), _xf(Vector3(0, 0.55, -0.38))]])            # lap
		arm = _combine([[_bx(Vector3(0.08, 0.62, 0.08)), _xf(Vector3(0.18, 1.3, -0.25), Vector3(0, 0, -0.15))]])
	var phone := _bx(Vector3(0.08, 0.15, 0.015))
	var sx: Array = []; var fx: Array = []; var fc: Array = []; var ax: Array = []; var ac: Array = []; var px: Array = []
	var hero_row: int = B.HERO_ROW; var rows: int = B.ROWS
	var r0: float = B.EDGE + B.ROW0; var rp: float = B.ROW_P; var rise: float = B.ROW_RISE
	var a0 := deg_to_rad(90.0 - ST_SPAN * 0.5); var a1 := deg_to_rad(90.0 + ST_SPAN * 0.5)
	var blk := (a1 - a0) / (AISLES + 1)
	var steps: Array = []; var al: Array = []
	var r_low_end: float = r0 + (rows - 1) * rp; var y_low_end: float = (rows - 1) * rise
	var y_conc: float = y_low_end + B.UP_STEP; var r_up0: float = r_low_end + rp + B.UP_GAP
	# the concourse: one ring of concrete between the tiers, level with the upper tier's front row
	var nc := int(ceil((a1 - a0) * (r_low_end + rp + 1.0) / 1.2))
	for k in nc:
		var a := a0 + (k + 0.5) * (a1 - a0) / nc; var rm := (r_low_end + rp - 0.5 + r_up0 - 0.5) * 0.5; var dp := r_up0 - r_low_end - rp
		var t := _xf(Vector3(rm * cos(a), 0, rm * sin(a)), Vector3(0, PI * 0.5 - a, 0))
		steps.append(Transform3D(t.basis.scaled(Vector3((a1 - a0) / nc * rm * 1.03, y_conc, dp)), t.origin + Vector3(0, y_conc * 0.5, 0)))
	for i in range(1, rows + int(B.UP_ROWS) + 1):
		if pillar_mode and i <= PILLAR_INNER_ROWS: continue       # pillar arena: clear floor r < ~21 for pit + seat-lift orbit
		var r := r0 + (i - 1) * rp; var y := (i - 1) * rise
		if i > rows:                                                       # the upper tier, behind the concourse
			var j := i - rows
			r = r_up0 + (j - 1) * rp; y = y_conc + (j - 1) * float(B.UP_RISE)
		# the tread: a ring of concrete blocks from the floor up to this row's height, ROW_P deep
		var ns := int(ceil((a1 - a0) * r / 1.2))
		for k in ns:
			var a := a0 + (k + 0.5) * (a1 - a0) / ns; var rm := r + rp * 0.5 - 0.5
			var t := _xf(Vector3(rm * cos(a), 0, rm * sin(a)), Vector3(0, PI * 0.5 - a, 0))
			steps.append(Transform3D(t.basis.scaled(Vector3((a1 - a0) / ns * rm * 1.03, maxf(0.05, y), rp)), t.origin + Vector3(0, maxf(0.05, y) * 0.5, 0)))
		for bi in AISLES + 1:
			var b0 := a0 + bi * blk + (AISLE_W * 0.5 / r if bi > 0 else 0.0)
			var b1 := a0 + (bi + 1) * blk - (AISLE_W * 0.5 / r if bi < AISLES else 0.0)
			var n := int(round((b1 - b0) * r / 0.52)); var sw := (b1 - b0) / n
			for k in n:
				var a := b0 + (k + 0.5) * sw
				var x := r * cos(a); var z := r * sin(a)
				# a cross-aisle the two rows in front of the hero: floor for him to walk on later
				if i == hero_row - 1 or i == hero_row - 2: continue
				var face := Vector3(0, PI * 0.5 - a, 0)                     # facing the stage's centre
				var xf := _xf(Vector3(x, y, z), face)
				sx.append(xf)
				# the crowd: ~68% of the seats (was 55%): +24% fans, paid for by the cheaper head + grid culling,
				# none in the hero's seat or right round it
				var h := _hash(i * 1.7 + a * 31.0, a * 13.0)
				if h > 0.68: continue
				if i >= hero_row - 4 and i <= hero_row and absf(x) < 2.6 and z > 0.0: continue
				var yaw := (_hash(a, i) - 0.5) * 0.4
				var fxf := _xf(Vector3(x, y, z), face + Vector3(0, yaw, 0))
				var rec := {"w": xf * Vector3(0, 0, -0.25), "row": i, "fi": fx.size(), "ai": -1, "pi": -1, "alive": true, "xf": fxf}
				fx.append(fxf); fc.append(Color(h * 9.0, 0, 0, 0))
				if h < 0.07:                                                       # a phone held up
					rec.pi = px.size()
					if not crowd_lite:
						rec.ai = ax.size()
						ax.append(fxf); ac.append(Color(h * 9.0, 0, 0, 0))
					px.append(fxf * _xf(Vector3(0.27, 1.66, -0.25)))
				fans.append(rec)
		for bi in range(1, AISLES + 1):                                        # aisle step lights
			var a := a0 + bi * blk; var rl := r - 0.45
			al.append(_xf(Vector3(rl * cos(a), y + 0.05, rl * sin(a)), Vector3(0, PI * 0.5 - a, 0)))
	_multi_split(_bx(Vector3.ONE), steps, _mat(Color("2a2030"), 0.95))
	_multi_split(seat, sx, _mat(Color("5a1028"), 1.0))
	fan_mat = ShaderMaterial.new(); fan_mat.shader = _fan_shader()
	var fmap := _slots(_multi_split(fan, fx, fan_mat, fc))
	var amap := _slots(_multi_split(arm, ax, fan_mat, ac))
	var pmap := _slots(_multi_split(phone, px, _glow(Color(0.8, 0.9, 1.0), 2.5)))
	for rec in fans:
		var fs: Array = fmap[int(rec.fi)]
		rec.fm = fs[0]; rec.fi = fs[1]
		if int(rec.ai) >= 0:
			var as_: Array = amap[int(rec.ai)]
			rec.am = as_[0]; rec.ai = as_[1]
		if int(rec.pi) >= 0:
			var ps: Array = pmap[int(rec.pi)]
			rec.pm = ps[0]; rec.pi = ps[1]
	_multi_split(_bx(Vector3(0.12, 0.06, 0.06)), al, _glow(Color(1.0, 0.75, 0.4), 2.0))
# v49: a fan hit by one of Patrick's shirts is gone (user: "Just the fan at the spot disappear if they get hit"); the seat
# stays. Their instances drop far under the floor.
func kill_fan(i: int) -> void:
	var f: Dictionary = fans[i]
	if not f.alive: return
	f.alive = false; hop.erase(i)
	var gone := Transform3D(Basis(), Vector3(0, -500, 0))
	(f.fm as MultiMesh).set_instance_transform(int(f.fi), gone)
	if int(f.ai) >= 0: (f.am as MultiMesh).set_instance_transform(int(f.ai), gone)
	if int(f.pi) >= 0: (f.pm as MultiMesh).set_instance_transform(int(f.pi), gone)
# v49: the fan Patrick aims at jumps up and down for the shirt (on = false: sits back down)
var hop := {}
func set_hop(i: int, on: bool) -> void:
	if i < 0 or not fans[i].alive: return
	if on: hop[i] = true
	else:
		hop.erase(i); _place_fan(i, 0.0)
func _place_fan(i: int, up: float) -> void:
	var f: Dictionary = fans[i]
	var xf: Transform3D = (f.xf as Transform3D).translated(Vector3(0, up, 0))
	(f.fm as MultiMesh).set_instance_transform(int(f.fi), xf)
	if int(f.ai) >= 0: (f.am as MultiMesh).set_instance_transform(int(f.ai), xf)
	if int(f.pi) >= 0: (f.pm as MultiMesh).set_instance_transform(int(f.pi), xf * _xf(Vector3(0.27, 1.66, -0.25)))
func _sphere(r: float, seg := 12, rings := 6) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = seg; s.rings = rings
	return s

func _lights() -> void:
	if pillar_mode:
		# enclosed hall night look: colour pools over the floor/stands + a wash over the crowd (layer 1 in pillar mode)
		for l in [[Vector3(-10, 3.0, 10.0), Color(1.0, 0.42, 0.8), 3.6, 50.0], [Vector3(10, 3.0, 10.0), Color(0.5, 0.5, 1.0), 3.6, 50.0],
				  [Vector3(0, 18.0, 14.0), Color(0.7, 0.5, 0.95), 2.6, 52.0], [Vector3(0, 24.0, -22.0), Color(0.9, 0.5, 0.7), 2.2, 46.0]]:
			var o := OmniLight3D.new(); o.position = l[0]; o.light_color = l[1]; o.light_energy = l[2]; o.omni_range = l[3]
			o.omni_attenuation = 0.8; o.light_cull_mask = _hall_layer(); o.shadow_enabled = false
			root.add_child(o)
		return
	var D: float = B.DECK
	# the stage's coloured light spilling over the crowd, and a dim wash over the hall
	for l in [[Vector3(-9, D + 1.0, 10.0), Color(1.0, 0.4, 0.8), 3.0, 45.0], [Vector3(9, D + 1.0, 10.0), Color(0.5, 0.5, 1.0), 3.0, 45.0],
			  [Vector3(0, 22.0, 26.0), Color(0.6, 0.45, 0.9), 1.4, 36.0], [Vector3(-22, 18.0, 10.0), Color(0.6, 0.45, 0.9), 1.0, 30.0],
			  [Vector3(22, 18.0, 10.0), Color(0.6, 0.45, 0.9), 1.0, 30.0], [Vector3(0, 3.0, 2.5), Color(1.0, 0.6, 0.9), 2.0, 14.0]]:
		var o := OmniLight3D.new(); o.position = l[0]; o.light_color = l[1]; o.light_energy = l[2]; o.omni_range = l[3]
		o.omni_attenuation = 0.8; o.light_cull_mask = HALL_LAYER; o.shadow_enabled = false
		root.add_child(o)

# ---------------------------------------------------------------- shaders
func _screen_shader() -> Shader:
	# the close-up on LED panels: the camera's picture over a slow colour wash where it shows no boss, a fine pixel
	# grid, faint scanlines, a beat pulse and a vignette
	var s := Shader.new()
	s.code = """
shader_type spatial;
render_mode unshaded, cull_back;
uniform sampler2D feed : source_color, filter_linear;
uniform float song_t = 0.0;
uniform float beat = 0.42;
uniform float dim = 1.0;
vec3 hsv(float h, float s, float v) { vec3 k = clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); return v * mix(vec3(1.0), k, s); }
void fragment() {
	vec4 c = texture(feed, UV);
	float st = UV.x * 1.3 + UV.y * 0.6 - song_t * 0.15;
	vec3 bg = hsv(fract(st * 0.35 + song_t * 0.03), 0.7, 0.18 + 0.1 * smoothstep(0.4, 0.5, abs(fract(st * 3.0) - 0.5)));
	vec3 col = mix(bg, c.rgb, c.a);
	// 2026-12-18 big-screen quality pass: fine 640x360 LED cell grid with soft edges (was 256x144 with a 0.86 cell mask,
	// which read blocky on the 28 m quad), very faint scanlines, gentler beat pulse + vignette
	vec2 g = fract(UV * vec2(640.0, 360.0)) - 0.5;
	col *= 0.95 + 0.05 * smoothstep(0.5, 0.18, max(abs(g.x), abs(g.y)));
	col *= 0.985 + 0.015 * sin(UV.y * 1440.0);
	float pb = exp(-mod(song_t, beat) * 9.0);
	col *= 1.02 + 0.08 * pb;
	vec2 v = UV - 0.5;
	col *= 1.0 - 0.26 * dot(v, v);
	ALBEDO = col * dim;
}
"""
	return s
func _fan_shader() -> Shader:
	# the crowd: dark silhouettes rim lit by the stage; the upper body bobs on the beat, each fan on their own phase
	var s := Shader.new()
	s.code = """
shader_type spatial;
uniform float song_t = 0.0;
uniform float beat = 0.42;
void vertex() {
	float ph = INSTANCE_CUSTOM.x;
	float up = clamp((VERTEX.y - 0.6) / 0.7, 0.0, 1.0);
	VERTEX.y += 0.035 * up * max(0.0, sin(song_t * 3.14159 / beat + ph * 9.0));
}
void fragment() {
	ALBEDO = vec3(0.035, 0.02, 0.05);
	ROUGHNESS = 0.8;
	RIM = 0.7; RIM_TINT = 0.2;
}
"""
	return s
