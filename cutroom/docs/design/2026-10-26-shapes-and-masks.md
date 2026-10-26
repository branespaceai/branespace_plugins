# Cutroom Studio: shapes, masks and track mattes

Date: 2026-10-26. Mode: R&D. Status: built and verified as recorded
below; committed as 0.6.0 on `codex/windows-computer-rnd`. Follows
`2026-10-25-shell-feedback.md`; the owner asked for basic shapes and
masking after testing titles in the real Shell.

## Why

Titles were the only generated media, and nothing could limit what a
clip shows. Motion design in Premiere and After Effects lives on three
small things: shapes as layers, a mask per layer, and one layer serving
as another's matte. This slice adds exactly those three, on the
existing keyframe engine and the existing one-pass compositor.

## What was built

- **Shape media** (`kind: "shape"`, `ShapeSpec` in
  `ui/src/timeline/effects.ts`): rectangle (corner radius), ellipse,
  polygon (3 to 12 points) and star (inner radius), with optional fill
  and stroke colours, a stroke width at the 1080-line reference height,
  and width and height as thousandths of the frame. `render/shapes.ts`
  rasterises a shape centred on a frame-sized canvas, cached like
  titles, so the clip transform, opacity, effects, transitions and
  keyframes apply unchanged. `addShape` and `updateShape` in
  `operations.ts` clamp every number to `SHAPE_LIMITS`; the toolbar's
  **Shape** button places a rectangle on the first video track at the
  playhead; the inspector's Shape group edits type, size, corners,
  points, inner radius, fill and stroke. Shape clips are teal on the
  timeline. `isGenerated()` in `model.ts` replaces the scattered
  `kind !== "title"` checks in the player, the renderer, relinking and
  the editor's relevance text, so shapes never go offline and need no
  decoder.
- **Masks** (`clip.mask`, `ClipMask`): a rectangle or ellipse in the
  clip's own frame, offset and sized in thousandths of the clip's width
  and height, feathered in thousandths of its height, rotated, and
  optionally inverted. Offset, size and feather are five new animated
  properties (`mask_x_milli`, `mask_y_milli`, `mask_width_milli`,
  `mask_height_milli`, `mask_feather_milli`) in `keyframes.ts`, with
  `staticValue`, `clipMaskAt` and the inspector's stopwatch fields, so
  a wipe or an iris is two keyframes. The layer fragment shader gets a
  signed-distance mask (`maskDistance`) applied after the effect chain;
  feather is measured in layer-height units so it is even on every
  side. `updateClip` merges mask patches into the current or default
  mask and drops mask keyframes when the mask goes.
- **Track mattes** (`clip.matte`, `MatteMode`): alpha or luma from the
  clip directly above (next video track up), plain or inverted. In
  `layers.ts` the matte clip is drawn only into the matte, never on its
  own; the compositor gained a frame-sized matte target, separate from
  the blur pair, and a `drawLayer` routine used for both the canvas and
  the matte target; the shader samples the matte by screen position.
  With no clip above, the clip draws unmatted rather than vanishing.
- **Record**: media `shape`, clip `mask` and clip `matte` are closed
  schema objects and enums in `scripts/build_manifest.py`; the five
  mask properties join the keyframe schema; `storage.ts` reads and
  writes them strictly (null fill or stroke becomes an absent key). The
  Python schema test cross-checks `SHAPE_TYPES`, `SHAPE_LIMITS`,
  `MASK_SHAPES`, `MATTE_MODES` and the mask ranges against the
  TypeScript. Version 0.6.0; the cut and the README describe it.

## Verified

- `scripts/verify.py` exit 0 (26 Python tests, build check over eight
  artifacts, the browser suite with the new layer, timeline and storage
  tests, Ruff).
- Core's kernel validator accepts a project whose cut holds a star
  with stroke, an ellipse mask with feather keyframes and a
  luma-inverted matte, and refuses an unknown mask shape.
- Core CLI: 0.6.0 activates in a fresh disposable home (manifest
  `sha256:39cec506…`, runtime artifacts `sha256:9e3fcec8…`). A home that
  activated an earlier version needs the schema preparation step again,
  as recorded in `2026-10-25-shell-feedback.md`.
- Harness (`contextual.html?view=editor&frame=plain`, desktop pane):
  **Shape** drew a blue rectangle over the seeded title in the Program
  monitor with the inspector's Shape and Mask and matte groups; an
  ellipse mask with 20 percent feather and 30 percent width cut the
  rectangle into a soft-edged ellipse band; selecting the title and
  choosing "Alpha matte from the clip above" drew the title text only
  inside that band at two seconds, with the shape itself no longer
  drawn. No console errors.

## Not verified

- Shapes, masks and mattes in the real Shell and in a rendered MP4
  (the renderer shares `buildLayers` and the compositor, so the same
  code runs; a render was not made in the pane this time).
- Polygon and star rendering were exercised by tests, not by eye.

## Limits and follow-ups

- One mask per clip, rectangle or ellipse only; no freehand paths.
- A matte always comes from the clip directly above; a clip cannot pick
  another track as its matte.
- Blend modes are still absent; add, screen and multiply would be the
  next cheap step in the compositor.
- `docs/design/` now holds 15 entries, the folder limit; the next note
  needs a year subfolder.
