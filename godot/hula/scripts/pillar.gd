extends Node
# The Pillar of Jeff (v51): first-person robot-suit boss level.
#   intro  : crazy singing opening cutscene, in-engine 3D (sunset ridge -> green fog -> blue spiral -> black spotlight
#            suit assembly -> whip-cut part study + PILLAR PUNCH -> Jeff's verse -> sunburst suit pose -> race up the
#            pillar -> face-off), lyric cards driven by data/data_pillar_audio.json
#   climb  : orbit the pillar base (circle left/right) and slowly climb it (hold up) under Jeff's attacks (note bolts,
#            note rain, SHIT STORM, spotlight sweep); shoot Jeff to stagger him; call-and-response DUETS with Jeff
#   fight  : center stage duel: strafe the stage, shoot, guard, dash; Jeff's rings/laser/bass drop/shit storm, the pink
#            SOUND CAGE + 3 amps, duet #4, then the SUPER PUNCH finisher into pillar_defeat
#   finish : victory (main._finish(true)); armor 0 / timer 0 -> main._finish(false)
# Owns a SubViewport + World3D (like boss.gd/anthem.gd). Built from primitives + jeff_boss.glb + robot_suit.glb.
const TOP_Y := 41.2              # deck top of the center stage (Jeff's feet)
const PILLAR_R := 4.2
const STAGE_R := 9.0
const JR := 8.66                 # Jeff roams the stage lip at this radius while you climb (0.34 m inside STAGE_R)
const ORBIT_R := 17.5            # climb camera orbit radius (Jeff stands right on the stage lip so he shows from below)
const CLIMB_Y0 := 2.6            # climb eye height at the base
const CLIMB_Y1 := 41.8           # climb eye height at the top (then the camera swoops onto the stage)
const CLIMB_SPD := 2.0
const SEAT_EYE := 1.15           # seated eye height over the lift deck (the ride seat the hero starts in)
const CIRCLE_SPD := 1.15
const ORBIT_AIM_DEG := 3.1       # Jeff's chest sits this far above the screen centre while climbing (inside the hit cone)
const FIGHT_R := 8.4
const FIGHT_ARC := 1.05
const FIGHT_SPD := 1.3
const DASH_T := 0.2
const DASH_LEN := 3.8
const DASH_OIL := 22.0
const FOV := 58.0
const JEFF_MAX := 2000.0
const SHOT_CD := 0.28
const SHOT_DMG := 22.0
const JSCALE := 2.6              # GIANT ROBOT JEFF on the center stage (about 5.65 m tall)
const JSCALE_SMALL := 1.55       # normal-sized Jeff in the cutscene before he grows into his robot self
const JFACE_OFF := 0.0           # yaw tweak if the model's forward is not +Z
const SUIT_P := Vector3.ZERO
# intro timeline (168 BPM, bar 1.42857 s; matches tools/pillar_audio + the default captions below)
const T_B := 4.0
const T_S2 := 9.7143
const T_S3 := 15.4286
const T_S4 := 21.1429
const T_S5 := 26.8571
const T_S6 := 32.5714
const T_S7 := 38.2857
const T_S8 := 44.0
const T_END := 49.7143
const BEAT := 0.357143

const C_RED := Color("d62828")
const C_BLUE := Color("1d4ed8")
const C_CYAN := Color("3bd6ff")
const C_PINK := Color("ff5fae")
const C_YEL := Color("ffd23a")
const C_ORG := Color("ff8a1f")
const C_GRN := Color("4dff6a")
const C_BROWN := Color("7a4a1c")
const C_WHITE := Color("f1f1e6")
const C_VIOLET := Color("3a2166")
const C_NAVY := Color("141b3d")
const C_SKY_TOP := Color("1b1450")
const C_SKY_HOR := Color("ff6a2b")
const PART_NAMES := ["pelvis", "torso", "chest_core", "beads", "backpack", "thruster_L", "thruster_R", "neck", "head", "visor", "crest_V", "ear_L", "ear_R",
	"shoulder_L", "shoulder_R", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "fist_L", "fist_R",
	"thigh_L", "thigh_R", "shin_L", "shin_R", "foot_L", "foot_R"]
const STAGE_OF := {"pelvis": 0, "torso": 0, "chest_core": 1, "beads": 1, "backpack": 2, "thruster_L": 2, "thruster_R": 2,
	"neck": 3, "head": 3, "visor": 3, "crest_V": 3, "ear_L": 3, "ear_R": 3,
	"shoulder_L": 4, "shoulder_R": 4, "upperarm_L": 4, "upperarm_R": 4, "forearm_L": 4, "forearm_R": 4,
	"fist_L": 5, "fist_R": 5, "thigh_L": 6, "thigh_R": 6, "shin_L": 6, "shin_R": 6, "foot_L": 6, "foot_R": 6}
# suit poses: part -> local euler degrees on top of the rest pose (see docs/PILLAR_ROBOT_SUIT.md for axes)
const POSE_STAND := {}
const POSE_LOOKUP := {"head": Vector3(15, 0, 0), "torso": Vector3(4, 0, 0), "shoulder_L": Vector3(0, 0, 6), "shoulder_R": Vector3(0, 0, -6)}
const POSE_HERO := {"torso": Vector3(-5, -8, 0), "head": Vector3(8, 14, 0), "shoulder_R": Vector3(156, 0, 0), "forearm_R": Vector3(10, 0, 0), "fist_R": Vector3(12, 0, 0),
	"shoulder_L": Vector3(-10, 0, 30), "forearm_L": Vector3(98, 0, -22), "thigh_L": Vector3(0, 0, 10), "thigh_R": Vector3(0, 0, -6)}
const POSE_HERO2 := {"torso": Vector3(-5, 8, 0), "head": Vector3(8, -14, 0), "shoulder_L": Vector3(156, 0, 0), "forearm_L": Vector3(10, 0, 0), "fist_L": Vector3(12, 0, 0),
	"shoulder_R": Vector3(-10, 0, -30), "forearm_R": Vector3(98, 0, 22), "thigh_L": Vector3(0, 0, 6), "thigh_R": Vector3(0, 0, -10)}
const POSE_HIPS := {"torso": Vector3(-3, 0, 0), "head": Vector3(4, 0, 0), "shoulder_L": Vector3(-12, 0, 30), "forearm_L": Vector3(98, 0, -24), "shoulder_R": Vector3(-12, 0, -30), "forearm_R": Vector3(98, 0, 24)}
const JFALL := {"pillar_point": "point", "pillar_beckon": "double_take", "pillar_clap_sing": "sing", "pillar_cast": "vogue", "pillar_throw": "thrust",
	"pillar_stagger": "hit", "pillar_shit": "duo_shit", "pillar_defeat": "knockout", "pillar_idle": "idle"}
const JLOOPS := ["pillar_point", "pillar_beckon", "pillar_clap_sing", "pillar_idle", "idle", "dance", "sing", "twerk", "spin_drop"]
const CLIMB_SEQ := ["bolts", "notes", "shit", "sweep", "bolts", "shit", "sweep", "notes"]
const FIGHT_SEQ := ["rings", "laser", "shit", "bass", "rings", "laser", "shit"]
const DUET_H := [7.0, 17.0, 28.0]
const AMP_POS := [Vector3(-4.9, TOP_Y, 1.2), Vector3(0.0, TOP_Y, 4.4), Vector3(4.9, TOP_Y, 1.2)]
const RIDGE_POS := Vector3(10.5, 0.62, 31.0)
const FALL_CAPS := [
	{"t": 4.0, "d": 1.9, "text": "GO! GO! GO!", "who": "suit"}, {"t": 5.95, "d": 1.85, "text": "GO! GO! GO!", "who": "suit"}, {"t": 7.8, "d": 1.9, "text": "GO! GO! GO!", "who": "suit"},
	{"t": 9.714, "d": 2.8, "text": "Steel on my back, sun in my eyes", "who": "suit"}, {"t": 12.55, "d": 2.8, "text": "One tall pillar, one big surprise!", "who": "suit"},
	{"t": 15.43, "d": 2.8, "text": "Suit up, suit up, here we come!", "who": "suit"}, {"t": 18.3, "d": 2.8, "text": "Built like thunder, beating like a drum!", "who": "suit"},
	{"t": 21.15, "d": 2.8, "text": "Hand over hand, up the redline!", "who": "suit"}, {"t": 24.0, "d": 2.8, "text": "Power to the max — PILLAR PUNCH!", "who": "suit"},
	{"t": 26.87, "d": 2.8, "text": "Jeff is gay, so gay — I'm the king of the show!", "who": "jeff"}, {"t": 29.75, "d": 2.8, "text": "Gayness trumps all, and I'm not letting go!", "who": "jeff"},
	{"t": 32.58, "d": 2.8, "text": "I'm the best — yes, I'm coming for Jeff!", "who": "suit"}, {"t": 35.45, "d": 2.8, "text": "One tall pillar, one giant step!", "who": "suit"},
	{"t": 38.29, "d": 2.8, "text": "GO! GO! GO!", "who": "suit"}, {"t": 41.15, "d": 2.8, "text": "GO! GO! GO!", "who": "suit"},
	{"t": 44.0, "d": 2.85, "text": "GO! GO! GO!", "who": "suit"}, {"t": 46.85, "d": 2.85, "text": "PILLAR PUNCH!", "who": "suit"},
]

var m: Node2D
var first_person := true
var qa_audio_only := false
var qa_dbg := OS.get_environment("PILLAR_DBG") == "1"
var qa_bot_skip := true           # QA bot: skip the intro after 2.2 s (shotter `nointroskip` keeps it for video renders)
var qa_skip_render := false
var state := "intro"             # intro -> climb -> fight
var phase := "intro"
var t := 0.0                     # level clock (s)
var intro_t := 0.0
var int_ilen := 50.0
var intro_song_t := 0.0
var just_t: float = T_B          # extra tail detected from the intro stream
var finished := false
var won := false

# render nodes
var vp: SubViewport
var cam: Camera3D
var env: Environment
var sky_mat: ProceduralSkyMaterial
var we: WorldEnvironment
var sun: DirectionalLight3D
var fill: DirectionalLight3D
var spot: SpotLight3D
var stage_spot: SpotLight3D
var seat_lift: Node3D
var stage_grp: Node3D
var jsc := JSCALE
var jskel: Skeleton3D
var jarmor: Dictionary = {}
var jrest: Dictionary = {}
var armor_meshes: Array = []
var armor_all := false
var world: Node3D
var jeff: Node3D
var jap: AnimationPlayer
var suit: Node3D
var burst: Node3D
var beam_mesh: MeshInstance3D
var cage_node: Node3D
var amp_nodes: Array = []
var suit_parts: Dictionary = {}
var suit_rest: Dictionary = {}
var _frozen := false
var _vp_w := 0
var _vs := 2.0

# audio
var adata: Dictionary = {}
var intro_caps: Array = []
var duets: Array = []
var jeff_vox: Dictionary = {}
var jeff_vox_any: Array = []
var barks: Dictionary = {}
var intro_p: AudioStreamPlayer
var loop_p: AudioStreamPlayer
var vox_p: AudioStreamPlayer
var vox_p2: AudioStreamPlayer
var loop_on := false
var loop_t := 0.0
var vox_t := 0.0
var vox_dur := 0.0
var vox2_t := 0.0

# gameplay state
var th := 0.0                    # climb orbit azimuth (rad)
var j_az := 0.0                  # Jeff's azimuth on the stage lip (follows the player around the rim)
var climb_h := CLIMB_Y0          # climb eye height
var climb_vel := 0.0
var circle_vel := 0.0
var aim_yaw := 0.0
var aim_pitch := 0.0
var jeff_hp := JEFF_MAX
var score := 0
var hits_taken := 0
var duets_hit := 0
var duets_missed := 0
var oil := 100.0
var guard_on := false
var invuln := 0.0
var fire_cd := 0.0
var muzzle_t := 0.0
var hit_mark := 0.0
var hurt_flash := 0.0
var splat_t := 0.0
var dash_fx := 0.0
var jflash := 0.0
var jstagger_t := 0.0
var jstagger_hits := 0
var jhits_t := 0.0
var climb_stage := 0
var climb_atk_cd := 3.0
var climb_atk := ""
var climb_wind := 0.0
var climb_atk_i := 0
var climb_descend := false
var beam_on := false
var beam_ang := 0.0
var beam_dir := 1.0
var beam_t := 0.0
var beam_len := 4.4
var beam_hit_cd := 0.0
var duet_h := DUET_H.duplicate()
var duet_i := 0
var duet_active := false
var duet_stage := ""
var duet_t := 0.0
var duet_call_dur := 1.6
var duet_ans_dur := 1.6
var duet_data: Dictionary = {}
var duet_retry := 0.0
var hint_t := 0.0
var taunt_cd := 0.0
var _last_step := -1
# fight
var fight_t := 0.0
var fight_in := 0.0
var fa := 0.0
var last_move := 1.0
var dash_t := 0.0
var dash_cd := 0.0
var dash_dir := 1.0
var _want_dash := false
# input holds (screen touch zones + keys polled in tick)
var hold_left := false
var hold_right := false
var hold_climb := false
var hold_fire := false
var hold_guard := false
var hold_other := false
var _touch_zone: Dictionary = {}
var fight_phase := "intro"       # intro -> duel -> cage -> finish
var fight_atk_cd := 2.8
var fight_atk := ""
var fight_wind := 0.0
var fight_atk_i := 0
var fatk_gap := 0.0
var cage_on := false
var cage_done := false
var amps: Array = []
var laser_state := ""            # "" warn lock fire
var laser_t := 0.0
var laser_from := Vector3.ZERO
var laser_to := Vector3.ZERO
var laser_locked := Vector3.ZERO
var laser_hit := false
var bass_on := false
var bass_t := 0.0
var bass_fired := false
var fin_t := 0.0
var fin_done := false
var duet4_done := false
var duet4_cd := 0.0
var confetti_t := 0.0
var _pre_cam := Vector3.ZERO
var _pre_fwd := Vector3.FORWARD

# fx
var bolts: Array = []
var pending: Array = []
var tracers: Array = []
var sparks: Array = []
var popups: Array = []
var banner_txt := ""
var banner_t := 0.0
var banner_col := Color.WHITE
var _cpos := Vector3.ZERO
var _cfw := Vector3.FORWARD
var _vac_pos := Vector3(0, 0, 0)
var _vac_fwd := Vector3.FORWARD
var _petals: Array = []
var _splat_spots: Array = []
var _x_bg := ""
var _burst_v := 0.0
var _fog_v := 0.0
var _spiral_v := 0.0
var _flash_v := 0.0
var _spot_v := 0.0
var _speed_v := 0.0
var _bars_v := 0.0
var _petal_v := 0.0
var _fade_v := 0.0
var _mats: Dictionary = {}
var _dbg_t := 0.0
var _bot_t := 0.0
var _bot_dir := 1.0
var _bot_dodge_t := 0.0
var _bot_dodge_dir := 1.0
var _bot_aim_target := Vector3.ZERO
var _bot_cage_aim := -1
var _j_stagger_anim_t := 0.0
var _j_idle_resume := 0.0

# ---------------------------------------------------------------- setup
func _ready() -> void:
	qa_audio_only = OS.get_environment("PILLAR_AUDIO_ONLY") == "1" or OS.get_environment("ANTHEM_AUDIO_ONLY") == "1"
	build_probe()
	_build_vp()
	_build_world()
	_load_jeff()
	_load_suit()
	_build_burst()
	_build_cage()
	_build_amps()
	_load_audio_data()
	_setup_audio()
	_seed_petals()
	_set_cam(Vector3(13.2, 2.0, 40.6), Vector3(0, 27.0, 0), 56.0)
	_intro_scene(0.0)
	if qa_audio_only:
		intro_p.play()
	else:
		if intro_p.stream: intro_p.play()

func build_probe() -> void:
	pass

func _vs_scale() -> float:
	var e := OS.get_environment("PILLAR_VS")
	if e != "":
		return clampf(float(e), 0.5, 2.0)
	return 2.0

func _build_vp() -> void:
	vs_reset()
	vp = SubViewport.new()
	vp.transparent_bg = false
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.world_3d = World3D.new()
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if qa_audio_only else SubViewport.UPDATE_ALWAYS
	add_child(vp)
	cam = Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.fov = FOV
	cam.near = 0.12
	cam.far = 700.0
	vp.add_child(cam)
	sun = DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.72, 0.42)
	sun.light_energy = 1.35
	vp.add_child(sun)
	fill = DirectionalLight3D.new()
	fill.light_color = Color(1.0, 0.86, 0.74)
	fill.light_energy = 0.9
	vp.add_child(fill)
	fill.look_at_from_position(Vector3(34, 42, 70), Vector3.ZERO, Vector3.UP)
	stage_spot = SpotLight3D.new()
	stage_spot.light_color = Color(1.0, 0.9, 0.78)
	stage_spot.light_energy = 5.5
	stage_spot.spot_range = 30.0
	stage_spot.spot_angle = 30.0
	stage_spot.spot_attenuation = 0.6
	stage_spot.visible = false
	vp.add_child(stage_spot)
	spot = SpotLight3D.new()
	spot.light_color = Color(1.0, 0.95, 0.85)
	spot.light_energy = 9.0
	spot.spot_range = 22.0
	spot.spot_angle = 30.0
	spot.visible = false
	vp.add_child(spot)
	env = Environment.new()
	sky_mat = ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color("130c3c")
	sky_mat.sky_horizon_color = Color("ff6f30")
	sky_mat.sky_curve = 0.075
	sky_mat.ground_bottom_color = Color("100a1c")
	sky_mat.ground_horizon_color = Color("ff8a3a")
	sky_mat.ground_curve = 0.04
	sky_mat.sun_angle_max = 14.0
	sky_mat.sun_curve = 0.06
	var sk := Sky.new()
	sk.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sk
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.5, 0.38, 0.62)
	env.ambient_light_energy = 0.6
	env.fog_enabled = true
	env.fog_light_color = Color("ff8d55")
	env.fog_light_energy = 0.55
	env.fog_density = 0.0015
	env.fog_sky_affect = 0.0
	we = WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	# the sun sits low behind the pillar (the intro looks toward it)
	var sunpos := Vector3(-72, 16, -320)
	sun.look_at_from_position(sunpos, Vector3.ZERO, Vector3.UP)
	# a bright sun disc we can guarantee in the compatibility renderer
	var sdisc := SphereMesh.new(); sdisc.radius = 17.0; sdisc.height = 34.0; sdisc.radial_segments = 20; sdisc.rings = 10
	var smi := MeshInstance3D.new(); smi.mesh = sdisc; smi.position = sunpos.normalized() * 420.0
	smi.material_override = _get_mat(Color("ffe08a"), "sky")
	smi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	vp.add_child(smi)
	_resize_vp()

func vs_reset() -> void:
	_vp_w = 0
	_vs = _vs_scale()

func _resize_vp() -> void:
	var rw: float = maxf(1.0, m._right())
	if int(rw) == _vp_w and vp != null:
		return
	_vp_w = int(rw)
	if vp:
		vp.size = Vector2i(maxi(64, int(rw * _vs)), maxi(32, int(m.FH * _vs)))

func _get_mat(col: Color, kind: String) -> StandardMaterial3D:
	var key := "%s|%s" % [col.to_html(), kind]
	if _mats.has(key): return _mats[key]
	var mt := StandardMaterial3D.new()
	if kind == "neon" or kind == "sky":
		mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt.albedo_color = col
	elif kind == "glass":
		mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt.albedo_color = col
		mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mt.cull_mode = BaseMaterial3D.CULL_DISABLED
		mt.disable_receive_shadows = true
	elif kind == "glow":
		mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt.albedo_color = col
	else:
		mt.albedo_color = col
		mt.roughness = 0.82
		mt.metallic = 0.0
	_mats[key] = mt
	return mt

