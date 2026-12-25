extends Node
# Pre-boss "National Anthem" test level (reuses the boss fight's hall, floating stage and giant screen; no Jeff/Patrick).
# 5..0 countdown on the big screen -> announcer -> Trump sings the anthem -> the shooter grazes his ear
# (he snaps his look to his right for a second and flips off that way) -> "FIND THE SHOOTER" blinks; the shooter
# (random crowd seat, hidden until the ear shot, no location marker) must be found by dragging to look around the
# stands and tapping him while Trump keeps singing (no pause):
#   * killed: Trump sings the rest of the song, says "Make America great again and fuck the fake news!", waves twice,
#     stumbles face-first into a hovering helicopter (only his feet show), which lifts off the top of the screen; level ends.
#   * not found in FIND_TIME: the shooter's next shot takes his face off -> head burst, body topples -> level ends.
# Trump's model/animations: art/trump_anthem.glb, baked by tools/trump_anthem/bake_trump_anthem.py from build_trump.py.
# QA: shotter.gd "anthem" mode (see _anthem_run there).
# Shared hall geometry: scripts/boss_hall.gd (reads B.* constants below, like boss.gd).

var m                                   # main.gd
var first_person := true                # main.gd reads this: the hero is the camera, its model viewports stop rendering
const U := 62.0
const VS := 2.0
const FOOT_Y := 168.0
const FP_FOV := 26.0
const BOSS_S := 2.8                    # giants on the stage, as in the boss fight
const DECK := 10.0
const EDGE := 13.0
const ROW0 := 2.0
const ROW_P := 0.95
const ROW_RISE := 0.62
const ROWS := 21
const UP_GAP := 3.0
const UP_ROWS := 14
const UP_RISE := 0.74
const UP_STEP := 1.6
const HERO_ROW := 17
const EYE_Z := EDGE + ROW0 + (HERO_ROW - 1) * ROW_P - 0.3
const SEAT_EYE := 1.1
const EYE := (HERO_ROW - 1) * ROW_RISE + SEAT_EYE
const KH := 0.0038
const LOOK_UP := 3.0
const RET_DOWN := 5.5
const SEAT_TOP := 0.85
const FP_YC := 272.0
const LOOK_MAX := 20.0
const LOOK_DRAG := 80.0
const LOOK_DOWN := 20.0
const LOOK_SENS := 0.25
const YAW_MAX := 100.0
const BEAT := 0.42
const STAGE_X := 10.0
const STAGE_BACK := -7.0
const PROS_TOP := DECK + 24.0
const CLOSE_FOV := 26.0
# close-up framing on the big screen (2026-12-21, user: "Still way too small. You don't get the point of a big screen"): the
# head fills the screen. CLOSE_SPAN = metres of the giant shown top to bottom (the head, hair top to chin, is about 0.9 of
# that at 1.0, so 1.2 gives a head ~75% of the screen's height, centred; looking up at it is the point of a big screen).
# (Before: 5.45 / 1.35, a small head kept inside the seat's default window band at the bottom of the screen.)
var SCR_RAISE := 2.2                 # m the big screen sits higher than the boss level's, so its lower edge clears his head from the seat
const CLOSE_SPAN := 1.2
const CLOSE_AIM_UP := 0.0
const HallScript := preload("res://scripts/boss_hall.gd")
const ChopperScript := preload("res://scripts/chopper.gd")

# level timing (the song .wav carries the ear gunshot at 17.443 s and "Fuck you! You missed!" 18.8-21.4 s)
const T_INTRO := 5.0
const EAR_T := 17.443
const SONG_END := 78.70
const FIND_TIME := 12.0                # the shooter's second (face) shot if not found in time
const TRUMP_Z := 6.0
const TRUMP_POS := Vector3(0.0, DECK, TRUMP_Z)
const HEAD_UP := 1.80 * BOSS_S
const STUMBLE_YAW := -0.32             # he turns ~18 deg to his right as he staggers back-right into the helicopter cabin
const CHOP_HOVER := 1.35               # chopper hovers this far above the platform: its cabin floor catches his falling back
const CHOP_Y := DECK + CHOP_HOVER - 0.07
const CHOP_POS := Vector3(1.79, CHOP_Y, 0.59)  # rear-facing Marine-One-style transport helicopter behind-right of Trump, hovering above the deck
const STUMBLE_RUN := 1.35              # backwards distance of the 3 lurching steps before the trip
const STUMBLE_SLIDE := 0.50            # extra slip during the backward fall
const STUMBLE_CONTACT_T := 2.10        # when his back reaches the raised cabin floor lip (root rises with it from here)
const STUMBLE_TRIP_T := 1.50
const STUMBLE_HIT_T := 2.38
const SHOOTER_POS := Vector3(-18.81, 7.44, 18.52)  # in the left aisle of the stands, row 13
const GLINT_R := 40.0

const EAR_NODES := ["EarWound", "EarClot", "EarStreak1", "EarStreak2", "EarStreak3", "EarStreak4", "EarSuitStain", "EarSuitStain2"]
const NECK_NODES := ["NeckStump", "NeckCore", "NeckChunk_0", "NeckChunk_1", "NeckChunk_2", "NeckChunk_3", "NeckChunk_4", "NeckChunk_5"]
const HEAD_NODES := ["head", "TrumpHair", "brow_L", "brow_R", "lash_L", "lash_R", "llash_L", "llash_R",
	"eye_white_L", "eye_iris_L", "eye_pupil_L", "eye_glint_L", "eye_white_R", "eye_iris_R", "eye_pupil_R", "eye_glint_R",
	"teeth_upper", "teeth_lower", "tongue", "MouthBag"]

# B.* fields boss_hall.gd reads
var close_vp: SubViewport               # 2D canvas viewport bound to the stage screen's feed uniform
var J := {}
var P := {}

var vp: SubViewport
var cam: Camera3D
var face_vp: SubViewport
var face_cam: Camera3D
var screen_vp: SubViewport
var screen_draw
var hall
var fp_f := 1.0
var fp_back := 3.5
var plane_up := 0.27
var look := 0.0
var look_yaw := 0.0
var _frozen := false
var _resized := Vector2i.ZERO
var hall_t := 0.0

var trump: Node3D
var ap: AnimationPlayer
var mode := "intro"
var tl := 0.0
var song_t := 0.0
var find_t := 0.0
var ear_done := false
var shooter_dead := false
var dead := false
var finished := false
var msg_on := false
var find_msg_t := -1.0
var down_t := -1.0
var _last_num := -1
var _clip_len := {}
var _intro_bip := -1

# audio
var song_p: AudioStreamPlayer
var bed_p: AudioStreamPlayer
var ann_p: AudioStreamPlayer
var thanks_p: AudioStreamPlayer
var gun_p: AudioStreamPlayer
var anthem_bed_p: AudioStreamPlayer     # full instrumental of the anthem under his singing
var crowd_p: AudioStreamPlayer          # cheering + booing (and murmur) under the announcer
var ann_dur := 8.6
var thanks_len := 3.66
var wave_len := 5.458

# shooter
var shooter: Node3D
var shooter_glint: MeshInstance3D
var shooter_rifle: MeshInstance3D
var shooter_arm: MeshInstance3D
var shooter_fall := 0.0
var shooter_glint_pos := Vector3.ZERO
var shooter_pos := SHOOTER_POS          # random crowd seat each run (see _pick_shooter_spot)

# chopper
var chopper: Node3D
var rotor: Node3D
var tail_rotor: Node3D
var chop_visible_t := 0.0
var lift_vel := 0.0
var lift_t := 0.0
var lift_off := Vector3.ZERO
var lift_home_y := CHOP_Y

# gore / ear blood: beads oozing from the ear down the suit surface (flow_mm) into a growing pool on the deck under
# him (blood_mm), the pool he slips on in the stumble
var gore: Array = []
var blood_mm: MultiMesh               # flattened puddle blobs of the pool under his feet
var blood_mmi: MultiMeshInstance3D
var flow_mm: MultiMesh                # rivulet beads running from the ear down the front/right of his suit to the shoes
var flow_mmi: MultiMeshInstance3D
const BLOOD_MAX := 64
const FLOW_MAX := 220
const FLOW_RATE := 13.0               # beads spawned per second at the ear (smaller, denser stream)
const FLOW_SPEED := 1.35              # world metres per second down the suit path
# path in trump-local units (x right, y up, z front; surface probed on the current suit body, ~0.014 local proud of the cloth):
# ear wound -> lobe -> neck -> collar -> shirt/lapel -> chest -> belly -> jacket hem -> drop to trouser leg -> shoe -> deck
const BLOOD_PATH := [
	Vector3(0.086, 1.775, 0.040), Vector3(0.085, 1.735, 0.040), Vector3(0.078, 1.700, 0.068),
	Vector3(0.064, 1.668, 0.082), Vector3(0.062, 1.642, 0.096), Vector3(0.078, 1.620, 0.112),
	Vector3(0.098, 1.600, 0.132), Vector3(0.104, 1.565, 0.145), Vector3(0.106, 1.500, 0.169),
	Vector3(0.108, 1.440, 0.174), Vector3(0.108, 1.360, 0.179), Vector3(0.108, 1.280, 0.196),
	Vector3(0.108, 1.200, 0.217), Vector3(0.108, 1.100, 0.240), Vector3(0.108, 1.000, 0.269),
	Vector3(0.108, 0.930, 0.283), Vector3(0.108, 0.870, 0.280), Vector3(0.108, 0.810, 0.258),
	Vector3(0.108, 0.775, 0.214), Vector3(0.108, 0.755, 0.146), Vector3(0.108, 0.735, 0.145),
	Vector3(0.108, 0.690, 0.144), Vector3(0.108, 0.600, 0.137), Vector3(0.108, 0.500, 0.124),
	Vector3(0.108, 0.400, 0.113), Vector3(0.108, 0.300, 0.107), Vector3(0.108, 0.200, 0.102),
	Vector3(0.108, 0.120, 0.097), Vector3(0.108, 0.090, 0.117), Vector3(0.108, 0.060, 0.214),
	Vector3(0.108, 0.030, 0.246), Vector3(0.108, 0.004, 0.238),
]
var blood_path_s := PackedFloat32Array()
var blood_path_len := 0.0
var flow_beads: Array = []
var flow_cd := 0.0
var pool_progress := 0.0              # 0..BLOOD_MAX puddle blobs (grows through the 62 s of singing -> full pool)
var pool_specs: Array = []
var splash_mm: MultiMesh               # blood kicked up from the pool at his feet when he slips/stumbles
var splash_mmi: MultiMeshInstance3D
var splash_fx: Array = []
var splash_step := 0
const SPLASH_MAX := 140
var bleed_t := 0.0                     # seconds since the ear shot (drives the growing wobble)
var gore_mats: Array = []
var gore_blobs: Array = []              # lumpy tissue/blood cloud+chunk meshes for the head burst
var gore_shards: Array = []             # jagged bone/skull/hair shard meshes
var gore_light: OmniLight3D
var gore_light_e := 0.0
# face animation (blend-shape weights) comes from data/data_anthem_face.json instead of GLB morph tracks:
# in GL Compatibility every morph target of a surface is evaluated in the vertex shader, so the pruned GLB's split
# meshes only carry the shapes that really move them and the weights are set per frame here
var face_data := {}
var face_mesh := {}
var face_cur := {}
var _face_clip := ""
var _idle_seek_t := 0.0               # stand-idle seek accumulator (seeking the 99-bone rig costs ~2.5 ms/frame)
# skeleton helpers for the blood-loss knee buckle + keeping the blood stream glued to the suit surface
var skel: Skeleton3D
var hips_idx := -1
var leg_idx := {}
var leg_rest := {}
var skin_idx := {}
var skin_inv := {}
var hips_base := Vector3.ZERO
var knee_a := 0.0                   # current knee half-bend (rad) from blood-loss buckling (0 when standing)
const LEG_LEN := 0.8703             # thigh (0.4203) + shin (0.4501) local lengths; leg shortening at bend a is LEG_LEN*(1-cos a)

