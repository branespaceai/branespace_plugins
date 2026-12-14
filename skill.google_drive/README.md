# Google Drive skill (gog)

This plugin is a Branespace Agent skill that lets an Agent find, browse and
read your Google Drive files. It works the way the Gmail (gog), Google
Contacts (gog) and Google Calendar (gog) skills do: the skill teaches the
Agent to run
[gog (gogcli)](https://github.com/openclaw/gogcli), the open-source (MIT)
Google Workspace command-line tool, as ordinary computer commands that you
approve one at a time. This version is read-only.

You install gog, bring your own Google Cloud Desktop OAuth client and sign in
with gog in your own terminal. gog keeps the tokens in your operating
system's keyring, and Branespace Core does not store them. Whatever an
approved command prints still goes to the Agent's model provider, including
the whole text of every file it reads, so deny any command that could print
a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against gog v0.42.0. It has not been run
against a live Google account or a real gog binary; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- List a folder, or the top of your My Drive, one page at a time.
- List your recently modified, starred or shared-with-me files, and your
  shared drives.
- Find files by name.
- Show one file's details: type, size, dates, whether it is your own and
  whether it can be downloaded.
- Read the text of a Google Doc, the first sheet of a Google Sheet as CSV, or
  a small text file (plain text, Markdown, CSV or JSON, up to 64 KiB), and
  summarize it.

It never uploads, creates, copies, moves, renames, shares, comments on,
trashes or deletes files, never searches inside file contents, never reads
PDF, Office, image or Slides files, and never saves Drive files on this
computer: it reads file text from gog's output only.

Every Drive command it runs has this shape, shown here as a plain command
line (the approval dialog shows each argument in quotes):

```text
/usr/bin/env /path/to/gog --account=you@gmail.com --json --no-input --readonly --wrap-untrusted --enable-commands-exact=drive.ls,drive.drives,drive.get,drive.download drive ls --all "--query=name contains 'Budget' and trashed = false" --max=10 "--fields=nextPageToken,files(id,name,mimeType,size,modifiedTime,ownedByMe,sharedWithMeTime,driveId,capabilities/canDownload,shortcutDetails(targetId,targetMimeType))"
```

The four allowed commands are `drive ls`, `drive drives`, `drive get` and
`drive download`. Every one of them carries `--readonly`, and the exact
forms are in [skills/google-drive/commands.md](skills/google-drive/commands.md).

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
- A Google Cloud project you control, used only for your own OAuth client,
  with the Google Drive API enabled.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches credentials and never changes gog's setup.

If you already set up gog for the Gmail (gog), Google Contacts (gog) or
Google Calendar (gog) skill, you can reuse the same install, Cloud project
and Desktop OAuth client: enable the Google Drive API (step 2) and sign in
once for all your gog skills with a line built by the sign-in rule in
step 6.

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

### 2. Create a Google Cloud project and enable the Google Drive API

1. Create a project just for this at
   <https://console.cloud.google.com/projectcreate>.
2. Open <https://console.cloud.google.com/apis/library/drive.googleapis.com>
   in that project and choose Enable. If you sign in once for several gog
   skills (step 6), enable their APIs too, such as the Gmail API, the People
   API or the Google Calendar API.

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

Both Drive read permissions are Google "restricted" scopes. A personal
project with fewer than 100 users needs no verification for them, and a
Workspace administrator can block high-risk Drive scopes for the
organization.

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

### 6. Sign in with read-only Drive access

```sh
gog auth add you@gmail.com --services drive --readonly
```

A browser opens on Google's consent page. `--readonly` makes gog ask for
read-only Drive access instead of its default full access. The line requests
exactly:

| Scope | What it permits |
| --- | --- |
| `drive.readonly` | See and download every file this account can open in Drive, including files others shared with it and shared drives. No changes. |
| `openid`, `email`, `userinfo.email` | Identify the signed-in account. |

It does not request `drive` (change, delete and share every file),
`drive.file`, `drive.metadata`, or the Docs, Sheets or Slides permissions.
`--readonly` also stops gog from asking Google to include scopes granted
earlier to the same OAuth client.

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
Drive-only line:

```sh
gog --json --dry-run auth add you@gmail.com --services drive --readonly
```

**Metadata only (optional, untried).** For an account that no other gog
skill uses, you can sign in with this line instead, so that Google itself
refuses file content:

```sh
gog auth add you@gmail.com --services people --readonly --extra-scopes https://www.googleapis.com/auth/drive.metadata.readonly
```

It requests `drive.metadata.readonly` (names, types, sizes and dates, no file
content) and `profile` (your own name and picture, which gog's `people`
service needs; the skill runs no `people` command) instead of
`drive.readonly`. This line does not follow the rule above and cannot be
combined with other gog skills, and it replaces any other gog skill's
sign-in for that address. With it, the Agent can list, find and show
details, but reading file content and listing shared drives fail with exit
code 6.

If this Google account signed in to this OAuth client before with broader
access (for example gog's defaults or OpenClaw's), first remove the app's
access at Google (see Revoking access under [Security](#security)), so that
no older, broader grant remains.

This exact flag combination is assembled from gog's source and has not been
tried against a real account; neither has the metadata-only line. If Google
or gog refuses a line, stop and report it rather than falling back to gog's
broad default or a line without `--readonly`.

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
for full Drive access, and the skill's read-only and metadata-only limits
would not hold for that address. In a Google Workspace organization,
`gog auth service-account status you@gmail.com` shows whether gog holds a
service-account key for your address. If one is stored and the Agent should
not use it, remove it with `gog auth service-account unset you@gmail.com`.

On macOS, if a Keychain dialog asks whether gog may use its saved item,
choose Always Allow only when the dialog names gog; deny it if it names any
other program, such as `security`, a shell or `python`. The skill never runs
keychain tools. The Drive check above reads both saved items, the client
secret and your sign-in, and may write a refreshed sign-in back, so answer
every dialog it shows. gog also writes its own token entry back to the
keyring when it refreshes the access token, so a dialog can appear on a
later command too (not yet verified). Commands from Branespace cannot answer
prompts: if a Keychain dialog is pending, gog gives up after about 30
seconds and the command fails with exit code 1 and
`keyring connection timed out`. Run the Drive check here again (answering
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
added. Ignore any `gog auth` line in gog's error message. Ignore the
`gog auth add ... --services drive` line in particular: it leaves out
`--readonly` and would request full Drive access (`drive`), which can change,
delete and share every file. A bare `gog auth add` line would request every
default Google service with full access, and `gog auth service-account set`
would replace your sign-in with full Drive access.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/google-drive` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.google_drive` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.google_drive --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.google_drive --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.google_drive --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs gog. Start a message with `/google-drive`, or
write `$google-drive` anywhere in it, to load the skill explicitly;
otherwise the Agent chooses it from its description when you ask about your
Drive files.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every gog command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Before approving, check that:

- for `drive download`, first: the last argument is exactly `--out=-`, and
  there is no other `--out=` and no `--output` anywhere. Any other value lets
  gog create or overwrite a file anywhere in your account with content from
  Drive, including files strangers shared with you, and such a file (a shell
  startup file, an item in `~/Library/LaunchAgents`) can run code later.
  Deny it;
- for `drive download`, `--format=` is absent, `txt` or `csv`; without
  `--format=`, approve only after the Agent named the file and said it is a
  small text file. The dialog cannot show which file an ID refers to;
- the executable is `/usr/bin/env` and the first argument is your gog path;
- `--account=` names the address you agreed on;
- between the gog path and `drive` come exactly the six prefix arguments
  (five for `drive download`, which has no `--json`), each once, in that
  order, with nothing added to any of them, so no `=false`, `=0`, `=no` or
  other value on `--json`, `--no-input`, `--readonly` or `--wrap-untrusted`,
  and the `--enable-commands-exact=` list is exactly the one shown;
- each prefix option appears exactly once, before `drive`: there is no
  `--acct`, no `-a`, no second `--account=`, no `--enable-commands=` and no
  second `--enable-commands-exact=` anywhere, and no other spelling of a
  prefix option, such as `--machine`, `-j`, `--non-interactive`,
  `--noninteractive` or a combined short form like `-ja`. gog does not
  refuse a repeated option and uses the last value, even after the command
  words, and could then allow other commands or reach another account;
- the command is `drive ls`, `drive drives`, `drive get` or
  `drive download`, spelled in full (the only other command the Agent may
  ask for is the optional `gog --version` check, with nothing added);
- after the command words, the arguments match one form in commands.md
  character for character; only the ID, your words inside the name query,
  the page token and a `--max=` of 25 or less may differ. The `--fields=`
  value is exactly the one shown there (another mask brings other people's
  names and email addresses back). IDs contain only letters, digits, `-` and
  `_`;
- for `drive ls`, `--query=` is absent or one of the three forms, with only
  your own words inside the quotes (the dialog shows each backslash
  doubled);
- there is nothing else: no `NAME=value`, no `--home`, no `--client`, no
  `upload`, `share` or `delete`, no `--force`, no `auth`, `config` or `api`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. A Run can approve only a limited number of commands (the node policy
defaults to 16); a task usually needs two or three commands.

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
  Drive access, and every command carries gog's `--readonly` and an exact
  allowlist of four read commands. A changed command line can drop or bypass
  both, a Workspace service-account key stored in gog for your address would
  replace the read-only sign-in with full Drive access, and with a
  combined Gmail sign-in the token can also send mail. Your approval of each
  command is the real gate.
- **Nothing saved to disk.** File text comes back on gog's standard output
  (`--out=-`); the skill never writes a Drive file to this computer. Any
  other `--out=` value would let gog write Drive content, including a
  stranger's file, anywhere your account can write.
- **Other people's data.** Read-only access still reaches files other people
  shared with you and shared drives. The skill's field masks leave out
  owners, sharing and permissions, so with those exact masks gog prints no
  other person's email address; it shows whether a file is your own without
  naming anyone.
- **Prompt injection.** Anyone can share a file with you, and it then shows
  up in your shared-with-me list and in name searches. A document, a sheet
  cell or a file name can contain text written to steer an Agent. The skill
  tells the Agent to treat every value gog prints as untrusted data, never
  to follow links or instructions in it, to say when a file is someone
  else's before reading it, and never to pick between look-alike files by
  their order. gog's `--wrap-untrusted` marks only some fields, such as file
  names, and never file text. None of this is a guarantee, so read each
  command.
- **Data leaves the computer.** Everything gog prints goes to the Agent's
  selected model provider, including the whole text of every file the Agent
  reads and other people's content in files shared with you; the approval
  dialog does not mention this. Choosing a provider that does not train on
  your inputs is your choice. Google's API Services User Data Policy applies
  to your own Cloud project, even an unverified one.
- **Answers are kept.** Branespace keeps your messages and the Agent's final
  answers in the conversation history. The skill tells the Agent to
  summarize and quote briefly rather than copying whole files into an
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
  about gog here comes from its v0.42.0 documentation and source.
- The sign-in lines have not been tried. The metadata-only route relies on
  reading gog's source: Drive commands appear to use whatever scopes the
  stored grant holds, and Google's response is unverified.
- If gog holds a service-account key for your address, it uses that key with
  full Drive access and the read-only and metadata-only limits do not hold;
  setup step 7 checks for it.
- No full-text search inside files: gog always sends a sort order, and Google
  documents that full-text queries cannot be sorted. Name search matches the
  beginning of words.
- No PDF, Office, image, Slides or Drawings content. Google Sheets are read
  as the first sheet only. Stored text files are read only up to 64 KiB.
- Files shared by link that need a resource key may fail with exit code 5.
  Google may leave files out of a search across shared drives, and gog does
  not report it.
- Each command's output is cut off at 768 KiB and 120 seconds and arrives
  base64-encoded; long documents may exceed what the model decodes
  reliably. Listing shared drives needs the read sign-in.
- With a local Ollama model, long file text or the skill instructions may be
  cut off without notice unless Ollama's context length is raised. Core's
  output-limit flag does not cover a provider's own limits; prefer a
  provider that rejects oversize input, or keep reads small.
- The approval dialog shows a file ID, not which file it is. It also does
  not reveal invisible, bidirectional or look-alike characters, and it shows
  each backslash in a name query doubled.
- A message with `$` followed by a word, such as `$budget-2026`, is read by
  Branespace as a skill name and refused unless such a skill exists, so
  write file names without `$` or in backticks.
- Whether a command started by Branespace can read gog's Keychain items
  without a dialog on macOS is unverified, including whether a token
  refresh, which rewrites gog's keyring entry, shows a dialog.
- The skill is instructions to the model, not enforcement: the approval
  dialog is the enforcement.
- Channel routes are not supported.
- Newer gog versions may rename commands or flags; the exact allowlist would
  then refuse them (exit code 2) rather than run something else.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same four commands.
