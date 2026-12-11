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
the package renamed and the console address as the opened URL. The suite has run
on macOS (bash 3.2, zsh 5.9) and an offline Linux container (bash 5.2, no zsh);
Windows has not been run.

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
- Secret block, 2026-12-10 (from that day's review of the pasted setup blocks
  in the skills and integrations): it opens with two more lines, and the README
  explains them. `set +x +a; unset LARK_APP_SECRET`: with `xtrace` on, the
  loop's test, the `[ -n ... ]` guard and the `printf` line were traced with
  the secret, and with `allexport` on, or with the name already exported (as
  the `env:` reference asks), `branespace` received the secret in its
  environment (bash 3.2 and zsh 5.9). `set +m; trap '' TSTP; trap - DEBUG`:
  Control-Z at the hidden prompt stopped the subshell, and after `fg` it went
  on waiting in `read -rs` with the terminal echoing again, so a secret pasted
  then showed on the screen (measured on a pty with a fake secret in macOS's
  bash 3.2, zsh 5.9 with and without bracketed paste, and bash 5.2 in a Linux
  container). The trap alone fails in zsh with `POSIX_JOBS` (which `emulate sh`
  also sets): job control stays on in the subshell, and zsh refuses the trap
  ("can't trap SIGTSTP in interactive shells") and ends the block there, before
  the prompt appears, so a secret pasted next goes to the shell, on screen and
  into the history; hence `set +m` first. Without the whole line, `POSIX_JOBS`
  did no harm here and Control-Z did not stop the block: this block runs no
  outside command before the read, unlike the skills' blocks, where `read`
  fails once `mkdir` has run. `trap - DEBUG` drops a DEBUG trap that the
  subshell inherits with bash's `set -T` or `extdebug`. In bash 5.1 and 5.2
  (not 3.2 or 4.4) such a trap hands the terminal back to the user's shell
  after a block's second outside command: the prompt still appears, but the
  block is stopped in `read -rs`, and a secret pasted then goes to the shell as
  a command, on screen (measured here in bash 5.2.15 with two `/usr/bin/true`
  added before the prompt; the review measured 5.1.8, 5.2.15 and 5.2.26
  affected, 4.4.20 not, and one outside command harmless; the skills' blocks
  run `mkdir` and `chmod` there). This block runs none, and without the drop it
  still asked and passed the secret on in bash 5.2 and 3.2, so here
  `trap - DEBUG` is a safeguard, kept so that the line is the same in every
  pasted block and a command added before the prompt later stays safe. As
  removing it changes nothing on a pty, its pin is
  `test_the_secret_block_prompts_and_reads_hidden_in_a_subshell`, which fixes
  the block's first lines. `test_setup_block.py` now starts the shell with
  SIGINT and SIGTSTP at their defaults and unblocked (bash 3.2 and 5.2 hand a
  blocked SIGTSTP on, and Control-Z then never stops the block), turns
  bracketed paste off in its bash variant (bash 5.1 and later have it on; 3.2
  has none), pastes the block also in bash with each DEBUG trap and in zsh with
  `POSIX_JOBS`, once pressing Control-Z at the prompt and then typing `fg` and
  Return (refused since the next entry), and checks that neither "Stopped" nor
  "suspended" shows, the secret never shows and the stand-in gets it; another
  test runs the block under `set -x -a` with the name exported. Known limits,
  measured on this block with a fake secret: Control-Y (macOS's delayed
  suspend) at the prompt still ends the block (bash 3.2 and zsh 5.9), and so
  does bash's `TMOUT` when it expires (bash 3.2 and 5.2); nothing is sent, but
  a secret pasted after that goes to the shell, on screen and into the history.
  And in macOS's bash 3.2, once the user's shell has run any `trap` naming TSTP
  (even `trap - TSTP`), the block's `trap '' TSTP` has no effect: Control-Z at
  the prompt stops the block, and after `fg` the secret shows on the screen as
  it is pasted, though it is still sent once (found by the review, which found
  no `trap` form that overrides it in 3.2; measured here after `trap - TSTP`;
  bash 5.2 is not affected). A second paste of the block before the next entry
  ran such a `trap` in the user's shell; the next entry removes that trigger.
