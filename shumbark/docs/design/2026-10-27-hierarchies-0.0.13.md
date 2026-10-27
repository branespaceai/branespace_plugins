# Shumbark Studio 3D 0.0.13: hierarchies

Date: 2026-10-27. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.13 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. Built in the
worktree `branespace-shumbark-plugins-2026-10-26` on `codex/shumbark-rnd`
after 0.0.12 (`7b165ee`, merged into `main` as `73698ff`).

The owner agreed to hierarchies as the next release: Select and Link and
Unlink Selection, a Hierarchy tab with Affect Pivot Only, Affect Object
Only, Center to Object, Align to World and Reset Pivot, a Group menu with
Group, Ungroup, Open, Close, Attach and Detach, children following their
parents in viewports, renders, animation and Track View, Select by Name as
a tree, and glTF keeping its tree on import and export.

## What was built

- **Links** (`hierarchy/links.ts`): any object may hang from a parent
  (`parent` in the scene file); its transform is then relative to the
  parent's. World matrices are worked out once per scene and shared: an
  object whose transform, pivot offset and parent's placement did not
  change keeps its matrix objects from scene to scene, so the viewports
  tell what moved by identity, as before. A file whose links loop, nest
  more than 1,000 deep or name a missing parent is refused. A node of a
  kind from a newer release still places what hangs from it, by its
  transform as far as it can be read.
- **Linking** (`hierarchy/linking.ts`): linking, unlinking, deleting a
  parent (what hung from it hangs from the next object above it) and
  grouping all keep each object where it stands at the current frame. Its
  transform and every position, rotation and scale key are carried into
  the new parent's space by the same change, custom slopes included;
  rotation keys keep the turn each adds to the one before (a spin from 0 to
  720 degrees stays one). A group whose members all leave goes too.
- **Moves** (`hierarchy/moves.ts`): Move, Rotate and Scale work in world
  terms for an object wherever it hangs; only the selection's top-level
  objects change and the rest follow. These edits moved here from
  `document/edits.ts` and `document/transforms.ts`, which is now pure
  transform math with one addition, `nearestDegrees`.
- **Pivots** (`hierarchy/pivots.ts`, `panel/HierarchyPanel.tsx`): geometry
  may sit apart from its pivot by an `offset` (position, rotation, scale),
  which its children do not follow. Affect Pivot Only moves and turns
  pivots, keeping the geometry and the children in place; Affect Object
  Only moves, turns and scales the geometry about its pivot. Center to
  Object or to Pivot, Align to Object, to Pivot or to World, and Reset
  Pivot, as the classic panel had them, and Link Info. Leaving the
  Hierarchy tab turns both modes off.
- **Groups** (`hierarchy/groups.ts`, `dialogs/GroupDialog.tsx`): a group
  is a head node (`kind: "group"`, `open`) its members hang from. A
  selection takes in a closed group whole (the outermost closed group
  around what was clicked), commands name it once, and transforms move the
  head. Open, Close, Attach (a click on the group to join), Detach,
  Ungroup and Explode. An open group shows as a pink box round its members,
  which a click selects (`viewports/groupBoxes.ts`).
- **Dummies**: Helpers > Dummy in the Create tab (and the Model menu)
  places a box on the construction plane, as wide as its Size every way.
  It never renders and draws as a cyan icon.
- **Select and Link** (`interaction/linking.ts`): press on an object or
  the selection, drag to the parent and let go; a dashed line follows the
  pointer and the status line names the parent under it. A press away from
  objects selects with a region. Link and Unlink are the first buttons of
  the main toolbar and in the Edit menu.
- **Everywhere else**: viewports, icons, lights, camera views (navigating
  a linked camera moves it under its parent), picking, the gizmo, region
  selection, sub-object editing of a linked or offset mesh, extents and
  renders all use the world placement. Select by Name lists objects as
  they hang (Display Subtree, on once anything is linked; a closed group
  shows as `[Name]`), Track View lists animated objects under the animated
  objects they hang from, and the Transform rollout says its values are
  relative to the parent.
- **Files**: glTF export writes the tree (dummies and group heads as
  nodes without meshes, geometry apart from its pivot written where it
  sits); import keeps it, making a node with several parts, or with
  nothing of its own but children, a dummy. OBJ and STL bake each object's
  world placement. A scene with links or offsets is written as scene
  version 2; other scenes stay version 1.

## Choices worth a look

