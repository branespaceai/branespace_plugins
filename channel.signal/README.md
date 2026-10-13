# Branespace Signal channel

`ai.branespace.channel.signal` 0.2.0 is a standalone R&D plugin for talking to a
Branespace Agent from your own Signal **Note to Self**, including one-use phone
approvals. It runs on macOS, Linux and Windows. It is based on the Signal channel
demo 0.1.0 and Accepted ADR-170, and follows the iMessage and WhatsApp channel
plugins' boundaries.

Core provides local setup and pairing, managed listening, original Agent
session/Run admission, action approval and canonical reply delivery. The plugin
provides only the Signal transport and its fixed native setup.

**A live phone round trip has not been verified yet, and neither has a real
signal-cli.** Unit tests and a Core rehearsal use a signal-cli double speaking its
JSON-RPC. The suite runs on macOS and on Linux (a container without a desktop).
**Windows support is implemented but untested on real Windows**: its branches run
only against injected test doubles.

[signal-cli](https://github.com/AsamK/signal-cli) is an **unofficial** Signal
client (GPL-3.0-or-later), installed separately and not bundled. Linking makes
the computer running Branespace a linked device of your account: signal-cli can
then read that account's new messages and metadata, not only Note to Self.
Signal changes can break old versions; keep it updated. A dedicated test account
is sensible for R&D.

## Platforms

The plugin needs signal-cli 0.14.0 or later. signal-cli's JVM build needs Java 25
or later; its native builds need no Java.

- **macOS.** Homebrew's signal-cli (a native build). The plugin looks in
  `/opt/homebrew/bin`, `/usr/local/bin`, then the Core process `PATH`.
- **Linux.** Homebrew on Linux, signal-cli's native Linux build, the JVM build or
  a distribution package. The plugin looks in `/home/linuxbrew/.linuxbrew/bin`,
  then the Core process `PATH`, then `/usr/local/bin/signal-cli` and
  `/opt/signal-cli` (where signal-cli's README installs the native build).
- **Windows.** signal-cli's JVM build with a Java 25 or later runtime. The plugin
  finds `<release>\bin\signal-cli.bat` on the Core process `PATH`, but never runs
  it: a `.bat` file hands every argument to `cmd.exe` to parse again. Instead it
  runs `java.exe` directly, as that script would: `--enable-native-access=ALL-UNNAMED`,
  `-classpath <release>\lib\*` and signal-cli's main class `org.asamk.signal.Main`.
  Java comes from `JAVA_HOME\bin\java.exe` when `JAVA_HOME` is an absolute path
  and that file exists, otherwise from the first `java.exe` on `PATH`. signal-cli
  documents no fixed Windows install folder, so only `PATH` is searched. A release
  whose `lib` folder holds more than one `signal-cli-*.jar`, as when one release
  is extracted over another, is refused before Java runs, since `lib\*` would load
  the mixed jars in an unspecified order: extract each release into its own
  folder. If your Windows user profile path, which holds the plugin's state
  folder, contains characters outside the system ANSI code page, signal-cli may
  not start; linking and listening then fail closed.

Every found signal-cli is checked with `--version` and pinned by path and SHA-256.
On Windows the pin is that release's `signal-cli.bat`. The pin covers that one
file only: for a JVM build, the jars in its `lib` folder and the Java runtime are
not hashed. The plugin never upgrades signal-cli; after you update it, pair the
conversation again.

## Setup

Open **System > Modules > Signal** in the matching Web Shell. The trusted host
guides local setup:

1. Configure a working saved function-tool Agent Profile, including its model,
   computer resource and optional tool connections.
2. Install, enable and activate this plugin through `branespace plugins`, using
   this folder's parent as an explicit `--plugin-source-root` alongside Core and
   the Profile's other catalogs.
3. Check this computer, then install signal-cli if it is missing:
   - **macOS:** with Homebrew installed, the module offers a separately reviewed
     **Install signal-cli** (`brew install signal-cli`). Otherwise install
     Homebrew first, or run `brew install signal-cli` yourself.
   - **Linux:** with Homebrew on Linux installed in its default prefix, the same
     reviewed action runs its `brew install signal-cli`. Otherwise follow
     signal-cli's README: extract the native Linux build to `/opt` and link it
     into `/usr/local/bin`, or do the same with the JVM build and a Java 25 or
     later runtime. A distribution package on `PATH` also works. For the JVM
     build, an absolute `JAVA_HOME` is passed through to signal-cli.
   - **Windows:** download the JVM build (`signal-cli-<version>.tar.gz`) from
     <https://github.com/AsamK/signal-cli/releases>, extract it (Windows 10 and
     later include `tar`), add its `bin` folder to the `PATH` that the Core
     process sees, and install a Java 25 or later runtime. Nothing is installed
     automatically on Windows.
4. **Link Signal** opens a private, script-free QR code page in your default
   browser. The plugin draws the code itself, in pure Python. On your phone:
   Signal > Settings > Linked devices > Link new device, then scan it within
   about three minutes. This computer joins your account as the linked device
   **Branespace**; nothing is sent. The module then shows the linked number:
   check that it is yours. Anyone who scans the page first could link *their*
   account to this computer instead. Link Signal is offered only when setup can
   open a browser on the computer running Branespace.
   - macOS opens the page with `open`, Windows with the default handler for
     `.html` files.
   - Linux uses `xdg-open`, and only inside a graphical desktop session
     (`DISPLAY` or `WAYLAND_DISPLAY` set for the Core process). Without one,
     Link Signal is unavailable and setup says why. The page lives
     in the system temporary folder, usually `/tmp`. A browser installed as a
     Snap or Flatpak may be unable to open pages there. Then make a
     non-sandboxed browser the default for linking, or start Branespace with
     `TMPDIR` set to a folder that browser can read.
5. Choose **My own account (chat with myself)** and a saved Agent Profile. Review
   submission, replies and approval-detail disclosure separately. The new route
   starts inactive. Other conversation types are not supported yet; choosing
   another account lists nothing.
6. Review the Profile's existing authority requirements locally, then enable
   listening, and use **Send test message** to check the round trip on your phone.

Keep the computer awake and online with the Core backend running. Closing the
module window does not stop the backend-owned listener. There is no public
listener, tunnel, login item or background service. Signal removes linked
devices that stay offline for about a month.

**Delete local Signal keys** removes this computer's Signal data without
contacting Signal; then remove **Branespace** in Signal > Settings > Linked
devices on your phone. signal-cli cannot unlink itself. The conversation must be
paused first.

Native setup uses closed capability contracts: low-risk `channel.setup.inspect`
and critical-risk `channel.setup.action`. Each effect needs an exact local review
of a fixed action; there is no arbitrary command, URL, package or argument.
Processes have deadlines and output limits, raw output is discarded, and
uncertain installation or linking results are never retried automatically.

## Phone interaction

In **Note to Self**, start every request with `!brane `, including controls.
Replies begin with `[Branespace]` and cannot loop back as requests. Ordinary notes
without the prefix stay private notes.

- `!brane Plan my afternoon` starts a turn.
- `!brane /status` reports the current task state.
- `!brane /cancel` requests cancellation; an already dispatched action may finish.
- `!brane /new` starts a fresh conversation once the current turn is terminal.
- `!brane /approve CODE` or `!brane /deny CODE` decides only the displayed action.

The random eight-character code is single-use, expires within five minutes and
has a five-attempt limit. The phone cannot grant new permissions, remember future
approvals, select other Profiles or administer the node.

Note to Self authorizes **every device linked to that Signal account**: your
phone, Signal Desktop and any other linked device. It is not a per-phone identity.

One turn runs at a time. Offline and busy messages are not queued. Keep
disappearing messages off in Note to Self: disappearing messages are ignored, so
they never become lasting Branespace history. Attachments, stickers, quotes,
reactions, edits, mentions, polls, deletions, stories and groups are never
requests. Messages sent before listening went live are ignored.

## Ownership and failure behavior

The plugin imports only versioned public plugin APIs. Import and registration do
not start signal-cli, read keys or contact Signal. The three transport providers
have registered high risk and require dedicated Core custody. Core owns pairing,
canonical events and branes, conversation history, Profile grants, approval
consumption and disclosure. The plugin never receives a Core bearer or private
service API.

signal-cli must never run twice over the same keys, so each route's replies use
its listener's live session rather than a separate process per send (ADR-170,
2026-09-28 clarification). No session exists without active receive custody; each
send is one attempt, and a send without a live session dispatches nothing.

