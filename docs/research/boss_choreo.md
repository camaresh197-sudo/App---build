# Boss fight choreography notes (v52, Greg, 2026-12-15)

Research pass for the Jeff/Patrick stage routine after the user asked for movement that reads as choreography rather
than aimless walking or sliding, varied pace, a more reckless Jeff, and an actual twerk.

## Principles used

- **Motif + variation, not a string of unrelated tricks.** Give each dancer a signature and bring it back changed
  (Dance Spirit, "How to Structure a Dance"). Jeff is the loud one: vogue, a four-beat twerk breakdown, then the big
  floor trick and a kiss; Patrick is the clean show-off: reload, point, stomp, one smug beat, back into the duet.
- **Contrast in energy, level, and texture.** Low/controlled versus high/wide, sharp versus smooth, fast versus slow.
  A pause makes the next hit land; stillness is an active tool (SFCOfDance, "How to Use Levels in Dance";
  "How to Use Dynamics in Hip Hop Dance").
- **Motivated travel with a path, a reason, and an arrival.** Every trip should be a response, a claim of space, a
  retreat, or an entrance; use arcs and diagonals, not straight side-slides (Stanford Dance, "Suggestions for
  Choreographing a Dance"; SFCOfDance, "How to Travel Across the Floor in Dance").
- **Relationship devices.** Unison and mirroring for the chorus holds; call-and-response in verse C (Patrick throws and
  points, Jeff answers with thrust, twerk, spin/drop, kiss); a formation change to punctuate each chorus.
- **Accent selectively.** Hit one anchor word or beat per phrase and keep the groove underneath (SFCOfDance, "How to
  Dance on Lyrics in Hip Hop"). Hooks and big tricks get a setup, a hit, a short hold, and a recovery, rather than
  stacking every highlight on top of the next.

## Twerk translation for the rig

- Ready stance: feet wider than the hips, knees out and bent, hips hinged back, chest forward but long, hands braced on
  the lower thighs/knees (Bounce Lab; STEEZY, "How to Twerk With Your Hands On Your Knees").
- The "pop" is a pelvic tilt plus a small knee bounce, shoulders kept quiet; start with one pop per beat and let the
  pelvis/lower back do the work (Lets-Dance; STEEZY). A rear angle reads the glute silhouette best. A first pass
  turned Jeff three-quarters away with his hands on his knees, but the in-game check showed his rainbow cape hanging
  straight down his back and hiding the whole seat, so the final clip faces straight back to camera and flings the
  cape hard over to his right (the same cape move as the spank bend-over), with fists planted on his hips so the arms
  stay off the silhouette.
- Rig keys used in `build_duet.py` (`twerk`, 50 frames = 4 beats): `Root Z` spin in to 180 degrees, cape.0/1/2 flung
  to the side, wide squat, `hips` pitch/tilt/bounce, `spine` counter-tilt, fists on hips, then a spin-out. Four
  bounces land on frames 12, 21, 30, 39, alternating a small side sway; the last one sinks deeper.

## Reckless moves for Jeff

- **Spin -> helicopter -> death drop -> kip-up** (`spin_drop`, 66 frames): wind-up, one-footed spin with arms out and
  the free knee up, tip backward, land flat on his back (the classic drag death drop beat), short squash, roll up
  through a crouch into a ta-da. Flat-on-back spread silhouette and a clear hold read from the back of the hall
  (Inside Drag, "How to Death Drop"; Middle Eastern Dance, "Getting Down (and up)").
- Pacing rule from the stunt references: do not stack floor tricks back to back. The twerk (standing, rhythmic) is the
  low-cost rhythm before the spin/drop, and the blow kiss is the recovery accent after it.
- Existing `vogue`, `thrust`, `blow_kiss`, and `double_take` stay as Jeff's other motifs; the new clips join them in
  verse C.

## Staging changes in `boss.gd`

- `_go()` replaces `_stroll()`/`_come_together()`: every trip plays a real travel loop, faces the tangent of its
  path, runs the loop cadence with the eased speed, may bend through a quadratic Bezier in the stage's x/z plane, and
  ends facing front in the requested base loop. No trip starts under a standing one-shot.
- Verse C blocking: after chorus 1's last honk, Patrick scurries to his right wing to reload; Jeff takes a slow
  sashay downstage to his showcase mark. Patrick throws twice, with a waddle-out / point / rush-back taunt between and
  after; Jeff answers with thrust, twerk, spin/drop, kiss, and double take; both cross with different textures and
  land on the left-centre chorus mark.
- Chorus 1 is centre, chorus 2 left of centre, verse D and final chorus right of centre. The move between chorus 2 and
  verse D is now a mirrored arc crossing (Jeff sashays downstage, Patrick stomps upstage), arriving in the groove
  before the first verse-D pat instead of sliding the pair sideways mid-groove.

## Sources

- Dance Spirit, How to Structure a Dance: https://dancespirit.com/how-to-structure-a-dance/
- SFCOfDance, How to Use Levels in Dance: https://sfconservatoryofdance.org/blog/how-to-use-levels-in-dance/
- SFCOfDance, How to Use Dynamics in Hip Hop Dance: https://sfconservatoryofdance.org/blog/how-to-use-dynamics-in-hip-hop-dance/
- SFCOfDance, How to Dance on Lyrics in Hip Hop: https://sfconservatoryofdance.org/blog/how-to-dance-on-lyrics-in-hip-hop/
- Stanford Dance (Richard Powers), Suggestions for Choreographing a Dance: https://socialdance.stanford.edu/Syllabi/Choreography.htm
- SFCOfDance, How to Travel Across the Floor in Dance: https://sfconservatoryofdance.org/blog/how-to-travel-across-the-floor-in-dance/
- Dance Spirit, Choreographing for Two: https://dancespirit.com/choreographing-for-two/
- SFCOfDance, How to Create a Contemporary Dance Duet: https://sfconservatoryofdance.org/blog/how-to-create-a-contemporary-dance-duet/
- Bounce Lab, How to Twerk for Beginners: https://bounce-lab.com/guides/how-to-twerk-for-beginners/
- Lets-Dance, Twerk technique and basic moves: https://lets-dance.net/en-US/blog/twerk/
- STEEZY, How to Twerk With Your Hands On Your Knees: https://steezy.co/posts/how-to-twerk-with-your-hands-on-your-knees/
- Inside Drag, Learn How to Death Drop: https://youtube.com/watch?v=PoVzB4JYXSo/
- Middle Eastern Dance, Getting Down (and up): http://middleeasterndance.net/Movements/FloorWork/GetDown.html
- MoveClone, How to Do a Body Roll: https://moveclone.com/moves/body-roll/
