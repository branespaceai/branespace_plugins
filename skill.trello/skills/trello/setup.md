# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or exit code 26, walk them through the relevant steps and let them
run everything themselves. The plugin's README has the same steps.

The skill uses Trello's REST API at `https://api.trello.com/1/` with an API
key and a token that the user creates for their own Trello account. Page and
button names in Trello come from Trello's documentation and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, but
only 7.83.0 stops with exit code 26 when the `-K` file cannot be opened.
curl 7.82.0 carries on instead and sends the request without the key and
the token, and with the skill's `-sS` it prints no warning. curl 8.4.0 or
newer stops oversized responses more reliably; the skill was written against
curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux distributions ship
different versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the
skill has no other form for it. Core's computer resource runs on macOS,
Linux and Windows, but on Windows a conversation may run only Windows
PowerShell commands, each approved on its own, not the `/usr/bin/env`
commands this skill uses, so the skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that the path
finally leads to. Its owner, the third column, must be `root` or the user,
and only the owner may change it: the first column holds a `w` at most in
the owner's three letters, as in `-rwxr-xr-x` or `-r-xr-xr-x`. The skill
refuses some shared folders in curl's path by their names only, so this
line is what shows that no other account can change the program that reads
the key file.

## 2. Create an API key

Trello issues API keys for apps, which the user creates on Trello's app
administration page, `https://trello.com/apps/admin`, while signed in to
Trello. There the user:

- reads the Joint Development Agreement that Trello shows on a first visit,
  and Atlassian's Developer Terms, which govern Trello's API, and continues
  only if they accept them (see the README's section on Trello's terms);
- chooses New and creates an app in one of their Workspaces, chooses "My
  app doesn't use Power-Up capabilities", and names it, for example,
  `Branespace (personal)`; the form also asks for e-mail addresses and an
  author;
- opens the app's Trello Auth tab and chooses Generate a new API Key;
- copies the key and never pastes it into a conversation.

The app's secret, on the same tab, serves OAuth 1.0 and is not needed;
nothing else in the app needs changing, and no allowed origin is needed,
because the token page in step 3 redirects nowhere. Trello says that a key
alone grants no access to anyone's data, but Atlassian's Developer Terms
treat developer credentials as confidential, so the key stays private too.

## 3. Create a token

In the same browser, signed in as the Trello user whose boards the Agent
may reach, the user opens Trello's authorization page with the key in place
of KEY, choosing one of the two addresses:

```text
https://trello.com/1/authorize?expiration=30days&scope=read&response_type=token&key=KEY
https://trello.com/1/authorize?expiration=30days&scope=read,write&response_type=token&key=KEY
```

- `scope=read` lets the token read only, so Trello itself refuses every
  write. The user picks it unless they want the Agent to create, change,
  archive or comment on cards; then `scope=read,write`. Never `account`,
  which also reads the member's e-mail address, writes member information
  and marks notifications read, and which this skill never needs.
- `expiration` may be `1hour`, `1day`, `30days` or `never`. A token that
  expires bounds how long a leaked one works; `1day` suits a first try, and
  `never` only a user who revokes the token themselves when done.
- The page shows the app's name, the access and how long it lasts; the user
  checks them and chooses Allow. Trello then shows the token on the page,
  not in the address, and
  the user copies it and never pastes it into a conversation. The key in the
  address stays in the browser's history.

Trello's guide says that a token grants access to the user's whole account,
as far as its scope allows, on every board the user can reach; Trello has no
token for one board only.

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to Trello directly and check its certificate with curl's
default certificate store. If a proxy name prints and the network allows web
traffic only through that proxy, or a certificate name prints because the
network inspects encrypted traffic, the step 6 check can pass in this
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and the skill cannot be used on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: the user
never pastes them into a conversation.

## 5. Save the key and the token in a curl configuration file

```sh
(
set +x +a; unset TRELLO_KEY TRELLO_TOKEN TRELLO_FILE
mkdir -p -m 700 ~/.config/brane-trello
chmod 700 ~/.config/brane-trello
umask 077
TRELLO_KEY=; while [ -z "$TRELLO_KEY" ]; do printf 'Trello API key (hidden), then Return: '; read -rs TRELLO_KEY || break; printf '\n'; done
TRELLO_TOKEN=; while [ -z "$TRELLO_TOKEN" ]; do printf 'Trello token (hidden), then Return: '; read -rs TRELLO_TOKEN || break; printf '\n'; done
case "$TRELLO_KEY$TRELLO_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*) TRELLO_FILE= ;; *) TRELLO_FILE=trello.curl ;; esac
[ ${#TRELLO_KEY} -ge 20 ] && [ ${#TRELLO_TOKEN} -ge 20 ] || TRELLO_FILE=
[ -n "$TRELLO_FILE" ] && rm -f ~/.config/brane-trello/"$TRELLO_FILE" && printf 'header = "Authorization: OAuth oauth_consumer_key=\\"%s\\", oauth_token=\\"%s\\""\n' "$TRELLO_KEY" "$TRELLO_TOKEN" >| ~/.config/brane-trello/"$TRELLO_FILE" && chmod 600 ~/.config/brane-trello/"$TRELLO_FILE" || TRELLO_FILE=
printf 'Trello key file: %s\n' "${TRELLO_FILE:-none; nothing was saved}"
)
```

