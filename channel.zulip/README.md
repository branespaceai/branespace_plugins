# Branespace Zulip channel

`ai.branespace.channel.zulip` 0.1.0 lets you talk with a Branespace Agent in
direct messages with a bot in your Zulip organization, on Zulip Cloud or on a
self-hosted Zulip server, including one-use approvals. It is built under
Accepted ADR-170 on the design of the Mattermost channel plugin. This plugin
works with Zulip. It is not made or endorsed by Zulip.

Core provides local setup and pairing, managed listening, Agent session and Run
admission, action approval, canonical reply delivery and storage of the bot's
API key. The plugin provides only the Zulip transport and fixed setup guidance.
**It has not yet been run against a live Zulip account or server.** Its tests
use synthetic responses shaped like Zulip's documented ones and never contact
Zulip.

## Install

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual `plugins`
commands before it. Then, with the variables the guide sets, install, enable
and activate this plugin with `branespace plugins`, passing Core's `plugins`
folder and the root of this plugins repository as explicit source roots:

```sh
branespace plugins install ai.branespace.channel.zulip --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.channel.zulip --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.channel.zulip --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the
`ai.branespace.core.conversations` steward that owns the channel contracts.

## What leaves this computer

Everything goes to one place: the Zulip server at the organization address
named in the connection.

- The bot's email and API key, as HTTP Basic credentials in the `Authorization`
  header of every request, only over HTTPS with a certificate the computer
  running Branespace trusts. Each request names this plugin's release in its
  `User-Agent` header (`Branespace-Zulip-Channel/0.1`).
- To pair: three reads, of the account the key belongs to (`users/me`), of the
  bot's account with its type and owner, and of the owner's account.
- While listening: the same two account reads, one event queue registered for
  direct messages (`POST /api/v1/register`), long-polled reads of it
  (`GET /api/v1/events`) and its deletion when listening ends. Zulip delivers
  every direct message the bot receives, including group direct messages and
  messages from other people; the plugin hands Core only new one-to-one
  messages from the paired person and drops the rest. The registration answer
  also carries the organization's settings; the plugin reads only the server's
  feature level, message limit and poll timeout from it and keeps nothing.
  Requests already under way when listening stops are not cut short: a pending
  read ends when the server answers or sends nothing for its poll timeout (90
  seconds by default, at most two minutes), a start that was interrupted can
  finish its current request and make one more (the bot's account read, or the
  deletion of a queue it has just registered), and the deletion runs on its
  own. They go to the same server with the same key, and their answers are
  dropped.
- Each reply, status notice and approval review, including the details of an
  action awaiting approval and its approval code, as a direct message from the
  bot to you (`POST /api/v1/messages`), after one more `users/me` read.

Your Zulip server stores your messages and the bot's. Its notification
settings decide what reaches your email or phone, approval codes included:
Zulip's email notifications can include message content unless you or your
organization's administrators turn that off. Mobile push notifications reach
Zulip's apps through Apple's or Google's push service, and from a self-hosted
server by way of the Zulip Mobile Push Notification Service. With Zulip Server
12.0 or later and an up-to-date Zulip app, they are end-to-end encrypted, so
neither that service nor Apple or Google can read them. With an older server
or app, the service receives each notification's content but does not store
it, unless your organization's administrators require end-to-end encryption,
which stops such notifications.

Anyone holding the bot's API key can read the bot's direct messages, including
approval codes, and send messages as the bot. In Zulip only the bot's owner
sees the key, but organization administrators can download any generic bot's
`zuliprc` configuration file, which holds the key. Whoever runs your Zulip
server can read everything stored on it, and Branespace trusts the server's
word for who sent each message.

Setup sends nothing; its one button opens Zulip's guide to adding a bot in your
browser.

## Setup

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin as described above.
3. In Zulip, open **Personal settings > Bots**, click **Add a new bot** and add
   a **Generic** bot for Branespace alone. By default anyone other than guests
   can add a bot, and administrators can restrict this. Every bot is visible to
   everyone in the organization. **Open bot guide** on the module page opens
   Zulip's guide; where no browser can be opened from this computer, open
   https://zulip.com/help/add-a-bot-or-integration yourself.
4. Under **manage bot**, copy the bot's API key and note its email. You are the
   bot's owner, and only the owner can pair with it.
5. In **System > Settings > Connections**, add a **Zulip Bot** connection with
   your organization's address (on Zulip Cloud,
   `https://your-organization.zulipchat.com`; on a self-hosted server, the
   address you open Zulip at, which must be the server's root and not a
   subpath), the bot's email and its API key. Keep **Use as the default
   connection for this service** ticked. After a checkout install, start
   `branespace serve` with the same source roots first. Branespace stores
   the key as a connection secret; the plugin's setup never sees it.
