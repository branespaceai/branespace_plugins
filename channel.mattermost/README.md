# Branespace Mattermost channel

`ai.branespace.channel.mattermost` 0.1.0 is a standalone R&D plugin for talking to a
Branespace Agent from a direct message with a bot account on your own Mattermost
server, including one-use approvals. It is built under Accepted ADR-170 and follows
the Slack and Telegram channel plugins' boundaries. It is an independent plugin,
not made or endorsed by Mattermost.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and storage of
the bot's access token. The plugin provides only the Mattermost transport and
fixed setup guidance. **It has not been run against a real Mattermost server.**
Unit tests use in-process fakes of the Mattermost REST API and event stream.

The native Branespace app installs only its bundled starter plugins. Until this
plugin is published to a Registry (ADR-176), install it for development with
`branespace plugins install`, `enable` and `activate`, passing this repository
(the parent of this folder) as an explicit `--plugin-source-root` alongside
Core's `plugins` folder. This checkout is not a publishable registry release
until its origin, immutable commit, license, CI and publication qualification exist.

## What leaves this computer

Everything goes to one place: the Mattermost server named in the connection.

- The bot's access token, in the `Authorization` header of each request, only over
  HTTPS with a certificate the computer running Branespace trusts.
- To pair: requests for the bot's own account, its direct-message channels and the
  accounts of the people in them.
- While listening: one WebSocket to the server's `/api/v4/websocket`. The server
  sends the bot events for every channel it is in; the plugin hands Core only new
  posts from the paired person in the paired direct message.
- Each reply, status notice and approval review, including the details of an action
  awaiting approval, as a post in that direct message. Your server stores your
  messages and the bot's, and its own settings decide what reaches your phone.

Setup sends nothing; its one button opens Mattermost's bot account guide in your
browser.

## Setup

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin as described above.
3. On your Mattermost server, a system admin turns on **Enable Bot Account
   Creation** (System Console > Integrations > Bot Accounts; off by default on
   self-hosted servers). Mattermost's bot guide says bots reach the API through
   its personal access token feature, so the admin also turns on **Enable Personal
   Access Tokens** (System Console > Integrations > Integration Management).
4. In Mattermost, open **Integrations > Bot Accounts > Add Bot Account** and create
   a bot for Branespace alone, with the default **Member** role. Copy its access
   token on the confirmation page: Mattermost shows it only once. If your server
   lets people message only members of their own teams, add the bot to one of
   yours. **Open bot guide** on the module page opens Mattermost's guide to these
   steps; where no browser can be opened from this computer, open
   https://docs.mattermost.com/developers/integrate/reference/bot-accounts yourself.
5. In **System > Settings > Connections**, add a **Mattermost Bot** connection with
   the address you open Mattermost at, including any subpath (for example
   `https://chat.example.com` or `https://example.com/mattermost`), and the bot's
   access token, and make it the default. Branespace stores the token as an
   ordinary connection secret; the plugin's setup never sees it.
6. In Mattermost, open a direct message with the bot and send it any message. Then
   choose **Another account**, **Choose a conversation**, your `@username` and a
   saved Agent Profile. Review submission, replies and approval-detail disclosure
   separately. The new route starts inactive.
7. Review the Profile's existing authority requirements locally, enable listening,
   and use **Send test message** to check the round trip in Mattermost.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook, tunnel, login item or background service:
the plugin only connects outbound to your server over HTTPS and WSS.

## In Mattermost

Write ordinary requests as new messages in your direct message with the bot:
`Plan my afternoon` starts a turn.

Mattermost runs any message that starts with `/` as one of its own commands, and
its built-in `/status` changes your Mattermost status. So type a space before each
Branespace control, as Mattermost itself advises for messages starting with `/`:

- ` /status` reports the current task state.
- ` /cancel` requests cancellation; an already dispatched action may finish.
- ` /new` starts a fresh conversation once the current turn is terminal.
- ` /approve CODE` or ` /deny CODE` decides the displayed action once. An approval
  message says `/approve CODE`: type a space, then that line.

