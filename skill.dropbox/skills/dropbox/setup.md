# Setup, done by the user in their own terminal

The Agent never runs any command on this page, never runs Ortie and never
reads the token files. When the user asks how to set up the skill, or a
command fails with exit code 26 or with an HTTP 401 that a new token or a new
sign-in can fix (`expired_access_token/`, `invalid_access_token/` or
`missing_scope/`), walk them through the relevant steps and let them run
everything themselves. The plugin's README has the same steps.

The skill uses the Dropbox API v2 with short-lived access tokens from a
Dropbox app that the user creates for their own account. Page and button
names in Dropbox come from Dropbox's documentation and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The skill's commands need curl 7.83.0 or newer: only 7.83.0 and newer stop
with exit code 26 when the token file cannot be opened, and curl 7.82.0
carries on instead and sends the request without the token, which with the
skill's `-sS` prints no warning. Before curl 8.4.0, `--max-filesize` stops a
download only when Dropbox states its size in advance, and whether Dropbox
does so for a file read is not verified: with an older curl, a file that
changed after the Agent read its size can arrive whole, up to Branespace's
786,432-byte output limit, instead of being stopped at 65,536 bytes. So curl
8.4.0 or newer is recommended; the skill was written against curl 8.7.1, which
macOS includes at `/usr/bin/curl`. Ubuntu 22.04 ships curl 7.81.0, which is
too old, and the skill has no other form for it. Core's computer resource runs
on macOS, Linux and Windows, but on Windows a conversation may run only
Windows PowerShell commands, each approved on its own, not the `/usr/bin/env`
commands this skill uses, so the skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that the path
finally leads to. Its owner, the third column, must be `root` or the user,
and only the owner may change it: the first column holds a `w` at most in
the owner's three letters, as in `-rwxr-xr-x` or `-r-xr-xr-x`. The skill
refuses some shared folders in curl's path by their names only, so this line
is what shows that no other account can change the program that reads the
token files.

## 2. Install Ortie

Ortie is an open-source (MIT or Apache-2.0) token helper from the Pimalaya
project. The skill was written against Ortie 3.1.0, its latest release on
2026-12-07:

```sh
brew install pimalaya/tap/ortie
ortie --version
```

The first line uses the project's Homebrew tap, which its README says
installs the latest release. On Debian, Ubuntu and Fedora, the README names
signed package repositories at pkg.pimalaya.org; alternatively, the user
downloads the archive for the computer from the release page,
<https://github.com/pimalaya/ortie/releases/tag/v3.1.0>, and unpacks the
`ortie` program into a folder such as `~/.local/bin`. The project's
`install.sh` script downloads the newest release without checking it, so it
is not recommended here. Ortie runs only in the user's own terminal, so its
path never reaches the skill. Ortie 3 changed its configuration and commands
from 2.x; with an older Ortie, these steps may not work.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to Dropbox directly and check its certificate with curl's
default certificate store. If a proxy name prints and the network allows web
traffic only through that proxy, or a certificate name prints because the
network inspects encrypted traffic, the step 8 check can pass in this
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and the skill cannot be used on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: the user
never pastes them into a conversation.

## 4. Create the Dropbox app

Signed in to Dropbox, the user opens the App Console at
<https://www.dropbox.com/developers/apps> and chooses Create app. Creating
an app means accepting Dropbox's Developer Terms and Conditions; the user
reads them first. Then the user:

- chooses scoped access and the access type. App folder, recommended, lets
  the app reach only its own folder, which Dropbox creates inside the Apps
  folder of the user's Dropbox; the user moves or copies into it the files
  the Agent may read. Full Dropbox lets the app reach every file and folder
  in the user's Dropbox, including folders that others share with them.
  The access type cannot be changed later: a new app is needed;
- names the app. Dropbox's branding guide says that the name must not
  contain the word Dropbox, start with `drop`, or otherwise refer to Dropbox,
  so a name such as `Branespace files alice` suits; with App folder the
  app's folder gets the same name;
- on the Settings tab, under OAuth 2, adds the redirect URI
  `http://localhost:8765/` exactly, with the final `/`, and turns "Allow
  public clients" on: Dropbox's OAuth guide says that this toggle also
  covers PKCE, the sign-in without the app secret that Ortie uses;
- notes the App key; it is an identifier, not a secret. The App secret is
  not needed and stays hidden; the user never chooses "Generate access
  token";
- on the Permissions tab, ticks `files.metadata.read` and
  `files.content.read`, and `files.content.write` only if the Agent should
  save files, then chooses Save changes. The console may keep
  `account_info.read` ticked; the skill does not ask for it (whether the
  console requires it is not verified).

