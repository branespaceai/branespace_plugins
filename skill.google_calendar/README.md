# Google Calendar skill (gog)

This plugin is a Branespace Agent skill that lets an Agent read your Google
Calendar. It works the way the Gmail (gog) and Google Contacts (gog) skills
do: the skill teaches the Agent to run
[gog (gogcli)](https://github.com/openclaw/gogcli), the open-source (MIT)
Google Workspace command-line tool, as ordinary computer commands that you
approve one at a time. This version is read-only.

You install gog, bring your own Google Cloud Desktop OAuth client and sign in
with gog in your own terminal. gog keeps the tokens in your operating
system's keyring, and Branespace Core does not store them. Whatever an
approved command prints still goes to the Agent's model provider, so deny any
command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against gog v0.42.0. It has not been run
against a live Google account or a real gog binary; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- List your calendars: your own and the ones you subscribed to.
- List the events of one calendar between two dates, up to 31 days, and find
  events by their text.
- Read one event's details: time, place, description, guests, organizer and
  meeting details.
- Check free and busy times for up to five calendars from your list, over up
  to 7 days, and suggest common free times when every calendar could be read.

It never creates, changes, moves or deletes events, never answers
invitations, never books anything and never subscribes to, shares or changes
calendars. The skill tells the Agent to read only `primary` and calendars in
your calendar list; gog and Google do not enforce this, so check the calendar
in each approval.

Every calendar command it runs has this shape, shown here as a plain command
line (the approval dialog shows each argument in quotes):

```text
/usr/bin/env /path/to/gog --account=you@gmail.com --json --no-input --readonly --wrap-untrusted --enable-commands-exact=calendar.calendars,calendar.events,calendar.event,calendar.freebusy calendar events primary --from=2026-10-05 --to=2026-10-11 --max=25
```

The four allowed commands are `calendar calendars`, `calendar events`,
`calendar event` and `calendar freebusy`, all with `--readonly`. Dates are
always written out, as plain dates or as times with an offset, so each
approval shows which days the Agent reads. The exact forms are in
[skills/google-calendar/commands.md](skills/google-calendar/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`), but this skill works
  only on macOS today (see [Platforms](#platforms)).
- gog installed on the same computer, and a Google account (personal or
  Google Workspace).
- A Google Cloud project you control, used only for your own OAuth client.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches credentials and never changes gog's setup.

If you already set up gog for the Gmail (gog) or Google Contacts (gog)
skill, you can reuse the same install, Cloud project and Desktop OAuth
client: enable the Google Calendar API (step 2) and sign in once for all your
gog skills with a line built by the sign-in rule in step 6.

### 1. Install gog

macOS:

```sh
brew install openclaw/tap/gogcli
gog --version
```

The tap installs gog's signed and notarized release binary. Homebrew's own
`brew install gogcli` also works, but that copy is built by Homebrew. gog's
source notes that ad-hoc signed and source builds cannot keep a stable
Keychain approval across upgrades; a Homebrew-built copy is probably one of
those (not verified), so macOS may ask again after each upgrade.

Linux: with Homebrew on Linux, use the same `brew install openclaw/tap/gogcli`.
Otherwise download `gogcli_<version>_linux_amd64.tar.gz` or `_arm64.tar.gz`
from <https://github.com/openclaw/gogcli/releases>, check it against
`checksums.txt`, and put `gog` on your `PATH`; or build it with Go 1.26 or
later:

```sh
go install github.com/openclaw/gogcli/cmd/gog@latest
gog --version
```

Windows: download `gogcli_<version>_windows_amd64.zip` or
`gogcli_<version>_windows_arm64.zip` from the releases page, extract
`gog.exe`, add its folder to `PATH`, and run `gog --version` in PowerShell.

gog has no official npm package; packages with similar names are third-party.

### 2. Create a Google Cloud project and enable the Google Calendar API

1. Create a project just for this at
   <https://console.cloud.google.com/projectcreate>.
2. Open <https://console.cloud.google.com/apis/library/calendar-json.googleapis.com>
   in that project and choose Enable.

### 3. Configure the OAuth consent screen

Open <https://console.cloud.google.com/auth/branding>, enter an app name and
your email, and choose the audience:

- **External** (personal Google accounts, or any Google account):
  - **Testing**: add your own address as a test user on the Audience page.
    Google makes Testing sign-ins expire after 7 days, so you would sign in
    again every week.
  - **In production**: on the Audience page choose Publish app, then Confirm.
    This does not submit the app for verification. Sign-in then shows a
    "Google hasn't verified this app" warning, which you accept for your own
    project, and there is no weekly expiry. Unverified apps with these
    permissions are limited to 100 users over the project's lifetime, which is
    fine for personal use; do not share the client.
- **Internal** (Google Workspace organizations only): only accounts in your
  organization can sign in, with no test-user list and no Testing expiry. A
  Workspace administrator can block third-party apps; ask yours if Google
  refuses the sign-in.

### 4. Create a Desktop OAuth client

At <https://console.cloud.google.com/auth/clients> choose Create client, set
the application type to **Desktop app**, name it (for example "gog for
Branespace"), create it and download the JSON file. The file contains the
client secret; keep it private.

### 5. Register the client with gog

Branespace runs gog with only a few environment variables, so gog then uses
its default folders, and setup must write to the same folders. Before this
step, check your terminal (macOS and Linux):

```sh
env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='
```

This prints only variable names. In PowerShell,
`Get-ChildItem Env:GOG_*,Env:XDG_* | Select-Object Name` does the same. If
any `GOG_` name prints, or on macOS or Windows any `XDG_CONFIG_HOME` or
`XDG_DATA_HOME`, run steps 5 to 7 in a terminal without those variables. On
Linux, `XDG_CONFIG_HOME` set to `$HOME/.config` and `XDG_DATA_HOME` set to
`$HOME/.local/share` are the defaults and fine
(`printenv XDG_CONFIG_HOME XDG_DATA_HOME` shows them). Otherwise setup
succeeds in your terminal, but gog run by Branespace finds no client (exit
code 10) or no sign-in (exit code 4). Values of `GOG_` variables can be
secrets: never paste them into a conversation.

```sh
gog auth credentials ~/Downloads/client_secret_XXXX.json
```

On Windows, use the file's path, for example
`$HOME\Downloads\client_secret_XXXX.json`. gog stores the client secret in
your keyring and the rest of the client file in its own data folder with
private permissions, so you can then delete the downloaded file.

### 6. Sign in with read-only calendar access

```sh
gog auth add you@gmail.com --services calendar --readonly
```

A browser opens on Google's consent page. These flags request exactly:

| Scope | What it permits |
| --- | --- |
| `calendar.readonly` | See every calendar you can access, including events, free and busy times and calendar settings. No changes. |
| `openid`, `email`, `userinfo.email` | Identify the signed-in account. |

Without `--readonly`, gog would request `calendar`, which can create, change
and delete events, answer invitations and change sharing. `--readonly` also
stops gog from asking Google to include scopes granted earlier to the same
OAuth client. This line is read from gog's
source and has not been tried against a real account; if Google or gog
refuses it, stop and report it rather than dropping `--readonly`.

If this Google account signed in to this OAuth client before with broader
access (for example gog's defaults), first remove the app's access at Google
(see Revoking access under [Security](#security)), so that no older, broader
grant remains.

gog keeps one sign-in per account and OAuth client, so a later sign-in for
the same address replaces this one, and this one replaces an earlier one. To
use several gog skills with one account, sign in once with a line built by
this rule instead of each skill's own line:

1. After `--services`, list the service of each gog skill in use, in this
   order and separated by commas: `gmail` for Gmail, `people` for Google
   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.
2. Always add `--readonly`.
3. With `gmail`, add `--gmail-scope readonly`.
4. Add `--extra-scopes` followed by, in this order and separated by commas,
   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and
   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave
   `--extra-scopes` out when neither applies.
5. Before signing in, check the line with `--json --dry-run` right after
   `gog`, as shown below.

For all four skills the line is:

```sh
gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly --gmail-scope readonly --extra-scopes https://www.googleapis.com/auth/gmail.compose,https://www.googleapis.com/auth/contacts.readonly
```

Every skill's own line follows the same rule. `gmail.compose`, which the Gmail
skill needs for drafts, also permits sending, so leave `gmail` out unless the
Gmail skill is in use. The Gmail skill's no-send guards are gog
configuration, not part of the sign-in, so they stay in place.

To see exactly which scopes a line requests before you sign in, put
`--json --dry-run` right after `gog`; gog then prints the scopes and signs
nothing in. Read the `scopes` list under `request`. The `drive_scope` and
`gmail_scope` fields only repeat the `--drive-scope` and `--gmail-scope`
flags, or their default `full` when a flag is left out, even with
`--readonly`, so `full` there does not mean full access is requested. For the
calendar-only line:

```sh
gog --json --dry-run auth add you@gmail.com --services calendar --readonly
```

If gog reports that no refresh token was received, run the same line again
with `--force-consent` added. On a computer without a browser, add
`--manual`: gog prints a URL and asks for the callback URL afterwards. That
callback URL contains an authorization code. Paste it only into gog, never
into a Branespace conversation.

### 7. Check it in your terminal

```sh
gog auth doctor --check
gog auth list
gog --account you@gmail.com --readonly calendar calendars --max=1
```

If gog asks `Re-authorize now? [y/N]`, answer N: its re-authorization can
merge older, broader grants back into the sign-in. Instead repeat the sign-in
line from step 6 exactly, with `--force-consent` added.

`gog auth list` shows every account gog holds, including any from an earlier
setup, which may have broader access. An approved command that names another
account reaches it with that account's access. Remove accounts the Agent
should not reach with `gog auth remove <email>` and revoke them at Google, or
check `--account=` carefully in every approval.

Check that the row for your address ends with `oauth` and that the list
shows no service account for that address: no row for it may say
`service_account` or `oauth+service_account`. If one does, stop: gog would
use that stored service-account key instead of your sign-in, asking Google
for full calendar access, and the skill's read-only limits would not hold
for that address. In a Google Workspace organization,
`gog auth service-account status you@gmail.com` shows whether gog holds a
service-account key for your address. If one is stored and the Agent should
not use it, remove it with `gog auth service-account unset you@gmail.com`.

On macOS, if a Keychain dialog asks whether gog may use its saved item,
choose Always Allow only when the dialog names gog; deny it if it names any
other program, such as `security`, a shell or `python`. The skill never runs
keychain tools. The calendar check above reads both saved items, the client
secret and your sign-in, and may write a refreshed sign-in back, so answer
every dialog it shows. gog also writes its own token entry back to the
keyring when it refreshes the access token, so a dialog can appear on a
later command too (not yet verified). Commands from Branespace cannot answer
prompts: if a Keychain dialog is pending, gog gives up after about 30
seconds and the command fails with exit code 1 and
`keyring connection timed out`. Run the calendar check here again (answering
N if gog asks to re-authorize), answer the dialogs, then ask the Agent to try
once more. `gog auth list` alone is not enough, because it does not read the
saved client secret. Whether a command started by Branespace can then read
the items without a dialog has not been verified. Ignore gog's suggestion to
set `GOG_KEYRING_BACKEND` and `GOG_KEYRING_PASSWORD` for this skill.

Note gog's path with `command -v gog` (macOS and Linux) or
`(Get-Command gog).Source` (PowerShell), and give it to the Agent together
with your account address. The skill never looks the path up itself. The
Agent restates both in its replies, so that later turns of a long
conversation still have them, and asks you for them again when it no longer
sees them.

The skill refuses a gog under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

### Signing in again

When the Agent reports exit code 4, check with `gog auth list --check` and
repeat the sign-in line you used in step 6 exactly, with `--force-consent`
added. Ignore any `gog auth` line in gog's error message. A `gog auth add`
line, bare or with `--services calendar`, leaves out `--readonly` and would
request full read and write access to your calendars (the bare form to every
default Google service), and `gog auth service-account set` would replace your
sign-in with full calendar access.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/google-calendar` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.google_calendar` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.google_calendar --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.google_calendar --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.google_calendar --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs gog. Start a message with `/google-calendar`, or
write `$google-calendar` anywhere in it, to load the skill explicitly;
otherwise the Agent chooses it from its description when you ask about your
calendar.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every gog command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your gog path;
- `--account=` names the address you agreed on;
- between the gog path and `calendar` come exactly the six prefix arguments,
  each once, in that order, with nothing added to any of them, so no
  `=false`, `=0`, `=no` or other value on `--json`, `--no-input`,
  `--readonly` or `--wrap-untrusted`, and the `--enable-commands-exact=`
  list is exactly the one shown;
- each prefix option appears exactly once, before `calendar`: there is no
  `--acct`, no `-a`, no second `--account=`, no `--enable-commands=` and no
  second `--enable-commands-exact=` anywhere, and no other spelling of a
  prefix option, such as `--machine`, `-j`, `--non-interactive`,
  `--noninteractive` or a combined short form like `-ja`. gog does not
  refuse a repeated option and uses the last value, even after the command
  words, and could then allow other commands or reach another account;
- the command is `calendar calendars`, `calendar events`, `calendar event` or
  `calendar freebusy`, spelled in full (the only other command the Agent may
  ask for is the optional `gog --version` check, with nothing added);
- the calendar is `primary` or one from your calendar list, and `--from=`
  and `--to=` are the dates you meant: a plain date is read in your primary
  calendar's time zone and a plain TO includes that day, while a TO time of
  `00:00` means up to the start of that day, not including it;
- after the command come only calendar and event IDs and `--max=`,
  `--from=`, `--to=`, `--query=` and `--page=`: no other option, such as a
  second account (`--acct`, `-a`), `--enable-commands`, `--select`,
  `--plain` or `--access-token`; no `NAME=value`, no `--home`, no `--all`,
  no `create`, `update`, `delete` or `respond`, no `--force`, no `auth`,
  `config` or `api`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. A Run can approve only a limited number of commands (the node policy
defaults to 16), so the Agent reads one calendar and a narrow range at a
time.

## Platforms

- The skill text is platform-neutral, and gog runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill works only on macOS today, because on Linux gog run by
  Branespace cannot read its saved sign-in; the skill loads there, but its
  commands fail.
- Keyrings: macOS uses the Keychain. On Linux, commands run by Branespace get
  no D-Bus session address, so gog always uses its encrypted file keyring,
  even on a desktop, and that keyring's password cannot be supplied through
  Branespace's sealed command environment; a Secret Service keyring filled
  from your terminal is not used.
- Plain dates are read in your primary Google calendar's time zone, which
  gog fetches from Google, not from the computer's clock settings; times with
  an offset are used as written.
- The skill runs gog only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds gog
  commands as shell scripts.

## Security

- **Tokens stay with gog.** gog stores the refresh token and the OAuth client
  secret in your OS keyring, outside Branespace, and Branespace Core does not
  store them. The skill tells the Agent never to read gog's files or keyring.
  Any command output, including a secret if an approved command printed one,
  is sent to the Agent's model provider. Branespace's Run record keeps only
  the exit code and output sizes, not the output itself, but the Agent's
  reply, which is saved in the conversation, can repeat it, so deny anything
  that could print one. Commands run as your user account with your full
  authority; Core's computer resource is not a sandbox.
- **Read-only at every layer.** The sign-in asks Google for read-only
  calendar access, and every command carries gog's `--readonly` and an exact
  allowlist of four read commands. A changed command line can drop or bypass
  both, a Workspace service-account key stored in gog for your address would
  replace the read-only sign-in with full calendar access, and with a
  combined Gmail sign-in the token can also send mail. Your approval of each
  command is the real gate.
- **Strangers can write on your calendar.** Google Calendar can add
  invitations from anyone, so an event's title, description, location and
  links can come from a stranger, and some events are made from emails. The
  skill tells the Agent to treat every value gog prints as untrusted data and
  never to follow links, numbers or instructions in it. gog's
  `--wrap-untrusted` marks only some fields, such as titles and descriptions,
  and gog does not remove HTML or links. None of this is a guarantee, so read
  each command.
- **Other people's data and meeting access.** Events carry guests' names and
  addresses, private notes, meeting join links, dial-in numbers and
  passcodes. gog removes only a `pwd=` password from conference links. The
  Agent shows only what you ask for and does not repeat join links or
  passcodes unless you ask.
- **Unknown is not free.** An availability check marks a calendar it could
  not read with errors but still succeeds. The Agent treats such a calendar
  as unknown and suggests common free times only when every calendar was
  read. Suggestions are observations, not bookings.
- **Data leaves the computer.** Everything gog prints goes to the Agent's
  selected model provider, including event details; the approval dialog does
  not mention this. The Agent chooses narrow dates and reads one calendar at
  a time.
- **Revoking access.** In your Google Account, open Security, then Your
  connections to third-party apps and services (sometimes shown as
  Third-party access, <https://myaccount.google.com/connections>), and remove
  the app. Google states that revocation removes all permissions previously
  granted to the Cloud project, for every client registered under it. Then
  delete gog's local token with `gog auth remove you@gmail.com`; on its own,
  that command does not revoke the grant at Google. If another gog skill uses
  the same account and OAuth client (a combined sign-in), both steps stop it
  too. You can also delete the Desktop OAuth client in the Cloud console.

## Limitations and unverified items

- Not yet run against a live Google account or a real gog binary. Everything
  about gog here comes from its v0.42.0 documentation and source.
- The `--services calendar --readonly` sign-in and the lines built by the
  sign-in rule have not been tried against Google.
- Whether a command started by Branespace can read gog's Keychain item
  without a dialog on macOS is unverified, and may depend on how gog was
  installed.
- The skill is instructions to the model, not enforcement: the approval
  dialog is the enforcement.
- One calendar per events command, at most 31 days per list and 7 days and
  five calendars per availability check. Colleagues' calendars that are not
  in your calendar list are out of scope.
- If you have set calendar aliases with `gog calendar alias set`, gog applies
  them to every calendar the skill names, including `primary`.
- Descriptions keep their HTML and links; the Agent does not follow them.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.
- Newer gog versions may rename commands or flags; the exact allowlist would
  then refuse them (exit code 2) rather than run something else.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same four commands.
