# Branespace WhatsApp channel

`ai.branespace.channel.whatsapp` 0.3.0 is a standalone R&D plugin for talking to a
Branespace Agent from your own WhatsApp **Message yourself** chat, including
one-use phone approvals. It is based on the WhatsApp channel demo 0.1.0 and
Accepted ADR-170, and follows the iMessage channel plugin's boundaries.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval and canonical reply delivery. The plugin
provides only the WhatsApp transport and its fixed native setup.
**A live phone round trip has not been verified yet.** Unit tests and a Core
rehearsal use a helper double; linking was checked only up to WhatsApp issuing a
QR code, on macOS.

Baileys is an **unofficial** WhatsApp client. WhatsApp may restrict accounts that
use one, and protocol changes can break it without notice. A dedicated test
account is sensible for R&D.

## Platforms

The plugin supports macOS, Linux and Windows, on the computer that runs the Core
backend. Whether Core itself, and the Agent Profile's resources, run on that
platform is outside this plugin.

- **macOS and Linux**: the automated tests run on both, with real child
  processes, locks and permissions.
- **Windows**: implemented, but **not yet tested on a real Windows computer**.
  The Windows code paths are covered only by tests that simulate the Windows
  APIs (process creation flags, `taskkill`, `msvcrt` locks, `os.startfile`).

Upgrading from 0.1.0: this release changes the helper sources, so its helper
digest changes. Use **Install WhatsApp helper** again after upgrading. A route
paired with 0.1.0 pins the old digest and must be paired again; the linked
device and its keys stay valid, and the macOS state folder is unchanged. (No
route had been paired with 0.1.0 when this release was made.)

## Setup

