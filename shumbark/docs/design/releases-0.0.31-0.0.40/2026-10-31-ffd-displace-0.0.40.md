# Shumbark Studio 3D 0.0.40: FFD and Displace

Date: 2026-10-31. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.40 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.39
(`b2212fe`).

The owner chose FFD and Displace from what was offered after 0.0.39, and
said more realistic rendering, materials and lights should come after it.

## What was built

- **FFD 2x2x2, FFD 3x3x3, FFD 4x4x4** (`geometry/modifiers/ffd.ts`,
  `geometry/modifiers/registry.ts`): a lattice of control points fitted to
  the box round the points that reach the modifier (a flat side gets a
  hundredth of the longest side's depth) bends the space inside it by
  Bernstein polynomials, as Sederberg and Parry made it. The control points'
  moves live in the stack entry as fractions of the box (`lattice`, base64
  floats in the file), so the lattice follows the object below when that
  changes size, and the object stays as it is until a point moves. On a
  shape the knots and handle ends move, and the shape stays a shape.
- **Control Points** (`app/lattice.ts`, `interaction/tools.ts`,
  `viewports/overlay.ts`): with an FFD the current stack entry, Control
  Points in its rollout (or 1) shows the lattice in orange and its points as
  vertex ticks. Points are picked by a click or a region as vertices are,
  and Move, Rotate and Scale, the gizmo included, transform them as one undo
  step ("Move Control Point"); Select All, None and Invert work on them,
  Delete leaves them with a prompt, and Reset puts them all back. The level
  ends when the object or its current stack entry changes, or a creation
  tool starts.
- **Displace** (`geometry/modifiers/displace.ts`): Strength, Decay,
  Luminance Center and Center, Mapping (Planar, Cylindrical, Spherical,
  Shrink Wrap) and Alignment. Its rollout chooses a map among the procedural
  ones (Checker, Noise, Gradient, Bricks, Marble, Wood), whose own
  parameters and tiling show in a rollout below; brightness is read through
  the same patterns the Material Editor's maps are baked from.
- Four more buttons in the Modifiers rollout and the shelf (the shelf's
  Modifiers tab now has 20), with icons.

## Choices worth a look

- The lattice always fits what reaches the modifier, where the classic
  modeller keeps the volume it was applied to (Set Volume): resizing the
  object below keeps the bend in proportion, and a modifier below that
  changes the size takes the lattice with it. So there is no Set Volume, no
  All Vertices (every point lies inside a fitted lattice), and no Falloff or
  Tension.
- Control points are not animated: moved with Auto Key on, they change at
  every frame. Keyed control points would be a step of their own, a track
  for each point.
- The Displace gizmo fits the object too, with no Length, Width or Height
  of its own; the map's tiling repeats the map across it.
- Bitmaps do not displace: a picture decodes in its own time, and the stack
  is worked out at once. The Map list offers the procedural maps only.
- A modifier now receives its entry's data (the FFD's moves, the Displace's
  map) beside its parameters, so the deformer helper gives both shapes;
  Morph and Unwrap UVW keep the cases of their own.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 73 files, 487 tests. New
`tests/geometry/ffd.test.ts` (7): lattice fitting with a flat side, the
points' order and the edges' counts; a moved corner moves its box corner
fully, the others not at all and the middle by an eighth; moves scale with
the box; moving again starts from where a point stands; a shape stays a
shape; Displace along the axis without a map, with Luminance Center, by a
checker's dark and light checks, with Decay, and away from the axis or the
middle for the other gizmos; meshes kept as they are until something moves.
`tests/document/stack.test.ts` (2): moving and resetting control points,
setting a map and its parameters, edits that change nothing, the file round
trip; malformed control points refused, a map on another modifier kept.
`tests/interaction/subobjects.test.ts` (1): a click picks the nearer of two
points in line, Move raises it as "Move Control Point" and the box's corner
follows, and choosing another stack entry ends the level. Build, manifest
`--check`, and `scripts/verify.py` (19 checks, Ruff): all passed, exit 0.
The bundle is 1,569,700 bytes, 3,164 under the budget; FFD and Displace
took about 8.8 KB of it.

Harness (Apple M5 Max, the pane hidden):

- A sphere under an FFD 3x3x3 whose top middle point rose by half the box
  is an egg in Front and Left. Control Points showed the orange lattice and
  blue points in all four viewports, the prompt naming the lattice; a click
  turned a point red, Move dragged it and the sphere bulged after it (Undo
  Move Control Point); Reset made the sphere round again and greyed itself
  out; 1 left the level.
- A plane of 80 by 80 segments under Displace at Strength 15: Noise made a
  bumpy terrain and Checker raised square blocks, the map's rollout showing
  each map's own parameters.
- A Circle under an FFD 2x2x2 with a corner pulled out bent and stayed a
  shape.
- A scanline render showed the displaced plane with the sphere's shadow on
  it.

Not tried: the real Shell, Safari and Firefox, very large meshes under an
FFD 4x4x4 (64 control points weigh on each vertex), and a Path Tracer render
of either (it renders the same meshes).