The user pastes the whole block and presses Return. When it asks for the key,
the user pastes the key and presses Return; when it asks for the token, the
user pastes the token and presses Return. Nothing is shown while either is
pasted. The user never pastes the key or the token before the block asks for
it. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the key even in a shell that runs pasted lines one at a
  time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the key, and the key and the token pasted afterwards would
  run as commands, shown on the screen and kept in the shell history. They
  also run the block in a subshell, so the key, the token and `umask 077` end
  with the block, even if the user presses Control-C at a prompt;
- each loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm;
- `set +x +a` keeps a shell that traces its commands from showing the values
  and one that exports every variable from handing them to `rm` and `chmod`,
  and `unset` drops any variable of the same names, for this block only;
  `umask 077` makes the files it creates readable only by the user;
- `read -rs` reads the key and the token without showing them, so they
  appear neither on the screen nor in the shell history;
- the `case` line and the length line write nothing unless the key and the
  token are each at least 20 characters long and hold only the ASCII letters
  and digits that the `case` line lists: a quote, a backslash or a space
  would break the file's quoted line. The letters are spelled out one by one
  because macOS's bash lets a range such as `A-Z` match accented letters
  too. Trello's OpenAPI description gives a key as 32 hexadecimal characters
  and shows a token of 64; whether every token has that form is not
  verified, so the lines check only the characters and the length;
- `printf` is built into the shell (zsh and bash), so neither value is in any
  program's command line;
- the file holds exactly one line,
  `header = "Authorization: OAuth oauth_consumer_key=\"...\", oauth_token=\"...\""`,
  the `Authorization` header that Trello's authorization guide documents,
  which curl reads with `-K`;
- `rm -f` first removes an old key file, or a symbolic link in its place,
  so that the new file is a regular file that `umask 077` creates readable
  only by the user; `>|` writes it even when the shell's `noclobber`
  option is set; and if removing it, writing it or `chmod 600` fails,
  `TRELLO_FILE=` clears the name;
- the last `printf` names the file written, or says that nothing was saved.

The lines hold no `!`, which zsh, the default shell on macOS, reads as a
history reference in an interactive terminal. The key and the token go
nowhere else: not into an environment variable for Branespace, a URL, a
command line, a prompt or a conversation. To replace them later, the user
runs the same lines again.

## 6. Check it

```sh
ls -ld ~/.config ~/.config/brane-trello ~/.config/brane-trello/trello.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-trello/trello.curl 'https://api.trello.com/1/members/me?fields=username,fullName'
```

The `ls -ld` line shows the folders and the file themselves. None of the
three lines may start with `l`, a symbolic link, or the key file lives
somewhere else than its path says; the second must show `drwx------` and the
third `-rw-------`, and all three the user's own name as owner. A `~/.config`
that is a link, for example into a folder of dotfiles that is synced or
published, would carry the key file there. The curl line prints the
account's `id`, `username` and `fullName`, and changes nothing. An error
ending in `401` means that the key or the token is wrong, expired or
revoked, or that the file has no header line: the user writes it again
(step 5), with a new token if needed (step 3). The quotes around `=https` are
needed because zsh, the default shell on macOS, reads a word that starts
with `=` as a command lookup, and the quotes around the address keep zsh
from reading `?` as a file pattern. The file holds a live key and token, so
it is never pasted into a conversation.

## 7. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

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
  letter case, or a top-level folder whose name starts with a dot, such as
  `/.vol`, which other accounts or removable disks can fill or which lead into
  such folders.
- `config` is the full path of the key file, in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-trello/trello.curl` on macOS or
  `/home/NAME/.config/brane-trello/trello.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no key or token, only the two paths. The Agent restates
them in its replies, so that later turns of a long conversation still have
them, and asks for this message again when it no longer sees them.

## 8. First live use

The first time, the user asks the Agent for small steps and compares each
with what Trello shows:

1. a list of their open boards;
2. the lists of one board and the cards of one list;
3. with a read and write token, on a test board of their own without other
   members, Power-Ups or automations: one new card, one comment on it, one
   change of its name or due date, and archiving it, each approved on its
   own.

The user never tests on a board that other people use, writes nothing
private in these tests, and keeps the key and the token out of any report.

## Replacing the token

A token stops working when it expires or is revoked, and Trello then
answers HTTP 401 with `invalid token`. The user creates a new token (step 3)
and runs the lines of step 5 again with the same key; nothing else changes.

## Removing access

- In Trello, on the account page `https://trello.com/u/USERNAME/account`,
  under Applications, the user chooses Revoke next to the app. Trello's
  guide says that a revoked token can no longer be used.
- Then the user deletes the key file:

  ```sh
  rm -f ~/.config/brane-trello/trello.curl
  ```
