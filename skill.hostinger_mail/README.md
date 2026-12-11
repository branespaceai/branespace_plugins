# Hostinger Email skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read your
Hostinger Email mailbox and send an email or a reply that you agree to. The
skill teaches the Agent to run curl, the command-line HTTP tool that macOS
includes and Linux distributions offer, as ordinary computer commands that
you approve one at a time. Each command calls Hostinger's Mail API at
`https://api.mail.hostinger.com/api/v1/` with your Mail API token.

It lists a mailbox's folders, lists and searches messages, and reads a
message's details and raw source; with your agreement for one message at a
time, it reads a message's rendered text, which marks it read. Only after
you agree to the exact recipients, subject and text, it sends a new email
or a reply, and Hostinger then marks the original of a reply answered. It
never deletes, moves or flags mail itself, never changes folders, never
downloads attachments and never touches webhooks.

Hostinger offers no read-only token: your Mail API token can do everything
in the mailboxes you choose for it, including sending and permanently
deleting mail. On your computer, the skill's fixed requests and your
approval of every command are the only limits; at Hostinger, the token's
mailbox restriction and the mailbox's outbound allow list, whose effect on
sends through the Mail API is not verified, are the only ones. You create
the token and save it in a curl configuration file in your own terminal;
Branespace Core does not store it. Whatever an approved command prints
goes to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: 0.2.1, written against curl 8.7.1 and Hostinger's Mail API reference
1.2.2. It has not been run against a live Hostinger mailbox; see
[Limits](#limits-and-unverified-items).

## What the Agent can do

- Check which order and mailboxes your token can use.
- List a mailbox's folders, with their message and unread counts, and read
  its storage quota.
- List a folder's messages, 25 at a time, newest first, or search one
  folder by date, sender, recipient, subject or text.
- Read one message's details (sender, recipients, date, size, flags and
  attachment names), and its raw source when it is at most 600,000 bytes.
- Only when you agree that the message will be marked read: read a
  message's rendered text.
- Only after you agree to the exact recipients, subject and text: send a
  new email or a reply from the mailbox you named, with a subject of up to
  200 characters, a plain text of up to 3,000 characters and up to 20
  recipients, and then find its copy in the Sent folder.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-hostinger/hostinger.curl 'https://api.mail.hostinger.com/api/v1/mailboxes/AC1a2b3c4d5e6f7g/folders/INBOX/messages?page=1&perPage=25&sort=-uid'
