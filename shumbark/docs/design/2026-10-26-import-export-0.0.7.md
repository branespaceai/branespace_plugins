# Shumbark Studio 3D 0.0.7: import and export

Date: 2026-10-26. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.7 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. This is Phase 8
of the analysis's plan, which completes the modeller planned for 0.1.0
apart from texture import (materials have no maps yet). Work happens in the
worktree `branespace-shumbark-plugins-2026-10-26` on `codex/shumbark-rnd`,
started from `main` after PR #3.

## What was built

- **Readers and writers of our own** (`ui/src/exchange/`): `model.ts` holds
  what readers produce, the placement into a scene, a mesh builder on
  growing typed arrays and an exact vertex welder; `obj.ts`, `stl.ts`,
  `gltf.ts`, `gltfWrite.ts` and `tds.ts` read and write the formats;
  `formats.ts` tells formats apart and gathers what an export holds.
- **Import** (File > Import…): the file comes through Branespace's open
  dialog, and its save handle is released at once, as an import never
  writes back (`DocumentSession.chooseImport`). The Import dialog names the
  format, counts objects, polygons, lights, cameras and materials, offers
  the up axis and a scale, and lists what the reader left out. Import adds
  the objects as editable meshes (and lights and cameras), selected, in one
  undo step, then zooms all viewports to the scene.
- **OBJ**: polygons stay polygons; objects split at `o` lines, or at `g`
  lines in files without `o`; negative indices and continued lines work;
  smoothing comes from `s` lines, or else from the vertex normals. Writing
  bakes transforms into the vertices, writes normals per corner, smoothing
  groups and material names, Y or Z up.
- **STL**: binary or text, one object per solid, positions welded exactly;
  writing is binary, all objects in scene space, Z up.
- **glTF 2.0**: `.glb`, or `.gltf` with its data embedded; triangles, strips
  and fans; node transforms; metallic-roughness materials as Studio
  materials (colour, metalness, glossiness from roughness, specular level,
  opacity for blended materials, self-illumination from the emissive
  colour); perspective cameras. Writing puts each object under one root
  node that turns Z up into Y up, shares meshes between instances, and
  writes materials and cameras.
- **.3ds**: named triangle meshes with smoothing groups and their local
  frames, material colours, shininess, shine strength, transparency and
  self-illumination, omni and spot lights, and cameras with their lens.
- **Export** (File > Export…): format, selected objects only, and the up
  axis for OBJ; the file goes through Branespace's export dialog. OBJ and
  `.gltf` text can be copied to the clipboard instead (`app/clipboard.ts`).

## Choices worth a look

1. **Own parsers, not three.js loaders.** Polygons and smoothing groups
   survive, every count, index and accessor is checked (imported files are
   untrusted), and nothing needs fetch or blob URLs, which the frame's CSP
   blocks. Placed meshes pass the same checks a scene file's meshes do.
2. **Import merges.** There is no "replace the scene" question; File > New
   first gives a fresh scene.
3. **Axes and units are the user's call.** The dialog starts from the
   format's usual up axis (Y for OBJ and glTF, Z for STL and `.3ds`) and a
   scale of 1. OBJ and STL objects, which have no transforms, get the
   conversion in their vertices and stand unrotated; glTF and `.3ds`
   objects keep their transforms, unless a transform shears or is out of a
   scene file's range, when it goes into the vertices instead.
4. **Smoothing from normals.** Without smoothing groups, a face whose
   corner normals follow its own normal is flat and any other is smooth
   (group 1), so cubes stay faceted and spheres round.
5. **Exact welding** joins STL triangles and glTF primitives into
   connected meshes where positions are exactly equal; nothing is merged
   by distance.
6. **glTF details.** Each primitive becomes its own object, as an object
   has one material; meshes used by several nodes are shared. Objects
   without a material export with one named after their wire colour, and
   such a material imports back as the wire colour. Textures, animation,
   skins, morph targets and lights are left out, and the dialog says so;
   files needing compressed or quantized geometry are refused by name.
7. **`.3ds` details.** An object keeps the material most of its faces use
   (the dialog says how many objects had several); spot lights aim at their
   targets and cameras look at theirs. A camera's bank angle is applied as
   a roll, but its sign is not checked against a real file.
8. **What exports hold.** Hidden objects are left out; lights are not
   exported in any format, as glTF lights fade with distance and Studio
   lights do not. In glTF one scene unit is one meter.
9. **The clipboard** takes up to 16 Mi characters through the classic copy
   command, run inside the dialog so its focus trap keeps the selection;
   the frame has no Clipboard API.
10. **Public text.** The catalog and the manifest do not mention the
    `.3ds` format, following the rule against third-party marks; the
    README and the Import dialog name only the `.3ds` file extension. Worth
    the owner's look.

## Verification

- `cd ui && npm run build`: `shumbark.js` 924,972 bytes (sha256 `22be3e3b…`),
  `shumbark.css` 66,252 bytes (`1f65a726…`), `compute-worker.js` unchanged
  at 4,352 bytes (`4035f148…`).
- `npm test`: 181 tests in 27 files pass. New ones cover OBJ (polygons,
  smoothing groups, relative indices, continued lines, groups, smoothing
  from normals, errors with line numbers, writing and reading back in both
  axes), STL (binary round trip welded into a closed mesh, text with two
  solids and a polygon loop), placement (kept, sheared and mirrored
  transforms, materials, cameras aimed at the imported geometry, the
  welder past its first table), glTF (a `.glb` and a `.gltf` round trip of
  transforms, materials and a camera, instancing, strips and fans, and
  refusing separate files, required compression, overlong accessors, node
  loops and glTF 1.0), `.3ds` (a mesh with its local frame, smoothing,
  material, a spot light and a camera, and damaged files), format
  detection, what exports hold, the Import and Export dialogs, the
  clipboard copy and choosing a file to import.
- `BRANESPACE_CORE_ROOT=<core> python3.14 -I -B scripts/verify.py --ruff
  <core>/.venv/bin/ruff`: 18 tests pass (Core's own validator accepts the
  manifest and the built assets, the UI suite passes, a fresh build matches
  the checked-in assets), Ruff check and format clean. In this worktree the
  Core checkout must be named, or the validator test is skipped.
- Harness (`rd/harness/studio.html` in Chromium): a box, a sphere and a
  camera exported as `Untitled.glb` (20,484 bytes, `model/gltf-binary`),
  imported back as three objects in the same places with the save handle
  released; a hand-written Y-up OBJ block imported standing 40 units tall
  along Z with no rotation, its `.mtl` noted as left out; a rendering saved
  as `Untitled.png` (14,822 bytes, a valid PNG), which closes 0.0.6's open
  check; with the browser pane hidden, the Import dialog appeared within
  52 ms and a plain sphere came back in its wire colour, without a
  stand-in material.
- Not verified: files written by other programs (only files the Studio
  wrote and hand-made ones were read), imports of hundreds of thousands of
  polygons, Copy to Clipboard in a real browser (it would overwrite the
  clipboard), the real Shell, Safari and Firefox.

## Next

Phase 9 (animation), or first a 0.1.0 pass over the modeller: the real
Shell, a UX pass and files from other programs.
