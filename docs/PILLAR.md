# The Pillar of Jeff (v57) — first-person robot-suit boss level

Map node `a3_4b` ("THE PILLAR OF JEFF", `"pillar": true`), right after the `a3_4` boss duet and before `a3_5`.
Level script: `godot/hula/scripts/pillar.gd` (extends Node; owned by `main.gd`'s `boss` slot like `boss.gd`/`anthem.gd`).
Quick start: `godot --path godot/hula -- --pillar` (or via the map: The Reckoning → THE PILLAR OF JEFF → RIDE!).

## What it is

First-person boss fight vs **GIANT ROBOT JEFF** as the hero's robot suit (**STEEL SUIT**, the Hula Vaquero hero as a chunky
super-robot, `art/robot_suit.glb`), set inside the **Jeff & Patrick song hall** reused as the Pillar stadium (`scripts/boss_hall.gd` in `pillar_mode`; the open `art/pillar_arena.glb` stadium is no longer loaded).

### Opening cutscene (150.57 s = 3— the v1 50 s; skippable) — flow: pillar rises — Jeff up — Jeff grows into a robot — HERO TRANSFORMS (big emphasis) — gameplay

Rendered live in the level's own SubViewport. The whole song is 20 % slower (134.4 BPM, beat 0.4464 s, 8-bar section 14.2857 s).
**Voices (rev 4):** Jeff's lines (Act 1, S1-S3, S4/S9 "GO!" hooks) are SoulX-Singer Jeff; every **hero** line (S5-S8 + the last S9 card) is
the hero SUIT's robot voice (Piper ryan-high + ring-mod, same as the suit barks/duet answers) — first-person hero lines are never in
Jeff's voice. Both hero choruses (S6, S8) are **4 caption lines** each ("Suit up, suit up, here we come!" / "My cock throbbing, feel it
squirt!" / "I'm so hard, not for this idol!" / "Redline ready, watch me run!" and "I'm the best — yes, I'm coming for Jeff!" /
"Ten feet tall? I'm not impressed!" / "One tall pillar, one giant step!" / "Redline rocket, take the crown!"). The old "PILLAR PUNCH"
line is retired: S7 line 2 is **"Power to the max — REDLINE ROCKET!"**, S9 card 3 is **"GO! GO! GO! — REDLINE ROCKET!"** (suit voice,
rocket hits), and the gameplay barks/duet 4 also say REDLINE ROCKET.
`data/data_pillar_audio.json` drives it: `intro.marks` (rise_start 1.5, rise_end 8.8, lights_on 9.2, getup 11.6, sing_line 14.6,
sing_end 20.4, fog 20.6, drop 22.0, s1 22.0, s2 36.2857, s3 50.5714, s4 64.8571, s5 79.1429, s6 93.4286, s7 107.7143, s8 122.0,
s9 136.2857, end 150.5714) and `intro.captions` (**28 cards**: 26 from the JSON + 2 grey narrator cards added by the level; caption
panels are tinted per voice: Jeff pink, SUIT cyan with a SUIT tag, narrator grey).

**Presentation (v6):** dusk sky dressing = 84 twinkling 3D stars + a ringed planet (hidden in the black void shots and in gameplay);
**selective bloom** (`_glow_set`: glow ADDITIVE + ACES tonemap) is switched on only for the hero shots — S4b energy core (0.5),
S5 assembly (0.42), S6/S7/S8/S9a (sunburst/hero 1.0+line/beat pops, whip cuts 0.5, REDLINE dash 0.9-1.65, chase 0.55) — and is off
in every gameplay frame. S6 and S8 4-line choruses each have 4 distinct pose pairs (`CHORUS_S6` / `CHORUS_S8` from POSE_HERO,
POSE_HERO2, POSE_DOUBLE, POSE_SKY), per-line camera moves, sunburst spin-kick/pulse and a light-ring/sparkle pop on every caption
line; big GO/REDLINE cards sit on dark backing panels. S7 REDLINE ROCKET = dash flash (not a white-out) with twin 4-layer thruster
flame cones + exhaust streak + red/orange speed streaks; S2 gets a 0.55 s wind-up snap before the first armour pop and a cyan
eruption hoop on the final stage; S9b pushes in lower with sweeping 2D stage beams and a rising rematch strobe.

