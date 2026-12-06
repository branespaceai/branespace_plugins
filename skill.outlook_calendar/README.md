# Outlook Calendar skill (curl and Microsoft Graph)

This plugin is a Branespace Agent skill that lets an Agent read your Outlook
calendars and add simple events, in a Microsoft 365 work or school account
or a personal Outlook.com account. The skill teaches the Agent to run curl,
the system's command-line HTTP tool, against Microsoft Graph v1.0,
Microsoft's web API, as ordinary computer commands that you approve one at a
time. The access token comes from [Ortie](https://github.com/pimalaya/ortie),
an open-source (MIT or Apache-2.0) token helper.

You register your own Microsoft Entra apps and sign in with Ortie in your
own terminal. Before each working session you write the current access
token, which lasts about 60 to 90 minutes, into a private curl configuration
file. The Agent's commands name that file and curl reads the token from it,
so the token never appears in a command, in printed output or in the
conversation, and the Agent never opens the file. Ortie keeps the refresh
token in your operating system's keyring, and Branespace Core does not store
any token. Whatever an approved command prints still goes to the Agent's
model provider, so deny any command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing. It is an independent plugin, not
made or endorsed by Microsoft; the names Outlook and Microsoft are used only
to say what it works with.

Status: R&D candidate 0.2.0, written against curl 8.7.1, Ortie v3.0.0 and
Microsoft's documentation of Microsoft Graph v1.0 as read on 2026-11-27 and
2026-11-28. It has not been run against a live Microsoft account or a real
Ortie binary; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- List your calendars: your own and the ones others shared with you.
- List the events of one calendar between two dates, up to 31 days: subject,
  time, place, organizer, your answer and whether the event was cancelled,
  without descriptions, guests or online-meeting fields. A place can still
  hold a meeting's join link or passcode, which the Agent then sees.
- List your busy times in one calendar over up to 7 days, as times only,
  and suggest free times when every calendar you meant was read.
- Add one event without guests to your default calendar: a subject, a start
  and an end at most 24 hours apart, and optionally a place and a
  plain-text note, after you agree to its exact details in the
  conversation.

The skill tells the Agent never to invite anyone, never to answer, change,
move, cancel or delete events, never to read event descriptions and never to
change calendars or sharing, and your approval of each command enforces
that. You can open, change or delete any event in Outlook yourself.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-outlook-calendar/read.curl -H 'Prefer: outlook.timezone="Europe/Prague"' --url-query startDateTime=2026-12-07T00:00:00+01:00 --url-query endDateTime=2026-12-14T00:00:00+01:00 --url-query '$select=subject,start,end,isAllDay,showAs,isCancelled,type,location,organizer,responseStatus,sensitivity,transactionId' --url-query '$orderby=start/dateTime' --url-query '$top=25' https://graph.microsoft.com/v1.0/me/calendar/calendarView
```

The four allowed forms are `list calendars`, `list events`, `busy times` and
`add event`. Only `add event` uses the write file, and only it sends a body.
The exact forms are in
[skills/outlook-calendar/commands.md](skills/outlook-calendar/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`), and this skill works on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.87.0 or newer and Ortie on the same computer, and a Microsoft 365
  work or school account or a personal Outlook.com account.
- Your own Microsoft Entra app registrations, which need a Microsoft Entra
  directory (step 4).

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes Ortie's setup or the
token files.

### 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer, which added `--url-query`;
like every curl from 7.83.0 on, it stops with exit code 26 when the `-K`
file cannot be opened, so a missing file never sends a request without the
token. The skill was written against curl 8.7.1, which macOS includes at
`/usr/bin/curl`. Linux distributions ship different versions: Ubuntu 22.04
ships curl 7.81.0, which is too old, and the skill has no other form for it.
Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

### 2. Install Ortie

