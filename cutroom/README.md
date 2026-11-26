# Cutroom Studio

`ai.branespace.cutroom` is a basic video and effects editor that runs
entirely inside the Branespace Web Shell's plugin-view sandbox.

Version 0.8.0 lets the Agent edit the cut, not only add a title. Ask in
the Studio's conversation (**AI > Open Conversation**) for what you
want: "split the first video track every two seconds", "cut 4 s to 6 s
out of V1 and close the gap", "fade the last clip out over a second",
"make the second clip black and white", "add a yellow title at the
bottom for three seconds". The Agent stages every edit of a request as
one preview: the timeline shows the cut as it would become, with new and
changed clips dashed, the Program monitor plays it, and the bar at the
top of the viewer lists each edit with **Apply** and **Discard** (the AI
menu has both too). Apply records all of them as one undo step; Discard
leaves the cut as it was. While a preview waits the cut is held: your
own edits are refused with a note until you decide, so a stray key
cannot lose what the Agent staged; playing, scrubbing and zooming stay
free. The Agent can split, trim, move and remove clips, cut a time range
out of a track, add and restyle titles and shapes, set a clip's volume,
opacity, fades, transition, position, scale and rotation, add, change
and remove the nine effects, and hide, mute or lock tracks. It cannot
see or hear your media, add files, change keyframes, masks or mattes,
save or render, and it says so when asked. It counts tracks as editors
do: V1 is the first video track. A title, a shape or a still can now
also be lengthened to the left by dragging its head. The release names
the second Agent contracts, so the view is now `cutroom.studio.view.v5`:
after upgrading, add "Cutroom Studio" again from "+ View" and authorize
it.

Version 0.7.3 shortens the text that "+ View" shows under Cutroom Studio
to one sentence, in line with the other apps there. Branespace treats
that text as part of the view's identity, so the view is now
`cutroom.studio.view.v4`: after upgrading, add "Cutroom Studio" again
from "+ View" and authorize it. The Studio itself is unchanged.

Version 0.7.2 brings the Branespace Agent into the Studio, on the
Shell's v6 application profile. Choose **AI > Open Conversation** in the
toolbar, pick an Agent profile with tool support and ask for a title.
Branespace opens a conversation that belongs to this Studio window, in
a window of its own that you can move and resize. (A Branespace build
without that call shows an "Open conversation" button above the Studio
instead and leaves the menu item disabled.) The
Agent reads the open cut, saved or not, and stages one title as a
preview: it plays in the Program monitor, shows as a dashed clip on the
timeline and is named in a bar at the top of the viewer with **Apply**
and **Discard**. Apply adds the title as one undoable edit. Discard, or any
edit of your own, leaves the cut as it was, and asking again replaces
the preview. Save stays a separate File action. That release renamed
the view to `cutroom.studio.view.v3`. Version 0.7.1 was a development
build of this feature that was never published; a home that activated
it upgrades the same way.

Version 0.7.0 moves the workspace view to the Shell's v5 application
profile: a **File** menu opens and saves Cutroom project files on your
computer, the Render sheet exports the finished MP4, and rendering runs
in a worker so the Studio stays responsive. Branespace confirms every
file action. That release renamed the view to `cutroom.studio.view.v2`.

Version 0.6.1 lets the Studio fill the installed view frame edge to
edge: it clears the host document's default body margin, which had
left an 8 px gap around the app and pushed the Studio's last 8 px below
the frame.

