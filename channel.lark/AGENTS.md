# AGENTS.md - Lark channel

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-170 and its 2026-09-28 amendment and
   clarifications.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The Mattermost channel plugin was its template, not authority; the
   official Lark SDKs are documentation, never code to vendor or run.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin, a Core-private module or a third-party SDK.
- Registration and import are inert: no network, credentials or listening.
- Core owns pairing, grants, routes, admission, approvals, canonical history,
  delivery records and the App Secret. Resolve the platform, App ID and secret
  only through `context.require_default_connection` for this plugin's own
  connection type; never store, log, return or place the secret in settings.
  It travels only in the JSON body of `api.TOKEN` and `api.ENDPOINT`; the
  tenant token only in the `Authorization` header of `api.BOT`, `api.APP` and
  `api.SEND`. Tokens are requested per use and never stored.
- HTTPS goes only to the platform origin in `routing.ORIGINS`, for the closed
  `api.CALLS` (fixed paths and queries, nothing variable), with TLS 1.2 or later,
  a verified certificate, no proxies, no redirects and no retries.
- A 200 answer shorter than its `Content-Length` is a transport failure
  (`lark_response_incomplete`); a 4xx answer cut short names no error code.
- The WebSocket goes only to the address the endpoint call returned, after
  `events.socket_endpoint` accepted it structurally: `wss`, port 443, a host under
  `routing.SOCKET_DOMAINS[platform]`, no userinfo, fragment, `%` or dot segments
  in the path, one decimal `service_id`. `websocket.connect` checks host and
  target again so nothing else reaches the request line.
- Pairing, listening and sending read `GET /open-apis/bot/v3/info` first: the
  bot must be enabled (`activate_status` 2). Pairing and listening read the app
  (`applications/me`): a custom app (`scene_type` 0) whose `creator_id` is the
  paired person. Listening requires the paired bot and creator, sending the
  paired bot. A connection whose platform or App ID differs from the route's is
  refused before any request.
- Start at the live tail and never reconnect: one endpoint request and one
  socket per listen. Messages created before `live_at` or more than
  `routing.MAX_AGE_SECONDS` old are dropped. Loss, silence beyond two ping
  intervals plus `events.GRACE_SECONDS`, a protocol violation, a refused start
  or one not finished within `provider._START_SECONDS` ends intake. One
  connection per app per process (`events.claim`).
- Once `provider._start` notices that Core revoked or that the start deadline
  passed, the start thread starts no new request: `provider._open` calls
  `LongConnection.require_open()` before each of its four requests (token,
  bot, app, endpoint), and `LongConnection.start` checks again before and
  after connecting. `_start` notices by polling `active()` every 0.25 seconds
  on the invocation's own thread, since Core refuses scoped callbacks from any
  other (`connection_context/queries.py` lines 161 and 175), so a request can
  still start up to 0.25 seconds after revocation (second review, 2026-12-09).
  The request under way finishes; its answer is dropped.
- Acknowledge every whole event read, admitted or not, and an admitted one only
  after `receiver.offer` returned. Card callbacks and parts are not answered,
  as in the Go SDK.
- Admission is one rule per field on `im.message.receive_v1`: schema 2.0, this
  App ID, sender type `user` with the paired `open_id`, `chat_type` `p2p`,
  `message_type` `text`, no mentions, no `root_id`, `parent_id` or `thread_id`
  (absent, null and empty all mean none), strict JSON content holding only
  `text`, at most 16,384 bytes after trimming, no NUL, not starting with
  `[Branespace]`. The external id is the `message_id`.
- Replies are one rich-text (`post`) message holding one `code_block` without a
  language; every C0 control but tab and line feed, DEL and C1 controls are
  refused; the whole request body is at most `routing.MAX_BODY_BYTES`, refused,
  never truncated. One `POST`; `provider.REFUSED` codes with HTTP 400 fail;
  everything else is `outcome_unknown`; nothing is ever resent.
- Inspection never listens, reads chats or sends, and offers only the app's
  creator; self direction lists no one.
