# Shumbark Studio 3D 0.0.42: physical materials and presets

Date: 2026-10-31. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.42 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.41
(`eee2beb`).

The second release of the realistic rendering plan
(`docs/design/foundations/2026-10-31-realistic-rendering-plan.md`), with the
owner's additions after 0.0.41: material presets in the Material Editor and
quality presets in Render Setup.

## What was built

- **Map channels** (`textures/maps.ts`, `textures/cache.ts`,
  `document/materials.ts`): Glossiness, Metalness, Self-Illumination,
  Opacity and Normal join Diffuse Color and Bump, each with an amount.
  Channels that read levels (Glossiness, Metalness, Opacity, Bump) bake one
  level a pixel, as data, blended with the material's own value below full
  amount: Glossiness as roughness (three.js reads green), Metalness (blue),
  Opacity (green). A bitmap there can read one channel of its picture (Mono
  Channel: RGB, Red, Green, Blue or Alpha) and Invert it, as glTF's packed
  pictures need; data pictures decode without colour management. A
  Self-Illumination map colours the glow, blended over the diffuse colour's
  own glow below full amount. A Normal map (bitmaps only in the editor)
  keeps its picture's values, with Flip Green (Y) for maps whose green
  points down.
- **Cut-outs**: an Opacity map cuts the surface away where its level is
  under half, in both renderers, the viewports and the scanline renderer's
  shadow maps (an alpha test at half the Opacity, which three.js's shadow
  pass also applies); the rest keeps the material's Opacity. Below full
  amount the map blends over opaque, so less of it is cut.
- **Coat, sheen and absorption** (the Coat and Sheen rollout; Reflection
  and Refraction): Coat with Coat Glossiness, Sheen with Sheen Color and
  Sheen Glossiness, and Absorption Color with Absorption Depth in scene
  units (0 for none), as three.js's clear coat, sheen and attenuation.
- **The Path Tracer** (`render/traceShader.ts`, `render/traceScene.ts`):
  surfaces grow to fourteen texels, the maps and the coat, sheen and
  absorption read only where a surface has them. It reads every map as
  three.js does, bends normals by a Normal map about three.js's tangent
  frame for meshes without tangents (a Normal map takes the place of a Bump
  map, as in three.js), cuts where an Opacity map says (shadow rays too),
  adds sheen (Estevez and Kulla's facets, Neubelt and Pettineo's
  visibility, three.js's energy scaling) and a coat over all, and samples
  a coat, glossy and diffuse lobe by their weights. Absorbing glass takes
  light along every segment a path travels inside it, entering on a
  refraction in and leaving on one out, and shadow rays sum the way through
  in any order.
- **Rough metals keep their energy** (`render/energy.ts`): the share of
  light GGX reflection keeps after one bounce is tabulated once (32 by 32,
  256 visible-normal samples a cell, the shader's own facets and Smith
  shadowing) and the rest is given back by the reflectance (Turquin's
  compensation). A white metal of roughness 1 keeps 1 - ln 2 = 0.307 head
  on without it; the table matches a brute-force integration to 0.0003.
- **Render quality presets** (`document/presets.ts`, Render Setup): Draft,
  Low, Medium, High and Extra High fill the Path Tracer's samples (16 to
  4096), bounces (3 to 16) and noise filter, and the scanline renderer's
  antialiasing, ambient occlusion and a new Shadow maps setting
  (`shadow_quality`: half, as each light sets, double, four times) that
  scales every light's shadow map at render time, grown at most to 8192
  (4096 for omni lights, six maps each) unless a light asks for more.
  Medium is a new scene's settings. The Quality field shows the level the
  chosen renderer's own settings match, or Custom.
- **Material presets** (the Presets rollout, closed at first): twenty
  materials as swatches the slots' renderer draws once: Clear and Frosted
  Glass, Water, Diamond, Chrome, Mirror, Gold, Copper (metals in measured
  reflectances), Brushed Aluminium, Car Paint, Glossy and Matte Plastic,
  Rubber, Wall Paint, Glazed Ceramic, Polished Marble, Varnished Wood,
  Concrete, Brick and Velvet. A click fills the slot's material in one undo
  step: the preset's values over the defaults and its procedural maps in
  place of the material's maps; a material still named "Material #n" takes
  the preset's name.
- **glTF textures in** (`files/exchange/gltf.ts`): base colour, metallic
  and roughness (one picture's blue and green, the factors folded into the
  amounts so roughness is exactly factor times green), normal (its scale),
  emissive (the brightest factor) and, for alpha masks, the base colour's
  alpha as a cut-out (cutoffs up to one half); KHR_texture_transform's
  scale as tiling; the clear coat, sheen, transmission, volume and IOR
  extensions. The first texture coordinates come on an Unwrap UVW at the
  top of the stack, v turned up, as stored meshes keep none. Pictures in
  separate files, compressed textures, second coordinate sets, offsets and
  turns, and occlusion maps are left out with a note.