Version 0.6.0 adds shapes, masks and track mattes. **Shape** in the
toolbar places a rectangle, ellipse, polygon or star on the first video
track as generated media, like a title: fill and stroke colours, stroke
width, corner radius, point count and star depth, width and height as
a share of the frame, then the usual position, scale, rotation, opacity,
effects and keyframes. Every clip on a video track can carry a **mask**,
a rectangle or ellipse in the clip's own frame with offset, size,
feather, rotation and invert, and the offset, size and feather are
keyframable, so wipes, irises and reveals come from a few keyframes. A
clip can also take the clip directly above it as a **track matte** (alpha
or luma, plain or inverted); the matte clip is drawn only into the
matte, which is how a title or shape cuts a window into footage, or
footage fills a title. All of it is stored in the cut and rendered the
same way in the Program monitor and the MP4.
Version 0.5.2 adds a custom format: a project's Format may be `custom`
with a width and height of its own (even numbers, 16 to 8192 pixels) in
the host form; the Studio, the project card and the Render sheet follow
it, and the Render sheet offers the project's frame first. The editor
view edits the format, custom size and frame rate under **Project
settings** in the inspector and saves them with the cut through the
same review; the workspace inspector gains an **Edit project** button
that opens the host form.
Version 0.5.1 adds a **Split** control to the timeline header (the S
key does the same): it cuts the selected clip at the playhead or, with
nothing selected, every clip under the playhead on the unlocked tracks,
as Premiere's Add Edit does.
Version 0.5.0 adds keyframe animation in the After Effects manner: the
stopwatch beside Position X and Y, Scale, Rotation, Opacity and Audio
gain in the inspector turns the value into keyframes at the playhead;
while it is on, every edit sets the keyframe under the playhead, the
navigator under the slider steps to the previous or next keyframe, adds
or removes one at the playhead and switches it between linear and
ease-in-out, and the selected clip shows one property's keyframes as
diamonds on the timeline that drag in time with snapping (click one to
go there, click the label to show the next animated property).
Keyframes are integers in the clip's own units, stay glued to the
clip's content through trims and splits, play the same way in the
Program monitor and in the rendered MP4, and undo and redo with the rest
of the cut. Version 0.5.0 also places still images (PNG, JPEG, WebP,
GIF, AVIF) and plain audio files (MP3, WAV, OGG, FLAC) on the timeline:
a still is shown for its clip's length (five seconds by default, like a
title) with the usual transform and effects, kept at most 4096 pixels on
a side for playback; a plain audio file is decoded whole with
`decodeAudioData` into memory, so it is accepted up to 128 MiB and ten
minutes with at most two channels, and gets a waveform from the decoded
buffer. Media whose file is no longer open is marked offline in the bin
and on its clips; **Relink** opens a file chooser and accepts only a file
whose fingerprint matches the one recorded when the media was opened.
Version 0.5.0 also keeps a cut beyond the tab: a project record gains a
closed `timeline` field, and the **Cutroom editor** mini-app opens the
Studio on a project from its particle, loads the saved cut with its
clips, effects, transitions, titles and keyframes, relinks media files by
fingerprint, and saves the cut as a complete document through
Branespace's reviewed `propose_update` path. The workspace view opened
from "+ View" still cannot write a cut and says so in its status bar.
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
second, S split at the playhead (the selected clip, or every clip under
the playhead on unlocked tracks; the timeline header has the same
button), Delete remove, [ and ] trim the selected clip to the
playhead, Home/End, arrows step one frame (Shift: one second),
Cmd/Ctrl+Z undo, Shift+Cmd/Ctrl+Z redo, ` maximise or restore the
frame under the last click. Splitters take focus and move with the
arrow keys (Shift for larger steps), Home and End, Enter to fold or
unfold, double-click to reset. Effects and transitions drag from the
Effects tab onto clips.

## What is durable, what is not

- `cutroom.project.v1` and `cutroom.media.v1` are Branespace records
  with host-rendered forms. Projects hold a format (a preset, or a
  custom frame with its own width and height), frame rate, status,
  tags and notes; media assets describe a file (name, kind, container,
  codecs, duration, dimensions, size, fingerprint, marks) but never its
  bytes.
- A cut lives in the open tab until it is saved. The workspace view
  cannot write records; **File > Save** keeps its cut as a project file
  on your computer (the same JSON a project record holds in its
  `timeline` field), and **File > Open** loads one back with its media
  offline until relinked. Only a confirmed native write counts as
  saved; a browser that can only download reports a download. The
  Cutroom editor, opened from a project's particle, saves the cut into
  the project's `timeline` field through the reviewed `propose_update`
  path, as marks on media assets already do; the host read and update
  forms never show that field, and a form edit keeps it. The stored cut
  holds integers only: settings, the media list (name, size, fingerprint,
  length, dimensions, titles, shapes), tracks and clips with their
  effects, transitions, fades, keyframes, masks and mattes. It never
  holds media bytes or paths.
- Media bytes stay in the user's files. The views read them with the
  File API in their own frame only; nothing is uploaded, stored or sent.
- The Agent sees a description of the open cut, and only after you
  confirm the document and its recipients in the Shell: the frame size
  and rate, the tracks with their state, the selection, the playhead, a
  pending preview, and for each clip its id, track, times, kind and name
  (a file's name; a title's text and look) with what was changed on it
  (levels, fades, transition, transform, effects), twelve clips to a
  page with times in whole milliseconds. The first page also carries the
  guide to the edits it may ask for. It never gets media bytes, paths,
  sizes or fingerprints. The document is named after the open cut (its
  project file, or "Untitled cut"), never after a Library selection.
- What the Agent proposes is a preview, not an edit. One list of edits
  is staged at a time; the Studio runs each with the timeline's own
  operations on a copy and either honours it as asked, to the frame, or
  answers with a correction (the reason and, for a busy spot, the
  nearest free start). A time that names a clip's edge as the
  description shows it means that edge exactly, so clips meet without a
  gap. Only **Apply** changes the cut, as one undo step, and only on the
  cut the preview was staged on. Nothing is saved until you save.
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

- **Cutroom editor** (`cutroom.editor.contextual.v1`): bound to
  `cutroom.project.v1` with `read` and `propose_update`. The whole
  Studio beside the conversation: the saved cut loads on open, its media
  files are listed as offline until you open or relink them (a file is
  accepted when its fingerprint matches), and **Save to Branespace**
  proposes the complete project document with the cut and fresh
  relevance text (tags, title texts and file names). A conflict keeps
  the cut in the editor until you reload; an unknown outcome blocks
  further saves in that frame.

Both record types keep their host read forms, so a particle opens the
form and offers the mini-app as a separate action; a project's particle
offers the card and the editor. Dropping a read form
to make the mini-app open directly is an owner decision recorded in
`docs/design/phases/2026-10-17-phase6-contextual-views.md`.
- Rendered output leaves the sandbox only through the Render sheet's
  **Export file**, which the Shell confirms; the Studio never writes a
  file on its own, and rendering runs in a worker the Shell verifies.

## Build and verify

The UI is a Vite project with SolidJS, Kobalte and a digest-pinned
snapshot of the Web Shell UIKit. Node 24 and Python 3.14 are used.

```sh
cd ui && npm ci && npm run build        # writes web/*.js and *.css, including render_worker.js
cd ui && npm run build:check && npm test
python3.14 -I -B scripts/verify.py      # manifest, tests, ruff
```

Every change to the compiled assets needs a new plugin `version`
(`scripts/build_manifest.py` owns it; `plugin.json` is generated).

## Run it without Core

`rd/harness/studio.html` replays the Shell's v6 application-host
protocol (a patched copy of the fixed host, see `rd/harness/README.md`)
with an in-memory fake record host, a simulated file dialog and a
simulated Agent bar (describe, propose, detach), so the Studio can be
developed while Core is unavailable:

```sh
python3 -I -m http.server 5199 --bind 127.0.0.1   # from this folder
```

Open `http://127.0.0.1:5199/rd/harness/studio.html` (add `?frame=url`
in Chrome for a URL-sourced sandboxed frame). `rd/harness/contextual.html`
replays the v3 contextual protocol for the mini-apps (`?view=card`,
`?view=player` or `?view=editor`; `&frame=plain` runs the bundle in the
page so a sample clip can be dropped into the player or the editor). The harness grants nothing and is
not Core.

## Install into Core (R&D)

```sh
branespace plugins install ai.branespace.cutroom --home "$HOME_DEV" --plugin-source-root /path/to/branespace_plugins
branespace plugins enable ai.branespace.cutroom --home "$HOME_DEV"
branespace plugins activate ai.branespace.cutroom --home "$HOME_DEV" --plugin-source-root /path/to/branespace_plugins
```

Versions from 0.7.2 on need a Branespace Shell that admits file actions
for a bridge 6 view and offers the conversation call. An older Shell
refuses File > Open, Save and Export for it and has no AI entry in the
Studio.

Then start Core and the Shell as in Core's plugin workspace guide and
open "+ View" > Installed modules > Cutroom Studio. A pane that still
holds an earlier Studio view (`cutroom.studio.view.v4` or older) shows
it as no longer current; remove it and add the new one. To update an
installed release, put the new source in place and run the same three
commands again: install replaces the release. Branespace binds its
grants to the exact release, so after an update it asks again: you
authorize the Studio when you open it, and a conversation that says it
could not confirm permission to search Cutroom Studio needs Cutroom
allowed again under Settings > Permissions (conversation relevance and
semantic indexing). The mini-apps are offered from a project's or media
asset's particle in a conversation.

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
