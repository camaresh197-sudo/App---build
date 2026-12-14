extends RefCounted
# The boss fight's hall as real 3D geometry (Wren v47). User: "the hero is sitting in a seat in the audience down and
# away from an elevated stage", "At least do 10m", "down and away. Not just straight down", and "that space between them
# should actually exist because I'm eventually going to let the hero move": so the floor, the rows of seats, the crowd,
# the 10 m stage tower with its glass deck, the LED wall, the proscenium, the speaker towers, the side balconies and the
# walls are meshes in the boss viewport's world (metres: hall floor y 0, the bosses' line z 0, +z toward the seats), not
# shapes painted on the 2D overlay. Research: docs/research/boss_hall.md.
#
# Lighting: the bosses keep their own sun and rim (layer 1); the hall is on layer 2, lit by the stage's coloured lights,
# the ambient and its own glowing parts. Fog sells the distance.

var B                                   # boss.gd (its constants: DECK, EDGE, STAGE_X, rows...)
var root: Node3D
var led_mat: ShaderMaterial
var fan_mat: ShaderMaterial
var bar_mat: ShaderMaterial
var lip_mat: StandardMaterial3D
var cones: Array = []
var screen_mat: ShaderMaterial
var strobe_mat: StandardMaterial3D
var strobe_light: OmniLight3D
var beams: Array = []
var fans: Array = []                    # v49: every fan {w: seat position, row, fi, ai, pi (multimesh indices, -1 none), alive}
var fan_mm: MultiMesh
var arm_mm: MultiMesh
var phone_mm: MultiMesh
const HALL_X := 22.0                    # side walls
const HALL_H := 40.0                    # v48: room over the big screen and the raised header
const SCR_W := 28.0                     # v48 the big screen, 16:9, its bottom SCR_Y0 over the deck: the bosses stand in front
const SCR_Y0 := 6.0                     # of its lower third (their heads reach about deck + 12 on it from the hero's seat)
const STROBE_MAX_HZ := 3.0              # photosensitivity: flashes stay at or under 3 a second (one per beat is 2.4)
const BACK_Z := -14.0                   # wall behind the stage
const REAR_Z := 40.0                    # wall behind the last row
const ROWS := 36                        # seat rows (the hero's is boss.gd HERO_ROW); some are behind him
const BLOCKS := [[-18.0, -10.7], [-10.0, -4.7], [-4.0, 4.0], [4.7, 10.0], [10.7, 18.0]]
const HALL_LAYER := 2

func build(parent: Node, b) -> void:
	B = b
	root = Node3D.new(); root.name = "Hall"; parent.add_child(root)
	_room(); _stage(); _screen(); _seats(); _lights()

func tick(t: float) -> void:
	var beat: float = B.BEAT
	for m in [led_mat, fan_mat, bar_mat]: m.set_shader_parameter("song_t", t)
	var pulse := 0.6 + 0.4 * absf(sin(t * PI / beat))
	lip_mat.emission_energy_multiplier = 1.2 + 1.6 * pulse
	for i in cones.size():                                                 # the spots sweep across the stage
		var c: Node3D = cones[i]
		c.rotation.z = sin(t * 0.9 + i * 2.1) * 0.3
	screen_mat.set_shader_parameter("song_t", t)
	for i in hop: _place_fan(i, 0.35 + 0.3 * absf(sin(t * 9.0 + i)))
	# v48 the strobes: a hard white flash on the beat, decaying in 70 ms. The panels flash every beat; the light that
	# floods the bosses and the hall only on the second half of every 4 bars (it would wear on the eyes all song)
	var bt := fposmod(t, beat); var b := int(floor(t / beat))
	var f := clampf(1.0 - bt / 0.07, 0.0, 1.0) if t >= 0.0 and beat >= 1.0 / STROBE_MAX_HZ else 0.0
	strobe_mat.albedo_color = Color(0.16, 0.16, 0.2).lerp(Color(1.6, 1.6, 1.8), f)
	strobe_light.light_energy = 5.0 * f if (b / 4) % 4 >= 2 else 0.0
	for i in beams.size():                                                 # the beams behind them fan and cross
		var bm: Node3D = beams[i]
		var sd := 1.0 if i % 2 == 0 else -1.0
		bm.rotation.z = sd * (0.25 + 0.35 * sin(t * 0.8 + i * 0.9))
		bm.rotation.x = 0.35 + 0.15 * sin(t * 0.6 + i * 1.7)

