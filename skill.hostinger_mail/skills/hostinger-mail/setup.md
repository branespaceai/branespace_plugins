# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails
with a token error or exit code 26, walk them through the relevant steps
and let them do everything themselves. The plugin's README has the same
steps.

The skill uses Hostinger's Mail API at
`https://api.mail.hostinger.com/api/v1/` with a Mail API token only:
Hostinger's MCP server, its `hostinger-mail` command-line tool, its hosting
API and mailbox passwords are not supported. Menu names in hPanel come from
Hostinger's help articles and may differ.

## 1. Check curl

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

## 2. Create a Mail API token

In hPanel, the user opens Emails, picks the domain, chooses Agentic mail in
the sidebar, then API (some guides say API access), and chooses Create API
token, as Hostinger's help article describes it. In the dialog:

- Token name: a name that says what the token is for, such as
  `branespace-agent`.
- Mailbox access: Selected mailboxes, with only the mailbox or mailboxes
  the Agent should use; never All mailboxes, which also covers every
  mailbox added later.
- Permissions: Manage all SMTP/IMAP actions only; never Manage webhooks.

Create token shows the token once: the user copies it for step 5 and never
pastes it into a conversation. A lost token cannot be shown again; the user
creates a new one. An order holds at most 10 tokens (from Hostinger's hosting
API reference). A mailbox's own user can also create a token for that
mailbox only, in its webmail under Settings, Agentic Mail, API access (from
Hostinger's help center).

The token is not read-only: Hostinger offers no read-only token, and Manage
all SMTP/IMAP actions covers reading, sending, flagging, moving and
permanently deleting mail and creating, renaming and deleting folders in the
chosen mailboxes. So the token can do everything in those mailboxes,
including deleting. On this computer, the skill's fixed requests and the
user's approval of every command are the only limits; at Hostinger, the
mailbox restriction and the allow list of step 3 are. Hostinger documents
no expiry date for these tokens, so a token works until it is revoked
(inferred).

The user never uses a Hostinger hosting API token, which the account's API
settings create for Hostinger's hosting API: such a token carries the whole
account's permissions and can create and revoke mail tokens and manage
every mailbox.

## 3. Limit outgoing mail

In hPanel's Agentic mail section, each mailbox has an outgoing allow list
and block list; the lists are per mailbox, and Hostinger's help article
names no exact page. When the allow list has entries, the mailbox can send
only to the listed addresses or whole domains, and Hostinger recommends it
for agents that send mail. The user adds only the recipients or domains the
Agent should reach, such as their own other address for the first tests. An
address on the block list is rejected at send time without a bounce, and the
block list wins over the allow list (from Hostinger's help article). Whether
the lists also apply to sends through the Mail API, and whether a send to an
address outside the allow list is refused or answered as sent and then
dropped, is not verified: step 8 tests it.

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.mail.hostinger.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 6
check can pass in this terminal while the Agent's commands fail (with exit
code 6, 7, 28 or 60; not verified), and the skill cannot be used on that
network. If nothing prints, nothing changes. `CURL_HOME` does not matter:
with `-q` first, curl reads no `.curlrc` file. Values of these variables can
contain passwords: the user never pastes them into a conversation.

## 5. Save the token in a curl configuration file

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
save it in the shell history. The user pastes the whole block and presses
Return. When it asks for the token, the user pastes the token and presses
Return; nothing is shown. The user never pastes the token before the block
asks for it. At the prompt, Control-Z does nothing, and Control-C cancels
without saving anything. If the block prints "Nothing was saved.", it has
ended without a token, as after Control-D or once a bash that sets `TMOUT` has
waited that many seconds. The user runs it again before pasting the token. If
bash's `TMOUT` ended the wait after the user had pasted the token but before
they pressed Return, the token is now on the shell's command line, shown: the
user presses Control-C, not Return, to drop it (Control-U would keep it in the
shell's kill ring, from which Control-Y brings it back), then pastes the block
again. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the token even in a shell that runs pasted lines one at
  a time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the token, and the token pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also make
  the block a subshell, so the token and `umask 077` end with it, even when
  Control-C stops it;
- in the first line, `set +x +a` keeps a shell that traces its commands from
  showing the token and one that exports every variable from handing it to
  `rm` and `chmod`, and `unset` drops any variable of the same name, for this
  block only;
- the second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns
  off job control in the block and makes it ignore Control-Z: stopped at the
  prompt and resumed with `fg`, it would show the token as it is pasted (with
  job control on, as zsh leaves it in the block when its `POSIX_JOBS` option
  is set, zsh would refuse that trap and end the block before it asks; and in
  macOS's bash 3.2 the trap has no effect once the user's shell has run any
  `trap` naming TSTP, a known limit: there Control-Z still stops the block,
  and after `fg` the token shows as it is pasted); `trap - DEBUG` drops a
  DEBUG trap that the block would inherit from a bash with `functrace` or
  `extdebug` (bash-preexec can set them), which in bash 5.1 and 5.2 gives the
  terminal back to the user's shell after `mkdir` and `chmod`, so the block
  would still ask but stop in `read -rs`, and the token pasted would go to the
  user's shell; `ulimit -c 0` turns off core files for the block and the
  commands it runs: with them on in the user's shell, Control-\ while the
  block runs a command after the read would leave a core file holding the
  token;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm. It also asks again after anything that cannot be the token, such as
  `fg` typed after Control-Z or a line of the block pasted a second time,
  which would otherwise be saved, and the token pasted next would run as a
  command, shown on the screen and kept in the shell history; Control-D on an
  empty line ends it without a token;
- `umask 077` makes the file that the block writes readable only by the user;
- `read -rs` reads the token without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` in the loop keeps the token only when it holds nothing but ASCII
  letters, digits and the characters `.`, `_`, `~`, `+`, `/`, `=`, `|` and
  `-`, listed one by one so that no language setting widens them, and has at
  least 16 characters, because a quote, a backslash or a space would break the
  header line and a short word such as `fg` is no token; otherwise the loop
  asks again, and the user copies the token again. Hostinger does not publish
  the token's format, so the check knows no prefix (that every Hostinger Mail
  API token passes this check is not verified);
- if the user's bash has the `nocasematch` option set, the check also lets
  through a Kelvin sign and a capital I with a dot above, which match k and i
  there;
- `trap - TSTP` after the loop lets Control-Z stop the block again once the
  token is read: under that trap, zsh would hang after Control-Z while the
  block runs a command such as `rm` (even without that trap, zsh 5.9 now and
  then hangs after such a Control-Z and `fg`, through a race in zsh itself
  that a plain subshell shows too, and Control-C ends it; after `bg` instead
  of `fg`, the block can spin in the background until `kill` with its job
  number, such as `kill %1`, ends it);
- when the loop ends without a token, the line after `trap - TSTP` says
  "Nothing was saved.": after a block that ended without a word, the user
  might paste the token at the shell's prompt, where it would run as a
  command, shown on the screen and kept in the shell history;
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer ..."` with
  the token, which curl reads with `-K`;
- nothing is written without a token, so Control-D at the prompt leaves an old
  file as it was, and the block ends with status 0, which keeps a shell with
  `errexit` on open; `command rm -f` first removes an old file, or a symbolic
  link in its place (such as one into a synced folder of dotfiles), so the
  token is never written through that link (`command` skips an alias or a
  function named `rm`); `>|` writes the new file even when the shell's
  `noclobber` option is set, and `chmod 600` keeps it readable only by the
  user. If removing or writing the file fails, an error message shows why, and
  no token is saved.

The token goes nowhere else: not into an environment variable for
Branespace (such as `HOSTINGER_MAIL_API_TOKEN`), a URL, a command line, a
prompt or a conversation. To replace the token later, the user runs the same
lines again.

## 6. Check it

```sh
ls -ld ~/.config/brane-hostinger ~/.config/brane-hostinger/hostinger.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-hostinger/hostinger.curl https://api.mail.hostinger.com/api/v1/me
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's ME read and prints only the token's order and mailboxes, never
the token: a JSON object with `data` holding `orderResourceId` and
`mailboxes`, each with `resourceId` and `address`. It must list the mailbox
the Agent should use and no mailbox the user did not choose. An error with
`ERR_UNAUTHORIZED` (HTTP 401) means that Hostinger did not accept the token:
it is wrong, revoked or not a Mail API token; the user creates a new Mail
API token if needed (step 2) and writes it again (step 5). The quotes around
`=https` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup. The file holds a live token, so it
is never pasted into a conversation.

## 7. Tell the Agent the paths

The Agent uses only the paths and the mailbox that the user names in a
message in this form, which they keep in their own notes and send at the
start of each conversation:

```text
Hostinger Mail setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-hostinger/hostinger.curl
mailbox: alice@example.com
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-hostinger/hostinger.curl` on
  macOS, or `/home/NAME/.config/brane-hostinger/hostinger.curl` on Linux,
  so that the approval dialog shows the real file. The skill accepts no
  other place.
- `mailbox` is the address of the mailbox the Agent should use, one that
  the step 6 check listed.

The message holds no token, only the paths and the address. The Agent
restates them in its replies, so that later turns of a long conversation
still have them, and asks for this message again when it no longer sees
them.

## 8. First live use

The skill has not been run against a live Hostinger mailbox. The first time,
the user asks the Agent for small steps and compares each with what webmail
shows:

1. a ME read, which must show the order and only the chosen mailboxes;
2. a list of the mailbox's folders, which must show `INBOX` and
   `INBOX.Sent` with `.` as their delimiter;
3. a list of the newest messages in `INBOX`;
4. a read of one message's details;
5. a source read of a small unread test message, then a look in webmail and
   a new read of its details, which show whether the source read marked it
   read;
6. a text read of another test message, after agreeing that it will be
   marked read;
7. a send to another address of the user's own, after checking the review
   and the approval dialog, of a text with a few characters outside ASCII,
   then its confirmation in `INBOX.Sent`, which must list no attachments,
   and a source read of that copy, which must show the agreed subject,
   recipients and text and shows how Hostinger encodes the text (as
   commands.md section 11 compares it);
8. a reply to that test email, from its copy in `INBOX.Sent`, after
   checking that the reply goes to the same other address, and a new read
   of the copy's details, which must show the `\Answered` flag;
9. a send to another address of the user's own that is not on the allow
   list, which shows whether Hostinger refuses it or answers as sent and
   drops it (not verified).

The user never uses important correspondence for a test, and keeps the
token out of any report.

## Replacing the token

Hostinger offers no way to regenerate a Mail API token. To rotate it, or if
it may have leaked, the user creates a new token as in step 2, runs the step
5 lines again with it, checks it with step 6, and then revokes the old token
in hPanel, where step 2 created it. Revoking takes effect at once and cannot
be undone (from Hostinger's hosting API reference).

## Removing access

- To end the Agent's access, the user revokes the token in hPanel, under
  Agentic mail and API, as in step 2. Deleting the key file alone does not
  end the token.
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-hostinger/hostinger.curl
  ```
