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
`?frame=url` for the exact frame in Chrome):

```sh
cd cutroom && python3 -I -m http.server 5199 --bind 127.0.0.1
```

The probe harness answers only `host.appearance.subscribe`. The Studio
harness adds an in-memory fake record host: v1 query, read and the
three `present_*` operations, simulated with browser prompts; records
live only in that page. It is not Core and grants nothing.