6. Choose **Another account**, then **Choose a conversation**. It lists only
   the bot's owner, as "Full Name (Zulip email) - Zulip". Select yourself and a
   saved Agent Profile, then **Review pairing**, which reviews submission,
   replies and approval-detail disclosure separately. The new route starts
   inactive. You need not message the bot first.
7. Review the Profile's existing authority requirements locally, then
   **Review and enable** listening, and use **Send test message** to check the
   round trip in Zulip.

For a checkout, the block below also creates the connection. With
`--secret-values-json-stdin`, the command reads `{"api_key": "..."}` from
standard input, so the key never appears in a command line. A Zulip API key is
32 letters and digits, so it needs no JSON escaping. Replace `BOT_EMAIL` and
the address with your bot's email and your organization's address. The block is
for bash and zsh: in ksh93, `read -s` saves what it reads to the shell's
history, and the key shows as you paste it. Paste the block and press Return.
When it asks for the key, paste the key and press Return; nothing is shown.
While it asks, Control-Z does nothing and Control-C cancels.

```sh
(
set +x +a; unset ZULIP_BOT_API_KEY
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
ZULIP_BOT_API_KEY=
while [ -z "$ZULIP_BOT_API_KEY" ]; do
  printf 'Zulip bot API key (hidden), then Return: '
  read -rs ZULIP_BOT_API_KEY || { ZULIP_BOT_API_KEY=; break; }
  printf '\n'
  case $ZULIP_BOT_API_KEY in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789]*) ZULIP_BOT_API_KEY= ;; esac
  [ ${#ZULIP_BOT_API_KEY} -eq 32 ] || ZULIP_BOT_API_KEY=
done
trap - TSTP
[ -n "$ZULIP_BOT_API_KEY" ] && printf '{"api_key":"%s"}' "$ZULIP_BOT_API_KEY" | branespace connections onboard \
  --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS" \
  --connection-type-id ai.branespace.channel.zulip.connection.bot \
  --display-name "Zulip" --set-default --secret-values-json-stdin \
  --settings-json '{"bot_email":"BOT_EMAIL","server_url":"https://your-organization.zulipchat.com"}'
[ -n "$ZULIP_BOT_API_KEY" ] || printf '\nNo connection was made.\n'
)
```

The parentheses make the shell read the whole block before it runs any of it,
and the loop asks again after an empty line, so the same steps work whether
your shell runs a pasted block at once, as macOS's bash 3.2 does when the block
ends in a line break, or waits for Return, as zsh (the macOS default) does.
Paste the key only after the question appears: pasted at the shell prompt or
together with the block, it would be shown on the screen and kept in the shell
history. `read -rs` keeps the key off the screen and out of the history,
`printf` is built into bash and zsh, so the key is in no program's command
line, and nothing runs without a key. The parentheses also run the block in a
subshell, so the key is gone from the shell when the block ends, even if you
press Control-C while the connection is being created.

