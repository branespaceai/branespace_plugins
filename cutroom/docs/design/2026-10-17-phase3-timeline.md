# Cutroom Studio: Phase 3 timeline model and editing

Date: 2026-10-17. Mode: R&D. Status: built and verified in the harness;
not committed. Plugin version 0.0.4.

## What was built

- `ui/src/timeline/model.ts`: the `cutroom.project.timeline.v1`
  document: settings (width, height, fps as a rational, sample rate),
  media references (name, size, fingerprint, duration, dimensions,
  has video/audio), four default tracks (V2, V1, A1, A2) and clips
  (media id, track, start, in, out, gain, opacity). Integers only:
  microseconds and thousandths. `validateTimeline` checks ids, ranges,
  media bounds, per-track overlaps and the 64 KiB record budget.
- `ui/src/timeline/operations.ts`: pure operations returning new
  documents: add (whole media at the nearest free spot on the frame
  grid), move (same-kind tracks, nearest free spot or refusal), trim
  head and tail (bounded by the media and the neighbours), split at
  the playhead, remove, set levels.
- `ui/src/timeline/snapping.ts` and `history.ts`: snapping to zero,
  the playhead and every other clip edge within a pixel threshold;
  undo/redo over immutable snapshots with transient replacement during
  drags (one history entry per completed drag).
- `ui/src/media/timelinePlayer.ts`: the program player. The topmost
  video clip at the clock is shown; every audible clip is mixed through
  Web Audio with its own gain node; readers are started half a second
  before a clip begins and dropped when it ends; gaps are black and
  silent; scrubbing while paused uses one cached reader per media.
  The readers gained an end limit and the audio reader a schedule
  origin, so clip in/out points cut exactly.
- `ui/src/panels/Timeline.tsx`: ruler with zoom-aware ticks, lanes,
  clip blocks with trim handles, pointer dragging with snapping and
  cross-track moves, draggable playhead, zoom in/out/fit, drop targets
  for session files, offline marking for media that is no longer open.
- `ui/src/app/timelineState.ts`: the editing state hook (history,
  playhead, selection, operations, project-settings sync, nudging).
- `ui/src/panels/Monitor.tsx`: Program and Source modes on one canvas;
  the program player drives the app playhead and follows it back.
- Keyboard shortcuts in the app: Space, S, Delete, [ ], Home, End,
  arrows, Cmd/Ctrl+Z and Shift+Cmd/Ctrl+Z.
- Tests: 28 vitest tests (timeline model and operations, snapping,
  history, panel rendering, pointer seek and drag, drop, trim with a
  signed delta) and the 19-test Python gate; both green. Bundle 311 KB.

## Verified in the harness (desktop pane, Chromium 152, 1024 x 1240)

Sample clip rendered and added to V1; program playback with the frame
counter in step with the timecode; pause; ruler seek; split into two
clips; drag the second clip right (overlap refused, moved to the free
spot) and back with undo; redo of an undone add; select and delete;
trim with the right handle; move right then left; move from V1 to V2
at a later time and play through the gap into the clip; zoom in twice
and seek inside a clip that starts at 6.5 s (frame offset correct).

## Defects found and fixed on the way

- Leftward drags did nothing: the pixel-to-time helper clamped at zero
  before the sign was applied. Replaced with a signed delta and a test.
- The scrollable timeline widened the page grid, pushing the inspector
  off screen; the centre column also grew to the canvas's intrinsic
  size. Fixed with `minmax(0, 1fr)` tracks, `min-width: 0` on grid
  items and a CSS-sized canvas.
- Keyboard shortcuts were ignored while a transport button had focus.
- The program duration shown in the monitor was not reactive.
- The program player did not report a clamped playhead after a
  document change (for example undoing the last clip).

## Limits

- One video clip is visible at a time (topmost); opacity and
  transforms arrive with the compositor in Phase 4.
- Audio clips on A1/A2 play, but there is no waveform drawing yet.
- The desktop pane throttles animation frames, so drawing lags the
  clock there; consumption and audio scheduling run on a timer.
- Nothing is committed. Real files from disk and sound output still
  need the owner's Chrome.

## Next

Phase 4: the WebGL2 compositor with per-clip transforms, opacity,
effects, transitions and titles, drawing the program frame from all
visible video tracks.
