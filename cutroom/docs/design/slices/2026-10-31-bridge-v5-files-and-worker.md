# Cutroom Studio 0.7.0: bridge v5, physical files and a render worker

Date: 2026-10-31. Mode: R&D. Implementation evidence for one slice; not
architecture authority.

## 1. Why

Since the first analysis the Studio has rendered its MP4 in memory and
could not put it anywhere: the sandbox forbids downloads and the v1
bridge carries no bytes. The owner asked for a real File menu, native
files and exports with no artificial caps (2026-10-25). Core answered on
2026-10-30 with the ADR-153 v5 workspace profile (commit a7f9e3c59,
"Add physical files and workers for installed workspace apps"): an
opt-in view declaration gets human-directed Open, Save, Save As and
Export against the person's own filesystem, verified worker and data
resources, and a host-supplied `window.braneView` API. Shumbark already
runs on it. This slice moves the Studio workspace view onto that
profile.

## 2. What changed

### Identity and manifest

- The workspace view is `cutroom.studio.view.v2` with `bridge_version`
  5, `placement: workspace`, `file_access: [export, open, save]`,
  `worker_access: true` and one resource, `render.worker` at
  `web/render_worker.js`. Core requires workspace placement for v5 and
  worker access for worker resources; every resource path also appears
  in `runtime_artifacts`.
- `cutroom.studio.view.v1` is gone: one Studio, not two. A home that had
  the old view in a pane shows it as no longer current after the
  upgrade; add "Cutroom Studio" again from "+ View". The three
  contextual mini-apps stay on v3 and are untouched.
- The development guide says to declare a new view identity for v5, so
  the id changed rather than the bridge version under the old id.

### Bridge

- The v5 fixed host evaluates the bundle after it has installed
  `window.braneView`; the bundle must not run a v1 handshake listener.
  `ui/src/bridge/appView.ts` implements the Studio's `StudioBridge`
  interface over `braneView.request` with the same record validators as
  before (`domain_records.query`, `read` and the three `present_*`
  methods are v5 methods too). Appearance comes from
  `subscribeAppearance`. The v1 handshake client was deleted.
- Two host quirks the adapter absorbs: a completed presentation resolves
  to `undefined` (the host sends no `result` for presentations, and the
  bootstrap returns `result` for `completed`), so the adapter maps it to
  `{ outcome: "completed" }`; and a closed view surfaces as rejected
  requests with code `view_closed`, which the adapter turns into the
  `onClosed` notification the Studio already handles.
- v5 has no 1,024-request lifetime budget, so the footer shows the count
  alone for this host. The v3 editor keeps its budget.

### File menu

- A Cutroom project file is the stored timeline, the same JSON the
  project record keeps in its `timeline` field (`toStored`), named
  `<project>.cutroom.json` with media type `application/json`. A file
  and a record field are interchangeable: Open reads a file with the
  strict `fromStored` reader after a 1 MiB size bound, and refuses
  anything outside the schema with the reason.
- Save writes to the retained target when there is one and otherwise
  behaves as Save As; Save As always asks for a destination; Open takes
  the opened file's target after releasing the previous one; New cut
  releases the target. Only `saved` retains a target. `download_started`
  is the browser fallback and is reported as a download, never as a
  save. `cancelled`, `refused` and `outcome_unknown` keep the cut and
  are reported in the status line; nothing is retried.
- Open replaces the cut as an undoable step, not a history reset, so a
  wrong Open is one Undo away. The sandbox has no confirm dialogs.
- Media files of an opened cut are offline until relinked, exactly as a
  saved record's cut behaves in the editor.
- Export lives in the Render sheet: after a render, "Export file…"
  hands the MP4 to `files.export`; the outcome is shown in the sheet.
  Export never touches the project file's target.

### Render worker

- `web/render_worker.js` is a second classic bundle built from
  `ui/src/export/workerEntry.ts`: it receives the timeline document,
  the ISO sources (their `File` and parsed sample tables, without the
  mp4box movie object nobody reads), still bitmaps and the mixed audio
  planes, and runs the decode, compose, encode and mux loop on an
  `OffscreenCanvas`. It posts progress, then the finished buffer.