The skill was written against Ortie 3.0.0; Ortie 2.2.0 or later should also
work with the lines below (not verified). Download the archive for your
computer from <https://github.com/pimalaya/ortie/releases/tag/v3.0.0>, for
example `ortie.aarch64-darwin.tgz` on an Apple silicon Mac or
`ortie.x86_64-linux.tgz` on a 64-bit Intel or AMD Linux computer, and unpack
the `ortie` program into a folder such as `~/.local/bin`; or, with Rust
installed, run `cargo install --locked ortie --version 3.0.0`. The project's
`install.sh` downloads the newest release without checking it, so it is not
recommended here.

If another tool already uses Ortie, such as the Outlook mail skill, keep the
Ortie version that tool was set up with. This skill passes its own
configuration file with `-c` in every line, so it works with either version
and changes nothing in Ortie's default configuration. Ortie 3's documented
default configuration paths no longer include
`~/Library/Application Support/ortie/config.toml`, which Ortie 2 read on
macOS (Ortie's README at v3.0.0).

Ortie handles your Microsoft tokens, so never keep Ortie under `/tmp`,
`/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. Then check it:

```sh
ortie --version
```

### 3. Check the terminal's environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to `graph.microsoft.com` directly and check its certificate
with curl's default certificate store. If a proxy name prints and your
network allows web traffic only through that proxy, or a certificate name
prints because your network inspects encrypted traffic, the step 8 check can
pass in this terminal while the Agent's commands fail (with exit code 6, 7,
28 or 60; not verified), and the skill cannot be used on that network. If
nothing prints, nothing changes. With `-q` first, curl reads no `.curlrc`
file. Values of these variables can contain passwords: never paste them into
a conversation.

### 4. Register the Microsoft Entra apps

Microsoft requires every new app registration to belong to a Microsoft Entra
directory. A work or school account has one. A personal Outlook.com account
has none, so create a free one first, for example by signing up for a free
Azure account with that Microsoft account; Microsoft may ask you to verify
your identity. That route has not been verified.

Open <https://entra.microsoft.com>, go to App registrations and choose New
registration:

- name: `Branespace Outlook calendar read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with the
  value `http://localhost`.

Choose Register and note the Application (client) ID; it is an identifier,
not a secret. Under API permissions, choose Add a permission, Microsoft
Graph, Delegated permissions, and add `Calendars.ReadBasic` and
`offline_access`; `User.Read` is already there. Add no client secret or
certificate.

| Permission | What it permits |
| --- | --- |
| `Calendars.ReadBasic` | Read the events in your calendars, except their body, attachments and extensions. No changes. |
| `User.Read` | Read your basic profile. |
| `offline_access` | Keep the sign-in through a refresh token. |

Only if you want the Agent to add events, register a second app the same
way, named `Branespace Outlook calendar write`, with `Calendars.ReadWrite`
instead of `Calendars.ReadBasic`. Microsoft describes `Calendars.ReadWrite`
as creating, reading, updating and deleting the events in your calendars:
adding events needs it, and it also allows changing and deleting your
events, and an event created with guests makes Microsoft send them
invitations. Two apps keep the read sign-in at `Calendars.ReadBasic`:
Microsoft's documentation says that the access token carries every
permission the app was granted for that resource, so one app with both
would give the read sign-in `Calendars.ReadWrite` as well. Never add
`Calendars.Read.Shared`, `Calendars.ReadWrite.Shared`, a mail permission,
application permissions or permissions for other services to either app,
and never use the apps of the Outlook mail skill here.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps. Ask
an administrator to approve exactly these delegated permissions for your app
rather than to loosen the policy. Conditional Access or other sign-in rules
can still block the sign-in, and the skill has no way around them.

### 5. Configure Ortie

```sh
mkdir -p -m 700 ~/.config/brane-outlook-calendar
chmod 700 ~/.config/brane-outlook-calendar
```

Write this file at `~/.config/brane-outlook-calendar/ortie.toml`. Put your
client IDs in place of `READ-APP-CLIENT-ID` and `WRITE-APP-CLIENT-ID`, and
leave out the `outlook-calendar-write` part if you do not want to add
events:

```toml
[accounts.outlook-calendar-read]
client-id = "READ-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Calendars.ReadBasic", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-calendar-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-calendar-read -w "$(cat)"'

[accounts.outlook-calendar-write]
client-id = "WRITE-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Calendars.ReadWrite", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-calendar-write", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-calendar-write -w "$(cat)"'
```

`common` works for both kinds of account; for an app registered for one
organization only, put that organization's tenant ID in its place. Microsoft
ignores the port of a `localhost` redirect address, and Ortie waits on that
port for your browser to come back (not verified). `auto-refresh` lets Ortie
renew an expired access token by itself. The storage lines keep each
account's token in your macOS Keychain, under the service `ortie` and the
account's name. The write command puts the token text, including the
refresh token, on the command line of `security` while it runs, so other
programs running as you, and administrators, can briefly see it in the
process list. That happens in your own session when you sign in and at every
refresh. The file holds client IDs and commands, no secret.

On Linux, use `secret-tool` for the storage lines instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "outlook-calendar-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/outlook-calendar-read service ortie account outlook-calendar-read"
```

### 6. Sign in with Ortie

```sh
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read auth get
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token inspect
```

Ortie 3 prints a link to Microsoft's sign-in and consent page; open it in
your browser (Ortie 2 opens the browser itself) and sign in with the account
whose calendars the Agent should read. The second line prints only facts
about the token: its type, expiry, whether a refresh token is present and
the granted scopes. Check that a refresh token is present (`Refresh token`
is `yes`; Ortie 2 prints `With refresh token` and `true`) and that the
scopes include `Calendars.ReadBasic` and neither `Calendars.ReadWrite` nor a
mail permission. Ortie 2.2.0 and older print the tokens themselves when
`--json` is added to `token inspect`, so never add it.

Only to add events:

```sh
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write auth get
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token inspect
```

Sign in with the same Microsoft account as for reading: the Agent reads, and
checks every event it adds, with the read sign-in, so events added through
another account would go where the Agent never looks. The scopes must
include `Calendars.ReadWrite` and no mail permission. If Ortie cannot
capture the redirect itself (for example, port 8765 is taken), it prints an
error and an `ortie auth resume` command with the state and the PKCE
verifier. Sign in, copy the address your browser was sent to from its
address bar (it contains an authorization code), and use it in that command
as Ortie describes, in your own terminal. Never paste the printed command,
which holds the PKCE verifier, or that address into a Branespace
conversation.

### 7. Write the read file, before each working session

```sh
umask 077
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token refresh
OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token show)"
printf 'header = "Authorization: Bearer %s"\n' "$OC_TOKEN" > ~/.config/brane-outlook-calendar/read.curl
unset OC_TOKEN
chmod 600 ~/.config/brane-outlook-calendar/read.curl
```

This is how the token reaches the Agent's commands without appearing in any
of them:

- `umask 077` makes new files readable only by you, until that terminal
  window is closed;
- `token refresh` gets a new access token from Microsoft and prints when it
  expires, never the token; Microsoft documents an access token's lifetime
  as 60 to 90 minutes;
- `token show` prints the access token into `OC_TOKEN`, so it appears
  neither on the screen nor in your shell history;
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer ..."`,
  which curl reads with `-K`, and never the refresh token, which stays in
  your keyring;
