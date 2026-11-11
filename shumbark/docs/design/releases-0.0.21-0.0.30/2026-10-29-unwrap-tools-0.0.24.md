# Shumbark Studio 3D 0.0.24: Unwrap UVW vertices, edges, stitching and relax

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.22-0.0.24 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.24 (never released), carrying 0.0.22 and 0.0.23. Core
`a7f9e3c59` as before; no Core change was needed.

0.0.21's Edit UVWs moved whole faces only. For characters and other organic
models the owner's goal ("to bind textures properly to complex models") needs
vertices and edges, seams closed again, and stretching evened out.

## What was built

- **Sub-objects from the coordinates** (`geometry/uv/topology.ts`): a UV
  vertex is the corners of one model vertex that sit at the same point (to a
  hundred-thousandth); a UV edge joins two UV vertices along face edges,
  shared when the faces on both sides agree and open (a seam, or the model's
  border) when only one face runs along it; islands are faces joined across
  shared UV edges. Nothing new is stored: every edit only changes
  coordinates, and the sub-objects are found again (cached per coordinates).
- **Vertex, Edge and Face levels in Edit UVWs** (`dialogs/UnwrapEditor.tsx`):
  click picks the nearest vertex or edge within six pixels, or the face
  under the pointer; Shift adds, Ctrl or Cmd takes away; an area drag
  selects vertices inside, edges with both ends inside, or faces whose middle
  is inside. A vertex selection is kept as corners and an edge selection as
  corner edges, which stay put however the coordinates change. Changing level
  carries the selection across (a face counts when all its corners or edges
  do). Seams draw green; the selection red.
- **Moving**: vertices and edges carry every face that shares them; moved
  faces come away from the rest (as in 0.0.21). Rotate, Mirror and Scale work
  on any level, about the middle of what moves.
- **Weld Selected** (`geometry/uv/sewing.ts`): the selected UV vertices of
  each model vertex meet at their middle.
- **Stitch Selected**: each selected open edge's sister (the open edge
  across the seam along the same model edge) is brought to it. The sister's
  island turns, scales and moves as one, fitted to every selected edge the
  two islands share (a least-squares similarity), then the seam welds. Where
  both sides are in one island, the ends meet halfway. Stitching all edges of
  a flattened box joined its 24 open edges into 12 shared ones.
- **Relax** (`geometry/uv/relax.ts`): springs along every edge, and across
  the diagonals of faces of up to eight corners, with lengths in step with
  the model's at each island's own scale. Each pass moves a vertex Amount of
  the way to where its springs would put it, Iterations times; Keep Boundary
  Fixed holds the open edges' vertices. It works on the selection's vertices,
  or all of them. Without the diagonals a sphere's rows buckled into zigzags.
- **Select Element** grows the selection to the islands it touches.
- **Checker in Viewports**: the Checker button draws the object with a grey
  checker (eight squares a side across 0-1) in place of its materials while
  the window is open (`viewports/objects.ts`, `checker` through the renderer).
- **Layout**: the tools stand in a column beside the 400-pixel view, in rows
  of three, so the window (736 by 490 pixels) fits the Shell's frame.

## Choices worth a look

- UV vertices are identified by position. Weld therefore joins only the
  selected vertices of the same model vertex; vertices of different model
  vertices never merge, though they may be moved onto each other.
- Stitch moves the sister's island and keeps the selected one where it is;
  when both sides are selected, the larger island stays.
- Relax is a spring relaxation, not an angle-preserving unfold: it evens out
  edge lengths but will not open a closed cone flat. Pelt-style unfolding
  and edge cutting (making a seam) are not in this release.
- The checker belongs to the window and goes when it closes.

## Verification

- `cd ui && npm test`: 65 files, 396 tests, all passing (new for 0.0.24: a
  flattened box's six islands of open edges and a plane's one island with its
  16 open border edges; welding the three UV vertices of a box corner;
  stitching an island without changing its shape, and nothing to stitch on a
  plane's border; relaxing a dragged vertex back with the border still;
  picking vertices and edges and selecting them by area).
- Build, manifest `--check`, and `BRANESPACE_CORE_ROOT=... python3.14 -I -B
  scripts/verify.py --ruff ...` (19 checks, Ruff): all passed, exit 0.
- Harness at 800 x 680 and 1280 x 760: a box with Unwrap UVW from the
  shelf; Flatten Mapping laid out six charts with green seams; Edge level,
  Select All and Stitch Selected joined them (24 to 12 edges). A 512-face
  sphere under an unedited Unwrap kept its spherical mapping in the window
  and, with Checker on, in the Perspective viewport; Relax of the whole
  mapping took 13 ms and gave an even grid. Dragging vertices and edges by
  hand was not tried.

## Next

Edge cutting (Break) and pelt unfolding, relax by face angles, saved user
shelves, and the real Shell (see `docs/testing/real-shell-checklist.md`).