func _ready() -> void:
	vp = SubViewport.new()
	vp.transparent_bg = false
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.world_3d = World3D.new()
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if qa_audio_only else SubViewport.UPDATE_ALWAYS
	add_child(vp)
	cam = Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.fov = FP_FOV
	cam.near = 0.1
	fp_f = m.FH * 0.5 / tan(deg_to_rad(FP_FOV * 0.5))
	fp_back = KH * fp_f
	plane_up = fp_back * tan(deg_to_rad(LOOK_UP - RET_DOWN))
	vp.add_child(cam)
	var sun := DirectionalLight3D.new(); sun.light_energy = 1.15; sun.rotation_degrees = Vector3(-32, 22, 0); sun.light_cull_mask = 1; vp.add_child(sun)
	var rim := DirectionalLight3D.new(); rim.light_energy = 0.65; rim.light_color = Color("ff9be4"); rim.rotation_degrees = Vector3(-18, -150, 0); rim.light_cull_mask = 1; vp.add_child(rim)
	var fill := DirectionalLight3D.new(); fill.light_energy = 0.45; fill.light_color = Color("ffe9d2"); fill.rotation_degrees = Vector3(-10, 0, 0); fill.light_cull_mask = 1; vp.add_child(fill)
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color("07030b")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("c9b3ff"); env.ambient_light_energy = 0.35
	env.fog_enabled = true; env.fog_light_color = Color("2a1438"); env.fog_density = 0.006
	var we := WorldEnvironment.new(); we.environment = env; vp.add_child(we)
	# the big screen's feed: a 2D canvas viewport (timer / title / live close-up + messages)
	# big screen: 2D canvas at 640x360 logical coords (ScreenDraw) rasterised at 1280x720, and a 1024x576 close-up feed
	# (was 640x360 / 480x270 -> the LED wall read blocky on the 28 m quad; 2026-12-18 quality pass)
	screen_vp = SubViewport.new(); screen_vp.size = Vector2i(1280, 720); screen_vp.size_2d_override = Vector2i(640, 360); screen_vp.size_2d_override_stretch = true
	screen_vp.transparent_bg = true
	screen_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if qa_audio_only else SubViewport.UPDATE_ALWAYS
	add_child(screen_vp)
	screen_draw = ScreenDraw.new(); screen_draw.a = self; screen_vp.add_child(screen_draw)
	close_vp = screen_vp
	# live close-up camera on the screen
	face_vp = SubViewport.new(); face_vp.size = Vector2i(1024, 576); face_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	face_vp.world_3d = vp.world_3d
	add_child(face_vp)
	face_cam = Camera3D.new(); face_cam.fov = CLOSE_FOV; face_cam.cull_mask = 1; face_cam.near = 0.1
	var fenv := Environment.new(); fenv.background_mode = Environment.BG_COLOR; fenv.background_color = Color("170822")
	# 2026-12-18 close-up tone: the feed ran a FILMIC tonemap at exposure 0.82 and a lavender ambient (b49be8, 0.26) on
	# top of the three white/warm stage lights; that lifted the skin's green/blue and washed the face out (screen
	# skin median 205,163,127 vs the model's D49B7A = 212,155,122 albedo; saturation .375 vs .425). Linear tonemap at
	# exposure 1.0 with a warm-neutral ambient keeps the feed at the authored colour (median ~209,154,112, sat ~.44).
	# Only the close-up camera's environment changes: the stage view, lights and the boss hall screen are untouched.
	fenv.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; fenv.ambient_light_color = Color("f5d9c4"); fenv.ambient_light_energy = 0.20
	fenv.tonemap_mode = Environment.TONE_MAPPER_LINEAR; fenv.tonemap_exposure = 1.0
	face_cam.environment = fenv
	face_vp.add_child(face_cam)
	# the hall, floating stage and screen (boss_hall.gd, unchanged)
	hall = HallScript.new(); hall.crowd_lite = true; hall.build(vp, self)
	# the boss fight's follow spots (all aimed at "J"+"P" = Trump here, two white rear cones on top of each other) blow
	# out the singer and wash the screen: off in the anthem level, Trump keeps the three soft directional lights above
	for sp in hall.spots:
		if sp.get("piv") != null: (sp.piv as Node3D).visible = false
		if sp.get("light") != null:
			(sp.light as SpotLight3D).light_energy = 0.0
			(sp.light as SpotLight3D).visible = false      # hidden too: zero-energy visible lights still cost work per frame
	hall.spots.clear()                                      # and stop _spots_tick() moving the dead cones every frame
	# Trump
	_setup_audio()
	trump = (ResourceLoader.load("res://art/trump_anthem.glb") as PackedScene).instantiate()
	vp.add_child(trump)
	trump.scale = Vector3.ONE * BOSS_S
	trump.position = TRUMP_POS
	ap = trump.find_children("*", "AnimationPlayer", true, false)[0]
	# animation is driven only by our own seek() calls (manual): lets the blood-loss wobble add knee poses on top
	ap.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	skel = trump.find_children("*", "Skeleton3D", true, false)[0]
	_skel_init()
	for nm in ap.get_animation_list(): _clip_len[nm] = ap.get_animation(nm).length
	thanks_len = float(_clip_len.get("thanks", 3.66))
	wave_len = float(_clip_len.get("wave", 5.458))
	J = {"node": trump, "h": 1.9, "who": "jeff"}
	P = J
	_load_face()
	_hide(EAR_NODES, true); _hide(NECK_NODES, true)
	_build_chopper(); _build_shooter(); _init_gore()
	_restart()

var _jaw_bi := -1
var _jaw_rest := Quaternion.IDENTITY
var _brow_l_bi := -1
var _brow_r_bi := -1
var _brow_l_pos := Vector3.ZERO
var _brow_r_pos := Vector3.ZERO

func _load_face() -> void:
	var f := FileAccess.open("res://data/data_anthem_face.json", FileAccess.READ)
	if f == null: return
	var j = JSON.parse_string(f.get_as_text())
	if typeof(j) != TYPE_DICTIONARY: return
	face_data = j
	var keys: Array = face_data.get("sing", {}).get("keys", [])
	var meshes := trump.find_children("*", "MeshInstance3D", true, false)
	for mm in meshes:
		var mi: MeshInstance3D = mm
		if mi.mesh == null or mi.mesh.get_blend_shape_count() == 0: continue
		for si in mi.mesh.get_blend_shape_count():
			var nm: String = String(mi.mesh.get_blend_shape_name(si))
			if not face_mesh.has(nm): face_mesh[nm] = []
			face_mesh[nm].append([mi, si])
	if skel != null:
		_jaw_bi = skel.find_bone("jaw")
		if _jaw_bi >= 0: _jaw_rest = skel.get_bone_rest(_jaw_bi).basis.get_rotation_quaternion()
		_brow_l_bi = skel.find_bone("brow.L")
		if _brow_l_bi >= 0: _brow_l_pos = skel.get_bone_rest(_brow_l_bi).origin
		_brow_r_bi = skel.find_bone("brow.R")
		if _brow_r_bi >= 0: _brow_r_pos = skel.get_bone_rest(_brow_r_bi).origin
	var miss: Array = []
	for k in keys:
		if not face_mesh.has(String(k)): miss.append(k)
	print("anthem: face keys %d meshes %d missing %s" % [keys.size(), meshes.size(), miss])

func _apply_face(clip: String, t: float) -> void:
	if face_data.is_empty(): return
	var d = face_data.get(clip)
	if d == null: return
	var frames: Array = d.frames
	var n := frames.size()
	if n == 0: return
	var ft := clampf(t * float(d.fps), 0.0, float(n - 1))
	var f0 := int(floor(ft)); var f1 := mini(f0 + 1, n - 1); var u := ft - float(f0)
	if _face_clip != clip:
		_face_clip = clip; face_cur.clear()
	var keys: Array = d.keys
	var r0: Array = frames[f0]; var r1: Array = frames[f1]
	var vals := {}
	for i in keys.size():
		var k := String(keys[i])
		var v := float(r0[i]) + (float(r1[i]) - float(r0[i])) * u
		vals[k] = v
		var lv: float = float(face_cur.get(k, -999.0))
		if absf(v - lv) > 0.003 or lv < -900.0:
			face_cur[k] = v
			var tgt: Array = face_mesh.get(k, [])
			for e in tgt:
				(e[0] as MeshInstance3D).set_blend_shape_value(int(e[1]), v)
	# Drive jaw bone cleanly with open visemes so lower teeth & tongue drop open instead of staying clenched
	if skel != null and _jaw_bi >= 0:
		var jw := maxf(maxf(float(vals.get("jawOpen", 0.0)), 0.85 * float(vals.get("viseme_AA", 0.0))),
				maxf(0.55 * float(vals.get("viseme_O", 0.0)), 0.40 * float(vals.get("viseme_E", 0.0))))
		skel.set_bone_pose_rotation(_jaw_bi, (_jaw_rest * Quaternion(Vector3.RIGHT, deg_to_rad(13.5 * clampf(jw, 0.0, 1.0)))).normalized())
	# Keep bone-driven eyebrows flush with forehead morphs
	if skel != null and _brow_l_bi >= 0:
		var dy_l := (0.006 * float(vals.get("browInnerUp", 0.0)) + 0.005 * float(vals.get("browOuterUpLeft", 0.0)) - 0.008 * float(vals.get("browDownLeft", 0.0)))
		skel.set_bone_pose_position(_brow_l_bi, _brow_l_pos + Vector3(0.0, dy_l, 0.0))
	if skel != null and _brow_r_bi >= 0:
		var dy_r := (0.006 * float(vals.get("browInnerUp", 0.0)) + 0.005 * float(vals.get("browOuterUpRight", 0.0)) - 0.008 * float(vals.get("browDownRight", 0.0)))
		skel.set_bone_pose_position(_brow_r_bi, _brow_r_pos + Vector3(0.0, dy_r, 0.0))