# ---------------------------------------------------------------- helpers
func _mat(col: Color, rough := 0.9, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = rough; m.metallic = metal
	return m
func _glow(col: Color, energy := 2.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = col; m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = energy
	return m
func _add(mesh: Mesh, pos: Vector3, mat: Material, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.position = pos; mi.rotation = rot
	mi.material_override = mat; mi.layers = HALL_LAYER
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)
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
	var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.material_override = mat; mi.layers = HALL_LAYER
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mi)
	return mi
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
func _room() -> void:
	var zc := (BACK_Z + REAR_Z) * 0.5; var zl := REAR_Z - BACK_Z
	var floor_m := _mat(Color("1c1024"), 0.75)
	_box(Vector3(HALL_X * 2.0, 0.2, zl), Vector3(0, -0.1, zc), floor_m)
	var wall := _mat(Color("1a0d24"), 1.0)
	for sd in [-1.0, 1.0]:
		_box(Vector3(0.6, HALL_H, zl), Vector3(sd * HALL_X, HALL_H * 0.5, zc), wall)
		# a balcony along each side wall: its floor, its front with a glowing rail, sconces under it, exit signs by the stage
		_box(Vector3(4.0, 0.5, zl - 16.0), Vector3(sd * (HALL_X - 2.0), 7.0, zc + 6.0), _mat(Color("24112f"), 0.9))
		_box(Vector3(0.2, 1.1, zl - 16.0), Vector3(sd * (HALL_X - 4.0), 7.8, zc + 6.0), _mat(Color("2c1438"), 0.8))
		_box(Vector3(0.08, 0.08, zl - 16.0), Vector3(sd * (HALL_X - 4.05), 8.38, zc + 6.0), _glow(Color(1.0, 0.35, 0.8), 2.2))
		var sc: Array = []
		var z := BACK_Z + 6.0
		while z < REAR_Z - 2.0:
			sc.append(_xf(Vector3(sd * (HALL_X - 0.35), 3.6, z))); sc.append(_xf(Vector3(sd * (HALL_X - 0.35), 13.0, z)))
			z += 5.0
		_multi(_bx(Vector3(0.12, 0.5, 0.3)), sc, _glow(Color(1.0, 0.7, 0.4), 1.6))
		_box(Vector3(0.1, 0.35, 0.9), Vector3(sd * (HALL_X - 0.35), 3.2, 3.5), _glow(Color(0.2, 1.0, 0.35), 2.0))
	_box(Vector3(HALL_X * 2.0, HALL_H, 0.6), Vector3(0, HALL_H * 0.5, BACK_Z), wall)
	_box(Vector3(HALL_X * 2.0, HALL_H, 0.6), Vector3(0, HALL_H * 0.5, REAR_Z), wall)
	_box(Vector3(HALL_X * 2.0, 0.6, zl), Vector3(0, HALL_H, zc), _mat(Color("0e0614"), 1.0))
	for k in 6:                                                            # ceiling truss runs over the crowd
		_box(Vector3(HALL_X * 2.0 - 2.0, 0.5, 0.5), Vector3(0, HALL_H - 1.5, 4.0 + k * 6.0), _mat(Color("3a3348"), 0.5, 0.6))

# ---------------------------------------------------------------- the stage
func _stage() -> void:
	var SX: float = B.STAGE_X; var D: float = B.DECK; var E: float = B.EDGE; var SB: float = B.STAGE_BACK
	# the tower under the deck: a dark backing, steel posts and ledgers every 2.5 m with cross braces, LED bars in the bays
	_box(Vector3(SX * 2.0, D, 0.3), Vector3(0, D * 0.5, E - 0.25), _mat(Color("150a20"), 0.7))
	for sd in [-1.0, 1.0]:
		_box(Vector3(0.3, D, E - SB), Vector3(sd * SX, D * 0.5, (E + SB) * 0.5), _mat(Color("150a20"), 0.7))
	var steel := _mat(Color("6a6478"), 0.4, 0.6)
	var n := int(round(SX * 2.0 / 2.5)); var bw := SX * 2.0 / n
	var posts: Array = []; var ledg: Array = []; var brace: Array = []; var bars: Array = []
	for i in n + 1: posts.append(_xf(Vector3(-SX + i * bw, D * 0.5, E)))
	var levels := int(ceil(D / 2.5)); var lh := D / levels
	for j in levels + 1: ledg.append(_xf(Vector3(0, j * lh, E)))
	var ang := atan2(lh, bw); var bl := sqrt(lh * lh + bw * bw)
	for i in n:
		for j in levels:
			var c := Vector3(-SX + (i + 0.5) * bw, (j + 0.5) * lh, E + 0.02)
			brace.append(_xf(c, Vector3(0, 0, ang))); brace.append(_xf(c, Vector3(0, 0, -ang)))
		if i % 2 == 1: bars.append(_xf(Vector3(-SX + (i + 0.5) * bw, D * 0.5, E - 0.08)))
	_multi(_bx(Vector3(0.18, D, 0.18)), posts, steel)
	_multi(_bx(Vector3(SX * 2.0, 0.14, 0.14)), ledg, steel)
	_multi(_bx(Vector3(bl, 0.07, 0.07)), brace, _mat(Color("4e4860"), 0.5, 0.5))
	bar_mat = ShaderMaterial.new(); bar_mat.shader = _bar_shader()
	_multi(_bx(Vector3(0.12, D - 1.6, 0.06)), bars, bar_mat)
	lip_mat = _glow(Color(1.0, 0.35, 0.8), 2.5)
	_box(Vector3(SX * 2.0, 0.16, 0.16), Vector3(0, D - 0.08, E + 0.05), lip_mat)
	var fl: Array = []
	for i in int(SX * 2.0) + 1: fl.append(_xf(Vector3(-SX + 0.5 + i * (SX * 2.0 - 1.0) / int(SX * 2.0), D - 0.35, E + 0.12)))
	var sm := SphereMesh.new(); sm.radius = 0.09; sm.height = 0.18
	_multi(sm, fl, _glow(Color(1.0, 0.85, 0.55), 3.0))
	# the glass deck the bosses stand on, seen from below: faint blue, its panel joints, a lit back edge
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.55, 0.75, 1.0, 0.16); glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.cull_mode = BaseMaterial3D.CULL_DISABLED; glass.roughness = 0.05; glass.metallic = 0.3
	glass.emission_enabled = true; glass.emission = Color(0.2, 0.3, 0.6); glass.emission_energy_multiplier = 0.25
	_box(Vector3(SX * 2.0, 0.06, E - SB), Vector3(0, D - 0.03, (E + SB) * 0.5), glass)
	var joints: Array = []
	var gx := -SX + 1.9
	while gx < SX: joints.append(_xf(Vector3(gx, D - 0.07, (E + SB) * 0.5), Vector3(0, PI * 0.5, 0))); gx += 1.9
	_multi(_bx(Vector3(E - SB, 0.03, 0.03)), joints, _glow(Color(0.8, 0.9, 1.0), 0.6))
	var jz: Array = []
	var gz := SB + 1.7
	while gz < E: jz.append(_xf(Vector3(0, D - 0.07, gz))); gz += 1.7
	_multi(_bx(Vector3(SX * 2.0, 0.03, 0.03)), jz, _glow(Color(0.8, 0.9, 1.0), 0.6))
	# the LED wall at the back of the stage
	var top: float = B.PROS_TOP
	led_mat = ShaderMaterial.new(); led_mat.shader = _led_shader()
	var q := QuadMesh.new(); q.size = Vector2(SX * 2.0, top - D)
	_add(q, Vector3(0, (D + top) * 0.5, SB), led_mat)
	# the proscenium: two columns from the floor and a header with a row of lights, three spots hung from it
	var col := _mat(Color("22102f"), 0.6)
	for sd in [-1.0, 1.0]:
		_box(Vector3(1.0, top + 1.0, 1.0), Vector3(sd * (SX + 0.5), (top + 1.0) * 0.5, E - 0.3), col)
		_box(Vector3(0.08, top, 0.08), Vector3(sd * (SX - 0.02), top * 0.5, E + 0.25), _glow(Color(0.6, 0.4, 1.0), 1.5))
		# speaker towers on the hall floor beside the stage tower
		var sx: float = sd * (SX + 2.6)
		_box(Vector3(2.4, 9.0, 1.8), Vector3(sx, 4.5, E + 1.6), _mat(Color("0f0716"), 0.8))
		for j in 4:
			var cy := CylinderMesh.new(); cy.top_radius = 0.75; cy.bottom_radius = 0.75; cy.height = 0.12
			_add(cy, Vector3(sx, 1.2 + j * 2.1, E + 2.52), _mat(Color("2b1a38"), 0.5), Vector3(PI * 0.5, 0, 0))
			var cn := CylinderMesh.new(); cn.top_radius = 0.3; cn.bottom_radius = 0.3; cn.height = 0.14
			_add(cn, Vector3(sx, 1.2 + j * 2.1, E + 2.56), _mat(Color("120818"), 0.5), Vector3(PI * 0.5, 0, 0))
	_box(Vector3(SX * 2.0 + 2.0, 1.2, 1.0), Vector3(0, top + 0.6, E - 0.3), col)
	var cans: Array = []; var cc: Array = []
	for i in 15:
		cans.append(_xf(Vector3(-SX + 0.6 + i * (SX * 2.0 - 1.2) / 14.0, top - 0.25, E + 0.1)))
	var can := SphereMesh.new(); can.radius = 0.22; can.height = 0.44
	var cmi := _multi(can, cans, _glow(Color(1, 1, 1), 2.0))
	cmi.multimesh = null
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.mesh = can; mm.instance_count = cans.size()
	var rb: Array = B.RAINBOW
	for i in cans.size(): mm.set_instance_transform(i, cans[i]); mm.set_instance_color(i, rb[i % rb.size()])
	var cm := _glow(Color(1, 1, 1), 2.0); cm.vertex_color_use_as_albedo = true
	cmi.multimesh = mm; cmi.material_override = cm
	var cone_cols := [Color(1, 0.3, 0.7, 0.07), Color(0.5, 0.4, 1, 0.07), Color(1, 0.9, 0.3, 0.06)]
	for k in 3:
		var piv := Node3D.new(); piv.position = Vector3((-0.6 + 0.6 * k) * SX * 0.6, top - 0.3, 0.2); root.add_child(piv)
		var cy := CylinderMesh.new(); cy.top_radius = 0.2; cy.bottom_radius = 2.4; cy.height = top - D; cy.cap_top = false; cy.cap_bottom = false
		var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.albedo_color = cone_cols[k]
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var mi := MeshInstance3D.new(); mi.mesh = cy; mi.material_override = m; mi.position = Vector3(0, -(top - D) * 0.5, 0); mi.layers = HALL_LAYER
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		piv.add_child(mi); cones.append(piv)