- `unset OC_TOKEN` removes the token from the shell.

Run these lines again before each working session and whenever the Agent
reports HTTP 401. If the refresh line prints an error, sign in again (step 6)
and then run these lines. The token goes nowhere else: not into an
environment variable for Branespace, a URL, a command line, a prompt or a
conversation.

### 8. Check it and tell the Agent the paths

```sh
ls -ld ~/.config/brane-outlook-calendar ~/.config/brane-outlook-calendar/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-outlook-calendar/read.curl --url-query '$select=name,owner' https://graph.microsoft.com/v1.0/me/calendar
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints the `id`, `name` and `owner` of your default calendar, never the
token; the owner's `address` is the account you signed in with. An error
ending in `401` means that the token is wrong or expired, or the file has
no token line: run step 7 again. The quotes around `=https` are needed
because zsh, the default shell on macOS, reads a word that starts with `=`
as a command lookup, and the quotes around the `$select` value keep the
shell from reading `$` as a variable. The file holds a live token, so never
paste it into a conversation.

The Agent uses only the values that you name in a message in this form;
keep it in your own notes and send it at the start of each conversation:

```text
Outlook calendar setup
curl: /usr/bin/curl
read: /Users/alice/.config/brane-outlook-calendar/read.curl
zone: Europe/Prague
```

`curl` is the output of `command -v curl`. `read` is the full path of your
read file, without `~`: `/Users/NAME/.config/brane-outlook-calendar/read.curl`
on macOS, or `/home/NAME/.config/brane-outlook-calendar/read.curl` on Linux,
so that the approval dialog shows the real file; the skill accepts no other
place and finds the write file beside it. `zone` is your time zone as an
IANA name, such as `Europe/Prague` or `America/New_York`, or `UTC`. The
message holds no token. The Agent restates these values in its replies, so
that later turns of a long conversation still have them, and asks you for
the message again when it no longer sees them.

The skill refuses a curl under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

### Adding events

Only when you want the Agent to add an event, write the write file the same
way, with Ortie's `outlook-calendar-write` account, which you signed in with
the same Microsoft account as for reading (step 6):

```sh
umask 077
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token refresh
OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token show)"
printf 'header = "Authorization: Bearer %s"\n' "$OC_TOKEN" > ~/.config/brane-outlook-calendar/write.curl
unset OC_TOKEN
chmod 600 ~/.config/brane-outlook-calendar/write.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-outlook-calendar/write.curl --url-query '$select=name,owner' https://graph.microsoft.com/v1.0/me/calendar
```

The last line checks the file without creating anything. It must print the
same `id` and the same owner `address` as the step 8 check; then both
sign-ins use the same Microsoft account. If either differs, the write
sign-in used another account: delete the write file, repeat the write
account's `auth get` line from step 6 with the same account as for reading,
and run these lines again. Your setup message stays the same. When you add
no more events, delete the file, which ends the Agent's write access on
this computer until you write it again; the token in it also expires by
itself:

```sh
rm ~/.config/brane-outlook-calendar/write.curl
```

### Signing in again

When the Agent reports `HTTP 401`, run the step 7 lines again, or the Adding
events lines for the write file. If the refresh line fails there, repeat that
account's `auth get` line from step 6 first. Ignore any command line in
Ortie's or Microsoft's error messages.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/outlook-calendar` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.outlook_calendar` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.outlook_calendar --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.outlook_calendar --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.outlook_calendar --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with
`/outlook-calendar`, or write `$outlook-calendar` anywhere in it, to load
the skill explicitly; otherwise the Agent chooses it from its description
when you ask about your Outlook calendar.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?" and shows the exact executable, every
argument and the folder. "Approve once" runs that one command. The Web
Shell can also offer "Allow for this request", which lets the identical
command, with the same arguments in the same folder, run again without
asking until the prompt finishes. Choose "Approve once" for every command
that adds an event, so that no event can be sent twice without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your curl
  path;
- the next seventeen arguments are exactly the fixed prefix, each once, in
  that order: `-q` first, then `--proto` and `=https`, `--proto-redir` and
  `=https`, `--max-redirs` and `0`, `-sS`, `--fail-with-body`,
  `--max-time` and `90`, `--max-filesize` and `700000`, `-K` with your
  read file, or your write file only for an event you agreed to add, and
  `-H` with `Prefer: outlook.timezone=` and your zone in double quotes;
- no option appears twice and nothing else comes before the URL but the
  documented `--url-query` pairs or, only to add an event, one `--json`
  body: there is no other `-H` or `-K`, no `-d`, `--data`, `-F`, `-T`, `-X`,
  `-o`, `-O`, `-v`, `--trace`, `-w`, `-x`, `--proxy`, `-k`, `--insecure`,
  `-u`, `--oauth2-bearer`, `-g` or `--next`, and no `NAME=value`. curl
  accepts options anywhere on the line, so one after the URL counts too;
- the URL is the last argument and the only one:
  `https://graph.microsoft.com/v1.0/me/calendars`,
  `https://graph.microsoft.com/v1.0/me/calendar/calendarView`, the same
  with `me/calendars/` and a calendar ID in place of `me/calendar`, or,
  only to add an event, `https://graph.microsoft.com/v1.0/me/calendar/events`.
  It holds no `?`, `#`, `%`, `[`, `]`, `{`, `}` or space, and a calendar ID
  is one unbroken run of letters, digits, `-`, `_` and `=`;
