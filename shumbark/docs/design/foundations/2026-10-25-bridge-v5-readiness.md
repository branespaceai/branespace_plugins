# Shumbark Studio 3D: readiness against bridge v5

Date: 2026-10-25. Mode: R&D. Status: evidence for the owner; no plugin
code exists yet. This note supersedes section 3 of
`2026-10-25-analysis.md` (revision 2.1) and updates its sections 7, 9
and 11.

## 1. What changed in Core

Commit `a7f9e3c59` ("Add physical files and workers for installed
workspace apps", branch `codex/plugin-view-files-workers`), read in the
local Core checkout. It adds an opt-in ADR-153 v5 workspace profile.

Sources: ADR-153 "Interactive Workspace Apps (v5, 2026-10-25)";
`docs/development/plugin-workspace-and-local-registry.md`, "Developing
workspace apps with physical files"; `docs/design/plugins/installed-workspace-apps.md`;
`shell/web/public/plugin-app-api.d.ts`, `plugin-app-host.html`,
`plugin-worker-app-host.html` and `plugin-app-bootstrap.js`;
`branespace/kernel/domain/extensions/plugin_views.py`;
`branespace/app/services/extensions/views/assets.py`.

## 2. Coverage of the plugin's needs

| Need (analysis section 3) | In v5 | Detail |
| --- | --- | --- |
| C1 Binary document transfer | Done | Immutable `Blob` snapshots travel by structured clone in the file and resource messages only, never as JSON or base64; the host streams them to native file APIs. |
| C2 Physical files | Done | Open, Save, Save As and Export through trusted Shell buttons. Native overwrite where the browser has save handles (Chromium); elsewhere "Download a copy", which reports `download_started`, never `saved`. One file action at a time; at most 16 retained targets per mount; every save needs a fresh trusted click. |
| C3 Branespace artifacts | Deferred by the owner | Not needed: physical files are the target. |
| C4 Publishing own records | Not in v5 | Needed only for the semantic layer (0.3.0). v5 keeps v2's declared record methods (query, read, host forms) and same-plugin operations. |
| C5 Workers | Done | `worker_access` plus `worker` resources; nested blob workers allowed; OffscreenCanvas in a worker verified by the owner. No SharedArrayBuffer or threaded WASM. |
| C6 Long sessions | Done | Ordered sequence ids replace the 1,024-id set (1,100 requests verified); at most 16 pending requests. |
| C7 Frame height | Unchanged | `workspace.css` still gives the frame only `min-height: 680px`. |
| Bundle size (not a C item) | Raised | The v5 script and each resource may be 16 MiB (the runtime-file bound), the package 64 MiB, with at most 32 resources per view; CSS stays at 1 MiB. Scripts and workers keep Core's classic-script text rules; `data` resources are arbitrary bytes and may be empty. |
| Assets (not a C item) | New | `readAsset` returns a `Blob`. The v5 CSP allows `blob:` for images, fonts and media; `connect-src` stays `'none'`. |

The author API is `window.braneView` (`ready`, `files.open`,
`files.save`, `files.export`, `files.release`, `readAsset`,
`createWorker`, `request`, `subscribeAppearance`, `dispose`). The fixed
bootstrap evaluates the bundle with indirect `eval` under
`script-src 'unsafe-eval'`, with `worker-src blob:` only in the worker
host.

## 3. Consequences for the design

- **The studio view** becomes a v5 declaration, for example
  `shumbark.studio.workspace.v1` with `bridge_version: 5`,
  `placement: workspace`, `file_access: ["export", "open", "save"]`,
  `worker_access: true` and a `geometry.worker` resource. 0.1.0 needs
  no `record_access` or `operation_access`.
- **Open** uses `files.open()`. It returns the file as a `Blob`, plus a
  save target because the view declares `save`; the reader slices the
  blob by chunk instead of copying it whole.
- **Save (Ctrl+S)** calls `files.save` with the current target. The
  Shell shows its confirmation; the app shows the outcome. A native
  write reports `saved` and clears the unsaved flag. A download reports
  `download_started`, and the status bar says "Downloaded a copy; the
  opened file is unchanged", so a fallback copy is never mistaken for
  a saved original. `cancelled`, `refused`, `outcome_unknown` and lost
  connections keep the draft and are never retried automatically.
- **Save As** calls `files.save` without a target; the app keeps the new
  target only after `saved` and releases the old one.
- **Import** uses the frame's own `<input type="file">` (one step, no
  target to release); **Export** uses `files.export`, which never
  changes the document's target.
