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
- step 1
- Stills by song time: add `cut` to the pillar shotter args (shotter.gd); my wrapper splits over 4 runs, 16 stills = 28 s.
- Step 1 design: one GLB, 5 skinned meshes (grp 0..4 as today), rigid weights, one shader (vertex colour + UV = gloss/glow, fake studio reflection because the level has none), fly-in done in the vertex shader; his body mesh hidden once fully armoured.
- DONE step 1: tools/pillar_robots/{shapes,glbout,robot_jeff}.py -> art/robot_jeff.glb (162k tris, 5 draw calls), scripts/robot_shell.gd (shader + attach), pillar.gd old 193-primitive armour deleted. `_armor_fly` drives the shader's `fly`; `_jbody_show` hides Jeff's own body when all 5 groups are on.
- Jeff's mouth never moves in this level (no face code in pillar.gd at all): needs lip data from the final song.
