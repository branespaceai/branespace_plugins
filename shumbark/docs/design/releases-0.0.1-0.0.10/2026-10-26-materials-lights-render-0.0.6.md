# Shumbark Studio 3D 0.0.6: materials, lights, cameras and rendering

Date: 2026-10-26. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.6 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. This is Phase 7
of the analysis's plan. Maps, target lights and cameras, attenuation and
safe frames are not built.

## What was built

- **Lights and cameras as scene nodes** (`document/lights.ts`,
  `document/nodes.ts`): Omni, Free Spot and Free Direct lights (kinds
  `omni_light`, `spot_light`, `directional_light`) with On, Color,
  Multiplier and Cast Shadows, plus Hotspot and Falloff for spots; free
  cameras (kind `camera`) with a horizontal FOV and a target distance.
  Both look along their local -Z axis. Selecting, moving, rotating,
  scaling, cloning, hiding, freezing and deleting treat them like any
  object (`ObjectNode`, `isObject`); modifiers and materials stay with
  geometry (`GeometryNode`).
- **Placing** (`interaction/placing.ts`): Lights and Cameras categories in
  the Create tab (and the Model menu). A click puts one ten grid squares in
  front of the construction plane, looking into it, as one undo step.
- **Icons** (`viewports/icons.ts`): line icons in every viewport, sized
  from the home grid, yellow lights and blue cameras, white while
  selected. A selected spot shows its hotspot and falloff cones, a
  directional light its beam and a camera its field of view out to the
  target distance. Icons are picked by their lines in every viewport; in
  a shaded viewport an icon wins only in front of the surface under the
  pointer (`interaction/picking.ts`). Regions and Zoom Extents include them.
- **Scene lighting** (`viewports/lighting.ts`): once the scene has a light,
  the viewports use the scene's lights and the environment's ambient light
  instead of the default lights that follow each view.
- **Camera viewports** (`viewports/cameraViews.ts`, `app/cameraSlots.ts`):
  a viewport can look through a camera (its label menu, or C for the
  selected or only camera); the camera's roll is kept. Navigating such a
  viewport moves the camera: each pan or orbit drag is one undo step, and a
  burst of wheel turns is one step once it settles for 400 ms. Model >
  Create Camera From View (Ctrl+C, ⌘C) makes a camera that matches the
  Perspective view and looks through it.
- **Materials** (`document/materials.ts`, `document/edits.ts`): one
  physically based model with Diffuse, Specular Level, Glossiness,
  Self-Illumination, Opacity and Metalness. The scene keeps a library of
  the materials its objects wear; objects name a material by id.
  Viewports show a Phong approximation (`viewports/objects.ts`).
- **Material Editor** (`dialogs/MaterialEditor.tsx`, `app/materialSlots.ts`,
  `render/preview.ts`): a floating window with six sample slots drawn on a
  checker by one WebGL context, Get from Selection, Assign to Selection,
  New and Make Copy, the slot's name and Basic Parameters. Slots showing a
  scene material have white corners; their edits are undo steps and change
  the objects at once. Materials > Remove Material from Selection.
- **Rendering** (`render/renderScene.ts`, `render/render.ts`,
  `dialogs/RenderDialogs.tsx`): Render (Shift+Q, F9) draws the active
  viewport in a short-lived WebGL context of its own, with physically based
  surfaces, PCF shadows for lights that cast them, and 2× supersampling
  where the size allows, into the floating Rendered Frame window. Save
  Image exports a PNG through the existing export path
  (`DocumentSession.exportFile`). Render Setup (F10) sets the size, shadows
  and antialiasing; Environment (8) the background colour and the ambient
  light.
- **Scene file**: `materials`, `environment` and `render` are new optional
  top-level fields, written only when used or changed; geometry nodes gain
  an optional `material`. Each keeps fields from a newer release.
- **Floating windows** (`dialogs/FloatingWindow.tsx`): non-modal, moved by
  the title bar, closed with Escape inside them, so the viewports and
  panels stay in use.

## Choices worth a look

