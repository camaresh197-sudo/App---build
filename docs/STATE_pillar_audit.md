# STATE: pillar level audit (2026-12-22)
User: "Audit of the pillar level  cutscene sequencing, dance moves, and scenes. You have free reign to change anything in the cutscene. From how the scenes go, to the lyrics, to the dances, to the styles of the robots"
(this lifts the earlier "Ignore the pillar dances right now"). Push only on go-ahead.
## Confirmed (baseline sheets, 84 stills)
- Robot Jeff: 193 loose primitives in flat colours; grey ball fists and pauldrons bury his face, even in his close-up (47 s).
- Dancers: every one runs its own random style with a random offset, so nothing is ever in unison; two small clumps at the sides.
- S3: 4 cards, 3 near-identical wides; "Try to climb" shows no Jeff at all.
- S4: chair -> green fog face -> Jeff dancing -> a comet; the story of how he gets the suit does not read.
- S5: 14 s of parts in an empty black void, suit limp in one pose.
- S6 reveal and S8 are the same sunburst with held arm swaps; the suit never dances.
- S9: he rockets to the top, a wide of Jeff, then the game starts at the BOTTOM in the chair with no reason.
- shotter times used the level clock, not the song clock: use the `cut` arg.
## Plan
1 new robot Jeff shell (Blender, few draw calls, face clear). 2 formations + unison dances. 3 suit dance system.
4 restage S3, S4, S5 set, S8 (dance battle), S9b (face-off, he is knocked down to the chair). 5 lyric changes to fit, rebuild song.
Music length and section grid stay the same.
## Ruled out
## Next
- All steps built, wired and tested (smoke, climb + fight bots, captions, skip/natural diff, 60 fps joint check). Left: push on the go-ahead, then whatever the user wants changed.
- Stills by song time: add `cut` to the pillar shotter args (shotter.gd); my wrapper splits over 4 runs, 16 stills = 28 s.
- Step 1 design: one GLB, 5 skinned meshes (grp 0..4 as today), rigid weights, one shader (vertex colour + UV = gloss/glow, fake studio reflection because the level has none), fly-in done in the vertex shader; his body mesh hidden once fully armoured.
- DONE step 1: tools/pillar_robots/{shapes,glbout,robot_jeff}.py -> art/robot_jeff.glb (162k tris, 5 draw calls), scripts/robot_shell.gd (shader + attach), pillar.gd old 193-primitive armour deleted. `_armor_fly` drives the shader's `fly`; `_jbody_show` hides Jeff's own body when all 5 groups are on.
- Jeff's mouth never moves in this level (no face code in pillar.gd at all): needs lip data from the final song.
- DONE hero suit: tools/pillar_robots/robot_suit.py -> art/robot_suit.glb (same node names, 196k tris, 1 material + LED visor), `RobotShell.dress_suit / suit_face`.
- STORY (decided): S1 crew rises on lifts, V formation, unison. S2 armour + growth (kept). S3 "tall tall tall" punch-ins / turns his back, rockets blast / looks down the shaft and drops a turd bomb / rainbow over the stage, crew bows in a ripple. S4 chair + alarm / parts fall from the sky / Jeff + mama GO (user-approved shot, keep) / parts dive round the pillar. S5 hangar set instead of black void, suit poses on landings, eyes switch on. S6 spin, sunburst with a real dance. S7 cuts on power poses, bursts out of the hangar. S8 lands in the arena, dance battle by intercut with Jeff, looks up the pillar, launches. S9 rockets up; face-off; Jeff slaps him; suit falls to bits; he lands in the chair -> game starts at the bottom.
- Lyrics: keep the user's own lines; change only "Power to the max, Thrusters on!" (said twice) and add Jeff "Get off my stage, bitch!" + suit "Ow, my ass!" at the end.
- Suit dance = foot and hand targets + 2-bone IK, so feet stay planted.
- Neon strips of the pillar stick 0.6 m out of the stage floor (the little pink/yellow blocks): shorten.

## Second pass (user 2026-12-22 ~06:25 UTC: 2 hours, "do whatever you want", until ~08:25)
- Done + committed: S5 suit built round the hero; S9 crash into the chair; Act 1 close coverage; gameplay stage/crew/sky/sky props;
  finisher uppercut; first-person fists; S4 hero looks up.
- DONE: smoke + fight/climb bots, skip/natural state check, offline-render clock fix, video sent, cloud dimming in the climb.
- Left: push on the go-ahead.