The random eight-character code is single-use, expires within five minutes and
allows five attempts. From Mattermost you cannot grant new permissions, select
another Profile or administer Branespace. Read the whole approval message before
approving.

Pairing authorizes one exact server, bot and Mattermost user. Anyone on the server
may message the bot under any nickname, so each conversation is listed by its
unique `@username` first: choose by your own, and choose none if two entries look
alike. Other people's messages are ignored without any reply. Channels, group
messages, thread replies, edits, files, forwarded messages and posts from
webhooks, bots, plugins or apps are never requests.

Replies are plain text inside a code block, so Markdown, links, mentions and emoji
in the Agent's output are shown as typed instead of being formatted or linked, and
a reply cannot hide where a link points. Core splits long answers
into parts of at most 3,500 characters; an approval review is one message that
must show the action's complete details. Mattermost documents a limit of 16,383
characters per message, and text over it is refused rather than shortened.

Core accepts only messages less than two minutes old, judged by the server's
timestamps, so your server's clock and this computer's must agree to within a few
seconds.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and keeps
no files of its own: the transport is standard-library Python. Setup is ready on
every computer. Only the **Open bot guide** button depends on the computer
running Branespace: `/usr/bin/open` on macOS; `xdg-open` on Linux, only inside a
desktop session (`DISPLAY` or `WAYLAND_DISPLAY` set); the shell's default handler
on Windows, without a child process. Where it is unavailable, the page shows the
guide's address instead and setup continues.

The unit tests pass on macOS and on Linux (a `python:3.14-slim-bookworm` container
without network). Windows is implemented but has not been run on real Windows; its
branches are covered only by tests that simulate it.

Core itself, outside this plugin, stores typed tokens in the macOS Keychain or, on
Linux, in an unlocked desktop Secret Service; it has no writable secret store on
Windows. There, or on a Linux server without one, Core accepts a read-only `env:`
reference instead. Set `MATTERMOST_BOT_TOKEN` both where you run the command and in
the Core backend's environment, then run this with the same `--home` and
`--plugin-source-root` options you use with `branespace plugins`:

```sh
branespace connections onboard \
  --connection-type-id ai.branespace.channel.mattermost.connection.bot \
  --display-name "Mattermost" --set-default \
  --settings-json '{"server_url":"https://chat.example.com"}' \
  --secret-refs-json '{"bot_token":"env:MATTERMOST_BOT_TOKEN"}'
```

Other processes running as the same user can read environment variables. This
path has not been exercised with this plugin.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for the server's REST API v4 and a bounded RFC 6455
client for its event stream. Both connect only to the configured server, with TLS
1.2 or later and a verified certificate, and without proxies, redirects or
retries. The certificate is checked against the trust store of the Python that
runs Core, which may not be the operating system's: a server whose certificate
comes from a private authority must be trusted there, and plain HTTP is refused,
even on this computer. No URL, token or server error text appears in any result,
log or error. Import and registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Mattermost Bot** connection
type through Core's connection lifecycle. Setup calls receive no credentials, and
route settings contain only non-secret identities: the server address, the bot's
user id and the transport. Changing the connection's server pauses the route
instead of following it.

Pairing, listening and sending each first ask the server whose token it is. Only a
bot account is used, and listening and sending also require the paired bot, so a
person's own access token is never used and a reply can never be posted as you.

Choosing a conversation lists the bot's direct-message channels with active people
on the same server: at most 50, the most recently active first.

One conversation per bot listens on this computer. Listening starts at the live
tail: the plugin never asks the server to resume an earlier connection, so nothing
sent before it went live is replayed. The first event must greet the paired bot,
and every later event must carry the next sequence number. A gap, a repeat, a
restarted stream, an unanswered ping (the plugin pings after 20 quiet seconds and
waits 30 for an answer), a refused or revoked token, or any disconnect stops
intake and pauses the route. Mattermost announces no connection refresh, so there
is never a reconnect (ADR-170): a server restart or a proxy closing the socket
pauses the route too. Re-enable it locally after checking the cause.

