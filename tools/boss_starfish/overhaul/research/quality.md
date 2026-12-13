# Boss quality upgrade research: Jeff + Patrick (Godot 4.6, Blender 5.2 headless bpy)

Method: read build_jeff.py / build_patrick.py, project.godot, then researched (web) and ran 6 headless tests in Blender 5.2.0 LTS on this box (results marked **[TESTED]**). Items marked **[VERIFY]** were not confirmed and need a device/engine test. `[Rn]` = reference list at the end.

---------------------------------------------------------------------------------------------------------------------
## 0. Constraints and findings that change the plan

1. **Renderer is `gl_compatibility`** (project.godot lines 25-26, desktop AND mobile). Per Godot docs [R2]: no subsurface scattering, **no alpha-to-coverage with MSAA**, no FXAA/SMAA (MSAA 3D or SSAA only), no normal/roughness buffer, RGBA8 LDR colour (banding), 8 lights per mesh, 2 reflection probes per mesh, no SSR, no auto-instancing. [R4] says auto-instancing is Forward+ only anyway, so every surface = its own draw call. Consequences: hair/lash cutouts are hard-edged (Alpha Scissor or Hash only); skin "SSS" must be faked (Lambert Wrap diffuse [R1], baked redness, rim); keep surface count low.
2. **Pixel math (the budget reality).** Jeff is ~2.25 m with hat. At 350 px tall = 6.4 mm/px; at 1.5x (525 px) = 4.3 mm/px. Head ~0.32 m = 50 px (75 px at 1.5x). Eye opening ~30 mm = 5 px (7 px). Lips ~100 mm = 16 px (23 px). Tooth ~8 mm = 1.2 px (1.9 px). Silhouette area at 525 px is ~50-55k pixels (230 px wide x 525 x ~0.45 fill), so ~25k front-facing triangles already hit ~2 px per triangle. **Anything above ~100k total (front+back) is not resolvable at 350-525 px**; stitches, pores, sequins, thread twist (1-3 mm) are sub-pixel as geometry. Mobile tile GPUs get slower, not faster, below ~32 px/triangle [R9] (vertex/TA cost scales with triangle count; sub-pixel tris are discarded; quad shading waste [R10]). The user budget (300k) is therefore spent on: silhouette parts (>=1 px = >=5 mm), the face (close-up singing), and as a high-poly *source* that is baked down. Recommendation: **build once with a global quality scalar `Q`** (all segment counts multiply by Q): LOD0 (~200k, used when the camera cuts in on the singing face) and LOD1 (~60-80k, default at 350-525 px, ~35% of LOD0). Both come from the same script. [VERIFY] whether Godot's import "Generate LODs" is safe on skinned+blend-shape meshes; script-made LOD1 avoids the question.
3. **Biggest quality-per-triangle wins at ~350 px** (ranked): (1) silhouette geometry: hat brim/plume, hair clump layering, cape hem and folds, platform/heel, fingers, studs/spikes, mohawk, star-arm tips; (2) normal + AO/cavity + curvature bake from a high-poly source (Overwatch look is "AO and cavity maps ... a perfect bake", saves triangles [R43]); (3) material contrast via ORM (patent vs lame vs felt vs skin vs sequin) and a rim term; (4) the eye read: dark lash line + saturated iris + fixed catchlights + lid shape, and the mouth read: dark gradient mouth bag + white teeth + red lips; (5) round limbs (24-32 sides, ring per ~2 cm); (6) contact AO under hat brim/chin/cape baked to vertex colour or texture. Low value at this scale: pores, sequin discs, stitch geometry, tooth detail, >32-sided tubes.
4. **Blend shapes are expensive in Godot VRAM** [R7]: Godot stores every shape densely for every vertex (237 shapes: 97 MB vs 11 MB in Unity). Keep all shape keys on the face mesh only (the existing `Jeff_face` split is correct), cap at ~24-30 shapes, and drive jaw/eyes/tongue with bones, not shapes. Estimate (assuming ~24-30 B/vertex/shape [VERIFY]): 25k face verts x 26 shapes x 28 B = ~18 MB.
5. **[TESTED] Blender 5.2 headless facts**: Cycles CPU bake works with `-b` (DIFFUSE/NORMAL/ROUGHNESS/AO each ~0.8 s at 512 px on a 2k-tri sphere, 8 samples; result is an internal image, so call `img.save()`; ignore the old external-path bug [R13]). Geometry Nodes built purely in Python (`bpy.data.node_groups.new(...,"GeometryNodeTree")`, Poisson distribute -> Instance on Points -> Realize Instances) applies with `bpy.ops.object.modifier_apply` (23.2k tris from one 80-tri stone). Cloth sim + apply works headless (1.2k verts, 40 frames = 0.9 s) but a 7k-vert grid with self-collision at quality 8 took >6 minutes: simulate at low res, then Subdivide/Displace.
6. **[TESTED] glTF exporter facts (Blender 5.2)**: (a) one packed ORM image becomes `occlusionTexture` + `metallicRoughnessTexture` on the same texture index if you wire Image -> Separate Color (R occlusion via a node group named exactly `glTF Material Output` with an `Occlusion` float input, G rough, B metal -> Principled) ; (b) `use_backface_culling=False` (the default) exports `doubleSided:true`, which Godot imports as Cull Disabled (costly [R1]); set `mat.use_backface_culling=True` on everything but cape/hair-cards; (c) **alpha always exports as `alphaMode: BLEND`** even with `blend_method="CLIP"` and `alpha_threshold=0.5`: there is no MASK, so cutout materials must be fixed in Godot with an import post-script keyed on material names (`*_cut` -> ALPHA_SCISSOR, threshold 0.5, `*_hash` -> ALPHA_HASH); (d) PNG vs JPEG vs WebP for three 512 maps: 179 KB / 157 KB / 122 KB; (e) exporter property names in 5.2 include `export_influence_nb`, `export_all_influences`, `export_morph`, `export_morph_normal`, `export_try_sparse_sk`, `export_image_format`, `export_tangents`, `export_vertex_color`, `export_gn_mesh`, `export_meshopt_compression_enable`, `export_draco_mesh_compression_enable`.

---------------------------------------------------------------------------------------------------------------------
## 1. Per-character part-by-part upgrade list

