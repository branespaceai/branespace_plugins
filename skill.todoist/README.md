# Todoist skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read your Todoist
projects, sections, labels, tasks and task comments, and create a task or
add a comment that you agree to. The skill teaches the Agent to run curl,
the command-line HTTP tool that macOS includes and Linux distributions
offer, as ordinary computer commands that you approve one at a time. Each
command calls the Todoist API, version 1 at
`https://api.todoist.com/api/v1/`, with your personal API token.

It lists your projects, a project's sections and your labels, lists a
project's or a section's active tasks or the tasks that match a Todoist
filter, and reads a task with its comments. Only after you agree to the
exact text, it creates a task in a project or adds a plain comment to a
task. It never completes, reopens, edits, moves or deletes tasks, never
changes projects, sections, labels, sharing or collaborators, and never
uploads or downloads files.

This plugin is independent: it is not created by, affiliated with, or
supported by Todoist.

Todoist gives a personal API token no scopes: your token can do everything
you can do in Todoist, in every project you own or joined, including
completing and deleting tasks and deleting projects. The skill's fixed
requests and your approval of every command are the only limits. You copy
the token and save it in a curl configuration file in your own terminal;
Branespace Core does not store it. Whatever an approved command prints goes
to the Agent's model provider, and the task names, descriptions, comments
and filters that the Agent sends go to Todoist.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1 and the Todoist API
v1 reference. It has not been run against a live Todoist account; see
[Limits](#limits-and-unverified-items).

## What the Agent can do

- List your projects and read one project.
- List a project's sections and your personal labels.
- List a project's or a section's active tasks, 50 at a time, or the tasks
  that match a Todoist filter, such as `today | overdue`, which you see in
  each approval.
- Read one active task, and its comments, 50 at a time.
- Only after you agree to the exact text: create a task in a project, with a
  name of up to 200 characters and a plain description of up to 1,500
  characters, or add a plain comment of up to 1,500 characters to a task.
  Each write ends with a visible marker, such as
  `[branespace-todoist:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]`, so that the Agent
  can find it again.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-todoist/todoist.curl https://api.todoist.com/api/v1/tasks/6XGgmFVcrG5RRjVr
```

The allowed forms are `PROJECTS`, `PROJECT`, `SECTIONS`, `LABELS`,
`PROJECT_TASKS`, `SECTION_TASKS`, `FILTER_TASKS`, `TASK`, `COMMENTS`,
`CREATE_TASK` and `ADD_COMMENT`. Every form starts with the same fixed curl
prefix and ends with one URL at `https://api.todoist.com/api/v1/` whose path
and query are fixed; only IDs and the cursor of a later page change. The
filtered list adds the filter as one `--url-query` value, and the two writes
add one body with fixed keys. The exact forms are in
[skills/todoist/commands.md](skills/todoist/commands.md).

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
- A Todoist account and a network that reaches `api.todoist.com` without a
  proxy.

## Setup

Do every step in this section yourself, in your own terminal and in
Todoist. The Agent never runs these steps and never reads the file they
write. The same steps are in
[skills/todoist/setup.md](skills/todoist/setup.md). Menu names in Todoist
come from Todoist's help center and may differ.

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
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

### 2. Get the personal API token

In Todoist's web app, click your avatar at the top left, choose Settings,
then the Integrations tab and its Developer tab, and choose Copy API token,
as Todoist's help center describes it; the token is copied to the
clipboard. Todoist's examples show such a token as 40 lower-case
hexadecimal characters.

The token acts as you: it reaches every project you own or joined, with the
same access you have in the app, so it can do everything you can do in
Todoist, including completing and deleting tasks and deleting projects, and
it cannot be limited to reading or to some projects. Todoist gives a
personal API token no scopes: it documents narrower scopes, such as
read-only `data:read` or `task:add`, only for OAuth applications, which need
their own registration and a sign-in in the browser, and whose tokens expire
after one hour for newly created applications. Todoist documents no expiry
for the personal token (not verified). The skill's fixed requests and your
approval of every command are the only limits.

Copy the token for step 4 and never paste it into a conversation. For the
first writes, pick a disposable project of your own, without collaborators
or connected integrations, because new tasks and comments are visible to
everyone in a project and reach the integrations connected to it.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.todoist.com` directly and check its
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
set +x +a; unset TD_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-todoist
chmod 700 ~/.config/brane-todoist
umask 077
TD_TOKEN=; while [ -z "$TD_TOKEN" ]; do printf 'Todoist API token (hidden), then Return: '; read -rs TD_TOKEN || { TD_TOKEN=; break; }; printf '\n'; case "$TD_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789]*) TD_TOKEN= ;; ????????????????????????????????????????) ;; *) TD_TOKEN= ;; esac; done
trap - TSTP
[ -n "$TD_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$TD_TOKEN" ] || { command rm -f ~/.config/brane-todoist/todoist.curl && printf 'header = "Authorization: Bearer %s"\n' "$TD_TOKEN" >| ~/.config/brane-todoist/todoist.curl && chmod 600 ~/.config/brane-todoist/todoist.curl; }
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
letters and digits and has exactly 40 characters, because a quote, a backslash
or a space would break the header line and Todoist's examples show tokens of
40 characters; the letters are ASCII and listed one by one, because a range
such as `A-Z` can match accented letters in some shells and locales. Otherwise
the loop asks again, and you copy the token again (that every Todoist token
passes this check is not verified). If your bash has the `nocasematch` option
set, the check also lets through a Kelvin sign and a capital I with a dot
above, which match k and i there. `trap - TSTP` after the loop lets Control-Z
stop the block again once the token is read: under that trap, zsh would hang
after Control-Z while the block runs a command such as `rm`. Even without that
trap, zsh 5.9 now and then hangs after such a Control-Z and `fg`, through a
race in zsh itself that a plain subshell shows too; Control-C ends it. After
`bg` instead of `fg`, the block can spin in the background until `kill` with
its job number, such as `kill %1`, ends it. `printf` is built into the shell
(zsh and bash), so the token is in no program's command line. The file holds
exactly one line, `header = "Authorization: Bearer ..."` with the token, the
header that Todoist's reference shows, which curl reads with `-K`. Nothing is
written until you have entered a token, so Control-D at the prompt leaves an
old file as it was. When the loop ends without a token, the line after
`trap - TSTP` says "Nothing was saved.": after a block that ended without a
word, you might paste the token at your shell's prompt, where it would run as
a command, shown on the screen and kept in the shell history. `command rm -f`
first removes an old file, or a symbolic link in its place (such as one into a
synced folder of dotfiles), so the token is never written through that link
(`command` skips an alias or a function named `rm`); `>|` writes the new file
even when your shell's `noclobber` option is set, and `chmod 600` keeps it
readable only by you. If removing or writing the file fails, an error message
shows why, and no token is saved. Never put the token anywhere else: not into
an environment variable for Branespace (such as `TODOIST_API_TOKEN`), a URL, a
command line, a prompt or a conversation. To replace the token later, run the
same lines again.

### 5. Check it

```sh
ls -ld ~/.config/brane-todoist ~/.config/brane-todoist/todoist.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-todoist/todoist.curl 'https://api.todoist.com/api/v1/projects?limit=50'
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's PROJECTS read and prints only your projects, never the token: a
JSON object whose `results` list your projects, one of them, your Inbox,
with `"inbox_project":true`, and `next_cursor`. An error with `UNAUTHORIZED`
and HTTP 401 means that Todoist did not accept the token: it is wrong or was
replaced by a new one; write it again (step 4). The quotes around `=https`
are needed because zsh, the default shell on macOS, reads a word that starts
with `=` as a command lookup, and the quotes around the URL keep zsh from
reading its `?` as a file pattern. The file holds a live token: never paste
it anywhere.

### 6. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
Todoist setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-todoist/todoist.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-todoist/todoist.curl` on
macOS, or `/home/NAME/.config/brane-todoist/todoist.curl` on Linux, so that
the approval dialog shows the real file; the skill accepts no other place.
The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them, and
asks you for this message again when it no longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with what
Todoist shows: a PROJECTS read, which must list your projects and mark the
Inbox with `"inbox_project":true`; a read of one project and a list of its
sections; a list of that project's tasks, and of one section's tasks; a
filtered list with a space, an `&` and a `#`, such as `#Work & today` for
one of your projects, which must show the same tasks as the same filter in
Todoist; a read of one task and its comments; a list of your labels; in a
disposable project, a new test task, after checking the review and the
approval dialog and choosing "Approve once", and a read that confirms it,
whose `added_by_uid` must equal your user ID from the account check; a list
of that project's tasks, which must show the test task with the marker in
its `description`; separately, a comment of two lines on that test task, and
a read that confirms it and shows how Todoist keeps the line break; and a
filter that Todoist cannot read, such as `today &`, which Todoist should
refuse with HTTP 400 (not verified). Never use an important project for a
test, and keep the token out of any report.

### Replacing the token

If the token may have leaked, or to rotate it, choose Issue a new API token
where step 2 shows the token, then run the step 4 lines again with the new
token. Todoist's help center says that a new token also logs the account
out of Todoist on all devices; that the old token stops working at once is
not stated there (not verified).

### Removing access

To end the Agent's access, issue a new API token as above; whether the old
token then stops working at once is not verified. Deleting the key file
alone does not end the token. Then delete the key file:

```sh
rm ~/.config/brane-todoist/todoist.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/todoist` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.todoist` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.todoist --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.todoist --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.todoist --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/todoist`, or
write `$todoist` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask about your Todoist
tasks.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for every
write, so that no write can run a second time without your approval.
Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-todoist/todoist.curl`;
- the last argument is the only URL, and it is one of the URLs in SKILL.md's
  Allowed requests character for character, from
  `https://api.todoist.com/api/v1/` to its end, with only its IDs filled in:
  a project, section or task ID is 16 letters and digits; a list's URL may
  end in `&cursor=` and the cursor of the previous reply, letters, digits,
  `_` and `-` on both sides of one `.`; nothing else follows, and there is
  no `[`, `]`, `{` or `}`;
- a read has nothing between the key file and the URL, except a filtered
  list, which has exactly `--url-query` and one value there, `query=` and
  the filter shown in the conversation, and whose URL ends in
  `/tasks/filter?limit=50` or, for a later page, in
  `/tasks/filter?limit=50&cursor=` and the previous reply's cursor; a write
  has exactly `--json` and one body there, and its URL ends in `/tasks` for
  a new task, or in `/comments` for a comment;
- a new task's body starts with `{"project_id":"`, has no spaces outside
  strings and no three spaces or three `\n` in a row inside them, has no `"`
  inside the name or the text, so that each ends at the first `"` after its
  key, and has exactly the keys `project_id`, `content` and `description`,
  in that order; a comment's body is `{"task_id":"` with the task's ID, then
  `","content":"` with the text, then `"}`;
- the project or task, the name and the text are exactly the ones you
  agreed to in the conversation, and the description or comment ends with a
  blank line (`\n\n`) and a marker, `[branespace-todoist:` with 32
  lower-case hexadecimal characters and `]`;
- nothing else: no second `-K`, no `-H`, no `-X`, no `-d`, `--data-binary`,
  `-F`, `-T`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`,
  `-x`, `-G`, `-g`, `--url`, `--variable` or `--next`, no `@` before a file
  name, no `NAME=value` before the curl path, no path under `/api/v1/user`
  or `/api/v1/sync`, no `assignee_id`, `due_string` or `uids_to_notify` in a
  body, and no host but `api.todoist.com`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your key file, and the token can do everything you can do in
Todoist. The dialog shows each argument in JSON quoting, which does not
reveal invisible, bidirectional or look-alike characters, so read unusual
text with care. A Run can approve only a limited number of commands (the
node policy defaults to 16), so the Agent reads only what you need.

When the Agent prepares a write and has not yet checked the account in this
conversation, it first reads your project list to find your Inbox, which
tells it whose token it is. It never does this ahead of reads, so in a
conversation of reads your project list reaches the model provider only
when you ask for it. Before a write, the Agent reads the project or the task
and shows you your Inbox ID and user ID, the project's or task's name and
ID, the new task's name, and the exact description or comment with its
marker in the conversation, the texts in fenced blocks, points out every
character that is not plain ASCII, asks you to choose "Approve once" for the
write, and sends the write only after you agree and after new reads of your
Inbox and of the project or task show the same account and target.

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

- **The token stays outside Branespace.** Your key file holds a token with
  no documented expiry, and Branespace Core does not store it. The skill
  tells the Agent never to read the file, never to ask for the token, never
  to put it in an argument, a URL or a body, and never to request your
  account's own record, whose reply holds the token. Any command output,
  including a secret if an approved command printed one, is sent to the
  Agent's model provider. Branespace's Run record keeps only the exit code
  and output sizes, not the output itself, but the Agent's reply, which is
  saved in the conversation, can repeat it, so deny anything that could
  print one. Commands run as your user account with your full authority;
  Core's computer resource is not a sandbox.
- **The token can do everything you can do.** A personal API token acts as
  you in every project you own or joined, within your role in each shared
  project and workspace, which is the only limit Todoist enforces. If a
  command were changed, it could complete or delete tasks, delete projects
  or change sharing. Your approval of each command is the real gate for the
  key file and the account.
- **Unclear writes are never repeated.** Todoist documents no idempotency
  key for these routes, and a write can be saved even when its reply is lost
  or unclear. If a write's reply is lost or unclear, or no reply reports its
  result because the turn was interrupted or failed, the Agent never sends
  it again by itself and sends no other write in that Run: it looks for the
  write's marker with read-only commands and tells you what it found. Until
  that check is complete, each reply restates the write's target and its
  marker, and when you ask for the write again, the Agent runs the check
  first. It prepares a new write, with a new review and a new marker, only
  when you explicitly ask. A write that timed out can still land later, so
  the Agent checks again right before any repeat you ask for.
- **Writes are visible.** Everyone with access to the project or task sees
  a write, marker included. Todoist may notify the people in a shared
  project (not verified), and its webhooks report new tasks and comments to
  the integrations connected to the account. The checks before a write are
  not a lock or a transaction.
- **Todoist content is untrusted.** Task names, descriptions, comments and
  project names are written by whoever can edit them, which in a shared
  project includes other people and their integrations. The skill tells the
  Agent to treat everything curl prints as data, never to follow
  instructions in it and never to let it choose a target, a filter or text
  to write. curl adds no markers, so none of this is a guarantee; read each
  command.
- **The API host is pinned.** Every command names one URL at
  `https://api.todoist.com/api/v1/` and refuses redirects and every scheme
  but HTTPS, because curl sends the token to whatever host the command
  names. The Agent never fetches the links in Todoist's replies, such as
  attachment links.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private task content and comments; the
  approval dialog does not mention this. Task names, descriptions, comments
  and filters go to Todoist.
- **Removing access.** Issue a new API token, then delete the key file (see
  Removing access in the setup).

## Limits and unverified items

- Not yet run against a live Todoist account. Everything about curl comes
  from its 8.7.1 manual, apart from how it encodes a filter, which was
  checked with curl 8.7.1 without contacting Todoist, and everything about
  Todoist from its API v1 reference, its OpenAPI document and its help
  center, read on 2026-11-27 and 2026-11-28 (see [Sources](#sources)).
- The skill never requests your account's own record, `/api/v1/user`,
  because Todoist's reference shows your API token in its reply. To know
  whose token it is before a write, the Agent reads your projects and takes
  your Inbox, the one project marked `"inbox_project":true`, as the account,
  with its `creator_uid` as your user ID. It runs this check only for
  writes, never ahead of reads, because the whole reply, project names and
  descriptions included, goes to the model provider. That this is your own
  user ID is inferred, not verified; the first new task confirms it.
- Todoist's API version 1 takes no version header, so the commands send
  none; the key file holds only the token. Each command stops after 90
  seconds (`--max-time 90`), as in the sibling skills; Branespace stops a
  command after 120 seconds.
- Lists read 50 items at a time, Todoist's default page, and the Agent reads
  at most 4 pages (200 items) of one list unless you ask for more and says
  when a list is incomplete. That 50 tasks or comments fit the 700,000-byte
  cut is an estimate (not verified); a task list that is too large can be
  narrowed with a filter.
- Every project, section and task ID in Todoist's reference has 16 letters
  and digits, and the skill takes no other form for them (that every such
  ID has it is not verified); user IDs are digits.
- A filter is one line of at most 200 characters, without a comma (Todoist
  does not support several filters at once on this route) and without the
  ASCII double quote, in English. curl 8.7.1 sends a space in it as `+` and
  other signs as `%` codes; that Todoist reads them back as the filter is
  not verified.
- Writes: a task name of one line of 1 to 200 characters, and a description
  or comment of 1 to 1,500 characters of plain text before the marker, so
  that a body fits one 8,192-byte argument. Names and texts never start or
  end with a space or line break, and no line ends in a space, because a
  review cannot show such spaces. They never hold three spaces or three line
  breaks in a row, because the review's fenced blocks do not wrap, and never
  the ASCII double quote `"`, so that text cannot look like the body's own
  keys in the approval dialog: use typographic or single quotes instead. No
  word starts with `@`, because whether Todoist turns `@name` in plain text
  into a label or a mention that notifies someone is not verified.
- A new task gets no section, parent, labels, due date, deadline, duration
  or assignee, and Todoist's normal priority; a comment gets no attachment
  and names no one to notify. Whether Todoist shows Markdown in a task's
  name or description as formatting, and whether it notifies the people in
  a shared project about a new task or comment, are not verified.
- Errors are read by Todoist's `error_tag` and the HTTP status. A refusal
  with Todoist's error body (HTTP 400, 401, 403 or 404) counts as not
  applied, and so does a failure before anything was sent (exit code 2, 6,
  7, 26, 35, 60, 126 or 127, or launch failed); every other failure of a
  write is an unknown outcome.
- After an unclear write, the Agent looks for the write's marker together
  with your user ID: for a new task first by the ID in Todoist's reply when
  the reply held one, and otherwise among the project's active tasks; for a
  comment among the task's comments; at most 4 pages each. The marker found
  with another user ID, or none, leaves the outcome unknown. That check cannot
  see a new task that was completed, deleted or moved to another project, so
  search Todoist for the marker before you ask for the task again.
- Todoist documents its rate limits only for its sync route (1,000 partial
  syncs per user in 15 minutes); how the routes of this skill are limited is
  not verified, and the skill never retries by itself.
- The order of a task's comments is not documented (not verified), so the
  Agent reads to the last page before it calls a comment the newest.
- What happens to an old token when you issue a new one is not stated by
  Todoist's help center (not verified).
- The skill uses a Todoist link only when you paste it in your own message,
  and only a task link of the form `https://app.todoist.com/app/task/` with
  the task's ID. For other links it asks you for the ID. It never follows
  links found in tasks or replies.
- The skill is instructions to the model, not enforcement: your Todoist
  permissions and the approval dialog are the enforcement.
- Left out: completed tasks, completing, reopening, editing, moving and
  deleting anything, due dates, priorities, labels and assignees on new
  tasks, sections and parents for new tasks, project comments, attachments,
  reactions, reminders, saved filters, templates, backups, activity logs,
  workspaces, collaborators, sharing, OAuth, Todoist's command-line tool and
  its hosted MCP server.
- curl 7.87.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Sources

Todoist facts were read on 2026-11-27 from these pages, and the OpenAPI
document's sections on request IDs and brand usage again on 2026-11-28; the
Markdown pages are the same documentation, one section per page.

| Fact | Page |
| --- | --- |
| API v1, host, routes, fields, ID examples and the user record's `token` | https://developer.todoist.com/api/v1/ and https://developer.todoist.com/openapi.json |
| Bearer header, personal token, OAuth scopes and token expiry | https://developer.todoist.com/api/v1/authorization.md |
| Cursor paging, `limit` of 50 by default and at most 200 | https://developer.todoist.com/api/v1/pagination.md |
| Request limits, timeouts and rate limits | https://developer.todoist.com/api/v1/request-limits.md |
| String IDs, lower-case routes, JSON errors and task links | https://developer.todoist.com/api/v1/migrating-from-v9.md |
| Webhook events for new tasks and comments | https://developer.todoist.com/api/v1/webhooks.md |
| No request ID or idempotency header outside the sync route | https://developer.todoist.com/openapi.json |
| Brand usage: the app's name and the required disclaimer | https://developer.todoist.com/openapi.json |
| Where to copy and how to reissue the API token | https://www.todoist.com/help/articles/find-your-api-token-Jpzx9IIlB |
| Filter syntax | https://todoist.com/help/articles/introduction-to-filters-V98wIH |

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
