# Cutroom Studio: stills, plain audio files and relinking offline media

Date: 2026-10-22 (started 2026-10-17). Mode: R&D. Status: built, tested
and verified in the harness; not committed. Ships in plugin version
0.5.0 together with two parallel slices (keyframes; the contextual
editor), which share the bundle and the version.

## Why

Until now only ISO files (MP4, MOV, M4A) could be placed on the
timeline: images and plain audio files were inspected and then refused
by `addSource`. Media whose file was closed showed as offline with no
way back. This slice adds the two missing kinds behind one source
abstraction and a relink action that reuses the contextual player's
fingerprint rule.

## What was built

- `ui/src/media/source.ts`: `MediaSource`, the one thing the players,
  the artwork and the renderer consume. Three kinds: `iso` (the
  demuxed file, samples streamed on demand as before), `image` (one
  `ImageBitmap`, the file's own `width` and `height` kept beside it)
  and `audio` (an `AudioBuffer` decoded whole at 48 kHz). Helpers give
  a source's duration (zero for a still, which therefore takes the
  default five-second clip length like a title), its video and audio
  flags and its size, and `describeSource` turns it into the timeline's
  `TimelineMedia` (kind, dimensions or duration, fingerprint, name and
  size as before). Session memory only; documents never hold a source.
