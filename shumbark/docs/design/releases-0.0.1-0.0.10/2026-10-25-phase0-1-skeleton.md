# Shumbark Studio 3D: Phase 0 and Phase 1 (the skeleton)

Date: 2026-10-25. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.0.1 (never released). Built against Core
`a7f9e3c59` (ADR-153 bridge v5).

## What was built

- **Plugin root**: generated `plugin.json` (`entrypoints: {}`, no records or
  capabilities, one v5 workspace view `shumbark.studio.workspace.v1` with
  `file_access` export/open/save, `worker_access` and the `compute.worker`
  resource), `catalog.json`, README, AGENTS.md, LICENSE, `LICENSES/`,
  NOTICE, `pyproject.toml`, `scripts/build_manifest.py`, `scripts/verify.py`.
- **UI toolchain** (`ui/`): Vite 8, TypeScript 6, SolidJS 1.9, Kobalte 0.13,
  three 0.185.1, vitest; the UIKit snapshot shared with Cutroom (identical to
  Core's current UIKit) and Core's `plugin-app-api.d.ts`, both digest-pinned
  in `ui/metadata/snapshots/`. `build.mjs` emits two classic bundles and
  enforces Core's text rules and the v5 size bounds.
- **The `.shumbark` format** (`ui/src/format`): the chunked container of
  `chunks.ts` (header, 56-byte chunk headers, 8-byte aligned payloads, Blob
  slices so large chunks are never copied whole), the payload codec (deflate
  when it helps, SHA-256 over the raw bytes, a decompression bound), and the
  scene codec. Chunk flags decide forward compatibility: an unknown critical
  chunk refuses the file, an ancillary copy-safe chunk is kept byte for byte,
  other ancillary chunks are dropped on save and the Studio says so.
- **Scene document** (`ui/src/document/scene.ts`): name, units, home grid,
  nodes (kept verbatim until node kinds exist) and unknown top-level fields
  kept for newer releases. Scene Settings edits it.
- **Document session** (`ui/src/document/session.ts`): New, Open, Save, Save
  As and Export Scene Description through `window.braneView`, after `ready`.
  Exact outcomes: `download_started` reads "Downloaded a copy", never
  "Saved"; cancelled, refused and uncertain saves keep the draft and are never
  retried; one file action at a time; targets released when replaced; edits
  made while a dialog is open keep the document unsaved; discard prompt.
- **Compute seam** (`ui/src/compute`): kernels as pure functions over
  transferable typed arrays, a private worker protocol, and a client that uses
  the packaged worker or runs in-thread (and falls back after a crash).
- **Studio**: the menu bar (File, Edit, View, Model, Animation, Materials,
  Rendering, Help; unbuilt areas say so), four viewports (Top, Front, Left,
  Perspective; any of seven views per viewport through its label menu), home
  grids per plane with distance-based minor-line hiding, render on demand on
  one WebGL2 context, wheel zoom about the cursor, middle-button pan,
  Alt + middle arc rotate, Pan View and Arc Rotate tools, maximize toggle,
  Max-style keys, the status bar, System Check, Keyboard Shortcuts, About.
- **Harness** (`rd/harness/studio.html`): the built Studio in a plain page
  with a stand-in `window.braneView` whose save answers can be scripted.

## Verified

- **Gate**: `python3.14 -I -B scripts/verify.py --ruff <ruff>` exit 0: 18
  Python tests (manifest shape, Core text rules and size bounds on the built
  assets, structure limits, licences and digest pins, a byte-identical fresh
  build, the browser suite) plus Ruff. The browser suite has 43 vitest tests
  in 8 files. `tests/test_core.py` runs Core's own `PluginManifest.from_mapping`
  and `validate_plugin_view_artifact_snapshot` read-only and passed.
- **Core lifecycle**: `init`, `plugins install`, `enable`, `activate` in fresh
  disposable homes (manifest `sha256:5d0ab6ad…`, final runtime artifacts
  `sha256:801d4fe5…`).
- **Harness in the desktop pane**: menus, Scene Settings (name, units, grid
  spacing), the unsaved marker, Save (224-byte file), the discard prompt, Open
  of the saved file with the previous target released, the download fallback
  wording, Export, System Check, wheel zoom about the cursor, Pan View, Arc
  Rotate, Alt+W, view keys, the viewport label menu.
- **Real Shell in Chrome** (Core on 8794 with a disposable home, Core's own
  Shell dev server on 5193 with its cache in the scratchpad):
  - "+ View" > Installed modules listed the Studio.
  - The consent screen showed the exact digests and the v5 file and worker
    disclosures.
  - The app rendered in the sandboxed frame.
  - System Check: WebGL2 on ANGLE Metal, 16,384 px textures. The 1 MiB
    worker round trip took 178 ms cold (including worker start) and 20 ms
    warm.
  - File > Save raised the Shell's trusted dialog, and Cancel came back as
    "Save cancelled."
  - File > Open, with the native picker hidden to use the Shell's file-input
    path, read a sample file written by an independent Python encoder. It
    reported "Opened sample.shumbark. 1 part from a newer release will not
    be saved again." with "Grid = 2 m".
  - G and ⌘S worked inside the frame (no browser Save Page).
  - Wheel zoom and Pan View worked inside the frame.
- **Core stayed untouched**: no file under the Core checkout changed during
  the work (checked against a marker and by modification time), and its git
  status stayed clean.

## Findings

- **Fixed: workers of the sandboxed frame are not secure contexts.** A blob
  worker started from the `allow-scripts` frame runs at `blob:null/…` with
  `isSecureContext` false: no `crypto.subtle` and no `navigator.gpu`, while
  `CompressionStream` and `OffscreenCanvas` work (reproduced in Chrome
  outside Branespace). Every save would have failed in the real Shell.
  `ui/src/format/sha256.ts` now hashes portably (285 MiB/s in Node, checked
  against WebCrypto) when WebCrypto is missing, and System Check reports the
  worker's context.
- **Fixed in the harness**: UIKit's menu recipe pushes an item's last child to
  the end, which right-aligned shortcut-less labels; and Solid bubbles
  delegated events from portal content through the component tree, so a label
  menu click activated a viewport (and in Pan View could start a drag). The
  viewport container now ignores events from outside its own DOM.
- **Fixed by the App test**: a repeated status message did not replace a newer
  viewport hint, because Solid skips equal signal values.
- For the owner (Core): see the readiness note, section 4.

## Not verified

- The native picker and overwrite path (an operating-system dialog), the
  download fallback inside the real Shell (it writes into Downloads; the
  owner verified it), Safari and Firefox, and Windows and Linux.
- F5 to F8 inside the frame (no binding uses them yet).
- Nothing is committed.