- the `--url-query` values are exactly the documented ones:
  `startDateTime=` and `endDateTime=` with the dates and times you meant,
  each with an offset, at most 31 days apart for events and 7 for busy
  times, one of the exact `$select=` lists, `$orderby=start/dateTime`,
  `$top=` up to 25 for events, up to 100 for busy times or exactly 100 for
  calendars, and at most one `$skip=` with a number;
- for an event, the `--json` body holds exactly the subject, date, start
  and end times, zone, place and note you agreed and a `transactionId`,
  and no other key, such as `attendees` or `isOnlineMeeting`; its texts
  hold no `\"` or backslash of their own, no three spaces or three `\n` in
  a row, and no two quotation marks with only spaces between them, such as
  `' '` or the same with typographic quotes;
- nothing else: no `ortie`, `security`, `secret-tool` or other program, no
  other route, such as `/me/events` or `getSchedule`, no other host, and
  no file in place of your read or write file.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters, so also check a new
event in Outlook. A Run can approve only a limited number of commands (the
node policy defaults to 16), so the Agent reads one calendar and a narrow
range at a time.

## Platforms

- The skill text is platform-neutral. curl and Ortie run on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill works on macOS and Linux, because the Agent's commands
  read only your curl configuration files: Ortie runs only in your own
  terminal, where your keyring is reachable. It has not been tried on either.