Open **System > Modules > WhatsApp** in the matching Web Shell. The trusted host
guides local setup:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. Check this computer. The plugin needs Node.js 22.13 or later (see
   [Node.js per platform](#nodejs-per-platform)). It pins the resolved
   executable and its SHA-256, and never upgrades Node.js.
4. **Install WhatsApp helper** runs `npm ci` from this release's lockfile into a
   private folder, with package install scripts and peer/optional media libraries
   disabled (Baileys 7.0.0-rc14, pino 9.14.0, qrcode 1.5.4 and their locked
   dependencies). The installed tree is pinned by digest. Nothing connects to
   WhatsApp.
5. **Link WhatsApp** opens a private, script-free QR code page in your default
   browser (see [Opening the link page](#opening-the-link-page)). On your phone:
   WhatsApp > Settings > Linked devices > Link a device, then scan it within
   about three minutes. This computer becomes a linked device of that account;
   nothing is sent. The module then shows the linked number: check that it is
   yours. Anyone who scans the page first could link *their* account to this
   computer instead. The phone lists the device as Mac OS, Windows or Ubuntu
   (Baileys' fixed presets; every Linux appears as Ubuntu).
6. Choose **My own account (chat with myself)** and a saved Agent Profile.
   Review submission, replies and approval-detail disclosure separately. The new
   route starts inactive. Other conversation types are not supported yet; choosing
   another account lists nothing.
7. Review the Profile's existing authority requirements locally, then enable
   listening, and use **Send test message** to check the round trip on your phone.

Keep the computer running Branespace awake and online with the Core backend
running. Closing the module window does not stop the backend-owned listener.
There is no public listener, tunnel, login item or background service.

**Unlink this computer** asks WhatsApp to remove the linked device, then deletes
its local keys; if WhatsApp does not confirm, the keys are kept and the outcome
is uncertain. **Delete local WhatsApp keys** removes them without contacting
WhatsApp; also remove the device on your phone. Both require the conversation
to be paused first.

Native setup uses closed capability contracts: low-risk `channel.setup.inspect`
and critical-risk `channel.setup.action`. Each effect needs an exact local review
of a fixed action; there is no arbitrary command, URL, package or argument.
Processes have deadlines and output limits, raw output is discarded, and
uncertain installation or linking results are never retried automatically.

### Node.js per platform

The plugin looks for Node.js in fixed places first, then on the Core process
`PATH` (absolute answers only), then in nvm's `~/.nvm/versions/node` (macOS and
Linux). npm must sit beside the chosen Node.js.

- **macOS**: `/opt/homebrew/bin/node`, `/usr/local/bin/node`. If Node.js is
  missing and Homebrew is installed, setup offers **Install Node.js**, a
  separately reviewed `brew install node`. Otherwise install it from nodejs.org
  or with Homebrew.
- **Linux**: `/usr/local/bin/node`, `/usr/bin/node`, and Homebrew on Linux
  (`/home/linuxbrew/.linuxbrew/bin/node` or `~/.linuxbrew/bin/node`). With
  Homebrew on Linux installed, setup offers the same **Install Node.js** action.
  Otherwise install Node.js 22.13 or later from nodejs.org or with a version
  manager such as nvm. Distribution packages are often older than 22.13. npm is
  found in `<prefix>/lib/node_modules/npm` and in Debian's
  `/usr/share/nodejs/npm`; some distributions ship npm as a separate package.
- **Windows**: `%ProgramFiles%\nodejs\node.exe`, then `PATH`. Install Node.js
  from nodejs.org or with `winget install OpenJS.NodeJS.LTS`. npm is found in
  `<node folder>\node_modules\npm`. Nothing is installed for you on Windows.

### Opening the link page

The QR page is a private file in a new folder in the system temporary folder,
deleted when linking ends. It is opened as follows:

- **macOS**: `/usr/bin/open`.
- **Linux**: an absolute `xdg-open`, only when the Core backend runs inside a
  graphical session (`DISPLAY` or `WAYLAND_DISPLAY` set). On a headless server,
  or with Core started outside the desktop session (for example over SSH or as a
  system service), the page cannot open, so setup does not offer **Link
  WhatsApp** and the Linked device check says why.
  The temporary folder is `/tmp` unless `TMPDIR` is set. Browsers installed as
  Snap or Flatpak packages (for example Firefox on recent Ubuntu) may be unable
  to open pages there. If the page does not load, make a browser from your
  distribution's packages the default browser for the link step.
- **Windows**: `os.startfile`, which opens the page with the default handler for
  `.html` files.

## Phone interaction

In your **Message yourself** chat, start every message with `!brane `, including
controls. Replies begin with `[Branespace]` and cannot loop back as requests.

- `!brane Plan my afternoon` starts a turn.
- `!brane /status` reports the current task state.
- `!brane /cancel` requests cancellation; an already dispatched action may finish.
- `!brane /new` starts a fresh conversation once the current turn is terminal.
- `!brane /approve CODE` or `!brane /deny CODE` decides only the displayed action.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. The phone cannot grant new permissions, remember future
approvals, select other Profiles or administer the node.

Self-chat authorizes **every device linked to that WhatsApp account**: your phone,
other linked computers and WhatsApp Web sessions. It is not a per-phone identity.

One turn runs at a time. Offline and busy messages are not queued. Media,
captions, reactions, edits, quoted replies, identified forwards, view-once
messages, groups, broadcasts and newsletters are never requests. Send a new
request a moment after enabling: messages stamped in the same second the
connection went live are ignored.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs. Import and registration do
not start Node.js, read keys or contact WhatsApp. The three transport providers
have registered high risk and require dedicated Core custody. Core owns pairing,
canonical events and branes, conversation history, Profile grants, approval
consumption and disclosure. The plugin never receives a Core bearer or private
service API.

WhatsApp allows one live connection per linked device, so each route's replies
use its listener's live session rather than a separate helper per send (ADR-170,
2026-09-28 clarification). No session exists without active receive custody; each
send is one attempt, and a send without a live session dispatches nothing.

The helper speaks strict bounded JSON-RPC over stdio. It runs under Node's
permission model (`--permission`, `--no-addons`) with file access limited to its
own folder and one device folder, and with a closed environment. That is an
authority reduction, not an OS sandbox: the helper remains trusted same-user code
with network access to WhatsApp.

Setup commands and the helper start in their own process group and are ended
as a tree on timeout or stop. On macOS and Linux that is a process-group kill.
On Windows the child gets a new process group without a console window, and the
tree kill is `%SystemRoot%\System32\taskkill.exe /T /F`. Windows finds
descendants only through a living parent, so a descendant whose parent has
already exited can survive; Job Objects are not used. The one exception is the
Linux page opener: `xdg-open` runs detached, so a browser it starts is never
killed.

Listening starts at the live tail: messages WhatsApp delivers from the offline
backlog are discarded. Loss of the connection, account or alias drift, overflow
or revocation stops intake and pauses the route; there is no automatic reconnect.
Re-enable it locally after checking the cause. A helper acknowledgement means
WhatsApp accepted the message, not that it was delivered or read. Timeouts and
lost acknowledgements remain `outcome_unknown` and are never resent.

## Data and privacy

All plugin state lives outside every Branespace home, in a per-user folder:

| Platform | Folder |
| --- | --- |
| macOS | `~/Library/Application Support/Branespace/WhatsApp/` |
| Linux | `$XDG_DATA_HOME/branespace/whatsapp/` (default `~/.local/share/branespace/whatsapp/`) |
| Windows | `%LOCALAPPDATA%\Branespace\WhatsApp\` |

- `devices/<id>/`: the linked device's WhatsApp and Signal keys, in Baileys'
  multi-file layout with atomic writes. **They grant access to your account.**
  They are not encrypted by the plugin (use full-disk encryption: FileVault,
  BitLocker or LUKS), are never placed in settings, logs, errors or Branespace
  snapshots, and must not be shared.
- `helper/<release>/`: the installed helper and its locked dependencies.

On macOS and Linux these folders are mode 0700 and owned by you. Windows has no
such mode: the folders rely on the per-user profile ACL of `%LOCALAPPDATA%`
(you, SYSTEM and Administrators), which the plugin neither sets nor verifies.
On every platform the plugin refuses a state folder, `creds.json` or lock file
that is itself a symlink or junction.

Route settings contain only non-secret identity pins: Node.js path and digest,
helper digest, device id and the account's alias. No message content is stored
by the plugin; Core keeps the conversation canonically. Linking pages live in a
private temporary folder and are deleted when linking ends.

## Development evidence

Use Python 3.14 with the matching Core available, and Node.js 22.13+:

```sh
python3.14 -B -m unittest discover -s tests -t .
node --test tests/messages.test.mjs
ruff check whatsapp_channel tests
```

The plugin has 210 Python tests (routing, RPC framing, session custody, linking,
native setup, helper identity, device storage, provider contracts, and the
portable process, stdio, state and page-opener modules with their Windows
branches) and 7 Node tests for message normalization. On macOS and on Linux one
test is skipped: each OS skips the other's real opener check. Python tests use a
helper double and never start Node.js, contact WhatsApp or read real keys. These
are focused R&D checks, not release qualification.

Dependency licenses remain with their packages (Baileys is MIT; its `libsignal`
dependency is GPL-3.0).
