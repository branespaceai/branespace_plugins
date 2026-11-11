# Shumbark Studio 3D 0.0.19: Multi/Sub-Object materials

Date: 2026-10-28. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.16-0.0.21 as one commit, `1f7288b`, on
`codex/shumbark-rnd` and pushed to `main`.
Plugin version 0.0.19 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. Built in the
worktree on `codex/shumbark-rnd` after 0.0.18.

Sixth of the points the owner asked for after 0.0.15 (see the 0.0.16 note).

## What was built

- **Material IDs** (`geometry/mesh/polymesh.ts`): an optional per-face
  `materialIds`, absent meaning all 1. Box sides are 1 to 6 (bottom, top,
  front, back, left, right as 1, 2, 3, 5, 6, 4, in the classic way). IDs
  survive edits (`rebuild`; an extrusion's sides take their polygon's ID),
  MeshSmooth and booleans (each BSP polygon carries its ID). Set ID and
  Select ID in Edit Mesh at polygon and element level; a new Material
  modifier sets one ID on everything.
- **Files**: MESH records are unchanged (older releases could not skip a new
  array), so an editable mesh's IDs are written in its node as runs,
  `face_ids: [[id, faces], ...]`. Runs that do not cover the mesh (an older
  release edited it) are dropped; malformed ones are refused. Nodes that
  shared a mesh share it again.
- **Multi/Sub-Object** (`document/materials.ts`, `dialogs/MultiMaterial.tsx`):
  a material may hold `subs`, one per ID in order, each naming a library
  material or none. `materialLooks` resolves them (nested Multi/Sub-Objects
  show as none); IDs past the last wrap. Library pruning keeps what a worn
  Multi/Sub-Object names. In the editor: a Multi/Sub-Object button, Set
  Number, and a material per ID from the scene or another slot.
- **Drawing**: `shadedGeometry(mesh, looks)` orders triangles by slot into
  three.js draw groups; viewports keep one Phong material per look (missing
  sub-materials show the wire colour), renders one physical surface per look
  (reflections update each mirroring one). Exports carry one mesh per
  sub-material, the later ones as child nodes.

## Choices worth a look

- Sub-materials are library materials named by id, not materials nested in
  the Multi/Sub-Object, which keeps one library and one editor; a sub chosen
  from a draft slot joins the scene at once.
- Sample slots draw a Multi/Sub-Object with its own (unused) Standard
  parameters.
- No scene version change: older releases keep `subs` and `face_ids` as
  unknown fields and show one material per object.

## Verification

- `cd ui && npm test`: 61 files, 362 tests, all passing (new: box IDs,
  Set ID and Select ID, extrusion sides, MeshSmooth, the Material modifier,
  `face_ids` in files, looks and wrapping, library pruning, draw groups and
  export parts; viewport tests now read the first look).
- Build, manifest `--check` and `scripts/verify.py` (18 checks, Ruff): all
  passed, exit 0.
- Harness: a box wearing a Multi/Sub-Object of Red, Blue and none showed a
  blue top (ID 2), a red right side (ID 4, wrapping to 1) and a green front
  (ID 3, no material: the wire colour); Get from Selection showed the
  Multi/Sub-Object rollout with its three IDs. The sub-material pickers were
  then made compact (same rule as the map chooser), not re-checked by eye.

## Next

Video export and text shapes (0.0.20), then the Unwrap UVW editor.
