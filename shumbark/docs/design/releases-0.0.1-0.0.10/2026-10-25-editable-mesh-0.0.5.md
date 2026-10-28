# Shumbark Studio 3D 0.0.5: the editable mesh

Date: 2026-10-25. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.5 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. This is Phase 6
of the analysis's plan, plus Collapse from Phase 5. The Edit Mesh modifier
(edits recorded on a parametric input) is not built.

## What was built

- **Editable mesh nodes** (`document/nodes.ts`): a node of kind
  `editable_mesh` holds polygons instead of parameters, with a transform,
  colour, flags and its own modifier stack. Primitive and mesh nodes share
  the type `GeometryNode`, so drawing, picking, transforms, cloning, hiding
  and the stack treat them alike.
- **MESH chunks** (`format/meshes.ts`, `format/sceneFile.ts`): each mesh is
  a record of a key, its counts and its four arrays, little-endian and
  4-byte aligned, so a reader maps the arrays without copying them. Records
  share chunks up to 16 MiB; a larger mesh gets one of its own. Copies that
  share a mesh store it once and share it again after opening. Reading
  checks every count, index and coordinate. Export lists each mesh's vertex
  and face counts instead of its arrays.
- **Convert and Collapse** (`document/editmesh.ts`): Model > Convert to
  Editable Mesh, or Collapse in the Modifier Stack, bakes the object and its
  stack into polygons.
- **Mesh operations** (`geometry/mesh/editing.ts`): pure functions for the
  vertices and polygons a selection names, moving vertices, deleting,
  flipping and splitting off polygons, extruding them together or each on
  its own normal, outlining a region's border (mitred), inset, bevel,
  welding within a threshold (with a spatial hash) and collapsing to one
  vertex, all dropping vertices nothing uses. Polygons they add come last,
  so the polygons they keep keep their indices.
- **Sub-objects** (`app/subobjects.ts`, `interaction/subobjects.ts`):
  Vertex, Edge, Polygon and Element levels on the selected editable mesh
  (keys 1, 2, 4 and 5; the classic 3 was the triangle level). Clicks pick
  the vertex or edge nearest the pointer (the one nearer the viewer on a
  tie) or the polygon under it; regions take vertices inside them, edges
  crossing them and polygons touching them; Ctrl and Alt add and take away.
  Select, Move, Rotate and Scale work on the selected sub-objects about
  their centre; Delete, Select All, None and Invert act on them too.
- **Overlay** (`viewports/overlay.ts`): vertex ticks (selected ones red),
  the mesh's edges with selected ones red, or selected polygons tinted red,
  in every viewport whatever its shading.
- **Edit Mesh panel** (`panel/EditMesh.tsx`): Selection (level buttons and
  a count) and Edit Geometry: Delete, Detach, Flip, Extrude and Inset as
  live spinners (dragging shows the result, the drag is one undo step and
  the spinner springs back to zero), Bevel with a height and an outline,
  Local Normals, Weld Selected with a threshold, and Collapse.
- **Undo budget** (`document/history.ts`, `session.ts`): each step records
  the bytes of new mesh arrays it holds; the oldest steps go once the total
  passes 256 MiB, so editing large meshes cannot fill memory.

## Choices worth a look

1. **MESH chunks are ancillary and copy-safe.** A 0.0.4 build cannot draw
   an editable mesh, but it keeps the node (as one from a newer release)
   and the chunk, and writes both back when it saves.
2. **Polygons, not triangles.** The mesh keeps n-gons, so the levels are
   Vertex, Edge, Polygon and Element; triangulation stays a drawing detail.
3. **Sub-object selections are not undo steps and are not saved.** They are
   checked against the mesh whenever they are read, so an undo that changes
   the topology never leaves a stale selection. Selecting another object or
   picking a creation tool ends sub-object editing.
4. **Delete at vertex or edge level removes the polygons that use them**,
   as the classic editable mesh did.
5. **Extruded sides are flat** (smoothing group 0) and the extruded
   polygons stay selected, so extrusions can be repeated.
6. **Collapse loses modifiers from a newer release**, which cannot be
   evaluated here.
7. **Vertex ticks show through surfaces**; there is no Ignore Backfacing
   yet.

## Verification

- `cd ui && npm run build`: `shumbark.js` 832,431 bytes (sha256 `6d20763a…`),
  `shumbark.css` 62,859 bytes (`73b365d0…`), `compute-worker.js` unchanged
  at 4,352 bytes (`4035f148…`).
- `npm test`: 132 tests in 20 files pass. They include extrude, inset and
  bevel keeping a cube closed (Euler characteristic 2) with the right
  volume and outline, collapse turning a cube into a pyramid, welding by
  threshold, elements, mesh records refusing bad indices and truncation,
  shared meshes after a round trip, sub-object picking with real cameras,
  moving a polygon as one undo step, the sub-object commands, the undo
  budget, and Collapse plus a live Extrude drag in the panel.
- `python3.14 -I -B scripts/verify.py --ruff <core>/.venv/bin/ruff`: 18 tests
  pass (Core's own validator accepts the manifest and the built assets, the
  UI suite passes, a fresh build matches the checked-in assets), Ruff check
  and format clean.
- Harness (`rd/harness/studio.html` in Chromium): a box collapsed into an
  editable mesh, its top polygon picked in Top and tinted in Top and
  Perspective, extruded live with the Extrude spinner (the seam showing in
  Front and Left), and all twelve vertices selected with their ticks red.
- Not verified: the real Shell, Safari and Firefox, and editing meshes of
  hundreds of thousands of vertices.

## Next

Phase 7 (materials, the Material Editor, lights, cameras and a scanline
render) or Phase 8 (import and export: OBJ, STL, glTF and 3DS), which the
editable mesh now makes possible.
