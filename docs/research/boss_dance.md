# Boss dance vocabulary research (v53, Greg, 2026-12-15)

Follow-up to `docs/research/boss_choreo.md` after the user said the v52 movement "just walk[ed] to new spots. That's not
dancing", and asked for lots of research (two research agents: a web pass on line/duo/viral dance vocabulary and a
read-only audit of every travel, idle and hold stretch in the fight). The shitting gag is frozen; everything else is
free to change. Spanks and crotch grabs were thinned out (three spank clips and two crotch-grab clips remain); the
t-shirt cannon stays and Patrick now dances around the stage while firing it.

## What the research says about reading as "dance" at hall distance

- The characters are ~150 px tall from 30 m. Fingers, palms and facial detail do not read; elbows, straight arms, torso
  angle, hip offset, knee lifts, head height and spacing do. One clear silhouette change per beat, hold each hit for
  1-2 frames, let the in-between take the rest (Dance Teacher, "In Good Shape"; Stancz staging notes).
- Walking reads as walking because the body stays upright and parallel-footed, moves in one direction, and swings its
  arms naturally. Dance travel adds at least three of: cross-step / kick / knee lift / turn; arm shapes above the waist
  or outside the silhouette; level change; hip or shoulder isolation against the arms; a clap, point or freeze on a
  beat (SFCOfDance travel notes; Fuego line-dance basics; Melbourne Shuffle / STEEZY running-man notes).
- **Facing matters more than footsteps.** Moving sideways in profile is a walk. Staying square to the audience while
  grapevining, running-manning or step-touching reads as choreography (Cha Cha Slide "to the left/right", Cupid Shuffle
  step-touches, Electric Slide grapevine + clap).
- Symmetry is the fastest "this is composed" cue: both hit the same shape on the same beat, or exact mirror. When both
  move the same way, use the same arm shapes (Stancz group choreography; Choreo Studio formations).
- Change formation on 8-count boundaries, not every beat; repeat a phrase with a variation rather than introducing a
  new unrelated trick every bar (Dance Spirit structure; SFCOfDance dynamics).

## Vocabulary lifted from the research

