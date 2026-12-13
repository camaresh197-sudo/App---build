# Patrick overhaul: status when the session ended (unfinished)

## Done
- tools/boss_starfish/render_sheets.py (new): contact sheets (body/detail/face/shapes/visemes/poses) and face-bone posing that copies boss.gd.
- tools/boss_starfish/patrick_geom.py (new): mesh helpers (Part, prototypes, tubes, sharpen, orient_out).
- tools/boss_starfish/patrick_head.py (new): head module. It builds the star head (one grid of loops round the mouth, rim, back, mouth bag), eyes, lids, socket rims, teeth, tongue, lip ring, brow studs, mohawk, tape, tubercles and spots. About 115k triangles. Test harness and last render: $S/rebuild/patrick/t_head.py, $S/rebuild/patrick/t/head_sheet.png.
- Fixes made after the last render, never built or rendered:
  - lower teeth moved deeper inside the mouth, behind the lower lip, with a deeper lower bag and gum;
  - lip ring rebuilt as a front-to-back hoop through the lower lip (x = M_X-0.022, centre 7.8 mm under the parting, R 8.6 mm, wire 1.35 mm);
  - socket-rim trace now starts inside the lid sphere (the last render showed stray loops above the eyes);
  - head given more depth (B_B 0.135, thicker arms, fuller profile; the eyes and mouth come about 1 cm forward);
  - rim/back seam step fixed (0.8 to 0.9);
  - no front tubercles beside the mouth or at grazing angles.

## Not touched
- build_patrick.py is unchanged and still builds the old model (*.v41bak kept). No model, GLB or PNG files were updated. No git commits.

## Left
- Rebuild and check the head: close-ups of the lip ring and teeth, closed and with jawOpen=1.
- Body module: jeans with knee holes, boots, belt, tee with paper sheet, vest, choker, arms with tube feet, tail.
- Hands: CC0 hand with 30 finger bones.
- Face rig and shapes (patrick_face.py): face bones pointing +Z, the ARKit shapes plus teethDown and eyePop.
- Rewrite build_patrick.py, keeping the animation block word for word.
- Check in Godot, render the sheets, write this report in full.

## User's open notes
1. Bottom teeth inside the mouth (fix written, not yet checked).
2. Lip ring must pierce the lower lip (fix written, not yet checked).
3. Ragged lid/cheek edge under the eyes (socket rim added; trace bug fixed, not yet checked).
4. Head side view was a thin wedge (more depth added, a first render looked fuller).

## Findings
- Every old face name Patrick uses (lip-sync shapes and _face calls) is in boss.gd's AK_P map, so none are missing.
- build_duet.py loads only "PatrickRig" and "Patrick", so it won't see a separate Patrick_face mesh in its overlap checks.
- Tracked model/patrick.blend is out of date (the old 22-bone version).
