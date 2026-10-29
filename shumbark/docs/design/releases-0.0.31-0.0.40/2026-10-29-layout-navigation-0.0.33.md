# Shumbark Studio 3D 0.0.33: menus, band, windows, splitters, tooltips and navigation

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd` after 0.0.32 (`b2f9a24`). Plugin version
0.0.33 (never released). Core `a7f9e3c59` as before; no Core change was
needed.

The owner's seven points after 0.0.32: compact menus that scroll (the Model
menu ran off the frame); the status line in two rows in a slightly taller
band, leaving the shelf's tabs the room; every window resizable; splitters for
the Command Panel and the viewports; the Create tab's nine categories as a
dropdown; Kobalte tooltips everywhere instead of the browser's slow titles; and
the camera tooltips naming their keys, with navigation on Alt, Option and Shift
with the mouse buttons as in Maya.

## What was built

- **Menus** (`chrome/chrome.css`): rows 24 pixels high at 12.5 pixels (the
  UIKit's comfortable density made them 44), check column 16, separators 3.
  Every menu, the viewport label menus with them, is at most the height Kobalte
  gives it to the frame's edge (`--kb-popper-content-available-height`) and
  scrolls past it. The Model menu's 29 rows take 716 pixels.
- **The band** (`chrome/Toolbars.tsx`, `chrome.css`): each status line group is
  a grid of two 32-pixel rows, as many columns as half its buttons (File 2,
  Undo and Redo 1, the axis restrictions 3 over 3, Windows 1), its fold handle
  the height of both. The band is 73 pixels; the shelf's tabs are 28 high at
  12.5 pixels. The status line takes 428 pixels where it took about 670, so the
  band is one row from about 1,091 pixels of frame (was 1,262); below 1,100 the
  shelf takes a row of its own under the status line.
- **Tooltips** (`chrome/Tip.tsx`): `Tip` is a Kobalte `Tooltip` whose trigger is
  the element itself (`as={Button}`, `as="button"`, `as="span"`...), in the
  UIKit's `br-tooltip` look: it opens at once (open and close delays 0), closes
  as the pointer leaves or presses, names the key after the text and pointer
  gestures under it, and sets `aria-describedby` while open. Every native
  `title` that was a tooltip (42 of them in 19 files, one of them every bar
  button's) uses it now; the tool box's open to the right, the time bar's and
  status bar's above. A time bar key mark is both its context menu's trigger and its
  tooltip's, through Kobalte's `as` callback.
- **Windows** (`dialogs/frames.tsx`): eight handles along the edges and corners
  (5 pixels on the edges, 16 in the rounded corners) resize a window, never
  below 240 by 120 nor out of the frame, the opposite edges standing still.
  `FloatingWindow` keeps the size it is given (`data-sized`). The UIKit's modal
  `DialogWindow` (whose vendored source is pinned) is wrapped: the handles go
  in its header actions, the only slot outside the scrolling body, and once
  moved by its title bar or resized it stands at a fixed place and size until it
  closes. The windows whose content has a size of its own follow theirs: Edit
  UVWs' view is a square its column wide and, once resized, as high as the
  window lets it (`ResizeObserver`, the mapping keeping its share of the view),
  with the tools scrolling beside it; Track View's editors fill the window;
  the rendered frame fits in keeping its shape; the loft curve plot scales with
  the window's width (the pointer measured in the plot's own units).
- **Splitters** (`chrome/Splitter.tsx`): a WAI-ARIA separator to drag, moved by
  the arrow keys too (Shift 50 pixels, else 10; Home and End to its limits) and
  put back by a double-click. One stands between the viewports and the Command
  Panel (180 pixels to all but 400 of the frame, 228 at first); the panel
  shrinks to 180 before the viewports go below 160. Two stand on the gaps
  between the four viewports, with a knob where they cross that moves both
  (`viewports/layout.ts`: `Split` shares of the area, each viewport keeping
  48 pixels; the shares hold as the area resizes). The viewports' sections are
  keyed by slot now, so a drag moves their labels and borders instead of making
  them, and their menus, again at every move.
- **Create categories** (`panel/CommandPanel.tsx`): the nine (Geometry to
  Systems) are the UIKit Select (`Choice`) labelled Category, naming the one
  shown.
- **Navigation** (`viewports/navigation.ts` `gestureFor`, `ViewportArea.tsx`):
  whatever tool is on, Alt + left drag orbits (Perspective; elsewhere the note
  as before), Alt + middle drag pans and Alt + right drag zooms, dragging right
  or up zooming in about the press; the middle button alone pans and Ctrl+Alt +
  middle zooms, as in the classic modeller. Option-Command and Option-Control
  with the left button pan and zoom, for a Mac mouse or trackpad without the
  other buttons. Shift held as such a drag starts keeps it to the direction its
  first 4 pixels go. A gesture works even while a creation step follows the
  pointer, which goes on afterwards. The tool box adds Zoom (drag up or right to
  zoom in); Zoom, Pan View and Arc Rotate list their gestures in their tooltips
  in the platform's keys, and Help > Keyboard Shortcuts and the README list
  them all.
- **Selection keys** (`interaction/tools.ts` `selectionKeys`): with Alt taken,
  taking away from the selection is Ctrl (Command) + Shift, a click or a region;
  Ctrl alone adds, and a Ctrl-click on a selected object still takes it out. A
  transform tool's Ctrl+Shift press on an object only takes it out, moving
  nothing; on sub-objects it takes the pressed ones out.

## Choices worth a look

- 3ds Max's Alt-to-subtract and Alt + middle to orbit give way to Maya's Alt
  drags, as the owner asked; Ctrl+Shift was the free pair (Shift alone clones,
  Ctrl alone adds). Easy to change in `selectionKeys` and `gestureFor`.
- Dragging right or up zooms in, for both Maya's dolly (right) and the classic
  Zoom (up).
- No new keys for the navigation tools: the browser keeps Ctrl+R and Ctrl+P, and
  the gestures are what the tooltips name.
- The splitters' places live with the session, as the active viewport,
  maximizing and the bars shown do, not in the scene file.
- The Model menu stays one list, compact and scrolling, rather than submenus.
- Disabled buttons show their tooltips in Chromium, which sends pointer events
  to disabled controls; Safari is not verified.
- Modal dialogs move as well as resize: a centred dialog resized from one edge
  would grow on both sides.

## Verification

`cd ui && npm test`: 70 files, 458 tests. New: `tests/viewports/navigation.test.tsx`
(the gestures, the zoom factor, the selection keys, split layouts, and a
mounted viewport area: Alt + left drag turns Perspective by 40 × the orbit rate
with the pitch kept, Shift keeps a diagonal drag across, Alt + right zooms by
e^(-0.3), Alt + middle and the middle button alone pan, Top is not turned, the
Zoom tool zooms on an up drag, the splitters and the knob resize the viewports
without activating one, a double-click puts them back);
`tests/chrome/frames.test.tsx` (resize and move arithmetic, the splitter's drag,
keys, limits and double-click, a floating window resized from two edges, a modal
one moved and resized, its close button still closing it). Changed: the bars'
tooltip (name, key, `aria-describedby`, no `title`, hidden on press, a disabled
button's too, closed on leave), two-row columns and the navigation buttons'
gesture lines; the Create dropdown picked as a mouse picks; a key mark's
tooltip and context menu; Ctrl+Shift taking out by click and region. Build,
manifest `--check`, and `scripts/verify.py` (19 checks, Ruff): all passed,
exit 0.

Harness (1,280 by 760 unless said, real pointer events): the Model menu's rows
23.6 pixels, 716 in all; at 520 high it scrolls in 477 to its last item.
Hovering Select and Link shows its tooltip under it at once; the disabled Undo
shows "Undo ⌘Z". The band one row at 1,100 (status line 428, shelf 598, Windows
42), two at 1,000. The panel splitter dragged 150 left: the panel 378, the
viewports 850. The knob dragged 100 right and 60 down: Top 525 by 347,
Perspective 323 by 227, Perspective still the active one. The Material Editor
resized from its corner to 390 by 558, its body scrolling; Scene Settings moved
by its title to (224, 63) and resized to 614 by 422, still open, no text
selected. A box with Unwrap UVW: Edit UVWs opens 736 wide with its view at 400
as before; resized to 946 by 697, the view is 605 and the tools fit beside it.
Arc Rotate's tooltip stands right of the tool box: "⌥ + drag", "Shift with it:
one direction only", "Perspective views". The Create dropdown chose Cameras:
Target and Free. Alt drags sent as pointer events turned, zoomed and panned
Perspective with no selection rectangle (the pane's own drag tool holds no
modifier keys, so a real Alt drag was not made there).