# ---------------------------------------------------------------- v48 the big screen, the strobes, the beams behind them
func _screen() -> void:
	var SX: float = B.STAGE_X; var D: float = B.DECK; var SB: float = B.STAGE_BACK
	var h := SCR_W * 9.0 / 16.0; var y0 := D + SCR_Y0; var z := SB + 0.25
	# the frame: a black bezel a little bigger than the picture, a glowing edge round it
	_box(Vector3(SCR_W + 0.8, h + 0.8, 0.3), Vector3(0, y0 + h * 0.5, z - 0.17), _mat(Color("060309"), 0.6))
	var edge := _glow(Color(1.0, 0.35, 0.8), 2.2)
	for sy in [-1.0, 1.0]: _box(Vector3(SCR_W + 0.8, 0.1, 0.1), Vector3(0, y0 + h * 0.5 + sy * (h * 0.5 + 0.4), z), edge)
	for sx in [-1.0, 1.0]: _box(Vector3(0.1, h + 0.8, 0.1), Vector3(sx * (SCR_W * 0.5 + 0.4), y0 + h * 0.5, z), edge)
	screen_mat = ShaderMaterial.new(); screen_mat.shader = _screen_shader()
	if B.close_vp: screen_mat.set_shader_parameter("feed", B.close_vp.get_texture())
	var q := QuadMesh.new(); q.size = Vector2(SCR_W, h)
	_add(q, Vector3(0, y0 + h * 0.5, z + 0.01), screen_mat)
	# the strobes: a truss over the screen and a column each side of it, white panels
	var top := y0 + h + 1.2
	_box(Vector3(SCR_W + 4.0, 0.35, 0.35), Vector3(0, top, z + 0.4), _mat(Color("3a3348"), 0.5, 0.6))
	var sp: Array = []
	for i in 12: sp.append(_xf(Vector3(-SCR_W * 0.5 + 0.5 + i * (SCR_W - 1.0) / 11.0, top - 0.45, z + 0.55)))
	_box(Vector3(SCR_W + 4.0, 0.35, 0.35), Vector3(0, y0 - 1.0, z + 0.4), _mat(Color("3a3348"), 0.5, 0.6))
	for i in 12: sp.append(_xf(Vector3(-SCR_W * 0.5 + 0.5 + i * (SCR_W - 1.0) / 11.0, y0 - 0.55, z + 0.55)))
	strobe_mat = _glow(Color(0.16, 0.16, 0.2), 1.0)
	_multi(_bx(Vector3(0.7, 0.32, 0.18)), sp, strobe_mat)
	strobe_light = OmniLight3D.new(); strobe_light.position = Vector3(0, D + 6.0, SB + 3.0); strobe_light.light_color = Color(0.92, 0.95, 1.0)
	strobe_light.omni_range = 40.0; strobe_light.omni_attenuation = 0.6; strobe_light.light_energy = 0.0
	strobe_light.light_cull_mask = 1 | HALL_LAYER; strobe_light.shadow_enabled = false     # backlights the bosses too
	root.add_child(strobe_light)
	# beams from the deck's back edge, between the bosses and the screen, up and out over the crowd
	var cols := [Color(1, 0.3, 0.7, 0.08), Color(0.4, 0.6, 1, 0.08), Color(1, 0.85, 0.3, 0.07), Color(0.6, 0.35, 1, 0.08)]
	for i in 8:
		var piv := Node3D.new(); piv.position = Vector3(-SX + 1.2 + i * (SX * 2.0 - 2.4) / 7.0, D + 0.15, SB + 1.2); root.add_child(piv)
		_box(Vector3(0.5, 0.3, 0.5), piv.position, _mat(Color("1a1222"), 0.5, 0.5))   # the fixture
		var L := 26.0
		var cy := CylinderMesh.new(); cy.top_radius = 1.6; cy.bottom_radius = 0.12; cy.height = L; cy.cap_top = false; cy.cap_bottom = false
		var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.albedo_color = cols[i % cols.size()]
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var mi := MeshInstance3D.new(); mi.mesh = cy; mi.material_override = m; mi.position = Vector3(0, L * 0.5, 0); mi.layers = HALL_LAYER
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		piv.add_child(mi); beams.append(piv)