- Audio mixing stays on the main thread: `OfflineAudioContext` does not
  exist in workers and decoded plain audio lives in `AudioBuffer`s. The
  mix is the cheap part; the frame loop was what froze the UI.
- `renderTimeline` keeps its signature for the v3 editor and the tests:
  it is now the mix plus the shared `encodeTimeline` core. Shapes and
  titles rasterise onto an `OffscreenCanvas` when there is no document.
- Cancel terminates the worker. A terminated worker cannot leave a
  half-written file: the result only becomes a file after `done`.

### Harness

- `rd/harness/app-host.html` is a copy of Core's
  `shell/web/public/plugin-worker-app-host.html` with the bootstrap
  inlined and three patches, listed in `rd/harness/README.md`: the two
  pathname checks become constants and the CSP admits the inline
  script. `studio.html` now speaks v5: numeric request ids, the install
  message with `application_protocol`, `file_access` and
  `worker_access`, `assets.read` served from `web/render_worker.js`,
  and a simulated file host (a file input for Open, a download link for
  Save and Export reporting `download_started`).

## 3. Decisions recorded for the owner

- The worker bundle and the Studio bundle both stay under the old 4 MiB
  guard in `build.mjs` although v5 allows 16 MiB per runtime file; the
  guard is a budget, not a limit, and is raised when needed.
- No main-thread fallback when `createWorker` fails: the host declared
  worker access, so a failure is reported, not hidden.

## 4. Verified

- `python3.14 -I -B scripts/verify.py --ruff <core>/.venv/bin/ruff` exited
  0: manifest current, 26 Python tests, Ruff check and format clean, the
  checked-in bundles equal to a fresh build, and the vitest suite (21
  files, 134 tests). New tests: the v5 bridge adapter over a fake
  `braneView` (ready, appearance, query, read, presentations with and
  without a result, invalid data, a closed host, another view's bundle,
  the pending bound), the file actions over a fake file API (naming,
  Save and Save As with destination retention and release, download,
  refused and unknown outcomes without retry, Open as an undoable step,
  foreign and oversized files, New cut) and the worker client
  (serialisation, progress, done, failure, cancellation, one transfer
  per audio buffer).
- Fresh disposable homes: install, enable and activate 0.7.0 against
  Core at HEAD a7f9e3c59 (archived into the scratchpad) and against the
  owner's working tree, both with manifest digest `sha256:d9657a9e…` and
  runtime artifact revision `sha256:33a9a7ad…`. Core accepted bridge 5
  with file access, worker access and the worker resource, and the
  worker bundle passed its classic-script check. Gotcha: `init` must
  create the home directory itself; a pre-created directory fails the
  custody gate with "Core runtime custody is unavailable".
- Harness in the desktop browser pane (`studio.html?files=1`, srcdoc
  frame): `window.braneView` present with open, save and export and
  worker access; the File menu; appearance and both record queries;
  body margin 0. A dropped 1600 x 900 PNG on V1, rendered at 1080p30
  for 5.00 s: the host served `assets.read render.worker` and the worker
  encoded 151 frames in 0.5 s into a 3.1 MB MP4 while the page stayed
  live. "Export file…" raised the simulated dialog ("Export
  cutroom-render-1080p.mp4 (3205695 bytes)") and the Studio reported the
  `download_started` outcome as a download, not a save. File > Save
  raised "Save Untitled cut.cutroom.json (843 bytes)", reported the
  download and kept the cut marked unsaved; File > Open then Cancel
  reported "Cancelled.".
- Gotcha: the browser served a cached `studio.html` that still replayed
  v1, so the new bundle never answered; a changed query string fixed it.

## 5. Not verified

- The real Shell: Core could not be served from the working tree during
  this slice, and the desktop pane cannot run a URL-sourced sandboxed
  frame. The native pickers (`showOpenFilePicker`, `showSaveFilePicker`),
  a `saved` outcome with a retained destination and `files.release`
  against the real host ran only against the fake view in the tests and
  the harness's download fallback.
- A worker render with decoded video (ISO sources through WebCodecs in
  the worker) and with mixed audio: the harness render used a still with
  no audio. The transfer of audio planes is unit-tested only.
- Safari and Firefox.