- Secret block, second review, 2026-12-10: the loop takes only a well-formed
  secret, and Control-Z works again once the loop ends. With `trap '' TSTP`
  still in force while `branespace connections onboard` ran, Control-Z there did
  nothing in bash and left zsh's subshell running at full processor use with its
  child a zombie (measured on channel.zulip's same-shaped block; here the tests
  that press Control-Z while the stand-in pauses fail without the line).
  `trap - TSTP` now follows the loop: Control-Z there suspends the block, `fg`
  resumes it, and the stand-in gets the secret once. The loop also took any line
  as the secret. `fg`, typed after a Control-Z that did nothing at the prompt,
  went to `branespace` as the secret, and the secret pasted next went to the
  shell; the block pasted again at the prompt gave `read` its `(` line, and its
  other lines then ran in the user's own shell, `set +m` and the traps included.
  Inside the loop the block now empties anything `routing.require_app_secret`
  refuses, anything but 16 to 128 ASCII letters, digits, `-` or `_`, so the loop
  asks again (with one exception, found by the third review: in bash with
  `shopt -s nocasematch` in a UTF-8 locale, the Kelvin sign U+212A and U+0130
  fold into the listed letters and pass; see the next entry): `fg` and each line
  of a second paste are refused, the user's shell keeps its job control, traps,
  `xtrace`, `allexport` and own value of the name, and the secret pasted next is
  the one sent. The characters are listed one by one rather than as ranges: in
  en_US.UTF-8, macOS's bash 3.2 let an accented e (U+00E9), a full-width A
  (U+FF21) and a sharp s (U+00DF) through `[^A-Za-z0-9]` (zsh 5.9, and bash 5.2
  in C.UTF-8, refused them). The bracket expression starts with `^` because zsh
  reads `!` as a history reference, and ends with `-` so that it is not a range.
  `read -rs LARK_APP_SECRET || { LARK_APP_SECRET=; break; }` empties what `read`
  returns at the end of input: with `|| break` alone, a secret pasted and ended
  with Control-D instead of Return (once in zsh; twice in bash, whose first
  Control-D only hands the line to `read`) went to `branespace`. The README now
  says at the step that Control-Z does nothing at the prompt and Control-C
  cancels, says that Control-D sends nothing even after a pasted secret, and
  explains the check and `trap - TSTP`. `test_setup_block.py` now types `fg` and
  Return after Control-Z at the prompt and expects the prompt again; pastes the
  block a second time at the prompt in every variant and compares the shell's
  `$-`, traps and value of the name before and after; ends at the prompt with
  Control-D, also after a pasted secret, or with Control-C, and expects no call;
  presses Control-Z while the stand-in, which then `exec`s Python and pauses for
  2 seconds, runs, expects "Stopped" or "suspended", types `fg` and expects one
  call with the secret; and, without a terminal, feeds wrong secrets, the
  block's own lines and a secret ending in U+00E9 under en_US.UTF-8, expecting
  one prompt per line and only the secret sent, and a secret without a final
  line break, expecting nothing. It writes each paste in pieces of at most 256
  bytes and reads the screen in between (the block is 905 bytes, near the 1,024
  a macOS pty queues as input), adds a bash variant with bracketed paste on
  where bash 4.4 or later runs, and, when a step never comes, kills the
  terminal's foreground process group before the shell, so that no busy zsh
  subshell is left behind.