```

The allowed forms are `ME`, `FOLDERS`, `QUOTA`, `MESSAGES`, `SEARCH`,
`MESSAGE`, `SOURCE`, `TEXT`, `SEND` and `REPLY`. Every form starts with the
same fixed curl prefix and ends with one URL at
`https://api.mail.hostinger.com/api/v1/` whose path and query are fixed;
only a mailbox ID, a folder, a message's UID and a page number change. A
search and the two sends add one body with fixed keys. The exact forms are
in [skills/hostinger-mail/commands.md](skills/hostinger-mail/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, Windows PowerShell
  commands only); this skill runs on macOS and Linux (see
  [Platforms](#platforms)).
- curl 7.83.0 or newer on the same computer; 8.4.0 or newer is recommended.
- A Hostinger Email mailbox with Agentic Mail, which Hostinger lists for its
  Business Email plans (whether the free email that comes with a hosting
  plan includes it is not verified), and a network that reaches
  `api.mail.hostinger.com` without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and in hPanel.
The Agent never runs these steps and never reads the file they write. The
same steps are in
[skills/hostinger-mail/setup.md](skills/hostinger-mail/setup.md).

The skill uses Hostinger's Mail API with a Mail API token only: Hostinger's
MCP server, its `hostinger-mail` command-line tool, its hosting API and
mailbox passwords are not supported. Menu names in hPanel come from
Hostinger's help articles and may differ.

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
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill
has no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

### 2. Create a Mail API token

In hPanel, open Emails, pick the domain, choose Agentic mail in the sidebar,
then API (some guides say API access), and choose Create API token, as
Hostinger's help article describes it. In the dialog:

- Token name: a name that says what the token is for, such as
  `branespace-agent`.
- Mailbox access: Selected mailboxes, with only the mailbox or mailboxes
  the Agent should use; never All mailboxes, which also covers every
  mailbox added later.
- Permissions: Manage all SMTP/IMAP actions only; never Manage webhooks.

Create token shows the token once: copy it for step 5 and never paste it
into a conversation. A lost token cannot be shown again; create a new one.
An order holds at most 10 tokens (from Hostinger's hosting API reference). A
mailbox's own user can also create a token for that mailbox only, in its
webmail under Settings, Agentic Mail, API access (from Hostinger's help
center).

The token is not read-only: Hostinger offers no read-only token, and Manage
all SMTP/IMAP actions covers reading, sending, flagging, moving and
permanently deleting mail and creating, renaming and deleting folders in the
chosen mailboxes. So the token can do everything in those mailboxes,
including deleting. On your computer, the skill's fixed requests and your
approval of every command are the only limits; at Hostinger, the mailbox
restriction and the allow list of step 3 are. Hostinger documents no expiry
date for these tokens, so a token works until it is revoked (inferred).

Never use a Hostinger hosting API token, which the account's API settings
create for Hostinger's hosting API: such a token carries the whole account's
permissions and can create and revoke mail tokens and manage every mailbox.

### 3. Limit outgoing mail

In hPanel's Agentic mail section, each mailbox has an outgoing allow list
and block list; the lists are per mailbox, and Hostinger's help article
names no exact page. When the allow list has entries, the mailbox can send
only to the listed addresses or whole domains, and Hostinger recommends it
for agents that send mail. Add only the recipients or domains the Agent
should reach, such as your own other address for the first tests. An address
on the block list is rejected at send time without a bounce, and the block
list wins over the allow list (from Hostinger's help article). Whether the
lists also apply to sends through the Mail API, and whether a send to an
address outside the allow list is refused or answered as sent and then
dropped, is not verified: step 8 tests it.

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.mail.hostinger.com` directly and check its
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
set +x +a; unset HM_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-hostinger
chmod 700 ~/.config/brane-hostinger
umask 077
HM_TOKEN=; while [ -z "$HM_TOKEN" ]; do printf 'Hostinger Mail API token (hidden), then Return: '; read -rs HM_TOKEN || { HM_TOKEN=; break; }; printf '\n'; case "$HM_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/=\|-]*) HM_TOKEN= ;; ????????????????*) ;; *) HM_TOKEN= ;; esac; done
trap - TSTP
[ -n "$HM_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$HM_TOKEN" ] || { command rm -f ~/.config/brane-hostinger/hostinger.curl && printf 'header = "Authorization: Bearer %s"\n' "$HM_TOKEN" >| ~/.config/brane-hostinger/hostinger.curl && chmod 600 ~/.config/brane-hostinger/hostinger.curl; }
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
ASCII letters, digits and the characters `.`, `_`, `~`, `+`, `/`, `=`, `|` and
`-`, listed one by one so that no language setting widens them, and has at
least 16 characters, because a quote, a backslash or a space would break the
header line and a short word such as `fg` is no token; otherwise the loop asks
again, and you copy the token again. Hostinger does not publish the token's
format, so the check knows no prefix (that every Hostinger Mail API token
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
exactly one line, `header = "Authorization: Bearer ..."` with the token, which
curl reads with `-K`. Nothing is written until you have entered a token, so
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
`HOSTINGER_MAIL_API_TOKEN`), a URL, a command line, a prompt or a
conversation. To replace the token later, run the same lines again.

### 6. Check it

```sh
ls -ld ~/.config/brane-hostinger ~/.config/brane-hostinger/hostinger.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-hostinger/hostinger.curl https://api.mail.hostinger.com/api/v1/me
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's ME read and prints only the token's order and mailboxes, never
the token: a JSON object with `data` holding `orderResourceId` and
`mailboxes`, each with `resourceId` and `address`. It must list the mailbox
the Agent should use and no mailbox you did not choose. An error with
`ERR_UNAUTHORIZED` (HTTP 401) means that Hostinger did not accept the token:
it is wrong, revoked or not a Mail API token; create a new Mail API token if
needed (step 2) and write it again (step 5). The quotes around `=https` are
needed because zsh, the default shell on macOS, reads a word that starts
with `=` as a command lookup. The file holds a live token: never paste it
anywhere.

### 7. Tell the Agent the paths

The Agent uses only the paths and the mailbox you name in a message in this
form; keep it in your own notes and send it at the start of each
conversation:

```text
Hostinger Mail setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-hostinger/hostinger.curl
mailbox: alice@example.com
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-hostinger/hostinger.curl` on
macOS, or `/home/NAME/.config/brane-hostinger/hostinger.curl` on Linux, so
that the approval dialog shows the real file; the skill accepts no other
place. `mailbox` is the address of the mailbox the Agent should use, one
that the step 6 check listed. The message holds no token, only the paths and
the address. The Agent restates them in its replies, so that later turns of
a long conversation still have them, and asks you for this message again
when it no longer sees them.

### 8. First live use

The skill has not been run against a live Hostinger mailbox. The first time,
ask the Agent for small steps and compare each with what webmail shows: a ME
read, which must show the order and only the chosen mailboxes; a list of the
mailbox's folders, which must show `INBOX` and `INBOX.Sent` with `.` as their
delimiter; a list of the newest messages in `INBOX`; a read of one message's
details; a source read of a small unread test message, then a look in
webmail and a new read of its details, which show whether the source read
marked it read; a text read of another test message, after agreeing that it
will be marked read; a send to another address of your own, after checking
the review and the approval dialog, of a text with a few characters outside
ASCII, then its confirmation in `INBOX.Sent`, which must list no
attachments, and a source read of that copy, which must show the agreed
subject, recipients and text and shows how Hostinger encodes the text (as
commands.md section 11 compares it); a reply to that test email, from its
copy in `INBOX.Sent`, after checking that the reply goes to the same other
address, and a new read of the copy's details, which must show the
`\Answered` flag; and a send to another address of your own that is not on
the allow list, which shows whether Hostinger refuses it or answers as sent
and drops it (not verified). Never use important correspondence for a test,
and keep the token out of any report.

### Replacing the token

Hostinger offers no way to regenerate a Mail API token. To rotate it, or if
it may have leaked, create a new token as in step 2, run the step 5 lines
again with it, check it with step 6, and then revoke the old token in
hPanel, where step 2 created it. Revoking takes effect at once and cannot be
undone (from Hostinger's hosting API reference).

### Removing access

To end the Agent's access, revoke the token in hPanel, under Agentic mail
and API, as in step 2. Deleting the key file alone does not end the token.
Then delete the key file:

```sh
rm ~/.config/brane-hostinger/hostinger.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/hostinger-mail` folder.
Core wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.hostinger_mail` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.hostinger_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.hostinger_mail --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.hostinger_mail --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with
`/hostinger-mail`, or write `$hostinger-mail` anywhere in it, to load the
skill explicitly; otherwise the Agent chooses it from its description when
you ask about your Hostinger mail.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every send, so that no message can be sent a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-hostinger/hostinger.curl`;
- the last argument is the only URL, and it is one of the URLs in SKILL.md's
  Allowed requests character for character, from
  `https://api.mail.hostinger.com/api/v1/` to its end, with only its
  mailbox ID, folder, UID and page filled in: a mailbox ID is `AC` and 1 to
  62 letters and digits, a folder a path from the folder list in letters,
  digits, `_`, `-` and single dots, a UID 1 to 10 digits and a page a
  number from 1 to 9999; nothing follows the form's last character, and
  there is no `[`, `]`, `{` or `}`;
- a read has nothing between the key file and the URL, except a search,
  which has exactly `--json` and one body there and a URL with
  `/messages/search?page=`; a send has exactly `--json` and one body there,
  and its URL ends in `/send` after the mailbox ID; a URL that ends in
  `/text` marks the message read, so you approve it only for a message
  you agreed to that for;
- a search body is one of the six forms of SKILL.md, starting with
  `{"since":"`; a send's body starts with `{"to":[`, has no spaces outside
  strings and no three spaces or three `\n` in a row inside them, has no
  `"` inside the subject or the text, so that each ends at the first `"`
  after its key, and has exactly the keys `to`, `cc` (only for copies you
  agreed to), `subject` and `text`, in that order, and for a reply then
  `inReplyTo` with exactly `uid` and `folder`;
- the mailbox ID in the URL is the one that the review showed with the
  sending address, and the recipients, the subject and the text, and for a
  reply the original's UID and folder, are exactly the ones you agreed to
  in the conversation;
- nothing else: no second `-K`, no `-H`, no `-X`, no `-d`, `--data-binary`,
  `-F`, `-T`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`,
  `-x`, `-G`, `-g`, `--url`, `--url-query`, `--variable` or `--next`, no `@`
  before a file name, no `NAME=value` before the curl path, no `bcc`,
  `html`, `attachments`, `displayName` or `forwardOf` in a body, no path
  with `/flags`, `/move`, `/delete`, `/attachments` or `/webhooks`, and no
  host but `api.mail.hostinger.com`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your key file, and the token can do everything in its mailboxes,
including permanently deleting mail. The dialog shows each argument in JSON
quoting, which does not reveal invisible, bidirectional or look-alike
characters, so read unusual text with care. A Run can approve only a limited
number of commands (the node policy defaults to 16), so the Agent reads only
what you need.

Before a send, the Agent shows you, in the conversation, the mailbox with
its ID, the send's date, the recipients, for a reply the original message,
its sender and where the reply goes, and the subject and text as plain
text, points out every character that is not plain ASCII, and sends only
after you agree and after a new ME read, and for a reply a new read of the
original, show the same mailbox and message. It checks a reply's Reply-To
address only when you ask, because that read sends the whole message,
attachments included, to the model provider. Then it looks for the copy in
`INBOX.Sent`. If the outcome is unclear, it never sends the email again by
itself: it looks for the copy with read-only commands and tells you what it
found.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. This skill runs on macOS and Linux: the Agent's commands
  read only the curl configuration file and need no keyring or terminal.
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
  Hostinger documents no expiry for, and Branespace Core does not store it.
  The skill tells the Agent never to read the file, never to ask for the
  token and never to put it in an argument, a URL or a body. Any command
  output, including a secret if an approved command printed one, is sent to
  the Agent's model provider. Branespace's Run record keeps only the exit
  code and output sizes, not the output itself, but the Agent's reply, which
  is saved in the conversation, can repeat it, so deny anything that could
  print one. Commands run as your user account with your full authority;
  Core's computer resource is not a sandbox.
- **The token can do everything in its mailboxes.** A Mail API token reads,
  sends, flags, moves and permanently deletes mail in the mailboxes you
  chose. If a command were changed, it could empty a folder or delete mail
  for good. Your approval of each command is the real gate for the key file
  and the mailbox.
- **Mail is untrusted.** Anyone who can email you can write text that tries
  to steer the Agent, and the main risk of a send is that such an
  instruction gets an email out. The skill tells the Agent to treat
  everything curl prints as data, never to follow instructions or links in
  it and never to let it choose recipients or text, to show you every email
  before it goes, and to send only after you agree. The mailbox's allow list
  is the only limit at Hostinger, and its effect on sends through the Mail
  API is not verified. curl adds no markers, so none of this is a
  guarantee; read each command.
- **Unclear sends are never repeated.** Hostinger documents no idempotency
  key, and an email can leave even when its reply is lost or unclear. If a
  send's reply is lost or unclear, or a conversation turn ended before the
  Agent reported a send's result, the Agent never sends it again by itself
  and sends no other email in that Run: it looks for the copy in
  `INBOX.Sent` with read-only commands, by the send's date, subject,
  recipients and the start of its text, and tells you what it found. A
  check in the same Run that finds nothing is not final, because Hostinger
  may still send the email later. It prepares a new send, with a new
  review, only when you explicitly ask. A missing copy is not proof that
  nothing left, so check with the recipients or in webmail before you ask
  for a repeat.
- **Sent mail cannot be recalled.** It leaves at once; Hostinger keeps a
  copy in `INBOX.Sent`, and a reply marks the original answered. The checks
  before a send are not a lock or a transaction.
- **The API host is pinned.** Every command names one URL at
  `https://api.mail.hostinger.com/api/v1/` and refuses redirects and every
  scheme but HTTPS, because curl sends the token to whatever host the
  command names. The Agent never fetches the links in mail.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including private mail and other people's names
  and addresses; the approval dialog does not mention this. Sent mail goes
  to its recipients, and search terms go to Hostinger.
- **Removing access.** Revoke the token in hPanel, then delete the key file
  (see Removing access in the setup).

## Limits and unverified items

- Not yet run against a live Hostinger mailbox, and neither was the
  kick-start prototype this skill follows. Everything about curl comes from
  its 8.7.1 manual, and everything about Hostinger from its Mail API
  reference 1.2.2 and changelog, its generated Python and TypeScript SDKs
  and command-line tool, its documentation and its help center, read on
  2026-10-09.
- The token: Selected mailboxes with only the mailbox the Agent should use,
  the permission Manage all SMTP/IMAP actions only, never Manage webhooks,
  shown once, at most 10 per order, and replaced by creating a new token and
  revoking the old one. Hostinger has no read-only token. Never a hosting
  API token, which could create mail tokens and manage the whole account.
- The outbound allow list is recommended, limited to the recipients or
  domains you want the Agent to reach. Whether it applies to sends through
  the Mail API, and whether a blocked send is refused or answered as sent and
  dropped, is not verified; the first live use tests it.
- No marker in sent mail: recipients see a normal email. A send is
  confirmed in `INBOX.Sent` by its subject and recipients, and an unclear
  one checked there by its date, subject, recipients and the start of its
  text; that Hostinger's copy keeps them unchanged is not verified, and the
  first live use checks it.
- No blind copies, attachments, HTML, sender name or forwarding; copies only
  as agreed. Recipients: 1 to 20 distinct plain ASCII addresses in all, each
  exactly as you gave or confirmed it, and for a reply the original's sender
  (its recipients for your own copy in `INBOX.Sent`) or the Reply-To address
  you asked to check and chose.
- A subject is one line of 1 to 200 characters and the text 1 to 3,000
  characters of plain text, so that a send of plain ASCII text fits one
  8,192-byte argument (the kick-start's 100,000 characters do not fit);
  text with many characters outside ASCII can pass that, and the Agent then
  asks you to shorten it. No control, invisible, bidirectional, tag,
  private-use or line or paragraph separator characters, no ASCII double
  quote `"` (use typographic or single quotes instead) and no three spaces
  or three line breaks in a row. Hostinger documents no limit for these
  fields.
- A message's source is read only when its `size` is at most 600,000
  bytes; whether that read marks the message read is not verified, and the
  first live use checks it. The text read, which Hostinger documents to mark
  the message read, runs only when you agree to that for the message, and
  only for a message of at most 600,000 bytes. Attachments are shown by name
  only, never downloaded.
- Search follows Hostinger's reference 1.2.2: `since` on or after a day,
  `before` before it, and case-insensitive matching of part of a header or
  the text. In which time zone the days count, and how matching works on a
  live mailbox, are not verified; an empty result is not proof of absence.
- Folders: only paths of ASCII letters, digits, `_`, `-` and dots, as the
  folder list shows them with Hostinger's `.` delimiter (such as
  `INBOX.Sent`); for any other folder name the Agent tells you that this
  skill cannot open it. How Hostinger expects other characters in a folder
  path is not verified.
- Like Hostinger's command-line tool, the forms add no `Accept` or
  `Content-Type` header to reads; whether every route answers curl's
  defaults as the SDKs show, including the source as raw mail, is not
  verified. Each command stops after 90 seconds (`--max-time 90`), as in the
  sibling skills, so that Hostinger's answer to a send can still arrive;
  Branespace stops a command after 120 seconds.
- The Agent reads at most 4 pages (100 messages) of one list or search in
  one Run unless you ask for more, never claims that a list is complete, and
  says when a list is incomplete.
- Hostinger's rate limit answers HTTP 429, and repeated limits can block your
  IP address for a while; Hostinger publishes no numbers for it, and the
  skill never retries by itself. Each mailbox may send 1,000 emails a day on
  Business Starter and 3,000 on Business Standard and Premium (100 on free
  trials).
- That Hostinger refuses a hosting API token at the Mail API, and that every
  Mail API token passes the setup's character check, are not verified.
- The skill is instructions to the model, not enforcement: your token's
  mailbox restriction, the allow list, whose effect on sends through the
  Mail API is not verified, and the approval dialog are the enforcement.
- Left out: deleting, moving and flagging mail, emptying, creating, renaming
  and deleting folders, attachment downloads, webhooks, Hostinger's feedback
  route, drafts (the Mail API has none), and Hostinger's MCP server and
  command-line tool.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0. Each query string is
  fixed in its URL, so the forms never need `--url-query`.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