func _restart() -> void:
	mode = "intro"; tl = 0.0; song_t = 0.0; find_t = 0.0; ear_done = false
	shooter_dead = false; dead = false; finished = false; msg_on = false; find_msg_t = -1.0; down_t = -1.0
	_last_num = -1; look = 0.0; look_yaw = 0.0; hall_t = 0.0; _intro_bip = -1
	_idle_seek_t = 0.0
	bleed_t = 0.0; splash_fx.clear(); splash_step = 0
	_reset_hips()
	trump.position = TRUMP_POS; trump.rotation = Vector3.ZERO
	chopper.visible = false; chopper.position = CHOP_POS; chopper.rotation = Vector3(0.0, PI + STUMBLE_YAW, 0.0)
	chop_visible_t = 0.0; lift_vel = 0.0; lift_t = 0.0
	if bed_p: bed_p.stop(); bed_p.stream_paused = false
	if anthem_bed_p: anthem_bed_p.stop(); anthem_bed_p.stream_paused = false
	if crowd_p: crowd_p.stop(); crowd_p.stream_paused = false
	_place_shooter()
	_hide(EAR_NODES, true); _hide(NECK_NODES, true); _hide(HEAD_NODES, false)
	_clear_fx()
	_set_clip("stand", 0.0)
	_face_clip = ""
	_apply_face("stand", 0.0)

func _setup_audio() -> void:
	# the sung vocal (and the announcer) belong on the Vox bus: sound.gd's boss-song mix puts the band on Music and
	# sidechain-ducks + tone-carves Music under Vox/SFX; the vocal was on Music before, so Wren's mix crushed it.
	# The anthem instrumental bed stays on Music (ducked under the vocal), and the real crowd bed rides Vox so the
	# announcer sidechain cannot duck the cheer/boo away. The old anthem prelude was removed: no instruments before
	# he sings (user, 2026-12-17).
	# The anthem uses its own clean AnthemVox/AnthemMusic buses (sound.gd; same music-slider volume, straight to
	# Master): the boss-song mix on Music/Vox sidechain-ducks and tone-carves, which crushed the sung anthem/announcer.
	song_p = AudioStreamPlayer.new(); song_p.stream = load("res://audio/anthem/song.wav"); song_p.bus = "AnthemVox"; song_p.volume_db = -4.0; add_child(song_p)
	bed_p = AudioStreamPlayer.new(); bed_p.stream = load("res://audio/anthem/prelude.wav"); bed_p.bus = "AnthemMusic"; bed_p.volume_db = -60.0; add_child(bed_p)
	anthem_bed_p = AudioStreamPlayer.new(); anthem_bed_p.stream = load("res://audio/anthem/anthem_bed.ogg"); anthem_bed_p.bus = "AnthemMusic"; anthem_bed_p.volume_db = -3.0; add_child(anthem_bed_p)
	crowd_p = AudioStreamPlayer.new(); crowd_p.stream = load("res://audio/anthem/cheerboo.ogg"); crowd_p.bus = "AnthemVox"; crowd_p.volume_db = -1.5; add_child(crowd_p)
	ann_p = AudioStreamPlayer.new(); ann_p.stream = load("res://audio/anthem/announce.wav"); ann_p.bus = "AnthemVox"; ann_p.volume_db = -3.0; add_child(ann_p)
	thanks_p = AudioStreamPlayer.new(); thanks_p.stream = load("res://audio/anthem/thanks.wav"); thanks_p.bus = "AnthemVox"; thanks_p.volume_db = -3.0; add_child(thanks_p)
	gun_p = AudioStreamPlayer.new(); gun_p.stream = load("res://audio/anthem/gunshot.wav"); gun_p.bus = "SFX"; gun_p.volume_db = 2.0; add_child(gun_p)
	if ann_p.stream is AudioStreamWAV:
		ann_dur = (ann_p.stream as AudioStreamWAV).get_length()
	ann_dur = maxf(ann_dur, 1.0)

func _set_clip(nm: String, at := 0.0) -> void:
	if qa_audio_only: return
	if ap == null or not ap.has_animation(nm): return
	ap.play(nm)
	ap.speed_scale = 0.0
	ap.seek(clampf(at, 0.0, float(_clip_len.get(nm, 1.0))), true)

func _hide(names: Array, hidden: bool) -> void:
	# the pruned GLB splits every mesh primitive into its own node named <object>_<prim>_<material> (e.g. head_0_skin,
	# EarWound_0_anthem_blood_bright), so match by name prefix
	if trump == null: return
	var all := trump.find_children("*", "Node3D", true, false)
	for nm in names:
		var key := String(nm)
		for n in all:
			if not (n is Node3D): continue
			var nn := String((n as Node).name)
			if nn == key or nn.begins_with(key + "_"):
				(n as Node3D).visible = not hidden

func _stop_audio() -> void:
	for p in [song_p, bed_p, ann_p, thanks_p, gun_p, anthem_bed_p, crowd_p]:
		if p: (p as AudioStreamPlayer).stop()

# ---------------------------------------------------------------- camera (same seat view as the boss fight)
func look_by(rel: Vector2) -> void:
	look_yaw = clampf(look_yaw - rel.x * LOOK_SENS, -YAW_MAX, YAW_MAX)
	look = clampf(look - rel.y * LOOK_SENS, -LOOK_DOWN, LOOK_MAX)
func _core() -> Vector2:
	return m.player + Vector2(0, 4)
func _hov() -> float:
	return hall.hover if hall else 0.0
func _fp_plane(p: Vector2) -> Vector3:
	return Vector3((p.x - m._right() * 0.5) * KH, EYE + plane_up + (FP_YC - p.y) * KH - _hov(), EYE_Z - fp_back)
func _fp_cam() -> void:
	var e := _fp_plane(_core()) + Vector3(0, -plane_up, fp_back)
	var d := Vector3(e.x * 0.35, EYE - _hov() + EYE_Z * tan(deg_to_rad(LOOK_UP)), 0.0) - e
	var hz := Vector2(d.x, d.z).length()
	var pt := atan2(d.y, hz) + deg_to_rad(look)
	var dir := Vector3(d.x / hz * cos(pt), sin(pt), d.z / hz * cos(pt)).rotated(Vector3.UP, deg_to_rad(look_yaw))
	if cam.is_inside_tree(): cam.look_at_from_position(e, e + dir * 10.0, Vector3.UP)
	else: cam.position = e
func _pj(w: Vector3) -> Vector3:
	var d := (w - cam.position).dot(-cam.transform.basis.z)
	if d < 0.2: return Vector3.ZERO
	var sp := cam.unproject_position(w) / VS
	return Vector3(sp.x, sp.y, fp_f / (U * d))
func _resize() -> void:
	var sz := Vector2i(int(m._right() * VS), int(m.FH * VS))
	if vp.size != sz:
		vp.size = sz
		_resized = sz

# ---------------------------------------------------------------- tick
var qa_speed := 1.0
var qa_anim := 0
var qa_noface := false
var qa_freeze := false
var qa_audio_only := OS.get_environment("ANTHEM_AUDIO_ONLY") == "1"   # MovieMaker audio pass: skip drawing
func tick(dt: float) -> void:
	if qa_speed != 1.0: dt *= qa_speed
	_resize()
	if qa_audio_only:
		if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if face_vp: face_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if screen_vp: screen_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	hall_t += dt
	match mode:
		"intro":
			tl += dt
			if tl >= T_INTRO:
				mode = "announce"; tl = 0.0
				ann_p.play()
				crowd_p.play(0.0)
		"announce":
			tl += dt
			if tl >= ann_dur - 0.05:
				_start_song()
		"sing":
			_sing_tick(dt)
		"dead":
			_death_tick(dt)
		"thanks":
			tl += dt
			if not qa_audio_only: ap.seek(minf(tl, thanks_len), true)
			if tl >= thanks_len + 0.35: _start_wave()
		"wave":
			tl += dt
			if not qa_audio_only: ap.seek(minf(tl, wave_len), true)
			# the helicopter descends in front of the stage while he waves
			var u := clampf(tl / maxf(0.5, wave_len - 0.6), 0.0, 1.0)
			chopper.visible = true
			chopper.position = Vector3(CHOP_POS.x, CHOP_POS.y + 11.0 * pow(1.0 - u, 2.0), CHOP_POS.z)
			if tl >= wave_len + 0.15: _start_stumble()
		"stumble":
			_stumble_tick(dt)
		"lift":
			_lift_tick(dt)
	if not qa_audio_only:
		if mode in ["sing", "thanks", "wave"]:
			_apply_sway()
		match mode:
			"intro", "announce": _apply_face("stand", fposmod(tl, 2.0))
			"sing": _apply_face("sing", song_t)
			"thanks": _apply_face("thanks", tl)
			"wave": _apply_face("wave", tl)
			"stumble": _apply_face("stumble", tl)
			"lift": _apply_face("stumble", 999.0)
			"dead": _apply_face("death", tl)
	plane_up = fp_back * tan(deg_to_rad(LOOK_UP + look - RET_DOWN))
	_fp_cam()
	if qa_audio_only:
		hall.hover = 0.12 * sin(hall_t * TAU / 4.6)   # _fp_cam and the camera only need the hover amount
	else:
		hall.tick(hall_t)
	if not qa_audio_only and not qa_freeze and (mode == "intro" or mode == "announce"):
		# play the baked 2 s `stand` idle loop during the 5 s countdown + announcer (in sync with the face JSON
		# which already uses fposmod(tl, 2.0)); before this it was only seeked under the qa_anim test flag, so the
		# body stood frozen at stand frame 0 for the whole intro/announce. Seeking the 99-bone rig costs ~2.5 ms
		# per call, so the subtle idle is sampled at ~12 Hz instead of every frame (intro 160 -> ~400 fps).
		_idle_seek_t += dt
		if _idle_seek_t >= 0.084:
			_idle_seek_t = 0.0
			ap.seek(fposmod(tl, 2.0), true)
	if qa_anim == 1:
		ap.seek(fposmod(hall_t, 2.0), true)
	# the close-up feed only needs rendering while the screen is showing it
	var want_face := (mode in ["sing", "thanks", "wave"]) and not _frozen and not qa_noface and not qa_audio_only
	var fmode := SubViewport.UPDATE_ALWAYS if want_face else SubViewport.UPDATE_DISABLED
	if face_vp.render_target_update_mode != fmode: face_vp.render_target_update_mode = fmode
	if not qa_audio_only:
		_update_face_cam(dt)
	_shooter_tick(dt)
	_drops_tick(dt)
	if not qa_audio_only:
		_splash_tick(dt)
		_gore_tick(dt)
		_chopper_tick(dt)
		if screen_draw: screen_draw.queue_redraw()
	elif not gore.is_empty():
		gore.clear()

func _start_song() -> void:
	mode = "sing"; song_t = 0.0; find_t = 0.0; ear_done = false
	if bed_p: bed_p.stop()
	if crowd_p: crowd_p.stop()
	anthem_bed_p.play(0.0)
	song_p.play(0.0)
	_set_clip("sing", 0.0)
	m.snd.sfx("power", 0.5)