Universal construction toolkit (bpy, all headless-safe):
- **Source/game split**: each part is built as (a) game mesh (the target tris below) and (b) a hidden high-poly twin (Subsurf/Remesh + Displace with procedural textures + GN-instanced micro detail, 0.5-2M tris, Blender-only), then `bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.01, max_ray_distance=0.0, normal_space="TANGENT", margin=16, margin_type="EXTEND")` per atlas group [R14][R15]. Blender's tangent space is OpenGL (+Y), which Godot requires [R1].
- **Seam ridge / piping / hem**: GN or `bpy.data.curves` bevel: a Bezier/poly curve along the edge loop of the shell + `bevel_depth` (1.2 mm seam, 2.5-3 mm hem, 4 mm piping), `bevel_resolution=2-3`, `taper_object` for tapered ribbons; `bpy.ops.object.convert(target="MESH")`. Existing `torso_top_hem` is already this idea (6-sided tube); generalise to a helper `hem_along(edge_loop, radius)`.
- **Rhinestones/studs/gems as instanced geometry**: GN group (tested): Distribute Points on Faces (Poisson, `Distance Min` = stone pitch) or Curve to Points (+ Align Rotation to Vector via the curve tangent) -> Instance on Points (Object Info of a 16-40 tri gem) -> Realize Instances -> `modifier_apply` [R16][R17][R18]. Rule: geometry only if >= ~5 mm (>= 1 px); smaller = baked normal/emission sparkle. Commercial refs for look: [R19][R20][R53].
- **Cloth folds**: low-res Cloth sim with pin group and Collision body (tested, 0.9 s), apply, then Subdivide + Displace; use for the cape only. Tight garments get *baked* wrinkles (static folds in a posed mesh look wrong in motion): Displace (Clouds/Musgrave, strength masked by joint-ring vertex groups at elbow/hip/knee/ankle) on the high twin -> normal bake. Pipeline refs [R46][R47].
- **Hair clumps (opaque, no alpha)**: scatter guide curves on the scalp (Poisson in UV), each a `CURVE` with `taper_object` + `bevel_depth`, flat profile (bevel_mode `PROFILE` or scale-y 0.3), 6-10 tris/segment; gradient root-to-tip from UV-V in the atlas (platinum -> hot pink for Jeff). Stylised highlight band painted in the texture at fixed V (cheaper and more reliable than anisotropy; Godot anisotropy needs tangents/flow map [R1]; [VERIFY] it works in Compatibility). Alpha only for <=6 flyaway sheets (Alpha Scissor + MSAA; **no alpha-to-coverage in Compatibility** [R2]). Hair-card theory: densest cards first, no stacked coplanar cards (overdraw/sorting) [R22][R23][R24][R25]; Blender card tools for reference: [R21][R26][R27][R55].
- **Bevel and normals**: Bevel modifier (width 0.4-1 mm, segments 2, `limit_method="WEIGHT"` or ANGLE 30 deg) on hard parts (gold, studs, teeth, hearts), Weighted Normal modifier (`keep_sharp=True`) [R52], smooth-by-angle as the existing scripts do. Applied before join.
- **UVs**: author UVs in the generators (u around, v along; hair clumps v = length) instead of Smart Project; for the rest `bpy.ops.uv.smart_project(angle_limit=66deg, island_margin=0.003)` then `bpy.ops.uv.pack_islands(margin=0.004, rotate=False)` per atlas group in Edit Mode (works with `-b`).

### 1A. Jeff (stylised human, drag look). Current ~13.6k tris. Plan ~215k (LOD0).

Materials target (surface count): face-mesh: `skin_face`, `eye`, `mouth_in`, `lash_brow` (4); body-mesh: `skin_body`, `costume` (ORM atlas: sequin top, lame pants, patent boots, felt hat, metals/gems, pride ribbon), `hair_opaque`, `hair_cut`, `cape` (double-sided), `lens` (alpha) (6); stain mesh: 1 (hidden). Total ~11 draws.