1. **Keys are carried into the new parent's space on linking.** The child's
   motion stays exactly the same while its parents keep still, and spins
   stay spins. I could not check what the classic modeller did with keyed
   children; the alternative is to keep the keys' numbers, which changes the
   motion (a child moving along world X would move along the parent's X).
2. **Links and pivots never key.** Any edit that changes a link or a pivot
   offset is written with Auto Key off, so linking at frame 50 with Auto
   Key on makes no keys. Moving a pivot shifts its object's own position
   and rotation keys by the change, as edits with Auto Key off do; that
   keeps the object in place at every frame only while its rotation is not
   animated.
3. **Pivots are offsets on geometry only.** Lights, cameras, dummies and
   group heads have no geometry to keep apart: Affect Pivot Only moves them
   themselves while their children stay, and Affect Object Only does
   nothing to them. The modifier stack still works in the geometry's own
   space, so a Bend keeps bending about the object's own centre after its
   pivot moves.
4. **Unevenly scaled parents shear their children, as matrices do.** The
   viewports, renders and exports show the shear; linking, moving and
   pivot changes keep objects exactly in place unless a parent is scaled
   unevenly, where the stored transform (position, rotation and scale) can
   only come near.
5. **A closed group selects whole, head and members**, and the panels,
   status line and undo labels count it as one. Opening a group keeps its
   head selected; closing selects it whole again. Linking an object to a
   closed group makes it a member.
6. **Scene version 2 only when needed.** 0.0.12 would read links as unknown
   fields and show linked objects in the wrong place, so a scene with links
   or offsets is version 2 and older releases refuse it with their "newer
   release" message; scenes without either stay readable by them.
7. **Dummies were not in the plan.** I added them because glTF files are
   mostly trees of empty nodes, and keeping the tree on import needs
   something for those nodes to become; they are also the classic way to
   carry a hierarchy.
8. **The export's axis root is marked.** glTF export keeps its root node
   that turns Z up into Y up, now marked with `extras.shumbark_axes`, so
   that importing the file back does not wrap everything in a dummy. Files
   exported by 0.0.7 to 0.0.12 have no mark and come back under a dummy
   named after the scene.
9. **Deleting a parent relinks to the next object above**, not to the world.

## Verification

- `cd ui && npm run build`: `shumbark.js` 1,106,443 bytes (sha256
  `d3109952…`), `shumbark.css` 72,348 bytes (`fcf46284…`),
  `compute-worker.js` unchanged at 4,352 bytes (`4035f148…`).
- `npm test`: 279 tests in 43 files pass, 28 of them new: world placement
  and matrix reuse, file links, offsets, versions and refusals; linking
  under turned, scaled and mirrored parents, loops, keys carried with spins
  kept, deleting and cloning, links never keyed; world-space moves under a
  parent; every pivot and object-only edit and alignment, pivots never
  keyed, rounding; grouping, whole-group selection, open and close, attach,
  detach, ungroup, explode, deleting and cloning groups; the Select and
  Link and Attach tools; the Hierarchy tab, Select by Name's subtree and
  Track View's nesting; glTF trees with dummies, groups and offsets, and
  multi-part nodes. Existing tests changed only for the new menu, the
  scene version a newer release has (now 3) and the moved imports.
- `BRANESPACE_CORE_ROOT=<core> python3.14 -I -B scripts/verify.py --ruff
  <core>/.venv/bin/ruff`: 18 tests pass, Core's own validator and the
  structure limits among them; Ruff check and format clean.
- Harness (`rd/harness/studio.html` in Chromium, real mouse and keys): two
  boxes made by dragging; Select and Link from one to the other ("Linked
  Box001 to Box002.", Link Info "Box001 hangs from Box002"); moving the
  parent moved the child in all four viewports, and the saved file was
  version 2 with the child's local position unchanged. Select All and
  Group… named Group001; a click on either box then gave "1 Group
  Selected"; Group > Open drew the pink box and a click picked one box.
  Affect Pivot Only and a Move drag moved Box002's pivot by 33.3 units
  while both boxes stayed (the file showed the offset and the child's
  compensated position; this found and fixed float noise in moved
  pivots). A Dummy placed from Helpers; the open group linked to it by
  dragging from the pink box; with Auto Key on at frame 50 the dummy was
  turned, and only the dummy got keys (0 and 50) while the group and boxes
  turned with it and stood level again at frame 0. Select by Name listed
  Dummy001, [Group001], Box002 and Box001, each indented one level deeper.
  After the last rebuild: the Transform rollout of a linked box said
  "Relative to its parent, Box002."
- Not verified: Attach, Detach, Ungroup, Explode, Close, Affect Object
  Only, the alignments and Reset Pivot by real mouse (tests only); linking
  an animated object by real mouse; glTF tree export and import in the
  browser (tests only); a linked camera viewport; the real Shell, Safari
  and Firefox.

## Next

`docs/design/` now holds 15 entries, the limit; the next note needs the
folder split first. Open: target cameras and target spots (a camera that
looks at a node), `.3ds` keyframer trees, Link Info's inherit locks, and
the real-Shell check of 0.0.6 to 0.0.13.
