# What makes each move type good (Melee first, Ultimate second)

Reading the weights: every number (0-100, each type sums to 100) is MY judgement. "sourced" means a cited page credits that quality (in a best example) or blames its lack (in a worst one) for this type or a move of it; "own" means no such statement. No source found gives numeric weights or a consistent best/worst ranking per type, so best/worst picks are mine, backed by the quoted page reasons (SmashWiki = community opinion). Smashboards threads (403) and SuperCombo wiki (bot block) could not be read. Confidence is per type.
"f7" = first hit frame (60 fps); verified on the SmashWiki move page timing tables where given.

## Cross-type findings
1. Speed and low commitment decide neutral moves (jab, tilts, nair, grab, projectile). Reward (KB, damage) decides finishers (smashes, bair, some fairs), but only above a usability floor: Ganondorf up tilt (f81) and Bowser f-smash (f29) show kill power cannot buy back unlimited startup.
2. Startup a kill move can afford (Melee data points): f5 weak-to-medium kill (Fox up tilt, floaties ~120%); f7 strong, the ideal (Fox up smash, KO 75-90%); f10 strong with range (Marth f-smash, tipper under 100%); f14 very strong aerial, needs combo confirm or spacing (Knee, Ganondorf fair); f16 strongest meteor (Ganondorf dair, long reach of body); f29 punish/shield-break only (Bowser f-smash); f81 unusable. Rest is the exception: f1, huge KB, ~249 frames total, usable only because it confirms. Suggested budget (own): neutral moves <= f8; kill moves <= f12 raw, <= f16 if confirmable or disjointed.
3. Commitment = total frames / landing lag, not just startup. Link dair (50 / 25 L-cancelled) and Bowser uair are blamed for lag despite power. Every aerial weight assumes Melee L-cancel (halves landing lag); without it raise landing_lag further.
4. Knockback is two-sided with the Melee formula: low KB/BKB gives combos, but below tumble it is crouch-cancel / ASDI-down punishable (Fox dash attack and nair, Bowser f-tilt, Roy aerials). So score KB against the move's role at several percents, not "more is better". High base KB = reliable at low %; high growth = combos early, kills late (Fox up tilt).
5. Disjoint/range is the most common praise after speed (Marth), but not sufficient: Roy (sword, sourspots, bad KB), Marth up smash, Roy dash attack (hitbox timing not matching the animation).
6. Trade-offs to encode: range vs safety/startup (longer reach usually gets more lag; Samus grab); power vs duration (sex kicks: strong early, weak late); movement vs whiff safety (Raptor Boost); recovery distance vs startup/predictability/hitbox (Fire Fox, teleports); combo angle vs kill; damage vs combo-ability (more KB ends combos).
7. Shield safety depends on spacing, pushback and damage as well as end lag (Samus f-tilt -16 is safe spaced; Ganondorf up smash -3 with pushback).
8. A move's value depends on the kit: redundancy (Marth f-tilt loses to d-tilt) and what confirms into or out of it (Fox up smash, Rest). Score moves against the character's other options.
9. Global weighting over all types (own): startup and safety/landing lag first, then range/disjoint, then angle/KB in role, then damage. Raw damage is rarely the reason a move is praised.
Background: Sakurai's GDC 2004 talk frames moves as risk vs return (summary only, no frame specifics): https://gamedeveloper.com/marketing/postcard-from-the-gdc-2004-masahiro-sakurai-on-risk-and-reward . Frame advantage/safety concepts: https://critpoints.net/2023/02/20/frame-data-patterns-that-game-designers-should-know . Crouch cancel: https://www.ssbwiki.com/Crouch_cancel . L-cancel: https://www.ssbwiki.com/L-canceling

