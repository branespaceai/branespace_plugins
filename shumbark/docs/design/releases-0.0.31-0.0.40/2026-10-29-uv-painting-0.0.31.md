# Shumbark Studio 3D 0.0.31: pins, stretch and a template to paint over

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.29-0.0.32 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.32 carries it. Core `a7f9e3c59` as before; no Core change was
needed.

The third point, for the owner's goal of binding textures properly to complex
models: Unfold needed a way to hold parts of a layout, the editor a way to see
where the mapping stretches, and painters a picture of the layout.

## What was built

- **Pins** (Edit UVWs, Pin Selected and Unpin Selected; drawn yellow): the
  corners of every UV vertex the selection holds, kept with the Unwrap UVW
  modifier as `pins` (corner numbers, ascending) beside its coordinates. Unfold
  holds them: two or more on an island are its least-squares constraints where
  they stand, so they set its place and size; one keeps its vertex where it was
  (the island laid out, then moved onto it). Relax leaves pinned vertices where
  they are. New coordinates for the same faces keep the pins, Reset UVWs drops
  them, and pins that name no corner of the file's coordinates are dropped when
  read (`geometry/uv/unfold.ts`, `relax.ts`, `document/stack.ts`
  `setUnwrapPins`, `nodeJson.ts`).
- **Stretch** (a toggle beside Checker): each face coloured by how far the
  mapping stretches it, from blue (even) through green and yellow to red (twice
  over or more), a legend under the view (`geometry/uv/stretch.ts`). For each
  triangle the mapping's two scales come from its derivative in the triangle's
  own plane; against the mesh's mean scale (its area in the mapping over its
  area on the model) the stretch is the larger of the greater scale and the
  inverse of the lesser, so a face drawn out one way or squeezed reads warmer;
  a face turned over is red.
- **Save Template...**: the 0-1 square as a PNG (Width and Height up to 8,192
  pixels; Fill faces None, Solid or Stretch; Lines white or black, the seams
  twice as thick; Background clear, black or white), v up as a texture lies, saved
  through Branespace's export dialog as `<scene>_<object>_uvw.png`. The
  dialog's fields come from the Tools dialogs (`dialogs/ToolDialogs.tsx` now
  exports `Choices`, `NumberField` and `ToolDialog`).

## Choices worth a look

- Pins belong to corners, not to positions, so they survive any move; a vertex
  counts as pinned when any of its corners is, and Pin and Unpin take every
  corner of the vertices the selection holds.
- 0.0.28 keeps `pins` as an unknown field of the modifier and writes it back;
  after its own Reset UVWs a later release could see stale pins on new
  coordinates for the same corners. Harmless, as pins only steer Unfold and
  Relax.
- The stretch is measured against the whole mesh's scale, so islands drawn at
  another density than the rest show too, as a painter would want to know.
- 8,192 pixels a side is about what a browser's canvas reliably holds.

## Verification

`tests/geometry/unwrap.test.ts`: two pins hold a squashed plane where they are
(the far corners come out at (0, 0.5) and (0.5, 0.5)), one keeps its vertex
in place with the model's shape, Relax keeps a pinned vertex; the plane's own
mapping stretches by 1 everywhere, twice as wide by the root of two, a face
turned over is infinite; pins go through a file and new coordinates, Reset drops
them, pins naming no corner are dropped. `tests/app/unwrapEditor.test.tsx`: Pin
and Unpin as undo steps with the status line's count, Stretch's legend, Save
Template asking to export `<scene>_Box001_uvw.png`, and the template drawn v up
with each edge once (24 shared, 16 seams twice as thick) and stretch colours.

Harness (real clicks): Edit UVWs on a sphere's own mapping with Stretch on shows
bands by latitude, red at the poles through cyan and green to yellow at the
equator, with the legend; an area drag at Vertex level and Pin Selected:
"24 of 559 vertices selected, 24 pinned", drawn yellow. Save Template with Fill
faces Stretch: the export dialog took `Untitled_Sphere001_uvw.png` (36,436
bytes, 1,024 by 1,024); sampled in the page, its rows run red, cyan, green,
yellow-green and yellow from pole to equator at 85% cover, with white edges and
clear where no face lies.