func _mi(parent: Node, mesh: Mesh, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = _get_mat(col, kind)
	mi.position = pos
	mi.rotation_degrees = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi

func _box(parent: Node, size: Vector3, pos: Vector3, col: Color, rot := Vector3.ZERO, kind := "lit") -> MeshInstance3D:
	var bm := BoxMesh.new(); bm.size = size
	return _mi(parent, bm, pos, col, kind, rot)

func _cyl(parent: Node, r_top: float, r_bot: float, h: float, pos: Vector3, col: Color, rot := Vector3.ZERO, kind := "lit", seg := 20) -> MeshInstance3D:
	var cm := CylinderMesh.new(); cm.top_radius = r_top; cm.bottom_radius = r_bot; cm.height = h; cm.radial_segments = seg; cm.rings = 1
	return _mi(parent, cm, pos, col, kind, rot)

func _sph(parent: Node, r: float, pos: Vector3, col: Color, kind := "lit", seg := 14, sc := Vector3.ONE) -> MeshInstance3D:
	var sm := SphereMesh.new(); sm.radius = r; sm.height = r * 2.0; sm.radial_segments = seg; sm.rings = maxi(4, seg / 2)
	var mi := _mi(parent, sm, pos, col, kind)
	mi.scale = sc
	return mi

func _tor(parent: Node, r_in: float, r_out: float, pos: Vector3, col: Color, rot := Vector3.ZERO, kind := "neon", rings := 40) -> MeshInstance3D:
	var tm := TorusMesh.new(); tm.inner_radius = r_in; tm.outer_radius = r_out; tm.rings = rings; tm.ring_segments = 8
	return _mi(parent, tm, pos, col, kind, rot)

# ---------------------------------------------------------------- 3D world
func _build_world() -> void:
	world = Node3D.new()
	world.name = "World"
	vp.add_child(world)
	# outer ground + arena floor
	_cyl(world, 150, 150, 0.1, Vector3(0, -0.75, 0), Color("1d2a33"), Vector3.ZERO, "lit", 32)
	_cyl(world, 62, 62, 0.5, Vector3(0, -0.3, 0), Color("19322f"), Vector3.ZERO, "lit", 40)
	_cyl(world, 34, 34, 0.08, Vector3(0, 0.0, 0), Color("26314a"), Vector3.ZERO, "lit", 44)
	_tor(world, 33.2, 33.9, Vector3(0, 0.06, 0), C_CYAN, Vector3.ZERO, "neon", 56)
	_tor(world, 23.5, 24.0, Vector3(0, 0.06, 0), C_PINK, Vector3.ZERO, "neon", 48)
	_tor(world, 13.5, 13.9, Vector3(0, 0.06, 0), C_YEL, Vector3.ZERO, "neon", 40)
	# stadium stands: 18 sectors x 3 tiers with neon bands
	var NS := 18
	for i in NS:
		var a := TAU * (float(i) + 0.5) / float(NS)
		var sx := sin(a); var cz := cos(a)
		for k in 3:
			var rr := 46.0 + float(k) * 3.6
			var yk := 1.3 + float(k) * 2.3
			var col := Color("2a2148") if (i + k) % 2 == 0 else Color("1c2850")
			_box(world, Vector3(17.2, 2.6, 3.5), Vector3(sx * rr, yk, cz * rr), col, Vector3(0, rad_to_deg(a), 0))
			if k == 2:
				var nc := C_PINK if i % 3 == 0 else (C_CYAN if i % 3 == 1 else C_YEL)
				_box(world, Vector3(16.6, 0.32, 0.3), Vector3(sx * (rr - 1.75), yk + 1.35, cz * (rr - 1.75)), nc, Vector3(0, rad_to_deg(a), 0), "neon")
		# crowd sparkle strip between tier 0 and 1
		if i % 2 == 0:
			_box(world, Vector3(15.0, 0.5, 0.4), Vector3(sx * 45.6, 2.65, cz * 45.6), Color("ffd9a0"), Vector3(0, rad_to_deg(a), 0), "glow")
	# floodlight towers
	for k in 6:
		var a2 := TAU * float(k) / 6.0 + 0.52
		var px := sin(a2) * 50.5; var pz := cos(a2) * 50.5
		_cyl(world, 0.32, 0.5, 27.0, Vector3(px, 13.0, pz), Color("232840"), Vector3.ZERO, "lit", 8)
		_box(world, Vector3(4.4, 2.2, 1.0), Vector3(px, 27.3, pz), Color("191d30"), Vector3(0, rad_to_deg(a2), 0))
		_box(world, Vector3(3.8, 1.3, 0.3), Vector3(sin(a2) * 49.9, 27.3, cos(a2) * 49.9), Color("fff4c8"), Vector3(0, rad_to_deg(a2), 0), "sky")
	# distant hills / mesas ring
	for k in 14:
		var a3 := TAU * float(k) / 14.0 + 0.2
		var rr2 := 108.0 + 22.0 * sin(k * 2.3)
		var hh := 15.0 + 11.0 * absf(sin(k * 1.7 + 0.4))
		var hc := Color("1f3b36") if k % 3 == 0 else (Color("263048") if k % 3 == 1 else Color("3a2a4c"))
		_cyl(world, 1.5, 26.0 + 8.0 * sin(k * 0.9), hh, Vector3(sin(a3) * rr2, hh * 0.5 - 1.2, cos(a3) * rr2), hc, Vector3.ZERO, "lit", 7)
	# near ridge set (intro shot A)
	_box(world, Vector3(17.0, 1.0, 9.0), Vector3(9.0, 0.12, 31.0), Color("131a26"), Vector3(0, -12, 0))
	_cyl(world, 2.2, 6.5, 3.2, Vector3(2.0, 0.3, 34.5), Color("182430"), Vector3.ZERO, "lit", 7)
	_cyl(world, 1.8, 5.0, 2.4, Vector3(17.0, 0.1, 27.5), Color("151f2a"), Vector3.ZERO, "lit", 7)
	# ---- the pillar
	var ph := TOP_Y - 0.8
	_cyl(world, PILLAR_R, PILLAR_R * 1.02, ph, Vector3(0, ph * 0.5, 0), Color("2c4a6e"), Vector3.ZERO, "lit", 28)
	_cyl(world, 8.2, 9.2, 2.4, Vector3(0, 1.2, 0), Color("1b2242"), Vector3.ZERO, "lit", 32)
	_tor(world, 8.1, 8.5, Vector3(0, 2.42, 0), C_CYAN, Vector3.ZERO, "neon", 48)
	_tor(world, 8.6, 8.95, Vector3(0, 0.08, 0), C_PINK, Vector3.ZERO, "neon", 48)
	for k in 9:
		var yb := 6.0 + float(k) * 4.0
		_cyl(world, 4.52, 4.52, 0.55, Vector3(0, yb, 0), Color("4a2f80") if k % 2 == 0 else Color("2f3c8a"), Vector3.ZERO, "lit", 24)
		_cyl(world, 4.56, 4.56, 0.16, Vector3(0, yb - 0.36, 0), C_CYAN if k % 2 == 0 else C_PINK, Vector3.ZERO, "neon", 24)
	# vertical neon strips alternating around the pillar
	for k in 4:
		var av := TAU * float(k) / 4.0 + 0.785
		_box(world, Vector3(0.34, ph - 2.0, 0.2), Vector3(sin(av) * 4.62, 2.4 + ph * 0.5, cos(av) * 4.62), C_PINK if k % 2 == 0 else C_YEL, Vector3(0, rad_to_deg(av), 0), "neon")
	# ground speaker towers around the base (outside the orbit)
	for k in 4:
		var aw := TAU * float(k) / 4.0 + 1.05
		var tp := Vector3(sin(aw) * 33.0, 0, cos(aw) * 33.0)
		_box(world, Vector3(3.0, 7.0, 3.0), tp + Vector3(0, 3.5, 0), Color("1a1830"), Vector3(0, rad_to_deg(aw), 0))
		_box(world, Vector3(3.05, 0.34, 3.05), tp + Vector3(0, 7.1, 0), C_PINK if k % 2 == 0 else C_CYAN, Vector3(0, rad_to_deg(aw), 0), "neon")
		_cyl(world, 0.85, 0.4, 0.4, tp + Vector3(sin(aw) * 1.35, 4.7, cos(aw) * 1.35), Color("2c2c44"), Vector3(90, rad_to_deg(aw), 0), "lit", 12)
		_cyl(world, 0.85, 0.4, 0.4, tp + Vector3(sin(aw) * 1.35, 2.5, cos(aw) * 1.35), Color("2c2c44"), Vector3(90, rad_to_deg(aw), 0), "lit", 12)
	# ---- the center stage (own node so shot A of the intro can raise it out of the pillar)
	stage_grp = Node3D.new(); stage_grp.name = "Stage"; world.add_child(stage_grp)
	_cyl(stage_grp, STAGE_R, STAGE_R, 1.6, Vector3(0, TOP_Y - 0.8, 0), Color("1a1a44"), Vector3.ZERO, "lit", 40)
	_cyl(stage_grp, 4.8, STAGE_R, 3.0, Vector3(0, TOP_Y - 1.6 - 1.5, 0), Color("221a52"), Vector3.ZERO, "lit", 36)
	_tor(stage_grp, 7.0, 7.28, Vector3(0, TOP_Y - 2.05, 0), C_PINK, Vector3.ZERO, "neon", 40)
	_tor(stage_grp, 5.5, 5.72, Vector3(0, TOP_Y - 3.05, 0), C_YEL, Vector3.ZERO, "neon", 36)
	_tor(stage_grp, STAGE_R - 0.28, STAGE_R + 0.1, Vector3(0, TOP_Y + 0.02, 0), C_PINK, Vector3.ZERO, "neon", 56)
	_tor(stage_grp, 6.1, 6.4, Vector3(0, TOP_Y + 0.03, 0), C_CYAN, Vector3.ZERO, "neon", 48)
	_tor(stage_grp, STAGE_R - 0.42, STAGE_R - 0.08, Vector3(0, TOP_Y - 1.58, 0), C_CYAN, Vector3.ZERO, "neon", 52)
	_cyl(stage_grp, 3.1, 3.1, 0.05, Vector3(0, TOP_Y + 0.03, 0), Color("2a3568"), Vector3.ZERO, "lit", 32)
	_tor(stage_grp, 3.0, 3.25, Vector3(0, TOP_Y + 0.06, 0), C_YEL, Vector3.ZERO, "neon", 40)
	# stage speaker stacks
	for k in 3:
		var aq := PI + (float(k) - 1.0) * 1.0
		var sp := Vector3(sin(aq) * 6.7, TOP_Y, cos(aq) * 6.7)
		_box(stage_grp, Vector3(2.3, 2.9, 1.6), sp + Vector3(0, 1.45, 0), Color("15121f"), Vector3(0, rad_to_deg(aq), 0))
		var fc := Vector3(-sin(aq), 0, -cos(aq))
		for yy in [0.85, 2.05]:
			_cyl(stage_grp, 0.72, 0.62, 0.3, sp + fc * 0.85 + Vector3(0, yy, 0), Color("2d2d44"), Vector3(90, rad_to_deg(aq), 0), "lit", 14)
		_box(stage_grp, Vector3(2.35, 0.22, 1.65), sp + Vector3(0, 2.98, 0), C_CYAN if k % 2 == 0 else C_PINK, Vector3(0, rad_to_deg(aq), 0), "neon")
	# fake volumetric spotlight cones from the stage rim
	for k in 4:
		var ac := PI + (float(k) - 1.5) * 0.52
		var cp := Vector3(sin(ac) * 8.2, TOP_Y + 7.2, cos(ac) * 8.2)
		var cone := _cyl(stage_grp, 0.3, 2.2, 15.0, cp, Color(1.0, 0.86, 0.55, 0.07), Vector3(-24, 0, 0), "glass", 12)
		cone.rotation = Vector3(0, -ac, 0) * Basis.from_euler(Vector3(deg_to_rad(-24.0), 0, 0))
	# neon sign behind Jeff
	_box(stage_grp, Vector3(8.4, 2.6, 0.45), Vector3(0, TOP_Y + 6.6, -8.1), Color("141126"), Vector3(0, 0, 0))
	_box(stage_grp, Vector3(8.7, 0.18, 0.2), Vector3(0, TOP_Y + 7.95, -7.9), C_PINK, Vector3.ZERO, "neon")
	_box(stage_grp, Vector3(8.7, 0.18, 0.2), Vector3(0, TOP_Y + 5.25, -7.9), C_CYAN, Vector3.ZERO, "neon")
	var lb := Label3D.new()
	lb.text = "JEFF LIVE!"
	lb.font_size = 150
	lb.pixel_size = 0.0125
	lb.modulate = Color("ffe14d")
	lb.outline_size = 26
	lb.outline_modulate = Color("120a20")
	lb.position = Vector3(0, TOP_Y + 6.55, -7.8)
	lb.billboard = BaseMaterial3D.BILLBOARD_DISABLED
	lb.shaded = false
	stage_grp.add_child(lb)
	for k in 3:
		_sph(stage_grp, 0.42, Vector3(-5.1 + float(k) * 5.1, TOP_Y + 8.55, -7.9), C_PINK if k != 1 else C_YEL, "sky", 10)
	# climb beam (spotlight sweep) + markers, hidden until used
	beam_mesh = _cyl(world, 0.62, 0.62, 11.0, Vector3(0, 0, 0), Color("ff5fae"), Vector3.ZERO, "neon", 12)
	beam_mesh.visible = false
	_build_seat_lift()

# The seat lift ("centre of the stage" ride): a hovering vaquero-coloured seat pod with a roll-cage canopy arch that frames
# the view while you look up the pillar; the level starts with the hero seated in it (camera = its eye point, SEAT_EYE up).
func _build_seat_lift() -> void:
	seat_lift = Node3D.new(); seat_lift.name = "SeatLift"; seat_lift.visible = false
	world.add_child(seat_lift)
	var dark := Color("1b2034"); var blue := Color("1748c6"); var red := Color("d0141f"); var gold := Color("f6b51e"); var steel := Color("98a3b5")
	_cyl(seat_lift, 2.5, 2.9, 0.34, Vector3(0, -0.17, 0), dark, Vector3.ZERO, "lit", 28)
	_tor(seat_lift, 2.45, 2.78, Vector3(0, 0.01, 0), C_CYAN, Vector3.ZERO, "neon", 36)
	_tor(seat_lift, 2.86, 3.02, Vector3(0, -0.3, 0), blue, Vector3.ZERO, "lit", 36)
	_cyl(seat_lift, 1.7, 2.2, 0.22, Vector3(0, -0.45, 0), Color("2a3568"), Vector3.ZERO, "lit", 24)
	_sph(seat_lift, 1.3, Vector3(0, -0.6, 0), Color("7fe9ff"), "sky", 16, Vector3(1.0, 0.35, 1.0))
	# the seat (cushion, backrest, headrest ring) behind the eye
	_box(seat_lift, Vector3(0.95, 0.28, 0.9), Vector3(0, 0.42, 0.12), red)
	_box(seat_lift, Vector3(1.0, 1.35, 0.3), Vector3(0, 1.05, 0.62), red, Vector3(-8, 0, 0))
	_box(seat_lift, Vector3(0.86, 0.42, 0.12), Vector3(0, 1.72, 0.5), blue, Vector3(-8, 0, 0))
	_tor(seat_lift, 0.34, 0.5, Vector3(0, 1.78, 0.46), gold, Vector3(90, 0, 0), "lit", 20)
	# armrests, joysticks and cup-holder straws
	for side in [1, -1]:
		_box(seat_lift, Vector3(0.26, 0.14, 1.0), Vector3(0.68 * side, 0.76, 0.02), dark)
		_box(seat_lift, Vector3(0.28, 0.05, 1.02), Vector3(0.68 * side, 0.85, 0.02), gold)
		_box(seat_lift, Vector3(0.2, 0.32, 0.26), Vector3(0.68 * side, 0.66, -0.28), blue)
		_cyl(seat_lift, 0.045, 0.06, 0.34, Vector3(0.68 * side, 1.0, -0.34), steel, Vector3.ZERO, "lit", 8)
		_sph(seat_lift, 0.085, Vector3(0.68 * side, 1.19, -0.34), C_ORG if side > 0 else C_CYAN, "sky", 10)
	# canopy side struts + edge pods (kept to the screen edges so the framing never crosses the reticle)
	for side in [1, -1]:
		_box(seat_lift, Vector3(0.12, 3.05, 0.14), Vector3(1.46 * side, 1.52, -1.3), blue)
		_box(seat_lift, Vector3(0.045, 2.3, 0.045), Vector3(1.38 * side, 1.35, -1.22), gold)
		_box(seat_lift, Vector3(0.16, 0.1, 1.5), Vector3(1.46 * side, 0.06, -0.65), dark)
		var elb := _box(seat_lift, Vector3(0.62, 0.11, 0.14), Vector3(1.2 * side, 2.98, -1.3), gold)
		elb.rotation_degrees = Vector3(0, 0, -24 * side)
		_box(seat_lift, Vector3(0.26, 0.05, 0.16), Vector3(1.3 * side, 2.9, -1.3), C_CYAN, Vector3.ZERO, "neon")
		_box(seat_lift, Vector3(0.34, 0.5, 0.1), Vector3(1.08 * side, 1.7, -1.2), dark)
		_sph(seat_lift, 0.07, Vector3(1.08 * side, 1.86, -1.16), C_PINK if side > 0 else C_YEL, "sky", 8)
		_box(seat_lift, Vector3(0.26, 0.09, 0.03), Vector3(1.08 * side, 1.7, -1.14), C_CYAN, Vector3.ZERO, "neon")
		var br := _box(seat_lift, Vector3(0.1, 0.1, 2.9), Vector3(1.46 * side, 1.45, 0.0), steel)
		br.rotation_degrees = Vector3(-24.0, 0, 0)

func _load_jeff() -> void:
	if ResourceLoader.exists("res://art/jeff_boss.glb"):
		var ps: PackedScene = ResourceLoader.load("res://art/jeff_boss.glb")
		jeff = ps.instantiate() as Node3D
	if jeff == null:
		jeff = Node3D.new()
		var bm := BoxMesh.new(); bm.size = Vector3(1.2, 2.0, 0.8)
		var mi := MeshInstance3D.new(); mi.mesh = bm; mi.material_override = _get_mat(Color("f2c14e"), "lit"); mi.position = Vector3(0, 1.0, 0); jeff.add_child(mi)
	world.add_child(jeff)
	_set_jscale(JSCALE)
	jeff.position = Vector3(0, TOP_Y, 0)
	var aps := jeff.find_children("*", "AnimationPlayer", true, false)
	jap = aps[0] if aps.size() > 0 else null
	if jap:
		for nm in jap.get_animation_list():
			if nm in JLOOPS and jap.has_animation(nm):
				jap.get_animation(nm).loop_mode = Animation.LOOP_LINEAR
		_jplay("pillar_beckon", 0.0, 1.0, true)
	_build_robot_jeff()

# ---- GIANT ROBOT JEFF: pink/gold/heart mech armour bolted onto Jeff's bones (BoneAttachment3D -> follows every animation)
func _ba(bone: String) -> BoneAttachment3D:
	if jarmor.has(bone): return jarmor[bone]
	if jskel == null: return null
	var idx := jskel.find_bone(bone)
	if idx < 0: return null
	var ba := BoneAttachment3D.new()
	ba.bone_name = bone
	jskel.add_child(ba)
	jarmor[bone] = ba
	jrest[bone] = jskel.get_bone_global_rest(idx)
	return ba

func _aj(bone: String, mesh: Mesh, pos_m: Vector3, col: Color, kind: String, rot := Vector3.ZERO, grp := 0) -> void:
	var ba := _ba(bone)
	if ba == null: return
	var r: Transform3D = jrest[bone]
	var des := Transform3D(Basis.from_euler(rot * (PI / 180.0)), pos_m)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = _get_mat(col, kind)
	mi.transform = r.affine_inverse() * des
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ba.add_child(mi)
	armor_meshes.append([mi, grp])
	mi.visible = armor_all

func _amesh_box(sz: Vector3, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0) -> void:
	var bm := BoxMesh.new(); bm.size = sz
	_aj(bone, bm, pos, col, kind, rot, grp)

func _amesh_cyl(rt: float, rb: float, h: float, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0, seg := 16) -> void:
	var cm := CylinderMesh.new(); cm.top_radius = rt; cm.bottom_radius = rb; cm.height = h; cm.radial_segments = seg; cm.rings = 1
	_aj(bone, cm, pos, col, kind, rot, grp)

func _amesh_sph(r: float, bone: String, pos: Vector3, col: Color, kind := "sky", grp := 0, seg := 12) -> void:
	var sm := SphereMesh.new(); sm.radius = r; sm.height = r * 2.0; sm.radial_segments = seg; sm.rings = maxi(4, seg / 2)
	_aj(bone, sm, pos, col, kind, Vector3.ZERO, grp)

func _amesh_tor(ri: float, ro: float, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0) -> void:
	var tm := TorusMesh.new(); tm.inner_radius = ri; tm.outer_radius = ro; tm.rings = 24; tm.ring_segments = 8
	_aj(bone, tm, pos, col, kind, rot, grp)

func _build_robot_jeff() -> void:
	if jeff == null: return
	var sks := jeff.find_children("*", "Skeleton3D", true, false)
	if sks.is_empty(): return
	jskel = sks[0]
	jarmor.clear(); jrest.clear(); armor_meshes.clear(); armor_all = false
	var P := Color("ff5fae"); var DK := Color("1a1226"); var G := Color("ffd23a"); var W := Color("f4f0ff"); var ST := Color("9aa6c4"); var HE := Color("ff3b5c"); var RB := Color("ff7a1f"); var CY := Color("3bd6ff")
	# grp 0: chest plate + heart core + rainbow stripes + collar + belly + backpack + thrusters
	_amesh_box(Vector3(0.66, 0.44, 0.2), "chest", Vector3(0, 1.34, 0.14), P, "lit", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.7, 0.07, 0.23), "chest", Vector3(0, 1.55, 0.14), G, "lit", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.7, 0.07, 0.23), "chest", Vector3(0, 1.13, 0.14), G, "lit", Vector3.ZERO, 0)
	_amesh_sph(0.15, "chest", Vector3(0, 1.35, 0.28), HE, "sky", 0, 14)
	_amesh_sph(0.07, "chest", Vector3(0, 1.35, 0.37), G, "sky", 0, 10)
	_amesh_box(Vector3(0.5, 0.045, 0.03), "chest", Vector3(0, 1.21, 0.25), Color("ff4b4b"), "sky", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.46, 0.045, 0.03), "spine", Vector3(0, 1.06, 0.2), Color("58e36a"), "sky", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.46, 0.045, 0.03), "spine", Vector3(0, 1.0, 0.19), Color("4b9bff"), "sky", Vector3.ZERO, 0)
	_amesh_tor(0.2, 0.3, "chest", Vector3(0, 1.53, 0.02), G, "lit", Vector3(90, 0, 0), 0)
	_amesh_box(Vector3(0.46, 0.2, 0.18), "spine", Vector3(0, 1.04, 0.1), DK, "lit", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.5, 0.08, 0.21), "spine", Vector3(0, 0.97, 0.1), G, "lit", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.52, 0.46, 0.26), "chest", Vector3(0, 1.34, -0.27), DK, "lit", Vector3.ZERO, 0)
	_amesh_box(Vector3(0.56, 0.08, 0.28), "chest", Vector3(0, 1.55, -0.27), P, "lit", Vector3.ZERO, 0)
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.1, 0.13, 0.36, "chest", Vector3(0.2 * sg, 1.2, -0.43), ST, "lit", Vector3.ZERO, 0, 12)
		_amesh_sph(0.1, "chest", Vector3(0.2 * sg, 1.0, -0.43), RB, "sky", 0, 10)
	# grp 1: big heart shoulder discs
	for sg in [1.0, -1.0]:
		var ub := "upperarm.L" if sg > 0 else "upperarm.R"
		_amesh_cyl(0.36, 0.36, 0.18, ub, Vector3(0.3 + 0.05 * sg, 1.52, 0), P, "lit", Vector3(0, 0, 90), 1, 22)
		_amesh_tor(0.3, 0.37, ub, Vector3(0.3 + 0.1 * sg, 1.52, 0), W, "lit", Vector3(0, 0, 90), 1)
		_amesh_sph(0.1, ub, Vector3(0.3 + 0.13 * sg, 1.52, 0), G, "sky", 1, 12)
		_amesh_sph(0.06, ub, Vector3(0.3 + 0.19 * sg, 1.52, 0), HE, "sky", 1, 8)
	# grp 2: gauntlets + giant round fists
	for sg in [1.0, -1.0]:
		var fb := "forearm.L" if sg > 0 else "forearm.R"
		var hb := "hand.L" if sg > 0 else "hand.R"
		_amesh_box(Vector3(0.3, 0.26, 0.3), fb, Vector3(0.5 * sg, 1.2, 0.0), ST, "lit", Vector3(0, 0, 18 * sg), 2)
		_amesh_box(Vector3(0.32, 0.07, 0.32), fb, Vector3(0.52 * sg, 1.24, 0.0), P, "lit", Vector3(0, 0, 18 * sg), 2)
		_amesh_sph(0.27, hb, Vector3(0.68 * sg, 0.95, 0.05), W, "lit", 2, 16)
		_amesh_tor(0.19, 0.27, hb, Vector3(0.66 * sg, 0.99, 0.04), G, "lit", Vector3(90, 0, 0), 2)
		_amesh_box(Vector3(0.26, 0.16, 0.1), hb, Vector3(0.68 * sg, 0.99, 0.27), P, "lit", Vector3.ZERO, 2)
	# grp 3: hips, leg armour, rocket boots
	_amesh_box(Vector3(0.52, 0.24, 0.36), "hips", Vector3(0, 0.93, 0.02), P, "lit", Vector3.ZERO, 3)
	_amesh_box(Vector3(0.56, 0.09, 0.39), "hips", Vector3(0, 1.02, 0.02), G, "lit", Vector3.ZERO, 3)
	_amesh_tor(0.3, 0.42, "hips", Vector3(0, 0.84, 0.02), W, "lit", Vector3.ZERO, 3)
	for sg in [1.0, -1.0]:
		var tb := "thigh.L" if sg > 0 else "thigh.R"
		var sb := "shin.L" if sg > 0 else "shin.R"
		var ftb := "foot.L" if sg > 0 else "foot.R"
		_amesh_box(Vector3(0.28, 0.34, 0.3), tb, Vector3(0.13 * sg, 0.78, 0.01), P, "lit", Vector3.ZERO, 3)
		_amesh_sph(0.11, sb, Vector3(0.125 * sg, 0.55, 0.08), G, "sky", 3, 12)
		_amesh_box(Vector3(0.29, 0.32, 0.32), sb, Vector3(0.125 * sg, 0.36, 0.02), W, "lit", Vector3.ZERO, 3)
		_amesh_box(Vector3(0.31, 0.09, 0.34), sb, Vector3(0.125 * sg, 0.23, 0.02), P, "lit", Vector3.ZERO, 3)
		_amesh_box(Vector3(0.34, 0.2, 0.5), ftb, Vector3(0.125 * sg, 0.1, 0.07), P, "lit", Vector3.ZERO, 3)
		_amesh_box(Vector3(0.36, 0.08, 0.52), ftb, Vector3(0.125 * sg, 0.03, 0.07), G, "lit", Vector3.ZERO, 3)
		_amesh_sph(0.09, ftb, Vector3(0.125 * sg, 0.0, 0.2), CY, "sky", 3, 8)
	# grp 4: robot brow bar + crown brim + antennae on the hat
	_amesh_box(Vector3(0.46, 0.1, 0.12), "head", Vector3(0, 1.87, 0.2), P, "lit", Vector3.ZERO, 4)
	_amesh_box(Vector3(0.42, 0.05, 0.14), "head", Vector3(0, 1.8, 0.21), G, "lit", Vector3.ZERO, 4)
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.025, 0.035, 0.34, "hat", Vector3(0.24 * sg, 2.16, -0.06), G, "lit", Vector3(0, 0, -26 * sg), 4, 8)
		_amesh_sph(0.075, "hat", Vector3(0.31 * sg, 2.32, -0.06), P if sg > 0 else CY, "sky", 4, 10)
	_amesh_tor(0.2, 0.27, "hat", Vector3(0, 2.05, -0.1), G, "lit", Vector3(0, 0, 0), 4)
	_robot_set(false)