## Type pages consulted
https://www.ssbwiki.com/Neutral_attack https://www.ssbwiki.com/Forward_tilt https://www.ssbwiki.com/Up_tilt https://www.ssbwiki.com/Down_tilt https://www.ssbwiki.com/Dash_attack https://www.ssbwiki.com/Forward_smash https://www.ssbwiki.com/Up_smash https://www.ssbwiki.com/Down_smash https://www.ssbwiki.com/Neutral_aerial https://www.ssbwiki.com/Forward_aerial https://www.ssbwiki.com/Back_aerial https://www.ssbwiki.com/Up_aerial https://www.ssbwiki.com/Down_aerial https://www.ssbwiki.com/Grab https://www.ssbwiki.com/Throw https://www.ssbwiki.com/Projectile https://www.ssbwiki.com/Recovery https://www.ssbwiki.com/Side_special_move https://www.ssbwiki.com/Reflection https://www.ssbwiki.com/Counterattack https://www.ssbwiki.com/Charge


## jab  (confidence: medium)
For: Fastest close-range punish, pressure breaker, combo filler/finisher; for some, edge-guard and landing interrupt. Utility = disjoint/effects, mix-ups from stoppable strings.

Ranked: startup 35 [sourced], low end lag / shield safety 20 [sourced], cancel/follow-up 15 [sourced], horizontal range/disjoint 12 [sourced], utility 8 [sourced], active duration 6 [sourced], damage 4 [own]

Best:
- Ganondorf (Melee): frame 3, disjointed, electric hitlag; SmashWiki calls it a contender for best jab. https://www.ssbwiki.com/Ganondorf_(SSBM)/Neutral_attack
- Marth (Melee): range, large long-lasting hitbox; interrupts recoveries and approaches, strings into tilts. https://www.ssbwiki.com/Marth_(SSBM)/Neutral_attack
- Sheik / Fox (Melee): fast multi-part jabs ending in a rapid flurry; picked on my own judgement (pages only describe them). https://www.ssbwiki.com/Sheik_(SSBM)/Neutral_attack
Worst:
- Zelda (Melee): listed among tools that "suffer from a lack of applicable uses". https://www.ssbwiki.com/Zelda_(SSBM)
- Ultimate jabs as a class (design lesson, not one move): smaller hitboxes and flat angle removed most jab-cancel combos. https://www.ssbwiki.com/Neutral_attack
Counter-example: Speed alone: jabs are on average the fastest but shortest and weakest ground normal; low knockback can be crouch-cancelled and punished.

## forward_tilt  (confidence: medium)
For: Neutral poke, spacing, anti-approach, ledge poke (angled down).

Ranked: horizontal range/disjoint 28 [sourced], startup 22 [sourced], low end lag / shield safety 22 [sourced], launch angle 8 [sourced], hitbox size/coverage 8 [sourced], damage 7 [own], kill power 5 [own]

Best:
- Sheik (Melee): minimal startup/end lag (hit f5), sets up aerials, hits aerial approaches, despite short range. https://www.ssbwiki.com/Sheik_(SSBM)/Forward_tilt
- Samus (Melee): f5 and long reach, safe when spaced despite -16 on block; low-risk medium-reward poke. https://www.ssbwiki.com/Samus_(SSBM)/Forward_tilt
- Bowser (Melee): disjoint, long active, low commitment for him; staple. https://www.ssbwiki.com/Bowser_(SSBM)/Forward_tilt
Worst:
- Marth (Melee), relatively weak choice: not bad, but down tilt is preferred: less lag, more range. https://www.ssbwiki.com/Marth_(SSBM)/Forward_tilt
- Young Link (Melee vs 64): duration and damage cut (change note only; thin evidence it is bad). https://www.ssbwiki.com/Young_Link_(SSBM)
Counter-example: Range alone: Bowser f-tilt still loses to longer disjoints, extends his hurtbox on whiff and is crouch-cancellable at low knockback.

## up_tilt  (confidence: high)
For: Anti-air, juggle/combo starter, platform pressure; a kill option for some.

Ranked: vertical range 25 [sourced], startup 22 [sourced], launch angle 18 [sourced], low end lag / shield safety 15 [sourced], hitbox size/coverage 10 [sourced], kill power 10 [sourced]

