# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
a token error or exit code 26, walk them through the relevant steps and let
them do everything themselves. The plugin's README has the same steps.

The skill uses ClickUp's API version 2 at `https://api.clickup.com/api/v2/`
with the user's personal API token only: OAuth app tokens and ClickUp's
hosted MCP server are not supported. Menu names in ClickUp come from
ClickUp's documentation and may differ.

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
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill has
no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this skill
uses, so the skill cannot run there.

## 2. Get the personal API token

In ClickUp, the user clicks their avatar in the upper-right corner, chooses
Settings, then Apps in the sidebar, and under API Token chooses Generate, or
Regenerate if a token exists, as ClickUp's developer documentation describes
it, and copies the token, which starts with `pk_`. Members, admins, guests
and limited members with full edit permission may use a personal API token
in a Workspace; other limited members may not, and on the Business Plus and
Enterprise plans an admin can turn the Personal API Tokens permission off
(from ClickUp's help center).

The token acts as the user: it reaches every Workspace the user created or
joined, with the same access the user has in the browser, so it can do
everything the user can do in ClickUp, including deleting tasks, Lists and
Spaces, and it cannot be limited to reading or to some Workspaces. Personal
tokens never expire; third-party guides say that the token works until the
user regenerates it (not verified). ClickUp offers no narrower token for one
person: there is no read-only token, and an OAuth app needs a Workspace admin
and a client secret and has no scopes either. The skill's fixed requests and
the user's approval of every command are the only limits.

The user copies the token for step 4 and never pastes it into a
conversation. For the first writes, the user picks a disposable List without
consequential automations, because new tasks and comments notify people and
can start automations.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.clickup.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 5
check can pass in this terminal while the Agent's commands fail (with exit
code 6, 7, 28 or 60; not verified), and the skill cannot be used on that
network. If nothing prints, nothing changes. `CURL_HOME` does not matter:
with `-q` first, curl reads no `.curlrc` file. Values of these variables can
contain passwords: the user never pastes them into a conversation.

## 4. Save the token in a curl configuration file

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
  `read -rs` waits for the token even in a shell that runs pasted lines one
  at a time, such as macOS's bash 3.2; without them, `read` would take the
  next pasted line as the token, and the token pasted afterwards would run
  as a command, shown on the screen and kept in the shell history. They also
  make the block a subshell, so the token and `umask 077` end with it, even
  when Control-C stops it;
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
- `read -rs` reads the token without showing it, so it appears neither on
  the screen nor in the shell history;
- the `case` in the loop keeps the token only when it holds nothing but
  letters, digits and `_` and starts with `pk_`, because a quote, a backslash
  or a space would break the header line and any other kind of token would not
  work; the letters are ASCII and listed one by one, because a range such as
  `A-Z` can match accented letters in some shells and locales; otherwise the
  loop asks again, and the user copies the token again (that every ClickUp
  token passes this check is not verified);
- if the user's bash has the `nocasematch` option set, the check also lets
  through `PK_`, a Kelvin sign and a capital I with a dot above, which match
  `pk_`, k and i there;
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
- the file holds exactly one line, `header = "Authorization: pk_..."` with the
  token and no `Bearer`, as ClickUp's documentation shows it, which curl reads
  with `-K`;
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
Branespace (such as `CLICKUP_API_TOKEN`), a URL, a command line, a prompt or
a conversation. To replace the token later, the user runs the same lines
again.

## 5. Check it

```sh
ls -ld ~/.config/brane-clickup ~/.config/brane-clickup/clickup.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-clickup/clickup.curl https://api.clickup.com/api/v2/user
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's USER read and prints only the user's account, never the token: a
JSON object with `user` holding the user's `id`, `username`, `email` and
settings. An error with an `ECODE` such as `OAUTH_019` means that ClickUp did
not accept the token: it is wrong or, by reports that are not verified,
regenerated or written with `Bearer`; the user writes it again (step 4). The
quotes around `=https` are needed because zsh, the default shell on macOS,
reads a word that starts with `=` as a command lookup. The file holds a live
token, so it is never pasted into a conversation.

## 6. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
ClickUp setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-clickup/clickup.curl
workspace: 9012345678
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-clickup/clickup.curl` on macOS, or
  `/home/NAME/.config/brane-clickup/clickup.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.
- `workspace` is optional: the digits right after `https://app.clickup.com/`
  in the browser while the Workspace is open, which ClickUp's help center
  calls the Workspace ID. With it, the Agent can list the Workspace's Spaces
  without first listing the user's Workspaces, a read that sends the names
  and e-mail addresses of every member to the model provider.

The message holds no token, only the paths and that ID. The Agent restates
them in its replies, so that later turns of a long conversation still have
them, and asks for this message again when it no longer sees them.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with what ClickUp shows:

1. a USER read, which must name the user;
2. a list of the Workspace's Spaces;
3. the Folders of one Space and their Lists, and the Lists outside Folders;
4. a read of one List, with its statuses;
5. a list of that List's tasks;
6. a read of one task and its comments;
7. on a disposable List, a new test task, after checking the review and the
   approval dialog, and a read that confirms it;
8. a list of that List's tasks created since the start (00:00 UTC) of the day
   before the test, and a list of those created between that time and the
   start of the day after the test, both of which must show the test task with
   the marker in its `description` and `text_content`;
9. separately, a comment of two lines on that test task, and a read that
   confirms it and shows how ClickUp keeps the line break;
10. on a disposable List with a required Custom Field, a new test task, which
    ClickUp should refuse (not verified), and a read that shows that no task
    was created.

The user never uses an important List for a test, and keeps the token out of
any report.

## Replacing the token

If the token may have leaked, or to rotate it, the user chooses Regenerate
where step 2 shows the token and runs the step 4 lines again with the new
token. ClickUp's documentation does not say what happens to the old token;
third-party guides say that it stops working at once, which also breaks
every other integration that uses it (not verified).

## Removing access

- To end the Agent's access, the user regenerates the token as above; by
  those guides the old token then stops working (not verified), and ClickUp
  documents no other way to revoke a personal token. Deleting the key file
  alone does not end the token.
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-clickup/clickup.curl
  ```
