extends Node
# The Pillar of Jeff (v51): first-person robot-suit boss level.
#   intro  : crazy singing opening cutscene, in-engine 3D (sunset ridge -> green fog -> blue spiral -> black spotlight
#            suit assembly -> whip-cut part study + THRUSTERS ON -> Jeff's verse -> sunburst suit pose -> race up the
#            pillar -> face-off), lyric cards driven by data/data_pillar_audio.json
#   climb  : orbit the pillar base (circle left/right) and slowly climb it (hold up) under Jeff's attacks (note bolts,
#            note rain, SHIT STORM, spotlight sweep); shoot Jeff to stagger him; call-and-response DUETS with Jeff
#   fight  : center stage duel: strafe the stage, shoot, guard, dash; Jeff's rings/laser/bass drop/shit storm, the pink
#            SOUND CAGE + 3 amps, duet #4, then the SUPER PUNCH finisher into pillar_defeat
#   finish : victory (main._finish(true)); armor 0 / timer 0 -> main._finish(false)
# Owns a SubViewport + World3D (like boss.gd/anthem.gd). Built from primitives + jeff_boss.glb + robot_suit.glb.
const SHOW_STAGE_PROPS := false   # the stage speaker stacks + the "JEFF LIVE!" sign (removed on request, 2026-12-21)
const TOP_Y := 238.0             # deck top of the center stage (Jeff's feet): ~200 m above the duet-hall roof hub (~38.5)
const PILLAR_R := 4.2
const STAGE_R := 9.0
const JR := 8.66                 # Jeff roams the stage lip at this radius while you climb (0.34 m inside STAGE_R)
const ORBIT_R := 17.5            # climb camera orbit radius (Jeff stands right on the stage lip so he shows from below)
const CLIMB_Y0 := 2.6            # climb eye height at the base
const CLIMB_Y1 := TOP_Y + 0.6    # climb eye height at the top (238.6; same 60 s climb now 236 m, then swoops onto the stage)
const CLIMB_SPD := (CLIMB_Y1 - 0.02 - CLIMB_Y0) / 59.88   # ~3.94 m/s at 238.6: the 236 m climb still takes ~60 s (lerp ramp included)
const CLIMB_DN := 8.0             # fast drop speed (hold S / ↓): vertical dodge tool (~2x climb speed, costs ~2 s to regain)
const CLIMB_PACE := 0.5           # attack-cooldown tick scale while climbing (stored cd x2 = real wait)
const CLIMB_BEAM_SPD := 0.9       # single spotlight sweep angular speed (rad/s)
const CLIMB_BEAM_SPD2 := 0.82     # twin sweep angular speed (rad/s)
const CLIMB_FOG_TOP := 0.011      # base haze density: hides the stage top 236 m away (~7% visible through 236 m of fog)
const CLIMB_FOG_BASE := 0.0015    # normal arena haze
const CLIMB_FOG_SKY := 0.32       # env.fog_sky_affect while the top is hidden (keeps some sky gradient)
const CLIMB_FOG_COL0 := Color("ff8d55")
const CLIMB_FOG_EN0 := 0.55
const CLIMB_FOG_COL := Color("ffa863")   # warm golden haze while the top is hidden
const CLIMB_FOG_EN := 1.2
const CLIMB_CLEAR_Y := CLIMB_Y1 - 20.0   # climb_h where the haze has fully cleared (the top is revealed)
const CLIMB_HAZE_HOLD := 70.0            # haze stays full until CLIMB_CLEAR_Y - this, then fades out over the last 70 m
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
# intro timeline (134.4 BPM, beat 0.446428571 s, bar 1.785714 s; matches tools/pillar_audio + the default captions below)
const BEAT := 0.446428571
# sub-shot boundaries on the 134.4 BPM grid (32 beats per section): S5 stages, S6 fists -> spin -> sunburst
const S5_STAGE_BEATS := [0.0, 6.0, 13.0, 19.0, 26.0]
const S6_FIST_BEATS := 4.0
const S6_SPIN_START_BEATS := 10.0
const S6_SPIN_BEATS := 6.0
# stage sign lift: clears GIANT ROBOT JEFF's head/antennas in S1-S3 (4.35 m) and S9b (2.9 m under the top title); 0 in Act 1
const SIGN_LIFT_HI := 4.35
const SIGN_LIFT_S9B := 2.9
# restaged intro poses: S2 crouch, S7 charge/rocket, S9a chase set (arm reach, leg kick, roll, look up)
const POSE_CHARGE := {"torso": Vector3(34, 0, 0), "head": Vector3(-30, 0, 0), "shoulder_R": Vector3(-50, 0, -28), "forearm_R": Vector3(64, 0, 0), "fist_R": Vector3(10, 0, 0),
	"shoulder_L": Vector3(-50, 0, 28), "forearm_L": Vector3(64, 0, 0), "fist_L": Vector3(10, 0, 0), "thigh_L": Vector3(66, 0, 10), "shin_L": Vector3(-108, 0, 0), "thigh_R": Vector3(66, 0, -10), "shin_R": Vector3(-108, 0, 0)}
const POSE_ROCKET := {"torso": Vector3(-6, 0, 0), "head": Vector3(-18, 0, 0), "shoulder_L": Vector3(0, 0, 14), "shoulder_R": Vector3(0, 0, -14), "forearm_L": Vector3(6, 0, 0), "forearm_R": Vector3(6, 0, 0),
	"thigh_L": Vector3(-6, 0, 3), "thigh_R": Vector3(-6, 0, -3), "shin_L": Vector3(10, 0, 0), "shin_R": Vector3(10, 0, 0)}
const POSE_REACH := {"torso": Vector3(-10, 10, 0), "head": Vector3(-18, -12, 0), "shoulder_R": Vector3(162, 0, -14), "forearm_R": Vector3(18, 0, 0), "fist_R": Vector3(10, 0, 0),
	"shoulder_L": Vector3(-42, 0, 34), "forearm_L": Vector3(46, 0, -18), "thigh_L": Vector3(-28, 0, 8), "shin_L": Vector3(34, 0, 0), "thigh_R": Vector3(14, 0, -6), "shin_R": Vector3(22, 0, 0)}
const POSE_KICK := {"torso": Vector3(-18, -14, 6), "head": Vector3(-16, 10, 0), "shoulder_R": Vector3(52, 0, -42), "forearm_R": Vector3(24, 0, 0),
	"shoulder_L": Vector3(-34, 0, 48), "forearm_L": Vector3(30, 0, 0), "thigh_L": Vector3(64, 0, 10), "shin_L": Vector3(-8, 0, 0), "thigh_R": Vector3(-22, 0, -6), "shin_R": Vector3(30, 0, 0)}
const POSE_ROLL := {"torso": Vector3(24, 0, 0), "head": Vector3(12, 0, 0), "shoulder_R": Vector3(86, 0, -16), "forearm_R": Vector3(78, 0, 0),
	"shoulder_L": Vector3(86, 0, 16), "forearm_L": Vector3(78, 0, 0), "thigh_L": Vector3(46, 0, 8), "shin_L": Vector3(-64, 0, 0), "thigh_R": Vector3(42, 0, -8), "shin_R": Vector3(-58, 0, 0)}
const POSE_LOOK := {"torso": Vector3(-8, 6, 0), "head": Vector3(-30, 10, 0), "shoulder_R": Vector3(-18, 0, -24), "forearm_R": Vector3(26, 0, 0),
	"shoulder_L": Vector3(-18, 0, 24), "forearm_L": Vector3(26, 0, 0), "thigh_L": Vector3(-10, 0, 6), "shin_L": Vector3(20, 0, 0), "thigh_R": Vector3(8, 0, -6), "shin_R": Vector3(14, 0, 0)}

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
const POSE_DIVE := {"torso": Vector3(-14, 0, 0), "head": Vector3(16, 0, 0), "shoulder_L": Vector3(-58, 0, 26), "shoulder_R": Vector3(-58, 0, -26), "forearm_L": Vector3(14, 0, 0), "forearm_R": Vector3(14, 0, 0), "thigh_L": Vector3(-12, 0, 6), "thigh_R": Vector3(-12, 0, -6), "shin_L": Vector3(18, 0, 0), "shin_R": Vector3(12, 0, 0)}
const POSE_HIPS := {"torso": Vector3(-3, 0, 0), "head": Vector3(4, 0, 0), "shoulder_L": Vector3(-12, 0, 30), "forearm_L": Vector3(98, 0, -24), "shoulder_R": Vector3(-12, 0, -30), "forearm_R": Vector3(98, 0, 24)}
const POSE_DOUBLE := {"torso": Vector3(-6, 0, 0), "head": Vector3(6, 0, 0), "shoulder_R": Vector3(156, 0, -18), "forearm_R": Vector3(12, 0, 0), "fist_R": Vector3(12, 0, 0),
	"shoulder_L": Vector3(156, 0, 18), "forearm_L": Vector3(12, 0, 0), "fist_L": Vector3(12, 0, 0), "thigh_L": Vector3(0, 0, 12), "thigh_R": Vector3(0, 0, -12)}
const POSE_SKY := {"torso": Vector3(-9, -6, 0), "head": Vector3(4, 6, 0), "shoulder_R": Vector3(184, 0, -8), "forearm_R": Vector3(4, 0, 0), "fist_R": Vector3(0, 0, 0),
	"shoulder_L": Vector3(-10, 0, 32), "forearm_L": Vector3(100, 0, -24), "thigh_L": Vector3(0, 0, 12), "thigh_R": Vector3(0, 0, -10)}
# one signature pose pair per chorus caption line (alternating every 4 beats = BEAT2 * 4)
const CHORUS_S6 := [[POSE_HERO, POSE_HERO2], [POSE_HERO, POSE_HERO2], [POSE_DOUBLE, POSE_HERO], [POSE_SKY, POSE_HERO2]]
const CHORUS_S8 := [[POSE_HERO, POSE_HERO2], [POSE_SKY, POSE_HERO2], [POSE_DOUBLE, POSE_HERO], [POSE_SKY, POSE_DOUBLE]]
const JFALL := {"pillar_point": "point", "pillar_beckon": "double_take", "pillar_clap_sing": "sing", "pillar_cast": "vogue", "pillar_throw": "thrust",
	"pillar_stagger": "hit", "pillar_dance_groove": "dance", "pillar_dance_disco": "disco_point", "pillar_dance_vogue": "vogue", "pillar_dance_hype": "dance", "pillar_dance_spin": "spin_drop", "pillar_shit": "duo_shit", "pillar_defeat": "knockout", "pillar_idle": "idle"}
const JLOOPS := ["pillar_point", "pillar_beckon", "pillar_clap_sing", "pillar_dance_groove", "pillar_dance_disco", "pillar_dance_vogue", "pillar_dance_hype", "pillar_dance_spin", "pillar_idle", "idle", "dance", "sing", "twerk", "spin_drop"]
const CLIMB_SEQ := [
	["shit", "bolts", "notes", "sweep"],                              # phase 0: 4-15 m
	["sweep", "volley", "shit", "notes", "twin_sweep", "bolts"],      # phase 1: 15-30 m
	["twin_sweep", "shit", "volley", "notes", "sweep", "bolts"],      # phase 2: 70-238 m (fastest)
]
const CLIMB_STAGE_H := [CLIMB_Y0 + 0.36 * (CLIMB_Y1 - CLIMB_Y0), CLIMB_Y0 + 0.70 * (CLIMB_Y1 - CLIMB_Y0)]   # phase 0/1/2 boundaries (~21.7 s / ~42.0 s)
const CLIMB_MILESTONES := [
	[CLIMB_Y0 + 0.25 * (CLIMB_Y1 - CLIMB_Y0), "25% — HEATING UP!", 150],
	[CLIMB_Y0 + 0.50 * (CLIMB_Y1 - CLIMB_Y0), "50% — HALFWAY!", 250],
	[CLIMB_Y0 + 0.75 * (CLIMB_Y1 - CLIMB_Y0), "75% — FINAL RUSH!", 350],
	[CLIMB_Y0 + 0.93 * (CLIMB_Y1 - CLIMB_Y0), "93% — ALMOST THERE!", 400],
]
const CLIMB_BANDS := 20           # band pulse every 3rd neon shaft band (shaft bands every 4 m): y = 6, 18, ..., 234
const CLIMB_BAND_Y := 6.0
const CLIMB_BAND_DY := 12.0
const FIGHT_SEQ := ["rings", "laser", "shit", "bass", "rings", "laser", "shit"]
const DUET_H := [CLIMB_Y0 + 0.30 * (CLIMB_Y1 - CLIMB_Y0), CLIMB_Y0 + 0.56 * (CLIMB_Y1 - CLIMB_Y0), CLIMB_Y0 + 0.81 * (CLIMB_Y1 - CLIMB_Y0)]   # ~18.1 / 33.6 / 48.6 s
const AMP_POS := [Vector3(-4.9, TOP_Y, 1.2), Vector3(0.0, TOP_Y, 4.4), Vector3(4.9, TOP_Y, 1.2)]
const RIDGE_POS := Vector3(10.5, 0.62, 31.0)
const FALL_CAPS := [
	{"t": 14.6, "d": 5.6, "text": "I'm not dead mother fucker. I'm gayest of all!", "who": "jeff"},
	{"t": 22, "d": 5.9, "text": "Jeff is gay, so gay — I'm the king of the show!", "who": "jeff"},
	{"t": 29.143, "d": 5.9, "text": "Gayness trumps all, I'm a fucking fag!", "who": "jeff"},
	{"t": 36.286, "d": 5.9, "text": "Gayness is the best trait of all!", "who": "jeff"},
	{"t": 43.429, "d": 5.9, "text": "I am the Fag, and I'm ten feet tall!", "who": "jeff"},
	{"t": 50.571, "d": 3.4, "text": "I am ten feet tall tall tall!", "who": "jeff"},
	{"t": 54.143, "d": 3.4, "text": "Eat my robot anus!", "who": "jeff"},
	{"t": 57.714, "d": 3.4, "text": "Try to climb, I'll shit you right down!", "who": "jeff"},
	{"t": 61.286, "d": 3.4, "text": "I could shit a rainbow, bow down!", "who": "jeff"},
	{"t": 64.857, "d": 3.4, "text": "GO! GO! GO!", "who": "jeff"},
	{"t": 68.429, "d": 3.4, "text": "GO! GO! GO!", "who": "jeff"},
	{"t": 72, "d": 3.4, "text": "GO! GO! GO!", "who": "jeff"},
	{"t": 75.571, "d": 3.5, "text": "GO! GO! GO! — GO!", "who": "jeff"},
	{"t": 79.143, "d": 5.9, "text": "Where did I get this suit? Oh well, let's climb!", "who": "suit"},
	{"t": 86.286, "d": 5.9, "text": "Up the tall pillar, a gay fucking guy!", "who": "suit"},
	{"t": 93.429, "d": 3.4, "text": "Suit up, suit up, here I come!", "who": "suit"},
	{"t": 97, "d": 3.4, "text": "My cock throbbing, watch it grow!", "who": "suit"},
	{"t": 100.571, "d": 3.4, "text": "I'm so hard, but not for this idol!", "who": "suit"},
	{"t": 104.143, "d": 3.4, "text": "I'm so horny, these powerful guns!", "who": "suit"},
	{"t": 107.714, "d": 5.9, "text": "Hand on my dick, up the pillar!", "who": "suit"},
	{"t": 114.857, "d": 5.9, "text": "Power to the max, Thrusters on!", "who": "suit"},
	{"t": 122, "d": 3.4, "text": "I'm the best — yes, I'm coming for Jeff!", "who": "suit"},
	{"t": 125.571, "d": 3.4, "text": "Ten feet tall? I'm not impressed!", "who": "suit"},
	{"t": 129.143, "d": 3.4, "text": "One tall pillar, one annoying fag!", "who": "suit"},
	{"t": 132.714, "d": 3.4, "text": "Thrusters on, take the crown!", "who": "suit"},
	{"t": 136.286, "d": 3.45, "text": "GO! GO! GO!", "who": "jeff"},
	{"t": 139.857, "d": 3.45, "text": "GO! GO! GO!", "who": "jeff"},
	{"t": 143.429, "d": 7.14, "text": "GO! GO! GO! Die you idol!", "who": "suit"},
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
var int_ilen := 150.5714
# intro timeline marks (read from data_pillar_audio.json intro.marks; defaults match the v52 150.57 s / 134.4 BPM cutscene)
var mk_rise_s := 1.5
var mk_rise_e := 8.8
var mk_lights := 9.2
var mk_getup := 11.6
var mk_sing := 14.6
var mk_sing_e := 20.4
var mk_fog := 20.6
var mk_drop := 22.0
var mk_s1 := 22.0
var mk_s2 := 36.2857
var mk_s3 := 50.5714
var mk_s4 := 64.8571
var mk_s5 := 79.1429
var mk_s6 := 93.4286
var mk_s7 := 107.7143
var mk_s8 := 122.0
var mk_s9 := 136.2857
var mk_end := 150.5714
var intro_song_t := 0.0
var _intro_sim_t: float = 0.0
var _intro_clock_ready: bool = false
var _intro_wall_last: int = 0
var _intro_win_wall: float = 0.0
var _intro_win_raw: float = 0.0
var _intro_realtime: bool = true
var just_t: float = 0.0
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
var seat_hero: Node3D
var stage_grp: Node3D
var pillar_grp: Node3D
var jsc := JSCALE
var jskel: Skeleton3D
var jarmor: Dictionary = {}
var jrest: Dictionary = {}
var armor_meshes: Array = []
var armor_all := false
var am_sph_lods: Dictionary = {}
var am_rbox_cache: Dictionary = {}
var world: Node3D
var jeff: Node3D
var jap: AnimationPlayer
var suit: Node3D
var burst: Node3D
var beam_mesh: MeshInstance3D
var cage_node: Node3D
var amp_nodes: Array = []
var dancer_grp: Node3D
var dancers: Array = []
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
var combo := 0
var combo_t := 0.0
var bass_fx := 0.0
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
var beam_dual := false
var beam_y := 0.0
var beam2_mesh: MeshInstance3D
var volley_armed := false
var volley_gap := 0.0
var volley_t := 0.0
var climb_atk_hit := false
var climb_mercy := 0.0
var climb_band_i := 0
var climb_band_pulse := 0.0
var climb_band_n := 0
var climb_mile := 0
var climb_flash := 0.0
var climb_kick := 0.0
var climb_hit_pulse := 0.0
var _climb_tell_t := 0.0
var _climb_rings: Array = []
var _beat_rings: Array = []
var _qa_bot_nodesc := OS.get_environment("PILLAR_BOT_NODESC") == "1"
var _qa_bot_nodge := OS.get_environment("PILLAR_BOT_NODGE") == "1"   # QA probe: climb straight up in-lane to confirm hazards can hit
var _climb_clean_pending := false
var _climb_clean_t := 0.0
var climb_clean_n := 0
var _climb_seq_stage := 0
var _sweep_alt := 1.0
var climb_atk_counts: Dictionary = {}
var _bot_down := false
var _bot_dbg_t := 0.0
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
var _flash_v := 0.0
var _spot_v := 0.0
var _speed_v := 0.0
var _bars_v := 0.0
var _petal_v := 0.0
var _fade_v := 0.0
var _mats: Dictionary = {}
var sun_parts: Dictionary = {}
var sun_meta: Dictionary = {}
var sun_rot0: Dictionary = {}
var arena_node: Node3D
var arena_loaded := false
# intro FX state (pillar rise surges, armour slam, suit assembly, thrusters on)
const RISE_DROP := -(TOP_Y + 16.0) # whole pillar (sign / lantern crest ~ TOP_Y+9) starts hidden below the floor (≈ -254 m travel)
const HALL_ROOF_R := 21.0          # roof hole radius in the reused Jeff & Patrick song hall (clears the r 17.5 seat-lift orbit + stage r 9)
const ROOF_TOP_HIT := 36.5         # world y where the rising stage's crest (sign / lanterns at local TOP_Y+8.8) meets the roof cap
const ROOF_BREAK_RU := 1.0 - (TOP_Y + 8.8 - ROOF_TOP_HIT) / (TOP_Y + 16.0)   # rise progress at the punch-through (~0.172 -> ~3.7 s)
const HallScript := preload("res://scripts/boss_hall.gd")

# constants boss_hall.gd reads from boss.gd (same layout as the duet hall; only the fields boss_hall touches)
class HallShim:
	var EDGE := 13.0
	var ROW0 := 2.0
	var ROW_P := 0.95
	var ROW_RISE := 0.62
	var ROWS := 21
	var UP_GAP := 3.0
	var UP_ROWS := 14
	var UP_RISE := 0.74
	var UP_STEP := 1.6
	var HERO_ROW := 17
	var DECK := 10.0
	var STAGE_BACK := -7.0
	var BOSS_S := 2.8
	var BEAT := 0.446428571
var sun_disc: MeshInstance3D
var _fx_ready := false
var _rock_meshes: Array = []
var _rock_mats: Array = []
var _rise_chunks: Array = []
var _rise_dust: Array = []
var _rise_base: MeshInstance3D
var _rise_cracks: Array = []
var _rise_rings: Array = []
var _rise_base_mat: StandardMaterial3D
var _rise_crack_mat: StandardMaterial3D
var _rise_lamp_mat: StandardMaterial3D
var _ring_i := 0
var _suit_rings: Array = []
var _sring_i := 0
var _comet: Node3D
var _comet_v := 0.0                 # S4c comet overlay amount (glow + dive streaks); _streak_v stays S7/S9a only
var _comet_p := Vector3.ZERO        # S4c comet world position this frame (projected in _intro_draw)
var _comet_fw := Vector3.FORWARD    # S4c comet travel direction (world)
var suit_par: Dictionary = {}
var _asm_st := -1
var _asm_age := 99.0
var _asm_prev_st := -1
var _asm_prev_age := 99.0
var _act1_flags := 0
var _core_v := 0.0
var _core_s := 1.0
var _streak_v := 0.0
var _rocket_v := 0.0
var _line_pop := 0.0
var _s9b_v := 0.0
var _s6_power_fired: bool = false
var _s7_wind_fired: bool = false
var _s7_dash_fired: bool = false
var _s7_punch_fired: bool = false
var _s5_stage_seen: int = -1
var _s5_fx_step: int = -1
var _s2_fx_step: int = -1
var _s7_launch_t0: float = -99.0
var _s7_banner_fired: bool = false
var _flame_L: MeshInstance3D
var _flame_R: MeshInstance3D
var _flame_mesh: CylinderMesh
var _flame_mat_out: StandardMaterial3D
var _flame_mat_in: StandardMaterial3D
var _flame_on: bool = false
var _offset_log: bool = OS.get_environment("PILLAR_OFFSET_LOG") == "1"
var _offset_next: float = 0.0
var sign_grp: Node3D
var _glow_grad_tex: GradientTexture2D
var _glow_on := false
var _glow_k := -1.0
var _stars_root: Node3D
var _stars: Array = []
var _planet: Node3D
var hall = null                   # HallScript instance (Jeff & Patrick song hall reused as the Pillar stadium)
var hall_ready := false
var _roof_broken := false
var _roof_break_t := -1.0
var _roof_shards: Array = []
var _hole_shaft: MeshInstance3D
var _hole_shaft_mat: StandardMaterial3D
var _hole_dust: Array = []
var _act1_rumble_n := -1
var jeff_ids: Array = []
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
	_set_cam(Vector3(7.4, 2.6, 33.0), Vector3(0, 1.6, 0), 58.0)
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
	sun_disc = MeshInstance3D.new(); sun_disc.mesh = sdisc; sun_disc.position = sunpos.normalized() * 420.0 + Vector3(0, TOP_Y, 0)
	sun_disc.material_override = _get_mat(Color("ffe08a"), "sky")
	sun_disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	vp.add_child(sun_disc)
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

# ---------------------------------------------------------------- optional GLB set pieces (sunburst + arena, palette-recoloured)
func _load_palette(path: String) -> Dictionary:
	if not FileAccess.file_exists(path): return {}
	var f := FileAccess.open(path, FileAccess.READ)
	var j = JSON.parse_string(f.get_as_text())
	if typeof(j) != TYPE_DICTIONARY: return {}
	if j.has("nodes") and typeof(j["nodes"]) == TYPE_DICTIONARY: return j
	var out := {"nodes": {}}
	for k in j:
		if typeof(j[k]) == TYPE_DICTIONARY: out["nodes"][k] = j[k]
	return out

func _pal_key(nodes: Dictionary, nm: String, pn: String) -> String:
	var best := ""
	var bl := 0
	for k in nodes:
		var ks := String(k)
		if ks == "" or ks == "origin": continue
		if nm == ks or pn == ks: return ks
		if nm.begins_with(ks) or pn.begins_with(ks):
			if ks.length() > bl:
				best = ks; bl = ks.length()
	return best

func _load_sunburst() -> bool:
	if not ResourceLoader.exists("res://art/pillar_sunburst.glb"): return false
	var ps: PackedScene = ResourceLoader.load("res://art/pillar_sunburst.glb")
	if ps == null: return false
	var n: Node3D = ps.instantiate()
	burst = n
	burst.name = "Burst"
	burst.visible = false
	vp.add_child(burst)
	var pal: Dictionary = _load_palette("res://art/pillar_sunburst.json").get("nodes", {})
	var by_name := {}
	for c in burst.find_children("*", "MeshInstance3D", true, false):
		var m := c as MeshInstance3D
		if m == null: continue
		var nm := String(m.name)
		var pn := String(m.get_parent().name) if m.get_parent() != null else nm
		by_name[nm] = m
		if pn != String(burst.name): by_name[pn] = m
		var key := _pal_key(pal, nm, pn)
		if key != "":
			var ent: Dictionary = pal[key]
			var kind := str(ent.get("kind", "neon"))
			m.material_override = _get_mat(Color(str(ent.get("color", "#ffd23a"))), "lit" if kind == "lit" else "sky")
		else:
			m.material_override = _get_mat(Color("ffd23a"), "sky")
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# top-level animatable components: any node whose name matches a palette key
	for k in pal:
		var ks := String(k)
		if ks == "" or ks == "origin": continue
		var nd: Node3D = null
		if by_name.has(ks): nd = by_name[ks]
		else: nd = _find_named(burst, ks)
		if nd != null:
			sun_parts[ks] = nd
			sun_meta[ks] = pal[k]
			sun_rot0[ks] = nd.rotation
	return true

# ---------------------------------------------------------------- 3D world
func _build_world() -> void:
	world = Node3D.new()
	world.name = "World"
	vp.add_child(world)
	# outer ground + the Jeff & Patrick song hall reused as the Pillar stadium (steep horseshoe stands + fans, walls,
	# roof trusses + breakable roof cap) — replaces the old open pillar_arena.glb stadium
	_cyl(world, 150, 150, 0.1, Vector3(0, -0.75, 0), Color("1d2a33"), Vector3.ZERO, "lit", 32)
	_build_hall()
	# the dark pit the pillar rises out of (static ground level) + the rising pillar group (pillar shaft + stage + decorations)
	_cyl(world, 8.9, 8.9, 0.06, Vector3(0, 0.075, 0), Color("07060f"), Vector3.ZERO, "lit", 40)
	_tor(world, 8.75, 9.15, Vector3(0, 0.1, 0), C_YEL, Vector3.ZERO, "neon", 48)
	pillar_grp = Node3D.new(); pillar_grp.name = "Pillar"; world.add_child(pillar_grp)
	# ---- the pillar
	var ph := TOP_Y - 0.8
	_cyl(pillar_grp, PILLAR_R, PILLAR_R * 1.02, ph, Vector3(0, ph * 0.5, 0), Color("2c4a6e"), Vector3.ZERO, "lit", 28)
	_cyl(pillar_grp, 8.2, 9.2, 2.4, Vector3(0, 1.2, 0), Color("1b2242"), Vector3.ZERO, "lit", 32)
	_tor(pillar_grp, 8.1, 8.5, Vector3(0, 2.42, 0), C_CYAN, Vector3.ZERO, "neon", 48)
	_tor(pillar_grp, 8.6, 8.95, Vector3(0, 0.08, 0), C_PINK, Vector3.ZERO, "neon", 48)
	# neon bands every 4 m up the full 238 m shaft (y = 6 .. 234, 58 bands; top ones tuck under the stage skirt)
	var n_bands := int(floor((ph - 8.0) / 4.0)) + 1
	for k in n_bands:
		var yb := 6.0 + float(k) * 4.0
		_cyl(pillar_grp, 4.52, 4.52, 0.55, Vector3(0, yb, 0), Color("4a2f80") if k % 2 == 0 else Color("2f3c8a"), Vector3.ZERO, "lit", 24)
		_cyl(pillar_grp, 4.56, 4.56, 0.16, Vector3(0, yb - 0.36, 0), C_CYAN if k % 2 == 0 else C_PINK, Vector3.ZERO, "neon", 24)
	# vertical neon strips alternating around the pillar
	for k in 4:
		var av := TAU * float(k) / 4.0 + 0.785
		_box(pillar_grp, Vector3(0.34, ph - 2.0, 0.2), Vector3(sin(av) * 4.62, 2.4 + ph * 0.5, cos(av) * 4.62), C_PINK if k % 2 == 0 else C_YEL, Vector3(0, rad_to_deg(av), 0), "neon")
	# ground speaker towers around the base (outside the orbit)
	for k in 4:
		var aw := TAU * float(k) / 4.0 + 1.05
		var tp := Vector3(sin(aw) * 33.0, 0, cos(aw) * 33.0)
		_box(world, Vector3(3.0, 7.0, 3.0), tp + Vector3(0, 3.5, 0), Color("1a1830"), Vector3(0, rad_to_deg(aw), 0))
		_box(world, Vector3(3.05, 0.34, 3.05), tp + Vector3(0, 7.1, 0), C_PINK if k % 2 == 0 else C_CYAN, Vector3(0, rad_to_deg(aw), 0), "neon")
		_cyl(world, 0.85, 0.4, 0.4, tp + Vector3(sin(aw) * 1.35, 4.7, cos(aw) * 1.35), Color("2c2c44"), Vector3(90, rad_to_deg(aw), 0), "lit", 12)
		_cyl(world, 0.85, 0.4, 0.4, tp + Vector3(sin(aw) * 1.35, 2.5, cos(aw) * 1.35), Color("2c2c44"), Vector3(90, rad_to_deg(aw), 0), "lit", 12)
	# ---- the center stage (own node so shot A of the intro can raise it out of the pillar)
	stage_grp = Node3D.new(); stage_grp.name = "Stage"; pillar_grp.add_child(stage_grp)
	_cyl(stage_grp, STAGE_R, STAGE_R, 1.6, Vector3(0, TOP_Y - 0.8, 0), Color("1a1a44"), Vector3.ZERO, "lit", 40)
	_cyl(stage_grp, 4.8, STAGE_R, 3.0, Vector3(0, TOP_Y - 1.6 - 1.5, 0), Color("221a52"), Vector3.ZERO, "lit", 36)
	_tor(stage_grp, 7.0, 7.28, Vector3(0, TOP_Y - 2.05, 0), C_PINK, Vector3.ZERO, "neon", 40)
	_tor(stage_grp, 5.5, 5.72, Vector3(0, TOP_Y - 3.05, 0), C_YEL, Vector3.ZERO, "neon", 36)
	_tor(stage_grp, STAGE_R - 0.28, STAGE_R + 0.1, Vector3(0, TOP_Y + 0.02, 0), C_PINK, Vector3.ZERO, "neon", 56)
	_tor(stage_grp, 6.1, 6.4, Vector3(0, TOP_Y + 0.03, 0), C_CYAN, Vector3.ZERO, "neon", 48)
	_tor(stage_grp, STAGE_R - 0.42, STAGE_R - 0.08, Vector3(0, TOP_Y - 1.58, 0), C_CYAN, Vector3.ZERO, "neon", 52)
	_cyl(stage_grp, 3.1, 3.1, 0.05, Vector3(0, TOP_Y + 0.03, 0), Color("2a3568"), Vector3.ZERO, "lit", 32)
	_tor(stage_grp, 3.0, 3.25, Vector3(0, TOP_Y + 0.06, 0), C_YEL, Vector3.ZERO, "neon", 40)
	# stage speaker stacks (user 2026-12-21: no speakers and no JEFF LIVE sign on the stage - the dancers take that space; SHOW_STAGE_PROPS = true brings them back)
	var spk_grp := Node3D.new(); spk_grp.name = "StageSpeakers"; stage_grp.add_child(spk_grp)
	for k in 3:
		var aq := PI + (float(k) - 1.0) * 1.0
		var sp := Vector3(sin(aq) * 6.7, TOP_Y, cos(aq) * 6.7)
		_box(spk_grp, Vector3(2.3, 2.9, 1.6), sp + Vector3(0, 1.45, 0), Color("15121f"), Vector3(0, rad_to_deg(aq), 0))
		var fc := Vector3(-sin(aq), 0, -cos(aq))
		for yy in [0.85, 2.05]:
			_cyl(spk_grp, 0.72, 0.62, 0.3, sp + fc * 0.85 + Vector3(0, yy, 0), Color("2d2d44"), Vector3(90, rad_to_deg(aq), 0), "lit", 14)
		_box(spk_grp, Vector3(2.35, 0.22, 1.65), sp + Vector3(0, 2.98, 0), C_CYAN if k % 2 == 0 else C_PINK, Vector3(0, rad_to_deg(aq), 0), "neon")
	# fake volumetric spotlight cones from the stage rim: soft, one-sided alpha cones that fade to nothing at BOTH ends
	# (cull_back: no open-mouth inner circle; blend_mix: overlapping beams do not sum into a glare)
	var beam_sh := Shader.new()
	beam_sh.code = "shader_type spatial;\nrender_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;\nuniform vec4 beam_col : source_color = vec4(1.0, 0.86, 0.55, 1.0);\nuniform float strength = 0.24;\nvoid fragment() {\n\tfloat facing = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);\n\tfloat y = clamp(UV.y, 0.0, 1.0);\n\tfloat along = smoothstep(0.0, 0.46, y) * (1.0 - smoothstep(0.54, 1.0, y));\n\tALBEDO = beam_col.rgb;\n\tALPHA = strength * along * pow(facing, 1.7);\n}\n"
	var beam_mat := ShaderMaterial.new()
	beam_mat.shader = beam_sh
	for k in 4:
		var ac := PI + (float(k) - 1.5) * 0.52
		var cp := Vector3(sin(ac) * 8.2, TOP_Y + 7.2, cos(ac) * 8.2)
		var bcm := CylinderMesh.new(); bcm.top_radius = 0.36; bcm.bottom_radius = 1.9; bcm.height = 15.0; bcm.radial_segments = 24; bcm.rings = 1
		bcm.cap_top = false; bcm.cap_bottom = false
		var cone := MeshInstance3D.new(); cone.mesh = bcm; cone.material_override = beam_mat; cone.position = cp
		cone.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		stage_grp.add_child(cone)
		cone.rotation = Vector3(0, -ac, 0) * Basis.from_euler(Vector3(deg_to_rad(-24.0), 0, 0))
	# neon sign behind Jeff (own node so the intro can lift it clear of giant robot Jeff)
	sign_grp = Node3D.new(); sign_grp.name = "Sign"; stage_grp.add_child(sign_grp)
	_box(sign_grp, Vector3(8.4, 2.6, 0.45), Vector3(0, TOP_Y + 6.6, -8.1), Color("141126"), Vector3(0, 0, 0))
	_box(sign_grp, Vector3(8.7, 0.18, 0.2), Vector3(0, TOP_Y + 7.95, -7.9), C_PINK, Vector3.ZERO, "neon")
	_box(sign_grp, Vector3(8.7, 0.18, 0.2), Vector3(0, TOP_Y + 5.25, -7.9), C_CYAN, Vector3.ZERO, "neon")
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
	sign_grp.add_child(lb)
	for k in 3:
		_sph(sign_grp, 0.42, Vector3(-5.1 + float(k) * 5.1, TOP_Y + 8.55, -7.9), C_PINK if k != 1 else C_YEL, "sky", 10)
	if not SHOW_STAGE_PROPS:
		spk_grp.free(); sign_grp.free(); sign_grp = null     # sign_grp stays null: every other use is guarded by `if sign_grp:`
	_build_dancers()
	# climb beam (spotlight sweep) + markers, hidden until used
	beam_mesh = _cyl(world, 0.62, 0.62, 11.0, Vector3(0, 0, 0), Color("ff5fae"), Vector3.ZERO, "neon", 12)
	beam_mesh.visible = false
	_build_seat_lift()
	_build_rise_fx()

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
	_build_seat_hero()

# The seated hero is the real vaquero (hero3d.gd: the jacket, hat, hair and rebuilt face of the in-game hero), not the raw
# character_skinned.glb (old head, no wardrobe: user 2026-12-21 "old hero model"). hero3d builds the whole character in its
# own SubViewport; we take its control rig (`root`) + the skinned glb scene (`rig_scene`) out of that viewport and hang them on
# the seat. The pose code's `back` flag turns him half a turn so he faces -Z, the way the seat's eye looks.
var _seat_h3d = null
func _build_seat_hero() -> void:
	if seat_lift == null or seat_hero != null: return
	var hs = load("res://scripts/hero3d.gd")
	if hs == null: return
	var h = hs.new()
	add_child(h)                                   # _ready builds the character
	if h.root == null or h.vp == null:
		h.queue_free(); return
	h.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED   # its own (now empty) viewport never needs to draw
	h.portrait_on = false
	h.back = true                                  # faces -Z (his eyes are the seat camera)
	h.yaw = 0.0
	var pivot := Node3D.new(); pivot.name = "SeatHero"
	seat_lift.add_child(pivot)
	var seat_was := seat_lift.visible
	seat_lift.visible = true                       # _rig_sync copies "is every parent visible" onto the skinned meshes: do it while the chain is visible
	for nd in [h.root, h.rig_scene]:
		if nd != null and nd.get_parent() != null:
			nd.get_parent().remove_child(nd)
			pivot.add_child(nd)
	# seated pose: pose() once (arms, spine, head), then fold the legs: hips forward, knees back
	h.pose(0.0)
	for sd in ["l", "r"]:
		var d := -1.0 if sd == "l" else 1.0
		(h.j["hip_" + sd] as Node3D).rotation = Vector3(-1.50, 0.0, -0.05 * d)
		(h.j["knee_" + sd] as Node3D).rotation = Vector3(1.50, 0.0, 0.0)
		(h.j["ankle_" + sd] as Node3D).rotation = Vector3(0.0, 0.0, 0.0)
	(h.j["pelvis"] as Node3D).rotation = Vector3.ZERO
	(h.j["pelvis"] as Node3D).position = Vector3(0.0, 0.82, 0.0)
	h._rig_sync()
	seat_lift.visible = seat_was
	pivot.position = Vector3(0.0, SEAT_HERO_DY, SEAT_HERO_DZ)
	pivot.visible = false
	seat_hero = pivot
	_seat_h3d = h

const SEAT_HERO_DY := -0.28      # hips onto the cushion top (y 0.56): pelvis joint is 0.82 above his feet
const SEAT_HERO_DZ := 0.20       # a little forward of the backrest (z 0.62)

# ---------------------------------------------------------------- the stadium: Jeff & Patrick song hall (boss_hall.gd) in pillar mode
func _build_hall() -> void:
	if hall == null:
		hall = HallScript.new()
		hall.pillar_mode = true
	hall.build(world, HallShim.new())
	hall_ready = true
	arena_loaded = false

# jump into gameplay (any path): the hall is already in its after-the-break state — hole open, roof cap hidden, no debris
func _hall_aftermath() -> void:
	_roof_broken = true
	if hall != null and hall.roof_cap_root != null and is_instance_valid(hall.roof_cap_root):
		hall.roof_cap_root.visible = false
	for c in _roof_shards:
		var n: MeshInstance3D = c.n
		if n != null and is_instance_valid(n) and n.visible: n.visible = false
	for d in _hole_dust:
		var n2: MeshInstance3D = d.n
		if n2 != null and is_instance_valid(n2) and n2.visible: n2.visible = false
	if _hole_shaft:
		_hole_shaft.visible = false
		_hole_shaft_mat.albedo_color.a = 0.0
	_act1_rumble_n = -1

# ---------------------------------------------------------------- intro FX: pillar-rise rings/debris, roof-break shards, armour slam rings, redline comet
func _build_rise_fx() -> void:
	# low-poly rock debris (3 shared meshes, 4 shared materials) flung out of the pit by each heave
	var rock := SphereMesh.new(); rock.radius = 1.0; rock.height = 2.0; rock.radial_segments = 5; rock.rings = 3
	var rock2 := BoxMesh.new(); rock2.size = Vector3(1.0, 0.72, 0.88)
	var rock3 := CylinderMesh.new(); rock3.top_radius = 0.62; rock3.bottom_radius = 0.86; rock3.height = 1.0; rock3.radial_segments = 5; rock3.rings = 1
	_rock_meshes = [rock, rock2, rock3]
	_rock_mats = [_get_mat(Color("3b3552"), "lit"), _get_mat(Color("5c3d4c"), "lit"), _get_mat(Color("2a2540"), "lit"), _get_mat(Color("ff7a2f"), "sky")]
	var rng := RandomNumberGenerator.new(); rng.seed = 20771
	for i in 44:
		var bi := 0 if i < 8 else (1 if i < 17 else (2 if i < 26 else 3))
		var mesh := MeshInstance3D.new()
		mesh.mesh = _rock_meshes[i % 3]
		mesh.material_override = _rock_mats[3 if i % 11 == 0 else (i % 3)]
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mesh.visible = false
		world.add_child(mesh)
		_rise_chunks.append({"n": mesh, "b": bi, "a": rng.randf_range(0.0, 0.62), "ang": rng.randf_range(0.0, TAU),
			"vr": rng.randf_range(3.0, 13.0), "vy": rng.randf_range(9.5, 21.0), "sz": rng.randf_range(0.3, 0.95),
			"sp": Vector3(rng.randf_range(-4.5, 4.5), rng.randf_range(-3.0, 3.0), rng.randf_range(-4.5, 4.5)),
			"r0": rng.randf_range(6.3, 9.1), "sy": rng.randf_range(0.6, 1.25)})
	# rushing dust columns hugging the pit rim (translucent cones cycling up while the pillar climbs)
	var dust_mat := StandardMaterial3D.new()
	dust_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dust_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dust_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	dust_mat.albedo_color = Color(0.9, 0.68, 0.5, 0.085)
	var dm := CylinderMesh.new(); dm.top_radius = 0.45; dm.bottom_radius = 1.6; dm.height = 13.0; dm.radial_segments = 9; dm.rings = 1; dm.cap_top = false; dm.cap_bottom = false
	for i in 12:
		var a := TAU * float(i) / 12.0 + 0.26
		var mi := MeshInstance3D.new(); mi.mesh = dm; mi.material_override = dust_mat
		mi.position = Vector3(sin(a) * 9.6, 2.0, cos(a) * 9.6)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		world.add_child(mi)
		_rise_dust.append({"n": mi, "a": a, "ph": rng.randf(), "r": rng.randf_range(8.6, 11.4), "sp": rng.randf_range(0.85, 1.5)})
	# glowing cracks radiating from the pit rim + a pulsing base ring
	_rise_crack_mat = StandardMaterial3D.new(); _rise_crack_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; _rise_crack_mat.albedo_color = Color("ff8a1f")
	_rise_base_mat = StandardMaterial3D.new(); _rise_base_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; _rise_base_mat.albedo_color = Color("ffb52e")
	var btor := TorusMesh.new(); btor.inner_radius = 9.1; btor.outer_radius = 9.42; btor.rings = 48; btor.ring_segments = 6
	_rise_base = MeshInstance3D.new(); _rise_base.mesh = btor; _rise_base.material_override = _rise_base_mat; _rise_base.position = Vector3(0, 0.16, 0)
	_rise_base.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _rise_base.visible = false
	world.add_child(_rise_base)
	for i in 14:
		var a2 := TAU * float(i) / 14.0 + rng.randf_range(-0.08, 0.08)
		var cm := BoxMesh.new(); cm.size = Vector3(0.24, 0.05, 2.7)
		var ci := MeshInstance3D.new(); ci.mesh = cm; ci.material_override = _rise_crack_mat
		ci.position = Vector3(sin(a2) * 10.35, 0.14, cos(a2) * 10.35)
		ci.rotation = Vector3(0, a2, 0)
		ci.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; ci.visible = false
		world.add_child(ci)
		_rise_cracks.append({"n": ci, "a": a2, "ph": rng.randf_range(0.0, 2.0)})
	# shockwave ring pool: slots 0-5 are re-scheduled every frame from the marks (rise rings), slots 6-11 are event rings
	var rt := TorusMesh.new(); rt.inner_radius = 0.92; rt.outer_radius = 1.0; rt.rings = 56; rt.ring_segments = 6
	for i in 12:
		var mt := StandardMaterial3D.new(); mt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mt.albedo_color = Color(1, 0.85, 0.4, 0.0)
		var ri := MeshInstance3D.new(); ri.mesh = rt; ri.material_override = mt
		ri.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; ri.visible = false
		world.add_child(ri)
		_rise_rings.append({"n": ri, "mat": mt, "t0": -99.0, "dur": 0.9, "r0": 9.0, "r1": 42.0, "col": Color(1, 0.8, 0.35, 0.95), "pos": Vector3.ZERO, "y": 0.17, "vertical": false})
	# suit slam rings in the void (children of vp, like the suit + sunburst)
	for i in 3:
		var mt2 := StandardMaterial3D.new(); mt2.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mt2.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mt2.albedo_color = Color(1, 0.4, 0.7, 0.0)
		var rj := MeshInstance3D.new(); rj.mesh = rt; rj.material_override = mt2
		rj.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; rj.visible = false
		vp.add_child(rj)
		_suit_rings.append({"n": rj, "mat": mt2, "t0": -99.0, "dur": 0.6, "r0": 1.2, "r1": 4.6, "col": Color(1.0, 0.85, 0.3, 0.95)})
	_rise_lamp_mat = _get_mat(Color("fff4c8"), "sky")
	# redline comet for the S4c dive (energy streak, NO suit mesh: the suit first exists as parts flying together in S5)
	# one continuous surface of revolution (white-hot head + smooth tapering flame tail, ~400 tris) + additive flame sheath
	_comet = Node3D.new(); _comet.name = "Comet"; _comet.visible = false
	vp.add_child(_comet)
	var comet_mat := StandardMaterial3D.new()
	comet_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	comet_mat.vertex_color_use_as_albedo = true
	comet_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	var comet_mi := MeshInstance3D.new(); comet_mi.mesh = _make_comet_mesh(); comet_mi.material_override = comet_mat
	comet_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_comet.add_child(comet_mi)
	# warm halo: camera-facing additive quad with a radial gradient fading to alpha 0 at the rim (no hard polygon edge)
	var hgrad := Gradient.new()
	hgrad.offsets = PackedFloat32Array([0.0, 0.35, 0.7, 1.0])
	hgrad.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 0.95, 0.85, 0.55), Color(1, 0.85, 0.65, 0.16), Color(1, 0.8, 0.55, 0.0)])
	var htex := GradientTexture2D.new()
	htex.gradient = hgrad; htex.width = 64; htex.height = 64
	htex.fill = GradientTexture2D.FILL_RADIAL; htex.fill_from = Vector2(0.5, 0.5); htex.fill_to = Vector2(1.0, 0.5)
	var hq := QuadMesh.new(); hq.size = Vector2(2.9, 2.9)
	var hmat := StandardMaterial3D.new()
	hmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	hmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	hmat.billboard_keep_scale = true
	hmat.albedo_color = Color(1.0, 0.6, 0.26, 0.55)
	hmat.albedo_texture = htex
	hmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	hmat.disable_receive_shadows = true
	var comet_halo := MeshInstance3D.new(); comet_halo.mesh = hq; comet_halo.material_override = hmat
	comet_halo.position = Vector3(0, 0, 0.16); comet_halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_comet.add_child(comet_halo)
	# ---- hall roof-break FX: shards blown off the roof cap, dust puffs at the hole, dusk light shaft pouring through
	var shard_box := BoxMesh.new(); shard_box.size = Vector3(2.4, 0.22, 1.6)
	var shard_beam := BoxMesh.new(); shard_beam.size = Vector3(0.35, 0.35, 2.8)
	var shard_wedge := CylinderMesh.new(); shard_wedge.top_radius = 0.2; shard_wedge.bottom_radius = 1.1; shard_wedge.height = 1.6; shard_wedge.radial_segments = 5; shard_wedge.rings = 1
	var shard_meshes := [shard_box, shard_beam, shard_wedge]
	var shard_mats := [_get_mat(Color("2a1e36"), "lit"), _get_mat(Color("3a3450"), "lit"), _get_mat(Color("1c1424"), "lit"), _get_mat(Color("ffb04a"), "sky")]
	var rs := RandomNumberGenerator.new(); rs.seed = 44179
	for i in 34:
		var m := MeshInstance3D.new(); m.mesh = shard_meshes[i % 3]
		m.material_override = shard_mats[3 if i % 9 == 0 else (i % 3)]
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.visible = false
		world.add_child(m)
		var a := TAU * float(i) / 34.0 + rs.randf_range(-0.12, 0.12)
		var r0 := rs.randf_range(3.0, 20.0)
		_roof_shards.append({"n": m, "a": a, "r0": r0, "y0": 36.4 - r0 * 0.06 + rs.randf_range(-0.4, 0.4),
			"vr": rs.randf_range(4.0, 15.0), "vy": rs.randf_range(3.0, 14.0) + (9.0 if r0 < 9.0 else 0.0), "sz": rs.randf_range(0.6, 1.7),
			"sp": Vector3(rs.randf_range(-3.5, 3.5), rs.randf_range(-2.5, 2.5), rs.randf_range(-3.5, 3.5))})
	for i in 10:
		var ah := TAU * float(i) / 10.0 + 0.2
		var dm2 := MeshInstance3D.new(); dm2.mesh = dm; dm2.material_override = dust_mat
		dm2.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; dm2.visible = false
		world.add_child(dm2)
		_hole_dust.append({"n": dm2, "a": ah, "ph": rs.randf()})
	_hole_shaft_mat = StandardMaterial3D.new()
	_hole_shaft_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_hole_shaft_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_hole_shaft_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_hole_shaft_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_hole_shaft_mat.albedo_color = Color(1.0, 0.72, 0.38, 0.0)
	var sc := CylinderMesh.new(); sc.top_radius = HALL_ROOF_R - 0.5; sc.bottom_radius = HALL_ROOF_R + 2.5; sc.height = 33.0; sc.radial_segments = 28; sc.rings = 1
	sc.cap_top = false; sc.cap_bottom = false
	_hole_shaft = MeshInstance3D.new(); _hole_shaft.mesh = sc; _hole_shaft.material_override = _hole_shaft_mat
	_hole_shaft.position = Vector3(0, 18.6, 0); _hole_shaft.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _hole_shaft.visible = false
	world.add_child(_hole_shaft)
	_build_stars()
	_fx_ready = true

func _make_comet_mesh() -> ArrayMesh:
	# surface of revolution around Z (Godot look_at: +Z = travel): rounded white-hot nose at z>0, flame tail tapering to a
	# point down -Z. Vertex-colour gradient white -> yellow -> orange -> red in the redline palette (unshaded, 14 x 14 verts).
	var prof := [
		[0.66, 0.0, Color(1.0, 1.0, 0.97)],
		[0.60, 0.16, Color(1.0, 1.0, 0.97)],
		[0.48, 0.34, Color(1.0, 1.0, 0.96)],
		[0.30, 0.47, Color(1.0, 0.99, 0.92)],
		[0.08, 0.53, Color(1.0, 0.97, 0.82)],
		[-0.20, 0.53, Color(1.0, 0.93, 0.62)],
		[-0.55, 0.47, Color(1.0, 0.824, 0.227)],
		[-0.95, 0.39, Color(1.0, 0.66, 0.16)],
		[-1.38, 0.31, Color(1.0, 0.5, 0.13)],
		[-1.85, 0.23, Color(1.0, 0.4, 0.15)],
		[-2.3, 0.16, Color(1.0, 0.24, 0.2)],
		[-2.75, 0.10, Color(1.0, 0.18, 0.22)],
		[-3.12, 0.05, Color(1.0, 0.24, 0.12)],
		[-3.42, 0.0, Color(1.0, 0.54, 0.14)],
	]
	var segs := 14
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	for row in prof.size():
		var pz: float = float(prof[row][0])
		var pr: float = float(prof[row][1])
		var pc: Color = prof[row][2]
		for s in segs:
			var a := TAU * float(s) / float(segs)
			verts.append(Vector3(cos(a) * pr, sin(a) * pr, pz))
			cols.append(pc)
	for row in prof.size() - 1:
		for s in segs:
			var i0 := row * segs + s
			var i1 := row * segs + (s + 1) % segs
			var i2 := i0 + segs
			var i3 := i1 + segs
			idx.append_array([i0, i2, i1, i1, i2, i3])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_COLOR] = cols
	arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

func _rise_progress(tm: float) -> float:
	# ONE smooth continuous rise (mk_rise_s 1.5 -> mk_rise_e 8.8): C2 smootherstep ease-in/out + a gentle ~1.8 % settle
	# bump near the very end (no stepped bursts, no pauses)
	if tm <= mk_rise_s: return 0.0
	if tm >= mk_rise_e: return 1.0
	var u := (tm - mk_rise_s) / maxf(0.01, mk_rise_e - mk_rise_s)
	var e := u * u * u * (u * (6.0 * u - 15.0) + 10.0)
	if u > 0.86: e += 0.018 * sin(PI * (u - 0.86) / 0.14)
	return e

func _rise_surge(tm: float) -> float:
	# normalised rise speed envelope (0 at the ends, 1 at mid-rise): drives rumble, shake, dust, cracks, glow continuously
	if tm < mk_rise_s or tm > mk_rise_e: return 0.0
	var u := (tm - mk_rise_s) / maxf(0.01, mk_rise_e - mk_rise_s)
	return clampf(30.0 * u * u * (1.0 - u) * (1.0 - u) / 1.875, 0.0, 1.0)

func _roof_break_time() -> float:
	# absolute intro time at which the rising stage/shaft reaches the hall roof cap (rise progress ROOF_BREAK_RU)
	if _roof_break_t >= 0.0: return _roof_break_t
	var lo := mk_rise_s; var hi := mk_rise_e
	for i in 26:
		var mid := (lo + hi) * 0.5
		if _rise_progress(mid) < ROOF_BREAK_RU: lo = mid
		else: hi = mid
	_roof_break_t = hi
	return hi

func _update_rise_fx(tm: float) -> void:
	if not _fx_ready: return
	var T := mk_rise_e - mk_rise_s
	var t_brk := _roof_break_time()
	var b_age := tm - t_brk
	var surge := _rise_surge(tm)
	# shockwave rings: slots 0-3 are a steady stream while the pillar rises, slot 4 is the big roof-break ring, slot 5 the lights-on ring
	if _rise_rings.size() >= 12:
		var rcols := [Color(0.25, 0.9, 1.0, 0.95), Color(1.0, 0.42, 0.72, 0.95), Color(1.0, 0.86, 0.3, 0.95), Color(1.0, 0.95, 0.4, 1.0)]
		var period := 0.62
		var k_now := int(floor((tm - mk_rise_s - 0.08) / period))
		for j in 4:
			var k := k_now - j
			var rg: Dictionary = _rise_rings[j]
			if k < 0 or tm > mk_rise_e + 0.7:
				rg.t0 = -999.0
				continue
			rg.t0 = mk_rise_s + 0.08 + float(k) * period
			rg.dur = 1.15; rg.r0 = 9.25; rg.r1 = 34.0 + 6.0 * float(k % 4)
			rg.vertical = false; rg.y = 0.17; rg.pos = Vector3.ZERO; rg.col = rcols[k % 4]
		var rb: Dictionary = _rise_rings[4]
		rb.t0 = t_brk + 0.02; rb.dur = 1.15; rb.r0 = 6.0; rb.r1 = 34.0; rb.vertical = false; rb.y = 35.6; rb.pos = Vector3.ZERO
		rb.col = Color(1.0, 0.93, 0.7, 0.95)
		var rl: Dictionary = _rise_rings[5]
		rl.t0 = mk_lights; rl.dur = 1.0; rl.r0 = 26.0; rl.r1 = 48.0; rl.vertical = false; rl.y = 0.17; rl.pos = Vector3.ZERO
		rl.col = Color(0.35, 0.95, 1.0, 0.85)
	# debris chunks: flung out of the pit continuously while the pillar rises (ballistic, spinning, hidden once they land)
	for c in _rise_chunks:
		var t0: float = mk_rise_s + float(c.a) * (T - 0.6) + 0.05
		var age: float = tm - t0
		var n: MeshInstance3D = c.n
		if age < 0.0 or age > 4.8:
			if n.visible: n.visible = false
			continue
		var rr: float = float(c.r0) + float(c.vr) * 1.9 * age
		var yy: float = 0.1 + float(c.vy) * 1.6 * age - 7.5 * age * age
		if yy < -0.8:
			if n.visible: n.visible = false
			continue
		n.visible = true
		n.position = Vector3(sin(float(c.ang)) * rr, yy, cos(float(c.ang)) * rr)
		var sz: float = c.sz
		n.scale = Vector3(sz, sz * float(c.sy), sz)
		n.rotation = Vector3(float(c.sp.x) * age, float(c.sp.y) * age, float(c.sp.z) * age)
	# roof shards: blown off the roof cap at the break, arc up/out, rain down through the hall, hidden once landed
	for c in _roof_shards:
		var n: MeshInstance3D = c.n
		if b_age < 0.0 or b_age > 4.6:
			if n.visible: n.visible = false
			continue
		var ang: float = c.a
		var rr2: float = float(c.r0) + float(c.vr) * b_age
		var yy2: float = float(c.y0) + float(c.vy) * b_age - 5.4 * b_age * b_age
		if yy2 < 0.3:
			if n.visible: n.visible = false
			continue
		n.visible = true
		n.position = Vector3(sin(ang) * rr2, yy2, cos(ang) * rr2)
		var sz2: float = c.sz
		n.scale = Vector3(sz2, sz2, sz2)
		n.rotation = Vector3(float(c.sp.x) * b_age, float(c.sp.y) * b_age, float(c.sp.z) * b_age)
	# rushing dust columns cycling up around the rising pillar
	var dust_on: bool = tm >= mk_rise_s and tm <= mk_rise_e + 1.3
	for d in _rise_dust:
		var dn: MeshInstance3D = d.n
		if not dust_on:
			if dn.visible: dn.visible = false
			continue
		var ph: float = fposmod((tm - mk_rise_s) * float(d.sp) * (0.95 + 0.65 * surge) + float(d.ph), 1.0)
		var fade: float = minf(1.0, ph / 0.12) * (1.0 - ph)
		if tm > mk_rise_e: fade *= clampf(1.0 - (tm - mk_rise_e) / 1.3, 0.0, 1.0)
		if fade < 0.03:
			if dn.visible: dn.visible = false
			continue
		dn.visible = true
		var rad: float = float(d.r) + 0.7 * ph
		dn.position = Vector3(sin(float(d.a)) * rad, 0.6 + ph * 14.0, cos(float(d.a)) * rad)
		var ds: float = 0.75 + 1.15 * ph
		dn.scale = Vector3(ds, 0.85 + 1.05 * ph, ds)
	# hole dust puffs rising from the torn roof rim for ~2.6 s after the break
	for d in _hole_dust:
		var dn2: MeshInstance3D = d.n
		if b_age < 0.0 or b_age > 2.6:
			if dn2.visible: dn2.visible = false
			continue
		var hp: float = fposmod(b_age * 0.72 + float(d.ph), 1.0)
		var hf: float = minf(1.0, hp / 0.15) * (1.0 - hp) * clampf(1.0 - b_age / 2.6, 0.0, 1.0)
		if hf < 0.03:
			if dn2.visible: dn2.visible = false
			continue
		dn2.visible = true
		var ha: float = d.a
		var hr: float = HALL_ROOF_R - 2.0 + 2.5 * hp
		dn2.position = Vector3(sin(ha) * hr, 30.5 + 4.0 * hp, cos(ha) * hr)
		var hs: float = 0.8 + 0.9 * hp
		dn2.scale = Vector3(hs, 0.45 + 0.5 * hp, hs)
	# glowing cracks + base ring pulse with the continuous rise speed (+ break shock)
	var shock := 0.0
	if b_age >= 0.0: shock = exp(-b_age * 2.1)
	var pulse := 0.0
	if tm >= mk_rise_s - 0.1:
		pulse = 0.25 + 0.75 * surge
		if tm > mk_rise_e: pulse = maxf(pulse, 0.9 * exp(-(tm - mk_rise_e) * 1.7))
		if tm > mk_rise_e + 2.4: pulse = 0.0
	for ck in _rise_cracks:
		var cn: MeshInstance3D = ck.n
		if pulse <= 0.02:
			if cn.visible: cn.visible = false
			continue
		cn.visible = true
		cn.scale = Vector3(0.55 + 0.75 * absf(sin(tm * 6.5 + float(ck.ph))), 1.0, 0.6 + 0.6 * pulse)
	if _rise_base:
		if pulse <= 0.02:
			if _rise_base.visible: _rise_base.visible = false
		else:
			_rise_base.visible = true
			_rise_base.scale = Vector3.ONE * (1.0 + 0.012 * sin(tm * 9.0) + 0.055 * pulse)
	_rise_base_mat.albedo_color = Color(1.0, 0.55 + 0.3 * pulse, 0.14 + 0.32 * pulse, 1.0)
	_rise_crack_mat.albedo_color = Color(1.0, 0.28 + 0.5 * surge, 0.08 + 0.5 * surge, 1.0)
	# dusk light shaft pouring through the torn roof hole (from the break until the drop; hidden by _hall_aftermath in gameplay)
	if _hole_shaft:
		var shaft_on: bool = tm >= t_brk and tm < mk_drop + 0.3
		_hole_shaft.visible = shaft_on
		if shaft_on:
			var sa := clampf((tm - t_brk) / 0.35, 0.0, 1.0)
			_hole_shaft_mat.albedo_color = Color(1.0, 0.72 + 0.08 * sin(tm * 3.1), 0.38, (0.075 + 0.08 * shock) * sa)
		else:
			_hole_shaft_mat.albedo_color.a = 0.0

func _ring_burst(t0: float, r0: float, r1: float, dur: float, col: Color, pos := Vector3.ZERO, y := 0.16, vertical := false) -> void:
	if _rise_rings.size() < 12: return
	var rg: Dictionary = _rise_rings[6 + (_ring_i % 6)]
	_ring_i += 1
	rg.t0 = t0; rg.r0 = r0; rg.r1 = r1; rg.dur = dur; rg.col = col; rg.pos = pos; rg.y = y; rg.vertical = vertical

func _jring(t0: float, r0: float, r1: float, dur: float, col: Color) -> void:
	_ring_burst(t0, r0, r1, dur, col, Vector3(0, TOP_Y + 0.09, 0), TOP_Y + 0.09, false)

func _suit_ring(t0: float, col: Color) -> void:
	if _suit_rings.is_empty(): return
	var rg: Dictionary = _suit_rings[_sring_i % _suit_rings.size()]
	_sring_i += 1
	rg.t0 = t0; rg.col = col; rg.dur = 0.6; rg.r0 = 1.2; rg.r1 = 4.4 + 0.7 * float(_sring_i % 3)

func _update_fx_rings(tm: float) -> void:
	if not _fx_ready: return
	for rg in _rise_rings:
		var rn: MeshInstance3D = rg.n
		var age: float = tm - float(rg.t0)
		var dur: float = float(rg.dur)
		if age < 0.0 or age > dur:
			if rn.visible: rn.visible = false
			continue
		var x: float = age / dur
		var eo: float = 1.0 - pow(1.0 - x, 2.6)
		var rad: float = lerpf(float(rg.r0), float(rg.r1), eo)
		rn.visible = true
		rn.scale = Vector3(rad, rad, rad)
		if bool(rg.vertical):
			rn.rotation = Vector3(deg_to_rad(90.0), 0, 0)
			rn.position = Vector3(rg.pos.x, float(rg.y) + 9.0 * eo, rg.pos.z)
		else:
			rn.rotation = Vector3.ZERO
			rn.position = Vector3(rg.pos.x, float(rg.y), rg.pos.z)
		var mt: StandardMaterial3D = rg.mat
		var cc: Color = rg.col
		mt.albedo_color = Color(cc.r, cc.g, cc.b, cc.a * pow(1.0 - x, 1.35) * minf(1.0, 0.45 + x / 0.08))
	for rg in _suit_rings:
		var rn2: MeshInstance3D = rg.n
		var age2: float = tm - float(rg.t0)
		var dur2: float = float(rg.dur)
		if age2 < 0.0 or age2 > dur2:
			if rn2.visible: rn2.visible = false
			continue
		var x2: float = age2 / dur2
		var eo2: float = 1.0 - pow(1.0 - x2, 2.4)
		var rad2: float = lerpf(float(rg.r0), float(rg.r1), eo2)
		rn2.visible = true
		rn2.scale = Vector3(rad2, rad2, rad2)
		rn2.position = Vector3(0.0, 0.06, 0.0)
		var mt2: StandardMaterial3D = rg.mat
		var cc2: Color = rg.col
		mt2.albedo_color = Color(cc2.r, cc2.g, cc2.b, cc2.a * pow(1.0 - x2, 1.3) * minf(1.0, 0.5 + x2 / 0.08))

func _set_rise_lamps(tm: float) -> void:
	if _rise_lamp_mat == null: return
	var c := Color(1.0, 0.96, 0.78)
	if tm < mk_drop:
		var surge := _rise_surge(tm)
		var base := 0.2
		if tm >= mk_lights:
			var blink: float = _lights_on_blink(tm)
			base = lerpf(base, 1.0, clampf((tm - mk_lights) / 0.45, 0.0, 1.0)) * blink
		if tm >= mk_s2: base = 1.0
		if tm >= mk_rise_s - 0.25 and tm < mk_lights:
			# floodlight towers stutter and scan on as the pillar heaves up
			var stut := 0.5 + 0.5 * sin(tm * 29.0 + sin(tm * 6.3) * 2.4)
			var lvl := maxf(base, (0.16 + 0.78 * (surge * 0.9 + 0.22)) * (0.35 + 0.65 * stut))
			var lt := 0.0
			var b_age_l := tm - _roof_break_time()
			if b_age_l >= 0.0 and b_age_l < 0.45: lt = exp(-b_age_l * 7.0)
			lvl = maxf(lvl, 0.9 * lt)
			base = clampf(lvl, 0.0, 1.0)
		var b := clampf(base, 0.0, 1.0)
		c = Color(0.16 + 0.84 * b, 0.17 + 0.79 * b, 0.22 + 0.56 * b)
	_rise_lamp_mat.albedo_color = c

func _lights_on_blink(tm: float) -> float:
	# single smooth dip while the lamps settle on (<=2 brightness peaks, no high-frequency strobe)
	if tm >= mk_lights + 0.55: return 1.0
	var u: float = clampf((tm - mk_lights) / 0.55, 0.0, 1.0)
	return 0.35 + 0.65 * absf(cos(u * PI))

func _sky_base() -> void:
	if sky_mat == null: return
	sky_mat.sky_top_color = Color("130c3c")
	sky_mat.sky_horizon_color = Color("ff6f30")
	sky_mat.ground_horizon_color = Color("ff8a3a")

func _set_sky_mood(tm: float) -> void:
	if sky_mat == null: return
	var top := Color("130c3c"); var hor := Color("ff6f30"); var grh := Color("ff8a3a")
	if tm < mk_drop and tm >= mk_rise_s:
		var surge := _rise_surge(tm)
		var lt := 0.0
		var b_age_s := tm - _roof_break_time()
		if b_age_s >= 0.0 and b_age_s < 0.5: lt = exp(-b_age_s * 5.5)
		if b_age_s < -0.05: lt = maxf(lt, 0.16 * surge * (0.5 + 0.5 * sin(tm * 11.0)))
		var storm := clampf(lt * 0.8 + surge * 0.10, 0.0, 1.0)
		top = top.lerp(Color(0.56, 0.48, 0.95), clampf(storm * 0.62, 0.0, 0.62))
		hor = hor.lerp(Color(1.0, 0.86, 0.66), clampf(storm * 0.55, 0.0, 0.55))
		grh = grh.lerp(Color(1.0, 0.9, 0.76), clampf(storm * 0.45, 0.0, 0.45))
	sky_mat.sky_top_color = top
	sky_mat.sky_horizon_color = hor
	sky_mat.ground_horizon_color = grh

# armour slam: newly revealed groups pop out from ~0.2 scale with spin + overshoot bounce, then settle exactly on their rest transform
func _armor_set_vis(mask: int) -> void:
	# exact armour-group visibility: bit g = group g visible (groups 0 torso core, 1 jacket/chest, 2 arms, 3 belt/shorts/legs, 4 hat/helmet)
	for e in armor_meshes:
		var nd: MeshInstance3D = e[0]
		var want: bool = ((mask >> int(e[1])) & 1) == 1
		if nd.visible != want: nd.visible = want
		if not want:
			var tf: Transform3D = e[2]
			if nd.transform != tf: nd.transform = tf

func _armor_fly(grp: int, age: float, dur: float = 0.62) -> void:
	# group grp flies in from off-screen (small, spinning, far offset toward the camera) and is seen landing with an
	# overshoot bounce; u = 0.72 of dur is the contact moment, after dur every piece is exactly back on its rest transform
	var a: float = maxf(age, 0.0)
	var active: bool = a < dur
	for e in armor_meshes:
		if int(e[1]) != grp: continue
		var nd: MeshInstance3D = e[0]
		var tf: Transform3D = e[2]
		if not active:
			nd.transform = tf
			continue
		var u: float = a / dur
		var e_in: float = 1.0 - pow(1.0 - clampf(u / 0.72, 0.0, 1.0), 2.4)
		var inv: float = 1.0 - e_in
		var h: float = float(absi(hash(String(nd.name))) % 997) / 997.0
		var sg: float = 1.0 if tf.origin.x >= 0.0 else -1.0
		var dir := Vector3(sg * (1.3 + 0.9 * h), 0.9 + 0.9 * h, 1.9 + 1.1 * (1.0 - h)).normalized()
		var off: Vector3 = dir * (2.8 + 1.4 * h) * inv
		var f: float = lerpf(0.24, 1.0, e_in)
		if u > 0.72:
			var s: float = (u - 0.72) / 0.28
			f = 1.0 + 0.20 * exp(-4.2 * s) * cos(s * PI * 2.0)
		var spin: Basis = Basis.from_euler(Vector3(1.7, 2.6, 1.1) * (inv * (1.0 if h > 0.5 else -1.0)))
		nd.transform = Transform3D(tf.basis * spin * Basis.from_scale(Vector3.ONE * f), tf.origin + off)

# selective glow/tonemap for the hero-reveal shots only (glow stays OFF for gameplay: zero extra passes in climb/fight)
func _glow_set(on: bool, k := 1.0) -> void:
	if env == null: return
	if on == _glow_on and (not on or absf(k - _glow_k) < 0.01): return
	_glow_on = on
	_glow_k = k if on else -1.0
	env.glow_enabled = on
	if on:
		env.glow_blend_mode = Environment.GLOW_BLEND_MODE_ADDITIVE
		env.glow_normalized = false
		env.glow_intensity = 0.62 * k
		env.glow_strength = 1.0
		env.glow_bloom = 0.15 * k
		env.glow_hdr_threshold = 0.9
		env.glow_hdr_scale = 2.0
		env.tonemap_mode = Environment.TONE_MAPPER_ACES
		env.tonemap_exposure = 1.0
		env.tonemap_white = 1.0
	else:
		env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
		env.tonemap_exposure = 1.0
		env.tonemap_white = 1.0

# drifting sky dressing (3D, behind everything and correctly occluded): twinkling stars + a ringed planet
func _build_stars() -> void:
	_stars_root = Node3D.new(); _stars_root.name = "SkyDressing"
	vp.add_child(_stars_root)
	var rng := RandomNumberGenerator.new(); rng.seed = 55021
	var sm := SphereMesh.new(); sm.radius = 1.0; sm.height = 2.0; sm.radial_segments = 6; sm.rings = 3
	var mats := [_get_mat(Color("e6def0"), "sky"), _get_mat(Color("b4dcff"), "sky"), _get_mat(Color("ffdfb4"), "sky")]
	for i in 84:
		var az := rng.randf_range(-2.4, 2.4)
		var el := rng.randf_range(0.10, 1.30)
		var dir := Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el))
		var mi := MeshInstance3D.new(); mi.mesh = sm; mi.material_override = mats[i % 3]
		mi.position = dir * 390.0
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var base := rng.randf_range(1.9, 4.4)
		mi.scale = Vector3.ONE * base
		_stars_root.add_child(mi)
		_stars.append({"n": mi, "b": base, "ph": rng.randf_range(0.0, TAU), "sp": rng.randf_range(1.2, 3.6), "x": rng.randf_range(0.0, 1.0)})
	# ringed planet upper-right of the sunset sky
	_planet = Node3D.new(); _planet.name = "Planet"
	_stars_root.add_child(_planet)
	_planet.look_at_from_position(Vector3(0.62, 0.5, -0.6).normalized() * 385.0, Vector3.ZERO, Vector3.UP)
	var pm := SphereMesh.new(); pm.radius = 15.0; pm.height = 30.0; pm.radial_segments = 20; pm.rings = 10
	var pmi := MeshInstance3D.new(); pmi.mesh = pm; pmi.material_override = _get_mat(Color("7358c8"), "sky"); pmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_planet.add_child(pmi)
	var pm2 := SphereMesh.new(); pm2.radius = 12.0; pm2.height = 24.0; pm2.radial_segments = 16; pm2.rings = 8
	var pmi2 := MeshInstance3D.new(); pmi2.mesh = pm2; pmi2.material_override = _get_mat(Color("a88cff"), "sky"); pmi2.position = Vector3(-4.5, 3.5, 7.0); pmi2.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_planet.add_child(pmi2)
	var rm := TorusMesh.new(); rm.inner_radius = 21.0; rm.outer_radius = 30.0; rm.rings = 40; rm.ring_segments = 4
	var rmi := MeshInstance3D.new(); rmi.mesh = rm; rmi.material_override = _get_mat(Color("ffd4ee"), "sky"); rmi.rotation_degrees = Vector3(72, 0, 24); rmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_planet.add_child(rmi)
	# centre the stars + ringed planet on the high stage sky (TOP_Y 238): they ring the stage horizon for S1-S9 and the zenith
	# above the hall roof hole is filled while the pillar rises through it
	_stars_root.position = Vector3(0.0, TOP_Y - 30.0, 0.0)

func _update_sky_dressing(tm: float) -> void:
	if _stars_root == null: return
	if not _stars_root.visible: _stars_root.visible = true
	var vdim := 0.55 if (tm >= mk_s4 and tm < mk_s9) else 1.0
	for st in _stars:
		var n: MeshInstance3D = st.n
		var b: float = st.b
		n.scale = Vector3.ONE * (b * vdim * (0.62 + 0.38 * sin(tm * float(st.sp) + float(st.ph))))
	_planet.rotate_object_local(Vector3(0, 1, 0), 0.0012)

# ---------------------------------------------------------------- backup dancers: 7 skinned camp dancers + the undead Patrick
# (user 2026-12-21: double the quality, real meshes on primitive bone rigs so they can dance fluidly). Meshes + rigs are built by
# pillar_dancers.gd; the dance styles below still write to Node3D "control joints" (pelvis, torso, head, arm_*, elbow_*, hand_*,
# leg_*, knee_*, ankle_*) and DancerScript.sync() copies them onto the bones. Each dancer cycles three styles (16-beat blocks,
# 2-beat crossfade) so the moves flow into each other instead of looping one pose.
const DancerScript := preload("res://scripts/pillar_dancers.gd")
const MamaScript := preload("res://scripts/pillar_mama.gd")      # skinned Blender mama (slot TRASHY_IDX); the procedural one is the fallback
const HybridScript := preload("res://scripts/pillar_hybrid.gd")  # skinned MakeHuman Jeff x Living Patrick hybrid (slot HYBRID_IDX)
const GoofyScript := preload("res://scripts/pillar_goofy.gd")    # skinned MakeHuman goofy adult drooling dancer (slot GOOFY_IDX)
const LOOP_BEATS := 64.0           # 16 bars per loop (28.5714 s at 134.4 BPM)
const HYBRID_IDX := 0              # Jeff x Living Patrick hybrid (front-left slot, opposite Pregnant Mama)
const GOOFY_IDX := 5               # goofy adult drooling dancer (front-right slot, opposite Hybrid)
const UNDEAD_IDX := 6              # which dancer slot is the undead Patrick
const TRASHY_IDX := 4              # the very pregnant, super trashy mama (user: "I like the pregnant one ... make her look super trashy"); slot 4 is also a foreground dancer in the 43 s shot
const DANCE_BLOCK := 16.0
const DANCE_FADE := 2.0
const STYLE_ZOMBIE := 10
var _dance_t := 0.0
var _d_beat := 0.0
var _d_f := 0.0
var _d_sgn := 1.0
var _d_quad := 0
var _d_up := 0.0
var _d_pulse := 0.0
var _d_s2 := 0.0
var _d_beat2 := 0.0

func _build_dancers() -> void:
	dancers.clear()
	dancer_grp = Node3D.new(); dancer_grp.name = "Dancers"; dancer_grp.visible = false
	stage_grp.add_child(dancer_grp)
	var rng := RandomNumberGenerator.new()
	var sd := OS.get_environment("PILLAR_SEED")
	if sd != "": rng.seed = int(sd)
	else: rng.randomize()
	var lit := StandardMaterial3D.new()
	lit.vertex_color_use_as_albedo = true; lit.roughness = 0.74; lit.metallic = 0.0
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; glow.vertex_color_use_as_albedo = true
	var styles := [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
	for i in range(styles.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var tmp = styles[i]; styles[i] = styles[j]; styles[j] = tmp
	var si := 0
	var di := 0
	for side in [1.0, -1.0]:
		for k in 4:
			var ang: float = side * (1.30 + float(k) * 0.245 + rng.randf_range(-0.035, 0.035))
			var r_a: float = [5.75, 7.45, 5.9, 7.5][k] + rng.randf_range(-0.15, 0.15)
			var r_b: float = [7.45, 5.75, 7.5, 5.9][k] + rng.randf_range(-0.15, 0.15)
			var style := int(styles[si % styles.size()])
			var dd := {}
			if di == UNDEAD_IDX:
				dd = DancerScript.build_patrick(dancer_grp, STYLE_ZOMBIE, side)
			elif di == TRASHY_IDX:
				dd = MamaScript.build(dancer_grp, side)
			elif di == HYBRID_IDX:
				dd = HybridScript.build(dancer_grp, side)
			elif di == GOOFY_IDX:
				dd = GoofyScript.build(dancer_grp, side)
			if dd.is_empty():
				if di == TRASHY_IDX: style = 6           # shimmy + jazz hands for the trashy mama
				dd = DancerScript.build(dancer_grp, rng, style, side, lit, glow, di == TRASHY_IDX)
			if int(dd["style"]) == STYLE_ZOMBIE:
				pass
			else:
				si += 1
			var xa := sin(ang) * r_a; var za := cos(ang) * r_a
			var xb := sin(ang) * r_b; var zb := cos(ang) * r_b
			dd["yaw"] = atan2(-0.42 * sin(ang), 1.0 - 0.42 * cos(ang))
			dd["pa"] = Vector2(xa, za); dd["pb"] = Vector2(xb, zb)
			dd["agitate"] = rng.randf_range(0.85, 1.12)
			# the dancer's three-style playlist (own style first; twerk only as the own style)
			var pool := [0, 1, 2, 3, 5, 6, 7, 8, 9]
			pool.erase(int(dd["style"]))
			var p1: int = pool[rng.randi() % pool.size()]
			pool.erase(p1)
			var p2: int = pool[rng.randi() % pool.size()]
			dd["seq"] = [int(dd["style"]), p1, p2]
			dd["off"] = float(rng.randi_range(0, 7))          # desync the blocks between dancers
			dancers.append(dd)
			di += 1
	var tri_total := 0
	for dd2 in dancers: tri_total += int(dd2.get("tris", 0))
	print("pillar dancers: %d, %d triangles total (%d each on average)" % [dancers.size(), tri_total, tri_total / maxi(1, dancers.size())])

# one style's pose for one dancer, written on the control joints. Returns (dx, bob, extra yaw).
func _dance_pose(dd: Dictionary, style: int) -> Vector3:
	var energy: float = dd["agitate"]
	var beat := _d_beat; var f := _d_f; var sgn := _d_sgn; var quad := _d_quad
	var up := _d_up; var pulse := _d_pulse; var s2 := _d_s2; var beat2 := _d_beat2
	var pelvis: Node3D = dd["pelvis"]; pelvis.position = Vector3(0, 0.92, 0); pelvis.rotation = Vector3.ZERO
	var torso: Node3D = dd["torso"]; torso.rotation = Vector3.ZERO
	var head: Node3D = dd["head"]; head.rotation = Vector3.ZERO
	var al: Node3D = dd["arm_l"]; al.rotation = Vector3.ZERO
	var ar: Node3D = dd["arm_r"]; ar.rotation = Vector3.ZERO
	var el: Node3D = dd["elbow_l"]; el.rotation = Vector3.ZERO
	var er: Node3D = dd["elbow_r"]; er.rotation = Vector3.ZERO
	var hl: Node3D = dd["hand_l"]; hl.rotation = Vector3.ZERO
	var hr: Node3D = dd["hand_r"]; hr.rotation = Vector3.ZERO
	var ll: Node3D = dd["leg_l"]; ll.rotation = Vector3.ZERO
	var lr: Node3D = dd["leg_r"]; lr.rotation = Vector3.ZERO
	var kl: Node3D = dd["knee_l"]; kl.rotation = Vector3.ZERO
	var kr: Node3D = dd["knee_r"]; kr.rotation = Vector3.ZERO
	var anl: Node3D = dd["ankle_l"]; anl.rotation = Vector3.ZERO
	var anr: Node3D = dd["ankle_r"]; anr.rotation = Vector3.ZERO
	var bob := 0.0
	var dx := 0.0
	var yaw_x := 0.0
	match style:
		0:  # step-touch + side raise
			bob = 0.06 * up * energy
			dx = 0.42 * s2
			pelvis.rotation.z = -0.16 * s2
			torso.rotation.z = 0.12 * s2
			torso.rotation.y = 0.26 * s2
			head.rotation.z = 0.12 * s2
			head.rotation.x = -0.10 * up
			al.rotation.z = -deg_to_rad(lerpf(42.0, 138.0, maxf(0.0, sgn)))
			ar.rotation.z = deg_to_rad(lerpf(42.0, 138.0, maxf(0.0, -sgn)))
			al.rotation.x = -0.12; ar.rotation.x = -0.12
			el.rotation.x = -0.35 * up; er.rotation.x = -0.35 * up
			ll.rotation.x = -0.22 * maxf(0.0, s2); lr.rotation.x = -0.22 * maxf(0.0, -s2)
			ll.rotation.z = -0.12 * maxf(0.0, s2); lr.rotation.z = 0.12 * maxf(0.0, -s2)
		1:  # overhead clap + hip pop
			bob = 0.05 * up * energy
			dx = 0.10 * sgn * up
			pelvis.rotation.z = 0.22 * sgn * up
			torso.rotation.z = -0.10 * sgn * up
			head.rotation.x = -0.12 * up
			head.rotation.z = 0.10 * sgn * up
			var th := lerpf(2.55, 3.22, pulse)
			al.rotation.z = -th; ar.rotation.z = th
			al.rotation.x = -0.12; ar.rotation.x = -0.12
			ll.rotation.x = -0.10 * up; lr.rotation.x = -0.10 * up
			ll.rotation.z = -0.06 * up; lr.rotation.z = 0.06 * up
		2:  # disco point (Saturday-night fever)
			bob = 0.06 * up * energy
			pelvis.rotation.z = 0.16 * sgn
			torso.rotation.z = -0.10 * sgn
			torso.rotation.y = 0.24 * sgn
			head.rotation.y = 0.28 * sgn
			head.rotation.x = -0.08
			if sgn > 0.0:
				ar.rotation.z = deg_to_rad(150.0); ar.rotation.x = -0.25
				er.rotation.z = 0.10
				al.rotation.z = -0.55; el.rotation.z = 1.65
			else:
				al.rotation.z = -deg_to_rad(150.0); al.rotation.x = -0.25
				el.rotation.z = -0.10
				ar.rotation.z = 0.55; er.rotation.z = -1.65
			ll.rotation.x = -0.12 * up; lr.rotation.x = -0.12 * up
		3:  # vogue (angular arm frames snapped on the beat)
			bob = 0.04 * up * energy
			pelvis.rotation.z = 0.14 * sgn
			torso.rotation.y = 0.32 if (quad == 0 or quad == 3) else -0.32
			head.rotation.z = 0.14 if (quad == 1 or quad == 2) else -0.14
			head.rotation.y = -0.22 if (quad == 0 or quad == 3) else 0.22
			if quad == 0:
				ar.rotation.z = 3.0; al.rotation.z = -1.57; el.rotation.z = 1.57
			elif quad == 1:
				al.rotation.z = -1.57; ar.rotation.z = 1.57; el.rotation.z = 1.57; er.rotation.z = -1.57
			elif quad == 2:
				al.rotation.z = -3.0; ar.rotation.z = 1.57; er.rotation.z = -1.57
			else:
				al.rotation.z = -2.25; ar.rotation.z = 2.25; el.rotation.z = 1.9; er.rotation.z = -1.9
			if quad == 0: ll.rotation.x = -0.35 + 0.25 * pulse
			if quad == 2: lr.rotation.x = -0.35 + 0.25 * pulse
			ll.rotation.z = -0.05; lr.rotation.z = 0.05
		4:  # twerk (turned round, bent over, low-poly booty bounce at double time)
			yaw_x = PI
			var w2 := sin(beat2)
			bob = -0.24 + 0.08 * (0.5 - 0.5 * cos(beat2))
			dx = 0.05 * w2
			torso.rotation.x = 1.05 + 0.07 * w2
			head.rotation.x = -0.72
			pelvis.rotation.z = 0.30 * w2 * energy
			pelvis.position.y = 0.92 + 0.03 * sin(beat2 + 0.8)
			ll.rotation.x = -0.42; lr.rotation.x = -0.42
			ll.rotation.z = -0.18; lr.rotation.z = 0.18
			al.rotation.x = -0.55; ar.rotation.x = -0.55
			al.rotation.z = -0.30; ar.rotation.z = 0.30
			el.rotation.x = -0.25; er.rotation.x = -0.25
		5:  # running man
			bob = 0.07 * up * energy
			torso.rotation.x = 0.12
			torso.rotation.y = 0.10 * sgn
			head.rotation.x = -0.08
			var lift_l := up if sgn > 0.0 else 0.12 * up
			var lift_r := up if sgn < 0.0 else 0.12 * up
			ll.rotation.x = lerpf(0.28, -0.95, lift_l)
			lr.rotation.x = lerpf(0.28, -0.95, lift_r)
			al.rotation.x = lerpf(-0.25, -1.15, lift_r); al.rotation.z = -0.22
			ar.rotation.x = lerpf(-0.25, -1.15, lift_l); ar.rotation.z = 0.22
			el.rotation.x = -1.35; er.rotation.x = -1.35
		6:  # shimmy (fast shoulder/hip shake, jazz hands)
			var w := sin(beat2)
			bob = 0.04 * up * energy
			dx = 0.12 * w
			pelvis.rotation.z = 0.24 * w
			torso.rotation.z = -0.20 * sin(beat2 + 0.7)
			head.rotation.z = 0.14 * sin(beat2 + 1.2)
			al.rotation.z = -(1.05 + 0.20 * w); ar.rotation.z = (1.05 - 0.20 * w)
			el.rotation.z = 0.55 + 0.35 * w; er.rotation.z = -0.55 + 0.35 * w
			al.rotation.x = -0.15; ar.rotation.x = -0.15
			ll.rotation.x = -0.10 * up; lr.rotation.x = -0.10 * up
		8:  # idol frame-face: arm up beside the eye, hip cocked, back-leg flick
			bob = 0.04 * up * energy
			pelvis.rotation.z = 0.24 if sgn > 0.0 else -0.14
			torso.rotation.z = -0.12 * sgn
			torso.rotation.y = 0.18 * sgn
			head.rotation.z = -0.24 * sgn
			head.rotation.x = -0.06
			al.rotation.z = -1.25; al.rotation.x = -0.45; el.rotation.z = 2.25; el.rotation.x = -0.40
			ar.rotation.z = 0.55; er.rotation.z = -1.65
			if sgn > 0.0:
				lr.rotation.x = 0.85 * pulse
			else:
				ll.rotation.x = 0.85 * pulse
		9:  # heart hands: arms arc overhead into a heart, push on the beat
			bob = 0.05 * up * energy
			pelvis.rotation.z = 0.16 * sgn * up
			torso.rotation.z = -0.08 * sgn * up
			head.rotation.z = 0.16 * sgn * up
			head.rotation.x = -0.10 * up
			var push := 0.25 * pulse
			al.rotation.z = -(2.32 + push); ar.rotation.z = (2.32 + push)
			el.rotation.z = 2.05; er.rotation.z = -2.05
			al.rotation.x = -0.2; ar.rotation.x = -0.2
			ll.rotation.x = -0.10 * up; lr.rotation.x = -0.10 * up
		10:  # undead shuffle: arms out front, head lolling, lurching step (the undead Patrick's own move)
			bob = 0.03 * up * energy
			dx = 0.16 * s2
			torso.rotation.x = 0.20 + 0.05 * up
			torso.rotation.y = 0.18 * s2
			head.rotation.z = 0.32 * sin(PI * beat * 0.5)
			head.rotation.x = 0.22
			al.rotation.x = -1.35 + 0.10 * sgn; ar.rotation.x = -1.35 - 0.10 * sgn
			al.rotation.z = -0.10; ar.rotation.z = 0.10
			el.rotation.x = -0.35; er.rotation.x = -0.35
			hl.rotation.x = 0.55; hr.rotation.x = 0.55
			ll.rotation.x = -0.45 * maxf(0.0, s2); lr.rotation.x = -0.45 * maxf(0.0, -s2)
			pelvis.rotation.z = -0.10 * s2
		_:  # the robot (snapped right-angle poses on the beat)
			bob = 0.03 * up
			dx = 0.03 * sin(TAU * f * 4.0)
			torso.rotation.y = 0.26 if quad % 2 == 0 else -0.26
			head.rotation.y = 0.38 if quad % 2 == 0 else -0.38
			pelvis.rotation.z = 0.07 * sgn
			if quad == 0:
				al.rotation.z = -1.57; el.rotation.z = 1.57; ar.rotation.z = 1.57; er.rotation.z = -1.57
			elif quad == 1:
				al.rotation.x = -1.57; el.rotation.z = 1.57; ar.rotation.z = 1.57
			elif quad == 2:
				al.rotation.z = -1.57; el.rotation.z = -1.57; ar.rotation.x = -1.57; er.rotation.z = -1.57
			else:
				al.rotation.z = -2.0; ar.rotation.z = 2.0; el.rotation.z = -1.2; er.rotation.z = 1.2
	# follow-through shared by every style: knees bend when a leg lifts and on every bounce, ankles keep the feet level,
	# wrists trail the forearms, the head leans into the torso
	var dip := 0.20 * (1.0 - up) * energy
	var lift_l := clampf(-ll.rotation.x, 0.0, 1.4)
	var lift_r := clampf(-lr.rotation.x, 0.0, 1.4)
	kl.rotation.x = 0.10 + dip + 0.95 * lift_l
	kr.rotation.x = 0.10 + dip + 0.95 * lift_r
	anl.rotation.x = -(ll.rotation.x + kl.rotation.x) * 0.55
	anr.rotation.x = -(lr.rotation.x + kr.rotation.x) * 0.55
	hl.rotation.x += 0.18 * sin(beat2 * 0.5) + 0.30 * el.rotation.x * -0.4
	hr.rotation.x += 0.18 * sin(beat2 * 0.5 + 1.1) + 0.30 * er.rotation.x * -0.4
	hl.rotation.z += 0.15 * sin(beat2 * 0.5 + 0.6); hr.rotation.z -= 0.15 * sin(beat2 * 0.5 + 1.7)
	head.rotation.x += 0.10 * torso.rotation.x
	return Vector3(dx, bob, yaw_x)

func _dance_snapshot(dd: Dictionary) -> Array:
	var out: Array = []
	for jn in DancerScript.JOINTS:
		out.append(((dd[jn] as Node3D).basis).get_rotation_quaternion())
	out.append((dd["pelvis"] as Node3D).position)
	return out

func _dance_tick() -> void:
	if dancer_grp == null: return
	var showing: bool = state != "intro" or intro_t >= mk_drop
	if dancer_grp.visible != showing: dancer_grp.visible = showing
	if not showing or dancers.is_empty(): return
	var beat := 0.0
	if state == "intro":
		beat = (intro_t - mk_drop) / BEAT2
	else:
		beat = fmod(loop_t, 28.571428571) / BEAT2
	if beat < 0.0: beat = 0.0
	var f := fposmod(beat, 1.0)
	var bi := int(floor(beat))
	_d_beat = beat; _d_f = f
	_d_sgn = 1.0 if bi % 2 == 0 else -1.0
	_d_quad = ((bi % 4) + 4) % 4
	_d_up = 0.5 - 0.5 * cos(TAU * f)
	_d_pulse = exp(-f * 4.2)
	_d_s2 = sin(PI * beat)
	_d_beat2 = TAU * beat * 2.0
	var phrase := 32.0
	var ph_i := int(floor(beat / phrase))
	var since := beat - float(ph_i) * phrase
	var mixb := smoothstep(0.0, 3.0, since)
	var mixv := mixb if (ph_i % 2 == 1) else 1.0 - mixb
	for dd in dancers:
		var root: Node3D = dd["root"]
		var pa: Vector2 = dd["pa"]; var pb: Vector2 = dd["pb"]
		var pp: Vector2 = pa.lerp(pb, mixv)
		root.position = Vector3(pp.x, TOP_Y, pp.y)
		root.scale = Vector3.ONE * float(dd["sc"])
		if str(dd.get("kind", "")) == "mama":
			root.rotation = Vector3(0.0, float(dd["yaw"]), 0.0)
			MamaScript.tick(dd, beat, intro_t if state == "intro" else -1.0)
			continue
		if str(dd.get("kind", "")) == "hybrid":
			root.rotation = Vector3(0.0, float(dd["yaw"]), 0.0)
			HybridScript.tick(dd, beat, intro_t if state == "intro" else -1.0)
			continue
		if str(dd.get("kind", "")) == "goofy":
			root.rotation = Vector3(0.0, float(dd["yaw"]), 0.0)
			GoofyScript.tick(dd, beat, intro_t if state == "intro" else -1.0)
			continue
		var seq: Array = dd["seq"]
		var bt := beat + float(dd["off"])
		var blk := int(floor(bt / DANCE_BLOCK))
		var inb := bt - float(blk) * DANCE_BLOCK
		var cur: int = seq[blk % seq.size()]
		var nxt: int = seq[(blk + 1) % seq.size()]
		var w := smoothstep(DANCE_BLOCK - DANCE_FADE, DANCE_BLOCK, inb)
		var r1: Vector3 = _dance_pose(dd, cur)
		var res := r1
		if w > 0.001 and nxt != cur:
			var s1 := _dance_snapshot(dd)
			var r2: Vector3 = _dance_pose(dd, nxt)
			var s2n := _dance_snapshot(dd)
			for ji in DancerScript.JOINTS.size():
				var q: Quaternion = (s1[ji] as Quaternion).slerp(s2n[ji] as Quaternion, w)
				(dd[DancerScript.JOINTS[ji]] as Node3D).basis = Basis(q)
			(dd["pelvis"] as Node3D).position = (s1[DancerScript.JOINTS.size()] as Vector3).lerp(s2n[DancerScript.JOINTS.size()] as Vector3, w)
			res = r1.lerp(r2, w)
			res.z = lerp_angle(r1.z, r2.z, w)
		root.rotation = Vector3(0.0, float(dd["yaw"]) + res.z, 0.0)
		root.position += Vector3(res.x, res.y, 0.0)
		DancerScript.sync(dd, beat)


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

func _aj(bone: String, mesh: Mesh, pos_m: Vector3, col: Color, kind: String, rot := Vector3.ZERO, grp := 0, scl := Vector3.ONE) -> void:
	var ba := _ba(bone)
	if ba == null: return
	var r: Transform3D = jrest[bone]
	var des := Transform3D(Basis.from_euler(rot * (PI / 180.0)) * Basis.from_scale(scl), pos_m)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = _get_mat(col, kind)
	mi.transform = r.affine_inverse() * des
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ba.add_child(mi)
	armor_meshes.append([mi, grp, mi.transform])
	mi.visible = armor_all

func _amesh_box(sz: Vector3, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0) -> void:
	var bm := BoxMesh.new(); bm.size = sz
	_aj(bone, bm, pos, col, kind, rot, grp)

func _amesh_cyl(rt: float, rb: float, h: float, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0, seg := 16, rings := 1) -> void:
	var cm := CylinderMesh.new(); cm.top_radius = rt; cm.bottom_radius = rb; cm.height = h; cm.radial_segments = seg; cm.rings = rings
	_aj(bone, cm, pos, col, kind, rot, grp)

func _amesh_sph(r: float, bone: String, pos: Vector3, col: Color, kind := "sky", grp := 0, seg := 12, rings := 0) -> void:
	var sm := SphereMesh.new(); sm.radius = r; sm.height = r * 2.0; sm.radial_segments = seg; sm.rings = rings if rings > 0 else maxi(4, seg / 2)
	_aj(bone, sm, pos, col, kind, Vector3.ZERO, grp)

func _amesh_tor(ri: float, ro: float, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0, n_rings := 24, n_rseg := 8, scl := Vector3.ONE) -> void:
	var tm := TorusMesh.new(); tm.inner_radius = ri; tm.outer_radius = ro; tm.rings = n_rings; tm.ring_segments = n_rseg
	_aj(bone, tm, pos, col, kind, rot, grp, scl)

# ellipsoid: shared unit spheres per LOD (res 0..6 = 16x8/24x12/32x16/48x24/64x32/96x48/128x64 -> 288/624/1088/2400/4224/9408/16512 tris) scaled by rad
func _am_sph_mesh(rs: int, rg: int) -> SphereMesh:
	var key := "%d|%d" % [rs, rg]
	if am_sph_lods.has(key): return am_sph_lods[key]
	var sm := SphereMesh.new(); sm.radius = 1.0; sm.height = 2.0; sm.radial_segments = rs; sm.rings = rg
	am_sph_lods[key] = sm
	return sm

func _amesh_ell(rad: Vector3, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0, res := 1) -> void:
	var cfg: Array = [[16, 8], [24, 12], [32, 16], [48, 24], [64, 32], [96, 48], [128, 64], [56, 28]][clampi(res, 0, 7)]
	_aj(bone, _am_sph_mesh(int(cfg[0]), int(cfg[1])), pos, col, kind, rot, grp, rad)

# rounded mech plate: true beveled box (subdivided cube: inner box + radius-r sphere sweep -> flat faces, rounded edges/corners),
# indexed smooth normals, cached per size/bevel/res; n subdivisions per face -> 12*n*n tris (n=4:192, 5:300, 6:432, 7:588)
func _am_rbox_mesh(sz: Vector3, bev: float, n: int) -> ArrayMesh:
	var key := "%s|%.2f|%d" % [str(sz.snapped(Vector3(0.001, 0.001, 0.001))), bev, n]
	if am_rbox_cache.has(key): return am_rbox_cache[key]
	var h := sz * 0.5
	var r := minf(minf(h.x, h.y), h.z) * clampf(bev, 0.05, 0.5)
	var ih := Vector3(maxf(h.x - r, 0.0), maxf(h.y - r, 0.0), maxf(h.z - r, 0.0))
	var ts: Array = []
	for k in n + 1:
		ts.append(sin(PI * 0.5 * (2.0 * float(k) / float(n) - 1.0)))
	var faces := [
		[Vector3(0, 0, 1), Vector3(1, 0, 0), Vector3(0, 1, 0)],
		[Vector3(0, 0, -1), Vector3(-1, 0, 0), Vector3(0, 1, 0)],
		[Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)],
		[Vector3(-1, 0, 0), Vector3(0, -1, 0), Vector3(0, 0, 1)],
		[Vector3(0, 1, 0), Vector3(1, 0, 0), Vector3(0, 0, 1)],
		[Vector3(0, -1, 0), Vector3(1, 0, 0), Vector3(0, 0, -1)],
	]
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for fc in faces:
		var nrm: Vector3 = fc[0]; var ta: Vector3 = fc[1]; var tb: Vector3 = fc[2]
		var pts: Array = []
		for k in n + 1:
			for l in n + 1:
				var c := nrm * h + ta * (float(ts[k]) * h.dot(ta.abs())) + tb * (float(ts[l]) * h.dot(tb.abs()))
				var inn := Vector3(clampf(c.x, -ih.x, ih.x), clampf(c.y, -ih.y, ih.y), clampf(c.z, -ih.z, ih.z))
				var d := c - inn
				pts.append(inn + d.normalized() * r)
		for k in n:
			for l in n:
				var p00: Vector3 = pts[k * (n + 1) + l]; var p10: Vector3 = pts[(k + 1) * (n + 1) + l]
				var p01: Vector3 = pts[k * (n + 1) + l + 1]; var p11: Vector3 = pts[(k + 1) * (n + 1) + l + 1]
				for tri in [[p00, p10, p11], [p00, p11, p01]]:
					var v0: Vector3 = tri[0]; var v1: Vector3 = tri[1]; var v2: Vector3 = tri[2]
					if (v1 - v0).cross(v2 - v0).dot(v0 + v1 + v2) > 0.0:
						var tv := v1; v1 = v2; v2 = tv
					st.add_vertex(v0); st.add_vertex(v1); st.add_vertex(v2)
	st.index()
	st.generate_normals()
	var mesh := st.commit() as ArrayMesh
	am_rbox_cache[key] = mesh
	return mesh

func _amesh_rbox(sz: Vector3, bone: String, pos: Vector3, col: Color, kind := "lit", rot := Vector3.ZERO, grp := 0, bev := 0.34, n := 5) -> void:
	_aj(bone, _am_rbox_mesh(sz, bev, n), pos, col, kind, rot, grp)

func _build_robot_jeff() -> void:
	if jeff == null: return
	var sks := jeff.find_children("*", "Skeleton3D", true, false)
	if sks.is_empty(): return
	jskel = sks[0]
	jarmor.clear(); jrest.clear(); armor_meshes.clear(); armor_all = false
	var tris_j := 0
	for jm in jeff.find_children("*", "MeshInstance3D", true, false):
		var jmesh: Mesh = (jm as MeshInstance3D).mesh
		if jmesh: tris_j += jmesh.get_faces().size() / 3
	# GIANT ROBOT JEFF = Jeff as a 1980s camp super-robot: his pink hat + pink glasses + hair/mustache/lips stay visible,
	# hot-pink strapless bustier + gold heart (his crop top), gold metallic shorts + heart buckle, pink thigh-high sock armour
	# with white hearts, white cowboy boots w/ gold toes + spurs, pink jacket lapels, rainbow serape fan, asymmetric gold/blue
	# wrist cuffs (his bracelets); 500k-tri budget = high-res spheres/tori/cylinders + beveled plates.
	var P := Color("ff4fa8"); var PM := Color("d81b7a"); var PL := Color("fff2dc"); var W := Color("f6f2ff")
	var G := Color("ffd23a"); var G2 := Color("f5a81c"); var DG := Color("b87a12"); var ST := Color("8f97bd"); var DK := Color("241a36")
	var HE := Color("ff3b5c"); var CY := Color("3bd6ff"); var RB := Color("ff7a1f"); var RG := Color("58e36a"); var BL := Color("4b9bff"); var VI := Color("9b5cff")
	# ===== grp 0: Jeff torso core - cream robot torso + hot-pink strapless bustier plate + bust bulge, dark-gold heart emblem
	# with glowing pink core, cream robot midriff (ab plate, waist pistons, navel gem), dark jetpack + twin steel thrusters
	_amesh_ell(Vector3(0.37, 0.3, 0.23), "chest", Vector3(0, 1.35, 0.0), PL, "lit", Vector3.ZERO, 0, 5)
	_amesh_rbox(Vector3(0.62, 0.36, 0.15), "chest", Vector3(0, 1.365, 0.19), PM, "lit", Vector3.ZERO, 0, 0.34, 10)
	_amesh_ell(Vector3(0.3, 0.115, 0.125), "chest", Vector3(0, 1.45, 0.2), PM, "lit", Vector3.ZERO, 0, 4)
	_amesh_ell(Vector3(0.135, 0.14, 0.08), "chest", Vector3(0, 1.365, 0.295), DG, "lit", Vector3.ZERO, 0, 5)
	for hx in [-0.074, 0.074]:
		_amesh_ell(Vector3(0.078, 0.08, 0.07), "chest", Vector3(hx, 1.44, 0.3), DG, "lit", Vector3.ZERO, 0, 4)
	_amesh_ell(Vector3(0.085, 0.09, 0.045), "chest", Vector3(0, 1.37, 0.36), HE, "sky", Vector3.ZERO, 0, 3)
	for hx in [-0.05, 0.05]:
		_amesh_ell(Vector3(0.048, 0.05, 0.04), "chest", Vector3(hx, 1.423, 0.368), HE, "sky", Vector3.ZERO, 0, 2)
	_amesh_sph(0.032, "chest", Vector3(-0.04, 1.43, 0.412), PL, "sky", 0, 24, 12)
	_amesh_ell(Vector3(0.27, 0.16, 0.19), "spine", Vector3(0, 1.065, 0.02), PL, "lit", Vector3.ZERO, 0, 4)
	_amesh_rbox(Vector3(0.32, 0.075, 0.1), "spine", Vector3(0, 1.03, 0.165), PL, "lit", Vector3.ZERO, 0, 0.42, 8)
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.032, 0.032, 0.15, "spine", Vector3(0.165 * sg, 1.075, 0.02), ST, "lit", Vector3.ZERO, 0, 32, 6)
		_amesh_tor(0.036, 0.056, "spine", Vector3(0.165 * sg, 1.075, 0.02), G, "lit", Vector3.ZERO, 0, 24, 8)
	_amesh_rbox(Vector3(0.5, 0.42, 0.24), "chest", Vector3(0, 1.36, -0.26), DK, "lit", Vector3.ZERO, 0, 0.35, 8)
	_amesh_rbox(Vector3(0.56, 0.09, 0.28), "chest", Vector3(0, 1.585, -0.26), P, "lit", Vector3.ZERO, 0, 0.4, 6)
	_amesh_rbox(Vector3(0.3, 0.2, 0.05), "chest", Vector3(0, 1.36, -0.4), G, "lit", Vector3.ZERO, 0, 0.4, 6)
	_amesh_box(Vector3(0.16, 0.06, 0.04), "chest", Vector3(0, 1.36, -0.425), CY, "sky", Vector3.ZERO, 0)
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.1, 0.14, 0.4, "chest", Vector3(0.23 * sg, 1.16, -0.44), ST, "lit", Vector3.ZERO, 0, 48, 8)
		_amesh_tor(0.1, 0.145, "chest", Vector3(0.23 * sg, 0.985, -0.44), G, "lit", Vector3.ZERO, 0, 48, 16)
		_amesh_cyl(0.085, 0.0, 0.3, "chest", Vector3(0.23 * sg, 0.83, -0.44), RB, "sky", Vector3.ZERO, 0, 40, 8)
		_amesh_sph(0.07, "chest", Vector3(0.23 * sg, 0.93, -0.44), CY, "sky", 0, 32, 16)
	# ===== grp 1: jacket + trim - gold sweetheart neckline + hem, rainbow serape stripes, pink open-jacket lapels with gold
	# braid + embroidery swirls + conchos, bolo-tie brooch
	for sg in [1.0, -1.0]:
		_amesh_rbox(Vector3(0.2, 0.06, 0.08), "chest", Vector3(0.15 * sg, 1.5, 0.30), G, "lit", Vector3(0, 0, 18 * sg), 1, 0.42, 8)
	_amesh_rbox(Vector3(0.62, 0.055, 0.16), "chest", Vector3(0, 1.195, 0.17), G, "lit", Vector3.ZERO, 1, 0.42, 8)
	_amesh_box(Vector3(0.36, 0.024, 0.035), "spine", Vector3(0, 1.17, 0.222), HE, "sky", Vector3.ZERO, 1)
	_amesh_box(Vector3(0.36, 0.024, 0.035), "spine", Vector3(0, 1.145, 0.222), G, "sky", Vector3.ZERO, 1)
	_amesh_box(Vector3(0.36, 0.024, 0.035), "spine", Vector3(0, 1.12, 0.218), RG, "sky", Vector3.ZERO, 1)
	_amesh_box(Vector3(0.36, 0.024, 0.035), "spine", Vector3(0, 1.095, 0.214), BL, "sky", Vector3.ZERO, 1)
	for sg in [1.0, -1.0]:
		_amesh_rbox(Vector3(0.11, 0.42, 0.08), "chest", Vector3(0.25 * sg, 1.36, 0.27), P, "lit", Vector3(0, 14 * sg, 5 * sg), 1, 0.38, 8)
		_amesh_rbox(Vector3(0.03, 0.36, 0.04), "chest", Vector3(0.202 * sg, 1.36, 0.30), G, "lit", Vector3(0, 14 * sg, 5 * sg), 1, 0.42, 8)
		_amesh_tor(0.035, 0.055, "chest", Vector3(0.262 * sg, 1.445, 0.315), G, "lit", Vector3(90, 0, 0), 1, 40, 12)
		_amesh_sph(0.024, "chest", Vector3(0.256 * sg, 1.5, 0.312), G2, "lit", 1, 20, 10)
		_amesh_sph(0.024, "chest", Vector3(0.256 * sg, 1.25, 0.312), G2, "lit", 1, 20, 10)
	_amesh_tor(0.03, 0.055, "chest", Vector3(0, 1.535, 0.30), G, "lit", Vector3(90, 0, 0), 1, 48, 16)
	_amesh_ell(Vector3(0.032, 0.034, 0.03), "chest", Vector3(0, 1.535, 0.315), HE, "sky", Vector3.ZERO, 1, 1)
	# ===== grp 2: pauldrons + arms - pink dome pauldrons with gold equator ring, MINI PINK COWBOY HAT (brim, crown, gold band,
	# heart buckle, pink feather) on each shoulder, gold spike fin + heart pom, heart emblem; steel ball joints, piston biceps
	# with gold bands, pink sleeve gauntlets + pearl cuffs, gold elbow cuffs, asymmetric bracelet cuffs (R gold / L blue like
	# Jeff's wristbands), pearl boxing-glove fists with gold cuffs, pink knuckle plates + heart gems + studs
	for sg in [1.0, -1.0]:
		var ub := "upperarm.L" if sg > 0 else "upperarm.R"
		var sx: float = 0.27 * sg
		_amesh_sph(0.15, ub, Vector3(sx, 1.5, 0.0), DK, "lit", 2, 40, 20)
		_amesh_ell(Vector3(0.24, 0.21, 0.25), ub, Vector3(sx + 0.07 * sg, 1.53, 0.0), P, "lit", Vector3.ZERO, 2, 5)
		_amesh_tor(0.2, 0.255, ub, Vector3(sx + 0.06 * sg, 1.53, 0.0), G, "lit", Vector3(0, 0, 90), 2, 64, 24)
		_amesh_cyl(0.17, 0.185, 0.03, ub, Vector3(sx + 0.1 * sg, 1.775, 0.015), P, "lit", Vector3(0, 0, -14 * sg), 2, 48, 3)
		_amesh_cyl(0.078, 0.105, 0.11, ub, Vector3(sx + 0.088 * sg, 1.835, 0.015), P, "lit", Vector3(0, 0, -14 * sg), 2, 44, 6)
		_amesh_tor(0.082, 0.112, ub, Vector3(sx + 0.098 * sg, 1.802, 0.015), G, "lit", Vector3(0, 0, -14 * sg), 2, 40, 12)
		_amesh_sph(0.032, ub, Vector3(sx + 0.098 * sg, 1.8, 0.122), HE, "sky", 2, 24, 12)
		_amesh_cyl(0.011, 0.017, 0.17, ub, Vector3(sx + 0.1 * sg, 1.94, -0.018), P, "lit", Vector3(-18, 0, -12 * sg), 2, 20, 4)
		_amesh_cyl(0.0, 0.085, 0.26, ub, Vector3(sx + 0.26 * sg, 1.72, -0.06), G, "lit", Vector3(0, 0, -42 * sg), 2, 36, 6)
		_amesh_sph(0.06, ub, Vector3(sx + 0.25 * sg, 1.7, 0.04), HE, "sky", 2, 28, 14)
		_amesh_tor(0.07, 0.105, ub, Vector3(sx + 0.07 * sg, 1.52, 0.24), G, "lit", Vector3(90, 0, 0), 2, 40, 12)
		_amesh_ell(Vector3(0.06, 0.062, 0.05), ub, Vector3(sx + 0.07 * sg, 1.525, 0.255), HE, "sky", Vector3.ZERO, 2, 1)
		_amesh_cyl(0.07, 0.085, 0.24, ub, Vector3(0.375 * sg, 1.36, 0.0), ST, "lit", Vector3(0, 0, 31 * sg), 2, 36, 6)
		_amesh_tor(0.08, 0.115, ub, Vector3(0.405 * sg, 1.315, 0.0), G, "lit", Vector3(0, 0, 31 * sg), 2, 32, 12)
	for sg in [1.0, -1.0]:
		var fb := "forearm.L" if sg > 0 else "forearm.R"
		var hb := "hand.L" if sg > 0 else "hand.R"
		var rz: float = 31.0 * sg
		_amesh_sph(0.11, fb, Vector3(0.47 * sg, 1.22, 0.0), ST, "lit", 2, 40, 20)
		_amesh_rbox(Vector3(0.22, 0.32, 0.24), fb, Vector3(0.555 * sg, 1.095, 0.0), P, "lit", Vector3(0, 0, rz), 2, 0.34, 10)
		_amesh_rbox(Vector3(0.24, 0.17, 0.26), fb, Vector3(0.578 * sg, 1.06, 0.0), PL, "lit", Vector3(0, 0, rz), 2, 0.38, 8)
		_amesh_tor(0.12, 0.165, fb, Vector3(0.5 * sg, 1.175, 0.0), G, "lit", Vector3(0, 0, rz), 2, 48, 16)
		_amesh_tor(0.135, 0.19, fb, Vector3(0.618 * sg, 1.003, 0.026), G if sg < 0 else BL, "lit", Vector3(0, 0, rz), 2, 48, 16)
		_amesh_ell(Vector3(0.05, 0.06, 0.04), fb, Vector3(0.6 * sg, 1.065, 0.145), HE, "sky", Vector3(0, 0, rz), 2, 2)
		_amesh_ell(Vector3(0.2, 0.22, 0.2), hb, Vector3(0.665 * sg, 0.925, 0.05), W, "lit", Vector3(0, 0, rz), 2, 6)
		_amesh_tor(0.19, 0.235, hb, Vector3(0.645 * sg, 0.965, 0.04), G, "lit", Vector3(0, 0, rz), 2, 48, 16)
		_amesh_rbox(Vector3(0.15, 0.13, 0.06), hb, Vector3(0.665 * sg, 0.93, 0.235), P, "lit", Vector3(0, 0, rz), 2, 0.4, 7)
		_amesh_ell(Vector3(0.05, 0.052, 0.04), hb, Vector3(0.67 * sg, 0.925, 0.28), HE, "sky", Vector3(0, 0, rz), 2, 1)
		_amesh_sph(0.024, hb, Vector3(0.641 * sg, 0.97, 0.272), G, "lit", 2, 16, 8)
		_amesh_sph(0.024, hb, Vector3(0.689 * sg, 0.89, 0.272), G, "lit", 2, 16, 8)
	# ===== grp 3: gold metallic shorts + oval gold belt + heart buckle + studs + pink tassets/chaps, leg pistons + gold shorts-leg
	# rings, pink thigh-high sock cuisses + white sock bands, gold knee caps + heart gems, pink sock greaves with white heart
	# emblems, gold ankle cuffs, white robot cowboy boots with gold sole/toe cap, toe light, buckle gem, gold spur straps + rowels
	_amesh_rbox(Vector3(0.42, 0.24, 0.3), "hips", Vector3(0, 0.93, 0.0), DK, "lit", Vector3.ZERO, 3, 0.35, 8)
	_amesh_ell(Vector3(0.275, 0.185, 0.21), "hips", Vector3(0, 0.935, 0.01), G2, "lit", Vector3.ZERO, 3, 5)
	_amesh_tor(0.22, 0.28, "hips", Vector3(0, 1.005, 0.0), G, "lit", Vector3.ZERO, 3, 64, 24, Vector3(1.1, 1.0, 0.8))
	_amesh_tor(0.07, 0.105, "hips", Vector3(0, 0.98, 0.235), G, "lit", Vector3(90, 0, 0), 3, 48, 16)
	_amesh_ell(Vector3(0.06, 0.065, 0.045), "hips", Vector3(0, 0.98, 0.245), HE, "sky", Vector3.ZERO, 3, 2)
	_amesh_rbox(Vector3(0.4, 0.24, 0.07), "hips", Vector3(0, 0.84, -0.19), P, "lit", Vector3(12, 0, 0), 3, 0.4, 8)
	for sg in [1.0, -1.0]:
		_amesh_sph(0.03, "hips", Vector3(0.17 * sg, 1.005, 0.2), G2, "lit", 3, 20, 10)
		_amesh_rbox(Vector3(0.09, 0.3, 0.32), "hips", Vector3(0.3 * sg, 0.84, 0.0), P, "lit", Vector3(0, 0, 16 * sg), 3, 0.4, 10)
		_amesh_rbox(Vector3(0.1, 0.06, 0.34), "hips", Vector3(0.345 * sg, 0.72, 0.0), G, "lit", Vector3(0, 0, 16 * sg), 3, 0.42, 8)
		_amesh_sph(0.03, "hips", Vector3(0.345 * sg, 0.853, 0.0), HE, "sky", 3, 20, 10)
	for sg in [1.0, -1.0]:
		var tb := "thigh.L" if sg > 0 else "thigh.R"
		var sb := "shin.L" if sg > 0 else "shin.R"
		var ftb := "foot.L" if sg > 0 else "foot.R"
		var lx: float = 0.125 * sg
		_amesh_cyl(0.095, 0.11, 0.26, tb, Vector3(0.13 * sg, 0.82, 0.01), ST, "lit", Vector3.ZERO, 3, 40, 8)
		_amesh_tor(0.1, 0.14, tb, Vector3(0.13 * sg, 0.89, 0.0), G, "lit", Vector3.ZERO, 3, 40, 12)
		_amesh_ell(Vector3(0.155, 0.185, 0.165), tb, Vector3(0.13 * sg, 0.645, 0.02), P, "lit", Vector3.ZERO, 3, 5)
		_amesh_tor(0.145, 0.188, tb, Vector3(0.13 * sg, 0.735, 0.02), PL, "lit", Vector3.ZERO, 3, 48, 16)
		_amesh_sph(0.105, sb, Vector3(lx, 0.52, 0.03), ST, "lit", 3, 36, 18)
		_amesh_ell(Vector3(0.1, 0.12, 0.08), sb, Vector3(lx, 0.53, 0.13), G, "lit", Vector3.ZERO, 3, 3)
		_amesh_ell(Vector3(0.048, 0.052, 0.04), sb, Vector3(lx, 0.535, 0.2), HE, "sky", Vector3.ZERO, 3, 1)
		_amesh_rbox(Vector3(0.25, 0.34, 0.27), sb, Vector3(lx, 0.35, 0.02), P, "lit", Vector3.ZERO, 3, 0.34, 10)
		_amesh_ell(Vector3(0.036, 0.036, 0.025), sb, Vector3(lx, 0.36, 0.175), PL, "lit", Vector3.ZERO, 3, 0)
		_amesh_ell(Vector3(0.026, 0.026, 0.022), sb, Vector3(lx - 0.028, 0.388, 0.17), PL, "lit", Vector3.ZERO, 3, 0)
		_amesh_ell(Vector3(0.026, 0.026, 0.022), sb, Vector3(lx + 0.028, 0.388, 0.17), PL, "lit", Vector3.ZERO, 3, 0)
		_amesh_tor(0.15, 0.2, sb, Vector3(lx, 0.215, 0.015), G, "lit", Vector3.ZERO, 3, 48, 16)
		_amesh_rbox(Vector3(0.34, 0.19, 0.46), ftb, Vector3(lx, 0.105, 0.05), PL, "lit", Vector3.ZERO, 3, 0.34, 10)
		_amesh_rbox(Vector3(0.37, 0.07, 0.52), ftb, Vector3(lx, 0.035, 0.06), G, "lit", Vector3.ZERO, 3, 0.42, 8)
		_amesh_rbox(Vector3(0.32, 0.13, 0.14), ftb, Vector3(lx, 0.075, 0.3), G, "lit", Vector3.ZERO, 3, 0.38, 8)
		_amesh_sph(0.045, ftb, Vector3(lx, 0.085, 0.375), CY, "sky", 3, 24, 12)
		_amesh_tor(0.032, 0.055, ftb, Vector3(lx, 0.175, 0.283), G, "lit", Vector3(90, 0, 0), 3, 32, 10)
		_amesh_ell(Vector3(0.03, 0.032, 0.028), ftb, Vector3(lx, 0.175, 0.29), HE, "sky", Vector3.ZERO, 3, 1)
		_amesh_rbox(Vector3(0.36, 0.04, 0.06), ftb, Vector3(lx, 0.13, -0.19), G, "lit", Vector3.ZERO, 3, 0.42, 5)
		_amesh_tor(0.03, 0.06, ftb, Vector3(lx, 0.08, -0.225), G, "lit", Vector3(90, 0, 0), 3, 24, 8)
		_amesh_sph(0.022, ftb, Vector3(lx, 0.08, -0.232), HE, "sky", 3, 16, 8)
	# ===== grp 4: Jeff's own pink hat robot-ified (gold hat band + conchos + heart buckle, slim antennae w/ orbs), his pink
	# glasses kept visible inside thin glowing cyan robot eye-rims, open gold headset arms, pink cheek-guard fins, rainbow
	# serape fan (red/orange/yellow/green/blue/violet panels + gold tassels + clasp) on the back, back thruster nozzles + flames
	_amesh_tor(0.112, 0.152, "hat", Vector3(0, 2.03, -0.06), G, "lit", Vector3.ZERO, 4, 64, 24)
	_amesh_tor(0.035, 0.06, "hat", Vector3(0, 2.03, 0.072), G, "lit", Vector3(90, 0, 0), 4, 32, 10)
	_amesh_ell(Vector3(0.04, 0.042, 0.03), "hat", Vector3(0, 2.032, 0.082), HE, "sky", Vector3.ZERO, 4, 1)
	for sg in [1.0, -1.0]:
		_amesh_sph(0.026, "hat", Vector3(0.066 * sg, 2.03, 0.05), G2, "lit", 4, 20, 10)
		_amesh_sph(0.026, "hat", Vector3(0.113 * sg, 2.03, 0.0), G2, "lit", 4, 20, 10)
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.016, 0.024, 0.32, "hat", Vector3(0.225 * sg, 2.17, -0.02), G, "lit", Vector3(0, 0, -24 * sg), 4, 24, 5)
		_amesh_sph(0.055, "hat", Vector3(0.305 * sg, 2.335, -0.02), P if sg > 0 else CY, "sky", 4, 28, 14)
	for sg in [1.0, -1.0]:
		_amesh_tor(0.031, 0.041, "head", Vector3(0.056 * sg, 1.822, 0.152), CY, "sky", Vector3(90, 0, 0), 4, 48, 16, Vector3(1.18, 1.0, 0.76))
	for sg in [1.0, -1.0]:
		_amesh_cyl(0.012, 0.012, 0.19, "head", Vector3(0.128 * sg, 1.835, 0.04), G, "lit", Vector3(-95, -14 * sg, 0), 4, 20, 4)
		_amesh_sph(0.02, "head", Vector3(0.152 * sg, 1.826, -0.055), CY, "sky", 4, 16, 8)
		_amesh_rbox(Vector3(0.03, 0.1, 0.085), "head", Vector3(0.148 * sg, 1.715, 0.005), P, "lit", Vector3.ZERO, 4, 0.4, 6)
	var fan_cols := [HE, RB, G, RG, BL, VI]
	var fan_ang := [-52.0, -31.0, -10.0, 10.0, 31.0, 52.0]
	for fi in 6:
		var fa: float = fan_ang[fi]
		var far: float = deg_to_rad(fa)
		var fcz: float = -0.452 - 0.018 * float(fi)
		var fcx: float = sin(far) * 0.225
		var fcy: float = 1.815 + (cos(far) - 1.0) * 0.085
		_amesh_ell(Vector3(0.086, 0.42, 0.07), "chest", Vector3(fcx, fcy, fcz), fan_cols[fi], "lit", Vector3(0, 0, -fa), 4, 7)
		_amesh_sph(0.052, "chest", Vector3(fcx + sin(far) * 0.42, fcy + cos(far) * 0.42, fcz), G, "lit", 4, 32, 16)
	_amesh_rbox(Vector3(0.46, 0.07, 0.12), "chest", Vector3(0, 1.44, -0.435), G, "lit", Vector3.ZERO, 4, 0.4, 6)
	for sg in [1.0, -1.0]:
		_amesh_tor(0.06, 0.09, "chest", Vector3(0.32 * sg, 1.46, -0.43), G, "lit", Vector3(0, 0, 22 * sg), 4, 40, 12)
		_amesh_cyl(0.0, 0.085, 0.34, "chest", Vector3(0.384 * sg, 1.302, -0.43), RB, "sky", Vector3(0, 0, 22 * sg), 4, 36, 8)
		_amesh_sph(0.055, "chest", Vector3(0.36 * sg, 1.39, -0.43), CY, "sky", 4, 28, 14)
	var tris_a := 0
	for e in armor_meshes:
		var am: Mesh = (e[0] as MeshInstance3D).mesh
		if am: tris_a += am.get_faces().size() / 3
	print("pillar: robotjeff armour=%d tris jeff=%d tris total=%d prims=%d" % [tris_a, tris_j, tris_a + tris_j, armor_meshes.size()])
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
	# the hero suit only ever exists for the intro cutscene (never re-enable it once gameplay is running)
	if state != "intro": return
	if suit != null and is_instance_valid(suit): return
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
	# ankle joints: the GLB pivots foot_L/R at y -0.45 under shin_L/R and bridges the gap to the shin cuff only with its
	# Suit_Dark (near-black) ankle sleeve + rod, which read as floating boots against the black void in the S7 low-angle
	# cuts; recolour those near-black boot/shin surfaces as leather so the ankle reads as a joint everywhere the suit shows
	var leather_mat: StandardMaterial3D = _get_mat(Color("8a5222"), "lit")
	for sfx in ["L", "R"]:
		for pn2 in ["shin_", "foot_"]:
			var leg_nd: Node3D = suit_parts.get(pn2 + sfx, null)
			var leg_mi := leg_nd as MeshInstance3D
			if leg_mi == null: continue
			var leg_mesh: Mesh = leg_mi.mesh
			if leg_mesh == null: continue
			for si in leg_mesh.get_surface_count():
				var smat: Material = leg_mesh.surface_get_material(si)
				var is_dark: bool = false
				if smat is StandardMaterial3D:
					var sc: Color = (smat as StandardMaterial3D).albedo_color
					is_dark = sc.r < 0.08 and sc.g < 0.08 and sc.b < 0.08
				if smat != null and String(smat.resource_name) == "Suit_Dark": is_dark = true
				if is_dark: leg_mi.set_surface_override_material(si, leather_mat)
	suit_par.clear()
	var by_node := {}
	for nm in suit_parts: by_node[suit_parts[nm]] = nm
	for nm in suit_parts:
		var pn: Node = (suit_parts[nm] as Node3D).get_parent()
		suit_par[nm] = str(by_node.get(pn, ""))
	if suit_parts.is_empty():
		# unknown naming: treat the whole GLB as one part so it still shows
		suit_parts["root"] = suit
		suit_rest["root"] = suit.transform
	_build_flames()

func _build_flames() -> void:
	# 3D thruster flame cones (reused for S7 launch and S9a chase): 2 nodes x (outer + inner cone) sharing ONE cone mesh
	# (20 tris) and TWO materials = 4 draw calls / 80 tris in total, hidden whenever no flame is active
	if _flame_L != null: return
	_flame_mesh = CylinderMesh.new()
	_flame_mesh.top_radius = 0.015; _flame_mesh.bottom_radius = 0.16; _flame_mesh.height = 1.0
	_flame_mesh.radial_segments = 10; _flame_mesh.rings = 1
	_flame_mesh.cap_top = false; _flame_mesh.cap_bottom = false
	_flame_mat_out = StandardMaterial3D.new()
	_flame_mat_out.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flame_mat_out.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flame_mat_out.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_flame_mat_out.cull_mode = BaseMaterial3D.CULL_DISABLED
	_flame_mat_out.albedo_color = Color(1.0, 0.34, 0.08, 0.42)
	_flame_mat_out.disable_receive_shadows = true
	_flame_mat_in = StandardMaterial3D.new()
	_flame_mat_in.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flame_mat_in.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flame_mat_in.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_flame_mat_in.cull_mode = BaseMaterial3D.CULL_DISABLED
	_flame_mat_in.albedo_color = Color(1.0, 0.84, 0.42, 0.62)
	_flame_mat_in.disable_receive_shadows = true
	for side in 2:
		var outer := MeshInstance3D.new()
		outer.name = "ThrusterFlame_L" if side == 0 else "ThrusterFlame_R"
		outer.mesh = _flame_mesh
		outer.material_override = _flame_mat_out
		outer.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		outer.visible = false
		var inner := MeshInstance3D.new()
		inner.name = "Core"
		inner.mesh = _flame_mesh
		inner.material_override = _flame_mat_in
		inner.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		inner.position = Vector3(0.0, -0.14, 0.0)
		inner.scale = Vector3(0.62, 0.72, 0.62)
		outer.add_child(inner)
		vp.add_child(outer)
		if side == 0: _flame_L = outer
		else: _flame_R = outer

func _flames_off() -> void:
	if _flame_L != null and _flame_L.visible: _flame_L.visible = false
	if _flame_R != null and _flame_R.visible: _flame_R.visible = false
	_flame_on = false

func _flames_set(on: bool, dir: Vector3, length: float, width: float, splay: float = 0.0) -> void:
	if _flame_L == null or _flame_R == null: return
	if not on or length <= 0.03 or suit_parts.is_empty():
		if _flame_on: _flames_off()
		return
	_flame_on = true
	var d: Vector3 = dir.normalized()
	var tm: float = intro_t
	for si in 2:
		var fl: MeshInstance3D = _flame_L if si == 0 else _flame_R
		var nd: Node3D = suit_parts.get("thruster_L" if si == 0 else "thruster_R", null)
		if nd == null:
			fl.visible = false
			continue
		var dsi: Vector3 = (d + Vector3((-1.0 if si == 0 else 1.0) * splay, 0.0, 0.0)).normalized()
		var fl_l: float = length * (0.86 + 0.14 * sin(tm * 31.0 + float(si) * 1.9))
		var fl_w: float = width * (0.9 + 0.12 * sin(tm * 27.0 + float(si) * 1.3))
		var b2: Basis = Basis(Quaternion(Vector3.UP, dsi)) * Basis.from_scale(Vector3(fl_w, fl_l, fl_w))
		fl.global_transform = Transform3D(b2, nd.global_position + dsi * (0.5 * fl_l + 0.04))
		fl.visible = true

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

# hero-suit lifetime: the ~300k-tri Steel Suit is only rendered/processed during the intro cutscene (S5-S9a).
# _start_climb() switches it fully off for the rest of the level (hidden + process_mode DISABLED, subtree never drawn,
# zero render/process cost in climb/fight). The node is kept (not freed) so QA/inspection stays valid, but every
# _suit_* entry point refuses to pose/show it while it is offline.
func _suit_online() -> bool:
	return suit != null and is_instance_valid(suit) and suit.process_mode != Node.PROCESS_MODE_DISABLED

func _suit_disable() -> void:
	if suit == null or not is_instance_valid(suit):
		print("pillar: suit_off visible=false process_mode=%d in_tree=false children=0" % Node.PROCESS_MODE_DISABLED)
		return
	suit.visible = false
	suit.process_mode = Node.PROCESS_MODE_DISABLED
	suit.set_process(false)
	suit.set_physics_process(false)
	suit.set_process_input(false)
	suit.set_process_unhandled_input(false)
	print("pillar: suit_off visible=%s process_mode=%d in_tree=%s children=%d" % [str(suit.visible), suit.process_mode, str(suit.is_inside_tree()), suit.get_child_count()])

func _suit_assembly(st: int) -> void:
	if not _suit_online(): return
	if suit_parts.has("root"):
		suit.visible = true; return
	for nm in suit_parts:
		var want: bool = int(STAGE_OF.get(nm, 0)) <= st
		var nd: Node3D = suit_parts[nm]
		if nd.visible != want: nd.visible = want

func _s2_clank(tm: float, pos: Vector3, col: Color) -> void:
	_sfx("clank", 1.0)
	_flash_v = maxf(_flash_v, 0.5)
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.3)
	_spark_at(pos, col, 16)
	_popup(pos + Vector3(0.0, 0.5, 0.25), "CLANK!", C_YEL)
	_jring(tm, 1.4, 5.4, 0.56, col)

func _suit_land_age(st: int) -> float:
	# age (s) at which the last part of assembly stage st lands in _suit_slam (u = 0.62 of dur 0.46, after the per-part stagger)
	var land: float = 0.0
	for nm in suit_parts:
		if int(STAGE_OF.get(nm, 0)) != st: continue
		var h: float = float(absi(hash(nm)) % 997) / 997.0
		land = maxf(land, h * 0.13 + 0.62 * 0.46)
	return land

func _suit_pose(d: Dictionary) -> void:
	if not _suit_online(): return
	for nm in suit_parts:
		var nd: Node3D = suit_parts[nm]
		var rest: Transform3D = suit_rest[nm]
		if d.has(nm):
			var e: Vector3 = d[nm]
			nd.transform = Transform3D(rest.basis * Basis.from_euler(e * (PI / 180.0)), rest.origin)
		else:
			nd.transform = rest
	# slam-in animation for the just-revealed assembly step (applied on top of this frame's pose, never persisted:
	# every _suit_pose() call rewrites all parts from rest first, so nothing can stay offset)
	if _asm_st >= 0 and _asm_age < 0.75: _suit_slam(_asm_st, _asm_age)
	if _asm_prev_st >= 0 and _asm_prev_age < 0.75: _suit_slam(_asm_prev_st, _asm_prev_age)

func _suit_parent_basis(nm: String) -> Basis:
	var b := Basis.IDENTITY
	var chain: Array = []
	var cur: String = str(suit_par.get(nm, ""))
	var guard := 0
	while cur != "" and guard < 8:
		var pn: Node3D = suit_parts.get(cur, null)
		if pn == null: break
		chain.push_front(pn.transform.basis)
		cur = str(suit_par.get(cur, ""))
		guard += 1
	for cb in chain: b = b * cb
	return b

func _suit_slam(st: int, age: float) -> void:
	if not _suit_online() or suit_parts.has("root"): return
	var dur := 0.46
	# pass 1: snapshot rest transforms + parent bases (before any part is moved)
	var todo: Array = []
	for nm in suit_parts:
		if int(STAGE_OF.get(nm, 0)) != st: continue
		var nd: Node3D = suit_parts[nm]
		var h := float(absi(hash(nm)) % 997) / 997.0
		var a := age - h * 0.13
		if a >= dur: continue
		todo.append([nm, nd, nd.transform, _suit_parent_basis(nm), h, a])
	# pass 2: fly in from off-screen with spin, overshoot on impact, bounce back to rest
	for it in todo:
		var nd: Node3D = it[1]
		var tf: Transform3D = it[2]
		var pb: Basis = it[3]
		var h: float = it[4]
		var a: float = it[5]
		var u := clampf(a / dur, 0.0, 1.0)
		var e := 1.0 - pow(1.0 - clampf(u / 0.62, 0.0, 1.0), 2.4)
		var inv := 1.0 - e
		var side := 1.0 if h > 0.5 else -1.0
		var off := Vector3(side * (2.4 + 1.6 * h) + sin(inv * PI) * 1.0 * side, 1.0 + 1.7 * h, 2.6 + 1.1 * (1.0 - h)) * inv
		var f := 1.0
		if u > 0.62:
			var s := (u - 0.62) / 0.38
			f = 1.0 + 0.24 * exp(-4.4 * s) * cos(s * PI * 2.2)
			off += Vector3(-side * 0.2, -0.18, 0.32) * (1.0 - smoothstep(0.0, 1.0, s)) * 0.6
		else:
			f = lerpf(0.26, 1.24, e)
		var spin := Basis.from_euler(Vector3((1.0 - h) * 2.8, side * 3.4, h * 2.6) * inv)
		nd.transform = Transform3D(tf.basis * spin * Basis.from_scale(Vector3.ONE * f), tf.origin + pb.inverse() * off)

func _suit_all() -> void:
	if not _suit_online() or suit_parts.has("root"): return
	for nm in suit_parts: (suit_parts[nm] as Node3D).visible = true

func _void(on: bool) -> void:
	if on:
		if world.visible: world.visible = false
		if sun_disc: sun_disc.visible = false
		if pillar_grp: pillar_grp.visible = false
		if stage_grp: stage_grp.visible = false
		if jeff: jeff.visible = false
		if seat_lift: seat_lift.visible = false
		if beam_mesh: beam_mesh.visible = false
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
		if sun_disc: sun_disc.visible = true
		if pillar_grp: pillar_grp.visible = true
		if stage_grp: stage_grp.visible = true
		if jeff: jeff.visible = true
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
	if _load_sunburst(): return
	_build_burst_legacy()

func _build_burst_legacy() -> void:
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
	var mr: Dictionary = it.get("marks", {})
	mk_rise_s = float(mr.get("rise_start", mk_rise_s)); mk_rise_e = float(mr.get("rise_end", mk_rise_e))
	mk_lights = float(mr.get("lights_on", mk_lights)); mk_getup = float(mr.get("getup", mk_getup))
	mk_sing = float(mr.get("sing_line", mk_sing)); mk_sing_e = float(mr.get("sing_end", mk_sing_e))
	mk_fog = float(mr.get("fog", mk_fog)); mk_drop = float(mr.get("drop", mk_drop))
	mk_s1 = float(mr.get("s1", mk_s1)); mk_s2 = float(mr.get("s2", mk_s2)); mk_s3 = float(mr.get("s3", mk_s3)); mk_s4 = float(mr.get("s4", mk_s4))
	mk_s5 = float(mr.get("s5", mk_s5)); mk_s6 = float(mr.get("s6", mk_s6)); mk_s7 = float(mr.get("s7", mk_s7)); mk_s8 = float(mr.get("s8", mk_s8))
	mk_s9 = float(mr.get("s9", mk_s9)); mk_end = float(mr.get("end", mk_end))
	int_ilen = float(it.get("len", mk_end))
	if int_ilen < mk_end: int_ilen = mk_end
	for c in it.get("captions", []):
		if typeof(c) == TYPE_DICTIONARY: intro_caps.append(c)
	if intro_caps.is_empty(): intro_caps = FALL_CAPS.duplicate(true)
	var has_open := false; var has_rise := false; var has_line := false
	for c in intro_caps:
		var ct0 := float(c.get("t", 999.0))
		if ct0 < 1.0: has_open = true
		if ct0 >= 2.5 and ct0 < 9.0: has_rise = true
		if absf(ct0 - mk_sing) < 2.0: has_line = true
	if not has_line: intro_caps.push_front({"t": mk_sing, "d": 5.6, "text": "I'm not dead mother fucker. I'm gayest of all!", "who": "jeff"})
	if not has_rise: intro_caps.push_front({"t": 3.8, "d": 3.4, "text": "Something enormous rises from the centre stage...", "who": "narr"})
	if not has_open: intro_caps.push_front({"t": 0.4, "d": 3.0, "text": "The arena stands empty at dusk...", "who": "narr"})
	# index the Jeff one-liners (taunts + shit_call)
	for v in adata.get("jeff_vox", []):
		if typeof(v) == TYPE_DICTIONARY:
			jeff_vox[str(v.get("id", ""))] = v
			jeff_vox_any.append(v)
	for v in adata.get("duets", []):
		if typeof(v) == TYPE_DICTIONARY: duets.append(v)
	for b in adata.get("barks", []):
		if typeof(b) == TYPE_DICTIONARY: barks[str(b.get("id", ""))] = b
	jeff_ids.clear()
	for v in jeff_vox_any:
		var vid := str(v.get("id", ""))
		if vid != "" and vid != "shit_call": jeff_ids.append(vid)

func _setup_audio() -> void:
	intro_p = AudioStreamPlayer.new(); intro_p.bus = "AnthemVox"; intro_p.volume_db = -3.5; add_child(intro_p)
	loop_p = AudioStreamPlayer.new(); loop_p.bus = "AnthemMusic"; loop_p.volume_db = -11.0; add_child(loop_p)
	loop_p.finished.connect(_loop_again)
	vox_p = AudioStreamPlayer.new(); vox_p.bus = "AnthemVox"; vox_p.volume_db = 0.0; add_child(vox_p)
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
		loop_t = 0.0
		loop_p.play()

func _loop_start() -> void:
	if loop_p.stream == null: return
	loop_on = true
	loop_t = 0.0
	loop_p.volume_db = -11.0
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
	if state == "fight":
		if fire_cd <= 0.0:
			_fire()
		return true
	return false

# ---------------------------------------------------------------- frame tick
func tick(dt: float) -> void:
	if finished: return
	var raw_dt: float = dt
	dt = minf(dt, 0.05)
	t += dt
	_update_fx(dt)
	hint_t = maxf(0.0, hint_t - dt)
	if state == "intro":
		_intro_tick(dt, raw_dt)
	else:
		m.score = score
		if state == "climb":
			_climb_tick(dt)
		elif state == "fight":
			_fight_tick(dt)
	_update_cam_cache()

func _update_fx(dt: float) -> void:
	if loop_on: loop_t += dt
	fire_cd = maxf(0.0, fire_cd - dt)
	muzzle_t = maxf(0.0, muzzle_t - dt)
	hit_mark = maxf(0.0, hit_mark - dt)
	hurt_flash = maxf(0.0, hurt_flash - dt * 2.4)
	splat_t = maxf(0.0, splat_t - dt)
	dash_fx = maxf(0.0, dash_fx - dt)
	jflash = maxf(0.0, jflash - dt * 3.2)
	banner_t = maxf(0.0, banner_t - dt)
	combo_t = maxf(0.0, combo_t - dt)
	if combo_t <= 0.0: combo = 0
	bass_fx = maxf(0.0, bass_fx - dt * 2.2)
	climb_flash = maxf(0.0, climb_flash - dt * 3.4)
	climb_kick = maxf(0.0, climb_kick - dt * 3.2)
	climb_hit_pulse = maxf(0.0, climb_hit_pulse - dt * 2.0)
	climb_band_pulse = maxf(0.0, climb_band_pulse - dt * 2.4)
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
	if hall_ready and hall != null: hall.tick(t)
	_dance_tick()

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
		var nd: Node3D = e[0]
		nd.visible = on
		if e.size() > 2: nd.transform = e[2]

func _armor_stage(st: int) -> void:
	armor_all = st >= 4
	for e in armor_meshes:
		var nd: Node3D = e[0]
		var vis: bool = int(e[1]) <= st
		if nd.visible != vis: nd.visible = vis
		if not vis and e.size() > 2: nd.transform = e[2]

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

# Jeff's dance clips are authored on the 134.4 BPM grid (8 or 4 beats): play them locked to the song so the hits land on the beat.
# tsec = seconds since the drop (mk_s1; every section start is a whole number of beats from it)
const JDANCE_IDLE := ["pillar_dance_groove", "pillar_dance_disco", "pillar_beckon", "pillar_dance_vogue", "pillar_dance_hype", "pillar_clap_sing", "pillar_dance_spin", "pillar_point"]
var _idle_clock := 0.0
func _jdance(nm: String, tsec: float, blend := 0.2) -> void:
	if jap == null or not jap.has_animation(nm):
		_jplay(nm, blend)
		return
	var ln: float = jap.get_animation(nm).length
	var nbt: float = maxf(1.0, roundf(ln / BEAT2))
	var want: float = fposmod(tsec / BEAT2, nbt) / nbt * ln
	if jeff_cur != nm:
		jap.play(nm, blend)
		jeff_cur = nm
		jap.seek(want, true)
	else:
		var d: float = fposmod(jap.current_animation_position - want + ln * 0.5, ln) - ln * 0.5
		if absf(d) > 0.12: jap.seek(want, false)
	jap.speed_scale = ln / (nbt * BEAT2)

# hold a clip at an exact time (speed 0 + seek): used for Jeff's face-down duo_punch end pose and rewinding it to get up
func _jhold(clip: String, at: float) -> void:
	if jap == null or not jap.has_animation(clip): return
	if jeff_cur != clip:
		jap.play(clip, 0.0)
		jeff_cur = clip
	jap.speed_scale = 0.0
	jap.seek(clampf(at, 0.0, maxf(0.0, jap.get_animation(clip).length - 0.01)), true)

func _beam_off() -> void:
	beam_on = false
	beam_dual = false
	if beam_mesh: beam_mesh.visible = false
	if beam2_mesh: beam2_mesh.visible = false

func _clear_laser() -> void:
	laser_state = ""
	laser_t = 0.0

func _clear_bolts() -> void:
	for b in bolts:
		if is_instance_valid(b.n): b.n.queue_free()
	bolts.clear()
	pending.clear()

# ---------------------------------------------------------------- INTRO cutscene (v53: 150.57 s, 134.4 BPM, flow: pillar rise -> Jeff up -> Jeff grows -> HERO TRANSFORMS -> gameplay)
const BEAT2 := 0.446428571        # beat at 134.4 BPM (168 * 0.8: the whole song is 20% slower)

func _intro_tick(dt: float, raw_dt: float = -1.0) -> void:
	if raw_dt < 0.0: raw_dt = dt
	if _frozen or (intro_p != null and intro_p.stream_paused):
		_intro_wall_last = Time.get_ticks_usec()
		return
	var now_usec: int = Time.get_ticks_usec()
	var first_tick: bool = not _intro_clock_ready
	if first_tick:
		_intro_clock_ready = true
		_intro_wall_last = now_usec
		_intro_sim_t = intro_t
		_intro_win_wall = 0.0
		_intro_win_raw = 0.0
		_intro_realtime = true
	var wall_step: float = clampf(float(now_usec - _intro_wall_last) / 1000000.0, 0.0, 1.0)
	_intro_wall_last = now_usec
	if not first_tick:
		_intro_win_wall += wall_step
		_intro_win_raw += maxf(raw_dt, 0.0)
		if _intro_win_wall >= 0.05 or _intro_win_raw >= 0.05:
			if _intro_win_wall <= 0.002:
				_intro_realtime = false
			else:
				var rate: float = _intro_win_raw / _intro_win_wall
				_intro_realtime = rate > 0.70 and rate < 1.45
			_intro_win_wall = 0.0
			_intro_win_raw = 0.0
	var step_dt: float = dt if first_tick else maxf(raw_dt, dt)
	_intro_sim_t += step_dt
	var next_t: float = intro_t + step_dt
	var audio_live: bool = intro_p != null and intro_p.stream != null and intro_p.playing and not intro_p.stream_paused
	if audio_live and _intro_realtime:
		var pos: float = intro_p.get_playback_position()
		var song_len: float = intro_p.stream.get_length()
		if pos >= intro_t - 0.5:
			next_t = maxf(intro_t, pos)
			if pos >= song_len - 0.02:
				next_t = maxf(next_t, intro_t + step_dt)
		else:
			next_t = intro_t + step_dt
	elif not _intro_realtime:
		next_t = maxf(intro_t + step_dt, _intro_sim_t)
	intro_t = maxf(intro_t, next_t)
	intro_song_t = intro_t
	if _offset_log and intro_t >= _offset_next:
		var spos: float = intro_p.get_playback_position() if intro_p != null else -1.0
		print("offset t=%.1f intro_t=%.3f song=%.3f offset=%.3f realtime=%s" % [_offset_next, intro_t, spos, intro_t - spos, str(_intro_realtime)])
		_offset_next += 10.0
	_intro_scene(intro_t)
	if intro_t >= int_ilen:
		_start_climb(true)

func _skip_intro() -> void:
	if state != "intro": return
	_start_climb(true)

func _start_climb(from_intro: bool) -> void:
	state = "climb"; phase = "climb"
	_void(false)
	# canonical gameplay lighting: natural end and SKIP at any moment must start identical
	if env:
		env.background_mode = Environment.BG_SKY
		env.ambient_light_color = Color(0.5, 0.38, 0.62)
		env.ambient_light_energy = 0.6
		env.fog_enabled = true
	if sun: sun.light_energy = 1.35
	if fill: fill.light_energy = 0.9
	if stage_spot: stage_spot.light_energy = 5.5
	if spot:
		spot.visible = false
		spot.light_energy = 9.0
		spot.position = Vector3.ZERO
		spot.rotation = Vector3.ZERO
	if burst: burst.visible = false
	if suit:
		# canonical hidden-suit transform so SKIP at any moment and the natural end leave identical state
		suit.position = RIDGE_POS
		suit.rotation = Vector3.ZERO
		suit.scale = Vector3.ONE
	_suit_disable()
	_flames_off()
	if sign_grp:
		sign_grp.position.y = SIGN_LIFT_S9B
		sign_grp.visible = true
	if _comet: _comet.visible = false
	if _stars_root: _stars_root.visible = false
	_glow_set(false)
	if arena_node: arena_node.visible = true
	_update_rise_fx(9999.0)
	_update_fx_rings(9999.0)
	_hall_aftermath()
	_sky_base()
	if _rise_lamp_mat: _rise_lamp_mat.albedo_color = Color("fff4c8")
	_act1_flags = 0; _core_v = 0.0; _core_s = 1.0; _streak_v = 0.0; _rocket_v = 0.0; _line_pop = 0.0; _s9b_v = 0.0; _comet_v = 0.0
	_asm_st = -1; _asm_age = 99.0; _asm_prev_st = -1; _asm_prev_age = 99.0
	_fog_v = 0.0; _flash_v = 0.0; _spot_v = 0.0; _speed_v = 0.0; _bars_v = 0.0; _petal_v = 0.0; _fade_v = 0.0; _burst_v = 0.0
	intro_t = int_ilen
	if intro_p.playing: intro_p.stop()
	if m.get("shake") != null: m.shake = 0.0
	climb_h = CLIMB_Y0; th = 0.0; j_az = 0.0; aim_yaw = 0.0; aim_pitch = 0.0
	_climb_haze()
	_set_jscale(JSCALE)
	_robot_set(true)
	if pillar_grp: pillar_grp.position.y = 0.0; pillar_grp.visible = true
	if stage_grp: stage_grp.position.y = 0.0; stage_grp.visible = true
	if jeff: jeff.position = Vector3(0, TOP_Y, JR); jeff.rotation = Vector3.ZERO; jeff.visible = true
	climb_vel = 0.0; circle_vel = 0.0
	jeff_hp = JEFF_MAX
	oil = 100.0; jstagger_t = 0.0; duet_i = 0; duet_h = DUET_H.duplicate()
	duet_active = false; duet_stage = ""
	climb_atk_cd = 1.6; climb_atk = ""; climb_atk_i = 0; climb_descend = false
	climb_stage = 0; _climb_seq_stage = 0; _sweep_alt = 1.0
	climb_atk_hit = false; climb_mercy = 0.0; _climb_clean_pending = false; _climb_clean_t = 0.0; climb_clean_n = 0; climb_atk_counts = {}
	climb_band_i = 0; climb_band_pulse = 0.0; climb_band_n = 0; climb_mile = 0; climb_flash = 0.0; climb_kick = 0.0; climb_hit_pulse = 0.0; _climb_tell_t = 1.9
	volley_t = 0.0; volley_armed = false; _bot_dir = 0.0; _bot_down = false
	_beam_off()
	_climb_fx_show(true)
	_fight_fx_show(false)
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
	_climb_cam(0.0)
	_update_cam_cache()

var _hud_started := false
var _intro_cam_done := false

func _set_cam(pos: Vector3, target: Vector3, fov := FOV, roll := 0.0) -> void:
	if cam == null: return
	cam.fov = fov
	if pos.distance_to(target) < 0.01: target = pos + Vector3(0, 0, -1)
	cam.look_at_from_position(pos, target, Vector3.UP)
	if absf(roll) > 0.0001: cam.rotate_object_local(Vector3(0, 0, 1), roll)
	_cpos = pos
	_cfw = (target - pos).normalized()

func _update_cam_cache() -> void:
	if cam == null: return
	_cpos = cam.global_position
	_cfw = -cam.global_basis.z.normalized()

func _beat_hit(t0: float, tm: float, period: float) -> bool:
	return tm >= t0 and fposmod(tm - t0, period) < 0.09

# seat pod parked at the arena floor centre-front (used in the hero-transformation setup shots)
func _park_seat() -> void:
	if seat_lift:
		seat_lift.visible = true
		seat_lift.position = Vector3(0.0, 0.0, 13.0)
		seat_lift.rotation = Vector3.ZERO
	if seat_hero: seat_hero.visible = false

func _mama_ready() -> bool:
	return dancer_grp != null and dancers.size() > TRASHY_IDX and str(dancers[TRASHY_IDX].get("kind", "")) == "mama"

func _intro_scene(tm: float) -> void:
	# resets per frame; the shots below set their own overlay strengths
	_fog_v = 0.0; _flash_v = 0.0; _spot_v = 0.0; _speed_v = 0.0; _bars_v = 0.0; _petal_v = 0.0; _fade_v = 0.0; _burst_v = 0.0
	_core_v = 0.0; _core_s = 1.0; _streak_v = 0.0; _rocket_v = 0.0; _line_pop = 0.0; _s9b_v = 0.0; _comet_v = 0.0
	_glow_set(false)
	_flames_off()
	_asm_st = -1; _asm_age = 99.0; _asm_prev_st = -1; _asm_prev_age = 99.0
	if tm < mk_s5: _s5_stage_seen = -1; _s5_fx_step = -1
	if tm < mk_s2 or tm >= mk_s3: _s2_fx_step = -1
	if tm < mk_s7 or tm >= mk_s8:
		_s7_launch_t0 = -99.0
		_s7_banner_fired = false
	if sign_grp:
		var sg_lift: float = 0.0
		if tm >= mk_s1 and tm < mk_s4: sg_lift = SIGN_LIFT_HI
		elif tm >= mk_s9 and tm < mk_end: sg_lift = SIGN_LIFT_S9B
		sign_grp.position.y = sg_lift
		if not sign_grp.visible: sign_grp.visible = true
	if _comet: _comet.visible = false
	# repeated QA / restart: a fresh intro pass brings the hero suit back online; gameplay (climb/fight) never does
	if suit != null and is_instance_valid(suit) and suit.process_mode == Node.PROCESS_MODE_DISABLED and state == "intro":
		suit.process_mode = Node.PROCESS_MODE_INHERIT
		suit.visible = false
	if not _suit_online(): return
	_update_sky_dressing(tm)
	if pillar_grp:
		pillar_grp.visible = true
		pillar_grp.position.y = 0.0
	if stage_grp:
		stage_grp.visible = true
		stage_grp.position.y = 0.0
	_update_rise_fx(tm)
	_set_sky_mood(tm)
	_set_rise_lamps(tm)
	# thin white flash on every section cut (beat-timed editing; makes the scene changes feel like cuts)
	for kb in [mk_s1, mk_s2, mk_s3, mk_s4, mk_s5, mk_s6, mk_s7, mk_s8, mk_s9]:
		if tm >= kb and tm < kb + 0.14:
			_flash_v = maxf(_flash_v, 0.38 * (1.0 - (tm - kb) / 0.14))
	if tm < mk_drop:
		# ===== ACT 1 (0 -> 22 s): inside the Jeff & Patrick song hall (reused stadium: steep horseshoe stands full of fans,
		# walls, roof trusses + breakable roof cap). Empty + readable in the wide opening shot (0-1.5 s); then the pillar
		# rises out of the floor pit in ONE smooth continuous push (1.5-8.8 s, eased, no stepped bursts: streaming shockwave
		# rings, rock debris, dust columns, glowing base cracks, camera rumble) and PUNCHES THROUGH the roof cap at
		# ROOF_BREAK_RU (cap shatters, roof shards + dust + a dusk light shaft pour through the torn hole); lights stutter on
		# at 9.2 s; Jeff lies face-down where Patrick's groin punch left him (duo_punch end pose) and pushes himself up
		# (11.6-13.1 s), points and sings "Gayness is the best trait of all!".
		_void(false)
		if suit: suit.visible = false
		if seat_lift: seat_lift.visible = false
		var T := mk_rise_e - mk_rise_s
		var ru := _rise_progress(tm)
		var pdy := RISE_DROP * (1.0 - ru)
		if tm < mk_rise_s: pdy = RISE_DROP
		if pillar_grp: pillar_grp.position.y = pdy
		var surge := _rise_surge(tm)
		var t_brk := _roof_break_time()
		var b_age := tm - t_brk
		var shock := 0.0
		if b_age >= 0.0: shock = exp(-b_age * 2.2)
		# roof cap break: hide the intact cap, fire the collapse (deterministic via b_age; flag guards the one-shot audio)
		if tm < mk_rise_s:
			_act1_flags = 0; _act1_rumble_n = -1
			if hall != null and hall.roof_cap_root != null and is_instance_valid(hall.roof_cap_root): hall.roof_cap_root.visible = true
		if b_age >= 0.0 and not _roof_broken:
			_roof_broken = true
			if hall != null and hall.roof_cap_root != null and is_instance_valid(hall.roof_cap_root): hall.roof_cap_root.visible = false
		if b_age >= 0.0 and b_age < 0.25 and (_act1_flags & 1) == 0:
			_act1_flags |= 1
			_sfx("thud", 1.0); _sfx("clank", 0.9); _sfx("whoosh", 0.9); _sfx("power", 0.65); _sfx("spark", 0.6)
			_ring_burst(t_brk, 9.0, 32.0, 0.9, Color(1.0, 0.92, 0.66, 0.9), Vector3.ZERO, 3.0, true)
		# continuous rumble while rising (no discrete thud bursts): a soft thud every ~0.6 s scaled by the rise speed
		if tm >= mk_rise_s and tm < mk_rise_e:
			var rn := int(floor((tm - mk_rise_s) / 0.62))
			if rn != _act1_rumble_n:
				_act1_rumble_n = rn
				_sfx("thud", 0.3 + 0.25 * surge)
				if rn % 3 == 1: _sfx("boost", 0.22)
		if tm >= mk_lights and (_act1_flags & 16) == 0:
			_act1_flags |= 16
			_sfx("spark", 0.8); _sfx("clank", 0.6)
		if b_age >= 0.0 and b_age < 0.55:
			_flash_v = maxf(_flash_v, 0.85 * exp(-b_age * 6.0))
		var shake := 0.0
		if tm >= mk_rise_s and tm < mk_rise_e + 1.5:
			var fall := 1.0 - clampf((tm - mk_rise_e) / 1.5, 0.0, 1.0)
			shake = (0.16 + 0.62 * surge + 1.15 * shock) * fall
		var sh := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), randf_range(-0.35, 0.35)) * shake * 0.6
		sh.y += 0.16 * surge * sin(tm * 23.0) + 0.45 * shock * sin(b_age * 26.0)
		if m.get("shake") != null: m.shake = maxf(m.shake, shake * 0.66)
		var cu := clampf((tm - mk_lights) / 10.0, 0.0, 1.0)
		var cam2_pos := Vector3(0.5 * sin(tm * 0.4), TOP_Y + 3.55 - 0.2 * cu, 15.6 - 0.8 * cu)
		var cam2_tgt := Vector3(0.0, TOP_Y + 1.65 + 0.3 * cu, 5.0)
		# camera ride for the 238 m tower: (1) opening spectator shot from the hall upper tier, (2) drift in as the pillar climbs
		# to the roof and punches the cap (~3.7 s), (3) dart up through the torn hole and chase the stage up the shaft (camera
		# rides ~3.6 m above the rising deck, wind streaks on), (4) settle onto the stage-front framing by ~10.5 s
		var stage_y := TOP_Y + pdy
		var p0 := Vector3(5.6, 25.0, 41.5)
		var p1 := Vector3(3.6, 23.4, 33.5)
		var chase_p := Vector3(5.8, stage_y + 3.6, 15.2)
		var chase_t := Vector3(0.0, stage_y + 2.4, 0.0)
		var rise_pos := p0 + sh
		var rise_tgt := Vector3(0.0, 19.5 + 0.6 * sin(tm * 0.8), 0.0) + sh * 0.4
		if tm >= mk_rise_s and tm < t_brk:
			var a1 := smoothstep(0.0, 1.0, (tm - mk_rise_s) / maxf(0.1, t_brk - mk_rise_s))
			rise_pos = p0.lerp(p1, a1) + sh
			rise_tgt = Vector3(0.0, lerpf(19.5, 39.5, smoothstep(0.03, ROOF_BREAK_RU, ru)), 0.0) + sh * 0.4
		elif tm >= t_brk and tm < t_brk + 1.0:
			var s_out := clampf((tm - t_brk) / 1.0, 0.0, 1.0)
			var ez := 1.0 - pow(1.0 - s_out, 2.4)
			var ey := s_out * s_out * (3.0 - 2.0 * s_out)
			rise_pos = Vector3(lerpf(p1.x, chase_p.x, ey), lerpf(p1.y, chase_p.y, ey), lerpf(p1.z, chase_p.z, ez) - 3.0 * sin(PI * s_out)) + sh * 0.7
			rise_tgt = Vector3(0.0, lerpf(39.5, chase_t.y, smoothstep(0.0, 0.65, s_out)), 0.0) + sh * 0.4
		elif tm >= t_brk + 1.0:
			rise_pos = Vector3(chase_p.x + 0.35 * sin(tm * 0.7), chase_p.y + 0.25 * sin(tm * 1.3), chase_p.z) + sh * 0.7
			rise_tgt = chase_t + sh * 0.3
		var cb := smoothstep(mk_rise_e - 0.25, mk_lights + 1.25, tm)
		if tm > t_brk + 0.3 and cb < 0.98:
			_speed_v = maxf(_speed_v, 0.45 * clampf((tm - t_brk - 0.3) / 0.5, 0.0, 1.0) * (1.0 - cb))
		_set_cam(rise_pos.lerp(cam2_pos + sh * 0.3, cb), rise_tgt.lerp(cam2_tgt, cb), lerpf(60.0, 52.0, cb) + 3.5 * surge * (1.0 - cb) + 4.0 * shock * (1.0 - cb), -0.02 * shake * sin(tm * 8.5))
		var on := 0.0
		if tm >= mk_lights:
			on = clampf((tm - mk_lights) / 0.45, 0.0, 1.0) * _lights_on_blink(tm)
		env.ambient_light_energy = lerpf(0.5, 0.62, on) + 0.08 * surge * (1.0 - on)
		sun.light_energy = lerpf(0.85, 1.35, on) + 0.4 * surge * (1.0 - on)
		fill.light_energy = lerpf(0.5, 0.9, on)
		if stage_spot: stage_spot.light_energy = 5.8 * on * (0.86 + 0.14 * sin(tm * 11.0))
		_aim_stage_spot(Vector3(0, 0, 1))
		var up_u := clampf((tm - mk_getup) / 1.5, 0.0, 1.0)
		var up_e := up_u * up_u * (3.0 - 2.0 * up_u)
		_set_jscale(JSCALE_SMALL)
		_robot_set(false)
		if jeff:
			jeff.rotation = Vector3.ZERO
			jeff.position = Vector3(0.0, TOP_Y + pdy, 0.0)
		var jp_len: float = 2.55
		if jap != null and jap.has_animation("duo_punch"): jp_len = maxf(0.1, jap.get_animation("duo_punch").length - 0.03)
		if tm < mk_getup:
			# dead: hunched forward / face-down in the end pose of duo_punch (how Patrick's groin punch left him), held frozen
			if jap != null and jap.has_animation("duo_punch"):
				_jhold("duo_punch", jp_len)
			else:
				if jeff_cur != "idle": _jplay("idle", 0.2, 0.0, true)
				if jap: jap.speed_scale = 0.0
		elif tm < mk_getup + 1.5:
			# pushing himself up off the deck: rewind duo_punch from its face-down end pose back to standing over 1.5 s
			if jap != null and jap.has_animation("duo_punch"):
				_jhold("duo_punch", lerpf(jp_len, 0.0, up_e))
			else:
				_jplay("pillar_beckon", 0.3, 0.42)
		else:
			if jeff_cur != "pillar_point": _jplay("pillar_point", 0.3, 0.85, true)
			_jface(Vector3(0.5 * sin(tm * 0.4), 6.0, 15.0), 1.0, true)
		_fog_v = clampf((tm - mk_fog) / maxf(0.15, mk_drop - mk_fog), 0.0, 1.0) * 0.95
		_fade_v = clampf(1.0 - tm / 0.7, 0.0, 1.0)
		if _last_step != 0: _last_step = 0
	elif tm < mk_s2:
		# ===== S1 (Jeff verse #1, 22.0-36.29): normal-size Jeff alive on the centre stage, singing & taunting the hero below.
		_void(false)
		if suit: suit.visible = false
		if seat_lift: seat_lift.visible = false
		_set_jscale(JSCALE_SMALL); _robot_set(false)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
		var te := tm - mk_s1
		var sec := mk_s2 - mk_s1
		var u := clampf(te / sec, 0.0, 1.0)
		_flash_v = maxf(_flash_v, 0.15 if _beat_hit(mk_s1 + 1.2, tm, BEAT2 * 2.0) else 0.0)
		_petal_v = 0.45
		if u < 0.36:
			# wide front: he throws his arms open (clap-sing)
			_jdance("pillar_dance_groove" if te < 8.0 * BEAT2 else "pillar_dance_disco", te)
			_jface(Vector3(0.5, TOP_Y + 3.4, 13.0), 1.0, true)
			var ua := u / 0.36
			_set_cam(Vector3(0.6 * sin(te * 0.6), TOP_Y + 3.35 + 0.2 * ua, 13.4 - 1.0 * ua), Vector3(0, TOP_Y + 3.35, 0), 56.0)
		elif u < 0.70:
			# close-up: he points down at you (tight on his face/hat; aimed below the raised sign so the sign is out of frame)
			_jdance("pillar_point", te, 0.25)
			_jface(Vector3(1.0, TOP_Y + 2.7, 5.0), 1.0, true)
			var ub := (u - 0.36) / 0.34
			_set_cam(Vector3(1.1 - 0.35 * ub, TOP_Y + 3.30 - 0.04 * ub, 3.7 - 0.25 * ub), Vector3(0, TOP_Y + 2.72, 0), 36.0)
		else:
			# low angle from the lip: beckoning "come up here, little suit"
			_jdance("pillar_beckon" if te < 28.0 * BEAT2 else "pillar_dance_vogue", te, 0.25)
			_jface(Vector3(1.4, TOP_Y + 2.4, 11.0), 1.0, true)
			var uc := (u - 0.70) / 0.30
			_set_cam(Vector3(1.4 - 0.4 * uc, TOP_Y + 1.0 + 0.3 * uc, 11.2 - 0.8 * uc), Vector3(0, TOP_Y + 3.5, 0), 54.0)
		_aim_stage_spot(Vector3(0, 0, 1))
	elif tm < mk_s3:
		# ===== S2 (36.29-50.57) RESTAGE v2: bare Jeff sings line 1, then on-beat cuts (beats 4 / 8 / 12 / 16 / 24):
		#  shot 1 (beat 4): starts BARE; arms (grp 2) fly in from off-screen and are seen landing (~0.45 s)
		#  shot 2 (beat 8): chest lands — torso core/bust (grp 0), jacket/heart (grp 1), belt/shorts/legs (grp 3) fly in
		#  shot 3 (beat 12): crown/helmet (grp 4) flies in and lands; face centred in frame
		#  shot 4 (beat 16): floor-level low-angle push-in with foreground dancers for scale; he grows from
		#          JSCALE_SMALL (dancer-size on screen) to JSCALE over beats 16-24 = 3.57 s until he towers over the frame
		#  shot 5 (beat 24 = 47.0 s): on-beat cut to a hero close-up while he sings "I'm ten feet tall" (sign out of frame)
		_void(false)
		if suit: suit.visible = false
		_park_seat()
		if jeff: jeff.rotation = Vector3.ZERO
		var t2: float = tm - mk_s2
		var bt2: float = t2 / BEAT2
		var shot: int = 0 if bt2 < 4.0 else (1 if bt2 < 8.0 else (2 if bt2 < 12.0 else (3 if bt2 < 16.0 else (4 if bt2 < 24.0 else 5))))
		var s_t: float = t2 - (0.0 if shot == 0 else (4.0 if shot == 1 else (8.0 if shot == 2 else (12.0 if shot == 3 else (16.0 if shot == 4 else 24.0))))) * BEAT2
		var s2_new: bool = false
		if shot != _last_step - 200:
			_last_step = 200 + shot
			s2_new = true
			if shot > 0: _flash_v = maxf(_flash_v, 0.2)
		var g_b: float = clampf((bt2 - 16.0) / 8.0, 0.0, 1.0)
		var g8: float = g_b * g_b * (3.0 - 2.0 * g_b)
		var jsc2: float = lerpf(JSCALE_SMALL, JSCALE, g8)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0)
		if shot == 0:
			_set_jscale(JSCALE_SMALL); _armor_set_vis(0)
			_jdance("pillar_dance_groove", t2 + 32.0 * BEAT2)
			_jface(Vector3(0.6, TOP_Y + 3.0, 12.0), 1.0, true)
			_set_cam(Vector3(0.9 + 0.25 * sin(tm * 0.9), TOP_Y + 3.15, 12.2), Vector3(0.0, TOP_Y + 3.05, 0.0), 56.0)
		elif shot == 1:
			# CUT 1 (beat 4, 38.07 s): starts bare; pauldrons + arms (grp 2) fly in from off-screen and land at ~0.45 s
			_set_jscale(JSCALE_SMALL); _armor_set_vis(1 << 2)
			_armor_fly(2, s_t)
			_jdance("pillar_dance_disco", t2 + 32.0 * BEAT2, 0.15)
			_jface(Vector3(-1.3, TOP_Y + 2.45, 4.6), 1.0, true)
			if _s2_fx_step != 1 and s_t >= 0.46:
				_s2_fx_step = 1
				_s2_clank(tm, Vector3(-0.85, TOP_Y + 2.5, 0.3), C_PINK)
			_set_cam(Vector3(-1.35 + 0.2 * s_t, TOP_Y + 2.55, 4.7 - 0.15 * s_t), Vector3(0.0, TOP_Y + 2.32, 0.0), 40.0)
		elif shot == 2:
			# CUT 2 (beat 8, 39.86 s): chest lands — torso core/bust (grp 0), jacket/heart (grp 1), belt/shorts (grp 3)
			_set_jscale(JSCALE_SMALL); _armor_set_vis((1 << 0) | (1 << 1) | (1 << 2) | (1 << 3))
			_armor_fly(0, s_t + 0.06)
			_armor_fly(1, s_t - 0.10)
			_armor_fly(3, s_t - 0.22)
			_jdance("pillar_dance_vogue", t2 + 32.0 * BEAT2, 0.15)
			_jface(Vector3(0.55, TOP_Y + 2.3, 3.35), 1.0, true)
			if _s2_fx_step != 2 and s_t >= 0.56:
				_s2_fx_step = 2
				_s2_clank(tm, Vector3(0.0, TOP_Y + 2.0, 0.45), C_YEL)
			_set_cam(Vector3(0.55 + 0.12 * sin(tm * 2.0), TOP_Y + 2.3, 3.35), Vector3(0.0, TOP_Y + 2.15, 0.28), 42.0)
		elif shot == 3:
			# CUT 3 (beat 12, 41.64 s): crown / helmet (grp 4) flies in and lands; face centred in frame
			_set_jscale(JSCALE_SMALL); _armor_set_vis(31)
			_armor_fly(4, s_t)
			_jdance("pillar_dance_groove", t2 + 32.0 * BEAT2, 0.15)
			var hy3: float = 1.74 * JSCALE_SMALL + 0.08
			_jface(Vector3(0.2, TOP_Y + hy3, 4.0), 1.0, true)
			if _s2_fx_step != 3 and s_t >= 0.46:
				_s2_fx_step = 3
				_s2_clank(tm, Vector3(0.0, TOP_Y + 1.95 * JSCALE_SMALL - 0.15, 0.35), C_ORG)
			_set_cam(Vector3(0.32 * sin(tm * 1.4), TOP_Y + hy3 + 0.05, 4.0), Vector3(0.0, TOP_Y + hy3, 0.0), 44.0)
		elif shot == 4:
			# CUT 4 (beat 16, 43.43 s): floor-level low-angle push-in; foreground dancers for scale; he grows from
			# JSCALE_SMALL to JSCALE over beats 16-24 (3.57 s) until he towers over the frame; sign readable above
			_set_jscale(jsc2); _armor_set_vis(31)
			_jdance("pillar_dance_hype", t2 + 32.0 * BEAT2)
			_jface(Vector3(1.2, TOP_Y + 1.0, 6.5), 1.0, true)
			if _s2_fx_step != 20 and bt2 >= 20.0:
				_s2_fx_step = 20
				_jring(tm, 2.0, 7.2, 0.62, C_YEL)
				_spark_at(Vector3(randf_range(-2.2, 2.2), TOP_Y + 1.2, 2.4), C_YEL, 10)
				_flash_v = maxf(_flash_v, 0.24)
			var cam4 := Vector3(1.7 - 0.85 * g8 + 0.10 * sin(tm * 0.9), TOP_Y + 0.34, 7.8 - 2.9 * g8)
			var tgt4 := Vector3(0.0, TOP_Y + lerpf(2.1, 2.55, g8), 0.0)
			_set_cam(cam4, tgt4, 58.0, 0.008 * sin(tm * 1.3))
			# the raised sign behind Jeff would sit inside his silhouette from this low close angle: keep it off for this
			# shot only (fully out of view; restored in every other shot)
			if sign_grp: sign_grp.visible = false
			# two foreground dancers tracking beside the camera (scale reference: lower corners, clear of Jeff)
			if dancers.size() >= 5:
				var drl: Node3D = dancers[0]["root"]
				var drr: Node3D = dancers[5 if dancers.size() > 5 else 4]["root"]      # not the mama (slot 4): she stays behind Jeff
				var pl := Vector3(cam4.x - 2.6, TOP_Y, cam4.z - 4.0)
				var pr := Vector3(cam4.x + 2.6, TOP_Y, cam4.z - 4.0)
				drl.position = pl
				drl.rotation = Vector3(0.0, atan2(-pl.x, -pl.z) + 0.3, 0.0)
				drr.position = pr
				drr.rotation = Vector3(0.0, atan2(-pr.x, -pr.z) - 0.3, 0.0)
			_petal_v = 0.5
		else:
			# CUT 5 (beat 24 = 47.0 s): hero close-up as he sings "I'm ten feet tall"; sign above stays out of frame
			_set_jscale(JSCALE); _armor_set_vis(31)
			_jdance("pillar_clap_sing", t2 + 32.0 * BEAT2)
			_jface(Vector3(0.45, TOP_Y + 4.4, 5.5), 1.0, true)
			for bbi2 in [24, 28]:
				var bb: int = int(bbi2)
				if bt2 >= float(bb) and _s2_fx_step < bb:
					_s2_fx_step = bb
					var rcol2: Color = C_CYAN if bb == 24 else C_PINK
					_jring(tm, 2.0, 7.2 + 0.4 * float((bb - 24) / 4), 0.62, rcol2)
					_spark_at(Vector3(randf_range(-2.4, 2.4), TOP_Y + 1.4, 2.6), rcol2, 10)
			var s5u: float = clampf(s_t / (8.0 * BEAT2), 0.0, 1.0)
			_set_cam(Vector3(0.6 - 0.35 * s5u, TOP_Y + 4.2, 5.5), Vector3(0.0, TOP_Y + 4.38, 0.0), 37.0, 0.012 * sin(tm * 1.8))
			_petal_v = 0.5
		_aim_stage_spot(Vector3(sin(tm * 0.8) * 0.35, 0, 1).normalized())
	elif tm < mk_s4:
		# ===== S3 (50.57-64.86): GIANT ROBOT JEFF taunts the hero from the top of the tower (4 crude taunt cards, 4 set-ups).
		_void(false)
		if suit: suit.visible = false
		_park_seat()
		_set_jscale(JSCALE); _armor_stage(4)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0)
		var t3 := tm - mk_s3
		var sec3 := mk_s4 - mk_s3
		var u3 := clampf(t3 / sec3, 0.0, 1.0)
		var sub := mini(3, int(u3 * 4.0))
		var s3 := clampf(u3 * 4.0 - float(sub), 0.0, 1.0)
		_flash_v = maxf(_flash_v, 0.18 if _beat_hit(mk_s3, tm, BEAT2 * 2.0) else 0.0)
		_petal_v = 0.3 if sub != 2 else 0.0
		_aim_stage_spot(Vector3(sin(t3 * 0.5), 0, 1).normalized())
		match sub:
			0:
				# low-angle tower shot: Jeff casts / flexes against the sunset
				_jdance("pillar_dance_vogue", t3 + 64.0 * BEAT2)
				_jface(Vector3(2.0, TOP_Y + 2.0, 12.0), 1.0, true)
				_set_cam(Vector3(2.2 + 1.0 * s3, TOP_Y + 0.8, 12.8 - 1.0 * s3), Vector3(0, TOP_Y + 3.5, 0), 56.0)
			1:
				# close arc around the heart core and the giant fists
				_jdance("pillar_dance_groove", t3 + 64.0 * BEAT2)
				_jface(Vector3(0.5, TOP_Y + 3.0, 9.0), 1.0, true)
				var a3 := -0.5 + 0.28 * s3
				_set_cam(Vector3(sin(a3) * 8.8, TOP_Y + 2.3, cos(a3) * 8.8), Vector3(0, TOP_Y + 3.1, 0), 58.0)
			2:
				# wide beside the 238 m tower: the hall roof + shaft far below, Jeff high on the stage pointing down
				_jdance("pillar_dance_disco", t3 + 64.0 * BEAT2)
				_jface(Vector3(0.0, TOP_Y + 3.0, 26.0), 1.0, true)
				_speed_v = 0.35
				_set_cam(Vector3(14.0 - 1.6 * s3, 78.0 + 2.0 * s3, 44.0 - 3.0 * s3), Vector3(0, lerpf(TOP_Y - 55.0, TOP_Y + 2.5, smoothstep(0.0, 0.9, s3)), 0), 58.0)
			_:
				# dramatic three-quarter low angle, cast into a wide stance
				_jdance("pillar_dance_hype" if s3 < 0.5 else "pillar_dance_spin", t3 + 64.0 * BEAT2)
				_jface(Vector3(1.0, TOP_Y + 3.0, 11.0), 1.0, true)
				var a4 := 0.55 - 0.3 * s3
				_set_cam(Vector3(sin(a4) * 11.2, TOP_Y + 1.2 + 0.3 * s3, cos(a4) * 11.2), Vector3(0, TOP_Y + 3.2, 0), 55.0)
	elif tm < mk_s5:
		# ===== S4 (64.86-79.14): HERO TRANSFORMATION BEGINS (big emphasis).
		#   a) 0-3.5 s: the seat pod at the arena base hums and glows before the hero launches his transformation
		#   b) 3.5-8.4 s: black void + green fog: the STEEL SUIT face rises out of the fog and ignites
		#   c) 8.4-14.29 s: the suit DIVES through neon energy rings down onto the arena (the pit & floor read clearly below)
		_void(false)
		if suit: suit.visible = false
		_park_seat()
		_set_jscale(JSCALE_SMALL); _robot_set(false)
		if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
		var t4 := tm - mk_s4
		var sec4 := mk_s5 - mk_s4
		var a_end := sec4 * 0.245          # 3.5 s
		var b_end := sec4 * 0.59           # 8.43 s
		if t4 < a_end:
			# a) the seat pod wakes up
			var ua := clampf(t4 / a_end, 0.0, 1.0)
			_flash_v = maxf(_flash_v, 0.2 if _beat_hit(mk_s4 + 0.3, tm, BEAT2 * 2.0) else 0.0)
			if seat_hero: seat_hero.visible = true
			if seat_lift:
				seat_lift.position = Vector3(0.0, 0.0 + 0.06 * absf(sin(tm * 14.0)) * ua, 13.0)
			_set_cam(Vector3(2.4 * sin(tm * 0.6), 1.5 + 0.25 * ua, 8.4 - 0.8 * ua), Vector3(0.0, 1.25, 13.0), 42.0)
			_aim_stage_spot(Vector3(0, 0, 1))
		elif t4 >= 16.0 * BEAT2 and t4 < b_end and _mama_ready():
			# third GO! card (72.0 s, 2.9 beats): Jeff is the subject (centred, whole, never covered); the mama yells GO! GO! GO!
			# as a background dancer BEHIND him, never in front (user: "Background dancer. Not infront of him"). Small punch-in on each GO
			var tg := t4 - 16.0 * BEAT2
			var mdd: Dictionary = dancers[TRASHY_IDX]
			var mr3: Node3D = mdd["root"]
			mr3.position = Vector3(-2.35, TOP_Y, -1.5)
			mr3.rotation = Vector3(0.0, 0.25, 0.0)
			var pin := 0.0
			for gt in [0.06, 0.31, 0.58]: pin += smoothstep(float(gt), float(gt) + 0.07, tg)
			_flash_v = maxf(_flash_v, 0.4 * (1.0 - clampf(tg / 0.12, 0.0, 1.0)))
			var jh4: float = 1.74 * JSCALE_SMALL
			_set_cam(Vector3(-0.35, TOP_Y + jh4 * 0.62, 6.3 - 0.22 * pin), Vector3(-0.35, TOP_Y + jh4 * 0.58, 0.0), 41.0, 0.015 * (pin - 1.5))
			MamaScript._eyes(mdd, (tm - mk_drop) / BEAT2)
			_aim_stage_spot(Vector3(0, 0, 1))
			if sign_grp: sign_grp.visible = false
			_petal_v = 0.5
		elif t4 < b_end:
			# b) green fog energy core (void): NO suit mesh here — only a pulsing visor-slit + heart ember of light burning in
			# the fog (the Steel Suit is not shown until its parts fly together in the S5 assembly)
			_void(true)
			if suit: suit.visible = false
			if seat_lift: seat_lift.visible = false
			_glow_set(true, 0.5 + 0.15 * exp(-fposmod(tm, BEAT2 * 2.0) * 5.0))
			var ub := clampf((t4 - a_end) / (b_end - a_end), 0.0, 1.0)
			_fog_v = 1.0 - 0.68 * smoothstep(0.22, 0.95, ub)
			_core_v = smoothstep(0.06, 0.3, ub) * (1.0 - 0.3 * smoothstep(0.82, 1.0, ub))
			_core_s = 0.7 + 0.46 * smoothstep(0.0, 0.84, ub) + 0.06 * exp(-fposmod(tm - mk_s4 - a_end, BEAT2 * 2.0) * 7.0)
			_flash_v = maxf(_flash_v, 0.38 if ub < 0.06 else (0.22 if _beat_hit(mk_s4 + a_end, tm, BEAT2 * 2.0) else 0.0))
			var csh := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.06 * exp(-ub * 5.0)
			_core_v = clampf(_core_v + 0.12 * exp(-ub * 7.0) + 0.10 * exp(-fposmod(tm - mk_s4 - a_end, BEAT2 * 2.0) * 9.0), 0.0, 1.0)
			_set_cam(Vector3(0.28 * sin(ub * 5.0), 2.32 + 0.05 * ub, 4.6 - 2.0 * ub) + csh, Vector3(0.0, 2.05 + 0.22 * ub, 0.0), lerpf(48.0, 38.0, smoothstep(0.0, 0.92, ub)), 0.02 * sin(ub * 28.0) * exp(-ub * 4.0))
			if _last_step != 5 and ub > 0.3:
				_last_step = 5; _sfx("power", 0.7); _sfx("charge", 0.6)
		else:
			# c) dive: a blazing REDLINE energy comet plunges down the outside of the pillar toward the arena floor (warm head
			# glow + dive streaks trailing from the comet's projected position; arena, pit and pillar read clearly below; no suit mesh yet)
			var uc2 := clampf((t4 - b_end) / (sec4 - b_end), 0.0, 1.0)
			_void(false)
			_park_seat()
			if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
			_set_jscale(JSCALE_SMALL); _robot_set(false)
			if suit: suit.visible = false
			_comet_v = 1.0
			_flash_v = maxf(_flash_v, 0.55 if uc2 < 0.07 else (0.18 if _beat_hit(mk_s4 + b_end, tm, BEAT2 * 2.0) else 0.0))
			var ad := -0.75 + 0.62 * uc2
			var rad := Vector3(sin(ad), 0.0, cos(ad))
			var tang := Vector3(cos(ad), 0.0, -sin(ad))
			var fw := (tang * 0.72 - rad * 0.58).normalized()
			var sp := Vector3(sin(ad) * ORBIT_R, lerpf(120.0, 3.4, pow(uc2, 1.25)), cos(ad) * ORBIT_R)
			# true velocity = derivative of sp along the shot (camera still uses fw above); comet +Z and streaks follow it:
			# head leads down toward the arena floor, tail streams back up along the pillar
			var ucn := minf(uc2 + 0.01, 1.0)
			var adn := -0.75 + 0.62 * ucn
			var vf := Vector3(sin(adn) * ORBIT_R, lerpf(120.0, 3.4, pow(ucn, 1.25)), cos(adn) * ORBIT_R) - sp
			if vf.length_squared() < 0.0001:
				var ucp := maxf(uc2 - 0.01, 0.0)
				var adp := -0.75 + 0.62 * ucp
				vf = sp - Vector3(sin(adp) * ORBIT_R, lerpf(120.0, 3.4, pow(ucp, 1.25)), cos(adp) * ORBIT_R)
			if vf.length_squared() < 0.0001: vf = Vector3.DOWN
			vf = vf.normalized()
			_comet_p = sp
			_comet_fw = vf
			if _comet:
				_comet.visible = true
				_comet.position = sp
				_comet.scale = Vector3(1.0 + 0.06 * sin(tm * 29.0), 1.0 - 0.05 * sin(tm * 29.0), 1.0 + 0.05 * sin(tm * 21.0))
				var vup := Vector3.UP if absf(vf.dot(Vector3.UP)) < 0.92 else Vector3(0.0, 0.0, 1.0)
				_comet.look_at(sp - vf, vup)
				_comet.rotate_object_local(Vector3(0, 1, 0), 0.09 * sin(tm * 17.0))
			var cam_p := sp - fw * 4.8 - rad * 0.3 + Vector3(0.0, 3.2, 0.0)
			var cam_t := sp + fw * 6.0 + rad * (-1.5) + Vector3(0.0, -4.2, 0.0)
			_set_cam(cam_p, cam_t, 68.0)
	elif tm < mk_s6:
		# ===== S5 (79.14-93.43): black-spotlight assembly — the Steel Suit does not exist until its parts rocket in from
		# off-screen, spin, overshoot and slam onto the body one stage at a time (0 torso, 1 core/beads, 2 pack/thrusters,
		# 3 head/visor/crest, 4 arms), each with a clank, sparks, ring, flash, shake and its own camera push/swoop.
		_void(true)
		_glow_set(true, 0.42)
		suit.visible = true; suit.scale = Vector3.ONE
		var beat5: float = clampf((tm - mk_s5) / BEAT2, 0.0, 31.999)
		var st: int = 0
		for i5 in S5_STAGE_BEATS.size():
			if beat5 >= float(S5_STAGE_BEATS[i5]): st = i5
		var st_beat0: float = float(S5_STAGE_BEATS[st])
		var st_beat1: float = 32.0 if st == 4 else float(S5_STAGE_BEATS[st + 1])
		var stage_d: float = maxf(0.01, (st_beat1 - st_beat0) * BEAT2)
		var age: float = clampf(tm - mk_s5 - st_beat0 * BEAT2, 0.0, stage_d)
		var sa := clampf(age / stage_d, 0.0, 1.0)
		var kick := exp(-age * 9.5)
		if st != _s5_stage_seen:
			_s5_stage_seen = st
		# CLANK! text, spark ring, flash and clank sound fire when the stage's parts have actually landed (not while flying in)
		if _s5_fx_step != st and age >= _suit_land_age(st):
			_s5_fx_step = st
			_last_step = st
			_sfx("clank", 0.95)
			if m.get("shake") != null: m.shake = maxf(m.shake, 0.24)
			_spark_at(Vector3(0.0, 1.2 + 0.35 * float(st), 0.3), [C_CYAN, C_YEL, C_PINK, C_CYAN, C_ORG][st], 16)
			_popup(Vector3(0.9 * (1.0 if st % 2 == 0 else -1.0), 2.35, 0.6), "CLANK!", C_YEL)
			_suit_ring(tm, [C_CYAN, C_YEL, C_PINK, C_CYAN, C_ORG][st])
		_suit_assembly(st)
		var prev_age: float = 99.0
		if st > 0:
			prev_age = age + (st_beat0 - float(S5_STAGE_BEATS[st - 1])) * BEAT2
		_asm_st = st; _asm_age = age; _asm_prev_st = st - 1; _asm_prev_age = prev_age
		_suit_pose({"shoulder_L": Vector3(0, 0, 22), "shoulder_R": Vector3(0, 0, -22), "head": Vector3(0, 18 * sin(tm * 1.1), 0)})
		suit.position = Vector3(0, 0.22 + 0.04 * sin(tm * 1.7), 0)
		suit.rotation = Vector3(0, PI + deg_to_rad(0.4 + (tm - mk_s5) * 0.42), 0)
		spot.visible = true
		spot.light_energy = 8.0
		_spot_v = 1.0
		var csh := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.2 * kick
		var croll := 0.028 * sin(age * 46.0) * kick
		var cfov := 6.5 * kick
		match st:
			0:
				spot.position = Vector3(2.4, 5.4, 4.6); spot.look_at(Vector3(0, 1.5, 0), Vector3.UP)
				_set_cam(Vector3(0.35 * sin(tm * 1.2), 1.62 - 0.08 * sa, 4.6 - 0.85 * sa) + csh, Vector3(0, 1.5, 0) + csh * 0.5, 46.0 + cfov, croll)
			1:
				spot.position = Vector3(1.4, 4.2, 4.8); spot.look_at(Vector3(0, 1.95, 0), Vector3.UP)
				_set_cam(Vector3(0.3 * sin(tm * 1.5), 2.02 + 0.05 * sa, 2.95 - 0.35 * sa) + csh * 0.5, Vector3(0.02, 1.92, 0.2), 40.0 + cfov, croll)
			2:
				var oa2 := lerpf(PI - 0.62, PI + 0.12, sa)
				spot.position = Vector3(1.6, 5.2, -4.6); spot.look_at(Vector3(0, 1.85, 0), Vector3.UP)
				_set_cam(Vector3(sin(oa2) * 4.0, 2.05 + 0.12 * sa, cos(oa2) * 4.0) + csh, Vector3(0, 1.85, 0), 44.0 + cfov, croll)
			3:
				spot.position = Vector3(2.0, 4.8, 4.6); spot.look_at(Vector3(0, 2.5, 0), Vector3.UP)
				_set_cam(Vector3(0.45 - 0.55 * sa, 2.72, 2.75 - 0.3 * sa) + csh * 0.5, Vector3(0, 2.58, 0.02), 40.0 + cfov, croll)
			_:
				var oa4 := lerpf(0.55, -0.35, sa)
				spot.position = Vector3(2.4, 5.4, 4.6); spot.look_at(Vector3(0, 1.7, 0), Vector3.UP)
				_set_cam(Vector3(sin(oa4) * 4.9, 1.95 + 0.15 * sa, cos(oa4) * 4.9) + csh, Vector3(0, 1.76, 0), 46.0 + cfov, croll)
		_flash_v = maxf(_flash_v, 0.32 * exp(-age * 8.0))
		if _beat_hit(mk_s5, tm, BEAT2 * 2.0): _flash_v = maxf(_flash_v, 0.2)
	elif tm < mk_s7:
		# ===== S6 (93.43-107.71): "Suit up, suit up, here I come!" — fists + boots slam on, the suit SPINS -> sunburst reveal.
		_void(true)
		_glow_set(true, 0.42)
		suit.visible = true; suit.scale = Vector3.ONE
		var tf := tm - mk_s6
		var fist_t: float = BEAT2 * S6_FIST_BEATS
		var spin_t: float = BEAT2 * S6_SPIN_START_BEATS
		var spin_len: float = BEAT2 * S6_SPIN_BEATS
		if tf < spin_t:
			# final assembly steps 5 (fists) and 6 (legs/boots) with the same fly-in slam, sparks, ring and camera kick
			var st2: int = 5 if tf < fist_t else 6
			var step_d2: float = fist_t
			var age2: float = tf if st2 == 5 else tf - fist_t
			var sa2: float = clampf(age2 / maxf(0.01, step_d2 if st2 == 5 else spin_t - fist_t), 0.0, 1.0)
			var kick2 := exp(-age2 * 9.5)
			if st2 != _last_step:
				_last_step = st2
				_sfx("clank" if st2 < 6 else "suitup", 1.0)
				_flash_v = 0.55
				if m.get("shake") != null: m.shake = maxf(m.shake, 0.3)
				_spark_at(Vector3(0.2, 1.1 if st2 == 5 else 0.6, 0.3), C_YEL if st2 == 5 else C_ORG, 18)
				_popup(Vector3(0.8 if st2 == 5 else -0.9, 2.0 if st2 == 5 else 1.0, 0.6), "CLANK!" if st2 == 5 else "SUIT UP!", C_YEL if st2 == 5 else C_CYAN)
				_suit_ring(tm, C_PINK if st2 == 5 else C_CYAN)
			_suit_assembly(st2)
			_asm_st = st2; _asm_age = age2; _asm_prev_st = st2 - 1; _asm_prev_age = age2 + step_d2
			_suit_pose({"shoulder_L": Vector3(0, 0, 30), "shoulder_R": Vector3(0, 0, -30), "head": Vector3(0, 18 * sin(tm * 1.1), 0)})
			suit.position = Vector3(0, 0.22 + 0.04 * sin(tm * 1.7), 0)
			suit.rotation = Vector3(0, PI + deg_to_rad(0.4 + (tm - mk_s5) * 0.42), 0)
			spot.visible = true
			spot.light_energy = 8.0
			_spot_v = 1.0
			var csh2 := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.2 * kick2
			var croll2 := 0.028 * sin(age2 * 46.0) * kick2
			if st2 == 5:
				spot.position = Vector3(2.2, 4.8, 4.4); spot.look_at(Vector3(0, 1.2, 0), Vector3.UP)
				_set_cam(Vector3(0.45 * sin(tm * 1.6), 1.95 + 0.22 * sa2, 3.7 - 0.55 * sa2) + csh2, Vector3(0.06, 1.62, 0.12), 48.0 + 5.0 * kick2, croll2)
			else:
				spot.position = Vector3(1.9, 4.0, 5.0); spot.look_at(Vector3(0, 1.0, 0), Vector3.UP)
				_set_cam(Vector3(0.3 * sin(tm * 1.3), 0.95 + 0.95 * sa2, 4.9 - 0.55 * sa2) + csh2, Vector3(0, 1.08 + 0.55 * sa2, 0), 50.0 + 6.5 * kick2, croll2)
			_flash_v = maxf(_flash_v, 0.32 * kick2)
		elif tf < spin_t + spin_len:
			# spin like a top, thrusters blazing
			_s6_power_fired = false
			_suit_all()
			var u5: float = (tf - spin_t) / maxf(0.01, spin_len)
			_suit_pose({"shoulder_L": Vector3(0, 0, 34), "shoulder_R": Vector3(0, 0, -34), "head": Vector3(0, 0, 0)})
			suit.position = Vector3(0, 0.2 + 0.3 * u5, 0)
			suit.rotation = Vector3(0, PI + deg_to_rad((tf - spin_t) * 170.0), 0)
			spot.visible = true
			spot.position = Vector3(1.6, 5.2, 5.2); spot.look_at(Vector3(0, 1.4, 0), Vector3.UP)
			_spot_v = 1.0
			_flash_v = maxf(_flash_v, 0.25 if _beat_hit(mk_s6 + spin_t, tm, BEAT2 * 2.0) else 0.0)
			_set_cam(Vector3(sin(0.2) * 5.3, 1.55, cos(0.2) * 5.3), Vector3(0, 1.45, 0), 46.0)
		else:
			# SUNBURST REVEAL — chorus lines 3 & 4 ("Built like thunder..." / "Redline ready...") each get their own pose pair
			# (CHORUS_S6), camera arc + push-in, sunburst rotation surge and pop, all landing on the 8-beat caption times.
			_suit_all()
			suit.visible = true; suit.scale = Vector3.ONE
			var t_sb: float = tf - spin_t - spin_len
			var line_d := BEAT2 * 8.0
			var li6 := clampi(int((tm - mk_s6) / line_d), 0, 3)
			var la6 := tm - mk_s6 - float(li6) * line_d
			var ls6 := clampf(la6 / line_d, 0.0, 1.0)
			var pop6 := exp(-la6 * 3.6)
			_line_pop = pop6
			var beat6 := exp(-fposmod(tm, BEAT2 * 2.0) * 6.0)
			_glow_set(true, 1.0 + 0.28 * pop6 + 0.12 * beat6)
			var pair6: Array = CHORUS_S6[li6]
			var pump6 := int((tm - mk_s6) / (BEAT2 * 4.0)) % 2 == 1
			_suit_pose(pair6[1] if pump6 else pair6[0])
			suit.rotation = Vector3(0, PI + deg_to_rad(-16.0 + 10.0 * sin(t_sb * 0.5) + (12.0 * sin(ls6 * PI) if li6 >= 3 else -8.0 * sin(ls6 * PI))), 0)
			suit.position = Vector3(0, 0.10 + 0.05 * sin(tm * 5.0) + 0.06 * beat6 + 0.10 * pop6, 0)
			# front key light (same white key as the S5 assembly) so the red armour reads bright against the sunburst
			spot.visible = true
			spot.light_energy = 8.0
			spot.position = Vector3(2.4, 5.4, 4.8); spot.look_at(Vector3(0, 1.45, 0), Vector3.UP)
			fill.light_energy = 0.55
			_burst_v = 1.0
			_petal_v = 0.9 + 0.1 * pop6
			_flash_v = maxf(_flash_v, maxf(0.9 * clampf(1.0 - t_sb / 0.4, 0.0, 1.0), maxf(0.18 if _beat_hit(mk_s6 + spin_t + spin_len, tm, BEAT2 * 2.0) else 0.0, 0.30 * pop6)))
			var lc6 := Vector3.ZERO
			if li6 <= 2:
				lc6 = Vector3(sin((0.55 + ls6 * 0.5) * PI) * 1.35, 1.44 + 0.18 * ls6, 5.7 - 0.75 * ls6)
			else:
				lc6 = Vector3(sin((-0.55 - ls6 * 0.55) * PI) * 1.25, 1.36 - 0.10 * ls6, 5.45 - 0.8 * ls6)
			var lsh6 := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.12 * pop6
			_set_cam(lc6 + lsh6, Vector3(0, 1.55 + 0.05 * ls6, 0), lerpf(49.0, 45.0, ls6) + 4.5 * pop6 + 1.2 * beat6, 0.025 * sin(tm * 40.0) * pop6 + 0.012 * sin(tm * 2.1))
			if not _s6_power_fired and t_sb < 0.42:
				_s6_power_fired = true
				_sfx("power", 0.8)
			if t_sb > 0.9 and _last_step != 100 + li6:
				_last_step = 100 + li6
				_sfx("spark", 0.45)
	elif tm < mk_s8:
		# ===== S7 (107.71-122.0): whip-cut part study ("Hand on my dick, up the pillar!") -> THRUSTERS ON dash (red-hot streaks, banner, flash, shake)
		_void(true)
		_glow_set(true, 0.5)
		suit.visible = true; suit.scale = Vector3.ONE; _suit_all()
		var td := tm - mk_s7
		var cut := (mk_s8 - mk_s7) * 0.5
		if td < cut:
			_s7_wind_fired = false
			_s7_dash_fired = false
			_s7_punch_fired = false
			var cper := cut / 16.0
			var k := int(td / cper) % 6
			var pk := td - float(int(td / cper)) * cper
			if k != _last_step:
				_last_step = k
				_flash_v = 0.5
				_sfx("whoosh", 0.85)
			_bars_v = 1.0 if pk < 0.2 else 0.4
			spot.visible = true
			spot.position = Vector3(2.2, 4.6, 4.4); spot.look_at(Vector3(0, 1.4, 0), Vector3.UP)
			_spot_v = 0.7
			suit.rotation = Vector3(0, PI + deg_to_rad(20.0 * sin(tm * 1.6)), 0)
			suit.position = Vector3(0, 0, 0)
			_suit_pose({"head": Vector3(-4, 12 * sin(tm * 2.2), 0), "shoulder_L": Vector3(0, 0, 24), "shoulder_R": Vector3(0, 0, -24)})
			match k:
				0: _set_cam(Vector3(0.45 + 0.3 * sin(tm * 4), 2.2, 1.55), Vector3(0, 2.22, 0), 40.0)
				1: _set_cam(Vector3(0.35, 1.68, 1.35), Vector3(0, 1.66, 0.3), 40.0)
				2: _set_cam(Vector3(1.45, 1.05, 1.5 + 0.25 * sin(tm * 5)), Vector3(1.2, 0.98, 0), 42.0)
				3: _set_cam(Vector3(0.9, 0.55, 1.9), Vector3(0.2, 0.5, 0), 44.0)
				4: _set_cam(Vector3(-0.8, 1.9, -2.2), Vector3(0, 1.7, 0), 46.0)
				_: _set_cam(Vector3(1.6 * sin(tm * 2.0), 1.7, 4.2), Vector3(0, 1.5, 0), 46.0)
		else:
			# S7 RESTAGE v2 (115-122 s):
			#  beats 0-6 (114.86-117.54): FRONT 3/4 camera, crouch & charge — knees bend, body drops, arms pull back,
			#      3D thruster flames splay out past his sides (visible from the front)
			#  beat 6: ignition flash/ring; beat 7 (117.98): LAUNCH straight up; camera 1 tilts up after him
			#  beat 8 (118.43): CUT on the beat to camera 2 (low outside angle that climbs with him); he stays in frame
			#      with the 3D flame trail until the cut at 122.0; title appears at the cut, clear of his body
			var bd: float = (td - cut) / BEAT2              # beats into the dash (0..16)
			var tl: float = maxf(0.0, (bd - 7.0) * BEAT2)   # seconds since launch (beat 7 = 117.98 s)
			var pre: float = clampf(bd / 6.0, 0.0, 1.0)     # crouch charge 0..1 (beats 0-6)
			var deep: float = clampf((bd - 5.0) / 1.8, 0.0, 1.0)
			var launched: bool = bd >= 7.0
			_streak_v = 0.0
			_bars_v = 0.30 * clampf(1.0 - tl * 1.6, 0.0, 1.0) + (0.16 if not launched else 0.0)
			spot.visible = true
			spot.light_energy = 8.0
			_spot_v = 0.0
			var cfl: float = pre * (0.5 + 0.5 * deep)
			_glow_set(true, 0.6 + 0.5 * cfl + (0.45 * exp(-tl * 3.0) if launched else 0.0))
			if not launched:
				# FRONT 3/4 crouch + charge: body drops, knees bend, arms swept back; flames splay out past his sides
				var shake_c := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * (0.012 + 0.05 * deep)
				suit.rotation = Vector3(deg_to_rad(-2.0 * cfl), PI + deg_to_rad(3.5 * sin(tm * 6.0) * cfl), 0.0)
				suit.position = Vector3(0.0, -0.55 * cfl - 0.07 * deep * absf(sin(tm * 24.0)), 0.0)
				_suit_pose(POSE_CHARGE)
				var f_len: float = lerpf(0.45, 1.65, smoothstep(0.1, 0.95, clampf(bd / 6.0, 0.0, 1.0))) * (0.72 + 0.28 * deep)
				_flames_set(true, Vector3(0.05 * sin(tm * 5.0), -1.0, -0.15), f_len * 1.15, 1.3, 0.9)
				var cam_c := Vector3(0.55 + 0.12 * sin(tm * 1.1), 1.02 - 0.10 * pre, 4.35 - 0.3 * pre) + shake_c
				_set_cam(cam_c, Vector3(0.0, 1.0 - 0.24 * cfl, 0.0), 46.0 + 2.0 * cfl, 0.01 * sin(tm * 34.0) * deep)
				spot.position = Vector3(1.4, 3.6, 4.6); spot.look_at(Vector3(0.0, 1.0 - 0.2 * cfl, 0.0), Vector3.UP)
				if deep > 0.25 and int(tm * 22.0) % 4 == 0:
					_spark_at(Vector3(randf_range(-0.5, 0.5), 0.2, 0.3), C_ORG, 3)
				if bd > 1.2 and not _s7_wind_fired:
					_s7_wind_fired = true
					_sfx("charge", 0.9)
				if bd >= 6.0 and not _s7_dash_fired:
					_s7_dash_fired = true
					_flash_v = maxf(_flash_v, 0.42)
					_sfx("boost", 0.9); _sfx("whoosh", 0.7)
					_suit_ring(tm, C_ORG)
					_spark_at(Vector3(0.0, 0.2, 0.3), C_YEL, 22)
					if m.get("shake") != null: m.shake = maxf(m.shake, 0.35)
			else:
				# LAUNCH (beat 7) -> cut on beat 8 to camera 2, which climbs with him until 122.0
				if not _s7_punch_fired:
					_s7_punch_fired = true
					_s7_launch_t0 = tm
					_sfx("punchfire", 1.0)
					if m.get("shake") != null: m.shake = 0.6
					_suit_ring(tm, C_YEL)
					_spark_at(Vector3(0.0, 0.25, 0.3), C_ORG, 26)
				var sy: float = minf(6.0 * tl + 9.5 * tl * tl, 180.0)
				suit.position = Vector3(0.0, sy - 0.16, 0.0)
				suit.rotation = Vector3(deg_to_rad(-4.0 + 5.0 * sin(tl * 17.0)), PI, deg_to_rad(3.0 * sin(tl * 13.0)))
				_suit_pose(POSE_ROCKET)
				_flames_set(true, Vector3(0.0, -0.96, -0.22), 1.7 + 0.55 * clampf(tl * 1.5, 0.0, 1.0), 1.2, 0.16)
				if bd < 8.0:
					# CAMERA 1 (beat 7 to beat 8): low front 3/4, tilts up chasing him as he clears the top of frame
					var ty: float = minf(maxf(0.76, sy - 0.25 - 0.4 * tl), 12.0)
					var cy1: float = 0.92 + maxf(0.0, ty - 0.76) * 0.9
					var cz1: float = 4.05 - 0.30 * clampf(tl / 0.45, 0.0, 1.0)
					_set_cam(Vector3(0.55 - 0.15 * tl, cy1, cz1), Vector3(0.0, ty, 0.0), 48.0, 0.03 * sin(tl * 26.0) * exp(-tl * 2.0))
					spot.position = Vector3(1.4, sy + 3.4, 4.6); spot.look_at(Vector3(0.0, sy + 1.1, 0.0), Vector3.UP)
				else:
					# CAMERA 2 (beat 8 to 16 = 118.43-122.0): low outside angle climbing with him; he rockets up past the
					# camera and stays in frame with the 3D flame trail until the cut at 122.0
					if _last_step != 320:
						_last_step = 320
						_flash_v = maxf(_flash_v, 0.2)
					var c2y: float = maxf(1.45, sy - 3.1)
					_set_cam(Vector3(4.4, c2y + 0.12 * sin(tl * 3.1), 4.6), Vector3(0.0, sy + 0.55, 0.0), 58.0, 0.02 * sin(tl * 1.8))
					spot.position = Vector3(2.4, sy + 3.6, 4.4); spot.look_at(Vector3(0.0, sy + 1.1, 0.0), Vector3.UP)
					_speed_v = 0.42
				# banner fires on the beat-8 cut (camera 2 keeps his hat around frame y ~200, title sits at y 40-110)
				if bd >= 8.0 and not _s7_banner_fired:
					_s7_banner_fired = true
					_banner("THRUSTERS ON!", Color("ff6a1f"), 2.2)
		_burst_v = 0.0
	elif tm < mk_s9:
		# ===== S8 (122.0-136.29): "I'm the best — yes, I'm coming for Jeff!" — grand sunburst hero pose, arm pumps, petals,
		# the suit lifts off at the end.
		_void(true)
		suit.visible = true; suit.scale = Vector3.ONE; _suit_all()
		_burst_v = 1.0
		# front key light (same white key as S5) so the red armour reads bright against the sunburst
		spot.visible = true
		spot.light_energy = 8.0
		spot.position = Vector3(2.4, 5.4, 4.8); spot.look_at(Vector3(0, 1.45, 0), Vector3.UP)
		fill.light_energy = 0.55
		var te9 := tm - mk_s8
		var sec9 := mk_s9 - mk_s8
		var uf := clampf(te9 / sec9, 0.0, 1.0)
		# four chorus lines (8 beats = 3.571 s each): own pose pair (CHORUS_S8), camera arc/push, sunburst surge + pop
		var line_d9 := BEAT2 * 8.0
		var li8 := clampi(int(te9 / line_d9), 0, 3)
		var la8 := te9 - float(li8) * line_d9
		var ls8 := clampf(la8 / line_d9, 0.0, 1.0)
		var pop8 := exp(-la8 * 3.5)
		_line_pop = pop8
		var beat8 := exp(-fposmod(tm, BEAT2 * 2.0) * 5.5)
		_glow_set(true, 1.0 + 0.28 * pop8 + 0.1 * beat8)
		_petal_v = 1.0
		var pair8: Array = CHORUS_S8[li8]
		var pump8 := int(te9 / (BEAT2 * 4.0)) % 2 == 1
		_suit_pose(pair8[1] if pump8 else pair8[0])
		var lift := smoothstep(0.84, 1.0, uf)
		suit.rotation = Vector3(0, PI + deg_to_rad(-18.0 + 30.0 * uf + 6.0 * sin(ls8 * PI) * (1.0 if li8 % 2 == 0 else -1.0)), 0)
		suit.position = Vector3(0, 0.10 + 0.07 * absf(sin(te9 * PI / BEAT2)) + 0.07 * beat8 + 0.12 * pop8 + 3.2 * lift * lift, 0.0)
		_flash_v = maxf(0.24 if _beat_hit(mk_s8, tm, BEAT2 * 2.0) else 0.0, maxf(0.5 * smoothstep(0.9, 1.0, uf), 0.32 * pop8))
		var cam8 := Vector3.ZERO
		match li8:
			0:
				cam8 = Vector3(lerpf(-0.35, 0.45, ls8), 1.52 + 0.10 * ls8, 6.7 - 0.75 * ls8)
			1:
				cam8 = Vector3(lerpf(1.15, -0.45, ls8), 1.30 + 0.22 * ls8, 6.25 - 0.55 * ls8)
			2:
				cam8 = Vector3(lerpf(-0.95, 0.55, ls8), 1.42 + 0.10 * ls8, 5.85 - 0.65 * ls8)
			_:
				cam8 = Vector3(lerpf(0.85, -0.35, ls8), 1.48 - 0.05 * ls8, 6.3 - 0.85 * ls8)
		cam8.y += 1.45 * lift
		var tgt8 := Vector3(0, 1.58 + 0.06 * sin(ls8 * PI) + 2.2 * lift, 0)
		var sh8 := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.12 * pop8
		_set_cam(cam8 + sh8, tgt8, lerpf(48.0, 44.0, ls8) + 4.0 * pop8 + 1.2 * beat8, 0.022 * sin(tm * 38.0) * pop8 + 0.012 * sin(tm * 1.7 + float(li8)))
		if lift > 0.05:
			_speed_v = 0.7 * lift
			_burst_v = 1.0
	elif tm < mk_end:
		# ===== S9 (136.29-150.57): FINALE — "GO! GO! GO!" — the hero suit ROCKETS up around the pillar (a), then GIANT ROBOT
		# JEFF looms on the stage (b) -> white flash -> gameplay in the seat pod at the base.
		_void(false)
		var t9 := tm - mk_s9
		var sec10 := mk_end - mk_s9
		var half9 := sec10 * 0.5
		_park_seat()
		if t9 < half9:
			# a) S9a RESTAGE: filmed from OUTSIDE the pillar looking in — suit + pillar with its rings passing stay in
			# frame the whole time; 2 camera angles (cut on beat 8 = 139.86 s); changing poses (arm reach / leg kick /
			# barrel roll into the turn / look up); 3D thruster flames trail opposite to his travel; ends beside the
			# stage rim so the cut to Jeff on the stage makes sense.
			var ua := clampf(t9 / half9, 0.0, 1.0)
			var bt9: float = t9 / BEAT2                       # beats 0..16
			if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
			_set_jscale(JSCALE); _armor_stage(4)
			suit.visible = true; suit.scale = Vector3.ONE; _suit_all()
			_glow_set(true, 0.6)
			_petal_v = 0.35
			if bt9 >= 8.0 and bt9 < 8.6 and _last_step != 301:
				_last_step = 301
				_flash_v = maxf(_flash_v, 0.2)
			# spiral path: one full lap around the pillar; radius opens near the top so he clears the stage edge
			var a9: float = -0.4 + TAU * ua
			var r9: float = lerpf(8.4, 10.4, smoothstep(0.72, 1.0, ua))
			var y9: float = lerpf(48.0, TOP_Y - 1.6, pow(ua, 1.12))
			var sp := Vector3(sin(a9) * r9, y9, cos(a9) * r9)
			var ua2: float = minf(ua + 0.012, 1.0)
			var a9n: float = -0.4 + TAU * ua2
			var r9n: float = lerpf(8.4, 10.4, smoothstep(0.72, 1.0, ua2))
			var sp2 := Vector3(sin(a9n) * r9n, lerpf(48.0, TOP_Y - 1.6, pow(ua2, 1.12)), cos(a9n) * r9n)
			var tv: Vector3 = sp2 - sp
			if tv.length_squared() < 0.000001: tv = Vector3(cos(a9), 0.0, -sin(a9))
			var T: Vector3 = tv.normalized()
			suit.position = sp
			# pose cycle: 2 beats per pose, repeating (reach -> kick -> barrel roll into the turn -> look up)
			var seg: int = int(floor(bt9 / 2.0)) % 4
			var seg_u: float = clampf(bt9 / 2.0 - floor(bt9 / 2.0), 0.0, 1.0)
			var pitch_x: float = 10.0
			var roll_z: float = 0.0
			match seg:
				0:
					_suit_pose(POSE_REACH)
					pitch_x = 12.0
					roll_z = -0.34
				1:
					_suit_pose(POSE_KICK)
					pitch_x = 14.0
					roll_z = -0.40
				2:
					_suit_pose(POSE_ROLL)
					pitch_x = 20.0
					roll_z = -0.30 + TAU * smoothstep(0.0, 1.0, seg_u)
				_:
					_suit_pose(POSE_LOOK)
					pitch_x = -16.0
					roll_z = -0.22
			suit.rotation = Vector3(deg_to_rad(pitch_x), atan2(T.x, T.z) + PI, roll_z)
			# 3D thruster flames trail opposite to his travel, biased downward so they read from the side cameras too
			_flames_set(true, (-T * 0.55 + Vector3.DOWN * 0.8), 1.25, 1.1)
			_speed_v = 0.35
			_flash_v = maxf(_flash_v, 0.2 if _beat_hit(mk_s9, tm, BEAT2 * 2.0) else 0.0)
			if bt9 < 8.0:
				# CAMERA A (beats 0-8): side-on 3/4 from outside, slightly above; pillar on the right, suit on the left
				var ca: float = a9 + 0.68
				var cp := Vector3(sin(ca) * 14.8, y9 + 1.25, cos(ca) * 14.8)
				var ct := Vector3(sin(a9 + 0.22) * 2.6, y9 + 0.25, cos(a9 + 0.22) * 2.6)
				_set_cam(cp, ct, 54.0, 0.014 * sin(tm * 1.9))
			else:
				# CAMERA B (beats 8-16, 139.86-143.43 s): low outside angle looking UP along the shaft; suit stays fully
				# in frame, rings rush past, and the stage rim slides into frame as he nears it
				var cb: float = a9 + 0.42
				var cp2 := Vector3(sin(cb) * 15.5, y9 - 3.0, cos(cb) * 15.5)
				var ct2 := Vector3(sin(a9 + 0.12) * 2.0, lerpf(y9 + 0.35, TOP_Y + 0.6, smoothstep(0.82, 1.0, ua)), cos(a9 + 0.12) * 2.0)
				_set_cam(cp2, ct2, 58.0, -0.018 * sin(tm * 1.6))
			_burst_v = 0.0
		else:
			# b) GIANT ROBOT JEFF on the stage, roaring into the camera: low-angle push-in, sweeping stage beams, beat strobes
			if suit: suit.visible = false
			_set_jscale(JSCALE); _armor_stage(4)
			if jeff: jeff.position = Vector3(0, TOP_Y, 0); jeff.rotation = Vector3.ZERO
			var ub := clampf((t9 - half9) / (sec10 - half9), 0.0, 1.0)
			_s9b_v = ub
			_petal_v = 0.45
			var beat9b := exp(-fposmod(tm - mk_s9 - half9, BEAT2 * 2.0) * 5.5)
			_flash_v = maxf(0.2 if _beat_hit(mk_s9 + half9, tm, BEAT2 * 2.0) else 0.0, maxf(0.17 * beat9b, 0.12 * smoothstep(0.8, 1.0, ub)))
			var t9b: float = tm - mk_s1
			if ub < 0.4: _jdance("pillar_dance_hype", t9b)
			elif ub < 0.72: _jdance("pillar_point", t9b)
			else: _jdance("pillar_beckon", t9b)
			_jface(Vector3(2.0, TOP_Y + 2.4, 11.0), 1.0, true)
			var s9sh := Vector3(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0), 0.0) * 0.07 * beat9b
			_set_cam(Vector3(2.0 - 1.3 * ub, TOP_Y + 2.0 + 0.35 * ub, 14.2 - 1.3 * ub) + s9sh, Vector3(0, TOP_Y + 3.5 + 0.1 * ub, 0), 56.0 - 2.0 * ub + 2.2 * beat9b, 0.015 * sin(tm * 2.2))
			_aim_stage_spot(Vector3(0.7 * sin(tm * 1.3), 0, 1).normalized())
		_flash_v = maxf(_flash_v, clampf((tm - (mk_end - 0.45)) / 0.45, 0.0, 1.0))
	else:
		_void(false)
		if suit: suit.visible = false
		_flash_v = clampf((tm - (mk_end - 0.45)) / 0.45, 0.0, 1.0)
	if tm >= mk_end - 0.02:
		_void(false)
		_flash_v = 1.0
	if tm >= int_ilen:
		_flash_v = 1.0
	if world.visible:
		_aim_stage_spot(Vector3(0, 0, 1))
	_update_fx_rings(tm)
	if burst:
		burst.visible = _burst_v > 0.01
		if burst.visible:
			# chorus-line surge: every caption line start (8 beats) kicks the sunburst rotation forward and pops its rays
			var ang_x := 0.0
			var pop_b := 0.0
			var sec_a := 0.0
			var base_l := 0.0
			var is_s6 := tm >= mk_s6 and tm < mk_s7
			if is_s6:
				sec_a = mk_s6 + BEAT2 * (S6_SPIN_START_BEATS + S6_SPIN_BEATS)
				base_l = mk_s6
			elif tm >= mk_s8 and tm < mk_s9:
				sec_a = mk_s8
				base_l = mk_s8
			if sec_a > 0.0:
				var line_db := BEAT2 * 8.0
				for li in 4:
					var t_l := base_l + float(li) * line_db
					if t_l < sec_a - 0.05 or tm < t_l: continue
					var la_b := tm - t_l
					ang_x += 0.34 * (1.0 - exp(-la_b * 3.2))
					pop_b = maxf(pop_b, exp(-la_b * 3.4))
			var beat_b := exp(-fposmod(tm, BEAT2 * 2.0) * 5.5)
			if sun_parts.size() > 0:
				# the GLB root "Sunburst" already carries its own +1.45 m y offset: keep burst at 0 so the pedestal
				# (local y -1.70..-1.45) sits at y -0.25..0 under the suit's boots instead of cutting through his hips
				burst.position = Vector3(0.0, 0.0, -0.35)
				burst.rotation = Vector3.ZERO
				burst.scale = Vector3.ONE * (1.0 + 0.02 * sin(tm * 6.0) + 0.075 * pop_b + 0.02 * beat_b)
				for k in sun_parts:
					var nd: Node3D = sun_parts[k]
					if nd == null: continue
					var me: Dictionary = sun_meta.get(k, {})
					var spn := int(me.get("spin", 0))
					var rot0: Vector3 = sun_rot0.get(k, Vector3.ZERO)
					if spn != 0: nd.rotation = Vector3(rot0.x, rot0.y, rot0.z + float(spn) * (tm * 0.22 + ang_x * (1.0 + 0.35 * pop_b)))
					if int(me.get("pulse", 0)) != 0:
						nd.scale = Vector3.ONE * (1.0 + (0.045 + 0.035 * beat_b + 0.05 * pop_b) * sin(tm * 5.0 + float(k.length() % 7)))
			else:
				burst.position = Vector3(0, 1.5, -0.3)
				burst.rotation.z = tm * 0.18
				burst.scale = Vector3.ONE * (1.0 + 0.03 * sin(tm * 7.0))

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
	var down := kd or _bot_down
	var move := (1.0 if right else 0.0) - (1.0 if left else 0.0)
	# --- motion
	circle_vel = lerpf(circle_vel, move * CIRCLE_SPD, 1.0 - pow(0.02, dt))
	th = wrapf(th + circle_vel * dt, -PI, PI)
	j_az = lerp_angle(j_az, th, 1.0 - pow(0.0002, dt))
	if jeff: jeff.position = Vector3(sin(j_az) * JR, TOP_Y, cos(j_az) * JR)
	var cv := 0.0
	if up and not down: cv = CLIMB_SPD
	elif down: cv = -CLIMB_DN
	climb_vel = lerpf(climb_vel, cv, 1.0 - pow(0.0005, dt))
	climb_h = clampf(climb_h + climb_vel * dt, CLIMB_Y0, CLIMB_Y1)
	_climb_haze()
	_climb_fx_tick()
	if climb_h >= CLIMB_Y1 - 0.02:
		_enter_fight()
		return
	climb_stage = maxi(climb_stage, 0 if climb_h < float(CLIMB_STAGE_H[0]) else (1 if climb_h < float(CLIMB_STAGE_H[1]) else 2))
	if _climb_seq_stage != climb_stage and climb_atk == "":
		_climb_seq_stage = climb_stage
		climb_atk_i = 0
	# --- ascent feel: neon-band crossings (y = 6, 10, ..., 38), height milestones, opening dodge tell
	if climb_band_i < CLIMB_BANDS and climb_h >= CLIMB_BAND_Y + CLIMB_BAND_DY * float(climb_band_i):
		while climb_band_i < CLIMB_BANDS and climb_h >= CLIMB_BAND_Y + CLIMB_BAND_DY * float(climb_band_i):
			climb_band_i += 1
		climb_band_pulse = 1.0
		climb_band_n += 1
		climb_kick = maxf(climb_kick, 0.32)
		if climb_band_i % 2 == 0:
			_sfx("clank" if climb_band_i % 4 == 0 else "servo", 0.3)
	if _climb_tell_t > 0.0:
		_climb_tell_t -= dt
		if _climb_tell_t <= 0.0:
			_banner("DODGE!  DON'T GET HIT — REACH THE TOP!", C_YEL, 1.3)
	if climb_mile < CLIMB_MILESTONES.size() and climb_h >= float(CLIMB_MILESTONES[climb_mile][0]) and not duet_active and climb_atk == "":
		var mm: Array = CLIMB_MILESTONES[climb_mile]
		climb_mile += 1
		var mbon := int(mm[2])
		score += mbon
		_banner(str(mm[1]), C_CYAN if climb_mile < 3 else C_YEL, 1.5)
		_popup(_cpos + _cfw * 3.2 + Vector3(0, 0.9, 0), "+%d" % mbon, C_YEL)
		_sfx("power", 0.45)
		climb_kick = maxf(climb_kick, 0.5)
	# climb sfx
	if absf(cv) > 0.1:
		_climb_sfx_t -= dt
		if _climb_sfx_t <= 0.0:
			_climb_sfx_t = 1.25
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
	if volley_t > 0.0:
		volley_t -= dt
		if volley_t <= 0.0:
			volley_t = 0.0
			volley_armed = false
	climb_mercy = maxf(0.0, climb_mercy - dt)
	if _climb_clean_pending:
		_climb_clean_t -= dt
		if _climb_clean_t <= 0.0:
			_climb_clean_pending = false
			if not climb_atk_hit and not duet_active:
				score += 60
				climb_clean_n += 1
				_popup(_cpos + _cfw * 3.4 + Vector3(0, 0.5, 0), "NICE DODGE! +60", C_GRN)
	if qa_dbg:
		_dbg_t -= dt
		if _dbg_t <= 0.0:
			_dbg_t = 1.5
			print("pillar: climb t=%.2f h=%.1f st=%d duet_active=%s duet_i=%d jstag=%.2f beam=%s bdual=%s atk=%s cd=%.2f volley=%.2f clean=%d" % [t, climb_h, climb_stage, str(duet_active), duet_i, jstagger_t, str(beam_on), str(beam_dual), climb_atk, climb_atk_cd, volley_t, climb_clean_n])
	# duet triggers by height (never during a beam / note wall)
	if not duet_active and jstagger_t <= 0.0 and duet_i < 3 and climb_h >= float(duet_h[duet_i]) and not beam_on and volley_t <= 0.0 and not volley_armed:
		if qa_dbg: print("pillar: start duet i=%d at t=%.2f h=%.1f" % [duet_i, t, climb_h])
		_start_duet(duet_i)
	if not duet_active and jstagger_t <= 0.0 and not beam_on:
		if climb_atk == "":
			if volley_t <= 0.0:
				climb_atk_cd -= dt * CLIMB_PACE
			if climb_atk_cd <= 0.0 and volley_t <= 0.0:
				if _climb_seq_stage != climb_stage:
					_climb_seq_stage = climb_stage
					climb_atk_i = 0
				var seq: Array = CLIMB_SEQ[climb_stage]
				var kind: String = str(seq[climb_atk_i % seq.size()])
				climb_atk_i += 1
				climb_atk = kind
				climb_atk_hit = false
				_climb_clean_pending = false
				climb_wind = {"bolts": 0.72, "notes": 0.72, "shit": 0.56, "sweep": 0.6, "twin_sweep": 0.66, "volley": 0.86}.get(kind, 0.7) - 0.11 * float(climb_stage)
				if qa_dbg: print("pillar: CLIMB WINDUP %s stage=%d at t=%.2f h=%.1f wind=%.2f" % [kind, climb_stage, t, climb_h, climb_wind])
				_climb_windup(kind)
		else:
			climb_wind -= dt
			if climb_wind <= 0.0:
				if qa_dbg: print("pillar: CLIMB RELEASE %s stage=%d at t=%.2f h=%.1f" % [climb_atk, climb_stage, t, climb_h])
				_climb_release(climb_atk)
				climb_atk = ""
	if not duet_active and climb_atk == "" and not beam_on and jstagger_t <= 0.0:
		_idle_clock += dt
		_jdance(str(JDANCE_IDLE[int(_idle_clock / (8.0 * BEAT2)) % JDANCE_IDLE.size()]), _idle_clock, 0.3)
	# --- taunt chatter
	if taunt_cd <= 0.0 and not duet_active and climb_atk == "" and jstagger_t <= 0.0:
		taunt_cd = randf_range(10.0, 15.0)
		if jeff_ids.size() > 0 and randf() < 0.7:
			_say_jeff(str(jeff_ids[randi() % jeff_ids.size()]), randi())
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

# --- gameplay-only 3D decorations: built lazily once under `world` (freed with the world), shown per phase
func _ensure_climb_fx() -> void:
	if _climb_rings.size() > 0 and is_instance_valid(_climb_rings[0]): return
	_climb_rings.clear()
	if world == null: return
	var cols := [C_CYAN, C_YEL, C_PINK]
	for k in 9:
		var ring := _tor(world, 4.74, 4.88, Vector3(0, 8.0, 0), cols[k % 3], Vector3.ZERO, "neon", 30)
		ring.visible = false
		_climb_rings.append(ring)

func _climb_fx_show(on: bool) -> void:
	if on: _ensure_climb_fx()
	for r in _climb_rings:
		if is_instance_valid(r): (r as Node3D).visible = on

func _climb_fx_tick() -> void:
	if _climb_rings.is_empty(): return
	var span: float = maxf(60.0, CLIMB_Y1 - CLIMB_Y0)
	for k in _climb_rings.size():
		if not is_instance_valid(_climb_rings[k]): continue
		var n: Node3D = _climb_rings[k]
		var y := fposmod(float(k) * (span / float(_climb_rings.size())) + (climb_h - CLIMB_Y0) * 1.15 + t * (1.6 + 0.4 * float(k % 5)), span) + CLIMB_Y0 + 0.4
		n.position.y = y
		var s := 1.0 + 0.04 * sin(t * 5.0 + float(k) * 1.3)
		n.scale = Vector3(s, 1.0, s)

func _ensure_fight_fx() -> void:
	if _beat_rings.size() > 0 and is_instance_valid(_beat_rings[0]): return
	_beat_rings.clear()
	if world == null: return
	for k in 2:
		var ring := _tor(world, 9.18 + 0.26 * float(k), 9.30 + 0.26 * float(k), Vector3(0, TOP_Y + 0.07 + 0.02 * float(k), 0), C_PINK if k == 0 else C_CYAN, Vector3.ZERO, "neon", 48)
		ring.visible = false
		_beat_rings.append(ring)

func _fight_fx_show(on: bool) -> void:
	if on: _ensure_fight_fx()
	for r in _beat_rings:
		if is_instance_valid(r): (r as Node3D).visible = on

func _fight_fx_tick(dt: float) -> void:
	if _beat_rings.is_empty(): return
	var bt := fposmod(loop_t, BEAT2) / BEAT2
	var pulse := pow(1.0 - bt, 3.0)
	for k in _beat_rings.size():
		if not is_instance_valid(_beat_rings[k]): continue
		var n: Node3D = _beat_rings[k]
		var sc := 1.0 + (0.03 + 0.02 * float(k)) * pulse
		n.scale = Vector3(sc, 1.0, sc)

func _climb_haze() -> void:
	if env == null: return
	# full warm haze from the base up to CLIMB_CLEAR_Y - CLIMB_HAZE_HOLD, then smooth reveal; clear at CLIMB_CLEAR_Y
	var cl0 := maxf(CLIMB_Y0, CLIMB_CLEAR_Y - CLIMB_HAZE_HOLD)
	var rv := clampf((climb_h - cl0) / maxf(1.0, CLIMB_CLEAR_Y - cl0), 0.0, 1.0)
	rv = rv * rv * (3.0 - 2.0 * rv)
	var hz := 1.0 - rv
	env.fog_density = lerpf(CLIMB_FOG_BASE, CLIMB_FOG_TOP, hz)
	env.fog_sky_affect = CLIMB_FOG_SKY * hz
	env.fog_light_color = CLIMB_FOG_COL0.lerp(CLIMB_FOG_COL, hz)
	env.fog_light_energy = lerpf(CLIMB_FOG_EN0, CLIMB_FOG_EN, hz)

func _climb_cam(dt: float) -> void:
	var bob := sin(t * 8.5) * 0.045 * clampf(absf(climb_vel) / maxf(0.2, CLIMB_SPD), 0.0, 1.0)
	var pos := Vector3(sin(th) * ORBIT_R, climb_h + bob, cos(th) * ORBIT_R)
	# attack kick: small lateral shove + bob + roll + fov pop when an attack fires, a band passes or a hit lands
	if climb_kick > 0.004:
		var lat := Vector3(cos(th), 0.0, -sin(th))
		pos += lat * (sin(t * 29.0) * 0.16 * climb_kick)
		pos.y += sin(t * 23.0) * 0.05 * climb_kick
	var chest := Vector3(jeff.position.x, TOP_Y + _jchest(), jeff.position.z)
	# aim up the shaft toward Jeff's glow, but clamp the pitch: the stage is ~236 m up, so a raw look-at would point at the
	# zenith (look_at gimbal near world-up would spin the world as you circle); elevation eases off the clamp near the top
	var flat := Vector3(chest.x - pos.x, 0.0, chest.z - pos.z)
	var hd := maxf(0.5, flat.length())
	var el := clampf(atan2(chest.y - pos.y, hd), 0.15, 1.15)
	var up_t := (flat / hd) * cos(el) + Vector3.UP * sin(el)
	var dir := _aim_dir(pos, pos + up_t * 10.0)
	_set_cam(pos, pos + dir, FOV + 2.6 * climb_kick, sin(t * 27.0) * 0.022 * climb_kick)

func _climb_windup(kind: String) -> void:
	match kind:
		"bolts":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("charge", 0.9)
			climb_kick = maxf(climb_kick, 0.3)
		"notes":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("alarm", 0.7)
		"shit":
			_jplay("pillar_shit", 0.15, 0.85, true)
			_say_shit()
			_sfx("fart", 1.0)
			climb_flash = maxf(climb_flash, 0.85)
			climb_kick = maxf(climb_kick, 0.55)
			_banner("SHIT STORM!", C_BROWN.lightened(0.25), 1.7)
		"sweep":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("alarm", 0.9)
			_sweep_alt = -_sweep_alt
			beam_dir = _sweep_alt
			climb_kick = maxf(climb_kick, 0.35)
			_banner("SPOTLIGHT SWEEP!", C_PINK, 1.3)
		"twin_sweep":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("alarm", 0.9)
			_sweep_alt = -_sweep_alt
			beam_dir = _sweep_alt
			climb_kick = maxf(climb_kick, 0.4)
			_banner("TWIN SWEEP!", C_CYAN, 1.3)
		"volley":
			_jplay("pillar_cast", 0.12, 1.0, true)
			_sfx("charge", 0.85)
			climb_flash = maxf(climb_flash, 0.4)
			climb_kick = maxf(climb_kick, 0.4)
			volley_gap = wrapf(th + (-0.84 if circle_vel > 0.15 else 0.84), -PI, PI)
			volley_armed = true
			volley_t = 0.0
			_banner("NOTE WALL — FIND THE GAP!", C_YEL, 1.4)

func _climb_clean_after(secs: float) -> void:
	_climb_clean_t = secs
	_climb_clean_pending = true

func _ensure_beam2() -> void:
	if beam2_mesh != null or world == null: return
	beam2_mesh = _cyl(world, 0.62, 0.62, 11.0, Vector3.ZERO, C_CYAN, Vector3.ZERO, "neon", 12)
	beam2_mesh.visible = false

func _drop_aim_y(speed: float) -> float:
	# drop impact height half-follows the current vertical speed: a climbing player still gets hit in their lane (the level is
	# shifting ~4 m during the 1.1 s fall), while a fast S-drop (~8 m/s) gets out from under the marker/impact window
	return climb_h + climb_vel * (17.0 / maxf(6.0, speed)) * 0.6

func _climb_release(kind: String) -> void:
	var eye_y := climb_h
	climb_atk_counts[kind] = int(climb_atk_counts.get(kind, 0)) + 1
	match kind:
		"bolts":
			var n := 2 + climb_stage
			var lead_t := 0.42
			var lead := circle_vel * lead_t
			var fl_t: float = 1.2 - 0.1 * float(climb_stage)
			var ty: float = eye_y + climb_vel * fl_t * 0.5
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.9)
			for i in n:
				var ang := th + lead + (float(i) - float(n - 1) * 0.5) * 0.17
				var target := Vector3(sin(ang) * ORBIT_R, ty, cos(ang) * ORBIT_R)
				var jp0 := Vector3(jeff.position.x, TOP_Y, jeff.position.z)
				var origin := jp0 + Vector3(0, _jchest() + 0.6, 0) + Vector3(sin(ang), 0, cos(ang)) * 1.8
				# constant flight time (~1.0-1.2 s): the fan streaks down out of the haze from Jeff and lands on the predicted lane
				var bspd: float = clampf(origin.distance_to(target) / fl_t, 4.0, 260.0)
				_spawn_bolt("note", origin, target, bspd, 0.5, C_PINK if i % 2 == 0 else C_YEL)
			climb_atk_cd = 1.95 - 0.1 * float(climb_stage) + randf() * 0.2
			climb_kick = maxf(climb_kick, 0.55)
			_climb_clean_after(fl_t + 0.4)
		"notes":
			var base := th + circle_vel * 0.25
			var offs: Array = [-0.34, 0.02, 0.44] if climb_stage < 2 else [-0.4, -0.08, 0.24, 0.56]
			var nspd: float = 15.0 + float(climb_stage)
			var ny: float = _drop_aim_y(nspd)
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.8)
			for o in offs:
				_spawn_drop(wrapf(base + float(o), -PI, PI), ny, nspd, "note", 0.5, C_CYAN if randf() < 0.5 else C_YEL)
			climb_atk_cd = 1.9 - 0.08 * float(climb_stage) + randf() * 0.2
			climb_kick = maxf(climb_kick, 0.45)
			_climb_clean_after(1.4)
		"shit":
			var lead2 := circle_vel * 0.28
			var base2 := th + lead2
			var offs2: Array = [-0.45, -0.15, 0.15, 0.45]
			if climb_stage >= 2: offs2 = [-0.54, -0.27, 0.0, 0.27, 0.54]
			var sspd: float = 14.0 + float(climb_stage)
			var sy: float = _drop_aim_y(sspd)
			for o in offs2:
				_spawn_drop(wrapf(base2 + float(o), -PI, PI), sy, sspd, "turd", 0.68, C_BROWN)
			_sfx("plop", 0.9)
			climb_kick = maxf(climb_kick, 0.7)
			if climb_stage >= 1:
				var woffs: Array = [-0.28, 0.0, 0.28] if climb_stage == 1 else [-0.38, -0.13, 0.13, 0.38]
				var wt: float = 0.62 if climb_stage == 1 else 0.52
				var first_w := true
				for o in woffs:
					var we: Dictionary = {"tt": wt, "kind": "drop", "off": o, "lead": 0.22, "speed": 14.5 + float(climb_stage), "dk": "turd", "rad": 0.68, "col": C_BROWN}
					if first_w:
						we["sfx2"] = true
						first_w = false
					pending.append(we)
				_climb_clean_after(wt + 1.45)
			else:
				_climb_clean_after(1.4)
			climb_atk_cd = 2.15 + randf() * 0.15
		"sweep":
			beam_on = true
			beam_dual = false
			beam_y = eye_y
			beam_ang = wrapf(th - beam_dir * 1.35, -PI, PI)
			beam_t = 0.0
			beam_len = 4.0
			beam_hit_cd = 0.0
			climb_atk_cd = 0.55 + randf() * 0.2
			climb_kick = maxf(climb_kick, 0.4)
			_sfx("charge", 0.7)
			_climb_clean_after(beam_len + 0.15)
		"twin_sweep":
			_ensure_beam2()
			beam_on = true
			beam_dual = true
			beam_y = eye_y
			beam_ang = wrapf(th - beam_dir * 1.35, -PI, PI)
			beam_t = 0.0
			beam_len = 4.4
			beam_hit_cd = 0.0
			climb_atk_cd = 0.55 + randf() * 0.2
			climb_kick = maxf(climb_kick, 0.45)
			_sfx("charge", 0.75)
			_climb_clean_after(beam_len + 0.15)
		"volley":
			var gap := volley_gap
			var nslots := 15
			var vspd: float = 10.8 + 0.8 * float(climb_stage)
			var v_tf: float = 13.6 / vspd
			var vy: float = eye_y + climb_vel * v_tf * 0.6
			_jplay("pillar_throw", 0.1, 1.0, true)
			_sfx("whoosh", 0.85)
			for k in nslots:
				if k == 0: continue
				var a := wrapf(gap + float(k) * TAU / float(nslots), -PI, PI)
				var o := Vector3(sin(a) * 6.0, eye_y + 3.0, cos(a) * 6.0)
				var tgt := Vector3(sin(a) * 19.5, vy, cos(a) * 19.5)
				_spawn_bolt("note", o, tgt, vspd, 0.42, C_PINK if k % 2 == 0 else C_YEL)
			volley_t = v_tf + 0.2
			climb_atk_cd = 1.55 + randf() * 0.2
			climb_kick = maxf(climb_kick, 0.65)
			_climb_clean_after(volley_t + 0.05)

func _update_beam(dt: float) -> void:
	beam_t += dt
	beam_y = climb_h          # beams track the player's height (out-climbing doesn't escape them): circle WITH them or be swept
	var spd: float = CLIMB_BEAM_SPD2 if beam_dual else CLIMB_BEAM_SPD
	beam_ang = wrapf(beam_ang + beam_dir * spd * dt, -PI, PI)
	beam_hit_cd = maxf(0.0, beam_hit_cd - dt)
	if climb_h > 0.0 and climb_h < CLIMB_Y1 - 0.05:
		var hit_a := absf(wrapf(beam_ang - th, -PI, PI)) < 0.105
		if beam_dual:
			hit_a = hit_a or absf(wrapf(beam_ang + PI - th, -PI, PI)) < 0.105
		if hit_a and beam_hit_cd <= 0.0:
			beam_hit_cd = 0.9
			_hurt(12.0, "SWEPT!")
	if beam_t >= beam_len:
		_beam_off()
	if beam_on:
		beam_mesh.visible = true
		beam_mesh.position = Vector3(sin(beam_ang) * ORBIT_R, beam_y + 3.7, cos(beam_ang) * ORBIT_R)
	if beam2_mesh:
		beam2_mesh.visible = beam_on and beam_dual
		if beam_on and beam_dual:
			beam2_mesh.position = Vector3(sin(beam_ang + PI) * ORBIT_R, beam_y + 3.7, cos(beam_ang + PI) * ORBIT_R)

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
				var got := false
				if state == "climb":
					# climb notes: horizontal radius + vertical window around the eye (so the fast descending fan registers at 60 fps
					# and a fast S-drop can slip below it)
					var bdx: float = float(b.pos.x) - _cpos.x
					var bdz: float = float(b.pos.z) - _cpos.z
					got = bdx * bdx + bdz * bdz < hit_r * hit_r and absf(float(b.pos.y) - _cpos.y) < 3.3
				else:
					got = b.pos.distance_to(_cpos) < hit_r
				if got:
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
		var b_rxz := Vector2(float(b.pos.x), float(b.pos.z)).length()
		if b.t > float(b.life) or b_rxz > 90.0 or float(b.pos.y) < -20.0 or float(b.pos.y) > TOP_Y + 80.0:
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
	if state == "climb" and da < (0.15 if b.kind != "turd" else 0.18) and dy < 3.4:
		if not _meta_god_ok():
			_hurt(11.0 if b.kind != "turd" else 12.0, "SPLAT!" if b.kind == "turd" else "HIT!")
		if b.kind == "turd": splat_t = 1.2
	else:
		_popup(Vector3(b.pos.x, float(b.y_imp) + 0.6, b.pos.z), "MISSED!", C_CYAN)
	_sfx("splat" if b.kind == "turd" else "thud", 0.8)
	_spark_at(Vector3(b.pos.x, float(b.y_imp), b.pos.z), C_BROWN.lightened(0.25) if b.kind == "turd" else C_CYAN, 8)

func _run_pending(p: Dictionary) -> void:
	var k: String = str(p.get("kind", ""))
	if k == "drop":
		var da := wrapf(th + circle_vel * float(p.get("lead", 0.22)) + float(p.get("off", 0.0)), -PI, PI)
		var dc: Color = p.get("col", C_BROWN)
		var pspd := float(p.get("speed", 14.0))
		_spawn_drop(da, _drop_aim_y(pspd), pspd, str(p.get("dk", "turd")), float(p.get("rad", 0.68)), dc)
		if p.get("sfx2", false):
			_sfx("fart", 0.5)
			_sfx("plop", 0.8)
			climb_flash = maxf(climb_flash, 0.4)
			_banner("SHIT STORM!  WAVE 2!", C_BROWN.lightened(0.3), 0.9)
		else:
			_sfx("plop", 0.6)
		return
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
	volley_t = 0.0; volley_armed = false; _climb_clean_pending = false
	laser_state = ""; bass_on = false; pending.clear()
	_jplay("pillar_clap_sing", 0.2, 1.0, true)
	_play_vox(str(duet_data.get("jeff_file", "")), {"dur": duet_call_dur}, vox_p)
	_sfx("alarm", 0.9)
	_banner("SING WITH JEFF!", C_YEL, 1.4)

func chest_or_self() -> Vector3:
	if state == "climb": return Vector3(jeff.position.x, TOP_Y + _jchest() + 0.8, jeff.position.z)
	return Vector3(jeff.position.x, TOP_Y + _jchest() + 0.6, jeff.position.z)

func _duet_hit() -> void:
	if not duet_active or duet_stage != "call": return
	duet_stage = "answer"
	duets_hit += 1
	if qa_dbg: print("pillar: DUET hit #%d i=%d at t=%.2f h=%.1f stage=%s" % [duets_hit, duet_i, t, climb_h, state])
	var on_beat := duet_t <= 0.55
	score += 350 + (200 if on_beat else 80)
	m.hp = minf(float(m.deck.st.max_hp), m.hp + 8.0)
	_play_vox(str(duet_data.get("suit_file", "")), {"dur": duet_ans_dur}, vox_p2)
	duet_t = 0.0
	_sfx("power", 0.8)
	_banner("PERFECT HARMONY!" if on_beat else "NICE HARMONY!", C_CYAN, 1.4)
	_popup(chest_or_self() + Vector3(0, 1.9, 0), "+%d" % (550 if on_beat else 430), C_YEL)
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
			duet_h[duet_i] = minf(float(duet_h[duet_i]) + maxf(4.0, 0.035 * (CLIMB_Y1 - CLIMB_Y0)), CLIMB_Y1 - 2.0)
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
				if climb_atk_cd > 0.9: climb_atk_cd = 0.9
			else:
				duet_i = 0
			if jstagger_t <= 0.0:
				_jplay("pillar_beckon", 0.25, 1.0, true)

# ---------------------------------------------------------------- combat shared
func _meta_god_ok() -> bool:
	return has_meta("god")

func _hurt(dmg: float, label := "") -> void:
	if finished: return
	if state == "climb" and climb_mercy > 0.0: return
	if invuln > 0.0:
		_popup(_cpos + _cfw * 2.2, "DODGED!", C_CYAN)
		return
	if guard_on:
		dmg *= 0.22
		_popup(_cpos + _cfw * 2.2, "BLOCKED!", C_CYAN)
		_sfx("block", 0.9)
	else:
		hits_taken += 1
		combo = 0
		_sfx("spark", 0.8)
	if has_meta("god"):
		m.hp = maxf(m.hp, 1.0)
		return
	if state == "climb":
		climb_atk_hit = true
		climb_mercy = 0.7
		climb_hit_pulse = 1.0
		climb_kick = maxf(climb_kick, 1.0)
		_climb_clean_pending = false
	m.hp = maxf(0.0, m.hp - dmg)
	if qa_dbg and state == "climb": print("pillar: HURT %.1f %s at t=%.2f h=%.1f hp=%.1f" % [dmg, label, t, climb_h, m.hp])
	hurt_flash = 1.0 if not guard_on else 0.5
	if m.get("shake") != null: m.shake = maxf(m.shake, 0.3 if not guard_on else 0.15)
	if label != "" and not guard_on:
		_popup(_cpos + _cfw * 2.5 + Vector3(0, 0.6, 0), label, Color("ff5a6a"))

func _try_fire(dt: float) -> void:
	if state != "fight": return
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
	if state != "fight": return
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
		_sfx("bonk", 0.32)
		combo += 1
		combo_t = 2.6
		if cage_on:
			_popup(chest + Vector3(0, 1.2, 0), "SOUND CAGE!", Color("ff8df0"))
			_sfx("block", 0.7)
			return
		var dmg := SHOT_DMG
		if jstagger_t > 0.0: dmg *= 1.5
		jeff_hp = maxf(0.0, jeff_hp - dmg)
		var b2 := 8 * mini(combo, 20)
		score += int(dmg) + b2
		_popup(chest + Vector3(randf_range(-1.0, 1.0), 1.2 + randf() * 0.6, 0), str(int(dmg)), C_YEL)
		if combo > 0 and combo % 5 == 0:
			_popup(chest + Vector3(0, 1.8, 0), "COMBO x%d!" % combo, C_CYAN)
			_sfx("power", 0.4)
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
	_sfx("bonk", 0.32)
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
	if env:
		env.fog_density = CLIMB_FOG_BASE
		env.fog_sky_affect = 0.0
		env.fog_light_color = CLIMB_FOG_COL0
		env.fog_light_energy = CLIMB_FOG_EN0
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
	_beam_off()
	volley_t = 0.0; volley_armed = false; _climb_clean_pending = false; _bot_down = false
	climb_flash = 0.0; climb_kick = 0.0; climb_hit_pulse = 0.0; climb_band_pulse = 0.0; _climb_tell_t = 0.0
	_climb_fx_show(false)
	_fight_fx_show(true)
	fight_atk = ""; fight_wind = 0.0; fight_atk_cd = 2.7; fight_atk_i = 0; fatk_gap = 0.0
	_jplay("pillar_beckon", 0.2, 1.0, true)
	_banner("CENTER STAGE!", C_PINK, 1.6)
	_sfx("alarm", 0.8)
	_clear_holds()
	hint_t = 8.0
	taunt_cd = 1.2

func _fight_tick(dt: float) -> void:
	fight_t += dt
	_fight_fx_tick(dt)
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
		taunt_cd = randf_range(5.0, 8.0)
		if jeff_ids.size() > 0:
			_say_jeff(str(jeff_ids[randi() % jeff_ids.size()]), randi())
	# --- phase checks
	if jeff_hp <= 0.0:
		_start_finish()
	elif fight_phase == "duel" and not cage_done and jeff_hp <= 1300.0 and not duet_active:
		_start_cage()
	elif not duet_active and fight_atk == "" and jstagger_t <= 0.0 and not bass_on and laser_state == "" and pending.is_empty():
		_idle_clock += dt
		_jdance(str(JDANCE_IDLE[int(_idle_clock / (8.0 * BEAT2)) % JDANCE_IDLE.size()]), _idle_clock, 0.3)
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
		bass_fx = 1.0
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

func _soft_tex() -> GradientTexture2D:
	# white radial gradient fading to alpha 0 at the rim (for soft-edged 2D glows; no hard disc edge)
	if _glow_grad_tex != null: return _glow_grad_tex
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.32, 0.62, 0.84, 1.0])
	g.colors = PackedColorArray([Color(1, 1, 1, 1.0), Color(1, 1, 1, 0.72), Color(1, 1, 1, 0.34), Color(1, 1, 1, 0.09), Color(1, 1, 1, 0.0)])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.width = 64
	t.height = 64
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	_glow_grad_tex = t
	return t

func _soft_blob(c: Vector2, rad: float, aspect: float, col: Color) -> void:
	# soft-edged radial glow blob centred at c; aspect = width/height
	m.draw_texture_rect(_soft_tex(), Rect2(c.x - rad * aspect, c.y - rad, rad * 2.0 * aspect, rad * 2.0), false, col)

func _out_text(txt: String, x: float, y: float, size: int, col: Color, align := 0) -> void:
	var f := ThemeDB.fallback_font
	var w := f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	var px := x - w * 0.5 if align == 1 else x
	m.draw_string(f, Vector2(px + 1.5, y + 2.0), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size, Color(0.0, 0.0, 0.0, 0.45 * col.a))
	m.draw_string_outline(f, Vector2(px, y), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, size, maxi(3, int(float(size) * 0.34)), Color(0.0, 0.0, 0.0, 0.92 * col.a))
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
		# soft-edged green fog glow (radial gradient, no hard disc rims)
		for i in 16:
			var fx := cx + sin(tm * 0.7 + float(i) * 1.7) * (R * 0.42)
			var fy := 180.0 + cos(tm * 0.55 + float(i) * 2.1) * 140.0
			var fr: float = (46.0 + 26.0 * sin(float(i) * 1.3 + tm * 0.8)) * 1.45
			_soft_blob(Vector2(fx, fy), fr, 1.0, Color(0.25, 0.92, 0.4, 0.42 * _fog_v))
		for i in 7:
			var gx := cx + sin(tm * 0.9 + float(i) * 2.4) * R * 0.33
			var gy := 170.0 + cos(tm * 0.6 + float(i) * 1.1) * 120.0
			_soft_blob(Vector2(gx, gy), 52.0, 1.0, Color(0.6, 1.0, 0.7, 0.26 * _fog_v))
	if _core_v > 0.01:
		# S4b: spectral visor-slit + heart-ember light burning in the green fog (no suit mesh): beat pulse, ripple rings, wisps
		var ccx: float = cx
		var ccy: float = m.FH * 0.5 + 4.0
		var cs: float = _core_s
		var bpc: float = exp(-fposmod(tm - mk_s4, BEAT2 * 2.0) * 7.0)
		var pu := (0.84 + 0.16 * sin(tm * 9.0)) * cs * (1.0 + 0.06 * bpc)
		# soft-edged halo and core glow (radial gradient blobs instead of stacked hard discs)
		_soft_blob(Vector2(ccx, ccy + 6.0), 160.0 * pu, 1.0, Color(0.35, 1.0, 0.5, 0.55 * _core_v))
		_soft_blob(Vector2(ccx, ccy + 6.0), 95.0 * pu, 1.0, Color(0.5, 1.0, 0.62, 0.45 * _core_v))
		_soft_blob(Vector2(ccx, ccy + 6.0), 170.0 * pu, 1.0, Color(0.75, 1.0, 0.82, 0.22 * _core_v))
		# beat ripple rings expanding from the heart ember
		for rpk in 2:
			var rpu: float = fposmod(fposmod(tm - mk_s4, BEAT2 * 4.0) / (BEAT2 * 4.0) + 0.5 * float(rpk), 1.0)
			m.draw_arc(Vector2(ccx, ccy + 10.0), (52.0 + rpu * 150.0) * cs, 0.0, TAU, 40, Color(0.55, 1.0, 0.68, 0.42 * (1.0 - rpu) * _core_v), 2.5)
		# orbiting green energy wisps
		for k in 4:
			var wa := tm * 1.9 + float(k) * TAU / 4.0
			var wpts := PackedVector2Array()
			for j in 7:
				var wj := float(j) / 6.0
				var wr := (74.0 + float(j) * 14.0 + 12.0 * sin(tm * 3.0 + float(k) * 2.0)) * cs
				var wang := wa + wj * 0.9
				wpts.append(Vector2(ccx + cos(wang) * wr * 1.15, ccy + 8.0 + sin(wang) * wr * 0.74))
			m.draw_polyline(wpts, Color(0.5, 1.0, 0.66, 0.34 * _core_v * (0.6 + 0.4 * sin(float(k) * 1.7 + tm * 2.0))), 3.0)
		for k in 12:
			var a := tm * 1.5 + float(k) * TAU / 12.0
			var r0 := 54.0 * cs + 8.0 * sin(tm * 4.0 + float(k))
			var r1 := r0 + (44.0 + 20.0 * sin(tm * 6.0 + float(k) * 1.7)) * cs
			m.draw_line(Vector2(ccx, ccy + 10.0) + Vector2(cos(a), sin(a) * 0.8) * r0, Vector2(ccx, ccy + 10.0) + Vector2(cos(a), sin(a) * 0.8) * r1, Color(0.55, 1.0, 0.68, (0.4 + 0.3 * bpc) * _core_v), 2.5)
		for sgn in [-1.0, 1.0]:
			var v0 := Vector2(ccx + sgn * 8.0 * cs, ccy - 10.0 * cs)
			var v1 := Vector2(ccx + sgn * 62.0 * cs * (0.9 + 0.1 * pu), ccy - 15.0 * cs)
			m.draw_line(v0, v1, Color(0.25, 0.95, 0.55, 0.55 * _core_v), 14.0 * cs + 2.0)
			m.draw_line(v0, v1, Color(0.85, 1.0, 0.92, 0.95 * _core_v), 6.0 * cs + 1.0)
			m.draw_line(v0, v1, Color(1, 1, 1, 0.95 * _core_v), 2.5 * cs + 0.5)
		var hb := (1.0 + 0.14 * sin(tm * 12.0) + 0.28 * bpc) * cs
		_soft_blob(Vector2(ccx, ccy + 42.0 * cs), 46.0 * hb, 1.0, Color(1.0, 0.25, 0.3, 0.55 * _core_v))
		m.draw_circle(Vector2(ccx, ccy + 42.0 * cs), 16.0 * hb, Color(1.0, 0.3, 0.36, 0.9 * _core_v))
		m.draw_circle(Vector2(ccx, ccy + 42.0 * cs), 7.5 * hb, Color(1.0, 0.92, 0.65, 0.95 * _core_v))
	if _comet_v > 0.01:
		# S4c redline comet: thin soft motion streaks hugging the tail, parallel to the true dive velocity (projected from
		# the comet and a point ahead of it); each streak fades to nothing at both ends and streams back behind the comet
		var qh := _proj(_comet_p)
		var qa := _proj(_comet_p + _comet_fw * 2.0)
		if qh.z > 0.0 and qa.z > 0.0:
			var hp := Vector2(qh.x, qh.y)
			var cdir := Vector2(qa.x, qa.y) - hp
			if cdir.length_squared() > 0.01:
				cdir = cdir.normalized()
				var cperp := Vector2(-cdir.y, cdir.x)
				var ccols2 := [Color(1.0, 0.2, 0.16), Color(1.0, 0.42, 0.14), Color(1.0, 0.78, 0.28), Color(1.0, 0.3, 0.42), Color(1.0, 0.55, 0.18)]
				for i in 14:
					var h1 := fposmod(float(i) * 0.6180339 + 0.13, 1.0)
					var h2 := fposmod(float(i) * 0.7548777 + 0.31, 1.0)
					var h3 := fposmod(float(i) * 0.5698403 + 0.57, 1.0)
					var u := fposmod(tm * (1.1 + 0.8 * h2) + h1, 1.0)
					var cst: Color = ccols2[i % 5]
					var side := 1.0 if i % 2 == 0 else -1.0
					var lat := side * (3.0 + 24.0 * h2) * (0.7 + 0.5 * u)
					var s0 := u * (70.0 + 70.0 * h3) - 14.0
					var slen := 34.0 + 58.0 * h1
					var sw := 1.5 + 1.1 * h2
					var ca := smoothstep(0.0, 0.12, u) * (1.0 - smoothstep(0.66, 1.0, u)) * _comet_v
					var prev := Vector2.ZERO
					for k in 6:
						var tt := float(k) / 5.0
						var p := hp - cdir * (s0 + slen * tt) + cperp * lat * (1.0 - 0.12 * tt)
						if k > 0:
							var tm2 := (tt + float(k - 1) / 5.0) * 0.5
							var a := ca * sin(PI * tm2)
							m.draw_line(prev, p, Color(cst.r, cst.g, cst.b, 0.6 * a), sw)
							m.draw_line(prev, p, Color(1.0, 0.96, 0.88, 0.28 * a), sw * 0.45)
						prev = p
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
	if _burst_v > 0.01 and sun_parts.size() > 0:
		var bc0 := Vector2(cx, float(m.FH) * 0.48)
		# rotating 2D god-rays behind the sunburst set
		for i in 18:
			var ga := tm * 0.22 + float(i) * TAU / 18.0
			var gw := 0.055 if i % 2 == 0 else 0.03
			var glen := 560.0 + 40.0 * sin(tm * 3.0 + float(i))
			var gcol: Color = Color(1.0, 0.82, 0.4, (0.07 if i % 2 == 0 else 0.04) * _burst_v)
			m.draw_colored_polygon(PackedVector2Array([bc0, bc0 + Vector2(cos(ga - gw * 0.5), sin(ga - gw * 0.5)) * glen, bc0 + Vector2(cos(ga + gw * 0.5), sin(ga + gw * 0.5)) * glen]), gcol)
		var bpop: float = _line_pop
		for k in 5:
			m.draw_circle(bc0, (304.0 - float(k) * 46.0) * (1.0 + 0.02 * sin(tm * 5.0 + float(k)) + 0.10 * bpop), Color(1.0, 0.75, 0.3, (0.034 + 0.03 * bpop) * _burst_v))
		m.draw_circle(bc0, 150.0 * (1.0 + 0.14 * bpop), Color(1.0, 0.9, 0.62, (0.06 + 0.09 * bpop) * _burst_v))
		if bpop > 0.03:
			# chorus-line start pop: an expanding light ring + a radial burst of sparkles from behind the hero
			var pr := 90.0 + (1.0 - bpop) * 330.0
			m.draw_arc(bc0, pr, 0.0, TAU, 56, Color(1.0, 0.95, 0.7, 0.6 * bpop * _burst_v), 5.0 + 4.0 * bpop)
			m.draw_arc(bc0, pr * 0.8, 0.0, TAU, 40, Color(1.0, 0.6, 0.3, 0.35 * bpop * _burst_v), 3.0)
			for i in 18:
				var pa := float(i) * TAU / 18.0 + 0.35 * sin(float(i) * 2.3)
				var prad0 := 70.0 + (1.0 - bpop) * 210.0 + float(i % 3) * 26.0
				var prad1 := prad0 + 34.0 + 22.0 * bpop
				var pcol: Color = [Color("fff3b0"), Color("ffd23a"), Color("fff6e0"), Color("ff5fae")][i % 4]
				m.draw_line(bc0 + Vector2(cos(pa), sin(pa)) * prad0, bc0 + Vector2(cos(pa), sin(pa)) * prad1, Color(pcol.r, pcol.g, pcol.b, 0.75 * bpop * _burst_v), 3.0)
		var rngs := RandomNumberGenerator.new(); rngs.seed = 707
		for i in 26:
			var sx := cx + rngs.randf_range(-R * 0.46, R * 0.46)
			var sy0 := rngs.randf_range(0.0, 360.0)
			var spd := rngs.randf_range(6.0, 22.0)
			var szr := rngs.randf_range(1.0, 2.4)
			var ph := rngs.randf_range(1.5, 3.5)
			var sy := fposmod(sy0 + tm * spd, 372.0) - 6.0
			var tw := 0.4 + 0.6 * absf(sin(tm * ph + float(i)))
			m.draw_circle(Vector2(sx, sy), szr, Color(1.0, 0.95, 0.7, 0.75 * tw * _burst_v))
		# tumbling confetti bits
		var rngc := RandomNumberGenerator.new(); rngc.seed = 4412
		for i in 26:
			var cxx := cx + rngc.randf_range(-R * 0.46, R * 0.46)
			var cy0 := rngc.randf_range(0.0, 360.0)
			var cspd := rngc.randf_range(26.0, 70.0)
			var cph := rngc.randf_range(0.0, 6.0)
			var ccol: Color = [Color("ff5fae"), Color("ffd23a"), Color("3bd6ff"), Color("ff8a1f"), Color("8a4fff"), Color("4dff6a")][i % 6]
			var cyy := fposmod(cy0 + tm * cspd, 384.0) - 12.0
			var cxx2 := cxx + sin(tm * 2.2 + cph) * 16.0
			_ell(Vector2(cxx2, cyy), 5.0, 2.4, Color(ccol.r, ccol.g, ccol.b, 0.85 * _burst_v), tm * 3.5 + cph)
	if tm >= mk_s7 and tm < mk_s8 and _s7_launch_t0 > 0.0 and suit != null:
		# S7 LAUNCH FX v2: brief light/smoke burst at the launch point (gone within 0.6 s), speed streaks streaming down
		# around the suit on both cameras, and soft glow attached to the two back thrusters (no free-floating blob)
		var tl7: float = tm - _s7_launch_t0
		if tl7 >= 0.0:
			var burn: float = clampf(tl7 * 4.0, 0.0, 1.0)
			if tl7 < 0.6:
				var q0 := _proj(Vector3(0.0, 0.25, 0.0))
				if q0.z > 0.0:
					var base := Vector2(q0.x, q0.y)
					var e1: float = clampf(tl7 / 0.25, 0.0, 1.0)
					if e1 < 1.0:
						_soft_blob(base, 40.0 + 150.0 * e1, 1.0, Color(1.0, 0.86, 0.55, 0.9 * (1.0 - e1) * (1.0 - e1)))
						m.draw_arc(base, 24.0 + 150.0 * e1, 0.0, TAU, 40, Color(1.0, 0.9, 0.66, 0.7 * (1.0 - e1)), 4.0 + 4.0 * (1.0 - e1))
					var e2: float = clampf(tl7 / 0.55, 0.0, 1.0)
					if e2 < 1.0:
						for i in 7:
							var ha: float = float(i) * 0.897 + 0.3
							var hr: float = (16.0 + 58.0 * e2) * (0.55 + 0.45 * absf(sin(ha * 2.1)))
							var hp := base + Vector2(cos(ha) * hr * 1.35, absf(sin(ha)) * hr * 0.55 - 12.0 * e2)
							_soft_blob(hp, 30.0 + 38.0 * e2, 1.0, Color(1.0, 0.74, 0.46, 0.5 * (1.0 - e2)))
			# speed streaks streaming down the screen around the suit (both cameras; follows him as he climbs)
			var qs := _proj(suit.position + Vector3(0.0, 1.0, 0.0))
			if qs.z > 0.0:
				var cxs: float = clampf(qs.x, 90.0, float(R) - 90.0)
				for i in 22:
					var hh1: float = fposmod(float(i) * 0.6180339 + 0.21, 1.0)
					var hh2: float = fposmod(float(i) * 0.7548777 + 0.47, 1.0)
					var hh3: float = fposmod(float(i) * 0.5698403 + 0.63, 1.0)
					var lat: float = (hh1 - 0.5) * 300.0
					var yy: float = fposmod(tl7 * (900.0 + 520.0 * hh2) + hh3 * 440.0, 440.0) - 40.0
					var slen: float = 46.0 + 62.0 * hh2
					var sx0: float = cxs + lat - 0.10 * lat * burn
					var sa: float = sin(clampf((yy + 40.0) / 440.0, 0.0, 1.0) * PI) * burn * 0.5
					var scol: Color = Color(1.0, 0.86, 0.55) if i % 3 != 0 else Color(1.0, 0.44, 0.20)
					m.draw_line(Vector2(sx0, yy), Vector2(sx0, yy + slen), Color(scol.r, scol.g, scol.b, sa), 1.6 + 1.4 * hh3)
					m.draw_line(Vector2(sx0, yy + slen * 0.25), Vector2(sx0, yy + slen * 0.75), Color(1.0, 0.98, 0.9, sa * 0.8), 1.0)
			# soft glow attached to the two back thrusters (thruster_L/R world positions); nothing when they are off-screen
			if suit.visible:
				var gf: float = clampf(tl7 * 6.0, 0.0, 1.0)
				for si in 2:
					var tnd: Node3D = suit_parts.get("thruster_L" if si == 0 else "thruster_R", null)
					if tnd == null: continue
					var qt := _proj(tnd.global_position + Vector3(0.0, -0.35, 0.0))
					if qt.z <= 0.0: continue
					_soft_blob(Vector2(qt.x, qt.y), 36.0, 1.0, Color(1.0, 0.5, 0.18, 0.42 * gf))
					_soft_blob(Vector2(qt.x, qt.y), 19.0, 1.0, Color(1.0, 0.88, 0.58, 0.5 * gf))
	if _s9b_v > 0.01:
		# S9b: sweeping stage spotlight beams fanning up from the stage + rising red rematch strobe before the white flash
		var u9b: float = _s9b_v
		var beam_cols := [Color(1.0, 0.42, 0.78), Color(0.3, 0.86, 1.0), Color(1.0, 0.84, 0.36), Color(1.0, 0.5, 0.22)]
		for bi2 in 4:
			var ba := tm * (0.8 + 0.15 * float(bi2)) + float(bi2) * 1.9
			var tx := cx + (float(bi2) - 1.5) * R * 0.2 + sin(ba) * R * 0.13
			var ty := 46.0 + 26.0 * cos(ba * 1.3)
			var bx := cx + (float(bi2) - 1.5) * R * 0.24
			var by := float(m.FH) + 30.0
			var bcol: Color = beam_cols[bi2 % 4]
			var bwid := 46.0 + 12.0 * sin(ba * 0.7)
			m.draw_colored_polygon(PackedVector2Array([Vector2(bx - 16.0, by), Vector2(bx + 16.0, by), Vector2(tx + bwid, ty), Vector2(tx - bwid, ty)]), Color(bcol.r, bcol.g, bcol.b, (0.085 + 0.05 * u9b) * (0.75 + 0.25 * sin(tm * 9.0 + float(bi2)))))
		var rs := smoothstep(0.72, 0.98, u9b)
		if rs > 0.01:
			for k in 3:
				m.draw_rect(Rect2(0, float(m.FH) - (60.0 + 50.0 * float(k)) * rs, R, 3.0 + 3.0 * float(k)), Color(1.0, 0.22, 0.16, (0.16 - 0.04 * float(k)) * rs * (0.6 + 0.4 * sin(tm * 26.0))))
	if _streak_v > 0.01:
		# thrusters on streaks radiating from the dash focal point (S7 THRUSTERS ON dash + S9a chase + S4c dive)
		var vx: float = cx
		var vy: float = m.FH * 0.54
		for i in 28:
			var a := float(i) * TAU / 28.0 + 0.11 * sin(float(i) * 3.7)
			var rr0 := 78.0 + fposmod(tm * 980.0 + float(i) * 61.0, 240.0)
			var rr1 := rr0 + 80.0 + float(i % 4) * 36.0
			var cst: Color = [Color(1.0, 0.2, 0.16), Color(1.0, 0.42, 0.14), Color(1.0, 0.78, 0.28), Color(1.0, 0.3, 0.42)][i % 4]
			var p0 := Vector2(vx + cos(a) * rr0 * 1.4, vy + sin(a) * rr0 * 0.8)
			var p1 := Vector2(vx + cos(a) * rr1 * 1.4, vy + sin(a) * rr1 * 0.8)
			m.draw_line(p0, p1, Color(cst.r, cst.g, cst.b, 0.5 * _streak_v), 4.0 + 1.6 * float(i % 3))
			m.draw_line(p0, p1, Color(1, 1, 1, 0.34 * _streak_v), 1.5)
		m.draw_circle(Vector2(vx, vy), 64.0, Color(1.0, 0.28, 0.18, 0.2 * _streak_v))
	if tm > mk_rise_s and tm < mk_rise_e + 0.6:
		# Act 1: 2D spark streaks anchored at the pit rim, emitted continuously while the pillar rises smoothly
		var cyc_s := 0.5
		var cyc_i := int(floor((tm - mk_rise_s) / cyc_s))
		var sg_s := _rise_surge(tm)
		for cc_i in 2:
			var k_i := cyc_i - cc_i
			if k_i < 0: continue
			var ba2 := tm - (mk_rise_s + float(k_i) * cyc_s)
			if ba2 >= 0.0 and ba2 < 0.5 and tm < mk_rise_e + 0.05:
				var al := 1.0 - ba2 / 0.5
				for j in 14:
					var h1 := fposmod(float(j) * 0.618 + float(k_i) * 0.37, 1.0)
					var h2 := fposmod(float(j) * 0.413 + float(k_i) * 0.71 + 0.2, 1.0)
					var ang := h1 * TAU
					var rr := 8.8 + (9.0 + 15.0 * h2) * ba2 * (0.65 + 0.55 * sg_s)
					var yy := 0.3 + (10.0 + 17.0 * h2) * ba2 - 16.0 * ba2 * ba2
					var q := _proj(Vector3(sin(ang) * rr, yy, cos(ang) * rr))
					if q.z > 0.0:
						var csp: Color = [Color(1.0, 0.85, 0.35), Color(1.0, 0.55, 0.2), Color(0.45, 0.95, 1.0), Color(1.0, 0.45, 0.75)][(j + k_i) % 4]
						var q2 := _proj(Vector3(sin(ang) * (rr + 0.9), yy - 0.5, cos(ang) * (rr + 0.9)))
						if q2.z > 0.0:
							m.draw_line(Vector2(q.x, q.y), Vector2(q2.x, q2.y), Color(csp.r, csp.g, csp.b, 0.85 * al), 2.5)
						m.draw_circle(Vector2(q.x, q.y), 2.2 + 1.6 * h2, Color(1.0, 0.95, 0.75, 0.9 * al))
		# roof-break burst: sparks flying from the torn roof rim
		var bab := tm - _roof_break_time()
		if bab >= 0.0 and bab < 0.7:
			var alb := 1.0 - bab / 0.7
			for j in 22:
				var aa := TAU * float(j) / 22.0 + 0.2
				var rr3 := HALL_ROOF_R - 2.0 - 6.0 * bab + 12.0 * bab * bab
				var yy3 := 35.0 + 10.0 * bab - 20.0 * bab * bab
				var qb := _proj(Vector3(sin(aa) * rr3, yy3, cos(aa) * rr3))
				if qb.z > 0.0:
					var csp2: Color = [Color(1.0, 0.9, 0.5), Color(1.0, 0.6, 0.25), Color(0.7, 0.95, 1.0)][j % 3]
					m.draw_circle(Vector2(qb.x, qb.y), 3.0 + 2.0 * alb, Color(csp2.r, csp2.g, csp2.b, alb))
	for sp in sparks:
		var qs := _proj(sp.w)
		if qs.z > 0.0:
			var al2 := clampf(float(sp.t) / 0.35, 0.0, 1.0)
			var cc2: Color = sp.col
			m.draw_circle(Vector2(qs.x, qs.y) + sp.p, (2.6 * al2 + 0.8) * (1.0 + R / 1400.0), Color(cc2.r, cc2.g, cc2.b, al2))
	for pp in popups:
		var wp2: Vector3 = pp.w + Vector3(0, (0.7 - float(pp.t)) * 1.8, 0) + pp.off
		var qp := _proj(wp2)
		if qp.z > 0.0:
			var al3 := clampf(float(pp.t) / 0.25, 0.0, 1.0)
			var cc3: Color = pp.col; cc3.a = al3
			_out_text(str(pp.text), qp.x, qp.y, 14, cc3, 1)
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
		var is_rr := banner_txt == "THRUSTERS ON!"
		# no red disc behind the REDLINE banner; banner sits at the top, clear of SKIP and (by its timing) clear of the suit
		var bsz0 := int((36.0 if is_rr else 22.0) + (6.0 if is_rr else 0.0) * clampf(1.0 - fmod(tm - (mk_s4 + (mk_s5 - mk_s4) * 0.5 + 1.1), BEAT * 2.0) / 0.2, 0.0, 1.0))
		_out_text(banner_txt, cx + randf_range(-1.5, 1.5) if is_rr else cx, 48.0 if is_rr else 92.0, bsz0, Color(banner_col, ba0), 1)

func _draw_intro_captions(R: float, tm: float) -> void:
	var cx := R * 0.5
	var normals: Array = []
	for c in intro_caps:
		var ct := float(c.get("t", 0.0)); var cd := float(c.get("d", 2.8))
		if tm < ct or tm > ct + cd: continue
		var a := clampf(minf((tm - ct) / 0.1, (ct + cd - tm) / 0.16), 0.0, 1.0)
		var txt: String = str(c.get("text", ""))
		var who: String = str(c.get("who", "suit"))
		if txt.begins_with("GO") or txt.begins_with("THRUSTERS ON"):
			var big := txt.begins_with("THRUSTERS ON")
			var age := tm - ct
			var beat_len := BEAT * 2.0
			var pop := 1.0 + 0.26 * maxf(0.0, 1.0 - fmod(age, beat_len) / 0.2)
			var col := Color("ffd23a") if big else (Color("ffe66b") if tm >= mk_s4 else Color("ff9de0"))
			col.a = a
			var hy := (84.0 if big else 40.0) if tm >= mk_s9 else ((326.0 if big else 318.0) if (tm >= mk_s4 and tm < mk_s5) else (118.0 if big else 104.0))
			if big:
				m.draw_circle(Vector2(cx, hy - 13.0), 100.0 + 10.0 * sin(tm * 18.0), Color(1.0, 0.3, 0.12, 0.16 * a))
			# keep the biggest pulse inside the lane left of the SKIP button (SKIP rect x R-100..R-8, y 6..28)
			var fntb := ThemeDB.fallback_font
			var sz: int = int((40.0 if big else 34.0) * pop)
			var lane: float = R - 116.0
			var twb: float = fntb.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x
			while sz > 10 and twb + 52.0 > lane:
				sz -= 1
				twb = fntb.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz).x
			var tcx: float = minf(cx, float(R) - 108.0 - (twb + 52.0) * 0.5)
			var pbx := tcx - twb * 0.5 - 26.0
			m.draw_rect(Rect2(pbx, hy - float(sz) - 2.0, twb + 52.0, float(sz) + 15.0), Color(0.03, 0.02, 0.06, 0.48 * a))
			m.draw_rect(Rect2(pbx, hy - float(sz) - 2.0, twb + 52.0, 2.5), Color(col.r, col.g, col.b, 0.55 * a))
			m.draw_rect(Rect2(pbx, hy + 8.0, twb + 52.0, 3.0), Color(col.r, col.g, col.b, 0.85 * a))
			_out_text(txt, tcx + (randf_range(-1.5, 1.5) if big else 0.0), hy, sz, col, 1)
		else:
			# per-voice colour: SUIT = cyan/cream, JEFF = pink, narration = grey
			var col2 := Color("d5d9ee")
			if who == "suit": col2 = Color("bdf4ff")
			elif who == "jeff": col2 = Color("ffd3ee")
			elif who != "narr": col2 = Color("ffe9b8")
			col2.a = a
			normals.append([txt, col2, who])
	if normals.size() > 0:
		# show up to the last 2 cards (the 4-line choruses are sequential, so normally 1 line is up); long lines wrap
		var start: int = maxi(0, normals.size() - 2)
		var lines: Array = []
		for i in range(start, normals.size()):
			var nt := str(normals[i][0]); var nc: Color = normals[i][1]; var nw := str(normals[i][2])
			var parts: Array = _wrap_text(nt, 16, maxf(240.0, R - 170.0))
			for pi in parts.size():
				lines.append([str(parts[pi]), nc, nw, i == normals.size() - 1 and pi == 0])
		if lines.size() > 3: lines = lines.slice(lines.size() - 3)
		var fnt := ThemeDB.fallback_font
		var y0 := 332.0 - float(lines.size() - 1) * 22.0
		for li in lines.size():
			var y := y0 + float(li) * 22.0
			var lt := str(lines[li][0]); var lc: Color = lines[li][1]; var lw := str(lines[li][2])
			var tw := fnt.get_string_size(lt, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
			var x0 := cx - tw * 0.5 - 18.0
			m.draw_rect(Rect2(x0, y - 18.0, tw + 36.0, 27.0), Color(0.02, 0.02, 0.06, 0.54 * lc.a))
			m.draw_rect(Rect2(x0, y - 18.0, tw + 36.0, 2.0), Color(lc.r, lc.g, lc.b, 0.34 * lc.a))
			m.draw_rect(Rect2(x0, y + 7.5, tw + 36.0, 2.5), Color(lc.r, lc.g, lc.b, 0.88 * lc.a))
			if bool(lines[li][3]) and (lw == "suit" or lw == "jeff") and tw + 170.0 < R:
				var tag := "SUIT" if lw == "suit" else "JEFF"
				m.draw_rect(Rect2(x0 - 42.0, y - 18.0, 36.0, 15.0), Color(lc.r, lc.g, lc.b, 0.22 * lc.a))
				m.draw_rect(Rect2(x0 - 42.0, y + 7.5, 36.0, 2.5), Color(lc.r, lc.g, lc.b, 0.78 * lc.a))
				_out_text(tag, x0 - 24.0, y - 6.5, 8, Color(lc.r, lc.g, lc.b, lc.a), 1)
			_out_text(lt, cx, y, 16, lc, 1)

# ---------------------------------------------------------------- gameplay overlay
func _play_draw(R: float) -> void:
	var cx := R * 0.5
	var cy: float = m.FH * 0.5
	if state == "climb":
		var fh: float = m.FH
		var cl_k := clampf((climb_h - CLIMB_Y0) / maxf(1.0, CLIMB_CLEAR_Y - CLIMB_Y0), 0.0, 1.0)   # 0 in the hazy base, 1 once the top is clear
		var alt_k := clampf((climb_h - CLIMB_Y0) / (CLIMB_Y1 - CLIMB_Y0), 0.0, 1.0)
		# night sky: stars twinkle in as the golden haze thins
		for i in 52:
			var sf := float(i)
			var stx := fposmod(sf * 197.3 + 31.0, 1.0) * R
			var sty := fposmod(sf * 113.7 + 17.0, 1.0) * fh * 0.66
			var tw := 0.5 + 0.5 * sin(t * (1.2 + float(i % 5) * 0.35) + sf * 2.1)
			var stc: Color = [Color(1, 1, 1), Color(0.75, 0.88, 1.0), Color(1.0, 0.9, 0.72)][i % 3]
			m.draw_circle(Vector2(stx, sty), 1.2 + float(i % 3) * 0.7, Color(stc.r, stc.g, stc.b, (0.14 + 0.52 * cl_k) * (0.35 + 0.65 * tw)))
		# ringed planet / moon drifting with a little parallax
		var pc := Vector2(cx + R * 0.30 - sin(th) * R * 0.05, fh * 0.17 + cos(th * 0.7) * 6.0)
		var prad := 15.0 + 8.0 * alt_k
		var plc := Color(1.0, 0.86, 0.72)
		_ell(pc, prad * 1.55, prad * 1.55, Color(plc.r, plc.g, plc.b, 0.07 + 0.06 * cl_k))
		_ell(pc, prad, prad, Color(plc.r, plc.g, plc.b, 0.26 + 0.34 * cl_k))
		_ell(pc + Vector2(prad * 0.32, prad * 0.22), prad * 0.86, prad * 0.86, Color(0.11, 0.08, 0.24, 0.30 * cl_k))
		var ring_pts := PackedVector2Array()
		for ri in 26:
			var ra := TAU * float(ri) / 26.0
			ring_pts.append(pc + Vector2(cos(ra) * prad * 1.85, sin(ra) * prad * 0.42).rotated(-0.32))
		m.draw_polyline(ring_pts, Color(1.0, 0.72, 0.9, 0.16 + 0.30 * cl_k), 2.0, true)
		# slow drifting cloud bands near the horizon
		for k in 3:
			var fk := float(k)
			var clx := fposmod(t * (5.0 + 2.6 * fk) + fk * R * 0.37, R + 420.0) - 210.0
			var cly := fh * (0.44 + 0.085 * fk) + sin(t * 0.3 + fk) * 4.0
			var c_alpha := 0.055 + 0.03 * cl_k
			var ccol := Color(0.62, 0.45, 0.95) if k % 2 == 0 else Color(0.95, 0.5, 0.72)
			_ell(Vector2(clx, cly), 120.0 + 40.0 * fk, 16.0 + 5.0 * fk, Color(ccol.r, ccol.g, ccol.b, c_alpha))
			_ell(Vector2(clx + 70.0, cly + 7.0), 80.0, 11.0, Color(ccol.r, ccol.g, ccol.b, c_alpha * 0.8))
			_ell(Vector2(clx - 80.0, cly - 6.0), 66.0, 10.0, Color(ccol.r, ccol.g, ccol.b, c_alpha * 0.7))
		# distant stadium LED strips twinkling along the far side of the bowl
		for k in 16:
			var lk := float(k)
			var lx := R * (0.04 + 0.06 * lk) + sin(lk * 1.7 + t * 0.7) * 5.0
			var ly := fh * (0.555 + 0.016 * sin(lk * 0.8 + 0.4)) + sin(t * 0.6 + lk * 0.9) * 2.0
			var lcol: Color = [C_PINK, C_CYAN, C_YEL][k % 3]
			var ltw := 0.25 + 0.35 * pow(0.5 + 0.5 * sin(t * 2.4 + lk * 1.9), 2.0)
			m.draw_circle(Vector2(lx, ly), 2.2, Color(lcol.r, lcol.g, lcol.b, ltw))
			m.draw_rect(Rect2(lx - 9.0, ly + 5.0, 18.0, 1.5), Color(1, 1, 1, 0.07 + 0.05 * cl_k))
		# altitude colour wash: cool violet near the hazy base, warm gold once high up
		if alt_k < 0.55:
			m.draw_rect(Rect2(0, 0, R, fh * 0.42), Color(0.30, 0.22, 0.72, 0.10 * (1.0 - alt_k / 0.55)))
		else:
			var wk := (alt_k - 0.55) / 0.45
			m.draw_rect(Rect2(0, 0, R, fh * 0.34), Color(1.0, 0.72, 0.35, 0.07 * wk))
		# floor lights passing below (altitude cue) + heat-haze shimmer along the bottom edge
		for k in 3:
			var fy := fh - 4.0 - fposmod(climb_h * 3.2 + float(k) * 24.0, 72.0)
			m.draw_rect(Rect2(R * 0.08, fy, R * 0.84, 2.0), Color(1.0, 0.86, 0.62, 0.085))
		for k in 4:
			var hy := fh - 8.0 - float(k) * 9.0 + sin(t * 2.6 + float(k) * 1.4) * 2.5
			m.draw_rect(Rect2(R * 0.16 + sin(t * 1.9 + float(k)) * 18.0, hy, R * 0.68, 2.0), Color(1.0, 0.62, 0.32, 0.05))
		# thruster sparkles streaming from the seat pod corners (stronger while rising)
		var spd_t := clampf(absf(climb_vel) / CLIMB_SPD, 0.0, 1.2)
		if spd_t > 0.05:
			for sfi in 2:
				var sd0 := -1.0 if sfi == 0 else 1.0
				var gpos := Vector2(cx + sd0 * R * 0.245, fh + 2.0)
				_ell(gpos, 64.0, 16.0, Color(0.45, 0.9, 1.0, (0.10 + 0.10 * spd_t) * (0.7 + 0.3 * sin(t * 31.0 + float(sfi)))))
			for i in 22:
				var fi2 := float(i)
				var ph := fposmod(t * (0.9 + float(i % 4) * 0.28) + fi2 * 0.37, 1.0)
				var sd := -1.0 if i % 2 == 0 else 1.0
				var spx := cx + sd * (R * 0.22 + float(i % 5) * 18.0) + sin(ph * 9.0 + fi2) * 10.0
				var spy := fh - ph * fh * 0.34 * (0.4 + 0.6 * spd_t)
				var spc: Color = [Color(0.55, 0.95, 1.0), Color(1, 1, 1), Color(1.0, 0.88, 0.5)][i % 3]
				m.draw_circle(Vector2(spx, spy), (1.6 + float(i % 3) * 0.7) * (1.0 - ph * 0.5), Color(spc.r, spc.g, spc.b, (1.0 - ph) * 0.55 * spd_t))
		# ambient arena life: faint 2D searchlight wedges sweeping the dark sky above the haze
		var swa := 0.045 + 0.012 * float(climb_stage)
		var bx_l := Vector2(R * 0.12, fh * 0.88)
		var bx_r := Vector2(R * 0.88, fh * 0.88)
		var ang_l := -1.22 + 0.26 * sin(t * 0.45)
		var ang_r := -1.92 + 0.24 * sin(t * 0.37 + 1.7)
		for sfi in 2:
			var o := bx_l if sfi == 0 else bx_r
			var an := ang_l if sfi == 0 else ang_r
			var w0 := Vector2(cos(an - 0.085), sin(an - 0.085)) * 620.0
			var w1 := Vector2(cos(an + 0.085), sin(an + 0.085)) * 620.0
			var scol := Color(0.45, 0.9, 1.0) if sfi == 0 else Color(1.0, 0.55, 0.85)
			m.draw_colored_polygon(PackedVector2Array([o, o + w0, o + (w0 + w1) * 0.5, o + w1]), Color(scol.r, scol.g, scol.b, swa))
		# altitude wind streaks: stronger with speed + climb stage (reverse when descending)
		if absf(climb_vel) > 0.25:
			var sgn := signf(climb_vel)
			var spd_k := clampf(absf(climb_vel) / CLIMB_SPD, 0.0, 1.4)
			var n_s := 10 + climb_stage * 5 + int(spd_k * 10.0)
			var str_a := 0.08 + 0.04 * float(climb_stage) + 0.07 * spd_k
			for i in n_s:
				var fi := float(i)
				var xx := cx + sin(fi * 2.4 + t * (0.8 + 0.15 * spd_k)) * (R * 0.34) + (fposmod(fi * 37.0, 17.0) - 8.5) * (R * 0.042)
				var yy := fposmod(fi * 71.0 + t * (560.0 + 260.0 * spd_k) * sgn, 440.0) - 30.0
				var ll := 42.0 + 28.0 * spd_k + 8.0 * float(climb_stage)
				m.draw_line(Vector2(xx, yy), Vector2(xx, yy + ll * sgn), Color(1, 1, 1, str_a * (0.6 + 0.4 * sin(fi * 1.9))), 2.0)
		# SHIT STORM / NOTE WALL amber flash
		if climb_flash > 0.01:
			m.draw_rect(Rect2(0, 0, R, fh), Color(1.0, 0.72, 0.35, 0.15 * climb_flash))
		# neon-band crossing pulse: a soft horizontal light line sweeps up the screen + brief edge glow
		if climb_band_pulse > 0.01:
			var bpk := 1.0 - climb_band_pulse
			var byy := lerpf(fh + 20.0, -20.0, bpk)
			var pcol := C_CYAN if climb_band_i % 2 == 0 else C_PINK
			m.draw_rect(Rect2(0, byy - 10.0, R, 20.0), Color(pcol.r, pcol.g, pcol.b, 0.15 * climb_band_pulse))
			m.draw_rect(Rect2(0, byy - 1.5, R, 3.0), Color(pcol.r, pcol.g, pcol.b, 0.55 * climb_band_pulse))
			m.draw_rect(Rect2(0, 0, R, fh), Color(pcol.r, pcol.g, pcol.b, 0.045 * climb_band_pulse))
	if state == "fight":
		var fh2: float = m.FH
		var bt_f := fposmod(loop_t, BEAT2) / BEAT2
		var bp_f := pow(1.0 - bt_f, 3.0)
		# rotating stage-spotlight cross sweeping the sky behind Jeff (very faint, 2D)
		var apex := Vector2(cx, fh2 * 0.24)
		for k in 3:
			var an := t * 0.42 + float(k) * TAU / 3.0
			var w0 := Vector2(cos(an - 0.115), sin(an - 0.115)) * 560.0
			var w1 := Vector2(cos(an + 0.115), sin(an + 0.115)) * 560.0
			var wcol: Color = [C_PINK, C_CYAN, C_YEL][k]
			m.draw_colored_polygon(PackedVector2Array([apex, apex + w0, apex + (w0 + w1) * 0.5 + Vector2(0, -30.0), apex + w1]), Color(wcol.r, wcol.g, wcol.b, 0.045 + 0.03 * bp_f))
		# beat pulse: warm arena bloom + big stage-rim rings breathing from the bottom edge
		if bp_f > 0.02:
			m.draw_rect(Rect2(0, 0, R, fh2 * 0.30), Color(1.0, 0.82, 0.62, 0.05 * bp_f))
			m.draw_arc(Vector2(cx, fh2 * 1.06), R * 0.30 + 6.0 * bp_f, 0.0, TAU, 40, Color(0.4, 0.9, 1.0, 0.16 * bp_f), 3.0)
			m.draw_arc(Vector2(cx, fh2 * 1.06), R * 0.37 + 8.0 * bp_f, 0.0, TAU, 40, Color(1.0, 0.45, 0.75, 0.13 * bp_f), 2.5)
		# SOUND CAGE pink glow pulse around the frame
		if cage_on:
			var cg := 0.5 + 0.5 * sin(t * 6.5)
			var cga := 0.10 + 0.08 * cg
			m.draw_rect(Rect2(0, 0, R, 22), Color(1.0, 0.35, 0.85, cga))
			m.draw_rect(Rect2(0, fh2 - 22, R, 22), Color(1.0, 0.35, 0.85, cga))
			m.draw_rect(Rect2(0, 0, 16, fh2), Color(1.0, 0.35, 0.85, cga * 0.9))
			m.draw_rect(Rect2(R - 16, 0, 16, fh2), Color(1.0, 0.35, 0.85, cga * 0.9))
			m.draw_arc(Vector2(cx, cy), 150.0 + 10.0 * cg, 0.0, TAU, 34, Color(1.0, 0.45, 0.9, 0.10 + 0.08 * cg), 3.0)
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
	# fast note-bolt trails (note fan / NOTE WALL): short streaks so descending notes read at speed
	for b in bolts:
		if b.kind == "lob" or b.get("drop", false) or float(b.t) > 3.0: continue
		var qb := _proj(b.pos)
		var qt := _proj(b.pos - b.vel * 0.14)
		if qb.z > 0.0 and qt.z > 0.0:
			var bcol := Color(1.0, 0.85, 0.4)
			if b.n != null and is_instance_valid(b.n):
				var mm = (b.n as MeshInstance3D).material_override
				if mm is StandardMaterial3D: bcol = (mm as StandardMaterial3D).albedo_color
			m.draw_line(Vector2(qb.x, qb.y), Vector2(qt.x, qt.y), Color(bcol.r, bcol.g, bcol.b, 0.45), 7.0)
			m.draw_line(Vector2(qb.x, qb.y), Vector2(qt.x, qt.y), Color(1, 1, 1, 0.8), 2.4)
	# falling drop warnings (turd = bigger amber hazard column + dark-outlined ring; notes = thin cyan/yellow)
	for b in bolts:
		if b.get("drop", false) and not b.get("lob", false):
			var wp := Vector3(sin(float(b.ang)) * ORBIT_R, float(b.y_imp), cos(float(b.ang)) * ORBIT_R)
			var q := _proj(wp)
			if q.z > 0.0:
				var is_turd: bool = b.kind == "turd"
				var col := Color(1.0, 0.68, 0.28) if is_turd else Color(1.0, 0.9, 0.4)
				var rad := (20.0 + 6.0 * sin(t * 16.0)) if is_turd else (15.0 + 5.0 * sin(t * 16.0))
				var qtop := _proj(b.pos)
				if qtop.z > 0.0:
					if is_turd:
						m.draw_line(Vector2(q.x, 8.0), Vector2(qtop.x, qtop.y), Color(0.42, 0.24, 0.08, 0.55), 9.0)
					m.draw_line(Vector2(q.x, q.y), Vector2(qtop.x, qtop.y), Color(col.r, col.g, col.b, 0.5 if is_turd else 0.35), 3.0)
				if is_turd:
					m.draw_arc(Vector2(q.x, q.y), rad + 5.0, 0.0, TAU, 24, Color(0.16, 0.08, 0.03, 0.9), 5.0)
					m.draw_circle(Vector2(q.x, q.y), rad * 0.55, Color(0.36, 0.2, 0.07, 0.4))
				m.draw_arc(Vector2(q.x, q.y), rad, 0.0, TAU, 20, Color(col, 0.95), 2.5)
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
	# reticle (duel only; the climb is climbing + dodging, no shooting)
	if state == "fight":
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
	# lock-on brackets when the reticle is on Jeff (aim-assist window) + incoming danger prompts (duel only)
	if state == "fight":
		var jc := Vector3(jeff.position.x, TOP_Y + _jchest(), jeff.position.z)
		var toj := jc - _cpos
		var dj := maxf(0.5, toj.length())
		var angj := _ang_between(_cfw, toj)
		var lock_tol := deg_to_rad(3.6) + atan(1.05 * jsc / dj) * 0.75
		var qj := _proj(jc)
		if qj.z > 0.0 and angj <= lock_tol and not cage_on:
			var lc := Color(1.0, 0.9, 0.35, 0.9) if hit_mark <= 0.0 else Color(1, 1, 1, 0.95)
			var bs := clampf(30.0 / maxf(1.0, qj.z * 0.18), 13.0, 30.0)
			for k in 4:
				var sxn := -1.0 if k % 2 == 0 else 1.0
				var syn := -1.0 if k < 2 else 1.0
				var c0 := Vector2(qj.x + sxn * bs, qj.y + syn * bs)
				m.draw_line(c0, c0 - Vector2(sxn * 7.0, 0), lc, 2.2)
				m.draw_line(c0, c0 - Vector2(0, syn * 7.0), lc, 2.2)
		# incoming projectile warning
		var near := 99.0
		var fall_t := 99.0
		for b in bolts:
			if b.kind == "lob": continue
			if b.get("drop", false):
				fall_t = minf(fall_t, (float(b.pos.y) - float(b.y_imp)) / 15.0)
			else:
				near = minf(near, Vector2(b.pos.x - _cpos.x, b.pos.z - _cpos.z).length())
		var bob := 0.5 + 0.5 * sin(t * 22.0)
		if state == "fight" and near < 4.2 and invuln <= 0.0 and not guard_on:
			_out_text("DODGE!", cx, cy + 44.0, 15, Color(1.0, 0.45, 0.4, 0.65 + 0.35 * bob), 1)
		if state == "fight" and bass_on and not bass_fired:
			var bp := clampf(bass_t / 0.58, 0.0, 1.0)
			var rr := lerpf(58.0, 16.0, bp)
			m.draw_arc(Vector2(cx, cy), rr, 0.0, TAU, 26, Color(1.0, 0.88, 0.3, 0.95), 3.0)
			_out_text("GUARD!  [Q]  or DASH", cx, cy + 44.0, 15, Color(1.0, 0.9, 0.4, 0.75 + 0.25 * bob), 1)
		if state == "fight" and bass_fx > 0.0:
			var br := lerpf(30.0, 220.0, clampf(1.0 - bass_fx, 0.0, 1.0))
			m.draw_arc(Vector2(cx, cy), br, 0.0, TAU, 36, Color(1.0, 0.6, 0.85, bass_fx * 0.8), 4.0)
			m.draw_arc(Vector2(cx, cy), br * 0.72, 0.0, TAU, 36, Color(0.5, 0.9, 1.0, bass_fx * 0.5), 3.0)
		if state == "fight" and laser_state == "warn":
			_out_text("MOVE!", cx, cy + 44.0, 15, Color(1.0, 0.85, 0.3, 0.65 + 0.35 * bob), 1)
		elif state == "fight" and laser_state == "lock":
			_out_text("LOCKED — DODGE!", cx, cy + 44.0, 15, Color(1.0, 0.4, 0.35, 0.95), 1)
	# climb dodge prompts + lane strip (you / danger lanes / NOTE WALL gap) + incoming lane arrows
	if state == "climb":
		var bobc := 0.5 + 0.5 * sin(t * 22.0)
		# gather falling threats: drops (amber turd / yellow note) + fast descending note bolts (pink)
		var lanes: Array = []
		for b in bolts:
			if b.kind == "lob": continue
			var lc := Color(1.0, 0.9, 0.4)
			var lt := 99.0
			var la_ang := 0.0
			var big := false
			if b.get("drop", false):
				lt = (float(b.pos.y) - float(b.y_imp)) / maxf(8.0, -float(b.vel.y))
				la_ang = wrapf(float(b.ang) - th, -PI, PI)
				if b.kind == "turd":
					lc = Color(1.0, 0.68, 0.28); big = true
			elif float(b.vel.y) < -4.0:
				if absf(Vector2(float(b.pos.x), float(b.pos.z)).length() - ORBIT_R) > 4.0: continue
				lt = (float(b.pos.y) - (climb_h + 2.0)) / maxf(4.0, -float(b.vel.y))
				la_ang = wrapf(atan2(float(b.pos.x), float(b.pos.z)) - th, -PI, PI)
				lc = Color(1.0, 0.5, 0.72)
			else:
				continue
			if lt > 0.0 and lt < 1.45 and absf(la_ang) < 1.15:
				lanes.append([la_ang, lt, lc, big])
		var volley_on := volley_armed or volley_t > 0.0
		# bottom lane strip: white tick = you, green GAP for NOTE WALL or amber/yellow/pink danger markers
		if volley_on or lanes.size() > 0:
			var sy: float = m.FH - 70.0
			var shw := 96.0
			m.draw_rect(Rect2(cx - shw - 22.0, sy - 14.0, shw * 2.0 + 44.0, 32.0), Color(0.03, 0.04, 0.11, 0.72))
			m.draw_rect(Rect2(cx - shw, sy - 2.0, shw * 2.0, 4.0), Color(1, 1, 1, 0.22))
			m.draw_line(Vector2(cx, sy - 8.0), Vector2(cx, sy + 8.0), Color(1, 1, 1, 0.9), 2.0)
			_out_text("YOU", cx, sy + 16.0, 8, Color(1, 1, 1, 0.7), 1)
			_out_text("L", cx - shw - 12.0, sy + 4.0, 9, Color(1, 1, 1, 0.65), 1)
			_out_text("R", cx + shw + 12.0, sy + 4.0, 9, Color(1, 1, 1, 0.65), 1)
			if volley_on:
				var qdg := wrapf(volley_gap - th, -PI, PI)
				var gx := cx + clampf(qdg / 1.6, -1.0, 1.0) * shw
				if absf(qdg) > 1.6:
					gx = cx + signf(qdg) * (shw + 8.0)
				m.draw_circle(Vector2(gx, sy), 7.0 + 2.0 * sin(t * 12.0), Color(0.35, 1.0, 0.55, 0.95))
				_out_text("GAP", gx, sy - 17.0, 8, Color(0.6, 1.0, 0.7, 0.95), 1)
			else:
				for ln in lanes:
					var lad: float = float(ln[0])
					var lcol2: Color = ln[2]
					var lx2 := cx + clampf(lad / 1.05, -1.0, 1.0) * (shw - 6.0)
					var lr := (3.4 + (2.4 if ln[3] else 0.0)) + 1.3 * sin(t * 18.0)
					m.draw_circle(Vector2(lx2, sy), lr, Color(lcol2.r, lcol2.g, lcol2.b, 0.95))
					m.draw_arc(Vector2(lx2, sy), lr + 3.0, 0.0, TAU, 12, Color(0.1, 0.06, 0.02, 0.85), 2.0)
		# incoming lane arrows from the reticle area (side to move toward + downward danger arrow)
		var lane_t := 99.0
		var lane_d := 0.0
		var lane_turd := false
		for ln in lanes:
			var lt2: float = float(ln[1])
			if lt2 < lane_t:
				lane_t = lt2; lane_d = float(ln[0]); lane_turd = bool(ln[3])
		if lane_t < 0.9:
			var lcol := Color(1.0, 0.68, 0.28) if lane_turd else Color(1.0, 0.9, 0.4)
			var la := 0.5 + 0.5 * bobc
			var lsz := 20 if lane_turd else 16
			if lane_d > 0.06:
				_out_text("◀◀", cx - 98.0, cy - 24.0, lsz, Color(lcol.r, lcol.g, lcol.b, 0.45 + 0.55 * la), 1)
			elif lane_d < -0.06:
				_out_text("▶▶", cx + 98.0, cy - 24.0, lsz, Color(lcol.r, lcol.g, lcol.b, 0.45 + 0.55 * la), 1)
			else:
				_out_text("◀◀", cx - 98.0, cy - 24.0, lsz, Color(lcol.r, lcol.g, lcol.b, 0.45 + 0.55 * la), 1)
				_out_text("▶▶", cx + 98.0, cy - 24.0, lsz, Color(lcol.r, lcol.g, lcol.b, 0.45 + 0.55 * la), 1)
			_out_text("▼", cx, cy - 42.0, lsz + 2, Color(lcol.r, lcol.g, lcol.b, 0.45 + 0.55 * la), 1)
		if volley_on:
			var gp := Vector3(sin(volley_gap) * ORBIT_R, climb_h, cos(volley_gap) * ORBIT_R)
			var qg := _proj(gp)
			if qg.z > 0.0:
				m.draw_arc(Vector2(qg.x, qg.y), 30.0 + 5.0 * sin(t * 10.0), 0.0, TAU, 26, Color(0.35, 1.0, 0.55, 0.95), 4.0)
				_out_text("SAFE GAP", qg.x, qg.y - 38.0, 13, Color(0.55, 1.0, 0.65, 0.95), 1)
			var dg := wrapf(volley_gap - th, -PI, PI)
			if absf(dg) > 0.2:
				_out_text("NOTE WALL!  DODGE %s" % ("RIGHT ▶▶" if dg > 0.0 else "◀◀ LEFT"), cx, cy + 46.0, 17 + int(2.0 * bobc), Color(1.0, 0.9, 0.35, 0.72 + 0.28 * bobc), 1)
				var gax := (cx + 190.0) if dg > 0.0 else (cx - 190.0)
				_out_text("▶" if dg > 0.0 else "◀", gax, cy + 12.0, 34 + int(5.0 * bobc), Color(0.55, 1.0, 0.65, 0.55 + 0.4 * bobc), 1)
			else:
				_out_text("IN THE GAP — HOLD!", cx, cy + 46.0, 17, Color(0.55, 1.0, 0.65, 0.92), 1)
		elif beam_on:
			var bl_s := "▶" if beam_dir > 0.0 else "◀"
			var bcol := Color(1.0, 0.55, 0.8, 0.72 + 0.28 * bobc)
			var btxt := ("TWIN SWEEP!  CIRCLE %s  WITH THE BEAMS!" % bl_s) if beam_dual else ("SPOTLIGHT SWEEP!  CIRCLE %s  WITH THE BEAM!" % bl_s)
			_out_text(btxt, cx, cy + 46.0, 15 + int(2.0 * bobc), bcol, 1)
			var bax := (cx + 200.0) if beam_dir > 0.0 else (cx - 200.0)
			_out_text(bl_s, bax, cy + 12.0, 36 + int(6.0 * bobc), Color(bcol.r, bcol.g, bcol.b, 0.5 + 0.45 * bobc), 1)
			if beam_dual:
				var bax2 := (cx - 200.0) if beam_dir > 0.0 else (cx + 200.0)
				_out_text(bl_s, bax2, cy + 12.0, 26 + int(4.0 * bobc), Color(bcol.r, bcol.g, bcol.b, 0.22 + 0.2 * bobc), 1)
		else:
			var fall_tw := 99.0
			var near_b := 99.0
			for b in bolts:
				if b.kind == "lob": continue
				if b.get("drop", false):
					if b.kind == "turd":
						fall_tw = minf(fall_tw, (float(b.pos.y) - float(b.y_imp)) / maxf(8.0, -float(b.vel.y)))
				elif float(b.vel.y) < -4.0:
					near_b = minf(near_b, absf(float(b.pos.y) - climb_h) / maxf(4.0, -float(b.vel.y)))
			if climb_atk == "shit" or fall_tw < 0.9:
				_out_text("SHIT STORM!  MOVE OUT OF THE LANE!", cx, cy + 46.0, 16 + int(2.0 * bobc), Color(1.0, 0.72, 0.4, 0.72 + 0.28 * bobc), 1)
			elif climb_atk == "bolts" or climb_atk == "notes" or near_b < 0.95:
				_out_text("DODGE!", cx, cy + 46.0, 16 + int(2.0 * bobc), Color(1.0, 0.85, 0.4, 0.7 + 0.3 * bobc), 1)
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
	# climb hit pulse: thick red screen-edge pulse + brief white flash on impact
	if state == "climb" and climb_hit_pulse > 0.01:
		var hp_a := clampf(climb_hit_pulse, 0.0, 1.0)
		var hp_t := 16.0 + 34.0 * hp_a
		m.draw_rect(Rect2(0, 0, R, hp_t), Color(1.0, 0.12, 0.16, 0.42 * hp_a))
		m.draw_rect(Rect2(0, m.FH - hp_t, R, hp_t), Color(1.0, 0.12, 0.16, 0.42 * hp_a))
		m.draw_rect(Rect2(0, 0, hp_t, m.FH), Color(1.0, 0.12, 0.16, 0.36 * hp_a))
		m.draw_rect(Rect2(R - hp_t, 0, hp_t, m.FH), Color(1.0, 0.12, 0.16, 0.36 * hp_a))
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(1.0, 0.85, 0.85, 0.09 * hp_a))
	# finish flash + SUPER PUNCH shockwave / starburst + confetti
	if state == "fight" and fight_phase == "finish":
		var fh3: float = m.FH
		if fin_t < 0.55:
			m.draw_rect(Rect2(0, 0, R, fh3), Color(1.0, 0.93, 0.97, 0.85 * (1.0 - fin_t / 0.55)))
		if fin_t > 0.10 and fin_t < 1.5:
			var hit_c := Vector2(cx, fh3 * 0.44)
			var fk := clampf((fin_t - 0.10) / 1.4, 0.0, 1.0)
			var fe := 1.0 - (1.0 - fk) * (1.0 - fk)
			# expanding shockwave rings
			for k in 3:
				var rr := lerpf(40.0, R * 0.78, fe) - float(k) * 46.0 * fe
				if rr > 6.0:
					var ra2 := (1.0 - fk) * (0.55 - 0.13 * float(k))
					m.draw_arc(hit_c, rr, 0.0, TAU, 40, Color(1.0, 0.92, 0.55, ra2), 5.0 - float(k))
					m.draw_arc(hit_c, rr * 0.86, 0.0, TAU, 36, Color(1.0, 0.45, 0.75, ra2 * 0.6), 2.5)
			# starburst rays
			for k in 14:
				var fa := TAU * float(k) / 14.0 + 0.22 * fin_t
				var r0 := 26.0 + 80.0 * fe
				var r1 := r0 + (90.0 + 50.0 * sin(float(k) * 2.3)) * (0.4 + 0.6 * fe) * (1.0 - fk * 0.55)
				var rcol := Color(1.0, 0.95, 0.65, (1.0 - fk) * 0.8) if k % 2 == 0 else Color(1.0, 0.55, 0.82, (1.0 - fk) * 0.7)
				m.draw_line(hit_c + Vector2(cos(fa), sin(fa)) * r0, hit_c + Vector2(cos(fa), sin(fa)) * r1, rcol, 4.5 if k % 2 == 0 else 3.0)
			# gold star sparks flying out
			for i in 26:
				var fi3 := float(i)
				var sa2 := TAU * fi3 / 26.0 + 0.4 + fi3 * 0.7
				var sr := lerpf(20.0, R * (0.30 + 0.16 * fposmod(fi3 * 0.37, 1.0)), fe)
				var sp2 := hit_c + Vector2(cos(sa2), sin(sa2)) * sr + Vector2(0, 70.0 * fk * fk)
				var ssz := (3.0 + 2.5 * sin(fi3 * 1.7 + fin_t * 12.0)) * (1.0 - fk * 0.6)
				_ell(sp2, ssz * 1.8, ssz * 0.8, Color(1.0, 0.9, 0.5, (1.0 - fk) * 0.9), fin_t * 3.0 + fi3)
		if confetti_t > 0.0:
			for i in 64:
				var px2 := fposmod(float(i) * 97.3 + t * (44.0 + float(i % 5) * 22.0) + sin(t * 2.0 + float(i)) * 14.0, R + 20.0) - 10.0
				var py2 := fposmod(float(i) * 53.7 + t * (96.0 + float(i % 7) * 30.0), 400.0) - 20.0
				var ccol: Color = [C_PINK, C_CYAN, C_YEL, C_GRN, Color("ffffff")][i % 5]
				_ell(Vector2(px2, py2), 4.5 + float(i % 3), 2.4, Color(ccol.r, ccol.g, ccol.b, 0.9), t * (2.0 + float(i % 4)) + float(i))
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
	_tbtn(Rect2(14, 296, 58, 54), "", C_CYAN, hold_left, "left")
	_tbtn(Rect2(80, 296, 58, 54), "", C_CYAN, hold_right, "right")
	_tbtn(Rect2(624, 288, 70, 62), "CLIMB", C_YEL, hold_climb or absf(climb_vel) > 0.2, "up", 10)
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
	if combo >= 2:
		var ca := clampf(combo_t / 0.4, 0.0, 1.0)
		_out_text("COMBO x%d" % combo, cx, 54.0, 13, Color(1.0, 0.9, 0.35, ca), 1)
	# --- right info box (climb % / cage amps / duel)
	var rb := Rect2(cx + 138.0, 5.0, 72.0, 34.0)
	m.draw_rect(rb, Color(0.03, 0.04, 0.11, 0.78))
	m.draw_rect(rb, Color(1, 1, 1, 0.22), false, 1.0)
	if state == "climb":
		_out_text("CLIMB", cx + 174.0, 17.0, 8, Color(0.7, 0.75, 0.9), 1)
		_out_text("%d%%" % int(round(100.0 * clampf((climb_h - CLIMB_Y0) / (CLIMB_Y1 - CLIMB_Y0), 0.0, 1.0))), cx + 174.0, 34.0, 14, Color("9fe8ff"), 1)
		# --- 238 m altitude ruler under the Jeff plaque: fill, neon-band ticks, duet diamonds, milestone pips, Jeff + player markers
		var rx := cx - 132.0
		var rw := 264.0
		var ry := 49.0
		var rh := 7.0
		var rtot := CLIMB_Y1 - CLIMB_Y0
		m.draw_rect(Rect2(rx, ry, rw, rh), Color(0.03, 0.04, 0.11, 0.82))
		m.draw_rect(Rect2(rx, ry, rw, rh), Color(1, 1, 1, 0.22), false, 1.0)
		var rfrac := clampf((climb_h - CLIMB_Y0) / rtot, 0.0, 1.0)
		var rcol: Color = [Color("5fe6ff"), Color("ffe066"), Color("ff7ab8")][clampi(climb_stage, 0, 2)]
		m.draw_rect(Rect2(rx + 1.0, ry + 1.0, (rw - 2.0) * rfrac, rh - 2.0), rcol)
		for k in CLIMB_BANDS:
			var tx := rx + rw * (CLIMB_BAND_Y + CLIMB_BAND_DY * float(k) - CLIMB_Y0) / rtot
			var blit: bool = k < climb_band_i
			m.draw_line(Vector2(tx, ry - 2.0), Vector2(tx, ry + rh + 2.0), Color(1, 1, 1, 0.6 if blit else 0.26), 1.0)
		for dh in DUET_H:
			var dx := rx + rw * (float(dh) - CLIMB_Y0) / rtot
			var dlit: bool = climb_h >= float(dh)
			m.draw_colored_polygon(PackedVector2Array([Vector2(dx, ry - 7.0), Vector2(dx + 4.0, ry - 3.0), Vector2(dx, ry + 1.0), Vector2(dx - 4.0, ry - 3.0)]), Color(0.35, 0.95, 1.0, 0.95) if dlit else Color(0.7, 0.75, 0.9, 0.55))
		for k in CLIMB_MILESTONES.size():
			var mx := rx + rw * (float(CLIMB_MILESTONES[k][0]) - CLIMB_Y0) / rtot
			var mlit: bool = k < climb_mile
			m.draw_circle(Vector2(mx, ry + rh + 5.0), 2.2, Color(1.0, 0.85, 0.3, 0.95) if mlit else Color(1, 1, 1, 0.25))
		var jx := rx + rw - 2.0
		m.draw_colored_polygon(PackedVector2Array([Vector2(jx, ry + rh + 1.0), Vector2(jx - 5.0, ry + rh + 8.0), Vector2(jx + 5.0, ry + rh + 8.0)]), Color(1.0, 0.42, 0.7, 0.95))
		var pxh := rx + rw * rfrac
		m.draw_colored_polygon(PackedVector2Array([Vector2(pxh, ry - 2.0), Vector2(pxh - 4.0, ry - 10.0), Vector2(pxh + 4.0, ry - 10.0)]), Color(1, 1, 1, 0.95))
		_out_text("%.1f m" % climb_h, rx + 2.0, ry + rh + 19.0, 9, Color(0.85, 0.92, 1.0, 0.85), 0)
		_out_text("JEFF ▼", rx + rw - 12.0, ry + rh + 19.0, 8, Color(1.0, 0.62, 0.82, 0.9), 1)
		if climb_band_pulse > 0.01:
			m.draw_rect(Rect2(rx - 2.0, ry - 2.0, rw + 4.0, rh + 4.0), Color(1, 1, 1, 0.7 * climb_band_pulse), false, 1.5)
	elif cage_on:
		_out_text("AMPS", cx + 174.0, 17.0, 8, Color(0.7, 0.75, 0.9), 1)
		for i in amps.size():
			var pc := Vector2(cx + 156.0 + float(i) * 18.0, 28.0)
			m.draw_circle(pc, 5.5, Color(1, 1, 1, 0.14))
			if amps[i].alive:
				var frac := clampf(float(amps[i].hp) / 5.0, 0.0, 1.0)
				m.draw_arc(pc, 5.5, -PI * 0.5, -PI * 0.5 + TAU * frac, 16, C_PINK, 3.0)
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
	elif fight_phase != "finish":
		_draw_touch_fight(R)
		# OIL gauge above the right buttons
		m.draw_rect(Rect2(636.0, 222.0, 124.0, 20.0), Color(0.03, 0.04, 0.11, 0.78))
		m.draw_rect(Rect2(638.0, 232.0, 120.0 * clampf(oil / 100.0, 0.0, 1.0), 7.0), Color(0.35, 0.85, 1.0) if oil > DASH_OIL else Color(1.0, 0.6, 0.3))
		_out_text("OIL", 642.0, 231.0, 9, Color(1, 1, 1, 0.95), 0)
	# --- controls hint (first seconds); two short lines centred between the button clusters so it never
	#     crosses the DASH/GUARD/FIRE or CLIMB buttons
	if hint_t > 0.0 and not duet_active and fight_phase != "finish":
		var ha2 := clampf(hint_t / 1.0, 0.0, 1.0) * 0.9
		var hl1 := "A/D or ◀ ▶: circle  ·  W / SPACE or ▲ hold: rise  ·  S: drop fast" if state == "climb" else "A/D or ◀ ▶: strafe  ·  SPACE or DASH: dash  ·  Q or GUARD: block"
		var hl2 := "dodge Jeff's notes, shit storm and spotlight beams  ·  E or SING: duet" if state == "climb" else "click / F / FIRE: shoot  ·  E or SING: duet"
		# dark backing plate behind both hint lines so they stay readable over the bright seat pod / pillar
		var fnt_h: Font = ThemeDB.fallback_font
		var hw1: float = fnt_h.get_string_size(hl1, HORIZONTAL_ALIGNMENT_LEFT, -1, 10).x
		var hw2: float = fnt_h.get_string_size(hl2, HORIZONTAL_ALIGNMENT_LEFT, -1, 10).x
		var hw: float = maxf(hw1, hw2)
		var hbg: float = clampf(hint_t / 1.0, 0.0, 1.0)
		m.draw_rect(Rect2(cx - hw * 0.5 - 10.0, 254.0, hw + 20.0, 34.0), Color(0.02, 0.02, 0.06, 0.68 * hbg))
		_out_text(hl1, cx, 268.0, 10, Color(1, 1, 1, ha2), 1)
		_out_text(hl2, cx, 282.0, 10, Color(1, 1, 1, ha2), 1)

func hud_hidden() -> bool:
	return state == "intro" and not finished

# ---------------------------------------------------------------- lifecycle
func set_viewports_frozen(on: bool) -> void:
	_frozen = on
	_intro_wall_last = Time.get_ticks_usec()
	_intro_win_wall = 0.0
	_intro_win_raw = 0.0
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
		_climb_haze()
		duet_h = DUET_H.duplicate()
		duet_i = 0
		while duet_i < 3 and float(duet_h[duet_i]) < climb_h + 1.5:
			duet_i += 1
		th = 0.0; aim_yaw = 0.0; aim_pitch = 0.0
		_flash_v = 0.0; hint_t = 0.0
		climb_atk = ""; climb_atk_cd = 1.2; climb_atk_i = 0; _climb_seq_stage = -1; _sweep_alt = 1.0; climb_stage = 0; climb_mercy = 0.0
		climb_band_i = clampi(int(floor((climb_h - CLIMB_BAND_Y) / CLIMB_BAND_DY)) + 1, 0, CLIMB_BANDS); climb_mile = 0
		while climb_mile < CLIMB_MILESTONES.size() and climb_h >= float(CLIMB_MILESTONES[climb_mile][0]): climb_mile += 1
		climb_band_pulse = 0.0; climb_flash = 0.0; climb_kick = 0.0; climb_hit_pulse = 0.0; _climb_tell_t = 0.0
		climb_atk_hit = false; _climb_clean_pending = false; volley_t = 0.0; volley_armed = false
		_beam_off(); _clear_bolts(); _bot_down = false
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
	return "anims=%d new=%s suit=%d(%s) aud[%s,%s,%s] duets=%d caps=%d state=%s phase=%s t=%.2f intro=%.2f climb=%.1f jeff=%.0f armor=%.1f atks=%s clean=%d hits=%d" % [
		(jap.get_animation_list().size() if jap else 0), str(["pillar_point", "pillar_beckon", "pillar_clap_sing", "pillar_cast", "pillar_throw", "pillar_stagger", "pillar_defeat", "pillar_shit"].filter(func(x): return _jhas(x))),
		suit_parts.size(), ("glb" if _find_named(suit, "thruster_foot_L") != null else "placeholder"), ("ok" if intro_p.stream else "none"), ("ok" if loop_p.stream else "none"), ("%d" % duets.size()), duets.size(), intro_caps.size(), state, phase, t, intro_t, climb_h, jeff_hp, m.hp, str(climb_atk_counts), climb_clean_n, hits_taken] + " miles=%d bands=%d suit_on=%s suit_pm=%d suit_vis=%s" % [climb_mile, climb_band_n, str(_suit_online()), (suit.process_mode if suit != null and is_instance_valid(suit) else -1), str(suit.visible if suit != null and is_instance_valid(suit) else false)]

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

func _bot_climb_dir() -> float:
	# note-wall volley: run to the safe gap and hold it (P-controller on the azimuth)
	if volley_armed or volley_t > 0.0:
		var gd := wrapf(volley_gap - th, -PI, PI)
		var v_des := clampf(gd / 0.2, -1.0, 1.0) * CIRCLE_SPD
		var ve := v_des - circle_vel
		if ve > 0.1: return 1.0
		if ve < -0.1: return -1.0
		return 0.0
	# otherwise pick the circle direction (or hold still) with the least predicted damage over the next ~2.6 s
	var p_neg := _bot_climb_pen(-1.0)
	var p_zero := _bot_climb_pen(0.0)
	var p_pos := _bot_climb_pen(1.0)
	if p_zero <= 0.001:
		_bot_dir = 0.0
		return 0.0
	var neg_ok: bool = p_neg <= 0.001
	var pos_ok: bool = p_pos <= 0.001
	if neg_ok and not pos_ok:
		_bot_dir = -1.0
		return -1.0
	if pos_ok and not neg_ok:
		_bot_dir = 1.0
		return 1.0
	if neg_ok and pos_ok:
		if _bot_dir == 0.0: _bot_dir = 1.0
		return _bot_dir
	# both directions get hit: least damage, keep the current direction on ties
	if _bot_dir < 0.0 and p_neg <= p_pos + 0.5: return -1.0
	if _bot_dir > 0.0 and p_pos <= p_neg + 0.5: return 1.0
	_bot_dir = 1.0 if p_pos < p_neg else -1.0
	return _bot_dir

func _bot_bolt_hits(b: Dictionary, traj: Array, step: float) -> bool:
	# climb notes hit on horizontal radius + vertical window around the eye; solve when the fast bolt is inside that window
	# (0.06 s samples would skip a 200 m/s bolt) and check the horizontal distance there
	var steps: int = traj.size()
	var t_lim := float(steps) * step
	var s0: float = float(b.pos.y) - climb_h
	var sv: float = float(b.vel.y) - CLIMB_SPD
	var t0 := 0.0
	var t1 := t_lim
	if absf(sv) > 0.01:
		var tc := -s0 / sv
		var half := 3.3 / absf(sv)
		t0 = maxf(0.0, tc - half)
		t1 = minf(t_lim, tc + half)
		if t1 < t0 or tc > t_lim + 0.4: return false
	elif absf(s0) > 3.4:
		return false
	for k in steps:
		var tt := float(k + 1) * step
		if tt < t0 - step * 0.5 or tt > t1 + step * 0.5: continue
		var af: float = float(traj[k])
		var dx: float = float(b.pos.x) + float(b.vel.x) * tt - sin(af) * ORBIT_R
		var dz: float = float(b.pos.z) + float(b.vel.z) * tt - cos(af) * ORBIT_R
		if dx * dx + dz * dz < 1.9 * 1.9: return true
	return false

func _bot_climb_pen(dir: float) -> float:
	var steps := 44
	var step := 0.06
	var v_tgt := dir * CIRCLE_SPD
	var vv := circle_vel
	var a_sim := th
	var traj: Array = []
	var pys: Array = []
	var pen := 0.0
	for k in range(1, steps + 1):
		for s in 3:
			var ds := step / 3.0
			vv = lerpf(vv, v_tgt, 1.0 - pow(0.02, ds))
			a_sim = wrapf(a_sim + vv * ds, -PI, PI)
		traj.append(a_sim)
		var tau := float(k) * step
		pys.append(climb_h + climb_vel * minf(tau, 0.25) + CLIMB_SPD * maxf(0.0, tau - 0.25))
		if beam_on and beam_t + tau <= beam_len:
			var bspd: float = CLIMB_BEAM_SPD2 if beam_dual else CLIMB_BEAM_SPD
			var ba := absf(wrapf(beam_ang + beam_dir * bspd * tau - a_sim, -PI, PI))
			if beam_dual:
				ba = minf(ba, absf(wrapf(beam_ang + PI + beam_dir * bspd * tau - a_sim, -PI, PI)))
			if ba < 0.17:
				pen += 80.0 + (2.6 - tau) * 30.0
	for b in bolts:
		if b.kind == "lob": continue
		if b.get("drop", false):
			var fall_spd: float = maxf(8.0, -float(b.vel.y))
			var t_imp: float = (float(b.pos.y) - float(b.y_imp)) / fall_spd
			if t_imp < 0.0 or t_imp > float(steps) * step: continue
			var idx: int = clampi(int(round(t_imp / step)) - 1, 0, steps - 1)
			var da := absf(wrapf(float(b.ang) - float(traj[idx]), -PI, PI))
			if da < 0.3 and absf(float(pys[idx]) - float(b.y_imp)) < 3.8:
				pen += 80.0 + (2.6 - float(t_imp)) * 40.0
		elif _bot_bolt_hits(b, traj, step):
			pen += 90.0
	return pen

func bot_step(dt: float) -> void:
	_bot_t += dt
	if state == "intro":
		if qa_bot_skip and intro_t > 2.2: _skip_intro()
		return
	if state == "climb":
		# climbing + dodging only (no firing): circle out of beams / drops / bolts, drop under the twin sweep, run to the note-wall gap
		var dir := 0.0 if _qa_bot_nodge else _bot_climb_dir()
		var desc := false   # beams track the player's height now: circle WITH them instead of dropping under
		_bot_down = false
		hold_climb = true
		hold_left = dir < 0.0
		hold_right = dir > 0.0
		hold_fire = false; hold_guard = false
		hold_other = hold_left or hold_right or hold_climb
		if qa_dbg:
			_bot_dbg_t -= dt
			if _bot_dbg_t <= 0.0:
				_bot_dbg_t = 2.0
				print("pillar: bot climb t=%.2f h=%.1f th=%.2f dir=%d desc=%s cvel=%.2f" % [t, climb_h, th, int(dir), str(desc), circle_vel])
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
