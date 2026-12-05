# Figma skill (REST)

This plugin is a Branespace Agent skill that lets an Agent read your Figma
files through Figma's REST API. The skill folder ships one small Python
script, `figma_rest.py`, which the Agent runs as ordinary computer commands
that you approve one at a time. This version is read-only.

You create your own Figma personal access token and save it, in your own
terminal, in a private file at a fixed path; the script reads that file.
Branespace Core does not store the token, and the file is plain text (see
[Security](#security)). Whatever an approved command prints goes to the
Agent's model provider, so deny any command that could print a secret.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and the script. It has no entrypoint, settings or capability, and
installing it grants the Agent nothing. Core never imports or runs the
script; only a computer command you approve does.

Install a signed release through the [Branespace Registry](https://registry.branespace.ai/plugins), or use a local source folder for development.

Status: R&D candidate 0.2.0, written against Figma's REST API documentation
as of October 2026. It has not been run against a live Figma account; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Check its setup without contacting Figma (`check`).
- Show whose account the token belongs to (`whoami`).
- Show a file's details and current version, from a Figma link or file key
  you give (`meta`).
- List a file's pages and top-level frames at one version (`tree`).
- Show one frame or layer: size, position, text, layout, typography and
  fills (`node`).
- List the file's version history (`versions`).
- Read the file's current comments (`comments`).
- Render one frame as a PNG at a chosen version (`render`); it appears as an
  attachment after the turn, only if the turn completes successfully.

It never edits, deletes, resolves or reacts to anything in Figma and never
posts comments. Posting reviewed comments is planned for a later version after
live read checks. It never reads image fills, plugin data, variables, teams,
projects or webhooks.

Every command has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -S -B /path/to/home/agent-session-workspaces/TURN/inputs/skill-0123456789abcdef0123456789abcdef/figma_rest.py tree --file=AbCdEf123456 --version=2345678901
```

The eight allowed commands are `check`, `whoami`, `meta`, `tree`, `node`,
`versions`, `comments` and `render`. The exact forms are in
[skills/figma/commands.md](skills/figma/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`) and
  Linux (`ai.branespace.provider.computer.local_linux`); on Linux this skill
  has so far run only its `check` command, in a test container (see
  [Platforms](#platforms)).
- Python 3.9 or later on the same computer, run by its absolute path.
- A Figma account on any plan, including Starter (quotas differ; see
  [Limitations](#limitations-and-unverified-items)), and a personal access
  token you create.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never creates, reads or changes the token file.

### 1. Create a personal access token

In Figma's file browser, open the account menu at the top left, choose
Settings, then the Security tab. Under Personal access tokens, choose
Generate new token. Use one token per integration and name it "Branespace".
Choose the shortest practical expiry (Figma allows at most 90 days) and only
these scopes:

| Scope | Needed by |
| --- | --- |
| `current_user:read` | `whoami` |
| `file_metadata:read` | `meta` and `render` |
| `file_content:read` | `tree`, `node` and `render` |
| `file_versions:read` | `versions` |
| `file_comments:read` | `comments` |

Never choose `files:read`, which Figma deprecated because it reaches far
more, and no write scope. For metadata only, choose just `current_user:read`
and `file_metadata:read`: `whoami` and `meta` then work, and Figma refuses the
other commands (exit code 4). Every personal access token reaches every file
your account can open; Figma cannot limit it to some files.

Figma shows the token once. Copy it for the next step and never paste it
into a conversation. If you ever do, revoke it in Figma at once and create a
new one.

### 2. Save the token file

```sh
mkdir -p ~/.config/branespace-figma && chmod 700 ~/.config/branespace-figma
(umask 077; IFS= read -rs FIGMA_PAT && printf '%s\n' "$FIGMA_PAT" > ~/.config/branespace-figma/read-token)
```

These two lines need zsh, the default shell on macOS, or bash. After the
second line, paste the token and press Return. Nothing is shown, the token
stays out of your shell history and the variable exists only in that
subshell. If the second line prints an error or the prompt comes back at once,
do not paste the token: in another shell, such as tcsh or dash, it would land
at the prompt. Start `zsh` or `bash` and run both lines again. The file is
plain text: read [Security](#security) before you rely on it.

The script refuses the file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the file 600 or 400. It also refuses a file
that does not hold exactly one token on one line, or is larger than 8 KiB. A
folder or file created earlier with other permissions keeps them;
`chmod 700 ~/.config/branespace-figma` and
`chmod 600 ~/.config/branespace-figma/read-token` fix that. The path is
fixed: the script ignores `XDG_CONFIG_HOME`, because Branespace's sealed
environment does not pass it on.

### 3. Choose the interpreter

- macOS: `/usr/bin/python3` runs the Python 3.9 of Xcode or the Command Line
  Tools. If neither is installed, it is expected to open an install dialog
  the first time (not verified here), so run `/usr/bin/python3 --version`
  once in your terminal first. A python.org or Homebrew Python 3.9 or later
  works too. After python.org's macOS installer, also run its Install
  Certificates step (`Install Certificates.command` in the Python folder in
  Applications); without it, `check` shows `ca_certificates` 0 and every
  command that contacts Figma, such as `whoami`, fails the encrypted
  connection with exit code 8.
- Linux: often `/usr/bin/python3`, but some systems, such as Python
  container images, have only `/usr/local/bin/python3`. Check with
  `--version` that it is 3.9 or later.

Give the Agent the interpreter's absolute path. The skill never looks it up.
The Agent restates it in its replies, so that later turns of a long
conversation still have it, and asks you for it again when it no longer sees
it.

The skill refuses an interpreter under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

### 4. Check it in your terminal

These lines run the script from the plugin folder with the same sealed
environment Branespace uses. Replace `/usr/bin/python3` with your interpreter
and `/path/to/skill.figma` with this repository's folder:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.figma/skills/figma/figma_rest.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.figma/skills/figma/figma_rest.py whoami
```

`check` contacts nobody. It should end with exit code 0, show
`"token":"ok"`, and show `"turn_folder":false`, because a terminal is not a
Branespace turn folder. `whoami` contacts Figma once and prints your id and
handle, which proves the token and the encrypted connection.

### 5. Rotate the token

A token expires after at most 90 days, and Figma then answers 403 (exit code
4). Before that, create a new token (step 1), save it (step 2) and revoke the
old one in Figma's Security tab, which also shows when each token was last
used.

## Enable it in Branespace

Install it from a local copy of this repository, in either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/figma` folder. Core wraps
it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.figma` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.figma --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.figma --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.figma --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs the script. Start a message with `/figma`, or
write `$figma` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about a Figma file. Give
the Agent your interpreter's path and the Figma link you mean.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Before approving, check that:

- the executable is `/usr/bin/env`, the first argument is your
  interpreter, and the next three are exactly `-I`, `-S` and `-B`;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/figma_rest.py`, and nothing else;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`;
- the `--file` key appears in a Figma link or key you gave, or is a branch
  key the Agent showed you for such a file;
- for `render`, you asked to see that frame and accept that the PNG goes to
  the model provider on every later turn until newer attachments replace it;
- nothing names `branespace-figma`, a token, `-c`, `-m`, another script,
  `NAME=value` or a shell;
- deny anything else, including any command that reads a file: it could print
  the token.

What the checklist cannot prove is that the script belongs to this skill.
The exact path rule keeps out a look-alike file elsewhere on disk, such as one
reached through `..`, but every skill's folder in the turn is named `skill-`
and 32 hex characters. Another installed skill that ships a file with the
same name, or any program running as you that puts such a file in the turn's
folder, would pass every item. Install only skills you trust; the Agent is
told to use only this skill's own `workspace_path`. A Run can approve only a
limited number of commands (the node policy defaults to 16); a task usually
needs two or three.

## Platforms

- The script is portable Python 3.9 or later for macOS and Linux.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses. Windows is not
  supported: Core prepares a skill's copy for a turn only on POSIX systems,
  and Windows has no `/usr/bin/env`, so no Windows command shape exists.
- Linux is plausible but untested: on Linux this skill has so far run only
  its `check` command, in a test container. Core's Linux computer resource
  (`ai.branespace.provider.computer.local_linux`) is itself an R&D candidate
  that starts only where Branespace runs on a Python build it has verified,
  such as the one delivered with Branespace. In the test container its
  execution code, called directly rather than from a conversation, ran this
  skill's exact command shape through `/usr/bin/env`, with `HOME` set to the
  account's home folder and the same sealed `PATH` as on macOS, and `check`
  passed with the system's certificate authorities loaded. No command has
  contacted Figma there, so TLS to Figma from Linux is unverified, as it is
  from macOS.
- That container has no `/usr/bin/python3`, only `/usr/local/bin/python3`;
  give the Agent whichever absolute path your computer has.
- Channel routes, such as a phone channel, admit only a shell, so the skill
  does not run there.
- Figma for Government (`api.figma-gov.com`) is not supported: the script
  talks only to `api.figma.com`.

## Security

- **The token is a plain-text file.** Branespace Core does not store it, and
  it is not in your operating system's keyring. Any program running as you,
  and any backup or sync of your home folder, can read
  `~/.config/branespace-figma/read-token` without asking. An approved command
  that reads it, such as `cat`, would send it to the model provider, which is
  why the checklist denies anything that names `branespace-figma`. This
  departs from Core's rule that secrets stay in a supported secret store, as
  an owner decision for this R&D candidate. Keep the token's scopes narrow
  and its expiry short.
- **Only Figma.** The script sends only `GET` requests to
  `https://api.figma.com`, on fixed paths with fixed parameters, and
  downloads a render once from one of five exact render hosts without the
  token. It ignores proxy settings, follows no redirect, caps every answer
  and never retries. It aims to stop after about 80 seconds, but a slow
  connection or name lookup can keep it running until Branespace stops it at
  120 seconds.
- **Nothing contains the script.** Core's computer resource is not a sandbox:
  commands run as your user account with your files and network. Your
  approval of each command is the real gate.
- **Data leaves the computer.** Everything the script prints goes to the
  Agent's selected model provider: your Figma id and handle, file, page,
  layer, component, style, branch and project folder names, text from the
  design, version history, and comments with their authors' handles and Figma
  account ids, which are other people's names, identifiers and words. The
  approval dialog does not say so.
- **Renders stay in context.** A PNG appears as an attachment after the turn,
  only if the turn completes successfully; a failed turn loses it, although
  the render used one of Figma's Tier 1 calls. From the next turn on, it goes
  to the model provider as an image on every turn until eight newer
  attachments, or 16 MiB of them, displace it. Don't use excludes it for the
  next turn only; start a new conversation to stop it. Text drawn in a frame
  by anyone who can edit the file reaches the model that way too. The skill
  tells the Agent to treat renders as untrusted, but that rule reaches only
  turns that load the skill.
- **Prompt injection.** Anyone who can edit a file or comment on it can write
  text meant to steer an Agent. The skill tells the Agent to treat all Figma
  content as data, to take file keys only from your own links, to take ids
  only from the script's id fields, and never to follow links or commands in
  design content. The script prints hidden and bidirectional characters as
  visible `\uXXXX` escapes. None of this is a guarantee, so read each
  command.
- **Answers are kept.** Branespace keeps your messages and the Agent's
  answers in the conversation history, but not command output; renders
  persist as conversation attachments in your Branespace home.
- **Figma's terms.** Figma's Developer Terms and Acceptable Use Policy apply
  to your use of the API with your own token. A legal reading of how they
  apply to this skill is still pending.
- **Removing access.** Revoke the token in Figma (Settings, Security,
  Personal access tokens; revocation is immediate) and delete the file with
  `rm ~/.config/branespace-figma/read-token`.

## Limitations and unverified items

- Not yet run against a live Figma account. Everything about Figma here comes
  from its public documentation and the earlier kick-start's code.
- The five render hosts come from the kick-start. Only one has any public
  evidence (a 2023 forum report). A render from any other host is refused
  with exit code 6, and the error names the host so it can be reviewed.
- Whether Figma always returns the requested version for `tree` and `node`
  is unverified; a different version is refused.
- The shape of Figma's next-page link for `versions` is unverified. Figma
  says its format changed in 2024, and no real link has been seen yet. A link
  of any other shape is refused (`next_status` is `refused`), so older
  versions then cannot be paged. A live check should look at one real link.
- Quotas: on a View or Collab seat, and on every seat for files in a Starter
  plan, `tree`, `node` and `render` (Figma's Tier 1) are limited to a few
  calls per month (Figma's table says up to 20, its text says 6), and Figma
  may allow a View or Collab seat as few as 2 when demand is high. The
  script never retries and stores no pause; the Agent stops on exit code 7.
- `tree` reads two levels and at most 500 nodes; `node` reads one node and
  two levels below it; `versions` reads at most 50 entries per page;
  `comments` reads at most 200 comments of up to 2,000 characters. Output
  over 64 KiB drops rows from the end, then shortens the text of the node
  `node` shows, and says so.
- Renders are PNG only, at most 786,432 bytes and 16 megapixels. A turn
  allows at most four attachments, a count shared with images the turn
  generated, and at most 2 MiB in total in the turn's outputs folder.
- The script aims to stop after about 80 seconds. It checks its deadline only
  before a request and between chunks of an answer, so a slow connection, TLS
  handshake or name lookup can keep it running until Branespace stops it at
  120 seconds.
- Whether the macOS Python 3.9 (built with LibreSSL) completes TLS to Figma
  and the render hosts has not been tried.
- Each command's output reaches the model base64-encoded, up to 64 KiB of
  JSON per command.
- With a local Ollama model, long command output or the skill text may be cut
  off without notice unless Ollama's context length is raised.
- Cost: with a paid model provider, every command's output is sent to it as
  input, and a render is sent again on every later turn until it is
  displaced, so each may be billed.
- A message with `$` followed by a word, such as `$spacing-md` or
  `$color.primary`, is read by Branespace as a skill name and refused unless
  such a skill exists, so write design-token names without `$` or in
  backticks.
- The approval dialog does not show which skill owns a script path, and it
  does not reveal invisible, bidirectional or look-alike characters.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check every document against the script's own command table and
parser, and run the script against a fake transport. In-process tests block
sockets; tests that start the script in a child process install the same
block first, except the few that run the exact command line on paths that
refuse before any network module loads.