| Part (now in script) | Target tris | Construction in bpy | Material / texture plan | Refs |
|---|---|---|---|---|
| Head skin (ico subd4, 1280 facets, deformed ellipsoid) + ears (ico) + nose (7-vert pyramid) | 26k face mesh incl. ears, nose, neck cap | Replace ico with a quad-topology head: bmesh blockout from a cube-sphere or hand-placed loops, then Subsurf-and-apply, then place loops per section 2 (eye rings, mouth rings, nasolabial, zygomatic, jaw). Nose: nostril wings + alar crease + nostril cavities (dark inset, 150 tris); ears: helix/antihelix/concha as real sculpted folds via Displace on a 3k-tri ear, lobe with pierce hole for hoops. | `skin_face` 2048 albedo (painted blush, contour, lip line, brow base, glitter lid shadow, winged liner), 2048 normal (fine pore noise baked), 1024 ORM (AO baked, rough .5, no metal). Diffuse = Lambert Wrap + rim in Godot [R1]. | [R40][R32][R57] |
| Mouth cavity (rings + dark pocket) | 8k total mouth interior | Mouth bag as a closed shell behind the inner lip loop (see section 2); teeth/gums/tongue/palate separate meshes. | `mouth_in` 512: gradient dark red to near black (AO baked deep), gums pink glossy, teeth #fff6ee cavity-shaded, tongue with centre groove + papillae normal. | [R39][R41][R42] |
| Lips (two tube meshes `lip_top/lip_bottom`, 23x12) | included in face mesh (not separate) | Integrate into head topology: vermilion border + white roll loop, 6 rows across the lip, parting-line loop that rolls inward into the mouth bag; cupid's bow and philtrum columns as modelled ridges. Separate tubes show a seam against skin; the existing `fw_mouth/fw_up/fw_jaw` weight scheme carries over. | Lip colour in the face albedo (hot pink #ff2d8a gradient + gloss streak), spec via ORM roughness .15 on lips only. | [R23][R29] |
| Teeth (box + box), tongue (ico) | 3.2k teeth + 2k tongue | 8 upper + 8 lower teeth, each a bevelled subdivided cube (150-250 tris) on a dental-arch curve (centrals widest, canines slightly pointed); gum strip with scalloped festoons between teeth (bmesh strip, 1.5k); tongue 2k with centre groove. Upper = head bone; lower + tongue = jaw bone. | In `mouth_in` atlas. | [R39][R41] |
| Eyes (ico eye + ico pupil hidden in lens) | 5k both | Full eye stack, section 2: sclera 48x24 sphere, iris disc, cornea dome, tearline ring, caruncle; catchlight discs fixed to head. | `eye` 512 atlas shared L/R: sclera tint, iris radial fibres + limbal ring, painted pupil. | [R33][R35][R36][R37][R38] |
| Lids, lashes (4 tapered limbs per side), brows (single tube per side) | lids 4k, lashes 5k (36 per eye x 24-tri 3-sided blades), brows 2.5k | Lids with thickness and rounded margin (section 2). Lashes: tapered curved 3-sided blades, root verts weighted to lid margin, longer/curled at the outer corner (drag look). Brows: raised brow volume (100 tris) + ~40 tapered hair strokes per brow (opaque, per-stroke colour jitter). | `lash_brow` flat near-black #120812 with slight sheen; strokes get dark-brown gradient from UV-V. | [R56][R32][R43] |
| Heart shades (`heart` 14-pt extrusion, gold bridge, gold arms) | 8k | Frame: heart outline curve -> `bevel_depth` 2.5 mm tube with 8-12 sides, lens as bevelled inset shell, hinge blocks, temple arms with tapered ends, 40 rhinestones (GN along frame curve). **Design decision for you:** opaque lens hides the eyes the user wants visible during singing; options (a) tinted translucent lens (alpha ~0.5, own surface, Alpha Hash or Blend, small area) (b) shades pushed up on the hat band. | `lens`: pink #ff2d8a, rough .05, alpha .5; frame in `costume` metal (ORM B=1). | [R53] |
| Goatee (ico blob), sideburns (boxes) | 3k + 1k | Goatee as ~60 tapered clumps (opaque) + a darker skin-shadow patch; sideburns as 12 clumps each with hairline normal. | `hair_opaque` brown #5a3a22 / blond. | [R22] |
| Torso / arms / legs skin (loft 24/14/16 sides) | 23k body incl. hands | Same lofts but 28-32 sides and a ring per ~2 cm; keep welded arm/torso weighting scheme; add collarbone, deltoid-trapezius, pec/serratus/oblique forms and abs via the high twin displacement + bake (existing `ab_line` strips go away); knees/elbows get extra ring pairs. | `skin_body` 2048 (shares skin palette with face), normal baked muscle definition, AO baked, subtle red at knuckles/elbows/knees. | [R43][R40] |
| Hands (ico palm + 2-seg finger tubes) | 2 x 2.5k (in body) | Palm quad-loop mesh with knuckle bumps, 3 phalanges per finger (3 bevelled capsules welded to palm via bridge), thumb with metacarpal pad, nails as separate 150-tri gloss shells. | Nails: painted pink in `skin_body`, rough .1 patch via ORM. | |
| Crop top (`torso_top`, `torso_top_hem`, `chest_heart`) | 9k + 2k | Shell offset 3 mm from skin with sweetheart neckline (existing neckline function), rolled hem (existing tube, 8 sides), side-seam piping (curve bevel), under-bust seam, boning ridges, small gathered wrinkles at the waist from high-twin displacement. Heart: bevelled 1k + 40 rhinestone border. | `costume`: hex-scale sequin normal baked from a GN-instanced disc twin (see section 3) + magnetic sparkle in albedo + metallic .6-.75 with env reflection (ensure a reflection source, section 5); baked AO into albedo for creases. | [R19][R20][R57] |
| Gold hot pants + leg bands + bulge + belt + buckle | 11k | Shell 4-6 mm off skin, side seams as piping, hem rolls on leg bands, waistband with belt loop, 6-8 hip/crotch wrinkles via displacement bake, gold heart buckle 1k bevelled with 20 rhinestones, pride stripe belt as ribbon with weave normal. Keep the existing "bulge" proportions the user tuned. | `costume`: gold lame metallic .85, rough .2, rib/ripple normal; belt ribbon stripes in albedo. | [R46] |
| Boots (shaft loft + toe loft + platform + stiletto + heart + cuff) | 22k both | Shaft with ankle wrinkle ring folds, back seam piping, zipper track + pull tab, top cuff rolled 3 mm; toe box with stitched welt; platform with sole bevel and tread bevel; stiletto with taper + tip cap; heart appliqué bevelled with stitch border. | `costume`: pink patent #ff3fa4 (rough .15; Godot `clearcoat` [R1] [VERIFY in Compatibility]); white trim #fdf6ff. | |
| Pink cowboy hat (brim frustum 12 sides, crown 10 sides, 6 rainbow bands, plume, 5 gems) | 24k | Brim: curved profile loft (up-roll at sides, down at front/back) with 4 mm thickness, rolled edge tube and 3 rows stitch ridge; crown: pinch + centre dent by loop displacement; band: ribbon with weave + 6 pride stripes (existing colours) + buckle plate; plume: feather as shaft tube + 2 x ~40 barb ribbons per side tapered (opaque, curved), 5k; gems 5 x 300; hat sweat-band inside. Hat follows the `hat` bone already. | `costume` felt (rough .9, rim); plume in `hair_opaque`-like opaque pink w/ barb normal baked; gems emissive-tinted facets. | [R22] |
| Hair: back shell, pompadour sweep, hem solidify | 28k | Replace shell/sweep with ~350 opaque tapered clumps in 3 layers (base cap, mid clumps, outer rolls), pompadour roll built from 60 larger sweeps; pink tips by UV-V gradient. Under-brim hairline: 60 wispy flyaways as Alpha Scissor sheets only if needed. | `hair_opaque` atlas 1024 with painted strand lines and a stylised highlight band. | [R21][R22][R23][R24][R26][R54] |
| Pride cape (6 stripe cloth, 7x13 grid, solidify 1 cm) + clasps | 27k | Keep the stripe/material layout. Build at 14x60 cells per stripe, cloth-sim-drape over a body collider with pins at the shoulder arc (tested method), apply, Subdivide x1, Solidify 8-10 mm with hemmed edge (rolled 6 mm tube along bottom + sides), stripe seam piping; 2 clasps = bevelled gold discs with chain links (GN). Keep `cape.0-2` bone chain and its weights. | `cape` stripes 6 colours in one 1024 atlas (one surface instead of 6), cull disabled (the only double-sided cloth), normal = weave. | [R47][R46] |
| Wristbands, hoop earrings (8 limbs), shoulder studs | 5k | Wristband: rolled tube + stripe ribbon; hoops: single torus 12x32 (900 tris) + dangling heart charm; studs bevelled domes. | `costume`. | |
| Blush discs, drool, stain (shape-key parts) | 3k (unchanged logic) | Keep the "collapse at HIDE_AT" scheme, now on the face and stain meshes. Blush -> small 40-tri alpha overlay per cheek (animate `albedo_color.a` from script) instead of a shape key, saving VRAM. | `blush` alpha blend (only blended surface on the face). | |
| **Jeff total** | **~215k** | | | |

### 1B. Patrick (anthropomorphic pink/magenta starfish punk). Current ~14k tris. Plan ~190k (LOD0).

Surfaces: face-mesh: `skin_head`, `eye`, `mouth_in` (3); body: `skin_body`, `costume` (denim, tee, vest, boots, metals via ORM), `mohawk`, `tape` (alpha, only blended surface), `paper_print` (the rendered-head decal; keep the existing `tee_paper` texture) (5). ~8 draws.

