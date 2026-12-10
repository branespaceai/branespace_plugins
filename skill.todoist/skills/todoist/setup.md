# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or exit code 26, walk them through the relevant steps and let them
do everything themselves. The plugin's README has the same steps.

The skill uses the Todoist API v1 at `https://api.todoist.com/api/v1/` with
the user's personal API token only: OAuth application tokens, the official
Todoist command-line tool and Todoist's hosted MCP server are not supported.
Menu names in Todoist come from Todoist's help center and may differ.

## 1. Check curl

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

## 2. Get the personal API token

In Todoist's web app, the user clicks their avatar at the top left, chooses
Settings, then the Integrations tab and its Developer tab, and chooses Copy
API token, as Todoist's help center describes it; the token is copied to the
clipboard. Todoist's examples show such a token as 40 lower-case hexadecimal
characters.

The token acts as the user: it reaches every project the user owns or
joined, with the same access the user has in the app, so it can do
everything the user can do in Todoist, including completing and deleting
tasks and deleting projects, and it cannot be limited to reading or to some
projects. Todoist gives a personal API token no scopes: it documents
narrower scopes, such as read-only `data:read` or `task:add`, only for OAuth
applications, which need their own registration and a sign-in in the
browser, and whose tokens expire after one hour for newly created
applications. Todoist documents no expiry for the personal token (not
verified). The skill's fixed requests and the user's approval of every
command are the only limits.

The user copies the token for step 4 and never pastes it into a
conversation. For the first writes, the user picks a disposable project of
their own, without collaborators or connected integrations, because new
tasks and comments are visible to everyone in a project and reach the
integrations connected to it.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.todoist.com` directly and check its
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
set +x +a; unset TD_TOKEN
set +m; trap '' TSTP; trap - DEBUG
mkdir -p -m 700 ~/.config/brane-todoist
chmod 700 ~/.config/brane-todoist
umask 077
TD_TOKEN=; while [ -z "$TD_TOKEN" ]; do printf 'Todoist API token (hidden), then Return: '; read -rs TD_TOKEN || break; printf '\n'; done
case "$TD_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789]*) printf 'Unexpected characters: nothing was saved.\n' ;; ????????????????????????????????????????) rm -f ~/.config/brane-todoist/todoist.curl && printf 'header = "Authorization: Bearer %s"\n' "$TD_TOKEN" >| ~/.config/brane-todoist/todoist.curl && chmod 600 ~/.config/brane-todoist/todoist.curl ;; *) printf 'Not a 40-character API token: nothing was saved.\n' ;; esac
)
```

The user pastes the whole block and presses Return. When it asks for the
token, the user pastes the token and presses Return; nothing is shown. The
user never pastes the token before the block asks for it. In these lines:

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
- the second line, `set +m; trap '' TSTP; trap - DEBUG`, turns off job control
  in the block and makes it ignore Control-Z: stopped at the prompt and
  resumed with `fg`, it would show the token as it is pasted (with job control
  on, as zsh leaves it in the block when its `POSIX_JOBS` option is set, zsh
  would refuse that trap and end the block before it asks); `trap - DEBUG`
  drops a DEBUG trap that the block would inherit from a bash with `functrace`
  or `extdebug` (bash-preexec can set them), which in bash 5.1 and 5.2 gives
  the terminal back to the user's shell after `mkdir` and `chmod`, so the
  block would still ask but stop in `read -rs`, and the token pasted would go
  to the user's shell;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a
  paste, while bash 3.2 may already be running the block, so that Return
  does no harm;
- `umask 077` makes the file that the block writes readable only by the user;
- `read -rs` reads the token without showing it, so it appears neither on
  the screen nor in the shell history;
- the `case` line writes the file only when the token holds nothing but
  letters and digits and has exactly 40 characters, because a quote, a
  backslash or a space would break the header line and Todoist's examples show
  tokens of 40 characters; the letters are ASCII and listed one by one,
  because a range such as `A-Z` can match accented letters in some shells and
  locales; otherwise it prints a message and saves nothing (when replacing a
  token, the old file stays as it was), and the user copies the token again
  (that every Todoist token passes this check is not verified);
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer ..."` with
  the token, the header that Todoist's reference shows, which curl reads with
  `-K`;
- `rm -f` first removes an old file, or a symbolic link in its place (such as
  one into a synced folder of dotfiles), so the token is never written through
  that link; `>|` writes the new file even when the shell's `noclobber` option
  is set, and `chmod 600` keeps it readable only by the user. If removing or
  writing the file fails, an error message shows why, and no token is saved.

The token goes nowhere else: not into an environment variable for
Branespace (such as `TODOIST_API_TOKEN`), a URL, a command line, a prompt or
a conversation. To replace the token later, the user runs the same lines
again.

## 5. Check it

```sh
ls -ld ~/.config/brane-todoist ~/.config/brane-todoist/todoist.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-todoist/todoist.curl 'https://api.todoist.com/api/v1/projects?limit=50'
```

The folder must show `drwx------` and the file `-rw-------`. The curl line is
the skill's PROJECTS read and prints only the user's projects, never the
token: a JSON object whose `results` list the projects, one of them, the
Inbox, with `"inbox_project":true`, and `next_cursor`. An error with
`UNAUTHORIZED` and HTTP 401 means that Todoist did not accept the token: it
is wrong or was replaced by a new one; the user writes it again (step 4).
The quotes around `=https` are needed because zsh, the default shell on
macOS, reads a word that starts with `=` as a command lookup, and the quotes
around the URL keep zsh from reading its `?` as a file pattern. The file
holds a live token, so it is never pasted into a conversation.

## 6. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
Todoist setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-todoist/todoist.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-todoist/todoist.curl` on macOS, or
  `/home/NAME/.config/brane-todoist/todoist.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them, and
asks for this message again when it no longer sees them.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with what Todoist shows:

1. a PROJECTS read, which must list the user's projects and mark the Inbox
   with `"inbox_project":true`;
2. a read of one project and a list of its sections;
3. a list of that project's tasks, and of one section's tasks;
4. a filtered list with a space, an `&` and a `#`, such as `#Work & today`
   for one of the user's projects, which must show the same tasks as the
   same filter in Todoist;
5. a read of one task and its comments;
6. a list of the user's labels;
7. in a disposable project, a new test task, after checking the review and
   the approval dialog and choosing "Approve once", and a read that
   confirms it, whose `added_by_uid` must equal the user's ID from the
   account check;
8. a list of that project's tasks, which must show the test task with the
   marker in its `description`;
9. separately, a comment of two lines on that test task, and a read that
   confirms it and shows how Todoist keeps the line break;
10. a filter that Todoist cannot read, such as `today &`, which Todoist
    should refuse with HTTP 400 (not verified).

The user never uses an important project for a test, and keeps the token out
of any report.

## Replacing the token

If the token may have leaked, or to rotate it, the user chooses Issue a new
API token where step 2 shows the token and runs the step 4 lines again with
the new token. Todoist's help center says that a new token also logs the
account out of Todoist on all devices; that the old token stops working at
once is not stated there (not verified).

## Removing access

- To end the Agent's access, the user issues a new API token as above;
  whether the old token then stops working at once is not verified.
  Deleting the key file alone does not end the token.
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-todoist/todoist.curl
  ```