Best:
- Marth (Melee): speed, large vertical disjoint, combos fast fallers, KOs floaties. https://www.ssbwiki.com/Marth_(SSBM)/Up_tilt
- Fox (Melee): f5, disjoint, low base / very high growth: combos early, KOs floaties ~120%. https://www.ssbwiki.com/Fox_(SSBM)/Up_tilt
- Kirby (64); Snake (Brawl): f4, safe, huge disjoint / fast, strong, big disjoint. https://www.ssbwiki.com/Up_tilt
Worst:
- Ganondorf (Melee): hit f81 of 114: only for shield break or very hard reads. https://www.ssbwiki.com/Ganondorf_(SSBM)/Up_tilt
- Bowser (Melee), flawed not worst: strong and fairly fast but very late interrupt (FAF), so whiffs are costly. https://www.ssbwiki.com/Bowser_(SSBM)/Up_tilt
Counter-example: Kill power alone: Ganondorf up tilt can KO from 0-30% and is still near-useless.

## down_tilt  (confidence: high)
For: Low poke/spacing tool, combo starter (low KB upward) or edge-guard (semi-spike); low profile.

Ranked: low end lag / shield safety 28 [sourced], horizontal range/disjoint 25 [sourced], startup 20 [sourced], launch angle 17 [sourced], hitbox size/coverage 5 [own], damage 5 [own]

Best:
- Marth (Melee): f7, interruptible f20, long reach; his safest approach tool, gimps spacies. https://www.ssbwiki.com/Marth_(SSBM)/Down_tilt
- Donkey Kong (Melee): like Marth: low risk, medium reward; little combo. https://www.ssbwiki.com/Donkey_Kong_(SSBM)/Down_tilt
- Fox (Melee); Roy (series): reach+speed+low profile, combo extension / disjoint, safe, semi-spike. https://www.ssbwiki.com/Fox_(SSBM)/Down_tilt
Worst:
- Link (Melee): very laggy, leaves a hole in front of him. https://www.ssbwiki.com/Link_(SSBM)
- Bowser (Melee): two hits do not link; the strong hit is its only merit (weak evidence). https://www.ssbwiki.com/Bowser_(SSBM)/Down_tilt
Counter-example: Range alone is not enough: Link page blames lag. Low knockback alone is not enough: crouch cancel.
Note: Roy semi-spike is from Smash 4 onward: https://www.ssbwiki.com/Down_tilt

## dash_attack  (confidence: medium)
For: Burst approach, whiff punish, tech-chase, combo starter / KO confirm.

Ranked: startup 22 [sourced], movement gained 22 [sourced], low end lag / shield safety 20 [sourced], launch angle 15 [sourced], active duration 8 [sourced], horizontal range/disjoint 8 [own], kill power 5 [own]

Best:
- Fox (Melee): f4, long travel, long late hit; combos into up smash / up air. https://www.ssbwiki.com/Fox_(SSBM)/Dash_attack
- Peach (Melee): fast, strong, lingering, little start/end lag; contender for best. https://www.ssbwiki.com/Peach_(SSBM)/Dash_attack
- Ness (Melee); Snake (Ultimate): multi-part combo tool / fast, intangible arm, high base KB, burst range. https://www.ssbwiki.com/Ness_(SSBM)/Dash_attack
Worst:
- Bowser (Melee): punishable from startup and end lag, no late KO. https://www.ssbwiki.com/Bowser_(SSBM)/Dash_attack
- Roy (Melee): active frames end before the sword swing shows: coverage mismatch. https://www.ssbwiki.com/Roy_(SSBM)/Dash_attack
Counter-example: Speed and travel are not enough: Fox dash attack is unsafe on hit at low % (end lag, low KB); Marth has reach but whiff/weak hit is heavily punishable https://www.ssbwiki.com/Marth_(SSBM)/Dash_attack

## forward_smash  (confidence: high)
For: Main grounded kill move on hard reads/punishes and shield break; edge-guard.

Ranked: kill power 32 [sourced], startup 20 [sourced], horizontal range/disjoint 20 [sourced], low end lag / shield safety 13 [sourced], hitbox size/coverage 10 [sourced], damage 5 [own]

