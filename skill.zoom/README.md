# Meetings and recordings for Zoom

This plugin is a Branespace Agent skill that lets an Agent read your own Zoom
meetings, cloud recordings and transcripts, and schedule or change one
meeting after you agree, through Zoom's REST API. The skill folder ships
three small Python entry scripts, `zoom_rest.py` for reads, `zoom_review.py`
for reviews and checks, and `zoom_write.py` for the two writes, with four
helper modules. The Agent runs the scripts as ordinary computer commands
that you approve one at a time.

You create your own Zoom apps in your own Zoom account and sign in to them,
or save a credential, in your own terminal; the scripts read private files
at a fixed path. Branespace Core does not store the credentials, and the
files are plain text (see [Security](#security)). Whatever an approved
command prints goes to the Agent's model provider, so deny any command that
could print a secret.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and seven script files. It has no entrypoint, settings or capability,
and installing it grants the Agent nothing. Core never imports or runs the
scripts; only a computer command you approve does.

This skill works with Zoom. It is not made or endorsed by Zoom. The name Zoom
is used only to say what it works with.

Install a signed release through the [Branespace Registry](https://registry.branespace.ai/plugins), or use a local source folder for development.

Status: R&D candidate 0.2.0, written against Zoom's public developer
documentation as of October 2026. R&D candidate: not yet run against a live
Zoom account. See [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Check its setup without contacting Zoom (`check`), and show which host and
  access the read app has (`whoami`).
- List the meetings you host (`meetings`), show one meeting (`meeting`) and
  list the past sessions of one meeting (`sessions`).
- List your cloud recordings in a window of up to 30 days (`recordings`),
  show one session's recording files as metadata (`files`), and read a window
  of one session's transcript (`transcript`).
- Review a new meeting or a change (`review-create`, `review-update`), then,
  in a later turn after your explicit yes, create it (`create`) or apply it
  (`update`) with your separate write app; list write receipts (`receipts`)
  and compare one with Zoom (`reconcile`).

It never deletes, ends or cancels meetings, never invites anyone, never
controls recordings and never downloads video or audio. A change touches only
the topic, agenda, start time or duration of one future scheduled meeting you
host, and never its time zone; a new meeting is shown in your Zoom profile's
time zone, or in UTC when the profile names none.

Every command has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -S -B /path/to/home/agent-session-workspaces/TURN/inputs/skill-0123456789abcdef0123456789abcdef/zoom_rest.py meeting --meeting=81234567890
```

The allowed commands are `check`, `whoami`, `meetings`, `meeting`,
`sessions`, `recordings`, `files` and `transcript` with `zoom_rest.py`;
`review-create`, `review-update`, `receipts` and `reconcile` with
`zoom_review.py`; and `create` and `update` with `zoom_write.py`. The exact
forms are in [skills/zoom/commands.md](skills/zoom/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`) and
  Linux (`ai.branespace.provider.computer.local_linux`); on Linux the skill
  is untested (see [Platforms](#platforms)).
- `/usr/bin/python3`, Python 3.9 or later, on the same computer, and a
  terminal of your own there for signing in.
- A Zoom account in which you may create your own apps.

## Setup

Do every step in this section yourself; [skills/zoom/setup.md](skills/zoom/setup.md)
holds the details. The Agent never creates, reads or changes the credential
files.

### The read app

Create a General app, User-managed, named "Branespace Zoom read"; turn on Use
Public Client OAuth; set the OAuth Redirect URL and Allow List to exactly
`http://127.0.0.1/callback`, never `localhost`; add exactly the six read
scopes below and no `:admin` scope; never publish it. Then create the folder
and sign in; replace `/path/to/skill.zoom` with this repository's folder:

```sh
mkdir -p ~/.config/branespace-zoom && chmod 700 ~/.config/branespace-zoom
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py sign-in
```

`sign-in` asks for the public client ID, prints Zoom's authorize address for
you to open, waits for Zoom to return to `http://127.0.0.1:<port>/callback`,
checks the scopes and your identity, and saves the file after you type `yes`.

| Scope | Needed by |
| --- | --- |
| `user:read:user` | `whoami`, `meetings`, `meeting`, `sessions`, `recordings`, `files`, `transcript`, `review-create`, `review-update`, `reconcile` |
| `meeting:read:list_meetings` | `meetings`, `reconcile` |
| `meeting:read:meeting` | `meeting`, `sessions`, `review-update`, `reconcile` |
| `meeting:read:list_past_instances` | `sessions` |
| `cloud_recording:read:list_user_recordings` | `recordings` |
| `cloud_recording:read:list_recording_files` | `files`, `transcript` |

### The write app

Only for creating or changing meetings: a second General app, "Branespace
Zoom write", set up the same way with exactly the scopes `user:read:user`,
`meeting:read:meeting`, `meeting:write:meeting` and `meeting:update:meeting`:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py sign-in
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py whoami
```

A Server-to-Server app is never used for writes.

### The Server-to-Server fallback for reads

If the sign-in does not work for you, create a Server-to-Server OAuth app
made only for this skill, with the six read scopes, and activate it. Create
the folder with the `mkdir` line above if you skipped the sign-in, then save
the app's credential; `HOST_USER` is the one user whose meetings the skill
reads:

```sh
(umask 077; HOST_USER=user@example.com; IFS= read -r ACCOUNT_ID && IFS= read -r CLIENT_ID && IFS= read -rs CLIENT_SECRET && printf '{"account_id":"%s","client_id":"%s","client_secret":"%s","host_user":"%s"}\n' "$ACCOUNT_ID" "$CLIENT_ID" "$CLIENT_SECRET" "$HOST_USER" > ~/.config/branespace-zoom/read.json)
```

This line needs zsh, the default shell on macOS, or bash; paste the account
ID, the client ID and then the secret, which is not shown. Its read scopes
reach every user's meetings, recordings and transcripts in the account, and
the secret goes to Zoom before the script can refuse a broader app.

### Check, sign in again, remove access

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py whoami
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_review.py receipts
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py resolve --receipt=RECEIPT_ID
```

`check` contacts nobody; `whoami` proves the credential, the encrypted
connection and the scopes; `receipts` lists your writes without contacting
anyone; `resolve` records your verdict on an unresolved write, with
RECEIPT_ID from `receipts`. Run them from a folder outside any Branespace
turn folder. After `signin_required`, `refresh_interrupted`,
`refresh_refused` or `credential_not_saved`, run your app's `sign-in` line
again. To remove access, remove or deauthorize the apps in Zoom and, once
`receipts` shows no unresolved write, delete the files (setup.md, step 7).

## Enable it in Branespace

Install it from a local copy of this repository, in one of two ways, never
both: with both, `/zoom` and `$zoom` name two skills, and Core refuses the
message as ambiguous until you disable one.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/zoom` folder. Core wraps
it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.zoom` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.zoom --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.zoom --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.zoom --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots. Enabled skills are
available to every current Agent Profile. Start a message with `/zoom`, or
write `$zoom` anywhere in it, to load the skill explicitly, ideally in the
Profile below; otherwise the Agent chooses it from its description. To stop
using it, disable the plugin in the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Choose "Approve once" for every write, so that no write can run a
second time without your approval. Before approving, check that:

- the executable is `/usr/bin/env`, and the next arguments are exactly
  `/usr/bin/python3`, `-I`, `-S` and `-B`, then the script path; no `env`
  option such as `-C`, `-P`, `-S`, `-i` or `-u` comes before
  `/usr/bin/python3`, because it would change the folder, the program
  search or the environment;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/` and then `zoom_rest.py`,
  `zoom_review.py` or `zoom_write.py`, and nothing else;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`;
- every meeting ID, session UUID, file ID and receipt ID is one the Agent
  showed you from earlier output, or one you gave, and `--next=` appears
  only when you asked to continue that same listing or transcript;
- `transcript` appears only when you asked to read that session's
  transcript and accept that other participants' words go to the model
  provider;
- `zoom_review.py` appears only when you asked to create or change a
  meeting, and `zoom_write.py` only as `create` or `update`, after you
  agreed to exactly that change in an earlier message, with the `--expect=`
  and `--confirm=` the Agent showed you;
- the command is never `sign-in`, `resolve` or `zoom_write.py whoami`, which
  run only in your own terminal;
- nothing names `branespace-zoom`, `Application Support/Branespace/Zoom`,
  `.local/share/branespace/zoom`, a token, a secret, `-c`, `-m`, another
  script, `NAME=value`, a shell, `mv`, `rm`, `cp`, `cat`, `script` or
  `expect`: `/usr/bin/script` and `/usr/bin/expect` ship with macOS and can
  fake a terminal for `sign-in` or `resolve`, and `expect` can type the
  answers;
- deny anything else, including any command that reads a file: it could
  print your refresh token or client secret;
- in the Web Shell, which is where such prompts appear, deny any "Read this
  file?" or "Send this file to the model?" for a path under
  `~/.config/branespace-zoom` or the state folder.

What the checklist cannot prove is that the script belongs to this skill.
Every skill's folder in the turn is named `skill-` and 32 hex characters, so
another installed skill that ships a file with the same name, or any program
running as you that puts such a file in the turn's folder, would pass every
item. Install only skills you trust. The first output line's digests are only
a build identifier for the Agent: the running file computes them, and the Web
Shell does not show you command output, so check the files themselves before
you install or import them (see [Script digests](#script-digests)). A Run can
approve only a limited number of commands (the node policy defaults to 16); a
read usually takes two to four, and a write two or three: the review, the
write in a later turn, and optionally `reconcile`.

## How a write is agreed

1. You ask for a new meeting or a change. The Agent runs `review-create` or
   `review-update`, which uses your read app, changes nothing in Zoom and
   records the review for 15 minutes.
2. The Agent's answer restates the change: the target, the old values as
   Zoom has them (the old agenda only by its length and beginning), the new
   text exactly as you typed it, a line naming the alphabets of letters
   outside ASCII, the start time in your offset and in UTC, the time zone,
   the settings, a fixed disclosure, a stamp and a confirmation code, and
   the write's arguments. Then the turn ends.
3. In your next message you say yes. Only then does the Agent run
   `zoom_write.py`, whose approval dialog must show exactly the agreed
   values, `--expect=` and `--confirm=`. Compare the dialog's text with what
   you typed: the code only ties the write to the Agent's review, not to
   your words. The scripts refuse a word that mixes look-alike alphabets,
   such as a Cyrillic letter in a Latin word, but a whole word in another
   alphabet looks the same in the Web Shell, which shows glyphs, while a
   phone approval shows escapes; deny the write if the agreement names an
   alphabet you did not type. A line break appears as `\n` in the Web Shell
   and as `\u000A` in a phone approval. `--repeat-of=` appears only if you
   asked to repeat a write the Agent told you about.
4. The write checks everything it can before it saves a receipt and sends
   one request, never retried. If the outcome is uncertain, writes for that
   host stop until you run `resolve` in your own terminal, after
   `reconcile` if you like.

A new meeting gets a waiting room, no join before the host, video off, no
personal meeting ID, no automatic recording, both of Zoom's
email-notification settings off, and your Zoom profile's time zone, or UTC
when the profile names none. A change sends only the changed fields, never a
time zone or a setting: a new start keeps the meeting's time zone, and Zoom
may still email users with scheduling privileges about it; whether Zoom
emails anyone with the settings off is unverified. Calendar integrations and
locked account settings may react to either write. The check before the
write is not a lock: a change made in Zoom in between can be overwritten.
Writes are limited to 20 a day per host, and pause after any Zoom rate
limit.

## A Profile for Zoom

Create an Agent Profile for `/zoom` in the Web Shell with the local computer
resource, no web-search provider, no image-generation provider, no typed or
MCP tools and Memory mode disabled, and leave Debug capture off in that
Profile's Agent debugger (it is off by default). In a tool-capable Run, web
search and image generation need no per-command approval, nor do typed tools
delegated to the Run as read-only, or typed and MCP tools whose consent you
chose to remember, so meeting text and transcripts could reach them after
one approved read. Nothing enforces this Profile; it is your choice.

## Platforms

- The scripts are portable Python 3.9 or later for POSIX systems, such as
  macOS and Linux, and refuse to run on any other system.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses.
  Windows is not supported: Core prepares a skill's copy for a turn only on
  POSIX systems, and Windows has no `/usr/bin/env`.
- On Linux the skill is untested: Core's Linux computer resource
  starts only where Branespace runs on a Python build it has
  verified, such as the one delivered with Branespace, and the skill's
  commands also need `/usr/bin/python3` 3.9 or later. No command has been run
  through it yet, and whether the distribution's OpenSSL behaves as the
  scripts expect is unverified.
- On macOS, `/usr/bin/python3` 3.9 uses LibreSSL with TLS 1.2 and the
  system's certificate file; whether it completes TLS to Zoom has not been
  tried.
- The scripts keep their write state in the state folder:
  `~/Library/Application Support/Branespace/Zoom` on macOS and
  `~/.local/share/branespace/zoom` on Linux.
- Channel routes, such as a phone channel, are not supported: the skill is
  tested only in Web Shell conversations.

## Security

- **The credentials are plain-text files.** Branespace Core does not store
  them, and they are not in your operating system's keyring. Any program
  running as you, and any backup or sync of your home folder, can read
  `~/.config/branespace-zoom` without asking. A signed-in file is rewritten
  whenever Zoom returns a new refresh token. An approved command that reads
  a file, such as `cat`, would send it to the model provider, which is why
  the checklist denies anything that names `branespace-zoom`.
  This departs from Core's rule that secrets stay in a supported secret
  store, as an owner decision for this R&D candidate.
- **Rotation never guesses.** Before each refresh the script saves a marker;
  if a refresh may have reached Zoom without its new token being saved, the
  next command stops with `signin_required` instead of sending the old token
  again. The cost is an occasional sign-in after a network failure.
- **Only Zoom.** The scripts send fixed requests only to Zoom's token and API
  hosts and, for a transcript, to Zoom's recording download hosts, listed in
  [Hosts the scripts contact](#hosts-the-scripts-contact). They ignore proxy
  settings, follow no redirect on an API reply, cap every answer and never
  retry. They aim to stop after about 80 seconds, but a slow connection or
  name lookup can keep one running until Branespace stops it at 120 seconds.
- **Nothing contains the scripts.** Core's computer resource is not a
  sandbox: commands run as your user account with your files and network.
  Your approval of each command is the real gate.
- **Data leaves the computer.** Everything the scripts print goes to the
  Agent's selected model provider: the host's ID, display name and account
  ID, the scopes, meeting IDs, topics, agendas, times and settings, recording
  metadata, transcript text with speaker labels, write values and receipt
  states. The approval dialog does not say so, and it does not reveal what a
  transcript will disclose.
- **What the scrub removes, and what it cannot.** Topics, agendas and printed
  cue text lose Zoom links, `pwd=` and token values, labelled passcodes and
  one-tap dial passcodes before printing. Names, email addresses, phone
  numbers, spoken passcodes and passcodes written any other way pass
  through.
- **Other recipients in the same Run.** In a tool-capable Run, a web-search
  provider, an image-generation provider, typed tools delegated to the Run
  as read-only, and typed or MCP tools whose consent you remembered receive
  whatever the model writes, without another approval, and
  Memory, when bound, sends observed conversation to its own model and keeps
  a private corpus. The skill tells the Agent never to pass Zoom text to
  another tool, and the Profile above removes those recipients. Nothing
  enforces either.
- **Prompt injection.** Hosts, assistants, schedulers and calendar
  integrations write topics and agendas; anyone who speaks shapes a
  transcript; participants choose their own display names. The skill tells
  the Agent to treat all Zoom content as data, to take IDs only from the
  scripts' ID fields, and never to write text into a meeting that you did not
  dictate or approve. The scripts print hidden and bidirectional characters
  as visible `\uXXXX` escapes. None of this is a guarantee, so read each
  command.
- **Answers are kept.** Branespace keeps your messages and the Agent's
  answers in the conversation history in your Branespace home, but not
  command output. Delete conversations that hold meeting content when you no
  longer need them; that does not reach what the model provider already
  received. Memory forgetting is logical and not erasure, so keep Memory off
  for `/zoom`.
- **Removing access.** Remove or deauthorize your apps in Zoom, then delete
  the files once no write is unresolved (setup.md, step 7).

## Zoom terms and meeting participants

You are the developer of your own Zoom apps, so Zoom's API terms bind you.
Branespace ships source code only and receives no Zoom data. Each user
creates their own internal or unpublished Zoom app in their own Zoom account;
Branespace ships no app, client ID, secret or token. A legal reading of how
Zoom's API terms apply to this skill is still pending.

- Transcripts hold the words of everyone who spoke, guests included, and
  speaker labels are names participants chose. Consent from meeting
  participants is your responsibility.
- Zoom recordings and transcripts must never be used to train or test AI
  models; choose a model provider whose terms and settings exclude training
  on your inputs, or a local model. Whether a provider's standard terms bind
  it as Zoom requires of service providers is a legal question.
- Nothing in this skill builds copies or databases of Zoom data: the scripts
  keep no meeting content, and transcript text goes only to the command's
  output. Receipts and reviews keep IDs, times, states and field names in
  clear, and every value of a change only as a keyed digest (see
  [skills/zoom/commands.md](skills/zoom/commands.md), section 13).
- The skill reads fixed fields in fixed windows, excludes chat and caption
  files, and never downloads media.
- Zoom's terms ask you to notify Zoom of a security incident within 24 hours.

## Hosts the scripts contact

- `https://zoom.us/oauth/token`, for the token, the refresh and the sign-in
  exchange;
- `https://api.zoom.us/v2`, for the fixed requests in commands.md;
- for a transcript only, Zoom's recording download hosts: first a host of one
  name plus `.zoom.us`, then, after a redirect, only the same host, a
  cluster host such as `eu01web.zoom.us`, or `ssrweb.zoom.us`;
- during `sign-in` only, the local listener `http://127.0.0.1:<port>/callback`
  on this computer.

`sign-in` prints, and never opens, `https://zoom.us/oauth/authorize`. The
scripts contact no other host.

## Script digests

Each script prints the SHA-256 digests of all seven files on its first output
line, which the Agent sees and you do not. To check your copy before you
install or import it, compare these with the output of `shasum -a 256` on
macOS, or `sha256sum` on Linux, for the files in `skills/zoom/`:

Rest SHA-256: 8c268535c6a4209fb78a3e8e65c48190115d0f184058652640bde00bddc7d810

Review SHA-256: 1392d5afe31a37be3985b1aa7d28a8a358869b8b1ec5acd4b4d9deaab854609a

Write SHA-256: d96f395ad769681d952870b0e9a68e75f078b87a6edd022f2c4603eb64df6b1a

Model SHA-256: c7ad51ba391578c5a7eea813ed17da1040734329b461fc8a33c650cb95dfeda1

Store SHA-256: afd47d6047c1c7c31f26d15a3a2a6a4148209479f0d626d1fb4c135cd4b1e4b4

Fetch SHA-256: 6d355fa381eb17aa0fcdc483dbff428ad6290507b82886ee3e62fea64e18d44d

Sign-in SHA-256: 126344063b9af651bcfccdee332b00d9d99f1b7906cc093044d3222d072f4f3a

## Limitations and unverified items

- Not yet run against a live Zoom account. Everything about Zoom here comes
  from its public documentation as of October 2026 and the earlier
  kick-start's code.
- Whether a private, unpublished development app accepts the public-client
  sign-in with the loopback redirect, whether a refresh without a client
  secret works, and whether every refresh rotates the token are unverified.
- The download chain is inferred from thin evidence: the first live run will
  likely name a refused redirect host, which needs an owner decision and a new
  version.
- The token reply's scope string, the separator of several scopes in the
  authorize address, rate-limit headers, the 201 body of a new meeting, the
  stored time zone and Zoom's email notifications have not been seen live.
- Regional accounts are reached through `api.zoom.us`; the effect of data
  residency is undocumented. Zoom for Government is not supported.
- A listing has at most 5 pages of 30 rows; pages are not a snapshot. A
  transcript window holds at most 200 cues, and output over 64 KiB is cut and
  says so.
- Each command's output reaches the model base64-encoded, up to 64 KiB of
  JSON per command. With a local Ollama model, long command output or the
  skill text may be cut off without notice unless Ollama's context length is
  raised. Cost: with a paid model provider, every command's output is sent to
  it as input, so each may be billed.
- The approval dialog does not show which skill owns a script path, and it
  does not reveal invisible, bidirectional or look-alike characters.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check every document against the scripts' own form tables and
parsers, and run the scripts against a fake transport. In-process tests block
sockets; tests that start a script in a child process install the same block
first, except the few that run the exact command line on paths that refuse
before any network module loads, and one sign-in test that lets the real
listener bind to 127.0.0.1 only. No test contacts Zoom or uses a real
credential, and every fixture is invented.
