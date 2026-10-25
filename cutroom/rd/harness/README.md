# Plugin-view harness (R&D)

Replays the Web Shell's fixed plugin-view frame protocol against a built
bundle without running Core or the Shell. `host.html` is a verbatim copy
of Core `shell/web/public/plugin-view-host.html` (the frame bootstrap
with its CSP meta tag); refresh the copy when Core changes it.

- `index.html`: srcdoc variant. Works in the Claude desktop browser pane,
  which refuses URL-sourced sandboxed frames. It patches one line of the
  bootstrap copy (the expected parent origin) and injects a results
  mirror that posts the probe's text to the parent page. Not the exact
  Shell frame; use it for fast loops.
- `index-url.html`: URL variant with the unpatched bootstrap in an
  `allow-scripts` frame, exactly like the Shell. Use it in Chrome.

Serve the plugin root, then open `/rd/harness/index.html` (probe, srcdoc),
`/rd/harness/index-url.html` (probe, exact frame) or
`/rd/harness/studio.html` (Cutroom Studio bundle from `web/`, add
`?frame=url` for the exact frame in Chrome, or `?files=1` for a
same-origin test frame with a toolbar that generates a PNG and a WAV in
the page, or forwards files chosen on the page, and drops them onto the
Studio's bin; a test aid, not the Shell's frame):

```sh
cd cutroom && python3 -I -m http.server 5199 --bind 127.0.0.1
```

The probe harness answers only `host.appearance.subscribe`. The Studio
harness adds an in-memory fake record host: v1 query, read and the
three `present_*` operations, simulated with browser prompts; records
live only in that page. It is not Core and grants nothing.

`contextual.html` replays the v3 contextual protocol for the mini-apps:
`?view=card` (project card), `?view=player` (media player) or
`?view=editor` (project editor with a seeded cut), with the
same `frame=srcdoc|url` choice plus `frame=plain`, which evaluates the
bundle in the page itself (no sandbox) so the harness can synthesize a
sample MP4 with WebCodecs and drop it into the player. The fake host
answers `context.read` from one in-memory record and `propose_update`
with a confirm dialog showing the field differences, or with a forced
outcome chosen in the toolbar; "Edit record elsewhere" bumps the
revision so the next proposal conflicts.