| Source move | What was kept | How it is used here |
|---|---|---|
| Grapevine + clap (Electric Slide, Cha Cha Slide) | Facing front; step side, cross, step, touch; hips shifting under a counter-tilted torso; arms punching up / hands on hips; level dip on the "&" | `grapevine_r` / `grapevine_l` (4 beats, both characters): all sideways/diagonal travel in verse C and the unison crossing from chorus 2 to verse D |
| Running man (STEEZY, Melbourne Shuffle) | One knee lift per beat, opposite fist punched forward, torso leaning back slightly, landing dip | `run_man` (4 beats, both characters): Jeff's dance over to Patrick in verse A, Patrick's reload runs, both fast arrivals and Jeff's run into chorus 2 |
| Floss (Backpack Kid / Fortnite) | Straight arms swinging together while the hips punch the opposite way, torso opening with the arms | `floss` (4 beats, both characters): Patrick's first verse-C solo, Jeff's chorus-1/2 E3 solo, core of the paired `duo_line` |
| Disco point / Travolta (Stayin' Alive) | Straight-arm point up on a hip pop, arm slice across the body, alternating sides, arms-open V and a button | `disco_point` (4 beats, both characters): Patrick's second verse-C solo, Jeff's second chorus-2 E3 phrase, outward-arm points in `duo_line` / `duo_pop` |
| Partner unison / mirror / canon (Dance Spirit, SFCOfDance duets) | Side-by-side unison, outer-arm symmetry at GAP, outward "opening" and snap back to the hold | `duo_line` (100 f / 8 beats): floss x4, outward disco points, arms-up, dip, button; `duo_pop` (25 f / 2 beats): quick outward point-and-pop in the short gag gaps |
| Twerking technique (Bounce Lab, STEEZY, Lets-Dance) | Wide squat, hip hinge, pelvic tilt/bounce on the beat, shoulders quiet, three-quarter/rear presentation, hands braced | `twerk` (from v52, kept and improved): back to camera, cape flung aside, fists on hips, four hip bounces |
| Death drop / vogue-fem dip (Inside Drag, Middle Eastern Dance) | Prep, flat-on-back landing, hold, roll back up through a crouch into a ta-da pose | `spin_drop` (from v52, kept): helicopter spin, flat-on-back drop, kip-up |

## Line-dance mechanics that shaped the phrases

- **P1 Grapevine Clap-Out** -> `grapevine_r/l`: step/point right with a hip pop, cross/point left, step right with the
  other arm, touch count with both arms up, then a small knee dip into the next step. The four-beat clip has its big
  silhouette changes at frames 0, 13, 25, 38 and a dip on the between-beats (6, 19, 31, 44).
- **P3 Floss Pop / P2 Disco Point Strut** -> `floss`, `disco_point`, `duo_line`, `duo_pop`: floss swings twice per bar
  with hip opposition; the disco phrase alternates point up-right, slice down-left, point up-left, then both arms open
  and two shoulder shimmy beats.
- **Cupid Shuffle step-touch blocks / Electric Slide grapevine symmetry** -> the 8-beat `duo_line` opens the formation
  by 0.27 m per dancer while flossing, then uses outward-only point arms (Jeff's right, Patrick's left) so the pair
  reads as one symmetric graphic without either arm crossing the gap.

## Choreography rules applied in `boss.gd`

- Every stage trip in verse C and the chorus-2-to-verse-D crossing is now a front-facing dance loop (`_go(... face=0.0)`),
  never a profile walk/sashay/stomp. The body keeps facing the audience; `_go` only translates the root and fits loop
  cadence to travel speed.
- Every verse-C stop is a 4-beat phrase: Jeff thrust -> twerk -> spin/death drop -> blow kiss/double take; Patrick floss
  -> disco point; transitions are running man / grapevine / running man.
- The repeated spanks in chorus 2 and the final chorus E0 were replaced by `duo_line` (8-beat partner routine). The
  chorus-2 honk was replaced by Jeff's floss -> disco point solos while Patrick dances with the cannon. Kept: verse-A
  squeezes, chorus-1 spank + honk, verse-D pat/spanks, final punch.
- The shitting block in every chorus is untouched (same clip, same words, same effects, same timings).
- The t-shirt cannon is untouched in timing and behaviour; `_cannon_tick` now holds the last fan aim between shots so
  Patrick can run/grapevine across the stage while firing without his facing snapping back to the travel direction
  every 0.1 s. His cannon phases are all movement: running man out to the right, high-knee running man in place while
  firing, then grapevine/running man back to his mark. He never travels left of his own duet mark while Jeff is on his,
  so the cannon and his wide star head never cover Jeff.
## Playtest fixes (v53a: hat, cape, floating legs)

- **Hand through hat (`hat_tip`)**: the old IK reach put Jeff's palm inside the crown for ~0.6 s in both A-section hat
  tips. Replaced his `hat_tip` action: the right hand now shoots straight up in a flourish beside the hat (the same
  vertical arm angle that reads clearly in `disco_point`) while the head bows and the hat bone tips forward.
- **Cape wrapping/clipping in `spin_drop`**: the Y-twists on the three cape bones during the 360° helicopter turn
  wrapped the cloth through the waist/legs. The spin now trails the cape straight back with gentle X billow (`16/9/5°`);
  the back-half cape rotations on the ground pose are unchanged.
- **Floating/levitating poses**:
  - `floss`, `disco_point`, `sing` and `daydream` are now planted loops (no `PLANT_OPTS` exempt) on one symmetric
    soft-knee stance; both boots are planted for every frame (`planted L/R` all frames in the plant log) and the
    dance is in hips, torso, shoulders, arms and head. Asymmetric leg bends that hid/flicked a boot are gone.
  - Jeff's A-section `sing` base loop was replaced by a clean crooner sway (one hand on hip, one open hand low, head
    nod); the old arms-out sway and arm-through-hat frames are gone.
  - The FP daydream now uses Jeff's new `daydream` clip: hand on heart, hand on hip, both feet planted, same 3.333 s
    with drool/brow/bite still driven by the game. Patrick's paired `duo_dream` is untouched.
  - `spin_drop` was rebuilt without `grounded()`'s leg-planting `_q` on the lying-back pose, which had propped the
    torso up into a bridge above the deck; raw poses + per-frame grounding now put him flat on the floor.