func _sing_tick(dt: float) -> void:
	# the anthem plays straight through: the shooter hunt runs on top of it (no pause, no hold)
	song_t += dt
	if not qa_freeze and not qa_audio_only: ap.seek(minf(song_t, float(_clip_len.get("sing", 79.0))), true)
	if not ear_done and song_t >= EAR_T:
		_ear_event()
	if ear_done and not shooter_dead and not dead:
		find_t += dt
		if find_t >= FIND_TIME:
			_face_death(); return
	if not dead and song_t >= SONG_END:
		_start_thanks(); return
	if ear_done and not dead and not shooter_dead:
		msg_on = (find_t >= 0.12 and find_t < 0.62) or (find_t >= 0.94 and find_t < 1.44)
	else:
		msg_on = false

func _skel_init() -> void:
	hips_idx = -1; leg_idx.clear(); leg_rest.clear(); skin_idx.clear(); skin_inv.clear()
	if skel == null: return
	for nm in ["hips", "head", "chest", "spine", "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]:
		var i := skel.find_bone(nm)
		if i < 0: continue
		skin_idx[nm] = i
		skin_inv[nm] = skel.get_bone_global_rest(i).affine_inverse()
		if nm == "hips":
			hips_idx = i
			hips_base = skel.get_bone_pose_position(i)
		if nm in ["thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]:
			leg_idx[nm] = i
			leg_rest[nm] = skel.get_bone_global_rest(i).basis

func _reset_hips() -> void:
	# the clips do not key the hips translation, so our knee-buckle drop would otherwise stick (and accumulate)
	knee_a = 0.0
	if skel != null and hips_idx >= 0: skel.set_bone_pose_position(hips_idx, hips_base)

func _knee_buckle() -> void:
	# blood loss makes his knees give: both knees bend (thigh -a, shin +2a, foot -a keeps the soles flat) while the
	# hips drop by the leg shortening; the dips get deeper and more frequent as the song goes on
	if skel == null or leg_idx.is_empty(): return
	var w := smoothstep(1.0, 50.0, bleed_t)
	if w <= 0.0:
		_reset_hips()
		return
	var t := bleed_t
	var a := w * (0.14 + 0.26 * (0.5 + 0.5 * sin(t * 1.15 + 0.4)) + 0.22 * pow(maxf(0.0, sin(t * 0.62 + 1.3)), 2.0))
	a = minf(a, 0.64)
	knee_a = a
	for side in ["L", "R"]:
		for entry in [["thigh." + side, -a], ["shin." + side, 2.0 * a], ["foot." + side, -a]]:
			var nm: String = entry[0]
			if not leg_idx.has(nm): continue
			var idx: int = int(leg_idx[nm])
			var gb: Basis = leg_rest[nm]
			var qd: Quaternion = (gb.inverse() * Basis(Quaternion(Vector3(1, 0, 0), float(entry[1]))) * gb).get_rotation_quaternion()
			skel.set_bone_pose_rotation(idx, skel.get_bone_pose_rotation(idx) * qd)
	if hips_idx >= 0:
		skel.set_bone_pose_position(hips_idx, hips_base + Vector3(0.0, -LEG_LEN * (1.0 - cos(a)), 0.0))
	skel.force_update_all_bone_transforms()

func _suit_skin(p: Vector3) -> Vector3:
	# a point on the suit surface (trump-local rest coords) follows the bone that actually owns it (the jacket torso is
	# skinned rigidly to chest down to the hem, head/neck to head, trousers to thigh/shin, shoes to foot), so the blood
	# stream stays glued to the cloth through the groove sway, wobble, knee buckle, hip drop and stumble
	if skel == null or skin_idx.is_empty(): return p
	var nm := "chest"
	if p.y >= 1.655: nm = "head"
	elif p.y >= 0.752: nm = "chest"
	elif p.y >= 0.525: nm = "thigh.L"
	elif p.y >= 0.10: nm = "shin.L"
	else: nm = "foot.L"
	if not skin_idx.has(nm): return p
	var idx: int = int(skin_idx[nm])
	return skel.get_bone_global_pose(idx) * (skin_inv[nm] * p)

func _suit_world(p: Vector3) -> Vector3:
	# transform through the Skeleton3D node itself: the clips animate the rig object (groove drop/sway, ear-shot
	# flinch, stumble pitch/roll/lift), which is NOT part of trump.to_global() and would otherwise leave the stream
	# hovering off the body
	var q := _suit_skin(p)
	if skel != null: return skel.global_transform * q
	return trump.global_transform * p

func _recoil_env(rt: float) -> float:
	# quick snap back then settle (slight recoil, mostly over in ~0.4 s)
	if rt < 0.0 or rt >= 0.70: return 0.0
	return clampf(1.85 * (1.0 - exp(-rt / 0.030)) * exp(-rt / 0.17) * (1.0 - 0.16 * sin(rt * 24.0)), 0.0, 1.0)

func _wobble_angles() -> Vector3:
	# blood loss: he gets wobblier and wobblier from the ear shot through the song, thanks and wave
	var w := smoothstep(1.0, 50.0, bleed_t)
	if w <= 0.0: return Vector3.ZERO
	var t := bleed_t
	return Vector3(
		w * (0.032 * sin(t * 0.95 + 0.7) + 0.018 * sin(t * 1.90 + 2.1) + 0.008 * sin(t * 3.30 + 0.2)),
		w * (0.050 * sin(t * 0.80 + 1.1) + 0.022 * sin(t * 1.70 + 0.4)),
		w * (0.055 * sin(t * 1.20 + 0.3) + 0.024 * sin(t * 2.30 + 1.3) + 0.012 * sin(t * 3.90 + 2.0)))

func _apply_sway() -> void:
	# standing modes: the growing wobble + buckling knees, plus the ear-shot recoil kick on top for its first 0.7 s
	var wob := _wobble_angles()
	var recoil := false
	if mode == "sing":
		var rt := song_t - EAR_T
		if ear_done and rt >= 0.0 and rt < 0.70:
			var e := _recoil_env(rt)
			trump.position = TRUMP_POS + Vector3(0.0, -0.055 * e, 0.0)
			trump.rotation = wob + Vector3(-0.042 * e, 0.050 * e, -0.030 * e)
			recoil = true
	if not recoil:
		trump.position = TRUMP_POS
		trump.rotation = wob
	_knee_buckle()

func _ear_event() -> void:
	ear_done = true; find_t = 0.0; flow_cd = 0.0; pool_progress = 0.0; flow_beads.clear(); bleed_t = 0.0
	shooter.visible = true                # he only becomes visible in the crowd once the ear is shot
	_hide(EAR_NODES, false)
	m.shake = maxf(m.shake, 0.16)

func _kill_shooter() -> void:
	shooter_dead = true; down_t = 0.0; msg_on = false
	gun_p.play()
	m.snd.sfx("hit", 0.9)

func _start_thanks() -> void:
	mode = "thanks"; tl = 0.0
	song_p.stop()
	anthem_bed_p.stop()
	thanks_p.play()
	_set_clip("thanks", 0.0)

func _start_wave() -> void:
	mode = "wave"; tl = 0.0
	chopper.visible = true; chopper.position = Vector3(CHOP_POS.x, CHOP_POS.y + 11.0, CHOP_POS.z)
	_set_clip("wave", 0.0)

func _start_stumble() -> void:
	mode = "stumble"; tl = 0.0; splash_step = 0
	_reset_hips()
	chopper.position = CHOP_POS
	_set_clip("stumble", 0.0)

func _start_lift() -> void:
	mode = "lift"; tl = 0.0; lift_vel = 0.0
	lift_home_y = CHOP_POS.y
	lift_off = trump.position - chopper.position

func _stumble_tick(dt: float) -> void:
	tl += dt
	var slen: float = float(_clip_len.get("stumble", 3.83))
	if not qa_audio_only: ap.seek(minf(tl, slen), true)
	# 3 lurching steps backwards (synced with the clip's leg cycles: right, left, right), then the heels catch and
	# the body tips back under gravity, sliding a half step as he falls into the open cabin behind him
	var back := Vector2(-sin(STUMBLE_YAW), -cos(STUMBLE_YAW))
	var dist := 0.0
	if tl < 1.40:
		if tl < 0.44:
			var u := tl / 0.44; var e := u * u * (3.0 - 2.0 * u); dist = STUMBLE_RUN * 0.3378 * e
		elif tl < 0.92:
			var u2 := (tl - 0.44) / 0.48; var e2 := u2 * u2 * (3.0 - 2.0 * u2); dist = STUMBLE_RUN * (0.3378 + 0.3378 * e2)
		else:
			var u3 := (tl - 0.92) / 0.48; var e3 := u3 * u3 * (3.0 - 2.0 * u3); dist = STUMBLE_RUN * (0.6757 + 0.3243 * e3)
	elif tl < STUMBLE_TRIP_T:
		dist = STUMBLE_RUN
	elif tl < STUMBLE_HIT_T:
		var uf := (tl - STUMBLE_TRIP_T) / (STUMBLE_HIT_T - STUMBLE_TRIP_T)
		dist = STUMBLE_RUN + STUMBLE_SLIDE * pow(uf, 1.8)
	else:
		dist = STUMBLE_RUN + STUMBLE_SLIDE
	# feet stay on the deck until his back meets the hovering cabin floor (~t=2.10), then he lands up on it
	var hy := 0.0
	if tl > STUMBLE_CONTACT_T:
		var uy := clampf((tl - STUMBLE_CONTACT_T) / (STUMBLE_HIT_T - STUMBLE_CONTACT_T), 0.0, 1.0)
		hy = CHOP_HOVER * (uy * uy * (3.0 - 2.0 * uy))
	trump.position = Vector3(TRUMP_POS.x + back.x * dist, DECK + hy, TRUMP_POS.z + back.y * dist)
	trump.rotation = Vector3(0.0, STUMBLE_YAW * clampf(tl / 0.45, 0.0, 1.0), 0.0)
	# the blood pool splashes at his feet on each lurching step, and big when he loses his footing
	var sp_t := [0.10, 0.52, 1.00, STUMBLE_TRIP_T]
	while splash_step < sp_t.size() and tl >= float(sp_t[splash_step]):
		var fp := Vector2(trump.position.x, trump.position.z)
		if splash_step == 3:
			fp = fp.lerp(Vector2(TRUMP_POS.x + 0.22, TRUMP_POS.z + 0.52), 0.25)
			_spawn_splash(fp, 48, 1.25)
		else:
			_spawn_splash(fp, 12, 0.8)
		splash_step += 1
	if tl >= slen:
		var dend := STUMBLE_RUN + STUMBLE_SLIDE
		trump.position = Vector3(TRUMP_POS.x + back.x * dend, DECK + CHOP_HOVER, TRUMP_POS.z + back.y * dend)
		trump.rotation = Vector3(0.0, STUMBLE_YAW, 0.0)
		_start_lift()

func _lift_tick(dt: float) -> void:
	tl += dt
	var slen: float = float(_clip_len.get("stumble", 3.83))
	if not qa_audio_only: ap.seek(slen, true)
	lift_t += dt
	if lift_t < 0.55: return          # a beat with just the feet showing, rotor spinning up
	lift_vel = maxf(lift_vel, 1.5) + 5.2 * dt
	chopper.position.y += lift_vel * dt
	trump.position = chopper.position + lift_off
	if chopper.position.y > lift_home_y + 14.0 and not finished:
		finished = true
		_stop_audio()
		m._finish(true)

# ---------------------------------------------------------------- face-shot death path
func _face_death() -> void:
	dead = true; mode = "dead"; find_t = 0.0; tl = 0.0; msg_on = false
	_stop_audio()
	gun_p.play()
	m.shake = maxf(m.shake, 0.45)
	_hide(HEAD_NODES, true); _hide(EAR_NODES, true); _hide(NECK_NODES, false)
	_reset_hips()
	flow_beads.clear()
	if flow_mm: flow_mm.visible_instance_count = 0
	if not qa_audio_only: _spawn_gore(trump.to_global(Vector3(0.0, 1.80, 0.0)))
	_set_clip("death", 0.0)
	if chopper: chopper.visible = false

func _death_tick(dt: float) -> void:
	tl += dt
	if not qa_audio_only: ap.seek(minf(tl, float(_clip_len.get("death", 2.79))), true)
	if tl >= 2.9 and not finished:
		finished = true
		_stop_audio()
		m._finish(false)

# ---------------------------------------------------------------- shooter in the stands
func _build_shooter() -> void:
	shooter = Node3D.new(); shooter.position = SHOOTER_POS; vp.add_child(shooter)
	var dark := _mat3(Color("14161d"), 0.85)
	var skin := _mat3(Color("e0a985"), 0.6); skin.emission_enabled = true; skin.emission = Color("8a5a44"); skin.emission_energy_multiplier = 0.35
	var red := _mat3(Color("e81f2c"), 0.5); red.emission_enabled = true; red.emission = Color("c8141e"); red.emission_energy_multiplier = 0.55
	var gunm := _mat3(Color("0b0d10"), 0.35, 0.7)
	_box3(Vector3(0.50, 0.85, 0.44), Vector3(0, 0.43, 0), dark, shooter)
	_box3(Vector3(0.63, 0.78, 0.38), Vector3(0, 1.24, 0), dark, shooter)
	_sph3(0.145, Vector3(0, 1.78, 0), skin, shooter)
	_box3(Vector3(0.33, 0.12, 0.34), Vector3(0, 1.93, 0.03), red, shooter)
	_box3(Vector3(0.30, 0.035, 0.24), Vector3(0, 1.88, 0.20), red, shooter)
	# the rifle aimed at Trump (re-aimed for each random seat in _place_shooter)
	var shoulder := Vector3(0.28, 1.38, 0.16)
	var dir := Vector3(0.0, 0.2, -1.0).normalized()
	var rm := CylinderMesh.new(); rm.top_radius = 0.04; rm.bottom_radius = 0.05; rm.height = 1.25; rm.radial_segments = 8
	shooter_rifle = MeshInstance3D.new(); shooter_rifle.mesh = rm; shooter_rifle.material_override = gunm
	shooter_rifle.transform = Transform3D(Basis(Quaternion(Vector3(0, 1, 0), dir)), shoulder + dir * 0.48)   # child of shooter (identity rotation)
	shooter.add_child(shooter_rifle)
	shooter_arm = _box3(Vector3(0.07, 0.20, 0.24), shoulder + dir * 0.12 + Vector3(0, -0.12, 0), dark, shooter)
	# no scope glint / halo: the shooter must be found in the crowd, with no marker showing where he is
	shooter_glint = null
	shooter_glint_pos = Vector3.ZERO

func _pick_shooter_spot() -> Vector3:
	# a random fan seat that the hero can see by dragging the view (no arrow/ring will point at him)
	var eye := Vector3(0.0, EYE + 0.33, EYE_Z)
	var cands: Array = []
	if hall != null:
		for f in hall.fans:
			if not bool(f.get("alive", true)): continue
			var w: Vector3 = f.get("w", Vector3.ZERO)
			if w.z > EYE_Z - 2.0: continue
			var dx := w.x - eye.x; var dz := w.z - eye.z
			var d := sqrt(dx * dx + dz * dz)
			if d < 6.5 or d > 46.0: continue
			if absf(rad_to_deg(atan2(dx, -dz))) > 76.0: continue
			var elev := rad_to_deg(atan2(w.y + 1.25 - eye.y, d))
			if elev < -13.0 or elev > 17.5: continue
			cands.append(f)
	if cands.is_empty(): return SHOOTER_POS
	var rng := RandomNumberGenerator.new(); rng.randomize()
	var pick: Dictionary = cands[rng.randi() % cands.size()]
	for i in hall.fans.size():
		if hall.fans[i] == pick:
			if bool(hall.fans[i].get("alive", true)): hall.kill_fan(i)
			break
	return pick.get("w", SHOOTER_POS) as Vector3

func _place_shooter() -> void:
	# new random crowd seat each run; he stays hidden until the ear shot
	shooter_pos = _pick_shooter_spot()
	shooter_fall = 0.0
	if shooter == null: return
	shooter.position = shooter_pos
	shooter.rotation = Vector3.ZERO
	shooter.visible = false
	var shoulder := Vector3(0.28, 1.38, 0.16)
	var target := Vector3(0.0, DECK + 4.95, TRUMP_Z)
	var dir := (target - (shooter_pos + shoulder)).normalized()
	if shooter_rifle:
		shooter_rifle.transform = Transform3D(Basis(Quaternion(Vector3(0, 1, 0), dir)), shoulder + dir * 0.48)
	if shooter_arm:
		shooter_arm.position = shoulder + dir * 0.12 + Vector3(0.0, -0.12, 0.0)
	shooter_glint_pos = shooter_pos + shoulder + dir * 1.10
	print("anthem: shooter seat ", shooter_pos)

func _shooter_tick(dt: float) -> void:
	if shooter == null: return
	if shooter_dead:
		shooter_fall = minf(1.0, shooter_fall + dt / 0.5)
		shooter.rotation.z = -1.45 * shooter_fall * shooter_fall
	else:
		shooter.rotation.z = 0.0
	if down_t >= 0.0: down_t += dt

func _shooter_screen() -> Vector3:
	return _pj(shooter_pos + Vector3(0.0, 1.2, 0.0))

func tap(p: Vector2) -> bool:
	if not (mode == "sing" and ear_done and not shooter_dead and not dead): return false
	if m.paused or finished: return false
	var q := _shooter_screen()
	if q.z <= 0.0 or q.x <= 0.0: return false
	var rel := (shooter_pos + Vector3(0.0, 1.2, 0.0)) - cam.position
	if rel.dot(-cam.transform.basis.z) < 1.0: return false
	if p.distance_to(Vector2(q.x, q.y)) > GLINT_R: return false
	_kill_shooter()
	return true

# ---------------------------------------------------------------- helicopter (primitives; open front cabin toward the crowd)
func _mat3(col: Color, rough := 0.7, metal := 0.0) -> StandardMaterial3D:
	var s := StandardMaterial3D.new(); s.albedo_color = col; s.roughness = rough; s.metallic = metal; return s
func _box3(size: Vector3, pos: Vector3, mat: Material, parent: Node, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = size; mi.mesh = bm; mi.material_override = mat
	mi.position = pos; mi.rotation = rot; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi
func _sph3(r: float, pos: Vector3, mat: Material, parent: Node, scl := Vector3.ONE) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = r; sm.height = r * 2.0; sm.radial_segments = 12; sm.rings = 6
	mi.mesh = sm; mi.material_override = mat; mi.position = pos; mi.scale = scl
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi
func _cylm(rt: float, rb: float, h: float, pos: Vector3, mat: Material, parent: Node, rot := Vector3.ZERO, seg := 14) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = rt; cm.bottom_radius = rb; cm.height = h; cm.radial_segments = seg
	mi.mesh = cm; mi.material_override = mat; mi.position = pos; mi.rotation = rot
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

func _cyl_between(p0: Vector3, p1: Vector3, r0: float, r1: float, mat: Material, parent: Node, seg := 14) -> MeshInstance3D:
	var d := p1 - p0
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new()
	cm.top_radius = r1; cm.bottom_radius = r0; cm.height = d.length(); cm.radial_segments = seg
	mi.mesh = cm; mi.material_override = mat
	mi.transform = Transform3D(Basis(Quaternion(Vector3(0, 1, 0), d.normalized())), (p0 + p1) * 0.5)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

func _tube(r: float, h: float, pos: Vector3, mat: Material, parent: Node, seg := 24) -> MeshInstance3D:
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new()
	cm.top_radius = r; cm.bottom_radius = r; cm.height = h; cm.radial_segments = seg
	cm.cap_top = false; cm.cap_bottom = false
	mi.mesh = cm; mi.material_override = mat; mi.position = pos; mi.rotation = Vector3(deg_to_rad(90.0), 0, 0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi); return mi

func _build_chopper() -> void:
	chopper = ChopperScript.build()
	chopper.position = CHOP_POS
	chopper.rotation.y = PI + STUMBLE_YAW
	chopper.visible = false
	vp.add_child(chopper)
	rotor = chopper.get_node_or_null("Rotor")
	tail_rotor = chopper.get_node_or_null("TailRotor")

func _chopper_tick(dt: float) -> void:
	if chopper == null or not chopper.visible: return
	if rotor: rotor.rotation.y += dt * (3.0 if mode != "lift" else 26.0)
	if tail_rotor: tail_rotor.rotation.x += dt * 38.0

# ---------------------------------------------------------------- gore (face shot) + ear drops
func _init_gore() -> void:
	# 16 materials: 0-3 blood (wet), 4-8 skin/tissue/fat/meat, 9-10 bone/skull, 11-13 hair, 14 sclera, 15 iris
	for cd in [["8e0c10", 0.16], ["350508", 0.22], ["c2161a", 0.14], ["6b0a0e", 0.2],
			["d69a7c", 0.5], ["b4566a", 0.42], ["c9a9a6", 0.55], ["e8b4a0", 0.5], ["7a2a30", 0.45],
			["efe6d0", 0.35], ["d9cfb4", 0.45], ["c8b28a", 0.75], ["9a876a", 0.8], ["ddd0ac", 0.7],
			["f0ece0", 0.15], ["2f4d6e", 0.2]]:
		gore_mats.append(_mat3(Color(String(cd[0])), float(cd[1])))
	# lumpy noisy-sphere blob meshes (clouds/chunks) + jagged shard meshes (bone/skull/hair) for the head burst
	for i in 8:
		gore_blobs.append(_blob_mesh(1100 + i * 7, 0.2 + 0.035 * float(i % 4), 0.0, 14, 9))
	for i in 6:
		gore_shards.append(_blob_mesh(2200 + i * 11, 0.3, 0.85, 12, 8))
	gore_light = OmniLight3D.new(); gore_light.light_color = Color("ff6a4a"); gore_light.light_energy = 0.0
	gore_light.omni_range = 16.0; gore_light.omni_attenuation = 1.2; gore_light.shadow_enabled = false
	gore_light.light_cull_mask = 1; gore_light.visible = false; gore_light.position = Vector3(0, DECK + 5.0, TRUMP_Z)
	vp.add_child(gore_light); gore_light_e = 0.0
	# two cheap MultiMeshes (one draw call each): the pool of flattened puddles on the deck under him, and the beads
	# oozing from his ear down the suit that feed it
	var bm := SphereMesh.new(); bm.radius = 1.0; bm.height = 2.0; bm.radial_segments = 8; bm.rings = 4
	var bmat := StandardMaterial3D.new(); bmat.albedo_color = Color(1, 1, 1); bmat.vertex_color_use_as_albedo = true
	bmat.roughness = 0.18; bmat.metallic = 0.05
	blood_mm = MultiMesh.new(); blood_mm.transform_format = MultiMesh.TRANSFORM_3D; blood_mm.use_colors = true
	blood_mm.mesh = bm; blood_mm.instance_count = BLOOD_MAX; blood_mm.visible_instance_count = 0
	blood_mmi = MultiMeshInstance3D.new(); blood_mmi.multimesh = blood_mm; blood_mmi.material_override = bmat
	blood_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	blood_mmi.layers = 1
	vp.add_child(blood_mmi)
	flow_mm = MultiMesh.new(); flow_mm.transform_format = MultiMesh.TRANSFORM_3D; flow_mm.use_colors = true
	flow_mm.mesh = bm; flow_mm.instance_count = FLOW_MAX; flow_mm.visible_instance_count = 0
	flow_mmi = MultiMeshInstance3D.new(); flow_mmi.multimesh = flow_mm; flow_mmi.material_override = bmat
	flow_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	flow_mmi.layers = 1
	vp.add_child(flow_mmi)
	splash_mm = MultiMesh.new(); splash_mm.transform_format = MultiMesh.TRANSFORM_3D; splash_mm.use_colors = true
	splash_mm.mesh = bm; splash_mm.instance_count = SPLASH_MAX; splash_mm.visible_instance_count = 0
	splash_mmi = MultiMeshInstance3D.new(); splash_mmi.multimesh = splash_mm; splash_mmi.material_override = bmat
	splash_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	splash_mmi.layers = 1
	vp.add_child(splash_mmi)
	# suit path arc-lengths
	blood_path_s = PackedFloat32Array()
	var acc := 0.0
	blood_path_s.append(0.0)
	for i in range(1, BLOOD_PATH.size()):
		acc += (BLOOD_PATH[i] - BLOOD_PATH[i - 1]).length()
		blood_path_s.append(acc)
	blood_path_len = acc
	# fixed puddle-blob layout under his feet (random angles/distances/sizes; the first ones form the centre)
	var prng := RandomNumberGenerator.new(); prng.seed = 90210
	pool_specs.clear()
	for i in BLOOD_MAX:
		var dd := 0.0 if i == 0 else pow(prng.randf(), 0.6)
		if i < 6: dd *= 0.35
		pool_specs.append({"ang": prng.randf_range(-PI, PI), "dist": dd, "r": prng.randf_range(0.085, 0.155),
			"rx": prng.randf_range(1.15, 1.75), "rz": prng.randf_range(1.0, 1.45), "rot": prng.randf_range(-PI, PI),
			"y": 0.022 + 0.012 * prng.randf(), "sh": prng.randf()})

func _clear_fx() -> void:
	for g in gore:
		if is_instance_valid(g.n): g.n.queue_free()
	gore.clear()
	if gore_light: gore_light.visible = false; gore_light_e = 0.0
	flow_beads.clear(); flow_cd = 0.0; pool_progress = 0.0; splash_fx.clear(); splash_step = 0
	if blood_mm: blood_mm.visible_instance_count = 0
	if flow_mm: flow_mm.visible_instance_count = 0
	if splash_mm: splash_mm.visible_instance_count = 0

func _blob_mesh(seed_: int, rough: float, spike: float, seg := 14, rings := 9) -> ArrayMesh:
	# lumpy sphere for the head-burst clouds/chunks (radial low-frequency harmonics + optional sharp spikes)
	var rng := RandomNumberGenerator.new(); rng.seed = seed_
	var waves: Array = []
	for k in 5:
		waves.append([Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)).normalized(),
			rng.randf_range(1.3, 4.2), rng.randf_range(0.0, TAU), rng.randf_range(0.35, 1.0)])
	var sd1 := Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)).normalized()
	var sd2 := Vector3(rng.randf_range(-1, 1), rng.randf_range(-1, 1), rng.randf_range(-1, 1)).normalized()
	var rows: Array = []
	for j in rings + 1:
		var th := PI * float(j) / float(rings)
		var row: Array = []
		for i in seg:
			var ph := TAU * float(i) / float(seg)
			var d := Vector3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph))
			var r := 1.0
			for w in waves:
				r += rough * float(w[3]) * 0.45 * sin(float(w[1]) * d.dot(w[0]) + float(w[2]))
			if spike > 0.0:
				r += spike * (0.55 * pow(maxf(0.0, d.dot(sd1)), 5.0) + 0.35 * pow(maxf(0.0, d.dot(sd2)), 7.0))
			row.append(d * r)
		rows.append(row)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in rings:
		for i in seg:
			var i2 := (i + 1) % seg
			var pa: Vector3 = rows[j][i]; var pb: Vector3 = rows[j][i2]
			var pc: Vector3 = rows[j + 1][i2]; var pd: Vector3 = rows[j + 1][i]
			st.add_vertex(pa); st.add_vertex(pc); st.add_vertex(pb)
			st.add_vertex(pa); st.add_vertex(pd); st.add_vertex(pc)
	st.generate_normals()
	return st.commit()

