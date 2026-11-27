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
# then http://127.0.0.1:5197/ui/harness/studio.html (?save=download&skin=pearl)
```

In a browser that cannot drive file dialogs, queue bytes for the next Open
from the console: `__shumbarkHarness.queueOpen(blob, "scene.shumbark")`, or
press "Queue last saved file for Open" after a Save.

`preview.html` shows saved scenes as cards in a conversation would, around
the real card preview bundle (`web/shumbark-preview.js`). It stands in for
the Shell's card chrome: each card has a Text | 3D switch, only one card
shows 3D at a time, and the choice is remembered per card in this browser.
Each 3D face is a sandboxed frame (`allow-scripts`, opaque origin) whose
`window.braneView.request("context.read")` returns the card's one file as a
Blob, the reply Core's contextual bridge version 7 is to give. Add cards
with the file input, or name scene files in the address:

```sh
# from a folder holding the plugin folder as shumbark/ and the scene files
python3 -I -m http.server 5198 --bind 127.0.0.1
# then http://127.0.0.1:5198/shumbark/ui/harness/preview.html?scene=/scenes/a.shumbark&text=Card%20text
```

`?scene=` repeats, each with an optional matching `?text=` for its Text face.
`?card=` names a saved scene-tool snapshot (the `presentation_json` that
`agent_tools.scene.show` returns) and shows it as a tool-result card, with
the reply Core gives a bridge-4 card: `{subject: {kind: "tool_result"}, data}`.
