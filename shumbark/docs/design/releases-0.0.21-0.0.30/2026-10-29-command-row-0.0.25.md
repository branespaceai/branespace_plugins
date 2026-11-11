# Shumbark Studio 3D 0.0.25: the status line and the shelf tabs on one row

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd` after 0.0.24 (`251f9f0`). Plugin version
0.0.25 (never released). Core `a7f9e3c59` as before; no Core change was
needed.

The owner, after seeing 0.0.23's bars: "I noticed that top toolbar is above
the newly added tabs. I'd like to have both on the same row, because we want
to occupy less of the vertical space, and leave more room for the viewports."

## What was built

- **One command row** (`chrome/Toolbars.tsx` `TopBars`): the status line's
  groups, then the shelf's tabs, then the Windows group (Track View and the
  Command Panel) at the far end. The chosen shelf's buttons fill the row
  below, as before. The Kobalte tabs root now holds both rows, so the tab
  list can stand on the command row while its content stays underneath.
- **Groups marked by data**: a status line group with `end` stands at the
  far end of the row (the Windows group), replacing a stylesheet rule keyed
  on the group's id.
- **Room on the row**: Select by Name and Named Selection Sets moved from
  the status line to the start of the Tools shelf; the axis buttons are 21
  pixels wide, the fold handles 8, the group gaps 2 and the tabs' padding 6.
- **View**: Status Line hides the status line's groups (both parts), Shelf
  hides the tabs and the buttons, and with both hidden the row goes too.

## Choices worth a look

- The row fits from about 1,110 pixels of frame width (status line 515,
  tabs 504, Windows 58 at 12-pixel tab labels). In narrower frames the tabs
  and Windows wrap onto a row of their own, as tall as 0.0.24's layout,
  rather than scrolling out of sight or losing their labels.
- Render, Render Setup and the Material Editor stay on the status line,
  although the Rendering shelf has them too, as they are used all the time.

## Verification

- `cd ui && npm test`: 65 files, 397 tests, all passing (new: the command
  row holds the status line, the tabs and the Windows group in that order,
  and a tab shows its own shelf's buttons).
- Build, manifest `--check`, and `BRANESPACE_CORE_ROOT=... python3.14 -I -B
  scripts/verify.py --ruff ...` (19 checks, Ruff): all passed, exit 0.
- Harness: at 1,280 and 1,120 pixels wide the command row is one row 29
  pixels tall and the viewports start 107 pixels down (about 130 in 0.0.24);
  at 1,000 pixels the tabs wrap onto a second row, as before.