A new app is in development status: Dropbox's developer guide says that it
can be linked only to the account that created it until that account
enables more users. The user does not apply for production status; the app
serves only them.

`files.metadata.read` reads names, paths, sizes and dates;
`files.content.read` reads file content; both cannot change anything.
`files.content.write` creates, changes, moves and deletes files: with App
folder, in the app's folder only; with Full Dropbox, every file in the
user's Dropbox, including files in folders that others share with them. No
sharing, account or team scope is needed.

## 5. Configure Ortie

The user writes this file at `~/.config/ortie/config.toml`, with their App
key in place of both `APP-KEY`, and without the `dropbox-upload` part if they
do not want the Agent to save files. If the file already holds other Ortie
accounts, they add these two accounts to it.

```toml
[accounts.dropbox-read]
client-id = "APP-KEY"
extras.token_access_type = "offline"
endpoints.authorization = "https://www.dropbox.com/oauth2/authorize"
endpoints.token = "https://api.dropboxapi.com/oauth2/token"
endpoints.redirection = "http://localhost:8765/"
scopes = ["files.metadata.read", "files.content.read"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "dropbox-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a dropbox-read -w "$(cat)"'

[accounts.dropbox-upload]
client-id = "APP-KEY"
extras.token_access_type = "offline"
endpoints.authorization = "https://www.dropbox.com/oauth2/authorize"
endpoints.token = "https://api.dropboxapi.com/oauth2/token"
endpoints.redirection = "http://localhost:8765/"
scopes = ["files.metadata.read", "files.content.write"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "dropbox-upload", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a dropbox-upload -w "$(cat)"'
```

- Both accounts use the same app and differ in their scopes. Ortie asks
  Dropbox for exactly those scopes when signing in and again on each
  refresh, and Dropbox's documentation says that it then grants only those.
- There is no `client-secret` line: Ortie then signs in as a public client
  with PKCE (S256, its default), as Dropbox recommends for desktop programs.
- `extras.token_access_type = "offline"` adds `token_access_type=offline` to
  the sign-in address, which Dropbox needs to issue a refresh token.
- `endpoints.redirection` names port 8765 because Dropbox accepts only a
  redirect URI registered exactly; without a port, Ortie would pick a random
  one. Ortie waits on that port for the browser to come back (not verified).
- There is no `endpoints.revocation`: Dropbox's token revocation is not the
  standard form that `ortie token revoke` sends; the user revokes access as
  Removing access says.
- The storage lines keep each account's token in the macOS Keychain, under
  the service `ortie` and the account's name. The write command puts the
  token text, including the refresh token, on the command line of `security`
  while it runs, so other programs running as the user, and administrators,
  can briefly see it in the process list; that happens in the user's own
  session at sign-in and whenever Ortie refreshes a token.

On Linux, the storage lines use `secret-tool` instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "dropbox-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/dropbox-read service ortie account dropbox-read"
```

## 6. Sign in with Ortie

```sh
ortie -a dropbox-read auth get
ortie -a dropbox-read token inspect
```

Ortie prints a sign-in link; the user opens it in the browser, signs in to
Dropbox with the account whose files the Agent may read, checks the app's
name and the permissions that Dropbox shows, and allows them. The browser
then returns to `http://localhost:8765/`, where Ortie stores the token. The
second line prints only facts about the token: its type, dates, whether a
refresh token is present and the granted scopes, never the token itself. The
user checks that a refresh token is present and that the scopes include
`files.content.read` but not `files.content.write`.

Only for saving files:

```sh
ortie -a dropbox-upload auth get
ortie -a dropbox-upload token inspect
```

The user signs in with the same Dropbox account, and the scopes must include
`files.content.write`. That both sign-ins of the same app stay valid side by
side is not verified. If Ortie cannot capture the redirect itself (for
example, port 8765 is taken), it prints how to finish the sign-in in the
user's own terminal with the address the browser was sent to (not verified
with Dropbox). That address contains an authorization code and is never
pasted into a conversation.

## 7. Write the token files

The user pastes this block and presses Return:

