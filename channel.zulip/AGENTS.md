# AGENTS.md - Zulip channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The Mattermost channel plugin was its template, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the bot's API key. Resolve the server, bot email and key
  only through `context.require_default_connection` for this plugin's own
  connection type; never store, log, return or place the key in settings. It
  travels only as HTTP Basic credentials in the `Authorization` header, to the
  connection's server.
- Network access stays on the connection's server: an `https://` origin only,
  TLS 1.2 or later with a verified certificate, the closed `api.CALLS` and
  `GET users/{id}`. No plain HTTP (not even loopback), proxies or redirects. The
  only repeats are the bounded event reads in `events.py`.
- A 200 answer shorter than its `Content-Length` is a transport failure
  (`zulip_response_incomplete`), never a whole answer.
- Pairing, listening and sending first call `GET users/me`: the key must belong
  to an active bot. Pairing and listening also read `GET users/{bot}`: a Generic
  bot (`bot_type` 1) with an owner. Listening requires the paired bot and owner,
  sending the paired bot. Never send with any other key.
- Start at the live tail: one queue registered per listen with
  `events.REGISTER_PARAMS`, never re-registered, resumed or backfilled. A batch
  is acknowledged only by the read after every event in it was taken. A read's
  socket timeout is the server's poll timeout, at most
  `events.MAX_READ_SECONDS`. A failed read is repeated at the same position at
  most three times (`events.RETRY_DELAYS`), each repeat an immediate
  `dont_block` read with `events.RETRY_READ_SECONDS`; a 4xx answer, a protocol
  violation or a persistent failure ends intake, and however the reader thread
  ends, intake ends (`EventQueue._run`). Delete the queue on stop without
  waiting for it. Keep one queue reader per bot in the process (`events.claim`).
- A route is one server, one Generic bot and its owner. Admit only fresh original
  one-to-one direct messages from that person, as `routing.admit_event` defines
  them, and refuse everything else.
- One `POST messages` per send; uncertain outcomes stay `outcome_unknown`. Send
  host text as one fenced code block with the language `text` and a fence longer
  than any backtick run in it. First turn CR LF and CR into LF, then refuse every
  other control character but tab (change 16); refuse more than 10,000 code
  points and never truncate.
- Pass the person's text to Core unchanged apart from trimming. Core alone parses
  controls; the plugin never rewrites or adds them.
- Setup actions are a closed list that only opens Zulip's fixed bot guide,
  through `native_open.open_target` alone: never the `webbrowser` module, a shell
  or a relative executable.
- Any changed manifest or runtime-artifact byte requires a new plugin version, in
  `plugin.json`, `pyproject.toml`, `api._USER_AGENT` (major.minor) and the
  README's first line. Keep `runtime_artifacts` sorted and complete;
  `tests/test_manifest.py` enforces all of this.
- Every file is printable ASCII with LF line endings and at most 1,000 lines, and
  no directory holds more than 15 entries; `tests/test_manifest.py` enforces this.
  Build non-ASCII test values with `chr()`.

## Platforms

- The plugin is written for macOS, Linux and Windows. Setup is identified on
  every computer, because nothing is installed. Only the Open bot guide action's
  availability depends on the computer, and only through
  `native_open.opener_available()`, which starts nothing.
- The plugin keeps no files of its own; the key stays in Core.
- `native_process.py` and `native_open.py` are shared portable primitives, kept
  byte-identical across the Discord, Google Chat, Mattermost, Signal, Slack,
  Teams, Telegram, WhatsApp and Zulip channel plugins (SHA-256 compared on
  2026-12-06; iMessage keeps a different `native_process.py`). Change every copy
  together; never let one diverge.
- The tests have run on macOS only. Linux has not been run, and Windows is
  covered only by injected doubles. Never describe either as tested.
- Use neutral wording ("this computer", "the computer running Branespace").

## Changes from the Mattermost template, with evidence

