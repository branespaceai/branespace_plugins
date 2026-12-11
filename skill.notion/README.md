# Notion skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read the Notion
pages and databases you share with a Notion internal connection, and add a
note or a child page that you agree to. The skill teaches the Agent to run
curl, the command-line HTTP tool that macOS includes and Linux distributions
offer, as ordinary computer commands that you approve one at a time. Each
command calls the Notion API, version 2026-03-11 at
`https://api.notion.com/v1/`, with the token of the internal connection.

It finds pages and data sources by title, reads pages, their content as
Markdown, blocks, databases, data sources, rows and long property values.
Only after you agree to the exact text, it appends one note paragraph at the
end of a page or creates one child page with a title and one paragraph. It
never updates, moves, trashes or deletes anything, and never comments,
uploads files or lists users.

You create the internal connection, share pages with it and save its token
in a curl configuration file in your own terminal; Branespace Core does not
store it. Give the connection Read content, plus Insert content only if you
want the inserts, and never Update content: Notion itself then refuses any
edit. Whatever an approved command prints goes to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1 and the Notion API
documentation for version 2026-03-11. It has not been run against a live
Notion workspace; see [Limits](#limits-and-unverified-items).

## What the Agent can do

- Check which connection and workspace the token belongs to.
- Search the pages or data sources shared with the connection by title, 20
  results at a time.
- Read a page's properties, its content as Markdown, single blocks and the
  children of a page or block, 50 at a time.
- Read a database, the schema of one of its data sources, and its rows, 20
  at a time, newest edit first, optionally only rows whose title contains a
  text; and read every value of a long property, 50 at a time.
- Only after you agree to the exact text: append one note paragraph of up
  to 3,000 characters at the end of a page, or create one child page with a
  title of up to 200 characters and one such paragraph under a page. Each
  insert ends with a visible marker, such as
  `[branespace-notion:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]`, so that the Agent
  can find it again.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-notion/notion.curl -H 'Notion-Version: 2026-03-11' https://api.notion.com/v1/pages/59833787-2cf9-4fdf-8782-e53db20768a5/markdown
```

The allowed forms are `whoami`, `search`, `read page`, `read markdown`,
`read database`, `read data source`, `read block`, `read children`,
`read property`, `query rows`, `append note` and `create child page`. Every
form starts with the same fixed curl prefix and ends with one URL at
`https://api.notion.com/v1/`; the forms that send a body use one of four
fixed bodies. The exact forms are in
[skills/notion/commands.md](skills/notion/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill runs on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.87.0 or newer on the same computer; 8.4.0 or newer is recommended.
- A Notion workspace where you are a Workspace Owner, or where one creates
  the connection for you, and a network that reaches `api.notion.com`
  without a proxy.

## Setup

Do every step in this section yourself, in your own terminal, in Notion and
in its Developer portal. The Agent never runs these steps and never reads
the file they write. The same steps are in
[skills/notion/setup.md](skills/notion/setup.md). Menu names in Notion and
its Developer portal come from Notion's documentation and may differ.

### 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
and like every curl from 7.83.0 on it stops with exit code 26 when the `-K`
file cannot be opened, where curl 7.82.0 carries on and sends the request
without the token, with no warning under the skill's `-sS`. curl 8.4.0 or
newer stops oversized responses more reliably; the skill was written against
curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux distributions ship
different versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the
skill has no other form for it. Core's computer resource runs on macOS, Linux
and Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this skill
uses, so the skill cannot run there.

### 2. Create an internal connection

Only a Workspace Owner can create an internal connection. In Notion's
Developer portal, under Build, Internal connections, choose Create a new
connection, name it, for example `Branespace`, and pick the workspace. On
the connection's Configuration tab:

- turn on Read content;
- turn on Insert content only if the Agent should append notes and create
  child pages; without it the connection only reads and Notion refuses every
  insert, which is the safer choice;
- leave Update content off, so that Notion refuses every edit, move or trash
  of existing content;
- leave Read comments and Insert comments off, and set user information to
  No user information;
- copy the token, which starts with `ntn_` (older tokens start with
  `secret_`), for step 5, and never paste it into a conversation.

Where exactly the portal shows the capability settings is not verified.

A personal access token is no substitute: it acts as the user who made it,
with read, create and update rights on everything that user can reach, and
it cannot be limited to reading. The skill stops when the check in step 6
shows a person instead of a bot.

### 3. Share one page with it

A new connection can see no page. Share one dedicated page with it, for
example a page named `Branespace` that holds the pages the Agent may read:
in Notion, through the page's `...` menu, Connections, Add connection and
the connection's name, or in the Developer portal, on the connection's
Content access tab, with Edit access. Sharing a page also shares all its
child pages, so share as little as possible and never the whole workspace. A
database whose relations point to other data sources needs those shared too,
or the relation properties are left out. Newly shared pages can take a while
to appear in search.

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.notion.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and your network allows web traffic only through that proxy, or a
certificate name prints because your network inspects encrypted traffic,
the step 6 check can pass in your terminal while the Agent's commands fail
(with exit code 6, 7, 28 or 60; not verified), and you cannot use the skill
on that network. If nothing prints, nothing changes. `CURL_HOME` does not
matter: with `-q` first, curl reads no `.curlrc` file. Values of these
variables can contain passwords: never paste them into a conversation.

### 5. Save the token in a curl configuration file

```sh
(
set +x +a; unset NT_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-notion
chmod 700 ~/.config/brane-notion
umask 077
NT_TOKEN=; while [ -z "$NT_TOKEN" ]; do printf 'Notion token (hidden), then Return: '; read -rs NT_TOKEN || { NT_TOKEN=; break; }; printf '\n'; case "$NT_TOKEN" in *[[:space:][:cntrl:]\'\"\(\)\;\$\|\&\<\>\\\`]*) NT_TOKEN= ;; ????????????????*) ;; *) NT_TOKEN= ;; esac; done
trap - TSTP
[ -n "$NT_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$NT_TOKEN" ] || { command rm -f ~/.config/brane-notion/notion.curl && printf 'header = "Authorization: Bearer %s"\n' "$NT_TOKEN" >| ~/.config/brane-notion/notion.curl && chmod 600 ~/.config/brane-notion/notion.curl; }
)
```

The block is for bash and zsh: in ksh, `read -rs` would show the token and
save it in the shell history. Paste the whole block and press Return. When it
asks for the token, paste the token and press Return; nothing is shown. Never
paste the token before the block asks for it. At the prompt, Control-Z does
nothing, and Control-C cancels without saving anything. If the block prints
"Nothing was saved.", it has ended without a token, as after Control-D or once
a bash that sets `TMOUT` has waited that many seconds. Run it again before you
paste the token. If bash's `TMOUT` ended the wait after you had pasted the
token but before you pressed Return, the token is now on your shell's command
line, shown: press Control-C, not Return, to drop it (Control-U would keep it
in the shell's kill ring, from which Control-Y brings it back), then paste the
block again. `(` and `)` make the shell read every line before it runs any of
them, so `read -rs` waits for the token even in a shell that runs pasted lines
one at a time, such as macOS's bash 3.2; without them, `read` would take the
next pasted line as the token, and the token pasted afterwards would run as a
command, shown on the screen and kept in the shell history. They also make the
block a subshell, so the token and `umask 077` end with it, even if you press
Control-C at the prompt. In its first line, `set +x +a` keeps a shell that
traces its commands from showing the token and one that exports every variable
from handing it to `rm` and `chmod`, and `unset` drops any variable of the
same name, for this block only. Its second line,
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
the block and makes it ignore Control-Z: stopped at the prompt and resumed
with `fg`, it would show the token as you paste it. With job control on, as
zsh leaves it in the block when its `POSIX_JOBS` option is set, zsh would
refuse that trap and end the block before it asks. In macOS's bash 3.2 the
trap has no effect once your shell has run any `trap` naming TSTP, a known
limit: there Control-Z still stops the block, and after `fg` the token shows
as you paste it. `trap - DEBUG` drops a DEBUG trap that the block would
inherit from a bash with `functrace` or `extdebug` (bash-preexec can set
them): in bash 5.1 and 5.2, such a trap gives the terminal back to your shell
after `mkdir` and `chmod`, so the block would still ask but stop in
`read -rs`, and the token you paste would go to your shell. `ulimit -c 0`
turns off core files for the block and the commands it runs: with them on in
your shell, Control-\ while the block runs a command after the read would
leave a core file holding the token. The loop around `read -rs` asks again
after an empty line: zsh, the default shell on macOS, waits for Return after a
paste, while bash 3.2 may already be running the block, so that Return does no
harm. It also asks again after anything that cannot be the token, such as `fg`
typed after Control-Z or a line of the block pasted a second time, which would
otherwise be saved, and the token you paste next would run as a command, shown
on the screen and kept in the shell history; Control-D on an empty line ends
it without a token. `umask 077` makes the file that the block writes readable
only by you. `read -rs` keeps the token off the screen and out of the shell
history. The `case` in the loop refuses a value with a space, a tab, a quote,
a parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a backslash or a backtick,
characters of shell commands that would also break the header line, or with
fewer than 16 characters, and the loop asks again; the token's format is not
checked (that every Notion token passes this check is not verified). It also
refuses a value with a control character, such as the Escape that an arrow key
sends at the hidden prompt. `trap - TSTP` after the loop lets Control-Z stop
the block again once the token is read: under that trap, zsh would hang after
Control-Z while the block runs a command such as `rm`. Even without that trap,
zsh 5.9 now and then hangs after such a Control-Z and `fg`, through a race in
zsh itself that a plain subshell shows too; Control-C ends it. After `bg`
instead of `fg`, the block can spin in the background until `kill` with its
job number, such as `kill %1`, ends it. `printf` is built into the shell (zsh
and bash), so the token is in no program's command line. The file holds
exactly one line, `header = "Authorization: Bearer ntn_..."`, which curl reads
with `-K`, and no `Notion-Version` line, because the Agent's commands send the
version themselves. Nothing is written until you have entered a token, so
Control-D at the prompt leaves an old file as it was. When the loop ends
without a token, the line after `trap - TSTP` says "Nothing was saved.": after
a block that ended without a word, you might paste the token at your shell's
prompt, where it would run as a command, shown on the screen and kept in the
shell history. `command rm -f` first removes an old file, or a symbolic link
in its place (such as one into a synced folder of dotfiles), so the token is
never written through that link (`command` skips an alias or a function named
`rm`); `>|` writes the new file even when your shell's `noclobber` option is
set, and `chmod 600` keeps it readable only by you. If removing or writing the
file fails, an error message shows why, and no token is saved. Never put the
token anywhere else: not into an environment variable for Branespace (such as
`NOTION_API_KEY`), a URL, a command line, a prompt or a conversation. To
replace the token later, run the same lines again.

### 6. Check it

```sh
ls -ld ~/.config/brane-notion ~/.config/brane-notion/notion.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-notion/notion.curl -H 'Notion-Version: 2026-03-11' https://api.notion.com/v1/users/me
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints only the connection's identity, never the token: a JSON object with
`"type":"bot"`, a `bot.owner` with `"type":"workspace"`, and the
`workspace_name` you expect. A reply with `"type":"person"` means that the
token is a personal access token: delete the file and start again with step
2. An error ending in `401` means that the token is wrong or the file has no
token line: write it again (step 5). The quotes around `=https` are needed
because zsh, the default shell on macOS, reads a word that starts with `=`
as a command lookup, and the quotes around `Notion-Version: 2026-03-11` keep
it one argument. The file holds a live token: never paste it anywhere.

### 7. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
Notion setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-notion/notion.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-notion/notion.curl` on
macOS, or `/home/NAME/.config/brane-notion/notion.curl` on Linux, so that
the approval dialog shows the real file; the skill accepts no other place.
The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them, and
asks you for this message again when it no longer sees them.

### 8. First live use

The first time, ask the Agent for small steps and compare each with what
Notion shows: a whoami check, which must name the connection's bot and
workspace; a search for the dedicated page by its title; a read of that page
as Markdown; a read of a small test database below it, of one of its data
sources, and a query of its rows; with Insert content on, a note appended to
a disposable page below the dedicated page, after checking the review and
the approval dialog; and separately, a child page created under that
disposable page, and then a check of both inserts by reading, which must
find each marker once. Never use an important page for a test, and keep the
token out of any report.

### Replacing the token

If the token may have leaked, or to rotate it, the Workspace Owner refreshes
it on the connection's Configuration tab; then run the step 5 lines again
with the new token. Whether the old token stops working at once is not
verified.

### Removing access

To stop the Agent reading a page and its child pages, remove the connection
from that page, through the page's `...` menu and Connections. To end all
access, the Workspace Owner deletes the connection in the Developer portal,
or disconnects it under Settings, Connections (the exact menu items are not
verified). Requests with the token then fail, most likely with HTTP 401 (not
verified). Then delete the key file:

```sh
rm ~/.config/brane-notion/notion.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/notion` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.notion` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.notion --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.notion --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.notion --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/notion`, or
write `$notion` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about your Notion pages.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every insert, so that no insert can run a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next seventeen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K`, the key file from
  the setup message, `-H` and `Notion-Version: 2026-03-11`, in that order
  and each once, with `-q` first; the key file is your home folder, such as
  `/Users/alice`, followed directly by `/.config/brane-notion/notion.curl`;
- the last argument is the only URL; it starts with exactly
  `https://api.notion.com/v1/`, followed by `users/me`, `search`, `pages`,
  `pages/` and an ID alone, with `/markdown` or with `/properties/` and a
  property ID, `databases/`, `data_sources/` or `blocks/` and an ID,
  `blocks/` and an ID with `/children`, or `data_sources/` and an ID with
  `/query`, and that is the whole URL; an ID is 32 lower-case hexadecimal
  characters in groups of 8, 4, 4, 4 and 12 joined by hyphens; a property
  ID is 1 to 100 characters from letters, digits and `%-._~!*'()`, never
  `.` or `..`, encoded or not, and never with `/` or `%2F`; no part of the
  URL between slashes is `.` or `..`, because curl merges them with the
  parts before, so `pages/ID/properties/../../../users` would ask for the
  user list;
- between the prefix and the URL come only the options of one form: nothing
  for `users/me` or an ID alone or with `/markdown`; `--url-query` and
  `page_size=50`, then optionally `--url-query` and `start_cursor=` with a
  cursor from an earlier reply, for `/children` or `/properties/`; `--json`
  and one body for `search`, `/query` or `pages`; or `-X`, `PATCH`,
  `--json` and one body for `/children`, to append a note;
- every body starts with `{`, has no spaces outside strings and no three
  spaces or three `\n` in a row in a title or a paragraph, has no `"` inside
  the search text, the filter text, the title or the paragraph, so that each
  ends at the first `"` after its key, and is the body for its route in
  SKILL.md's Request bodies, with the same keys in the same order, each key
  once and no other key, except a search's optional `query` and a query's
  optional `filter` as the first key and an optional `start_cursor` as the
  last key of either. Only the values SKILL.md names may differ: the search
  text, `"page"` or `"data_source"`, the text of a query's title filter, the
  cursor, the target page's ID, the child page's title and the paragraph's
  text;
- every other value in a body is exactly as SKILL.md shows it: a search has
  `"sort":{"timestamp":"last_edited_time","direction":"descending"}` and
  `"page_size":20`, a query has the same sort in `sorts` and
  `"page_size":20`, a query's `filter` names only `"property":"title"` with
  `"title":{"contains":...}`, a note has `"position":{"type":"end"}`, and a
  note or a child page holds one paragraph whose items have only `type` and
  `text` with `content`;
- the paragraph is exactly the text you agreed to in the conversation,
  then a blank line (`\n\n`) and a marker, `[branespace-notion:` with 32
  lower-case hexadecimal characters and `]`, and the target page and the
  child page's title are the ones shown in the review;
- nothing else: no second `-K`, no other `-H`, no `-d`, `--data-binary`,
  `-F`, `-T`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`,
  `-x`, `-G`, `--url` or `--next`, no `@` before a file name, no `-X` other
  than `PATCH` on an append, no `icon`, `cover`, `template`, `link`,
  `annotations` or `mention` in a body, no `NAME=value` before the curl
  path, and no route under `/v1/comments`, `/v1/file_uploads`, `/v1/oauth`
  or `/admin`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your key file. The dialog shows each argument in JSON quoting,
which does not reveal invisible, bidirectional or look-alike characters, so
read unusual text with care. A Run can approve only a limited number of
commands (the node policy defaults to 16), so the Agent reads only what you
need.

Before an insert, the Agent reads the target page and shows you the bot and
workspace with their IDs, the page's title and ID, the child page's title
and the exact paragraph with its marker in the conversation, the texts in
fenced blocks, points out every character that is not plain ASCII, and sends
the insert only after you agree and after a new whoami check shows the same
bot and workspace.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring or terminal.
- Linux distributions ship different curl versions; the forms need 7.87.0 or
  newer, so Ubuntu 22.04's curl 7.81.0 is too old.
- Branespace runs curl without your terminal's proxy and certificate
  variables, so the skill does not work on a network that allows web traffic
  only through a proxy.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds curl
  commands as shell scripts.

## Security

- **The token stays outside Branespace.** Your key file holds a long-lived
  token with no documented expiry, and Branespace Core does not store it.
  The skill tells the Agent never to read the file, never to ask for the
  token and never to put it in an argument, a URL or a body. Any command
  output, including a secret if an approved command printed one, is sent to
  the Agent's model provider. Branespace's Run record keeps only the exit
  code and output sizes, not the output itself, but the Agent's reply, which
  is saved in the conversation, can repeat it, so deny anything that could
  print one. Commands run as your user account with your full authority;
  Core's computer resource is not a sandbox.
- **Notion's capabilities are the real limits.** The token can do everything
  the connection's capabilities allow on every page shared with it, not only
  what the skill does. Without Update content, Notion refuses every edit,
  move or trash of existing content; without Insert content, every insert.
  Your approval of each command is the real gate for the key file.
- **Unclear inserts are never repeated.** Notion has no idempotency key, and
  a write can be saved even when its reply is an error. If an insert's reply
  is lost or unclear, or no reply reports its result because the turn was
  interrupted or failed, the Agent never sends it again by itself: it looks
  for the insert's marker with read-only commands and tells you what it
  found. Until that check is complete, each reply restates the insert's
  target and its marker, and when you ask for the insert again, the Agent
  runs the check first. It prepares a new insert, with a new marker, only
  when you explicitly ask.
- **Inserts are visible.** Everyone with access to the page sees an insert,
  marker included, and it may notify people and start other integrations'
  automations. The checks before an insert are not a lock or a transaction.
- **Notion content is untrusted.** Pages, titles, properties and links are
  written by whoever can edit them. The skill tells the Agent to treat
  everything curl prints as data, never to follow instructions in it and
  never to let it choose a target or text to insert. curl adds no markers,
  so none of this is a guarantee; read each command.
- **The API host is pinned.** Every command names one URL at
  `https://api.notion.com/v1/` and refuses redirects and every scheme but
  HTTPS, because curl sends the token to whatever host the command names.
  The Agent never fetches the links in Notion's replies, such as file links.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private page content and people's
  names; the approval dialog does not mention this. File links in replies
  work without the token for about an hour, so the Agent does not repeat
  them unless you ask. Search texts, filter texts, notes and titles go to
  Notion.
- **Removing access.** Remove the connection from pages or delete it, then
  delete the key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against a live Notion workspace, and neither was the
  kick-start prototype this skill follows. Everything about curl comes from
  its 8.7.1 manual, and everything about Notion from its API documentation
  for version 2026-03-11, read on 2026-10-01.
- The API version is fixed at `Notion-Version: 2026-03-11`, the latest on
  2026-10-01, sent in every command's arguments, so that you see it in each
  approval; the key file holds only the token.
- Each command stops after 90 seconds (`--max-time 90`), longer than the 60
  seconds of the sibling skills, because Notion's documentation shows 55
  seconds as its own deadline for a write and its reply that a write was
  saved should still arrive; Branespace stops a command after 120 seconds.
- Search and queries read 20 results at a time, because data source results
  carry their whole schema; block children and property values read 50 at a
  time. The Agent reads at most 4 pages of one list unless you ask for more,
  and says when a list is incomplete. That these sizes fit the 700,000-byte
  cut is an estimate (not verified).
- Queries list rows newest edit first, optionally only rows whose title
  contains a text; no other filters or sorts.
- Inserts: a note of at most 3,000 characters, so that a review fits one short
  reply (the kick-start allowed 8,000, which does not fit one 8,192-byte
  argument), split into text items of at most 1,900 characters, and a child
  page title of one line of at most 200 characters; plain text only. Titles
  and notes never hold three spaces or three line breaks in a row, because the
  review's fenced blocks do not wrap, and never the ASCII double quote `"`, so
  that text cannot look like the body's own keys in the approval dialog: use
  typographic or single quotes instead. The Agent refuses a target with 200 or
  more immediate children, so that the check after an unclear insert can read
  every child in 4 reads; if it cannot, the outcome stays unknown.
- The title shape of a new child page follows Notion's guide and has not
  been sent to a live workspace (not verified). Whether Notion counts an
  emoji as two characters in its 2,000-character limit is not verified.
- Notion describes the page lock as one for its app, not the API; the skill
  refuses locked, archived and trashed pages itself, and whether Notion
  would refuse inserts into them is not verified.
- Whether a refreshed token ends the old one at once, and whether the
  Markdown escapes the marker's brackets, are not verified.
- The skill uses a Notion link only when you paste it in your own message,
  taking the 32-character ID at the end of its path. It ignores a database
  link's `?v=` view part; for a link with any other `?` or `#` part it asks
  you for the ID. It never follows links found in pages or replies.
- The skill is instructions to the model, not enforcement: Notion's
  capabilities and page sharing and the approval dialog are the enforcement.
- No edits, moves, trash, deletes, comments, file uploads or downloads, user
  lists, rows added to databases, schema or view changes, Markdown writes,
  meeting transcripts, Notion AI or agents, personal access tokens or public
  connections.
- curl 7.87.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Notion allows a connection 180 requests per minute (600 on Business and
  Enterprise plans), with a separate limit per workspace; the skill never
  retries by itself.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