func _spawn_splat(pos: Vector3, size: float, mat_i: int) -> Dictionary:
	var n := MeshInstance3D.new()
	n.mesh = gore_blobs[int(absf(pos.x * 13.0 + pos.z * 7.0)) % gore_blobs.size()]
	n.material_override = gore_mats[clampi(mat_i, 0, 3)]
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.layers = 1
	n.position = Vector3(pos.x, DECK + 0.012, pos.z)
	n.rotation = Vector3(0.0, absf(pos.x * 3.1 + pos.z * 1.7), 0.0)
	n.scale = Vector3(size, 0.11, size * 0.78)
	vp.add_child(n)
	return {"k": "splat", "n": n, "t": 0.0, "life": 1.8, "sz": size, "r": size, "p": n.position}

func _spawn_gore(c: Vector3) -> void:
	# detailed face-shot burst: red flash + lumpy blood clouds/mist + tissue chunks + pale skull/bone shards +
	# blond hair clumps + both eyeballs + fine spray; chunks/bones that land leave dark blood splats on the deck
	var rng := RandomNumberGenerator.new(); rng.seed = 7703
	if gore_light:
		gore_light.position = c; gore_light.visible = true; gore_light_e = 9.0
	var ring := _sph3(1.0, c, gore_mats[1], vp)
	ring.mesh = gore_blobs[0]
	ring.scale = Vector3(0.5, 0.36, 0.5)
	gore.append({"k": "cloud", "n": ring, "p": c, "v": Vector3(0.0, 0.5, 0.3), "r": rng.randf_range(0.62, 0.86), "t": 0.0, "life": 0.3, "spin": Vector3(0.6, 0.9, 0.0)})
	for i in 14:
		var n := _sph3(1.0, c, gore_mats[[0, 2, 1, 3, 8][i % 5]], vp)
		n.mesh = gore_blobs[(i + 1) % gore_blobs.size()]
		var dir := Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.35, 1.0), rng.randf_range(-0.2, 1.0)).normalized()
		var rr := rng.randf_range(0.15, 0.4)
		n.scale = Vector3.ONE * rr
		n.rotation = Vector3(rng.randf_range(-PI, PI), rng.randf_range(-PI, PI), rng.randf_range(-PI, PI))
		gore.append({"k": "cloud", "n": n, "p": c + dir * rng.randf_range(0.05, 0.3), "v": dir * rng.randf_range(1.2, 4.2), "r": rr, "t": 0.0, "life": rng.randf_range(0.24, 0.48), "spin": Vector3(rng.randf_range(-3, 3), rng.randf_range(-3, 3), rng.randf_range(-3, 3))})
	for i in 22:
		var n := _sph3(1.0, c, gore_mats[[2, 0, 3][i % 3]], vp)
		n.mesh = gore_blobs[(i + 3) % gore_blobs.size()]
		var dir := Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.3, 1.0), rng.randf_range(0.0, 1.0)).normalized()
		var rr := rng.randf_range(0.05, 0.13)
		n.scale = Vector3.ONE * rr
		gore.append({"k": "cloud", "n": n, "p": c + dir * rng.randf_range(0.05, 0.25), "v": dir * rng.randf_range(4.5, 10.0), "r": rr, "t": 0.0, "life": rng.randf_range(0.18, 0.4), "spin": Vector3.ZERO})
	for i in 46:
		var sc := rng.randf_range(0.045, 0.15) * (1.45 if i < 6 else 1.0)
		var n := _sph3(1.0, c, gore_mats[[0, 2, 4, 5, 8, 6, 7, 3, 5, 4][i % 10]], vp)
		n.mesh = gore_blobs[(i * 3) % gore_blobs.size()]
		var dir := (Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.1, 1.0), rng.randf_range(-0.15, 1.0)).normalized() + Vector3(0.25, 0.55, 0.6)).normalized()
		n.scale = Vector3(sc * rng.randf_range(0.75, 1.3), sc * rng.randf_range(0.7, 1.25), sc * rng.randf_range(0.75, 1.35))
		gore.append({"k": "chunk", "n": n, "p": c + dir * rng.randf_range(0.05, 0.3), "v": dir * rng.randf_range(4.0, 13.0), "r": sc, "t": 0.0, "life": rng.randf_range(1.5, 2.3), "spin": Vector3(rng.randf_range(-11, 11), rng.randf_range(-11, 11), rng.randf_range(-11, 11)), "landed": false})
	for i in 12:
		var sc := rng.randf_range(0.05, 0.11)
		var n := _sph3(1.0, c, gore_mats[9 + (i % 2)], vp)
		n.mesh = gore_shards[i % gore_shards.size()]
		var dir := (Vector3(rng.randf_range(-1, 1), rng.randf_range(0.0, 1.0), rng.randf_range(-0.2, 1.0)).normalized() + Vector3(0.15, 0.5, 0.45)).normalized()
		n.scale = Vector3(sc * rng.randf_range(0.7, 1.4), sc * rng.randf_range(0.35, 0.7), sc * rng.randf_range(0.5, 1.0))
		gore.append({"k": "bone", "n": n, "p": c + dir * rng.randf_range(0.08, 0.3), "v": dir * rng.randf_range(5.0, 14.0), "r": sc * 0.7, "t": 0.0, "life": rng.randf_range(1.4, 2.2), "spin": Vector3(rng.randf_range(-16, 16), rng.randf_range(-16, 16), rng.randf_range(-16, 16)), "landed": false})
	for i in 10:
		var sc := rng.randf_range(0.035, 0.075)
		var n := _sph3(1.0, c, gore_mats[11 + (i % 3)], vp)
		n.mesh = gore_shards[(i + 2) % gore_shards.size()]
		var dir := (Vector3(rng.randf_range(-1, 1), rng.randf_range(0.0, 1.0), rng.randf_range(-0.2, 1.0)).normalized() + Vector3(0.2, 0.6, 0.4)).normalized()
		n.scale = Vector3(sc * 1.3, sc * 0.55, sc * 0.8)
		gore.append({"k": "hair", "n": n, "p": c + dir * rng.randf_range(0.05, 0.2), "v": dir * rng.randf_range(3.0, 9.0), "r": sc * 0.6, "t": 0.0, "life": rng.randf_range(1.3, 2.0), "spin": Vector3(rng.randf_range(-9, 9), rng.randf_range(-9, 9), rng.randf_range(-9, 9)), "landed": false})
	for i in 120:
		var sc := rng.randf_range(0.011, 0.03)
		var n := _sph3(sc, c, gore_mats[[2, 0, 3][i % 3]], vp)
		n.scale = Vector3(1.0, 0.85, 1.5)
		var dir := (Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.15, 1.0), rng.randf_range(-0.1, 1.0)).normalized() + Vector3(0.25, 0.6, 0.65)).normalized()
		gore.append({"k": "drop", "n": n, "p": c + dir * rng.randf_range(0.05, 0.35), "v": dir * rng.randf_range(9.0, 22.0), "r": sc, "t": 0.0, "life": rng.randf_range(0.6, 1.15), "spin": Vector3.ZERO, "landed": false})
	for ei in 2:
		var eb := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = 0.05; sm.height = 0.10; sm.radial_segments = 16; sm.rings = 10
		eb.mesh = sm; eb.material_override = gore_mats[14]; eb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; eb.layers = 1
		eb.position = c; vp.add_child(eb)
		var ir := MeshInstance3D.new(); var im := SphereMesh.new(); im.radius = 0.025; im.height = 0.05; im.radial_segments = 12; im.rings = 6
		ir.mesh = im; ir.material_override = gore_mats[15]; ir.position = Vector3(0, 0, 0.036); ir.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		eb.add_child(ir)
		var dir := Vector3(rng.randf_range(-0.7, 0.7), rng.randf_range(0.1, 1.0), rng.randf_range(0.2, 1.0)).normalized()
		gore.append({"k": "eye", "n": eb, "p": c, "v": dir * rng.randf_range(4.5, 7.0), "r": 0.05, "t": 0.0, "life": rng.randf_range(1.5, 1.9), "spin": Vector3(rng.randf_range(-8, 8), rng.randf_range(-8, 8), rng.randf_range(-8, 8)), "landed": false})