| Time (s) | Beat | What you see |
|---|---|---|
| 0.0–22.0 | **Act 1 — the pillar rises through the hall roof / Jeff is alive** | Enclosed duet-hall stadium: steep horseshoe stands full of fans, walls, roof trusses + a breakable roof cap (lamp-bead ring) over the centre. 0–1.5 s: wide empty-hall shot from the upper tier (roof cap intact, pillar hidden at `RISE_DROP = -56`, nothing peeks over the pit). 1.5–8.8 s: the pillar rises in **one smooth continuous push** (C2 smootherstep, no stepped bursts; steady stream of shockwave rings, rock debris, dust columns, glowing base cracks, rumble + camera shake); at `ROOF_BREAK_RU` 0.78 (≈6.1 s) the stage **punches through the roof cap** — cap hidden, 34 roof shards burst/rain down, dust puffs at the hole, shockwave ring, flash + strong shake, a dusk light shaft pours through the torn hole and the ragged truss rim/roof stays open. Lamps come on (9.2 s) and the camera arcs up through the hole to the stage front: **Jeff lies face-down/hunched in the end pose of `duo_punch`** (how Patrick's groin punch left him, held frozen), then rewinds the clip to push himself up (11.6–13.1 s), points and sings **"I'm not dead mother fucker. I'm gayest of all!"** (14.6–20.4 s); green fog 20.6–22.0 s. |
| 22.0–36.3 | **S1 Jeff verse #1** | Normal-size Jeff alive on the stage: wide clap-sing — close-up point — low-angle beckon ("Jeff is gay, so gay — I'm the king of the show!" / "Gayness trumps all, I'm a fucking show!"). Hero not on stage; the backup dancers pop in at the drop. |
| 36.3–50.6 | **S2 Jeff reprise — GIANT ROBOT JEFF** | "Gayness is the best trait of all!" / "I am the king — and I'm ten feet tall!" — from —41.7 s his mech armour **slams on group by group** (5 stages): each group pops in with an overshoot bounce (scale 0.2–1.18–1), spin/offset, flash, shockwave ring, sparks, "CLANK!" popups, camera kick/FOV/roll; his scale swells 1.55 — 2.6 and he flexes. **No hero suit on screen.** |
| 50.6–64.9 | **S3 Giant Robot Jeff taunts** | 4 crude tower-taunt cards (4 set-ups: low-angle cast, close arc around heart core/fists, wide from the arena floor showing stadium + seat pod + pillar, dramatic 3/4). |
| 64.9–79.1 | **S4 Hero transformation begins — the suit is NOT shown yet** | 3.5 s: the **seat pod** on the arena floor wakes up (front 3/4 shot) — 4.9 s: black void + green fog with only a glowing energy core / visor slit + heart ember (no suit mesh — the hero is still pure energy) — 5.9 s: an energy **comet streak** dives down the neon energy-ring tunnel toward the arena (arena floor & hazard pit clearly visible below). This is the first time the suit appears as parts, in S5. |
| 79.1–93.4 | **S5 Assembly (fly-in slam)** | Black-spotlight void: torso — core/beads — backpack/thrusters (flies in from behind, pack view) — head/visor/crest (close-up) — arms/forearms (orbit). Every newly revealed part **flies/slides in from off-screen with spin and an overshoot bounce into its exact rest pose**, with clank, flash, spark burst, shockwave ring, shake and a per-step camera push/swoop. |
| 93.4–107.7 | **S6 Suit up — spin — SUNBURST REVEAL** | Fists then legs/boots fly in and slam on (steps 5-6: fist close-up, low-angle leg rise with the same fly-in/settle FX) — full suit spins like a top — flash — hero pose on the **layered sunburst set** (`art/pillar_sunburst.glb`: 3 ray families, coral/gold discs, halo rings, bead ring, stars, clouds, pedestal; 3D + 2D glow/sparkles/petals) with the 4-line chorus. |
| 107.7–122.0 | **S7 Whip cuts — REDLINE ROCKET** | 16 colour-bar whip cuts (face, chest core, fist, boot, back/thrusters, wide) — wind-up — **REDLINE ROCKET** lunge with red/orange streak overlays, boost/whoosh sfx, roll, flash, shake and the "REDLINE ROCKET!" banner. |
| 122.0–136.3 | **S8 Grand sunburst hero pose** | 4-line chorus (see above) — slow push on the sunburst set, arm pumps on the bars, petals, confetti sparks; at the end the suit launches upward. |
| 136.3–150.6 | **S9 Finale — gameplay** | 7 s: chase-cam behind the suit **rocketing up around the pillar** (thruster dive pose, speed streaks, arena below) — cut: **Giant Robot Jeff looms on the stage** (low-angle cast / beckon / point) — "GO! GO! GO! — REDLINE ROCKET!" — white flash — gameplay. Every `_void(true)` shot hides the sun disc, pillar, stage, Jeff, seat and beams (no yellow orb / arena leaks in the black shots). |

### Gameplay

2. **Climb ("stage lift")** — you start seated in the ride seat: the parked seat pod lifts off at the pillar base and circles the
   41 m pillar at r = 17.5 m (**about a minute to the top**: A/D or ◀ ▶ circle; hold W/Space/▲ to rise at 0.65 m/s = ~60 s, S/↓ descend).
   **The top is hidden at first**: a warm golden sunset haze (`CLIMB_FOG_TOP` 0.052, depth fog + sky blend, `_climb_haze()`) swallows
   the stage, Jeff, the sign and the upper pillar from the base; it thins smoothly as you rise and is fully gone at 21 m (57% = 25 m
   is crisp) — the shooting reticle/lock-on brackets appear only in the duel; the haze is cleared on `_enter_fight()`.
   Giant Robot Jeff roams the stage lip tracking you around the rim. **The climb is climbing + dodging only — no shooting and no
   shoot-stagger** (reticle/FIRE button/firing are off until the duel; Jeff staggers only from duets / cage break). Scripted attack
   order in 3 phases by height (`CLIMB_SEQ`): **<15 m** `shit, bolts, notes, sweep` · **15–30 m** `sweep, volley, shit, notes,
   twin_sweep, bolts` · **30–41 m** `twin_sweep, shit, volley, notes, sweep, bolts` (shorter windups each phase; note-fan flight
   time normalised to 1.2/1.1/1.0 s so it stays dodgeable near the top; ~10 releases in 60 s, release→release cadence ~4.5–5.3 s,
   beams restart ~1.2 s after they end and duets re-arm within ~1.8 s, first SHIT STORM ~3.8 s in, more at ~23 m and ~36 m, last
   release ~3–4 s before the top). Attacks: **SHIT STORM!** (`pillar_shit` + `shit_call` + `fart`, amber screen flash, brown turd
   drops with amber warning columns / dark-outlined rings + splat overlay; 1 wave in phase 0, 2 live-aimed waves in phases 1–2 —
   wave 2 re-farts, re-flashes and banners "SHIT STORM! WAVE 2!"), **note bolts** (lead-aimed fan), **note rain** (3–4 ring-marked
   drops), **NOTE WALL** (ring volley from the pillar with one safe gap: HUD "DODGE ◀/▶" + big arrow + green SAFE GAP ring +
   bottom compass strip "L · you · GAP · R"), **SPOTLIGHT SWEEP** (pink beam) and **TWIN SWEEP** (pink + cyan beams 180° apart) —
   big pulsing HUD arrow + "CIRCLE ▶/◀ or S ▼ DROP" (beams start 1.35 rad behind and outrun at 1.15 > 0.9/0.82 rad/s) or hold S
   to drop 1.8 m under the beam band. Readability in the haze: amber lane columns + outlined rings on drops, "◀◀ / ▶▶ / ▼" lane
   arrows from the reticle for the nearest falling drop, "SHIT STORM! MOVE OUT OF THE RINGS!" / "DODGE!" prompts, thick red
   screen-edge pulse + white flash on a hit (11–12 dmg, 0.7 s mercy window), clean dodges pop "NICE DODGE! +60".
   **Ascent feel**: crossing the 9 neon shaft bands (y = 6, 10, …, 38) pulses the HUD ruler + a light line sweeps up the screen
   with a low clank/servo tick; milestones at 12.5/21/30/38.8 m banner "25% — HEATING UP!" (+150), "50% — HALFWAY!" (+250),
   "75% — FINAL RUSH!" (+350), "93% — ALMOST THERE!" (+400); the top HUD has a 41 m altitude ruler under the Jeff plaque (stage-
   coloured fill, band ticks, duet diamonds, milestone pips, player cursor + "x m" readout, pink Jeff marker at the top);
   `_play_draw` adds faint sweeping searchlight wedges, wind streaks that grow with speed/stage, and `_climb_cam` gets a small
   lateral/roll/fov kick on attack releases, band crossings and hits; the lift opens with "STAGE LIFT RISING!" then
   "DODGE! DON'T GET HIT — REACH THE TOP!". Three **DUETS** at 14/24/34 m (~18 s / 33 s / 48 s): karaoke card + SING button;
   answer in time for PERFECT/NICE HARMONY (heal +8, score, 1.8 s stagger); a missed duet retries 4 m higher. Reaching the top
   leaps you out onto the centre stage.
   **Night-sky / lift visuals** (cheap 2D overlay + 5 lazily built neon tori under `world`): 52 twinkling stars that come out as
   the haze thins, a ringed planet, slow drifting cloud bands, twinkling far LED strips, an altitude wash (cool violet low, warm
   gold high), passing floor-light bars + heat-haze shimmer near the bottom, thruster sparkles at the seat-pod corners, and 5
   pulsing energy rings scrolling up the pillar (`_ensure_climb_fx` / `_climb_fx_tick`).

### Backup dancers (anime pop-idol troupe)

- **8 random low-poly, low-res dancers** on the centre stage flanks around Jeff (`_build_dancers` / `_dancer_build` / `_dance_tick`,
  parented under `stage_grp` so they rise with the stage and stay hidden in the black-void shots). Flank arcs 1.30–2.04 rad left
  and right, r 5.75–7.5 m — the front cone stays clear of Jeff, the duel camera arc and the amps/speakers.
- **Random each run** (`PILLAR_SEED=N` for a repeatable set): skin tone, dyed hair, top/bottoms/boots/accessory colours (camp palette
  + skin/harness shirtless option), husky vs slim build, height 0.9–1.1, mustache, lips, shutter shades, hat (none / sombrero /
  cap / party cone / leather cap / headband+bow), and a glowing **penlight** in one hand on ~72% of them (unshaded neon stick).
- **Dance to the beat (134.4 BPM, `BEAT2`)**: intro beat = `(intro_t − mk_drop) / BEAT2` (they pop in at the drop 22.0 s; hidden
  before it), gameplay beat = `loop_t` since `_loop_start()` (reset on each loop wrap, 16 bars). 10 styles → 8 picked per show:
  step-touch + side raise, overhead clap + hip pop, disco point (Saturday-night fever), vogue arm frames, twerk (turned round,
  double-time booty bounce), running man, shimmy + jazz hands, the robot, **idol frame-face** (hand beside the eye, hip out,
  back-leg flick) and **heart hands** (overhead heart pushed on the beat). Every move uses beat-snapped envelopes (`pulse`, `up`, `sgn`,
  `quad`) so feet/arms land on the 1/3 and 2/4.
- **Formation regrid every 8 bars** (32 beats): front/back rows swap (`pa` → `pb`) with a 3-beat smoothstep slide; every dancer
  faces the audience angled ~24° toward Jeff.
- Idol-trope brief: frame-face + back-leg flick, heart hands, member-colour penlights, V/row formations regridded every 8 bars,
  "centre" Jeff flanked by the unit (sources: Wotagei, Japanese idol, TV Tropes IdolGenre/IdolSinger, Love Live!, Idolmaster,
  Uma Musume, Zombie Land Saga, Macross Delta, PriPara).
3. **Center stage duel** — camera on the stage (r = 8.4 m, 3/4 front arc, Jeff drifting on a 1.25 m sway):
   A/D or ◀ ▶ strafe, SPACE/SHIFT or DASH (3.8 m, 0.36 s i-frames, 22 oil), Q or GUARD (16 oil/s, ×0.22), click/F/FIRE (22 dmg, 0.28 s,
   ×1.5 on staggered Jeff, +combo score), E/tap/SING: duet. **No timer** — only armour 0 loses (main's HP bar, 100).
   Jeff HP 2000 (7-seg plaque) + COMBO counter. Moves: **rings** (3 lead-aimed orbs — "DODGE!" prompt when one is close), **LASER LOCK!**
   (warn "MOVE!" → lock "LOCKED — DODGE!" → fire), **SHIT STORM!** (3 lobbed turds), **BASS DROP! GUARD!** (twerk → shockwave with
   shrinking guard ring + "GUARD! [Q] or DASH" prompt; guard/dash or −16). At 1300 HP: **SOUND CAGE!** — pink cage + 3 amps (5 hits each,
   ring-pip HUD meters); break all → −150, stagger, +500. At ≤850: **duet 4** (−220 + stagger on answer). At 0: **SUPER PUNCH!!!**
   (camera lunge, flash, confetti, `pillar_defeat` sitting KO) → `main._finish(true)`. Stars from armour (3 at ≥70, 2 at ≥40).
   Duel ambience: two beat-synced 3D stage rings breathing on `loop_t`/`BEAT2` (`_ensure_fight_fx` / `_fight_fx_tick`), a faint
   rotating 2D stage-spotlight cross, warm beat bloom + stage-rim arcs, a pink SOUND CAGE frame pulse, and a SUPER PUNCH shockwave
   ring / starburst + double confetti burst.

## Controls

| Action | Desktop | Touch |
|---|---|---|
| Circle / strafe | A/D or ←/→ | ◀ ▶ buttons (hold) |
| Rise / descend (climb) | hold W / ↑ / SPACE; S / ↓ down | hold ▲ CLIMB; (no down button) |
| Fire (duel only) | click, hold LMB, or F | tap anywhere or hold FIRE (not shown in climb) |
| Aim / look | RMB-drag | drag outside the buttons |
| Dash (fight) | SPACE or SHIFT | DASH button |
| Guard (fight) | hold Q | hold GUARD |
| Duet answer | E (or click) | SING button (or tap) |
| Skip intro | SPACE / ENTER / click | SKIP button (top right) |
| Pause | ESC / P | main's pause button (not shown during the intro) |

`main.gd`: `handle_touch` hook in `_input` (hold zones), `hud_hidden()` hides main's HP/SCORE HUD during the intro, `--pillar` flag,
`PILLAR_*` env aliases, `data_map` node `a3_4b`, `map.gd` label, `sound.gd` SFX_LVL + gap entries.

## Audio (`data/data_pillar_audio.json`, `audio/pillar/`, `audio/sfx_*.ogg`)

- `pillar_intro.ogg` — 150.5714 s, 134.4 BPM (the 168 BPM song slowed 20 %), vocal-forward mix at RMS ≈ −19 dBFS, peak 0.82
  (bed auto-balanced to +5.5 dB under the vocal; thinner/calmer than v1 because the first mix was overwhelming).
  Act 1: wind, rising machinery rumble 1.5–8.8, settling thud, light flicker, pad, JEFF sings "I'm not dead mother fucker. I'm gayest of all!"
  14.6–20.4, riser, drop 22.0. Sections s1–s9 in the table order (s1 = Jeff verse, s2 = reprise + "ten feet tall", s3 = 4 new crude
  tower taunts, s4 = GO hook, s5–s8 hero verses, s9 = finale hook "GO! GO! GO!" ×2 + "GO! GO! GO! — REDLINE ROCKET!" + crash).
  **Voices:** Jeff's lines (Act 1, S1-S3, GO hooks, taunts, duet calls) are SoulX-Singer Jeff; hero lines (S5-S8 + last S9 card) and the suit barks/duet answers are the robot-vocoder SUIT voice (Piper ryan-high + ring-mod).
- `pillar_fight_loop.ogg` — 134.4 BPM, 16 bars, 28.5714 s (1,260,000 samples), seamless, quiet background bed (RMS ≈ −21.4 dBFS).
- `jeff_vox` (13, all SoulX Jeff, crude/vulgar/gay-bragging): `taunt_1..12` + `shit_call`. Duet calls (Jeff) + suit answers (vocoder).
- SFX: `suitup`, `charge`, `punchfire`, `clank`, `servo`, `boost`, `spark`, `bonk`, `block`, `alarm` (+ reused `fart`, `plop`, `splat`,
  `thud`, `whoosh`, `power`). In-level levels: intro −3.5 dB (`AnthemVox`), loop −11 dB (`AnthemMusic`), Jeff vox 0 dB, suit answer −1 dB.
- Regenerate: `tools/pillar_audio/README.md`.

## Models / set pieces
- `art/robot_suit.glb` — **STEEL SUIT** hero mech (charro sombrero, bronze face + mustache + black hair, cyan robot eyes, crimson charro
  jacket with gold vines, serape roll, saddle-pack + thrusters; 29 mesh nodes, **300,936 tris**, 6.4 MB). Detail passes:
  v2 per-face smooth shading for round primitives (boxes/prisms stay crisp), sombrero 24-seg, beads ico 2, mustache smooth tubes,
  Gold/Steel metallic .45/.55 (18,148 tris); **v3**: proper gauntlet fists (rounded palm/back-of-hand, 4 curled 3-segment fingers
  with knuckle row + gold studs, wrapping thumb, leather back plate with conchos, gold wrist cuff), 18-sided oval faceplate with
  sculpted eye sockets, arched tube eyebrows, nose + smile arc tubes, continuous Catmull-Rom gold vines with tendrils/leaf diamonds,
  hat-band conchos, layered belt buckle, 16-seg serape roll / thrusters with nozzle rings + rivets / shoulder discs with conchos,
  boots with gold toe guards + spurs (26,252 tris); **v4 300k-face pass**: tessellation up via helper multipliers (cyl x5, lathe x6,
  torus maj x4/min x2, tubes x3 sides x3 samples, ico +1, rounded-box bevels 5-7 seg, rounded-corner block lofts) plus fine detail:
  braided gold ropes (brim/hat band/inner brim/collar/hem/sleeves/cuffs/wrists/shoulders/boots), gold zigzag ribbon + 12 conchos +
  beads + crown diamonds + weave ridge rings on the sombrero, ico-5 smooth eyes with iris rings, combed 5-strand mustache + brow/hair
  strand grooves, eyelids, smile dimples, individual robot teeth, 36-sided faceplate, necklace cord + gold spacer beads, 3-strand
  serape braid + spiral ends, 16 thruster fins + nozzle bolts, shoulder/hub filigree, knuckle rings + curved glove ribbing +
  nail-fold arcs + leather plate stitch studs + steel diamond inlay on the fists, belt/boot/spur/concho bead rows + sole tread lugs, sun-brooch bead ring
  (300,520 tris). **Hoop removal:** the green striped hula hoop was removed per user (no hoop geometry; belt/serape/waist intact;
  hoop material defs left unused, GLB carries 10 used materials; freed tris re-spent with cylinder segs x6 -> **300,936 tris**, 6.36 MB).
  `tools/pillar_suit/build_suit.py`, `docs/PILLAR_ROBOT_SUIT.md`, previews
  `preview/pillar_suit/`. Raw GLB faces −Z; the level rotates it PI to face the +Z camera (docs are right; the old "renders toward +Z
  at rotation 0" finding note was wrong).
- `art/jeff_boss.glb` — Jeff + 8 new `pillar_*` clips (50 anims total), `tools/pillar_anims/`. **GIANT ROBOT JEFF** = 193 mech armour
  primitives bolted onto Jeff's bones via BoneAttachment3D (`_build_robot_jeff`), `JSCALE = 2.6` (~5.65 m), `JSCALE_SMALL = 1.55` before
  growth, `_jchest()` = 1.26·scale + 0.22; `_armor_stage(0..4)` reveals it. **500,358 tris total** = Jeff's own 38 meshes / 215,818 tris
  (GLB untouched) + 284,540 tris in the armour; `_build_robot_jeff` prints a `pillar: robotjeff armour=... jeff=... total=... prims=...`
  line at load. Every part still goes through `_aj` -> `[mesh, grp, rest]` so `_armor_slam` / `_armor_stage` / `_robot_set` pop each
  group unchanged. **v4 IDENTITY REDESIGN (Jeff as a camp super-robot, his own look preserved):**
  - HEAD: his own pink hat mesh stays the dominant silhouette; removed the old crown band/3-spike tiara/opaque cyan goggle visor/ear
    pods/boom mic/halo. Hat robot-ified instead: gold hat band torus around the crown base + 4 gold conchos + gold heart-buckle
    ring/gem at the front + 2 slim gold antennae with pink/cyan orbs at the sides. His face stays clear: his pink heart sunglasses
    are kept visible inside thin glowing cyan robot EYE-RIMS (oval tori around each lens), open gold headset arms run from the
    lens temples back over the ears to a cyan ear bead, and two small pink cheek-guard fins sit behind the jaw (no plate over
    eyes/brows/lips/mustache or hair; note the actual Jeff model has platinum/blonde hair, not dark).
  - OUTFIT ECHO: hot-pink + deep-magenta strapless bustier plate (his crop top) with rounded bust bulge, gold sweetheart-neckline
    V bars, big dark-gold 3-lobe HEART emblem with glowing pink core + shine (his top's heart, replaces the old ringed red
    reactor), gold hem band, 4 rainbow serape glow stripes, pink open-jacket lapels with gold braid + embroidery swirl rings +
    conchos, gold bolo/brooch heart gem at the neckline; cream robot torso + bare-midriff cream belly with ab plate and waist
    pistons; gold metallic shorts (G2 ellipsoid) + oval gold belt torus + heart buckle ring/gem + belt studs + pink tassets/chaps
    with gold hems + heart studs; pink thigh-high sock cuisses/greaves with white sock bands and white 3-lobe HEART emblems on
    the shins (his socks), gold knee caps + heart gems, gold ankle cuffs, steel knee/elbow ball joints, pistons + gold rings;
    WHITE robot cowboy boots with gold sole + gold toe cap, cyan toe light, gold buckle ring + heart gem, gold spur straps +
    gold rowel rings + heart rowel studs at the heels; pink sleeve gauntlets + cream cuff plates + gold elbow cuffs, ASYMMETRIC
    bracelet cuffs (right wrist gold, left wrist blue — his wristbands), cream boxing-glove fists with gold glove cuffs, pink
    knuckle plates + heart gems + gold studs; pauldrons = big pink 96x48 domes with gold equator tori, a MINI PINK COWBOY HAT
    (brim disc, crown, gold band, heart gem, pink feather) on each shoulder, gold spike fins + heart poms, gold-ringed heart
    emblems; rainbow SERAPE FAN on the back = 6 angled panels (red, orange, yellow, green, blue, violet = his cape order) with
    gold tassel orbs and a gold clasp bar behind the shoulders, plus dark jetpack + twin steel thrusters (flame cones + cyan cores)
    and back orange/cyan thruster flames under the serape.
  - GROUPS: grp0 torso core (bustier + heart + belly + jetpack/thrusters); grp1 jacket/trim (sweetheart bars, hem, serape stripes,
    lapels, braid, swirls, conchos, brooch); grp2 pauldrons (joints, domes, equator, mini hats, spikes, poms, emblems) + arms
    (pistons, gauntlets, cuffs/bracelets, gloves, knuckles, studs); grp3 hips/legs/boots (shorts, belt, buckle, tassets, leg
    pistons, sock cuisses/greaves, white hearts, knee caps, ankle cuffs, white/gold boots, buckles, spurs); grp4 head/hat/serape
    (hat band, conchos, heart buckle, antennae, eye-rims, headset arms, cheek fins, rainbow fan panels + tassels + clasp, back
    thruster nozzles/flames).
  - TESSELATION (500k): `_amesh_ell` LOD table extended to res 0..7 (16x8=288, 24x12=624, 32x16=1088, 48x24=2400, 64x32=4224,
    96x48=9408, 128x64=16512, 56x28=3248): 128x64 glove fists, 96x48 torso barrel / bustier / heart centre / gold shorts / sock
    cuisses / pauldron domes, 64x32 bust bulge / gold heart lobes / belly barrel, 56x28 serape panels, 32x16 serape tassels; torus
    rings/rseg up to 64x24 (hat band, equator, belt), 48x16 (cuffs, bracelet cuffs, buckle, sock bands, ankle cuffs, eye rims,
    brooch); cylinders seg 40-48 with rings 6-8 (thrusters, pistons, knee balls, flame cones); `_amesh_tor` now takes an optional
    `scl` (oval belt + oval eye-rims) and `_amesh_rbox` beveled plates (12*n*n tris, n 5-10) for the bustier plate, sweetheart bars,
    gold hem, lapels + braids, ab plate, backpack body/cap/vent, gauntlets, cuff plates, knuckle plates, back plate, tasset/chaps
    plates + hems, greave, boots, soles, toe caps, spur straps, serape clasp and cheek fins.
  38 Jeff meshes + 193 armour = 231 MeshInstances; ~22 cached flat materials.
- `art/pillar_sunburst.glb` + `.json` — layered sunburst set (13,402 tris, 19 nodes: 3 ray families, discs, rings, bead halo, stars,
  clouds, pedestal; spin/pulse metadata). `tools/pillar_sunburst/`, `docs/PILLAR_SUNBURST.md`, previews `preview/pillar_sunburst/`.
  Loaded by `_load_sunburst()` (palette-recoloured with unshaded materials); legacy primitive burst fallback `_build_burst_legacy()`.
- **Stadium = the duet hall** (`scripts/boss_hall.gd` in `pillar_mode`, `_build_hall()`): the Jeff & Patrick song venue reused as the Pillar arena — horseshoe stands full of MultiMesh fans (shader bobbing on the beat, 8 cull cells in pillar mode), floor, walls/columns/catwalk, roof trusses + outer roof skin + a breakable inner roof cap (`roof_cap_root`: skin, cap trusses/ribs, 24 warm lamp beads) over the centre. The lowest 6 seating rows are omitted (`PILLAR_INNER_ROWS`) so the arena floor + the r 17.5 seat-lift orbit stay clear; the roof/truss hole radius is `HALL_ROOF_R = 21` m, cut in `_ceiling()` with ragged rim stubs/panels. Roof break: `_roof_break_time()` (bisection on `_rise_progress` at `ROOF_BREAK_RU = 0.78`) hides the cap and fires 34 roof shards + 10 hole dust puffs + flat/vertical shockwave rings + a dusk light shaft (`_update_rise_fx`), with crash sfx/flash/shake. `_hall_aftermath()` in `_start_climb()` puts the hall in its after-break state (hole open, cap hidden, debris gone) for every path into climb/fight; the hall lives under `world`, so `_void(true)` (S4b/S5–S8 black shots) hides it completely. Hall lights are 4 unshadowed omni washes in pillar mode; `_update_fx()` calls `hall.tick(t)` for the crowd shader.
- `art/pillar_arena.glb` + `.json` (legacy — no longer loaded; kept in repo) — sunset stadium (56,696 tris, 35 nodes: floor + emblem + hazard pit ring, lower/upper stands, 856
  crowd, roof ring + neon, 8 floodlight towers, 4 gate arches, LED boards, 2 jumbotrons, banners, mesas; centre clear r<21 m).
  `tools/pillar_arena/`, `docs/PILLAR_ARENA.md`, previews `preview/pillar_arena/`. Loaded by `_load_arena()` at the top of
  `_build_world()`; when loaded, the legacy primitive floor/stands/towers/hills/ridge are skipped (the outer ground disc, dark pit disc
  and yellow pit rim stay). `pillar_grp` (shaft + base + bands + neon strips; child `stage_grp` with deck, rings, skirt, speakers,
  spotlight cones, neon sign + Label3D) is the part that rises in Act 1.
- Seat-lift pod (`_build_seat_lift`) is parked at (0, 0, 13) in the cutscene and becomes the climb camera rig (`SEAT_EYE` 1.15).
- Compat: `SubViewport`/`World3D`, MSAA off, flat unshaded palette materials, `PILLAR_VS` env scales 3D pixels/unit (default 2).
- Hero-suit lifetime: the 300k-tri Steel Suit is only shown/processed in the intro cutscene (S5-S9a); `_start_climb()` calls `_suit_disable()` (hidden + `process_mode = DISABLED`, subtree never drawn, zero render/process cost in climb/fight) on every path into gameplay and prints `pillar: suit_off visible=false process_mode=4 in_tree=true children=1`; `_suit_*` entry points refuse to pose/show a disabled suit, `qa_info()` reports `suit_on/suit_pm/suit_vis`, and a fresh intro pass (`state == "intro"`) restores it.

## QA / render

- Headless bot: `godot --headless --fixed-fps 60 --path godot/hula -- OUT 0 pillar - bot god` (auto-skips the intro; the climb is now
  a ~60 s dodge gauntlet with 10-13 attack releases over 3 phases, so the non-god bot wins at ≈106 s / 97 armour / 0 hits while
  deliberately dropping under two TWIN SWEEPs (pure climber with `PILLAR_BOT_NODESC=1`: win ≈90 s); full `nointroskip` run wins at
  ≈255 s (under the 320 s shotter timeout). `touch` self-tests handle_touch/tap/look_by (tap shows `fired=false` in climb by design);
  `PILLAR_DBG=1` logs duets/attacks; `qa_info` prints atk counts/clean dodges/milestones/bands).
  (Never pass frame `times` with `--headless`: screenshots await `RenderingServer.frame_post_draw`, pass `-` instead.)
- Frames: `… OUT 0 pillar "1.2,4.6,25.0"` with a display (`skip=S` jumps `intro_t`/`t` to S); `climb bot god`, `fight bot god`, `cage`,
  `finish`, `climb=30`, `fight=1400`.
- Video/audio: `py tools/render_pillar.py out.mp4 --end 264 [--scale 1.0]` (`bot god nointroskip`, full cutscene + ~70 s climb (bot
  descends under twin sweeps) + duel; v5 preview `preview/pillar_qa/pillar_preview_v5.mp4`, 264 s window, 247.9 s audio, peak
  −0.83 dBFS, 0 clipped).
- Push gate: `godot --headless --path godot/hula --import` then `godot --headless --path godot/hula --quit-after 120 -- --smoke`.
