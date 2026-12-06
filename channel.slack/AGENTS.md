# AGENTS.md — Slack channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and both Slack tokens. Resolve tokens only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place them in settings.
- Network access stays on the fixed `https://slack.com/api/` host and
  `wss://*.slack.com`, with no proxies, redirects or retries.
- Acknowledge Socket Mode envelopes immediately; never backfill, replay or
  reconnect after unannounced loss. Only a Slack-announced refresh may replace
  the socket, and only for the same verified app. Keep one Socket Mode
  connection per app in the process (`socket_mode.claim`), held until a start
  still connecting has ended: Slack may send each envelope to any one of the
  app's connections, so a second would drop messages. The claim cannot see
  other backends, computers or programs; the README tells users to use each
  app with one home, on one computer, and with no other program.
- A route is one workspace, bot, app, direct message and human user. Reject
  channels, threads, files, edits, bot messages and other workspaces.
- One `chat.postMessage` per send; uncertain outcomes stay `outcome_unknown`.
  Post plain literal text: escape `&`, `<`, `>` and never truncate.
- Setup actions are a closed list that only opens fixed Slack pages.
- Setup is always identified: there is no local helper. Only the two browser
  actions depend on the computer (`native_open.opener_available`). Without an
  opener they are unavailable and the check text gives the manual path
  (https://api.slack.com/apps, Create New App, From a manifest, paste
  `app_manifest.json`), so setup always continues. The manifest is named by its
  resolved absolute path only when that path is printable and at most
  `_MANIFEST_PATH_LIMIT` characters, keeping every text within Core's 2,048-character
  fields; otherwise the file is named. Unavailable action descriptions point to
  the manual path and never promise to open anything.
- Any changed manifest or runtime-artifact byte requires a new plugin version,
  in `plugin.json` and `pyproject.toml`. Keep `runtime_artifacts` sorted and
  complete; `tests/test_manifest.py` enforces both and the canonical bytes.

## Platforms

- Supported: macOS, Linux and Windows. Windows is implemented but untested on
  real Windows; cover every Windows branch with injected doubles.
- Open pages only through `native_open.open_target`: `/usr/bin/open` on macOS,
  an absolute `xdg-open` inside a desktop session on Linux, `os.startfile` on
  Windows. Never use the `webbrowser` module, a shell or a relative executable.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack and Google Chat channel
  plugins. Change every copy together and compare their SHA-256 hashes; never
  let one copy diverge.
- On Windows the runner's tree kill is `taskkill /T /F`, which cannot reach a
  descendant orphaned before the kill. This plugin starts no subprocess on
  Windows, so that gap is not reached here.
- The plugin keeps no local files, so no private folder or file lock exists.
- User-facing text never says "this Mac". Say "this computer" or "the computer
  running Branespace", and name an OS only where the fact is specific to it.

## Audit changes

- 2026-12-04: The message age limit was 120 seconds, the same as Core's own
  window, which Core checks again at queue admission, slightly later (Core
  `channel_transport.py`, `require_channel_message`). `routing.MAX_AGE_SECONDS`
  is now 100 seconds; `tests/test_routing.py` checks 90 and 110 seconds.
- 2026-12-04: Two routes of one Slack app could listen at once in one backend,
  each taking and acknowledging envelopes meant for the other.
  `socket_mode.claim` now refuses the second listener (`slack_app_busy`).
- 2026-12-05: A start that gave up while still connecting no longer releases
  the claim early: its thread holds it until it ends, after closing any late
  socket. Choosing a conversation is refused while the app is claimed
  (`socket_mode.claimed`), as in `channel.telegram`, because a route paired
  then could not listen alongside it. `tests/test_provider.py` checks both.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check slack_channel tests
```

Run the suite on macOS and on real Linux (for example a `python:3.14-slim`
container with no network). Tests use in-process fakes; none may contact Slack,
open a browser or use real tokens. Live workspace checks are manual, on the
user's own Slack app. Report exactly what was and was not run, and on which
systems.
