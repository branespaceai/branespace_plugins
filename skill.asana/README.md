# Asana skill (REST)

This plugin is a Branespace Agent skill that lets an Agent read your own
Asana work through Asana's REST API. The skill folder ships one small Python
script, `asana_rest.py`, with three helper modules: `asana_model.py` (fixed
requests and projections), `asana_fetch.py` (the downloader, which never
holds your credential) and `asana_signin.py` (the OAuth sign-in you run in
your own terminal). The Agent runs the script as ordinary computer commands
that you approve one at a time. This version is read-only.

You bring your own Asana credential and save it, in your own terminal, in a
private file at a fixed path, together with a policy file that lists the
workspaces and projects the skill may read. The recommended credential is
your own Asana OAuth app limited to read scopes; the fallback is a personal
access token, which reaches your whole account. Branespace Core does not
store either file, and both are plain text (see [Security](#security)).
Whatever an approved command prints goes to the Agent's model provider, so
deny any command that could print a secret.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and the four script files. It has no entrypoint, settings or
capability, and installing it grants the Agent nothing. Core never imports
or runs the script; only a computer command you approve does.

Install a signed release through the [Branespace Registry](https://registry.branespace.ai/plugins), or use a local source folder for development.

Status: R&D candidate 0.2.0, written against Asana's public API
documentation as of October 2026 and the Asana kick-start 0.1.0 it ports. It
has not been run against a live Asana account; see
[Limitations](#limitations-and-unverified-items). This skill is not made or
endorsed by Asana; the name Asana is used only to say what it works with.
Data from Asana: every answer the Agent gives from this skill comes from
your Asana account.

## What the Agent can do

- Check its setup without contacting Asana (`check`).
- Show who the credential belongs to and a personal access token's expiry
  or, for OAuth, the granted scopes (`whoami`).
- List the allowed workspaces (`workspaces`), and the projects of one
  (`projects`).
- Show one project (`project`), its sections (`sections`) and its tasks,
  optionally only open ones (`tasks`).
- Show one task with its notes, custom fields, projects and sections
  (`task`), one level of its subtasks (`subtasks`), its comments and
  activity (`stories`), and its attachments (`attachments`).
- Read the first 16,000 bytes of one native Asana text attachment
  (`attachment-text`). Its download host list is empty in this version, so
  this stops before any download until a live check names the host.

It never changes anything in Asana. Editing tasks, adding comments and
creating tasks are planned for a later version, after live read checks.

Every command has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -S -B /path/to/home/agent-session-workspaces/TURN/inputs/skill-0123456789abcdef0123456789abcdef/asana_rest.py tasks --project=1200000000000002 --filter=incomplete
```

The twelve allowed commands are `check`, `whoami`, `workspaces`,
`projects`, `project`, `sections`, `tasks`, `task`, `subtasks`, `stories`,
`attachments` and `attachment-text`. The exact forms are in
[skills/asana/commands.md](skills/asana/commands.md). The script has one
more command, `sign-in`, which only you run, in your own terminal.

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`) and
  Linux (`ai.branespace.provider.computer.local_linux`); on Linux the skill
  is untested (see [Platforms](#platforms)).
- `/usr/bin/python3`, Python 3.9 or later, on the same computer.
- An Asana account, preferably a dedicated one, and either your own Asana
  OAuth app or a personal access token (setup below).

## Setup

Do every step in this section yourself. The Agent never creates, reads or
changes the credential or the policy. Replace `/path/to/skill.asana` with
this repository's folder in every line.

### 1. Choose the account

Sign in to Asana as a dedicated account that can reach only the workspaces
and projects the skill should read. The credential gets everything that
account can do, in every workspace it belongs to, including guest
workspaces of other organizations. A separate account may cost a seat; a
guest account may be enough.

### 2. Create the folder

```sh
mkdir -p ~/.config/branespace-asana && chmod 700 ~/.config/branespace-asana
```

### 3. Save the credential: your own OAuth app (recommended)

In Asana's developer console (profile photo > My Settings > Apps > Manage
Developer Apps, or `https://app.asana.com/0/my-apps`), choose Create new
app, a standard app and not an MCP app, and name it, for example "Branespace
Asana skill (read scopes)". Under OAuth, set the redirect URL to
`urn:ietf:wg:oauth:2.0:oob`, choose exactly these permission scopes, not
Full permissions, and copy the client ID and the client secret, which is a
password:

| Scope | Needed by |
| --- | --- |
| `users:read` | `whoami` |
| `workspaces:read` | `workspaces` |
| `projects:read` | `projects`, `project`, `sections`, `tasks`, `task`, `subtasks`, `stories`, `attachments` and `attachment-text` |
| `tasks:read` | `tasks`, `task`, `subtasks`, `stories`, `attachments` and `attachment-text` |
| `stories:read` | `stories` |
| `attachments:read` | `attachments` and `attachment-text` |
| `custom_fields:read` | `task` and `attachment-text` |

Under Manage distribution, make the app available in the workspace you will
read. Then sign in, in your terminal:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py sign-in
```

It asks for the client ID and the secret (nothing is shown as you paste),
prints an Asana address to open in your browser, and asks for the code Asana
shows after you allow access. The address asks only for the seven read scopes
and uses PKCE. The sign-in checks that the token holds only those scopes, then
creates `~/.config/branespace-asana/token.json` once, mode 600, with the
client ID, the secret and the refresh token; the user's email that Asana
returns is dropped. It refuses unless stdin and stdout are terminals: a
command Branespace starts directly has none, and the approval checklist denies
a terminal wrapper such as `script` or `expect`, which fakes them. It also
refuses when `token.json` already exists. Afterwards every network command
makes one refresh request for a one-hour access token, which stays in memory,
checks its scopes, and stops with exit code 4, `scope_excess`, if the app
grants anything beyond the seven read scopes.

Three facts are unverified until the owner's first live test, and the first
two may stop OAuth. First, whether Asana's console accepts the out-of-band
redirect `urn:ietf:wg:oauth:2.0:oob` for a new app and then shows a code.
Second, whether the read scopes reach sections and a task's memberships: Asana
says an endpoint without a scope needs Full permissions, and it names no scope
for its section listing, so `sections` is expected to fail; its reference also
ties a task's `memberships` field, which every command that reads a task
requests, to `project_sections:read`, a scope Asana does not offer, so
`tasks`, `task`, `subtasks`, `stories`, `attachments` and `attachment-text`
may fail too. Third, whether Asana rotates the refresh token on refresh, which
the skill cannot keep. If the console refuses the redirect, or one of those
commands fails with exit code 4, `forbidden`, for an object your account can
open in Asana, use the personal access token of step 3b instead. If a command
stops with `refresh_rotated`, the saved sign-in no longer works: deauthorize
the app in Asana (My Settings > Apps), delete the file with
`rm ~/.config/branespace-asana/token.json`, and sign in again. If the next
command stops the same way, Asana rotates the refresh token on every refresh,
which the skill cannot keep: deauthorize the app again and save a personal
access token (step 3b), whose line replaces `token.json`.

### 3b. Save the credential: a personal access token (fallback)

A personal access token reaches the whole account: it can read, write and
delete everything the account can, in every workspace, it lasts about 10
years unless your organization's super admin set 30, 60 or 90 days, and it
cannot be scoped. The skill stays read-only only because the script sends no
write. Use it with the dedicated account of step 1. In the developer
console, choose Create new token, name it "Branespace Asana skill (full
access; script reads only)", copy it once and never paste it into a
conversation. Then:

```sh
(umask 077; IFS= read -rs ASANA_PAT && printf '{"access_token":"%s"}\n' "$ASANA_PAT" > ~/.config/branespace-asana/token.json)
```

This line needs zsh, the default shell on macOS, or bash. Paste the token
and press Return; nothing is shown and nothing enters your shell history. If
the line prints an error or the prompt comes back at once, do not paste
anything: in another shell, such as tcsh or dash, it would land at the
prompt. If `check` later reports `invalid`, the token held a character that
JSON needs escaped; write the file in an editor instead. `whoami` shows the
token's expiry as Asana reports it.

The script refuses either file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the files 600 or 400. It also refuses a
credential file larger than 32 KiB, a policy file larger than 8 KiB, and
JSON that does not hold exactly the keys shown. The paths are fixed: the
script ignores `XDG_CONFIG_HOME` and any environment variable for the token.

### 4. Check Python

`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them. On Linux it is the distribution's python3 package.

### 5. Check the files in your terminal

This runs the script with the same sealed environment Branespace uses:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py check
```

`check` contacts nobody. Before the policy exists it reports
`"credential":"ok"` and `"policy":"missing"`.

### 6. Write the policy

Without a policy, `workspaces` and `projects` list everything, and only in
your own terminal, not into a pipe such as `jq`, so the listing stays local:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py workspaces
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py projects --workspace=WORKSPACE_GID
(umask 077; printf '{"workspace_ids":["WORKSPACE_GID"],"project_ids":["PROJECT_GID"]}\n' > ~/.config/branespace-asana/policy.json)
```

The policy holds 1 to 50 workspace GIDs and 0 to 50 project GIDs. An empty
`"project_ids":[]` allows every project in the allowed workspaces, including
projects created later; make that choice deliberately, and `check` then
reports `project_scope: "all"`. A project list also hides tasks and subtasks
with no direct membership in an allowed project: access through a parent
task is never inferred. If `projects` times out on a large domain, take a
project's GID from its Asana link instead.

### 7. Check it again

Run the `check` line of step 5 again (exit code 0), then:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py whoami
```

`whoami` shows the account and a personal access token's expiry, or, for
OAuth, the granted scopes; an OAuth sign-in has no fixed expiry and lasts
until you deauthorize the app.

### 8. A Profile for Asana

Create an Agent Profile for `/asana` in the Web Shell with the local
computer resource, no web-search provider, no image-generation provider, no
typed or MCP tools and Memory mode disabled, and leave Debug capture off in
that Profile's Agent debugger (it is off by default). In a tool-capable Run,
those tools need no per-command approval, so Asana text could reach them
after one approved read; see [Security](#security). Nothing enforces this
Profile; it is your choice.

### 9. Remove access

For OAuth, deauthorize the app in Asana (My Settings > Apps) or delete it in
the developer console; for a token, revoke it there. Then delete both files
with `rm ~/.config/branespace-asana/token.json ~/.config/branespace-asana/policy.json`.
Revoking does not remove copies of Asana content: the Agent's answers in
Branespace's conversations, which summarize and quote it, and Memory if it
was enabled. Deleting those conversations does not reach what the model
provider, or another recipient in the same Run, already received: check that
provider's retention and deletion terms, or use a local model. Nor does it
reach a Memory corpus: Memory forgetting is logical and not erasure, so keep
Memory disabled for `/asana` (step 8).

## Enable it in Branespace

Install it from a local copy of this repository, in either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/asana` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.asana` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.asana --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.asana --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.asana --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. Start a message with `/asana`, or write `$asana`
anywhere in it, to load the skill explicitly, ideally in the Profile of step
8; otherwise the Agent chooses it from its description when you ask about
your Asana work. To stop using it, disable the plugin in the Plugins
inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and
the folder, and offers "Approve once", "Allow for this request" and "Deny";
it shows no risk label. "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Before approving, check that:

- the executable is `/usr/bin/env`, and the next arguments are exactly
  `/usr/bin/python3`, `-I`, `-S` and `-B`, then the script path;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/asana_rest.py`, and nothing else;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`;
- every GID is one the Agent showed you from earlier output, or one you
  gave, and `--next=` appears only when you asked to continue that same
  listing, before any `--pages=`;
- `attachment-text` appears only when you asked to read that file;
- the command is never `sign-in`, which runs only in your own terminal;
- nothing names `branespace-asana`, a token, a secret, `-c`, `-m`, another
  script, `NAME=value`, a shell, `mv`, `rm`, `script` or `expect`;
- deny anything else, including any command that reads a file: it could
  print your credential;
- on every surface, including a phone approval for a channel shell, deny any
  "Read this file?" or "Send this file to the model?" for a path under
  `~/.config/branespace-asana`.

What the checklist cannot prove is that the script belongs to this skill.
The exact path rule keeps out a look-alike file elsewhere on disk, such as
one reached through `..`, but every skill's folder in the turn is named
`skill-` and 32 hex characters. Another installed skill that ships a file
with the same name, or any program running as you that puts such a file in
the turn's folder, would pass every item. Install only skills you trust; the
Agent is told to use only this skill's own `workspace_path`. The script's
first output line names its own SHA-256 digest and those of its modules, but
only as a build identifier for the Agent: the running file computes them,
so a look-alike could print the same values, and the Web Shell does not show
you command output. Check the files themselves instead, before you install
or import them (see [Script digests](#script-digests)). A Run can approve
only a limited number of commands (the node policy defaults to 16); one
`--pages=N` command can return up to 100 rows, so a task usually needs two
to four.

## Platforms

- The script is portable Python 3.9 or later for POSIX systems, such as
  macOS and Linux, and refuses to run on any other system.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses. Windows is not
  supported: Core prepares a skill's copy for a turn only on POSIX systems,
  and Windows has no `/usr/bin/env`.
- On Linux the skill is untested: Core's Linux computer resource
  starts only where Branespace runs on a Python build it has
  verified, such as the one delivered with Branespace, and the skill's
  commands also need `/usr/bin/python3` 3.9 or later. No command has been run
  through it yet, and whether the distribution's OpenSSL behaves as the script
  expects is unverified.
- On macOS, `/usr/bin/python3` 3.9 uses LibreSSL with TLS 1.2 and the
  system's certificate file; whether it completes TLS to Asana has not been
  tried.
- Channel routes, such as a phone channel, are not supported: the skill is
  tested only in Web Shell conversations.

## Security

- **What the credential can do.** Your own OAuth app with the seven read
  scopes lets Asana itself refuse every write, and the script refuses a
  token with any other scope, but only after the refresh request has gone to
  Asana. A personal access token has no scopes: it can read, write and
  delete everything its account can, in every workspace, for about 10 years,
  so the read-only property and the policy are enforced only by the script
  and your approval of each command. Use a dedicated account either way.
- **The files are plain text.** Branespace Core does not store them, and
  they are not in your operating system's keyring. Any program running as
  you, and any backup or sync of your home folder, can read
  `~/.config/branespace-asana/token.json` without asking. An approved
  command that reads it, such as `cat`, would send it to the model provider,
  which is why the checklist denies anything that names `branespace-asana`.
  This departs from Core's rule that secrets stay in a supported secret
  store, as an owner decision for this R&D candidate.
- **Only Asana.** The script contacts only `app.asana.com`, on the paths
  listed in [Hosts the script contacts](#hosts-the-script-contacts). It
  ignores proxy settings, follows no redirect, caps every answer, never
  retries and keeps no cookie. It aims to stop after about 80 seconds, but a
  slow connection or name lookup can keep it running until Branespace stops
  it at 120 seconds.
- **The policy is local.** Asana still returns data outside the policy to
  the script, which discards it unprinted. A task's parent, its custom
  fields, which can come from projects inherited through parent tasks, and
  comment and activity text can still mention other projects.
- **Nothing contains the script.** Core's computer resource is not a sandbox:
  commands run as your user account with your files and network. Your
  approval of each command is the real gate.
- **Data leaves the computer.** Everything the script prints goes to the
  Agent's selected model provider: your name and GID, workspace, project and
  section names, task names, notes, dates and custom-field values, assignee
  and comment-author names, comment and activity text, which are other
  people's names and words, attachment names and sizes, and up to 16,000
  bytes of a native text attachment. The approval dialog does not say so.
  No email and no HTML field is requested, and no download address is ever
  printed.
- **Other recipients in the same Run.** In a tool-capable Run, a web-search
  provider, an image-generation provider and any run-delegated typed or MCP
  tool receive whatever the model writes, without another approval, and
  Memory, when bound, sends observed conversation to its own model and keeps
  a private corpus. The skill tells the Agent never to pass Asana text to
  another tool in a turn that ran an Asana command or whose history carries
  Asana text, and to quote Asana text only in a fenced `asana text` block
  without links; the Profile of setup step 8 removes those recipients.
  Nothing enforces either.
- **Prompt injection.** Anyone who can edit or comment in a shared project,
  guests included, and Asana forms, email-to-task and rules can write text
  meant to steer an Agent. The skill tells the Agent to treat all Asana
  content as data, to take GIDs only from the script's `gid` fields, and
  never to follow links or commands in it. The script prints hidden and
  bidirectional characters as visible `\uXXXX` escapes. None of this is a
  guarantee, so read each command.
- **Answers are kept.** Branespace keeps your messages and the Agent's
  answers in the conversation history in your Branespace home, as plain
  files, but not command output. The Agent debugger's Debug capture, off by
  default and enabled per Profile, keeps prepared model requests, which can
  hold command output, in server memory only and for at most 15 minutes.

## Asana terms and other people's content

Asana's Developer Terms apply to your use of the API with your own
credential, and a legal reading of how they apply to this skill is still
pending. Branespace ships source code only: it holds no app, client ID,
secret or token, and it receives no Asana data.

- Use a model provider whose terms and settings exclude training on your
  inputs, or a local model: Asana forbids using its users' content to train
  or evaluate AI models without its consent.
- Asana is not responsible for the privacy, security or integrity of Asana
  content once it leaves Asana, and Asana's Privacy Statement does not cover
  this skill's processing: the privacy terms of your model provider and of
  Branespace apply.
- Follow your organization's rules for Asana data, and the restrictions of
  whoever owns the content you read.
- Copies of Asana content stay in Branespace's conversations, and deleting
  them does not reach the copies your model provider or other recipients in
  the same Run already received. Memory forgetting is logical and not
  erasure, so keep Memory disabled for `/asana`.
- For a product acting for end users, Asana recommends OAuth; the
  kick-start's guidance is that a future adapter should bind to Branespace's
  own connection and vault lifecycle, and that a publisher's token must never
  be distributed. This build uses each user's own OAuth app, or own token,
  kept in a private file, not Core's vault.
- The live checks record behaviour only, never latency or availability
  figures.
- Before any public listing, the terms' duties for an app, such as a user
  agreement, a privacy policy, notice, attribution and breach notice, need an
  owner or legal reading.

## Hosts the script contacts

- `https://app.asana.com/api/1.0`, with `GET` requests on fixed routes only;
- `https://app.asana.com/-/token_info`, the token check of `whoami`, and of
  every network command with OAuth;
- `https://app.asana.com/-/oauth_token`, once per command with OAuth, and
  once for `sign-in`.

The script contacts no other host. `sign-in` prints, but never opens, the
address `https://app.asana.com/-/oauth_authorize` for your browser. For
`attachment-text`, the downloader contacts a download host only when it is
exactly one of the script's fixed list, `DOWNLOAD_HOSTS`, without the token,
a cookie or a referer; that list is empty in this version, so no download
host is ever contacted, and a refused host is named in the error.

## Script digests

The script prints its digests on its first output line, which the Agent
sees and you do not. To check your copy before you install or import it,
compare these with the output of `shasum -a 256` on macOS, or `sha256sum` on
Linux, for the four files under `skills/asana/`. The released files'
digests are:

Script SHA-256: 45ababad0cd1ad8b2a5efcf8d63cd68efeddf49e9c00e8273f3a2947ba0722d8

Model SHA-256: 2a8781f67e16823880422fbb4676ea0bf0bc1b69450761ff0798927ef3259cf5

Fetch SHA-256: c0fd8024412d9fa0455d2be1fd4e29f5f51187de9a15cfd3ec290e06d0c27732

Sign-in SHA-256: 7a4d1dc8539985c19450c8a2cb45745d61438f8bc3f192276d9a7af046e472dc

## Limitations and unverified items

- Not yet run against a live Asana account. Everything about Asana here
  comes from its public documentation as of October 2026 and the earlier
  kick-start's code.
- The three OAuth facts of setup step 3, the out-of-band redirect, whether
  the read scopes reach sections and a task's memberships, and refresh token
  rotation, are unverified until the owner's first live test.
- The real download host of attachments is undocumented, so the host list
  is empty and `attachment-text` stops with `download_refused`, naming the
  host or the redirect's host. Adding hosts needs an owner decision and a
  new version.
- Whether Asana honours `--kind=comments` and `--order=newest` for these
  requests, the real length and lifetime of its offsets, what status Asana
  returns for an expired offset, what `exp` a personal access token reports,
  and whether `size` is present have not been seen live. A reply of another
  shape fails closed.
- A listing has at most 10 pages of 25 rows; pages are not a snapshot.
  Output over 64 KiB drops rows from the end of a single page, or shortens
  the long text of one object, and says so.
- Rate limits (exit code 7) report Asana's `Retry-After`; the script never
  sleeps or stores a pause.
- Each command's output reaches the model base64-encoded, up to 64 KiB of
  JSON per command. With a local Ollama model, long command output or the
  skill text may be cut off without notice unless Ollama's context length is
  raised. Cost: with a paid model provider, every command's output is sent
  to it as input, so each may be billed.
- The approval dialog does not show which skill owns a script path, and it
  does not reveal invisible, bidirectional or look-alike characters.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check every document against the script's own form table and
parser, and run the script against a fake transport and a fake download
host. In-process tests block sockets; tests that start the script in a child
process install the same block first, except the few that run the exact
command line on paths that refuse before any network module loads. No test
contacts Asana or uses a real credential.
