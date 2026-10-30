# Shumbark Studio 3D 0.0.34: an even two-row status line, and Shift+Alt panning

Date: 2026-10-30. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.34-0.0.35 as one commit on `codex/shumbark-rnd` after 0.0.33
(`7085c8e`). Plugin version 0.0.35 carries it (0.0.34 was never released on
its own). Core `a7f9e3c59` as before; no Core change was needed.

The owner's two points after 0.0.33: with an Apple Mouse, whose middle button
is no good for dragging, Shift and the left button should pan; and the
two-row status line should be more ergonomic, without its odd gaps and its
buttons of different widths.

## What was built

- **Shift+Alt pans** (`viewports/navigation.ts` `gestureFor`): Shift+Alt
  (Shift-Option) with the left button pans whatever tool is on, as
  Option-Command already did, so with one button Option orbits, Shift-Option
  pans and Control-Option zooms. Shift alone with the left button is
  untouched: it is still the transform tools' Shift-copy.
- **Shift straightening** (`straightens`, `ViewportArea.tsx`): Shift held as a
  navigation drag starts keeps it to one direction, except where Shift picked
  the gesture (Alt with the left button). Shift with a middle-button drag, or
  with Pan View's or Arc Rotate's own drag, still straightens it.
- **Tooltips and lists** (`chrome/bars.ts`, `app/App.tsx`, README): Pan
  View's tooltip adds "Shift+Alt + drag, with no middle button" ("⇧⌥ or ⌥⌘"
  on a Mac); the Shift line reads "With the tool on, Shift + drag: one
  direction only"; Help > Keyboard Shortcuts and the README's keys table say
  the same.
- **The status line** (`chrome/chrome.css`): every button is the same
  32-pixel square, the axis restrictions too (they were 24 wide), in columns
  of fixed width. A group with an odd number of buttons (File, Linking,
  Rendering, three each) takes its last button out of the row flow: it holds
  the last column's two rows and, the group centring its items, stands in
  the middle of them, so no group shows a missing button. Rendering is in
  the classic toolbar's order, Material Editor, Render Setup, Render, so
  Render is the button standing alone.

## Choices worth a look

- Not plain Shift + drag: that is the transform tools' copy (`selectionKeys`
  and the Move, Rotate and Scale tools in `interaction/tools.ts`), the
  classic modeller's way to clone. A pan on it would either take cloning away
  or work only from empty space, with a press that lands on an object copying
  it instead, which is just what happens when the view is zoomed in close.
  Shift+Alt keeps every navigation gesture on Alt, where it works over
  anything; it is also the three-button emulation Blender offers.
- Shift no longer straightens an Alt + left drag, since it now picks the pan
  (Maya's Shift-Alt straightened tumble gives way); the Arc Rotate tool with
  Shift straightens an orbit.
- The lone button is centred, not a double-height button and not a reason to
  add or move commands to make every count even: every button stays one
  square, and no command moved group.
- The axis buttons' 8 extra pixels each make the status line 452 pixels (was
  428); the band still fits one row from about 1,089 pixels of frame, inside
  the 1,100-pixel breakpoint, which stays.
- On Windows, Left Alt + Shift switches the input language when more than one
  is installed; a Shift+Alt drag may do that too there. Not tried.

## Verification

`cd ui && npm test`: 70 files, 460 tests. New in
`tests/viewports/navigation.test.tsx`: the gesture table for Shift (Shift+Alt
+ left pans, Shift + left is left to the tools, Shift + middle pans) and for
`straightens`; a mounted viewport area where a Shift+Alt + left drag of
(30, 20) pans Perspective exactly as `panView` does for (30, 20), the yaw and
pitch kept; with Arc Rotate on, a Shift drag turns by 60 times the rate with
the pitch kept, and a Shift + middle drag pans straight down by 50. Changed in
`tests/chrome/bars.test.tsx`: the navigation tooltips' lines. Build, manifest
`--check`, and `scripts/verify.py` (19 checks, Ruff): all passed, exit 0.

Harness (1,024 by 768 unless said): every status line button 32 by 32; Open
under New at (16, 74), Save at (50, 57), IK at (180, 57) and Render at
(426, 57), halfway between the rows at 40 and 74; XY 32 wide under X. At
1,100 pixels the band is one row (status line 452, shelf 574, Windows 42).
Pan View's tooltip: "Middle-drag", "⌥ + middle-drag", "⇧⌥ or ⌥⌘ + drag, with
no middle button", "With the tool on, Shift + drag: one direction only". A
Shift+Alt drag sent as pointer events moved Perspective's grid without
turning it, with no selection rectangle and no dialog; an Alt drag then
turned it. Not tried: a Shift-Option drag with a physical mouse (the pane's
drag tool holds no modifier keys), Shift + drag copying in the harness (left
to the unit tests), Windows, and the real Shell.