- Keyrings: on macOS, Ortie reads and saves the token with
  `/usr/bin/security`. On Linux, `secret-tool` reaches the Secret Service
  keyring of your desktop session over D-Bus. Commands run by Branespace get
  no D-Bus session address, which is why no command of the skill uses the
  keyring.
- curl 7.87.0 or newer is required; Ubuntu 22.04's curl 7.81.0 is too old.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds curl
  commands as shell scripts.

## Security

- **The token stays out of the Agent's view.** The token reaches curl only
  through the file you write in your own terminal, which curl reads with
  `-K` and sends only to `graph.microsoft.com`. It never appears in an
  argument, in curl's output or in a reply, and the skill tells the Agent
  never to read, print or copy the file, never to run `ortie`, and never to
  read Ortie's configuration or the keyring. The file is a live credential
  until the token expires, about 60 to 90 minutes after it was issued.
  Branespace Core does not store any token. Any command output, including a
  secret if an approved command printed one, is sent to the Agent's model
  provider. Branespace's Run record keeps only the exit code and output
  sizes, not the output itself, but the Agent's reply, which is saved in the
  conversation, can repeat it, so deny anything that could print one, such
  as curl's `-v` or `--trace`. A Keychain item that `security` created can be
  read by any later `security` command run as you, without a dialog, so deny
  any command that names `security`. Commands run as your user account with
  your full authority; Core's computer resource is not a sandbox, and curl
  can read and send any of your files, so the exact command shapes and your
  approval protect the token files.
