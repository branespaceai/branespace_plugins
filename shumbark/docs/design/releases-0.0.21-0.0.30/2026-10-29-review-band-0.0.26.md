# Shumbark Studio 3D 0.0.26: review fixes, a standalone check and the band under the menus

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.26-0.0.28 as one commit on `codex/shumbark-rnd` after 0.0.25
(`85464fe`). Plugin version 0.0.28 carries it (0.0.26 was never released on its
own). Core `a7f9e3c59` as before; no Core change was needed.

The owner agreed to four points: a real-Shell check, a review of 0.0.22-0.0.25,
Break and Unfold for UVs (0.0.27) and glTF animation (0.0.28). During the work
the owner added: "I recommend testing Shumbark in standalone app run. branespace
is currently under heavy development", and on the 0.0.25 command row: "when I
said to move top toolbar on the same row as the tabs, I meant tabs and their
content. Currently, the content of the tabs is not horizontally aligned with the
tabs. Feel free to make the top toolbar buttons larger to fit the space."

## The real Shell, until the owner stopped it

A throwaway node ran beside the owner's: Core read-only from its own checkout
(`serve --home <scratchpad home> --port 8794`, the Shell through Core's own Vite
on 5193 with its cache in the scratchpad), the plugin installed, enabled and
activated from this worktree. `find <core> -newer <marker>` afterwards found only
a design document of the owner's own work. The built-in browser pane still ends
every plugin view with "The installed plugin view handshake timed out" (its
sandboxed frames never load); in Chrome the Studio opened after Branespace's
authorization screen, its frame 1,882 by 846 pixels, the bars on one row. Then
the owner asked for the standalone run instead, and the node was stopped.

## The standalone check

In the harness (`rd/harness/studio.html`, 1,280 by 760), driven by script:
System Check (WebGL2, the compute worker's round trip after 0.0.22's folder
moves: 1 MiB in 19 ms); W, E, R and Q; F5 (default prevented); undo and redo;
one Tab stop per bar; Save, Open of the saved file, New asking before it
discards; OBJ import (two objects); glb export (a valid glTF 2.0 file); a render
and Save Image (a 640 by 480 PNG); ten frames saved as a ZIP and as a WebM that
plays (320 by 240, ten frames decoded); a bitmap in the Material Editor (its
colours in the slot); View > Shelf, the Command Panel button, Single and Four
Views and a fold handle; a Boolean; Text with accents and Extrude; Spray at
frame 30 in a glb export; the dark skin. In Edit UVWs on a flattened box, by
pointer: a vertex dragged 30 by 20 pixels and an edge dragged as one undo step
each, Stitch Selected (24 open edges to 12 shared), Relax. Two faults came up,
both fixed below: Ctrl/⌘Z did nothing while the focus was in the window, and
the window's pointer capture was unguarded. Copy to Clipboard was skipped so
as not to overwrite the owner's clipboard.

## The band under the menus

`chrome/Toolbars.tsx` `TopBars`: the status line's groups, then the shelf (its
tabs over the chosen tab's buttons, one block, so the buttons start under the
first tab), then Track View and the Command Panel. Every button on the band is
the shelf's size (32 pixels, 24-pixel icons; axis buttons 24 wide). The status
line takes the width of one row first (`flex: 1000 1 0` up to `max-content`),
the shelf the rest, never less than its tabs; its buttons scroll sideways rather
than widen it (`contain: inline-size`).

| Frame width | Status line | Band | Viewports start |
| --- | --- | --- | --- |
| from about 1,262 px | one row | 66 px | 107 px |
| 1,000-1,261 px | two rows | 71 px | 112 px |
| below 1,000 px | a row of its own above the shelf | 102 px | 143 px |

## Review fixes

Two independent read-only reviews (geometry and document model; UI) gave 21
findings, each checked against the code; all are fixed, with tests.

- Edits at frame 0 of animated objects had no effect and Convert dropped keys
  there: `applyAtFrame` took the shown scene being the stored one (as at frame
  0, where keyed values equal stored ones) to mean nothing was animated. A keyed
  modifier removed there left its tracks, which the next modifier given its id
  inherited, and the file then failed to open.
- Collapsing an editable mesh's stack (and converting a skinned or rippled mesh)
  dropped its transform keys: `kept()` now carries `placementKeys`.
- Booleans left T-junctions where faces beyond the other solid's box meet faces
  it cut (122, 48 and 489 unmatched edges in three cases): a pass after the
  pieces join puts those corners into the edges they lie on; now 0.
- A drop resting on a Deflector slid on past its edge, floating in the air: it
  now leaves at the edge and falls on.
- A skinned mesh did not change when a bone's Length did (cache key).
- Stitch of a whole flattened sphere took 9.4 s (one island pair per pass): each
  pass now closes every disjoint pair, with island sizes counted once (27 ms).
- Deleting an IK chain's goal or a named selection set's member left its id
  behind for a later object to inherit.
- 0.0.21 writes the Unwrap fingerprint back after editing coordinates itself:
  a `uvs_checksum` of the coordinates now tells, and only their corner count is
  checked then.
- The level keys turned a particle system into a mesh; they now refuse, as
  Convert does.
- Edit UVWs, its checker and the loft curve window carried over to a new or
  opened document (ids are given out again) or outlived their object: they
  close then. The Modify panel's chosen stack entries start afresh too.
- A click on a bar button or shelf tab kept the keyboard focus there, so Home
  and End moved within the bar instead of the time slider, and the help line
  hid what the button did: pressing with the pointer leaves the focus where it
  was (checked with real clicks), and using a button clears the help line.
- With every status line group folded there was no Tab stop: the first handle
  is one then.
- Undo and redo pass through from floating windows (other keys still do not).
- Edit UVWs: a cut-off drag (pointercancel) left its move; Ctrl/Cmd area drags
  replaced the selection instead of taking from it; Reset UVWs threw once the
  object was gone; each pointer move rebuilt the sub-objects and stroked every
  edge alone (the drag now holds its start's sub-objects; one path a colour);
  a modifier button during a creation step did nothing; the floating window's
  footer was built twice.

## Recorded, not fixed

Composite glyphs whose parts overlap (Ç ç ę Ş ş Ų) still fill and extrude
across each other: joining their outlines needs a polygon union that was more
than a side fix. The real Shell items of the checklist wait for Core.

## Verification

`cd ui && npm test`: 66 files, 409 tests at this release (new: frame-0 keying,
collapse keys, Boolean edges, sliding off a deflector, the skin cache, stitching
a sphere of 100-odd charts, deleted goals and set members, the checksum, the
level keys, Edit UVWs' drags and Reset, the bars' focus and Tab stop, Edit UVWs
across Open with undo from inside it). Build passes; the harness checks above.