func _find_named(root: Node, nm: String) -> Node3D:
	if root == null: return null
	if root.name == nm: return root as Node3D
	var f := root.find_child(nm, true, false)
	if f: return f as Node3D
	for c in root.get_children():
		var r := _find_named(c, nm)
		if r: return r
	return null

func _load_suit() -> void:
	if ResourceLoader.exists("res://art/robot_suit.glb"):
		var ps: PackedScene = ResourceLoader.load("res://art/robot_suit.glb")
		suit = ps.instantiate() as Node3D
	if suit == null:
		suit = _placeholder_suit()
	vp.add_child(suit)
	suit.position = RIDGE_POS
	for nm in PART_NAMES:
		var nd := _find_named(suit, nm)
		if nd:
			suit_parts[nm] = nd
			suit_rest[nm] = nd.transform
	if suit_parts.is_empty():
		# unknown naming: treat the whole GLB as one part so it still shows
		suit_parts["root"] = suit
		suit_rest["root"] = suit.transform

func _placeholder_suit() -> Node3D:
	var root := Node3D.new(); root.name = "Suit"
	var mk := func(parent: Node, nm: String, size: Vector3, off: Vector3, col: Color) -> Node3D:
		var n := Node3D.new(); n.name = nm; parent.add_child(n)
		var bm := BoxMesh.new(); bm.size = size
		var mi := MeshInstance3D.new(); mi.mesh = bm; mi.material_override = _get_mat(col, "lit"); mi.position = off
		n.add_child(mi)
		return n
	var pel: Node3D = mk.call(root, "pelvis", Vector3(0.7, 0.3, 0.45), Vector3(0, 0.0, 0), C_BLUE); pel.position = Vector3(0, 1.15, 0)
	var tor: Node3D = mk.call(pel, "torso", Vector3(1.05, 0.75, 0.7), Vector3(0, 0.5, 0), C_RED); tor.position = Vector3(0, 0.12, 0)
	mk.call(tor, "chest_core", Vector3(0.34, 0.34, 0.12), Vector3(0, 0.55, 0.38), C_YEL)
	mk.call(tor, "beads", Vector3(0.8, 0.12, 0.8), Vector3(0, 0.82, 0.05), Color("f0ece0"))
	var bp: Node3D = mk.call(tor, "backpack", Vector3(0.8, 0.6, 0.3), Vector3(0, 0.5, -0.45), C_BLUE)
	mk.call(bp, "thruster_L", Vector3(0.22, 0.4, 0.22), Vector3(-0.25, -0.1, -0.1), C_ORG)
	mk.call(bp, "thruster_R", Vector3(0.22, 0.4, 0.22), Vector3(0.25, -0.1, -0.1), C_ORG)
	var nk := Node3D.new(); nk.name = "neck"; tor.add_child(nk); nk.position = Vector3(0, 0.92, 0)
	var hd: Node3D = mk.call(nk, "head", Vector3(0.66, 0.58, 0.62), Vector3(0, 0.32, 0), C_BLUE)
	mk.call(hd, "visor", Vector3(0.5, 0.18, 0.08), Vector3(0, 0.32, 0.32), C_CYAN)
	mk.call(hd, "crest_V", Vector3(0.14, 0.34, 0.1), Vector3(0, 0.72, 0.3), Color("ffcc33"))
	mk.call(hd, "ear_L", Vector3(0.12, 0.24, 0.24), Vector3(0.38, 0.32, 0), C_YEL)
	mk.call(hd, "ear_R", Vector3(0.12, 0.24, 0.24), Vector3(-0.38, 0.32, 0), C_YEL)
	for side in [1, -1]:
		var sfx := "L" if side > 0 else "R"
		var sh: Node3D = mk.call(tor, "shoulder_" + sfx, Vector3(0.46, 0.46, 0.5), Vector3(0, 0, 0), C_RED); sh.position = Vector3(0.74 * side, 0.66, 0)
		var ua: Node3D = mk.call(sh, "upperarm_" + sfx, Vector3(0.26, 0.5, 0.28), Vector3(0, -0.3, 0), C_WHITE); ua.position = Vector3(0, -0.1, 0)
		var fa2: Node3D = mk.call(ua, "forearm_" + sfx, Vector3(0.3, 0.46, 0.32), Vector3(0, -0.3, 0), C_RED); fa2.position = Vector3(0, -0.52, 0)
		var fi: Node3D = mk.call(fa2, "fist_" + sfx, Vector3(0.52, 0.5, 0.52), Vector3(0, -0.3, 0), C_WHITE); fi.position = Vector3(0, -0.5, 0)
		var thg: Node3D = mk.call(pel, "thigh_" + sfx, Vector3(0.32, 0.52, 0.36), Vector3(0, -0.28, 0), C_BLUE); thg.position = Vector3(0.24 * side, -0.12, 0)
		var sn: Node3D = mk.call(thg, "shin_" + sfx, Vector3(0.34, 0.5, 0.38), Vector3(0, -0.27, 0), C_RED); sn.position = Vector3(0, -0.54, 0)
		var ft: Node3D = mk.call(sn, "foot_" + sfx, Vector3(0.44, 0.24, 0.68), Vector3(0, -0.1, 0.1), C_WHITE); ft.position = Vector3(0, -0.52, 0)
	return root

func _suit_assembly(st: int) -> void:
	if suit == null: return
	if suit_parts.has("root"):
		suit.visible = true; return
	for nm in suit_parts:
		var want: bool = int(STAGE_OF.get(nm, 0)) <= st
		var nd: Node3D = suit_parts[nm]
		if nd.visible != want: nd.visible = want

func _suit_pose(d: Dictionary) -> void:
	for nm in suit_parts:
		var nd: Node3D = suit_parts[nm]
		var rest: Transform3D = suit_rest[nm]
		if d.has(nm):
			var e: Vector3 = d[nm]
			nd.transform = Transform3D(rest.basis * Basis.from_euler(e * (PI / 180.0)), rest.origin)
		else:
			nd.transform = rest

func _suit_all() -> void:
	if suit_parts.has("root"): return
	for nm in suit_parts: (suit_parts[nm] as Node3D).visible = true

func _void(on: bool) -> void:
	if on:
		if world.visible: world.visible = false
		spot.visible = true
		if stage_spot: stage_spot.visible = false
		if env.background_mode != Environment.BG_COLOR:
			env.background_mode = Environment.BG_COLOR
			env.background_color = Color(0.0, 0.0, 0.0)
			env.ambient_light_energy = 0.2
			env.ambient_light_color = Color(1.0, 0.9, 0.8)
			env.fog_enabled = false
			sun.light_energy = 0.5
			fill.light_energy = 0.35
	else:
		if not world.visible: world.visible = true
		spot.visible = false
		if stage_spot: stage_spot.visible = true
		if env.background_mode != Environment.BG_SKY:
			env.background_mode = Environment.BG_SKY
			env.ambient_light_color = Color(0.5, 0.38, 0.62)
			env.ambient_light_energy = 0.6
			env.fog_enabled = true
			sun.light_energy = 1.35
			fill.light_energy = 0.9

func _build_burst() -> void:
	burst = Node3D.new(); burst.name = "Burst"; burst.visible = false
	vp.add_child(burst)
	var disc := CylinderMesh.new(); disc.top_radius = 2.45; disc.bottom_radius = 2.45; disc.height = 0.04; disc.radial_segments = 40
	_mi(burst, disc, Vector3(0, 0, -0.3), Color("ffe14d"), "sky", Vector3(90, 0, 0))
	var disc2 := CylinderMesh.new(); disc2.top_radius = 1.72; disc2.bottom_radius = 1.72; disc2.height = 0.05; disc2.radial_segments = 32
	_mi(burst, disc2, Vector3(0, 0, -0.22), Color("fff3a8"), "sky", Vector3(90, 0, 0))
	for i in 16:
		var holder := Node3D.new(); holder.rotation.z = TAU * float(i) / 16.0 + 0.1; burst.add_child(holder)
		var bm := BoxMesh.new(); bm.size = Vector3(0.42, 7.5, 0.03)
		var mi := MeshInstance3D.new(); mi.mesh = bm; mi.position = Vector3(0, 5.2, -0.5)
		mi.material_override = _get_mat(Color("ffb01f") if i % 2 == 0 else Color("ff8a1f"), "sky")
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		holder.add_child(mi)

func _build_cage() -> void:
	cage_node = Node3D.new(); cage_node.name = "SoundCage"; cage_node.visible = false
	world.add_child(cage_node)
	for i in 12:
		var a := TAU * float(i) / 12.0
		_box(cage_node, Vector3(0.14, 5.6, 0.14), Vector3(sin(a) * 3.3, TOP_Y + 2.8, cos(a) * 3.3), Color("ff66e0"), Vector3.ZERO, "neon")
	for yy in [TOP_Y + 0.5, TOP_Y + 3.0, TOP_Y + 5.5]:
		_tor(cage_node, 3.22, 3.4, Vector3(0, yy, 0), Color("ff9df0") if yy != TOP_Y + 3.0 else Color("ff4fd8"), Vector3.ZERO, "neon", 36)

func _build_amps() -> void:
	for i in AMP_POS.size():
		var root := Node3D.new(); root.name = "Amp%d" % i
		root.position = AMP_POS[i]; root.visible = false
		world.add_child(root)
		_box(root, Vector3(1.5, 1.8, 1.2), Vector3(0, 0.9, 0), Color("1a1628"))
		_cyl(root, 0.66, 0.28, 0.34, Vector3(0, 1.0, 0.66), Color("2f2f4c"), Vector3(90, 0, 0), "lit", 16)
		_sph(root, 0.22, Vector3(0, 1.0, 0.86), C_CYAN if i == 1 else C_PINK, "sky", 10)
		_tor(root, 0.7, 0.82, Vector3(0, 1.0, 0.72), Color("ff66e0"), Vector3(90, 0, 0), "neon", 28)
		_box(root, Vector3(1.62, 0.16, 1.3), Vector3(0, 1.86, 0), C_PINK, Vector3.ZERO, "neon")
		root.rotation_degrees.y = rad_to_deg(atan2(-AMP_POS[i].x, FIGHT_R - AMP_POS[i].z))
		amp_nodes.append(root)
		amps.append({"node": root, "hp": 5, "alive": false})

# ---------------------------------------------------------------- audio
func _load_audio_data() -> void:
	adata = {}
	duets = []
	jeff_vox = {}
	jeff_vox_any = []
	barks = {}
	intro_caps = []
	if FileAccess.file_exists("res://data/data_pillar_audio.json"):
		var f := FileAccess.open("res://data/data_pillar_audio.json", FileAccess.READ)
		var j = JSON.parse_string(f.get_as_text())
		if typeof(j) == TYPE_DICTIONARY: adata = j
	var it: Dictionary = adata.get("intro", {})
	int_ilen = float(it.get("len", 50.0))
	if int_ilen < 10.0: int_ilen = 50.0
	for c in it.get("captions", []):
		if typeof(c) == TYPE_DICTIONARY: intro_caps.append(c)
	if intro_caps.is_empty(): intro_caps = FALL_CAPS.duplicate(true)
	var has_narr := false
	var has_line := false
	for c in intro_caps:
		var ct0 := float(c.get("t", 9.0))
		if ct0 < 0.8: has_narr = true
		if ct0 >= 1.0 and ct0 < 3.6: has_line = true
	if not has_line: intro_caps.push_front({"t": 2.0, "d": 1.85, "text": "Gayness is the best trait of all!", "who": "jeff"})
	if not has_narr: intro_caps.push_front({"t": 0.25, "d": 1.6, "text": "The pillar stands silent at dusk...", "who": "narr"})
	# index the Jeff one-liners (taunts + shit_call)
	for v in adata.get("jeff_vox", []):
		if typeof(v) == TYPE_DICTIONARY:
			jeff_vox[str(v.get("id", ""))] = v
			jeff_vox_any.append(v)
	for v in adata.get("duets", []):
		if typeof(v) == TYPE_DICTIONARY: duets.append(v)
	for b in adata.get("barks", []):
		if typeof(b) == TYPE_DICTIONARY: barks[str(b.get("id", ""))] = b

func _setup_audio() -> void:
	intro_p = AudioStreamPlayer.new(); intro_p.bus = "AnthemVox"; intro_p.volume_db = -2.5; add_child(intro_p)
	loop_p = AudioStreamPlayer.new(); loop_p.bus = "AnthemMusic"; loop_p.volume_db = -9.0; add_child(loop_p)
	loop_p.finished.connect(_loop_again)
	vox_p = AudioStreamPlayer.new(); vox_p.bus = "AnthemVox"; vox_p.volume_db = -1.5; add_child(vox_p)
	vox_p2 = AudioStreamPlayer.new(); vox_p2.bus = "AnthemVox"; vox_p2.volume_db = -1.0; add_child(vox_p2)
	var it: Dictionary = adata.get("intro", {})
	var f: String = str(it.get("file", "res://audio/pillar/pillar_intro.ogg"))
	if ResourceLoader.exists(f): intro_p.stream = load(f)
	var fl: String = str(adata.get("fight_loop", {}).get("file", "res://audio/pillar/pillar_fight_loop.ogg"))
	if ResourceLoader.exists(fl): loop_p.stream = load(fl)
	if intro_p.stream:
		intro_p.play()

func _loop_again() -> void:
	if loop_on and not _frozen:
		loop_p.play()

func _loop_start() -> void:
	if loop_p.stream == null: return
	loop_on = true
	loop_p.volume_db = -9.0
	if not loop_p.playing: loop_p.play()

func _loop_stop() -> void:
	loop_on = false
	if loop_p: loop_p.stop()

func _say_jeff(id: String, alt := 0) -> void:
	var v: Dictionary = {}
	if jeff_vox.has(id):
		v = jeff_vox[id]
	elif jeff_vox_any.size() > 0:
		v = jeff_vox_any[abs(alt) % jeff_vox_any.size()]
	_play_vox(str(v.get("file", "")), v, vox_p)

func _say_shit() -> void:
	if jeff_vox.has("shit_call"):
		_play_vox(str(jeff_vox["shit_call"].get("file", "")), jeff_vox["shit_call"], vox_p)

func _say_suit(id: String) -> void:
	if not barks.has(id): return
	var v: Dictionary = barks[id]
	_play_vox(str(v.get("file", "")), v, vox_p2)

func _play_vox(file: String, v: Dictionary, p: AudioStreamPlayer) -> bool:
	if file == "" or not ResourceLoader.exists(file):
		return false
	p.stream = load(file)
	p.play()
	var d: float = float(v.get("dur", 0.0))
	if p == vox_p:
		vox_dur = maxf(0.6, d)
	else:
		vox2_t = maxf(0.6, d)
	return true

func _sfx(n: String, vol := 1.0) -> void:
	if m and m.snd: m.snd.sfx(n, vol)

# ---------------------------------------------------------------- input
func _input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo: return
	var k: int = (event as InputEventKey).keycode
	if state == "intro":
		if k == KEY_SPACE or k == KEY_ENTER or k == KEY_KP_ENTER:
			if intro_t > 0.8: _skip_intro()
		return
	if k == KEY_E:
		_do_sing()
	elif state == "fight" and (k == KEY_SPACE or k == KEY_SHIFT):
		_want_dash = true

func _zone_at(pos: Vector2) -> String:
	if state == "intro": return ""
	var cx: float = m._right() * 0.5
	if duet_active and duet_stage == "call" and Rect2(cx - 60, 260, 120, 40).has_point(pos): return "sing"
	if state == "climb":
		if Rect2(14, 296, 58, 54).has_point(pos): return "left"
		if Rect2(80, 296, 58, 54).has_point(pos): return "right"
		if Rect2(624, 288, 70, 62).has_point(pos): return "climb"
		if Rect2(702, 296, 60, 54).has_point(pos): return "fire"
	else:
		if Rect2(14, 296, 58, 54).has_point(pos): return "left"
		if Rect2(80, 296, 58, 54).has_point(pos): return "right"
		if Rect2(636, 298, 60, 52).has_point(pos): return "guard"
		if Rect2(636, 248, 60, 42).has_point(pos): return "dash"
		if Rect2(702, 298, 58, 52).has_point(pos): return "fire"
	return ""

func _apply_zone(z: String, on: bool) -> void:
	match z:
		"left": hold_left = on
		"right": hold_right = on
		"climb": hold_climb = on
		"fire": hold_fire = on
		"guard": hold_guard = on
		"dash":
			if on: _want_dash = true
		"sing":
			if on: _do_sing()
	hold_other = hold_left or hold_right or hold_climb or hold_guard

func _clear_holds() -> void:
	hold_left = false; hold_right = false; hold_climb = false; hold_fire = false; hold_guard = false; hold_other = false
	_touch_zone.clear()