func _gore_tick(dt: float) -> void:
	if gore_light and gore_light_e > 0.0:
		gore_light_e = maxf(0.0, gore_light_e - dt * (34.0 + gore_light_e * 4.0))
		gore_light.light_energy = gore_light_e
		if gore_light_e <= 0.0: gore_light.visible = false
	if gore.is_empty(): return
	var keep: Array = []
	var add: Array = []
	for g in gore:
		g.t = float(g.t) + dt
		var u: float = float(g.t) / float(g.life)
		var in_n: MeshInstance3D = g.n
		if u >= 1.0:
			in_n.queue_free(); continue
		var kind: String = String(g.k)
		if kind == "cloud":
			var rr: float = float(g.r) * (0.45 + 1.15 * sqrt(minf(1.0, u * 2.8)))
			in_n.position = (g.p as Vector3) + (g.v as Vector3) * float(g.t)
			var fade := 1.0 - smoothstep(0.3, 1.0, u)
			in_n.scale = Vector3.ONE * rr * fade
			var sp: Vector3 = g.spin
			if sp != Vector3.ZERO: in_n.rotation += sp * dt
		elif kind == "splat":
			var pop := clampf(float(g.t) / 0.06, 0.0, 1.0)
			var fade2 := 1.0 - smoothstep(float(g.life) - 0.35, float(g.life), float(g.t))
			var sz: float = float(g.sz)
			in_n.scale = Vector3(sz * (0.55 + 0.45 * pop) * fade2, 0.11 * fade2, sz * 0.78 * pop * fade2)
		else:
			if not g.get("landed", false):
				var v: Vector3 = g.v
				v.y -= 9.8 * dt
				g.v = v
				var p: Vector3 = (g.p as Vector3) + v * dt
				var floor_y: float = DECK + float(g.r) * 0.55 if p.z < 12.6 else -1000.0
				if p.y <= floor_y:
					p.y = floor_y; g.landed = true; g.p = p
					if kind != "drop" and p.z < 12.6:
						add.append(_spawn_splat(Vector3(p.x, DECK, p.z), clampf(float(g.r) * 2.6, 0.07, 0.34), int(absf(p.x * 17.0 + p.z * 11.0)) % 4))
				else:
					g.p = p
			in_n.position = g.p
			if kind == "drop":
				in_n.scale = Vector3(1.0, 0.85, 1.6)
			elif kind == "eye":
				var sp2: Vector3 = g.spin
				in_n.rotation += sp2 * dt
			else:
				var sp3: Vector3 = g.spin
				in_n.rotation += sp3 * dt
				if u > 0.82:
					in_n.scale = in_n.scale.lerp(Vector3.ZERO, clampf((u - 0.82) / 0.18 * 0.5, 0.0, 0.6))
		keep.append(g)
	if not add.is_empty(): keep.append_array(add)
	gore = keep

