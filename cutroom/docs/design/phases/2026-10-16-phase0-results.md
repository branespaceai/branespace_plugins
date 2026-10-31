# Cutroom Studio: Phase 0 sandbox probe results

Date: 2026-10-16. Mode: R&D. Status: evidence, not qualification.

## 1. What was done

- Built a disposable probe plugin (`rd/probe`, id
  `ai.branespace.cutroom.probe`, one workspace view, `entrypoints: {}`,
  `record_access: []`) whose 535 KB bundle includes Mediabunny.
- Installed, enabled and activated it in a disposable Core home from the
  source root `cutroom/rd`; Core's activation text and size checks passed.
- Ran a second Core (8794) and Shell (5193) beside the owner's stack. The
  view appeared under "+ View" > Installed modules with its consent pane
  (exact digests), proving the manifest shape and lifecycle.
- The Claude desktop browser pane could not run the view: it refuses to
  load any `sandbox="allow-scripts"` frame with a real URL, so the Shell
  reported "handshake timed out". A harness (`rd/harness`) that replays
  the Shell's exact frame protocol against the bundle confirmed the
  bundle's handshake (ready in about 200 ms) and ran the probes in a
  `srcdoc` sandboxed frame with the same CSP.
- Browser under test: the pane's Electron 44 / Chromium 152 on an Apple
  M5 Max. The same Blink and WebCodecs stack as Chrome 152, but not the
  owner's Chrome profile.

## 2. Results

| Area | Result |
| --- | --- |
| Secure context | `isSecureContext` true, origin `null`, `crossOriginIsolated` false |
| WebCodecs presence | VideoEncoder, VideoDecoder, AudioEncoder, AudioDecoder, VideoFrame, ImageDecoder all present |
| Video encode support | H.264 baseline 720p, main 1080p, high 1080p (hardware and software), high 2160p; HEVC 1080p; VP9 1080p; AV1 1080p: all supported |
| Video decode support | H.264 1080p and 2160p, HEVC, VP8, VP9, AV1: all supported |
| Audio codecs | AAC and Opus encode and decode supported; MP3 decode supported; FLAC decode needs a description (probe limitation) |
| Mediabunny codec choice | first encodable 1080p video codec `avc`, first audio codec `aac` |
| WebGL2 | context, shader link, float colour buffers; renderer ANGLE Metal, max texture 16384 |
| WebGPU | available, adapter "apple metal-3" |
| 720p pipeline | 90 frames encoded in 0.78 s (116 fps), 454 KB MP4 `avc1.64001f, mp4a.40.2`, 3.072 s, decoded 90 frames in 0.30 s (302 fps), WebGL upload 0.05 ms per frame, AAC read back 144 buffers |
| 1080p pipeline | 90 frames encoded in 0.45 s (198 fps), 819 KB MP4 `avc1.640028, mp4a.40.2`, decoded 90 frames in 0.05 s (1,714 fps), heap 9 MB |
| Web Audio | AudioContext running at 48 kHz, base latency 5 ms, tone played, OfflineAudioContext render works |
| Workers | blob worker blocked (`worker-src`) |
| WebAssembly | validate and instantiate work under `'unsafe-eval'` |
| Images | `data:` image loads; `blob:` image blocked (`img-src`) |
| Media elements | `<video>` with a blob source fails (`media-src`, error code 4) |
| Fonts | `data:` font blocked (`font-src`); system-ui available |
| Network | `fetch(data:)` blocked (`connect-src`) |
| Storage | localStorage, sessionStorage, IndexedDB, OPFS, cookies, Cache Storage all throw SecurityError |
| Popups | `window.open` returns null |
| Clipboard | Clipboard API blocked by permissions policy; `document.execCommand("copy")` returns true |
| Fullscreen | disallowed by permissions policy |
| Download | anchor click produced no visible effect; the block message lives in the frame console, which the pane does not expose |
| Bridge | handshake, nonce and appearance subscription work; appearance applied |
| rAF | 2 per second in the pane (pane throttling, not a sandbox rule) |

## 3. Still unverified (needs the owner's Chrome)

1. `<input type="file">` chooser and drag-and-drop of real files into the
   sandboxed frame, plus `showOpenFilePicker` behaviour.
2. The download block message and whether "Save image as" works on a
   `data:` image from the context menu.
3. `requestAnimationFrame` rate while visible and while the Studio tab is
   inactive in the real Shell.
4. The same pipeline numbers in Chrome, and AudioContext autoplay after a
   click in a frame without an `allow="autoplay"` delegation.

How: serve `rd/` (`python3 -I -m http.server 5199 --bind 127.0.0.1` in
`cutroom/rd`) and open `http://127.0.0.1:5199/harness/index-url.html` in
Chrome; press the buttons, choose or drop a video, and read the results
pane. Or run the view inside the Shell with a fresh pairing of the
disposable home (`serve --port 8794 --shell-url http://127.0.0.1:5193/`
and `vite --port 5193 --strictPort` with the API target on 8794).

## 4. Consequences for the design

- Go: the whole editor pipeline (decode, compose on WebGL2, mix, encode,
  mux, read back) runs inside the real sandbox on the main thread with
  large headroom at 1080p30.
- `execCommand("copy")` works, so a "copy project JSON / EDL" action is
  a viable text export path without any Core change.
- Standalone-first development (owner's suggestion, 2026-10-16): the
  editor is built as a Vite project under `cutroom/ui` and exercised in
  the `rd/harness` frames, which reproduce the sandbox and the bridge
  handshake without Core. Core is only needed to prove the manifest and
  lifecycle at milestones, which this phase already did once.
- The Claude desktop browser pane cannot be used to verify views inside
  the Shell; use the srcdoc harness there and Chrome for final checks.