func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	if state == "intro": return false
	if e is InputEventScreenTouch:
		if e.pressed:
			var z := _zone_at(pos)
			if z == "": return false
			_touch_zone[e.index] = z
			_apply_zone(z, true)
			return true
		elif _touch_zone.has(e.index):
			var z2: String = _touch_zone[e.index]
			_touch_zone.erase(e.index)
			_apply_zone(z2, false)
			return true
		return false
	elif e is InputEventScreenDrag and _touch_zone.has(e.index):
		var z3 := _zone_at(pos)
		var old: String = _touch_zone[e.index]
		if z3 != "" and z3 != old:
			_apply_zone(old, false)
			_touch_zone[e.index] = z3
			_apply_zone(z3, true)
		return true
	return false

func look_by(rel: Vector2) -> void:
	if state != "climb" and state != "fight": return
	var sens := 0.0034
	aim_yaw = clampf(aim_yaw + rel.x * sens, -1.15, 1.15)
	aim_pitch = clampf(aim_pitch - rel.y * sens, -0.85, 0.95)

func tap(pos: Vector2) -> bool:
	if state == "intro":
		if intro_t > 1.0:
			_skip_intro()
			return true
		return false
	if duet_active and duet_stage == "call":
		_do_sing()
		return true
	if state == "climb" or state == "fight":
		if fire_cd <= 0.0:
			_fire()
		return true
	return false

# ---------------------------------------------------------------- frame tick
func tick(dt: float) -> void:
	if finished: return
	dt = minf(dt, 0.05)
	t += dt
	_update_fx(dt)
	hint_t = maxf(0.0, hint_t - dt)
	if state == "intro":
		_intro_tick(dt)
	else:
		m.score = score
		if state == "climb":
			_climb_tick(dt)
		elif state == "fight":
			_fight_tick(dt)
	_update_cam_cache()

func _update_fx(dt: float) -> void:
	fire_cd = maxf(0.0, fire_cd - dt)
	muzzle_t = maxf(0.0, muzzle_t - dt)
	hit_mark = maxf(0.0, hit_mark - dt)
	hurt_flash = maxf(0.0, hurt_flash - dt * 2.4)
	splat_t = maxf(0.0, splat_t - dt)
	dash_fx = maxf(0.0, dash_fx - dt)
	jflash = maxf(0.0, jflash - dt * 3.2)
	banner_t = maxf(0.0, banner_t - dt)
	var nt: Array = []
	for tr in tracers:
		tr.t -= dt
		if tr.t > 0.0: nt.append(tr)
	tracers = nt
	var ns: Array = []
	for s in sparks:
		s.t -= dt
		s.p += s.v * dt
		s.v.y += 320.0 * dt
		if s.t > 0.0: ns.append(s)
	sparks = ns
	var np: Array = []
	for p in popups:
		p.t -= dt
		if p.t > 0.0: np.append(p)
	popups = np

func _banner(txt: String, col: Color, dur := 1.6) -> void:
	banner_txt = txt; banner_col = col; banner_t = dur

func _popup(world_pos: Vector3, txt: String, col: Color) -> void:
	popups.append({"w": world_pos, "text": txt, "t": 0.7, "col": col, "off": Vector3(randf_range(-0.6, 0.6), 0.0, 0.0)})

# ---------------------------------------------------------------- Jeff helpers
func _jchest() -> float:
	return 1.26 * jsc + 0.22

func _set_jscale(v: float) -> void:
	jsc = v
	if jeff: jeff.scale = Vector3.ONE * v

func _robot_set(on: bool) -> void:
	armor_all = on
	for e in armor_meshes:
		(e[0] as Node3D).visible = on

func _armor_stage(st: int) -> void:
	armor_all = st >= 4
	for e in armor_meshes:
		(e[0] as Node3D).visible = int(e[1]) <= st

func _jhas(nm: String) -> bool:
	return jap != null and jap.has_animation(nm)

func _jplay(nm: String, blend := 0.18, speed := 1.0, force := false) -> void:
	if jap == null: return
	if not jap.has_animation(nm):
		nm = str(JFALL.get(nm, "idle"))
		if not jap.has_animation(nm): return
	if force or nm != jeff_cur:
		jap.play(nm, blend)
		jeff_cur = nm
		if force: jap.seek(0.0, true)
	jap.speed_scale = speed

var jeff_cur := ""

func _j_stagger(secs: float) -> void:
	jstagger_t = maxf(jstagger_t, secs)
	jstagger_hits = 0
	climb_atk = ""
	climb_wind = 0.0
	fight_atk = ""
	fight_wind = 0.0
	_clear_laser()
	bass_on = false
	beam_on = false
	if beam_mesh: beam_mesh.visible = false
	pending.clear()
	_jplay("pillar_stagger", 0.1, 1.0, true)

func _clear_laser() -> void:
	laser_state = ""
	laser_t = 0.0

func _clear_bolts() -> void:
	for b in bolts:
		if is_instance_valid(b.n): b.n.queue_free()
	bolts.clear()
	pending.clear()

# ---------------------------------------------------------------- INTRO cutscene
func _intro_tick(dt: float) -> void:
	intro_t += dt
	intro_song_t = intro_t if intro_p.playing else intro_song_t + dt
	_intro_scene(intro_t)
	if intro_t >= int_ilen:
		_start_climb(true)

func _skip_intro() -> void:
	if state != "intro": return
	_start_climb(true)
	_banner("CLIMB!", C_YEL, 1.4)
	_sfx("suitup")

func _start_climb(from_intro: bool) -> void:
	state = "climb"; phase = "climb"
	_void(false)
	if burst: burst.visible = false
	if suit: suit.visible = false
	_fog_v = 0.0; _spiral_v = 0.0; _flash_v = 0.0; _spot_v = 0.0; _speed_v = 0.0; _bars_v = 0.0; _petal_v = 0.0; _fade_v = 0.0; _burst_v = 0.0
	intro_t = int_ilen
	if intro_p.playing: intro_p.stop()
	climb_h = CLIMB_Y0; th = 0.0; j_az = 0.0; aim_yaw = 0.0; aim_pitch = 0.0
	_set_jscale(JSCALE)
	_robot_set(true)
	if stage_grp: stage_grp.position.y = 0.0
	if jeff: jeff.position = Vector3(0, TOP_Y, JR); jeff.rotation = Vector3.ZERO
	climb_vel = 0.0; circle_vel = 0.0
	jeff_hp = JEFF_MAX
	oil = 100.0; jstagger_t = 0.0; jstagger_hits = 0; duet_i = 0; duet_h = DUET_H.duplicate()
	duet_active = false; duet_stage = ""
	climb_atk_cd = 3.0; climb_atk = ""; climb_atk_i = 0; climb_descend = false
	beam_on = false
	if beam_mesh: beam_mesh.visible = false
	_clear_bolts()
	_jplay("pillar_beckon", 0.2, 1.0, true)
	if seat_lift:
		seat_lift.visible = true
		seat_lift.position = Vector3(0, climb_h - SEAT_EYE, ORBIT_R)
		seat_lift.rotation = Vector3.ZERO
	_loop_start()
	hint_t = 7.0
	_hud_started = true
	_banner("STAGE LIFT RISING!", C_CYAN, 1.8)
	_sfx("clank")
	_clear_holds()
	_intro_cam_done = false

var _hud_started := false
var _intro_cam_done := false

func _set_cam(pos: Vector3, target: Vector3, fov := FOV) -> void:
	if cam == null: return
	cam.fov = fov
	if pos.distance_to(target) < 0.01: target = pos + Vector3(0, 0, -1)
	cam.look_at_from_position(pos, target, Vector3.UP)
	_cpos = pos
	_cfw = (target - pos).normalized()

func _update_cam_cache() -> void:
	if cam == null: return
	_cpos = cam.global_position
	_cfw = -cam.global_basis.z.normalized()

func _intro_scene(tm: float) -> void:
	# resets per frame; the shots below set their own overlay strengths
	_fog_v = 0.0; _spiral_v = 0.0; _flash_v = 0.0; _spot_v = 0.0; _speed_v = 0.0; _bars_v = 0.0; _petal_v = 0.0; _fade_v = 0.0
	var fov := 56.0
	var sunpos := Vector3(-72, 16, -320)
	if suit == null: return
	if stage_grp: stage_grp.position.y = 0.0
	if tm >= T_S5: banner_t = 0.0     # the intro "PILLAR PUNCH!" slam banner belongs to shot D only
	if tm < T_B:
		# ---- SHOT A: dusk. The centre stage RISES out of the pillar carrying Jeff, who lies flat "dead" on the deck.
		# Then he slowly gets back up, lifts his head, points and sings "Gayness is the best trait of all!"
		_void(false)
		if suit: suit.visible = false
		var rs_u := clampf((tm - 0.12) / 1.15, 0.0, 1.0)
		var rs_e := 1.0 - pow(1.0 - rs_u, 3.0)
		var up_u := clampf((tm - 1.7) / 1.5, 0.0, 1.0)
		var up_e := up_u * up_u * (3.0 - 2.0 * up_u)
		if stage_grp: stage_grp.position.y = -10.8 * (1.0 - rs_e)
		var deck_y := TOP_Y - 10.8 * (1.0 - rs_e)
		var nu := clampf(tm / T_B, 0.0, 1.0)
		_set_cam(Vector3(0.5 * sin(tm * 0.45), TOP_Y + 3.55 - 0.25 * nu, 15.6 - 0.9 * nu), Vector3(0.0, TOP_Y + 0.15 + 0.55 * nu, 5.0), 52.0)
		if jeff:
			jeff.scale = Vector3.ONE * JSCALE_SMALL
			jeff.rotation = Vector3(deg_to_rad(-90.0) * (1.0 - up_e), -0.08 * (1.0 - up_e), 0)
			jeff.position = Vector3(0.0, deck_y + lerpf(0.44, 0.0, up_e), lerpf(6.75, JR, up_e))
		var on := 0.0
		if tm >= 0.85:
			var blink := 1.0
			if tm < 1.4:
				blink = 0.15 + 0.85 * absf(sin((tm - 0.85) * 26.0))
			on = clampf((tm - 0.85) / 0.45, 0.0, 1.0) * blink
		env.ambient_light_energy = lerpf(0.13, 0.6, on)
		sun.light_energy = lerpf(0.3, 1.35, on)
		fill.light_energy = lerpf(0.18, 0.9, on)
		if stage_spot: stage_spot.light_energy = 5.8 * on * (0.86 + 0.14 * sin(tm * 11.0))
		_aim_stage_spot(Vector3(0, 0, 1))
		if tm < 1.7:
			if jeff_cur != "idle": _jplay("idle", 0.2, 0.0, true)
			if jap: jap.speed_scale = 0.0
		elif tm < 3.2:
			_jplay("pillar_beckon", 0.3, 0.45)
		else:
			if jeff_cur != "pillar_point": _jplay("pillar_point", 0.3, 0.95, true)
			_jface(Vector3(0.5 * sin(tm * 0.45), 6.0, 15.0), 1.0, true)
		_fog_v = clampf((tm - 3.45) / 0.55, 0.0, 1.0) * 0.95
		_fade_v = clampf(1.0 - tm / 0.45, 0.0, 1.0)
		if _last_step != 0:
			_last_step = 0
	elif tm < T_S2:
		# ---- SHOT B1: the suit face rises out of the green fog; B2: blue spiral descent
		_void(true)
		suit.visible = true
		_suit_all()
		var b2 := T_B + 2.35
		if tm < b2:
			var u2 := clampf((tm - T_B) / 2.35, 0.0, 1.0)
			_fog_v = 1.0 - 0.78 * smoothstep(0.15, 0.95, u2)
			suit.position = Vector3(0, 0.0, 0)
			suit.rotation = Vector3(0, PI + rad_to_deg(0.22 - 0.42 * u2), 0)
			_suit_pose({"head": Vector3(-2 + 3 * sin(u2 * 3.0), 8 * sin(u2 * 2.0), 0), "torso": Vector3(2, 0, 0), "shoulder_L": Vector3(0, 0, 12), "shoulder_R": Vector3(0, 0, -12)})
			spot.position = Vector3(1.2, 4.6, 5.2); spot.look_at(Vector3(0, 1.9, 0), Vector3.UP)
			_set_cam(Vector3(0.0 + 0.28 * u2, 2.3 + 0.05 * u2, 2.6 - 0.45 * u2), Vector3(0.0, 2.22, 0.0), 44.0)
		else:
			var u3 := clampf((tm - b2) / (T_S2 - b2), 0.0, 1.0)
			_spiral_v = 1.0
			_suit_pose({"shoulder_L": Vector3(0, 0, 112), "shoulder_R": Vector3(0, 0, -112), "forearm_L": Vector3(30, 0, 0), "forearm_R": Vector3(30, 0, 0), "thigh_L": Vector3(24, 0, 16), "thigh_R": Vector3(-22, 0, -10), "shin_L": Vector3(-38, 0, 0), "shin_R": Vector3(-20, 0, 0)})
			suit.position = Vector3(0.0, -0.9 + 2.6 * u3, 0.0)
			suit.rotation = Vector3(rad_to_deg(u3 * 2.4), rad_to_deg(u3 * 5.0), rad_to_deg(u3 * 1.2))
			suit.scale = Vector3.ONE * 0.52
			spot.position = Vector3(0, 5.0, 6.0); spot.look_at(Vector3(0, 1.0, 0), Vector3.UP)
			_set_cam(Vector3(0, 0.7, 7.6), Vector3(0, 0.75, 0), 50.0)
		if tm < T_B + 2.35: suit.scale = Vector3.ONE
		_fade_v = 0.0
		if _last_step != 1 and tm >= T_B: _last_step = 1
	elif tm < T_S3:
		# ---- SHOT C1: black spotlight, the suit assembles part by part, turning slowly
		_void(true)
		suit.visible = true
		suit.scale = Vector3.ONE
		var u4 := clampf((tm - T_S2) / (T_S3 - T_S2), 0.0, 1.0)
		var st := int(floor(u4 * 7.0))
		if st > 6: st = 6
		if st != _last_step:
			_last_step = st
			_sfx("clank" if st < 6 else "suitup", 0.9)
			_flash_v = 0.5
		_suit_assembly(st)
		_suit_pose({"shoulder_L": Vector3(0, 0, 22), "shoulder_R": Vector3(0, 0, -22), "head": Vector3(0, 18 * sin(tm * 1.4), 0)})
		suit.position = Vector3(0, 0.22 + 0.04 * sin(tm * 2.0), 0)
		suit.rotation = Vector3(0, PI + rad_to_deg(0.4 + (tm - T_S2) * 0.85), 0)
		spot.position = Vector3(2.4, 5.4, 4.6); spot.look_at(Vector3(0, 1.5, 0), Vector3.UP)
		spot.light_energy = 8.0
		_spot_v = 1.0
		fov = 46.0
		var oa := -0.45 + 0.35 * u4
		_set_cam(Vector3(sin(oa) * 4.4, 1.62, cos(oa) * 4.4), Vector3(0, 1.42, 0), fov)
	elif tm < T_S4:
		# ---- SHOT C2: full suit spins like a top -> white flash -> sun-disc hero pose
		_void(true)
		suit.visible = true
		suit.scale = Vector3.ONE
		_suit_all()
		var tf := tm - T_S3
		if tf < 1.9:
			var u5 := tf / 1.9
			_suit_pose({"shoulder_L": Vector3(0, 0, 30), "shoulder_R": Vector3(0, 0, -30), "head": Vector3(0, 0, 0)})
			suit.position = Vector3(0, 0.16 + 0.25 * u5, 0)
			suit.rotation = Vector3(0, PI + rad_to_deg((tm - T_S2) * 3.6), 0)
			spot.position = Vector3(1.6, 5.2, 5.2); spot.look_at(Vector3(0, 1.4, 0), Vector3.UP)
			_spot_v = 1.0
			_flash_v = 0.0
			_set_cam(Vector3(sin(0.2) * 5.2, 1.55, cos(0.2) * 5.2), Vector3(0, 1.45, 0), 46.0)
			if _last_step != 7 and tf < 0.12:
				_last_step = 7; _sfx("suitup", 1.0); _flash_v = 0.9
		else:
			# sun-disc: 3D burst behind the suit + hero pose
			_suit_pose(POSE_HERO)
			suit.rotation = Vector3(0, PI - 0.31, 0)
			suit.position = Vector3(0, 0.12 + 0.05 * sin(tm * 6.0), 0)
			spot.visible = false
			spot.position = Vector3(2.0, 5.0, 5.0); spot.look_at(Vector3(0, 1.5, 0), Vector3.UP)
			_spot_v = 0.0
			_burst_v = 1.0
			var ub := clampf((tf - 1.9) / 0.35, 0.0, 1.0)
			_flash_v = maxf(0.0, 1.0 - (tf - 1.9) / 0.3) * 0.9
			_set_cam(Vector3(0.2, 1.5, 5.6 - 0.7 * ub), Vector3(0, 1.52, 0), 48.0)
			if _last_step != 8 and ub < 0.5: _last_step = 8; _sfx("power", 0.7)
	elif tm < T_S5:
		# ---- SHOT D: whip-cut part study (color bars + flashes) -> PILLAR PUNCH
		_void(true)
		suit.visible = true
		suit.scale = Vector3.ONE
		_suit_all()
		var td := tm - T_S4
		var cut := 3.45
		if td < cut:
			var k := int(td / 0.2875) % 6
			var pk := td - float(int(td / 0.2875)) * 0.2875
			if k != _last_step:
				_last_step = k
				_flash_v = 0.55
				_sfx("whoosh", 0.9)
			_bars_v = 1.0 if pk < 0.16 else 0.35
			spot.visible = true
			spot.position = Vector3(2.2, 4.6, 4.4); spot.look_at(Vector3(0, 1.4, 0), Vector3.UP)
			_spot_v = 0.7
			suit.rotation = Vector3(0, PI + rad_to_deg(20.0 * sin(tm * 2.0)), 0)
			suit.position = Vector3(0, 0, 0)
			_suit_pose({"head": Vector3(-4, 12 * sin(tm * 3), 0), "shoulder_L": Vector3(0, 0, 24), "shoulder_R": Vector3(0, 0, -24)})
			match k:
				0: _set_cam(Vector3(0.45 + 0.3 * sin(tm * 5), 2.2, 1.55), Vector3(0, 2.22, 0), 40.0)
				1: _set_cam(Vector3(0.35, 1.68, 1.35), Vector3(0, 1.66, 0.3), 40.0)
				2: _set_cam(Vector3(1.45, 1.05, 1.5 + 0.25 * sin(tm * 7)), Vector3(1.2, 0.98, 0), 42.0)
				3: _set_cam(Vector3(0.9, 0.55, 1.9), Vector3(0.2, 0.5, 0), 44.0)
				4: _set_cam(Vector3(-0.8, 1.9, -2.2), Vector3(0, 1.7, 0), 46.0)
				_: _set_cam(Vector3(1.6 * sin(tm * 2.6), 1.7, 4.2), Vector3(0, 1.5, 0), 46.0)
		else:
			var tp := clampf((td - cut) / (T_S5 - T_S4 - cut - 0.2), 0.0, 1.0)
			var punch := clampf((tp - 0.35) / 0.45, 0.0, 1.0)
			punch = punch * punch * (3.0 - 2.0 * punch)
			_bars_v = 0.5 * (1.0 - punch) + 0.6 * punch
			spot.position = Vector3(2.0, 4.4, 4.2); spot.look_at(Vector3(0, 1.5, 0), Vector3.UP)
			_spot_v = 0.5
			suit.rotation = Vector3(0, PI - deg_to_rad(14.0 * punch), 0)
			suit.position = Vector3(0.0, 0.0, 0.0)
			# simple punch: right arm comes straight forward (extra shoulder pitch via axis guess; tuned in POSE_PUNCH)
			var pd := {}
			pd["shoulder_R"] = Vector3(-45, 0, -25).lerp(Vector3(90, 0, 18), punch)
			pd["forearm_R"] = Vector3(100, 0, 0).lerp(Vector3(4, 0, 0), punch)
			pd["torso"] = Vector3(0, -24, 0).lerp(Vector3(-8, 22, 0), punch)
			pd["head"] = Vector3(0, 20, 0).lerp(Vector3(0, -16, 0), punch)
			pd["shoulder_L"] = Vector3(35, 0, 0)
			pd["forearm_L"] = Vector3(100, 0, 0)
			pd["thigh_L"] = Vector3(18, 0, 0)
			pd["shin_L"] = Vector3(-18, 0, 0)
			pd["thigh_R"] = Vector3(-16, 0, 0)
			_suit_pose(pd)
			_flash_v = clampf((punch - 0.72) / 0.28, 0.0, 1.0) * 0.95 if tp < 0.84 else 0.0
			if tp > 0.5 and _last_step != 20:
				_last_step = 20; _sfx("charge", 0.9)
			if punch > 0.8 and _last_step != 21:
				_last_step = 21; _sfx("punchfire", 1.0); m.shake = 0.45
				_banner("PILLAR PUNCH!", C_YEL, 1.2)
			_set_cam(Vector3(0.55, 1.7, 4.4 - 0.9 * punch + 0.5 * sin(tm * 9.0) * punch), Vector3(0.1, 1.66, 0), 44.0 + 8.0 * punch)
		_burst_v = 0.0
	elif tm < T_S6:
		# ---- SHOT E: race up the pillar, then Jeff's verse at the center stage
		_void(false)
		if suit: suit.visible = false
		_set_jscale(JSCALE_SMALL)
		_robot_set(false)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
		var te := tm - T_S5
		if te < 2.35:
			var ue := clampf(te / 2.35, 0.0, 1.0)
			_speed_v = 1.0
			var ang := -0.55 + 0.55 * ue
			var yy := lerpf(4.0, TOP_Y + 5.0, ue * ue * (3.0 - 2.0 * ue) * 0.65 + 0.35 * ue)
			_set_cam(Vector3(sin(ang) * 17.5, yy, cos(ang) * 17.5), Vector3(0, yy + 4.0, 0), 60.0)
			_jplay("pillar_clap_sing", 0.2, 1.0)
		elif te < 4.25:
			var u2e := clampf((te - 2.35) / 1.9, 0.0, 1.0)
			_jplay("pillar_point", 0.2, 1.0)
			_set_cam(Vector3(1.2 * sin(te * 0.8), TOP_Y + 4.1, 13.4 - 2.2 * u2e), Vector3(0, TOP_Y + 3.3, 0), 48.0)
		else:
			var u3e := clampf((te - 4.25) / (T_S6 - T_S5 - 4.25), 0.0, 1.0)
			_jplay("pillar_point", 0.2, 1.0)
			_set_cam(Vector3(1.3 - 0.3 * u3e, TOP_Y + 4.1, 6.4 - 0.7 * u3e), Vector3(0, TOP_Y + 4.3, 0), 42.0)
		_flash_v = clampf(1.0 - te / 0.25, 0.0, 1.0)
	elif tm < T_S7:
		# ---- SHOT F: the suit strikes the hero pose on a sunburst, petals falling
		_void(true)
		suit.visible = true
		suit.scale = Vector3.ONE
		_suit_all()
		_burst_v = 1.0
		_petal_v = 1.0
		_spot_v = 0.0
		spot.visible = false
		_hide_spot_only()
		var uf := clampf((tm - T_S6) / (T_S7 - T_S6), 0.0, 1.0)
		_suit_pose(POSE_HERO)
		suit.rotation = Vector3(0, PI + deg_to_rad(-16.0 + 26.0 * uf), 0)
		suit.position = Vector3(0, 0.12 + 0.07 * absf(sin((tm - T_S6) * PI / BEAT)), 0)
		_set_cam(Vector3(sin(uf * 0.7) * 0.9, 1.52, 6.0 - 0.5 * uf), Vector3(0, 1.5, 0), 48.0)
	elif tm < T_S8:
		# ---- SHOT G: hook montage: sunburst arm pumps -> racing up the pillar to Jeff
		var tg := tm - T_S7
		if tg < 2.86:
			_void(true)
			suit.visible = true
			suit.scale = Vector3.ONE
			_suit_all()
			_burst_v = 1.0; _petal_v = 1.0; _spot_v = 0.0
			_hide_spot_only()
			var ug := clampf(tg / 2.86, 0.0, 1.0)
			if _last_step != 30:
				_last_step = 30; _flash_v = 0.5
			_suit_pose(POSE_HERO if fmod(tg, BEAT * 2.0) < BEAT else POSE_HERO2)
			suit.rotation = Vector3(0, PI + deg_to_rad(16.0 - 22.0 * ug), 0)
			suit.position = Vector3(0, 0.12 + 0.10 * absf(sin(tg * PI / BEAT)), 0)
			_set_cam(Vector3(0.3 * sin(tg * 2.0), 1.55, 5.4 - 0.8 * ug + 0.25 * absf(sin(tg * PI / BEAT))), Vector3(0, 1.55, 0), 50.0)
		else:
			_void(false)
			if suit: suit.visible = false
			_set_jscale(JSCALE_SMALL)
			_robot_set(false)
			if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
			var ug2 := clampf((tg - 2.86) / (T_S8 - T_S7 - 2.86), 0.0, 1.0)
			_speed_v = 1.0
			var ang2 := 0.15 + 0.55 * ug2
			var yy2 := lerpf(TOP_Y + 12.0, TOP_Y + 5.2, ug2)
			_set_cam(Vector3(sin(ang2) * 15.0, yy2, cos(ang2) * 15.0), Vector3(0, TOP_Y + 3.2, 0), 60.0)
			_jplay("pillar_clap_sing", 0.2, 1.0)
			if _last_step != 31: _last_step = 31; _flash_v = 0.8
	elif tm < T_END_X():
		# ---- SHOT H: the face-off. Normal-sized Jeff cackles & points... then at 46.0 s he GROWS INTO GIANT ROBOT JEFF:
		# armour groups clank on with flashes, his scale swells 1.55 -> 2.6, he flexes/points -> white flash into gameplay.
		_void(false)
		var th8 := tm - T_S8
		if suit:
			suit.visible = true
			suit.scale = Vector3.ONE
			_suit_all()
			suit.position = Vector3(2.65, TOP_Y, 3.6)
			suit.rotation = Vector3(0, PI - 0.28, 0)
			_suit_pose(POSE_HERO)
			if _last_step != 40: _last_step = 40
		var tx8 := th8 - 2.0
		var grow_u := clampf(tx8 / 1.15, 0.0, 1.0)
		var grow_e := grow_u * grow_u * (3.0 - 2.0 * grow_u)
		if tx8 < 0.0:
			_set_jscale(JSCALE_SMALL)
			_robot_set(false)
			if th8 < 1.1:
				_jplay("pillar_beckon", 0.2, 1.0, th8 < 0.05)
			else:
				_jplay("pillar_point", 0.25, 1.0)
		elif tx8 < 1.35:
			var stg := mini(4, int(tx8 / 1.2 * 5.0))
			_armor_stage(stg)
			if stg != _last_step - 60:
				_last_step = 60 + stg
				_flash_v = 0.55
				_sfx("clank" if stg < 4 else "suitup", 1.0)
				if m.get("shake") != null: m.shake = maxf(m.shake, 0.25)
			if tx8 < 0.55:
				_jplay("pillar_beckon", 0.15, 1.7, true)
			else:
				_jplay("pillar_cast", 0.15, 0.9, true)
			_set_jscale(lerpf(JSCALE_SMALL, JSCALE, grow_e))
		else:
			_armor_stage(4)
			_set_jscale(JSCALE)
			if tx8 < 2.15:
				_jplay("pillar_beckon", 0.2, 1.0)
			elif tx8 < 2.9:
				_jplay("pillar_cast", 0.2, 0.9, true)
			else:
				_jplay("pillar_point", 0.25, 1.0)
		_jface(Vector3(0.6, TOP_Y + 3.0, 11.0), 1.0, true)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0)
		_set_cam(Vector3(0.6 + 0.25 * sin(th8 * 0.9), TOP_Y + 3.05 + 0.55 * grow_e, 11.4 - 0.4 * grow_e), Vector3(0, TOP_Y + 1.85 + 0.95 * grow_e, 0), 52.0)
		_petal_v = 0.6 if th8 > 2.0 else 0.0
		_flash_v = maxf(_flash_v, clampf((tm - (T_END_X() - 0.42)) / 0.42, 0.0, 1.0))
	else:
		_flash_v = 1.0
	if tm >= T_END_X() - 0.02:
		# the flash is at full white at the song's end: cut into gameplay at ILEN
		_void(false)
		_flash_v = 1.0
	if tm >= int_ilen:
		_flash_v = 1.0
	if world.visible:
		_aim_stage_spot(Vector3(0, 0, 1))
	if burst:
		burst.visible = _burst_v > 0.01
		if burst.visible:
			burst.position = Vector3(0, 1.5, -0.3)
			burst.rotation.z = tm * 0.22
			burst.scale = Vector3.ONE * (1.0 + 0.03 * sin(tm * 9.0))

