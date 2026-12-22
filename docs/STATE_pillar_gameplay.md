# STATE: pillar gameplay + 3-phase boss + outro (started 2026-12-22 14:17 UTC, two-hour box)
Plan (in work):
- New file `scripts/pillar_play.gd` (class held by pillar.gd as `play`): climb course (rings, breakable walls, spinners, mirror ball, TURBO, punch back gold notes), boss phases, better meshes/shaders.
- Phases, 1000 HP each: 1 POPSTAR (gold notes to punch back), 2 DJ (cage + amps + dance-floor lanes on the beat), 3 HEARTBREAKER (armour off, heart exposed, lunges to parry, shock rings to dash). HP 0 -> mash to grab the heart -> outro.
- New file `scripts/pillar_outro.gd`: heart rip + Jeff's death ballad (`audio/pillar/pillar_outro.ogg`, built by `tools/pillar_audio/build_outro.py WORK`, takes from `soulx_meta9.py`; WORK used: /tmp/pw/ou).
