# Fight: every attack custom, one fighter at a time
User, 2027-01-01: "Let's come up with a game plan for all the characters. I'm making every attack custom. So we will work on one character and then move on to the next"

The user decides the attacks. Roles and ideas below are suggestions until they say yes. This replaces the earlier wish that Autori match the Vaquero, once his turn comes.

## What is shared today (pose clips compared, 2027-01-01)
13 regular attacks each: jab, 3 tilts, dash attack, 3 smashes, 5 aerials. The grab and its four throws are the same moves for all nine, on each one's own stance (the Vaquero now has his own).
| # | Fighter | Own attacks | Still shared | Score now | CPU wins |
|---|---|---|---|---|---|
| 1 | Vaquero | 13, but Autori copies them all | - | 29 | 48% |
| 2 | Jake | 8 | forward tilt, down tilt, neutral/forward/back air (the base four others use) | 54 | 33% |
| 3 | Patrick | 7 | Jake's five, jab with Mama | 38 | 68% |
| 4 | Jeff | 8 | Jake's five | 37 | 50% |
| 5 | Mama | 7, but Cannon copies them | Jake's five, jab with Patrick | 36 | 49% |
| 6 | Cannon | 0 (only the baby shot is hers) | all 13 with Mama | 36 | 70% |
| 7 | Autori | 0 | all 13 with the Vaquero | 27 | 38% |
| 8 | Cam | 13 | - (own poses, weak numbers) | 27 | 40% |
| 9 | FreshToast2 | 13 | - | 47 | 65% |
Order: the two whose moves others copy go first, so a copy is never made twice; the two with their own sets go last (mostly numbers).
Before changing Jake's shared five, freeze the old clips for the fighters still using them (as `Jm.clips(false)` does for his jab).

## Role of each (suggested)
| Fighter | Plays like | Good at | Pays for it with |
|---|---|---|---|
| Vaquero | all-rounder | fast feet, long kicks | no single huge hit |
| Jake | heavy rushdown | rapid jab, up and down air | short arms |
| Patrick | heavy hitter | smashes, weight | slow start-up |
| Jeff | spacing | longest slaps and heels | light hits |
| Mama | brawler who changes after the birth | up close, then speed | weaker once the baby is out |
| Cannon | shooter | keeping people away | weak up close, slow |
| Autori | combo fighter | quick tilts and aerials that lead on | low KO power |
| Cam | dirty fighter with the cat | odd angles, traps | average range |
| FreshToast2 | tiny and fast | air, landing hits and leaving | lightest, shortest reach |

## For each fighter
1. **Move sheet**: one line per attack (13 + 4 specials + throws): what he does, its job, what it is good at. The user changes or approves it before anything is built.
2. **Build** in four batches: ground (jab, tilts, dash), smashes, air, specials and throws. A clip of each batch goes to the user; fixes before the next batch.
3. **Numbers**: `tools/fight_score/moves/score_ours.py`. No attack under 25, two or three signature attacks over 70, average 45-55. Sideways attacks need the most: reach is about 60-70% of Melee's.
4. **Checks**: `frames.py --check`, qa `play`, `nonsmash`, `hands`, smoke; then CPU matches (`tier`, ONLY=him). Aim 40-60% wins.
5. User plays it, says yes, one push. Then the next fighter.

## Status
| Fighter | Sheet | Ground | Smashes | Air | Specials, throws | Numbers | Pushed |
|---|---|---|---|---|---|---|---|
| Vaquero | `STATE_vaquero_moveset.md` | pushed | pushed | pushed | pushed | | |
| Jake | `STATE_jake_moveset.md` | pushed | pushed | pushed | pushed | | |
| Patrick | `STATE_patrick_moveset.md` | pushed | kept | pushed | pushed | | yes |
| Jeff | `STATE_jeff_moveset.md` | pushed | forward smash done | pushed | pushed | | yes |
| Mama | `STATE_mama_moveset.md` (draft) | | | | | | |
| Cannon | | | | | | | |
| Autori | | | | | | | |
| Cam | | | | | | | |
| FreshToast2 | | | | | | | |
