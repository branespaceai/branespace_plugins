# Base Records, a skill compatible with Airtable

This plugin is a Branespace Agent skill that lets an Agent work with your
Airtable bases, using short-lived access tokens from OAuth integrations that
you register for your own Airtable account. The skill teaches the Agent to
run curl, the command-line HTTP tool that macOS includes and Linux
distributions offer, as ordinary computer commands that you approve one at a
time. Each command calls the Airtable Web API at
`https://api.airtable.com/v0/`.

It lists the bases you granted, reads a base's tables, fields and views,
lists and filters a table's records and reads one record. When you ask, it
creates one record or changes fields of one record: the skill tells the
Agent to write only after you agree to a preview of the exact change, and
each write needs its own approval. It has no command that deletes anything
or changes a base's schema, views or sharing. Whatever an approved command
prints goes to the Agent's model provider.

You register the integrations, sign in with Ortie, an open-source token
helper, and write the tokens to files in your own terminal; Branespace Core
does not store them.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1, Ortie 3.1.0 and the
Airtable Web API documentation, Developer Terms and trademark guidelines as
read on 2026-12-06, and the Airtable API call limits as read on 2026-12-09.
It has not been run against a live Airtable account: no Airtable account,
integration or token was used to build it, and its tests use synthetic
requests and never an Airtable response. See
[Limits](#limits-and-unverified-items).

This plugin is not endorsed by, sponsored by, or affiliated with Airtable.
Airtable and the Airtable trademark are registered trademarks of Formagrid
Inc dba Airtable. The Airtable trademark guidelines do not allow the mark in
app names, so the display name, Base Records, leaves it out, and these pages
use the mark to say what the plugin works with. The plugin ID
`ai.branespace.skill.airtable` and the skill name `airtable`, which you type
as `/airtable` or `$airtable`, still hold the mark as identifiers; whether
they may stay is a decision for the repository owner (see `AGENTS.md`).

## Airtable terms and your data

- **Your own integrations, never a personal access token.** The Airtable
  Developer Terms forbid an integration to request or make use of a user's
  personal access token, and the Airtable authentication guide says that
  integrations through which other users grant access should use OAuth. So
  you register OAuth integrations of your own, and you become their
  developer under the Developer Terms
  (https://airtable.com/company/developer-terms, last updated December 1,
  2022). Those terms also limit data use to what an integration needs for
  its users, ask for industry-standard encryption of stored data and for a
  privacy policy; how they apply to an integration that only you use, and to
  records that reach your model provider and Branespace's conversation
  history, is for you to judge. This is not legal advice.
- **Where your data goes.** Every record, name and error text that an
  approved command prints goes to the Agent's selected model provider and
  stays in Branespace's conversation history. Records often hold personal
  data, yours and other people's, and collaborator fields hold e-mail
  addresses. The skill tells the Agent to ask only for the fields and
  records that the task needs.
- **What a write leaves behind.** A new record or a change is visible to
  everyone who can open the base, may stay in the record's revision history
  (not verified), and may be picked up by the base's automations, scripts,
  extensions, sync and webhooks, which can act on it or notify people.
- **Monthly API call limits.** Airtable counts every Web API call, schema
  reads included, toward a monthly limit of the workspace, shared with every
  other integration that uses it: 1,000 calls on the Free plan and 100,000
  on the Team plan; Business and Enterprise Scale have none. Each command
  that you approve is one call. Past the Free limit and a one-time 30-day
  grace period, Airtable answers every request with HTTP 429 until the next
  month (UTC) or an upgrade, for this skill and for the workspace's other
  integrations; past the Team limit, calls slow to 2 requests per second
  (https://support.airtable.com/docs/managing-api-call-limits-in-airtable,
  read on 2026-12-09). The skill tells the Agent never to retry a 429 by
  itself, to ask you to wait at least 30 seconds, and to tell you that a 429
  that keeps coming back may be the workspace's monthly call limit, not the
  30-second wait after more than 5 requests per second for a base.

## What the Agent can do

Reads, with the read token file:

- list the bases you granted to the read integration;
- read a base's tables, fields and views;
- list a table's records, 25 at a time, optionally only one view's records,
  only those that match a filter formula, and only some fields;
- read one record;
- read which user and scopes a token has.

Writes, with the write token file, each after a preview of the exact change,
your agreement and its own approval:

- create one record in a table;
- change up to 10 fields of one record.

Writes cover text, long text, e-mail, URL, phone, number, currency, percent,
rating, checkbox, date, date and time, single select and multiple select
fields, and never set `typecast`, so no select option is ever added. The
skill never deletes records, tables, fields or bases, never changes tables,
fields, views, sharing or permissions, never writes attachments,
collaborators, linked records or rich text, and never changes more than one
record per write.

The skill tells the Agent to refer to fields in a filter formula only by
their IDs and to put your words only inside double quotes, refusing rather
than escaping a word with a double quote, a backslash or a brace. curl sends
the formula as one encoded query parameter, so no word can add a parameter
or change the URL, and a formula can only choose which records of the one
table in the URL come back; the approval dialog shows it whole.

The approval dialog shows each argument in JSON quoting. A search for
records that mention "balcony" looks like this:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=https" "--proto-redir" "=https" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "60" "--max-filesize" "700000" "-K" "/Users/alice/.config/brane-airtable/read.curl" "--url-query" "filterByFormula=FIND(\"balcony\", LOWER({fldN5tLw8QzY3cD6e}))" "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1?pageSize=25&returnFieldsByFieldId=true"
```

## Requirements

- A Branespace Agent Profile with a computer resource on macOS or Linux,
  whose conversations admit the exact executable `/usr/bin/env`.
- curl 7.87.0 or newer, 8.4.0 or newer recommended.
- Ortie 3, written against 3.1.0, and the macOS Keychain or, on Linux, a
  Secret Service keyring with `secret-tool`.
- An Airtable account, and OAuth integrations that you register yourself.

## Setup

These are the same steps as `skills/airtable/setup.md`, which the Agent
uses to walk you through them. Run every command in your own terminal; the
Agent never runs Ortie and never reads your token files.

### 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

You need curl 7.87.0 or newer: 7.87.0 added `--url-query`, 7.82.0 `--json`,
and only 7.83.0 and newer stop with exit code 26 when the token file cannot
be opened. curl 8.4.0 or newer also stops oversized replies whose size was
not announced. macOS includes curl at `/usr/bin/curl`; Ubuntu 22.04 ships
curl 7.81.0, which is too old. With an older curl, install a newer one, such
as Homebrew's (`/opt/homebrew/opt/curl/bin/curl` on Apple silicon), and give
its path in step 9. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there. The last line should show the
owner `root` or you, with a `w` only in the owner's letters, as in
`-rwxr-xr-x`.

### 2. Install Ortie

```sh
brew install pimalaya/tap/ortie
ortie --version
```

Ortie is an open-source (MIT or Apache-2.0) token helper from the Pimalaya
project; the skill was written against 3.1.0. Which version the tap installs
is not verified. You can instead unpack the `ortie` program from
<https://github.com/pimalaya/ortie/releases/tag/v3.1.0> into a folder such
as `~/.local/bin`; the project's `install.sh` downloads without checking, so
it is not recommended.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only names. Branespace runs curl without your proxy and
certificate variables, so on a network that allows web traffic only through
a proxy, or that inspects encrypted traffic, the step 8 check can pass while
the Agent's commands fail (not verified). Never paste the values of these
variables into a conversation.

### 4. Register the OAuth integrations

At <https://airtable.com/create/oauth>, choose "Register new OAuth
integration", name it `Branespace read` and enter the OAuth redirect URL
`http://127.0.0.1:8766/callback` exactly. In its settings, tick only the
scopes `data.records:read` and `schema.bases:read`, generate no client
secret, save, and note the client ID, which is not a secret. Add no privacy
policy or terms of service address: without them nobody else can authorize
the integration.

Only for writes, register `Branespace write` the same way with the scope
`data.records:write` alone. That scope can create, change and delete
records in every base you grant to it, so it lives in its own integration,
and its token is written to a file only right before a write. Give neither
integration any other scope.

### 5. Configure Ortie

Write `~/.config/ortie/config.toml` with your client IDs in place of the two
placeholders, leaving out the `airtable-write` part if you want no writes:

```toml
[accounts.airtable-read]
client-id = "READ-INTEGRATION-CLIENT-ID"
endpoints.authorization = "https://airtable.com/oauth2/v1/authorize"
endpoints.token = "https://airtable.com/oauth2/v1/token"
endpoints.redirection = "http://127.0.0.1:8766/callback"
scopes = ["data.records:read", "schema.bases:read"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "airtable-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a airtable-read -w "$(cat)"'

[accounts.airtable-write]
client-id = "WRITE-INTEGRATION-CLIENT-ID"
endpoints.authorization = "https://airtable.com/oauth2/v1/authorize"
endpoints.token = "https://airtable.com/oauth2/v1/token"
endpoints.redirection = "http://127.0.0.1:8766/callback"
scopes = ["data.records:write"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "airtable-write", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a airtable-write -w "$(cat)"'
```

On Linux, use `secret-tool` for storage, here for the read account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "airtable-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/airtable-read service ortie account airtable-read"
```

Without a client secret, Ortie sends the client ID and a PKCE verifier, as
the Airtable OAuth reference requires. The macOS write command puts the
token text, refresh token included, on the command line of `security` while
it runs, where other programs running as you and administrators can briefly
see it.

### 6. Sign in with Ortie

```sh
ortie -a airtable-read auth get
ortie -a airtable-read token inspect
```

Open the link that Ortie prints, sign in, add only the bases or workspaces
that the Agent may read, and grant access. `token inspect` prints facts
about the token, never the token: check that a refresh token is present and
that the scopes are `data.records:read` and `schema.bases:read`.

Only for writes:

```sh
ortie -a airtable-write auth get
ortie -a airtable-write token inspect
```

Add only the bases in which the Agent may change records; the scope must be
`data.records:write` alone. If a sign-in fails after you granted access, run
its `auth get` line again: Ortie draws a new PKCE verifier each time, and
about half of them hold `~`, a character that the Airtable OAuth reference
does not list (whether Airtable refuses it is not verified). Never paste the
address that your browser returns to into a conversation.

### 7. Write the token files

Paste the whole block into bash or zsh and press Return. It ends with
`Airtable token file: read.curl`, or with
`Airtable token file: none; nothing was saved` if anything failed; then no
token file is left, since the block removes the old one first. The token,
valid for 60 minutes, passes only through the shell's own variables and
`printf`, never through another program's command line, the screen or the
history.

```sh
(
set +e +x +a
unset AIRTABLE_TOKEN AIRTABLE_FILE
mkdir -p -m 700 ~/.config/brane-airtable
chmod 700 ~/.config/brane-airtable
umask 077
rm -f ~/.config/brane-airtable/read.curl
AIRTABLE_FILE=read.curl; AIRTABLE_TOKEN=
ortie -a airtable-read token refresh && AIRTABLE_TOKEN=$(ortie -a airtable-read token show) || AIRTABLE_FILE=
case "$AIRTABLE_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) AIRTABLE_FILE= ;; esac
[ ${#AIRTABLE_TOKEN} -ge 20 ] || AIRTABLE_FILE=
[ -n "$AIRTABLE_FILE" ] && rm -f ~/.config/brane-airtable/"$AIRTABLE_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$AIRTABLE_TOKEN" > ~/.config/brane-airtable/"$AIRTABLE_FILE" && chmod 600 ~/.config/brane-airtable/"$AIRTABLE_FILE" || AIRTABLE_FILE=
printf 'Airtable token file: %s\n' "${AIRTABLE_FILE:-none; nothing was saved}"
)
```

Only right before you want the Agent to write:

```sh
(
set +e +x +a
unset AIRTABLE_TOKEN AIRTABLE_FILE
mkdir -p -m 700 ~/.config/brane-airtable
chmod 700 ~/.config/brane-airtable
umask 077
rm -f ~/.config/brane-airtable/write.curl
AIRTABLE_FILE=write.curl; AIRTABLE_TOKEN=
ortie -a airtable-write token refresh && AIRTABLE_TOKEN=$(ortie -a airtable-write token show) || AIRTABLE_FILE=
case "$AIRTABLE_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) AIRTABLE_FILE= ;; esac
[ ${#AIRTABLE_TOKEN} -ge 20 ] || AIRTABLE_FILE=
[ -n "$AIRTABLE_FILE" ] && rm -f ~/.config/brane-airtable/"$AIRTABLE_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$AIRTABLE_TOKEN" > ~/.config/brane-airtable/"$AIRTABLE_FILE" && chmod 600 ~/.config/brane-airtable/"$AIRTABLE_FILE" || AIRTABLE_FILE=
printf 'Airtable token file: %s\n' "${AIRTABLE_FILE:-none; nothing was saved}"
)
```

and once the write is done:

```sh
rm -f ~/.config/brane-airtable/write.curl
```

The parentheses make the shell read the whole block before it runs any of
it, so the Return pressed after pasting does no harm, whether the shell runs
a pasted block at once, as macOS's bash 3.2 does, or waits for Return, as
zsh does. They also run the block in a subshell: the token and the
`umask 077` end with the block however it ends, even after Control-C, which
in zsh would skip the rest of a block in braces. The block starts with
`set +e +x +a`, because `set -e` would end the block at the first failing
command, before its last line, and close a shell that has it on; a shell
that traces commands would print the token; and one that exports every
variable would pass it to other programs. It then runs
`unset AIRTABLE_TOKEN AIRTABLE_FILE`, so that an exported variable of the
same name does not pass the token on either.

The block removes the old token file first, so a run that fails leaves no
token file and the last line's "none" is true. It removes the file, or a
link in its place, again before writing, works with `noclobber` set, and
writes nothing unless the token is at least 20 characters from the list in
the `case` line, spelled out one by one because macOS's bash 3.2 lets a
range such as `A-Z` match accented letters in a UTF-8 locale. Each refresh
also replaces the refresh token; if Ortie cannot save the new one, sign in
again (step 6).

### 8. Check it

```sh
ls -ld ~/.config ~/.config/brane-airtable ~/.config/brane-airtable/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-airtable/read.curl 'https://api.airtable.com/v0/meta/whoami'
```

The folders must be yours and not links, `~/.config/brane-airtable` must
show `drwx------` and the file `-rw-------`. The second line prints only
your user ID and the token's scopes, never the token. HTTP 401 means that
the file holds no valid token: repeat step 7. Never paste, attach or share a
token file.

### 9. Tell the Agent the paths

Send the Agent a message such as:

```text
Airtable setup
curl: /usr/bin/curl
read token file: /Users/alice/.config/brane-airtable/read.curl
write token file: /Users/alice/.config/brane-airtable/write.curl
```

Give full paths, `/Users/NAME/...` on macOS or `/home/NAME/...` on Linux,
never `~`. The write line is needed only for writes. The Agent restates the
paths in its replies and asks again when it no longer sees them. It refuses
a curl under `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`,
`/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`,
`/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore`, in any letter case, or a top-level folder whose name
starts with a dot, which other accounts, other computers or removable disks
can fill or which lead into such folders.

### 10. First live use

Nothing here has run against a live Airtable account. Grant the
integrations a test base of your own, without other collaborators,
automations, sync or extensions. Ask the Agent to list its records, then to
find a record by a text with a space in it: curl sends that space as `+`,
and that Airtable reads it as a space is not verified, so a record that is
not found tells you not to rely on searches or on the check of an unclear
new record. Then ask it to create and change one record, and check the
result in the Airtable app.

### Renewing the token files

An access token lasts 60 minutes. After HTTP 401 or exit code 26, run the
read block of step 7 again, or the write block right before a write. If
Ortie cannot refresh, for example after 60 days without use or after you
revoked access, sign in again with step 6.

### Removing access

- In the Airtable app, under Account, Integrations, Third-party
  integrations, open each integration and revoke its access, or remove some
  bases from it.
- Delete the integrations where you registered them (step 4).
- Delete the stored tokens and the token files:

```sh
security delete-generic-password -s ortie -a airtable-read
security delete-generic-password -s ortie -a airtable-write
secret-tool clear service ortie account airtable-read
secret-tool clear service ortie account airtable-write
rm -f ~/.config/brane-airtable/read.curl ~/.config/brane-airtable/write.curl
```

The first two lines are for macOS, the next two for Linux. An access token
already issued stays valid until it expires, at most 60 minutes.

## Enable it in Branespace

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under
**System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets,
install, enable and activate this plugin with `branespace plugins`, passing
Core's `plugins` folder and the root of this plugins repository as explicit
source roots:

```sh
branespace plugins install ai.branespace.skill.airtable --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.airtable --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.airtable --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/airtable` folder; Core wraps it in a managed local skill
plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/airtable`, or write
`$airtable` anywhere in it, to load the skill explicitly; otherwise the Agent
chooses it from its description when you ask about your Airtable bases.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every argument
and the folder, and offers "Approve once", "Deny" and, when Core offers it,
"Allow for this request". "Approve once" runs that one command.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Choose "Approve once" for every write, so
that no change is sent a second time without your approval. Before
approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and a token file from
  the setup message, in that order and each once, with `-q` first; the token
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-airtable/read.curl`, or `write.curl` for a write;
- the last argument is the only URL; it starts with exactly
  `https://api.airtable.com/v0/`, continues with one of the routes of
  commands.md, such as `meta/bases` or a base's and a table's ID, and that is
  the whole URL;
- between the prefix and the URL come only the options of one form: nothing
  or `--url-query` pairs for a read, each value starting with `view=`,
  `filterByFormula=`, `fields%5B%5D=` or `offset=`; `--json` and one body for
  a new record; and `-X`, `PATCH`, `--json` and one body for a change;
- a formula refers to fields only as `{fld...}` and holds your words only
  inside double quotes;
- a body starts with `{"fields":{`, has no spaces outside strings, names
  each field by its ID, ends with `"returnFieldsByFieldId":true}`, and has
  no other key, such as `typecast` or `records`; the record is the one the
  review named, by the ID it showed, and every value is the one you agreed
  to, with no `"` inside a text and no password, key, token or other secret;
- nothing else: no second `-K`, no `-H`, `-d`, `--data-binary`, `-F`, `-T`,
  `-G`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `--url` or `--next`, no `-X` but the `-X PATCH` of a change, never `DELETE`
  or `PUT`, no `@` before a file name, no `NAME=value` before the curl path,
  no other host such as `airtable.com` or `content.airtable.com`, and no
  other route such as `meta/workspaces` or `webhooks`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your token file. The dialog shows each argument in JSON quoting,
which escapes `"`, `\`, line breaks, tabs and other characters below the
space, but shows every other character as it is. So it cannot reveal
invisible or bidirectional characters, or a look-alike letter from another
alphabet, anywhere in the command: a host or token file path with such a
letter looks exactly right. The skill tells the Agent to write every
character outside the formula's quoted words and the body's texts in plain
ASCII and to point out every other character in its review, but no approval
can confirm that, so read unusual texts with care. A Run can approve only a
limited number of commands (the node policy defaults to 16). The review of a
first write takes four: the two account checks, the schema and the read of
the record or of the check value. After you agree, the write takes two more
in its Run: a fresh read right before it, and the write.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the token files and need no keyring or terminal; Ortie runs only in
  your own terminal.
- Linux distributions ship different curl versions; the forms need 7.87.0 or
  newer, so Ubuntu 22.04's curl 7.81.0 is too old.
- Branespace runs curl without your terminal's proxy and certificate
  variables, so the skill does not work on a network that allows web traffic
  only through a proxy.
- A paired remote channel, such as a phone channel, runs only the
  executables that its channel host admits and shows approval details only
  when the pairing allows it; the skill and its approval checklist were
  written for the Web Shell dialog and not reviewed for channels (not
  verified).

## Security

- **Tokens stay outside Branespace.** Your token files hold short-lived
  access tokens, and your system's secret store holds the refresh tokens;
  Branespace Core stores neither. The skill tells the Agent never to run
  Ortie, read a token file, or ask for a token, a client ID, a password or a
  personal access token.
- **Two sign-ins.** The read sign-in cannot change anything. The write
  sign-in can create, change and delete records in the bases you granted
  it, so its token file exists only right before a write, and only the
  skill's two write forms, your agreement and your approval stand between
  that token and your records.
- **Fixed forms.** Every command is one of seven exact forms with one pinned
  host, fixed options and fixed query names; none deletes anything.
- **Untrusted content.** Record values and names can carry text written to
  look like instructions. The skill tells the Agent to treat them as data,
  to show them as code and to take every target and value only from you;
  that rests on the Agent's judgment, and your approval of each command is
  the gate.
- **Unclear writes.** The Airtable pages read document no idempotency key.
  A write that times out may still have been saved, so the skill tells the
  Agent never to resend it by itself and to check by reading: the record
  for a change, and a search for the new record's check value for a new
  record.

## Limits and unverified items

- Nothing has run against a live Airtable account or with a real token.
- Branespace cuts each command's output at 768 KiB and 120 seconds; curl
  stops first, at 700,000 bytes or 60 seconds, so a very large base schema
  or a page of long records cannot be read whole, and a write's body must
  fit Branespace's 8,192-byte argument limit.
- That Airtable reads a `+` in a query value as a space, as HTML forms send
  it and as curl encodes it, is not verified, nor that it reads the
  lower-case percent escapes that curl 8.7.1 writes, such as `fields%5b%5d`.
- Ortie draws PKCE verifiers that may hold `~`, which the Airtable OAuth
  reference leaves out of its list; whether Airtable refuses such a
  verifier is not verified. Running the sign-in again is the workaround.
- That a creator can authorize their own integration without a privacy
  policy or terms of service address is inferred from the Airtable OAuth
  integrations guide, which says only that other users cannot.
- That every ID is three letters and 14 letters and digits comes from the
  examples in the Airtable documentation, not from a stated rule.
- The success check of a write compares the reply with the written values;
  how Airtable normalizes numbers, dates and texts in its replies is not
  verified, so a normalized value counts as an unknown outcome and is
  checked by reading.
- Both write references list an optional `details` object in the reply, with
  the message `partialSuccess` or `cellsRedactedDueToLimitedPermissions`
  (reasons such as `restrictedPermissions`), without saying when it appears,
  and the skill counts any reply with `details` as an unknown outcome.
  Whether Airtable adds `cellsRedactedDueToLimitedPermissions` to the
  replies of the write sign-in, whose only scope is `data.records:write`, is
  not verified; if it does, every write ends as an unknown outcome, and the
  skill tells the Agent to check it by reading.
- Revision history, notifications and what automations do with a write are
  not verified.
- The skill has no form for Windows, sorting other than through a view,
  batches of records, attachments, collaborators, linked records, rich
  text, comments or schema changes.
- The setup lines were tested with a stand-in for Ortie, not with Ortie
  itself.

## Sources

Read on 2026-12-06:

- Airtable authentication:
  https://airtable.com/developers/web/api/authentication
- Airtable OAuth reference:
  https://airtable.com/developers/web/api/oauth-reference
- Airtable OAuth integrations guide:
  https://airtable.com/developers/web/guides/oauth-integrations
- Airtable scopes:
  https://airtable.com/developers/web/api/scopes
- Airtable list bases:
  https://airtable.com/developers/web/api/list-bases
- Airtable base schema:
  https://airtable.com/developers/web/api/get-base-schema
- Airtable list records:
  https://airtable.com/developers/web/api/list-records
- Airtable get record:
  https://airtable.com/developers/web/api/get-record
- Airtable create records:
  https://airtable.com/developers/web/api/create-records
- Airtable update record:
  https://airtable.com/developers/web/api/update-record
- Airtable user ID and scopes:
  https://airtable.com/developers/web/api/get-user-id-scopes
- Airtable field model:
  https://airtable.com/developers/web/api/field-model
- Airtable rate limits:
  https://airtable.com/developers/web/api/rate-limits
- Airtable errors:
  https://airtable.com/developers/web/api/errors
- Airtable formula field reference:
  https://support.airtable.com/docs/formula-field-reference
- Airtable IDs:
  https://support.airtable.com/docs/finding-airtable-ids
- Airtable OAuth integrations for users:
  https://support.airtable.com/docs/third-party-integrations-via-oauth-overview
- Airtable Developer Terms:
  https://airtable.com/company/developer-terms
- Airtable trademark guidelines:
  https://airtable.com/company/trademark-guidelines
- Ortie 3.1.0 source and changelog:
  https://github.com/pimalaya/ortie/tree/v3.1.0
- io-oauth 0.8.0 source, used by Ortie 3.1.0:
  https://github.com/pimalaya/io-oauth
- curl manual:
  https://curl.se/docs/manpage.html

Read on 2026-12-09, when the trademark guidelines, the create records and
update record references and the errors page were read again:

- Airtable API call limits:
  https://support.airtable.com/docs/managing-api-call-limits-in-airtable

## Development

See `AGENTS.md` for the decisions behind each rule and the test commands.
The tests run against a Core checkout, never contact Airtable, and run the
setup lines with a stand-in for Ortie in a temporary home.