# ---------------------------------------------------------------- the seats and the crowd
func _seats() -> void:
	var E: float = B.EDGE
	var seat := _combine([[_bx(Vector3(0.48, 0.1, 0.42)), _xf(Vector3(0, 0.45, -0.22))],           # cushion
						  [_bx(Vector3(0.48, 0.52, 0.07)), _xf(Vector3(0, 0.66, 0), Vector3(-0.12, 0, 0))],   # back, leaning back
						  [_bx(Vector3(0.48, 0.07, 0.12)), _xf(Vector3(0, 0.93, 0.03))],          # padded top roll
						  [_bx(Vector3(0.06, 0.62, 0.36)), _xf(Vector3(0.25, 0.31, -0.16))]])     # armrest and leg
	var fan := _combine([[_bx(Vector3(0.4, 0.5, 0.26)), _xf(Vector3(0, 0.78, -0.25))],                # torso
						 [_bx(Vector3(0.12, 0.1, 0.12)), _xf(Vector3(0, 1.07, -0.25))],               # neck
						 [_sphere(0.115), _xf(Vector3(0, 1.22, -0.25))],                              # head
						 [_bx(Vector3(0.36, 0.14, 0.42)), _xf(Vector3(0, 0.55, -0.38))]])            # lap
	var arm := _combine([[_bx(Vector3(0.08, 0.62, 0.08)), _xf(Vector3(0.18, 1.3, -0.25), Vector3(0, 0, -0.15))]])
	var phone := _bx(Vector3(0.08, 0.15, 0.015))
	var sx: Array = []; var fx: Array = []; var fc: Array = []; var ax: Array = []; var ac: Array = []; var px: Array = []
	var hero_row: int = B.HERO_ROW
	for i in range(1, ROWS + 1):
		var z := E + float(B.ROW0) + (i - 1) * float(B.ROW_P)
		for bk in BLOCKS:
			var x0: float = bk[0]; var x1: float = bk[1]
			var n := int(round((x1 - x0) / 0.52)); var sw := (x1 - x0) / n
			for k in n:
				var x := x0 + (k + 0.5) * sw
				# a cross-aisle the two rows in front of the hero: with a seat back 1 m in front, a low dodge put it across
				# the view; it is also floor for him to walk on later
				if i == hero_row - 1 or i == hero_row - 2: continue
				sx.append(_xf(Vector3(x, 0, z)))
				# the crowd: about half the seats, none in the hero's seat or the two rows past the aisle in front of him (a head at his eye level)
				var h := _hash(i * 1.7 + x, x * 0.37)
				if h > 0.55: continue
				if i >= hero_row - 4 and i <= hero_row and absf(x) < 2.6: continue
				var yaw := (_hash(x, i) - 0.5) * 0.4
				var rec := {"w": Vector3(x, 0, z - 0.25), "row": i, "fi": fx.size(), "ai": -1, "pi": -1, "alive": true,
					"xf": _xf(Vector3(x, 0, z), Vector3(0, yaw, 0))}
				fx.append(_xf(Vector3(x, 0, z), Vector3(0, yaw, 0))); fc.append(Color(h * 9.0, 0, 0, 0))
				if h < 0.07:                                                       # a phone held up
					rec.ai = ax.size(); rec.pi = px.size()
					ax.append(_xf(Vector3(x, 0, z), Vector3(0, yaw, 0))); ac.append(Color(h * 9.0, 0, 0, 0))
					px.append(_xf(Vector3(x, 0, z), Vector3(0, yaw, 0)) * _xf(Vector3(0.27, 1.66, -0.25)))
				fans.append(rec)
	_multi(seat, sx, _mat(Color("5a1028"), 1.0))
	fan_mat = ShaderMaterial.new(); fan_mat.shader = _fan_shader()
	fan_mm = _multi(fan, fx, fan_mat, fc).multimesh
	arm_mm = _multi(arm, ax, fan_mat, ac).multimesh
	phone_mm = _multi(phone, px, _glow(Color(0.8, 0.9, 1.0), 2.5)).multimesh
	# aisle step lights
	var al: Array = []
	for i in range(1, ROWS + 1):
		var z := E + float(B.ROW0) + (i - 1) * float(B.ROW_P) - 0.45
		for x in [-10.35, -4.35, 4.35, 10.35]: al.append(_xf(Vector3(x, 0.05, z)))
	_multi(_bx(Vector3(0.12, 0.06, 0.06)), al, _glow(Color(1.0, 0.75, 0.4), 2.0))
