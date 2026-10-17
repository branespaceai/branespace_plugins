# Cutroom Studio: Phases 4 and 5, and the editing-suite polish

Date: 2026-10-17. Mode: R&D. Status: built and verified in the harness;
not committed. Plugin version 0.1.0.

## Phase 4: compositor, effects, transitions, titles

- `ui/src/render/compositor.ts` and `shaders.ts`: a WebGL2 compositor
  draws every visible video track bottom to top on one canvas. Each
  layer carries a transform (position in thousandths of the frame,
  scale, rotation), opacity, an effect list and an optional wipe or
  slide progress. One fragment shader applies colour correction (YIQ
  hue rotation), black and white, sepia, invert, sharpen, vignette,
  pixelate and chroma key; Gaussian blur runs as a separable pass over
  ping-pong targets. Titles are rasterised with the 2D canvas
  (`titles.ts`, a small LRU cache) and uploaded like frames.
- `ui/src/render/layers.ts`: the pure layer builder shared by playback
  and rendering: fades, clip opacity, incoming cross dissolve and dip to
  black, the outgoing clip during a transition, wipe and slide
  progress, hidden tracks skipped.
- `ui/src/timeline/effects.ts` and the model: the effect catalogue with
  integer parameters and clamping, six transition types, the title
  specification, clip transform and effect validation (at most 16
  effects, fades within the clip, a transition no longer than the clip).
- `ui/src/media/timelinePlayer.ts`: one video lane per visible clip and
  one audio lane per audible clip; a clip keeps streaming through the
  following clip's transition; gain automation for fades; scrubbing
  decodes every needed clip through cached readers and composites.
- `ui/src/panels/ClipInspector.tsx`: property groups for transform,
  timing (fades, gain), the incoming transition, effects and titles,
  with transient edits while a slider moves and one history entry on
  release.

## Phase 5: render in memory

- `ui/src/export/renderer.ts`: frame loop over the project frame grid,
  each frame composited off screen and encoded with `VideoEncoder`
  (H.264 High, level by frame size) into `mp4-muxer`; audio mixed with
  an `OfflineAudioContext` (`export/audio.ts`) and encoded as AAC.
  Cancel through an `AbortSignal`; at most twenty minutes of output.
- `ui/src/panels/RenderPanel.tsx`: the render sheet with frame and
  bitrate choices, progress, the result facts (file, size, frame,
  length, codecs, bitrate), "Play result" (the file joins the bin and
  opens in the Source monitor) and "Copy project JSON".
- The sandbox cannot save the file to disk; that remains an owner
  decision recorded in the analysis.

## The editing-suite polish

- Workspace: toolbar (brand, project readout, undo/redo, Title, New
  project, Render, refresh), browser, viewer, inspector, timeline and a
  status bar fill the viewport; panels scroll inside; the palette
  derives from the UIKit tokens so the host's skin steers the chrome,
  while the viewer and the timeline lanes stay dark in every skin.
- Browser tabs: Media (the session bin with poster-frame thumbnails and
  monospace facts), Library (projects and media-asset records with the
  host forms) and Effects (the catalogue and the transitions, applied
  with a button or dragged onto a clip).
- Viewer: Source and Program tabs, letterboxed stage that keeps the
  aspect ratio, scrub bar, timecode, transport (start, step back,
  play/pause, step forward, end), mute. J/K/L and arrow stepping work
  in both modes.
- Timeline: sticky track headers with hide (video), mute and lock
  toggles; locked tracks refuse every edit; hidden tracks leave the
  composite and muted tracks leave the mix and the render. Snapping
  toggle, zoom, fit, playhead timecode, minor and major ruler ticks,
  clips coloured by kind (video, audio, title) with a name bar, an fx
  chip, a hatched transition region with its label, fade ramps, a
  filmstrip and a waveform strip.
- Artwork (`ui/src/media/artwork.ts`): filmstrips decode two-second
  poster frames (8 to 48) and waveforms fold the first ten minutes of
  audio into 1,024 peaks through the shared streaming audio decoder.
  Pictures live only in the tab, never in a document.
- The native `<select>` controls became the UIKit (Kobalte) select and
  dropdown menu, which render in the document, with opaque popups over
  the picture.
- Studio icons for transport, track state and clip kinds complement the
  UIKit catalogue (`ui/src/panels/icons.tsx`).

## Verified in the harness (desktop pane, Chromium, 1024 x 1240)

Sample clip with filmstrip and waveform in the bin and on V1; Sepia
from the Effects tab tints the program frame and marks the clip; a
title on V2 composites over the video; Dip to black from the Effects
tab shows its hatched region and renders black at mid-transition;
hiding V1 blanks the program and the eye turns amber; locking A1 shows
the hatched lane; program playback with timecode, moving playhead and
the title over sepia video; Source monitor shows the raw file after a
program pause (no stale composite); render of the 6 s cut to 1080p
(183 frames, 5.4 MB, avc1.640028 + mp4a.40.2) and playback of the
result in the Source monitor at the dip-to-black point; the pearl skin
keeps dark pictures with light chrome.

## Defects found and fixed on the way

- Ruler seeks cleared the clip selection; now only a press on an empty
  lane does.
- The inspector kept a clip title with no clip; it now falls back to
  "Nothing selected".
- Switching Source and Program could draw a stale frame from the other
  player after the switch; both players now discard in-flight frames on
  a mode change.
- The browser header overflowed at 300 px and hid the sample-clip
  action; the tabs are tighter and the static Effects count is gone.

## Limits

- The desktop pane slows CSS animations, so popups there take a moment
  to appear; a real browser shows them at once.
- Reverse playback does not exist; J pauses and jumps back a second.
- Rendered files cannot leave the sandbox. Drag and drop from the
  Effects tab was verified by unit tests only (the pane cannot
  synthesise HTML5 drags).
- Nothing is committed.
