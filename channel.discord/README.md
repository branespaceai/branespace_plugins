# Branespace Discord channel

`ai.branespace.channel.discord` 0.1.0 is a standalone R&D plugin for talking to a
Branespace Agent from your direct message with your own Discord bot, including
one-use approvals. It follows Accepted ADR-170 and the Telegram and Slack channel
plugins' boundaries. It is an independent plugin: it is not made, reviewed or
endorsed by Discord.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and storage of
the bot token. The plugin provides only the Discord transport and fixed setup
guidance. **It has not been run against a live Discord bot.** Its tests use
in-process fakes of Discord's HTTP API and Gateway.

This checkout is not a Registry release. For development, install it with
`branespace plugins install`, `enable` and `activate`, passing this repository
(the parent of this folder) as an explicit `--plugin-source-root` alongside
Core's `plugins` folder. The native Branespace app installs only its bundled
starter plugins.

## What leaves this computer

- **The bot token** goes only to Discord: in the `Authorization` header over
  HTTPS to `https://discord.com/api/v10`, and inside the Gateway's Identify and
  Resume messages over a TLS WebSocket to `wss://gateway.discord.gg` or the
  `*.discord.gg` resume address Discord names. No proxy or redirect is followed.
- **Replies, status notices and approval reviews** that Core releases to this
  route go to Discord, which stores them and shows them on every device signed in
  to your Discord account. An approval review contains the action's complete
  arguments.