Inside the parentheses, the first two lines act in the block only.
`set +x +a; unset ZULIP_BOT_API_KEY` keeps a shell that traces its commands
from showing the key and one that exports every variable from handing it to
`branespace`, and drops any variable of the same name, such as one exported for
the `env:` reference below. `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`
turns off job control in the block, so that zsh accepts the trap even with its
`POSIX_JOBS` option set (zsh would otherwise refuse the trap and end the block
before the question appears); makes Control-Z do nothing while the block waits
(stopped there and resumed with `fg`, the block would keep waiting while the
terminal showed the key as you paste it); and drops a DEBUG trap that the block
inherited, as bash's `set -T` or `extdebug` passes one on. In bash 5.1 and 5.2,
such a trap gives the terminal back to your shell once a block has started two
programs: the question still appears, but a key pasted then goes to your shell.
This block starts no program before it asks, so here dropping the trap is a
safeguard. Last, `ulimit -c 0` turns off core dumps in the block and the
programs it starts: where your shell allows them (`ulimit -c unlimited`),
Control-\ while the connection is created would otherwise leave a core dump
holding the key, such as a `core` file in the current folder on Linux.

Inside the loop, the block checks that what it reads looks like a Zulip API
key, 32 ASCII letters or digits, and asks again if it does not. So `fg`, typed
because Control-Z seemed to do nothing, is not taken as the key, and neither is
the block pasted a second time: each of its lines is read as a wrong key, and
none runs in your shell. The letters and digits are listed one by one because
macOS's bash 3.2 lets accented letters through a range such as `A-Z` in a UTF-8
locale. If the input ends before Return, as when you press Control-D after
pasting the key (twice in bash), nothing is sent. Whenever the loop ends
without a key, as after Control-D or when bash's `TMOUT` ends the wait, the
block prints "No connection was made." and ends: paste the block again before
the key, which would otherwise go to your shell, shown and kept in its history.
If bash's `TMOUT` ended the wait after you had pasted the key but before you
pressed Return, the key is now on your shell's command line, shown: press
Control-C, not Return, to drop it (Control-U would keep it in the shell's kill
ring, from which Control-Y brings it back), then paste the block again.
`trap - TSTP` after the loop gives Control-Z back while the connection is
created, so that it suspends the block and `fg` resumes it; with the trap still
set, bash would ignore it there and zsh would hang until Control-C.

In zsh 5.9, now and then your shell's prompt does not come back after `fg`,
because of a race in zsh between the block's shell and `branespace`, which both
stopped. `branespace` still finishes, and its output says whether it created
the connection; Control-C then ends the block, whose shell is left busy, and
brings your shell's prompt back. After `bg` instead of `fg`, your prompt comes
back, but `jobs` may still show the block running once `branespace` has
finished: `kill %1`, with the number `jobs` shows, ends it. Before you paste
the block again, check with
`branespace connections list --home "$BRANESPACE_DEV_HOME"` that you would not
create a second connection.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook, tunnel, login item or background service:
the plugin only connects outbound to your server over HTTPS.

## In Zulip

Write ordinary requests as new messages in your direct message with the bot:
`Plan my afternoon` starts a turn. Type these controls as they are; Zulip's web
app sends a message starting with `/` as an ordinary message unless it is one
of its own few commands, such as `/ping` or `/dark`:

- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` approves the displayed action once; `/deny CODE` refuses it.
  An approval message ends with both, its code filled in.

The random eight-character code is single-use, expires within five minutes and
allows five attempts. From Zulip you cannot grant new permissions, select
another Profile or administer Branespace. Read the whole approval message
before approving.

Pairing authorizes one exact server, bot and Zulip user: the bot's owner.
Messages from anyone else are ignored without any reply. Channels and topics,
group direct messages, edits, `/me` messages, messages with widgets such as
polls, and any message containing a quote block (Zulip's quote and forward
actions insert one) or a link to an uploaded file or image are never requests,
so write requests as plain text.

Replies are plain text inside a code block, so Markdown, links, mentions and
emoji in the Agent's output are shown as typed instead of being formatted or
linked, and a reply cannot hide where a link points. Carriage returns become
line breaks, as Zulip would show them. A reply holding any other control
character than tab and line feed is refused and not delivered: Zulip's Markdown
drops some of them (U+0002 and U+0003), which could join backticks into a line
that ends the block early. Core splits long answers into parts of at most 3,500
characters, sends them in order and stops at the first part that is not
delivered; an approval review is one message that must show the action's
complete details. Zulip allows 10,000 characters per message by default and
shortens longer ones; the plugin refuses a longer message instead of letting it
be shortened, and does not listen through a server whose limit is lower. A
review longer than about 9,890 characters therefore cannot be delivered, and
its action is not approved.

Core accepts only messages less than two minutes old, judged by the server's
timestamps, so your server's clock and this computer's must agree to within a
few seconds. Zulip times messages in whole seconds, so a message sent within a
second of listening starting may be ignored.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and
keeps no files of its own: the transport is standard-library Python. Setup is
ready on every computer. Only the **Open bot guide** button depends on the
computer running Branespace: `/usr/bin/open` on macOS; `xdg-open` on Linux,
only inside a desktop session (`DISPLAY` or `WAYLAND_DISPLAY` set); the shell's
default handler on Windows, without a child process. Where it is unavailable,
the page shows the guide's address instead and setup continues.

The unit tests pass on macOS and in an offline Linux container (bash 5.2, no
zsh). The plugin itself has not run on Linux or on Windows; the Windows
branches are covered only by tests that simulate it.

Core itself, outside this plugin, stores typed secrets in the macOS Keychain, in
an encrypted vault for your account on Windows or, on Linux, in an unlocked
desktop Secret Service. Where it cannot, such as on a Linux server without one,
Core accepts a read-only `env:` reference instead. Set `ZULIP_BOT_API_KEY` both
where you run the command and in the Core backend's environment, then run this
in place of the block above, with the same replacements:

```sh
branespace connections onboard --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS" \
  --connection-type-id ai.branespace.channel.zulip.connection.bot \
  --display-name "Zulip" --set-default \
  --settings-json '{"bot_email":"BOT_EMAIL","server_url":"https://your-organization.zulipchat.com"}' \
  --secret-refs-json '{"api_key":"env:ZULIP_BOT_API_KEY"}'
