# Shumbark Studio 3D 0.0.3: transforms

Date: 2026-10-25. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.3 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed.

## What was built

- **Transform edits** (`ui/src/document/transforms.ts`): the rotation
  convention in one place (XYZ Euler degrees applied X, then Y, then Z about
  the world axes; three.js order `ZYX`), the object matrix, and pure edits
  that turn objects about a world axis and scale them uniformly, each about
  its own pivot or about a shared centre. Drawing, picking, extents and
  creation now all use this one module.
- **Edits** (`document/edits.ts`): one-pass updates of several objects,
  hide and freeze flags, and cloning with fresh ids and the next free names
  (Box001 gives Box002). Copies share their parameters object, so the mesh
  cache builds their mesh once.
- **Transform tools** (`interaction/tools.ts`): Select and Move, Select and
  Rotate and Select and Uniform Scale as one tool with three modes. Press on
  an object, as with Move before, and drag: moves follow the view's plane
  or a restricted axis, rotations turn 0.5° per pixel dragged up or down,
  and scaling changes 1% per pixel (exponentially, so up and down undo each
  other). Shift-drag transforms a copy. The status line reads out the move,
  angle or percentage while dragging.
- **Axis restrictions**: X, Y, Z or the XY plane, in the view's axes in
  orthographic views and the world axes in Perspective. A Z move measures
  along the view's normal like a creation height; a rotation turns about
  the restricted axis (Z for XY). **Angle Snap** turns in 5° steps.
- **Transform rollout** (Modify tab): position, rotation and scale (in
  percent) of the selected object as spinners; each typed value, click or
  drag is one undo step named Move, Rotate or Scale.
- **Commands**: Edit > Clone (Ctrl+V, ⌘V on a Mac) copies in place and
  selects the copies; View > Hide Selection, Hide Unselected, Unhide All,
  Freeze Selection and Unfreeze All, each a named undo step.
- **Toolbar and keys**: Select, Move, Rotate, Scale, X, Y, Z, XY, Snap and
  Angle at the end of the menu bar; E, R, A, F5 to F8.

## Choices worth a look

1. **No non-uniform scale tool.** Scaling a rotated object along a view
   axis would shear it, which a position, rotation and scale cannot store.
   The Scale tool is uniform; the Transform rollout scales each local axis.
2. **Transform centre.** One object turns and scales about its pivot,
   several about the centre of their combined box (which can move objects
   up or down when their pivots sit at their bases).
3. **Shift-drag makes one copy** without a Clone Options dialog; instances
   and references (copies that share later edits) come with the modifier
   stack. A Shift-click that hardly moves makes no copy.
4. **F5 never reloads the Studio.** F5 to F8 are the classic restriction
   keys, so the Studio always stops F5 from reaching the browser while it
   has the keyboard, even in a text field. A browser may still keep F6
   (focus the address bar) or F7 (caret browsing) for itself; the toolbar
   buttons always work.
5. **Keys without a `code`.** Some synthetic and assistive inputs send only
   `key`; letters and named keys now fall back to it.
6. **Scale spinners are positive.** Mirroring belongs to a Mirror tool; an
   object mirrored in a file shows a negative percentage and becomes
   positive if its scale is edited there.

## Verification

- `cd ui && npm run build`: `shumbark.js` 791,828 bytes (sha256 `c9da0bea…`),
  `shumbark.css` 61,398 bytes (`0365d024…`), `compute-worker.js` unchanged
  at 4,352 bytes (`4035f148…`).
- `npm test`: 103 tests in 15 files pass.
- `python3.14 -I -B scripts/verify.py --ruff <core>/.venv/bin/ruff`: 18 tests
  pass (Core's own validator accepts the manifest and the built assets, the
  UI suite passes, a fresh build matches the checked-in assets), Ruff check
  and format clean.
- Harness (`rd/harness/studio.html` in Chromium): a box rotated 36° by
  dragging its wire in Top and scaled to 168% about its pivot; the Transform
  rollout showing both; Shift-drag making Box002 and selecting it (with
  scripted pointer events, as the browser tool's drags do not carry Shift);
  the real F5 key restricting to X without reloading; ⌘V cloning; View >
  Hide Selection and Unhide All.
- Found and fixed during the check: the browser tool's ⌘V arrived with an
  empty `code`, so Clone did nothing (now the key fallback, with tests);
  pointer capture is now best effort, so a pointer that cannot be captured
  no longer breaks a drag.
- Not verified: the real Shell's sandboxed frame, Safari and Firefox, and
  what each browser does with F6 and F7.

## Next

The analysis's next milestone, mesh editing and the modifier stack, or
first the remaining classic transform helpers: Mirror, Array, Align, a
Window region mode and Transform Type-In offsets for several objects.
