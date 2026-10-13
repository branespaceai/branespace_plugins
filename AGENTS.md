# AGENTS.md — Telegram channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the bot token. Resolve it only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place it in settings. It travels only in the
  request path to the fixed `https://api.telegram.org` host.
- No proxies, redirects, webhooks or webhook changes. Only getUpdates may repeat,
  at the same unconfirmed offset and at most three times; every other request is
  one attempt.
- Start at the live tail, confirm a batch only after all of it was taken, and
  never backfill, replay or restart after a refusal, conflict or persistent loss.
  Keep one reader per bot in the process.
- A route is one bot's private chat with one human user. Reject groups, channels,
  bots, replies, forwards, edits, media and other people.
- One `sendMessage` per send; uncertain outcomes stay `outcome_unknown`. Send
  plain text without a parse mode, and never truncate.
- Setup actions are a closed list that only opens fixed Telegram pages, through
  `native_open.open_target` alone: never the `webbrowser` module, a shell or a
  relative executable.
- Any changed manifest or runtime-artifact byte requires a new plugin version.

## Platforms

- The plugin is written for macOS, Linux and Windows. Setup is identified on
  every computer, because nothing is installed. Only the Open BotFather action's
  availability depends on the computer: `/usr/bin/open` on macOS, `xdg-open`
  inside a Linux desktop session, the shell's default handler on Windows. Without
  an opener the action is unavailable and the page shows `https://t.me/BotFather`
  instead. Availability comes only from `native_open.opener_available()`, which
  starts nothing; never re-derive it from the opener's private helpers.
- The plugin keeps no files of its own; the token stays in Core.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack and Google Chat channel
  plugins. Change every copy together and compare their SHA-256 hashes; never
  let one copy diverge.
- On Windows the page opens without a child process. The shared runner's
  Windows tree kill is `taskkill /T`, which cannot reach a descendant orphaned
  before the kill.
- Windows is implemented but has never run on real Windows; its branches are
  covered only by injected doubles. Never describe it as tested.
- Use neutral wording ("this computer", "the computer running Branespace").
  Name an OS only for something truly specific to it.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
python3.14 -B -m unittest discover -s tests -t .
ruff check telegram_channel tests
```

Run the suite on macOS and on real Linux (for example a `python:3.14-slim`
container without network, with Core on `PYTHONPATH`); one opener test skips on
each. Simulate an OS for the opener or setup only with `tests.support.on`, which
sets the `_system` seam of both copies, so no result depends on the host. Tests
use in-process fakes; none may contact Telegram, use a real token or open a real
page. Live bot checks are manual, on the user's own bot. Report exactly what was
and was not run.