- Secret block, third review, 2026-12-10: the block turns core dumps off and
  says when it made no connection, the README names a race in zsh after `fg`,
  and the second-paste test no longer depends on where the pieces of a paste
  fall. `ulimit -c 0` now ends the block's second line, so neither the subshell
  nor the programs it starts dump core: with `ulimit -c unlimited` in the user's
  shell, Control-\ while `branespace connections onboard` ran ended the
  subshell, which holds the secret, with a `core` file in the current folder
  that contained the secret (found by the review in the offline Linux container,
  whose kernel writes core files to the current folder under its default pattern
  `core`; without the command,
  `test_control_backslash_while_the_connection_is_created_leaves_no_core_file`
  fails there; not measured on macOS, which writes core files to /cores when it
  writes any). After `trap - TSTP`, `[ -n "$LARK_APP_SECRET" ] || printf '\nNo
  connection was made.\n'` says when the loop ended without a secret. At the end
  of the input (Control-D, also after a pasted secret), when bash's `TMOUT`
  ended the wait (`readonly TMOUT=900` is common on hardened servers) and after
  Control-Y, the block had ended without a word, and a secret pasted after that
  went to the shell, shown and kept in its history. That stays a known limit, as
  the words only say that the block has ended; after Control-Y they come too
  late, because macOS acts on Control-Y only when `read` takes the line, so the
  secret pasted on that line goes to the shell as the words appear (measured on
  channel.zulip's same-shaped block in bash 3.2 and zsh 5.9). In zsh 5.9, `fg`
  after Control-Z while `branespace` runs now and then does not bring the prompt
  back: `fg` continues the subshell and its stopped child with one signal to
  their group, and a subshell that handles that before its child takes the child
  for stopped and spins at full processor use without reaping it, until
  Control-C (zsh's race, with or without the block's traps; the sibling session
  for skill.todoist confirmed it in 600 runs). On channel.zulip's same-shaped
  block, resuming the subshell alone before `fg` reproduced it 3 times out of 3:
  the stand-in finished, printed its output and got the key once, the subshell
  ran at 99% with its child a zombie, and Control-C ended it, brought the prompt
  back and left the shell's own value of the name unset. The README now says so,
  and to check with `branespace connections list --home "$BRANESPACE_DEV_HOME"`
  before pasting the block again; this is apart from the previous entry's hang,
  which `trap '' TSTP` left in force caused every time. The README also no
  longer says that the check takes only what the plugin accepts: under bash's
  `shopt -s nocasematch` in a UTF-8 locale, U+212A and U+0130 fold into the
  listed letters and pass the check (measured in bash 3.2 under en_US.UTF-8 and
  bash 5.2 under C.UTF-8; zsh refused them), and `routing.require_app_secret`
  refuses such a secret before anything is sent to Lark or Feishu. The
  second-paste test counted the prompts on a screen where the terminal also
  echoed the part of the second paste that arrived while the block was between
  two reads, so where the 256-byte pieces fell decided the count: the review's
  whitespace-only edit, 14 bytes fewer before offset 512, put a real prompt
  right before an echoed `'` and failed 4 of 6 variants. The helper now sends
  each piece of a second paste only once the block asks again, so that nothing
  of it is echoed and each line shows the prompt once; the test passes on that
  edit. Keeping only the pattern's lookbehind, `(?<!')`, would not do either: an
  echoed piece that ends with one of the block's many `'` right before a real
  prompt would hide that prompt the same way (reasoned, not measured).
  `test_setup_block.py` now also makes the stand-in that pauses ignore Control-Z
  and wait until `fg` resumes the job (at most 10 seconds), as skill.todoist's
  `_waiting_stand_in` does, so that only the block's shell stops, the race
  cannot occur, and without `trap - TSTP` nothing stops; where
  /proc/sys/kernel/core_pattern is `core`, allows core dumps in the shell, goes
  to a new folder, has `sh` quit there with SIGQUIT and sets its `core` aside as
  `sh.core`, which shows that a core file can be written there, then presses
  Control-\ while the stand-in pauses and expects no other file in that folder,
  no "core dumped" on the screen and no file in the home folder that holds the
  secret but the stand-in's record of what it read; lets bash's `TMOUT` (3
  seconds) end the wait and expects the words once and no call; expects them
  after Control-D and not after Control-C; pins the new line; and adds a secret
  with an arrow key's `ESC [ D` to the wrong values. Without `ulimit -c 0`, the
  block's shell and the stand-in both dumped core in that folder at once, and
  the kernel, which removes `core` and creates it anew exclusively, at times let
  one of the two dumps fail: in the first container run of the test with the
  control's `core` left in place, as the review's fix, taken from a sibling
  plugin of this batch, has it, bash with `extdebug` passed, as the screen did
  not say "core dumped" and no file held the secret (channel.zulip's copy passed
  the same way with `set -T`, where bash said "Quit" alone and a probe found the
  `core` left was the stand-in's, which never holds the secret), and a sibling
  plugin's builder saw that version pass without `ulimit -c 0` in 3 of 12
  container runs (its first such test passed for another reason: its folder held
  a folder named `core`, which the kernel does not replace). So the stand-in now
  never dumps core (the fake starts with `ulimit -c 0`, for itself and what it
  runs, not for the block's shell), and the test also requires the folder to
  hold no `core` at all, whatever the screen says. Without `ulimit -c 0` the
  test fails in all four bash variants in 5 container runs out of 5 (20 of 20,
  each on "core dumped"); with it, it passes 20 of 20. A test now also keeps the
  block at most 1,024 bytes with its final line break (it is 984): without
  bracketed paste, bash 3.2 on macOS at times garbled a pasted block past its
  1,024th byte (this batch's review: padded blocks of up to 1,040 bytes were
  never garbled in 96 runs, but 3 of 36 were at 1,064 bytes and 15 of 36 at
  1,200); should the block grow past it, shorten wording, never a protective
  line. When a step never comes, the helper ends the terminal's foreground group
  only if it is neither 0 nor 1 nor the runner's own, so a closed terminal, for
  which `tcgetpgrp` returns 0, never takes the runner down.
- Secret block, fourth review, 2026-12-10 (from that day's third review and a
  sibling session's review): the line that says no connection was made comes
  last, the README says that the block is for bash and zsh and what to do after
  `TMOUT` with a secret pasted and after `bg`, and the tests count the words
  only where the block printed them. Where the change in the bullet above put
  it, after `trap - TSTP` and before the onboarding line, that line left a block
  that sent nothing with the status of the failed
  `[ -n "$LARK_APP_SECRET" ] && ...` list, 1, so a user's shell with `set -e`
  closed as the block ended (on a pty in bash 3.2 and zsh 5.9 with bracketed
  paste, after Control-D at the question, the shell exited with status 1). Now
  last in the block, right before its closing parenthesis, it ends a block that
  sent nothing with status 0, and the prompt came back. The block keeps its 984
  bytes. When `branespace` itself fails, a shell with `set -e` still closes, as
  after any failing command, since the block then ends with `branespace`'s
  status (measured the same way with a stand-in that exits with 1); that stays a
  known limit. Without `set -e`, the block now ends with status 0 even then, as
  the last line's test succeeds, where it used to end with `branespace`'s
  status; `branespace`'s own output still says what happened (without a
  terminal, with a stand-in that exits with 3: status 0 in bash 3.2 and zsh 5.9,
  3 with `-e`). An `if [ -n ... ]; then ... else printf ...; fi` in place of the
  two `[ -n ... ]` lines would keep that status too and is 14 to 16 bytes
  shorter (without a terminal: 0 without a key, 3 when the stand-in exits with
  3, with or without `-e`), but changes the guard's form, so it is left for the
  owner to choose.
  `test_without_a_secret_the_block_ends_with_status_0_under_set_eu` runs each
  ending without Return under `-eu`, without the BRANESPACE_ variables, and
  expects status 0 and nothing on standard error, and the pin expects the line
  last; with the line put back before the onboarding line, every run of that
  test failed on status 1 (6 on macOS, in bash 3.2 and zsh 5.9; 3 in the
  container, in bash 5.2), and so did the pin. When bash's `TMOUT` ends the wait
  and the secret is pasted after that, it lands on the shell's command line, not
  yet run: the README now says to press Control-U to erase it, without Return,
  then paste the block again. The review measured that in bash 3.2 and 5.2; its
  probe, run here on the final block, found the secret neither in the history
  nor on the screen after Control-U, and the block pasted again sent it once, in
  bash 3.2 on macOS and in bash 5.2 with and without bracketed paste in the
  container. That the secret reaches the command line at all stays a known limit
  (third review). The README also says to use bash or zsh only: in ksh93,
  `read -s` saves the line to the history, and the terminal, or the shell's line
  editor, shows it as it is typed (macOS's /bin/ksh, 93u+ 2012-08-01: on a pty,
  the secret showed as pasted and reached the history file in 2 runs out of 2
  with emacs editing on and in 1 run without a line editor, and was sent); a
  test pins the sentence. In dash, which has no `read -s`, `read -rs` failed,
  and the block said that no connection was made and sent nothing. The pty tests
  that expect the words, or their absence, now count them only as a line of
  their own after the block's first question (`said_nothing_was_made`), as the
  pasted block shows them too, inside its `printf`, so that a plain search, as
  in a sibling plugin's Control-D check, could never fail. With the line's
  `printf` replaced by `:`, which keeps the words in the pasted block, a plain
  search of the screen still found them after Control-D in bash 3.2 and in zsh
  5.9 with and without bracketed paste, where the helper found none; the earlier
  check, bounded by line breaks, had not matched the pasted block either. In
  mutation runs on macOS and in the container, dropping the line, or keeping it
  with `:` for `printf`, failed every run of the Control-D test that pressed
  Control-D (bash and, on macOS, zsh with bracketed paste, with and without a
  secret pasted), the TMOUT test (bash 3.2; bash 5.2 with and without bracketed
  paste), the loop test's two endings without Return, every run of the `-eu`
  test, and the pin. The stand-in now first records the core-dump limit it
  inherited (`ulimit -c`, the soft one), and
  `test_programs_the_block_starts_inherit_no_core_dumps`, after the third
  review's prototype, follows the steps in every variant after
  `ulimit -c unlimited` in the user's shell, which the shell records, and
  expects the stand-in to find `0`: unlike the Control-\ test, it runs on any
  system. Without `ulimit -c 0`, or with `trap 'exit 1' QUIT` in its place,
  which spares only the block's own shell, it failed in every variant, the
  stand-in finding `unlimited`: the six on macOS and the four bash variants in
  the container. There the Control-\ test failed too without `ulimit -c 0` (on
  "core dumped") but passed with the QUIT trap, as the block's shell then quits
  without a core dump and the stand-in dumps none. The offline Linux container,
  here and in the bullet above, runs on Docker Desktop, whose Linux virtual
  machine sets /proc/sys/kernel/core_pattern to `core`, the kernel's default, so
  that core files go to the current folder; the Control-\ test runs only where
  the pattern is `core` and core_uses_pid is 0. In zsh, `ulimit -c 0` lowers
  only the soft limit, where bash and sh lower the hard one too: after
  `ulimit -c unlimited; ulimit -c 0`, zsh 5.9 reported a hard limit of
  `unlimited`, and `sh -c 'ulimit -c unlimited'` run from it raised its own
  limit again, which bash 3.2 refused. The block stays as it is, as Core's
  `branespace` raises no core limit: Core's `branespace` package has no
  `RLIMIT_CORE`, `setrlimit` or `prlimit` (searched at 7005fb0c1, 2026-12-10),
  so it keeps the 0 it inherits. The README's race paragraph now also says that
  after `bg` instead of `fg` the prompt comes back, but `jobs` may still show
  the block running once `branespace` has finished, and that `kill %1` ends it:
  in zsh 5.9 on macOS, resuming the subshell alone before `bg`, the race's
  order, left it at 98 to 100% with its child a zombie once the stand-in had
  finished and got the secret once; `jobs` showed it as running, and `kill %1`
  ended it and left nothing of its process group, 3 times out of 3 (and 3 of 3
  with channel.zulip's block); in the usual order nothing was left and `jobs`
  showed nothing. `trap - DEBUG` stays pinned only: in bash 3.2, a DEBUG trap
  passed on with `set -T` never saw the secret through `$_`, even with
  `trap - DEBUG` taken out. On a pty, a trap that appended `$_` to a file wrote
  28 entries with a secret and 24 after Control-D, none with the secret, in 2
  runs each, and no file in the home folder held the secret but the stand-in's
  record of what it read; without a terminal, bash 3.2 and 5.2 showed the same.
  `$_` is the previous command's last argument: in these runs an option such as
  `+m`, a name, the question, `\n`, `0`, `TSTP`, `break`, `]` or the user's own
  trap's `DEBUG`, never the secret; the one command whose last argument is the
  secret, the `printf` before `|`, runs in a child that ends right after it. So
  no test of it was added.
- Secret block, fifth review, 2026-12-11 (from the fourth review of 2026-12-10
  and a sibling session's review): after bash's `TMOUT` with the secret pasted
  before Return, the README says to press Control-C, not Control-U, and the two
  core-dump tests run only where the hard core-dump limit is unlimited.
  Control-U, which the bullet above advised, erases the line into readline's
  kill ring, from which Control-Y brings the secret back, even prompts later,
  and Return then runs it into the history, as the fourth review found in bash
  3.2 and 5.2; Control-C drops the line and leaves the kill ring as it was. The
  README's sentence now covers only the `TMOUT` case and a secret pasted before
  Return, which alone is left on the command line (after Control-D the secret
  was read and discarded, and the prompt is empty), and says that the secret is
  shown there, to press Control-C, not Return, to drop it, then to paste the
  block again, and why not Control-U; a test pins the sentence. The review's
  probes, one of them copied to try Control-C too, run here on the final block
  in bash 3.2 on macOS and in bash 5.2 with and without bracketed paste in the
  container, showed the secret on the command line once `TMOUT` had ended the
  wait; after Control-U, Control-Y brought it back, and Return then ran it as a
  command (`command not found`) and kept it in the history; after Control-C,
  Control-Y brought nothing back, and the history held no secret. With the block
  pasted again after Control-C, the secret pasted at its question and Return,
  the connection was made once, and Control-Y at a later prompt brought nothing
  back, where after Control-U it brought the first secret back (bash 3.2 on
  macOS, bash 5.2 with bracketed paste in the container). That the secret
  reaches the command line at all, shown, stays a known limit (third review), as
  does the kill ring for a user who erases it with Control-U anyway.
  `test_programs_the_block_starts_inherit_no_core_dumps` and
  `test_control_backslash_while_the_connection_is_created_leaves_no_core_file`
  now run only where
  `resource.getrlimit(resource.RLIMIT_CORE)[1] == resource.RLIM_INFINITY`: under
  a lower hard limit, such as the `* hard core 0` of CIS-hardened hosts, the
  user's shell cannot allow core dumps, and both failed on the unchanged block,
  since its `ulimit -c unlimited` failed: with the runner's hard limit at 0 (the
  fourth review's hardlimit.sh), the inherit test in all six variants on macOS;
  in the container started with `--ulimit core=0:0`, both tests in the four bash
  variants, the Control-\ test because its control left no `sh.core`. Both are
  now skipped there. Where the hard limit is unlimited, as on macOS and in the
  container by default, both still run: without `ulimit -c 0` in the block, the
  inherit test still failed in every variant (six on macOS, four in the
  container), and the Control-\ test in the container's four bash variants. So
  the inherit test, which the bullet above said runs on any system, needs that
  hard limit, though no particular core_pattern. As the sibling session's review
  asked, the README's account of the block without `set +m` was checked again in
  zsh 5.9 with `POSIX_JOBS`, with and without bracketed paste: `trap '' TSTP`
  was refused ("can't trap SIGTSTP in interactive shells") and the block ended
  before its question, sending nothing, where the block as it is asked; the
  README stays as it is. The test file's comment on the block's pinned lines now
  puts the onboarding call before the words that no connection was made, as the
  block does.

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