Best:
- Marth (Melee): hit f10, reach, huge tipper KB, large sweet spot, edge-guards; best-tier. https://www.ssbwiki.com/Marth_(SSBM)/Forward_smash
- Link (Melee), weaker pick: smashes have decent power with acceptable start-up and cool-down. https://www.ssbwiki.com/Link_(SSBM)
- Mario (Melee): good range and visible, easy sweet spot. https://www.ssbwiki.com/Mario_(SSBM)
Worst:
- Bowser (Melee): hit f29, interrupt f66: KOs 18-38% charged but laggy. https://www.ssbwiki.com/Bowser_(SSBM)/Forward_smash
- Ness (Melee): needs the bat-tip sweet spot to KO; weak smash set. https://www.ssbwiki.com/Ness_(SSBM)
Counter-example: Kill power alone: Bowser f-smash is the strongest single-hit smash and still situational.

## up_smash  (confidence: high)
For: Vertical kill, combo finisher, out of shield, anti-air/platform.

Ranked: kill power 28 [sourced], startup 22 [sourced], low end lag / shield safety 15 [sourced], vertical range 15 [sourced], hitbox size/coverage 8 [sourced], cancel/follow-up 7 [sourced], utility 5 [sourced]

Best:
- Fox (Melee): f7, huge vertical KB (KO 75-90%), many confirms. https://www.ssbwiki.com/Fox_(SSBM)/Up_smash
- Ganondorf (Melee): top damage, low end lag (interrupt f40), -3 on shield with pushback. https://www.ssbwiki.com/Ganondorf_(SSBM)/Up_smash
- Bowser (Melee): intangible body, long hitbox. https://www.ssbwiki.com/Bowser_(SSBM)/Up_smash
Worst:
- Marth (Melee): weak KB, no tip hitbox, high end lag. https://www.ssbwiki.com/Marth_(SSBM)/Up_smash
- Ness (Melee): among weakest up smashes. https://www.ssbwiki.com/Ness_(SSBM)
Counter-example: Vertical reach and a sword are not enough (Marth).

## down_smash  (confidence: medium)
For: Both-sides panic/roll punish, edge-guard (low angle), OTG.

Ranked: startup 28 [sourced], hitbox size/coverage 25 [sourced], launch angle 15 [sourced], low end lag / shield safety 15 [sourced], kill power 12 [sourced], damage 5 [sourced]

Best:
- Sheik (Melee): fast, long, near safe on shield; panic and low edge-guard despite little KO. https://www.ssbwiki.com/Sheik_(SSBM)/Down_smash
- Peach (Melee): very fast; huge damage vs crouch cancel. https://www.ssbwiki.com/Peach_(SSBM)/Down_smash
- Jigglypuff (0 degree angle); Wolf / Game&Watch (Ultimate): very low trajectory; big, strong, low end lag. https://www.ssbwiki.com/Down_smash
Worst:
- Young Link (Melee): lacks sweet spots, "pathetic" sourspot damage/KB. https://www.ssbwiki.com/Young_Link_(SSBM)
- Ness (Melee): among weakest of its kind. https://www.ssbwiki.com/Ness_(SSBM)
Counter-example: Power alone: Bowser down smash is strong but short, SDI-able and laggy https://www.ssbwiki.com/Bowser_(SSBM)/Down_smash

## neutral_air  (confidence: high)
For: All-round: approach, combo breaker, out of shield, ledge trap, late-hit combos.

Ranked: startup 22 [sourced], landing lag 22 [sourced], active duration 18 [sourced], hitbox size/coverage 13 [sourced], low end lag / shield safety 10 [sourced], launch angle 10 [sourced], kill power 5 [own]

Best:
- Fox (Melee): f4, hitbox to f31, strong early, about 0 on shield. https://www.ssbwiki.com/Fox_(SSBM)/Neutral_aerial
- Peach (Melee): f3, both sides, out of shield, edge-guard. https://www.ssbwiki.com/Peach_(SSBM)/Neutral_aerial
- Link (series); Luigi (Melee on): lingering, little lag / fast combo breaker with low landing lag. https://www.ssbwiki.com/Neutral_aerial
Worst:
- Ganondorf (Melee): only 4 active frames, no reach, more lag than Falcon version. https://www.ssbwiki.com/Ganondorf_(SSBM)/Neutral_aerial
- Bowser (Melee): low KB, niche combo extension. https://www.ssbwiki.com/Bowser_(SSBM)/Neutral_aerial
Counter-example: Fast startup is not enough: Ganondorf has the same startup as Falcon; Fox nair itself is beaten by crouch cancel.

