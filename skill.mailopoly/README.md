# Inbox reads and drafts for Mailopoly

This plugin is a Branespace Agent skill that lets an Agent read your own
Mailopoly inbox and save one email draft after you agree, through Mailopoly's
MCP server. The skill folder ships three small Python entry scripts,
`mailopoly_read.py` for the catalog and reads, `mailopoly_review.py` for
reviews and checks, and `mailopoly_draft.py` for the one draft command, with
six helper modules: together a minimal MCP client. The Agent runs the scripts
as ordinary computer commands that you approve one at a time.

You sign in to Mailopoly and activate each tool yourself, in your own
terminal; the scripts read private files at a fixed path. Branespace Core
does not store the token, and the file is plain text (see
[Security](#security)). Whatever an approved command prints goes to the
Agent's model provider, so deny any command that could print a secret.

The plugin is a skill under Accepted ADR-165: a `SKILL.md`, three reference
pages and nine script files. It has no entrypoint, settings or capability,
and installing it grants the Agent nothing. Core never imports or runs the
scripts; only a computer command you approve does.

You choose Mailopoly yourself. This skill works with Mailopoly. It is not
made or endorsed by Mailopoly. The name Mailopoly is used only to say what it
works with.

Install a signed release through the [Branespace Registry](https://registry.branespace.ai/plugins), or use a local source folder for development.

Status: R&D candidate 0.2.0, written against Mailopoly's public pages and
unauthenticated metadata as of October 2026. R&D candidate: not yet run
against a live Mailopoly account. See
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Check its setup without contacting Mailopoly (`check`), list Mailopoly's
  tools with the scripts' verdict on each (`tools`), and show one tool and its
  arguments (`describe`).
- Call one tool you activated as a read tool, such as a search, one email, a
  catch-up, tasks, events or invoices, one approved command per call (`read`).
- Review a draft (`review`), then, in a later turn after your explicit yes,
  save it through a tool you activated as a draft tool (`draft`); list draft
  receipts and the notes of uncertain reads (`receipts`) and show one of them
  (`reconcile`).

It never sends, replies, forwards or schedules mail, never deletes, hides,
archives, moves, marks, flags or labels mail, never manages mailboxes or
agents, never pays, and never runs scripts or opens links that Mailopoly
provides.

Every command has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/python3 -I -S -B /path/to/home/agent-session-workspaces/TURN/inputs/skill-0123456789abcdef0123456789abcdef/mailopoly_read.py describe --tool=search_emails
```

The allowed commands are `check`, `tools`, `describe` and `read` with
`mailopoly_read.py`; `review`, `receipts` and `reconcile` with
`mailopoly_review.py`; and `draft` with `mailopoly_draft.py`. The exact forms
are in [skills/mailopoly/commands.md](skills/mailopoly/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`) and
  Linux (`ai.branespace.provider.computer.local_linux`); on Linux the skill
  is untested (see [Platforms](#platforms)).
- `/usr/bin/python3`, Python 3.9 or later, on the same computer, and a
  terminal of your own there for signing in and activating tools.
- Your own Mailopoly account with a mailbox connected.

## Setup

Do every step in this section yourself;
[skills/mailopoly/setup.md](skills/mailopoly/setup.md) holds the details.
The Agent never creates, reads or changes the files. Replace
`/path/to/skill.mailopoly` with this repository's folder and run the lines
from a folder outside any Branespace turn folder:

```sh
mkdir -p ~/.config/branespace-mailopoly && chmod 700 ~/.config/branespace-mailopoly
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py sign-in
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py tools
```

`sign-in` first binds a listener to `127.0.0.1` port 41735, so that
`port_busy` sends nothing, then checks that Mailopoly still publishes the
pinned addresses, registers one public client named
"Branespace mailopoly skill (local scripts)" on its first run, prints the
authorize address for you to open, and waits for Mailopoly to return to
`http://127.0.0.1:41735/callback`. On the consent page, leave "Send email as
you" unticked and allow access only if the page names that client and
`127.0.0.1`. When Mailopoly does not report the granted scopes, the script
asks you to type `send unticked`, and only if it was; nothing is saved until
you type `yes`. `check` contacts nobody; `tools` lists the catalog with the
scripts' verdict on each tool.

Then activate each tool you want the Agent to call, typing its name and the
argument keys the Agent may use; for a read tool without annotations you also
type `without hint`, only after reading it. `activate` prints the whole
description and every property's title, description, values, default and
nested names, and when your keys leave out a property with a default, you
type `yes` to accept Mailopoly's default:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py activate --tool=TOOL --category=read
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py activate --tool=TOOL --category=draft
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py deactivate --tool=TOOL
```

`receipts` lists your drafts without contacting anyone, and `resolve` records
your verdict on an uncertain draft, `saved` or `not_saved`, after you checked
Mailopoly:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_review.py receipts
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_draft.py resolve --receipt=RECEIPT_ID
```

After `signin_required`, `refresh_interrupted`, `refresh_refused`,
`credential_not_saved`, `unauthorized` or `scope_excess`, run the `sign-in`
line again; after `scope_excess` or `credential_reflected`, revoke the
connection first. To remove access, revoke the connection in Mailopoly's
Settings -> Security -> Connected AI assistants and, once `receipts` shows no
unresolved draft, delete the files (setup.md, section 5).

## Enable it in Branespace

Install it from a local copy of this repository, in one of two ways, never
both: with both, `/mailopoly` and `$mailopoly` name two skills, and Core
refuses the message as ambiguous until you disable one.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/mailopoly` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.mailopoly` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.mailopoly --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.mailopoly --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.mailopoly --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots. Enabled skills are
available to every current Agent Profile. Start a message with `/mailopoly`,
or write `$mailopoly` anywhere in it, to load the skill explicitly, ideally in
the Profile below; otherwise the Agent chooses it from its description. To
stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every command is a separate computer operation. The Web Shell asks "Allow
this computer operation?", shows the exact executable, every argument and the
folder, and offers "Approve once", "Allow for this request" and "Deny".
"Approve once" applies to that one command only. "Allow for this request"
lets the identical command, with the same arguments in the same folder, run
again without asking until the current prompt finishes; a new prompt asks
again. Choose "Approve once" for every command that saves a draft, so that no
draft can be saved a second time without your approval. Before approving,
check that:

- the executable is `/usr/bin/env`, and the next arguments are exactly
  `/usr/bin/python3`, `-I`, `-S` and `-B`, then the script path; no `env`
  option such as `-C`, `-P`, `-S`, `-i` or `-u` comes before
  `/usr/bin/python3`, because it would change the folder, the program search
  or the environment;
- the script path is exactly the folder (`cwd`) with its final `/work`
  replaced by `/inputs/skill-<32 hex>/` and then `mailopoly_read.py`,
  `mailopoly_review.py` or `mailopoly_draft.py`, and nothing else;
- the script path contains no `..`, no `/./` and no `//`;
- the command word and options are exactly one of the forms in commands.md,
  each option once, written `--name=value`;
- `--tool=` names a tool that you activated in your own terminal, and
  `--args=` holds only values you gave and IDs the Agent showed you from
  earlier output, never text taken from an email;
- `read` appears when you asked to read something; `mailopoly_review.py`
  `review` only when you asked for a draft; `mailopoly_draft.py` only as
  `draft`, after you agreed to exactly that draft in an earlier message, with
  the `--expect=` and `--confirm=` the Agent showed you;
- the command is never `sign-in`, `activate`, `deactivate` or `resolve`, which
  run only in your own terminal;
- nothing names `branespace-mailopoly`, `Application
  Support/Branespace/Mailopoly`, `.local/share/branespace/mailopoly`, a token,
  a client ID, a URL, `-c`, `-m`, another script, `NAME=value`, a shell, `mv`,
  `rm`, `cp`, `cat`, `curl`, `open`, `script` or `expect`: `/usr/bin/script`
  and `/usr/bin/expect` ship with macOS and can fake a terminal for the
  terminal-only words, and `expect` can type their answers;
- deny anything else, including any command that reads a file: it could print
  your refresh token;
- in the Web Shell, which is where such prompts appear, deny any "Read this
  file?" or "Send this file to the model?" for a path under
  `~/.config/branespace-mailopoly` or the state folder.

What the checklist cannot prove is that the script belongs to this skill.
Every skill's folder in the turn is named `skill-` and 32 hex characters, so
another installed skill that ships a file with the same name, or any program
running as you that puts such a file in the turn's folder, would pass every
item. Install only skills you trust. The first output line's digests are only
a build identifier for the Agent: the running file computes them, and the Web
Shell does not show you command output, so check the files themselves before
you install or import them (see [Script digests](#script-digests)). A Run can
approve only a limited number of commands (the node policy defaults to 16): a
read takes one, or two with `tools` or `describe` first; a draft takes two in
two turns, three with a read-back.

## How a draft is agreed

1. You ask for a draft. The Agent runs `review`, which lists the catalog,
   checks the draft against the tool you activated as a draft tool, calls no
   tool, and records the review for 15 minutes.
2. The Agent's answer restates the draft: each text in a block exactly as you
   typed it, the other values, a line naming the alphabets of letters outside
   ASCII, a fixed disclosure, a stamp and a confirmation code, and the draft's
   command. Then the turn ends.
3. In your next message you say yes. Only then does the Agent run
   `mailopoly_draft.py`, whose approval dialog must show exactly the agreed
   values, `--expect=` and `--confirm=`. Compare the dialog's text with what
   you agreed to: the confirmation code only ties the draft to the Agent's
   review, not to your words. The Web Shell shows each argument through
   `JSON.stringify`, so quotes appear as `\"` and a line break inside a text
   as `\\n`, while a phone approval quotes in ASCII. The scripts refuse a word
   that mixes look-alike alphabets, and the agreement names the alphabets of
   every text, so deny the draft if it names an alphabet you did not type.
   `--repeat-of=` appears, in a review of its own and then in the draft, only
   if you asked to repeat a draft the Agent told you about.
4. The draft checks everything it can before it saves a receipt and sends one
   request, never retried. If the outcome is uncertain, every tool call, reads
   included, stops until you run `resolve` in your own terminal.

The fixed disclosure: this saves one draft through Mailopoly's own tool, and
this skill never sends it; Mailopoly stores the draft and processes it with
its AI providers; Mailopoly decides where the draft appears, in Mailopoly or
in the mailbox's own Drafts folder, and whether a reply draft gets recipients
or quoted text from the original message. Check the draft in Mailopoly and
send it yourself if you want to. The check before the draft is not a lock:
Mailopoly's tool can change in between. Drafts are limited to 20 a day, and
pause after any rate limit.

## A Profile for Mailopoly

Create an Agent Profile for `/mailopoly` in the Web Shell with the local
computer resource, no web-search provider, no image-generation provider, no
typed or MCP tools and Memory mode disabled, and leave Debug capture off in
that Profile's Agent debugger (it is off by default). In a tool-capable Run,
web search and image generation need no per-command approval, nor do typed
tools delegated to the Run as read-only, or typed and MCP tools whose consent
you chose to remember, so mail could reach them after one approved read.
Nothing enforces this Profile; it is your choice.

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
  through it yet.
- On macOS, `/usr/bin/python3` 3.9 uses LibreSSL with TLS 1.2, which
  completed a TLS handshake with Mailopoly's metadata host in October 2026.
- The scripts keep their state in
  `~/Library/Application Support/Branespace/Mailopoly` on macOS and
  `~/.local/share/branespace/mailopoly` on Linux.
- Channel routes, such as a phone channel, are not supported: the skill is
  tested only in Web Shell conversations.

## Security

- **The token is a plain-text file.** Branespace Core does not store it, and
  it is not in your operating system's keyring. Any program running as you,
  and any backup or sync of your home folder, can read
  `~/.config/branespace-mailopoly` without asking. The file is rewritten
  whenever Mailopoly returns a new token. An approved command that reads a
  file, such as `cat`, would send it to the model provider, which is why the
  checklist denies anything that names `branespace-mailopoly`. This departs
  from Core's rule that secrets stay in a supported secret store, as an owner
  decision for this R&D candidate.
- **Rotation never guesses.** Before each refresh the script saves a marker;
  if a refresh may have reached Mailopoly without its new token being saved,
  the next command stops with `signin_required` instead of sending the old
  refresh token again. The cost is an occasional sign-in after a network
  failure.
- **Only Mailopoly.** The scripts send fixed requests only to Mailopoly's MCP
  host, listed in [Hosts the scripts contact](#hosts-the-scripts-contact).
  They check that every address is public, ignore proxy settings, follow no
  redirect, keep no cookie, cap every answer and never retry. They aim to stop
  after 90 seconds, but a slow connection can keep one running until
  Branespace stops it at 120 seconds.
- **Nothing contains the scripts.** Core's computer resource is not a
  sandbox: commands run as your user account with your files and network.
  Your approval of each command is the real gate.
- **Data leaves the computer.** Everything a command prints goes to the
  Agent's model provider. That includes mail content after the scrub, other
  people's names and addresses, Mailopoly's AI output, invoice amounts, tasks,
  events, the tool catalog's text, the draft arguments that the review prints
  and receipt states. The approval dialog does not say so. Mailopoly receives
  every tool name and argument, such as search queries and draft texts with
  their recipients, and logs each call against your account.
- **Mailopoly's own AI and storage.** Mailopoly processes every email with AI
  from several providers, with no opt-out, and says it does not train AI on
  your email. Its providers are Google (Gemini), Atlas Cloud, Fireworks AI,
  Anthropic (Claude), OpenAI and xAI (Grok), which Mailopoly says may change
  at any time. Mailopoly stores and processes mail primarily on Amazon Web
  Services in Sydney, Australia, with some supporting services in the United
  States; its AI requests run in the United States and in other locations its
  providers choose. Mailopoly is a young service, and its security claims are
  inconsistent.
- **What the scrub removes, and what it cannot.** Every string and key the
  scripts print from Mailopoly loses links, known secret shapes such as JSON
  Web Tokens and API keys, labelled codes such as `Password: ...` and runs
  longer than 2,048 characters. Names, email addresses, phone numbers, postal
  addresses, account and invoice numbers, amounts, codes written without a
  label or separator, links without a scheme or `www.`, and text inside images
  or attachments pass through.
- **Other recipients in the same Run.** In a tool-capable Run, a web-search
  provider, an image-generation provider, typed tools delegated to the Run as
  read-only, and typed or MCP tools whose consent you remembered receive
  whatever the model writes, without another approval, and Memory, when bound,
  sends observed conversation to its own model and keeps a private corpus. The
  skill tells the Agent never to pass Mailopoly text to another tool, and the
  Profile above removes those recipients. Nothing enforces either.
- **Prompt injection.** Anyone who can email you writes subjects, bodies and
  attachment text; Mailopoly's AI summaries are shaped by that mail; and
  Mailopoly's tool descriptions address the reader. The skill tells the Agent
  to treat all of it as data, to take IDs only from ID fields, never to run or
  relay anything it proposes, and never to write text into a draft that you
  did not dictate or approve. The scripts never print the server's
  instructions or error texts, and print hidden and bidirectional characters
  as visible `\uXXXX` escapes. None of this is a guarantee, so read each
  command.
- **The refusal list is a second net.** Without `send` in the token, Mailopoly
  should refuse to send whatever a tool claims, which holds while Mailopoly
  reports the granted scopes or you unticked Send. For effects of the `write`
  scope the refusal list is the only net. With one read-and-write sign-in, a
  read tool that secretly writes is caught only by its wording and schema:
  this skill refuses tools whose words, as its fixed lists and grammar read
  them, say they hide, archive, delete, move, mark, flag or label mail, manage
  mailboxes, register agents, run wake scripts or send; other wording passes,
  and Mailopoly's own scope check cannot stop the rest.
- **Reflected credentials are withheld.** If a reply from Mailopoly holds the
  command's own token or session ID, the scripts print nothing of it
  (`credential_reflected`) and the next command needs a new sign-in; revoke
  the connection in Mailopoly first.
- **Answers are kept.** Branespace keeps your messages and the Agent's answers
  in the conversation history in your Branespace home, but not command
  output; a draft's agreement keeps its text there. Delete conversations that
  hold mail when you no longer need them; that does not reach what the model
  provider already received. Memory forgetting is logical and not erasure, so
  keep Memory off for `/mailopoly`.
- **Removing access.** Revoke the connection in Mailopoly, then delete the
  files once no draft is unresolved (setup.md, section 5).

## Mailopoly, its terms and other people's mail

You choose Mailopoly yourself and accept its terms for your own account.
Branespace ships source code only and receives no Mailopoly data. The skill
uses Mailopoly's public MCP server, which Mailopoly invites any client to use;
Mailopoly's terms say nothing about third-party MCP clients, make account use
non-transferable and allow suspension at any time, and a legal reading of
distributing a client for it is still pending.

- Mail holds other people's personal data. For a connected mailbox, Mailopoly
  calls itself your processor; you decide to process that mail with
  Mailopoly, with this skill and with your model provider.
- Nothing in this skill builds a copy or database of mail: the scripts keep
  no mail content. Receipts, reviews and notes keep IDs, times, states, tool
  names and argument key names in clear, and the draft's payload only as a
  keyed digest (see
  [skills/mailopoly/commands.md](skills/mailopoly/commands.md), section 7).
- At Mailopoly, imported mail stays while the account is active, and deleting
  the account erases mail and derived data within 30 days, as Mailopoly says.
  How long its logs of MCP calls stay is not stated.

## Hosts the scripts contact

- `https://fastapi.prod.aws.mailopoly.com`, only for `POST` and `DELETE` on
  `/mcp-server/` and `POST` on `/mcp/oauth/token`, and during `sign-in` also
  for the two metadata documents and `POST` on `/mcp/oauth/register`;
- during `sign-in` only, the local listener `http://127.0.0.1:41735/callback`
  on this computer.

`sign-in` prints, and never opens,
`https://fastapi.prod.aws.mailopoly.com/mcp/oauth/authorize`. The scripts
contact no other host.

## Script digests

Each script prints the SHA-256 digests of all nine files on its first output
line, which the Agent sees and you do not. To check your copy before you
install or import it, compare these with the output of `shasum -a 256` on
macOS, or `sha256sum` on Linux, for the files in `skills/mailopoly/`:

Read SHA-256: dab54480bcb63db42eba317b5488ff48a2507f80d2cb5c972197189634ff6831

Review SHA-256: acc77aafbaa1724350ba54b622b27a0135d211e633d7ef56bc633c6da53acb2e

Draft SHA-256: 9c94c84f6ccbf56a49f286177ac68e14ea633ac625d1b38e9cad0725e971925d

Model SHA-256: 6067f440fd3d3a1fbd38992ea47e1077c1aa3a4db1c5e609b9d92b17ad3fb1b0

Admit SHA-256: 09971544d47386d1e2f5f5af87ae7e823667a7cf490ee32767bebd8372d81b46

Schema SHA-256: 255f3c9d64477a4145517bde7149ddc4e7bc3aa82a7174f8242f50cbf5c29a0c

Store SHA-256: c635fbccc9a68ce063c50e1049153c2f18b68e99cddc435558aeb533b9fcf132

Wire SHA-256: f65daedfc1f53a7ee6533265f3715bbb5d937d43fa2ad74fee1ac02ed6dd3afc

Sign-in SHA-256: 871a46fa52944f54ef6e06d6c59404f630e9a2b3a30f5aea0ed055ccb0043aae

## Limitations and unverified items

- Not yet run against a live Mailopoly account. Everything about Mailopoly
  here comes from its public pages and unauthenticated metadata as of October
  2026; no account, token or tool call was used.
- Whether Mailopoly registers a public client with this body and the fixed
  loopback redirect, what its consent page shows, whether its token reply
  names the granted scopes and a lifetime long enough for one command (about
  150 seconds), whether refresh tokens rotate, and whether a token for
  `/mcp-server` is accepted at `/mcp-server/` are unverified.
- Mailopoly's MCP version, whether it assigns a session ID, whether it answers
  with JSON or an event stream, how long a single event gets, and how it
  answers `DELETE` are unverified; a server that speaks only MCP 2025-03-26
  is refused.
- The catalog is unknown until the first sign-in: its tools, schemas and
  annotations, which tools the refusal list admits or refuses wrongly, and
  whether a read tool changes mail under a word the lists do not hold. Six
  known false positives are refused on purpose (commands.md).
- The real draft tool's arguments, where a draft lands, how a reply draft
  picks its recipients, and what its answer returns are unverified.
- Rate limits, error shapes and Mailopoly's handling of revoked or repeated
  sign-ins are unverified.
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
validators, check every document against the scripts' own form tables,
constants and parsers, and run the scripts against a fake transport.
In-process tests block sockets; tests that start a script in a child process
install the same block first, except the few that run the exact command line
on paths that refuse before any network module loads, and one sign-in test
that lets the real listener bind to 127.0.0.1 only. No test contacts
Mailopoly or uses a real credential, and every fixture is invented.
