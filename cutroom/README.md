# Cutroom Studio

`ai.branespace.cutroom` is a basic video and effects editor that runs
entirely inside the Branespace Web Shell's plugin-view sandbox.
Version 0.3.0 adds workspace layouts: splitters between the browser,
viewer, inspector and timeline frames (drag, or focus a splitter and use
the arrow keys), panels that fold into rails, one maximised frame
(the ` key, as in Premiere, or the frame's own button) and four named
workspaces in the toolbar (Edit, Effects, Assembly, Review) with reset
and "show all panels". The layout lives as long as the tab, like the
cut, because the sandbox offers no storage. Version 0.2.0 added two
contextual mini-apps that open from a record's particle beside a
conversation: a read-only **project card** and a
**media player** that re-opens the asset's file from your disk, verifies
it by fingerprint, plays it, and saves in/out marks and the file's facts
through Branespace's reviewed `propose_update` path. Version 0.1.0 was
the first complete R&D build: the workspace view opens
from "+ View" with a professional editing layout (browser, viewer,
inspector, timeline), lists projects and media assets, hands create,
edit and remove to the host-owned forms, reads a project's settings,
opens files from the user's disk for this session, previews MP4, MOV
and M4A files in the Source monitor, and edits a timeline: clips on
four tracks (two video, two audio) with filmstrips and waveforms, move
with snapping across tracks, trim handles, split at the playhead,
delete, undo and redo, zoom, track hide, mute and lock, program
playback of the cut through gaps and clip offsets, and a WebGL2
compositor with per-clip position, scale, rotation and opacity, nine
effects (colour correction, black and white, sepia, invert, Gaussian
blur, sharpen, vignette, pixelate, chroma key), six incoming
transitions (cross dissolve, dip to black, wipes, slides), fades and
titles. Render encodes the cut in the tab with WebCodecs into an H.264
plus AAC MP4 that stays in memory and plays back in the Source
monitor. mp4box indexes files lazily, WebCodecs decodes video and
audio, Web Audio mixes and is the clock. A "Sample clip" action renders
a short test video in the tab so the editor can be tried without any
file. The design notes in `docs/design/` record each slice.

Keyboard: Space play/pause, L play, K pause, J pause and jump back one
second, S split, Delete remove, [ and ] trim the selected clip to the
playhead, Home/End, arrows step one frame (Shift: one second),
Cmd/Ctrl+Z undo, Shift+Cmd/Ctrl+Z redo, ` maximise or restore the
frame under the last click. Splitters take focus and move with the
arrow keys (Shift for larger steps), Home and End, Enter to fold or
unfold, double-click to reset. Effects and transitions drag from the
Effects tab onto clips.

## What is durable, what is not

- `cutroom.project.v1` and `cutroom.media.v1` are Branespace records
  with host-rendered forms. Projects hold format, frame rate, status,
  tags and notes; media assets describe a file (name, kind, container,
  codecs, duration, dimensions, size, fingerprint, marks) but never its
  bytes.
- The cut itself is session state inside the open tab. Closing the tab
  discards it. A later contextual editor may save timelines through the
  reviewed `propose_update` path; marks on media assets already take
  that path today.
- Media bytes stay in the user's files. The views read them with the
  File API in their own frame only; nothing is uploaded, stored or sent.
- The media player writes computed facts (container, codecs, duration,
  dimensions, size, fingerprint) and marks into the media record only
  through the host's review dialog, which shows the whole before and
  after document. A conflict keeps the draft; an unknown outcome blocks
  further saves in that frame instead of retrying.
- Relevance text (`yield_text`) is curated from the asset name, tags,
  mark labels and notes. It never carries a fingerprint or a path. Like
  the names, notes and descriptions, it follows the user's embedding
  configuration.

## Contextual mini-apps

- **Cutroom project card** (`cutroom.project_card.contextual.v1`):
  bound to `cutroom.project.v1`, read-only. Shows format, frame rate,
  status, tags, description and notes.
- **Cutroom media player** (`cutroom.media_player.contextual.v1`):
  bound to `cutroom.media.v1` with `read` and `propose_update`. Starts
  offline; "Open file…" or a drop relinks the file. A recorded
  fingerprint must match, otherwise the file is refused. A record without
  a fingerprint binds to the chosen file with a visible warning, and the
  first save records the fingerprint. Transport, I/O keys, marks with
  "Go to", "Play" and "Remove", then "Review & save".

Both record types keep their host read forms, so a particle opens the
form and offers the mini-app as a separate action. Dropping a read form
to make the mini-app open directly is an owner decision recorded in
`docs/design/2026-10-17-phase6-contextual-views.md`.
- Rendered output cannot leave the sandbox as a file today; the design
  notes record that as an owner decision.

## Build and verify

The UI is a Vite project with SolidJS, Kobalte and a digest-pinned
snapshot of the Web Shell UIKit. Node 24 and Python 3.14 are used.

```sh
cd ui && npm ci && npm run build        # writes web/cutroom, project_card and media_player .js/.css
cd ui && npm run build:check && npm test
python3.14 -I -B scripts/verify.py      # manifest, tests, ruff
```

Every change to the compiled assets needs a new plugin `version`
(`scripts/build_manifest.py` owns it; `plugin.json` is generated).

## Run it without Core

`rd/harness/studio.html` replays the Shell's exact frame protocol with
an in-memory fake record host, so the Studio can be developed while
Core is unavailable:

```sh
python3 -I -m http.server 5199 --bind 127.0.0.1   # from this folder
```

Open `http://127.0.0.1:5199/rd/harness/studio.html` (add `?frame=url`
in Chrome for the exact sandboxed frame). `rd/harness/contextual.html`
replays the v3 contextual protocol for the mini-apps (`?view=card` or
`?view=player`; `&frame=plain` runs the bundle in the page so a sample
clip can be dropped into the player). The harness grants nothing and is
not Core.

## Install into Core (R&D)

```sh
branespace plugins install ai.branespace.cutroom --home "$HOME_DEV" --plugin-source-root /path/to/branespace_plugins
branespace plugins enable ai.branespace.cutroom --home "$HOME_DEV"
branespace plugins activate ai.branespace.cutroom --home "$HOME_DEV" --plugin-source-root /path/to/branespace_plugins
```

Then start Core and the Shell as in Core's plugin workspace guide and
open "+ View" > Installed modules > Cutroom Studio. The mini-apps are
offered from a project's or media asset's particle in a conversation.

## Licensing

Original code in this folder is licensed under the GNU Affero General
Public License, version 3 only (`AGPL-3.0-only`); see `LICENSE` and
`LICENSES/AGPL-3.0-only.txt`. Copyright 2026 Ivan Sivak.

Third-party code bundled into the compiled assets under `web/` keeps its
own permissive licence; the project rule is that every third-party
runtime dependency must be permissive, ideally MIT:

- `solid-js`, `@kobalte/core` and their runtime dependencies: MIT
  (two helpers are Apache-2.0, one is 0BSD);
- `mp4box`: BSD-3-Clause;
- `mp4-muxer`, `webm-muxer`: MIT.

`ui/metadata/licenses/` carries the exact texts, `NOTICE` the summary,
and `ui/licenses.mjs` refuses anything else. The vendored `brane_uikit`
snapshot is Branespace first-party code under AGPL-3.0-only. Weak
copyleft or copyleft libraries (for example MPL-2.0) are not accepted
into the shipped bundle.