- **Workers**: the compute seam of analysis section 6.6 gets its worker
  implementation from the start. Kernels (subdivision, decimation,
  bounding-volume builds, import parsing; Booleans later) run in
  `geometry.worker` with transferable `ArrayBuffer`s; the main-thread
  implementation stays for tests and as a fallback.
- **WebAssembly** ships as a `data` resource of up to 16 MiB and
  instantiates from `readAsset` bytes under `'unsafe-eval'`, so nothing
  is inlined as base64.
- **Textures and fonts**: `blob:` image URLs make three's
  `TextureLoader` usable; its fetch-based `ImageBitmapLoader` stays
  blocked by `connect-src 'none'`. A Text shape can use a bundled font
  resource, once a font licence is chosen.
- **Appearance** comes from `subscribeAppearance`. The app must not
  install a v1 to v4 handshake of its own.
- **API types**: `plugin-app-api.d.ts` is vendored into the plugin with
  its digest recorded, as Cutroom vendors the UIKit snapshot.
- **Development loop**: the Claude desktop pane still cannot load a
  sandboxed frame with a real `src`, so it cannot show the v5 host. Day
  to day, the editor runs in a plain harness page with a
  `window.braneView` shim built from ordinary browser APIs (file input,
  File System Access where available, download, Blob workers). That
  works in the pane and in Chrome. The real Shell in Chrome is used at
  milestones.

## 4. Still open or unverified

- Found in the real Shell (`2026-10-25-phase0-1-skeleton.md`): v5 workers
  are not secure contexts. A blob worker of the opaque-origin frame runs at
  `blob:null/…`, so WebCrypto and WebGPU are missing there while deflate and
  OffscreenCanvas work. The plugin hashes portably in the worker; WebGPU
  compute would have to run on the frame's main thread.
- The native picker and overwrite path (the owner covered it with fault
  tests only), and Safari and Firefox. Browser automation cannot drive
  operating-system file dialogs, so the native Save check needs the
  owner's hands. I can verify the download fallback and everything
  inside the frame.
- C4 (semantic layer, 0.3.0) and C7 (frame height) remain Core items.
  Neither blocks 0.1.0 or 0.2.0.
- Phase 0 items from analysis section 9 still apply: pointer and wheel
  behaviour, F-keys, four-viewport frame rate, `CompressionStream` and
  SHA-256, `three-gpu-pathtracer` with three r185, context loss, and
  the clipboard. They now run in the real v5 host in Chrome.

## 5. Decisions now settled or moot

- Save target: files on disk only for now (artifacts deferred by Core);
  analysis section 11 items 1 and 3 are moot.
- Save policy: set by Core, a fresh trusted click for every save;
  section 11 item 2 is moot.
- Still open: record granularity (0.3.0), the material model, the ray
  tracer dependency, the file extension, look and feel, release order,
  and the Phase 0 go-ahead.

## 6. Proposed next step

Phase 0 and Phase 1 together, as the first real build of the plugin: a
v5 manifest generator, the build and verify scripts, the harness with
its `braneView` shim, and a Studio that opens from "+ View" with four
WebGL2 viewports, a worker round trip and an Open/Save/Export round trip
of a small `.shumbark` file. Then the probe items above in Chrome.
Dependencies (three, three-mesh-bvh, SolidJS, Kobalte, Vite, vitest)
come from the npm registry, as for Cutroom.