1. **Free lights and cameras only, placed off the plane.** A click places
   them ten grid squares in front of the construction plane rather than on
   it, so a light made in the Top view lights the grid at once.
2. **Classic light behaviour.** Lights do not fade with distance; a
   multiplier of 1 lights a white surface facing the light fully (three.js
   intensity is π times the multiplier). Hidden lights still shine; On
   turns a light off. Any light in the scene, even one that is off,
   replaces the default lighting, so a scene whose lights are all off is
   dark apart from the ambient light. Viewports show no shadows.
3. **Directional lights light everything** from their direction; there is
   no falloff cylinder.
4. **Camera FOV is horizontal**, so a camera keeps its width in every
   viewport and render shape; views keep a vertical FOV. Zoom Extents All
   leaves camera viewports alone. Deleting a camera leaves its viewport a
   Perspective view of what the camera last saw; undoing the deletion does
   not look through the camera again.
5. **One material model, no maps.** Viewports approximate it with Phong
   shading, renders use it as is, so highlights differ somewhat between
   them. Objects without a material render in their wire colour with the
   default values.
6. **The library holds worn materials only.** A material leaves the scene
   when the last object wearing it is deleted or loses it. Material Editor
   slots belong to the window and are not saved; a slot whose material
   left the scene keeps it as a draft, and undo does not bind the slot
   again.
7. **Render settings and the environment are saved with the scene**, and
   changing them is an undo step, like Scene Settings.
8. **Renders keep the width the viewport shows**; another output shape
   shows more or less height. There is no safe frame yet.
9. **Spot cones stay consistent in the file**: setting the hotspot past the
   falloff moves the falloff (and the other way round), half a degree
   apart.
10. **Older builds keep it all.** 0.0.5 reads lights and cameras as nodes
    from a newer release and the new fields as unknown ones, and writes
    them back unchanged. This follows from 0.0.5's tested handling of
    unknown kinds and fields; no 0.0.5 build was run on a 0.0.6 file.

## Verification

- `cd ui && npm run build`: `shumbark.js` 880,855 bytes (sha256 `31c86b0b…`),
  `shumbark.css` 65,986 bytes (`137c6e5b…`), `compute-worker.js` unchanged
  at 4,352 bytes (`4035f148…`).
- `npm test`: 161 tests in 24 files pass. New ones cover lights, cameras,
  materials, the environment and render settings through JSON and a
  .shumbark round trip, the library keeping worn materials only, materials
  surviving clones and Collapse, spot cones, camera views and placements
  (roll, a camera looking straight down, FOV conversion), render framing,
  icons and their cones, scene lights, materials in viewports, placing,
  icon picking in front of and behind surfaces and by region, camera
  navigation as undo steps (drags and wheel bursts), a deleted camera's
  viewport, the Material Editor slots, the light panels, the new menus and
  keys, and the PNG export.
- `python3.14 -I -B scripts/verify.py --ruff <core>/.venv/bin/ruff`: 18 tests
  pass (Core's own validator accepts the manifest and the built assets, the
  UI suite passes, a fresh build matches the checked-in assets), Ruff check
  and format clean.
- Harness (`rd/harness/studio.html` in Chromium): a plane, box and sphere
  with a Free Spot and an Omni. The spot's pool of light showed on the
  plane with unlit sides black; the spot was picked by a click and a
  region, showed its cones and moved with undo. Create Camera From View
  matched the Perspective view (FOV 57.86°); wheel zoom and a pan moved the
  camera as one undo step each. A red material from the Material Editor
  showed on the box and in its slot. Renders of the camera view at
  640 × 480 (154 ms) and 320 × 240 showed the material, the background
  colour exactly (#1e2a44) and, with the omni off and the spot tilted,
  the box's and sphere's shadows. Deleting the camera left a Perspective
  view of its last framing.
- Not verified: Save Image in the harness or the real Shell (no export was
  started), the real Shell, Safari and Firefox, renders near 4096 pixels,
  and scenes with many lights.

## Next

Phase 8: import and export (OBJ, STL, glTF and 3DS), which completes the
modeller planned for 0.1.0.