- **Paired `duo_line` / `duo_pop`** were rebuilt with the new planted floss/point stances; the BVH overlap check is
  down to 3–4 single-frame finger/forearm touches, and the duet still opens the formation for the arm shapes.
- `duo_line`'s outer-arm `PAIR_UP` uses ±136° (vertical in this rig; ±172° reads as a horizontal T-pose).
- No extra bones or faces were added: the existing 65-joint (Jeff) and 90-joint (Patrick) rigs already carry the hips,
  spine, shoulders, legs, cape and tail needed for these phrases, and extra skinned vertices would cost the frame
  budget measured earlier (the worst sections have only ~2-5 ms of headroom).

## Sources

- Dance Spirit, How to Structure a Dance: https://dancespirit.com/how-to-structure-a-dance/
- SFCOfDance, Travel Across the Floor: https://sfconservatoryofdance.org/blog/how-to-travel-across-the-floor-in-dance/
- SFCOfDance, Levels in Dance: https://sfconservatoryofdance.org/blog/how-to-use-levels-in-dance/
- SFCOfDance, Dynamics in Hip Hop: https://sfconservatoryofdance.org/blog/how-to-use-dynamics-in-hip-hop-dance/
- SFCOfDance, Jazz basics (grapevine, kick-ball-change, pivot): https://fuegodance.com/blogs/all/jazz-dance-basics-10-basic-moves-and-positions
- Fuego, Beginners guide to line dancing steps: https://fuegodance.com/blogs/all/beginners-guide-line-dancing-steps
- The Step Specialist, Cupid Shuffle: https://www.thepespecialist.com/cupidshuffle/
- LineDance.com, Cupid Shuffle: https://linedance.com/dance/164450/cupid-shuffle
- Lindyland, Electric Slide: https://lindyland.com/dance-styles/line-dances/electric-slide
- LiveAbout, Cha Cha Slide: https://www.liveabout.com/do-the-cha-cha-slide-1007288
- wikiHow, Floss: https://www.wikihow.com/Do-the-Floss-Dance
- STEEZY, Floss: https://www.steezy.co/posts/how-to-do-the-floss-dance-move
- LoveToKnow, Disco dance moves: https://www.lovetoknow.com/life/lifestyle/disco-dance-moves
- VBDS line-dance steps: https://vbds.org/dances/line-dance-steps
- STEEZY, Running Man: https://www.steezy.co/posts/how-to-do-the-running-man
- Melbourne Shuffle, Running Man basics: https://www.melbourneshuffle.com.au/learn/running-man-basics
- Stancz, Group choreography: https://stancz.com/en/guides/group-choreography
- Stancz, Placing dancers on stage: https://stancz.com/en/guides/placing-dancers-on-stage
- Choreo Studio, Dance formations: https://choreo-studio.com/en/guides/dance-formations
- Dance Teacher, In Good Shape: https://dance-teacher.com/in-good-shape
- Bounce Lab, Twerk for beginners: https://bounce-lab.com/guides/how-to-twerk-for-beginners/
- STEEZY, Twerk with hands on knees: https://steezy.co/posts/how-to-twerk-with-your-hands-on-your-knees/
- Lets-Dance, Twerk technique: https://lets-dance.net/en-US/blog/twerk/
- Inside Drag, Death Drop: https://youtube.com/watch?v=PoVzB4JYXSo/
- Middle Eastern Dance, Getting Down (and up): http://middleeasterndance.net/Movements/FloorWork/GetDown.html
