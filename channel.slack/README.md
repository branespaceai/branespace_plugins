# Branespace Slack channel

`ai.branespace.channel.slack` 0.4.0 is a standalone R&D plugin for talking to a
Branespace Agent from your Slack direct message with a Branespace app, including
one-use approvals. It is based on the Slack channel demo 0.1.0 and Accepted
ADR-170, and follows the iMessage and WhatsApp channel plugins' boundaries.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and the
storage of both Slack tokens. The plugin provides only the Slack transport and
fixed setup guidance. **A live Slack workspace has not been connected yet.** Unit
tests and a Core rehearsal use in-process fakes of Slack's Web API and Socket
Mode.

Find this plugin in the [Branespace Registry](https://registry.branespace.ai).
To install from a development checkout, pass the parent `branespace_plugins`
directory and Core's `plugins` directory as explicit source roots.

## Setup

Open **System → Modules → Slack** in the matching Web Shell:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. **Create Slack app** opens api.slack.com with this plugin's app manifest filled
   in (`slack_channel/app_manifest.json`): Socket Mode, the `/brane` command,
   `message.im` events and the bot scopes `chat:write`, `commands`, `im:history`,
   `im:read` and `users:read`. Choose a workspace you may install apps in; its
   policy may require administrator approval. If the page does not prefill, or
   the button is unavailable on this computer (see [Platforms](#platforms)), open
   https://api.slack.com/apps in any browser, choose **Create New App**, then
   **From a manifest**, and paste the contents of that file.
4. **Open Slack app settings** (or https://api.slack.com/apps directly): install
   the app to the workspace and copy the **Bot User OAuth Token** (`xoxb-`).
   Under **Basic Information → App-Level Tokens**, create a token with the
   `connections:write` scope (`xapp-`).
5. In **System → Settings → Connections**, add a **Slack Workspace** connection
   with both tokens and make it the default. Branespace stores them as ordinary
   connection secrets; the plugin's setup never sees them. Later, the token
   fields on the Slack module page can replace either one. Where Core's
   credential vault is unavailable, read the token note under
   [Platforms](#platforms) first.
6. Open the **Branespace** app in Slack and send it any message, so your direct
   message exists. Then choose **Another account**, **Choose a conversation**, your
   name, and a saved Agent Profile. Review submission, replies and approval-detail
   disclosure separately. The new route starts inactive.
7. Review the Profile's existing authority requirements locally, enable
   listening, and use **Send test message** to check the round trip in Slack.

Keep the computer running Branespace awake and online with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, webhook, tunnel, login item or background service:
Socket Mode and the Web API are outbound HTTPS/WSS connections to Slack.

## Platforms

The plugin is standard-library Python with no local helper, so setup always
reports it as ready to pair on macOS, Linux and Windows. It keeps no files of
its own, so there is no private folder to protect on any system. Only the two
browser buttons depend on the computer running Branespace:

- **macOS**: the buttons open pages with the system `/usr/bin/open`.
- **Linux**: the buttons use `xdg-open`, and only when the Core backend runs
  inside a desktop session (`DISPLAY` or `WAYLAND_DISPLAY` is set). On a
  headless server, over SSH or as a system service they are unavailable.
- **Windows**: the buttons open pages in the default browser through the
  Windows shell, without starting a subprocess.

When the buttons are unavailable, the setup page says so and shows the manual
path: open https://api.slack.com/apps in any browser, choose **Create New App**,
then **From a manifest**, and paste the contents of
`slack_channel/app_manifest.json`. The page gives that file's absolute path on the
computer running Branespace, which for an installed plugin is its staged copy. If
the path is very long or cannot be shown as plain text, the page names the file
instead. The plugin otherwise behaves the same on every system; the one
difference today is in Core, described in the token note below.

Test status: the unit tests pass on macOS and on Linux (a `python:3.14-slim`
container). Windows is implemented but has not been run on a real Windows
machine; its branches are covered only by tests with injected doubles. No
system has been checked against a live Slack workspace yet.

Token note (a Core limitation, outside this plugin): Core writes typed tokens to
its credential vault: the macOS Keychain, an encrypted vault for your account
on Windows, and on Linux the Secret Service of the desktop session that the
Branespace backend runs in, which must already be running with its default
collection unlocked. Where that vault is unavailable, such as on a Linux server
without a desktop session, saving typed tokens in the Connections settings
fails, and Core accepts read-only `env:` references instead. Set
`SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN` both where you run the command and in
the Core backend's environment, then run this with the same `--home` and
`--plugin-source-root` options you use with `branespace plugins`:

```sh
branespace connections onboard \
  --connection-type-id ai.branespace.channel.slack.connection.workspace \
  --display-name "Slack" --settings-json '{}' --set-default \
  --secret-refs-json '{"bot_token":"env:SLACK_BOT_TOKEN","app_token":"env:SLACK_APP_TOKEN"}'
```

Other processes running as the same user can read environment variables. This
path has not been exercised with this plugin yet.

## In Slack

Write ordinary requests in your direct message with the app. Slack treats any
message starting with `/` as a command, so Core's controls go through `/brane`:

- `Plan my afternoon` starts a turn (so does `/brane Plan my afternoon`).
- `/brane status` reports the current task state.
- `/brane cancel` requests cancellation; an already dispatched action may finish.
- `/brane new` starts a fresh conversation once the current turn is terminal.
- `/brane approve CODE` or `/brane deny CODE` decides only the displayed action.
  An approval message says `/approve CODE`: type it after `/brane `.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. Slack cannot grant new permissions, remember future
approvals, select other Profiles or administer the node.

Pairing authorizes one exact workspace, app, direct message and Slack user. Other
people, channels, threads, files, edits, bot messages and messages from other
workspaces are never requests. Replies are plain text: Slack mentions, links and
formatting in the Agent's output are shown literally and notify nobody.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library: a strict HTTPS client for the fixed `https://slack.com/api/` host and a
bounded RFC 6455 client that connects only to `wss://*.slack.com`. There are no
retries, redirects or proxies. Import and registration make no network calls.

Under ADR-170's 2026-09-28 amendment, the inspection, receive and send calls
resolve the default connection of this plugin's own **Slack Workspace**
connection type through Core's connection lifecycle. Setup calls receive no
credentials, and route settings contain only non-secret identities: workspace,
bot user, bot and app ids.

Listening starts at the live tail and acknowledges each Socket Mode envelope at
once. Messages older than the moment listening went live are never offered. When
Slack announces a connection refresh, the plugin opens a replacement for the same
verified app before the old one closes (ADR-170, 2026-09-28 clarification). Any
other disconnect, silent socket, identity change or revocation stops intake and
pauses the route; re-enable it locally after checking the cause.

Use each Slack app with one Branespace home, on one computer, and with no other
program: Slack may send each event to any one of the app's open connections
([Slack docs](https://docs.slack.dev/apis/events-api/using-socket-mode)), so a
second connection would take, acknowledge and drop messages meant for the
first. Within one Branespace backend, one conversation per Slack app listens.
While it does, choosing a conversation for that app is refused (Branespace says
the conversation list could not be read), and enabling another conversation of
that app pauses it at once and marks it as needing attention. Pause the
listening conversation first, or pair a second person with a second Slack app.
A connection attempt still running when listening stops keeps the app busy
until it ends. Another home, computer or program using the same app is neither
detected nor refused.

Each reply is one `chat.postMessage`. Slack's acceptance means posted, not read.
A refused post dispatches nothing. A timeout, lost response or mismatched result
remains `outcome_unknown` and is never resent. Text Slack would truncate is
refused rather than shortened.

Opening a setup page is bounded to 10 seconds and uses no shell and no relative
executable. On macOS, `/usr/bin/open` runs with a closed environment and its
process tree is killed when the run ends. On Linux, `xdg-open` runs detached in
its own session with only desktop-session variables, so a browser it starts is
never killed. On Windows, the shell call runs on its own thread. A page that may
have opened is reported as `outcome_unknown` and is never reopened
automatically. The stdlib `webbrowser` module is not used: without a display it
can pick a console browser that blocks the backend.

## Development evidence

Use Python 3.14 with the matching Core on `PYTHONPATH`:

```sh
PYTHONPATH=/path/to/branespace python3.14 -B -m unittest discover -s tests -t .
ruff check slack_channel tests
```

Run the same suite on macOS and on Linux; a `python:3.14-slim` container with
no network is enough. The plugin has 131 focused tests: routing and admission,
the Web API client, the WebSocket client against an in-process server, Socket
Mode handover and liveness, setup guidance, the manifest, the per-system browser
opener and the bounded process runner. Windows branches run on macOS and Linux
through injected doubles of the Windows APIs. No test contacts Slack, opens a
browser or uses real tokens. These are R&D checks, not release qualification.