# v49: a fan hit by one of Patrick's shirts is gone (user: "Just the fan at the spot disappear if they get hit"); the seat
# stays. Their instances drop far under the floor.
func kill_fan(i: int) -> void:
	var f: Dictionary = fans[i]
	if not f.alive: return
	f.alive = false; hop.erase(i)
	var gone := Transform3D(Basis(), Vector3(0, -500, 0))
	fan_mm.set_instance_transform(int(f.fi), gone)
	if int(f.ai) >= 0: arm_mm.set_instance_transform(int(f.ai), gone)
	if int(f.pi) >= 0: phone_mm.set_instance_transform(int(f.pi), gone)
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
	fan_mm.set_instance_transform(int(f.fi), xf)
	if int(f.ai) >= 0: arm_mm.set_instance_transform(int(f.ai), xf)
	if int(f.pi) >= 0: phone_mm.set_instance_transform(int(f.pi), xf * _xf(Vector3(0.27, 1.66, -0.25)))
func _sphere(r: float) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = 12; s.rings = 6
	return s

func _lights() -> void:
	var D: float = B.DECK
	# the stage's coloured light spilling over the crowd, and a dim wash over the hall
	for l in [[Vector3(-7, D + 1.0, 3.0), Color(1.0, 0.4, 0.8), 3.0, 40.0], [Vector3(7, D + 1.0, 3.0), Color(0.5, 0.5, 1.0), 3.0, 40.0],
			  [Vector3(0, 14.0, 20.0), Color(0.6, 0.45, 0.9), 1.2, 30.0], [Vector3(0, 3.0, 2.5), Color(1.0, 0.6, 0.9), 2.0, 14.0]]:
		var o := OmniLight3D.new(); o.position = l[0]; o.light_color = l[1]; o.light_energy = l[2]; o.omni_range = l[3]
		o.omni_attenuation = 0.8; o.light_cull_mask = HALL_LAYER; o.shadow_enabled = false
		root.add_child(o)

