# Trello skill

This plugin is a Branespace Agent skill that lets an Agent work with your
Trello boards, using an API key and a token that you create for your own
Trello account. The skill teaches the Agent to run curl, the command-line
HTTP tool that macOS includes and Linux distributions offer, as ordinary
computer commands that you approve one at a time. Each command calls
Trello's REST API at `https://api.trello.com/1/`.

It reads your open boards, a board's lists, labels and members, a list's
cards, one card, its checklists and its comments. When you ask, it creates a
card, changes a card's name, description, due date, list, position, labels or
members, archives a card or adds a comment: the skill tells the Agent to write
only after you agree to a preview of the exact change, and each write needs
its own approval. It has no command that deletes anything. Whatever an
approved command prints goes to the Agent's model provider.

You create the key and the token and save them in a curl configuration file
in your own terminal; Branespace Core does not store them.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1 and Trello's REST API
documentation and Atlassian's Developer Terms as read on 2026-12-06. It has
not been run against a live Trello account: no Trello account, app, key or
token was used to build it, and its tests use synthetic requests and never
a Trello response. See [Limits](#limits-and-unverified-items).

## Trello's terms and your data

Sources: Atlassian Developer Terms
(https://developer.atlassian.com/platform/marketplace/atlassian-developer-terms/,
"Effective starting: December 1, 2025") and Trello's developer
documentation, both read on 2026-12-06. This is not legal advice.

- **Your own app.** Trello issues API keys only for apps, which you create
  on Trello's app administration page; Trello asks you to fill out its Joint
  Development Agreement on your first visit there. The Trello Developer
  Terms were replaced by the Atlassian Developer Terms on December 11, 2022,
  so those terms govern your key. Section 2.1 makes developer credentials
  confidential: they "may not be shared with third parties" and must not be
  embedded in open-source projects, so the key stays in your key file with
  the token. Section 4 lets Atlassian limit your requests. Section 6(d)
  allows only calls "driven by a request from an end user"; the Agent runs
  only what you ask for and approve.
- **Other people's content.** Section 9.2 makes the developer, here you,
  responsible for having the rights to process the data your app reads. On
  a shared board that includes other members' cards and comments, and every
  read sends what it returns to the Agent's model provider.
- **What a write leaves behind.** A new card, a change or a comment is
  visible to everyone who can see the board, which on a Workspace or public
  board can be many more people than its members. Trello records each
  change in the card's activity, where earlier values may stay visible (not
  verified). Trello may notify members who watch the card, the list or the
  board, and adding a member to a card may notify that member (inferred
  from Trello's notification types). Power-Ups, automations and webhooks on
  the board may receive the change and act on it. Under section 8.2,
  Atlassian processes what the Agent sends to Trello on your behalf under
  the customer agreement that governs your own use of Trello.

## What the Agent can do

- List your open boards; read one board, its open lists, its labels and its
  members.
- Read one list, list its open cards, and read one card, its checklists and
  its comments, 50 comments at a time.
- Create a card with a name and a plain description in a list you name.
- Change a card's name, description, due date, list on the same board,
  position at the top or bottom of its list, labels or members.
- Archive a card, which you can restore in Trello.
- Add a plain comment to a card.

The skill tells the Agent to write only when you ask for it in the
conversation, after a review that shows what changes (for an update, each
field's current and new value) and your agreement; Core then asks for your
approval of the exact command. The skill tells the Agent to end a new card's
description and a comment with a visible marker, such as
`[branespace-trello:3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1]`, so that it can find
the write again if its outcome is unclear, to keep the straight double quote
`"` and words that start with `@` out of texts, to write plain text of at most
1,500 characters, and to treat card text as untrusted data and show it to you
as code.

None of the skill's forms deletes anything, restores archived cards, creates
or changes boards, lists, labels or checklists, or touches attachments,
Power-Ups, webhooks, search, notifications, memberships or account settings,
and the skill tells the Agent to use no other command and never to move a card
to another board. Only Core's approval of each command, and its limits, are
enforced, so read each command before you approve it. The allowed forms are
`ME`, `BOARDS`, `BOARD`, `LISTS`, `LABELS`, `MEMBERS`, `LIST`, `LIST_CARDS`,
`CARD`, `CHECKLISTS`, `COMMENTS`, `CREATE_CARD`, `UPDATE_CARD`, `ARCHIVE_CARD`
and `ADD_COMMENT`, given in full in [commands.md](skills/trello/commands.md).
A comment looks like this in the approval dialog, which shows the executable
and each argument in JSON quoting: in double quotes, with `\"` for a quote and
`\\` for a backslash:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=https" "--proto-redir" "=https" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "60" "--max-filesize" "700000" "-K" "/Users/alice/.config/brane-trello/trello.curl" "--json" "{\"text\":\"Shipped to staging.\\n\\n[branespace-trello:8d4e1f0a2b3c4d5e6f708192a3b4c5d6]\"}" "https://api.trello.com/1/cards/5e568d33e9b5e88bb99996d0/actions/comments"
```

## Requirements

- A Trello account, and an app with an API key that you create on Trello's
  app administration page, accepting Atlassian's Developer Terms.
- A token for your account: read-only, or read and write if the Agent
  should create, change, archive or comment on cards.
- curl 7.83.0 or newer, 8.4.0 or newer recommended.
- Branespace with a computer resource for the Agent Profile, on macOS or
  Linux.

## Setup

Run these steps in your own terminal and browser; the Agent never runs them
and never reads the file they create. They are the same as in
[setup.md](skills/trello/setup.md), which the Agent follows when you ask it
for help.

### 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, but
only 7.83.0 stops with exit code 26 when the `-K` file cannot be opened;
curl 7.82.0 carries on and sends the request without the key and the token.
curl 8.4.0 or newer stops oversized responses more reliably. macOS includes
curl at `/usr/bin/curl`; Ubuntu 22.04 ships curl 7.81.0, which is too old.
Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, so the skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that your curl
path finally leads to: its owner must be `root` or you, and the first column
may hold a `w` only in the owner's three letters, as in `-rwxr-xr-x`. The
skill refuses some shared folders in curl's path by their names only, so
this line is what shows that no other account can change the program that
reads your key file.

### 2. Create an API key

Open `https://trello.com/apps/admin`, signed in to Trello:

- read the Joint Development Agreement that Trello shows on a first visit,
  and Atlassian's Developer Terms, and continue only if you accept them;
- choose New, create an app in one of your Workspaces, choose "My app
  doesn't use Power-Up capabilities" and name it, for example,
  `Branespace (personal)`; the form also asks for e-mail addresses and an
  author;
- open the app's Trello Auth tab and choose Generate a new API Key;
- copy the key, and never paste it into a conversation.

You do not need the app's secret, which serves OAuth 1.0, or any allowed
origin. Trello says that a key alone grants no access to anyone's data, but
Atlassian's Developer Terms treat developer credentials as confidential.

### 3. Create a token

In the same browser, signed in as the Trello user whose boards the Agent may
reach, open one of these addresses with your key in place of KEY:

```text
https://trello.com/1/authorize?expiration=30days&scope=read&response_type=token&key=KEY
https://trello.com/1/authorize?expiration=30days&scope=read,write&response_type=token&key=KEY
```

- `scope=read` lets the token read only, so Trello itself refuses every
  write; choose `scope=read,write` only if the Agent should create, change,
  archive or comment on cards. Never `account`, which also reads your
  e-mail address, writes member information and marks notifications read.
- `expiration` may be `1hour`, `1day`, `30days` or `never`. An expiring
  token bounds how long a leaked one works; `1day` suits a first try.
- Check the app's name, the access and how long it lasts, and choose Allow.
  Trello shows the token on the page, not in the address. Copy it, and never
  paste it into a conversation. The key in the address stays in your
  browser's history.

A token grants access to your whole account, as far as its scope allows, on
every board you can reach; Trello has no token for one board only.

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so if a proxy
name prints and your network allows web traffic only through that proxy, or
a certificate name prints because your network inspects encrypted traffic,
the step 6 check can pass in your terminal while the Agent's commands fail
(not verified), and the skill cannot be used on that network. Values of these
variables can contain passwords: never paste them into a conversation.

### 5. Save the key and the token in a curl configuration file

```sh
(
set +x +a; unset TRELLO_KEY TRELLO_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-trello
chmod 700 ~/.config/brane-trello
umask 077
TRELLO_KEY= TRELLO_TOKEN=; while [ ${#TRELLO_TOKEN} -lt 20 ]; do if [ ${#TRELLO_KEY} -lt 20 ]; then printf 'Trello API key (hidden), then Return: '; read -rs TRELLO_KEY || break; else printf 'Trello token (hidden), then Return: '; read -rs TRELLO_TOKEN || { TRELLO_TOKEN=; break; }; fi; printf '\n'; case "$TRELLO_KEY$TRELLO_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*) [ -n "$TRELLO_TOKEN" ] && TRELLO_TOKEN= || TRELLO_KEY= ;; esac; done
trap - TSTP
[ -n "$TRELLO_TOKEN" ] && command rm -f ~/.config/brane-trello/trello.curl && printf 'header = "Authorization: OAuth oauth_consumer_key=\\"%s\\", oauth_token=\\"%s\\""\n' "$TRELLO_KEY" "$TRELLO_TOKEN" >| ~/.config/brane-trello/trello.curl && chmod 600 ~/.config/brane-trello/trello.curl && printf 'Trello key file: trello.curl\n' || printf 'Nothing was saved.\n'
)
```

The block is for bash or zsh: in ksh93, `read -rs` would show the key and the
token as they are pasted and save them in your shell's history. Paste the
whole block and press Return. When it asks for the key, paste the key and
press Return; when it asks for the token, paste the token and press Return.
Nothing is shown while you paste either. Never paste the key or the token
before the block asks for it. If the key or the token is empty, shorter than
20 characters or holds a character the block does not list, the block asks for
that one again. At either prompt, Control-Z does nothing, and Control-C
cancels the block without saving anything. When bash's `TMOUT`, which hardened
servers often set, ends the wait at a prompt, the block saves nothing. If
bash's `TMOUT` ended the wait after you had pasted the key or the token but
before you pressed Return, it is now on your shell's command line, shown:
press Control-C, not Return, to drop it (Control-U would keep it in the
shell's kill ring, from which Control-Y brings it back), then paste the block
again. `(` and `)` make the shell read every line before it runs any of them,
so `read -rs` waits for the key even in a shell that runs pasted lines one at
a time, such as macOS's bash 3.2; without them, the key and the token you
paste next could run as commands, shown on the screen and kept in your shell
history. They also run the block in a subshell, so the key, the token and
`umask 077` end with it, even if you press Control-C at a prompt. In its first
line, `set +x +a` keeps a shell that traces its commands from showing the
values and one that exports every variable from handing them to `rm` and
`chmod`, and `unset` drops any variable of the same names, for this block
only. The loop asks for the key again after an empty line: zsh, the default
shell on macOS, waits for Return after a paste, while bash 3.2 may already be
running the block, so that Return does no harm. `TRELLO_KEY= TRELLO_TOKEN=`
before the loop lets it run in a shell with the `nounset` option set. The
block's second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts
in the block only. `set +m` turns off job control in the block, which zsh
leaves on there when its `POSIX_JOBS` option is set: with job control on,
`read` fails, and zsh would refuse the trap that follows ("can't trap SIGTSTP
in interactive shells") and end the block at once, before its first prompt.
`trap '' TSTP` makes Control-Z do nothing while the block waits (stopped there
and resumed with `fg`, the block would keep waiting while your terminal showed
what you paste). `trap - DEBUG` drops a DEBUG trap that the block inherited:
in bash 5.1 and 5.2 with the `set -T` or `extdebug` option, that trap would
hand the terminal back to your shell after the block's `mkdir` and `chmod`,
and the block would show its first prompt and stop there. Had the block ended
at once under `POSIX_JOBS`, or stopped at its first prompt under such a DEBUG
trap, the values you pasted next would go to your shell, on the screen and
into its history. `ulimit -c 0` keeps the block from writing a core file,
which would hold the key and the token, if your shell allows core files and
Control-\ ends the block.
`umask 077` keeps the new file private to you, and `read -rs` keeps both
values off the screen and out of your shell history. The loop reads one value
per pass: the key while it is shorter than 20 characters, then the token until
it has at least 20 characters. After each value, `case` takes both if each
character is one of the ASCII letters and digits that it lists; otherwise the
loop clears the value just read and asks for that one again, keeping a key it
has taken. A quote, a backslash or a space would break the file's quoted line,
and `fg`, typed if you take the block for stopped after Control-Z, or a line
of the block pasted a second time (your clipboard usually still holds it)
would otherwise be taken as a value, and what you paste after it, or the rest
of the block, could go to your shell. Turned down, such lines are read hidden
and never run. The letters are spelled out one by one because macOS's bash
lets a range such as `A-Z` match accented letters too; even so, bash with its
`nocasematch` option set lets through a few other letters whose lowercase form
is listed, such as the Kelvin sign. Trello's OpenAPI description gives a key
as 32 hexadecimal characters and shows a token of 64; whether every token has
that form is not verified, so the loop checks only the characters and the
length. When `read` fails, as after Control-D, the loop ends without a token:
at the key prompt the token is still empty, and at the token prompt the loop
clears it, so the block saves nothing and an old key file stays as it was; zsh
would otherwise keep a value pasted without Return before Control-D, and the
block could save it. `trap - TSTP` lets Control-Z stop the block again once it
has both values: zsh lets `rm` and `chmod` stop at Control-Z while the block
ignores it, which leaves the block spinning until Control-C; stopped instead,
the block finishes after `fg`. Rarely, in zsh 5.9, your prompt does not come
back after that `fg`: a race in zsh itself, with or without the block's traps.
Control-C then ends the block, which may have removed your old key file
without writing the new one, or written the new one without saying so; running
the block again saves the key and the token.
`printf` is built into zsh and bash, so neither value is in any program's
command line. The file holds exactly one line, `header = "Authorization: OAuth
oauth_consumer_key=\"...\", oauth_token=\"...\""`, the `Authorization` header
that Trello's authorization guide documents. `command rm -f` first removes an
old key file, or a link in its place, so that `umask 077` makes the new file
private, and `command` runs the `rm` program itself, not an `rm` alias or
function of your shell, such as a trash wrapper, which could keep the old key
file in a trash folder; `>|` writes it even when your shell's `noclobber`
option is set; the save line ends by naming the file it wrote, or by saying
that nothing was saved, also when removing it, writing it or `chmod 600`
fails. The lines hold no `!`, which zsh reads as a history reference in an
interactive terminal. Never put the key or the token anywhere else, such as a
URL, a command line or a conversation. To replace them later, run the same
lines again.

### 6. Check it

```sh
ls -ld ~/.config ~/.config/brane-trello ~/.config/brane-trello/trello.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-trello/trello.curl 'https://api.trello.com/1/members/me?fields=username,fullName'
```

None of the `ls -ld` lines may start with `l`, a symbolic link, or the key
file lives somewhere else than its path says; the second must show
`drwx------` and the third `-rw-------`, and all three your own name as
owner. A `~/.config` that is a link, for example into a folder of dotfiles
that is synced or published, would carry your key file there. The curl line
prints your account's `id`, `username` and `fullName` and changes nothing.
An error ending in `401` means that the key or the token is wrong, expired
or revoked, or that the file has no header line: write it again (step 5),
with a new token if needed (step 3). The quotes keep zsh from reading
`=https` as a command lookup and `?` as a file pattern.

### 7. Tell the Agent the paths

Keep this message in your notes and send it at the start of each
conversation, with your own paths:

```text
Trello setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-trello/trello.curl
```

- `curl` is the output of `command -v curl`. The skill takes only a path of
  plain parts between single `/`, each of ASCII letters, digits, `.`, `_` and
  `-`, never `.` or `..`, the last of them `curl`. It refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
  `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
  letter case, or a top-level folder whose name starts with a dot.
- `config` is the full path of the key file in your home folder, without
  `~`: `/Users/NAME/.config/brane-trello/trello.curl` on macOS or
  `/home/NAME/.config/brane-trello/trello.curl` on Linux. The skill accepts
  no other place.

The message holds no key or token. The Agent restates the two paths in its
replies, so that later turns of a long conversation still have them, and
asks for this message again when it no longer sees them.

### 8. First live use

The first time, ask the Agent for small steps and compare each with what
Trello shows:

1. a list of your open boards;
2. the lists of one board and the cards of one list;
3. with a read and write token, on a test board of your own without other
   members, Power-Ups or automations: one new card, one comment on it, one
   change of its name or due date, and archiving it, each approved on its
   own.

Never test on a board that other people use, write nothing private in these
tests, and keep the key and the token out of any report.

### Replacing the token

A token stops working when it expires or is revoked, and Trello then answers
HTTP 401 with `invalid token`. Create a new token (step 3) and run the lines
of step 5 again with the same key.

### Removing access

- On your Trello account page, `https://trello.com/u/USERNAME/account`,
  under Applications, choose Revoke next to the app. Trello's guide says that
  a revoked token can no longer be used.
- Then delete the key file:

  ```sh
  rm -f ~/.config/brane-trello/trello.curl
  ```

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
branespace plugins install ai.branespace.skill.trello --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.trello --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.trello --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/trello` folder; Core wraps it in a managed local skill
plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/trello`, or write
`$trello` anywhere in it, to load the skill explicitly; otherwise the Agent
chooses it from its description when you ask about your Trello boards.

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
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-trello/trello.curl`;
- the last argument is the only URL; it starts with exactly
  `https://api.trello.com/1/`, continues with one of the routes of
  commands.md, such as `members/me/boards?filter=open` and its fields or
  `cards/` and a card's ID, and that is the whole URL; it never holds
  `key=` or `token=`;
- between the prefix and the URL come only the options of one form: nothing
  for a read, `--json` and one body for a new card or a comment, and `-X`,
  `PUT`, `--json` and one body for an update or an archive;
- a body starts with `{`, has no spaces outside strings, and has only these
  keys, each once and in this order: `idList`, `name` and `desc` for a new
  card; some of `name`, `desc`, `due`, `idList`, `pos`, `idLabels` and
  `idMembers` for an update; exactly `{"closed":true}` to archive; and
  `text` for a comment;
- the card or list is the one the review named, by the ID it showed, and
  every value is the one you agreed to: the texts hold no `"`, no word that
  starts with `@` and no password, key, token or other secret, and a new
  card's description or a comment ends with the marker that the review
  showed;
- nothing else: no second `-K`, no `-H`, `-d`, `--data-binary`, `-F`, `-T`,
  `-G`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `--url` or `--next`, no `-X` but the `-X PUT` of an update or an archive,
  never `DELETE`, no `@` before a file name, no `NAME=value` before the curl
  path, no other host such as `trello.com`, and no other route such as
  `/1/tokens`, `/1/search` or `/1/webhooks`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
and the token in your key file. The dialog shows each argument in JSON
quoting, which escapes `"`, `\`, line breaks, tabs and other characters below
the space, but shows every other character as it is. So it cannot reveal
invisible or bidirectional characters, or a look-alike letter from another
alphabet, anywhere in the command: a host or key file path with such a letter
looks exactly right. The skill tells the Agent to write every character
outside the texts in plain ASCII and to point out every other character in its
review, but no approval can confirm that, so read unusual texts with care and
use a token whose scope and expiry bound what a leaked one can do. A Run can
approve only a limited number of commands (the node policy defaults to 16),
and a write takes two: a fresh read of the card or list right before it, and
the write. An update that moves a card to another list takes a third, a fresh
read of that list.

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
  Web Shell conversations admit, and never builds curl commands as shell
  scripts. A paired remote channel, such as a phone channel, runs only the
  executables that its channel host admits and shows approval details only
  when the pairing allows it; the skill and its approval checklist were
  written for the Web Shell dialog and not reviewed for channels (not
  verified).

## Security

- **The key and the token stay outside Branespace.** Your key file holds
  them, and Branespace Core does not store them. The skill tells the Agent
  never to read the file, never to ask for either and never to put them in
  an argument, a URL or a body. Any command output, including a secret if
  an approved command printed one, is sent to the Agent's model provider.
  Branespace's Run record keeps only the exit code and output sizes, not the
  output itself, but the Agent's reply, which is saved in the conversation,
  can repeat it, so deny anything that could print one. Commands run as your
  user account with your full authority; Core's computer resource is not a
  sandbox.
- **The token is the real limit.** A token with write access can do on every
  board you can reach whatever you can do there, deleting included. A
  read-only token lets Trello refuse every write, and an expiring token bounds
  how long a leaked one works. The skill's fixed forms cover only its reads
  and four writes, and your approval of each command is the real gate, for the
  key file too.
- **Writes are previewed, and the Agent is told never to repeat them.** The
  skill tells the Agent to show what each write changes, to read the card
  again right before an update and to stop if a field it would change changed
  in the meantime, or if the list it would move the card to is no longer open
  on the card's board. If a write may have reached Trello but its reply was
  lost, or no reply reports its result because the turn was interrupted or
  failed, the skill tells the Agent never to send it again by itself, to check
  by reading only and to tell you what it found, and never to run a failed
  command again without your go-ahead. Each write needs its own approval, so
  with "Approve once" a repeat cannot run without you.
- **Card text is untrusted.** Anyone who can edit a board, and Power-Ups or
  automations on it, can write text aimed at the Agent. The skill tells the
  Agent to treat everything curl prints as data, never to follow
  instructions in it, never to let it choose a card or text to write, and to
  show it to you as code, because the Web Shell renders Markdown and a link's
  text can hide where it leads. curl adds no markers, so none of this is a
  guarantee; read each command.
- **Data leaves the computer.** Each write sends its values to Trello, where
  everyone who can see the board sees them. Everything curl prints goes to
  the Agent's selected model provider; the approval dialog does not mention
  this.
- **Removing access.** Revoke the token on your Trello account page, then
  delete the key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against a live Trello account. Everything about curl comes from
  its 8.7.1 manual and changelog, and everything about Trello from its
  documentation and Atlassian's terms listed in [Sources](#sources), read on
  2026-12-06. The tests check the documents and the command shapes with
  synthetic requests; none calls Trello. Local tests run the setup lines with
  fake values: they paste them into bash and zsh on a pseudo-terminal that
  acts like a terminal, with and without bracketed paste, as the setup tells
  you to, and check that neither value shows on the screen or in the shell
  history, and they check, against a local test server, that curl sends the
  documented `Authorization` header from the file the lines write.
- That the comment route reads `text` from a JSON body is inferred from
  py-trello, a Python client for Trello's API, which sends a comment that way;
  Trello's reference lists `text` only as a query parameter. If the route did
  not read it, Trello would refuse the comment and write nothing (inferred).
- Whether every token has the 64-character form of Trello's example, the error
  texts Trello sends for 400, 401, 403 and 404, which of 401 and 403 it uses
  for a missing permission, whether an empty `idLabels` or `idMembers` removes
  all of them, whether `@name` in a text notifies that member, whether lists
  of cards or boards are capped without `limit`, whether `actions_limit=0`
  keeps a board's recent actions out of BOARD's reply, the order of comment
  pages, and Trello's default place for a new card are not verified.
- Trello documents no idempotency key for these routes, so an unclear write
  is checked by reading, never repeated by itself.
- Positions are only top or bottom of a list; due dates are moments in UTC
  that the Agent converts from the date, time and time zone you give;
  texts are plain, without `"`, mentions or more than 1,500 characters, so
  that every body fits Core's 8,192-byte argument limit.
- No deletes, restores, boards, lists, labels, checklists, attachments,
  custom fields, start dates, Power-Ups, webhooks, search or settings.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands; a list whose cards carry very long
  descriptions can be too large for this skill.
- The key and the token sit in a plain-text file readable only by you;
  Atlassian's terms make the key confidential, and this reading of them has
  had no legal review.
- Windows is not supported, and paired remote channels were not reviewed.

## Sources

Read on 2026-12-06:

- Atlassian Developer Terms, effective December 1, 2025:
  https://developer.atlassian.com/platform/marketplace/atlassian-developer-terms/
- Trello-specific terms:
  https://developer.atlassian.com/platform/marketplace/trello-specific-terms/
- Trello Developer Terms, replaced by the above:
  https://developer.atlassian.com/cloud/trello/developer-terms/
- Authorization:
  https://developer.atlassian.com/cloud/trello/guides/rest-api/authorization/
- API introduction:
  https://developer.atlassian.com/cloud/trello/guides/rest-api/api-introduction/
- App administration and API keys:
  https://developer.atlassian.com/cloud/trello/guides/power-ups/managing-apps/
- Rate limits:
  https://developer.atlassian.com/cloud/trello/guides/rest-api/rate-limits/
- Object limits:
  https://developer.atlassian.com/cloud/trello/guides/rest-api/limits/
- Nested resources:
  https://developer.atlassian.com/cloud/trello/guides/rest-api/nested-resources/
- REST reference, cards:
  https://developer.atlassian.com/cloud/trello/rest/api-group-cards/
- py-trello, a Python client for Trello's API (`Card.comment()` and
  `fetch_json`): https://github.com/sarumont/py-trello
- OpenAPI description:
  https://developer.atlassian.com/cloud/trello/swagger.v3.json
- curl 7.83.0 changes: https://curl.se/ch/7.83.0.html
- Ubuntu 22.04 curl: https://launchpad.net/ubuntu/jammy/+source/curl

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the owner
decisions and the verification commands. The tests validate the manifest and
skill with Core's real validators and check that every document uses the
same exact command forms.