The plugin speaks signal-cli's JSON-RPC over stdio with strict frame bounds,
drops error messages and stderr, and runs it with a closed environment,
`--trust-new-identities on-first-use` (never `always`) and attachment, story,
avatar and sticker downloads off. No shell is used and every program is started
by absolute path. signal-cli remains trusted same-user code with network access
to Signal; nothing here is an OS sandbox.

Each child process gets its own process group. When a deadline passes or a
session ends, the whole process tree is stopped: on macOS and Linux with a
process-group signal, on Windows with `taskkill /T /F`. On Windows a descendant
whose parent has already exited cannot be found that way and may keep running;
Job Objects, which would close this gap, are not used. Windows also has no
graceful stop signal: closing a session first sends end-of-input so signal-cli
can save its state, but a timeout or protocol loss kills it at once.

Listening starts at the live tail. If signal-cli exits or its output breaks, intake
stops and the route pauses; there is no automatic restart. Re-enable it locally
after checking the cause. signal-cli reconnects its own network connection
internally; the plugin cannot observe those gaps. A send is `accepted` only when
signal-cli reports exactly one successful sync to your own devices; that means
Signal took the message, not that it was read. Any other result, a timeout or a
lost signal-cli remains `outcome_unknown` and is never resent.

## Data and privacy