```

Other processes running as the same user can read environment variables. This
path has not been exercised with this plugin.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for a closed list of Zulip REST API calls. It
connects only to the configured server, with TLS 1.2 or later and a
verified certificate, and without proxies or redirects. The certificate is
checked against the trust store of the Python that runs Core, which may not be
the operating system's: a server whose certificate comes from a private
authority must be trusted there, and plain HTTP is refused, even on this
computer. No URL, key or server error text appears in any result, log or error.
Import and registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Zulip Bot** connection
type through Core's connection lifecycle. Setup calls receive no credentials,
and route settings contain only non-secret identities: the server address, the
bot's user id and the transport. Changing the connection's server pauses the
route instead of following it.

Pairing, listening and sending each first ask the server whose key it is. Only
an active bot account is used, so a person's own API key never is and a reply
can never be sent as you. Pairing and listening also require a **Generic** bot
owned by the paired person; listening and sending require the paired bot. A
change of owner takes effect when listening next starts, and then pauses the
route.

One conversation per bot listens on this computer. Listening starts at the live
tail: the queue holds only events that happen after it was registered, and the
plugin never registers it again or resumes an earlier one, so nothing sent
before it went live is replayed. Zulip keeps each event until a later read
acknowledges it, and the plugin makes that read only after taking every event
of the previous batch for admission.

A read ends when the server answers or sends nothing for its poll timeout: 90
seconds by default, at most two minutes. When nothing happens, Zulip answers
with a heartbeat after 45 to 55 seconds. A failed read (a timeout, a lost
connection, a server error, or an answer cut short or unreadable) is repeated
at the same position at most three times, after one, two and four seconds, as
ADR-170's polling clarification allows; it neither skips nor replays input.
Each repeat asks the server to answer at once and gives up after five seconds
without data. A message that reaches the plugin more than 100 seconds after it
was sent is dropped as too old, so a message sent while reads were failing may
need sending again.

A refusal (any 4xx answer, including an expired queue's `BAD_EVENT_QUEUE_ID`, a
revoked key or a rate limit's 429), an answer that breaks the event protocol
(such as an event id that does not increase) or a failure that outlasts the
repeats stops intake and pauses the route. Every direct message the bot
receives, from anyone in the organization, and every reply it sends answers the
pending read at once, and the next read follows. Zulip counts each read and
each reply against the bot's limit of 200 requests a minute by default, so a
flood of direct messages to the bot can bring a 429 and pause the route. Zulip
removes a queue nobody has read for ten minutes and saves queues across a
server restart, but a restart that outlasts the repeats pauses the route too.
Re-enable it locally after checking the cause. The plugin deletes its queue
when listening stops.

Each reply is one `POST /api/v1/messages`. The server's answer naming the new
message's id means stored, not read. A refusal, any 4xx answer such as a rate
limit's 429, dispatches nothing. A timeout, a server error, a lost or cut-short
response or a malformed answer remains `outcome_unknown` and is never resent.

## Zulip facts this plugin relies on

Read on 2026-12-06 from Zulip's documentation:

- HTTP Basic authentication with the email as user name and the API key as
  password, the advised `User-Agent`, and the rate limit headers (200 requests
  a minute per user by default): https://zulip.com/api/http-headers
- API keys and `zuliprc` files, and that anyone with a bot's API key can act as
  the bot: https://zulip.com/api/api-keys
- Error answers (`result`, `msg`, `code`), 4xx for request errors, 401 for
  authentication errors since Zulip 5.0, and `RATE_LIMIT_HIT`:
  https://zulip.com/api/rest-error-handling
- The calls used: https://zulip.com/api/get-own-user,
  https://zulip.com/api/get-user (`bot_type` 1 is Generic, and `bot_owner_id`),
  https://zulip.com/api/register-queue (its user fields say `bot_owner_id` is
  null for legacy bots), https://zulip.com/api/get-events (ids increase but
  are not consecutive; `dont_block` asks for an answer at once, which may hold
  no events),
  https://zulip.com/api/delete-queue (`BAD_EVENT_QUEUE_ID`) and
  https://zulip.com/api/send-message (type `direct`, a list of user ids)
- The `is:dm` narrow and the `direct` message type (feature levels 177 and 174,
  Zulip 7.0): https://zulip.com/api/construct-narrow and
  https://zulip.com/api/changelog
- Long polling, heartbeats, acknowledgement through `last_event_id`, queues
  saved across restarts and removed after 10 idle minutes:
  https://zulip.readthedocs.io/en/latest/subsystems/events-system.html
- Bot types, who may add bots and bot visibility:
  https://zulip.com/help/bots-overview and
  https://zulip.com/help/add-a-bot-or-integration
- Only the owner sees a bot's API key, administrators can download a generic
  bot's `zuliprc` and only administrators change a bot's owner:
  https://zulip.com/help/manage-a-bot
- Anyone may always message a bot directly:
  https://zulip.com/help/restrict-direct-messages
- Message content in notification emails:
  https://zulip.com/help/email-notifications
- Mobile push notifications through the Zulip Mobile Push Notification
  Service, end-to-end encrypted with Zulip Server 12.0 or later and an
  up-to-date app, and what the service receives otherwise:
  https://zulip.readthedocs.io/en/latest/production/mobile-push-notifications.html
  (read as its source, `docs/production/mobile-push-notifications.md` on
  `main`)

The documentation does not cover the rest, so these facts were read in Zulip's
server source on its `main` branch on 2026-12-06
(https://github.com/zulip/zulip):

- API keys are 32 letters and digits (`zerver/lib/utils.py`).
- The default message limit of 10,000 characters and the shortening of longer
  messages (`zproject/default_settings.py`, `normalize_body` in
  `zerver/lib/message.py`).
- The default 90-second poll timeout (`zproject/computed_settings.py`); a
  heartbeat every 45 to 55 seconds, the 10-minute idle timeout, and a read's
  answer naming the queue only when the read named none
  (`zerver/tornado/event_queue.py`).
- `is:dm` matches every direct message (`zerver/lib/narrow_predicate.py`); a
  direct message's `display_recipient`, `content_type` and `submessages`
  (`zerver/lib/message_cache.py`).
- Code blocks close only at a line equal to the opening fence, `quote` and
  `quoted` blocks, and the organization's default code block language
  (`zerver/lib/markdown/fenced_code.py`).
- Before it looks for fences, Zulip's Markdown runs Python-Markdown's
  `NormalizeWhitespace`, which removes U+0002 and U+0003 and turns carriage
  returns into line breaks (`build_preprocessors` in
  `zerver/lib/markdown/__init__.py`, and `get_unused_fence` in
  `zerver/lib/markdown/fenced_code.py`; `NormalizeWhitespace` itself is in
  `markdown/preprocessors.py` of https://github.com/Python-Markdown/markdown,
  read on its `master` branch the same day).
- Reads of `/api/v1/events` with HTTP Basic credentials count against the
  user's API rate limit (`zproject/tornado_urls.py`, `rest_dispatch` in
  `zerver/lib/rest.py`, `authenticated_rest_api_view` in
  `zerver/decorator.py`).
- An organization's address is a scheme and host (`zerver/models/realms.py`).
- The web app's own `/` commands (`web/src/zcommand.ts`).

Public, unauthenticated checks on 2026-12-06: `chat.zulip.org` reported Zulip
14.0-dev at feature level 527 from `/api/v1/server_settings`, and answered
requests without credentials with 401 and `WWW-Authenticate: Basic`.

Not verified anywhere: any behavior of a real account, bot, server, proxy or
Zulip app; that Zulip's mobile and desktop apps send `/status` and the other
controls as typed (only the web app's code was read); that a poll or to-do list
arrives with its widget data; and that a self-hosted server can be reached
under a subpath (Zulip documents none, and the plugin refuses addresses with a
path).

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`, from this folder:

