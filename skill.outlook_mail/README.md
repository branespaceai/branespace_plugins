# Outlook mail skill (Himalaya)

This plugin is a Branespace Agent skill that lets an Agent read your Outlook
mail and create drafts, in a Microsoft 365 work or school account or a
personal Outlook.com account. The skill teaches the Agent to run
[Himalaya](https://github.com/pimalaya/himalaya), an open-source (MIT or
Apache-2.0) email command-line tool, with its Microsoft Graph backend, as
ordinary computer commands that you approve one at a time. Himalaya gets its
Microsoft token from [Ortie](https://github.com/pimalaya/ortie), a small
open-source token helper from the same project.

You install both tools, register your own Microsoft Entra apps and sign in
with Ortie in your own terminal. Ortie keeps the tokens in your operating
system's keyring, and Branespace Core does not store them. Whatever an
approved command prints still goes to the Agent's model provider, so deny
any command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against Himalaya v3.0.0 and Ortie
v3.1.0. It has not been run against a live Microsoft account or real Himalaya
and Ortie binaries; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- List your top-level folders.
- List the newest messages of a folder or the whole mailbox, optionally only
  unread ones or ones with attachments, and page through them.
- Search messages by plain words in the sender, subject and body.
- List the messages of one conversation.
- Read one message as text, without marking it as read.
- List a message's attachments by name, type and size, without their
  content.
- Create a plain-text draft, new or as a reply, after you agree to its exact
  recipients, subject and body in the conversation.

The skill tells the Agent never to send, delete, move, copy, flag or mark
mail, never to download attachments and never to change folders or
settings, and your approval of each command enforces that. You review and
send drafts from Outlook yourself.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /opt/homebrew/bin/himalaya --account=outlook-read --json msgraph message list --folder=inbox --top=10 --select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments
```

The allowed commands are `msgraph mail-folder list`, `msgraph message list`,
`message read`, `msgraph attachment list` and `msgraph message create`. Only
`msgraph message create` uses the drafts account, and only `message read` and
`msgraph attachment list` run without `--json`. The exact forms are in
[skills/outlook-mail/commands.md](skills/outlook-mail/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, an R&D candidate, Windows
  PowerShell commands only), but this skill is supported only on macOS today
  (see [Platforms](#platforms)).
- Himalaya and Ortie installed on the same computer, and a Microsoft 365
  work or school mailbox or a personal Outlook.com mailbox.
- Your own Microsoft Entra app registrations, which need a Microsoft Entra
  directory (step 3).

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes Himalaya's or Ortie's
setup.

### 1. Install Himalaya and Ortie

With Homebrew:

```sh
brew install himalaya
brew install pimalaya/tap/ortie
```

This skill works only with Himalaya 3.0.0, released on 2026-11-26, which
Homebrew's formula installs as of 2026-12-05. A later `brew upgrade` can
move Himalaya to a release this skill was not checked against; the Agent
then stops until the skill is updated, so you may want to keep it at 3.0.0
with `brew pin himalaya`. Without Homebrew, with Rust installed, run
`cargo install --locked himalaya --version 3.0.0`.

The skill needs Ortie 3 and was checked against Ortie 3.1.0, which the
project's Homebrew tap, `pimalaya/tap/ortie`, installs. If another tool
already uses Ortie 2, read Ortie's migration notes before upgrading it,
because Ortie 3 changed its configuration and commands. A new setup gives
Ortie a configuration file of its own with `-c`, so it changes nothing in
Ortie's default configuration. If you set this skill up earlier with
Himalaya 2.1.0, keep the files of steps 4 and 6 as they are (Ortie 3 loads
that Ortie file, in Ortie's default place, unchanged), leave `-c` and its
path out of the `ortie` lines of step 5, and give the Agent the new
Himalaya's path (step 7). The projects' `install.sh` scripts download the
newest release without checking it, so they are not recommended here. Core's
computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
run there.

Then check both:

```sh
himalaya --version
ortie --version
```

Himalaya's first line must start with `himalaya v3.0.0`, and Ortie's with
`ortie v3.`, such as `ortie v3.1.0`. If Himalaya shows another version,
Homebrew may have installed a later release, or another Himalaya comes first
on your `PATH`. The Agent also checks Himalaya's version before its first
mail command and stops on any other.

### 2. Check the terminal's environment

Branespace runs Himalaya with only a few environment variables. Himalaya 3
and Ortie 3 read no `HIMALAYA_CONFIG` or `ORTIE_CONFIG`, and a new setup
gives Ortie its file with `-c`. On Linux, before step 5, check one more
variable:

```sh
printenv XDG_CONFIG_HOME
```

If it prints a folder other than your home folder followed by `/.config`,
Himalaya in that terminal also reads `himalaya/config.toml` in that folder,
and Ortie run without `-c` reads `ortie/config.toml` there; commands run by
Branespace read neither, so run steps 5 to 7 in a terminal without it. On
macOS, Himalaya does not use `XDG_CONFIG_HOME`. A network that needs a proxy
variable such as `HTTPS_PROXY` does not work either, because Branespace's
sealed environment drops it. Values of such variables can be secrets: never
paste them into a conversation.

### 3. Register your Microsoft Entra apps

Microsoft requires every new app registration to belong to a Microsoft Entra
directory. A work or school account has one. A personal Outlook.com account
has none, so create a free one first, for example by signing up for a free
Azure account with that Microsoft account; Microsoft may ask you to verify
your identity. That route has not been verified.

Open <https://entra.microsoft.com>, go to App registrations and choose New
registration:

- name: `Branespace Outlook read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with the
  value `http://localhost`.

Choose Register and note the Application (client) ID; it is an identifier,
not a secret. Under API permissions, choose Add a permission, Microsoft
Graph, Delegated permissions, and add `Mail.Read` and `offline_access`;
`User.Read` is already there. Add no client secret or certificate.

| Permission | What it permits |
| --- | --- |
| `Mail.Read` | Read your mail. No changes. |
| `User.Read` | Read your basic profile. |
| `offline_access` | Keep the sign-in through a refresh token. |

Only if you want drafts, register a second app the same way, named
`Branespace Outlook drafts`, with `Mail.ReadWrite` instead of `Mail.Read`.
Microsoft describes `Mail.ReadWrite` as creating, reading, updating and
deleting mail: drafts need it, and it also allows moving and deleting your
messages. It does not include sending. Two apps keep the read sign-in at
`Mail.Read`: Microsoft's documentation says that a token carries every
permission you have granted to the same app for Microsoft Graph, so one app
with both would give the read sign-in `Mail.ReadWrite` as well. Never add
`Mail.Send`, application permissions or permissions for other services to
either app.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps. Ask
an administrator to approve exactly these delegated permissions for your app
rather than to loosen the policy. Conditional Access or other sign-in rules
can still block the sign-in, and the skill has no way around them.

### 4. Configure Ortie

Ortie gets a file of its own for this skill, in a folder only you can open:

```sh
mkdir -p -m 700 ~/.config/brane-outlook-mail
chmod 700 ~/.config/brane-outlook-mail
```

Write this file at `~/.config/brane-outlook-mail/ortie.toml`, on macOS and
Linux alike. Put your client IDs in place of `READ-APP-CLIENT-ID` and
`DRAFTS-APP-CLIENT-ID`, and leave out the `outlook-drafts` part if you do
not want drafts:

```toml
[accounts.outlook-read]
client-id = "READ-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Mail.Read", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-read -w "$(cat)"'

[accounts.outlook-drafts]
client-id = "DRAFTS-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Mail.ReadWrite", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-drafts", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-drafts -w "$(cat)"'
```

`common` works for both kinds of account; for an app registered for one
organization only, put that organization's tenant ID in its place. Microsoft
ignores the port of a `localhost` redirect address, and Ortie waits on that
port for your browser to come back (not verified). `auto-refresh` lets Ortie
renew an expired access token by itself. The storage lines keep each
account's token in your macOS Keychain, under the service `ortie` and the
account's name. The write command puts the token text, including the refresh
token, on the command line of `security` while it runs, so other programs
running as you, and administrators, can briefly see it in the process list.
That happens in your own session when you sign in and whenever Ortie
refreshes a token, also during commands run by Branespace. The file holds
client IDs and commands, no secret, but Ortie runs its storage commands with
your full authority, so keep it private to you.

On Linux, use `secret-tool` for the storage lines instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "outlook-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/outlook-read service ortie account outlook-read"
```

### 5. Sign in with Ortie

```sh
ortie -c ~/.config/brane-outlook-mail/ortie.toml -a outlook-read auth get
ortie -c ~/.config/brane-outlook-mail/ortie.toml -a outlook-read token inspect
```

Ortie prints a link to Microsoft's sign-in and consent page and waits for
your browser to come back; open the link and sign in with the mailbox you
want the Agent to read. The second line prints only facts about the token:
its type, when it was issued and expires, whether a refresh token is present
and the granted scopes, never the token itself. Check that a refresh token
is present (`Refresh token` is `yes`) and that the scopes include
`Mail.Read` but neither `Mail.ReadWrite` nor `Mail.Send`.

Only for drafts:

```sh
ortie -c ~/.config/brane-outlook-mail/ortie.toml -a outlook-drafts auth get
ortie -c ~/.config/brane-outlook-mail/ortie.toml -a outlook-drafts token inspect
```

The scopes must include `Mail.ReadWrite` and not `Mail.Send`. If Ortie
cannot capture the redirect itself (for example, port 8765 is taken), it
prints an error and a line of the form
`ortie -c ... -a ... auth resume --state=... --pkce=... --redirect-uri=... <REDIRECTED_URI>`.
Sign in, copy the address your browser was sent to from its address bar (it
contains an authorization code), and put it in place of `<REDIRECTED_URI>`
in that command, in your own terminal. Never paste the printed line, which
holds the PKCE verifier, or that address into a Branespace conversation.

### 6. Configure Himalaya

Write this file at `~/Library/Application Support/himalaya/config.toml` on
macOS, or `~/.config/himalaya/config.toml` on Linux. Put your mailbox address
in place of `you@example.com`, the output of `command -v ortie` in place of
`/absolute/path/to/ortie` and the output of
`echo ~/.config/brane-outlook-mail/ortie.toml` in place of
`/absolute/path/to/ortie.toml`, and leave out the `outlook-drafts` part if
you do not want drafts:

```toml
[accounts.outlook-read]
email = "you@example.com"
msgraph.auth.token.command = ["/absolute/path/to/ortie", "-c", "/absolute/path/to/ortie.toml", "-a", "outlook-read", "token", "show"]

[accounts.outlook-drafts]
email = "you@example.com"
msgraph.auth.token.command = ["/absolute/path/to/ortie", "-c", "/absolute/path/to/ortie.toml", "-a", "outlook-drafts", "token", "show"]
```

Both paths must be absolute: commands run by Branespace find only programs
in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`, and Himalaya starts Ortie
without a shell, so `~` is not expanded. No account is marked
`default = true`; every command the Agent runs names its account. Give these
accounts no other backend, such as IMAP or SMTP. Himalaya 3 also reads
`~/.config/himalaya/config.toml` on macOS and `~/.himalayarc`, and merges
every file it finds, each over the one before; if such a file exists, it
must not mention `outlook-read` or `outlook-drafts`, and Himalaya refuses the
whole configuration when any file holds a key it does not know. Himalaya
runs the named account's token command on every command, with your full
authority, so keep the file private to you.
Himalaya runs Ortie with your Microsoft tokens, so never keep Ortie under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders.

### 7. Check it in your terminal

```sh
himalaya --account=outlook-read msgraph mail-folder list --top=5
himalaya --account=outlook-drafts msgraph mail-folder list --top=1
```

Each line prints a few of your folders. The second checks the drafts sign-in
without creating anything; run it only if you set up drafts. Whether a
command started by Branespace can then read the Keychain items without a
dialog has not been verified.

Note Himalaya's path with `command -v himalaya` and give it to the Agent
together with your mailbox address. The skill never looks the path up itself.
The Agent restates them in its replies, so that later turns of a long
conversation still have them, and asks you for them again when it no longer
sees them.

The skill refuses a Himalaya under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

### Signing in again

When the Agent reports status 401 or an error that mentions the secret
command, run that account's step 7 line
(`himalaya --account=outlook-read msgraph mail-folder list --top=5`, or the
`outlook-drafts` line). If it fails in your terminal, repeat that account's
`auth get` line from step 5, without `-c` and its path if you kept the Ortie
file of an earlier setup (step 1). If it works in your terminal but not for
the Agent, a variable from step 2 is the likely cause. Ignore any command
line in Himalaya's or Ortie's error messages.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/outlook-mail` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.outlook_mail` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.outlook_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.outlook_mail --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.outlook_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs Himalaya. Start a message with
`/outlook-mail`, or write `$outlook-mail` anywhere in it, to load the skill
explicitly; otherwise the Agent chooses it from its description when you ask
about your Outlook mail.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every Himalaya command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for every
command that saves a draft, so that no draft can be saved a second time
without your approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your Himalaya
  path;
- the next argument is `--account=outlook-read`, or `--account=outlook-drafts`
  only for `msgraph message create`, followed by `--json`, which only
  `message read` and `msgraph attachment list` leave out, and nothing else
  comes before the command words. `message read` and
  `msgraph attachment list` never carry `--json`, anywhere on the line;
- no option appears twice and every option is written in full with `=`, in
  one argument: there is no `-a`, no separate account name, no other short
  option, and no `--config`, `--log-file` or `--log-level` anywhere. Himalaya
  accepts options anywhere on the line, even after the command words, and
  could then use another account or another configuration;
- the command words are `msgraph mail-folder list`, `msgraph message list`,
  `message read`, `msgraph attachment list` or `msgraph message create`,
  spelled exactly so, with no other name or shortened name (the only other
  command the Agent may ask for is the `--version` check, with nothing
  added);
- after the command words come only the documented values: `--folder=` with
  a folder name or ID, `--top=` from 1 to 25 for messages, or exactly
  `--top=100` for folders, the exact `--select=` list, one documented
  `--filter=` or `--search=` with plain words in double quotes, and
  `--skip=`; a message ID, `--mailbox=` with that message's folder ID and
  `--backend=msgraph` to read a message; a message ID to list attachments;
  or `--folder=drafts`, `--` and the message text for a draft. Every folder,
  message or conversation ID (in `--folder=` or `--mailbox=`, after `read`
  or `list`, or between the quotes of the conversation filter) is one
  unbroken run of letters, digits, `-`, `_` and `=` that starts with a
  letter or digit: deny any ID with `/`, `?`, `$`, `&`, `#`, `%`, `'`, a
  space or any other character, because Microsoft Graph IDs hold none of
  them and a quote could end the conversation filter early;
- for a draft, the message text starts with `From: ` and your own address,
  its To, Cc, Bcc, Subject and body are exactly what you agreed, the Subject
  contains no `=?`, the Subject and body hold no three spaces or three `\n`
  in a row, no two quotation marks in the text have only spaces between
  them, such as `\" \"` or the same with typographic quotes, it has no other
  header lines, and for a reply its In-Reply-To and References name the
  message you are answering;
- nothing else: no `send`, `delete`, `move`, `copy`, `update`, `get` or
  `request`, no `--seen`, `--raw`, `--output`, `--attach` or `--body-file`,
  no `imap`, `smtp`, `account`, `mcp` or `json-schema`, no `NAME=value`, and
  no `ortie`, `security` or `secret-tool`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters, so also check a draft's
recipients in Outlook before sending it. A Run can approve only a limited
number of commands (the node policy defaults to 16), so the Agent lists or
searches first and reads only what you need.

## Platforms

- The skill text is platform-neutral. Himalaya and Ortie run on macOS, Linux
  and Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill is supported only on macOS today: on Linux,
  the keyring that Ortie uses probably cannot be reached from commands run
  by Branespace, so the skill loads there, but it is not supported.
- Keyrings: on macOS, Ortie reads and saves the token with
  `/usr/bin/security`, the program that created the Keychain item, which
  macOS normally allows without a dialog; whether a command started by
  Branespace reads it without a dialog has not been verified. On Linux,
  `secret-tool` reaches the Secret Service keyring over the D-Bus session
  bus, and commands run by Branespace get no D-Bus session address
  (`DBUS_SESSION_BUS_ADDRESS`) and no `XDG_RUNTIME_DIR`; this has not been
  tried.
- The skill runs Himalaya only through the exact `/usr/bin/env` executable
  that Web Shell conversations on macOS and Linux admit. Channel routes, such
  as a phone channel, admit only a shell, so the skill does not run there; it
  never builds Himalaya commands as shell scripts.

## Security

- **Tokens stay with Ortie.** Ortie keeps the tokens in your OS keyring,
  outside Branespace, and Branespace Core does not store them. Himalaya keeps
  none; it runs Ortie on every command. The skill tells the Agent never to
  run `ortie`, read their files or the keyring, or run keychain tools. Any
  command output, including a secret if an approved command printed one, is
  sent to the Agent's model provider. Branespace's Run record keeps only the
  exit code and output sizes, not the output itself, but the Agent's reply,
  which is saved in the conversation, can repeat it, so deny anything that
  could print one. A Keychain item that `security` created can be read by
  any later `security` command run as you, without a dialog, so deny any
  command that names `security`. Commands run as your user account with your
  full authority; Core's computer resource is not a sandbox.
- **Least privilege, enforced by Microsoft.** The read sign-in has
  `Mail.Read` only, and no sign-in has `Mail.Send`, so neither token can send
  mail. The drafts sign-in's `Mail.ReadWrite` also allows moving and deleting
  messages, and Himalaya has no read-only mode, no command allowlist and no
  send guard. Your approval of each command is the real gate.
- **Prompt injection.** Anyone can email you text written to steer an Agent.
  The skill tells the Agent to treat every value Himalaya prints as untrusted
  data, including sender names, addresses, dates and subjects, and never to
  follow links or instructions in it. Himalaya adds no untrusted-content
  markers, and a message without a plain-text part is shown as raw HTML. None
  of this is a guarantee, so read each command, especially a draft's
  recipients and body.
- **Reading changes nothing.** Reading a message leaves its read state as it
  was. The attachment list shows each file's ID, name, type and size, never
  its content. Microsoft sends that content to Himalaya to build the list,
  but attachments are never saved or opened.
- **Data leaves the computer.** Everything Himalaya prints goes to the
  Agent's selected model provider, including message text; the approval
  dialog does not mention this. The Agent searches narrowly and reads only
  what the task needs.
- **Remote content.** Opening an HTML message or draft in Outlook can load
  remote images from the sender's servers. The skill creates plain-text
  drafts only and never quotes the original unless you ask, so its drafts
  carry no remote images or tracking links unless you ask for a specific
  link.
- **Unclear drafts are never repeated.** A timeout or a network error can
  happen after Microsoft already stored a draft. If a draft's result is
  unclear, or no reply reports it because the turn was interrupted or
  failed, the Agent never creates it again by itself: it lists the Drafts
  folder with the read account and tells you what it found. Until that check
  is complete, each reply restates the mailbox, the recipients, the answered
  message, the subject and the opening of the body, and when you ask for the
  draft again, the Agent runs the check first.
- **Revoking access.** For a personal account, open
  <https://account.live.com/consent/Manage> and remove both apps. For a work
  or school account, use <https://myapps.microsoft.com>, or ask an
  administrator, who must remove any consent an administrator granted.
  Deleting the app registrations in the Entra admin center stops every
  sign-in that uses them. Then delete the stored tokens:

```sh
security delete-generic-password -s ortie -a outlook-read
security delete-generic-password -s ortie -a outlook-drafts
secret-tool clear service ortie account outlook-read
secret-tool clear service ortie account outlook-drafts
```

The first two lines are for macOS and the last two for Linux. Deleting the
stored tokens does not revoke the consent at Microsoft.

## Limitations and unverified items

- Not yet run against a live Microsoft account or real Himalaya and Ortie
  binaries. Everything about Himalaya and Ortie here comes from their source
  at v3.0.0 and v3.1.0, and everything about Microsoft from its
  documentation.
- Personal Outlook.com accounts, including the free Entra directory step and
  Microsoft's acceptance of their tokens for Microsoft Graph, are not
  verified live. Ortie's documentation warns that personal accounts can get
  tokens Microsoft Graph rejects when a shared Microsoft app is used.
- Sign-in through the `localhost:8765` redirect, the Keychain storage lines,
  token refresh during commands run by Branespace, and reading the Keychain
  from those commands without a dialog are not verified.
- How Microsoft Graph treats the documented filters, plain search words,
  paging with `--skip=`, and drafts built from MIME text, including whether a
  reply draft joins its conversation in Outlook and how non-ASCII subjects
  appear, is not verified.
- The skill is instructions to the model, not enforcement: Microsoft's
  permissions and the approval dialog are the enforcement.
- Drafts are plain text, at most 4,000 bytes with their header lines, with
  no attachments, no HTML, no three spaces or line breaks in a row and no
  quoted original unless you ask. A draft holds no two quotation marks of
  any kind with only spaces between them, such as `" "`, because in the
  approval dialog such a pair can look like the end of one argument and the
  start of another; quotes around words are fine. The Agent repeats the
  whole draft in its review, so this limit keeps the review short.
  Subfolders below the top level cannot be listed.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.
- The skill works only with Himalaya 3.0.0, the release its commands and
  output were checked against. Himalaya 3.0.0 changed how a message is
  found, and how results, refusals and the next page are printed, without
  refusing any command of the earlier release, and a later release can do
  the same, so the Agent checks the version before its first mail command
  and stops on any other.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