All plugin state lives outside every Branespace home, in a per-user folder:

- macOS: `~/Library/Application Support/Branespace/Signal/` (mode 0700)
- Linux: `$XDG_DATA_HOME/branespace/signal/`, by default
  `~/.local/share/branespace/signal/` (mode 0700)
- Windows: `%LOCALAPPDATA%\Branespace\Signal\`. Windows has no 0700 mode: the
  folder is protected only by the per-user profile ACL it inherits (you, SYSTEM
  and Administrators). The plugin neither sets nor checks that ACL.

Inside it:

- `devices/<id>/`: signal-cli's data folder for the linked device, with the
  account's keys and signal-cli's own state, plus the linked identity the plugin
  records. **The keys grant access to your account.** They are not encrypted by
  the plugin (use full-disk encryption: FileVault, BitLocker or LUKS), are never
  placed in settings, logs, errors or Branespace snapshots, and must not be
  shared. signal-cli may keep message metadata and a send log there.

Route settings contain only non-secret identity pins: the signal-cli path and
digest, and the device id. Core keeps the conversation canonically. Linking pages
live in a private temporary folder (0700 on macOS and Linux; on Windows, in
`%TEMP%`, protected by the same per-user profile ACL) and are deleted when linking
ends. On Windows a page that a browser still holds open may be left behind; it
holds only that session's link code, which nothing answers once signal-cli has
exited. The QR code is drawn in Python. The link URI goes back to signal-cli only over its
stdin and is never placed in a command line; the browser receives only the QR
image, through the private page.

## Development evidence

Use Python 3.14 with the matching Core available:

```sh
python3.14 -B -m unittest discover -s tests -t .
ruff check signal_channel tests
```

The plugin has 123 focused tests: routing and admission, JSON-RPC framing, session
custody, linking, the QR encoder (checked against ISO/IEC 18004 tables and
symbols captured from macOS CoreImage, and read back by CoreImage on macOS),
native setup per platform, signal-cli discovery and identity per platform,
device storage per platform and provider contracts. They run a signal-cli double
as a real subprocess; no test runs signal-cli, contacts Signal or reads real
keys. All 123 pass on macOS; on Linux 122 pass and the macOS-only QR read-back is
skipped. The Windows branches (the java.exe launcher, `PATH` and `JAVA_HOME`
discovery, the mixed-release refusal, setup hints, the state folder, junctions,
device removal while a lock file is open, and the page opener and its probe) are
exercised only through injected doubles on macOS and Linux. These are R&D
checks, not release qualification.