| Part (now) | Target tris | Construction | Material / texture plan | Refs |
|---|---|---|---|---|
| Star head (STAR_M=4, STAR_K=6 dome, 10-pt outline, pole fan at front centre `fc`) | 34k face mesh | Rebuild as **quad topology that is radially continuous with the arms**: start from a cube-sphere or a 5-sided radial grid, put a regular quad face plate in front (planar-ish, for eyes/mouth) and flow loops from the plate outward down each arm axis (like ambulacral grooves), tips rounded with 4-6 rings. The current fan pole sits exactly where the eyes/mouth go, which is bad for shapes. Build outline with bmesh from `star_dir`, grid-fill the face plate, extrude 5 arm regions, Subsurf-apply, then Displace the high twin for tubercles. Keep tip 0 up (mohawk). | `skin_head` 2048 albedo (magenta base, yellow spots painted + raised, gradient darker at valleys and under arms), normal 2048 baked from granular/stippled high twin (sea-star "chocolate-chip" conical tubercles [R49]); AO baked. Lambert Wrap + warm rim. | [R48][R49][R40] |
| Spots (ico), spiny bumps | 40 yellow raised spots (40 tris) = 1.6k + 150 tubercles (cone 30 tris) = 4.5k | GN Poisson scatter on arm top faces, Instance on Points (cone/dome), density mask by vertex group (spine ridge along arm centre), apply. | Yellow #ffe36b dome mat from atlas; tubercles share `skin_head` hue shifted lighter. | [R49] |
| Eyes (ico eyeball subd3, flat ico pupil, ico lid) | 9k both (big derpy L, small R) | Eye stack scaled per eye; heavy half-lids with thick margin; dark plum #2e0c33 eye-shadow as lid texture, not a separate shell; catchlights fixed to head; pupils larger (derp). | `eye` 512, yellowish sclera, thick limbal ring. | [R33][R38][R37] |
| Mouth (flattened ico slit), 2 buck-tooth boxes, tongue ico, lip ring torus | 9.5k | Lips: thick rubbery lip rings (loops around a slit), inner lip rolls to mouth bag; 2 big buck teeth (500 tris each, bevelled with centre line); tongue 2.5k with fat tip; lip-ring torus (12x24) rides lower lip bone; 2 brow studs (bevelled dome). | `mouth_in` same recipe as Jeff; lips darker magenta. | [R39] |
| Mohawk (4 lime cones) | 5k | 30-40 liberty spikes from tapered 8-sided cones (~100 tris), root pad strip, tape strip across; GN scatter along a curve over the top arm. | `mohawk` lime #a8ff3e, rough .5, rim; base-to-tip gradient from UV-V. | |
| Torso (tee over), belly ico, navel | belly 4k + neck 1.5k | Belly as a soft quad-sphere sagging over the jeans; navel dimple modelled; neck ring loops (16 -> 24 sides). | `skin_body` shared atlas with head. | |
| Arms (upperarm/forearm 16 sides + elbow/wrist balls + wristband), arm spots, suckers (ico) | 20k both | Tapered starfish arm tubes at 28 sides, ambulacral groove ridge on the inner/lower side, tube feet as 120-tri cups (rim + inner dimple) in 2 rows (existing positions), joint balls merged by bridging (no separate balls: build one path loft like Jeff's `path_loft` so elbow bends on loops). | `skin_body` + `sucker` colour #fff0e0 in atlas. | [R49] |
| Hands (palm ico + finger limbs, 1.3x) | 2 x 2.5k | Chunky 4-finger + thumb, knuckle bumps, short bitten nails; spot on the palm. | `skin_body`. | |
| Tail / 5th arm (2 limbs + joint + spots + suckers) | 4k | One path loft with gradual taper, tube feet and spots as above. | `skin_body`. | |
| Tee (8-sided frustum for flat print face, `tee_shoulders`, sleeves) | 9k incl. paper | Keep the flat front panel for the printed paper; add collar rib, sleeve hems (rolled), side seams, cotton wrinkles on belly hem via displacement bake. Paper sheet: 1k with curled corners; 10 tape strips as slightly curved ribbons (1k, the only alpha). | `costume` white cotton (rough .8); `paper_print` the head render (keep 512-1024); `tape` alpha .38. | [R46] |
| Open vest (8-sided, no front face, studs, 6 spikes) | 11k | Vest as 24-sided shell with thickness 3 mm, raw edges (rolled), armholes, back seam, stitch ridge; 24 conical studs (60 tris) along both front edges, 6 shoulder spikes (160 tris each) as cones with a base ring; patches (safety-pin GN prop 400 tris) optional. | `costume` hot pink #ff2d95 (rough .45), studs chrome (ORM B=1). | [R46] |
| Choker + 8 studs + O-ring | 2.5k | Torus ring 12x24; belt-like strap with stitch ridge; conical studs. | `costume` black, chrome. | |
| Jeans (thigh/shin limbs 16 sides, pelvis frustum, bulge ico, knee-rip skin patches) + belt + 5 studs + knee tape | 28k | Jeans as a continuous loft hip-to-ankle (28 sides, ring per 2 cm), seam piping (outer + inseam), fly + pockets as shallow modelled panels, **real holes** at the knees (delete faces on the loft -> Solidify 2 mm -> frayed edge: 80 thin thread cards/capsules per hole), knee-skin visible through, fold stacks at knee/ankle/seat (displacement bake), belt 3k with loops. | `costume` black denim #2a2530 (rough .75, twill normal baked), threads lighter. | [R46][R47] |
| Boots (shaft 16 sides, box sole 4x12x2, toe box, 4 strap frustums, 4 buckle boxes) | 30k both | Tall platform boot shaft with ankle creases, thick lugged platform sole (tread bevel), toe cap, 4 straps as flat bands with stitch ridge and rounded-rect buckles (bevelled chrome, pin). Keep `toe.L/R` bone logic and ball position. | `costume`: black leather (rough .4, wrinkle normal), pink laces/straps, chrome buckles (metal .9). | |
| Misc (tape on knees/cheek, pins) | 3k | Tape ribbon strips with slight wave. | `tape`. | |
| **Patrick total** | **~190k** | | | |

---------------------------------------------------------------------------------------------------------------------
## 2. Face/head construction for close singing visibility

### Layered eye stack (both; separate meshes weighted to `eye.L/R` bones)
1. **Sclera**: UV sphere r, 48x24 (2.2k tris), poles facing front (+Y rotated to -Y in this project); off-white tint (never pure white) [R35]; AO baked darker toward the lids.
2. **Iris**: slightly concave disc inset ~0.08 r, 32-64 radial segments x 5 rings (pupil edge, collarette, mid, limbal), carries a 256 px radial-fibre normal+albedo; saturated colour (Jeff: hazel/teal contrast to pink; Patrick: thick limbal ring).
3. **Cornea**: transparent-looking dome (r x 1.02, 24x12 ~600 tris) on top. In Compatibility avoid alpha: render it **opaque and glossy as the sclera/iris outer layer with painted specular**, or omit and rely on catchlight discs. Pixar/Disney-style detached eye features exist as separate controllable assets [R32][R33][R34].
4. **Catchlights**: 2 small unshaded white discs (24 tris) parented to the *head* (not the eyeball), so highlights stay put when the eye aims; one soft at the upper-left, one tiny lower-right. This is the cheapest "alive" signal at 6 px eye width.
5. **Tearline / water line**: a thin strip (64-128 tris) along the lower lid margin, rough .05 slightly lighter, plus **caruncle** (pink blob 200 tris) in the inner corner [R35][R37].
6. **Lids with thickness**: eyelid opening edge loop -> extrude inward 2-3 mm (stylised 3-4 mm) -> bevel so the margin is a rounded tube of 6-8 radial segments; upper lid crease loop (supratarsal fold) 4-6 mm above; lower lid with bag loop. Upper and lower margin vertices are 1:1 matched so a blink meets without gaps. Lid pivot = eyeball centre; blink as **rotation about the eyeball centre**, not the straight slide used in `build_patrick.py` `face_key` (`lid(...)`). Eye socket cavity: dark back shell behind the lids so a blink/wide never exposes the skull. Lid-follow: eyeLookUp/Down moves lid margins ~20% of eye rotation.
7. **Lashes** (Jeff): 24 upper + 12 lower per eye, tapered curved 3-sided blades (~24 tris), root vertices at the lid margin, outer-corner lashes 2x longer and curled; weighted to lid verts so they ride blink and squint. Mesh blades avoid alpha sorting (Compatibility has no A2C [R2]). Lash cards are the alternative [R56] but need Alpha Scissor. Painted winged liner and shimmer shadow in the face albedo.
8. **Brows**: raised base volume + opaque hair-stroke blades; blend-shape-follow by sampling the face surface per shape (as `skin_follow` does).

### Lips + inner mouth (singing = mouth must read at 16-23 px width)
- Single head mesh; mouth region built as concentric loops (orbicularis oris): outer vermilion border, 3-5 rows across the lip, parting loop, inner lip loop that **rolls inward 3-5 mm**, then the mouth-bag shell closing behind the teeth (dark, AO-baked gradient so the throat is near black). Corner (modiolus) uses a 5-pole with the third/fourth loop flowing into the nasolabial fold and the dimple loop.
- Upper teeth fixed to head bone, lower teeth + tongue to the jaw bone; gums as scalloped strips; palate disc with rugae normal; tongue 2-2.5k tris, tip rolls up for L/N visemes. Mouth-open height at full "A" ~30 mm = 5 px, so contrast (dark bag, white teeth, red tongue) matters more than tooth detail.
- Jaw: `jawOpen` as **bone rotation** with corrective shape (not as a shape key), chin and lower-lip verts weighted ~1.0, lip corners ~0.3, cheeks ~0.1. This saves one full-mesh shape and avoids the dense-shape VRAM cost [R7].

### Jeff cheek / nasolabial forms (FACE_TOPOLOGY_PLAN.md in the repo already lists the muscle lines; implement them)
- Zygomatic loops: 2-3 diagonal loops from the cheekbone (below the lower-lid bag) to the mouth corner; nasolabial fold: loop from the nostril wing around to the corner, 1.5 mm groove at rest, deeper in `mouthSmile`; cheek apple volume (big grin) and a mouth-corner dimple; masseter/jaw loops following the jawline to the chin; forehead horizontal loops (frontalis) + glabella pair for brow-down; temporal loops tying into the hat band line. Refs: [R23][R40][R29].
- Nose: bridge loop pair, alar crease, nostril cavity loops (so `noseSneer` has loops to fold).

### Patrick's starfish equivalents (no nose/ears)
- Face plate = eyes + mouth region (see 1B). **Radial loops** run from the plate down each arm (replacing nasolabial/zygomatic); the two valleys either side of the mouth act as "cheeks" (`cheekPuff`/`cheekSquint` push those valley loops); the lowest valley under the mouth is the "jaw/chin" (jaw bone); the top arm loops frame the forehead/mohawk (brow-down moves the top-arm base loop); brow ridges: a raised arch over each eye with the brow studs seated on it.
- Eyes: much larger than Jeff's, mismatched size, heavy lids (the `derp` shape = lid droop + cross-eye + tongue out, now as bones/lid rotation).

### Blend shape set and topology notes (ARKit-compatible naming for future capture; lipsync keeps existing names)
ARKit 52 [R28][R30][R29][R31]: eyeBlink/LookUp/LookDown/LookIn/LookOut/Squint/Wide (L/R), browDown L/R, browInnerUp, browOuterUp L/R, cheekPuff, cheekSquint L/R, noseSneer L/R, jawForward/Left/Right/Open, mouthClose/Funnel/Pucker/Left/Right/SmileL/R/FrownL/R/DimpleL/R/StretchL/R/RollLower/RollUpper/ShrugLower/ShrugUpper/PressL/R/LowerDownL/R/UpperUpL/R, tongueOut.
- Implement as **bones** (eyes x2 look, jaw, tongue 2-3, lids 4) + **~24-26 shape keys** on the face mesh: eyeBlink L/R, eyeWide L/R, eyeSquint L/R, browDown L/R, browInnerUp, browOuterUp L/R, cheekPuff, cheekSquint L/R, noseSneer L/R, mouthClose, mouthFunnel, mouthPucker, mouthSmile L/R, mouthFrown L/R, mouthStretch L/R, mouthRollLower/Upper, mouthLowerDown L/R, mouthUpperUp L/R. Map existing viseme names (A/I, E, O, U, MBP, FV, LN) to weighted combos of these in Godot (`boss.gd` already drives by name; a lookup table in the lipsync data file keeps existing clips working).
- Topology requirements: (1) edge loops **concentric** around eyes (>= 3: lid margin, orbit ring, brow ring) and mouth (>= 4); (2) quads only in the deforming zones, triangles hidden in flat areas (forehead, behind jaw); (3) poles away from the mouth corners and lid corners; (4) lid vertex counts equal upper/lower (clean closure); (5) ~1 loop per 3-4 mm in lips and lids; (6) loops continue from mouth corner to cheek (smile direction) and from lid corner to nasolabial (squint); (7) keep eyes/teeth/tongue as rigid parts, never shape keys, so the face mesh stays small.

---------------------------------------------------------------------------------------------------------------------
## 3. Texture / bake pipeline (headless Blender 5.2 -> glTF -> Godot)

**Design**: skin+face atlas, costume atlas (single ORM-driven material), hair atlas, eye atlas, mouth atlas, cape atlas. Fewer, larger textures beat many 512s (draw calls and binds).

### 3.1 Script flow (tools/boss_*/bake_*.py, called after the geometry stage in the same process)
1. Build game meshes + hidden high-poly twins (names `*_HI`), same transform.
2. UV: generator-authored UVs; otherwise `bpy.ops.uv.smart_project` + `bpy.ops.uv.pack_islands(margin=0.004)` per atlas group (Edit Mode).
3. Add one target `ShaderNodeTexImage` per material (new 2048 image, `colorspace_settings.name` = "sRGB" for colour, "Non-Color" for data), make it the active node; select high -> active low.
4. Cycles settings: `scn.render.engine="CYCLES"; scn.cycles.device="CPU"; samples 8` (colour/normal), 64 (AO). **[TESTED]** `bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=16, margin_type="EXTEND")`, `type="NORMAL"` (+ `use_selected_to_active=True, cage_extrusion=0.01, max_ray_distance=0.0`), `type="ROUGHNESS"`, `type="AO"`. Metallic and curvature have no bake type: route Metallic (or Geometry "Pointiness") to Emission and bake `type="EMIT"`. Save each: `img.filepath_raw=...; img.file_format="PNG"; img.save()` (bake lands in an internal image, [R13] concerns external paths only).
5. Sequin/stitch/weave normal: model one repeating unit (hex disc cup + stitch dash) as GN-instanced high twin on the same UV area, bake NORMAL to the low shell, or paint the pattern tile in a procedural shader (Voronoi/Hex via math nodes + Bump) and bake NORMAL with the low mesh as its own target (works because the Bump node is in the shader graph; **[TESTED]** self-bake of a Checker->Bump normal).
6. Pack ORM with numpy (ships with Blender): `img.pixels.foreach_get(arr)`; R=AO, G=roughness, B=metal; because Godot AO only affects ambient light [R1], **also multiply a cavity/AO term (30-50%) into albedo** for the stylised look [R43].
7. Build final export materials: Principled with Base Color <- albedo, Normal Map node <- normal, ORM image -> Separate Color -> (R: node group `glTF Material Output`.Occlusion, G: Roughness, B: Metallic); `mat.use_backface_culling=True`; named `*_cut`/`*_hash` for alpha treatment in Godot (**[TESTED]** exporter writes BLEND for every alpha material; no MASK).
8. `bpy.ops.export_scene.gltf(filepath=..., export_format="GLB", export_image_format="AUTO" (PNG) , export_materials="EXPORT", export_skins=True, export_influence_nb=4, export_all_influences=False, export_morph=True, export_morph_normal=<True only if lips shading needs it>, export_try_sparse_sk=True, export_tangents=False, export_animation_mode="ACTIONS", export_apply=False)`; keep applying modifiers manually in the script like now. For smaller files try `export_meshopt_compression_enable` or Draco [VERIFY Godot 4.6 import support; do not use if unsupported]; WebP (`export_image_format="WEBP"`) was 32% smaller in the test but [VERIFY] Godot import of `EXT_texture_webp`.

### 3.2 Map sizes (VRAM per character at ETC2 + mips, Compatibility)
| Atlas | Albedo | Normal | ORM | Notes |
|---|---|---|---|---|
| Skin (face + body + hands) | 2048 | 2048 | 1024 | face gets >= 55% of UV area (face is ~75 px tall at 1.5x; 2048 gives >12 texels/px, can drop to 1024 face block if needed) |
| Costume (top, pants, boots, hat, metals, ribbons, denim, tee, vest) | 2048 | 2048 | 1024 | one material for all opaque costume |
| Hair | 1024 | 1024 | none (set roughness in material) | highlight band painted |
| Eye | 512 | 256 | none | shared L/R |
| Mouth interior | 512 | 256 | none | |
| Cape / paper print / tape | 1024 / 512-1024 / 256 | 512 | none | |
Rough VRAM: ETC2 RGB 2048 w/ mips ~2.8 MB; normal as RG EAC ~5.6 MB; 1024 ORM ~1.4 MB. Jeff ~ (2.8+5.6+1.4)x2 + hair 1.4+1.4 + eye/mouth/cape ~4 = ~27 MB; Patrick similar (~25 MB). Plus blend shapes ~18 MB (est.). Cut: normals to 1024 for body parts first.

### 3.3 Godot import settings
- Project: Compatibility; textures default = VRAM Compressed (ETC2 on mobile) [R5]; **High Quality (ASTC/BPTC) is Forward+/Mobile only** [R5], so it will not apply. Confirm the ETC2/ASTC import project setting is enabled for the Android export [VERIFY: `rendering/textures/vram_compression/import_etc2_astc`].
- Albedo/ORM: Compress Mode VRAM Compressed, Mipmaps Generate on, Detect 3D on; normal maps: Compress > Normal Map = Enable (RGTC/RG, blue ignored) [R5]; `Process > Size Limit` as a global emergency cap (e.g. 1024 on low devices) rather than re-authoring.
- glTF scene import: Embedded textures = **Extract Textures** (to get per-texture import settings) or Embed as Basis Universal (smaller, lower quality) [R6]; Ensure Tangents on (normal maps), Generate LODs off for skinned/blend-shape meshes until tested, Create Shadow Meshes on only if dynamic shadows are used [R6]; import script `EditorScenePostImport` renames/sets materials: `*_cut` -> `transparency = ALPHA_SCISSOR` (threshold 0.5, alpha antialiasing off in Compat), `*_hash` -> ALPHA_HASH, `lens`/`tape`/`blush` -> alpha with `render_priority` and `sorting_offset` set so they draw last [R3].
- StandardMaterial3D recipe per atlas: skin `diffuse_mode=LAMBERT_WRAP`, `rim` 0.3-0.5 tint 0.6; costume metal via ORM, `clearcoat` on boots only [VERIFY]; hair `specular_mode` cheap, `cull_mode` back; avoid per-pixel SSS (not in Compat [R2]); consider `shading_mode=PER_VERTEX` only for far LOD [R1].

---------------------------------------------------------------------------------------------------------------------
## 4. Budget tables (<= 300k each; target spend ~190-215k LOD0 plus ~65-75k LOD1 for default view)

### Jeff
| Group | LOD0 tris | LOD1 tris | Rationale (visible at 350-525 px) |
|---|---|---|---|
| Face mesh (head, lips, ears, nose) | 26k | 8k | Close-up singing; ~25k keeps loops for 24 shapes |
| Mouth interior (teeth, gums, tongue, bag) | 8k | 2.5k | Contrast, not detail |
| Eyes + lids + lashes + brows | 16.5k | 5k | Lash silhouette and lid shape sell the drag look |
| Heart shades | 8k | 3k | High-contrast silhouette |
| Hat (incl. plume) | 24k | 9k | Largest silhouette feature |
| Hair + goatee + sideburns | 32k | 12k | Silhouette layering; opaque clumps avoid alpha |
| Body skin + hands | 23k | 8k | Round limbs, collarbone/abs by normal bake |
| Crop top + chest heart | 11k | 4k | Hem/neckline silhouette; sequins in normal map |
| Hot pants + belt + buckle | 11k | 4k | Seam/hem silhouettes |
| Boots (both) | 22k | 8k | Platform/heel silhouette |
| Cape + clasps | 27k | 10k | Big moving silhouette, folds visible |
| Accessories (wristbands, hoops, studs) | 5k | 2k | |
| Stain/drool (hidden) | 3k | 1k | existing gag |
| **Total** | **~216k** | **~76k** | Reserve ~84k under the 300k cap |

### Patrick
| Group | LOD0 | LOD1 | Rationale |
|---|---|---|---|
| Star head (face mesh) | 34k | 10k | Radial arm loops + face plate; tubercles baked mostly |
| Eyes + lids + studs | 9k | 3k | Derp read = big eyes |
| Mouth (lips, buck teeth, tongue, ring) | 9.5k | 3k | |
| Tubercles/spots/mohawk | 11k | 4k | Silhouette spikes + yellow dots |
| Torso/belly/neck | 5.5k | 2k | |
| Arms + hands + tail + suckers | 29k | 10k | Starfish identity; suckers read at 1.3x hands |
| Tee + paper + tape | 9k | 3k | |
| Vest + studs + spikes + choker | 13.5k | 5k | Punk silhouette |
| Jeans + belt | 28k | 10k | Real knee holes, fold bake |
| Boots | 30k | 11k | Platform/straps/buckles |
| Misc | 3k | 1k | |
| **Total** | **~182k** | **~62k** | Reserve ~118k |

Overdraw/early-out guidance: do not exceed ~1 triangle per 2 pixels at the default distance; if the profile (see 5) is bad, drop to LOD1 as default and keep LOD0 for cut-ins only.

---------------------------------------------------------------------------------------------------------------------
## 5. Pitfalls

1. **Compatibility renderer**: no alpha-to-coverage, no SSS, no FXAA/SMAA; MSAA edges on Alpha Scissor will be hard [R2]. Avoid hair alpha; use opaque clumps. Transparent objects sort by node origin, not per-vertex; set `sorting_offset`/`render_priority` on lens/blush/tape and keep each on its own surface [R3][R4]. Alpha Hash dithers; Scissor is cheaper [R1].
2. **Exporter**: `doubleSided` default is true (verified); alpha always BLEND (verified, post-fix in Godot); `Material.use_nodes` is deprecated for Blender 6.0 (warning in 5.2, still works); AO needs the `glTF Material Output` group (verified); use one ORM image so Godot does not load three.
3. **Draw calls**: no auto-instancing outside Forward+ [R4], so merge to the surface counts above (<= ~11 per character, x2 if shadow pass is on). Never export one material per colour (Jeff has ~30, Patrick ~20 today; merge through atlas + vertex colour / ORM).
4. **Skinned mesh cost**: skinning and morphing can be very expensive on some platforms [R4]; limit to 4 influences (`export_influence_nb=4`) and keep bone count (~40 with face bones); consider disabling off-screen animation with `VisibleOnScreenNotifier3D`.
5. **Blend-shape VRAM** [R7]: split face mesh, cap shape count, no unused shapes (`bake_mesh_from_current_blend_shape_mix` or delete in Blender); the existing hidden-until-shape-key parts (drool, stain, blush) must stay on small meshes or become bones/alpha.
6. **Mobile limits**: 4096 max texture, power-of-two for repeating, 24-bit depth (Z-fight on coplanar layers: keep 0.3-0.5 mm offsets for decals above 0.5 mm, raise Camera near) [R3]; banding in LDR, add dither/noise in albedo gradients [R3].
7. **Metals in Compatibility**: metallic .75-.9 reflects the environment; if there is only a flat colour sky it looks black. Provide a sky/panorama or ReflectionProbe (2 per mesh in Compat [R2]) and cap metal at ~.6-.7 for sequins; use brighter albedo + painted sparkle.
8. **Sub-pixel detail**: tris below ~1 px are discarded or waste quad shading [R9][R10]; stitches/sequins/pores baked only.
9. **Hair cards**: stacking coplanar cards = overdraw and sorting errors [R23][R25]; each alpha sheet needs a unique Z offset or `depth_prepass`; hair physics intersections break the illusion [R22].
10. **Cloth sim**: slow with self-collision at 7k verts (6+ min tested); sim low-res (~1k verts, 1 s), subdivide after; pin groups must be set before baking [R47].
11. **GN apply**: unrealised instances vanish on apply; always Realize Instances first (tested) [R17].
12. **Normal bake**: cage_extrusion/ray distance too large bleeds; margin >= 16 px for 2048 with mips; keep high twin coincident with game mesh (hair clumps and cape need their own cages) [R15].
13. **Rig compat**: `HIDE_AT` collapse trick and `skin_follow` weights must be ported to the new topology; vertex-group transfer (`bpy.ops.object.data_transfer`) from the old head to new is not reliable for loops, so regenerate fw_* by region distance functions as the current script does.
14. **Contradiction to flag**: the brief says 300k and "quality, not smoothing", but at 350-525 px the resolvable ceiling is ~100k; the extra budget only pays off in close-ups. Run a device test before committing to LOD0 as the default.

---------------------------------------------------------------------------------------------------------------------
## References
Searches returned page titles/snippets; "[confirmed]" = page body read via fetch, otherwise "snippet only". I found no published triangle breakdowns for Fortnite skins (Epic's docs cover props only) and no ArtStation Patrick topology write-ups; style/shading references below are general.

[R1] https://docs.godotengine.org/en/4.6/tutorials/3d/standard_material_3d.html (confirmed)
[R2] https://docs.godotengine.org/en/stable/tutorials/rendering/renderers.html (confirmed)
[R3] https://docs.godotengine.org/en/stable/tutorials/3d/3d_rendering_limitations.html (confirmed)
[R4] https://docs.godotengine.org/en/stable/tutorials/optimization/optimizing_3d_performance.html (confirmed)
[R5] https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html (confirmed)
[R6] https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/import_configuration.html (confirmed)
[R7] https://forum.godotengine.org/t/extreme-vram-use-for-meshes-with-blendshapes/128808 (confirmed)
[R8] https://docs.godotengine.org/en/stable/tutorials/optimization/gpu_optimization.html (snippet)
[R9] https://docs.imgtec.com/performance-guides/graphics-recommendations/html/topics/triangle-size.html (confirmed)
[R10] https://www.microsoft.com/en-us/research/?p=159994 (snippet)
[R11] https://docs.blender.org/manual/en/5.1/addons/import_export/scene_gltf2.html (snippet; local 5.2 exporter tested)
[R12] https://gist.github.com/madjin/ef76cd93c7f9ea4290d173d3d2c98390 (snippet, bake-to-gltf outline)
[R13] https://projects.blender.org/blender/blender/issues/57143 (snippet)
[R14] https://docs.blender.org/api/blender_python_api_current/bpy.types.BakeSettings.html (snippet)
[R15] https://docs.blender.org/manual/en/4.2/render/cycles/baking.html (snippet)
[R16] https://docs.blender.org/manual/en/dev/modeling/geometry_nodes/instances/instance_on_points.html (snippet)
[R17] https://projects.blender.org/blender/blender/issues/85527 (snippet)
[R18] https://projects.blender.org/archive/blender-archive/src/commit/151a53110c3fe030cda2ade964bb37c19a77e4f3/scripts/startup/bl_operators/geometry_nodes.py (snippet)
[R19] https://blendermarket.com/products/procedural-sequin/docs (snippet)
[R20] https://superhivemarket.com/products/fabric-decorator (snippet)
[R21] https://www.cgchannel.com/?p=156171 and https://80.lv/articles/free-hair-cards-from-curves-setup-for-blender (snippet)
[R22] https://80.lv/articles/techniques-for-game-character-hair-creation (confirmed)
[R23] https://www.seeles.ai/features/tools/dcc-hair-cards-facial-topology-guide (snippet)
[R24] https://polycount.com/discussions/tagged/haircards (snippet)
[R25] https://cryengine.com/docs/static/engines/cryengine-3/categories/1114113/pages/15010972 (snippet)
[R26] https://yelzkizi.org/create-hair-cards-in-blender/ (snippet)
[R27] https://blenderartists.org/t/need-help-setting-up-uv-mapping-for-hair-cards-using-geometry-nodes/1492830 (snippet)
[R28] https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation (names listed from fetch + model knowledge)
[R29] https://docs.google.com/document/d/1L03xvTlsa8pJmjsbOZkJW3U2g-8DnJ4M-kelE4ktKdA/export?format=pdf (snippet; per-shape modelling notes)
[R30] https://arkit-face-blendshapes.com/ (fetch failed 503; cited by add-on)
[R31] https://extensions.blender.org/add-ons/arkit-blendshape-tools/ (snippet)
[R32] https://graphics.pixar.com/library/DFF (snippet)
[R33] https://history.siggraph.org/wp-content/uploads/2022/09/2017-Talks-Lopez_The-Eyes-Have-It-Comprehensive-Eye-Control-for-Animated.pdf (snippet)
[R34] https://graphics.pixar.com/library/InsideOut2Rig/paper.pdf (snippet)
[R35] https://anatomy4sculptors.com/?p=35605 (snippet)
[R36] https://wacom.com/en-ca/discover/draw/how-to-draw-eyes (snippet)
[R37] https://www.reallusion.com/Character-Creator/hd-eyes-eyelashes.html (snippet)
[R38] https://packtpub.com/en-au/product/sculpting-the-blender-way-9781801073875/chapter/chapter-7-making-eyeballs-7/section/creating-a-stylized-anime-eye-ch07lvl1sec65 (snippet)
[R39] https://www.oreilly.com/library/view/learning-blender-a/9780133886283/ch07lev2sec14.html and https://www.oreilly.com/library/view/learning-blender-a/9780133886283/ch07lev2sec28.html (snippet)
[R40] https://studio.blender.org/training/stylized-character-workflow/5d3a1ccafa5e1feb5a30783b (snippet; fetch 403)
[R41] https://origin-www.lynda.com/Blender-tutorials/Beginning-gums/2880136/2417188-4.html (snippet)
[R42] https://blenderartists.org/t/mouth-with-teeth-gums-tongue/1175489 (snippet)
[R43] Overwatch/stylised breakdowns: https://80.lv/articles/overwatch-technical-overview , https://80.lv/articles/character-artist-shares-how-overwatch-s-vendetta-was-sculpted-and-textured , https://80.lv/articles/001agt-004adk-designing-modeling-stylized-aloy , https://80.lv/articles/the-character-art-of-overwatch , https://80.lv/articles/making-a-full-character-with-weapon-for-overwatch-002mrs-004adk/ (snippets)
[R44] Arcane/Fortiche: https://80.lv/articles/a-closer-look-at-texturing-in-arcane , https://80.lv/articles/a-closer-look-at-texturing-in-arcane-part-2 , https://80.lv/articles/creating-arcane-s-vi-based-on-2d-concept-with-zbrush-maya-substance-3d-marmoset , https://80.lv/articles/3d-artist-recreates-arcane-s-ekko-with-substance-3d-blender , https://80.lv/articles/arcane-creators-show-how-face-riggind-was-done-for-show/ , https://www.redsharknews.com/why-netflixs-arcane-looks-so-good-how-fortiche-ramped-up-the-animation-pipeline (snippets: painted light/shadow baked into textures, sharp brush strokes, detail in eyes and hands)
[R45] Poly budgets: https://polycount.com/discussion/141061/polycounts-in-next-gen-games-thread , https://www.tripo3d.ai/tutorials/polycount-guide , https://forums.unrealengine.com/t/how-many-vertexes-for-a-mobile-game-char/482971 , https://dev.epicgames.com/documentation/fortnite/fortniteready-assets-best-practices-in-fortnite (snippets)
[R46] Cloth/garment: https://80.lv/articles/creating-adventurer-s-outfit-inspired-by-the-last-of-us-in-3d , https://blog.siggraph.org/?p=14847 , https://dev.epicgames.com/documentation/fortnite/making-a-sweater-with-marvelous-designer-in-unreal-editor-for-fortnite , https://littledica.artstation.com/projects/D5PANA , https://yaschan.artstation.com/projects/qA8KY2 , https://polycount.com/discussions/tagged/game-clothing/p1 (snippets)
[R47] https://www.blender.org/manual/en/physics/cloth/examples.html and https://docs.blender.org/api/3.6/bpy.types.ClothSettings.html (snippets)
[R48] Patrick fan models: https://www.renderhub.com/fantasy999d/patrick-star-spongebob , https://www.cgtrader.com/3d-models/character/other/patrick-starfish-low-poly-3d-model , https://www.sketchfab.com/3d-models/patrick-model-1f7c3643ebeb497682ddd7d3bad8b64b (listings only)
[R49] Sea star surface: https://en.wikipedia.org/wiki/Protoreaster_nodosus , https://www.nausicaa.fr/en/my-visit/animals/horned-seastar (snippets: conical tubercles, "chocolate chip" pattern; no URL found for Linckia or Pisaster skin)
[R50] https://godotshaders.com/shader/stylized-skin/ , https://godotshaders.com/shader/toon-shader-for-godot-4/ , https://studio.blender.org/blog/cartoon-character-shading-with-geometry-nodes (snippets)
[R51] https://developer.android.com/games/engines/godot/godot-renderers (snippet)
[R52] https://docs.blender.org/manual/th/5.0/modeling/modifiers/normals/weighted_normal.html (snippet)
[R53] https://borninstockholm.com/products/starlight-cowgirl-costume-white (costume reference: studded hat + rhinestone bodysuit)
[R54] https://yelzkizi.org/hair-cards-vs-strands-9-powerful-3d-hair-tips/ (snippet; unverified 20-30% claim ignored)
[R55] https://superhivemarket.com/products/cardify/docs , https://superhivemarket.com/products/curve-bstrands (snippets)
[R56] https://www.blendermarket.com/products/eyelashes-part-1---professional-realtime-hair-card- (snippet)
[R57] https://blog.unity.com/en/technology/making-of-the-heretic-digital-human-tech-package (snippet)
Local tests (scripts and outputs): /tmp/claude-0/s/737407623511/scratchpad/research/t/ (bake_test.py, exp_test.py, occ_test.py, alpha_test.py, gn_test.py, cloth_test.py)
