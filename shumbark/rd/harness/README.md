# Shumbark Studio 3D harness

Disposable R&D tooling: never a runtime artifact, grants nothing.

`studio.html` runs the built Studio (`web/shumbark.js`, `web/shumbark.css`)
in a plain page with a stand-in for the `window.braneView` API that Core's
fixed v5 bootstrap provides. It uses ordinary browser APIs: a file input for
Open, a log entry with a download link for Save and Export, and a Blob worker
built from `web/compute-worker.js`. The panel's selector scripts the next
save or export answer (`saved`, `download_started`, `cancelled`, `refused`,
`outcome_unknown`). It does not reproduce the sandbox or its CSP; the real
Shell is the check for those.

Serve the plugin folder and open the page:

```sh
python3 -I -m http.server 5197 --bind 127.0.0.1
# then http://127.0.0.1:5197/rd/harness/studio.html (?save=download&skin=pearl)
```

In a browser that cannot drive file dialogs, queue bytes for the next Open
from the console: `__shumbarkHarness.queueOpen(blob, "scene.shumbark")`, or
press "Queue last saved file for Open" after a Save.
