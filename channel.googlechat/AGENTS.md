# AGENTS.md - Google Chat channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications. Read the Core `.github/SECURITY.md` before touching the key,
   the signer, token handling or admission.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The owner's original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK
  (no google-auth, google-cloud-pubsub or requests).
- Registration and import are inert: no network, credentials or pulling.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the service-account key. Resolve it only through
  `context.require_default_connection` for this plugin's own connection type;
  never store, log, return or place it or any token in settings, results or
  errors, and raise refusals outside exception handlers so that no chained
  exception carries key or response text. Setup calls receive no credentials.
- The signed assertion goes only to `https://oauth2.googleapis.com/token`, lives
  five minutes and carries one scope. The `chat.bot` token goes only to
  `chat.googleapis.com` and the `pubsub` token only to `pubsub.googleapis.com`;
  `google_api` refuses any other pairing before sending. No proxies, redirects
  or other hosts.
- Keep every signer safeguard in `rs256.py`: strict PEM and DER, 2048 to 4096
  bits, e = 65537, consistency checks and the load-time self-test, base and
  exponent blinding, and verify-after-sign. Never add an unblinded path.
- Inbound events are unsigned: anyone who can publish to the topic can shape
  one. Admission trusts only exact route matching (space, user, message name)
  plus freshness on both event and publish time, and everything it refuses is
  acknowledged and dropped, never fatal. Anyone who can read the topic also sees
  every inbound message, including the approval code in the owner's reply. Keep
  the disclosure in the README, catalog and Core `SECURITY.md` in step with the
  behavior.
- Inspection is metadata only (`subscriptions.get`, `testIamPermissions`, the
  app's direct messages and members). It never pulls, acknowledges or changes
  an acknowledgement deadline. It lists nothing while more than one person has
  a direct message with the app: display names cannot be compared reliably, so
  never reintroduce name comparison as the guard.
- Receive starts at the live tail, pulls one message at a time, acknowledges a
  batch only after handling all of it, drops repeated message names within the
  call, and never acknowledges after stop. Keep one reader per subscription in
  the process. A failed pull or acknowledgement repeats only per
  `pubsub.RETRY_DELAYS`, which stays `()` until the owner approves ADR-170's
  transport-neutral rewording; a refusal, a removal or a revoked key ends
  intake at once. A client read timeout on the pull itself is an idle round; a
  timed-out token grant is a failed pull. The subscription must keep the
  10-second acknowledgement deadline and no exactly-once delivery. Stopping
  drops the key and its cached tokens.
- A route is one Chat app's direct message with one Workspace user. Reject
  spaces, group chats, other people, attachments, cards, quotes and commands.
- One `spaces.messages.create` per send, paced before the key is resolved,
  rechecked after any new token grant and never retried; uncertain outcomes stay
  `outcome_unknown`. Outgoing text keeps every markup trigger and link
  neutralized after any line break and is refused, never truncated, over Chat's
  limit.
- Setup actions are a closed list that only opens fixed Google pages, through
  `native_open.open_target` alone: never the `webbrowser` module, a shell or a
  relative executable. The plugin never creates, changes or deletes Google
  resources, IAM bindings, keys or organization policies.
- Any changed manifest or runtime-artifact byte requires a new plugin version.

## Platforms

- The plugin is written for macOS, Linux and Windows. Setup is identified on
  every computer, because nothing is installed. Only the Open actions'
  availability depends on the computer, and it comes only from
  `native_open.opener_available()`, which starts nothing; never re-derive it
  from the opener's private helpers.
- The plugin keeps no files of its own; the key stays in Core.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Signal, Teams, Telegram, WhatsApp, Slack and Google
  Chat channel plugins. Change every copy together and compare their SHA-256
  hashes; never let one copy diverge. Their tests (`test_native_process*.py`,
  `test_native_open.py`, `test_environment.py`, `support.py`) travel with them.
- Windows is implemented but has never run on real Windows; its branches are
  covered only by injected doubles. Never describe it as tested.
- Use neutral wording ("this computer", "the computer running Branespace").
  Name an OS only for something truly specific to it, such as the page opener
  each one uses or the Secret Service that Core's credential vault needs on
  Linux.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check googlechat_channel tests
ruff format --check googlechat_channel tests
```

`PYTHONPATH` names the Core checkout, which provides `branespace.plugin_api`.
Run the suite on macOS and on real Linux (for example a `python:3.14-slim`
container without network, with Core on `PYTHONPATH`); one opener test skips on
each, and the OpenSSL cross-check skips where no `openssl` is installed. Tests
use in-process fakes of Google's APIs and throwaway keys; the test package
refuses every network connection, and none may contact Google, use a real key or
open a real page. Live checks are manual, on the user's own Workspace and
dedicated project. Report exactly what was and was not run, and on which systems.
