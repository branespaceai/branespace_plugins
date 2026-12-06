# Canva skill (mcporter)

This plugin is a Branespace Agent skill that lets an Agent work with your
Canva account. The skill teaches the Agent to run
[mcporter](https://github.com/openclaw/mcporter), an open-source (MIT)
command-line client for MCP servers, against Canva's official hosted MCP
server, as ordinary computer commands that you approve one at a time. It
searches and reads designs, pages, design text, presenter notes, export
formats, folders, comments and replies, and images and videos. It has
exactly one action beyond reading: exporting a design, only after you agree
to the exact design, format and pages. Canva then returns short-lived
download links, which you open yourself.

You install mcporter, write a config file for this skill and sign in to
Canva once in your own terminal. mcporter keeps the tokens in its own
plaintext file, readable only by your user account, and Branespace Core
does not store them. The config file asks Canva only for read scopes
(whether Canva narrows the sign-in to them is not verified) and lets
mcporter use only the skill's tools. Whatever an approved command
prints still goes to the Agent's model provider, so deny any command that
could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against mcporter 0.14.1 and Canva's
hosted MCP server as documented on 2026-10-01. It has not been run against a
live Canva account. It stays R&D until a first live sign-in, a command after
the access token has expired, and an export have succeeded; see
[Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Search your designs by their words or title, or list your most recently
  changed designs, including designs shared with you.
- Show a design's details: type, title, owner, page count and dates.
- Read a design's list of pages, its text, and a presentation's presenter
  notes.
- List a design's comments and the replies in one comment thread.
- Find your folders, list what a folder contains, and look up images and
  videos by their IDs.
- Check which file types a design can be exported to, and, only after you
  agree, export it and give you Canva's download links.

It never edits, creates, generates, copies, resizes, renames or deletes
designs, never comments or replies, never uploads, never creates or moves
folders or items, never uses brand templates or brand kits, and never
downloads an exported file. mcporter itself has no read-only mode: the read
scopes, the config file's tool list and your approval of each command
enforce this.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /Users/you/.local/bin/mcporter --config /Users/you/.config/brane-canva/mcporter.json call brane-canva-read.search-designs --args '{"user_intent":"Find the Q3 sales review deck","query":"Q3 sales review","limit":10}' --output json --no-oauth
```

The allowed Canva tools are `search-designs`, `get-design`,
`get-design-pages`, `get-design-content`, `get-presenter-notes`,
`get-export-formats`, `search-folders`, `list-folder-items`,
`list-comments`, `list-replies`, `get-assets` and `export-design`. Every call
names your config file with `--config`, passes one JSON object of documented
arguments with `--args`, and ends with `--output json --no-oauth`; the only
other command is a connection check, `list brane-canva-read --json --no-oauth`.
`brane-canva-read` is the name of Canva's server in your config file. The
exact forms are in [skills/canva/commands.md](skills/canva/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill is
  supported only on macOS today (see [Platforms](#platforms)).
- mcporter installed on the same computer, and a Canva account. The twelve
  tools the skill uses are available on every Canva plan.
- A browser on that computer for the one-time sign-in.

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never touches tokens and never changes mcporter's setup.

### 1. Install mcporter

macOS: download the standalone build from
<https://github.com/openclaw/mcporter/releases>, which Apple has notarized:
`mcporter_<version>_darwin_arm64.tar.gz` for Apple silicon or
`mcporter_<version>_darwin_x86_64.tar.gz` for Intel, together with
`checksums.txt`. Compare the checksum, unpack the archive and move the
`mcporter` file into a folder on your terminal's PATH, such as
`~/.local/bin`:

```sh
shasum -a 256 mcporter_0.14.1_darwin_arm64.tar.gz
grep darwin_arm64 checksums.txt
tar -xzf mcporter_0.14.1_darwin_arm64.tar.gz
```

The two checksums must match. The archive's exact contents are not
verified.

Homebrew (`brew install steipete/tap/mcporter`) and npm
(`npm install -g mcporter`, with Node.js 24 or later) install a Node.js
script instead, whose first line is `#!/usr/bin/env node`. Branespace runs
commands with a `PATH` that has no node, so it can start that script only by
naming node and the script by their absolute paths, as
[commands.md](skills/canva/commands.md) describes. That form is not
verified.

Linux: use npm with Node.js 24 or later; mcporter publishes no standalone
build for Linux. Not verified.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

Then check it:

```sh
mcporter --version
```

The skill was written against mcporter 0.14.1.

### 2. Check the terminal's environment

Branespace runs mcporter with only a few environment variables, so mcporter
then reads its sign-in from `~/.mcporter/credentials.json`, and the sign-in
in step 4 must land in the same file. Before step 3, check your terminal:

```sh
env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='
```

This prints only variable names. If `XDG_DATA_HOME` prints, run steps 4 and
5 in a terminal without it: mcporter would store the sign-in under
`$XDG_DATA_HOME/mcporter`, where mcporter run by Branespace never looks.
Setup then seems to work in your terminal, but the Agent's commands fail
with an `auth` issue. If an `MCPORTER_` name prints, also use a terminal
without it: those variables change how mcporter behaves in that terminal
only, so your setup could differ from what the Agent's commands do. Values
of these variables can be secrets: never paste them into a conversation.

mcporter's standalone build for macOS is a Bun executable. Bun also reads any
`.env` or `.env.*` file, such as `.env.local` or `.env.development.local`, and
`bunfig.toml` from the folder mcporter runs in, and such files could move the
vault, change how mcporter behaves or turn off certificate checks during
sign-in. So run steps 4 and 5, the reset under Signing in again and the line
under Revoking access from the config folder of step 3,
`~/.config/brane-canva`, which holds only `mcporter.json`:
`ls -A ~/.config/brane-canva` lists nothing else. Those blocks start with
`cd ~/.config/brane-canva`. The folder that the approval dialog shows for the
Agent's commands must hold none of these files either; look once with `ls -A`
and that folder's path. That the released build reads these files was read
from mcporter's build script and Bun's documentation, not verified live.

### 3. Write the config file

The skill uses a config file of its own, so that mcporter reaches only Canva
and only the tools the skill uses. The same lines make mcporter's own folder
`~/.mcporter`, where step 4 stores the sign-in, readable only by your account:

```sh
mkdir -p -m 700 ~/.config/brane-canva ~/.mcporter
chmod 700 ~/.config/brane-canva ~/.mcporter
```

Save this as `~/.config/brane-canva/mcporter.json`:

```json
{
  "mcpServers": {
    "brane-canva-read": {
      "baseUrl": "https://mcp.canva.com/mcp",
      "auth": "oauth",
      "oauthRequestedScope": "profile:read design:meta:read design:content:read folder:read comment:read asset:read",
      "oauthRedirectUrl": "http://127.0.0.1:41733/callback",
      "allowedTools": [
        "search-designs",
        "get-design",
        "get-design-pages",
        "get-design-content",
        "get-presenter-notes",
        "get-export-formats",
        "search-folders",
        "list-folder-items",
        "list-comments",
        "list-replies",
        "get-assets",
        "export-design"
      ]
    }
  },
  "imports": []
}
```

Then make the file readable only by you and check the folders:

```sh
chmod 600 ~/.config/brane-canva/mcporter.json
ls -A ~/.config/brane-canva
ls -ld ~/.config/brane-canva ~/.config/brane-canva/mcporter.json ~/.mcporter
```

`ls -A` must list only `mcporter.json`, and `ls -ld` must show `drwx------`
for both folders and `-rw-------` for the file.

| Setting | Why |
| --- | --- |
| `brane-canva-read` | The server's name, one that no general mcporter setup uses: mcporter keeps one stored sign-in per server name and address (see step 4). |
| `baseUrl` | Canva's official hosted MCP server. |
| `"auth": "oauth"` | mcporter signs in with OAuth. With no client of its own configured, it registers itself with Canva through dynamic client registration (DCR). |
| `oauthRequestedScope` | Asks Canva only for read permissions: your profile, design details and content, folders, comments and assets, and no write scope. Canva's REST API exports designs with read permission on design content, and the export here is assumed to work the same way. Without this line, mcporter asks for every scope Canva offers, including six write scopes. Whether Canva grants exactly these scopes, and which scope each tool needs, is not verified. |
| `oauthRedirectUrl` | Fixes the local address that receives Canva's answer during sign-in. Without it, mcporter picks a new port every time and registers a new client with Canva at every sign-in. If port 41733 is in use, choose another port above 1024 and sign in again. That Canva accepts this fixed loopback address is not verified. |
| `allowedTools` | The twelve tools the skill uses. mcporter hides every other Canva tool and refuses to call it. |
| `"imports": []` | Stops mcporter from also loading the MCP servers that other programs, such as Cursor, Claude, Codex, Windsurf, OpenCode or VS Code, have configured. |

The file holds no secret. The Agent never reads it, but every command
depends on it, so keep it as shown and never point it at another server.

### 4. Sign in to Canva

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json auth brane-canva-read
```

A browser opens Canva's consent page, and mcporter waits for up to about
five minutes. Check that the page asks only for read access (what Canva
shows there is not verified) and allow it. mcporter registers itself with
Canva through dynamic client registration (DCR). Canva has deprecated DCR in
favor of client ID metadata documents (CIMD) and keeps it available only for
backward compatibility. If Canva turns DCR off, new sign-ins with this
config stop working. mcporter can also sign in with a client ID metadata
document (its `oauthClientMetadataUrl` setting), but that needs a JSON
document hosted at a public HTTPS address and is not part of this skill.
Whether existing sign-ins keep renewing is not verified.

mcporter keeps one stored sign-in per server name and address, not per
config file, and reuses it whatever scopes it holds. Another setup that
defined a server named `brane-canva-read` at `https://mcp.canva.com/mcp` and
signed in there with every scope would give the skill's commands write
scopes too, and removing the sign-in in either setup removes it for both. So
never define or sign in to a server with this name in any other config
file; if that happened, sign in again with the reset line under Signing in
again.

mcporter stores the tokens and its registration in
`~/.mcporter/credentials.json`: a plaintext JSON file, not your operating
system's keyring. mcporter creates that file readable only by your account
(mode 0600), but it keeps the mode of a file that already exists, such as one
written by mcporter before 0.11 or copied from elsewhere (read from mcporter's
source), which is why step 3 makes the folder private. Any program running as
you can still read the file; never paste it into a conversation.

A Canva team admin can turn off Canva's AI Connector for the whole team;
whether that also blocks mcporter is not verified.

### 5. Check it

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json list brane-canva-read
```

This lists the twelve tools from step 3 and nothing else. If it lists more,
the `allowedTools` list is missing or misspelled: fix the file. Note
mcporter's path with `command -v mcporter` and give it to the Agent together
with the full path of the config file in your home folder:
`/Users/NAME/.config/brane-canva/mcporter.json` on macOS, or
`/home/NAME/.config/brane-canva/mcporter.json` on Linux (the Agent accepts
only a full path, not `~`, so the approval dialog shows the real file); the
skill accepts no other place. The skill never looks either of them up itself.
If you installed mcporter with Homebrew or npm, give the Agent instead the
outputs of `command -v node` and `realpath "$(command -v mcporter)"` (the
second ends in `dist/cli.js`), together with the config file's path. This form
is not verified. The Agent restates these paths in its replies, so that later
turns of a long conversation still have them, and asks you for them again when
it no longer sees them.

The skill refuses an mcporter, node or `dist/cli.js` path under `/tmp`,
`/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders.

Canva's access tokens expire. mcporter renews them with the stored refresh
token, without a browser (read from its source). Whether Canva gives
mcporter a refresh token at all is not verified; if it does not, the Agent's
commands fail with an `auth` issue once the access token expires, and you
sign in again.

### Signing in again

When the Agent reports an `auth` issue, repeat step 4 exactly, with the
config file. If that fails too, add `--reset`, which first removes the
stored sign-in and registration:

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json auth brane-canva-read --reset
```

Ignore any sign-in line in mcporter's error output: without `--config`,
mcporter would use another config file, ask Canva for every scope and load
other programs' MCP servers. If setup works in your terminal but the Agent
still gets an `auth` issue, `XDG_DATA_HOME` from step 2 is the likely cause.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/canva` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.canva` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.canva --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.canva --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.canva --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs mcporter. Start a message with `/canva`,
or write `$canva` anywhere in it, to load the skill explicitly; otherwise
the Agent chooses it from its description when you ask about your Canva
designs.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every mcporter command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for every
export, so that no export can run a second time without your approval.
Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your mcporter
  path, or, for an npm or Homebrew install, your node path followed by
  mcporter's `dist/cli.js` path, with nothing between them;
- the next two arguments are `--config` and your config file's absolute path,
  character for character: your home folder, such as `/Users/you`, followed
  directly by `/.config/brane-canva/mcporter.json`, and there is no other
  `--config`, and no `--root`, `--log-level` or `--oauth-timeout`, anywhere in
  the command;
- the command is either the check `list brane-canva-read --json --no-oauth`,
  or `call` followed by `brane-canva-read.` and one of the twelve allowed
  tools, spelled in full: `search-designs`, `get-design`, `get-design-pages`,
  `get-design-content`, `get-presenter-notes`, `get-export-formats`,
  `search-folders`, `list-folder-items`, `list-comments`, `list-replies`,
  `get-assets` or `export-design`;
- after the tool come exactly `--args`, one JSON object, `--output`, `json`
  and `--no-oauth`, in that order, with `--no-oauth` last;
- the JSON object has only the documented keys for that tool, each once, a
  `user_intent` that describes what you asked for, a `user_intent` and `query`
  that are plain one-line text with no link, and IDs that came from Canva's
  results or from your own messages, never a link; the `user_intent` has no
  `"` inside it, so that it ends at the first `"` after its key;
- for `export-design`, the design, the format and the pages are exactly what
  you agreed to, after the Agent showed you the design's title, ID, owner
  and last-updated time; when several designs had the same or similar
  titles, it listed them and asked which one, and never picked the first
  result itself;
- nothing else: no `--args -`, no second `--args`, no `--json` after a tool,
  no `--params`, no `--timeout`, no `--http-url`, `--stdio` or `--header`,
  no `NAME=value`, no `key=value` word and no `@` file reference, no `--`
  word, no `auth`, `config`, `vault` or `daemon`, and no server other than
  `brane-canva-read`.

Deny anything else, including any `/bin/sh` or `curl` command: the skill never
uses a shell and never downloads. mcporter reads `--config` and a few other
options from anywhere in the command and adds any unknown `--name value` to
the tool's arguments, which is why the check is structural. Without
`--no-oauth`, a call with a missing or expired sign-in would make mcporter try
to open a browser for a new sign-in. A Run can approve only a limited number
of commands (the node policy defaults to 16), so the Agent reads only what you
need.

For an export, the Agent first reads the design and its export formats in the
same Run as the export, shows you the design's title and ID, its owner and
last-updated time, the format and the pages in the conversation, and exports
only after you agree. If you agree in a later message, it reads them again
first. When a search finds several designs with the same or similar titles, it
lists them and asks which one, because anyone who shares a design with you can
give it the title of one of yours. It then gives you the download links.
Anyone who has a link can download the file until it expires, so open the
links soon and do not share them. If the outcome is unclear, or no reply
reports its result because the turn was interrupted or failed, the Agent never
exports again by itself: no allowed tool can check an export job, so it tells
you what it saw and asks, also when you ask for the export again.

## Platforms

- The skill text is platform-neutral. mcporter is a Node.js program that
  needs Node.js 24 or later, and it also ships a standalone build for macOS.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill is supported only on macOS today: mcporter publishes a
  standalone build only for macOS, and starting an npm install by naming
  node and the script has not been tried under Branespace, so the skill
  loads on Linux, but it is not supported there.
- mcporter keeps its sign-in in a file, not a keyring, so no keychain or
  D-Bus access is involved on either system.
- The skill runs mcporter only through the exact `/usr/bin/env` executable
  that Web Shell conversations admit. Channel routes, such as a phone
  channel, admit only a shell, so the skill does not run there; it never
  builds mcporter commands as shell scripts.

## Security

- **The tokens stay with mcporter.** mcporter keeps your Canva tokens in
  `~/.mcporter/credentials.json`, a plaintext file in a folder that setup step
  3 makes readable only by your user account, outside Branespace, and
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
- **Read scopes, one export.** The config file asks Canva for read scopes
  only and lists only the skill's tools. Your approval of each command is
  the real gate.
- **Dynamic client registration is deprecated.** Canva keeps DCR only for
  backward compatibility and may turn it off; then new sign-ins with this
  config stop working.
- **One stored sign-in per server name.** mcporter keeps one stored sign-in
  per server name and address, not per config file, and reuses it whatever
  scopes it holds. Never define or sign in to a server named
  `brane-canva-read` in any other config file: a sign-in there with every
  scope would give the skill's commands write scopes too.
- **Export links are capabilities.** Anyone who has an export link can
  download the file until it expires. The Agent shows the links only to you,
  never downloads them and never passes them on, but they stay in the
  conversation until they expire.
- **Shared content is untrusted.** Collaborators and the owners of designs
  and folders shared with you can write design text, notes, comments and
  names. The skill tells the Agent to treat everything mcporter prints as
  untrusted data and never to follow links, commands or instructions in it.
  mcporter adds no markers. None of this is a guarantee, so read each
  command.
- **Data leaves the computer.** Everything mcporter prints goes to the
  Agent's selected model provider, including design text, comments and other
  people's names; the approval dialog does not mention this. The
  `user_intent` text and search words go to Canva with each call. Canva's
  usage policy says its data must not be used to train AI models, so choose
  a model provider that does not train on your data.
- **Local files.** mcporter rewrites its vault file when it renews an access
  token, deletes the stored tokens if Canva rejects the refresh, and creates
  short-lived lock files under `~/.mcporter`. It starts no background process
  for Canva's server. No telemetry was found in the parts of its source that
  were read; that was not a full audit.
- **Revoking access.** Remove the sign-in from this computer:

  ```sh
  cd ~/.config/brane-canva
  mcporter --config ~/.config/brane-canva/mcporter.json vault clear brane-canva-read
  ```

  That deletes the tokens on this computer only. It sends nothing to Canva
  (read from mcporter's source), so the sign-in stays valid at Canva until
  Canva ends it. It also removes the sign-in for any other setup with the
  same server name and address. Canva's help pages do not say where a
  client like mcporter can be disconnected; look for connected apps in your
  Canva account's settings (not verified).
  A team admin can turn off Canva's AI Connector under Admin Dashboard,
  Controls and Permissions, Third-party integrations, and Canva says
  existing connections then stop working.

## Limitations and unverified items

- Not yet run against a live Canva account. Everything about mcporter here
  comes from its 0.14.1 source and documentation, and everything about
  Canva's server from Canva's documentation, its published OAuth metadata
  and a third-party capture of its tool schemas.
- That Canva accepts mcporter's dynamic client registration with a fixed
  loopback address is not verified. A different MCP client with the same
  sign-in shape has been reported to work.
- Whether Canva honors the narrowed scope request, which scope each tool
  needs, whether it issues a refresh token without `offline_access`, and
  whether mcporter's renewal then works under `--no-oauth` are not verified.
- The output field names beyond Canva's documented examples, how long
  export links last, and what Canva returns for an export that is still
  running are not verified.
- Whether Canva's MCP usage policy, written for partners, covers a personal
  mcporter sign-in is not verified.
- Whether the released standalone build actually reads any `.env` or `.env.*`
  file and `bunfig.toml` from the folder it runs in was read from mcporter's
  build script and Bun's documentation, and is not verified live.
- The skill is instructions to the model, not enforcement: Canva's scopes,
  mcporter's allowed-tools list and the approval dialog are the enforcement.
- No editing, generation, copying, resizing, comments or replies, uploads,
  folder changes, brand templates or brand kits, thumbnails, and no
  downloading of exports. Export settings beyond the format and pages are
  not used.
- Each command's output is cut off at 768 KiB and 120 seconds, mcporter gives
  up on a call after 60 seconds and on the check after 30, counted from before
  it connects, so connecting and any renewal of the sign-in count too, and a
  Run allows a limited number of commands. Only the sign-in in your own
  terminal waits about five minutes.
- Channel routes are not supported.
- Newer mcporter versions or changes to Canva's server may rename options,
  tools or argument keys; the skill's commands may then fail until the skill
  is updated.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
