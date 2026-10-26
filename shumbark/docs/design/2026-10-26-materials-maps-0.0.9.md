# Shumbark Studio 3D 0.0.9: maps, reflection and refraction

Date: 2026-10-26. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.9 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. Built in the
worktree `branespace-shumbark-plugins-2026-10-26` on `codex/shumbark-rnd`
after 0.0.8 (`254c160`, merged into `main` as `faed1fd`).

This is point 5 of the owner's first feedback round: "Material editor needs
a boost. We need textures, reflections, perhaps refractions, and
predefined set of textures (checker, noise, and others)."

## What was built

- **Mapping coordinates** (`geometry/mesh/mapping.ts`): per face corner,
  from a planar, cylindrical (optionally with flat caps), spherical or box
  projection fitted to the mesh's extent and tiled. Cylinders and spheres
  keep each face on one side of the seam; corners on the axis take their
  face's mean. Primitives get their natural mapping (spheres spherical,
  cylinders, cones, tubes and tori cylindrical, planes planar, the rest box)
  and editable meshes box mapping. Coordinates are computed when the stack
  is evaluated and never stored.
- **UVW Map modifier** (`geometry/modifiers/registry.ts`): mapping type,
  Cap, Alignment and U and V Tile. Deformers above it keep its
  coordinates; MeshSmooth makes new faces and goes back to box mapping.
- **Maps** (`textures/maps.ts`, `textures/procedural.ts`): Bitmap, Checker,
  Noise (regular, fractal, turbulence), Gradient (linear, radial), Bricks,
  Marble and Wood, each with its classic parameters and tiling. Procedural
  maps bake one tile into pixels: periodic value noise makes noise, marble
  and wood tile without seams; nothing is random beyond the seed.
- **Material channels** (`document/materials.ts`): Diffuse Color and Bump
  each hold a map and an amount. Reflection, Refraction and Index of
  Refraction join the material. Unknown channels, map types and fields from
  a newer release are kept and written back.
- **Pictures in scene files** (`textures/images.ts`, `format/sceneFile.ts`):
  Choose Picture asks Branespace's file dialog for a file, which must be a
  PNG, JPEG, WebP, GIF, BMP or AVIF picture by its own bytes, at most
  128 MiB, that this browser can draw. Its bytes are kept as chosen and
  written once per picture in an ancillary, copy-safe IMAG chunk; maps name
  it by its SHA-256. A picture the file does not carry is kept by name and
  digest and shows nothing.
- **Textures** (`textures/cache.ts`): one texture per map and look, shared
  by every object wearing it, made at 256 pixels in viewports and sample
  slots and 1,024 in renders. A Diffuse Color map below full amount is
  blended over the diffuse colour when it is made; Bump maps hold
  brightness. Pictures decode in the background (at most 4,096 pixels a
  side) and the viewports draw again when one arrives; a render waits.
- **Sky** (`textures/environment.ts`, Environment dialog): renders show the
  background colour or a sky graded from the ground through the horizon to
  the zenith round Z, which reflections mirror.
- **Renders** (`render/renderScene.ts`, `render/reflections.ts`): maps,
  bumps, Reflection, Refraction and the sky. Each object whose material
  reflects gets a cube map of the others from the middle of its bounding
  box, as the classic Reflect/Refract map made them automatically.
- **Viewports and sample slots** (`viewports/objects.ts`,
  `render/preview.ts`): maps and bumps; reflections of the sky, or of a
  neutral studio gradient when the scene has none; refraction see-through.
  Sample slots now draw their checker as a backdrop behind the sphere, so
  glass shows it bent.
