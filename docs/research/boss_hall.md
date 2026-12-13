# Boss fight hall: research brief (Wren v47, 2026-12-13)

User: "The boss battle should have an x, y, and z plane. Imagine the hero is sitting in a seat in the audience down and
away from an elevated stage. Projectiles go toward the hero. Jeff shits should land on the stage, and Patrick throws the
turds at the hero ... Think like 10-15 rows back."

## Venue numbers (used in boss.gd)
| Item | Value | Source |
|---|---|---|
| Row pitch (back to back) | 0.95 m (0.90-1.00) | Irwin Seating back-to-back spacing |
| Seat width | 0.52 m | 19 in minimum, Irwin |
| Seated eye height | 1.12 m (game: 1.1 m mid-zone) | ergonomic average |
| Stage height | 1.0-1.1 m in flat-floor theatres; concert stages 1.2-1.8 m. Game: 2.6 m (an arena stage with 1.9x giants; at 1.5 m with the eye at 1.2 the user said it "still looks like stage down") | Neufert; venue tech specs |
| Stage lip to row 1 | 2.5-3 m (game 3 m) | estimate |
| Row n distance to lip | 3 + (n-1) x 0.95 m; the hero is in row 12, 14.3 m from the bosses (lip 0.8 m in front of them) | computed |
| Stage size for two performers | 6-8 m wide x 4-6 m deep (game 15.2 x 6.8 m: the bosses are 1.9x) | club stage specs |

On a flat floor a seated eye is under the deck, so the deck itself is not visible; things on it show only above the
lip's sightline (game: eye 1.1 m, deck 2.6 m, lip 0.8 m in front of the bosses: about 6 cm of a turd is hidden). The
stage front is drawn over the bosses and the turds on the deck so the lip hides them as it would.

## Camera
- About 20 deg vertical FOV for readable faces from 12-17 m on a landscape phone. Game: 28 deg with the bosses 1.9x
  (faces as big as 1.5x through 22 deg, and more of the bigger hall shows), tilted up 12 deg; the hero's dodge plane is
  raised so the reticle sits 5.5 deg under the view centre, where the field had it.
- A long lens flattens depth, so depth is sold by: bullets growing by true perspective (0.8x the field size leaving the
  stage, 1.6x at the hero's plane), blob shadows on the seat tops under anything flying over the seats, and a closing
  ring where a lob will cross the hero's plane.

## Lobs (Patrick's TURD TOSS)
- Reaction time about 0.25-0.35 s; flight 1.2-1.5 s reads as dodgeable (game: 1.35 s, finale 1.15 s).
- A parabola with g = 7 m/s2 keeps the apex inside the view (with 9.8 it leaves the top of the frame).
- Telegraph: the pick-up and wind-up (0.6-0.8 s) before the release, the call "TURD TOSS", the landing ring.
- Animation (build_duet.py "throw"): a stoop (hip hinge, knees under 45 deg) pick-up at arm's length with the head
  turned away in disgust, then an underhand lob. From the front an underhand swing reads, while an overhand cock and
  release are foreshortened (Williams, Animator's Survival Kit: slow anticipation, fast action, at least 4-5 frames
  for the action, overlap down the arm).

## Dressing
Seat backs of the rows in front in the lower 15-20% of the frame, fan silhouettes rim lit by the stage (kept out of
the centre), aisle step lights, footlights on the lip, lights hung from the proscenium header, speaker stacks.

Sources: irwinseating.com (back-to-back spacing, treads/risers); en.wikipedia.org/wiki/Sightline_(architecture);
theatrecrafts.com Strand "Stage Planning" (1962); musicstrive.com/average-stage-sizes; Bristol Beacon and MCA Chicago
venue specs; gamedeveloper.com "Enemy attacks and telegraphing"; WPI reaction-time paper (Claypool);
pmc.ncbi.nlm.nih.gov/articles/PMC8720246 (stoop vs squat); PMC3445080 (pitching phases); Punch-Out!! and Rhythm
Heaven "Karate Man" (framing, audio-cued lobs).
