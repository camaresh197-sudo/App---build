extends Resource
# One strike: what it does to whoever it catches. The .tres files in attacks/ are these; change the numbers in the Inspector.
@export var damage := 0.0
@export var base_knockback := 0.0
@export var knockback_growth := 0.0
@export_range(-180.0, 180.0) var launch_angle := 0.0      # 0 = straight ahead, 90 = up, below 0 = downward
@export var radius := 0.0                                   # metres round the striking part
@export var bone := ""                                    # which part strikes: LH RH LF RF RK PE
@export var id := 0                                         # hits sharing an id land only once per move between them
@export_enum("l", "m", "h") var effect := "m"
@export var either_side := false                            # launches him away, whichever side he is on
@export var meteor := false                               # a downward smash the victim can jump out of; without it a downward hit is a spike
@export var min_stun := 0.0                                 # never less stun than this: the jabs hold him until the next one
@export var sweet := false                                  # the clean early hit of an aerial (not its late/sour hit): lets an airborne attacker drift through during hitlag
@export var shield_stun := 0.0                              # frames the victim is stuck on their shield: 0 = the Melee formula from the damage dealt

var at := Vector2.ZERO                                      # where it met him, filled in as it lands
var how := ""                                               # and how: "back", "goo", "slip"

# the hits of one move: attacks/<who>/<move>.tres, or <move>_1.tres, _2... when it has several
static func of(who: String, move: String) -> Array:
	var dir := "res://scripts/fight/attacks/%s/%s" % [who, move]
	if ResourceLoader.exists(dir + ".tres"): return [load(dir + ".tres")]
	var out := []
	while ResourceLoader.exists("%s_%d.tres" % [dir, out.size() + 1]): out.append(load("%s_%d.tres" % [dir, out.size() + 1]))
	if out.is_empty() and who != "shared" and move in ["getupatk", "ledgeatk"]: return of("shared", move)
	if out.is_empty() and who == "cannon": return of("mama", move)      # her body and moves: only the baby blast is its own
	return out
