# Cutroom Studio: owner feedback from the real Shell (2026-10-25)

Date: 2026-10-25. Mode: R&D. Status: one change built and verified as
recorded; one finding for the owner. Plugin version 0.5.1 (uncommitted).

The owner installed 0.5.0 into a fresh Core checkout
(`branespace-fresh-2026-10-24`, Shell on 5273) and ran the Studio from
"+ View". Two observations came back.

## 1. The Studio does not fill the window's height

**Finding, not fixable from the plugin.** The Shell sizes an installed
workspace view with minimum heights only
(`shell/web/src/styles/workspace/workspace.css`:
`.workspace-plugin-pane`, `.workspace-plugin-pane__mount` and
`.sandbox-plugin-view-frame` all carry `min-height: 680px` and no
`height`), and the sandboxed `iframe` created in
`host/pluginViews/sandboxedPluginView.ts` has no height attribute, so
the frame is exactly 680 px tall whatever the window is. The ADR-153
bridge has no message through which a view could ask for more room, and
the frame cannot reach the parent document. The Studio already fills
100 % of whatever frame it gets (`.studio { height: 100vh }`), as the
harness shows. Letting the frame grow is a Shell change (for example a
flex column from the workspace tab panel down to the frame, or
`height: calc(100vh - chrome)` on the mount), which is the owner's call
in Core.

## 2. Splitting was invisible

Splitting existed only as the **S** key. 0.5.1 adds a **Split** button
to the timeline header (scissors icon, "Split the clips under the
playhead (S)") and gives the command Premiere's Add Edit semantics in
`timelineState.split`: with the selected clip under the playhead, only
that clip is cut and its tail becomes the selection; with no selection,
every clip under the playhead on an unlocked track is cut in one
history entry; a locked track is skipped; nothing under the playhead
reports why. `canSplit` drives the button's state. The Timeline panel
takes optional `onSplit` and `canSplit` props, so the panel tests that
mount it without them are unchanged.

## Verified

- `ui/tests/timeline.test.ts` "split at the playhead" (selected clip
  only; all unlocked tracks; a locked track skipped; one undo entry;
  the report when nothing is there) and
  `ui/tests/timelinePanel.test.tsx` "split control" (button follows
  `canSplit`, calls `onSplit`).
- `scripts/verify.py` exit 0 on 2026-10-25 (25 Python tests, build
  check over eight artifacts, the browser suite, Ruff).
- Core (read-only checkout `.venv/bin/python -I -B`): `init`, `plugins
  install`, `enable`, `activate` of 0.5.1 in a fresh disposable home
  (manifest `sha256:3349729f…`, runtime artifacts `sha256:3d1a68ec…`);
  and the upgrade path on a home that had activated 0.5.0: `plugins
  install` reports "Replaced plugin release" and leaves the plugin
  installed but not enabled, so `enable` must run again before
  `activate`, which then succeeds with the same artifact revision.
- Harness (`contextual.html?view=editor&frame=plain`, desktop pane):
  with the playhead two seconds into the seeded title clip, the header's
  Split button cut it into two clips ("Split the clip at the
  playhead.", "2 clips · undo available", the cut marked unsaved).

## Not verified

- The button in the real Shell (the owner's environment); the harness
  was used.