- **Material Editor**: rollouts Basic Parameters, Reflection and
  Refraction, Maps (each channel's map type and amount), and one rollout
  per chosen map with its parameters and, for bitmaps, Choose Picture.
  Floating windows now end above the Studio's bottom edge and scroll.

## Choices worth a look

1. **Pictures live in the scene file.** The classic program referred to
   picture files by path; the sandbox cannot reach paths, so the file
   carries them, once each. A scene with large pictures makes a large file.
2. **Two map channels.** Only Diffuse Color and Bump take maps; Reflection
   and Refraction are amounts, not channels, and there are no Specular,
   Opacity or Self-Illumination maps yet.
3. **Reflection is a mirror in physically based terms**: reflectance rises
   to 1 and the diffuse colour gives way, and Glossiness blurs reflections
   as it blurs highlights. The classic Standard material kept reflections
   sharp whatever its glossiness.
4. **Automatic reflections are one bounce from the bounding-box middle**:
   a reflective object seen in another's reflection mirrors only the
   environment, and flat mirrors show the cube map's parallax (there is no
   Flat Mirror map). Metals and glass mirror the environment only.
5. **Refraction is three.js transmission**: glass bends what renders behind
   it on screen, is as thick as half the object's thinnest side (flat panes
   bend nothing), and is tinted by the diffuse colour's hue at full
   brightness, so the default grey makes clear glass.
6. **The sky is a dome round Z**, so a camera looking down sees ground;
   orthographic renders show the one colour they face. New scenes keep the
   black background; the sky lights reflections only, not diffuse surfaces
   (that belongs to the rendering release).
7. **Viewports approximate**: Phong with maps and bumps, a mixed-in
   reflection, refraction as 75% see-through. Bumps use three.js's
   screen-space bump mapping, scaled 12 at full Bump amount by eye, so
   their strength changes a little with the viewing distance.
8. **Mapping is not stored**: Convert to Editable Mesh after UVW Map gives
   the mesh box mapping again, where the classic program kept the mapping
   in the mesh.
9. **glTF export leaves maps out**; materials keep their colours.

## Verification

- `cd ui && npm run build`: `shumbark.js` 960,438 bytes (sha256 `ac9439ad…`),
  `shumbark.css` 66,978 bytes (`f48060d1…`), `compute-worker.js` unchanged
  at 4,352 bytes (`4035f148…`).
- `npm test`: 216 tests in 31 files pass, 27 of them new: mapping
  coordinates (plane tiling, box faces seen from outside, the sphere's seam
  and poles, cylinder caps, the stack: deformers, UVW Map, MeshSmooth,
  collapse), procedural maps (same pixels every time, seamless tiles,
  checks, bricks and gradients, blending and brightness), map and material
  files (newer fields kept, pictures by digest, refusals), picture
  signatures and refusals, the sky and its cubes, shared and released
  textures, viewport looks (maps, shared textures, bump, sky or studio
  reflections, see-through refraction), render surfaces (mirror, clear and
  red glass, metals), the sky behind renders and in orthographic views,
  IMAG chunks (one per picture, shared bytes, a missing picture kept by
  name), the sky in scene files, and the Material Editor's map actions and
  undo steps.
- `BRANESPACE_CORE_ROOT=<core> python3.14 -I -B scripts/verify.py --ruff
  <core>/.venv/bin/ruff`: 18 tests pass, Core's own validator and the
  structure limits among them; Ruff check and format clean.
- Harness (`rd/harness/studio.html` in Chromium, real mouse input): a
  Checker on a plane in the viewport and sample slot; a sphere at
  Reflection 80 mirroring the studio gradient in Perspective and, rendered
  with the sky, the sky above and the checker floor below; a generated PNG
  chosen through the harness dialog, shown upright on the plane (its top
  along +Y); Save wrote SCNE plus one 3,982-byte IMAG chunk, and Open in a
  fresh page brought the picture back; Refraction 100 rendered as clear
  glass bending the plane; Bricks in Bump visible in the viewport and the
  render after raising the bump scale from 4 to 12; the Front view rendered
  with the horizon colour behind it.
- Not verified: the real Shell, a picture chosen from disk through
  Branespace's own dialog, GIF, BMP and AVIF decoding, pictures near the
  size limits, many reflective objects at once, keyboard use of the map
  choices, Safari and Firefox.

## Next

0.0.10: rendering (the owner's point 9), then animation (point 8).
