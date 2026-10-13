# Branespace Microsoft Teams channel

`ai.branespace.channel.teams` 0.2.0 is a standalone R&D plugin for talking to a
Branespace Agent from your personal chat with your own Teams bot, including
one-use approvals. It is based on the Teams channel demo 0.1.0 and Accepted
ADR-170 with its owner-approved 2026-09-28 push-delivery amendment, and follows
the other channel plugins' boundaries.

It runs on macOS, Linux and Windows. Its tests pass on macOS and on Linux.
**Windows is implemented but has not been tested on a real Windows computer**;
its branches are covered only by tests that substitute Windows' process and
shell calls. Platform support here covers this plugin only: the Agent Profile's
computer resource comes from Core and its own plugins.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval, canonical reply delivery and storage of
the bot's client secret. The plugin provides only the Teams transport and fixed
setup guidance. **A live Microsoft 365 tenant has not been connected yet.** Unit
tests and a Core rehearsal use a locally generated signing key and fakes of
Microsoft's endpoints; the listener itself runs for real on loopback.

Teams delivers bot messages only by HTTPS push to a public endpoint, and
Microsoft forbids polling chats more than once a day. So this channel needs a
Microsoft Dev Tunnel that you run: **anyone who learns the tunnel URL can reach
the listener on the computer running Branespace while it runs.** Only
Microsoft-signed requests are processed.

## Setup