Each reply is one `POST /api/v4/posts`. The server's 201 answer with the bot's post
in the paired channel means stored, not read. A refusal, such as a 403 when the bot
may no longer post there, a 413 or a rate limit's 429, dispatches nothing. A timeout,
a server error, a lost response or a mismatched answer remains `outcome_unknown`
and is never resent.

## Mattermost facts this plugin relies on

Read on 2026-11-28 from Mattermost's documentation:

- API v4, bearer tokens, rate limit headers and 429, the WebSocket at
  `/api/v4/websocket` with header authentication, and the event envelope (`event`,
  `data`, `broadcast`, `seq`) with its `hello` event:
  https://docs.mattermost.com/api/reference/mattermost-api and
  https://docs.mattermost.com/api/reference/connect-web-socket
- The calls used: https://docs.mattermost.com/api/reference/get-user (`me`),
  https://docs.mattermost.com/api/reference/get-channels-for-user (server 6.1 or
  later), https://docs.mattermost.com/api/reference/get-users-by-ids and
  https://docs.mattermost.com/api/reference/create-post (201)
- Bot accounts, their tokens and roles:
  https://docs.mattermost.com/developers/integrate/reference/bot-accounts,
  https://docs.mattermost.com/developers/integrate/reference/personal-access-token
  and https://docs.mattermost.com/administration-guide/configure/integrations-configuration-settings
- The 16,383-character message limit:
  https://docs.mattermost.com/administration-guide/manage/product-limits (new
  installations of Mattermost 12.0.2 and later allow more, per
  https://docs.mattermost.com/product-overview/mattermost-v12-changelog)
- Rate limiting, off by default:
  https://docs.mattermost.com/administration-guide/configure/rate-limiting-configuration-settings.html
- A Site URL may contain a subpath:
  https://docs.mattermost.com/administration-guide/configure/environment-configuration-settings.html
- Whom people may message directly:
  https://docs.mattermost.com/administration-guide/configure/site-configuration-settings.html

The documentation does not cover the rest, so these facts were read in Mattermost's
server source at tag v12.1.0 (https://github.com/mattermost/mattermost):

- Without `connection_id` and `sequence_number` a socket is new and nothing is
  replayed; `hello` comes first with `seq` 0 and the bot's id in
  `broadcast.user_id`; `seq` then grows by one per event; the server pings every 60
  seconds; an unauthenticated socket is closed after about 5 seconds
  (`server/channels/api4/websocket.go`, `server/channels/app/platform/web_conn.go`,
  `server/channels/app/platform/web_hub.go`).
- The `posted` event's `channel_type`, `channel_name` and file flags
  (`server/channels/app/notification.go`), and its `post` key holding the post as a
  JSON string (`publishWebsocketEventForPost` in `server/channels/app/post.go`;
  the web app parses it with `JSON.parse` in
  `webapp/channels/src/actions/websocket_actions.ts`); a direct channel's type `D`
  and its name, the two user ids sorted and joined by `__`
  (`server/public/model/channel.go`).
- Post fields, integration properties such as `from_webhook`, and the 16,383-code-point
  check (`server/public/model/post.go`); `is_bot` omitted for people
  (`server/public/model/user.go`).
- The built-in `/status` command and the leading-space advice
  (`server/channels/app/slashcommands/command_custom_status.go`,
  `server/i18n/en.json`).

Not verified anywhere: that `users/me/channels` includes direct-message channels
(neither its reference nor the handler read says so), that official Mattermost
apps post a message typed with a leading space as text, and any behavior of a
real server, proxy or Mattermost app.

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`, from this folder:

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check --no-cache mattermost_channel tests
```

Run the same suite on Linux; a `python:3.14-slim-bookworm` container without
network is enough, if its `/tmp` allows execution (the opener tests run a fake
`xdg-open` from there). The plugin has 139 focused tests: server addresses, routing and
admission, literal replies, the REST client, the WebSocket client against an
in-process server, event sequence and liveness, provider contracts, setup guidance
with the opener chosen per system, the bounded process runner and page opener, and
the folder's own text hygiene. `native_process.py` and `native_open.py` are copies
of a shared portable reference used by the other channel plugins. No test contacts
a server, uses a real token or opens a real page. These are R&D checks, not release
qualification.