```sh
PYTHONPATH=/path/to/branespace:. python3.14 -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

The plugin has 162 focused tests: server addresses, credentials, routing and
admission, literal replies checked against a model of Zulip's Markdown, the
REST client and its handling of short answers, the event queue's registration,
acknowledgement, bounded repeats and deletion, provider contracts, setup
guidance with the opener chosen per system, the bounded process runner and page
opener, this README's commands run against a stand-in `branespace` (the key
block's steps followed on a pty that behaves like a terminal, in bash without
bracketed paste, bash with a DEBUG trap under `set -T` or `extdebug`, bash with
bracketed paste where bash 4.4 or later runs, and zsh with and without
bracketed paste and with `POSIX_JOBS`, with and without the block's final line
break, pressing Control-Z at the prompt and then typing `fg`, pasting the block
again at the prompt, ending there with Control-D or Control-C or letting bash's
`TMOUT` end the wait, pressing Control-Z or Control-C while the connection is
created, and pressing Control-\ then with core dumps on where Linux writes them
to the current folder; that, with core dumps on, the programs it starts inherit
none; the block run with tracing and exporting on, fed wrong keys, and ended
without Return, also under `set -eu`; and its size, kept within 1,024 bytes),
its steps and disclosures, and the folder's own text hygiene.
`native_process.py` and `native_open.py` are copies of a shared portable
reference used by the other channel plugins. No test contacts a server, uses a
real key or opens a real page. They ran on macOS (bash 3.2, zsh 5.9) and in an
offline Linux container (bash 5.2, no zsh).