You need a work or school Microsoft 365 tenant that lets you register an app and
upload a custom Teams app (your administrator may have to allow it). Open
**System → Modules → Microsoft Teams** in the matching Web Shell:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. On the computer running Branespace, install Microsoft's `devtunnel` tool
   with the command Microsoft documents for your system
   ([Dev Tunnels quickstart](https://learn.microsoft.com/azure/developer/dev-tunnels/get-started)):

   - macOS (Homebrew): `brew install --cask devtunnel`
   - Windows: `winget install Microsoft.devtunnel`
   - Linux: `curl -sL https://aka.ms/DevTunnelCliInstall | bash`

   Then create the tunnel once in a terminal (on Windows, PowerShell or Command
   Prompt), and keep `devtunnel host` running while you use Teams:

   ```sh
   devtunnel user login
   devtunnel create -a
   devtunnel port create -p 3978
   devtunnel host
   ```

   Without a browser on that computer, `devtunnel user login -d` signs in with
   a device code instead. Note the `https://…-3978.….devtunnels.ms/` URL that
   `devtunnel host` prints. Anonymous access is required because Microsoft's
   service cannot sign in to the tunnel.
4. **Open Teams Developer Portal** opens bot management
   (`https://dev.teams.microsoft.com/bots`) in your browser; where Branespace
   cannot open a browser, setup shows that address instead. Create a bot for your
   organization only (single tenant), add a client secret, and set its endpoint
   to the tunnel URL followed by `api/messages`. Add the bot to a Teams app with
   the personal scope and install that app for yourself. Microsoft's Teams CLI
   (`teams app create --teams-managed --sign-in-audience myOrg`) does the same.
5. In **System → Settings → Connections**, add a **Teams Bot** connection with the
   directory (tenant) ID, the bot's app (client) ID and the client secret
   **value**, and make it the default. Branespace stores the secret as an ordinary
   connection secret; setup never sees it.
6. Choose **Another account**, **Choose a conversation** and confirm, then send
   your bot any message in Teams within 45 seconds. Choose your name and a saved
   Agent Profile. Review submission, replies and approval-detail disclosure
   separately. The new route starts inactive.
7. Review the Profile's existing authority requirements locally, enable
   listening, and use **Send test message** to check the round trip in Teams.

Keep the computer running Branespace awake and online with the Core backend
and `devtunnel host` running. Closing the module window does not stop the
backend-owned listener.

## Platform notes

- **macOS.** The Developer Portal opens with `/usr/bin/open`.
- **Linux.** The Developer Portal opens with `xdg-open`, and only from a
  graphical desktop session (`DISPLAY` or `WAYLAND_DISPLAY` set). On a server
  without one, or without `xdg-open`, the action is unavailable and setup names
  the address instead. Only a web address is opened, never a local file, so the
  Snap and Flatpak browser limits on files in `/tmp` do not apply.
- **Windows (untested on real Windows).** The Developer Portal opens through the
  Windows shell (`os.startfile`), without a subprocess. The listener child gets
  its own process group and no console window. If it ever ignores the end of
  its input, it is stopped with `taskkill /T /F`, which cannot reach a
  descendant whose parent has already exited. The listener starts no process
  of its own; run from a virtual environment, the venv's `python.exe` is a
  launcher whose child is the real interpreter, reached while the launcher
  lives. The listener socket takes exclusive use of port 3978
  (`SO_EXCLUSIVEADDRUSE`), so no other program can bind that port while it
  listens; a restart right after listening may briefly fail with
  `port_unavailable` while old connections close.
- **Every system.** The plugin keeps no files, so nothing depends on folder
  permissions (on Windows these would rest on the per-user profile's access
  control list). The client secret stays in Branespace's connection store.

## In Teams

Write ordinary requests in your personal chat with the bot:

- `Plan my afternoon` starts a turn.
- `/status` reports the current task state.
- `/cancel` requests cancellation; an already dispatched action may finish.
- `/new` starts a fresh conversation once the current turn is terminal.
- `/approve CODE` or `/deny CODE` decides only the displayed action.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. Teams cannot grant new permissions, remember future
approvals, select other Profiles or administer the node.

Pairing authorizes one bot, one tenant, one personal chat and one Entra user.
Other people's messages are ignored without any reply. Group chats, channels,
files, cards, edits, reactions, replies and mentions are never requests. Replies
are plain text.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs and the Python standard
library. Import and registration make no network calls.

The listener binds `127.0.0.1:3978` only while choosing a conversation or
listening. It runs in a separate Python process started with `-I -S`, without
Core modules, Core authority or the client secret (ADR-170, 2026-09-28
amendment). Of Branespace's environment the child gets only a fixed set of
system and profile variables, never proxies, secrets or any other variable; it
runs with the filesystem root as its working directory in its own process
group. It answers only `POST /api/messages`, and
reads no request body before the Bot Framework token verifies: RS256 against
Microsoft's published keys, issuer, audience (your bot), validity with five
minutes' skew, the `serviceUrl` claim and the `msteams` endorsement. Bodies are
limited to 256 KiB, connections to 8 at a time with a 10-second timeout, and
nothing is logged.
Signing keys come only from Microsoft's fixed metadata URLs and are refreshed
daily or when a token names a new key. Verified activities are still untrusted
evidence for the plugin's own route checks.

Outbound, the plugin gets a client-credentials token from
`login.microsoftonline.com/<tenant>` and sends only to allowlisted
`smba.trafficmanager.net` service URLs, so the token never goes anywhere else.
There are no proxies, redirects or retries. Under ADR-170's 2026-09-28
amendment, the inspection, receive and send calls resolve the default **Teams
Bot** connection through Core's connection lifecycle; setup calls receive none.

Microsoft pushes each message once. While the listener or tunnel is down,
messages are lost rather than queued, and a tunnel outage is not visible here.
Messages from before listening went live are ignored. Each reply is one message:
Teams' acceptance means posted, not read. A refusal dispatches nothing. A
timeout, lost response or unclear result remains `outcome_unknown` and is never
resent.

The plugin keeps no files. Route settings contain only non-secret identities:
the tenant ID, the bot's client ID and the chat's service URL. Messages pass
through Microsoft's cloud and your Dev Tunnel.

## Development evidence

Use Python 3.14 with the matching Core available:

```sh
python3.14 -B -m unittest discover -s tests -t .
ruff check teams_channel tests
```

The plugin has 115 focused tests: token verification, the real isolated
listener over loopback, routing and admission, the outbound client, setup
guidance per system, provider contracts, and the shared process and page-opening
modules. They sign tokens with a key generated only for the tests; no test
contacts Microsoft or uses real credentials. The suite passes on macOS and on
Linux (Python 3.14 in a container without network). Windows branches run
through doubles of Windows' process, `taskkill`, socket and shell calls on those
hosts, never on Windows itself. These are R&D checks, not release
qualification.