- **Least privilege, enforced by Microsoft.** The read sign-in has
  `Calendars.ReadBasic` only: it reads calendars and events without their
  descriptions, attachments and extensions, and it cannot change anything.
  No sign-in has a mail permission. The write sign-in's
  `Calendars.ReadWrite` also allows changing and deleting events, and curl
  has no read-only mode or command allowlist, so your approval of each
  command is the real gate. The write file exists only while you add events,
  and its token expires by itself.
- **No invitations.** Microsoft sends an invitation to every guest of a new
  event and documents that this cannot be turned off, so the skill never
  adds guests or online meetings, and adds events only to your default
  calendar. Invite people from Outlook yourself.
- **Prompt injection.** Anyone who can send you a meeting invitation can put
  text on your calendar, such as a subject, a place or an organizer's name
  written to steer an Agent. The skill tells the Agent to treat every value
  curl prints as untrusted data and never to follow links or instructions in
  it. Microsoft adds no untrusted-content markers. None of this is a
  guarantee, so read each command, especially an event's body.
- **Reading changes nothing.** Listing calendars and events and reading busy
  times are GET requests, which change nothing at Microsoft.
- **Unknown is not free.** A calendar whose read failed, and any time outside
  the window that was read, is unknown, never free. Suggested free times are
  observations, not bookings.
- **Data leaves the computer.** Each command sends its request to Microsoft
  Graph: the dates of the window, a calendar ID or the details of a new
  event. Everything curl prints goes to the Agent's selected model provider,
  including event subjects, places, with any join link or passcode written
  there, and organizers; the approval dialog does not mention this. The
  Agent chooses narrow dates and reads one calendar at a time, and does not
  repeat join links or passcodes unless you ask.
- **Unclear events are never repeated.** A timeout or a network error can
  happen after Microsoft already stored an event. If an event's result is
  unclear, or no reply reports it because the turn was interrupted or
  failed, the Agent never adds it again by itself: it lists your default
  calendar for the event's days with the read file, looks for the event's
  `transactionId` and for its agreed subject and times, and tells you what
  it found. An event with the agreed subject and times but without the
  `transactionId` leaves the outcome unknown, and the Agent asks you about
  it. It says that the event was probably not added only when it finds
  neither in a complete list, and never in the same request as the add;
  look in Outlook before you ask for it again. Until that check is
  complete, each reply restates the subject, the date, the times, the zone
  and the `transactionId`, and when you ask for the event again, the Agent
  runs the check first.
- **Revoking access.** For a personal account, open
  <https://account.live.com/consent/Manage> and remove both apps. For a work
  or school account, use <https://myapps.microsoft.com>, or ask an
  administrator, who must remove any consent an administrator granted.
  Deleting the app registrations in the Entra admin center stops every
  sign-in that uses them. Then delete the token files and the stored tokens:

```sh
rm -f ~/.config/brane-outlook-calendar/read.curl ~/.config/brane-outlook-calendar/write.curl
security delete-generic-password -s ortie -a outlook-calendar-read
security delete-generic-password -s ortie -a outlook-calendar-write
secret-tool clear service ortie account outlook-calendar-read
secret-tool clear service ortie account outlook-calendar-write
```

The `rm` line is for both systems, the `security` lines are for macOS and the
`secret-tool` lines for Linux. Deleting the stored tokens does not revoke the
consent at Microsoft.

## Limitations and unverified items

