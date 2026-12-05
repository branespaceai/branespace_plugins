# Superhuman Mail skill (mcporter)

This plugin is a Branespace Agent skill that lets an Agent work with your
Superhuman Mail account. The skill teaches the Agent to run
[mcporter](https://github.com/openclaw/mcporter), an open-source (MIT)
command-line client for MCP servers, against Superhuman's official hosted
MCP server, as ordinary computer commands that you approve one at a time. It
lists and reads your threads, messages, drafts, labels and linked accounts,
finds free meeting times, and asks Superhuman's AI (Ask AI) questions about
your mail and calendar when you ask one. It has exactly one action beyond
reading: saving a draft, only after you agree to the exact recipients or
thread, subject and text. It never sends, updates or discards anything: you
check the draft and send it from Superhuman yourself.

You install mcporter, write a config file for this skill and sign in to
Superhuman once in your own terminal. mcporter keeps the tokens in its own
plaintext file, readable only by your user account, and Branespace Core
does not store them. Superhuman offers no read-only or narrower sign-in:
the sign-in can do everything you can do in Superhuman, including sending.
The config file's tool list, the skill's fixed commands and your approval of
every command are the only limits. Whatever an approved command prints goes
to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against mcporter 0.14.2 and Superhuman's
hosted MCP server as documented on 2026-10-08. It has not been run against a
live Superhuman account, and neither was the kick-start prototype it follows;
every tool argument name in it is unconfirmed until your first live use. See
[Limits](#limits-and-unverified-items).

## What the Agent can do

- List your threads, 20 at a time, from the inbox or from all mail,
  optionally only unread or starred threads, or those from or to one
  address.
- Read a thread, or one message of a thread read earlier.
- List your drafts and read one draft.
- List your labels and your linked accounts, to show which account is the
  default.
- Find free times for a meeting with up to 10 participants. It books
  nothing.
- Ask Superhuman's AI a question about your mail and calendar, only when you
  ask one that needs it; the answer is Superhuman's interpretation, with
  sources.
- Only after you agree to the exact text: save a new draft, or a reply in a
  thread, in Superhuman's Drafts of your default account, with a plain-text
  body of up to 5,000 characters, then read it back and compare it with what
  you agreed to.

It never sends, schedules, undoes, updates or discards anything, never
trashes, archives, labels or marks mail, never unsubscribes, never creates
events or reminders, never reads attachments or read receipts, never changes
your writing personalization and never links, removes or switches accounts.
mcporter itself has no read-only mode: the config file's tool list and your
approval of each command enforce this.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /Users/you/.local/bin/mcporter --config /Users/you/.config/brane-superhuman/mcporter.json call brane-superhuman-mail.list_threads --args '{"labels":["INBOX"],"limit":20}' --output json --no-oauth
```

The allowed Superhuman tools are `list_threads`, `get_thread`,
`get_message`, `list_drafts`, `get_draft`, `list_labels`, `list_accounts`,
`get_availability`, `query_email_and_calendar` and `create_or_update_draft`.
Every call names your config file with `--config`, passes one JSON object of
documented arguments with `--args`, and ends with `--output json --no-oauth`;
the only other command is a connection check,
`list brane-superhuman-mail --json --no-oauth`. `brane-superhuman-mail` is
the name of Superhuman's server in your config file. The exact forms are in
[skills/superhuman-mail/commands.md](skills/superhuman-mail/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, Windows PowerShell
  commands only); this skill is supported only on macOS today (see
  [Platforms](#platforms)).
- mcporter 0.14.2 or later installed on the same computer.
- A Superhuman Mail account that may use Superhuman's MCP server (see setup
  step 1), and Chrome with the Superhuman Mail extension on that computer
  for the one-time sign-in.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes mcporter's setup. The
same steps are in
[skills/superhuman-mail/setup.md](skills/superhuman-mail/setup.md).

The skill uses Superhuman Mail's official hosted MCP server at
`https://mcp.mail.superhuman.com/mcp` only. Superhuman Mail has no public
API and no personal API tokens, and tools that copy Superhuman's cookies or
tokens out of Chrome or the desktop app are not supported: they go around
Superhuman's sign-in, which its terms forbid.

### 1. Check Superhuman's requirements

Superhuman's help article lists these, and none of them has been tried with
this skill:

- a Superhuman Mail plan of Business or higher; the MCP server is not
  available on Starter;
- Ask AI turned on for the account, which then indexes the mail for up to
  about two days; with Ask AI on, Superhuman stores the mail through a
  third-party vendor and keeps Ask AI questions and answers (its Ask AI help
  article);
- Chrome with the Superhuman Mail extension installed and up to date, which
  Superhuman uses for the sign-in;
- for an Enterprise or managed account, MCP access turned on through your
  customer success manager.

The sign-in can do everything you can do in Superhuman, including sending:
Superhuman offers only identity scopes and no read-only sign-in. The skill's
fixed commands, the config file's tool list and your approval of every
command are the only limits.

### 2. Install mcporter

macOS: download the standalone build from
<https://github.com/openclaw/mcporter/releases>, which Apple has notarized:
`mcporter_<version>_darwin_arm64.tar.gz` for Apple silicon or
`mcporter_<version>_darwin_x86_64.tar.gz` for Intel, together with
`checksums.txt`. Compare the checksum, unpack the archive and move the
`mcporter` file into a folder on your terminal's PATH, such as `~/.local/bin`:

```sh
shasum -a 256 mcporter_0.14.2_darwin_arm64.tar.gz
grep darwin_arm64 checksums.txt
tar -xzf mcporter_0.14.2_darwin_arm64.tar.gz
```

The two checksums must match. The archive's exact contents are not verified.

Homebrew (`brew install steipete/tap/mcporter`) and npm
(`npm install -g mcporter`, with Node.js 24 or later) install a Node.js
script instead, whose first line is `#!/usr/bin/env node`. Branespace runs
commands with a `PATH` that has no node, so it can start that script only by
naming node and the script by their absolute paths, as
[commands.md](skills/superhuman-mail/commands.md) describes. That form is
not verified.

Linux: use npm with Node.js 24 or later; mcporter publishes no standalone
build for Linux. Not verified.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
run there.

Then check it:

```sh
mcporter --version
command -v mcporter
```

The skill was written against mcporter 0.14.2; use that version or later.

### 3. Check the terminal's environment

Branespace runs mcporter with only a few environment variables, so mcporter
then reads its sign-in from `~/.mcporter/credentials.json`, and the sign-in
in step 5 must land in the same file. Before step 4, check your terminal:

```sh
env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='
```

This prints only variable names. If `XDG_DATA_HOME` prints, run steps 5 and
6 in a terminal without it: mcporter would store the sign-in under
`$XDG_DATA_HOME/mcporter`, where mcporter run by Branespace never looks.
Setup then seems to work in your terminal, but the Agent's commands fail
with an `auth` issue. If an `MCPORTER_` name prints, also use a terminal
without it: those variables change how mcporter behaves in that terminal
only, so your setup could differ from what the Agent's commands do. Values
of these variables can be secrets: never paste them into a conversation.

mcporter's standalone build for macOS is a Bun executable. Bun also reads any
`.env` or `.env.*` file, such as `.env.local` or `.env.development.local`, and
`bunfig.toml` from the folder mcporter runs in, and such files could move the
vault, record the traffic, mail included, to files, replace Superhuman's
answers, start a background process or change how mcporter behaves. So run
steps 5 and 6, the reset under Signing in again and the line under Removing
access from the config folder of step 4, `~/.config/brane-superhuman`, which
holds only `mcporter.json`. Those blocks start with
`cd ~/.config/brane-superhuman`. The folder that the approval dialog shows for
the Agent's commands must hold none of these files either; look once with
`ls -A` and that folder's path. That the released build reads these files was
read from mcporter's build script and Bun's documentation, not verified live.

### 4. Write the config file

The skill uses a config file of its own, so that mcporter reaches only
Superhuman and only the tools the skill uses. The same lines make mcporter's
own folder `~/.mcporter`, where step 5 stores the sign-in, readable only by
your account:

```sh
mkdir -p -m 700 ~/.config/brane-superhuman ~/.mcporter
chmod 700 ~/.config/brane-superhuman ~/.mcporter
```

Save this as `~/.config/brane-superhuman/mcporter.json`:

```json
{
  "mcpServers": {
    "brane-superhuman-mail": {
      "baseUrl": "https://mcp.mail.superhuman.com/mcp",
      "auth": "oauth",
      "oauthRequestedScope": "openid email profile offline_access",
      "oauthRedirectUrl": "http://127.0.0.1:41734/callback",
      "allowedTools": [
        "list_threads",
        "get_thread",
        "get_message",
        "list_drafts",
        "get_draft",
        "list_labels",
        "list_accounts",
        "get_availability",
        "query_email_and_calendar",
        "create_or_update_draft"
      ]
    }
  },
  "imports": []
}
```

Then make the file readable only by you and check the folders:

```sh
chmod 600 ~/.config/brane-superhuman/mcporter.json
ls -A ~/.config/brane-superhuman
ls -ld ~/.config/brane-superhuman ~/.config/brane-superhuman/mcporter.json ~/.mcporter
```

`ls -A` must list only `mcporter.json`, and `ls -ld` must show `drwx------`
for both folders and `-rw-------` for the file.

| Setting | Why |
| --- | --- |
| `brane-superhuman-mail` | The server's name, one that no general mcporter setup uses: mcporter keeps one stored sign-in per server name and address (see step 5). |
| `baseUrl` | Superhuman's official hosted MCP server. |
| `"auth": "oauth"` | mcporter signs in with OAuth. With no client of its own configured, it registers itself with Superhuman through dynamic client registration, which Superhuman's sign-in server offers. |
| `oauthRequestedScope` | Asks for the four scopes Superhuman's sign-in server offers, all of them about identity. `offline_access` asks for a refresh token, so that mcporter can renew the sign-in without a browser. Without this setting, mcporter would most likely ask for no scope at all: its MCP library takes a scope only from Superhuman's sign-in challenge, its resource metadata or mcporter's registration, and none of them names one (Superhuman's checked on 2026-10-08), and it adds `offline_access` only to such a scope (read from the source). Whether Superhuman then issues a refresh token is not verified. |
| `oauthRedirectUrl` | Fixes the local address that receives Superhuman's answer during sign-in. Without it, mcporter picks a new port every time and registers a new client with Superhuman at every sign-in. If port 41734 is in use, choose another port above 1024 and sign in again with the reset line under Signing in again. That Superhuman accepts this address is not verified; if its sign-in refuses `127.0.0.1`, replace the value with `http://localhost/callback` and sign in again with the reset line, and mcporter then registers a new client at every sign-in (not verified). |
| `allowedTools` | The ten tools the skill uses, exactly one of which writes: `create_or_update_draft`. mcporter hides every other Superhuman tool and refuses to call it. The list works only inside mcporter: Superhuman would accept the token for every tool. |
| `"imports": []` | Stops mcporter from also loading the MCP servers that other programs, such as Cursor, Claude, Codex, Windsurf, OpenCode or VS Code, have configured. |

The file holds no secret and no `$`: mcporter would fill in a `${NAME}`
from the environment. The Agent never reads it, but every command depends on
it, so keep it as shown and never point it at another server.

### 5. Sign in to Superhuman

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json auth brane-superhuman-mail --no-browser
```

mcporter prints a sign-in address and waits for up to about five minutes. Open
that address in Chrome, where the Superhuman Mail extension is installed and
up to date and you are signed in to Superhuman, and allow the access there.
When the sign-in finishes, the command ends without a message (read from
mcporter's source). The address belongs to this sign-in only: never paste it
into a conversation. If Superhuman keeps returning to its sign-in page, its
help article says to update the Superhuman Mail extension in Chrome and try
again. That this sign-in works with mcporter has not been verified.

mcporter keeps one stored sign-in per server name and address, not per config
file, and reuses it whatever scopes it holds. Another setup that defined a
server named `brane-superhuman-mail` at `https://mcp.mail.superhuman.com/mcp`
would share this sign-in, and removing the sign-in in either setup removes it
for both. So never define or sign in to a server with this name in any other
config file. If Superhuman's sign-in server rotates refresh tokens on every
use (not verified), only one copy of a stored sign-in can keep working: the
first renewal from one copy ends the other. So never copy, sync or restore
mcporter's vault file for use in two places at once, such as on two computers;
a separate sign-in from another vault is a separate grant (inferred).

mcporter stores the tokens and its registration in
`~/.mcporter/credentials.json`: a plaintext JSON file, not your operating
system's keyring. mcporter creates that file readable only by your account
(mode 0600), but it keeps the mode of a file that already exists, such as one
written by mcporter before 0.11 or copied from elsewhere (read from mcporter's
source), which is why step 4 makes the folder private. Any program running as
you can still read the file; never paste it into a conversation.

### 6. Check it

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json list brane-superhuman-mail
```

This lists the ten tools from step 4 and nothing else. If it lists more,
the `allowedTools` list is missing or misspelled: fix the file. If a tool is
missing, Superhuman may have renamed it, and the skill cannot use it until
it is updated.

Superhuman's access tokens expire; Superhuman publishes no lifetimes.
mcporter renews them with the stored refresh token, without a browser (read
from its source). Whether Superhuman gives mcporter a refresh token is not
verified; if it does not, the Agent's commands fail with an `auth` issue
once the access token expires, and you sign in again.

### 7. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
Superhuman Mail setup
mcporter: /Users/you/.local/bin/mcporter
config: /Users/you/.config/brane-superhuman/mcporter.json
```

The mcporter line holds the output of `command -v mcporter`, and the config
line the full path of the config file in your home folder, without `~`:
`/Users/NAME/.config/brane-superhuman/mcporter.json` on macOS, or
`/home/NAME/.config/brane-superhuman/mcporter.json` on Linux, so that the
approval dialog shows the real file; the skill accepts no other place. For a
Homebrew or npm install, replace the mcporter line with two lines, `node` with
the output of `command -v node` and `cli` with the output of
`realpath "$(command -v mcporter)"`, which ends in `mcporter/dist/cli.js`.
This form is not verified. The skill refuses an mcporter, node or cli path
under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
`/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
`/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts
with a dot, such as `/.vol`, which other accounts or removable disks can fill
or which lead into such folders. The message holds no token, only the paths.
The Agent restates them in its replies, so that later turns of a long
conversation still have them, and asks you for this message again when it no
longer sees them.

### 8. First live use

The skill has not been run against a live Superhuman account, and every
argument name in it is unconfirmed until this first use. The first time, ask
the Agent for small steps and compare each with what Superhuman shows: the
check, which must list exactly the ten tools, after which the Agent compares
each tool's argument schema with the keys the skill uses and reports every
difference, including any key that selects an account, such as `acting_email`,
or asks for more of a thread, such as `message_limit`, which the skill does
not use; a list of your linked accounts, which must show your account as the
default; a list of a few inbox threads; a read of one of those threads; free
times for a short meeting with one colleague; one Ask AI question about a
recent thread; an exact-text draft to your own address, after checking the
review and the approval dialog; a read-back of that draft, which the Agent
compares with the agreed recipients, subject and body, word for word; and
deleting that test draft in Superhuman, which you do there. Never use
important correspondence for a test, and keep tokens and sign-in addresses out
of any report.

### Signing in again

When the Agent reports an `auth` issue, repeat step 5 exactly, with the
config file. If that fails too, use the reset line, which first removes the
stored sign-in and registration:

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json auth brane-superhuman-mail --reset --no-browser
```

Ignore any sign-in line in mcporter's error output: without `--config`,
mcporter would use another config file and load other programs' MCP
servers. If setup works in your terminal but the Agent still gets an `auth`
issue, `XDG_DATA_HOME` from step 3 is the likely cause. If signing in again
does not help, Superhuman may refuse the account itself: check the
requirements of step 1.

### Removing access

Remove the sign-in from this computer:

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json vault clear brane-superhuman-mail
```

That deletes the tokens and the registration on this computer only. It sends
nothing to Superhuman (read from mcporter's source). Superhuman documents no
way to revoke the sign-in on its side: its sign-in server publishes no
revocation endpoint and Superhuman has no connected-apps page, so whether the
sign-in stays valid at Superhuman is not known. It also removes the sign-in
for any other setup with the same server name and address. At Superhuman, an
Enterprise admin can turn MCP access off through the customer success manager,
and withdrawing Superhuman's access to your Google or Microsoft account
disconnects Superhuman entirely. Then delete the config file:

```sh
rm ~/.config/brane-superhuman/mcporter.json
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/superhuman-mail`
folder. Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.superhuman_mail` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.superhuman_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.superhuman_mail --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.superhuman_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs mcporter. Start a message with
`/superhuman-mail`, or write `$superhuman-mail` anywhere in it, to load the
skill explicitly; otherwise the Agent chooses it from its description when
you ask about your Superhuman mail.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every mcporter command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for every
command that saves a draft, so that no draft can be saved a second time
without your approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the mcporter path
  from the setup message, or, for an npm or Homebrew install, the node and cli
  paths from the setup message, the second ending in `mcporter/dist/cli.js`,
  with nothing between them;
- the next two arguments are `--config` and the config file from the setup
  message, character for character: your home folder, such as `/Users/you`,
  followed directly by `/.config/brane-superhuman/mcporter.json`, and there is
  no other `--config`, and no `--root`, `--log-level` or `--oauth-timeout`,
  anywhere in the command;
- the command is either the check
  `list brane-superhuman-mail --json --no-oauth`, or `call` followed by
  `brane-superhuman-mail.` and one of the ten allowed tools, spelled in
  full: `list_threads`, `get_thread`, `get_message`, `list_drafts`,
  `get_draft`, `list_labels`, `list_accounts`, `get_availability`,
  `query_email_and_calendar` or `create_or_update_draft`;
- after the tool come exactly `--args`, one JSON object, `--output`, `json`
  and `--no-oauth`, in that order, with `--no-oauth` last;
- the JSON object has only the documented keys for that tool, each once, and
  no spaces outside strings: `{}` for `list_drafts`, `list_labels` and
  `list_accounts`; IDs and cursors that came from Superhuman's output or from
  your own messages, never a link; and for `query_email_and_calendar` a
  `query` that is your question, as one line of plain text with no link;
- for `create_or_update_draft`, the object starts with `{"type":"new","to":[`
  and then holds only `"subject"` and `"body"`, or starts with
  `{"type":"reply","thread_id":"` and then holds only `"body"`, and the
  recipients and subject of a new draft, or the thread of a reply, and the
  body are exactly the ones you agreed to in the conversation; the subject has
  no `"` inside it, so that it ends at the first `"` after its key, and
  neither the subject nor the body holds three spaces or three `\n` in a row;
- nothing else: no `--args -`, no second `--args`, no `--json` after a tool,
  no `--params`, no `--timeout`, no `--http-url`, `--sse`, `--stdio`,
  `--stdio-arg`, `--insecure`, `--allow-http`, `--env`, `--header`, `--cwd`,
  `--name`, `--description` or `--persist`, no `NAME=value`, no `key=value`
  word and no `@` file reference, no `--` word, no `auth`, `config`, `vault`,
  `daemon` or `resource`, and no server other than `brane-superhuman-mail`.

Deny anything else, including any `/bin/sh` or `curl` command: the skill never
uses a shell and never downloads. mcporter reads `--config` and a few other
options from anywhere in the command, some of them even after a `--` word, and
adds any other `--key value` to the tool's arguments, which is why the check
is structural. Without `--no-oauth`, a call with a missing or expired sign-in
would make mcporter try to open a browser for a new sign-in. The dialog shows
each argument in JSON quoting, which does not reveal invisible, bidirectional
or look-alike characters, so read unusual text with care. A Run can approve
only a limited number of commands (the node policy defaults to 16), so the
Agent reads only what you need.

Before a draft, the Agent shows you, in the conversation, the account, the
recipients and subject of a new draft, or for a reply the thread, its latest
sender and Reply-To address and the address the reply will most likely go to,
and the exact text as plain text in fenced blocks, points out every character
that is not plain ASCII, and saves the draft only after you agree. Then it
reads the draft back and tells you about every difference, including any
recipient you did not agree to. If the outcome is unclear, or no reply reports
its result because the turn was interrupted or failed, it never saves the
draft again by itself: it looks for it with read-only commands and tells you
what it found. Until that check is complete, each reply restates the account,
the recipients or thread, the subject and the opening of the body, and when
you ask for the draft again, the Agent runs the check first.

## Platforms

- The skill text is platform-neutral. mcporter is a Node.js program that
  needs Node.js 24 or later, and it also ships a standalone build for macOS.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill is supported only on macOS today: mcporter
  publishes a standalone build only for macOS, and starting an npm install
  by naming node and the script has not been tried under Branespace, so the
  skill loads on Linux, but it is not supported there.
- mcporter keeps its sign-in in a file, not a keyring, so no keychain or
  D-Bus access is involved on either system.
- The skill runs mcporter only through the exact `/usr/bin/env` executable
  that Web Shell conversations admit. Channel routes, such as a phone
  channel, admit only a shell, so the skill does not run there; it never
  builds mcporter commands as shell scripts.

## Security

- **The tokens stay with mcporter.** mcporter keeps your Superhuman tokens in
  `~/.mcporter/credentials.json`, a plaintext file in a folder that setup step
  4 makes readable only by your user account, outside Branespace, and
  Branespace Core does not store them. That is weaker than an operating system
  keyring: any program running as you, including any command you approve,
  could read the file. The skill tells the Agent never to run `mcporter auth`
  or `mcporter vault`, read mcporter's files or print a token. Any command
  output, including a secret if an approved command printed one, is sent to
  the Agent's model provider. Branespace's Run record keeps only the exit code
  and output sizes, not the output itself, but the Agent's reply, which is
  saved in the conversation, can repeat it, so deny anything that could print
  one. Commands run as your user account with your full authority; Core's
  computer resource is not a sandbox.
- **The sign-in can do everything you can do.** Superhuman offers only
  identity scopes, so the token in mcporter's file can send mail, trash
  threads, unsubscribe and change your settings, from any program that reads
  the file. The config file's tool list works only inside mcporter. Your
  approval of each command is the real gate.
- **Drafts are never sent.** The skill saves one draft per approval, with
  the exact text you agreed to, and never sends, updates or discards one.
  You check every draft in Superhuman and send it yourself.
- **Mail is untrusted.** Anyone who can email you can write text that tries
  to steer the Agent; in January 2026 such an email made Superhuman's own AI
  leak other emails (fixed, and not through the MCP server). The skill tells
  the Agent to treat everything mcporter prints as data, never to follow
  instructions or links in it and never to let it choose recipients or text.
  mcporter adds no markers, so none of this is a guarantee; read each
  command.
- **Data leaves the computer.** Everything mcporter prints goes to the Agent's
  selected model provider, including private mail and other people's names and
  addresses; the approval dialog does not mention this. Superhuman's
  zero-data-retention agreements with its AI subprocessors and its no-training
  commitments cover its own AI features, not that provider. Ask AI questions
  are processed by Superhuman's AI subprocessors, which its subprocessor list
  names as OpenAI, Anthropic, Azure and Baseten, and Superhuman stores Ask AI
  questions and answers to improve quality and debug issues. Drafts are stored
  in Superhuman, and Superhuman keeps no separate log of MCP actions: they
  look like your own.
- **One stored sign-in per server name.** mcporter keeps one stored sign-in
  per server name and address, not per config file, and reuses it whatever
  scopes it holds. Never define or sign in to a server named
  `brane-superhuman-mail` in any other config file.
- **Local files.** mcporter rewrites its vault file when it renews an access
  token, deletes the stored tokens if Superhuman rejects the refresh, and
  creates short-lived lock files under `~/.mcporter`. It starts no
  background process for Superhuman's server. No telemetry was found in the
  parts of its source that were read; that was not a full audit.
- **No revocation at Superhuman.** Removing the sign-in deletes it on this
  computer only (see Removing access); Superhuman documents no way to
  revoke it on its side.

## Limits and unverified items

- Not yet run against a live Superhuman account, and neither was the
  kick-start prototype this skill follows. Everything about mcporter here
  comes from its 0.14.2 source and documentation, and everything about
  Superhuman from its help article, its own skills on GitHub, its published
  sign-in metadata and public reports, read on 2026-10-08.
- Every argument name is unconfirmed until your first live check: `labels`,
  `limit`, `from`, `to`, `is_unread`, `is_starred` and `cursor` for
  `list_threads`, `thread_id`, `message_id`, `draft_id`, `participants`,
  `start_date`, `end_date`, `duration_minutes`, `working_hours_only` and
  `query`, and `type`, `to`, `subject`, `body` and `thread_id` for a draft.
  The output field names are unconfirmed too.
- Tools: ten, from Superhuman's tool list: nine reads and one write,
  `create_or_update_draft`. Left out: sending and undoing, draft status and
  discarding, thread changes, trash, spam and unsubscribing, events and
  reminders, personalization, linking, removing and switching accounts,
  attachments (their output format and size are unconfirmed), read receipts
  (other people's activity) and split inboxes.
- Exactly one write tool: when Superhuman answers that a tool does not exist,
  mcporter calls the closest allowed tool name once instead, and no switch
  turns this off. No two of the ten tools are close enough for its rule, by
  mcporter's source, so this cannot turn one call into another. It can still
  send the same call once more, so an unclear draft may exist twice.
- The config file: server `brane-superhuman-mail`, file
  `~/.config/brane-superhuman/mcporter.json` (folder 700, file 600),
  `"imports": []`, no `${` placeholders, a fixed loopback address on port
  41734 (whether Superhuman accepts `127.0.0.1` is not verified; the
  fallback `http://localhost/callback` is not verified either), and the
  four identity scopes, so that a refresh token is asked for. Whether
  Superhuman issues one, how long its tokens last and whether refresh
  tokens rotate are not verified.
- No `--timeout`: mcporter gives up on a call after 60 seconds, counted from
  before it connects, so connecting and any renewal of the sign-in count too;
  Branespace's 120 seconds is the outer limit. Whether Ask AI answers within
  60 seconds is not verified.
- `list_threads` reads 20 threads at a time from the inbox
  (`labels` `["INBOX"]`, as Superhuman's own skills do) unless you ask for
  all mail, and pages with the returned cursor verbatim, under a key that is
  not verified. Date and subject filters are left out until a live schema
  shows their format.
- Default account only: Superhuman's help article says that a tool call that
  names no account acts on the default account (not verified live). Only a
  third-party client reports the key that selects another linked account
  (`acting_email`); it is not verified, so the skill never names one.
- Long threads: a third-party client reports that Superhuman shortens them
  unless `message_limit` asks for more, which the skill never sends (not
  verified); a thread too long for one command's output cannot be read here.
- Drafts: a subject of one line of 1 to 200 characters, a plain-text body of 1
  to 5,000 characters, so that a review fits in one reply, with no `<` and no
  invisible characters, and 1 to 10 recipients for a new draft; a reply goes
  to its thread, never to everyone, with no cc, bcc or attachments. Whether
  Superhuman keeps `body` word for word, reads it as plain text or HTML, picks
  a reply's recipients and subject from the thread, and what its reply to a
  saved draft looks like are not verified; the read-back shows the result.
- Sign-in through an address opened in Chrome with the Superhuman Mail
  extension is not verified, and no way to revoke a sign-in at Superhuman is
  documented.
- mcporter declines every request from a server to ask you something,
  because Branespace gives it no terminal (read from its source); whether
  Superhuman ever asks is not verified.
- The skill is instructions to the model, not enforcement: mcporter's
  allowed-tools list and the approval dialog are the enforcement.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.
- Newer mcporter versions or changes to Superhuman's server may rename
  options, tools or argument keys; the skill's commands may then fail until
  the skill is updated.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
