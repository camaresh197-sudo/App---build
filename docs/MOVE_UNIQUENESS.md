# Making the cast unique — research + proposals (2027-01-01)

User: "The character moves are stale. Do some research and give suggestions on how, the characters can become more unique"
Status: proposal only, nothing built.

## 1. What the current game actually does (read from the fight code)

- Everyone shares the same skeleton: jab1-3, 3 tilts, dash attack, 3 smashes, 5 aerials, pummel + 4 throws, 4 specials (neutral / side / up / down), up-B then helpless, same shield / dodge / roll / tech / power-meter.
- `fighter.gd` has one shared `_special()` dispatch; uniqueness today comes from special-cased hooks
  (`who == "jake"`, `C.has("neutral")`, `C.has("gun")`, `C.has("lace")`, `mv.has("baby")`, `mv.has("rainbow_beam")`, ...).
- Stats differ but gently: weights 68 (freshtoast2) .. 124 (Patrick); run 10.0 .. 13.2; most of the cast sits at 10-12 run, 17.6-18.8 jump.
- Real unique mechanics that already exist (good seeds):
  - Hero: chili puke stream / puddle / glob, rocket recovery.
  - Jake: eat chili dogs (heal 5%, `gut` 0..100% slows him and lowers jumps, up-special sheds it), `bites`, `lace` 30% speed buff, guns, burp.
  - Patrick: chargeable shit throw, T-shirt cannon, mud geyser catapult, belly ram.
  - Jeff: rainbow beam, turd drop + stink cloud, blown heart kiss, backflip star leap, runway strut.
  - Mama: give birth (baby on a cord with crib / call / held states), cry for ice cream (gift state), born-form clip set, shimmy launch, tantrum quake.
  - Cannon: same as Mama except neutral fires the baby as a cannonball.
  - FreshToast2: Crouton Cannon, spinning pinwheel roll, toaster spring -> steerable glide, butter slam.
  - Cam: hairball (cat), alley rush, cat hop, kitty quake.
- Main problems:
  1. Move slots are filled, not the playstyle. Most specials are one-off moves (one projectile, one dash, one recovery, one slam) that don't change how neutral / advantage / disadvantage is played.
  2. Two literal clones: **Autori = Hero move-for-move** (`moves_autori.gd` comment: "Autori's own come when it is their turn"), **Cannon = Mama** (only neutral differs). Cam is a generic 100-weight all-rounder in practice.
  3. No fighter-specific resource/rule for most of the cast (Jake is the only real one; Mama has the baby).
  4. Most specials don't leave anything on the stage or on the opponent (no lasting zones, marks, debuffs except Mama's gift / Jeff's stink).
  5. Same strengths everywhere: nearly everyone has a projectile, a dash special, a rising recovery, a ground slam. Weaknesses are mild stat lines rather than real holes.

## 2. Research takeaways

- **Sakurai / Smash "theme" rule** (GMTK, "How a Smash Bros. Fighter is Designed"): every fighter must boil down to one sentence that no other fighter can say ("Puppet Fighter", "Heavy Weapons Specialist", "Sword and Magic, Limited-Use Attacks"). Chrom was cut for having nothing new; Robin got in for a mechanic (limited-use tomes). Give a strength, then a *significant* drawback; don't balance toward the middle.
- **Rivals of Aether: mechanic-first, element-first** (Game Developer / VGU interviews): design the unique mechanic before the character. Zetterburn sets opponents on fire (DoT) and strong attacks *consume* the burn for a kill; Orcane leaves puddles on the stage and can only teleport-recover to a puddle; Kragg's rocks stay on the stage and become terrain. Same interviewer's warning: "if you keep saying this move should be a bit better, that move a bit worse, you homogenise your characters."
- **Rivals II styleguide**: pick one archetype as the north star (Rushdown, Zoner, Grappler, Heavy, Floaty, Spacie, Item Wielder, ... also Puppets / Trappers); use it to answer every "what should this move be?" question. Gameplay is king: prototype quick, then playtest.
- **Smash fighter abilities** (ssbwiki): a single passive/gauge can define a fighter — Little Mac's KO meter fills by dealing/taking damage and replaces neutral-B; Joker's Rebellion gauge summons Arsene; Shulk's Monado Arts change stats; Inkling's ink is ammo that must be refilled. One mechanic, several moves that feed it and spend it.
- **Archetype triangle** (rushdown / zoning / bait-and-punish, plus grappler, trapper, puppeteer, dynamic/stance, glass cannon): each archetype implies its own weakness (zoners lose up close, grapplers get camped, glass cannons die early, trappers are slow to set up).