- **glTF textures out** (`files/exchange/gltfWrite.ts`): PNG and JPEG
  bitmaps glTF reads as they are (a Diffuse Color map at full amount, its
  alpha as a mask where the Opacity map reads it, Glossiness and Metalness
  maps as imports make them, a Normal map whose green points up, a
  Self-Illumination map), with KHR_texture_transform for tiling, texture
  coordinates for textured meshes, and the coat, sheen, transmission, IOR
  and volume extensions (thickness half the first wearer's smallest side).
  Export and import give back the same pictures, factors and coordinates.

## Choices worth a look

- Cut-outs are cut at half rather than blended: blending can sort wrongly
  and three.js's shadow pass cannot hash; leaves, fences and decals cut
  cleanly everywhere, but a smooth fade in an Opacity map renders as a hard
  edge.
- Glossiness and Metalness maps do not show in the viewports, whose Phong
  shading has no roughness; they show in renders and the sample slots.
- The Path Tracer's coat bends with the surface's bump and normal maps;
  three.js keeps the coat smooth over them.
- Only bitmaps glTF reads unchanged are exported; procedural maps, bumps
  and other channel arrangements stay in the scene file.
- Brushed Aluminium is a streaked glossiness map, not anisotropy (none yet)
  nor a bump, whose streaks finer than pixels shimmered in scanline renders.

## Fixed on the way

- Under a Daylight's sky or an HDRI, objects with Reflection got no
  reflections of the other objects in scanline renders: the reflection
  cube replaced only an environment map they no longer had. They now take
  the picture as their own and the cube replaces it at full strength.
- Mirroring a mesh turned its faces round but left their corners' mapping
  coordinates behind; they now turn with the corners.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 78 files, 522 tests. New
`tests/render/channels.test.ts` (7): levels baked as data with Glossiness
as roughness and the material's value blended in below full amount, no
re-bake at full amount, Self-Illumination over the diffuse glow, Normal
maps as data, Mono Channel and Invert, every channel and the coat, sheen
and absorption in the scanline surface, the viewports' Phong look, the
Path Tracer's record, and the energy table (1 smooth, 1 - ln 2 fully
rough). New `tests/document/presets.test.ts` (4): quality levels told by
each renderer's settings, Custom for one's own, shadow maps scaled within
the limits and the renderer's, twenty presets kept through a scene file,
and their values and maps. New `tests/files/gltfTextures.test.ts` (4):
every glTF texture and extension in, coordinates on an Unwrap UVW,
absorption scaled with the model, pictures in other files and second
coordinate sets left out, and an export read back with the same pictures,
factors and coordinates corner by corner. Added: Render Setup's Quality
field and Custom, presets filling a slot in one undo step, mirrored
corners keeping their coordinates, and `shadow_quality` in scene files.
Changed: the surface record, the bitmap's parameters, the render
settings. Build, manifest `--check`, and `scripts/verify.py` (19 checks,
Ruff): all passed. The bundle is 1,613,228 bytes, 24,756 more than 0.0.41
and 483,924 under the budget.

Harness (Apple M5 Max, the pane hidden):

- Car paint and velvet on the bench scene under a Daylight agree between
  the renderers (coat highlight, sheen at the rims).
- A checker Opacity map cuts the plane in both renderers, its shadows too;
  checker Glossiness and Metalness maps make a teapot half polished metal,
  half rough grey.
- Absorbing glass (#80c090 at 40 units) on a sphere sunk half into the
  plane keeps 0.24, 0.55 and 0.38 of the light in the Path Tracer and 0.28,
  0.56 and 0.41 in the scanline renderer at its middle, once the Path Tracer
  absorbed along every segment inside; it absorbed only a third of that
  before, as rays inside met the plane rather than the glass's far side.
- A normal map of domes made in the page lights the domes from the sun's
  side in both renderers and shows in the viewports.
- All twenty presets on spheres under a Daylight in both renderers; the
  scanline metals mirror the other spheres once reflections were fixed.
- Render Setup's Quality through its menu: Extra High sets four times the
  shadow maps, Draft no antialiasing, no occlusion and half maps, and
  changing the shadow maps shows Custom. Without antialiasing the soft
  shadows' sampling shows a fine stipple on lit ground (as before this
  release), which 0.0.43's shadow offsets are planned to address.
- A glTF quad with a picture of known orientation imports upright, its
  red mark at the top left, in the viewports, the scanline renderer and
  the Path Tracer; its material shows the bitmap in the Material Editor.

Not tried: the real Shell, glTF files from other programs, Safari and
Firefox, slower graphics cards, large textured scenes.