func T_END_X() -> float:
	return minf(T_END, int_ilen - 0.02)

func _hide_spot_only() -> void:
	# in void shots without the spotlight cone, keep the 2D spotlight glow off but the suit lit by the sun
	pass

func _aim_stage_spot(out_dir: Vector3) -> void:
	if stage_spot == null or jeff == null: return
	var jp := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
	var d := out_dir
	if d.length() < 0.01: d = Vector3(0, 0, 1)
	d = d.normalized()
	stage_spot.position = jp + Vector3(0, 8.8, 0) + d * 5.4
	if stage_spot.is_inside_tree():
		stage_spot.look_at(jp + Vector3(0, _jchest() + 0.5, 0), Vector3.UP)

func _jface(target_pos: Vector3, dt: float, snap := false) -> void:
	if jeff == null: return
	var tgt := atan2(target_pos.x - jeff.position.x, target_pos.z - jeff.position.z) + JFACE_OFF
	if snap:
		jeff.rotation.y = tgt
	elif dt > 0.0:
		jeff.rotation.y = lerp_angle(jeff.rotation.y, tgt, 1.0 - pow(0.0005, dt))

# ---------------------------------------------------------------- CLIMB state
func _climb_tick(dt: float) -> void:
	# --- inputs
	var kl := Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)
	var kr := Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)
	var ku := Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)
	var kd := Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)
	var left := hold_left or kl
	var right := hold_right or kr
	var up := hold_climb or ku or Input.is_key_pressed(KEY_SPACE)
	var down := kd
	var move := (1.0 if right else 0.0) - (1.0 if left else 0.0)
	# --- motion
	circle_vel = lerpf(circle_vel, move * CIRCLE_SPD, 1.0 - pow(0.02, dt))
	th = wrapf(th + circle_vel * dt, -PI, PI)
	j_az = lerp_angle(j_az, th, 1.0 - pow(0.0002, dt))
	if jeff: jeff.position = Vector3(sin(j_az) * JR, TOP_Y, cos(j_az) * JR)
	var cv := 0.0
	if up and not down: cv = CLIMB_SPD
	elif down: cv = -CLIMB_SPD * 1.15
	climb_vel = lerpf(climb_vel, cv, 1.0 - pow(0.0005, dt))
	climb_h = clampf(climb_h + climb_vel * dt, CLIMB_Y0, CLIMB_Y1)
	if climb_h >= CLIMB_Y1 - 0.02:
		_enter_fight()
		return
	climb_stage = 0 if climb_h < 15.0 else (1 if climb_h < 28.0 else 2)
	# climb sfx
	if absf(cv) > 0.1:
		_climb_sfx_t -= dt
		if _climb_sfx_t <= 0.0:
			_climb_sfx_t = 0.42
			_climb_sfx_n += 1
			_sfx("clank" if _climb_sfx_n % 2 == 0 else "servo", 0.8)
	# aim offsets relax back to the auto-framed Jeff while climbing
	aim_yaw = lerpf(aim_yaw, 0.0, 1.0 - pow(0.35, dt))
	aim_pitch = lerpf(aim_pitch, 0.0, 1.0 - pow(0.35, dt))
	taunt_cd -= dt
	if jstagger_t > 0.0:
		jstagger_t -= dt
		if jstagger_t <= 0.0:
			_jplay("pillar_beckon", 0.25, 1.0, true)
	# --- duets + attacks
	_update_duet(dt)
	_update_bolts(dt)
	if beam_on:
		_update_beam(dt)
	if qa_dbg:
		_dbg_t -= dt
		if _dbg_t <= 0.0:
			_dbg_t = 1.5
			print("pillar: climb t=%.2f h=%.1f duet_active=%s duet_i=%d jstag=%.2f beam=%s atk=%s cd=%.2f" % [t, climb_h, str(duet_active), duet_i, jstagger_t, str(beam_on), climb_atk, climb_atk_cd])
	# duet triggers by height
	if not duet_active and jstagger_t <= 0.0 and duet_i < 3 and climb_h >= float(duet_h[duet_i]) and not beam_on:
		if qa_dbg: print("pillar: start duet i=%d at t=%.2f h=%.1f" % [duet_i, t, climb_h])
		_start_duet(duet_i)
	if not duet_active and jstagger_t <= 0.0 and not beam_on:
		if climb_atk == "":
			climb_atk_cd -= dt
			if climb_atk_cd <= 0.0:
				var kind: String = CLIMB_SEQ[climb_atk_i % CLIMB_SEQ.size()]
				climb_atk_i += 1
				climb_atk = kind
				climb_wind = {"bolts": 0.72, "notes": 0.72, "shit": 0.5, "sweep": 0.55}.get(kind, 0.7) - 0.12 * float(climb_stage)
				_climb_windup(kind)
		else:
			climb_wind -= dt
			if climb_wind <= 0.0:
				_climb_release(climb_atk)
				climb_atk = ""
	if not duet_active and climb_atk == "" and not beam_on and jstagger_t <= 0.0:
		_jplay("pillar_beckon", 0.3, 1.0)
	# --- taunt chatter
	if taunt_cd <= 0.0 and not duet_active and climb_atk == "" and jstagger_t <= 0.0:
		taunt_cd = randf_range(7.5, 11.0)
		if jeff_vox_any.size() > 0 and randf() < 0.65:
			var tid: String = ["taunt_1", "taunt_2", "taunt_3", "taunt_4"][randi() % 4]
			_say_jeff(tid, randi())
	# --- fire
	_try_fire(dt)
	# --- camera + jeff (+ the seat lift carrying the camera)
	_climb_cam(dt)
	_jface(_cpos, dt)
	_aim_stage_spot(Vector3(sin(j_az), 0, cos(j_az)))
	if seat_lift:
		var bob_l := sin(t * 8.5) * 0.045 * clampf(absf(climb_vel), 0.0, 1.0)
		seat_lift.visible = true
		seat_lift.position = Vector3(sin(th) * ORBIT_R, climb_h + bob_l - SEAT_EYE, cos(th) * ORBIT_R)
		seat_lift.rotation = Vector3(0, th, 0)
	# suit hidden, world visible
	_void(false)
	if suit: suit.visible = false

var _climb_sfx_t := 0.0
var _climb_sfx_n := 0

func _climb_cam(dt: float) -> void:
	var bob := sin(t * 8.5) * 0.045 * clampf(absf(climb_vel), 0.0, 1.0)
	var pos := Vector3(sin(th) * ORBIT_R, climb_h + bob, cos(th) * ORBIT_R)
	var chest := Vector3(jeff.position.x, TOP_Y + _jchest(), jeff.position.z)
	var d := chest.distance_to(pos)
	var base_t := chest - Vector3(0, d * 0.052, 0)
	var dir := _aim_dir(pos, base_t)
	_set_cam(pos, pos + dir, FOV)

func _climb_windup(kind: String) -> void:
	match kind:
		"bolts":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("charge", 0.9)
		"notes":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("alarm", 0.7)
		"shit":
			_jplay("pillar_shit", 0.15, 0.85, true)
			_say_shit()
			_sfx("fart", 1.0)
			_banner("SHIT STORM!", C_BROWN.lightened(0.25), 1.5)
		"sweep":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("alarm", 0.9)
			_banner("SPOTLIGHT SWEEP!", C_PINK, 1.3)

func _climb_release(kind: String) -> void:
	var eye_y := climb_h
	match kind:
		"bolts":
			var n := 2 + climb_stage
			var lead_t := 0.45
			var lead := circle_vel * lead_t
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.9)
			for i in n:
				var ang := th + lead + (float(i) - float(n - 1) * 0.5) * 0.17
				var target := Vector3(sin(ang) * ORBIT_R, eye_y + climb_vel * lead_t, cos(ang) * ORBIT_R)
				var jp0 := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
				var origin := jp0 + Vector3(0, _jchest() + 0.6, 0) + Vector3(sin(ang), 0, cos(ang)) * 1.8
				_spawn_bolt("note", origin, target, 24.0 + 2.0 * climb_stage, 0.5, C_PINK if i % 2 == 0 else C_YEL)
			climb_atk_cd = 2.9 - 0.35 * float(climb_stage) + randf() * 0.5
		"notes":
			var angles := [th + circle_vel * 0.25 - 0.34, th + circle_vel * 0.25 + 0.02, th + circle_vel * 0.25 + 0.44]
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.8)
			for a in angles:
				_spawn_drop(wrapf(a, -PI, PI), eye_y, 15.0, "note", 0.5, C_CYAN if randf() < 0.5 else C_YEL)
			climb_atk_cd = 2.8 - 0.3 * float(climb_stage) + randf() * 0.5
		"shit":
			var lead2 := circle_vel * 0.25
			var angs := [th + lead2 - 0.42, th + lead2 - 0.13, th + lead2 + 0.16, th + lead2 + 0.46]
			for a in angs:
				_spawn_drop(wrapf(a, -PI, PI), eye_y, 14.0, "turd", 0.62, C_BROWN)
			_sfx("plop", 0.9)
			climb_atk_cd = 3.0 + randf() * 0.5
		"sweep":
			beam_on = true
			beam_dir = -1.0 if circle_vel > 0.15 else 1.0
			beam_ang = wrapf(th + beam_dir * 1.35, -PI, PI)
			beam_t = 0.0
			beam_len = 4.4
			beam_hit_cd = 0.0
			climb_atk_cd = 4.6
			_sfx("charge", 0.7)

func _update_beam(dt: float) -> void:
	beam_t += dt
	beam_ang = wrapf(beam_ang + beam_dir * 0.95 * dt, -PI, PI)
	beam_hit_cd = maxf(0.0, beam_hit_cd - dt)
	if climb_h > 0.0 and absf(wrapf(beam_ang - th, -PI, PI)) < 0.105 and climb_h < TOP_Y:
		if beam_hit_cd <= 0.0:
			beam_hit_cd = 0.9
			_hurt(13.0, "SWEPT!")
	if beam_t >= beam_len:
		beam_on = false
		beam_mesh.visible = false
	# the beam is a tall pink spotlight column at the player's height on the orbit
	beam_mesh.visible = beam_on
	if beam_on:
		beam_mesh.position = Vector3(sin(beam_ang) * ORBIT_R, climb_h + 1.0, cos(beam_ang) * ORBIT_R)

func _spawn_bolt(kind: String, origin: Vector3, target: Vector3, speed: float, radius: float, col: Color) -> void:
	var node: MeshInstance3D = null
	var mesh: Mesh
	if kind == "turd":
		var sm := SphereMesh.new(); sm.radius = radius; sm.height = radius * 2.4; sm.radial_segments = 10; sm.rings = 6
		mesh = sm
	else:
		var sm2 := SphereMesh.new(); sm2.radius = radius; sm2.height = radius * 2.0; sm2.radial_segments = 10; sm2.rings = 6
		mesh = sm2
	node = MeshInstance3D.new(); node.mesh = mesh
	node.material_override = _get_mat(col, "sky" if kind != "turd" else "lit")
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	world.add_child(node)
	node.position = origin
	var dir := (target - origin).normalized()
	if kind == "turd":
		dir = (target - origin).normalized()
	bolt_add({"kind": kind, "n": node, "pos": origin, "vel": dir * speed, "r": radius, "t": 0.0, "life": 6.5, "grav": Vector3.ZERO,
		"y_imp": 0.0, "ang": 0.0, "lob": false, "kill_t": 0.0, "spin": Vector3(randf() * 6.0, randf() * 6.0, randf() * 6.0)})

func _spawn_drop(ang: float, y_imp: float, speed: float, kind: String, radius: float, col: Color) -> void:
	var origin := Vector3(sin(ang) * ORBIT_R, y_imp + 17.0, cos(ang) * ORBIT_R)
	var target := Vector3(origin.x, y_imp - 15.0, origin.z)
	_spawn_bolt(kind, origin, target, speed, radius, col)
	var b: Dictionary = bolts[bolts.size() - 1]
	b["y_imp"] = y_imp
	b["ang"] = ang
	b["drop"] = true
	b["life"] = 4.0

func bolt_add(b: Dictionary) -> void:
	if not b.has("drop"): b["drop"] = false
	if not b.has("lob"): b["lob"] = false
	bolts.append(b)

func _update_bolts(dt: float) -> void:
	var keep: Array = []
	for b in bolts:
		b.t += dt
		if b.kind == "lob":
			b.vel += b.grav * dt
			b.pos += b.vel * dt
			if b.n: (b.n as Node3D).rotation += b.spin * dt
			if b.t >= b.kill_t or b.pos.y <= TOP_Y + 0.9:
				_bolt_impact(b)
				continue
		else:
			b.pos += b.vel * dt
			if b.n: (b.n as Node3D).rotation += b.spin * dt
			if b.drop:
				if b.pos.y <= b.y_imp:
					_bolt_impact(b)
					continue
			else:
				var hit_r: float = float(b.r) + 1.25
				if b.pos.distance_to(_cpos) < hit_r:
					if invuln <= 0.0 and not _meta_god_ok():
						_hurt(11.0, "HIT!")
					elif invuln > 0.0:
						_popup(_cpos + _cfw * 2.0, "DODGED!", C_CYAN)
					if b.n: b.n.queue_free()
					continue
				if b.pos.distance_to(Vector3(0, TOP_Y + 2, 0)) < 3.0 and b.t > 0.2:
					_spark_at(b.pos, C_PINK, 6); _sfx("block", 0.6)
					if b.n: b.n.queue_free()
					continue
		if b.t > float(b.life) or b.pos.length() > 160.0:
			if b.n: b.n.queue_free()
			continue
		if b.n: (b.n as Node3D).position = b.pos
		keep.append(b)
	bolts = keep
	# pending scheduled spawns
	var pk: Array = []
	for p in pending:
		p.tt -= dt
		if p.tt <= 0.0:
			_run_pending(p)
		else:
			pk.append(p)
	pending = pk

