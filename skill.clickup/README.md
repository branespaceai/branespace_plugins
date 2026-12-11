# ClickUp skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read your ClickUp
Workspaces, Spaces, Folders, Lists, tasks and comments, and create a task or
post a comment that you agree to. The skill teaches the Agent to run curl,
the command-line HTTP tool that macOS includes and Linux distributions
offer, as ordinary computer commands that you approve one at a time. Each
command calls ClickUp's public API, version 2 at
`https://api.clickup.com/api/v2/`, with your personal API token.

It lists a Workspace's Spaces, Folders and Lists, reads a List with its
statuses, lists tasks, and reads a task with its subtasks and its comments.
Only after you agree to the exact text, it creates a task in a List or posts
a plain comment on a task. It never edits, moves, archives, deletes or
assigns anything, and never uploads or downloads files.

ClickUp offers no read-only or narrower token for one person: your personal
API token can do everything you can do in ClickUp, in every Workspace you
belong to, including deleting tasks, Lists and Spaces. The skill's fixed
requests and your approval of every command are the only limits. You create
the token and save it in a curl configuration file in your own terminal;
Branespace Core does not store it. Whatever an approved command prints goes
to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1 and ClickUp's API
version 2 reference. It has not been run against a live ClickUp account;
see [Limits](#limits-and-unverified-items).

## What the Agent can do

- Check whose token it is.
- List a Workspace's Spaces, a Space's Folders and Lists and a Folder's
  Lists, and read a Space, a Folder or a List with its statuses. Listing
  your Workspaces is possible too, but that reply also lists every member,
  so the Agent asks first and prefers the Workspace ID from your setup
  message.
- List a List's tasks or a Workspace's tasks, 100 at a time, optionally
  only a List's open tasks or only the tasks created in a time window.
- Read one task with its subtasks, and its comments, 25 at a time, newest
  first.
- Only after you agree to the exact text: create a task in a List, with a
  name of up to 200 characters, a starting status and a plain description
  of up to 1,500 characters, or post a plain comment of up to 1,500
  characters on a task. Each write ends with a visible marker, such as
  `[branespace-clickup:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]`, so that the Agent
  can find it again.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-clickup/clickup.curl 'https://api.clickup.com/api/v2/task/86b1x2y3z?include_subtasks=true'
```

The allowed forms are `USER`, `WORKSPACES`, `SPACES`, `SPACE`, `FOLDERS`,
`FOLDER`, `FOLDER_LISTS`, `FOLDERLESS_LISTS`, `LIST`, `LIST_TASKS`,
`LIST_OPEN_TASKS`, `LIST_TASKS_SINCE`, `LIST_TASKS_BETWEEN`,
`WORKSPACE_TASKS`, `WORKSPACE_TASKS_SINCE`, `WORKSPACE_TASKS_BETWEEN`,
`TASK`, `COMMENTS`, `OLDER_COMMENTS`, `CREATE_TASK` and `POST_COMMENT`.
Every form starts with the same fixed curl prefix and ends with one URL at
`https://api.clickup.com/api/v2/` whose path and query are fixed; only IDs,
a page number and times change. The two writes add one body with fixed
keys. The exact forms are in
[skills/clickup/commands.md](skills/clickup/commands.md).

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
- A ClickUp account that may use a personal API token, and a network that
  reaches `api.clickup.com` without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and in
ClickUp. The Agent never runs these steps and never reads the file they
write. The same steps are in
[skills/clickup/setup.md](skills/clickup/setup.md). Menu names in ClickUp
come from ClickUp's documentation and may differ.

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
commands, each approved on its own, not the `/usr/bin/env` commands this skill
uses, so the skill cannot run there.

### 2. Get the personal API token

In ClickUp, click your avatar in the upper-right corner, choose Settings,
then Apps in the sidebar, and under API Token choose Generate, or
Regenerate if a token exists, as ClickUp's developer documentation describes
it, and copy the token, which starts with `pk_`. Members, admins, guests
and limited members with full edit permission may use a personal API token
in a Workspace; other limited members may not, and on the Business Plus and
Enterprise plans an admin can turn the Personal API Tokens permission off
(from ClickUp's help center).

The token acts as you: it reaches every Workspace you created or joined,
with the same access you have in the browser, so it can do everything you
can do in ClickUp, including deleting tasks, Lists and Spaces, and it cannot
be limited to reading or to some Workspaces. Personal tokens never expire;
third-party guides say that the token works until you regenerate it (not
verified). ClickUp offers no narrower token for one person: there is no
read-only token, and an OAuth app needs a Workspace admin and a client secret
and has no scopes either. The skill's fixed requests and your approval of
every command are the only limits.

Copy the token for step 4 and never paste it into a conversation. For the
first writes, pick a disposable List without consequential automations,
because new tasks and comments notify people and can start automations.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.clickup.com` directly and check its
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
set +x +a; unset CU_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-clickup
chmod 700 ~/.config/brane-clickup
umask 077
CU_TOKEN=; while [ -z "$CU_TOKEN" ]; do printf 'ClickUp personal API token (hidden), then Return: '; read -rs CU_TOKEN || { CU_TOKEN=; break; }; printf '\n'; case "$CU_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_]*) CU_TOKEN= ;; pk_?*) ;; *) CU_TOKEN= ;; esac; done
trap - TSTP
[ -n "$CU_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$CU_TOKEN" ] || { command rm -f ~/.config/brane-clickup/clickup.curl && printf 'header = "Authorization: %s"\n' "$CU_TOKEN" >| ~/.config/brane-clickup/clickup.curl && chmod 600 ~/.config/brane-clickup/clickup.curl; }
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
letters, digits and `_` and starts with `pk_`, because a quote, a backslash or
a space would break the header line and any other kind of token would not
work; the letters are ASCII and listed one by one, because a range such as
`A-Z` can match accented letters in some shells and locales. Otherwise the
loop asks again, and you copy the token again (that every ClickUp token passes
this check is not verified). If your bash has the `nocasematch` option set,
the check also lets through `PK_`, a Kelvin sign and a capital I with a dot
above, which match `pk_`, k and i there. `trap - TSTP` after the loop lets
Control-Z stop the block again once the token is read: under that trap, zsh
would hang after Control-Z while the block runs a command such as `rm`. Even
without that trap, zsh 5.9 now and then hangs after such a Control-Z and `fg`,
through a race in zsh itself that a plain subshell shows too; Control-C ends
it. After `bg` instead of `fg`, the block can spin in the background until
`kill` with its job number, such as `kill %1`, ends it. `printf` is built into
the shell (zsh and bash), so the token is in no program's command line. The
file holds exactly one line, `header = "Authorization: pk_..."` with the token
and no `Bearer`, as ClickUp's documentation shows it, which curl reads with
`-K`. Nothing is written until you have entered a token, so Control-D at the
prompt leaves an old file as it was. When the loop ends without a token, the
line after `trap - TSTP` says "Nothing was saved.": after a block that ended
without a word, you might paste the token at your shell's prompt, where it
would run as a command, shown on the screen and kept in the shell history.
`command rm -f` first removes an old file, or a symbolic link in its place
(such as one into a synced folder of dotfiles), so the token is never written
through that link (`command` skips an alias or a function named `rm`); `>|`
writes the new file even when your shell's `noclobber` option is set, and
`chmod 600` keeps it readable only by you. If removing or writing the file
fails, an error message shows why, and no token is saved. Never put the token
anywhere else: not into an environment variable for Branespace (such as
`CLICKUP_API_TOKEN`), a URL, a command line, a prompt or a conversation. To
replace the token later, run the same lines again.

### 5. Check it

```sh
ls -ld ~/.config/brane-clickup ~/.config/brane-clickup/clickup.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-clickup/clickup.curl https://api.clickup.com/api/v2/user
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's USER read and prints only your account, never the token: a JSON
object with `user` holding your `id`, `username`, `email` and settings. An
error with an `ECODE` such as `OAUTH_019` means that ClickUp did not accept
the token: it is wrong or, by reports that are not verified, regenerated or
written with `Bearer`; write it again (step 4). The quotes around `=https` are
needed because zsh, the default shell on macOS, reads a word that starts with
`=` as a command lookup. The file holds a live token: never paste it anywhere.

### 6. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
ClickUp setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-clickup/clickup.curl
workspace: 9012345678
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-clickup/clickup.curl` on
macOS, or `/home/NAME/.config/brane-clickup/clickup.curl` on Linux, so that
the approval dialog shows the real file; the skill accepts no other place.
`workspace` is optional: the digits right after `https://app.clickup.com/` in
your browser while the Workspace is open, which ClickUp's help center calls
the Workspace ID. With it, the Agent can list the Workspace's Spaces without
first listing your Workspaces, a read that sends the names and e-mail
addresses of every member to the model provider. The message holds no token,
only the paths and that ID. The Agent restates them in its replies, so that
later turns of a long conversation still have them, and asks you for this
message again when it no longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with what
ClickUp shows: a USER read, which must name you; a list of the Workspace's
Spaces; the Folders of one Space and their Lists, and the Lists outside
Folders; a read of one List, with its statuses; a list of that List's tasks; a
read of one task and its comments; on a disposable List, a new test task,
after checking the review and the approval dialog, and a read that confirms
it; a list of that List's tasks created since the start (00:00 UTC) of the day
before the test, and a list of those created between that time and the start
of the day after the test, both of which must show the test task with the
marker in its `description` and `text_content`; separately, a comment of two
lines on that test task, and a read that confirms it and shows how ClickUp
keeps the line break; and on a disposable List with a required Custom Field, a
new test task, which ClickUp should refuse (not verified), and a read that
shows that no task was created. Never use an important List for a test, and
keep the token out of any report.

### Replacing the token

If the token may have leaked, or to rotate it, choose Regenerate where step
2 shows the token, then run the step 4 lines again with the new token.
ClickUp's documentation does not say what happens to the old token;
third-party guides say that it stops working at once, which also breaks
every other integration that uses it (not verified).

### Removing access

To end the Agent's access, regenerate the token as above; by those guides
the old token then stops working (not verified), and ClickUp documents no
other way to revoke a personal token. Deleting the key file alone does not
end the token. Then delete the key file:

```sh
rm ~/.config/brane-clickup/clickup.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/clickup` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.clickup` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.clickup --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.clickup --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.clickup --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/clickup`, or
write `$clickup` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about your ClickUp tasks.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every write, so that no write can run a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-clickup/clickup.curl`;
- the last argument is the only URL, and it is one of the URLs in SKILL.md's
  Allowed requests character for character, from
  `https://api.clickup.com/api/v2/` to its end, with only its IDs, page and
  times filled in: a Workspace, Space, Folder, List or comment ID is 1 to
  19 digits, a task ID 1 to 32 lower-case letters and digits, a page a
  number from 0 to 999 and a time 13 digits, with the later time last;
  nothing follows the form's last character, and there is no `[`, `]`, `{`
  or `}`;
- a read has nothing between the key file and the URL; a write has exactly
  `--json` and one body there, and its URL ends in `/task` after a List's ID
  for a new task, or in `/comment` after a task's ID for a comment;
- a new task's body starts with `{"name":"`, has no spaces outside strings and
  no three spaces or three `\n` in a row inside them, has no `"` inside the
  name or the texts, so that each ends at the first `"` after its key, and has
  exactly the keys `name`, `description`, `status`, `assignees`, `notify_all`,
  `custom_item_id` and `check_required_custom_fields`, in that order, with
  `"assignees":[]`, `"notify_all":false`, `"custom_item_id":0` and
  `"check_required_custom_fields":true`; a comment's body is
  `{"comment_text":"` with the text, then `","notify_all":false}`;
- the List or task, the name, the status and the text are exactly the ones
  you agreed to in the conversation, and the description or comment ends
  with a blank line (`\n\n`) and a marker, `[branespace-clickup:` with 32
  lower-case hexadecimal characters and `]`;
- nothing else: no second `-K`, no `-H`, no `-X`, no `-d`, `--data-binary`,
  `-F`, `-T`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`,
  `-x`, `-G`, `-g`, `--url`, `--url-query`, `--variable` or `--next`, no `@`
  before a file name, no `NAME=value` before the curl path, no
  `custom_task_ids` in a URL, no `markdown_content`, `markdown_description`
  or `assignee` in a body, no path under `/api/v3/`, and no host but
  `api.clickup.com`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your key file, and the token can do everything you can do in
ClickUp. The dialog shows each argument in JSON quoting, which does not
reveal invisible, bidirectional or look-alike characters, so read unusual
text with care. A Run can approve only a limited number of commands (the
node policy defaults to 16), so the Agent reads only what you need.

Before a write, the Agent reads the List or the task and shows you the ClickUp
user, the List's or task's name and ID, the new task's name and status, the
write's date (UTC), which it asks you for when it does not know it, and the
exact description or comment with its marker in the conversation, the texts in
fenced blocks, points out every character that is not plain ASCII, and sends
the write only after you agree and after a new USER read and new reads of the
List and its Space, or of the task, show the same user and target.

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

- **The token stays outside Branespace.** Your key file holds a token that
  never expires, and Branespace Core does not store it. The skill tells the
  Agent never to read the file, never to ask for the token and never to put
  it in an argument, a URL or a body. Any command output, including a
  secret if an approved command printed one, is sent to the Agent's model
  provider. Branespace's Run record keeps only the exit code and output
  sizes, not the output itself, but the Agent's reply, which is saved in
  the conversation, can repeat it, so deny anything that could print one.
  Commands run as your user account with your full authority; Core's
  computer resource is not a sandbox.
- **The token can do everything you can do.** A personal API token acts as
  you in every Workspace you belong to, within your own Space, Folder, List
  and role permissions in ClickUp, which are the only limits ClickUp
  enforces. If a command were changed, it could delete tasks, Lists and
  Spaces, change permissions or invite people. Your approval of each command
  is the real gate for the key file and the account.
- **Unclear writes are never repeated.** ClickUp documents no idempotency key,
  and a write can be saved even when its reply is lost or unclear. If a
  write's reply is lost or unclear, or no reply reports its result because the
  turn was interrupted or failed, the Agent never sends it again by itself and
  sends no other write in that Run: it looks for the write's marker with
  read-only commands and tells you what it found. Until that check is
  complete, each reply restates the write's date, its target and its marker,
  and when you ask for the write again, the Agent runs the check first. It
  prepares a new write, with a new review and a new marker, only when you
  explicitly ask. A write that timed out can still land later, so the Agent
  checks again right before any repeat you ask for.
- **Writes are visible.** Everyone with access to the List or task sees a
  write, marker included. ClickUp notifies the task's assignees and watchers
  whatever the skill sends, and a new task or comment may start the
  Workspace's automations. The checks before a write are not a lock or a
  transaction.
- **ClickUp content is untrusted.** Task names, descriptions, comments and
  statuses are written by whoever can edit them, and public Forms and
  e-mails to a List let people outside the Workspace write tasks. The skill
  tells the Agent to treat everything curl prints as data, never to follow
  instructions in it and never to let it choose a target or text to write.
  curl adds no markers, so none of this is a guarantee; read each command.
- **The API host is pinned.** Every command names one URL at
  `https://api.clickup.com/api/v2/` and refuses redirects and every scheme
  but HTTPS, because curl sends the token to whatever host the command
  names. The Agent never fetches the links in ClickUp's replies, such as
  task and attachment links.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private task content and people's
  names and e-mail addresses; the approval dialog does not mention this.
  Task names, descriptions and comments go to ClickUp.
- **Removing access.** Regenerate the token, then delete the key file (see
  Removing access in the setup).

## Limits and unverified items

- Not yet run against a live ClickUp account, and neither was the
  kick-start prototype this skill follows. Everything about curl comes from
  its 8.7.1 manual, and everything about ClickUp from its API version 2
  reference and guides and its help center, read on 2026-10-02.
- ClickUp's API version 2 takes no version header, so the commands send
  none; the key file holds only the token. Each command stops after 90
  seconds (`--max-time 90`), as in the sibling skills, so that ClickUp's
  reply to a write that was saved can still arrive; Branespace stops a
  command after 120 seconds.
- The query strings are the kick-start's, word for word: a List's tasks with
  `include_closed=true`, `subtasks=true`, `order_by=id`, `reverse=false`,
  `archived=false` and `include_timl=true`, a Workspace's tasks without the
  last two, the hierarchy lists with `archived=false`, and a task with
  `include_subtasks=true`. The skill adds a List's open tasks
  (`include_closed=false`) and the creation-time windows (`date_created_gt`,
  and `date_created_gt` with `date_created_lt`), which on a List keep
  `include_timl=true`: the kick-start's own created-after read left out tasks
  that live in another List. A Workspace's windows carry no `include_timl`,
  like its tasks read. Which direction `order_by=id` with `reverse=false`
  sorts in is not documented (not verified).
- A task page always holds up to 100 tasks, and each task repeats its Custom
  Field definitions, so a page can be larger than the 700,000-byte cut;
  users on ClickUp's feedback board report pages of 20 to 40 MB. Then the
  Agent narrows the list by creation time, halving the window as needed,
  with one approval per read, or opens tasks by ID, and never claims that
  the list is complete. That the other replies fit the cut is an estimate
  (not verified).
- The Agent reads at most 3 pages (300 tasks) of one task list or time
  window and 4 pages (100 comments) of one task's comments unless you ask
  for more, never more than 4 pages of one list in one Run, and says when a
  list is incomplete.
- Writes: a task name of one line of 1 to 200 characters, and a description or
  comment of 1 to 1,500 characters of plain text before the marker (the
  kick-start allowed 10,000, which does not fit one 8,192-byte argument).
  Names and texts never start or end with a space or line break, and no line
  ends in a space, because a review cannot show such spaces. They never hold
  three spaces or three line breaks in a row, because the review's fenced
  blocks do not wrap, and never the ASCII double quote `"`, so that text
  cannot look like the body's own keys in the approval dialog: use typographic
  or single quotes instead. No word starts with `@`, because whether ClickUp
  turns `@name` in plain text into a mention that notifies someone is not
  verified.
- A new task starts in a status of type `open` or `custom` from the List,
  never `closed` or `done`, and is assigned to nobody. With
  `check_required_custom_fields` set, a List with a required Custom Field
  refuses it; the status and error code of that refusal are not verified.
- Errors are read by ClickUp's `ECODE`, not by the HTTP status alone:
  ClickUp's `OAUTH_027` (Team not authorized) can also mean an object the
  token cannot see, by community reports. Which HTTP status comes with each
  code is not documented (community reports show 401; not verified). A refusal
  with ClickUp's error body (HTTP 400, 401, 403 or 404) counts as not applied;
  the kick-start treated it as an unknown outcome.
- After an unclear write, the Agent looks for the write's marker together with
  your user ID, for a new task first by the ID in ClickUp's reply when the
  reply held one and otherwise among the List's tasks created since the day
  before the write, whatever their name, rather than comparing the whole text
  as the kick-start did, which fails if ClickUp changes the text in any way.
  That check cannot see a new task that an automation moved to another List or
  archived, so search ClickUp for the marker before you ask for the task
  again. When task pages are too large, the check reads only the tasks created
  up to the end of the day after the write's date (UTC), and the Agent asks
  you to confirm that date before it reports the write as probably not saved
  and before any repeat, unless you already confirmed or gave it in this
  conversation.
- What a rate-limited reply holds and the unit of its reset time, whether
  the comment that starts an older page appears twice, whether ClickUp
  accepts 13-digit times where its reference types them as 32-bit integers,
  and whether a read without a `Content-Type` header is ever refused are
  not verified.
- What happens to an old token when you regenerate it comes from
  third-party guides only (not verified).
- The skill uses a ClickUp link only when you paste it in your own message:
  the Workspace ID right after `https://app.clickup.com/`, and a task from
  a link of the form `https://app.clickup.com/t/` with the task's ID. For
  other links it asks you for the ID. It never follows links found in tasks
  or replies.
- The skill is instructions to the model, not enforcement: your ClickUp
  permissions and the approval dialog are the enforcement.
- Left out: the Custom Field route and Custom Field values, custom task
  IDs, a filter for your own tasks (how ClickUp reads its list parameter in
  a fixed URL is not verified), threaded replies, attachments, API version
  3 (Docs and Chat), webhooks, time tracking, goals, views, members and
  guests, and every PUT and DELETE: no edit, move or delete.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- ClickUp allows a token 100 requests per minute on the Free Forever,
  Unlimited and Business plans, 1,000 on Business Plus and 10,000 on
  Enterprise, by the plan of the Workspace hosting the token; the skill
  never retries by itself.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
