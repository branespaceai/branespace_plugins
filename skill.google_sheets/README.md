# Google Sheets skill (gog)

This plugin is a Branespace Agent skill that lets an Agent find and read your
Google Sheets spreadsheets and, only after you agree to the exact values,
append rows to a sheet or update one range. It works the way the Gmail (gog),
Google Contacts (gog), Google Calendar (gog) and Google Drive (gog) skills
do: the skill teaches the Agent to run
[gog (gogcli)](https://github.com/openclaw/gogcli), the open-source (MIT)
Google Workspace command-line tool, as ordinary computer commands that you
approve one at a time. Reading is the default; the writes need a separate
sign-in that you choose.

This plugin is independent: Google and gog's authors did not make or endorse
it.

You install gog, bring your own Google Cloud Desktop OAuth client and sign in
with gog in your own terminal. gog keeps the tokens in your operating
system's keyring, and Branespace Core does not store them. Whatever an
approved command prints still goes to the Agent's model provider, including
every cell it reads, so deny any command that could print a secret. The
values you approve for a write go to Google and into the spreadsheet.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against gog v0.48.1. It has not been run
against a live Google account or a real gog binary; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Find spreadsheets by name, or list your recently changed spreadsheets, one
  page at a time.
- List a spreadsheet's sheets with their sizes.
- Read a range of up to 100 rows and 500 cells, as the values Google Sheets
  shows, and summarize it.
- With the writes sign-in, and only after you agree to the exact values in
  the conversation: append up to 20 rows to a sheet, or update one range of
  up to 20 rows and 100 cells.

Values are always written as plain text or numbers (`--input=RAW`), never as
formulas: a formula such as `IMPORTXML` could send cell contents to any web
address. The skill never clears, deletes, sorts, filters, formats, shares or
renames anything, never changes permissions, never reads or writes formulas,
notes or links, and never saves files on this computer.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /path/to/gog --account=you@gmail.com --json --no-input --readonly --wrap-untrusted --enable-commands-exact=drive.ls,sheets.metadata,sheets.get,sheets.append,sheets.update drive ls --all "--query=mimeType = 'application/vnd.google-apps.spreadsheet' and name contains 'Budget' and trashed = false" --max=10 "--fields=nextPageToken,files(id,name,mimeType,modifiedTime,ownedByMe,sharedWithMeTime,driveId,capabilities/canEdit)"
```

The five allowed commands are `drive ls`, `sheets metadata`, `sheets get`,
`sheets append` and `sheets update`. Only `sheets append` and
`sheets update` run without `--readonly`, and both always end with
`--input=RAW`. The exact forms are in
[skills/google-sheets/commands.md](skills/google-sheets/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, an R&D candidate), but
  this skill works only on macOS today (see [Platforms](#platforms)).
- gog installed on the same computer, and a Google account (personal or
  Google Workspace).
- A Google Cloud project you control, used only for your own OAuth client,
  with the Google Sheets API and the Google Drive API enabled.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches credentials and never changes gog's setup.

If you already set up gog for the Gmail (gog), Google Contacts (gog), Google
Calendar (gog) or Google Drive (gog) skill, you can reuse the same install,
Cloud project and Desktop OAuth client: enable the Google Sheets API and the
Google Drive API (step 2) and sign in once for all your gog skills with a
line built by the sign-in rule in step 6.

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

### 2. Create a Google Cloud project and enable the Google Sheets and Drive APIs

1. Create a project just for this at
   <https://console.cloud.google.com/projectcreate>.
2. Open <https://console.cloud.google.com/apis/library/sheets.googleapis.com>
   in that project and choose Enable, then do the same at
   <https://console.cloud.google.com/apis/library/drive.googleapis.com>:
   finding spreadsheets by name uses the Drive API. If you sign in once for
   several gog skills (step 6), enable their APIs too, such as the Gmail API,
   the People API or the Google Calendar API.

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

`drive.metadata.readonly` is a Google "restricted" scope, and both Sheets
permissions are "sensitive" scopes. A personal project with fewer than 100
users needs no verification for them, and a Workspace administrator can
block high-risk Drive scopes for the organization.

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
private permissions, so you can then delete the downloaded file. Skip this
step if you already did it for another gog skill with the same client.

### 6. Sign in with read-only Sheets access

```sh
gog auth add you@gmail.com --services people --readonly --extra-scopes https://www.googleapis.com/auth/drive.metadata.readonly,https://www.googleapis.com/auth/spreadsheets.readonly
```

A browser opens on Google's consent page. The line requests exactly:

| Scope | What it permits |
| --- | --- |
| `spreadsheets.readonly` | See every spreadsheet this account can open, including spreadsheets others shared with it and those in shared drives. No changes. |
| `drive.metadata.readonly` | See the names, dates and other metadata of every Drive file, but no file content. The Agent uses it only to find spreadsheets by name. |
| `profile` | Your own name and picture, which gog's `people` service requests; here that service only carries the other scopes, and the skill runs no `people` command. |
| `openid`, `email`, `userinfo.email` | Identify the signed-in account. |

It does not request `drive`, `drive.readonly`, `drive.file` or
`spreadsheets`. `--readonly` also stops gog from asking Google to include
scopes granted earlier to the same OAuth client.

**With the writes (optional).** Only if you want the Agent to append rows or
update ranges, sign in with this line instead. It requests `spreadsheets` in
place of `spreadsheets.readonly`:

```sh
gog auth add you@gmail.com --services people --readonly --extra-scopes https://www.googleapis.com/auth/drive.metadata.readonly,https://www.googleapis.com/auth/spreadsheets
```

Google describes `spreadsheets` as "See, edit, create, and delete all your
Google Sheets spreadsheets". With it, a command can also clear values, delete
sheets and change the structure of every spreadsheet you can edit, so your
approval of each command is what keeps the Agent to the appends and updates
you agreed. `--readonly` follows the shared rule for gog skills and does not
change this scope. gog's own `--services sheets` would request full Drive
access (`drive`), and even with `--readonly` it requests `drive.readonly`,
which reads every Drive file, so these lines use `--services people`
instead.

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

That rule names the four earlier gog skills; it does not cover Google Sheets
yet. To add Google Sheets to a line built by it, before step 5: if no other
gog skill is in use, list only `people` after `--services`, without the
Contacts scope, which belongs to the Google Contacts skill; then add at the
end of `--extra-scopes`, adding the flag when the line has none,
`https://www.googleapis.com/auth/drive.metadata.readonly` unless `drive` is
listed, and then `https://www.googleapis.com/auth/spreadsheets.readonly`, or
`https://www.googleapis.com/auth/spreadsheets` with the writes, separated by
commas. This skill's own two lines above are built that way. For all five
skills, read-only, the line is:

```sh
gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly --gmail-scope readonly --extra-scopes https://www.googleapis.com/auth/gmail.compose,https://www.googleapis.com/auth/contacts.readonly,https://www.googleapis.com/auth/spreadsheets.readonly
```

To see exactly which scopes a line requests before you sign in, put
`--json --dry-run` right after `gog`; gog then prints the scopes and signs
nothing in. Read the `scopes` list under `request`. The `drive_scope` and
`gmail_scope` fields only repeat the `--drive-scope` and `--gmail-scope`
flags, or their default `full` when a flag is left out, even with
`--readonly`, so `full` there does not mean full access is requested. For the
read-only Sheets line:

```sh
gog --json --dry-run auth add you@gmail.com --services people --readonly --extra-scopes https://www.googleapis.com/auth/drive.metadata.readonly,https://www.googleapis.com/auth/spreadsheets.readonly
```

If this Google account signed in to this OAuth client before with broader
access (for example gog's defaults or OpenClaw's), first remove the app's
access at Google (see Revoking access under [Security](#security)), so that
no older, broader grant remains.

These lines are assembled from gog's source and have not been tried against
a real account. If Google or gog refuses a line, stop and report it rather
than falling back to gog's broad default or a line without `--readonly`.

If gog reports that no refresh token was received, run the same line again
with `--force-consent` added. On a computer without a browser, add
`--manual`: gog prints a URL and asks for the callback URL afterwards. That
callback URL contains an authorization code. Paste it only into gog, never
into a Branespace conversation.

### 7. Check it in your terminal

```sh
gog auth doctor --check
gog auth list
gog --account you@gmail.com --readonly drive ls --max=1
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
for full Drive and Sheets access, and the skill's least-access limits would
not hold for that address. In a Google Workspace organization,
`gog auth service-account status you@gmail.com` shows whether gog holds a
service-account key for your address. If one is stored and the Agent should
not use it, remove it with `gog auth service-account unset you@gmail.com`.

On macOS, if a Keychain dialog asks whether gog may use its saved item,
choose Always Allow only when the dialog names gog; deny it if it names any
other program, such as `security`, a shell or `python`. The skill never runs
keychain tools. The check above reads both saved items, the client secret
and your sign-in, and may write a refreshed sign-in back, so answer every
dialog it shows. gog also writes its own token entry back to the keyring
when it refreshes the access token, so a dialog can appear on a later command
too (not yet verified). Commands from Branespace cannot answer prompts: if a
Keychain dialog is pending, gog gives up after about 30 seconds and the
command fails with exit code 1 and `keyring connection timed out`. Run the
check here again (answering N if gog asks to re-authorize), answer the
dialogs, then ask the Agent to try once more. `gog auth list` alone is not
enough, because it does not read the saved client secret. Whether a command
started by Branespace can then read the items without a dialog has not been
verified. Ignore gog's suggestion to set `GOG_KEYRING_BACKEND` and
`GOG_KEYRING_PASSWORD` for this skill.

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
added. Ignore any `gog auth` line in gog's error message. Ignore the
`gog auth add ... --services sheets` and `gog auth add ... --services drive`
lines in particular: they leave out `--readonly` and would request full
Drive access (`drive`), which can change, delete and share every file. A bare
`gog auth add` line would request every default Google service with full
access, and `gog auth service-account set` would replace your sign-in with
full Drive and Sheets access.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/google-sheets` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.google_sheets` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.google_sheets --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.google_sheets --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.google_sheets --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs gog. Start a message with `/google-sheets`, or
write `$google-sheets` anywhere in it, to load the skill explicitly;
otherwise the Agent chooses it from its description when you ask about your
spreadsheets.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every gog command is a separate computer operation. The Web Shell asks "Allow
this computer operation?" and shows the exact executable, every argument and
the folder. Approve once applies to that one command only; Allow for this
request also approves the identical command again, without a dialog, until
this prompt finishes. Before approving, check that:

- for `sheets append` and `sheets update`, first: the last argument is
  exactly `--input=RAW`, and there is no other `--input=` anywhere. Without
  it Google reads text the way it reads typing, so text that starts with `=`
  becomes a formula, and a formula such as `IMPORTXML` can send cell
  contents to any web address. Deny it;
- for a write, the spreadsheet ID, the sheet title, the range and every
  value are exactly what you agreed in the conversation (the dialog shows
  each `"` of the values as `\"` and each `\` doubled, so a `\"` of the
  review shows as `\\\"`), `--values-json=` is followed by `[[`, never by `@`
  or `-`, `sheets append` has `--insert=INSERT_ROWS` right before
  `--input=RAW`, and no text value starts with `=`, `+`, `-` or `@`;
- for `sheets append` and `sheets update`, the button is Approve once, never
  Allow for this request: that would let the identical write run again,
  without a dialog, until the prompt finishes;
- the executable is `/usr/bin/env` and the first argument is your gog path;
- `--account=` names the address you agreed on;
- between the gog path and `drive` or `sheets` come exactly the six prefix
  arguments (five for `sheets append` and `sheets update`, which have no
  `--readonly`), each once, in that order, with nothing added to any of
  them, so no `=false`, `=0`, `=no` or other value on `--json`,
  `--no-input`, `--readonly` or `--wrap-untrusted`, and the
  `--enable-commands-exact=` list is exactly the one shown;
- each prefix option appears exactly once, before `drive` or `sheets`: there
  is no `--acct`, no `-a`, no second `--account=`, no `--enable-commands=`
  and no second `--enable-commands-exact=` anywhere, and no other spelling of
  a prefix option, such as `--machine`, `-j`, `--non-interactive`,
  `--noninteractive` or a combined short form like `-ja`. gog does not
  refuse a repeated option and uses the last value, even after the command
  words, and could then allow other commands or reach another account;
- the command is `drive ls`, `sheets metadata`, `sheets get`,
  `sheets append` or `sheets update`, spelled in full (the only other
  command the Agent may ask for is the optional `gog --version` check, with
  nothing added);
- after the command words, the arguments match one form in commands.md
  character for character; only the spreadsheet ID, your words inside the
  name query, the page token, a `--max=` of 25 or less, the sheet title, the
  cells of the range and the values may differ. The `--fields=` value is
  exactly the one shown there. IDs contain only letters, digits, `-` and
  `_`;
- for `drive ls`, `--query=` is one of the two forms, with only your own
  words inside the quotes (the dialog shows each backslash doubled); for
  `sheets get` and `sheets update`, the range names both corners, such as
  `'Budget 2026'!A1:F20`; and no two quotation marks in the sheet title or
  the values have only spaces between them, such as `\" \"`: such a pair can
  look like the end of one argument and the start of another;
- there is nothing else: no `NAME=value`, no `--home`, no `--client`, no
  `clear`, `delete`, `share` or `rename`, no `--force`, no `auth`, `config`
  or `api`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters. A Run can approve only a
limited number of commands (the node policy defaults to 16); a task usually
needs two to four commands.

## Platforms

- The skill text is platform-neutral, and gog runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill works only on macOS today, because on Linux
  gog run by Branespace cannot read its saved sign-in; the skill loads
  there, but its commands fail.
- Keyrings: macOS uses the Keychain. On Linux, commands run by Branespace get
  no D-Bus session address, so gog always uses its encrypted file keyring,
  even on a desktop, and that keyring's password cannot be supplied through
  Branespace's sealed command environment; a Secret Service keyring filled
  from your terminal is not used.
- The skill runs gog only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit on macOS and Linux. Channel routes, such as
  a phone channel, admit only a shell, so the skill does not run there; it
  never builds gog commands as shell scripts.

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
- **Read-only by default.** The default sign-in asks Google for read-only
  Sheets access and Drive metadata only, and every read carries gog's
  `--readonly` and an exact allowlist of five commands. A changed command
  line can drop or bypass both, a Workspace service-account key stored in gog
  for your address would replace your sign-in with full Drive and Sheets
  access, and with a combined Gmail sign-in the token can also send mail.
  Your approval of each command is the real gate.
- **Writes you opt into.** The writes sign-in lets gog change every
  spreadsheet you can edit. The skill appends or updates only after you agree
  to the exact values, always with `--input=RAW`, so that text never becomes
  a formula, appends with `--insert=INSERT_ROWS`, so that no existing value
  is overwritten, never writes empty text over a cell, and updates only the
  cells you asked to change, never with values copied from a read, except
  when you ask to put back a snapshot. The review comes in one reply and the
  write after your agreement, in the next prompt; choose Approve once for
  each write. Right before an update, the Agent reads the range again, a
  snapshot, and writes only if it still shows the values you reviewed;
  otherwise it writes nothing and shows you what changed, because a sort or
  an inserted row since the review could make the update overwrite another
  record. After the write it shows the snapshot, so that you can ask to put
  those values back, as a new update that you review again; if the values
  are too long for one reply, it shows only the range, and version history
  holds them. That narrows the window but does not close it: someone can
  still edit the range between the snapshot and the write, usually seconds
  apart, while the write's approval waits for you. The Agent never repeats
  a write whose result is unclear: it reads the range again after an
  update, and asks you to check after an append. gog itself repeats a
  request once after a Google server error (HTTP 5xx), with no option to
  turn that off, so even an append reported as one success can add the rows
  twice; after each append the Agent tells you how many rows should be new.
  Google Sheets keeps a version history (File > Version history) in which
  you can see and restore earlier versions; it is the other way to undo a
  write, an append included.
- **Nothing saved to disk.** Values come back on gog's standard output; the
  skill never exports a spreadsheet and never lets gog read a file on this
  computer.
- **Other people's data.** Read-only access still reaches spreadsheets other
  people shared with you and shared drives. The listing's field mask leaves
  out owners, sharing and permissions, so with that exact mask a listing
  shows no other person's email address; it shows whether a spreadsheet is
  your own without naming anyone. gog's `sheets metadata` has no field mask,
  so its output can include the email addresses of people who may edit
  protected ranges; the skill tells the Agent never to repeat them.
- **Prompt injection.** Anyone can share a spreadsheet with you, and it then
  shows up in your listings and in name searches. A cell, a sheet title or a
  file name can contain text written to steer an Agent. The skill tells the
  Agent to treat every value gog prints as untrusted data, never to follow
  links or instructions in it, never to write because content asks, to say
  when a spreadsheet is someone else's before reading it, and never to pick
  between look-alike spreadsheets by their order. gog's `--wrap-untrusted`
  marks many text values, not IDs or numbers. None of this is a guarantee,
  so read each command.
- **Data leaves the computer.** Everything gog prints goes to the Agent's
  selected model provider, including every cell the Agent reads and other
  people's content in spreadsheets shared with you; the approval dialog does
  not mention this. The values you approve go to Google and into the
  spreadsheet, where everyone who can open it sees them. Choosing a provider
  that does not train on your inputs is your choice. Google's API Services
  User Data Policy applies to your own Cloud project, even an unverified one.
- **Answers are kept.** Branespace keeps your messages and the Agent's final
  answers in the conversation history. The skill tells the Agent to
  summarize and quote briefly rather than copying whole ranges into an
  answer.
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
  about gog here comes from its v0.48.1 documentation and source. The
  sibling gog skills were written against v0.42.0; the root flags,
  allowlist, read-only mode and exit codes this skill relies on are the same
  in both versions.
- The sign-in lines have not been tried, and Google's response to them is
  unverified. The sign-in rule shared by the gog skills does not name Google
  Sheets yet, so this skill adds its own paragraph after that rule until the
  rule is updated for every gog skill.
- If gog holds a service-account key for your address, it uses that key with
  full Drive and Sheets access and the skill's limits do not hold; setup
  step 7 checks for it.
- gog's `sheets metadata` has no field mask, so its output, which goes to the
  model provider, can include the email addresses of people who may edit
  protected ranges and data that apps store in the spreadsheet. A narrower
  read would need a field mask in gog itself.
- Reads show displayed values only: no formulas, notes, links or formatting.
  The read before an update therefore cannot show whether a cell holds a
  formula, and the update replaces it.
- Ranges are explicit ranges on one sheet with both corners named, columns
  written with one or two letters: at most 100 rows and 500 cells per read,
  and 20 rows and 100 cells per write. No named ranges, whole columns, chart
  sheets or BigQuery-connected sheets. A sheet title longer than 100
  characters, or with hidden characters or two quotation marks with only
  spaces between them, counting the single quotes a range puts around it,
  cannot be used.
- An update covers only the cells you asked to change; cells that do not
  form one rectangle take one update, and one approval, each.
- An update writes to cells by their position, and Google's API offers no
  check that they still hold what you reviewed. The Agent reads them again
  right before the write and stops on any difference, but an edit in the
  seconds between, while the write's approval waits, is not caught, and
  neither is a sort or an inserted row that leaves the same values in the
  range, nor a change after the first 100 characters of a long value. Putting
  a snapshot back writes the text the read showed, and a plain decimal such as
  `3.5` as a number, so formulas, dates, percentages and formatted numbers do
  not come back as they were, a number shown rounded comes back rounded, text
  that looks like a plain decimal, such as a code `42`, comes back as a
  number, and an empty cell cannot be emptied again; version history can
  restore them as they were. Appends are not read again before the write,
  because they insert new rows and overwrite nothing.
- Appends go after the table that starts at A1 of a sheet and insert whole
  rows, so values to the right of the table move down too; if the table has
  an empty row, Google inserts the new rows there.
- With `--input=RAW`, dates, times and percentages are stored as text, and
  only JSON numbers are numbers. Text that starts with `=`, `+`, `-` or `@`
  cannot be written.
- No full-text search inside files: name search matches the beginning of
  words, and Google may leave files out of a search across shared drives
  without saying so. Shortcuts to spreadsheets are not followed.
- Each command's output is cut off at 768 KiB and 120 seconds and arrives
  base64-encoded; gog's untrusted-content markers add about 145 characters
  to each text cell.
- With a local Ollama model, long reads or the skill instructions may be cut
  off without notice unless Ollama's context length is raised. Core's
  output-limit flag does not cover a provider's own limits; prefer a
  provider that rejects oversize input, or keep reads small.
- The approval dialog shows a spreadsheet ID, not which spreadsheet it is.
  It also does not reveal invisible, bidirectional or look-alike characters,
  and it shows each backslash in a name query or the values doubled and each
  `"` in the values as `\"`, so a `\"` of the review shows as `\\\"`.
- A message with `$` followed by a word, such as `$budget-2026`, is read by
  Branespace as a skill name and refused unless such a skill exists, so
  write spreadsheet names without `$` or in backticks.
- Whether a command started by Branespace can read gog's Keychain items
  without a dialog on macOS is unverified, including whether a token
  refresh, which rewrites gog's keyring entry, shows a dialog.
- The skill is instructions to the model, not enforcement: the approval
  dialog is the enforcement.
- Channel routes are not supported.
- Newer gog versions may rename commands or flags; the exact allowlist would
  then refuse them (exit code 2) rather than run something else.

## Sources

Checked on 2026-11-27:

- gog v0.48.1 release and source:
  <https://github.com/openclaw/gogcli/releases/tag/v0.48.1>; command pages
  <https://github.com/openclaw/gogcli/blob/v0.48.1/docs/commands/gog-sheets.md>,
  <https://github.com/openclaw/gogcli/blob/v0.48.1/docs/commands/gog-sheets-metadata.md>,
  <https://github.com/openclaw/gogcli/blob/v0.48.1/docs/commands/gog-sheets-get.md>,
  <https://github.com/openclaw/gogcli/blob/v0.48.1/docs/commands/gog-sheets-append.md>
  and
  <https://github.com/openclaw/gogcli/blob/v0.48.1/docs/commands/gog-sheets-update.md>.
- Google Sheets API scopes:
  <https://developers.google.com/workspace/sheets/api/scopes>.
- Reading, appending and updating values:
  <https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/get>,
  <https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/append>,
  <https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/update>,
  <https://developers.google.com/workspace/sheets/api/reference/rest/v4/ValueInputOption>
  and <https://developers.google.com/workspace/sheets/api/guides/values>.
- A1 notation and sheet names:
  <https://developers.google.com/workspace/sheets/api/guides/concepts>.
- Finding files and Drive scopes:
  <https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list>
  and <https://developers.google.com/workspace/drive/api/guides/api-specific-auth>.
- Limits: <https://developers.google.com/workspace/sheets/api/limits>.
- Version history: <https://support.google.com/docs/answer/190843>.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same five commands.