## forward_air  (confidence: high)
For: Spacing/approach wall, combo extender or finisher, edge-guard.

Ranked: horizontal range/disjoint 22 [sourced], landing lag 18 [sourced], startup 15 [sourced], launch angle 15 [sourced], kill power 15 [sourced], hitbox size/coverage 10 [sourced], low end lag / shield safety 5 [own]

Best:
- Marth (Melee): f4, disjoint, landing lag 15/7, chains, wall off stage. https://www.ssbwiki.com/Marth_(SSBM)/Forward_aerial
- Captain Falcon knee (Melee): f14; enormous clean-hit KB, combo finisher; SHFFL-able. https://www.ssbwiki.com/Captain_Falcon_(SSBM)/Forward_aerial
- Sheik (Melee): quick semi-spike with high KB; gimps and finishes. https://www.ssbwiki.com/Sheik_(SSBM)/Forward_aerial
Worst:
- Roy (Melee): weak KB, sourspots, cannot KO under 200%. https://www.ssbwiki.com/Roy_(SSBM)
- Bowser (Melee), flawed: page praises it as his best; Bowser aerials overall called laggy. Weak "worst" evidence; Zelda short-hop aerials are another candidate. https://www.ssbwiki.com/Bowser_(SSBM)
Counter-example: Range alone: Roy has a sword and still a poor aerial. Speed alone: Ganondorf fair (f14) is great through range, disjoint and base KB https://www.ssbwiki.com/Ganondorf_(SSBM)/Forward_aerial

## back_air  (confidence: medium)
For: Strongest aerial on average: finisher, edge-guard wall, defensive out of hitstun.

Ranked: kill power 24 [sourced], horizontal range/disjoint 20 [sourced], startup 17 [sourced], landing lag 12 [sourced], launch angle 12 [sourced], active duration 10 [sourced], hitbox size/coverage 5 [own]

Best:
- Jigglypuff (Melee): hitbox about twice leg length, low cooldown: Wall of Pain. https://www.ssbwiki.com/Jigglypuff_(SSBM)/Back_aerial
- Fox (Melee): fast sex kick, KO early hit, edge-guard, shield pressure. https://www.ssbwiki.com/Fox_(SSBM)/Back_aerial
- Sheik (Melee); Kirby (series): fast, sweet spot KO, weak hit combos / fast KO wall. https://www.ssbwiki.com/Sheik_(SSBM)/Back_aerial
Worst:
- Roy (Melee): aerials cannot KO reliably. https://www.ssbwiki.com/Roy_(SSBM)
- Ness (Melee): strong but short range. https://www.ssbwiki.com/Ness_(SSBM)
Counter-example: Kill power alone: Ness back air is strong yet range-limited.

## up_air  (confidence: medium)
For: Juggle, platform pressure, catch landings, top-blast kill.

Ranked: launch angle 22 [sourced], vertical range 18 [sourced], startup 18 [sourced], landing lag 18 [sourced], kill power 14 [sourced], hitbox size/coverage 10 [sourced]

Best:
- Captain Falcon (Melee): big range, great frame data, chains into itself and knee. https://www.ssbwiki.com/Captain_Falcon_(SSBM)/Up_aerial
- Fox (Melee): very strong, confirmed from up throw. https://www.ssbwiki.com/Up_aerial
- Sheik (Melee): follow-up from down throw on floaties (KO setup). https://www.ssbwiki.com/Sheik_(SSBM)/Down_throw
Worst:
- Bowser (Melee): very slow, huge landing lag unless set up. https://www.ssbwiki.com/Bowser_(SSBM)/Up_aerial
- Link (Melee): high-lag up air. https://www.ssbwiki.com/Link_(SSBM)
Counter-example: Power alone: Bowser up air KOs very early and is still very situational.

## down_air  (confidence: high)
For: Meteor/spike edge-guard, or combo/approach tool (drill, Falco).

Ranked: launch angle 25 [sourced], startup 20 [sourced], landing lag 17 [sourced], active duration 13 [sourced], kill power 10 [sourced], hitbox size/coverage 10 [sourced], low end lag / shield safety 5 [own]