```sh
(
set +e +x +a
unset DROPBOX_TOKEN DROPBOX_FILE
mkdir -p -m 700 ~/.config/brane-dropbox
chmod 700 ~/.config/brane-dropbox
umask 077
rm -f ~/.config/brane-dropbox/read.curl
ortie -a dropbox-read token refresh
DROPBOX_TOKEN=$(ortie -a dropbox-read token show) && DROPBOX_FILE=read.curl || DROPBOX_FILE=
case "$DROPBOX_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) DROPBOX_FILE= ;; esac
[ ${#DROPBOX_TOKEN} -ge 20 ] || DROPBOX_FILE=
[ -n "$DROPBOX_FILE" ] && rm -f ~/.config/brane-dropbox/"$DROPBOX_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$DROPBOX_TOKEN" >| ~/.config/brane-dropbox/"$DROPBOX_FILE" || DROPBOX_FILE=
[ -z "$DROPBOX_FILE" ] || chmod 600 ~/.config/brane-dropbox/"$DROPBOX_FILE" || DROPBOX_FILE="$DROPBOX_FILE was written, but chmod 600 failed; remove it with: rm -f ~/.config/brane-dropbox/$DROPBOX_FILE"
printf 'Dropbox read token file: %s\n' "${DROPBOX_FILE:-none; nothing was saved}"
)
```

In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  no command, Ortie included, can take a later pasted line as its input.
  They also run the lines in a subshell, a copy of the shell that ends with
  the block: the token, its variables and `umask 077` are gone when the block
  ends, even when Control-C stops it, and the terminal's own variables and
  settings stay as they were;
- `set +e +x +a` turns off, inside the block, three shell options that the
  user may have set: `set -e`, which would end the block at the first
  failing command, such as a failed `token refresh`, before its last line,
  and close a shell that has it on; `set -x`, which would print each line
  with the token on the screen; and `set -a`, which would hand the token to
  every program the block starts. `unset` then removes any `DROPBOX_TOKEN` or
  `DROPBOX_FILE` that the terminal already had, so that one exported there
  cannot pass the token to those programs either;
- `mkdir` and `chmod` make a folder that only the user can open, and
  `umask 077` makes new files readable only by the user;
- the `rm -f` right after `umask 077` removes the old token file first, so a
  run that fails leaves no token file and the last line's "none" is true;
- `token refresh` asks Dropbox for a fresh access token and prints only a
  receipt with its lifetime;
- `token show` prints the token into the shell variable `DROPBOX_TOKEN`, so
  it is never shown and is in no program's command line; if Ortie fails, the
  file name is cleared;
- the `case` line and the length line write nothing unless the token is at
  least 20 characters long and holds only the characters that the `case`
  line lists: ASCII letters, digits, `.`, `_`, `~`, `+`, `/`, `=` and `-`,
  the characters that a bearer token may hold, so that a quote, a backslash
  or a space cannot break the file's quoted line. The letters are spelled out
  one by one because macOS's bash lets a range such as `A-Z` match accented
  letters too;
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer ..."`,
  the header that Dropbox's documentation names, which curl reads with `-K`;
- the second `rm -f` removes the token file, or a symbolic link in its
  place, again right before the write, so that the new file is a regular
  file that `umask 077` creates readable only by the user; `>|` writes it
  even when the shell's `noclobber` option is set; and if removing or
  writing it fails, `DROPBOX_FILE=` clears the name;
- `chmod 600` sets the file's mode; if it fails after the write, the last
  line says that the file was written and gives the `rm -f` line that
  removes it;
- the last `printf` names the file written, or says that nothing was saved.

The block is written for zsh and bash, the default shells of macOS and of
most Linux distributions; in another shell, such as fish, the user first
starts `zsh` or `bash` and pastes it there. The lines hold no `!`, which zsh
reads as a history reference in an interactive terminal. An access token
lasts four hours in Dropbox's examples, so the user pastes the block again
before each session and whenever the Agent reports an expired or invalid
token (HTTP 401).

Only right before the user wants the Agent to save a file, the same block
for the upload token:

```sh
(
set +e +x +a
unset DROPBOX_TOKEN DROPBOX_FILE
mkdir -p -m 700 ~/.config/brane-dropbox
chmod 700 ~/.config/brane-dropbox
umask 077
rm -f ~/.config/brane-dropbox/upload.curl
ortie -a dropbox-upload token refresh
DROPBOX_TOKEN=$(ortie -a dropbox-upload token show) && DROPBOX_FILE=upload.curl || DROPBOX_FILE=
case "$DROPBOX_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) DROPBOX_FILE= ;; esac
[ ${#DROPBOX_TOKEN} -ge 20 ] || DROPBOX_FILE=
[ -n "$DROPBOX_FILE" ] && rm -f ~/.config/brane-dropbox/"$DROPBOX_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$DROPBOX_TOKEN" >| ~/.config/brane-dropbox/"$DROPBOX_FILE" || DROPBOX_FILE=
[ -z "$DROPBOX_FILE" ] || chmod 600 ~/.config/brane-dropbox/"$DROPBOX_FILE" || DROPBOX_FILE="$DROPBOX_FILE was written, but chmod 600 failed; remove it with: rm -f ~/.config/brane-dropbox/$DROPBOX_FILE"
printf 'Dropbox upload token file: %s\n' "${DROPBOX_FILE:-none; nothing was saved}"
)
```

