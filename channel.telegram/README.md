# Branespace Telegram channel

`ai.branespace.channel.telegram` 0.3.0 is a standalone R&D plugin for talking to
a Branespace Agent from your private chat with your own Telegram bot, including
one-use approvals. It is based on the Telegram channel demo 0.1.0 and Accepted
ADR-170, and follows the iMessage, WhatsApp and Slack channel plugins' boundaries.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and storage of
the bot token. The plugin provides only the Telegram transport and fixed setup
guidance. **A live Telegram bot has not been connected yet.** Unit tests and a
Core rehearsal use in-process fakes of the Bot API.

Find this plugin in the [Branespace Registry](https://registry.branespace.ai).
To install from a development checkout, pass the parent `branespace_plugins`
directory and Core's `plugins` directory as explicit source roots.

## Platforms

The plugin is written for macOS, Linux and Windows. It installs nothing and
keeps no files of its own: the transport is standard-library HTTPS, and Core
holds the bot token. Setup is ready on every computer. Only the **Open
BotFather** button depends on the computer running Branespace:

- macOS: it opens the page with `/usr/bin/open`.
- Linux: it opens the page with `xdg-open`, and only inside a graphical desktop
  session (`DISPLAY` or `WAYLAND_DISPLAY` is set). On a server, over SSH, or
  without `xdg-open`, the button is unavailable and the module page shows
  `https://t.me/BotFather` for you to open yourself. Setup continues normally.
- Windows: it opens the page through the Windows shell's default handler,
  without starting a child process. This is implemented and covered by tests
  that simulate Windows, but it has not been run on real Windows.

The unit tests pass on macOS and on Linux (a `python:3.14-slim` container).

Pairing needs an Agent Profile whose computer resource is ready and advertises
a shell. Core provides one on macOS, Linux and Windows; on Linux, Core's
computer resource starts only where Branespace runs on a Python build it has
verified.

The **Bot token** field on the module page stores the token in Core's
credential vault: the macOS Keychain, an encrypted vault for your account on
Windows, and on Linux the Secret Service of the desktop session that the
Branespace backend runs in, which must already be running with its default
collection unlocked. Where the vault is unavailable, such as on a Linux server
without a desktop session, Core can instead read the token from the backend's
environment through a read-only reference such as `env:TELEGRAM_BOT_TOKEN`,
entered under **System > Settings > Connections**, **Use an existing vault
reference**, or passed with `--secret-refs-json`. Programs running as your user
can read that environment. This path has not been exercised with this plugin.

Core installs plugins on Windows, but this plugin has not yet run there.

## Setup

Open **System > Modules > Telegram** in the matching Web Shell:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. **Open BotFather** opens `https://t.me/BotFather` in your browser or the
   Telegram app. Where no browser can be opened from this computer (see
   Platforms), open that address yourself. Send it `/newbot`, choose a name and
   a username ending in `bot`, and copy the token it replies with. Use a bot
   for Branespace alone: a bot with a webhook, or one another program is
   reading, cannot be used, and this plugin never changes either.
4. Paste the token into the **Bot token** field on the Telegram module page.
   Branespace stores it as the default **Telegram Bot** connection secret; the
   plugin's setup never sees it. Where Core's credential vault is unavailable,
   see Platforms for the alternative.
5. In Telegram, open your bot and tap **Start** or send it any message. Within a
   day, choose **Another account**, **Choose a conversation**, your name and a
   saved Agent Profile. Review submission, replies and approval-detail disclosure
   separately. The new route starts inactive.
6. Review the Profile's existing authority requirements locally, enable
   listening, and use **Send test message** to check the round trip in Telegram.

Keep the computer running Branespace awake and online, with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook, tunnel, login item or background service:
the Bot API is reached only through outbound HTTPS long polling.

## In Telegram

Send ordinary requests as new messages in your chat with the bot:

- `Plan my afternoon` starts a turn.
- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` or `/deny CODE` decides only the displayed action. Telegram
  shows `/approve` as a tappable command, but tapping it sends no code and is
  ignored: type or paste the whole line.

A command may also name your bot, such as `/status@YourBot`. Other commands,
including `/start`, are ignored. The random eight-character code is single-use,
expires within five minutes and has a five-attempt limit. Telegram cannot grant
new permissions, remember future approvals, select other Profiles or administer
the node.

Pairing authorizes one exact bot and Telegram user. Anyone who finds your bot can
message it under any display name, so each conversation is listed by its unique
`@username` first, or by numeric id when there is none. Choose by your own
username, and choose none if two entries look alike. Other people's messages are
ignored without any reply. Replies, forwards, edits, media, captions, groups and
channels are never requests.
Replies are plain text with link previews off. Telegram may show links,
usernames and commands in the Agent's output as tappable, but they notify nobody.

Telegram limits a message to 4,096 characters. Core splits long answers, but an
approval review is one compact message that must show the action's complete
arguments. If those alone do not fit, the action cannot be approved from
Telegram, and Branespace then does not perform it.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for the fixed `https://api.telegram.org` host,
with TLS 1.2 or later and no retries, proxies or redirects. The Bot API carries
the token in the request path, so it goes only to that host. No URL, token or
Telegram error description appears in any result, log or error. Import and
registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Telegram Bot** connection
type through Core's connection lifecycle. Setup calls receive no credentials,
and route settings contain only the non-secret bot id.

Choosing a conversation reads the updates Telegram still holds for the bot
without confirming them, and lists only private chats with people, by username
and profile name. Listening starts at the live tail: nothing sent before it went
live is ever offered. Each batch is confirmed only after every update in it was
handed to Core. A failed read repeats the same unconfirmed position at most three
times over about seven seconds (ADR-170, 2026-09-28 clarification), so nothing
is skipped or replayed. A refusal, a revoked token, a webhook, another program
reading the same bot or persistent failure stops intake and pauses the route;
re-enable it locally after checking the cause.

One conversation per bot can listen on this computer. While it listens,
choosing a conversation for that bot is refused, because a second reader would
end the listener's poll. Pause listening first.

Each reply is one `sendMessage`. Telegram's acceptance means stored, not read. A
refused message, for example after you block the bot, dispatches nothing. A
timeout, lost response or mismatched result remains `outcome_unknown` and is
never resent. Text over Telegram's limit is refused rather than shortened.

Bot chats are Telegram cloud chats, not end-to-end encrypted: Telegram can read
the messages you exchange with the bot.

## Development evidence

Use Python 3.14 with the matching Core available:

```sh
python3.14 -B -m unittest discover -s tests -t .
ruff check telegram_channel tests
```

Run the same command on Linux to cover the Linux branches for real. The plugin
has 116 focused tests: routing and admission, the Bot API client, long polling
with its bounded repeats, setup guidance with the opener chosen per platform,
provider contracts, and the bounded process runner and page opener.
`native_process.py` and `native_open.py` are copies of a shared portable
reference used by the other channel plugins. One test skips on each system,
because it needs the other system's real opener. Windows branches run only
against injected doubles on macOS and Linux. No test contacts Telegram, uses a
real token or opens a real page. These are R&D checks, not release
qualification.