Best:
- Falco (Melee): f5, 20 active, spikes; combos; called best non-special move. https://www.ssbwiki.com/Falco_(SSBM)/Down_aerial
- Marth (Melee): wide disjoint covers low recoveries, Ken combo. https://www.ssbwiki.com/Marth_(SSBM)/Down_aerial
- Ganondorf (Melee): f16, strongest meteor, big hitbox, easy to recover from doing it. https://www.ssbwiki.com/Ganondorf_(SSBM)/Down_aerial
Worst:
- Link (Melee): landing lag 50 (25 L-cancelled): rare despite KO 80-100%. https://www.ssbwiki.com/Link_(SSBM)/Down_aerial
- Zelda (Melee): lack of applicable uses. https://www.ssbwiki.com/Zelda_(SSBM)
Counter-example: Kill power alone: Link down air.

## grab  (confidence: high)
For: Beats shield; out of shield; gateway to throws. "cancel" here = quality of follow-up (throw set), "movement" = dash grab / dash-dance reach.

Ranked: horizontal range/disjoint 30 [sourced], startup 22 [sourced], cancel/follow-up 20 [sourced], low end lag / shield safety 18 [sourced], movement gained 10 [sourced]

Best:
- Marth (Melee): longest non-tether grab; throws lead to biggest combos; dash-dance grab. https://www.ssbwiki.com/Marth_(SSBM)/Grab
- Sheik (Melee): grab into tech-chase/aerial follow-ups (value comes from down throw). https://www.ssbwiki.com/Sheik_(SSBM)/Down_throw
- Ness/ DK (Melee) for throws: excellent throw utility (but see counter). https://www.ssbwiki.com/Ness_(SSBM)
Worst:
- Samus (Melee): very long but extremely laggy on whiff. https://www.ssbwiki.com/Samus_(SSBM)
- Kirby / Pichu (Melee): "one of the worst grab games" / third shortest range. https://www.ssbwiki.com/Kirby_(SSBM)
Counter-example: Range alone: Samus. Good throws alone: Ness has second shortest range, so cannot use them.

## throws  (confidence: high)
For: Convert a grab into combo/tech-chase (down, up), edge-guard position or kill (back/forward/up). "angle" includes DI-resistance and stage position; "cancel" = follow-up time (end lag vs hitstun); safety = cannot be punished/weight-dependent speed.

Ranked: launch angle 35 [sourced], cancel/follow-up 30 [sourced], kill power 18 [sourced], damage 10 [sourced], low end lag / shield safety 7 [sourced]

Best:
- Sheik down throw (Melee): guaranteed tech-chases; KO set-ups on floaties. https://www.ssbwiki.com/Sheik_(SSBM)/Down_throw
- Fox up throw (Melee): chain grab, into up air/up tilt/up smash. https://www.ssbwiki.com/Fox_(SSBM)/Up_throw
- Marth up throw; Mewtwo up throw (Melee): chain grab/juggle; strongest throw, KO ~120%. https://www.ssbwiki.com/Marth_(SSBM)/Up_throw
Worst:
- Kirby (Melee): borderline unusable. https://www.ssbwiki.com/Kirby_(SSBM)
- Falco (Melee): laser knockback in throws gives few reliable follow-ups. https://www.ssbwiki.com/Falco_(SSBM)
Counter-example: Strength alone: weak-knockback throws are often the better ones (combo starters).

## projectile  (confidence: medium)
For: Control space, force approach, disrupt, edge-guard. safety = low lag / cancellable on landing; utility = causes flinch, priority, stops double jump.

Ranked: low end lag / shield safety 30 [sourced], startup 20 [sourced], horizontal range/disjoint 20 [sourced], utility 15 [sourced], launch angle 8 [sourced], damage 7 [own]