- Ceilings, all documented in the module: stills are decoded once at
  their own size and kept at most 4096 px on a side (64 MiB RGBA; the
  facts keep the file's size). Plain audio is refused above 128 MiB of
  file, above ten minutes of sound, or with more than two channels;
  the decoded buffer is bounded by 230 MB (stereo float, ten minutes).
- `ui/src/media/audioProbe.ts`: cheap header probes for WAV, FLAC, MP3
  (frame header, Xing or VBRI frame counts, constant-bitrate estimate,
  ID3v2 skipped) and Ogg (Vorbis, Opus and FLAC identification headers,
  last-page granule). They let the length and channel ceilings refuse a
  file before `decodeAudioData` allocates it; an unknown container falls
  back to the size ceiling plus the post-decode check.
- `ui/src/media/inspect.ts`: an inspection now carries `source`. The
  old audio warning ("arrives with the audio timeline") is gone.
- Playback: `timelinePlayer.ts` composites a still's bitmap straight
  from the source and plays a decoded file through one
  `AudioBufferSourceNode` started at the clip's context time with the
  clip's in point as offset (`audioReader.startBuffer`); ISO lanes are
  unchanged. `player.ts` (the Source monitor) shows a still, plays a
  decoded buffer on the context clock, and streams ISO files as before.
  `render/layers.ts` takes `VideoFrame | ImageBitmap` from the frame
  lookup. `export/audio.ts` mixes a decoded file by playing its range
  from the buffer; `export/renderer.ts` feeds stills to the compositor
  without a lane. `artwork.ts` makes a one-frame strip for a still and
  the waveform from the decoded buffer.
- Still orientation: WebGL ignores `UNPACK_FLIP_Y_WEBGL` for
  `ImageBitmap` uploads (checked in the pane: a bitmap of a red-over-blue
  canvas stays blue-on-top with the flag on, the canvas itself flips), so
  stills are created with `imageOrientation: "flipY"` and the only 2D
  consumer, the thumbnail, flips them back. Found in the harness, where
  the first build showed the still upside down.
- Timeline: `MediaKind` gains `image` and `audio` (`validateTimeline`
  rejects unknown kinds); a still extends freely like a title; the
  existing track rules refuse a still on an audio track and a decoded
  file on a video track. The timeline panel draws image clips in their
  own colour with the image glyph and a repeated thumbnail.
- Relink: `app/relink.ts` lists offline media (never titles) and
  decides a relink with the contextual `matchFile` rule (the recorded
  fingerprint is authoritative; without one the name and size warnings
  apply), then also requires the file to be playable and of the same
  kind as the media. The bin shows an **Offline** section with a
  Relink button per media; an offline clip shows a Relink chip; both
  open one hidden file input. The accepted file joins the session under
  the media's id, so every clip using it comes back. `mediaModel.ts`
  only gained the `LinkSubject` type for `matchFile`.
- `rd/harness/studio.html?files=1`: a same-origin test frame with
  buttons that generate a PNG and a WAV in the page, or forward chosen
  files, and drop them onto the bin. A test aid, not the Shell's frame.

## Verified

- vitest: 100 tests green (17 files; new: `tests/media/sources.test.ts`
  with 14 tests over the source helpers, the four probes with
  synthesised headers, the still and audio timeline rules, the still
  layer path and the relink decisions, and `tests/media/relink.test.tsx`,
  which drives the Studio through a real synthetic MP4: close the file,
  see the clip and the Offline row, refuse a different file, accept the
  same bytes under another name). `artwork.test.ts` and `iso.test.ts`
  moved into `ui/tests/media/` to stay under fifteen entries.
- Harness in the desktop pane (`?files=1`, Chromium): a generated
  1600 x 900 PNG, a 4 s WAV tone, an in-page MPEG-1 Layer III file of
  silence (`afconvert` cannot encode MP3 on this Mac, so a valid silent
  stream stands in; its decode, placement, mix and relink paths are the
  same) and the sample clip. Bin facts: `1600×900 · 1.4 MB`,
  `00:04:00 · 750 KB`, `00:04:00 · 63 KB`, waveform and still
  thumbnails. Placed with the add action: still on V1 (5 s), WAV and
  MP3 on A1 (0–4 s, 4–8.008 s); the still dragged to V2 at 0 and scaled
  to 50 % composites over the sample video (frame 42 at 1.40 s, frame
  148 at 4.93 s). Audio taps on the program master during playback:
  RMS 0.22 at 0.6 s (WAV tone plus the sample's tone), 0.085 at 2.6 s,
  0.036 at 5.7 s (sample only, MP3 silent), 0 at 6.7 s and 7.7 s; the
  buffer starts logged at context time 43.989 (WAV, offset 0, 4 s) and
  47.989 (MP3, offset 0, 4.008 s). Render: `cutroom-render-1080p.mp4`,
  8.01 s, 241 frames, avc1.640028 + mp4a.40.2, 5.9 MB, in 1.0 s; "Play
  result" opens it in the Source monitor where the still appears over the
  video (frame 41 at 1.37 s) and the audio carries signal (RMS 0.14 at
  1.5 s, 0.074 at 3 s, 0 at 7.5 s). Relink: closing silence.mp3 hatches
  its clip with a Relink chip and lists it under Offline; a WAV is
  refused ("its fingerprint differs from the recorded one") and dropped;
  the identical bytes as `silence-copy.mp3` relink it ("verified by
  fingerprint"), the chip and the section disappear; a regenerated PNG
  relinks the still the same way.
- Claude in Chrome, `?files=1`: real files from disk (a 1280 x 720 PNG
  written by Python, a 4 s 16-bit stereo WAV, the silent MP3) chosen on
  the harness page and forwarded into the frame: bin facts
  `1280×720 · 124 KB`, `00:04:00 · 750 KB`, `00:04:00 · 63 KB`; the add
  action places them on V1 and A1 and the program plays the still
  upright (dark top-left, bright bottom-right as drawn). The exact
  `?frame=url` sandbox could not take files: the extension's file upload
  cannot see the input inside the opaque frame and lands on the page's
  own input, the same limit the earlier verification note recorded, so
  the native dialog in the real frame remains a human step.
- Python gate at 16:08: 25 tests OK, bundles verified against a fresh
  build (eight artifacts including the editor's), Ruff clean.

## Decisions and limits

- Decoding whole is the only way `decodeAudioData` works; the probe
  makes the ceilings bite before allocation for the four containers.
  A pathological file with a wrong header can still allocate up to the
  post-decode check; the size ceiling bounds that.
- The pre-decode probe is advisory about codecs: `decodeAudioData`
  decides what plays. Multichannel files are refused rather than
  downmixed.
- A still has no length of its own, so `duration_us` is 0 and
  `trimClipEnd` lets it grow; the record schema already allows that
  (titles use the same convention).
- Without a recorded fingerprint the contextual rule binds with
  warnings; timeline media opened in the Studio always has one, so in
  practice only a fingerprint match relinks.
- A relinked file replaces the session entry under the media's id; its
  previous bitmap is released. Closing a file releases its bitmap.
- Hearing the output still needs a human: the analyser readings are the
  substitute. No real OGG or FLAC file was opened (no encoder here, and
  the owner's media is not test material); those probes are covered by
  synthesised headers, and the decode path by the WAV and the silent
  MP3 from disk.

## Overlap with the parallel slices

The keyframes slice (gain and opacity envelopes) and the contextual
editor slice were edited in the same folder at the same time. This
slice builds on their `keyframes.ts` and keeps their merged `addFiles`
(which also relinks automatically when an opened file's fingerprint
matches offline media) and the `StudioWorkspace` mount. Their stored
timeline (`storage.ts`) and its record schema were widened to the new
media kinds. Their editor view landed while this note was being written
(its bundle, manifest entry and tests), after which the whole gate
passed; the editor reuses this slice's Offline section and Relink action
for the saved cut's media.