Sources were read on 2026-12-06; the README lists their URLs. Source files are
in https://github.com/zulip/zulip on `main`.

1. Credentials: the bot's email and API key as HTTP Basic credentials instead of
   a bearer token (https://zulip.com/api/http-headers). The connection holds
   `server_url` and `bot_email` as settings and `api_key` as its secret. The key
   must be 32 ASCII letters or digits (`has_api_key_format` in
   `zerver/lib/utils.py`) and the email a plain ASCII dot-atom address, so no
   colon can enter the Basic user name (RFC 7617), before anything is sent.
2. Server address: an `https` origin only; a path is refused, where Mattermost
   keeps a subpath. Zulip builds an organization's URL from scheme and host
   (`zerver/models/realms.py`), and the production guides read (`deployment.md`,
   `reverse-proxies.md`, `install.md`, `settings.md`,
   `multiple-organizations.md` under `docs/production/`) describe no subpath.
   Brackets must hold an IPv6 address: Python's `urlsplit` accepts an IPvFuture
   literal such as `[v1.chat.example]` and reports its `hostname` as
   `v1.chat.example`, so a bracketed name would otherwise pass as that host.
3. Receiving: an event queue instead of a WebSocket, as the owner's 2026-12-06
   build request specifies (https://zulip.com/api/register-queue,
   https://zulip.com/api/get-events, https://zulip.com/api/delete-queue).
   Registration asks for `message` events only, narrowed to `is:dm`, with
   `apply_markdown` false (raw text, `content_type` `text/x-markdown` in
   `zerver/lib/message_cache.py`), `all_public_streams` false and
   `fetch_event_types` `realm` for the server's limits. Each read's socket
   timeout is the server's `event_queue_longpoll_timeout_seconds` (accepted from
   60 to 600; 90 by default in `zproject/computed_settings.py`), capped at 120
   (`MAX_READ_SECONDS`): the server sends a heartbeat every 45 to 55 seconds
   (`zerver/tornado/event_queue.py`), so a live server always answers sooner.
   All timeouts here are socket timeouts (`urlopen(timeout=...)`): each bounds
   one wait for data, not a whole request. A server that trickles bytes can hold
   a read longer, and name lookups keep the system resolver's limits, so public
   copy says "sends nothing for" and promises no total.
4. Minimum server: Zulip 7.0, feature level 185, which has both the `direct`
   message type (174) and the `is:dm` narrow (177)
   (https://zulip.com/api/changelog), and a `max_message_length` of at least
   10,000. Otherwise listening refuses the server and deletes the queue.
5. Bounded repeats: Mattermost never retries. ADR-170's 2026-09-28 polling
   clarification lets a polling transport repeat a failed read of the same
   unconfirmed position at most three times within seconds, and Zulip keeps each
   event until a later `last_event_id` acknowledges it (events-system guide), so
   a timeout, lost connection, 3xx or 5xx, or an unreadable or cut-short 200 is
   repeated after 1, 2 and 4 seconds. Each repeat sets `dont_block` (get-events:
   the server answers at once, possibly with no events) and gives up after
   `RETRY_READ_SECONDS` (5) without data, instead of a poll timeout; an earlier
   draft repeated full long polls, which could take minutes. With a server that
   answers or refuses at once, the repeats take about seven seconds; when every
   connection times out, about 22, plus any time name lookups take. An empty
   answer to a repeat confirms the position and the next read blocks again. Any
   4xx (an expired queue's `BAD_EVENT_QUEUE_ID`, a revoked key, a 429) ends
   intake at once: ADR-170 lets a refusal end intake only, so a 429 is never
   waited out.
6. Event ids increase but may skip numbers (get-events: "not guaranteed to be
   consecutive"), so the Mattermost rule that every `seq` is the next one became
   "every id is above the last". A blocking read returns at least a heartbeat,
   so an empty batch is a protocol violation there (get-events: zero-length only
   with `dont_block`), and accepted only from an immediate repeat. The answer
   names the queue only when the read named none
   (`fetch_events` in `zerver/tornado/event_queue.py`, around line 848), though
   the documentation lists `queue_id` unconditionally: an absent `queue_id` is
   accepted and a different one refused.
7. Shutdown deletes the queue (`DELETE /api/v1/events`, one attempt on a daemon
   thread, outcome ignored), as the build request asks; Zulip removes an unread
   queue after 10 minutes anyway (`DEFAULT_EVENT_QUEUE_TIMEOUT_SECS`). No
   `idle_queue_timeout` is requested. Nothing waits for requests already under
   way when `receive_text` returns: a pending long poll (until the server
   answers or sends nothing for the read's timeout), an abandoned start's
   current call and at most one more (`users/{bot}`, or the deletion of a queue
   it has just registered), and the deletion finish on daemon threads, to the
   same server with the same key, and their answers are dropped. The README
   discloses this.
8. Messages timed before `live_at`, the moment `receive_text` started, are
   dropped. Core records `_enabled_at` before calling the provider and ends
   intake for any older message
   (`branespace/app/services/governance/remote_channels/commands.py` line 227,
   `branespace/kernel/domain/governance/channel_transport.py` lines 76-77);
   `live_at` is taken later, so no admitted message can end intake. Zulip
   floors message times to whole seconds, so a message sent in the second
   listening started is dropped. An earlier draft rounded `live_at` up to the
   next whole second; that admits exactly the same whole-second times, so it
   was removed.
9. Pairing lists only the bot's owner (`bot_owner_id` from
   https://zulip.com/api/get-user), where Mattermost lists up to 50 direct
   channels. Zulip has no call that lists a bot's conversations without reading
   messages or opening a queue, and inspection does neither. Only the owner sees
   the key in Zulip and only administrators change an owner
   (https://zulip.com/help/manage-a-bot); every bot is visible to everyone
   (https://zulip.com/help/add-a-bot-or-integration) and anyone may message a bot
   (https://zulip.com/help/restrict-direct-messages). A legacy bot without an
   owner, or an owner who is inactive, a bot, an imported stub or deleted, pairs
   with no one. The label is "Full Name (API email) - Zulip", or "user ID" when
   the API email is unusable.
10. A Generic bot is required. `users/me` has no `bot_type`, so `users/{bot}` is
    read. Incoming webhook bots only send, outgoing webhook bots receive by
    HTTP push and embedded bots run inside the server
    (https://zulip.com/help/bots-overview).
11. Admission, mapped from Mattermost: type `private` with `display_recipient`
    exactly the bot and the person (a group has more; `hydrate_recipient_info`
    in `zerver/lib/message_cache.py`): its sorted ids must equal the sorted
    pair, one rule that refuses a group, a repeated id and a missing one alike
    (`routing._participants`). Then: sent by the person, empty `subject`,
    `is_me_message` false, no `submessages` (widgets), no edit or move fields.
    Zulip has no file or forward fields: uploads are links under
    `/user_uploads/` (the upload example in `zerver/openapi/zulip.yaml`), and the
    quote and forward actions insert a `quote` block (`fenced_code.py`). A
    message containing either is refused, even if typed (fail closed). Both
    are looked for in the text as Zulip's Markdown reads it
    (`routing.as_zulip_reads`, change 16), while Core gets the text as typed.
    Zulip's `FENCE_RE` starts at a line's first character; an indented quote
    fence is refused too (fail closed).
12. Controls need no leading space. Zulip's web app handles only `/ping`, `/day`,
    `/light`, `/night` and `/dark` itself and sends other text starting with `/`
    as a message (`web/src/zcommand.ts`); Mattermost runs `/` commands itself.
13. Replies use the fence language `text`. A fence without a language takes the
    organization's default code block language (`check_for_new_fence` in
    `zerver/lib/markdown/fenced_code.py`, lines 274-275). That setting is a free
    string (`property_types` in `zerver/models/realms.py`), so it could name
    `quote`, `spoiler` or `math`, and a quote block renders its Markdown;
    whether the settings page offers those was not checked. A block closes only
    at a line equal to its fence (same file, line 210), as change 16 normalizes
    it.
14. The local limit is 10,000 code points, Zulip's default `MAX_MESSAGE_LENGTH`
    (`zproject/default_settings.py`), over which `normalize_body`
    (`zerver/lib/message.py`) truncates. A longer reply is refused.
15. A send is refused with any 4xx and otherwise uncertain, as in Mattermost; the
    answer is checked only for the new message's id
    (https://zulip.com/api/send-message). Requests are form-encoded, as every
    documented curl example sends them.
16. Zulip's Markdown changes the text before it looks for fences: it registers
    Python-Markdown's `NormalizeWhitespace` (priority 30) ahead of its
    fenced-code preprocessor (25) (`build_preprocessors` in
    `zerver/lib/markdown/__init__.py`), which deletes U+0002 and U+0003, turns
    CR and CR LF into LF and expands tabs (`markdown/preprocessors.py` in
    https://github.com/Python-Markdown/markdown); Zulip's own `get_unused_fence`
    (`fenced_code.py`) normalizes first for the same reason. So a reply line of
    single backticks separated by U+0002 would become a closing fence (review
    finding, 2026-12-06). Replies first turn CR LF and CR into LF, as Zulip
    would show them, before the fence is chosen and the length checked (second
    review, 2026-12-07): Core splits an answer every 3,500 characters, so a part
    can end between CR and LF, and stops at the first part not delivered
    (`branespace/app/services/governance/remote_channels/worker.py` lines 493
    and 511-512), so refusing CR would lose the rest of such an answer. Every
    other control character but tab is refused (U+007F, U+0085 and U+2028 pass
    and break no line: Python-Markdown splits only at LF). Approval reviews
    never hold one: Core escapes their values to printable ASCII
    (`branespace/app/services/governance/remote_channels/computer_presenter.py`
    lines 195 and 204-206, `_quoted` in
    `branespace/app/services/agents/tools/authority/operation_review.py` lines
    259-270). Incoming quote and upload checks read the normalized text. Core's
    send contract refuses only NUL
    (`branespace/kernel/domain/governance/channel_contracts.py` lines 216-218),
    and Zulip stores content as sent, refusing only NUL (`normalize_body` in
    `zerver/lib/message.py`). `tests/test_routing.py` models the normalization
    (`zulip_lines`) and checks that no accepted reply among 4,000 random mixes
    of backticks, tildes, spaces, tabs, line breaks, U+0002, U+0003 and CR ends
    its block early.
17. The README's key block runs in a subshell, not a brace group (2026-12-09,
    found by the channel.lark review and checked there on a pty): after
    Control-C while `branespace connections onboard` runs, zsh skips the rest
    of a brace group, its `unset` included, so the key stayed in an unexported
    shell variable until the terminal closed. A subshell's variables end with
    it however the block ends. `tests/test_setup_block.py` presses Control-C
    in bash and zsh while a stand-in onboarding waits.

## Scope choices (proposed 2026-12-06, awaiting owner confirmation)

These are this build's judgment calls, not owner decisions:

- Direct messages only, matching the Mattermost scope (one bot's direct
  message with one person; channels, group messages and threads refused):
  Zulip channels, topics and mentions are not mapped.
- Owner-only pairing (change 9). The alternative is to list recent direct
  message partners by registering a queue with `fetch_event_types`
  `recent_private_conversations` and deleting it at once.
- Ownership is checked when pairing and when listening starts, not on each send
  or during listening; administrators can read the conversation through the
  bot's `zuliprc` regardless.
- Refusing any message with a quote block or an upload link, even typed ones;
  forwarded text pasted without a quote block cannot be told apart.
- Zulip 7.0 or later only; the 10,000-character cap even where a server allows
  more, so approval reviews over about 9,890 characters cannot be delivered.
- The repeats (after 1, 2 and 4 seconds) cover short outages only: a server
  that refuses connections for longer than about seven seconds, or lets them
  time out three times (about 22 seconds), pauses the route.
- Every direct message the bot receives, from anyone in the organization, and
  every reply wakes a read that counts against the bot's API rate limit (200 a
  minute by default; `zerver/lib/rest.py`), so a flood can bring a 429, which
  ends intake. Waiting a 429 out would be a repeat after a refusal, which
  ADR-170 does not allow; the README discloses it instead.
- Messages must be timed no earlier than the moment listening started (one sent
  in that same second is dropped) and at most 100 seconds old (Core rechecks
  120).
- The User-Agent `Branespace-Zulip-Channel/0.1` names the plugin release, as
  https://zulip.com/api/http-headers advises.

## Core and template problems noted (facts, with proposals)

- Core's `.github/SECURITY.md` (lines 168-215) describes the WhatsApp, Slack,
  Telegram, Signal, Teams and Google Chat channel plugins only; Zulip,
  Mattermost and Discord have no entry. Proposal: add one covering outbound
  HTTPS to the user-named server, Generic-bot and owner checks, literal replies
  and the bounded repeats.
- Channel setup calls receive no connection, so setup cannot check the address,
  email or key, and a wrong one surfaces only as a reasonless failure in Choose a
  conversation. Proposal: a bounded, content-free reason code.
- Core's status texts say "on your Mac" whatever the system
  (`branespace/app/services/governance/remote_channels/worker.py` lines 481,
  482, 491 and 498).
- The Mattermost, Telegram and Discord transports return a 200 body cut short
  as whole: `response.read(MAX_RESPONSE_BYTES + 1)` in
  `channel.mattermost/mattermost_channel/rest_api.py` line 59,
  `channel.telegram/telegram_channel/bot_api.py` line 61 and
  `channel.discord/discord_channel/rest.py` line 91, with no check of
  `response.length`. A cut JSON body rarely parses, so the practical risk is
  small.
- The Mattermost template's `outgoing_message`
  (`channel.mattermost/mattermost_channel/routing.py` line 270) refuses only
  NUL. Whether Mattermost's Markdown drops or turns control characters into
  line breaks before it finds fences, as Zulip's does (change 16), was not
  checked.

## Verification

```sh
PYTHONPATH=/path/to/branespace:. python3.14 -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

Simulate an OS for the opener or setup only with `tests.support.on`, which sets
the `_system` seam of both copies. Tests use in-process fakes; none may contact a
Zulip server, use a real key or open a real page. `tests/test_setup_block.py`
runs the README's `sh` blocks against a stand-in `branespace` and follows the key
block's steps on a pty that behaves like a terminal (bracketed-paste markers only
while the shell has turned that mode on, Return as CR) in bash, zsh and zsh
without bracketed paste, with and without the block's final line break, and
presses Control-C while a stand-in onboarding waits. Each step waits for a quiet
screen and the state it needs; the key is pasted only once the block's prompt
ends the screen and `read -s` waits. Keep the parentheses (see change 17), the
loop that skips empty lines and the README's order of steps: paste the block,
press Return, paste the key when asked, press Return. A test pins those steps in
the paragraph before the block, and why the key waits for the question in the one
after it. Live checks are manual, on the user's own organization and bot. Report
exactly what was and was not run.

Mutation check: deleting or inverting any one rule must fail a test. Two
deletions survive because they change nothing, not because a test is missing:

- `self._pending.clear()` in `EventQueue.stop()`: `take()` checks `_stopped`
  before `_pending` and raises `session_closed`, so the clear only frees memory.
- `context.minimum_version = ssl.TLSVersion.TLSv1_2` in `api._opener`: Python
  3.14's `ssl.create_default_context()` already sets TLS 1.2 as the minimum.
  The line stays in case a future default is lower.

Rounding `live_at` up to a whole second would survive too (change 8), which is
why it is gone.
