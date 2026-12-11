# ActiveCampaign skill

This plugin is a Branespace Agent skill that lets an Agent work with
contacts, deals and notes in your ActiveCampaign account, using your own
ActiveCampaign API key. The skill teaches the Agent to run curl, the
command-line HTTP tool that macOS includes and Linux distributions offer, as
ordinary computer commands that you approve one at a time. Each command calls
ActiveCampaign's API version 3 at your account's own address, such as
`https://example.api-us1.com`.

It searches and reads contacts, deals and their notes, lists your pipelines
and users, and, only after you agree to a preview of the exact values,
creates or updates a contact, creates or updates a deal, or adds a note to a
contact or a deal. Contact records are personal data about other people, and
whatever an approved command prints goes to the Agent's model provider.

You create the key file in your own terminal; Branespace Core does not store
the key.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1 and ActiveCampaign's API
version 3 reference as read on 2026-12-06. It has not been run against a live
ActiveCampaign account: no account or key was used to build it, and its tests
use synthetic requests and the replies documented in ActiveCampaign's
reference, never a live response. See
[Limits](#limits-and-unverified-items).

## Personal data

Contacts are people, mostly outside your organization. A contact's record
holds their name, email address and phone, and also IP addresses, browser
details and locations that ActiveCampaign collected; deals and notes describe
your dealings with them; and the users list holds your colleagues' names,
email addresses and phone numbers.

- **To ActiveCampaign** go your key, your searches, the IDs you work with and
  every value you write, to your account's address.
- **To the Agent's model provider** goes everything curl prints: search
  results, contact records with their deals, custom field values, IP
  addresses and locations, notes and the users list. The approval dialog does
  not say so. The Agent's replies are also saved in the conversation.
- The skill tells the Agent to read only what a request needs, to show only
  the fields you need, and to repeat IP addresses, browser details,
  locations, phone numbers of users or their signatures only when you ask.
  That rests on the Agent's judgement, so it is not a guarantee.

Before you use the skill with real contacts, check that your organization's
privacy obligations allow sending their records to the Agent's model
provider. This is not legal advice.

## What the Agent can do

- Search contacts by name, email address, phone or account name, 20 at a
  time and at most 80 per search; a full email address finds only that
  contact. Read one contact, with its deals, custom field values and
  locations, or its notes.
- Search deals by title, contact or organization, 20 at a time, and read one
  deal or its notes.
- List your pipelines with their stages, and your account's users, to choose
  a stage or an owner.
- Create a contact with an email address and, optionally, a first name, last
  name and phone; change a contact's first name, last name or phone.
- Create a deal with a title, value, currency, primary contact, pipeline,
  stage, owner and an optional description; change a deal's title, value,
  stage or owner.
- Add a note to a contact or a deal.

Each write first gets a preview in the conversation, with the exact values in
plain text blocks, and then needs its own approval. A new deal's description
and every note end with a marker, `[branespace-activecampaign:` followed by 32
random hexadecimal characters and `]`, which lets the Agent check by reading
whether a write whose outcome is unclear was saved. Texts cannot hold the
straight double quote `"` or `<` and `>`, and no emoji or other character
above U+FFFF: ActiveCampaign refuses such a character in a deal title and
removes emoji from contact notes. The skill tells the Agent to suggest other
wording and to say so in the preview.

It never deletes or merges anything, never sends or schedules campaigns,
emails or SMS, never starts, stops or edits automations, never changes lists,
tags, consent, custom fields, a contact's email address or a deal's status,
pipeline or primary contact, and never reads or resets your API key.

Every command it runs has this shape, shown here as the approval dialog shows
it, each argument in JSON quoting, with MARKER in place of the 32 random
hexadecimal characters of a new marker:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=https" "--proto-redir" "=https" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "90" "--max-filesize" "700000" "-K" "/Users/alice/.config/brane-activecampaign/activecampaign.curl" "--json" "{\"note\":{\"note\":\"Called about the renewal.\\n\\n[branespace-activecampaign:MARKER]\"}}" "https://example.api-us1.com/api/3/contacts/42/notes"
```

The allowed forms are `ME`, `USERS`, `PIPELINES`, `SEARCH_CONTACTS`,
`CONTACT`, `CONTACT_NOTES`, `SEARCH_DEALS`, `DEAL`, `DEAL_NOTES`,
`CREATE_CONTACT`, `UPDATE_CONTACT`, `CREATE_DEAL`, `UPDATE_DEAL`,
`ADD_CONTACT_NOTE` and `ADD_DEAL_NOTE`. Every form starts with the same fixed
curl prefix and ends with one URL at your account's address; the writes send
one body with fixed keys. The exact forms are in
[skills/activecampaign/commands.md](skills/activecampaign/commands.md).

## What a write can set off

A write changes your shared account, and others react to it. ActiveCampaign's
webhooks report contact updates, contact notes, new deals, deal changes and
deal notes to the addresses your account set up; a webhook runs for a change
that an API call causes when its initiation options include "By the API".
ActiveCampaign's deal notifications, which each user of your account can turn
on, may email users, such as a deal's owner, about new deals and deal
changes; whether a change made through the API sends them is not verified.
Your account's automations can start on changes such as a contact field or a
deal's stage, owner or value, and an automation can send emails or SMS,
change lists and tags, or notify people. A new contact counts toward your
plan's contact limit; ActiveCampaign's help center, which could not be read
for this skill, says in its search listings that over the limit campaigns
that have not started do not send and automations skip their email actions,
and that auto-upgrade, if you turned it on, raises the limit and with it the
price (not verified). The skill never sends anything and never changes lists,
tags or consent itself, but it cannot see or stop what your automations,
webhooks and notifications do, so the skill tells the Agent to say so in
every preview. Check your automations before you let the Agent move deals
between stages.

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
- An ActiveCampaign account whose API address is on `api-us1.com`, ideally a
  dedicated user for the Agent, and a network that reaches ActiveCampaign's
  API without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and your
ActiveCampaign account. The skill tells the Agent never to run these steps or
read the file they write. The same steps are in
[skills/activecampaign/setup.md](skills/activecampaign/setup.md). Menu names
in ActiveCampaign come from its API reference and from pages that could not be
read for this skill, and may differ (not verified).

### 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
and like every curl from 7.83.0 on it stops with exit code 26 when the `-K`
file cannot be opened, where curl 7.82.0 carries on and sends the request
without the key, with no warning under the skill's `-sS`. curl 8.4.0 or
newer stops oversized responses more reliably; the skill was written against
curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux distributions ship
different versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the
skill has no other form for it. Core's computer resource runs on macOS, Linux
and Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

### 2. Create a dedicated user and copy its API address and key

ActiveCampaign's API reference says that each user has their own API key and
describes no scopes: the key can do whatever its user may do. The reference
answers HTTP 403 when the user lacks a permission, so your group permissions
also bind the key (inferred). So, if your plan allows another user, as an
administrator create a user group for the Agent, for example `Branespace`,
with only what the skill needs: adding and editing contacts, deals, adding
deal notes, the pipelines whose deals the Agent should work with, seeing all
deals if the Agent should find deals that other users own, and reassigning
deals only if the Agent should change owners. The reference names these
group permissions `pgContactAdd`, `pgContactEdit`, `pgDeal`, `pgDealNoteAdd`,
`pgDealListAll` and `pgDealReassign`; it does not describe `pgDealListAll`,
so that it means seeing all deals is inferred from its name. Without it, the
dedicated user finds and reads only the deals it owns, so deal searches miss
the deals of other users, and a check of an unclear new deal for another
owner stays incomplete. Give the group no permission to delete, merge, import
or export contacts, delete deals, manage pipelines, lists, tags, automations
or messages, or send anything, and no administrator rights.
Create a dedicated user in that group; whether it takes a paid seat depends
on your plan (not verified). Sign in as that user, open the settings and the
Developer tab, and copy the API URL and the key shown there; the reference
says that this URL is always the one to use. Never paste the key into a
conversation.

Without a dedicated user, the key is your own and can do everything you can,
including deleting contacts and sending campaigns, and only the skill's fixed
forms and your approval of each command limit it.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in your terminal. Branespace runs curl without them, so the Agent's
commands connect to ActiveCampaign directly and check its certificate with
curl's default certificate store. If a proxy name prints and your network
allows web traffic only through that proxy, or a certificate name prints
because your network inspects encrypted traffic, the step 5 check can pass in
your terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60;
not verified), and you cannot use the skill on that network. If nothing
prints, nothing changes. `CURL_HOME` does not matter: with `-q` first, curl
reads no `.curlrc` file. Values of these variables can contain passwords:
never paste them into a conversation.

### 4. Save the key in a curl configuration file

```sh
(
set +x +a; unset AC_KEY AC_FILE
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-activecampaign
chmod 700 ~/.config/brane-activecampaign
umask 077
AC_KEY=; while [ -z "$AC_KEY" ]; do printf 'ActiveCampaign API key (hidden), then Return: '; read -rs AC_KEY || { AC_KEY=; break; }; printf '\n'; case "$AC_KEY" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-]*) AC_KEY= ;; esac; [ ${#AC_KEY} -ge 20 ] || AC_KEY=; done
trap - TSTP
[ -n "$AC_KEY" ] && AC_FILE=activecampaign.curl || AC_FILE=
[ -n "$AC_FILE" ] && command rm -f ~/.config/brane-activecampaign/"$AC_FILE" && printf 'header = "Api-Token: %s"\n' "$AC_KEY" >| ~/.config/brane-activecampaign/"$AC_FILE" && chmod 600 ~/.config/brane-activecampaign/"$AC_FILE" || AC_FILE=
printf 'ActiveCampaign key file: %s\n' "${AC_FILE:-none; this key was not saved}"
)
```

The block is for bash or zsh: in ksh93, `read -rs` would show the key as it is
pasted and save it in your shell's history. Paste the whole block and press
Return. When it asks for the key, paste the key and press Return; nothing is
shown. Never paste the key before the block asks for it. At the prompt,
Control-Z does nothing, and Control-C cancels the block without saving
anything. When bash's `TMOUT`, which hardened servers often set, ends the wait
at the prompt, the block saves nothing. If bash's `TMOUT` ended the wait after
you had pasted the key but before you pressed Return, the key is now on your
shell's command line, shown: press Control-C, not Return, to drop it
(Control-U would keep it in the shell's kill ring, from which Control-Y brings
it back), then paste the block again. `(` and `)` make the shell read every
line before it runs any of them, so `read -rs` waits for the key even in a
shell that runs pasted lines one at a time, such as macOS's bash 3.2; without
them, `read` would take the next pasted line as the key, and the key pasted
afterwards would run as a command, shown on the screen and kept in the shell
history. They also run the block in a subshell, so the key and `umask 077` end
with it, even if you press Control-C at the prompt. In its first line,
`set +x +a` keeps a shell that traces its commands from showing the key and
one that exports every variable from handing it to `rm` and `chmod`, and
`unset` drops any variable of the same names, for this block only. Its second
line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in the block
only. `set +m` turns off job control in the block, which zsh leaves on there
when its `POSIX_JOBS` option is set: with job control on, `read` fails, and
zsh would refuse the trap that follows ("can't trap SIGTSTP in interactive
shells") and end the block at once, before its prompt. `trap '' TSTP` makes
Control-Z do nothing while the block waits (stopped there and resumed with
`fg`, the block would keep waiting while your terminal showed what you paste).
`trap - DEBUG` drops a DEBUG trap that the block inherited: in bash 5.1 and
5.2 with the `set -T` or `extdebug` option, that trap would hand the terminal
back to your shell after the block's `mkdir` and `chmod`, and the block would
show its prompt and stop there. Had the block ended at once under
`POSIX_JOBS`, or stopped at its prompt under such a DEBUG trap, a key you
pasted next would go to your shell, on the screen and into its history.
`ulimit -c 0` keeps the block from writing a core file, which would hold the
key, if your shell allows core files and Control-\ ends the block. The loop
around `read -rs` asks again after an empty line: zsh, the default shell on
macOS, waits for Return after a paste, while bash 3.2 may already be running
the block, so that Return does no harm. `umask 077` makes the new file
readable only by you. `read -rs` keeps the key off the screen and out of the
shell history. In the loop, `case` and the length check take a key of at least
20 characters, each an ASCII letter, a digit or a hyphen, and the loop asks
again for anything else. A space or a quote would break the file's line, and
`fg`, typed if you take the block for stopped after Control-Z, or a line of
the block pasted a second time (your clipboard usually still holds it) would
otherwise be taken as the key: the block would end, and the key you pasted
next, or the rest of the block, would go to your shell. Turned down, such
lines are read hidden and never run. ActiveCampaign does not document the
key's format or length, so the check is only this broad; the letters are
listed one by one, because a range such as `A-Z` can match accented letters in
some shells and locales; even so, bash with its `nocasematch` option set lets
through a few other letters whose lowercase form is listed, such as the Kelvin
sign. When `read` fails, as after Control-D, `AC_KEY=` clears what it read and
the loop ends, so the block saves nothing and an old key file stays as it was;
zsh would otherwise keep a key pasted without Return before Control-D, and the
block would save it. `trap - TSTP` lets Control-Z stop the block again once it
has the key: zsh lets `rm` and `chmod` stop at Control-Z while the block
ignores it, which leaves the block spinning until Control-C; stopped instead,
the block finishes after `fg`. Rarely, in zsh 5.9, your prompt does not come
back after that `fg`: a race in zsh itself, with or without the block's traps.
Control-C then ends the block, which may have removed your old key file
without writing the new one, or written the new one without saying so; running
the block again saves the key. `printf` is built into the shell (zsh and
bash), so the key is in no program's command line. The file holds exactly one
line, `header = "Api-Token: ..."`, which curl reads with `-K`. `command rm -f`
first removes an old key file, or a symbolic link in its place, so that the
new file is a regular file that `umask 077` creates readable only by you, and
`command` runs the `rm` program itself, not an `rm` alias or function of your
shell, such as a trash wrapper, which could keep the old key file in a trash
folder; `>|` writes it even when your shell's `noclobber` option is set; and
if removing it, writing it or `chmod 600` fails, `AC_FILE=` clears the name.
The last `printf` names the file written or says that no key was saved. The
lines hold no `!`, which zsh, the default shell on macOS, reads as a history
reference in an interactive terminal. Never put the key anywhere else: not
into an environment variable for Branespace, a URL, a command line, a prompt
or a conversation. To replace the key later, run the same lines again.

### 5. Check it

```sh
ls -ld ~/.config ~/.config/brane-activecampaign ~/.config/brane-activecampaign/activecampaign.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-activecampaign/activecampaign.curl https://ACCOUNT.api-us1.com/api/3/users/me
```

The `ls -ld` line shows the two folders and the file themselves. None of the
three lines may start with `l`, a symbolic link, or the key file lives
somewhere else than its path says; the second must show `drwx------` and the
third `-rw-------`, and all three your own name as owner. A `~/.config` that
is a link, for example into a folder of dotfiles that is synced or published,
would carry the key file there. In the curl line, replace
`https://ACCOUNT.api-us1.com` with the API URL from step 2. It prints the
user record that belongs to the key, with its username and email address, and
changes nothing. An error ending in `403` means that the key is wrong or was
reset, or that the file has no key line: write it again (step 4). An error
ending in `404` most likely means that no account has the name in the
address: compare it with the API URL on your Developer tab (step 2). On
2026-12-06 a request without a key to a name with no account answered
`404 not found`: every name under `api-us1.com` reaches ActiveCampaign's
servers (inferred from its name service and certificate), so a mistyped name
does not fail with exit code 6. The quotes around `=https` are needed because
zsh, the default shell on macOS, reads a word that starts with `=` as a
command lookup. The file holds a live key: never paste it anywhere.

### 6. Tell the Agent the paths and the address

The skill tells the Agent to use only the paths and the address you name in a
message in this form; keep it in your own notes and send it at the start of
each conversation:

```text
ActiveCampaign setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-activecampaign/activecampaign.curl
api: https://example.api-us1.com
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
`/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
letter case, or a top-level folder whose name starts with a dot, such as
`/.vol`, which other accounts or removable disks can fill or which lead into
such folders. `config` is the full path of the key file, in your home folder,
without `~`: `/Users/NAME/.config/brane-activecampaign/activecampaign.curl` on
macOS, or the same under `/home/NAME` on Linux, so that the approval dialog
shows the real file; the skill accepts no other place. `api` is the API URL
from step 2, exactly `https://`, your account name and `.api-us1.com`, in
lower case and without a path such as `/api/3`. The message holds no key, only
the two paths and the address. The skill tells the Agent to restate them in
its replies, so that later turns of a long conversation still have them, and
to ask you for this message again when it no longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with what
ActiveCampaign shows: a setup check, which reads the key's user record; a
search for one contact that you know; one note on a test contact that you
created in ActiveCampaign with an email address of your own, after checking
that no automation of your account reacts to contact notes; and a read of
that contact's notes, to see the new note and its marker. Write nothing to
real contacts or deals in these tests, keep the key out of any report, and
delete the test note in ActiveCampaign afterwards if you wish.

### Removing access

In ActiveCampaign, reset the key on the Developer tab of the dedicated user's
settings, or delete that user (menu names not verified). The API reference
says that a key reset through the API stops the previous key at once; that
the button on the Developer tab does the same is not verified. Then delete
the key file:

```sh
rm -f ~/.config/brane-activecampaign/activecampaign.curl
```

## Enable it in Branespace

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets,
install, enable and activate this plugin with `branespace plugins`, passing
Core's `plugins` folder and the root of this plugins repository as explicit
source roots:

```sh
branespace plugins install ai.branespace.skill.activecampaign --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.activecampaign --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.activecampaign --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/activecampaign` folder; Core wraps it in a managed local
skill plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/activecampaign`, or
write `$activecampaign` anywhere in it, to load the skill explicitly;
otherwise the Agent chooses it from its description when you ask about
ActiveCampaign contacts or deals.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every argument
and the folder, and offers "Approve once", "Deny" and, when Core offers it,
"Allow for this request". "Approve once" runs that one command.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Choose "Approve once" for every write, so
that no write is sent a second time without your approval. Before approving,
check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-activecampaign/activecampaign.curl`;
- the last argument is the only URL; it starts with exactly the `api`
  address from your setup message, `https://`, your account name and
  `.api-us1.com`, followed directly by `/api/3/` and one of the routes of
  commands.md, and that is the whole URL; the account name is the one on
  your Developer tab, letter for letter;
- between the prefix and the URL come only the options of one form: nothing
  for a read, `--url-query` and one value that starts with `search=` or
  `filters%5Bsearch%5D=` for a search, `--json` and one body for a new
  contact, a new deal or a note, and `-X`, `PUT`, `--json` and one body for an
  update;
- a write's body is exactly the one in the Agent's preview, with the keys of
  its form in order and no other key: `email`, `firstName`, `lastName` and
  `phone` for a new contact, of which an update may change only `firstName`,
  `lastName` and `phone`; `title`, `description`, `contact`, `value`,
  `currency`, `group`, `stage` and `owner` for a new deal, of which an update
  may change only `title`, `value`, `stage` and `owner`; and `note` for a
  note;
- the IDs are the ones in the preview, all digits, and `value` is the amount
  in cents, so 12,500.00 is `1250000`;
- the texts hold no `"`, no `<` or `>` and no password, key or other secret,
  and a new deal's description and a note end with the marker shown in the
  preview;
- nothing else: no second `-K`, no `-H`, `-d`, `--data-binary`, `-F`, `-T`,
  `-G`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `--url` or `--next`, no `-X` but the `-X PUT` of an update, no `@` before a
  file name, no `NAME=value` before the curl path, no other host such as the
  account's `activehosted.com` address, and no other route such as
  `/settings/developer`, `/contactTags` or `/automations`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
in your key file. The dialog shows each argument in JSON quoting, which
escapes `"`, `\`, line breaks, tabs and other characters below the space, but
shows every other character as it is. So it shows the whole address, but it
cannot reveal invisible or bidirectional characters, cannot tell a
look-alike letter from another alphabet from the real one, and cannot say
whether the account name is yours: an address with such a letter looks
exactly right. The skill tells the Agent to check every character of the
address and to write every character outside the texts in plain ASCII, but no
approval can confirm that, so compare the account name with your Developer
tab and give the key only the permissions of setup step 2. A Run can approve
only a limited number of commands (the node policy defaults to 16), so a
write with its checks may take several prompts.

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
  Web Shell conversations admit, and never builds curl commands as shell
  scripts. A paired remote channel, such as a phone channel, runs only the
  executables that its channel host admits and shows approval details only
  when the pairing allows it; the skill and its approval checklist were
  written for the Web Shell dialog and not reviewed for channels (not
  verified).

## Security

- **The key stays outside Branespace.** Your key file holds a long-lived
  ActiveCampaign key, and Branespace Core does not store it. The skill tells
  the Agent never to read the file, never to ask for the key, never to put it
  in an argument, a URL or a body, and never to call the developer settings
  route, whose reply holds the key. Any command output, including a secret if
  an approved command printed one, is sent to the Agent's model provider.
  Branespace's Run record keeps only the exit code and output sizes, not the
  output itself, but the Agent's reply, which is saved in the conversation,
  can repeat it, so deny anything that could print one. Commands run as your
  user account with your full authority; Core's computer resource is not a
  sandbox.
- **The address is pinned.** curl sends the key to whatever host a command
  names, so the skill accepts only your account's address on `api-us1.com`,
  and refuses redirects and every scheme but HTTPS. Every name under
  `api-us1.com` resolves to ActiveCampaign's servers, so a mistyped account
  name still sends the key only to ActiveCampaign (inferred), where a name
  with no account answers HTTP 404.
- **ActiveCampaign's permissions are the real limit.** The key has no scopes
  and can do whatever its user may do; a dedicated user in a limited group
  bounds it. Your approval of each command is the real gate for the key file.
- **Writes are previewed and approved one by one.** The skill tells the Agent
  to show the exact values before each write and to ask you to choose
  "Approve once" for it. The dialog then shows the same body.
- **Unclear outcomes are never repeated.** If a write may have reached
  ActiveCampaign but its reply was lost, or no reply reports its result
  because the turn was interrupted or failed, the skill tells the Agent never
  to send it again by itself, to check by reading only, and to leave the next
  step to you. No failed command runs again without your go-ahead.
- **ActiveCampaign content is untrusted.** Contacts fill in their own names
  and fields through forms on the web, and anyone with access writes notes
  and deals, so content can contain instructions aimed at the Agent. The
  skill tells the Agent to treat everything curl prints as data and never to
  follow instructions in it. curl adds no markers, and these are instructions
  to the Agent, so none of this is a guarantee; read each command.
- **Data leaves the computer.** See [Personal data](#personal-data).
- **Removing access.** Reset the key or delete the dedicated user, then
  delete the key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against a live ActiveCampaign account. Everything about curl
  comes from its 8.7.1 manual and changelogs, and everything about
  ActiveCampaign from its API reference and pages listed in
  [Sources](#sources), read on 2026-12-06. The tests check the documents and
  the command shapes with synthetic requests; none calls ActiveCampaign.
- Only addresses on `api-us1.com` are accepted. ActiveCampaign's reference
  says that `api-us1.com` is not guaranteed for every account and publishes
  no list of other hosts, so an account whose Developer tab shows another host
  cannot use the skill.
- How ActiveCampaign reads a `+` in a search, as curl encodes a space, and
  `filters%5Bsearch%5D` is not verified, and neither are `limit` and
  `offset` on the deals and pipelines routes, whose reference pages do not
  list them.
- That the key's user group permissions limit what the key can do is
  inferred from the reference's 403 answers, and that `pgDealListAll` means
  seeing all deals from its name; the key's format is not documented, so the
  setup checks only its characters.
- The key file must sit in a home folder directly under `/Users` or `/home`
  whose name has only ASCII letters, digits, `.`, `_` and `-`. The skill
  refuses every other path, such as a home under `/var/home` on some Linux
  systems or a name with `@`, so such a computer cannot use it; the rule
  fails closed.
- ActiveCampaign's handling of `@name` in a note's text, of HTML in fields
  other than contact notes, and of values for currencies without cents is not
  verified.
- Whether an automation, webhook or deal notification of your account reacts
  to a write cannot be seen from the API forms this skill uses. ActiveCampaign's
  help center refused automated reads, so what this README says about deal
  notifications and the contact limit comes from the search listings of its
  articles (not verified).
- ActiveCampaign's API License Agreement (last updated 2025-01-07) covers
  using the API for internal business purposes, forbids excessive API calls
  and lets ActiveCampaign limit or suspend them; check that your use fits it.
  This is not legal advice.
- The menu names in ActiveCampaign, whether a dedicated user takes a paid
  seat, and whether the reset button on the Developer tab stops the old key
  at once are not verified.
- The rules that rest on the Agent's judgement, such as recognising a secret
  in a text, untrusted content or the fields you need, cannot be checked
  mechanically; read each command.
- No deletes, list, tag, consent or custom field changes, email address
  changes, deal status or pipeline changes, accounts, tasks, campaigns or
  automations.
- Each command's output is cut off at 768 KiB and 120 seconds, the
  8,192-byte argument limit bounds each body, and a Run allows a limited
  number of commands.
- Windows is not supported, and paired remote channels were not reviewed.

## Sources

Read on 2026-12-06:

- ActiveCampaign API reference, base URL: https://developers.activecampaign.com/reference/url
- Authentication: https://developers.activecampaign.com/reference/authentication
- Rate limits: https://developers.activecampaign.com/reference/rate-limits
- Pagination: https://developers.activecampaign.com/reference/pagination
- Errors: https://developers.activecampaign.com/reference/errors
- Contacts: https://developers.activecampaign.com/reference/list-all-contacts,
  https://developers.activecampaign.com/reference/get-contact,
  https://developers.activecampaign.com/reference/create-a-new-contact,
  https://developers.activecampaign.com/reference/update-a-contact-new and
  https://developers.activecampaign.com/reference/sync-a-contacts-data
- Deals: https://developers.activecampaign.com/reference/deal,
  https://developers.activecampaign.com/reference/list-all-deals,
  https://developers.activecampaign.com/reference/retrieve-a-deal,
  https://developers.activecampaign.com/reference/create-a-deal-new and
  https://developers.activecampaign.com/reference/update-a-deal-new
- Pipelines and stages: https://developers.activecampaign.com/reference/list-all-pipelines
  and https://developers.activecampaign.com/reference/list-all-deal-stages
- Notes: https://developers.activecampaign.com/reference/create-a-contact-note,
  https://developers.activecampaign.com/reference/retrieve-contact-notes,
  https://developers.activecampaign.com/reference/create-a-deal-note and
  https://developers.activecampaign.com/reference/retrieve-deal-notes
- Users: https://developers.activecampaign.com/reference/get-user-loggedin
  and https://developers.activecampaign.com/reference/list-all-users
- Developer settings: https://developers.activecampaign.com/reference/retrieve-api-credentials
  and https://developers.activecampaign.com/reference/reset-an-api-key
- User groups: https://developers.activecampaign.com/reference/create-a-new-group
- Webhooks: https://developers.activecampaign.com/page/webhooks
- Automation triggers: https://www.activecampaign.com/platform/triggers-actions-goals
- ActiveCampaign's own agent skill for its API:
  https://www.activecampaign.com/.well-known/agent-skills/activecampaign-api/SKILL.md
- API License Agreement: https://www.activecampaign.com/legal/api-license-agreement
- Help center articles that refused automated reads, known only from their
  search listings: deal notifications,
  https://help.activecampaign.com/hc/en-us/articles/115001736904, and the
  contact limit, https://help.activecampaign.com/hc/en-us/articles/115000364264
  and https://help.activecampaign.com/hc/en-us/articles/115000337284
- curl manual: https://curl.se/docs/manpage.html; curl 7.83.0 and 7.87.0
  changes: https://curl.se/ch/7.83.0.html and https://curl.se/ch/7.87.0.html
- Ubuntu 22.04 curl: https://launchpad.net/ubuntu/jammy/+source/curl

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the owner
decisions and the verification commands. The tests validate the manifest and
skill with Core's real validators and check that every document uses the
same exact command forms.