func _bolt_impact(b: Dictionary) -> void:
	if b.n: b.n.queue_free()
	if b.kind == "lob":
		# fight lobbed turd: hits if near the player
		if _cpos.distance_to(b.pos) < 1.9:
			if guard_on:
				_hurt(3.0, "BLOCKED!")
			elif invuln <= 0.0 and not _meta_god_ok():
				_hurt(12.0, "SPLAT!")
				splat_t = 1.2
			else:
				_popup(b.pos + Vector3(0, 1.0, 0), "DODGED!", C_CYAN)
		else:
			_popup(b.pos + Vector3(0, 1.2, 0), "MISSED!", C_CYAN)
		_sfx("splat", 0.8)
		_spark_at(b.pos, C_BROWN.lightened(0.2), 8)
		return
	# drop (climb): angle + height check
	var da := absf(wrapf(float(b.ang) - th, -PI, PI))
	var dy := absf(climb_h - float(b.y_imp))
	if state == "climb" and da < (0.15 if b.kind != "turd" else 0.18) and dy < 4.5:
		if not _meta_god_ok():
			_hurt(11.0 if b.kind != "turd" else 12.0, "SPLAT!" if b.kind == "turd" else "HIT!")
		if b.kind == "turd": splat_t = 1.2
	else:
		_popup(Vector3(b.pos.x, float(b.y_imp) + 0.6, b.pos.z), "MISSED!", C_CYAN)
	_sfx("splat" if b.kind == "turd" else "thud", 0.8)
	_spark_at(Vector3(b.pos.x, float(b.y_imp), b.pos.z), C_BROWN.lightened(0.25) if b.kind == "turd" else C_CYAN, 8)

func _run_pending(p: Dictionary) -> void:
	var k: String = str(p.get("kind", ""))
	if k == "orb":
		var origin: Vector3 = p.o
		var target: Vector3 = p.tgt
		_spawn_bolt("note", origin, target, float(p.speed), 0.52, p.col)
		_sfx("whoosh", 0.7)
	elif k == "lob":
		var origin2: Vector3 = p.o
		var target2: Vector3 = p.tgt
		var tf: float = float(p.T)
		var vel: Vector3 = (target2 - origin2) / tf + Vector3(0, 0.5 * 9.8 * tf, 0)
		var b := {"kind": "turd", "n": null, "pos": origin2, "vel": vel, "r": 0.6, "t": 0.0, "life": tf + 1.0, "grav": Vector3(0, -9.8, 0),
			"y_imp": 0.0, "ang": 0.0, "lob": true, "kill_t": tf, "spin": Vector3(5.0, 3.0, 4.0), "drop": false}
		var sm := SphereMesh.new(); sm.radius = 0.62; sm.height = 1.45; sm.radial_segments = 10; sm.rings = 6
		var mi := MeshInstance3D.new(); mi.mesh = sm; mi.material_override = _get_mat(C_BROWN, "lit"); mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		world.add_child(mi); mi.position = origin2
		b.n = mi
		bolts.append(b)
		_sfx("whoosh", 0.6)

func _spawn_bolt_free_last_as_orb() -> void:
	pass

# ---------------------------------------------------------------- DUET mechanic
func _start_duet(i: int) -> void:
	if i < 0 or i >= duets.size():
		# no audio data: still give the player a singable prompt
		duet_data = {"jeff_text": "SING WITH JEFF!", "suit_text": "LA LA LA!", "jeff_dur": 1.6, "suit_dur": 1.4}
	else:
		duet_data = duets[i]
	duet_i = i
	duet_active = true
	duet_stage = "call"
	duet_t = 0.0
	duet_call_dur = maxf(1.0, float(duet_data.get("jeff_dur", 1.6)))
	duet_ans_dur = maxf(0.8, float(duet_data.get("suit_dur", 1.4)))
	# cancel wind-ups, keep the fight readable
	climb_atk = ""
	fight_atk = ""
	laser_state = ""; bass_on = false; pending.clear()
	_jplay("pillar_clap_sing", 0.2, 1.0, true)
	_play_vox(str(duet_data.get("jeff_file", "")), {"dur": duet_call_dur}, vox_p)
	_sfx("alarm", 0.9)
	_banner("SING WITH JEFF!", C_YEL, 1.4)

func _duet_hit() -> void:
	if not duet_active or duet_stage != "call": return
	duet_stage = "answer"
	duets_hit += 1
	if qa_dbg: print("pillar: DUET hit #%d i=%d at t=%.2f h=%.1f stage=%s" % [duets_hit, duet_i, t, climb_h, state])
	var on_beat := duet_t <= 0.75
	score += 350 + (150 if on_beat else 0)
	m.hp = minf(float(m.deck.st.max_hp), m.hp + 8.0)
	_play_vox(str(duet_data.get("suit_file", "")), {"dur": duet_ans_dur}, vox_p2)
	duet_t = 0.0
	_sfx("power", 0.8)
	_banner("PERFECT HARMONY!" if on_beat else "DUET!", C_CYAN, 1.4)
	# Jeff is staggered by the sheer harmony
	if state == "climb":
		jstagger_t = maxf(jstagger_t, 1.8)
		_jplay("pillar_stagger", 0.12, 1.0, true)
	else:
		if duet_i == 3 and not duet4_done:
			duet4_done = true
			duet_retry = 0.0
			jeff_hp = maxf(0.0, jeff_hp - 220.0)
			_banner("DUET CRITICAL!", C_YEL, 1.5)
		jstagger_t = maxf(jstagger_t, 2.2)
		_jplay("pillar_stagger", 0.12, 1.0, true)
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.25)

func _duet_miss() -> void:
	duets_missed += 1
	duet_active = false
	if qa_dbg: print("pillar: DUET MISS i=%d at t=%.2f h=%.1f" % [duet_i, t, climb_h])
	duet_stage = ""
	if state == "climb":
		# retry a few metres higher up
		if duet_i < duet_h.size():
			duet_h[duet_i] = minf(float(duet_h[duet_i]) + 4.0, CLIMB_Y1 - 2.0)
		_jplay("pillar_beckon", 0.2, 1.0, true)
	else:
		if duet_i == 3:
			duet_retry = 6.0
	_banner("MISSED...", Color("c9c9d9"), 1.0)

func _do_sing() -> void:
	if state != "climb" and state != "fight": return
	if duet_active and duet_stage == "call" and duet_t >= 0.1:
		_duet_hit()

func _update_duet(dt: float) -> void:
	if not duet_active: return
	duet_t += dt
	if duet_stage == "call":
		if duet_t > duet_call_dur + 1.7:
			_duet_miss()
	elif duet_stage == "answer":
		if duet_t > duet_ans_dur + 0.35:
			duet_active = false
			duet_stage = ""
			if state == "climb":
				duet_i += 1
			else:
				duet_i = 0
			if jstagger_t <= 0.0:
				_jplay("pillar_beckon", 0.25, 1.0, true)

# ---------------------------------------------------------------- combat shared
func _meta_god_ok() -> bool:
	return has_meta("god")

func _hurt(dmg: float, label := "") -> void:
	if finished: return
	if invuln > 0.0:
		_popup(_cpos + _cfw * 2.2, "DODGED!", C_CYAN)
		return
	if guard_on:
		dmg *= 0.22
		_popup(_cpos + _cfw * 2.2, "BLOCKED!", C_CYAN)
		_sfx("block", 0.9)
	else:
		hits_taken += 1
		_sfx("spark", 0.8)
	if has_meta("god"):
		m.hp = maxf(m.hp, 1.0)
		return
	m.hp = maxf(0.0, m.hp - dmg)
	hurt_flash = 1.0 if not guard_on else 0.5
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.3 if not guard_on else 0.15)
	if label != "" and not guard_on:
		_popup(_cpos + _cfw * 2.5 + Vector3(0, 0.6, 0), label, Color("ff5a6a"))

func _hurt_fixed(dmg: float) -> void:
	if finished: return
	if has_meta("god"):
		m.hp = maxf(m.hp, 1.0); return
	m.hp = maxf(0.0, m.hp - dmg)
	hurt_flash = 1.0
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.3)

func _try_fire(dt: float) -> void:
	var shoot := hold_fire or Input.is_key_pressed(KEY_F)
	if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and not hold_other:
		shoot = true
	if shoot and fire_cd <= 0.0 and not finished:
		_fire()

func _aim_dir(pos: Vector3, base_target: Vector3) -> Vector3:
	var d0 := (base_target - pos).normalized()
	var right0 := d0.cross(Vector3.UP)
	if right0.length() < 0.001: right0 = Vector3.RIGHT
	right0 = right0.normalized()
	var up0 := right0.cross(d0).normalized()
	var d1 := (d0 * cos(aim_pitch) + up0 * sin(aim_pitch)).normalized()
	var r1 := d1.cross(Vector3.UP)
	if r1.length() < 0.001: r1 = Vector3.RIGHT
	r1 = r1.normalized()
	return (d1 * cos(aim_yaw) + r1 * sin(aim_yaw)).normalized()

func _ang_between(a: Vector3, b: Vector3) -> float:
	return acos(clampf(a.normalized().dot(b.normalized()), -1.0, 1.0))

func _fist_world() -> Vector3:
	var right := _cfw.cross(Vector3.UP)
	if right.length() < 0.001: right = Vector3.RIGHT
	right = right.normalized()
	var up := right.cross(_cfw).normalized()
	return _cpos - _cfw * 0.2 + right * 0.62 - up * 0.5

func _fire() -> void:
	fire_cd = SHOT_CD
	muzzle_t = 0.09
	_aim_yaw_save_hack()
	var jp := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
	var chest := jp + Vector3(0, _jchest(), 0)
	var to_j := (chest - _cpos)
	var d_j := maxf(0.5, to_j.length())
	var ang_j := _ang_between(_cfw, to_j)
	var rad_j := 1.05 * jsc
	var tol_j := deg_to_rad(3.6) + atan(rad_j / d_j) * 0.75
	var margin_j := ang_j - tol_j
	# amps (sound cage) are nearer and can be shot instead
	var amp_i := -1
	var best_amp := 1e9
	for i in amps.size():
		if not amps[i].alive: continue
		var ac: Vector3 = (AMP_POS[i] as Vector3) + Vector3(0, 1.85, 0)
		var to_a := ac - _cpos
		var d_a := maxf(0.5, to_a.length())
		var ang_a := _ang_between(_cfw, to_a)
		var tol_a := deg_to_rad(3.4) + atan(1.15 / d_a) * 0.75
		var mrg := ang_a - tol_a
		if mrg < 0.035 and mrg < best_amp:
			best_amp = mrg; amp_i = i
	var fist := _fist_world()
	if amp_i >= 0 and best_amp <= margin_j + 0.03:
		# hit an amp
		var ac2: Vector3 = (AMP_POS[amp_i] as Vector3) + Vector3(0, 1.85, 0)
		tracers.append({"a": fist, "b": ac2, "t": 0.12, "col": Color(0.6, 0.95, 1.0)})
		_damage_amp(amp_i)
		return
	if margin_j <= 0.045:
		# hit Jeff
		tracers.append({"a": fist, "b": chest, "t": 0.11, "col": Color(0.6, 0.95, 1.0)})
		_spark_at(chest + Vector3(-jeff.position.x, 0, 0), Color("ffe36a"), 9)
		hit_mark = 0.16
		jflash = 1.0
		_sfx("bonk", 0.85)
		if state == "climb":
			score += 15
			_popup(chest + Vector3(0, 1.0, 0), "+15", C_YEL)
			if jstagger_t <= 0.0:
				jstagger_hits += 1
				if jstagger_hits >= 6 - climb_stage:
					_j_stagger(1.5)
					score += 120
					_banner("STAGGERED!", C_YEL, 1.2)
		else:
			if cage_on:
				_popup(chest + Vector3(0, 1.2, 0), "SOUND CAGE!", Color("ff8df0"))
				_sfx("block", 0.7)
				return
			var dmg := SHOT_DMG
			if jstagger_t > 0.0: dmg *= 1.5
			jeff_hp = maxf(0.0, jeff_hp - dmg)
			score += int(dmg)
			_popup(chest + Vector3(randf_range(-1.0, 1.0), 1.2 + randf() * 0.6, 0), str(int(dmg)), C_YEL)
			if m.get("shake") != null: m.shake = maxf(m.shake, 0.06)
	else:
		var endp := _cpos + _cfw * 46.0
		tracers.append({"a": fist, "b": endp, "t": 0.1, "col": Color(0.55, 0.8, 1.0, 0.8)})

func _aim_yaw_save_hack() -> void:
	pass

func _spark_at(w: Vector3, col: Color, n: int) -> void:
	for i in n:
		var dir := Vector2.from_angle(randf() * TAU) * randf_range(40.0, 190.0)
		sparks.append({"p": Vector2(0, 0), "v": dir, "t": randf_range(0.18, 0.42), "col": col, "w": w})

func _damage_amp(i: int) -> void:
	if i < 0 or i >= amps.size() or not amps[i].alive: return
	amps[i].hp -= 1
	var ac: Vector3 = (AMP_POS[i] as Vector3) + Vector3(0, 1.85, 0)
	_sfx("bonk", 0.7)
	_spark_at(ac, C_CYAN, 10)
	if amps[i].hp <= 0:
		amps[i].alive = false
		if amp_nodes[i]: (amp_nodes[i] as Node3D).visible = false
		score += 100
		_popup(ac + Vector3(0, 1.0, 0), "AMP DOWN!", C_YEL)
		_sfx("punchfire", 0.8)
		if m.get("shake") != null: m.shake = maxf(m.shake, 0.3)
		_spark_at(ac, C_PINK, 18)
		var left := 0
		for a in amps:
			if a.alive: left += 1
		if left == 0:
			_cage_break()
	else:
		_popup(ac + Vector3(0, 1.2, 0), "AMP %d/5" % int(amps[i].hp), C_CYAN)

# ---------------------------------------------------------------- FIGHT state
func _enter_fight() -> void:
	state = "fight"; phase = "fight"
	_pre_cam = _cpos; _pre_fwd = _cfw
	_set_jscale(JSCALE)
	_robot_set(true)
	if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
	if seat_lift: seat_lift.visible = false
	fight_t = 0.0; fight_in = 0.0; fa = 0.0; aim_yaw = 0.0; aim_pitch = 0.0
	fight_phase = "fight_intro"
	last_move = 1.0
	dash_t = 0.0; dash_cd = 0.0; invuln = 0.0
	_clear_bolts()
	_clear_laser()
	bass_on = false
	beam_on = false
	if beam_mesh: beam_mesh.visible = false
	fight_atk = ""; fight_wind = 0.0; fight_atk_cd = 2.7; fight_atk_i = 0; fatk_gap = 0.0
	_jplay("pillar_beckon", 0.2, 1.0, true)
	_banner("CENTER STAGE!", C_PINK, 1.6)
	_sfx("alarm", 0.8)
	_clear_holds()
	hint_t = 8.0
	taunt_cd = 1.2

func _fight_tick(dt: float) -> void:
	fight_t += dt
	# --- inputs
	var kl := Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)
	var kr := Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)
	var left := hold_left or kl
	var right := hold_right or kr
	var move := (1.0 if right else 0.0) - (1.0 if left else 0.0)
	guard_on = (hold_guard or Input.is_key_pressed(KEY_Q)) and oil > 0.4 and fight_phase != "finish"
	if guard_on:
		oil = maxf(0.0, oil - 16.0 * dt)
	else:
		oil = minf(100.0, oil + 14.0 * dt)
	dash_cd = maxf(0.0, dash_cd - dt)
	if invuln > 0.0: invuln -= dt
	taunt_cd -= dt
	# --- movement
	if dash_t > 0.0:
		dash_t -= dt
		fa = clampf(fa + dash_dir * (DASH_LEN / DASH_T) * dt, -FIGHT_ARC - 0.25, FIGHT_ARC + 0.25)
		if dash_t <= 0.0: fa = clampf(fa, -FIGHT_ARC, FIGHT_ARC)
	else:
		if move != 0.0:
			last_move = move
			fa = clampf(fa + move * FIGHT_SPD * dt, -FIGHT_ARC, FIGHT_ARC)
		if _want_dash:
			_want_dash = false
			if oil >= DASH_OIL and dash_cd <= 0.0 and fight_phase != "finish":
				dash_dir = move if move != 0.0 else (-1.0 if fa >= 0.0 else 1.0)
				dash_t = DASH_T; dash_cd = 0.45; invuln = maxf(invuln, 0.36)
				oil -= DASH_OIL
				dash_fx = 0.3
				_sfx("boost", 0.9)
				_popup(_cpos + _cfw * 3.0, "DASH!", C_CYAN)
	_want_dash = false
	# --- Jeff idle drift
	if jeff:
		var tx := 0.0
		if fight_phase == "duel": tx = sin(fight_t * 0.55) * 1.25
		jeff.position.x = lerpf(jeff.position.x, tx, 1.0 - pow(0.05, dt))
		jeff.position.z = 0.0
	if jstagger_t > 0.0:
		jstagger_t -= dt
		if jstagger_t <= 0.0 and fight_phase != "finish":
			_jplay("pillar_beckon", 0.25, 1.0, true)
	# --- duet + attacks
	duet4_cd = maxf(0.0, duet4_cd - dt)
	_update_duet(dt)
	_update_bolts(dt)
	_aim_stage_spot(Vector3(sin(fa), 0, cos(fa)))
	if fight_phase == "finish":
		_fight_finish_tick(dt)
		_fight_cam(dt)
		_jface(_cpos, dt)
		return
	_update_laser(dt)
	if bass_on:
		_update_bass(dt)
	# intro beat
	if fight_phase == "fight_intro":
		fight_t += 0.0
		if fight_t >= 1.15:
			fight_phase = "duel"
			fight_atk_cd = 2.3
	else:
		# duet 4 trigger in the duel
		if not duet4_done and not duet_active and duet4_cd <= 0.0 and jeff_hp <= 850.0 and jeff_hp > 0.0 and jstagger_t <= 0.0 and not bass_on and laser_state == "" and fight_atk == "":
			_start_duet(3)
		var busy: bool = duet_active or jstagger_t > 0.0 or bass_on or laser_state != "" or pending.size() > 0
		if fight_atk == "":
			if not busy:
				fight_atk_cd -= dt
				if fight_atk_cd <= 0.0:
					var kind := "rings"
					if fight_phase == "cage": kind = "rings"
					else:
						kind = FIGHT_SEQ[fight_atk_i % FIGHT_SEQ.size()]
						fight_atk_i += 1
					fight_atk = kind
					fight_wind = {"rings": 0.72, "laser": 0.2, "shit": 0.45, "bass": 0.55}.get(kind, 0.6)
					_fight_windup(kind)
		else:
			fight_wind -= dt
			if fight_wind <= 0.0:
				_fight_release(fight_atk)
				fight_atk = ""
	# --- chatter
	if taunt_cd <= 0.0 and not duet_active and jstagger_t <= 0.0 and fight_atk == "" and laser_state == "" and not bass_on:
		taunt_cd = randf_range(6.5, 9.5)
		var tid2: String = ["taunt_1", "taunt_2", "taunt_4", "taunt_5", "taunt_3"][randi() % 5]
		_say_jeff(tid2, randi())
	# --- phase checks
	if jeff_hp <= 0.0:
		_start_finish()
	elif fight_phase == "duel" and not cage_done and jeff_hp <= 1300.0 and not duet_active:
		_start_cage()
	elif not duet_active and fight_atk == "" and jstagger_t <= 0.0 and not bass_on and laser_state == "" and pending.is_empty():
		_jplay("pillar_beckon", 0.3, 1.0)
	_try_fire(dt)
	_fight_cam(dt)
	_jface(_cpos, dt)
	# lose checks
	if m.hp <= 0.0 and not has_meta("god"):
		finished = false
	_void(false)

func _fight_cam(dt: float) -> void:
	var bob := sin(t * 2.1) * 0.045
	var eye_y := TOP_Y + 2.72
	if guard_on: eye_y -= 0.25
	var pos := Vector3(FIGHT_R * sin(fa), eye_y + bob, FIGHT_R * cos(fa))
	var jp := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
	var chest := jp + Vector3(0, _jchest(), 0)
	if fight_phase == "finish":
		var k := clampf(fin_t / 0.5, 0.0, 1.0)
		var e2 := 1.0 - (1.0 - k) * (1.0 - k)
		pos = pos.lerp(Vector3(sin(fa) * 6.0, eye_y + 0.15, cos(fa) * 6.0), e2)
		chest.y = TOP_Y + lerpf(_jchest(), 2.15, e2)
		if fin_t > 0.55:
			var k2 := clampf((fin_t - 0.55) / 2.6, 0.0, 1.0)
			chest.y = TOP_Y + lerpf(2.15, 1.6, k2)
	if fight_in < 1.0:
		fight_in = minf(1.0, fight_in + dt / 0.95)
		var u := fight_in * fight_in * (3.0 - 2.0 * fight_in)
		pos = _pre_cam.lerp(pos, u)
		var pt := _pre_cam + _pre_fwd * 10.0
		var want_dir := _aim_dir(pos, chest)
		var dir0 := pt.lerp(pos + want_dir * 10.0, u) - pos
		_set_cam(pos, pos + dir0.normalized(), FOV)
		return
	var dir := _aim_dir(pos, chest)
	_set_cam(pos, pos + dir, FOV)

func _fight_windup(kind: String) -> void:
	match kind:
		"rings":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("charge", 0.85)
		"laser":
			_jplay("pillar_point", 0.12, 1.0, true)
			laser_state = "warn"; laser_t = 0.0; laser_hit = false
			laser_from = Vector3(jeff.position.x, TOP_Y + _jchest() + 0.9, jeff.position.z) + Vector3(0, 0, 1.2)
			laser_to = _cpos
			_sfx("alarm", 0.9)
			_banner("LASER LOCK!", C_PINK, 1.0)
		"shit":
			_jplay("pillar_shit", 0.15, 0.85, true)
			_say_shit()
			_sfx("fart", 1.0)
			_banner("SHIT STORM!", C_BROWN.lightened(0.25), 1.5)
		"bass":
			_jplay("twerk", 0.15, 1.0, true)
			bass_on = true; bass_t = 0.0; bass_fired = false
			_sfx("alarm", 1.0)
			_banner("BASS DROP! GUARD!", C_YEL, 1.5)

