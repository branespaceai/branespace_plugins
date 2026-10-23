# Cutroom Studio: real-browser verification of the Studio

Date: 2026-10-17. Mode: R&D. Status: verified in Chrome; one defect fixed
and covered by a test; not committed. The tree already carries the
pending 0.2.0 bump from the contextual mini-apps work, so no further
version bump was made for this change.

## Setup

- Claude in Chrome (the owner's Chrome on macOS, viewport 1728 x 937),
  `rd/harness/studio.html?frame=url`: the exact ADR-153 frame
  (`sandbox="allow-scripts"`, the unpatched bootstrap copy with its CSP),
  served with `python3 -I -m http.server 5199` from this folder.
- Bundle under test: the working tree's `web/cutroom.js`
  (sha256 `be678e62…`, the in-flight 0.2.0 tree whose Studio sources
  equal 0.1.0 apart from two added constants in `app/config.ts`). After
  the fix below: sha256 `8df6e98a…`.
- Test media generated locally, nothing private: `bars_mp4.mp4` and
  `bars_mov.mov` (AVFoundation, H.264 High + AAC, 640 x 360, 30 fps, 6 s,
  colour bars with a frame counter and a pulsing 440/660 Hz tone) and
  `tone_m4a.m4a` (afconvert, AAC, 8 s).
- Numbers came from a scratch, same-origin copy of the harness (identical
  bootstrap and CSP, `sandbox="allow-scripts allow-same-origin"`) whose
  parent page taps the frame's audio graph with an `AnalyserNode` on every
  node that connects to a destination, and counts `VideoDecoder`,
  `AudioDecoder`, gain and buffer-source constructions. Every behaviour
  was also exercised in the exact frame; the copy only measured.

## Verified in the exact frame

- Frame protocol: challenge, ready, install, app ready, appearance
  subscribe and both record queries, as in the desktop pane.
- Sample clip renders in the tab (6.08 s, 1280 x 720, avc1.64001f +
  mp4a.40.2, 4.3 MB) with a poster thumbnail, facts and fingerprint; the
  bin's add action places it on V1 with a filmstrip; dragging the bin row
  onto V2 adds a second clip at the drop time.
- Kobalte select (Transition type) and the Add effect dropdown both open
  on the first click and apply their choice (Dip to black with its
  Duration field and hatched region; Invert from the menu).
- Real HTML5 drags from the Effects tab onto the clip: Sepia (fx chip,
  Effects count 1) and Cross dissolve (region label and select follow).
- Source playback of the sample clip runs in real time (frame 91 at
  3.0 s) with the Source monitor drawing frames.
- Render of a 14.85 s two-clip cut to 1080p at 8 Mbit/s: 446 frames,
  14.3 MB, avc1.640028 + mp4a.40.2, 1.8 s; "Play result" puts the file in
  the bin with its facts and the Source monitor plays it in real time.
- Program playback in real time after the fix: frame 61 at 2 s, frame
  127 at 4 s, "Ended" at 00:00:06:02.

## Verified in the same-origin copy

- "Open files" calls the hidden input's `click()` exactly once; the input
  accepts `video/*,audio/*,image/*,.mp4,.m4v,.mov,.m4a,.mkv,.webm` and is
  multiple. Real `File` objects pushed through the input's change event
  produce bin rows with facts: MP4 and MOV as 00:06:00, 640 x 360,
  30 fps; the M4A as 00:08:01; the input value resets.
- The Browser's drop handler, given a `drop` with a real file in
  `dataTransfer.files`, adds the file the same way.
- Audible output: during program playback the destination carries signal
  (rms 0.014, peak 0.022 from the sample clip's quiet tone), the mute
  control drives it to 0 and shows "Unmute", and Source playback of the
  same file carries signal on its own context (rms 0.014).

## Defect found and fixed

Program playback crawled at about a tenth of real time in Chrome (frame
12 after 4 s) while the audio context's clock ran normally. In three
seconds of playback the copy counted 34 video decoders, 34 audio
decoders, 34 gain nodes and 3,264 buffer-source starts: the streams were
restarting about eleven times a second. Cause: the players reported the
clock as fractional microseconds; the timeline state stores the playhead
rounded; the Monitor compares the stored value with the last reported
one and treats any difference as a user seek, which stops and restarts
the streams on every tick. The desktop pane masked this because its
throttled animation frames made the restarts rare.

Fix: `media/timelinePlayer.ts` and `media/player.ts` round the clock to
integer microseconds before storing and reporting it, matching the
integer contract the timeline uses everywhere. `tests/programPlayer.test.ts`
drives the program clock with fractional `performance.now()` values and
asserts every reported time is a safe integer. After the fix the copy
counted 2 audio decoders and 2 gain nodes in three seconds, with the
remaining video decoders accounted for by filmstrip poster frames and
scrub reads.

## Not covered, with the reason

- The native file dialog cannot be driven (no Accessibility trust for the
  automation process); its wiring to the input and the input's change
  path are covered above.
- An operating-system file drop into the Media bin was not performed.
  Chrome's automation drags carry only `text/plain` and an internal drag
  id into another document, not `File` items, so a cross-document drag
  from the harness page reached the frame without `Files` and the bin
  correctly ignored it. In-frame drags are real and work.
- Hearing the output: the agent cannot listen. The analyser evidence above
  is the substitute; a human listen remains owed.
- Shell: Core (8774) and the Shell (5173) were running on the dev home
  `~/.branespace-dev`, but the "+ View" menu offers only Conversation and
  Scheduled and "Cutroom" appears nowhere in the Shell, so the plugin is
  not installed there. Installing into the owner's home is the owner's
  call; the Shell check was not run.
- The static server sends no `Cache-Control`, so Chrome's heuristic cache
  served a stale bundle on one reload. The harness now fetches its assets
  and bootstrap with `cache: "no-store"`.
