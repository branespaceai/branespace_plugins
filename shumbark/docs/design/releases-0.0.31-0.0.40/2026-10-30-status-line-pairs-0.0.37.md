# Shumbark Studio 3D 0.0.37: the status line in pairs

Date: 2026-10-30. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.37 (never released).
Core `a7f9e3c59` as before; no Core change was needed. Built after 0.0.36
(`5849d47`).

With a picture of the status line, the owner asked that no button be left
alone in a row, suggesting Track View be moved in to make a group even, and
that the Command Panel toggle leave the bar: it is rarely used and stays in
the View menu. Since 0.0.34 a group of three stood its last button centred
across both rows (Save, IK and Render), so three groups were odd; Track View
and the Command Panel stood apart at the band's far end.

## What was built

- **Pairs** (`chrome/bars.ts`): every status line group has an even number of
  buttons and fills both of its rows. A group's buttons fill its top row and
  then its bottom one (the grid's own order, which the axis restrictions
  already used), so the groups of four are listed row by row to stand their
  pairs one above the other, as Undo stands over Redo:
  - File: New over Open, Save over Save As (the File menu's first two
    sections). Save As is new on the bar.
  - Linking: Select and Link over Unlink Selection, Bind to Space Warp over
    Interactive IK. Bind to Space Warp, the classic modeller's third linking
    button, is new on the bar: it starts the pick the Modify tab's Space
    Warps rollout starts (`pickWarp`), shows pressed while it waits, and can
    be pressed while one object with geometry is selected and the scene has
    a space warp, or while it waits, to stop.
  - Editors and Rendering: Track View over the Material Editor, Render Setup
    over Render (the classic toolbar's order, Track View first).
- **No Command Panel button, no far end**: the Windows group is gone with its
  two buttons; View > Command Panel shows and hides the panel as before.
  The status line's far-end groups, the second status line and the rule for
  an odd group's lone button went with it, and the Command Panel icon.
- **Icons**: Save As, a floppy with a pencil; Bind to Space Warp, Link's
  upper half holding a wave.
- **Narrow frames** (`chrome/chrome.css`): without the far-end group the band
  needs about 1,040 pixels instead of 1,090, so the shelf takes its own row
  below 1,050 pixels (it was 1,100). The narrow-frame rule stood before the
  shelf's own rule of the same weight, which overrode it: since 0.0.33 the
  shelf only wrapped by itself, keeping its rule and indent on its own row.
  The rule now follows the shelf's rules.
- The Create tab's note for space warps names Bind to Space Warp in the
  status line.

## Choices worth a look

- Save As and Bind to Space Warp fill File and Linking rather than buttons
  being taken away; New stays, though it is used about as rarely as the
  Command Panel toggle was.
- Track View joins the rendering group rather than Linking.
- Pairs one above the other keep New, Open, Link and Unlink where 0.0.36 had
  them; the Material Editor moves to the bottom row and Render Setup to the
  top.
- The arrow keys move along the bar in its order, so within a group of four
  they cross the top row and then the bottom one, as across the axis
  restrictions.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 71 files, 470 tests.
`tests/chrome/bars.test.tsx` now checks that every status line group has an
even number of buttons, the pairs of File, Linking and Editors and
Rendering, that there is no Command Panel button, Bind to Space Warp's
enabled and pressed states and its action, Save As's shortcut and action,
the band's two parts and each group's columns, and that folding File takes
four buttons. Build, manifest `--check`, and `scripts/verify.py` (19 checks,
Ruff): all passed, exit 0. The bundle is 1,553,750 bytes, 19,114 under the
budget.

Harness (1,024 by 768): the buttons stand where intended (File: New at 16,40,
Save at 50,40, Open at 16,74, Save As at 50,74; Linking and Editors and
Rendering likewise). With a Plane and a Ripple made and the plane selected,
Bind to Space Warp is enabled; pressed, it shows pressed and the prompt asks
for the warp, and a click on the Ripple binds the plane (Undo reads "Undo Bind
Plane001 to Ripple001" and the Modify tab lists Ripple001). Pressed twice, it
stops and Select comes back. At 1,060 pixels the shelf stands beside the
status line with its tabs whole and its rule; at 1,040 it takes its own row,
full width, without its rule. Not tried: the real Shell.
