# Supabase skill (curl)

This plugin is a Branespace Agent skill that lets an Agent work with data in a
Supabase project you allowlist. The skill teaches the Agent to run curl, the
command-line HTTP tool that macOS includes and Linux distributions offer, as
ordinary computer commands that you approve one at a time. Each command talks
to the project's Data API (`/rest/v1`, served by PostgREST) or its Storage
(`/storage/v1`) as a dedicated project user that you create and sign in, so
your project's grants and row-level security decide what the Agent can see and
change.

It reads pages of rows and single rows of the tables you allowlist, lists
folders and reads small text or JSON files in the Storage buckets you
allowlist, and, only in tables you set up for it and only after you agree to
the exact change, updates one row with a revision check.

You sign the agent user in, and refresh its sign-in before each working
session, in your own terminal with a short routine from the setup. The
refresh token stays in your operating system's keyring, and Branespace Core
does not store it. The Agent's commands read a curl configuration file that
holds the project's publishable key and an access token valid for about an
hour. Whatever an approved command prints goes to the Agent's model
provider, so deny any command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.0, written against curl 8.7.1 and the Supabase and
PostgREST documentation. It has not been run against a live Supabase
project; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Read a page of 50 rows of an allowlisted table, ordered by its primary key
  and optionally filtered by exact values, and page on up to offset 5,000.
- Read one row by its full primary key.
- List a folder of an allowlisted Storage bucket, check a file's type and
  size, and read text or JSON files of up to 700,000 bytes.
- Only in a table you set up for updates, and only after you agree to the
  exact change: update the allowlisted columns of one row, guarded by its
  revision.

It never inserts or deletes rows, never uploads, moves or deletes files,
never creates signed or public links, never calls database functions, GraphQL,
Realtime, Edge Functions or the Auth API, never changes schemas, policies or
settings, and never uses secret or `service_role` keys. For the tables you
run the setup SQL for, and for files in every bucket, the database enforces
for the agent user what it may read and that it never inserts, deletes or
uploads. Everywhere else in your project, the agent user keeps every right
your app gives signed-in users (other tables, views, functions, GraphQL,
the Auth API), and your approval of each command is the only limit.