Best:
- Falco laser (Melee): short hop cancels lag, flinch, approach+combo; considered one of/the best. https://www.ssbwiki.com/Falco_(SSBM)/Neutral_special
- Peach turnips (Melee): held, thrown on demand, assists combos and gimps. https://www.ssbwiki.com/Peach_(SSBM)/Down_special
- Sheik needles (Melee); Yoshi Egg Throw: no landing lag in air (ground version laggy) / arcing, hits ledge stallers. https://www.ssbwiki.com/Sheik_(SSBM)
Worst:
- Bowser Fire Breath (Melee): high start and end lag, short reach; "possibly the worst projectile". https://www.ssbwiki.com/Bowser_(SSBM)
- Zelda Din's Fire / Ness specials (Melee): laggy, weak, predictable. https://www.ssbwiki.com/Zelda_(SSBM)
Counter-example: Range alone: Din's Fire. Speed alone: Fox laser is fast but no longer flinches in Melee https://www.ssbwiki.com/Fox_(SSBM)

## recovery_up_special  (confidence: high)
For: Return to stage. movement = distance AND angle choice; utility = intangibility/armour/hitbox vs edge-guard; cancel = ledge snap / act after; coverage = mix-ups/unpredictability. OoS use is a secondary bonus.

Ranked: movement gained 45 [sourced], utility 25 [sourced], hitbox size/coverage 15 [sourced], cancel/follow-up 10 [sourced], startup 5 [sourced]

Best:
- Fox Fire Fox + Illusion (Melee): long, any angle, hitbox, mix-ups. https://www.ssbwiki.com/Recovery ; https://dignitas.gg/articles/recovery-101-top-tiers
- Pikachu Quick Attack (series recovery page): huge distance, invincibility, not directly edge-guardable. https://www.ssbwiki.com/Recovery
- Samus (Melee) toolkit; Jigglypuff jumps: many options, hard to gimp (recovery as a whole, not just up special). https://www.ssbwiki.com/Samus_(SSBM)
Worst:
- Link Spin Attack (Melee): very poor distance and vulnerable; "arguably worst" (yet a good KO move). https://www.ssbwiki.com/Recovery
- Ness PK Thunder (Melee): slow, easily edge-guarded, lost if it hits something. https://www.ssbwiki.com/Recovery
Counter-example: Distance alone: Fire Fox is slow-starting and predictable; Mewtwo/Zelda teleports go far but lack hitbox https://www.ssbwiki.com/Mewtwo_(SSBM)

## command_grab  (confidence: low)
For: Unshieldable special grab: mix-up, combo or kill, sometimes sacrificial.

Ranked: startup 25 [sourced], low end lag / shield safety 25 [own], horizontal range/disjoint 20 [own], cancel/follow-up 15 [sourced], kill power 10 [sourced], movement gained 5 [sourced]

Best:
- Bowser Koopa Klaw (Melee): grabs close / hits far, combo and KO tool, transcendent hitbox. https://www.ssbwiki.com/Bowser_(SSBM)
- Ganondorf Flame Choke (Brawl on): beats shield, follow-ups / sacrificial KO (Ultimate mainly). https://www.ssbwiki.com/Flame_Choke
- Ganondorf Dark Dive (Melee), partial: grab recovery, keeps jump options if connects, but weak at low %. https://www.ssbwiki.com/Ganondorf_(SSBM)
Worst:
- Captain Falcon Falcon Dive as grab (Melee): little distance when recovering (recovery weakness, not grab). https://www.ssbwiki.com/Recovery
- Ganondorf Dark Dive at low %: so little base knockback it can be a net negative. https://www.ssbwiki.com/Ganondorf_(SSBM)
Counter-example: Unblockability alone: Dark Dive.
Note: Evidence thin; weights mostly judgement.

## side_special_movement  (confidence: medium)
For: Burst approach and horizontal recovery.

Ranked: movement gained 30 [sourced], low end lag / shield safety 25 [sourced], startup 15 [own], launch angle 10 [sourced], utility 10 [sourced], cancel/follow-up 10 [sourced]

Best:
- Fox Illusion (Melee): fast horizontal recovery, shortenable for mix-ups (attack itself very weak). https://www.ssbwiki.com/Fox_(SSBM)/Side_special
- Captain Falcon Raptor Boost (Melee): combo starter, meteors in air, step-back startup evades. https://www.ssbwiki.com/Captain_Falcon_(SSBM)/Side_special
- Jigglypuff Pound (Melee): extends recovery greatly. https://www.ssbwiki.com/Recovery
Worst:
- Raptor Boost on whiff (same move, its flaw): about 45 frames of end lag, helpless off edges. https://www.ssbwiki.com/Captain_Falcon_(SSBM)/Side_special
- Ganondorf Gerudo Dragon (Melee): very unsafe on whiff, helpless in air. https://www.ssbwiki.com/Ganondorf_(SSBM)
Counter-example: Movement and combo reward are not enough if whiffing is a free punish.

