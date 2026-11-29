# AGENTS.md - Mattermost channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The Slack and Telegram channel plugins were its templates, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the bot token. Resolve the server and token only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place the token in settings. It travels only in the
  `Authorization` header, to the connection's server.
- Network access stays on the connection's server: `https://` only, TLS 1.2 or
  later with a verified certificate, the closed `rest_api.CALLS` and
  `/api/v4/websocket`. No plain HTTP (not even loopback), proxies, redirects or
  retries.
- Pairing, listening and sending first call `GET users/me`: the token must belong
  to a bot account, and for listening and sending to the paired bot. Never post
  with any other token.
- Start at the live tail. Never send `connection_id` or `sequence_number`, never
  backfill, replay or reconnect. The first event is `hello` for the paired bot;
  every later event carries the next `seq`. A gap, repeat, second hello, silent
  socket or any loss ends intake. Keep one event connection per bot in the process
  (`events.claim`).
- A route is one server, one bot and one direct channel (type `D`, named by the two
  sorted user ids joined by `__`) with one person. Reject channels, group
  messages, threads, other people, bots, webhook and integration posts, forwards,
  edits, deletions, files, and system or custom post types.
- One `POST posts` per send; uncertain outcomes stay `outcome_unknown`. Post host
  text as one fenced code block longer than any backtick run in it; refuse more
  than 16,383 code points and never truncate.
- Pass the person's text to Core unchanged apart from trimming. Core alone parses
  controls; the plugin never rewrites or adds them.
- Setup actions are a closed list that only opens Mattermost's fixed bot account
  guide, through `native_open.open_target` alone: never the `webbrowser` module, a
  shell or a relative executable.
- Any changed manifest or runtime-artifact byte requires a new plugin version, in
  `plugin.json` and `pyproject.toml`. Keep `runtime_artifacts` sorted and complete;
  `tests/test_manifest.py` enforces both.
- Every file is printable ASCII with LF line endings and at most 1,000 lines, and
  no directory holds more than 15 entries; `tests/test_manifest.py` enforces this.
  Build non-ASCII test values with `chr()`.

## Platforms

- The plugin is written for macOS, Linux and Windows. Setup is identified on
  every computer, because nothing is installed. Only the Open bot guide action's
  availability depends on the computer, and only through
  `native_open.opener_available()`, which starts nothing; never re-derive it from
  the opener's private helpers.
- The plugin keeps no files of its own; the token stays in Core.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack, Google Chat
  and Mattermost channel plugins. Change every copy together and compare their
  SHA-256 hashes; never let one copy diverge.
- Windows is implemented but has never run on real Windows; its branches are
  covered only by injected doubles. Never describe it as tested.
- Use neutral wording ("this computer", "the computer running Branespace"). Name
  an OS only for something truly specific to it.

## Scope choices (proposed 2026-11-28, awaiting owner confirmation)

These are this build's judgment calls, not owner decisions:

- HTTPS only, even for a server on this computer: the templates reach only fixed
  HTTPS hosts and allow no loopback HTTP. Certificates are checked against the
  default trust store of the Python running Core; there is no custom CA setting.
- One connection type, `connection.bot` ("Mattermost Bot"): the setting
  `server_url` (canonical https, subpath kept, port 443 dropped; no userinfo,
  query, fragment, percent-encoding, relative segment or non-ASCII host) and the
  secret `bot_token` (26 lowercase letters or digits, as Mattermost issues them).
- Route identity: account = bot user id, chat = direct channel id, participant =
  the person's user id; route settings hold `bot_user_id`, `server_url` and
  `transport` (`websocket`). A changed connection server pauses the route.
- The WebSocket authenticates with the upgrade request's `Authorization` header,
  not an `authentication_challenge` frame.
- Any `seq` gap ends intake (fail closed) instead of being tolerated.
- Every send first re-reads `users/me` (one extra read per message), because a
  Mattermost token does not name its owner.
- Replies are literal fenced code blocks (monospace) rather than rendered
  Markdown, so no reply or approval review can hide a link target or mention.
- Controls use Mattermost's own leading-space advice (" /status"), with no
  plugin alias grammar. Without the space, Mattermost runs its own command, and
  its built-in `/status` changes the person's Mattermost status.
- Admission refuses posts with properties starting `from_` or `override_`, or
  named `attachments`, `card`, `previewed_post` or `webhook_display_name`; files
  in `file_ids`, `metadata.files` or the event's file flags; embeds other than
  `image`, `link` and `opengraph`; and a `remote_id`. Other properties are allowed.
- Posts must be no earlier than the live moment and at most 100 seconds old
  (Core rechecks 120 seconds).
- Pairing lists at most 50 direct channels, most recent `last_post_at` first,
  labelled "@username (nickname or full name) - Mattermost"; bots, deactivated,
  remote and incomplete accounts are left out, and duplicates fail closed.
- The local limit stays 16,383 code points even where a newer server allows more.
- Keepalive reuses the Slack template's values: ping after 20 quiet seconds, wait
  30 seconds for the answer. Any 4xx answer is a definite refusal; a 3xx or 5xx
  answer, a timeout or a malformed answer is uncertain.

## Core limitations noted (facts, with proposals)

- Core's `.github/SECURITY.md` describes each channel plugin's trust boundary but
  has no entry for this one. Proposal: add one covering outbound HTTPS and WSS to
  the user-named server, bot-only identity checks, literal replies, the
  leading-space controls and the absence of reconnects.
- ADR-170 ends intake on any loss the service did not announce. Mattermost
  announces none, so every server restart or proxy closing an idle socket pauses
  the route until a local re-enable. Unattended recovery would need an owner
  decision on ADR-170, including how messages sent during the gap are reported;
  this plugin implements none.
- Channel setup calls receive no connection, so setup cannot check the server
  address or token, and a wrong one surfaces only as a reasonless failure in
  Choose a conversation. Proposal: a bounded, content-free reason code in the
  inspection failure (for example unreachable, refused, not a bot).
- Core judges freshness by the provider's timestamps, here the server's clock, so a
  skewed server clock silently drops messages. Proposal: report such drops as a
  content-free diagnostic.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check --no-cache mattermost_channel tests
```

Run the suite on macOS and on real Linux (for example a `python:3.14-slim`
container without network, with Core on `PYTHONPATH` and an executable `/tmp`,
such as `--tmpfs /tmp:rw,exec`); one opener test skips on each. Simulate an OS for the opener or setup only with `tests.support.on`, which
sets the `_system` seam of both copies, so no result depends on the host. Tests
use in-process fakes; none may contact a Mattermost server, use a real token or
open a real page. Live server checks are manual, on the user's own server and bot.
Report exactly what was and was not run.