That file's token can change and delete every file that the app can reach
for up to four hours, so the user removes it once the save is done:

```sh
rm -f ~/.config/brane-dropbox/upload.curl
```

## 8. Check it

```sh
ls -ld ~/.config ~/.config/brane-dropbox ~/.config/brane-dropbox/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-dropbox/read.curl -H 'Content-Type: application/json' --data-raw '{"path": "", "limit": 25}' https://api.dropboxapi.com/2/files/list_folder
```

The `ls -ld` line shows the folders and the file themselves. None of the three
lines may start with `l`, a symbolic link, or the token file lives somewhere
else than its path says; the second must show `drwx------` and the third
`-rw-------`, and all three the user's own name as owner. A `~/.config` that
is a link, for example into a folder of dotfiles that is synced or published,
would carry the token file there. The curl line is the skill's LIST_FOLDER of
the top folder that the app can reach: it prints the names and paths of up to
about 25 items, never the token, and changes nothing. With App folder access,
a new app's folder is empty, so `entries` is empty. An error ending in `401`
means that Dropbox refused the token, and the `error_summary` printed before
it says why: for `expired_access_token` or `invalid_access_token` the user
repeats step 7, and step 6 if Ortie's refresh fails; for `missing_scope` the
user checks the app's permissions (step 4) and signs in again (steps 6 and 7);
`user_suspended` means that the Dropbox account is suspended, which a new
token does not fix. The quotes around `=https` are needed because zsh, the
default shell on macOS, reads a word that starts with `=` as a command lookup.
The token file holds a live token, so it is never pasted into a conversation,
attached or shared.

## 9. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this
form, which they keep in their own notes and send at the start of each
conversation:

```text
Dropbox setup
curl: /usr/bin/curl
read token file: /Users/alice/.config/brane-dropbox/read.curl
upload token file: /Users/alice/.config/brane-dropbox/upload.curl
```

- `curl` is the output of `command -v curl`, or the path of a newer curl from
  step 1. The skill takes only a path of plain parts between single `/`, each
  of ASCII letters, digits, `.`, `_` and `-`, never `.` or `..`, the last of
  them `curl`. It refuses a curl under `/tmp`, `/private`, `/var`, `/dev`,
  `/proc`, `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore`, in any letter case, or a top-level
  folder whose name starts with a dot, such as `/.vol`, which other accounts,
  other computers or removable disks can fill or which lead into such folders.
- The token files' paths are full paths in the user's home folder, without
  `~`: `/Users/NAME/.config/brane-dropbox/` on macOS or
  `/home/NAME/.config/brane-dropbox/` on Linux, with `read.curl` or
  `upload.curl`, so that the approval dialog shows the real file. The skill
  accepts no other place. The upload line is needed only for saving files.

The message holds no token, only the paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and
asks for this message again when it no longer sees them.

## Renewing the token files

When the Agent reports exit code 26, or an expired or invalid token (HTTP 401
with `expired_access_token` or `invalid_access_token`), the user pastes the
read block of step 7 again, or the upload block before a save. If Ortie's
refresh fails, the user signs in again with the `auth get` line of step 6.
For HTTP 401 with `missing_scope`, the user checks the app's permissions
(step 4) and signs in again (steps 6 and 7). For `user_suspended` or
`route_access_denied`, a new token does not help. The Agent suggests only
the lines on this page, never a command line from Ortie's or Dropbox's error
messages.

## Removing access

- In Dropbox, under Settings, Connected apps
  (<https://www.dropbox.com/account/connected_apps>), the user disconnects
  the app, which ends its access for both sign-ins.
- Deleting the app in the App Console, on its Settings tab, stops every
  sign-in that uses it.
- Then the user deletes the stored tokens and the token files on the
  computer:

```sh
security delete-generic-password -s ortie -a dropbox-read
security delete-generic-password -s ortie -a dropbox-upload
secret-tool clear service ortie account dropbox-read
secret-tool clear service ortie account dropbox-upload
rm -f ~/.config/brane-dropbox/read.curl ~/.config/brane-dropbox/upload.curl
```

The first two lines are for macOS and the next two for Linux. Deleting the
stored tokens does not revoke the app's access at Dropbox, and an access
token that was already issued stays valid until it expires.
