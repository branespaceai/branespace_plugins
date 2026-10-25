# Cutroom Studio: keyframe animation

Date: 2026-10-22 (started 2026-10-17). Mode: R&D. Status: built and
verified in the harness; not committed. Plugin version 0.5.0 (see
"Shared checkout" below for why not 0.4.0).

## Why

Every clip property was static. The owner wants the editor to feel
like Premiere and Final Cut with a touch of After Effects; keyframes on
position, scale, rotation, opacity and audio gain are the smallest
slice that delivers motion, dissolves and ducking with After Effects
style controls (stopwatch, navigator, easing, diamonds on the clip).

## What was built

- `ui/src/timeline/keyframes.ts`: the vocabulary and the maths. Six
  animatable properties (`x_milli`, `y_milli`, `scale_milli`,
  `rotation_millideg`, `opacity_milli`, `gain_milli`). A keyframe is
  `{ t_us, value, ease }`: an integer clip-relative time in
  microseconds, an integer value in the property's own unit, and the
  easing of the segment that leaves it (`linear` or `ease_in_out`, a
  smoothstep). Lists are sorted, unique, non-empty, inside the clip and
  at most 32 per property (six properties at the limit stay near
  9 KiB; the 64 KiB document check remains the last guard); values are
  bounded per property, rotation may spin ten turns either way.
  `interpolate` holds outside the first and last keyframe and rounds to
  an integer. `clipValueAt`, `clipTransformAt` (hands back the static
  transform object when nothing is animated), `clipHasGain`,
  `fadeFactor`, `gainAt` and `gainEnvelope` (every breakpoint plus
  25 ms samples only where the curve bends: eased segments, or a fade
  over a changing gain). `fitKeyframes` keeps keyframes glued to the
  clip's content through trims and splits: times shift with the cut,
  keyframes that fall outside fold into a boundary keyframe holding the
  curve's value there, so what remains plays unchanged.
- `ui/src/timeline/model.ts`: an optional `animation` map on a clip,
  validated per clip with specific messages; absent means static, so
  older documents stay valid.
- `ui/src/timeline/operations.ts`: `setAnimated` (stopwatch on: one
  keyframe at the playhead holding the static value; off: the value at
  the playhead becomes the static value and the keyframes go),
  `toggleKeyframe` (removing the last keyframe ends the animation and
  keeps its value), `moveKeyframe` (refuses a time another keyframe
  holds), `setKeyframeEase`, and `applyClipEdit`, which routes an
  inspector edit: animated properties receive the value as a keyframe
  at the given time, the rest change statically through `updateClip`.
  Trims and splits fit the animation.
- Evaluation in one place: `render/layers.ts` builds every layer's
  transform and opacity from the helper, and both the program player
  and the renderer call `buildLayers`. The program player's
  `scheduleGain` and the offline mix schedule the same `gainEnvelope`
  polyline with linear ramps, so what plays while editing is what the
  MP4 carries. The monitor and both audio paths use `clipHasGain`, so a
  clip whose static gain is zero but animates up still sounds.
- Inspector: `panels/KeyframeField.tsx` wraps the slider field with a
  stopwatch leading the label and, while animated, a navigator under
  the slider (previous, add or remove at the playhead, next), an "ease"
  toggle for the keyframe under the playhead and the keyframe count.
  The shown value is the property's value at the playhead; edits go
  through the state to the keyframe at the playhead (clamped into the
  clip when the playhead is outside it). The `Field` root is a `div`
  with labelled inputs now, since a `label` must not contain a button.
- Timeline: the selected clip shows one property's keyframes as
  diamonds on a dashed line under the name bar, rendered beside the
  clip so its clipping box does not cut the edge diamonds in half. The
  label names the property and cycles to the next animated one; a
  circle marks an eased keyframe and white marks the one under the
  playhead. Diamonds drag in time with snapping to zero, the playhead,
  clip edges and the property's other keyframes, through the same
  transient preview and commit flow as clip moves; a plain click seeks
  to the keyframe; locked tracks refuse drags.
- State (`app/timelineState.ts`): `animateProperty`, `keyframeAction`,
  `easeKeyframe` and `shownProperty`; `editClip` goes through
  `applyClipEdit` at the playhead; slider streams stay one history
  entry; undo and redo cover everything because keyframes live in the
  document.
- Styles for the stopwatch, navigator and diamonds, and two studio
  icons (stopwatch, keyframe).

## Verified

- Vitest: 99 tests green at the time of writing, tsc clean. Added:
  interpolation and neighbour lookup; every validation message; the
  stopwatch on and off, keyframe writes under the playhead, toggling,
  easing, moving with collisions, clamping outside the clip, locked
  tracks; gluing through head trim, tail trim, split and a head trim
  that grows the clip; the keyframe count bound and the document
  budget; the editing state with transient previews, undo and redo;
  the layer builder with keyframed position and opacity, fades and a
  dip to black; the gain envelope with fades, keyframes and an eased
  segment; the inspector controls; the timeline diamonds with
  snapping, clamping, property cycling and a locked track.
- Harness (desktop pane, srcdoc frame, 1280 x 1100): sample clip on
  V1; stopwatch on for Position X and Opacity at 0; End; X 1000 and
  Opacity 0 typed at the clip end. At 3.03 s the program shows the
  frame shifted half a frame to the right (X 504, 50%) at 50% opacity
  (496), the inspector reads two keyframes for both, and the diamonds
  sit at 0 and at the end. Playback animates (0.60 s: X 101, opacity
  899; 2.63 s: X 434, opacity 566). Render to 1080p (183 frames,
  6.08 s, 4.1 MB, avc1.640028 + mp4a.40.2, 0.8 s) and the result in the
  Source monitor at 2.97 s shows the same shifted, dimmed frame.
  Dragging the end diamond earlier moved the keyframe, Cmd+Z put it
  back and Shift+Cmd+Z moved it again (undo and redo through the
  existing history).

## Decisions

- Clip-relative times, glued to the content: trimming the head keeps
  the motion where it was on the picture, as Premiere does, so a
  boundary keyframe holds the evaluated value; a shortened tail folds
  its outside keyframes the same way. Moving a clip changes nothing.
- The static value stays in the document while a property is animated
  and returns when the stopwatch goes off (the value at the playhead).
- Ease is a smoothstep, zero velocity at both ends: the closest
  integer-safe stand-in for After Effects' Easy Ease. No bezier
  handles and no hold interpolation yet.
- One property at a time on the timeline, as Premiere's clip
  keyframes; the inspector shows every property's state.
- An edit with the playhead outside the clip clamps to the nearest
  clip edge instead of refusing, as After Effects never refuses.

## Not done and limits

- No vertical (value) dragging on the timeline, no keyframe
  multi-select, copy or paste, no velocity graph; effect parameters and
  titles stay static.
- Turning the stopwatch off deletes the keyframes without a prompt;
  undo restores them.
- Verified in the desktop pane only; not in real Chrome and not inside
  the Shell.

## Shared checkout

Built alongside two other sessions working in this folder at the same
time (stills, audio files and relink; saving the cut through an editor
view). VERSION 0.4.0 was already taken by a sibling when this slice
reached the bump, so it took 0.5.0 in `scripts/build_manifest.py`,
`pyproject.toml` and the README sentence; the owner may renumber at
commit time; in the end all three slices share 0.5.0. A gate run at
15:43 failed only on sibling-owned items (the editor view before its
bundle existed, a bundle gone stale under live edits); once the siblings
finished, the gate passed on the whole checkout at 16:05 (25 Python
tests, build check, full browser suite, Ruff), rerun by this session.