- Setup is fixed guidance whose two actions open a fixed console address; it
  receives no credentials.
- Files are printable ASCII with LF endings, at most 1,000 lines each, and no
  directory holds more than 15 entries. Record each change here with evidence.

## Platforms

Written for macOS, Linux and Windows; the transport is standard-library Python
and does not depend on the operating system. Only the setup buttons do:
`native_open.py` and `native_process.py` are byte-identical copies of
channel.mattermost's (SHA-256 28aa7e87... and 48fbe908...), and their tests
(`tests/support.py`, `test_environment.py`, `test_native_open.py`,
`test_native_process.py`, `test_native_process_windows.py`) are its copies with
the package renamed and the console address as the opened URL. The suite runs on
macOS; Linux and Windows have not been run.

## Changes from the Mattermost template, with evidence

Vendor pages were read on 2026-12-06; SDK sources are larksuite/oapi-sdk-go at
096eb92a220ce1a42a4c558887f2024a4889abf0 (`ws/`) and larksuite/oapi-sdk-python
at 2bff3fbf434a9b6514fc882f7e4bc36ade355bcf (`lark_oapi/ws/`), read as text.

- Two platforms, one connection type. Lark and Feishu are separate platforms
  with separate consoles, origins and long-connection hosts, so the connection
  names `platform` (`lark` or `feishu`) and every call and socket is pinned to
  that platform. Long-connection hosts are pinned by domain, not by name:
  public SDK issues (oapi-sdk-python#169, oapi-sdk-java#176) show
  `msg-frontier.feishu.cn` for Feishu, and other projects' public reports
  (NousResearch/hermes-agent#161185, xnetsc/nullclaw PR #48, read 2026-12-09)
  show `msg-frontier-sg.larksuite.com` for Lark. Other hosts are unverified, so
  any host under the platform's domain is accepted and anything else fails
  closed.
- Credentials: an App ID and App Secret instead of a bot token. The secret is
  sent only in the two bodies that need it: the tenant token request
  (tenant_access_token_internal page) and the long-connection endpoint request,
  whose body `{"AppID","AppSecret"}` and `locale: zh` header come from
  `client_transport.go` (`fetchEndpoint`) and `model.go`.
- Transport: Lark's long connection instead of Mattermost's WebSocket API. It
  carries binary protobuf frames (`pbbp2.pb.go`; the schema is in `frames.py`),
  so `websocket.py` gained binary messages and drops text ones (the Go SDK warns
  and continues on them, `receiveMessageLoop`), and `frames.py` is a hand-written
  proto2 codec tested against hand-built frames, including the Go SDK's exact
  ping layout (`MarshalToSizedBuffer` always writes fields 6, 7 and 9).
- Liveness follows the Go SDK: a ping control frame at once and every
  `PingInterval` (`pingLoop`), a pong may carry a new `ClientConfig`
  (`handleControlFrame`), and silence beyond `2 * PingInterval + 5 s` is loss
  (`pongWait`, `setReadDeadline`). The interval is clamped to 10..120 seconds so
  the worst case stays at 245 seconds, plus a 0.25-second read or a 10-second
  write timeout when a frame cannot be written. Mattermost's own WebSocket ping/pong is
  replaced by this; server WebSocket pings are still answered.
- Acknowledgement: Lark pushes again any event not handled within 3 seconds
  (use-websocket page) and orders some events behind unacknowledged ones (event
  overview page). The plugin answers each whole event with its own frame plus
  `biz_rt` and the payload `{"code":200,"headers":null,"data":null}`
  (`writeEventResponse`, `Response` in `model.go`), after `offer` for an
  admitted message and at once for a refused one, so nothing blocks or repeats.
  Split events are joined by `message_id` for 5 seconds (`combine`); at most 16
  parts, 4 pending events and 1 MiB per event.
- Header names may repeat. Both SDKs accept that and read a string header's
  first value (`Headers.GetString` in `ws/model.go`, `_get_by_key` in
  `lark_oapi/ws/client.py`), so `frames.decode` accepts repeats and
  `Frame.header` returns the first. Go reads `sum` and `seq` with `GetInt`,
  which skips values that are not integers, so a frame such as `sum=x, sum=2`,
  which Go joins, ends intake here: it fails closed. The first build refused
  them, which ended intake on frames the SDKs take (review 2026-12-09); no
  safety reason to differ was found, since headers only route a frame and the
  event is checked field by field. The ack echoes every header, repeats
  included, and replaces any `biz_rt` with its own where the SDKs append one.
- No reconnect. The SDKs reconnect (`ReconnectCount`, `ReconnectInterval`); the
  plugin does not, because ADR-170 ends intake on loss and Lark's protocol has
  no announced refresh that would allow a handover.
- Live tail: Lark re-pushes undelivered events for up to about 7.1 hours (event
  overview page), so `live_at` and the 100-second age rule, not the transport,
  keep old messages out. The `message_id` is the external id; Lark advises
  `event_id` for event uniqueness, but each message has one receive event and
  Core deduplicates by external id.
- Pairing offers the app's creator. `GET /open-apis/im/v1/chats` leaves out
  one-to-one chats (chat list page), and inspection may not listen, so the
  template's approach (Mattermost and Zulip offer the bot's owner, Discord the
  application's owner) maps to `creator_id` from the application v6 get API
  with `me` (get-2 page). Of its two allowed scopes,
  `application:application:self_manage` ("Manage app's own resources" in the
  English API pages) is requested; `admin:app.info:readonly` covers every app
  in the tenant (`underauditlist`), so self_manage is the smallest scope that
  names the creator. Of the 775 server API pages in Lark's documentation
  indexes (`https://open.larksuite.com/llms-docs/zh-CN/llms-*.txt`, each page
  read in English on 2026-12-09; four did not load: an app admin's management
  scope, two app-store payment queries and a historic user search; the second
  review read them in a browser and none accepts it, nor does any other of the
  2,137 pages in the 30 indexes), five accept self_manage, all reads: get-2,
  the app version get and list, `contacts_range_suggest`, and
  `check_white_black_list`, a POST that only queries. The label shows the
  app's name and the creator's `open_id`; a person's name would need a
  contacts scope.
- Scopes, least privilege: `im:message.p2p_msg:readonly` (the narrowest of six
  scopes that allow `im.message.receive_v1`, receive page) and
  `im:message:send_as_bot` (the narrowest of three for sending, create page).
- Admission: Lark's `content` is a JSON string, parsed strictly. Mentions,
  replies (`root_id`, `parent_id`) and thread messages (`thread_id`) are refused,
  as Mattermost refuses replies and Zulip refuses quotes. `create_time` is
  milliseconds as decimal text (receive page), so Zulip's whole-second caveat
  does not apply.
- Replies: Lark's `text` type parses `<at>` tags, styles and links with no
  escape (create_json page), so replies use a `post` with one `code_block` and
  no language ("plain text" per the same page). The block is JSON, not a fence,
  so no content can close it. How Lark's apps show the block is unverified, and
  the README says replies "should" show as typed. How they render control
  characters is not documented, so all are refused but tab and line feed (the
  Zulip review lesson). Rich-text request bodies over 30 KB are refused by Lark
  (230025), so the body is capped at 30,000 bytes.
- Outcomes: the create page documents 25 HTTP 400 codes. The 23 in
  `provider.REFUSED` mean the message was refused and fail. 230049 ("The
  message is being sent") and 232009 ("Your request specifies a chat which has
  already been dissolved", a group-chat code) stay `outcome_unknown`, as does
  any other answer (catch-all), including the per-app limit's HTTP 429 with
  code 99991400 (frequency control page, read 2026-12-09). Nothing is resent.
- Setup: two fixed actions open the Lark or Feishu developer console. The
  console saves long-connection mode only while a connection is open
  (use-websocket page), so the guidance orders pairing and listening before the
  event setting.
- Tests: `tests/test_frames.py` (codec), `tests/test_events.py` (WebSocket client
  on a real socket pair and the session on a fake socket), and the README's
  blocks against a stand-in `branespace` (`test_setup_block.py`). The secret
  block follows the batch lesson of 2026-12-07 (a loop that prompts visibly and
  ignores empty lines, and "paste the block, press Return, paste the secret only
  when asked", pinned in a test), with parentheses instead of braces since the
  2026-12-09 review: in zsh, Control-C while `branespace connections onboard`
  runs skips the rest of a brace group, its `unset` included, and the secret
  stayed in the shell; a subshell takes it along however it ends. It is pasted
  with skill.activecampaign's `_paste_on_a_pty` (bracketed-paste markers only
  while the shell has the mode on, Return as CR) into bash 3.2, zsh with
  bracketed paste and zsh without it, with and without its final line break. The
  secret is pasted only once the prompt ends the screen and the tty reads with
  ICANON on and ECHO off (or Control-D is pressed instead), Control-C is pressed
  while the stand-in waits in a third test, and the screen, HISTFILE, the
  stand-in's arguments and input and the shell's exit status are checked.

## Scope choices (proposed 2026-12-06, awaiting owner confirmation)

- Display name "Lark (Feishu)" as the brief proposed; the connection type is
  "Lark or Feishu App" with aliases `lark` and `feishu`.
- The app's creator is the only pairable person. A tenant where someone else
  created the app cannot pair until ownership changes; widening this would
  need a contacts scope or listening during inspection.
- `application:application:self_manage` is required for pairing and listening.
  Dropping it would leave pairing with no source of the person's id.
- No reconnect and no handover: a Lark-side maintenance close pauses the route.
  How often that happens is unknown; if it is frequent, a reviewed handover rule
  in Core (like Slack's announced refresh) would be needed.
- Forwarded single text messages are admitted if Lark presents them as plain
  text from the paired person (unverified whether a marker exists).
- The ping interval clamp (10..120 seconds) and the 30,000-byte body cap.

## Core and template problems noted (facts, with proposals)

- Already listed in the batch's pre-existing notes and not repeated here: the
  missing cut-short check in channel.mattermost `rest_api.py:59` (and Discord,
  Telegram), and channel.mattermost `routing.py:270` refusing only NUL.
- Core's `_ChannelReceiver.offer` checks a message and puts it on an in-memory
  queue of 128 (core-main
  `branespace/app/services/governance/remote_channels/commands.py:246-264`),
  and `close()` empties that queue (`:285-292`); Core handles a message only
  when it takes it. Lark needs an answer within 3 seconds, so the plugin
  acknowledges once `offer` returns, that is once the message is queued: a
  message still queued when Core pauses, stops or crashes is lost, and Lark
  does not push it again. The README says so ("queued"). This matches the "no
  replay" rule but is not written down. Proposal: state in ADR-170 that `offer`
  returning is the provider's only delivery signal, and that it is not durable.

## Verification

From this folder, with the Core snapshot on `PYTHONPATH`:

```sh
env PYTHONPATH=<core>:. BRANESPACE_CORE=<core> PYTHONDONTWRITEBYTECODE=1 \
  <core>/.venv/bin/python -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

Then `python3 .github/check_catalog.py` from the repository root. Mutation
checks run on scratch copies outside the repository; every safety rule listed
above has a test that fails when the rule is deleted or inverted. These guards
are deliberately redundant, so deleting one alone fails no test; keep them:

- The `port not in (None, 443)` check in `events.socket_endpoint`: the netloc
  comparison just before it already allows no port or `:443` only.
- `abandon()` in `provider._start`: `receive_text` calls `connection.close()`,
  the same method, in its `finally` on the same exit.
- `_MAX_BUFFER_BYTES` in `websocket._fill`: never reached, because
  `_next_frame` refuses frames over 1 MiB and `receive` takes whole frames
  before each read (see its comment). Its earlier value, 1 MiB + 16 bytes,
  ended intake on a full-size message whose read also held the next one.