# ---------------------------------------------------------------- shaders
func _led_shader() -> Shader:
	var s := Shader.new()
	s.code = """
shader_type spatial;
render_mode unshaded, cull_disabled;
uniform float song_t = 0.0;
uniform float beat = 0.42;
vec3 hsv(float h, float s, float v) { vec3 k = clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); return v * mix(vec3(1.0), k, s); }
void fragment() {
	vec2 g = UV * vec2(44.0, 26.0);
	vec2 id = floor(g);
	float d = length(fract(g) - 0.5);
	float on = 0.25 + 0.5 * abs(sin(song_t * 3.14159 / beat * 0.5 + id.x * 0.4 - id.y * 0.6));
	vec3 c = hsv(fract(id.x * 0.03 + id.y * 0.05 + song_t * 0.12), 0.65, 1.0) * on;
	ALBEDO = mix(vec3(0.03, 0.01, 0.05), c, smoothstep(0.34, 0.22, d));
}
"""
	return s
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
vec3 hsv(float h, float s, float v) { vec3 k = clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); return v * mix(vec3(1.0), k, s); }
void fragment() {
	vec4 c = texture(feed, UV);
	float st = UV.x * 1.3 + UV.y * 0.6 - song_t * 0.15;
	vec3 bg = hsv(fract(st * 0.35 + song_t * 0.03), 0.7, 0.18 + 0.1 * smoothstep(0.4, 0.5, abs(fract(st * 3.0) - 0.5)));
	vec3 col = mix(bg, c.rgb, c.a);
	vec2 g = fract(UV * vec2(256.0, 144.0)) - 0.5;
	col *= 0.86 + 0.14 * smoothstep(0.5, 0.2, max(abs(g.x), abs(g.y)));
	col *= 0.94 + 0.06 * sin(UV.y * 900.0);
	float pb = exp(-mod(song_t, beat) * 9.0);
	col *= 1.05 + 0.12 * pb;
	vec2 v = UV - 0.5;
	col *= 1.0 - 0.45 * dot(v, v);
	ALBEDO = col;
}
"""
	return s
func _bar_shader() -> Shader:
	var s := Shader.new()
	s.code = """
shader_type spatial;
render_mode unshaded;
uniform float song_t = 0.0;
uniform float beat = 0.42;
varying float wx;
vec3 hsv(float h, float s, float v) { vec3 k = clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); return v * mix(vec3(1.0), k, s); }
void vertex() { wx = (MODEL_MATRIX * vec4(VERTEX, 1.0)).x; }
void fragment() {
	float ph = abs(sin(song_t * 3.14159 / beat + wx * 0.3));
	ALBEDO = hsv(fract(0.85 + wx * 0.02), 0.7, 0.35 + 0.65 * ph);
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
