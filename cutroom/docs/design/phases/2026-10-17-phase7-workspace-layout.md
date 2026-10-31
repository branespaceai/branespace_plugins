# Cutroom Studio: Phase 7 workspace layouts

Date: 2026-10-17. Mode: R&D. Status: built and verified in the harness;
not committed. Plugin version 0.3.0.

## Why

Editing suites let the user shape the workspace: Premiere and After
Effects resize frames with splitters, fold them away, maximise one with
the ` key and keep named workspaces; Final Cut keeps a smaller set of
workspaces. The owner asked for the same kind of navigation help.

## What was built

- `ui/src/app/layout.ts`: a pure layout model. Expanded sizes for the
  browser, inspector and timeline, a collapsed flag per panel, one
  maximised frame, four presets (Edit, Effects, Assembly, Review; a
  preset may also pick the browser tab), clamping against the measured
  viewport (the browser is clamped first and only promises the
  inspector its minimum, the viewer keeps 280 px), resize from a drag
  base so a drag never accumulates rounding, folding and unfolding,
  "show all panels", grid templates, a stacked mode below 760 px, and
  the preset a layout still matches.
- `ui/src/panels/Splitter.tsx`: a `role="separator"` divider with
  pointer drag (signed towards "grow"), arrow keys, Home and End, Enter
  to fold or unfold, double-click to reset, and ARIA values.
- `ui/src/panels/Frame.tsx`: the frame controls each panel header shows
  (fold, maximise or restore) and the rail a folded panel becomes.
- `App.tsx`: the layout signal, a ResizeObserver on the workspace,
  inline grid templates, splitters and rails in the grid, the toolbar
  workspace menu (presets with a check mark, reset, show all), the
  ` shortcut for the frame under the last click or focus, and the
  browser tab lifted into the app so a preset can choose it.
- Styles: splitter grips with hover and active accents, vertical and
  horizontal rails, maximised and stacked rules, and an unlayered
  `[hidden]` rule, because the UIKit's own lives in a cascade layer that
  the panel display rules would outrank.
- Nothing is stored: the sandbox has no storage, so the layout lives as
  long as the tab, exactly like the cut.

## Verified

- 74 vitest tests (new: the layout model and splitter suites in
  `ui/tests/workspace.test.tsx`, and an app test that
  steps a splitter with the keyboard, folds the browser into a rail,
  expands it again and maximises the timeline with the ` key).
- Harness in the desktop pane: dragging the browser splitter widens the
  browser and the menu reads "Custom"; the inspector folds into a rail
  and unfolds from it; the timeline maximises to the whole workspace
  and ` restores it; the Review preset shows both rails and a large
  viewer with its check mark in the menu.

## Defects found and fixed on the way

- `hidden` did nothing for the panels at first: the UIKit's hidden rule
  is layered and lost to the unlayered panel display rules. An
  unlayered rule inside the workspace fixes it.

## Limits

- Frames cannot yet be dragged to other positions or torn off; the
  arrangement is fixed, only sizes, folding, maximising and presets
  change.
- Layouts are not remembered across mounts; a record-backed workspace
  preference would need a host-side decision.
- Verified in the desktop pane only; the Kobalte menu there closes
  slowly because the pane throttles animations.
