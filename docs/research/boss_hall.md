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
| Stage height | 1.0-1.1 m in flat-floor theatres; concert stages 1.2-1.8 m. Game: 10 m (user: "2.6m high isn't very high up. At least do 10m"): a glass deck on a lit scaffold tower, giants 2.8x | Neufert; venue tech specs |
| Stage lip to row 1 | 2.5-3 m (game 3 m) | estimate |
| Row n distance to lip | 3 + (n-1) x 0.95 m; the hero is in row 23, 24.8 m from the bosses (user: "down and away. Not just straight down") (lip 0.8 m in front of them) | computed |
| Stage size for two performers | 6-8 m wide x 4-6 m deep (game 20 x 7.8 m: the bosses are 2.8x) | club stage specs |

On a flat floor a seated eye is under the deck, so the deck itself is not visible; things on it show only above the
lip's sightline (game: eye 1.1 m, deck 10 m). The deck is glass, so turds lying on it still show from below.

The hall is real 3D geometry (boss_hall.gd, layer 2): floor 44 x 54 m, 36 rows in 5 blocks, fans, balconies,
ceiling 24 m. The space between the seats and the stage exists because the hero will later move.

## Camera
- About 20 deg vertical FOV for readable faces from 12-17 m on a landscape phone. Game: 32 deg with the bosses 2.8x,
  tilted up 15 deg; the hero's dodge plane is
  raised so the reticle sits 5.5 deg under the view centre, where the field had it.
- A long lens flattens depth, so depth is sold by: bullets growing by true perspective (0.8x the field size leaving the
  stage, 1.6x at the hero's plane), blob shadows on the seat tops under anything flying over the seats, and a closing
  ring where a lob will cross the hero's plane.

## Lobs (Patrick's TURD TOSS)
- Reaction time about 0.25-0.35 s; flight 1.2-1.5 s reads as dodgeable.
- Game: a hard throw under real gravity (user: "Can't you just make Patrick throw harder? He can throw harder than a
  human"): g 9.8, flight 1.1 s (finale 0.94 s). Still hero: 5 of 5 hit; human bot: 0 hits.
- Telegraph: the pick-up and wind-up (0.6-0.8 s) before the release, the call "TURD TOSS", the landing ring.
- Animation (build_duet.py "throw"): a stoop (hip hinge, knees under 45 deg) pick-up at arm's length with the head
  turned away in disgust, then an underhand lob. From the front an underhand swing reads, while an overhand cock and
  release are foreshortened (Williams, Animator's Survival Kit: slow anticipation, fast action, at least 4-5 frames
  for the action, overlap down the arm).

## Dressing
Fan heads of the rows in front in the lower 15-20% of the frame (seats near the hero left empty so the centre is
clear), an LED wall, a glass deck, aisle step lights, footlights on the lip, lights hung from the proscenium header, speaker stacks.

Sources: irwinseating.com (back-to-back spacing, treads/risers); en.wikipedia.org/wiki/Sightline_(architecture);
theatrecrafts.com Strand "Stage Planning" (1962); musicstrive.com/average-stage-sizes; Bristol Beacon and MCA Chicago
venue specs; gamedeveloper.com "Enemy attacks and telegraphing"; WPI reaction-time paper (Claypool);
pmc.ncbi.nlm.nih.gov/articles/PMC8720246 (stoop vs squat); PMC3445080 (pitching phases); Punch-Out!! and Rhythm
Heaven "Karate Man" (framing, audio-cued lobs).