func _fight_release(kind: String) -> void:
	var jp := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
	var chest := jp + Vector3(0, _jchest(), 0)
	match kind:
		"rings":
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.9)
			var n := 3 if fight_phase != "cage" else 2
			var cam_pos := _cpos
			var tang := Vector3(cos(fa), 0, -sin(fa)) * last_move
			for i in n:
				var target := cam_pos + tang * (0.36 + 0.06 * float(i)) + Vector3(0, 0, 0)
				target += Vector3(cos(fa), 0, -sin(fa)) * (float(i) - float(n - 1) * 0.5) * 1.15
				var origin := chest + (cam_pos - chest).normalized() * 2.0 + Vector3(0, 0.5, 0)
				pending.append({"tt": float(i) * 0.3, "kind": "orb", "o": origin, "tgt": target, "speed": 15.0, "col": C_YEL if i % 2 == 0 else C_PINK})
			fight_atk_cd = (2.5 if fight_phase == "cage" else 2.25) + randf() * 0.5
		"laser":
			# windup handles the warning; nothing here
			fight_atk_cd = 2.6 + randf() * 0.4

func _run_pending2(p: Dictionary) -> void:
	pass

func _update_laser(dt: float) -> void:
	if laser_state == "":
		return
	laser_t += dt
	if laser_state == "warn":
		laser_to = _cpos
		if laser_t >= 0.95:
			laser_state = "lock"; laser_t = 0.0; laser_locked = _cpos
			_sfx("alarm", 1.0)
	elif laser_state == "lock":
		if laser_t >= 0.3:
			laser_state = "fire"; laser_t = 0.0
			_sfx("punchfire", 0.7)
			_spark_at(laser_locked, Color("ffe36a"), 6)
	elif laser_state == "fire":
		if not laser_hit and laser_t >= 0.05:
			laser_hit = true
			var cp := _closest_on_seg(_cpos, laser_from, laser_locked)
			if cp.distance_to(_cpos) < 1.35:
				if invuln > 0.0:
					_popup(_cpos + _cfw * 2.0, "DODGED!", C_CYAN)
				elif guard_on:
					_hurt(4.0, "")
					_popup(_cpos + _cfw * 2.0, "BLOCKED!", C_CYAN)
				else:
					_hurt(18.0, "ZAPPED!")
			else:
				_popup(laser_locked + Vector3(0, 0.6, 0), "MISSED!", C_CYAN)
		if laser_t >= 0.34:
			laser_state = ""

func _closest_on_seg(p: Vector3, a: Vector3, b: Vector3) -> Vector3:
	var ab := b - a
	var l2 := ab.length_squared()
	if l2 < 0.0001: return a
	var u := clampf((p - a).dot(ab) / l2, 0.0, 1.0)
	return a + ab * u

func _update_bass(dt: float) -> void:
	bass_t += dt
	if not bass_fired and bass_t >= 0.58:
		bass_fired = true
		_sfx("punchfire", 0.8)
		if m.get("shake") != null: m.shake = maxf(m.shake, 0.45)
		if invuln > 0.0:
			_popup(_cpos + _cfw * 2.2, "DODGED!", C_CYAN)
		elif guard_on:
			m.hp = maxf(0.0, m.hp - 3.0) if not has_meta("god") else m.hp
			oil = maxf(0.0, oil - 10.0)
			_popup(_cpos + _cfw * 2.2, "BLOCKED!", C_CYAN)
			_sfx("block", 1.0)
		else:
			_hurt(16.0, "BASS'D!")
	if bass_t >= 1.5:
		bass_on = false
		fight_atk_cd = 1.9 + randf() * 0.4

func _start_cage() -> void:
	cage_done = true
	cage_on = true
	fight_phase = "cage"
	jstagger_t = maxf(jstagger_t, 0.01)
	_clear_laser()
	bass_on = false
	pending.clear()
	fight_atk = ""
	climb_atk = ""
	_jplay("pillar_beckon", 0.2, 1.0, true)
	if cage_node: cage_node.visible = true
	for i in amps.size():
		amps[i].hp = 5; amps[i].alive = true
		if amp_nodes[i]: (amp_nodes[i] as Node3D).visible = true
	_banner("SOUND CAGE! SHOOT THE AMPS!", C_PINK, 2.2)
	_sfx("alarm", 1.0)
	_banner_force("SOUND CAGE! SHOOT THE AMPS!", C_PINK, 2.4)
	_popup(Vector3(0, TOP_Y + 3.0, 2.0), "CAGE!", C_PINK)
	fight_atk_cd = 1.8

func _banner_force(txt: String, col: Color, dur: float) -> void:
	banner_txt = txt; banner_col = col; banner_t = dur

func _cage_break() -> void:
	cage_on = false
	if cage_node: cage_node.visible = false
	fight_phase = "duel"
	jeff_hp = maxf(0.0, jeff_hp - 150.0)
	score += 500
	_banner_force("CAGE BROKEN!", C_CYAN, 1.8)
	_sfx("power", 1.0)
	jstagger_t = maxf(jstagger_t, 2.2)
	_jplay("pillar_stagger", 0.1, 1.0, true)
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.4)
	if jeff_hp <= 0.0: _start_finish()

func _start_finish() -> void:
	if fight_phase == "finish": return
	fight_phase = "finish"; phase = "finish"
	fin_t = 0.0
	_clear_bolts()
	_clear_laser()
	bass_on = false
	duet_active = false; duet_stage = ""
	cage_on = false
	if cage_node: cage_node.visible = false
	for i in amps.size():
		amps[i].alive = false
		if amp_nodes[i]: (amp_nodes[i] as Node3D).visible = false
	fight_atk = ""
	jstagger_t = 0.0
	jeff_hp = 0.0
	confetti_t = 3.4
	score += 1500
	_jplay("pillar_stagger", 0.1, 1.0, true)
	_say_suit("punch")
	_sfx("punchfire", 1.0)
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.5)
	_banner_force("SUPER PUNCH!!!", C_YEL, 2.2)
	_cage_break_clear()

func _cage_break_clear() -> void:
	for i in amps.size():
		amps[i].alive = false
		if amp_nodes[i]: (amp_nodes[i] as Node3D).visible = false

func _fight_finish_tick(dt: float) -> void:
	fin_t += dt
	if not fin_done and fin_t >= 0.42:
		fin_done = true
		_jplay("pillar_defeat", 0.15, 1.0, true)
		_sfx("bonk", 1.0)
		_popup(Vector3(0, TOP_Y + 3.0, 1.5), "K.O.!", C_YEL)
		_spark_at(Vector3(0, TOP_Y + 2.6, 0.5), C_YEL, 22)
		_spark_at(Vector3(0, TOP_Y + 2.2, 0.5), C_PINK, 16)
	if fin_t >= 2.3 and _last_step != 77:
		_last_step = 77
		_say_suit("win")
	if not won and fin_t >= 3.9:
		_win()

func _win() -> void:
	if finished: return
	finished = true; won = true
	_loop_stop()
	if vox_p: vox_p.stop()
	if vox_p2: vox_p2.stop()
	if m.get("shake") != null: m.shake = 0.0
	m.score = score
	m._finish(true)

# ---------------------------------------------------------------- drawing: helpers
func _ell(c: Vector2, rx: float, ry: float, col: Color, rot := 0.0) -> void:
	var pts := PackedVector2Array()
	for i in 14:
		var a := TAU * float(i) / 14.0
		pts.append(c + Vector2(cos(a) * rx, sin(a) * ry).rotated(rot))
	m.draw_colored_polygon(pts, col)

func _out_text(txt: String, x: float, y: float, size: int, col: Color, align := 0) -> void:
	var f := ThemeDB.fallback_font
	var w := f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	var px := x - w * 0.5 if align == 1 else x
	m.draw_string_outline(f, Vector2(px, y), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size, maxi(3, int(float(size) * 0.3)), Color(0.0, 0.0, 0.0, 0.9 * col.a))
	m.draw_string(f, Vector2(px, y), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size, col)

func _wrap_text(txt: String, size: int, maxw: float) -> Array:
	var f := ThemeDB.fallback_font
	var out: Array = []
	var cur := ""
	for word in txt.split(" "):
		var trial: String = word if cur == "" else cur + " " + word
		if f.get_string_size(trial, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > maxw and cur != "":
			out.append(cur); cur = word
		else:
			cur = trial
	if cur != "": out.append(cur)
	return out

func _seed_petals() -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 9127
	_petals.clear()
	for i in 32:
		_petals.append({"x": rng.randf(), "y": rng.randf(), "sp": rng.randf_range(0.5, 1.2), "ph": rng.randf(), "sz": rng.randf_range(3.0, 6.5),
			"col": [Color("ff9ed2"), Color("ffb7e0"), Color("ffd0ec"), Color("ff7ac0")][i % 4]})
	_splat_spots.clear()
	var r2 := RandomNumberGenerator.new(); r2.seed = 4411
	for i in 11:
		_splat_spots.append({"x": r2.randf() * 0.9 + 0.05, "y": r2.randf() * 0.82 + 0.06, "rx": r2.randf_range(24.0, 58.0), "ry": r2.randf_range(14.0, 34.0), "rot": r2.randf() * 3.0})

func _seg7(x: float, y: float, h: float, digits: String, col: Color, w: float) -> void:
	var t := maxf(2.0, w * 0.2)
	var half := h * 0.5
	var gap := 3.5
	var segs := {"a": Rect2(t, 0, w - 2.0 * t, t), "g": Rect2(t, half - t * 0.5, w - 2.0 * t, t), "d": Rect2(t, h - t, w - 2.0 * t, t),
		"f": Rect2(0, t, t, half - t * 1.5), "b": Rect2(w - t, t, t, half - t * 1.5), "e": Rect2(0, half + t * 0.5, t, half - t * 1.5), "c": Rect2(w - t, half + t * 0.5, t, half - t * 1.5)}
	var map := {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abfgcd"}
	var cx := x
	for ch in digits:
		var lit: String = map.get(ch, "")
		for k in segs:
			var r: Rect2 = segs[k]
			m.draw_rect(Rect2(cx + r.position.x, y + r.position.y, r.size.x, r.size.y), Color(col.r, col.g, col.b, 0.10))
		for k in lit:
			var r2: Rect2 = segs[k]
			m.draw_rect(Rect2(cx + r2.position.x, y + r2.position.y, r2.size.x, r2.size.y), col)
		cx += w + gap

# ---------------------------------------------------------------- drawing: background + field
func draw_bg(R: float) -> void:
	m.draw_rect(Rect2(0, 0, R, m._vis_h()), Color(0.02, 0.01, 0.04))

func _proj(w: Vector3) -> Vector3:
	if cam == null or vp == null: return Vector3.ZERO
	var d: float = (w - _cpos).dot(_cfw)
	if d < 0.25: return Vector3.ZERO
	var sp := cam.unproject_position(w)
	return Vector3(sp.x * m._right() / maxf(1.0, float(vp.size.x)), sp.y * m.FH / maxf(1.0, float(vp.size.y)), d)

func draw_field(R: float) -> void:
	_resize_vp()
	if vp:
		var tex: Texture2D = vp.get_texture()
		if tex: m.draw_texture_rect(tex, Rect2(0, 0, R, m.FH), false)
	if state == "intro":
		_intro_draw(R)
	else:
		_play_draw(R)

# ---------------------------------------------------------------- intro overlay
func _intro_draw(R: float) -> void:
	var cx := R * 0.5
	var tm := intro_t
	if _fog_v > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(0.04, 0.22, 0.10, 0.32 * _fog_v))
		for i in 16:
			var fx := cx + sin(tm * 0.7 + float(i) * 1.7) * (R * 0.42)
			var fy := 180.0 + cos(tm * 0.55 + float(i) * 2.1) * 140.0
			m.draw_circle(Vector2(fx, fy), 46.0 + 26.0 * sin(float(i) * 1.3 + tm * 0.8), Color(0.25, 0.92, 0.4, 0.16 * _fog_v))
		for i in 7:
			m.draw_circle(Vector2(cx + sin(tm * 0.9 + float(i) * 2.4) * R * 0.33, 170.0 + cos(tm * 0.6 + float(i) * 1.1) * 120.0), 34.0, Color(0.6, 1.0, 0.7, 0.10 * _fog_v))
	if _spiral_v > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(0.02, 0.03, 0.18, 0.5 * _spiral_v))
		for k in 7:
			var half := 52.0 + float(k) * 74.0 + 14.0 * sin(tm * 2.2 + float(k))
			var ang := tm * 0.7 + float(k) * 0.16
			var pts := PackedVector2Array()
			for j in 4:
				var a := ang + float(j) * PI * 0.5
				pts.append(Vector2(cx + cos(a) * half * 1.35, 178.0 + sin(a) * half * 0.82))
			pts.append(pts[0])
			m.draw_polyline(pts, Color(0.35, 0.65, 1.0, 0.7 * _spiral_v), 2.5)
		for i in 10:
			var sx := fposmod(float(i) * 97.0 + tm * 260.0, R + 80.0) - 40.0
			m.draw_line(Vector2(sx, 0), Vector2(sx - 60.0, 70.0 + float(i % 3) * 40.0), Color(0.6, 0.85, 1.0, 0.25 * _spiral_v), 2.0)
	if _spot_v > 0.01:
		var pts2 := PackedVector2Array([Vector2(cx - 26.0, -10.0), Vector2(cx + 26.0, -10.0), Vector2(cx + 150.0, 330.0), Vector2(cx - 150.0, 330.0)])
		m.draw_colored_polygon(pts2, Color(1.0, 0.94, 0.82, 0.10 * _spot_v))
		for k in 5:
			m.draw_circle(Vector2(cx, 250.0), 120.0 - float(k) * 22.0, Color(1.0, 0.9, 0.72, 0.03 * _spot_v))
	if _petal_v > 0.01:
		for p in _petals:
			var px: float = fposmod(float(p.x) * R + sin(tm * 1.3 + float(p.ph) * 6.0) * 26.0, R + 20.0) - 10.0
			var py: float = fposmod(float(p.y) * 400.0 + tm * float(p.sp) * 300.0, 390.0) - 15.0
			var pc: Color = p.col
			_ell(Vector2(px, py), float(p.sz), float(p.sz) * 0.55, Color(pc.r, pc.g, pc.b, 0.85 * _petal_v), sin(tm * 2.0 + float(p.ph) * 5.0))
	if _speed_v > 0.01:
		for i in 18:
			var yy := fposmod(float(i) * 53.0 + tm * 900.0, 420.0) - 30.0
			var side := 1.0 if i % 2 == 0 else -1.0
			var x0 := cx + side * (R * 0.28 + float(i % 5) * 30.0)
			m.draw_line(Vector2(x0, yy), Vector2(x0, yy + 70.0 + float(i % 4) * 26.0), Color(1, 1, 1, 0.28 * _speed_v), 2.0)
	if _bars_v > 0.01:
		var ab := _bars_v
		for i in 9:
			var colb: Color = [C_PINK, C_CYAN, C_YEL, C_ORG][i % 4]
			var xa := float(i) * 20.0 + fmod(tm * 700.0 + float(i) * 33.0, 40.0)
			var wb := 12.0 + float(i % 3) * 6.0
			m.draw_colored_polygon(PackedVector2Array([Vector2(xa, 0), Vector2(xa + wb, 0), Vector2(xa + wb - 60.0, m.FH), Vector2(xa - 60.0, m.FH)]), Color(colb.r, colb.g, colb.b, 0.55 * ab))
			var xr := R - float(i) * 20.0 - fmod(tm * 700.0 + float(i) * 41.0, 40.0)
			m.draw_colored_polygon(PackedVector2Array([Vector2(xr, 0), Vector2(xr + wb, 0), Vector2(xr + wb + 60.0, m.FH), Vector2(xr + 60.0, m.FH)]), Color(colb.r, colb.g, colb.b, 0.55 * ab))
	if _fade_v > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(0, 0, 0, _fade_v))
	if _flash_v > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(1, 1, 1, _flash_v))
	# letterbox bars for the cinematic feel
	m.draw_rect(Rect2(0, 0, R, 10.0), Color(0, 0, 0, 0.9))
	m.draw_rect(Rect2(0, m.FH - 10.0, R, 10.0), Color(0, 0, 0, 0.9))
	_draw_intro_captions(R, tm)
	if banner_t > 0.0 and banner_txt != "":
		var ba0 := clampf(banner_t / 0.25, 0.0, 1.0)
		var bsz0 := int(30.0 + 10.0 * clampf(1.0 - fmod(tm - (T_S4 + 3.45), BEAT * 2.0) / 0.2, 0.0, 1.0))
		_out_text(banner_txt, cx + randf_range(-1.5, 1.5), 134.0 if banner_txt == "PILLAR PUNCH!" else 92.0, bsz0 if banner_txt == "PILLAR PUNCH!" else 22, Color(banner_col, ba0), 1)
	if tm > 0.6 and tm < int_ilen - 1.0:
		_out_text("TAP / SPACE: SKIP", R - 12.0, m.FH - 16.0, 8, Color(1, 1, 1, 0.6), 2)

func _draw_intro_captions(R: float, tm: float) -> void:
	var cx := R * 0.5
	var normals: Array = []
	for c in intro_caps:
		var ct := float(c.get("t", 0.0)); var cd := float(c.get("d", 2.8))
		if tm < ct or tm > ct + cd: continue
		var a := clampf(minf((tm - ct) / 0.1, (ct + cd - tm) / 0.16), 0.0, 1.0)
		var txt: String = str(c.get("text", ""))
		var who: String = str(c.get("who", "suit"))
		if txt.begins_with("GO") or txt.begins_with("PILLAR PUNCH"):
			var big := txt.begins_with("PILLAR PUNCH")
			var age := tm - ct
			var beat_len := BEAT * 2.0
			var pop := 1.0 + 0.26 * maxf(0.0, 1.0 - fmod(age, beat_len) / 0.2)
			var sz := int((40.0 if big else 34.0) * pop)
			var col := Color("ffd23a") if big else (Color("ffe66b") if who == "suit" else Color("ff9de0"))
			col.a = a
			var hy := (54.0 if big else 42.0) if tm >= T_S8 else (118.0 if big else 104.0)
			_out_text(txt, cx + (randf_range(-1.5, 1.5) if big else 0.0), hy, sz, col, 1)
		else:
			var col2 := Color("dff7ff") if who == "suit" else (Color("d5d9ee") if who == "narr" else Color("ffd3ee"))
			col2.a = a
			normals.append([txt, col2])
	if normals.size() > 0:
		var start: int = maxi(0, normals.size() - 2)
		for i in range(start, normals.size()):
			var y := 340.0 - float(normals.size() - 1 - i) * 21.0
			_out_text(str(normals[i][0]), cx, y, 16, normals[i][1], 1)

