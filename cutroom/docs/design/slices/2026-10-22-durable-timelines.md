# Cutroom Studio: durable timelines (the project editor)

Date: 2026-10-22 (started 2026-10-17). Mode: R&D. Status: built and
verified as recorded below; not committed. Plugin version 0.5.0, shared
with two sibling slices built in the same checkout (see "Shared
checkout"). Companion to `../phases/2026-10-17-phase6-contextual-views.md` and
section 3 of `../phases/2026-10-16-semantic-yield.md`.

## Why

Until now the cut was session state: closing the tab discarded it. The
workspace view (bridge v1) cannot write records, and host forms accept
only typed values, so the only path that can store what the Studio
computes is a contextual view's reviewed `propose_update`. This slice
gives the project record a place for the cut and binds the whole Studio
to a project through that path.

## What was built

- **Record**: `cutroom.project.v1` gains an optional closed `timeline`
  field (`timeline_schema()` in `scripts/build_manifest.py`). It is the
  `cutroom.project.timeline.v1` document of `ui/src/timeline/model.ts`
  in a stored form: integers only, every object closed, enums for the
  schema id, media kinds (`file`, `title`, `image`, `audio`), track
  kinds, effect and transition types, title alignment and weight, and
  keyframe easing; every null of the editing model (`width`, `height`,
  `transition_in`, a title's `background`) is an absent key, because
  Core's record schemas have no unions. Limits: 64 media entries, 8
  tracks, 256 clips, 16 effects per clip, 32 keyframes per property,
  times up to one day in microseconds, names up to 255 characters,
  fingerprints up to 80. The keyframe ranges of
  `ui/src/timeline/keyframes.ts` bound both keyframes and the static
  transform and level fields. The host read, create and update forms do
  not list the field; the Shell's form submission starts from the
  existing document (`domainRecordFields.ts: documentFromForm`), so a
  form edit keeps a saved cut.
- **Stored form codec** `ui/src/timeline/storage.ts`: `toStored` copies
  only declared fields (nothing outside the schema can leak in),
  `fromStored` reads strictly (unknown keys, wrong types, out-of-range
  values and every `validateTimeline` invariant throw with the reason),
  `storedProblem` names what the record cannot hold, `sameCut` compares
  two cuts in their stored form.
- **Host seam** (`ui/src/app/host.ts`): `StudioApp` now takes a
  `StudioHost` instead of a bridge. The host says who it is (`workspace`
  or `editor`), exposes connection, status, request count and the
  project the cut follows, may hand over a loaded cut, and renders the
  Library tab, extra toolbar actions and the footer note; it receives a
  `StudioHandle` (timeline state, selection, session bin, `addFiles`,
  `report`). `ui/src/app/workspaceHost.tsx` is the v1 host (record
  lists, host forms; its footer says it cannot save a cut and names the
  editor), `ui/src/panels/Library.tsx` holds the record lists that used
  to live in the Browser, and `index.tsx` mounts `StudioWorkspace`.
  Nothing of the Studio was copied: the editor composes the same App.
- **Editor view** `cutroom.editor.contextual.v1` (bridge v3, bound to
  `cutroom.project.v1`, `read` + `propose_update`, `web/editor.js` and
  `.css`): `ui/src/contextual/Editor.tsx` builds the editor host over
  the existing subject store. Every completed read hands the Studio the
  saved cut (or an empty one); `timelineState.load` replaces the cut and
  resets undo unless the same cut comes back, so a completed save keeps
  the editing history and a conflict reload restores the record. The
  project's format and frame rate win over the stored settings. The
  Library tab shows the bound project (selectable for the inspector);
  the toolbar gets **Reload** and **Save to Branespace** (Render becomes
  secondary); the footer shows "No cut saved yet", "Cut saved at
  revision N" or "Unsaved changes" with the record size against the
  budget, or the reason a save is blocked.
- **Proposal** (`ui/src/contextual/editorModel.ts`): the complete record
  document with `timeline` in its stored form and fresh `yield_text`
  from the project's tags, its title texts and its media file names
  (name, description and notes are embedded on their own, so repeating
  them would only spend the budget they share; never a fingerprint or a
  path). The text is NFC and printable (control characters and
  separators collapse to a space) and fits Core's shared 2 KiB
  relevance budget after name, description and notes; it is omitted when
  nothing fits. A save is refused view-side when `storedProblem` reports
  one, when name, description and notes alone exceed the 2 KiB budget,
  or when the canonical document exceeds 64 KiB minus a 128-byte margin
  for Core's envelope and its wider counting of control characters.
  Outcomes follow the subject store: `conflict` keeps the draft and
  blocks saving until an explicit reload, `outcome_unknown` or a missing
  reply locks saving for the mount, `cancelled` keeps the draft.
- **Relinking** reuses the sibling slice's `relinkVerdict`
  (`mediaModel.matchFile`: a recorded fingerprint is authoritative, the
  kind must match). An explicit **Relink** (bin row or offline clip)
  opens a chooser; the chosen file takes the media's id on success, so
  every clip using it comes online, and is dropped with the reason on
  refusal. A file opened any other way whose fingerprint matches an
  offline media entry is adopted the same way, with "Relinked … verified
  by fingerprint" in the status line. The Monitor re-installs the
  document when media comes online or goes offline.
- **Manifest and build**: a fourth view declaration from the
  `CONTEXTUAL_VIEWS` table, eight runtime artifacts, `ui/build.mjs`
  builds the editor bundle, version 0.5.0 in the manifest,
  `pyproject.toml` and the README, `catalog.json` updated.
- **Harness**: `rd/harness/contextual.html?view=editor` (srcdoc, url or
  plain) seeds a project with a saved cut (one title); in plain mode the
  sample clip drops into the editor's bin.
- **Tests**: `ui/tests/editor/storage.test.ts` (round trip of a cut with
  effects, transition, fades, keyframes, a title and track flags; nulls
  restored; refusals with reasons; record counts and lengths) and
  `ui/tests/editor/editor.test.tsx` (fresh mount of a saved cut with
  the file offline; relink by fingerprint through a real synthetic MP4
  and the complete proposal with its relevance text; completed save
  re-read with history kept; conflict kept until reload; uncertain
  outcome lock; a corrupt saved cut refused; relevance text rules).
  `tests/test_contextual.py` gains two tests that cross-check the
  manifest's timeline schema against `model.ts`, `effects.ts`,
  `keyframes.ts` and `storage.ts` (enums, parameter ranges, keyframe
  ranges, counts and lengths); `scripts/verify.py` expects 25.

## Verified

- `PYTHONDONTWRITEBYTECODE=1 python3.14 -I -B scripts/verify.py --ruff
  /Users/ivansivak/dev/projects/branespace/.venv/bin/ruff`: exit 0 on
  2026-10-22 with the whole checkout (25 Python tests, the build check,
  the browser suite including the sibling slices' tests, Ruff check and
  format).
- Core's kernel validators, called directly from a scratch script
  against `plugin.json` (`parse_domain_record_type_declarations`,
  `validate_domain_record_document`, `project_domain_record_text`):
  a project with a cut (file and title media, effects, a transition,
  fades, keyframes, an image entry, a muted track) is accepted; an
  unknown clip key and a null width are refused.
- Core CLI (`.venv/bin/python -I -B -m branespace`, read-only checkout)
  in a disposable home under the session scratchpad: `init`, `plugins
  install`, `plugins enable` and `plugins activate ai.branespace.cutroom`
  succeeded on 0.5.0 (manifest `sha256:d313d878…`, runtime artifact
  revision `sha256:4da5d14c…` for the final bundles). Re-activating the
  first home after a rebuild under the same version was refused with
  `activation_runtime_artifact_drift` ("runtime artifact identity
  changed without a new plugin release identity"), so the final proof
  ran in a second fresh home; a real release needs a new version for
  every bundle change.
- Harness in the desktop pane, plain mode: the seeded cut loaded ("Cut
  saved at revision 1", the title clip on V1, 1,280 × 720 at 30 fps from
  the project); the sample clip (6 s, 4.5 MB, WebCodecs in the page)
  dropped into the bin, inspected and placed on the timeline ("Unsaved
  changes · 1.6 KiB of 63.9 KiB"); **Save to Branespace** with a forced
  `completed` outcome sent the complete document (the harness log shows
  the stored timeline and `yield_text: "marketing · q4 · Hello from the
  record · cutroom-sample-720p.mp4"`), the record moved to revision 2
  and the re-read showed "Cut saved at revision 2" with undo still
  available; a new title made the cut "Unsaved changes" and **Reload**
  restored the saved two clips ("Reloaded the latest revision."); closing
  the sample file marked its clip offline with Relink offered in the bin
  and on the clip. The regenerated sample had a different fingerprint,
  so it stayed a plain session file; the verified relink ran in the
  tests with identical bytes, and the refusal of a wrong file through
  the chooser is covered by the sibling slice's test.
- Harness in the srcdoc sandbox frame: handshake, appearance,
  `context.read` and the loaded cut, no console errors.

## Decisions taken

- One host seam rather than a second App: the workspace and the editor
  render the same panels, keyboard layer, render sheet and layout; only
  the record host differs.
- The stored form drops nulls instead of widening the schema: Core's
  schema vocabulary has no `anyOf`, and absent keys read back as null.
- The project record's format and frame rate stay authoritative over a
  saved cut's settings; a mismatch shows as "Unsaved changes" and the
  next save reconciles it.
- Relevance text for a project is tags, title texts and file names,
  joined with " · " and kept printable; Core's write path refuses a
  newline in any semantic field and caps all semantic fields together at
  2 KiB, both verified with the kernel validator.
- A reload that brings back the same cut keeps the editing history;
  anything else replaces the cut, which is what a conflict reload must
  do.
- Version 0.5.0 is shared with the sibling slices; the owner may
  renumber at commit time.

## Findings for the owner (not changed here)

- The media player's `buildYieldText` joins its parts with newlines; Core
  refuses that at write time ("semantic text must contain only printable
  text."), so any player save with two or more parts would come back
  `unavailable` from the host review. Verified with the kernel validator
  on 2026-10-22. The fix is a space join in `mediaModel.ts` and its test
  expectation; left to the owner because that slice's test asserts the
  newline join.
- Core caps name + description + notes + yield_text at 2 KiB of UTF-8
  together, while the project schema allows 4 KiB of notes; a long
  notes field makes every write of that record fail, from the host form
  as well. The editor reports it instead of proposing.
- When two contextual views bind one record type (the card and the
  editor), the Shell lists both under "Choose an interface" when the
  particle's interactive action is used (`ContextualPluginViewHost.ts`);
  read, not run.

## Not done or not verified

- Not opened in the real Shell beside a conversation; the chooser inside
  the sandbox was not driven by hand; the exact URL frame was not used
  (the pane cannot load it). A fresh mount against a record that already
  holds a cut was verified in the tests, not in the harness, whose
  record lives in the page.
- Sound was not heard in the pane.
- The editor's Library tab shows only the project; layouts are still
  session-only.
- Nothing is committed.

## Shared checkout

Built alongside the keyframe slice (`2026-10-22-keyframe-animation.md`)
and the stills, audio and relink slice, all uncommitted in the same
folder. This slice finished the App-side wiring those slices expected
(`SessionMedia.source`, the Browser's offline group and `onRelink`, the
Monitor's media source, `generateArtwork` over sources) while moving the
App to the host seam, and carries their `animation` field and media
kinds in the stored form and the schema. The siblings were told which
files this slice owns; they adapted their new relink test to
`StudioWorkspace`. Whoever finishes last rebuilds `web/` and regenerates
`plugin.json`; at the time of writing the checked-in bundles match the
sources.