## 3. Rules to apply to this roster

1. **One sentence per fighter** ("the one thing only he can do") + one primary archetype. No two fighters share a primary.
2. **One fighter ability each** (resource, gauge, stance, pet, stock) and **three or more moves that interact with it** (feed it, spend it, or change when it's on).
3. **One real hole each**: e.g. no kill move, dies early, terrible grab, no projectile, bad landing. Let it hurt.
4. **Specials must be a loop, not four toys**: each special should start, feed or finish the same plan.
5. **Leave something behind**: zones, marks, ammo, terrain, buffs/debuffs (reuse the existing `puke.make_puddle`, `butter_slam`, `gift`, `baby`, `laced`/`gut` timers instead of new systems).
6. **Prefer move-dict fields over `who ==` checks** (`mv.has(...)` hooks like `baby`, `rainbow_beam`, `butter_slam` already work this way — keep going).
7. **Test**: if a move could be swapped onto another fighter without changing how either plays, it is filler.

## 4. Per-fighter proposals (reusing what is already in the code)

| Fighter | One-sentence theme | Archetype | Unique rule / ability (build on what exists) | Drawback |
|---|---|---|---|---|
| **Vaquero (Hero)** | "The messy vaquero who controls the floor with chili" | Trapper / zoner | Build the puke into a **stage-wetting system**: puddle patches (slow + trip + eat projectiles / stop them bouncing), globs as mines, stream as anti-air; hat swat reflects. Puddles persist ~6 s. | Poor air speed and no fast vertical kill; has to set up before he can wall anyone out. |
| **Autori Smash** | "El Charro showman: lasso and sombrero" | Spacing / tether mix-up | Stop copying Hero. Give him **a tether lasso** (side-B grab that pulls him to the ledge or pulls the opponent in — reuses the grab code) and a **sombrero reflector/armor pose** (down-B: hat forward, reflects projectiles and blocks one hit). | Tether is his only recovery mix-up: if it misses he falls; light hits. |
| **Jake** | "The glutton: eat to get strong, pay for it" | Heavy grappler / bruiser | Formalise `gut` into 3 visible stages (0/1/2/3 dogs): each stage adds armor on smashes and reach on gut moves, removes speed; `lace` ties the shoes for speed; guns give chip. Up-B sheds the gut. Make the loop explicit: **eat -> armored grappler -> burp/up-B to recover**. | At full gut he is the slowest fighter and combo food. |
| **Patrick** | "Walking armory: charges up, then unloads" | Item wielder / zoner-bruiser | **Stock system**: T-shirt cannon loads shirts over time (up to 3, different shirt types?), chargeable shit throw leaves a **stink pile** on the floor, mud geyser erupts into mud that slows, belly ram is his armored approach. Kill confirms: mud geyser -> aerial. | Slowest; only 3 shirts, empty = must reload; gets camped while charging. |
| **Jeff** | "The diva who owns the runway" | Trapper / set-up glass cannon | Lean on **stink cloud + turd drop** as a real hazard and add a **spotlight / runway** zone (side-B strut leaves a glowing strip: allies? no — his moves are faster/stronger inside it, he's weaker outside). Kiss charms the opponent (brief taunt/confusion debuff). | Lightest-but-one, bad grab, weak when forced off his spotlight. |
| **Mama** | "The mother of the stage: the baby does half the work" | Puppeteer / puppeteer-grappler | Baby is already a second actor with crib/call/lost states: make the **born form a real stance swap** (birth -> flat belly = faster, stronger throws, loses the belly armor moves; baby crawls/attacks on its own, recall puts it in her hands as a weapon, crying calls it back). Cry-for-ice-cream as a debuff / taunt-lock on the foe. | She is weakest right after birth (belly moves gone) and loses options if the baby is knocked out; slow. |
| **Cannon** | "The cannon: recoil is her movement" | Zoner / artillery | Differentiate from Mama: keep the baby-cannonball, then **recoil**: firing neutral-B pushes her backwards (edge-cancel, recovery mix-up: fire down to blast herself up); the shell bounces and explodes on terrain. Remove cry/birth; give her a **blast dash** instead. | No real close-range game: once someone is inside her range she has no panic button. |
| **FreshToast2** | "The buttered pinball: never stop moving" | Hit-and-run / glass cannon | Make the **glide the core movement**, not a recovery only: flag glide cancel into aerials, butter slicks on the floor (slide + trip), crouton trail. Add **heat**: every 3 moves the toaster pops — a free burst/armor pop, then a short cooldown where he is weakest. | Lowest weight and no strong ground kill: must kill off the top/side with reads. |
| **Cam** | "The brawler and his cat" | Puppeteer-lite / all-rounder | Make the cat an **actual second actor**: it idles on his shoulder/camera, the cat pounces at the foe when Cam lands a grab or charged move (follows up combos), hairball builds a hair stack on the foe. His referee gimmick: a **count-out / penalty** call (down-B?) not needed — the cat is the identity. | Without the cat his damage is low; cat on cooldown = plain brawler. |

(Roster currently also has no true grappler/puppeteer besides Mama and no spacing/tether fighter — Autori and Cam are the natural places to fill those gaps.)

## 5. Order of work (cheapest first, reuses existing states)

1. **Stop the clones** (biggest "stale" hit): Autori's own lasso/sombrero kit; Cannon's recoil kit. Both are visible reuse of another fighter today.
2. **Turn existing single-use specials into loops**: Patrick (shirts as ammo + stink pile), Jeff (stink/spotlight), Cam (cat follow-up), FreshToast2 (glide cancels + butter slick), Hero (puddles as persistent zones).
3. **Mama post-birth stance** and Jake's gut stages (both already have the state variables: `rig.belly_flat`, `gut`, `gut_to`, `bites`).
4. **Give everyone one hole** in STATS (kill power / weight / recovery) and widen the speed/weight spread once the identities are set.
5. **QA**: add a per-fighter identity block in `qa.gd _party` (the unique mechanic does what its name says), plus `tier`/`play` runs after each pass.

## 6. Status (implemented 2027-01-01)

Items 2–5 done with the user's archetypes (Vaquero all-rounder, Jake the poker high-risk/high-reward, Jeff quick ranged diva with lower KO power, Cam the erratic one, others keep their proposal); item 1 (Autori lasso/sombrero, Cannon blast dash) still open. Details, exact numbers and test proof: `docs/STATE_uniqueness.md`. Identity checks live in `qa.gd` mode `identity` (also run at the end of `party`).

## Sources
- GMTK, "How a Smash Bros. Fighter is Designed" (gmtk.substack.com/p/how-a-smash-bros-fighter-is-designed)
- Game Developer, "A Super Smash Bros.-inspired design, designed backwards" (Rivals of Aether, Fornace)
- VGU Interviews: Rivals of Aether
- Rivals II Workshop docs, Character Creation Styleguide (Archetypes)
- Rivals of Aether Workshop wiki, Character Archetypes
- SmashWiki, "Fighter ability" (character mechanics)
- Smash Labs, "The Archetype Triangle, Revamped"