# ---------------------------------------------------------------- gameplay overlay
func _play_draw(R: float) -> void:
	var cx := R * 0.5
	var cy: float = m.FH * 0.5
	if state == "climb" and absf(climb_vel) > 0.3:
		var sgn := signf(climb_vel)
		for i in 14:
			var xx := cx + sin(float(i) * 2.4 + t) * (R * 0.3) + float(i - 7) * 22.0
			var yy := fposmod(float(i) * 71.0 + t * 620.0 * sgn, 420.0) - 30.0
			m.draw_line(Vector2(xx, yy), Vector2(xx, yy + 46.0), Color(1, 1, 1, 0.12), 2.0)
	if dash_fx > 0.01:
		var kd := dash_fx / 0.3
		for i in 12:
			var yy2 := cy + float(i - 6) * 22.0
			var xo := (1.0 - kd) * 160.0 * (-dash_dir) + cx * 0.0
			m.draw_line(Vector2(xo, yy2), Vector2(xo + 150.0 * kd, yy2), Color(0.7, 0.95, 1.0, 0.35 * kd), 3.0)
	# tracers
	for tr in tracers:
		var qa := _proj(tr.a); var qb := _proj(tr.b)
		if qa.z > 0.0 and qb.z > 0.0:
			var al := clampf(float(tr.t) / 0.12, 0.0, 1.0)
			var cc: Color = tr.col
			m.draw_line(Vector2(qa.x, qa.y), Vector2(qb.x, qb.y), Color(cc.r, cc.g, cc.b, 0.35 * al), 6.0)
			m.draw_line(Vector2(qa.x, qa.y), Vector2(qb.x, qb.y), Color(1, 1, 1, 0.9 * al), 2.2)
	# falling drop warnings
	for b in bolts:
		if b.get("drop", false) and not b.get("lob", false):
			var wp := Vector3(sin(float(b.ang)) * ORBIT_R, float(b.y_imp), cos(float(b.ang)) * ORBIT_R)
			var q := _proj(wp)
			if q.z > 0.0:
				var is_turd: bool = b.kind == "turd"
				var col := Color(0.95, 0.62, 0.32) if is_turd else Color(1.0, 0.9, 0.4)
				var rad := 15.0 + 5.0 * sin(t * 16.0)
				m.draw_arc(Vector2(q.x, q.y), rad, 0.0, TAU, 20, Color(col, 0.9), 2.5)
				m.draw_line(Vector2(q.x - 6, q.y), Vector2(q.x + 6, q.y), Color(col, 0.9), 2.0)
				m.draw_line(Vector2(q.x, q.y - 6), Vector2(q.x, q.y + 6), Color(col, 0.9), 2.0)
	# laser
	if state == "fight" and laser_state != "":
		var tgt: Vector3 = laser_to if laser_state == "warn" else laser_locked
		var q1 := _proj(laser_from); var q2 := _proj(tgt)
		if q1.z > 0.0 and q2.z > 0.0:
			var v1 := Vector2(q1.x, q1.y); var v2 := Vector2(q2.x, q2.y)
			if laser_state == "warn":
				var bl := 0.55 + 0.45 * sin(t * 30.0)
				m.draw_line(v1, v2, Color(1.0, 0.85, 0.3, 0.55 * bl), 2.0)
			elif laser_state == "lock":
				m.draw_line(v1, v2, Color(1.0, 0.3, 0.35, 0.9), 3.0)
				m.draw_arc(v2, 16.0, 0.0, TAU, 18, Color(1.0, 0.35, 0.4, 0.95), 2.5)
			else:
				m.draw_line(v1, v2, Color(0.5, 0.9, 1.0, 0.22), 18.0)
				m.draw_line(v1, v2, Color(1.0, 0.55, 0.9, 0.75), 9.0)
				m.draw_line(v1, v2, Color(1, 1, 1, 0.98), 4.0)
				m.draw_arc(v2, 22.0, 0.0, TAU, 20, Color(1, 1, 1, 0.9), 3.0)
	# sparks
	for s in sparks:
		var qs := _proj(s.w)
		if qs.z > 0.0:
			var al2 := clampf(float(s.t) / 0.35, 0.0, 1.0)
			var cc2: Color = s.col
			m.draw_circle(Vector2(qs.x, qs.y) + s.p, 2.4 * al2 + 0.8, Color(cc2.r, cc2.g, cc2.b, al2))
	# popups
	for p in popups:
		var wp2: Vector3 = p.w + Vector3(0, (0.7 - float(p.t)) * 2.6, 0) + p.off
		var qp := _proj(wp2)
		if qp.z > 0.0:
			var al3 := clampf(float(p.t) / 0.25, 0.0, 1.0)
			var cc3: Color = p.col; cc3.a = al3
			_out_text(str(p.text), qp.x, qp.y, 13, cc3, 1)
	# muzzle flash
	if muzzle_t > 0.0:
		var qm := _proj(_fist_world() + _cfw * 0.8)
		if qm.z > 0.0:
			var mf := muzzle_t / 0.09
			m.draw_circle(Vector2(qm.x, qm.y), 18.0 * mf, Color(1.0, 0.9, 0.5, 0.7))
			m.draw_circle(Vector2(qm.x, qm.y), 8.0 * mf, Color(1, 1, 1, 0.95))
	# reticle
	if state == "climb" or state == "fight":
		var rcol := Color(1, 1, 1, 0.9)
		if guard_on: rcol = Color(0.45, 0.9, 1.0, 0.95)
		if duet_active and duet_stage == "call": rcol = Color(1.0, 0.9, 0.35, 0.95)
		m.draw_arc(Vector2(cx, cy), 13.0 if guard_on else 9.0, 0.0, TAU, 20, rcol, 2.0)
		m.draw_circle(Vector2(cx, cy), 1.8, rcol)
		for k in 4:
			var a := float(k) * PI * 0.5
			var v := Vector2(cos(a), sin(a))
			m.draw_line(Vector2(cx, cy) + v * 12.0, Vector2(cx, cy) + v * 17.0, rcol, 2.0)
		if hit_mark > 0.0:
			var hm := hit_mark / 0.16
			var hc := Color(1.0, 0.85, 0.3, hm)
			for k in 4:
				var a2 := PI * 0.25 + float(k) * PI * 0.5
				var v2 := Vector2(cos(a2), sin(a2))
				m.draw_line(Vector2(cx, cy) + v2 * 7.0, Vector2(cx, cy) + v2 * (13.0 + 6.0 * hm), hc, 2.6)
	# guard shield arcs
	if guard_on:
		for i in 3:
			var ga := 0.36 - 0.08 * float(i)
			m.draw_arc(Vector2(cx, cy), 120.0 + float(i) * 26.0, -0.5, 0.5, 24, Color(0.45, 0.9, 1.0, ga), 3.0)
			m.draw_arc(Vector2(cx, cy), 120.0 + float(i) * 26.0, PI - 0.5, PI + 0.5, 24, Color(0.45, 0.9, 1.0, ga), 3.0)
		_out_text("GUARD", cx, 96.0, 14, Color(0.6, 0.95, 1.0, 0.95), 1)
	# splat overlay
	if splat_t > 0.0:
		var sa := clampf(splat_t / 0.6, 0.0, 1.0)
		for sp2 in _splat_spots:
			var spv: Vector2 = Vector2(float(sp2.x) * R, float(sp2.y) * m.FH)
			_ell(spv, float(sp2.rx), float(sp2.ry), Color(0.36, 0.22, 0.09, 0.62 * sa), float(sp2.rot))
			_ell(spv + Vector2(12.0, 8.0), float(sp2.rx) * 0.45, float(sp2.ry) * 0.5, Color(0.48, 0.3, 0.13, 0.58 * sa), 0.0)
	# hurt vignette
	if hurt_flash > 0.01:
		var ha := clampf(hurt_flash, 0.0, 1.0)
		m.draw_rect(Rect2(0, 0, R, 26), Color(1.0, 0.1, 0.15, 0.5 * ha))
		m.draw_rect(Rect2(0, m.FH - 26, R, 26), Color(1.0, 0.1, 0.15, 0.5 * ha))
		m.draw_rect(Rect2(0, 0, 40, m.FH), Color(1.0, 0.1, 0.15, 0.42 * ha))
		m.draw_rect(Rect2(R - 40, 0, 40, m.FH), Color(1.0, 0.1, 0.15, 0.42 * ha))
	# finish flash + confetti
	if state == "fight" and fight_phase == "finish":
		if fin_t < 0.55:
			m.draw_rect(Rect2(0, 0, R, m.FH), Color(1.0, 0.93, 0.97, 0.85 * (1.0 - fin_t / 0.55)))
		if confetti_t > 0.0:
			for i in 46:
				var px2 := fposmod(float(i) * 97.3 + t * (40.0 + float(i % 5) * 18.0), R + 20.0) - 10.0
				var py2 := fposmod(float(i) * 53.7 + t * (90.0 + float(i % 7) * 26.0), 400.0) - 20.0
				var ccol: Color = [C_PINK, C_CYAN, C_YEL, C_GRN, Color("ffffff")][i % 5]
				_ell(Vector2(px2, py2), 4.0, 2.2, Color(ccol.r, ccol.g, ccol.b, 0.9), t * (2.0 + float(i % 4)) + float(i))
	# duet karaoke card
	if duet_active:
		_draw_duet_card(R)

func _draw_duet_card(R: float) -> void:
	var cx := R * 0.5
	var card := Rect2(cx - 206.0, 172.0, 412.0, 86.0)
	m.draw_rect(card, Color(0.04, 0.03, 0.10, 0.84))
	var border := C_YEL if duet_stage == "call" else C_CYAN
	m.draw_rect(card, border, false, 2.0)
	var title := "SING WITH JEFF!" if duet_stage == "call" else "DUET!"
	_out_text(title, cx, 188.0, 12, border, 1)
	if duet_stage == "call":
		var jt: String = str(duet_data.get("jeff_text", "..."))
		var lines := _wrap_text("JEFF: " + jt, 12, 384.0)
		for li in lines.size():
			_out_text(str(lines[li]), cx, 204.0 + float(li) * 15.0, 12, Color("ffd3ee"), 1)
		var win := duet_call_dur + 1.7
		var frac := clampf(1.0 - duet_t / win, 0.0, 1.0)
		m.draw_rect(Rect2(cx - 190.0, 234.0, 380.0, 6.0), Color(1, 1, 1, 0.16))
		m.draw_rect(Rect2(cx - 190.0, 234.0, 380.0 * frac, 6.0), Color(0.4, 1.0, 0.55) if frac > 0.4 else Color(1.0, 0.85, 0.3))
		_out_text("TAP / E  —  SING IT BACK!", cx, 252.0, 10, Color(1, 1, 1, 0.88), 1)
	else:
		var st: String = str(duet_data.get("suit_text", "LA LA LA!"))
		var lines2 := _wrap_text("SUIT: " + st, 13, 384.0)
		for li in lines2.size():
			_out_text(str(lines2[li]), cx, 212.0 + float(li) * 17.0, 13, Color("bdf3ff"), 1)
		_out_text("PERFECT HARMONY!", cx, 250.0, 11, Color("ffe66b"), 1)

# ---------------------------------------------------------------- HUD
func _tbtn(rect: Rect2, label: String, col: Color, active: bool, icon := "", fs := 11) -> void:
	m.draw_rect(rect, Color(col.r, col.g, col.b, 0.34 if active else 0.0))
	m.draw_rect(rect, Color(0.04, 0.05, 0.12, 0.6) if not active else Color(0, 0, 0, 0.0))
	m.draw_rect(rect, Color(col.r, col.g, col.b, 0.95 if active else 0.55), false, 1.8)
	var cc := Vector2(rect.position.x + rect.size.x * 0.5, rect.position.y + rect.size.y * 0.5)
	if icon == "left":
		m.draw_colored_polygon(PackedVector2Array([cc + Vector2(-10, 0), cc + Vector2(8, -11), cc + Vector2(8, 11)]), Color(1, 1, 1, 0.95))
	elif icon == "right":
		m.draw_colored_polygon(PackedVector2Array([cc + Vector2(10, 0), cc + Vector2(-8, -11), cc + Vector2(-8, 11)]), Color(1, 1, 1, 0.95))
	elif icon == "up":
		m.draw_colored_polygon(PackedVector2Array([cc + Vector2(0, -26), cc + Vector2(-13, -9), cc + Vector2(13, -9)]), Color(1, 1, 1, 0.95))
		_out_text(label, cc.x, cc.y + 18.0, fs, Color(1, 1, 1, 0.95), 1)
	else:
		_out_text(label, cc.x, cc.y + float(fs) * 0.36, fs, Color(1, 1, 1, 0.96), 1)

func _draw_touch_climb(R: float) -> void:
	var cx := R * 0.5
	var fire_on := hold_fire or Input.is_key_pressed(KEY_F) or (Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and not hold_other)
	_tbtn(Rect2(14, 296, 58, 54), "", C_CYAN, hold_left, "left")
	_tbtn(Rect2(80, 296, 58, 54), "", C_CYAN, hold_right, "right")
	_tbtn(Rect2(624, 288, 70, 62), "CLIMB", C_YEL, hold_climb or absf(climb_vel) > 0.2, "up", 10)
	_tbtn(Rect2(702, 296, 60, 54), "FIRE", C_PINK, fire_on)
	if duet_active and duet_stage == "call":
		_tbtn(Rect2(cx - 60, 260, 120, 40), "SING!", C_YEL, true, "", 14)

func _draw_touch_fight(R: float) -> void:
	var cx := R * 0.5
	var fire_on := hold_fire or Input.is_key_pressed(KEY_F) or (Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and not hold_other)
	_tbtn(Rect2(14, 296, 58, 54), "", C_CYAN, hold_left, "left")
	_tbtn(Rect2(80, 296, 58, 54), "", C_CYAN, hold_right, "right")
	_tbtn(Rect2(636, 298, 60, 52), "GUARD", Color("6fe3ff"), guard_on)
	_tbtn(Rect2(636, 248, 60, 42), "DASH", C_YEL, dash_t > 0.0)
	_tbtn(Rect2(702, 298, 58, 52), "FIRE", C_PINK, fire_on)
	if duet_active and duet_stage == "call":
		_tbtn(Rect2(cx - 60, 260, 120, 40), "SING!", C_YEL, true, "", 14)

func draw_hud(R: float) -> void:
	if state == "intro":
		if intro_t > 0.5 and intro_t < int_ilen - 0.8 and not finished:
			m._btn(Rect2(R - 100, 6, 92, 22), "SKIP ▶", Color("636e72", 0.9), Callable(self, "_skip_intro"), 10)
		return
	if finished: return
	var cx := R * 0.5
	var f := ThemeDB.fallback_font
	# --- Jeff HP plaque (top centre): name box + 7-seg digits
	m.draw_rect(Rect2(cx - 132.0, 4.0, 264.0, 38.0), Color(0.03, 0.04, 0.11, 0.8))
	m.draw_rect(Rect2(cx - 132.0, 4.0, 264.0, 38.0), Color(C_PINK, 0.85), false, 1.5)
	m.draw_rect(Rect2(cx - 126.0, 11.0, 52.0, 17.0), Color("2b4cff"))
	_out_text("JEFF", cx - 100.0, 24.0, 12, Color.WHITE, 1)
	_seg7(cx - 46.0, 9.0, 24.0, "%04d" % int(ceil(jeff_hp)), Color("5dff6e") if jflash <= 0.3 else Color("ffffff"), 13.0)
	if jflash > 0.0:
		m.draw_rect(Rect2(cx - 48.0, 7.0, 84.0, 28.0), Color(1, 1, 1, 0.14 * jflash))
	m.draw_string(f, Vector2(cx + 90.0, 29.0), "HP", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(1, 1, 1, 0.62))
	# --- right info box (climb % / cage amps / duel)
	var rb := Rect2(cx + 138.0, 5.0, 72.0, 34.0)
	m.draw_rect(rb, Color(0.03, 0.04, 0.11, 0.78))
	m.draw_rect(rb, Color(1, 1, 1, 0.22), false, 1.0)
	if state == "climb":
		_out_text("CLIMB", cx + 174.0, 17.0, 8, Color(0.7, 0.75, 0.9), 1)
		_out_text("%d%%" % int(round(100.0 * clampf((climb_h - CLIMB_Y0) / (CLIMB_Y1 - CLIMB_Y0), 0.0, 1.0))), cx + 174.0, 34.0, 14, Color("9fe8ff"), 1)
	elif cage_on:
		_out_text("AMPS", cx + 174.0, 17.0, 8, Color(0.7, 0.75, 0.9), 1)
		for i in amps.size():
			m.draw_circle(Vector2(cx + 156.0 + float(i) * 18.0, 27.0), 5.5, C_PINK if amps[i].alive else Color(1, 1, 1, 0.18))
	else:
		_out_text("STAGE", cx + 174.0, 17.0, 8, Color(0.7, 0.75, 0.9), 1)
		_out_text("DUEL", cx + 174.0, 34.0, 14, C_PINK, 1)
	# --- banner
	if banner_t > 0.0 and banner_txt != "":
		var ba := clampf(banner_t / 0.28, 0.0, 1.0)
		_out_text(banner_txt, cx, 100.0, 24, Color(banner_col, ba), 1)
	# --- touch controls (drawn, and handled by handle_touch zones)
	if state == "climb":
		_draw_touch_climb(R)
	else:
		_draw_touch_fight(R)
		# OIL gauge above the right buttons
		m.draw_rect(Rect2(636.0, 222.0, 124.0, 20.0), Color(0.03, 0.04, 0.11, 0.78))
		m.draw_rect(Rect2(638.0, 232.0, 120.0 * clampf(oil / 100.0, 0.0, 1.0), 7.0), Color(0.35, 0.85, 1.0) if oil > DASH_OIL else Color(1.0, 0.6, 0.3))
		_out_text("OIL", 642.0, 231.0, 9, Color(1, 1, 1, 0.95), 0)
	# --- controls hint (first seconds)
	if hint_t > 0.0 and not duet_active:
		var ha2 := clampf(hint_t / 1.0, 0.0, 1.0) * 0.9
		var htxt := "A/D or ◀ ▶: circle  ·  W / SPACE or ▲ hold: rise  ·  click / F / FIRE: shoot Jeff  ·  E or SING: duet" if state == "climb" else "A/D or ◀ ▶: strafe  ·  SPACE or DASH: dash  ·  Q or GUARD: block  ·  click / F / FIRE: shoot  ·  E or SING: duet"
		_out_text(htxt, cx, 284.0, 10, Color(1, 1, 1, ha2), 1)

func hud_hidden() -> bool:
	return state == "intro" and not finished

# ---------------------------------------------------------------- lifecycle
func set_viewports_frozen(on: bool) -> void:
	_frozen = on
	if vp:
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if (on or qa_audio_only) else SubViewport.UPDATE_ALWAYS
	for p in [intro_p, loop_p, vox_p, vox_p2]:
		if p:
			(p as AudioStreamPlayer).stream_paused = on

func on_finish() -> void:
	loop_on = false
	for p in [intro_p, loop_p, vox_p, vox_p2]:
		if p: (p as AudioStreamPlayer).stop()
	if jap: jap.active = false
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED

# ---------------------------------------------------------------- QA hooks (shotter.gd _pillar_run)
func qa_skip(s: float) -> void:
	if state == "intro":
		intro_t = s
		t = s
		if s >= int_ilen:
			_start_climb(true)

func qa_jump(what: String, v: float) -> void:
	if what == "climb":
		if state == "intro" or state != "climb": _start_climb(true)
		climb_h = clampf(v if v > 0.0 else CLIMB_Y0, CLIMB_Y0, CLIMB_Y1 - 0.6)
		duet_h = DUET_H.duplicate()
		duet_i = 0
		while duet_i < 3 and float(duet_h[duet_i]) < climb_h + 1.5:
			duet_i += 1
		th = 0.0; aim_yaw = 0.0; aim_pitch = 0.0
		_flash_v = 0.0; hint_t = 0.0
		jeff_cur = ""
		_jplay("pillar_beckon", 0.2, 1.0, true)
	elif what == "fight":
		if state == "intro" or state != "climb":
			_start_climb(true)
		state = "fight"; phase = "fight"
		_enter_fight()
		fight_phase = "duel"; fight_in = 1.0; fight_t = 2.0; fa = 0.0
		jeff_hp = clampf(v, 1.0, JEFF_MAX)
		cage_done = false; cage_on = false; duet4_done = false; duet4_cd = 0.0
		if cage_node: cage_node.visible = false
		for i in amps.size():
			amps[i].alive = false
			if amp_nodes[i]: (amp_nodes[i] as Node3D).visible = false
		hint_t = 0.0; _flash_v = 0.0
		fight_atk_cd = 1.4
		jeff_cur = ""
		_jplay("pillar_beckon", 0.2, 1.0, true)
	elif what == "finish":
		qa_jump("fight", 1.0)
		_start_finish()

func qa_info() -> String:
	return "anims=%d new=%s suit=%d(%s) aud[%s,%s,%s] duets=%d caps=%d state=%s phase=%s t=%.2f intro=%.2f climb=%.1f jeff=%.0f armor=%.1f" % [
		(jap.get_animation_list().size() if jap else 0), str(["pillar_point", "pillar_beckon", "pillar_clap_sing", "pillar_cast", "pillar_throw", "pillar_stagger", "pillar_defeat", "pillar_shit"].filter(func(x): return _jhas(x))),
		suit_parts.size(), ("glb" if _find_named(suit, "thruster_foot_L") != null else "placeholder"), ("ok" if intro_p.stream else "none"), ("ok" if loop_p.stream else "none"), ("%d" % duets.size()), duets.size(), intro_caps.size(), state, phase, t, intro_t, climb_h, jeff_hp, m.hp]

# ---------------------------------------------------------------- QA bot (shotter.gd: pillar ... bot)
func _bot_aim_at(w: Vector3) -> void:
	var q := _proj(w)
	var cx: float = m._right() * 0.5
	var cy: float = m.FH * 0.5
	if q.z <= 0.0:
		aim_yaw = clampf(aim_yaw + 0.12, -1.15, 1.15)
		return
	var ex := q.x - cx
	var ey := q.y - cy
	aim_yaw = clampf(aim_yaw + ex * 0.0022, -1.15, 1.15)
	aim_pitch = clampf(aim_pitch - ey * 0.0022, -0.85, 0.95)

func bot_step(dt: float) -> void:
	_bot_t += dt
	if state == "intro":
		if qa_bot_skip and intro_t > 2.2: _skip_intro()
		return
	if state == "climb":
		hold_climb = true
		var kr := true; var kl := false
		if beam_on:
			var r := wrapf(beam_ang - th, -PI, PI)
			if absf(r) < 1.35:
				kr = r < 0.0; kl = r >= 0.0
		for b in bolts:
			if b.get("drop", false) and not b.get("lob", false):
				var d := wrapf(th - float(b.ang), -PI, PI)
				var tleft: float = (float(b.pos.y) - float(b.y_imp)) / 14.0
				if absf(d) < 0.55 and tleft < 1.1 and absf(climb_h - float(b.y_imp)) < 6.0:
					kl = d > 0.0; kr = d < 0.0
		hold_left = kl; hold_right = kr
		hold_fire = true; hold_guard = false
		hold_other = hold_left or hold_right or hold_climb
		if duet_active and duet_stage == "call" and duet_t > 0.3: _do_sing()
		return
	# fight
	hold_climb = false
	if duet_active and duet_stage == "call" and duet_t > 0.3: _do_sing()
	_bot_dodge_t -= dt
	if _bot_dodge_t <= 0.0:
		_bot_dodge_dir = -_bot_dodge_dir
		_bot_dodge_t = 1.0
	var dir := _bot_dodge_dir
	for b in bolts:
		if b.kind != "lob":
			var dist: float = float(b.pos.distance_to(_cpos))
			if dist < 4.4 and dist > 0.2:
				if oil >= DASH_OIL and dash_cd <= 0.0 and invuln <= 0.0:
					_want_dash = true
				dir = -_bot_dodge_dir
				_bot_dodge_dir = dir; _bot_dodge_t = 0.5
				break
	hold_left = dir < 0.0
	hold_right = dir > 0.0
	hold_guard = bass_on
	hold_fire = true
	hold_other = hold_left or hold_right or hold_guard
	var ai := -1
	for i in amps.size():
		if amps[i].alive: ai = i; break
	if cage_on and ai >= 0:
		_bot_aim_at((AMP_POS[ai] as Vector3) + Vector3(0, 1.85, 0))
	else:
		aim_yaw = lerpf(aim_yaw, 0.0, 0.5)
		aim_pitch = lerpf(aim_pitch, 0.0, 0.5)