## reflector_counter  (confidence: medium)
For: Reflector: anti-projectile. Counter: read-based punish. The best Melee one (Fox shine) is valued as a frame-1 attack, not as a reflector. Score the two separately if possible.

Ranked: startup 35 [sourced], utility 25 [sourced], low end lag / shield safety 20 [sourced], cancel/follow-up 10 [sourced], kill power 5 [own], launch angle 5 [sourced]

Best:
- Fox shine (Melee): frame 1, set KB, semi-spike, jump-cancel; widely considered the best move. https://www.ssbwiki.com/Fox_(SSBM)/Down_special
- Falco shine (Melee): pops up for combos, jump-cancel. https://www.ssbwiki.com/Falco_(SSBM)
- Mario Cape (Melee): reverses and gimps recoveries; "best edge-guarding weapon". https://www.ssbwiki.com/Mario_(SSBM)
Worst:
- Marth / Roy Counter (Melee): punishable, easy to whiff, little follow-up, 7% set damage. https://www.ssbwiki.com/Marth_(SSBM)/Down_special
- Mewtwo Confusion as reflector (Melee): "disfunctional reflector". https://www.ssbwiki.com/Mewtwo_(SSBM)
Counter-example: Reflecting alone is not what makes shine great; counter utility alone leaves Marth Counter rarely used.

## charge_neutral_special  (confidence: low)
For: Stored kill threat. utility = storable charge, chargeable in air, kept after hit; cancel = shield/roll out of charging.

Ranked: utility 25 [sourced], kill power 25 [sourced], startup 20 [sourced], low end lag / shield safety 15 [sourced], horizontal range/disjoint 10 [own], cancel/follow-up 5 [sourced]

Best:
- Samus Charge Shot (Melee): storable, becomes one of her strongest attacks. https://www.ssbwiki.com/Samus_(SSBM)
- DK Giant Punch (series): stored; full charge faster; armour in Brawl. https://www.ssbwiki.com/Charge
- Mewtwo Shadow Ball (Melee): air-chargeable, KO potential, kept through up-special interrupt. https://www.ssbwiki.com/Mewtwo_(SSBM)
Worst:
- Ganondorf Warlock Punch (Melee; not storable): only shield-break use: too committal. https://www.ssbwiki.com/Ganondorf_(SSBM)/Neutral_special
- Zelda/Kirby-type non-stored wind-ups: own judgement, no source. https://www.ssbwiki.com/Charge
Counter-example: Power alone: Warlock Punch.

## trap_item_special  (confidence: low)
For: Persistent stage control, combo extension, combo breaking, recovery aid. utility = can be held/thrown/reused; duration = persistence.

Ranked: utility 30 [sourced], active duration 20 [own], low end lag / shield safety 15 [own], cancel/follow-up 15 [sourced], launch angle 10 [own], damage 10 [own]

Best:
- Link bombs (Melee): zoning and recovery refresh. https://www.ssbwiki.com/Link_(SSBM) ; https://www.ssbwiki.com/Recovery
- Peach turnips (Melee): held item, combos and gimps. https://www.ssbwiki.com/Peach_(SSBM)/Down_special
- Snake grenade (Brawl on): frame-1 combo breaker, mobility aid. https://www.ssbwiki.com/Hand_Grenade
Worst:
- Sheik Chain (Melee; tether special, closest case): low damage, high lag, almost never used. https://www.ssbwiki.com/Sheik_(SSBM)
- Self-harm / opponent-usable items: own judgement: anything the enemy can pick up or reflect. https://www.ssbwiki.com/Projectile
Counter-example: Persistence alone: a laggy set-up is never got out under pressure (own judgement).
Note: Melee barely has true traps; weights mostly judgement.
