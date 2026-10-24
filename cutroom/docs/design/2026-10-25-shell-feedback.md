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

## 3. Custom format, and changing the format later (0.5.2)

The project record's `format` was a closed list of four presets, shown
by the host form as raw values, and the only way to change it after
creation was the host's Update form (the pencil in the workspace Library
row, or the particle's read form), which the editor view cannot open.

- **Record**: `format` gains the value `custom`, and the record gains
  optional `custom_width` and `custom_height` (integers, 16 to 8192),
  shown in the create and update forms as "Custom width (px)" and
  "Custom height (px)". Both apply only while the format is `custom`;
  presets keep their fixed sizes. Existing records stay valid.
- **Studio**: `projectFrame()` in `ui/src/app/config.ts` resolves a
  project's frame from a preset or from the custom fields (odd values
  round down to even pixels, which H.264 needs); the timeline settings,
  the toolbar readout, the Monitor and the Render sheet follow it, and
  the Render sheet offers "Project frame (W x H)" first. A custom format
  without a size shows as "Custom (size not set)" and keeps the current
  settings.
- **Project card**: parses the custom fields and draws the custom frame
  or says the size is not set.
- **Editor view**: a **Project settings** group in the inspector (format
  with a "Custom size" choice, width and height for a custom frame,
  frame rate) when the project is selected in the Library. The draft
  applies to the cut at once (`host.project` hands the App the record
  with the draft written in), counts as an unsaved change, is reset by
  every completed read like the cut, and is saved in the same complete
  document through the host's review. A custom format without a valid
  size blocks the save and says what to set.
- **Workspace view**: an **Edit project** button under the project's
  facts opens the host form (`StudioHost.inspectorPanel`, a slot the
  App creates once so typing in it never re-renders the panel).

## Verified

- `ui/tests/timeline.test.ts` "split at the playhead" (selected clip
  only; all unlocked tracks; a locked track skipped; one undo entry;
  the report when nothing is there) and
  `ui/tests/timelinePanel.test.tsx` "split control" (button follows
  `canSplit`, calls `onSplit`).
- `scripts/verify.py` exit 0 on 2026-10-25 for 0.5.1 (25 Python tests)
  and again for 0.5.2 (26 Python tests, including the project schema
  test; the browser suite gains the card's custom format, the editor's
  Project settings flow and the draft rules), build check over eight
  artifacts, Ruff.
- Core's kernel validator accepts a project document with
  `format: "custom"` and a 1440 x 1080 frame and refuses a width below
  16.
- Core CLI (read-only checkout): 0.5.2 activates in a fresh disposable
  home (manifest `sha256:056e72e6…`, runtime artifacts
  `sha256:bb64a068…`). Upgrading a home that had activated 0.5.1 is
  refused with `activation_declaration_identity_drift` ("A versioned
  plugin declaration identity changed or became ambiguous"), because
  `cutroom.project.v1` keeps its identity while its schema changed; the
  0.5.0 to 0.5.1 upgrade, which changed no schema, had been accepted.
  The owner's newer Core expresses the same guard as "Native record
  schema preparation is required before activation" and offers a
  preparation step under maintenance
  (`app/services/extensions/management/lifecycle/record_preparation.py`),
  which the owner already ran once for 0.5.0's `timeline` field; 0.5.2
  needs it again.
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

- Harness (`contextual.html?view=editor&frame=plain`, desktop pane):
  with the project selected in the Library, Project settings showed
  "720p (1280 x 720)" and "30 fps"; choosing "Custom size" revealed the
  width and height fields and the footer asked for a size; entering
  1441 and 1080 gave a 1440 x 1080 frame (odd width rounded down) in
  the toolbar readout, the Monitor and the inspector, with "Unsaved
  changes" in the footer.

## Not verified

- The Split button, the Project settings group and the Edit project
  button in the real Shell (the owner's environment); the harness was
  used. Saving a custom frame through a real host review was not run.
