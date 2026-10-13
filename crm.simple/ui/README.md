# Plugin UI source and reproducible assets

The workspace, contextual planner and saved query report views use SolidJS, Kobalte, and a local snapshot of
Branespace's `brane_uikit`. This source is owned by this plugin. Its compiled
assets work in the existing opaque sandbox without runtime imports from Shell,
other plugins, a CDN, or a published UIKit package.

Node 24 and npm are used for the focused build and interaction checks:

```sh
cd ui
npm ci
npm test
npm run build
npm run build:check
```

`build` writes the plugin's existing workspace and contextual `.js`/`.css`
files under `../web/`. `build:check` produces disposable outputs and compares
those bytes against the checked-in assets. All entries verify the pinned UIKit
snapshot, reject runtime imports and external CSS resources, and enforce the
host's 4 MiB script / 1 MiB stylesheet limits. Vite emits classic IIFEs and
flattens all UIKit stylesheet imports. No source maps or additional runtime
assets are needed.

`metadata/uikit-snapshot.json` records the source commit and SHA-256 of every
copied file. Update that snapshot deliberately from the same canonical UIKit
source for both CRM and ERP; do not patch the vendored controls locally.
`metadata/licenses/` retains the snapshot license and runtime dependency notices.
The JSX preset is pinned to the canonical Shell's compatible compiler version.

The workspace retains bridge v1 and its host-owned CRUD presentations. The
contextual planner retains bridge v3: `context.read` receives the host-bound
record; `domain_records.propose_update` submits the complete edited document
and expected revision for host review. Conflicts preserve drafts until explicit
reload. Unknown or missing save outcomes block further saves; they are never
retried automatically. ERP planning targets remain local to the view.

All views opt in to `host.appearance.subscribe` after the existing ready
handshake. Valid nonce-bound skin, density, motion, glass and roundness updates
apply to the UIKit root without remounting the app or discarding drafts. Hosts
that do not support the subscription retain local UIKit defaults. Appearance
metadata grants no access to records or actions.

Focused tests exercise real UIKit components under jsdom, strict bridge
messages, page navigation, CRUD handoff, full-document proposals, draft
retention, conflicts, uncertainty, exact currency arithmetic, and live
appearance updates. The Python verification entrypoint delegates to these
installed UI tests through `tests/contextual_view.test.mjs`. The jsdom setup
ignores the transient invalid `calc(NaN%)` declaration that Kobalte's slider
emits before thumb registration; real browsers already ignore that declaration.
Browser rehearsal of the compiled opaque iframe remains a separate R&D check.

The CRM query report entry builds `web/query_report.js` and
`web/query_report.css`. Its read-only v3 view consumes only its bound
`crm.query_report.v1` snapshot through `context.read`. UIKit's donut and
Kobalte stage filter, search and sortable contact table operate on those stored
rows without fetching contacts or proposing changes. The report shows its save
time, scan coverage and partial-result caveat; source corpus revision remains
in the validated snapshot metadata. Current
filters affect the visible counts and chart totals; they do not broaden query
coverage. Contact names, stages and job titles are plain text.

Report tests cover real keyboard filtering, table sorting, theme preservation,
empty and partial snapshots, read recovery, snapshot limits and identity binding.
