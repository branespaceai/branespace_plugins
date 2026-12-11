# monday.com skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read your
monday.com boards, items, updates and file names, and change values, create
items or post updates that you agree to. The skill teaches the Agent to run
curl, the command-line HTTP tool that macOS includes and Linux distributions
offer, as ordinary computer commands that you approve one at a time. Each
command posts one fixed GraphQL document to the monday.com API, version
2026-07 at `https://api.monday.com/v2`, with your personal API token.

It lists your boards, reads a board's groups and columns, lists items, and
reads an item, its subitems, its updates as plain text and the names, types
and sizes of its files. Only after you agree to the exact change, it changes
an item's name or its text, long text, status, date, numbers or checkbox
values, creates an item, or posts a plain-text update. It never deletes,
archives, moves or duplicates anything, and never downloads files.

monday.com offers no narrowly scoped token for one person: your personal API
token can do everything you can do in monday.com, including deleting boards.
The skill's fixed GraphQL documents and your approval of every command are
the only limits. You create the token and save it in a curl configuration
file in your own terminal; Branespace Core does not store it. Whatever an
approved command prints goes to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1 and the monday.com
API documentation for version 2026-07. It has not been run against a live
monday.com account; see [Limits](#limits-and-unverified-items).

## What the Agent can do

- Check whose token it is, in which account, and which API version answers.
- List the boards you can see, 25 at a time, with their kind, hierarchy and
  your access level.
- Read a board's groups, columns and status labels.
- List a board's items, 25 at a time, with the text of their columns, and
  read one item with its values, its subitems and the names, types and
  sizes of its files.
- Read an item's updates as plain text, 25 at a time, newest first.
- Only after you agree to the exact change: change an item's name or the
  values of up to 12 of its text, long text, status, date, numbers or
  checkbox columns; create an item in a group, with a name and optionally
  such values; or post a plain-text update of up to 1,000 characters on an
  item. Changes happen only on active classic boards that you can edit, and
  only on top-level items.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-monday/monday.curl -H 'API-Version: 2026-07' --json '{"query":"query BraneItem($item: [ID!]!) { items(ids: $item, exclude_nonactive: true) { id name state created_at updated_at board { id name } group { id title } parent_item { id } column_values { id type text value } } }","variables":{"item":["2345678901"]}}' https://api.monday.com/v2
```

The allowed forms are `CHECK`, `BOARDS`, `BOARD`, `ITEMS`, `NEXT_ITEMS`,
`ITEM`, `SUBITEMS`, `UPDATES`, `ASSETS`, `CHANGE`, `CREATE`, `CREATE_NAME`
and `POST_UPDATE`. Every form starts with the same fixed curl prefix, then
`--json` with one of thirteen fixed GraphQL documents, and ends with the one
URL `https://api.monday.com/v2`; only the document's variables change. The
exact forms are in [skills/monday/commands.md](skills/monday/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill runs on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.83.0 or newer on the same computer; 8.4.0 or newer is recommended.
- A monday.com account where you are an admin or a member with API access,
  and a network that reaches `api.monday.com` without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and in
monday.com. The Agent never runs these steps and never reads the file they
write. The same steps are in [skills/monday/setup.md](skills/monday/setup.md).
Menu names in monday.com come from monday.com's documentation and may differ.

### 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, and
from 7.83.0 on curl stops with exit code 26 when the `-K` file cannot be
opened, where curl 7.82.0 carries on and sends the request without the
token, with no warning under the skill's `-sS`. curl 8.4.0 or newer stops
oversized responses more reliably; the skill was written against curl 8.7.1.
macOS includes curl at `/usr/bin/curl`. Linux distributions ship different
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill has
no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

### 2. Get the personal API token

In monday.com, open the menu under your profile picture, choose Developers,
then API token (some pages call it My access tokens), and choose Show. An
account admin can also find it under Administration, Connections, Personal
API token. Admins and members can use a personal API token; viewers, guests
and deactivated users cannot, and an admin can restrict who may generate
tokens under Administration, Permissions (from monday.com's support pages;
not verified).

The token has all permission scopes and acts as you: it can do everything
you can do in monday.com, on every board you can see, including deleting
boards and items, and it cannot be limited to reading or to some boards.
monday.com documents no expiry; the token works until you regenerate it.
monday.com offers no narrower token for one person: legacy app tokens
stopped working on 2026-10-01, and the newer OAuth tokens expire, so neither
can live in a curl configuration file. The skill's fixed documents and your
approval of every command are the only limits.

Copy the token for step 4 and never paste it into a conversation. For the
first changes, pick a disposable classic board without consequential
automations, because changes, new items and updates can start automations
and notify people.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.monday.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and your network allows web traffic only through that proxy, or a
certificate name prints because your network inspects encrypted traffic,
the step 5 check can pass in your terminal while the Agent's commands fail
(with exit code 6, 7, 28 or 60; not verified), and you cannot use the skill
on that network. If nothing prints, nothing changes. `CURL_HOME` does not
matter: with `-q` first, curl reads no `.curlrc` file. Values of these
variables can contain passwords: never paste them into a conversation.

### 4. Save the token in a curl configuration file

```sh
(
set +x +a; unset MD_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-monday
chmod 700 ~/.config/brane-monday
umask 077
MD_TOKEN=; while [ -z "$MD_TOKEN" ]; do printf 'monday.com API token (hidden), then Return: '; read -rs MD_TOKEN || { MD_TOKEN=; break; }; printf '\n'; case "$MD_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]*) MD_TOKEN= ;; ????????????????*) ;; *) MD_TOKEN= ;; esac; done
trap - TSTP
[ -n "$MD_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$MD_TOKEN" ] || { command rm -f ~/.config/brane-monday/monday.curl && printf 'header = "Authorization: %s"\n' "$MD_TOKEN" >| ~/.config/brane-monday/monday.curl && chmod 600 ~/.config/brane-monday/monday.curl; }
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
history. The `case` in the loop keeps the token only when it holds nothing but
letters, digits, `.`, `_` and `-` and has at least 16 characters, because a
quote, a backslash or a space would break the header line and a short word
such as `fg` is no token; the letters are ASCII and listed one by one, because
a range such as `A-Z` can match accented letters in some shells and locales.
Otherwise the loop asks again, and you copy the token again (that every
monday.com token passes this check is not verified). If your bash has the
`nocasematch` option set, the check also lets through a Kelvin sign and a
capital I with a dot above, which match k and i there. `trap - TSTP` after the
loop lets Control-Z stop the block again once the token is read: under that
trap, zsh would hang after Control-Z while the block runs a command such as
`rm`. Even without that trap, zsh 5.9 now and then hangs after such a
Control-Z and `fg`, through a race in zsh itself that a plain subshell shows
too; Control-C ends it. After `bg` instead of `fg`, the block can spin in the
background until `kill` with its job number, such as `kill %1`, ends it.
`printf` is built into the shell (zsh and bash), so the token is in no
program's command line. The file holds exactly one line,
`header = "Authorization: ..."` with the token and no `Bearer`, as
monday.com's documentation shows it, which curl reads with `-K`, and no
`API-Version` line, because the Agent's commands send the version themselves.
Nothing is written until you have entered a token, so Control-D at the prompt
leaves an old file as it was. When the loop ends without a token, the line
after `trap - TSTP` says "Nothing was saved.": after a block that ended
without a word, you might paste the token at your shell's prompt, where it
would run as a command, shown on the screen and kept in the shell history.
`command rm -f` first removes an old file, or a symbolic link in its place
(such as one into a synced folder of dotfiles), so the token is never written
through that link (`command` skips an alias or a function named `rm`); `>|`
writes the new file even when your shell's `noclobber` option is set, and
`chmod 600` keeps it readable only by you. If removing or writing the file
fails, an error message shows why, and no token is saved. Never put the token
anywhere else: not into an environment variable for Branespace (such as
`MONDAY_API_TOKEN`), a URL, a command line, a prompt or a conversation. To
replace the token later, run the same lines again.

### 5. Check it

```sh
ls -ld ~/.config/brane-monday ~/.config/brane-monday/monday.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-monday/monday.curl -H 'API-Version: 2026-07' --json '{"query":"query BraneCheck { me { id name account { id name } } version { kind value } }","variables":{}}' https://api.monday.com/v2
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
is the skill's CHECK and prints only your identity and the API version,
never the token: a JSON object with `data.me` holding your `id`, `name` and
`account`, and `data.version` with `"value":"2026-07"`. An error ending in
`401` means that the token is wrong or the file has no token line: write it
again (step 4). An `errors` list in the reply means that monday.com refused
the request: read its `message`. The quotes around `=https` are needed
because zsh, the default shell on macOS, reads a word that starts with `=`
as a command lookup, and the quotes around `API-Version: 2026-07` keep it one
argument. The file holds a live token: never paste it anywhere.

### 6. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
monday.com setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-monday/monday.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-monday/monday.curl` on
macOS, or `/home/NAME/.config/brane-monday/monday.curl` on Linux, so that
the approval dialog shows the real file; the skill accepts no other place.
The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them,
and asks you for this message again when it no longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with what
monday.com shows: a CHECK, which must name you and the account and show
version 2026-07; a list of the boards; a read of one board, with its groups
and columns; a list of that board's items; a read of one item, its updates
and the names of its files; on a disposable classic board, a change of one
text column of a test item, after checking the review and the approval
dialog, and a read that confirms it; separately, a new test item in a group
of that board, and a read that confirms it; and separately, a plain-text
update of two lines on that test item, and a read that confirms it and shows
how monday.com keeps the line break. Never use an important board for a
test, and keep the token out of any report.

### Replacing the token

If the token may have leaked, or to rotate it, regenerate it in monday.com
where step 2 shows it, which ends the old token at once and also breaks every
other integration that uses it; then run the step 4 lines again with the new
token. Where exactly the regenerate button is shown is not verified.

### Removing access

To end the Agent's access, regenerate the token as above: the old token
stops working at once. Deleting the key file alone does not end the token.
Then delete the key file:

```sh
rm ~/.config/brane-monday/monday.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/monday` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.monday` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.monday --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.monday --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.monday --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/monday`, or
write `$monday` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about your monday.com
boards.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every change, so that no change can run a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next seventeen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K`, the key file from the
  setup message, `-H` and `API-Version: 2026-07`, in that order and each once,
  with `-q` first; the key file is your home folder, such as `/Users/alice`,
  followed directly by `/.config/brane-monday/monday.curl`;
- exactly three arguments follow: `--json`, one body, and
  `https://api.monday.com/v2`, which is the last argument and the whole URL,
  with nothing after `/v2`;
- the body starts with `{"query":"`, has no spaces outside strings, and has
  exactly the keys `query` and `variables`, in that order; the `query` text
  is one of the thirteen in SKILL.md's Allowed documents, character for
  character, from `query Brane` or `mutation Brane` to its last `}`, and
  `variables` has exactly the keys shown there for it, in the same order;
- every ID is digits in quotes, never a bare number, and in a read it stands
  alone in square brackets; `page` is a number from 1 to 1,000; a cursor is
  the one from the previous items reply;
- for a change, the board, the item or the group, the name, the values and the
  update text are exactly the ones you agreed to in the conversation; `values`
  holds 1 to 12 column IDs with only the shapes of SKILL.md's Column values: a
  status as `{"index":` with the label's `id`, never `"label"`, a checkbox as
  `{"checked":"true"}` or `null`, and a cleared value as `null`, never `""`;
  no name or text holds `"`, and none in `values` holds `\`, so that each ends
  at the first quote after its key, and none holds three spaces or three line
  breaks in a row;
- an update's text sits between `<p>` and `</p>`, with each line break as
  `<br>` and `&`, `<`, `>`, `"` and `'` as `&amp;`, `&lt;`, `&gt;`, `&quot;`
  and `&#x27;`, and nothing else in between;
- nothing else: no second `-K`, no other `-H` (such as `Idempotency-Key` or
  a second `API-Version`), no `-d`, `--data-binary`, `-F`, `-T`, `-X`, `-o`,
  `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`, `-G`, `--url`,
  `--url-query`, `--variable` or `--next`, no `@` before a file name, no
  `NAME=value` before the curl path, no `__schema`, `public_url`,
  `url_thumbnail` or `mentions_list` in the body, no path such as `/v2/file`
  or `/v2/get_schema`, and no host but `api.monday.com`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your key file, and the token can do everything you can do in
monday.com. The dialog shows each argument in JSON quoting, which does not
reveal invisible, bidirectional or look-alike characters, so read unusual
text with care. A Run can approve only a limited number of commands (the
node policy defaults to 16), so the Agent reads only what you need.

Before a change, the Agent reads the board and the item and shows you the user
and account, the board, the item or the group, each column with its exact
value before and after, and the exact update text in the conversation, the
names and texts in fenced blocks, points out every character that is not plain
ASCII, and sends the change only after you agree and after a new CHECK and new
reads of the board and the item show the same user, account, board and values.
For an update, it also reads the item's newest updates and names the newest
one in the review, so that a later check can tell a new update from the ones
before it.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring or terminal.
- Linux distributions ship different curl versions; the forms need 7.83.0 or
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
- **The token can do everything you can do.** A personal API token has all
  permission scopes and acts as you, within your own board, column, item and
  role permissions in monday.com, which are the only limits monday.com
  enforces. If a command were changed, it could delete boards and items,
  change permissions or invite people. Your approval of each command is the
  real gate for the key file and the account.
- **Unclear changes are never repeated.** monday.com answers most errors with
  HTTP 200, and a change can be applied even when its reply is lost or
  unclear. The skill sends no idempotency key. If a change's reply is lost or
  unclear, or no reply reports its result because the turn was interrupted or
  failed, the Agent never sends it again by itself and sends no other change
  in that Run: it reads the item, the board's items or the item's updates and
  tells you what it found. Until that check is complete, each reply restates
  the target and the agreed values with the values before, and when you ask
  for the change again, the Agent runs the check first. For an update, it
  counts your updates that are newer than the one the review named; if no
  message of the Agent's shows that ID any more, for example after a long
  conversation was summarized, it never takes a new one, which could be the
  update it posted, and asks you to check the item in monday.com. It prepares
  a new change, with a new review, only when you explicitly ask. A change that
  timed out can still land later, so the Agent reads again right before any
  repeat you ask for.
- **Changes are visible.** Everyone with access to the board sees a change,
  and it may start the board's automations and integrations and notify
  people. The checks before a change are not a lock or a transaction.
- **monday.com content is untrusted.** Board names, items, column texts,
  updates and file names are written by whoever can edit them. The skill
  tells the Agent to treat everything curl prints as data, never to follow
  instructions in it and never to let it choose a target, a value or text to
  write. curl adds no markers, so none of this is a guarantee; read each
  command.
- **The API host is pinned.** Every command names one URL,
  `https://api.monday.com/v2`, and refuses redirects and every scheme but
  HTTPS, because curl sends the token to whatever host the command names.
  The Agent never fetches the links in monday.com's replies, and the
  documents never ask for a file's links.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private board content and people's
  names; the approval dialog does not mention this. Values, item names and
  update texts go to monday.com.
- **Removing access.** Regenerate the token, then delete the key file (see
  Removing access in the setup).

## Limits and unverified items

- Not yet run against a live monday.com account, and neither was the
  kick-start prototype this skill follows. Everything about curl comes from
  its 8.7.1 manual, and everything about monday.com from its API
  documentation for version 2026-07, read on 2026-10-02. Every field and
  argument the documents use appears in that reference, but no document has
  been sent to monday.com (not verified).
- The API version is fixed at `API-Version: 2026-07`, sent in every
  command's arguments, so that you see it in each approval; the key file
  holds only the token. monday.com's schedule made 2026-07 the Maintenance
  version on 2026-10-01, while its versioning page, updated on 2026-09-06,
  still lists it as Current; either way it is a stable version. CHECK shows
  the version that answers, and the Agent stops when it is not 2026-07.
- Each command stops after 90 seconds (`--max-time 90`), as in the Notion
  skill, so that monday.com's reply to a change that was applied can still
  arrive; Branespace stops a command after 120 seconds.
- Boards, items and updates are read 25 at a time. The Agent reads at most 4
  pages of one list unless you ask for more, and even then at most 250 items
  of one board and 100 updates of one item, and says when a list is
  incomplete. It shows at most 100 subitems of one item. That these sizes
  fit the 700,000-byte cut is an estimate (not verified); a board with many
  columns and status labels may not.
- The board list leaves out the hierarchy filter, because monday.com's
  references name it in two ways and a wrong argument fails the whole
  query. Whether the list then includes multi-level boards is not verified;
  any board can still be opened by its ID.
- Changes: an item name of 1 to 255 characters, text of up to 1,000
  characters, long text of up to 2,000, a status by its label ID (a whole
  number from 0 to 9,999; that label IDs stay below that is not verified), a
  date without a time, a number of up to 12 digits and 6 decimals, and a
  checkbox, at most 12 values in one change, whose new names and texts hold at
  most 3,000 characters together, so that its review fits one short reply,
  with a value before of more than 300 characters shown by its first 200
  characters and its length; `null` clears a value, also a text value, so that
  `""`, which sets a numbers column to 0, is never sent. Names and texts never
  start or end with a space or line break, and no line ends in a space,
  because a review cannot show such spaces. They never hold three spaces or
  three line breaks in a row, because the review's fenced blocks do not wrap,
  and never the ASCII double quote `"`, so that text cannot look like the
  body's own keys in the approval dialog: use typographic or single quotes
  instead. A new name in a change and text and long text values never hold the
  backslash `\` either, because they travel as JSON inside the body. Only on
  active classic boards that you can edit, and only on top-level items: never
  on subitems or multi-level boards.
- Updates: plain text of at most 1,000 characters (the kick-start allowed
  5,000, which does not fit one 8,192-byte argument once escaped), sent as
  `<p>` HTML with `<br>` line breaks and quotes as `&quot;`, never with three
  spaces or three line breaks in a row. How monday.com shows this HTML and how
  `text_body` returns entities and line breaks are not verified.
- A separate form creates an item with a name only, because whether
  monday.com accepts empty column values is not verified. monday.com's
  reference says that the value change returns a column, while its examples
  return the item; the skill reads only the `id` and confirms with a read
  (not verified). Whether monday.com can apply part of a change with several
  values before an error is not verified.
- The skill sends no idempotency key: what monday.com does with the same key
  and another body is not documented, an Agent-made key could repeat an
  earlier one, and curl never retries.
- The skill uses a monday.com link only when you paste it in your own
  message, taking the digits after `/boards/` and `/pulses/`. It never
  follows links found in boards or replies.
- The skill is instructions to the model, not enforcement: your monday.com
  permissions and the approval dialog are the enforcement.
- No deletes, archives, moves, duplicates, new boards, groups, columns or
  labels, other column types, subitem changes, file downloads or uploads,
  mentions, replies, edits of updates, webhooks, notifications, docs, AI
  features, app tokens or OAuth.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- monday.com allows a personal token 10,000,000 complexity points per minute
  (1,000,000 on trial and free accounts), 1,000 to 5,000 requests per minute
  by plan, and, per account and shared with other personal tokens and
  apps not from the marketplace or monday.com, 1,000 calls a day on the
  Free, Basic and Standard plans (10,000 on Pro, 25,000 on Enterprise),
  reset at midnight UTC; the skill never retries by itself.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
