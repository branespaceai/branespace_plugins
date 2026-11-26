# Plugin-view harness (R&D)

Replays the Web Shell's fixed plugin-view frame protocols against built
bundles without running Core or the Shell. `host.html` is a verbatim copy
of Core `shell/web/public/plugin-view-host.html` (the v1 to v4 frame
bootstrap with its CSP meta tag). `app-host.html` is a copy of Core
`shell/web/public/plugin-worker-app-host.html` with
`plugin-app-bootstrap.js` inlined (the v5 and v6 application host) and three
patches so it runs outside the Shell's fixed paths: the CSP admits the
inline script instead of the bootstrap's hash, and the two
`location.pathname` checks are constants. Refresh both copies when Core
changes them.

- `index.html`: srcdoc variant. Works in the Claude desktop browser pane,
  which refuses URL-sourced sandboxed frames. It patches one line of the
  bootstrap copy (the expected parent origin) and injects a results
  mirror that posts the probe's text to the parent page. Not the exact
  Shell frame; use it for fast loops.
- `index-url.html`: URL variant with the unpatched bootstrap in an
  `allow-scripts` frame, exactly like the Shell. Use it in Chrome.

Serve the plugin root, then open `/rd/harness/index.html` (probe, srcdoc),
`/rd/harness/index-url.html` (probe, exact frame) or
`/rd/harness/studio.html` (Cutroom Studio bundle from `web/` in the v6
application host, add `?frame=url` for a URL-sourced frame in Chrome, or
`?files=1` for a
same-origin test frame with a toolbar that generates a PNG and a WAV in
the page, or forwards files chosen on the page, and drops them onto the
Studio's bin; a test aid, not the Shell's frame):

```sh
cd cutroom && python3 -I -m http.server 5199 --bind 127.0.0.1
```

The probe harness answers only `host.appearance.subscribe`. The Studio
harness adds an in-memory fake record host (query, read and the three
`present_*` operations, simulated with browser prompts; records live
only in that page), serves `web/render_worker.js` for `assets.read`,
and simulates the Shell's file dialog for `files.open`, `files.save`,
`files.export` and `files.release`: a bar with Confirm and Cancel, then
the browser's own pickers where it has them (Chrome) or a file input and
a download, reported as `download_started`. Its **Agent (simulated)**
bar plays Core's part for the open cut over the v6 Agent calls:
Describe reads a page, Propose stages the list of edits typed in the
bar (JSON, as the contract carries it) on the revision of the last read,
replacing a preview it knows of, and Detach withdraws the preview; the replies and the document's label, revision and preview are
shown, and `window.harnessAgent` offers the same calls to a script. No
model and no consent are involved. It is not Core and grants nothing.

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
