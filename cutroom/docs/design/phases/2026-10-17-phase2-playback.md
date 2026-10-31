# Cutroom Studio: Phase 2 media intake and preview playback

Date: 2026-10-17. Mode: R&D. Status: built and verified in the harness;
not committed. Plugin version 0.0.3.

## What was built

- `ui/src/media/iso.ts`: lazy ISO demuxer on mp4box 2.x. It follows
  mp4box's next-position hints, so a file with its `moov` at the end
  is indexed without reading the `mdat`; fragmented files are scanned
  once. It keeps only a sample index (offset, size, cts, dts, duration,
  sync) per track plus the codec configuration (`avcC`/`hvcC` payload,
  AAC AudioSpecificConfig from `esds`). Sample bytes stay in the file.
- `ui/src/media/bytes.ts`: grouped slice reads for contiguous samples.
- `ui/src/media/videoReader.ts`: WebCodecs `VideoDecoder` wrapper with
  two modes: `frameAt` (decode from the previous sync sample for
  scrubbing, with a 4 s timeout that surfaces decoder stalls) and a
  streaming mode with a decode-ahead queue and consumer backpressure.
- `ui/src/media/audioReader.ts`: WebCodecs `AudioDecoder` wrapper that
  schedules decoded buffers into a Web Audio graph about 1.5 s ahead
  of the context clock.
- `ui/src/media/player.ts`: one player per file: load (support checks
  per track), play, pause, seek, mute, ended. The Web Audio context is
  the clock when the file has audio, `performance.now` otherwise. Clock
  advance, frame dropping and reader feeding run on a 40 ms timer; the
  animation frame only draws, so throttled frames cannot starve the
  decoders (found in the desktop pane, which runs rAF at 2 per second).
- `ui/src/media/sample.ts`: "Sample clip" renders a 6 s 720p test
  video with a tone inside the sandbox (VideoEncoder + AudioEncoder +
  mp4-muxer) and adds it as a session file, so the player can be tried
  without any media on disk. This also proves mp4-muxer passes Core's
  bundle text rules.
- `ui/src/panels/Monitor.tsx`: program monitor with play/pause, a
  scrub bar, timecode at the clip's frame rate, mute and a status
  line; the project-format placeholder remains when nothing is loaded.
- `ui/src/media/inspect.ts` now derives media facts from the demuxer.
- Tests: 18 vitest tests (demuxer on a synthetic MP4 muxed with
  mp4-muxer in both `moov` placements, byte reads verified against the
  muxed bytes, sample lookup, timecode, bridge, validation, app) and
  the 19-test Python gate; both green. Bundle 288 KB.

## Verified in the harness (desktop pane, Chromium 152)

Sample clip rendered (1280 x 720, avc1.64001f + AAC, 3.9 MB, 6.08 s),
loaded, played to the end with the timecode and the burnt-in frame
counter in step, paused and resumed, scrubbed while paused (frame
updates), scrubbed while playing (resumes in sync), muted. Audio could
not be heard through the pane; the schedule was verified by code and
by the audio-driven clock advancing.

## Decisions and limits

- Permissive stack only: mp4box (BSD-3-Clause), mp4-muxer and
  webm-muxer (MIT); Mediabunny is absent from the product bundle.
- MP4, MOV and M4A play. WebM and MKV are inspected as unsupported for
  now; plain MP3 and WAV are decoded only for duration.
- VP9 and AV1 tracks get no codec description (Chromium decodes them
  without one); Opus in MP4 is passed without a description too.
- Every seek creates a fresh decoder; the first frame after a seek can
  lag by a few hundred milliseconds on hardware decoders.
- Core activation is pinned to the bundle bytes, so each shipped change
  bumps the version (0.0.1 skeleton, 0.0.2 and 0.0.3 this phase).

## Not done or not verified

- Real camera files from disk were not opened in the pane (no file
  dialog automation); the synthetic clip and the synthetic test files
  exercised the same demuxer and decoders. The owner's Chrome run with a
  real MP4 and a MOV is still the missing confirmation.
- No timeline model yet: the monitor plays one session file at a time.
- Nothing is committed.

## Next

Phase 3: the timeline model and editing (clips on tracks, trim, split,
move, snap, undo), with the player reading from the timeline instead of
a single file.
