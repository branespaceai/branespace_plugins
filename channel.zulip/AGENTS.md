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
- The tests have run on macOS and in an offline Linux container (bash 5.2,
  no zsh). The plugin itself has not run on Linux, and Windows is covered only
  by injected doubles. Never describe either platform as tested.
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
18. The README's key block opens with two more lines (2026-12-10, from that
    day's review of the pasted setup blocks in the skills and integrations),
    and the README explains them. `set +x +a; unset ZULIP_BOT_API_KEY`: with
    `xtrace` on, the loop's test, the `[ -n ... ]` guard and the `printf` line
    were traced with the key, and with `allexport` on, or with the name already
    exported (as the `env:` reference asks), `branespace` received the key in
    its environment (bash 3.2 and zsh 5.9).
    `set +m; trap '' TSTP; trap - DEBUG`: Control-Z at the hidden prompt
    stopped the subshell, and after `fg` it went on waiting in `read -rs` with
    the terminal echoing again, so a key pasted then showed on the screen
    (measured on a pty with a fake key in macOS's bash 3.2, zsh 5.9 with and
    without bracketed paste, and bash 5.2 in a Linux container). The trap alone
    fails in zsh with `POSIX_JOBS` (which `emulate sh` also sets): job control
    stays on in the subshell, and zsh refuses the trap ("can't trap SIGTSTP in
    interactive shells") and ends the block there, before the question appears,
    so a key pasted next goes to the shell, on screen and into the history;
    hence `set +m` first. Without the whole line, `POSIX_JOBS` did no harm here
    and Control-Z did not stop the block: this block runs no outside command
    before the read, unlike the skills' blocks, where `read` fails once `mkdir`
    has run. `trap - DEBUG` drops a DEBUG trap that the subshell inherits with
    bash's `set -T` or `extdebug`. In bash 5.1 and 5.2 (not 3.2 or 4.4) such a
    trap hands the terminal back to the user's shell after a block's second
    outside command: the question still appears, but the block is stopped in
    `read -rs`, and a key pasted then goes to the shell as a command, on screen
    (measured here in bash 5.2.15 with two `/usr/bin/true` added before the
    prompt; the review measured 5.1.8, 5.2.15 and 5.2.26 affected, 4.4.20 not,
    and one outside command harmless; the skills' blocks run `mkdir` and
    `chmod` there). This block runs none, and without the drop it still asked
    and passed the key on in bash 5.2 and 3.2, so here `trap - DEBUG` is a
    safeguard, kept so that the line is the same in every pasted block and a
    command added before the prompt later stays safe. As removing it changes
    nothing on a pty, its pin is
    `test_the_key_block_is_a_whole_subshell_that_reads_in_a_loop`, which fixes
    the block's first lines. `tests/test_setup_block.py` now starts the shell
    with SIGINT and SIGTSTP at their defaults and unblocked (bash 3.2 and 5.2
    hand a blocked SIGTSTP on, and Control-Z then never stops the block), turns
    bracketed paste off in its bash variant (bash 5.1 and later have it on; 3.2
    has none), pastes the block also in bash with each DEBUG trap and in zsh
    with `POSIX_JOBS`, once pressing Control-Z at the prompt and then typing
    `fg` and Return (refused since change 19), and checks that neither
    "Stopped" nor "suspended" shows, the key never shows and the stand-in gets
    it; another test runs the block under `set -x -a` with the name exported.
    Known limits, measured on this block with a fake key: Control-Y (macOS's
    delayed suspend) at the prompt still ends the block (bash 3.2 and zsh 5.9),
    and so does bash's `TMOUT` when it expires (bash 3.2 and 5.2); nothing is
    sent, but a key pasted after that goes to the shell, on screen and into the
    history. And in macOS's bash 3.2, once the user's shell has run any `trap`
    naming TSTP (even `trap - TSTP`), the block's `trap '' TSTP` has no effect:
    Control-Z at the prompt stops the block, and after `fg` the key shows on
    the screen as it is pasted, though it is still sent once (found by the
    review, which found no `trap` form that overrides it in 3.2; measured here
    after `trap - TSTP`, after a trap that echoes and after `trap '' TSTP`;
    bash 5.2 is not affected). A second paste of the block before change 19 ran
    such a `trap` in the user's shell; change 19 removes that trigger.
19. The key block's loop takes only a well-formed key, and Control-Z works again
    once the loop ends (2026-12-10, from that day's review of change 18). With
    `trap '' TSTP` still in force while `branespace connections onboard` ran,
    Control-Z there did nothing in bash (3.2, and 5.2 in the container), and in
    zsh 5.9 it left the subshell running at full processor use with its child a
    zombie (measured with a stand-in that `exec`s Python and pauses for 2
    seconds; in the review's run it went on until Control-C). `trap - TSTP` now
    follows the loop: Control-Z there suspends the block, `fg` resumes it, and
    the stand-in gets the key once. The loop also took any line as the key.
    `fg`, typed after a Control-Z that did nothing at the prompt, went to
    `branespace` as the key, and the key pasted next went to the shell; the
    block pasted again at the prompt gave `read` its `(` line, and its other
    lines then ran in the user's own shell, `set +m` and the traps included.
    Inside the loop the block now empties anything `routing.require_api_key`
    refuses, anything but 32 ASCII letters or digits, so the loop asks again
    (with one exception, found by the review of this change: in bash with
    `shopt -s nocasematch` in a UTF-8 locale, the Kelvin sign U+212A and U+0130
    fold into the listed letters and pass; see change 20): `fg` and each line of
    a second paste are refused, the user's shell keeps its job control, traps,
    `xtrace`, `allexport` and own value of the name, and the key pasted next is
    the one sent. The characters are listed one by one rather than as ranges: in
    en_US.UTF-8, macOS's bash 3.2 let an accented e (U+00E9), a full-width A
    (U+FF21) and a sharp s (U+00DF) through `[^A-Za-z0-9]` (zsh 5.9, and bash
    5.2 in C.UTF-8, refused them). The bracket expression starts with `^`
    because zsh reads `!` as a history reference.
    `read -rs ZULIP_BOT_API_KEY || { ZULIP_BOT_API_KEY=; break; }` empties what
    `read` returns at the end of input: with `|| break` alone, a key pasted and
    ended with Control-D instead of Return (once in zsh; twice in bash, whose
    first Control-D only hands the line to `read`) went to `branespace`. The
    README now says at the step that Control-Z does nothing at the question and
    Control-C cancels, and explains the check and `trap - TSTP`.
    `tests/test_setup_block.py` now types `fg` and Return after Control-Z at the
    prompt and expects the question again; pastes the block a second time at the
    question in every variant and compares the shell's `$-`, traps and value of
    the name before and after; ends at the question with Control-D, also after a
    pasted key, or with Control-C, and expects no call; presses Control-Z while
    the stand-in pauses, expects "Stopped" or "suspended", types `fg` and
    expects one call with the key; and, without a terminal, feeds wrong keys,
    the block's own lines and a key ending in U+00E9 under en_US.UTF-8,
    expecting one prompt per line and only the key sent, and a key without a
    final line break, expecting nothing. It writes each paste in pieces of at
    most 256 bytes and reads the screen in between (the block is 939 bytes, near
    the 1,024 a macOS pty queues as input), adds a bash variant with bracketed
    paste on where bash 4.4 or later runs, and, when a step never comes, kills
    the terminal's foreground process group before the shell, so that no busy
    zsh subshell is left behind.
20. The key block turns core dumps off and says when it made no connection, and
    the README names a race in zsh after `fg` (2026-12-10, from that day's
    review of change 19). `ulimit -c 0` now ends the block's second line, so
    neither the subshell nor the programs it starts dump core: with `ulimit -c
    unlimited` in the user's shell, Control-\ while `branespace connections
    onboard` ran ended the subshell, which holds the key, with a `core` file in
    the current folder that contained the key (found by the review in the
    offline Linux container, whose kernel writes core files to the current
    folder under its default pattern `core`; without the command,
    `test_control_backslash_while_the_connection_is_created_leaves_no_core_file`
    fails there; not measured on macOS, which writes core files to /cores when
    it writes any). After `trap - TSTP`, `[ -n "$ZULIP_BOT_API_KEY" ] || printf
    '\nNo connection was made.\n'` says when the loop ended without a key. At
    the end of the input (Control-D, also after a pasted key), when bash's
    `TMOUT` ended the wait (`readonly TMOUT=900` is common on hardened servers)
    and after Control-Y, the block had ended without a word, and a key pasted
    after that went to the shell, shown and kept in its history. That stays a
    known limit, as the words only say that the block has ended; after Control-Y
    they come too late, because macOS acts on Control-Y only when `read` takes
    the line, so the key pasted on that line goes to the shell as the words
    appear (measured on a pty in bash 3.2 and zsh 5.9). In zsh 5.9, `fg` after
    Control-Z while `branespace` runs now and then does not bring the prompt
    back: `fg` continues the subshell and its stopped child with one signal to
    their group, and a subshell that handles that before its child takes the
    child for stopped and spins at full processor use without reaping it, until
    Control-C (zsh's race, with or without the block's traps; the sibling
    session for skill.todoist confirmed it in 600 runs). Resuming the subshell
    alone before `fg` reproduced it here 3 times out of 3: the stand-in
    finished, printed its output and got the key once, the subshell ran at 99%
    with its child a zombie, and Control-C ended it, brought the prompt back and
    left the shell's own value of the name unset. The README now says so, and to
    check with `branespace connections list --home "$BRANESPACE_DEV_HOME"`
    before pasting the block again; this is apart from change 19's hang, which
    `trap '' TSTP` left in force caused every time. The README also no longer
    says that the check takes only what a key can be: under bash's `shopt -s
    nocasematch` in a UTF-8 locale, U+212A and U+0130 fold into the listed
    letters and pass the check (measured in bash 3.2 under en_US.UTF-8 and bash
    5.2 under C.UTF-8; zsh refused them), and `routing.require_api_key` refuses
    such a key before anything is sent to Zulip. `tests/test_setup_block.py` now
    makes the stand-in that pauses ignore Control-Z and wait until `fg` resumes
    the job (at most 10 seconds), as skill.todoist's `_waiting_stand_in` does,
    so that only the block's shell stops, the race cannot occur, and without
    `trap - TSTP` nothing stops; where /proc/sys/kernel/core_pattern is `core`,
    allows core dumps in the shell, goes to a new folder, has `sh` quit there
    with SIGQUIT and sets its `core` aside as `sh.core`, which shows that a core
    file can be written there, then presses Control-\ while the stand-in pauses
    and expects no other file in that folder, no "core dumped" on the screen and
    no file in the home folder that holds the key but the stand-in's record of
    what it read; lets bash's `TMOUT` (3 seconds) end the wait and expects the
    words once and no call; expects them after Control-D and not after
    Control-C; pins the new line; and adds a key with an arrow key's `ESC [ D`
    to the wrong values. Without `ulimit -c 0`, the block's shell and the
    stand-in both dumped core in that folder at once, and the kernel, which
    removes `core` and creates it anew exclusively, at times let one of the two
    dumps fail: in the first container run of the test with the control's `core`
    left in place, as the review's fix, taken from a sibling plugin of this
    batch, has it, bash with `set -T` passed, as the screen did not say "core
    dumped" and no file held the key; a probe of the same setup showed bash
    saying "Quit" alone and found the `core` left was the stand-in's (5.4 MB,
    against 0.8 MB for the block's shell, which holds the key), and a sibling
    plugin's builder saw that version pass without `ulimit -c 0` in 3 of 12
    container runs (its first such test passed for another reason: its folder
    held a folder named `core`, which the kernel does not replace). So the
    stand-in now never dumps core (the fake starts with `ulimit -c 0`, for
    itself and what it runs, not for the block's shell), and the test also
    requires the folder to hold no `core` at all, whatever the screen says.
    Without `ulimit -c 0` the test fails in all four bash variants in 5
    container runs out of 5 (20 of 20, each on "core dumped"); with it, it
    passes 20 of 20. A test now also keeps the block at most 1,024 bytes with
    its final line break (it is 1,020): without bracketed paste, bash 3.2 on
    macOS at times garbled a pasted block past its 1,024th byte (this batch's
    review: padded blocks of up to 1,040 bytes were never garbled in 96 runs,
    but 3 of 36 were at 1,064 bytes and 15 of 36 at 1,200); should the block
    grow past it, shorten wording, never a protective line. When a step never
    comes, the helper ends the terminal's foreground group only if it is neither
    0 nor 1 nor the runner's own, so a closed terminal, for which `tcgetpgrp`
    returns 0, never takes the runner down.
21. The key block's line that says no connection was made comes last, the README
    says that the block is for bash and zsh and what to do after `TMOUT` with a
    key pasted and after `bg`, and the tests count the words only where the
    block printed them (2026-12-10, from that day's third review of change 20
    and a sibling session's review). Where change 20 put it, after `trap - TSTP`
    and before the onboarding line, the line that says no connection was made
    left a block that sent nothing with the status of the failed
    `[ -n "$ZULIP_BOT_API_KEY" ] && ...` list, 1, so a user's shell with
    `set -e` closed as the block ended (on a pty in bash 3.2 and zsh 5.9, after
    Control-D at the question, the shell exited with status 1; the same with
    channel.lark's block). Now last in the block, right before its closing
    parenthesis, it ends a block that sent nothing with status 0, and the prompt
    came back. The block keeps its 1,020 bytes. When `branespace` itself fails,
    a shell with `set -e` still closes, as after any failing command, since the
    block then ends with `branespace`'s status (measured the same way with a
    stand-in that exits with 1); that stays a known limit. Without `set -e`, the
    block now ends with status 0 even then, as the last line's test succeeds,
    where it used to end with `branespace`'s status; `branespace`'s own output
    still says what happened (without a terminal, with a stand-in that exits
    with 3: status 0 in bash 3.2 and zsh 5.9, 3 with `-e`). An
    `if [ -n ... ]; then ... else printf ...; fi` in place of the two
    `[ -n ... ]` lines would keep that status too and is 14 to 16 bytes shorter
    (without a terminal: 0 without a key, 3 when the stand-in exits with 3, with
    or without `-e`), but changes the guard's form, so it is left for the owner
    to choose. `test_without_a_key_nothing_runs` now also runs each of its
    endings under `-eu`, without the BRANESPACE_ variables, and expects status 0
    and nothing on standard error, and the pin expects the line last; with the
    line put back before the onboarding line, every run of that test failed on
    status 1, with and without `-eu` (12 on macOS, in bash 3.2 and zsh 5.9; 6 in
    the container, in bash 5.2), and so did the pin. When bash's `TMOUT` ends
    the wait and the key is pasted after that, it lands on the shell's command
    line, not yet run: the README now says to press Control-U to erase it,
    without Return, then paste the block again. The review measured that in bash
    3.2 and 5.2; its probe, run here on the final block, found the key neither
    in the history nor on the screen after Control-U, and the block pasted again
    sent it once, in bash 3.2 on macOS and in bash 5.2 with and without
    bracketed paste in the container. That the key reaches the command line at
    all stays a known limit (change 20). The README also says that the block is
    for bash and zsh: in ksh93, `read -s` saves the line to the history, and the
    terminal, or the shell's line editor, shows it as it is typed (macOS's
    /bin/ksh, 93u+ 2012-08-01: on a pty, the key showed as pasted and reached
    the history file in 2 runs out of 2 with emacs editing on and in 1 run
    without a line editor, and was sent); a test pins the sentence. In dash,
    which has no `read -s`, `read -rs` failed, and the block said that no
    connection was made and sent nothing. The pty tests that expect the words,
    or their absence, now count them only as a line of their own after the
    block's first question (`said_nothing_was_made`), as the pasted block shows
    them too, inside its `printf`, so that a plain search, as in a sibling
    plugin's Control-D check, could never fail. With the line's `printf`
    replaced by `:`, which keeps the words in the pasted block, a plain search
    of the screen still found them after Control-D in bash 3.2 and in zsh 5.9
    with and without bracketed paste, where the helper found none; the earlier
    check, bounded by line breaks, had not matched the pasted block either. In
    mutation runs on macOS and in the container, dropping the line, or keeping
    it with `:` for `printf`, failed every run of the Control-D test that
    pressed Control-D (bash and, on macOS, zsh, with and without a key pasted),
    the TMOUT test (bash 3.2; bash 5.2 with and without bracketed paste), every
    run of `test_without_a_key_nothing_runs`, and the pin. The stand-in now
    first records the core-dump limit it inherited (`ulimit -c`, the soft one),
    and `test_programs_the_block_starts_inherit_no_core_dumps`, after the third
    review's prototype, follows the steps in every pty variant after
    `ulimit -c unlimited` in the user's shell, which the shell records, and
    expects the stand-in to find `0`: unlike the Control-\ test, it runs on any
    system. Without `ulimit -c 0`, or with `trap 'exit 1' QUIT` in its place,
    which spares only the block's own shell, it failed in every variant, the
    stand-in finding `unlimited`: the six on macOS and the four bash variants in
    the container. There the Control-\ test failed too without `ulimit -c 0` (on
    "core dumped") but passed with the QUIT trap, as the block's shell then
    quits without a core dump and the stand-in dumps none; the QUIT trap also
    took the block to 1,027 bytes, which the size test refused. The offline
    Linux container, here and in change 20, runs on Docker Desktop, whose Linux
    virtual machine sets /proc/sys/kernel/core_pattern to `core`, the kernel's
    default, so that core files go to the current folder; the Control-\ test
    runs only where the pattern is `core` and core_uses_pid is 0. In zsh,
    `ulimit -c 0` lowers only the soft limit, where bash and sh lower the hard
    one too: after `ulimit -c unlimited; ulimit -c 0`, zsh 5.9 reported a hard
    limit of `unlimited`, and `sh -c 'ulimit -c unlimited'` run from it raised
    its own limit again, which bash 3.2 refused. The block stays as it is, as
    Core's `branespace` raises no core limit: Core's `branespace` package has no
    `RLIMIT_CORE`, `setrlimit` or `prlimit` (searched at 7005fb0c1, 2026-12-10),
    so it keeps the 0 it inherits. The README's race paragraph now also says
    that after `bg` instead of `fg` the prompt comes back, but `jobs` may still
    show the block running once `branespace` has finished, and that `kill %1`
    ends it: in zsh 5.9 on macOS, resuming the subshell alone before `bg`, the
    race's order, left it at 98 to 100% with its child a zombie once the
    stand-in had finished and got the key once; `jobs` showed it as running, and
    `kill %1` ended it and left nothing of its process group, 3 times out of 3
    (and 3 of 3 with channel.lark's block); in the usual order nothing was left
    and `jobs` showed nothing. `trap - DEBUG` stays pinned only: in bash 3.2, a
    DEBUG trap passed on with `set -T` never saw the key through `$_`, even with
    `trap - DEBUG` taken out. On a pty, a trap that appended `$_` to a file
    wrote 27 entries with a key and 24 after Control-D, none with the key, in 2
    runs each, and no file in the home folder held the key but the stand-in's
    record of what it read; without a terminal, bash 3.2 and 5.2 showed the
    same. `$_` is the previous command's last argument: in these runs an option
    such as `+m`, a name, the question, `\n`, `0`, `TSTP`, `break`, `]` or the
    user's own trap's `DEBUG`, never the key; the one command whose last
    argument is the key, the `printf` before `|`, runs in a child that ends
    right after it. So no test of it was added.
22. After bash's `TMOUT` with the key pasted before Return, the README says to
    press Control-C, not Control-U, and the two core-dump tests run only where
    the hard core-dump limit is unlimited (2026-12-11, from the fourth review of
    2026-12-10 and a sibling session's review). Control-U, which change 21
    advised, erases the line into readline's kill ring, from which Control-Y
    brings the key back, even prompts later, and Return then runs it into the
    history, as the fourth review found in bash 3.2 and 5.2; Control-C drops the
    line and leaves the kill ring as it was. The README's sentence now covers
    only the `TMOUT` case and a key pasted before Return, which alone is left on
    the command line (after Control-D the key was read and discarded, and the
    prompt is empty), and says that the key is shown there, to press Control-C,
    not Return, to drop it, then to paste the block again, and why not
    Control-U; a test pins the sentence. The review's probes, one of them copied
    to try Control-C too, run here on the final block in bash 3.2 on macOS and
    in bash 5.2 with and without bracketed paste in the container, showed the
    key on the command line once `TMOUT` had ended the wait; after Control-U,
    Control-Y brought it back, and Return then ran it as a command
    (`command not found`) and kept it in the history; after Control-C, Control-Y
    brought nothing back, and the history held no key. With the block pasted
    again after Control-C, the key pasted at its question and Return, the
    connection was made once, and Control-Y at a later prompt brought nothing
    back, where after Control-U it brought the first key back (bash 3.2 on
    macOS, bash 5.2 with bracketed paste in the container). That the key reaches
    the command line at all, shown, stays a known limit (change 20), as does the
    kill ring for a user who erases it with Control-U anyway.
    `test_programs_the_block_starts_inherit_no_core_dumps` and
    `test_control_backslash_while_the_connection_is_created_leaves_no_core_file`
    now run only where
    `resource.getrlimit(resource.RLIMIT_CORE)[1] == resource.RLIM_INFINITY`:
    under a lower hard limit, such as the `* hard core 0` of CIS-hardened hosts,
    the user's shell cannot allow core dumps, and both failed on the unchanged
    block, since its `ulimit -c unlimited` failed: with the runner's hard limit
    at 0 (the fourth review's hardlimit.sh), the inherit test in all six pty
    variants on macOS; in the container started with `--ulimit core=0:0`, both
    tests in the four bash variants, the Control-\ test because its control left
    no `sh.core`. Both are now skipped there. Where the hard limit is unlimited,
    as on macOS and in the container by default, both still run: without
    `ulimit -c 0` in the block, the inherit test still failed in every variant
    (six on macOS, four in the container), and the Control-\ test in the
    container's four bash variants. So the inherit test, which change 21 said
    runs on any system, needs that hard limit, though no particular
    core_pattern. As the sibling session's review asked, the README's account of
    the block without `set +m` was checked again in zsh 5.9 with `POSIX_JOBS`,
    with and without bracketed paste: `trap '' TSTP` was refused ("can't trap
    SIGTSTP in interactive shells") and the block ended before its question,
    sending nothing, where the block as it is asked; the README stays as it is.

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
the `_system` seam of both copies. Tests use in-process fakes; none may contact
a Zulip server, use a real key or open a real page. `tests/test_setup_block.py`
runs the README's `sh` blocks against a stand-in `branespace` and follows the
key block's steps on a pty that behaves like a terminal (bracketed-paste markers
only while the shell has turned that mode on, Return as CR) in bash without
bracketed paste, bash with a DEBUG trap under `set -T` or `extdebug`, bash with
bracketed paste where bash 4.4 or later runs, zsh with and without bracketed
paste and zsh with `POSIX_JOBS`, with and without the block's final line break,
pressing Control-Z at the prompt and then typing `fg`, pasting the block again
at the prompt and ending there with Control-D or Control-C or by bash's `TMOUT`,
and presses Control-C, Control-Z or, where /proc/sys/kernel/core_pattern is
`core` (as on Docker Desktop) and the hard core-dump limit is unlimited,
Control-\ while a stand-in onboarding runs; where that hard limit is unlimited,
it also checks, after `ulimit -c unlimited`, that the stand-in inherits no core
dumps, and counts "No connection was made." only as a line of its own after the
question. Each step waits for a quiet screen and the state it needs; the key is
pasted only once the block's prompt ends the screen and `read -s` waits. Keep
the parentheses (see change 17), the block's first two lines (changes 18 and
20), the loop that skips empty lines, the check inside it and `trap - TSTP`
after it (change 19), the line that says no connection was made, last in the
block (changes 20 and 21), the block's size of at most 1,024 bytes (change 20),
and the README's order of steps: paste the block, press Return, paste the key
when asked, press Return. A test pins those steps, and that the block is for
bash and zsh, in the paragraph before the block, why the key waits for the
question in the one after it, what the first two lines do in the next, what the
loop takes in the one after that, and zsh's race after `fg`, with what to do
after `bg`, in the last. Live checks are manual, on the user's own organization
and bot. Report exactly what was and was not run.

Mutation check: deleting or inverting any one rule must fail a test. Two
deletions survive because they change nothing, not because a test is missing:

- `self._pending.clear()` in `EventQueue.stop()`: `take()` checks `_stopped`
  before `_pending` and raises `session_closed`, so the clear only frees memory.
- `context.minimum_version = ssl.TLSVersion.TLSv1_2` in `api._opener`: Python
  3.14's `ssl.create_default_context()` already sets TLS 1.2 as the minimum.
  The line stays in case a future default is lower.

Rounding `live_at` up to a whole second would survive too (change 8), which is
why it is gone.