func _blood_path_at(sd: float) -> Vector3:
	var n := BLOOD_PATH.size()
	if sd <= 0.0: return BLOOD_PATH[0]
	if sd >= blood_path_len: return BLOOD_PATH[n - 1]
	for i in range(1, n):
		if sd <= blood_path_s[i]:
			var a: Vector3 = BLOOD_PATH[i - 1]; var b: Vector3 = BLOOD_PATH[i]
			var u := (sd - blood_path_s[i - 1]) / maxf(1e-6, blood_path_s[i] - blood_path_s[i - 1])
			return a.lerp(b, u)
	return BLOOD_PATH[n - 1]

func _drops_tick(dt: float) -> void:
	# No airborne spray: blood oozes out of the ear and runs down the suit (flow_mm beads following BLOOD_PATH in
	# trump-local space) while the pool on the deck underneath him grows through the song (blood_mm); the pool is
	# what he slips on when the stumble starts.
	var bleeding := ear_done and not dead and not finished and mode != "intro" and mode != "announce"
	if bleeding:
		bleed_t += dt
		if mode in ["sing", "thanks", "wave", "stumble"]:
			pool_progress = minf(float(BLOOD_MAX), pool_progress + dt * (float(BLOOD_MAX) / 62.0))
		if mode in ["sing", "thanks", "wave", "stumble", "lift"] and blood_path_len > 0.0:
			var ds := FLOW_SPEED * dt / BOSS_S
			flow_cd -= dt
			while flow_cd <= 0.0:
				flow_cd += 1.0 / FLOW_RATE
				flow_beads.append({"s": maxf(0.0, -flow_cd * FLOW_SPEED / BOSS_S), "r": randf_range(0.0055, 0.0105),
					"sh": randf_range(0.0, 1.0), "wob": randf_range(-0.011, 0.011), "ph": randf_range(0.0, TAU)})
			var keep: Array = []
			for b in flow_beads:
				b.s = float(b.s) + ds
				if float(b.s) < blood_path_len: keep.append(b)
			if keep.size() > FLOW_MAX: keep = keep.slice(keep.size() - FLOW_MAX)
			flow_beads = keep
		else:
			flow_beads.clear()
		if not qa_audio_only: _update_blood_mm()
	elif not flow_beads.is_empty():
		flow_beads.clear()
		if flow_mm and not qa_audio_only: flow_mm.visible_instance_count = 0

func _update_blood_mm() -> void:
	if blood_mm:
		var prog := pool_progress
		var nvis := clampi(int(ceil(prog)), 0, BLOOD_MAX)
		blood_mm.visible_instance_count = nvis
		var rad := minf(1.80, 0.16 + 0.20 * sqrt(prog))          # pool spreads out under him as it fills
		var ksz := clampf(0.5 + 0.17 * sqrt(prog), 0.5, 1.85)
		# the stream runs down the front/right of the suit to that shoe, so the pool spreads around the front of his feet
		var c := Vector3(TRUMP_POS.x + 0.22, DECK, TRUMP_POS.z + 0.52)
		for i in nvis:
			var sp: Dictionary = pool_specs[i]
			var ang: float = float(sp.ang) + 0.025 * sin(hall_t * 0.5 + i * 1.7)
			var rr: float = float(sp.dist) * rad
			var pos := c + Vector3(cos(ang) * rr, float(sp.y), sin(ang) * rr)
			var r: float = float(sp.r) * ksz
			var sc := Vector3(r * float(sp.rx), 0.075, r * float(sp.rz))
			blood_mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, float(sp.rot)) * Basis.from_scale(sc), pos))
			var sh: float = float(sp.sh)
			blood_mm.set_instance_color(i, Color(0.36 + 0.14 * sh, 0.012 + 0.010 * sh, 0.016 + 0.010 * sh, 1.0))
	if flow_mm:
		var nf := mini(flow_beads.size(), FLOW_MAX)
		flow_mm.visible_instance_count = nf
		for i in nf:
			var b: Dictionary = flow_beads[i]
			var sd: float = float(b.s)
			var lp: Vector3 = _blood_path_at(sd) + Vector3(float(b.wob) * sin(sd * 7.0 + float(b.ph)), 0.0, -0.004)
			var wp: Vector3 = _suit_world(lp)
			var r2: float = float(b.r) * BOSS_S
			var sc2 := Vector3(r2, r2 * 1.8, r2)
			flow_mm.set_instance_transform(i, Transform3D(Basis.from_scale(sc2), wp))
			var sh2: float = float(b.sh)
			flow_mm.set_instance_color(i, Color(0.40 + 0.13 * sh2, 0.014 + 0.012 * sh2, 0.018 + 0.010 * sh2, 1.0))

func _spawn_splash(center: Vector2, n: int, power: float) -> void:
	for i in n:
		var ang := randf_range(0.0, TAU)
		var rr := randf_range(0.05, 0.42)
		var p := Vector3(center.x + cos(ang) * rr, DECK + randf_range(0.05, 0.14), center.y + sin(ang) * rr)
		var outsp := randf_range(0.5, 2.6) * power
		var v := Vector3(cos(ang) * outsp, randf_range(2.3, 5.0) * power, sin(ang) * outsp)
		splash_fx.append({"p": p, "v": v, "r": randf_range(0.022, 0.055) * (0.85 + 0.35 * power),
			"sh": randf_range(0.0, 1.0), "t": 0.0, "life": randf_range(0.75, 1.35)})
	if splash_fx.size() > SPLASH_MAX:
		splash_fx = splash_fx.slice(splash_fx.size() - SPLASH_MAX)

