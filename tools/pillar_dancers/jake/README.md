# Jake (`jake.glb`, formerly `chili_dog_guy`), v5.2

Built to the user's concept sheet (2026-12-23) and renamed to **Jake** for the Techno Rave Disco Jungle Runner level (2026-12-24): charming ~29yo oval-square stubbly face with a crooked half-smile, expressive dark arched brows, warm hazel-brown eyes, messy chestnut-brown hair swept to his right, rich brown thin fur coat, plaid flannel, cream tee with a mustard splat, ripped charcoal jeans, dirty sneakers with his toes out of the left one, and everything he carries (minus the side-pocket steel gun per user spec). All of it is code: no downloaded models, only the MakeHuman base body (CC0).

## What he has
- About 126k tris in 7 meshes: `Head` (35 face shapes including `fat_face` with midline heal & `export_morph_normal=False` for clean Godot OpenGL3 expressions, brows and eyes included), `Hair`, `Body` (skin, jeans, tee, flannel), `Coat`, `Fur` (alpha-tested cards), `Acc` (props and shoes), `FX` (gold sparkles). 2048 px maps.
- Rig `ChiliRig`, 88 bones (including dedicated `belly` leaf bone for smooth progressive fatness expansion across Body/Coat/Fur/Acc without OpenGL3 blendshape issues, plus `jaw`, `eye_l/r`, `hair_front`, coat tails, `prop_chili_dog`, `prop_pocket_dog`, `prop_chest_pistol`, `prop_phones`, `prop_fanny_pack`, `prop_console`, `lanyard_1/2`).
- 13 looping clips: 10 original (`chili_idle`, `_eat`, `_gaming`, `_phonecheck`, `_walk`, `_run`, `_groove`, `_showoff`, `_shock`, `_celebrate`) + 3 Jake runner clips (`jake_run_eat`, `jake_shoot`, `jake_swell`). Every clip also acts with the face: it keys the 13 shapes in `moves.FACE`. A game that drives the mouth or `fat_face` itself must set the shapes after the AnimationPlayer has run.
- Props: big chili dog (right hand), tiny chest pistol coloured like a chili dog (with wavy mustard squiggle), three chest phones on clean crossbody harness, endless chili dog + sparkles in the right front pocket (no side-pocket steel pistol per user spec), unobstructed `PRETENDO BITCH 2` fanny pack with the console inside, sling pouch on his back.

## Pipeline (about 2 minutes on 4 cores)
1. `geo.py OUT.blend` builds every part, rigs it, and saves `OUT.blend` and `OUT.npz`. Needs `MPFB_DATA=.../mpfb2/src/mpfb/data`.
2. `tex.py OUT.npz TEXDIR 2 [head|body|coat|fur|acc ...]` paints the maps (2 = 2048 px; 1 = half size for tests). Run the parts side by side to save time.
3. `build.py OUT.blend TEXDIR GUY.blend GUY.glb` sets materials, bakes the clips, exports.

To look at him: `pose.py` puts one frame of a clip into a .blend, `view.py` renders it from named cameras (`tex=TEXDIR` for the textures).

## Files
| File | What it does |
|---|---|
| `shape.py`, `face.py`, `mh.py` | body and face recipe with a sculpt on top; the 34 face shapes; the MakeHuman reader |
| `base.py` | the body, the rig and its weights |
| `mesh.py` | lofts, tubes, straps, Catmull-Clark, skin weights |
| `head.py` | skin, eyes, hair clumps, brows |
| `clothes.py` | coat, sleeves, collar, pockets, fur cards, flannel, tee, jeans (draped with the cloth solver) |
| `shoes.py`, `props.py` | sneakers; everything he carries |
| `atlas.py`, `tex.py`, `mats.py` | where things lie in the maps; the painter; the materials |
| `moves.py` | poses, hand solver, clips, face acting, coat and lanyard swing |

## Good to know
- What the hands do is a number in the pose: `aR_dog` holds the dog level at `px, py, pz` from the shoulder (`bite` brings its end to his mouth), `aL_con` grips the console, `aL_tap` puts the index finger on the lit phone, `aL_pkt` sits in the coat pocket.
- The clumps of hair and most props share texture, so no shadows are painted there.
- The front coat tails follow the thighs, so the jeans do not come through the hem. No steam on the dog: add it as particles in the game.