Every command it runs has this shape, shown here as a plain command line
for display only, not for pasting into a shell (the approval dialog shows
each argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K /Users/alice/.config/brane-supabase/abcdefghijklmnopqrst.curl -G --url-query select=id,title,status,revision --url-query order=id.asc --url-query limit=51 --url-query offset=0 https://abcdefghijklmnopqrst.supabase.co/rest/v1/brane_workbench_items
```

The allowed forms are `read rows`, `read row`, `list folder`, `check file`,
`read file` and `update row`. Every form starts with the same fixed curl
prefix and ends with one URL at `https://REF.supabase.co/` for your
project; a few have one documented optional addition, such as exact-value
filters. The exact forms are in
[skills/supabase/commands.md](skills/supabase/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill runs on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.87.0 or newer on the same computer, and python3 for the session
  routine in your own terminal.
- A Supabase project you own or may use, with its Data API on, and a private
  Storage bucket if the Agent should read files.

## Setup

Do every step in this section yourself, in your own terminal and the
Supabase dashboard. The Agent never signs in, never runs the SQL or the
session routine, and never reads the files they write. The full SQL and the
routine are in [skills/supabase/setup.md](skills/supabase/setup.md); review
them before running them. Menu names in the Supabase dashboard come from its
documentation and may differ.

### 1. Check curl and python3

```sh
curl --version
command -v curl
python3 --version
```

The skill's commands need curl 7.87.0 or newer, and curl 8.4.0 or newer
stops oversized responses more reliably; the skill was written against curl
8.7.1. macOS includes curl at `/usr/bin/curl`. On Linux, some distributions
still ship an older curl. On Linux the routine also needs `secret-tool` (in
Debian and Ubuntu, the package `libsecret-tools`) with a running Secret
Service keyring such as GNOME Keyring:

```sh
command -v secret-tool
```

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

### 2. Create a dedicated agent user

In the Supabase dashboard, under Authentication, Users, add a user with its
own email address and a long, unique password, confirm it automatically, and
note its user ID. It is a user of your project, not a Supabase dashboard
account. Under Settings, API Keys, note the publishable key
(`sb_publishable_...`), and note the project ref, the 20 lower-case
characters in `https://REF.supabase.co`. Never give the Agent a secret key
(`sb_secret_...`) or the `service_role` key: they bypass row-level security.

A dedicated user lets your database policies say exactly what the Agent may
do; your own account would give it everything you can do in the project. If
your project requires CAPTCHA, the routine cannot sign in. Multi-factor
sign-in does not block it: the routine always signs in at the basic level
(`aal1`). Supabase's multi-factor guide uses row-level security policies
to require `aal2` and shows three restrictive ones without recommending
any: they require `aal2` from every user, from users created after a chosen
date, or only from users who have enrolled a factor. The first two also
apply to the agent user, a new user without a factor; only the third leaves
it unaffected. A policy that requires `aal2` from the agent user hides or
denies rows to it, and the step 7 check then prints `[]` or an error;
either exempt the agent user in that policy or do not use this skill.

### 3. Allow reads in the database

Run the reviewed SQL of setup step 3 in the dashboard's SQL Editor, adapted
to your tables and bucket: its once-per-project part once, then its
once-per-table part for each allowlisted table. It grants the
`authenticated` role read access to the table, lets the agent user read
only the rows and the Storage folder you choose (restrictive policies keep
that limit even if other policies allow more), and denies the agent user
inserts, updates and deletes of rows of that table and of files. Other
tables follow their existing policies, which apply to the agent user too.
First check what the table already grants, that row-level security is on,
and which policies apply to every signed-in user, with the queries in that
step. The policies limit the agent user only while row-level security is
on, so the SQL refuses to run while row-level security is off for the table
or for `storage.objects`; turn it on only after reviewing your app's
policies. The Storage scope must list every allowlisted bucket and folder
in one policy; setup step 3 says how to add one later. A bucket the Agent
reads must be private: a public bucket stays public whatever the policies
say. Never fix a permission error by turning off row-level security,
granting all privileges, adding a `security definer` function or using a
secret key.

### 4. Allow updates (optional)

Only for tables whose rows the Agent should change, run the SQL of setup
step 4: its once-per-project part once, then its once-per-table part for
each such table. First confirm that the project's PostgREST version is
12.2.0 or newer, in the dashboard's infrastructure settings: on 12.0 and
12.1 every update fails with `PGRST122`, and before 12.0 PostgREST ignores
the `Prefer:` limits. The SQL grants `UPDATE` on the editable columns, adds
a trigger that refuses any agent change outside the allowlisted columns,
even where `authenticated` holds table-wide `UPDATE`, replaces the ban on
updates with a policy for your rows, adds a trigger that raises the
revision on every update by anyone, and a trigger that refuses an update of
more than one row by the agent user. The column grant applies to every
signed-in user, so your app's own update policies then also cover these
columns; check them with the queries in that step first. An optional part
lets the database itself check the revision the Agent expects. The table
needs a truly unique primary key and an integer revision column. The
triggers take the revision column's name as an argument, and a name the
table lacks makes every update of that table fail, by anyone.

### 5. Save the session routine

```sh
mkdir -p -m 700 ~/.config/brane-supabase
```

Save the short Python program from setup step 5, unchanged, as
`~/.config/brane-supabase/session.py`. It uses only Python's standard
library. It takes a lock so that it never runs twice at once, sends the
password or the refresh token to your project's Auth API on curl's standard
input (never in a command line), saves the new refresh token in your keyring
at once (macOS Keychain, where it asks before each read, or a Linux Secret
Service keyring), and writes
`~/.config/brane-supabase/REF.curl` with mode 600, holding exactly two
header lines. It never prints a token or your password.

### 6. Sign in once

```sh
python3 ~/.config/brane-supabase/session.py sign-in REF PUBLISHABLE_KEY AGENT_EMAIL
```

Type the agent user's password at the hidden prompt, never into a
conversation or a command line. The publishable key in this line is meant
to be public. HTTP 400 here usually means a wrong email address or
password.

### 7. Check it

```sh
ls -ld ~/.config/brane-supabase ~/.config/brane-supabase/REF.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-supabase/REF.curl -G --url-query select=KEY --url-query limit=1 https://REF.supabase.co/rest/v1/TABLE
```

The folder must show `drwx------` and the file `-rw-------`. With REF, KEY
and TABLE replaced, the curl line prints a JSON array with at most one row
that the agent user can see; `[]` means that it sees none, which can also
come from a policy that requires `aal2` (step 2). The quotes around
`=https` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup. The `.curl` file holds a live
token: never paste it anywhere.

### 8. Tell the Agent the allowlist

The Agent works only with what you name in a message in this form; keep it
in your own notes and send it at the start of each conversation:

```text
Supabase allowlist
project: abcdefghijklmnopqrst
curl: /usr/bin/curl
config: /Users/alice/.config/brane-supabase/abcdefghijklmnopqrst.curl
table: brane_workbench_items
schema: public
columns: id, owner_id, title, status, priority, notes, revision
key: id
editable: title, status, priority, notes
revision: revision
bucket: project-files
folders: 2b9a6a3e-8b0a-4c39-9b1e-0f2f3c4d5e6f
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the `.curl` file in your home
folder, without `~`: `/Users/NAME/.config/brane-supabase/REF.curl` on macOS,
or `/home/NAME/.config/brane-supabase/REF.curl` on Linux, so that the approval
dialog shows the real file; the skill accepts no other place. A `schema` other
than `public` must also be listed in the project's Data API exposed schemas;
otherwise PostgREST answers HTTP 406 with `PGRST106`. Add `editable`,
`revision` and, with the optional check, `expected: expected_revision` only
for tables set up in step 4. `folders` lists the folders the Agent may read,
with their subfolders, or `(root)` for the whole bucket. Setup step 8
describes every line. The Agent restates the `curl` and `config` paths in its
replies, so that later turns of a long conversation still have them, but takes
the rest of the allowlist only from your own message, and asks you for this
message again when it no longer sees it.

### Before each working session

```sh
python3 ~/.config/brane-supabase/session.py refresh REF PUBLISHABLE_KEY
```

The access token lasts about an hour (the project's JWT expiry, 3,600
seconds by default), so run this before each working session and again when
the Agent reports HTTP 401. If a refresh fails, sign in again (step 6)
instead of repeating it: Supabase accepts each refresh token only once, and
using one again after a short window ends the session. Do not raise the
project's JWT expiry, create long-lived tokens or give the Agent a secret key
instead: each of these weakens every user of the project or bypasses its
security.

### Removing access

Delete the agent user under Authentication, Users, or remove its policies.
Access tokens already issued stay valid until they expire, about an hour by
default; signing out does not end them sooner. Then remove the saved refresh
token and the `.curl` file. On macOS:

```sh
security delete-generic-password -s brane-supabase -a REF
rm ~/.config/brane-supabase/REF.curl
```

On Linux:

```sh
secret-tool clear service brane-supabase account REF
rm ~/.config/brane-supabase/REF.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/supabase` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.supabase` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.supabase --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.supabase --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.supabase --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/supabase`,
or write `$supabase` anywhere in it, to load the skill explicitly; otherwise
the Agent chooses it from its description when you ask about your Supabase
data.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every update, so that no update can run a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the allowlist;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and the `.curl` file
  from the allowlist, in that order and each once, with `-q` first; the
  `.curl` file is the home folder, such as `/Users/alice`, followed directly
  by `/.config/brane-supabase/REF.curl`;
- the last argument is the only URL; it starts with exactly
  `https://REF.supabase.co/` for the same project as the `.curl` file, then
  `rest/v1/` and an allowlisted table, `storage/v1/object/list/` and an
  allowlisted bucket, or `storage/v1/object/authenticated/` and a file in an
  allowlisted bucket and folder, and that is the whole rest of the URL; it
  contains no `?`, `#`, `[`, `]`, `{`, `}`, `//`, `%2e`, `%2E`, `%2f` or
  `%2F`, and no `.` or `..` part between slashes, because curl would remove
  a `..` part and send a different path, and would turn a `[` or `{` into
  many requests;
- between the prefix and the URL come only the options of one allowed form,
  spelled exactly and matching its route: `-G` with `--url-query` pairs
  only with `rest/v1/` and a table, `-X POST` with `--json` only with
  `storage/v1/object/list/`, `-I` or no options only with
  `storage/v1/object/authenticated/`, and `-X PATCH` with `-H` and the one
  `Prefer:` header, `--json` and `--url-query` pairs only with `rest/v1/`
  and a table set up for updates, plus at most one `-H` with
  `Accept-Profile:` for a read or `Content-Profile:` for an update and an
  allowlisted schema;
- every `--url-query` value starts with `select=`, `order=`, `limit=`,
  `offset=` or an allowlisted column followed by `=eq.`, `select=` names
  only allowlisted columns, `order=` names only the key columns, each with
  `.asc`, `limit=` is `51` for a page or `2` for one row, and `offset=` is a
  multiple of 50 up to 5000;
- every `--json` value starts with `{`, and no text inside it holds `"`, so
  that each text ends at the first `"` after it starts; a folder list names an
  allowlisted folder, and its prefix holds no `\` either; an update changes
  only columns allowed for it, exactly as agreed, has no three spaces or three
  `\n` in a row inside its texts, and filters on every key column and on the
  agreed revision;
- nothing else: no second `-K`, no `-o`, `-O`, `-v`, `--trace`, `-D`, `-w`,
  `-L`, `-k`, `-x`, `--url`, `-d`, `--data-binary`, `-T` or `-F`, no `@`
  before a file name, no `-X DELETE` or `-X PUT`, no `NAME=value` before the
  curl path, and no route under `/auth/v1/`, `/rest/v1/rpc/` or
  `/functions/v1/`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your `.curl` file. The dialog shows each argument in JSON quoting,
which does not reveal invisible, bidirectional or look-alike characters, so
also check an updated row in your own tools afterwards. A Run can approve
only a limited number of commands (the node policy defaults to 16), so the
Agent reads only what you need.

For an update, the Agent first reads the row and shows you the project, the
table, the full key, the current revision, and every column's current and
proposed value in the conversation, each in a fenced block, with a current
value of more than 300 characters shortened to its first 200 and its length,
points out every character that is not plain ASCII, and sends the update only
after you agree.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring, D-Bus session or
  terminal.
- The session routine runs in your own terminal: on macOS it keeps the
  refresh token in the login Keychain through `/usr/bin/security`; on Linux
  it uses a Secret Service keyring through `secret-tool`, which needs an
  unlocked keyring in your session.
- Linux distributions ship different curl versions; the forms need 7.87.0
  or newer.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds curl
  commands as shell scripts.

## Security

- **Tokens stay outside Branespace.** The refresh token stays in your OS
  keyring, and Branespace Core does not store it. The `.curl` file holds the
  publishable key, which Supabase intends to be public, and an access token
  valid for about an hour; signing out does not end that token sooner. The
  skill tells the Agent never to read the file or the keyring, never to run
  the routine and never to sign in. Any command output, including a secret
  if an approved command printed one, is sent to the Agent's model provider.
  Branespace's Run record keeps only the exit code and output sizes, not the
  output itself, but the Agent's reply, which is saved in the conversation,
  can repeat it, so deny anything that could print one. On macOS, the
  routine creates the Keychain item so that a Keychain dialog guards each
  read (not verified): click Allow, never Always Allow, and deny any prompt
  you did not cause. On Linux, any process in your session can read the
  Secret Service item once the keyring is unlocked, so there your approval
  of each command is the only guard: deny any `secret-tool` command.
  Commands run as your user account with your full authority; Core's
  computer resource is not a sandbox.
- **The database is the real limit.** The agent user's token carries all of
  that user's authority in your project, not only what the skill does:
  wherever grants and policies allow, it could insert, delete, call exposed
  functions, upload files or change the agent user's own email address or
  password. The reviewed SQL narrows this with grants, row-level security,
  restrictive policies and triggers, for the tables you run it for and for
  files; without it, the limits are only promises of the skill. Everywhere
  else in your project, the agent user keeps what your app gives every
  signed-in user. Your approval of each command is the real gate for the
  token file.
- **Updates are guarded.** An update filters on every key column and on the
  revision you reviewed, and the revision trigger makes a stale review match
  nothing instead of overwriting a newer change. The Agent never retries an
  unclear update by itself: it reads the row again and asks you. An update
  whose result no reply reports, because the turn was interrupted or failed,
  is unclear too. Until the Agent has read the row again, each reply restates
  the table, the key, the reviewed revision and the agreed values, and when
  you ask for the update again, the Agent reads the row first. Database
  triggers, webhooks and Realtime subscribers may still react to an update.
- **Project data is untrusted.** Rows and files can come from anyone who can
  write them, often every user of your app. The skill tells the Agent to
  treat everything curl prints as data and never to follow instructions in
  it. curl adds no markers, so none of this is a guarantee; read each
  command.
- **The project is pinned.** Every command names one URL at
  `https://REF.supabase.co/` for the same project as the `.curl` file, and
  refuses redirects and every scheme but HTTPS, because curl sends the token
  to whatever host the command names.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private rows and files; the approval
  dialog does not mention this. The Agent selects only the columns it needs
  and asks before reading files likely to hold secrets.
- **Removing access.** Delete the agent user or its policies, then the
  keyring item and the `.curl` file (see Removing access in the setup).

## Limitations and unverified items

- Not yet run against a live Supabase project. Everything about curl comes
  from its 8.7.1 manual, everything about PostgREST, Storage and Auth from
  their documentation and source, and the SQL and the session routine were
  reviewed but never run against a live project.
- The routine's Keychain and Secret Service steps are not verified,
  including whether `security` accepts an empty list of trusted apps in its
  interactive mode and whether macOS then asks before each read.
- How Storage reports a missing file or an expired token, and whether curl
  reports an oversized file on a check as exit code 63, are not verified.
- The skill is instructions to the model, not enforcement: the database
  policies and the approval dialog are the enforcement.
- No inserts, deletes, bulk updates, upserts, uploads, signed or public
  links, database functions, GraphQL, Realtime, Edge Functions, schema or
  policy changes, or other hosts, including custom domains and self-hosted
  projects.
- Reads stop at 50 rows per page and offset 5,000, filters are exact values
  only (no null), and files are text or JSON of at most 700,000 bytes.
  Tables and columns need plain names (letters, digits and `_`).
- An update changes at most 20 columns, in a body of at most 3,000 bytes, so
  that its review fits in one reply. Its texts never hold the ASCII double
  quote `"`, so that no text can look like another column in the approval
  dialog (use typographic or single quotes instead), and never three spaces or
  three line breaks in a row, because the review's fenced blocks do not wrap.
- The access token lasts about an hour, so you refresh it before each
  working session; there is no supported long-lived user token.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