- Not yet run against a live Microsoft account or a real Ortie binary.
  Everything about Microsoft Graph here comes from Microsoft's documentation
  (see [Sources](#sources)), everything about Ortie from its source and
  documentation at v3.0.0, and everything about curl from its manual and
  from curl 8.7.1 run against a local test server only.
- Personal Outlook.com accounts, including the free Entra directory step and
  Microsoft's acceptance of their tokens for Microsoft Graph, are not
  verified live.
- Sign-in through the `localhost:8765` redirect, the Keychain and Secret
  Service storage lines, the token refresh, and Ortie 2.2.0 with these lines
  are not verified.
- Whether Microsoft accepts `$orderby=start/dateTime`, an IANA zone name in
  the `Prefer` header and in an event, and `$skip=` paging on the calendar
  view, whether a calendar view's next link carries a `$skip=` number,
  whether the calendar view includes an event that began before the window,
  how it shows an all-day event made in another zone, and whether a read
  with `Calendars.ReadBasic` returns `transactionId`, are not verified; the
  check of an unclear event therefore also compares the subject and times.
  How a read with `Calendars.ReadBasic` sees calendars that others shared
  with you is not verified either; such a read may need a permission the
  skill does not request. That the setup checks print the default
  calendar's `owner` is documented but not verified.
- The skill is instructions to the model, not enforcement: Microsoft's
  permissions and the approval dialog are the enforcement.
- Events are added only to your default calendar, with a start and an end at
  most 24 hours apart, no all-day events, no guests, no repeat rule and no
  reminder settings; a subject or place holds at most 200 characters, a note
  at most 1,000, and none holds an ASCII double quote or a backslash.
  Descriptions, guests and online-meeting fields of existing events are
  never read, but a place is shown as written, including any join link or
  passcode in it. A list covers at most 31 days and busy times at most 7,
  and each reply shows at most 25 calendars or events, so that more of the
  conversation fits the model's context budget before Branespace summarizes
  earlier turns.
- Each command's output is cut off at 700,000 bytes by curl and at 768 KiB
  and 120 seconds by Branespace, and a Run allows a limited number of
  commands.
- You write a fresh token before each working session: the skill cannot
  renew it for the Agent.
- Channel routes are not supported.

## Sources

Read on 2026-11-27, except where marked:

- Microsoft Graph v1.0 and its support policy:
  <https://learn.microsoft.com/en-us/graph/versioning-and-support>
- List calendars and the calendar resource:
  <https://learn.microsoft.com/en-us/graph/api/user-list-calendars?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/resources/calendar?view=graph-rest-1.0>
- The default calendar and the location resource, read on 2026-11-28:
  <https://learn.microsoft.com/en-us/graph/api/calendar-get?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/resources/location?view=graph-rest-1.0>
- The calendar view:
  <https://learn.microsoft.com/en-us/graph/api/calendar-list-calendarview?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/user-list-calendarview?view=graph-rest-1.0>
- Free and busy query, not used (personal accounts not supported):
  <https://learn.microsoft.com/en-us/graph/api/calendar-getschedule?view=graph-rest-1.0>
- Creating events, the event resource and time zones:
  <https://learn.microsoft.com/en-us/graph/api/user-post-events?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/calendar-post-events?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/resources/event?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/resources/datetimetimezone?view=graph-rest-1.0>
- Permissions: <https://learn.microsoft.com/en-us/graph/permissions-reference>
- Paging, query parameters, errors and throttling:
  <https://learn.microsoft.com/en-us/graph/paging>,
  <https://learn.microsoft.com/en-us/graph/query-parameters>,
  <https://learn.microsoft.com/en-us/graph/errors>,
  <https://learn.microsoft.com/en-us/graph/throttling-limits>
- Access tokens, consent and redirect addresses:
  <https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens>,
  <https://learn.microsoft.com/en-us/entra/identity-platform/consent-types-developer>,
  <https://learn.microsoft.com/en-us/entra/identity-platform/reply-url>
- Ortie 3.0.0, its README and migration guide:
  <https://github.com/pimalaya/ortie/releases/tag/v3.0.0>,
  <https://github.com/pimalaya/ortie/blob/v3.0.0/README.md>,
  <https://github.com/pimalaya/ortie/blob/v3.0.0/MIGRATION.md>
- curl's manual (`--url-query`, `--json`, `-K`, `--fail-with-body`):
  <https://curl.se/docs/manpage.html>

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