- **Your messages to the bot** reach this computer through Discord's Gateway.
- **Pairing** asks Discord for the bot's identity and its application's owner, and
  opens (Discord's Create DM) the direct-message channel between you and the bot.
  It sends no message.
- **Identify** names this computer's platform (`darwin`, `linux` or `win32`) and
  `Branespace` as the client, as Discord's Identify requires.

Nothing else is sent, and there is no public listener, webhook, tunnel, login
item or background service: both connections are outbound from this computer.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and keeps
no files of its own: the transport is standard-library HTTPS and WebSocket code,
and Core holds the token. Setup is ready on every computer. Only the **Open
Developer Portal** button depends on the computer running Branespace:

- macOS: it opens the page with `/usr/bin/open`.
- Linux: it opens the page with `xdg-open`, and only inside a graphical desktop
  session (`DISPLAY` or `WAYLAND_DISPLAY` is set). On a server, over SSH, or
  without `xdg-open`, the button is unavailable and the module page shows
  `https://discord.com/developers/applications` for you to open yourself.
- Windows: it opens the page through the Windows shell's default handler, without
  starting a child process. This is covered only by tests that simulate Windows.

The tests pass on macOS and on Linux (a `python:3.14-slim` container). Windows
branches are covered only by injected doubles and have not run on Windows.

The **Bot token** field on the module page stores the token in Core's credential
store, which today is the macOS Keychain or, on Linux, an unlocked desktop Secret
Service. Elsewhere Core can read the token through a read-only `env:` reference,
for example (run with the same `--home` and `--plugin-source-root` options you use
with `branespace plugins`, with `DISCORD_BOT_TOKEN` set there and in the Core
backend's environment):

```sh
branespace connections onboard \
  --connection-type-id ai.branespace.channel.discord.connection.bot \
  --display-name "Discord" --settings-json '{}' --set-default \
  --secret-refs-json '{"bot_token":"env:DISCORD_BOT_TOKEN"}'
```

Programs running as your user can read that environment. This path has not been
exercised with this plugin.

## Setup

Open **System > Modules > Discord** in the matching Web Shell:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin as described above.
3. **Open Developer Portal** opens `https://discord.com/developers/applications`.
   Choose **New Application** and name it, signed in as yourself: pairing offers
   only the application's owner, and an application owned by a team offers
   nobody. On its **Bot** page, use **Reset Token** and copy the token, and turn
   off **Public Bot** so only you can add the bot to a server. No privileged
   intent is needed. Use this bot for Branespace alone, on one computer: Discord
   would deliver your messages to every program connected with the same token.
4. Paste the token into the **Bot token** field on the Discord module page.
   Branespace stores it as the default **Discord Bot** connection secret; the
   plugin's setup never sees it.
5. Discord delivers direct messages between you and the bot only when you share a
   server, and your privacy settings allow direct messages from that server's
   members. Add the bot to a server you own, for example a new private one, with
   the install link on the application's **Installation** page. The plugin listens
   only to direct messages, never to servers.
6. Choose **Another account**, **Choose a conversation**, your own entry (the only
   one) and a saved Agent Profile. Review submission, replies and approval-detail
   disclosure separately. The new route starts inactive.
7. Review the Profile's existing authority requirements locally, enable listening,
   and use **Send test message** to check the round trip in Discord.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.

## In Discord

Send ordinary requests as new messages in your direct message with the bot:

- `Plan my afternoon` starts a turn.
- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` or `/deny CODE` decides only the displayed action.

Discord opens its command picker when a message starts with `/`. The bot
registers no commands, so type or paste the whole line and send it as a message;
a command chosen from the picker is never a request. The random eight-character
code is single-use, expires within five minutes and has a five-attempt limit.
Discord cannot grant new permissions, remember future approvals, select other
Profiles or administer the node.

Pairing authorizes one exact bot, application, direct-message channel and Discord
user. Other people, servers, group chats, other bots, webhooks, replies, forwards,
edits, files, stickers, polls, voice messages and app commands are never requests
and get no reply. Discord's own link previews do not change your message.

Replies are literal text. Discord shows messages as Markdown, so the plugin puts a
backslash before every character that Markdown, mentions, emoji, timestamps and
links use: backslash, asterisk, underscore, tilde, vertical bar, backtick, number
sign, hyphen, period, plus sign, brackets, parentheses, angle brackets, at sign
and colon. A reply or an approval review then shows exactly as Core wrote it.
Links in replies are therefore not clickable, mentions notify nobody
(`allowed_mentions` is empty) and link previews are off. Discord documents its
Markdown but not this escape, so how replies look has not been checked in a
Discord app.

Discord limits a message to 2,000 characters. The plugin counts UTF-16 code units
after escaping, which are never fewer than characters however they are counted. A
longer message is refused, never shortened. See the Core limitation below.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for the fixed `https://discord.com/api/v10` host
with five fixed requests (current user, current application, Get Gateway Bot,
Create DM and Create Message in the paired channel), and a bounded RFC 6455
client for `wss://*.discord.gg`, both with TLS 1.2 or later and no retries,
proxies or redirects. No URL, token or Discord error text appears in any result,
log or error. Import and registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Discord Bot** connection
type through Core's connection lifecycle. Setup calls receive no credentials, and
route settings contain only the non-secret application and bot ids.

Listening opens one Gateway session per bot on this computer, asking only for the
direct-message intent. It starts at the live tail: Discord's Gateway delivers
nothing sent before the session, and nothing older than the moment listening went
live is offered. The plugin heartbeats as Hello asks. When the Gateway itself asks
for a reconnect, the plugin opens the replacement connection before closing the
old one and resumes the same session from the last event it processed, so nothing
is skipped or offered twice (ADR-170, 2026-09-28 clarification). The replacement
connects on a helper thread, so pausing or stopping never waits on the network;
a handover interrupted that way resumes nothing. After a revoked start, no further
request uses the token, though one already in flight may finish. Any other loss, a
missed heartbeat acknowledgement, an Invalid Session, a failed resume, a changed
bot or application, or revocation stops intake and pauses the route; re-enable it
locally after checking the cause. Listening never starts when Discord reports no
Identify starts left for the day, because exceeding that limit makes Discord reset
the token, and it keeps Discord's five-second spacing between Identify calls.

Each reply is one Create Message. Discord's acceptance means stored, not read. A
refused message, for example after you leave every shared server, dispatches
nothing. A timeout, lost response or mismatched result remains `outcome_unknown`
and is never resent. The plugin follows Discord's announced rate-limit waits: it
waits up to five seconds before a send, and refuses a send without dispatching it
when Discord asked for longer.

## Core limitation: answer length

Core splits a long final answer into parts of up to 3,500 characters
(`branespace/app/services/governance/remote_channels/worker.py`), above Discord's
2,000-character limit. The plugin refuses any part that does not fit, Core then
sends no later part, and the answer stays in the conversation on the computer
running Branespace. With this release, an answer longer than about 1,900
characters (less with much punctuation, which escaping doubles) is not delivered
to Discord; status notices and most approval reviews are short enough. An approval
review that does not fit cannot be approved from Discord, and Branespace then does
not perform the action.

Proposal for Core: let a channel provider declare its per-message limit, for
example a bounded `max_message_units` returned with each inspected destination
and kept with the route, and have the answer splitter use it, measured in UTF-16
units. Until then this plugin refuses rather than splitting or shortening text
itself, because each part must keep Core's own durable send attempt.

## Discord facts this release relies on

Read on 2026-11-28 from Discord's documentation. The `discord.com/developers/docs`
pages now redirect to `docs.discord.com`:

- API v10 at `https://discord.com/api/v10`, `Authorization: Bot <token>`, the
  `DiscordBot ($url, $versionNumber)` User-Agent, snowflake ids as strings:
  https://docs.discord.com/developers/reference
- Get Gateway Bot and its `session_start_limit` (1,000 Identify calls a day;
  exceeding it ends every session and resets the token; one Identify per five
  seconds per `max_concurrency` bucket), the `?v=10&encoding=json` connection,
  Hello and heartbeats with jitter, zombied connections, Identify, intents
  (`DIRECT_MESSAGES` is `1 << 12`; "Content in DMs with the app" needs no Message
  Content intent), Resume to `resume_gateway_url`, close codes 1000 and 1001
  ending the session, 120 Gateway events a minute and 4,096-byte payloads:
  https://docs.discord.com/developers/events/gateway
- Hello, Identify, Ready, Resume, Reconnect, Invalid Session and Message Create
  (with `guild_id`, `member` and `channel_type`):
  https://docs.discord.com/developers/events/gateway-events
- Create Message (content up to 2,000 characters, `allowed_mentions`,
  `SUPPRESS_EMBEDS`), the message object, types, flags, references and snapshots:
  https://docs.discord.com/developers/resources/message
- Create DM and Get Current User: https://docs.discord.com/developers/resources/user
- Channel types (`DM` is 1, `GROUP_DM` is 3):
  https://docs.discord.com/developers/resources/channel
- Get Current Application (`owner`, `team`, `bot`):
  https://docs.discord.com/developers/resources/application
- Rate-limit headers, `429` and `retry_after`, the global limit and the invalid
  request limit (10,000 401, 403 or 429 answers per 10 minutes):
  https://docs.discord.com/developers/topics/rate-limits
- Gateway opcodes and close codes, HTTP status codes and JSON error codes
  (for example 50007 and 50278, no mutual servers):
  https://docs.discord.com/developers/topics/opcodes-and-status-codes
- **Public Bot** off means only the owner can add the bot:
  https://docs.discord.com/developers/topics/oauth2
- Direct messages fail without a shared server:
  https://support.discord.com/hc/en-us/articles/360060145013-Why-isn-t-my-DM-going-through
- Discord's Markdown:
  https://support.discord.com/hc/en-us/articles/210298617-Markdown-Text-101-Chat-Formatting-Bold-Italic-Underline

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`, from this folder:

```sh
PYTHONPATH=/path/to/branespace:. python3.14 -B -m unittest discover -s tests -t .
ruff check discord_channel tests
```

The tests cover routing and admission, the HTTP client and its rate-limit waits,
the WebSocket client against an in-process server, the Gateway session with its
heartbeats and reconnect handover, setup guidance with the opener chosen per
platform, provider contracts, the manifest and file hygiene, and the bounded
process runner and page opener. `native_process.py` and `native_open.py` are
byte-identical copies of the shared portable primitives used by the other channel
plugins. No test contacts Discord, uses a real token or opens a real page. These
are R&D checks, not release qualification.