func _splash_tick(dt: float) -> void:
	if splash_mm == null: return
	if splash_fx.is_empty():
		if splash_mm.visible_instance_count != 0: splash_mm.visible_instance_count = 0
		return
	var keep: Array = []
	for s in splash_fx:
		s.t = float(s.t) + dt
		if float(s.t) >= float(s.life): continue
		var v: Vector3 = s.v
		v.y -= 9.8 * dt
		s.v = v
		var p: Vector3 = (s.p as Vector3) + v * dt
		if p.y <= DECK + 0.035: continue
		s.p = p
		keep.append(s)
	splash_fx = keep
	var n := mini(splash_fx.size(), SPLASH_MAX)
	splash_mm.visible_instance_count = n
	for i in n:
		var e: Dictionary = splash_fx[i]
		var r: float = float(e.r)
		splash_mm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(r, r * 1.25, r)), e.p))
		var sh: float = float(e.sh)
		splash_mm.set_instance_color(i, Color(0.42 + 0.14 * sh, 0.014 + 0.011 * sh, 0.018 + 0.010 * sh, 1.0))

# ---------------------------------------------------------------- close-up on the big screen
func _update_face_cam(dt: float) -> void:
	if face_cam == null: return
	if not (mode in ["sing", "thanks", "wave"]): return
	var head := _suit_world(Vector3(0.0, 1.80, 0.0))
	var dist := CLOSE_SPAN * 0.5 / tan(deg_to_rad(CLOSE_FOV * 0.5))
	# small drift of the virtual camera (was +-0.25/0.12 m at the old 5.6 m distance; scaled down with the wider shot so
	# the head stays inside the visible band of the screen)
	var sway := Vector3(sin(hall_t * 0.7) * 0.10, sin(hall_t * 0.53) * 0.035, 0.0)
	# the seat's default view sees the screen's lower part: keep his head low in the picture so it reads from the seats
	var aim := head + Vector3(0.0, CLOSE_AIM_UP, 0.0)
	var want := aim + Vector3(0.0, 0.35, dist) + sway
	var k := 1.0 - pow(0.02, maxf(dt, 0.001))
	if face_cam.position.distance_to(want) > 20.0: k = 1.0
	face_cam.position = face_cam.position.lerp(want, k)
	face_cam.look_at(aim, Vector3.UP)

# ---------------------------------------------------------------- drawing (main.gd calls these)
func draw_bg(_R: float) -> void:
	pass

func draw_field(R: float) -> void:
	m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, m.FH), false)

func draw_hud(R: float) -> void:
	var f := ThemeDB.fallback_font
	# the blinking FIND THE SHOOTER message (twice = the two blinks): huge over the scene, one line
	# (the old `for li in 2` loop drew the same string twice, 36 px apart, and a second copy sat on the big screen)
	if msg_on:
		var a := 1.0
		var txt := "FIND THE SHOOTER"
		var fs := 34
		var tw := f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var y: float = m.FH * 0.5 + 14.0
		m.draw_rect(Rect2(R * 0.5 - tw * 0.5 - 22, y - fs * 0.82, tw + 44, fs + 14), Color(0, 0, 0, 0.55 * a))
		m.draw_string_outline(f, Vector2(R * 0.5 - tw * 0.5, y), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 8, Color(0.35, 0, 0, 0.9 * a))
		m.draw_string(f, Vector2(R * 0.5 - tw * 0.5, y), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1.0, 0.22, 0.18, a))
		# also mirrored on the stage screen (one line, see ScreenDraw._draw)
	if mode == "sing" and ear_done and not dead and not shooter_dead and not msg_on:
		# small reminder at the top only: no ring/arrow marker shows where the shooter is (hidden while the big
		# FIND THE SHOOTER overlay is up so the two texts do not overlap)
		if fposmod(find_t, 0.85) < 0.62 or find_t < 1.44:
			var hint := "FIND THE SHOOTER - TAP HIM"
			var hw := f.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
			m.draw_string_outline(f, Vector2(R * 0.5 - hw * 0.5, 30.0), hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 17, 5, Color(0.3, 0, 0, 0.9))
			m.draw_string(f, Vector2(R * 0.5 - hw * 0.5, 30.0), hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 17, Color(1.0, 0.86, 0.32, 1.0))
	if down_t >= 0.0 and down_t < 1.8:
		var a2 := clampf(1.8 - down_t, 0.0, 1.0)
		var t2 := "SHOOTER DOWN!"
		var w2 := f.get_string_size(t2, HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x
		m.draw_string_outline(f, Vector2(R * 0.5 - w2 * 0.5, 86.0), t2, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, 6, Color(0, 0, 0, 0.7 * a2))
		m.draw_string(f, Vector2(R * 0.5 - w2 * 0.5, 86.0), t2, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color(1.0, 0.86, 0.32, a2))

func set_viewports_frozen(on: bool) -> void:
	_frozen = on
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	if face_vp: face_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	if screen_vp: screen_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	for p in [song_p, bed_p, ann_p, thanks_p, gun_p, anthem_bed_p, crowd_p]:
		if p == null: continue
		var pl: AudioStreamPlayer = p
		if pl.playing: pl.stream_paused = on

# ---------------------------------------------------------------- the big screen's 2D canvas (640 x 360)
class ScreenDraw extends Node2D:
	var a
	func _ct(y: float, s: String, size: int, col: Color, outline := 0, ocol := Color(0, 0, 0, 0.85)) -> void:
		var f := ThemeDB.fallback_font
		var w := f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
		if outline > 0: draw_string_outline(f, Vector2(320.0 - w * 0.5, y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, outline, ocol)
		draw_string(f, Vector2(320.0 - w * 0.5, y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, col)
	func _bg_fancy() -> void:
		# full-screen background; the main text lives in the lower strip (the rectangle the hero's seat sees by default)
		draw_rect(Rect2(0, 0, 640, 360), Color(0.05, 0.025, 0.11, 0.96))
		for i in 5:
			draw_rect(Rect2(0, 18 + i * 9, 640, 9), Color(0.86, 0.13, 0.18, 0.55 - i * 0.09))
			draw_rect(Rect2(0, 292 + i * 9, 640, 9), Color(0.14, 0.22, 0.62, 0.45 - i * 0.08))
	func _seg7(cx: float, cy: float, h: float, digit: int, col: Color) -> void:
		# one seven-segment LED digit (ghost segments faint, lit ones with a soft glow)
		var w := h * 0.56; var t := h * 0.14
		var lit := {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgecd", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
		var on: String = lit[digit]
		var l := cx - w * 0.5; var r := cx + w * 0.5; var tp := cy - h * 0.5; var bt := cy + h * 0.5; var md := cy
		var defs := {
			"a": Rect2(l + t * 1.1, tp, w - 2.2 * t, t),
			"g": Rect2(l + t * 1.1, md - t * 0.5, w - 2.2 * t, t),
			"d": Rect2(l + t * 1.1, bt - t, w - 2.2 * t, t),
			"f": Rect2(l, tp + t * 1.0, t, (h * 0.5) - t * 1.6),
			"b": Rect2(r - t, tp + t * 1.0, t, (h * 0.5) - t * 1.6),
			"e": Rect2(l, md + t * 0.6, t, (h * 0.5) - t * 1.6),
			"c": Rect2(r - t, md + t * 0.6, t, (h * 0.5) - t * 1.6),
		}
		for key in "abcdefg":
			var rc: Rect2 = defs[key]
			if on.contains(key):
				draw_rect(Rect2(rc.position - Vector2(2.0, 2.0), rc.size + Vector2(4.0, 4.0)), Color(col.r, col.g, col.b, 0.22))
				draw_rect(rc, col)
			else:
				draw_rect(rc, Color(col.r, col.g, col.b, 0.08))
	func _clock(cx: float, cy: float, h: float, rem: int, tl: float) -> void:
		# digital clock readout 0:05 .. 0:00: red seven-segment LED digits on the dark panel, blinking colon
		var dw := h * 0.56; var gap := 10.0; var cw := 12.0
		var total := dw * 3.0 + cw + gap * 3.0
		var x := cx - total * 0.5
		var col := Color(1.0, 0.26, 0.18)
		var chars := "0:%02d" % rem
		for ch in chars:
			if ch == ":":
				var ca := 1.0 if fposmod(tl, 1.0) < 0.55 else 0.25
				var s2 := h * 0.115
				draw_rect(Rect2(x + cw * 0.5 - s2 * 0.5, cy - h * 0.22 - s2 * 0.5, s2, s2), Color(col.r, col.g, col.b, ca))
				draw_rect(Rect2(x + cw * 0.5 - s2 * 0.5, cy + h * 0.22 - s2 * 0.5, s2, s2), Color(col.r, col.g, col.b, ca))
				x += cw + gap
			else:
				_seg7(x + dw * 0.5, cy, h, int(ch), col)
				x += dw + gap
	func _draw() -> void:
		if a == null: return
		var mode: String = a.mode
		var full := Rect2(0, 0, 640, 360)
		if mode == "intro" or mode == "announce":
			_bg_fancy()
			# the title card, once, centred on the big screen (was printed twice: top and in the lower strip)
			_ct(176, "DONALD J. TRUMP", 54, Color(1, 1, 1, 0.94), 8)
			_ct(222, "THE STAR-SPANGLED BANNER", 27, Color("ffd32a"), 6)
			# lower strip (the part the hero's seat sees by default): countdown / LIVE TONIGHT, no repeated title
			draw_rect(Rect2(0, 232, 640, 128), Color(0.03, 0.015, 0.08, 0.86))
			if mode == "intro":
				_ct(250, "GET READY", 17, Color("ffd32a"), 4)
				var rem: int = int(clampf(ceil(a.T_INTRO - a.tl), 0.0, 59.0))
				_clock(320.0, 298.0, 50.0, rem, a.tl)
			else:
				_ct(300, "LIVE TONIGHT", 26, Color("ffffff"), 6)
		elif mode == "sing" or mode == "thanks" or mode == "wave":
			draw_texture_rect(a.face_vp.get_texture(), full, false)
		else:
			_bg_fancy()
			draw_rect(Rect2(0, 232, 640, 128), Color(0.03, 0.015, 0.08, 0.86))
			_ct(278, "DONALD J. TRUMP", 42, Color("ffffff"), 8)
			_ct(322, "THE STAR-SPANGLED BANNER", 23, Color("ffd32a"), 5)
		if mode != "dead" and a.msg_on:
			draw_rect(Rect2(0, 222, 640, 138), Color(0, 0, 0, 0.72))
			_ct(300, "FIND THE SHOOTER", 48, Color(1.0, 0.25, 0.2), 10, Color(0.3, 0, 0))
		if mode == "dead":
			draw_rect(full, Color(0.12, 0.01, 0.02, 0.86))
