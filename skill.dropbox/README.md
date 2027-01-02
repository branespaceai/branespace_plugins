# Dropbox skill (curl)

This plugin is a Branespace Agent skill that lets an Agent find, browse and
read your Dropbox files, and save one new small text file when you ask,
using short-lived access tokens from a Dropbox app that you create for your
own account. The skill teaches the Agent to run curl, the command-line HTTP
tool that macOS includes and Linux distributions offer, as ordinary computer
commands that you approve one at a time. Each command calls the Dropbox API
v2 at `https://api.dropboxapi.com/2/files/` or
`https://content.dropboxapi.com/2/files/`.

It lists a folder about 25 items at a time and pages through the rest,
searches your Dropbox, shows a file's or folder's details and reads small
text files. When you ask, it saves one new text file: the skill tells the
Agent to save only after you agree to the exact path and text, and the save
needs its own approval. None of the skill's forms deletes, moves, renames,
copies or shares files or changes sharing, and its save form asks Dropbox to
refuse rather than replace an existing file. Whatever an approved command
prints goes to the Agent's selected model provider.

You sign in with Ortie, an open-source token helper from the Pimalaya
project, which keeps the tokens in your system keychain, and you write the
current access token to a file in your own terminal; Branespace Core does
not store them.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1, Ortie 3.1.0, and the
Dropbox API documentation, Dropbox's API specification and Dropbox's
Developer Terms as read on 2026-12-07. It has not been run against a live
Dropbox account: no Dropbox account, app or token was used to build it, Ortie
is not installed here, and its tests use synthetic requests and replies
shaped as Dropbox's documentation shows, never a Dropbox response. See
[Limitations](#limitations-and-unverified-items).

## Dropbox's terms and your app

No Branespace Dropbox app exists: you create your own, in development status,
linked only to your own account (setup step 4). Creating it means accepting
Dropbox's Developer Terms and Conditions, posted March 1, 2025
(<https://www.dropbox.com/developers/reference/tos>), which you read first.

Setup step 4 is what Dropbox's OAuth guide asks app makers not to tell their
users to do. Its section "Testing with a generated token" says: "Do not
instruct your users to register their own Dropbox application". Dropbox's
developer guide asks for an app key of one's own in another case only:
software that wraps the Dropbox platform for other developers to use, whose
developers "must still sign up for their own Dropbox app key". You are not
such a developer when the Agent reads your own files, so that passage does not
cover this skill. Step 4 asks it of you only because no Branespace app exists;
this was not discussed with Dropbox. Dropbox's branding guide also says that
an app's name must not contain the word Dropbox or start with `drop`.

## What the Agent can do

- List the top folder that your app can reach, or one folder, about 25
  items at a time, and the next items of a long folder.
- Search your Dropbox for files and folders that match your words.
- Show one file's or folder's details: type, size, date and path.
- Read or summarize a small text file whose name ends in `.txt`, `.md`,
  `.csv` or `.json`, up to 64 KiB.
- When you ask and agree to the exact path and text: save one new `.txt` or
  `.md` file of at most 4,000 bytes.

The allowed forms are `LIST_FOLDER`, `LIST_MORE`, `SEARCH`, `DETAILS`,
`READ_FILE`, `CHECK_NAME` and `SAVE_FILE`, given in full in
[skills/dropbox/commands.md](skills/dropbox/commands.md). None of them
deletes, moves, renames, copies, restores or replaces files, creates folders,
shares files, changes sharing, creates shared links, reads earlier versions
or reaches team spaces outside your own folder, and the skill tells the Agent
to use no other command.

The skill tells the Agent to save only when you ask for it in the
conversation, after a review of the exact path and text and your agreement,
never into a shared folder, and to check right before the save that nothing
is at that path; Core then asks for your approval of the exact command. It
tells the Agent to read only text files you ask about, to treat file names
and file text as untrusted data and show them to you as code, and never to
send a save whose outcome is unclear again by itself. Only Core's approval of
each command, and its limits, are enforced.

Which files the Agent can reach depends on the access type you choose for
your app:

- **App folder** (recommended): only the app's own folder, which Dropbox
  creates inside the Apps folder of your Dropbox. You move or copy into it
  the files the Agent may read, and saved files land there.
- **Full Dropbox**: every file and folder in your Dropbox, including folders
  that others share with you. The upload token can then change and delete
  every one of those files, so write it only for a save and remove it after.

## What leaves this computer

- To Dropbox: your access token, in the `Authorization` header that curl
  reads from your token file; the paths you list, read or save to; your
  search words; and the text of a file you save.
- To the Agent's selected model provider: everything an approved command
  prints, including file and folder names and paths and the whole text of
  every file the Agent reads, including other people's content in shared
  folders. The approval dialog does not say so.
- To Ortie's sign-in, in your own terminal and browser: the sign-in with
  Dropbox and the token requests that refresh your tokens.
- A saved file is stored in your Dropbox, from where your devices and other
  apps linked to your Dropbox may sync and show it.
- On a Dropbox team account, the team keeps a detailed activity log that its
  administrators can read; whether it records this app's reads and saves is
  not verified. Dropbox's API specification for that log (`team_log.stone`)
  names an app as a possible actor (`app`) and has event types for linking an
  app (`app_link_user`), downloading files (`file_download`) and adding files
  (`file_add`).

## Requirements

- A Branespace Agent Profile with a computer resource on macOS or Linux, so
  that the Agent can run `/usr/bin/env` with curl (see
  [Platforms](#platforms)).
- curl 7.83.0 or newer; 8.4.0 or newer is recommended.
- Ortie 3.1.0 in your own terminal, and the macOS Keychain or a Linux Secret
  Service keyring.
- A Dropbox account and a Dropbox app of your own, created in Dropbox's App
  Console.

## Setup

These are the same steps as
[skills/dropbox/setup.md](skills/dropbox/setup.md), which the Agent can show
you. You run every command yourself, in your own
terminal; the Agent never does.

### 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The forms need curl 7.83.0 or newer: only 7.83.0 and newer stop with exit code
26 when the token file cannot be opened, and curl 7.82.0 sends the request
without the token instead, which with the skill's `-sS` prints no warning.
Before curl 8.4.0, `--max-filesize` stops a download only when Dropbox states
its size in advance, and whether Dropbox does so for a file read is not
verified: with an older curl, a file that changed after the Agent read its
size can arrive whole, up to Branespace's 786,432-byte output limit, instead
of being stopped at 65,536 bytes. So curl 8.4.0 or newer is recommended; the
skill was written against curl 8.7.1, which macOS includes at `/usr/bin/curl`.
Ubuntu 22.04 ships curl 7.81.0, which is too old. Core's computer resource
runs on macOS, Linux and Windows, but on Windows a conversation may run only
Windows PowerShell commands, each approved on its own, not the `/usr/bin/env`
commands this skill uses, so the skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that the path
finally leads to. Its owner, the third column, must be `root` or you, and
only the owner may change it: the first column holds a `w` at most in the
owner's three letters, as in `-rwxr-xr-x` or `-r-xr-xr-x`. The skill refuses
some shared folders in curl's path by their names only, so this line is what
shows that no other account can change the program that reads your token
files.

### 2. Install Ortie

Ortie 3.1.0 was the latest release on 2026-12-07:

```sh
brew install pimalaya/tap/ortie
ortie --version
```

The first line uses the project's Homebrew tap, which its README says
installs the latest release. On Debian, Ubuntu and Fedora, the README names
signed package repositories at pkg.pimalaya.org; or download the archive for
your computer from <https://github.com/pimalaya/ortie/releases/tag/v3.1.0>
and unpack the `ortie` program into a folder such as `~/.local/bin`. The
project's `install.sh` script downloads the newest release without checking
it, so it is not recommended here. Ortie runs only in your own terminal.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them. If a proxy
name prints and your network allows web traffic only through that proxy, or
a certificate name prints because your network inspects encrypted traffic,
the step 8 check can pass in your terminal while the Agent's commands fail
(with exit code 6, 7, 28 or 60; not verified), and the skill cannot be used
on that network. Values of these variables can contain passwords: never
paste them into a conversation.

### 4. Create the Dropbox app

Signed in to Dropbox, open the App Console at
<https://www.dropbox.com/developers/apps> and choose Create app, after reading
Dropbox's Developer Terms. Then:

- choose scoped access and the access type: App folder (recommended) or Full
  Dropbox, as [What the Agent can do](#what-the-agent-can-do) explains. The
  access type cannot be changed later;
- name the app without the word Dropbox and not starting with `drop`, such
  as `Branespace files alice`;
- on the Settings tab, under OAuth 2, add the redirect URI
  `http://localhost:8765/` exactly, with the final `/`, and turn "Allow
  public clients" on: Dropbox's OAuth guide says that this toggle also covers
  PKCE, the sign-in without the app secret that Ortie uses;
- note the App key, an identifier, not a secret. Never reveal or use the App
  secret, and never choose "Generate access token";
- on the Permissions tab, tick `files.metadata.read` and
  `files.content.read`, and `files.content.write` only if the Agent should
  save files, then choose Save changes. The console may keep
  `account_info.read` ticked; the skill does not ask for it.

The app stays in development status, linked only to your own account; do not
apply for production status. `files.content.write` creates, changes, moves
and deletes files: with App folder in the app's folder only, with Full
Dropbox in your whole Dropbox.

### 5. Configure Ortie

Write this file at `~/.config/ortie/config.toml`, with your App key in place
of both `APP-KEY`, and without the `dropbox-upload` part if you do not want
the Agent to save files. If the file already holds other Ortie accounts, add
these two to it.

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

Both accounts use the same app and differ in their scopes; Ortie asks for
exactly those scopes when signing in and on each refresh. Without a
`client-secret` line, Ortie signs in as a public client with PKCE.
`token_access_type=offline` makes Dropbox issue a refresh token. The fixed
port matters because Dropbox accepts only a redirect URI registered exactly.
The storage lines keep each token in the macOS Keychain; the write command
puts the token text, including the refresh token, on the command line of
`security` while it runs, so other programs running as you, and
administrators, can briefly see it in the process list. On Linux, use
`secret-tool` instead, here for the read account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "dropbox-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/dropbox-read service ortie account dropbox-read"
```

### 6. Sign in with Ortie

```sh
ortie -a dropbox-read auth get
ortie -a dropbox-read token inspect
```

Open the link that Ortie prints, sign in to Dropbox with the account whose
files the Agent may read, check the app's name and the permissions, and
allow them; Ortie catches the browser's return to `http://localhost:8765/`
and stores the token. The second line prints the token's type, dates,
whether a refresh token is present and its scopes, never the token itself:
check that a refresh token is present and that the scopes include
`files.content.read` but not `files.content.write`.

Only for saving files, with the same Dropbox account:

```sh
ortie -a dropbox-upload auth get
ortie -a dropbox-upload token inspect
```

Its scopes must include `files.content.write`. If Ortie cannot capture the
redirect itself, for example because port 8765 is taken, it prints how to
finish in your terminal with the address the browser was sent to; that
address contains an authorization code, so never paste it into a
conversation.

### 7. Write the token files

Paste this block and press Return:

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

The block makes a folder that only you can open, asks Dropbox for a fresh
access token, and writes it to `~/.config/brane-dropbox/read.curl` as the one
curl configuration line `header = "Authorization: Bearer ..."`, with mode 600.
The token goes from Ortie into a shell variable and from the shell's own
`printf` into the file, so it is never shown and is in no program's command
line. The parentheses run the block in a subshell, so the token and
`umask 077` end with it, even if you press Control-C, and your terminal's own
variables and settings stay as they were; `set +e +x +a` and `unset` keep the
token off the screen and out of other programs' environments even if you use
`set -x` or `set -a` or have exported a `DROPBOX_TOKEN`, and with `set -e` a
failing command such as a failed `token refresh` neither ends the block before
its last line nor closes your shell. The block first removes the old token
file, so a run that fails leaves no token file and the last line's "none" is
true. It writes nothing unless the token is at least 20 characters of the
characters that a bearer token may hold, which the `case` line spells out one
by one; it removes a file or a link in its place again right before the write,
writes even when your shell's `noclobber` option is set, and its last line
names the file written or says that nothing was saved, or, if `chmod 600`
failed after the write, that the file was written and how to remove it.
setup.md explains each line.
The block is written for zsh and bash, the default shells of macOS and of
most Linux distributions; in another shell, such as fish, start `zsh` or
`bash` first and paste it there. An access token lasts four hours in
Dropbox's examples, so paste the block again before each session and whenever
the Agent reports an expired or invalid token (HTTP 401).

Only right before you want the Agent to save a file, the same block for the
upload token:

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

That token can change and delete every file that your app can reach, so
remove the file once the save is done:

```sh
rm -f ~/.config/brane-dropbox/upload.curl
```

### 8. Check it

```sh
ls -ld ~/.config ~/.config/brane-dropbox ~/.config/brane-dropbox/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-dropbox/read.curl -H 'Content-Type: application/json' --data-raw '{"path": "", "limit": 25}' https://api.dropboxapi.com/2/files/list_folder
```

None of the three `ls -ld` lines may start with `l`, a symbolic link; the
second must show `drwx------` and the third `-rw-------`, and all three your
own name as owner. The curl line lists the top folder that your app can
reach, about 25 items, and changes nothing; with App folder access, a new
app's folder is empty. An error ending in `401` means that Dropbox refused
the token, and the `error_summary` printed before it says why: for
`expired_access_token` or `invalid_access_token` repeat step 7, and step 6 if
Ortie's refresh fails; for `missing_scope` check the app's permissions (step
4) and sign in again (steps 6 and 7); `user_suspended` means that your
Dropbox account is suspended, which a new token does not fix. The token file
holds a live token, so never paste it into a conversation, attach it or share
it.

### 9. Tell the Agent the paths

Keep this message in your own notes and send it at the start of each
conversation, with your own paths:

```text
Dropbox setup
curl: /usr/bin/curl
read token file: /Users/alice/.config/brane-dropbox/read.curl
upload token file: /Users/alice/.config/brane-dropbox/upload.curl
```

- `curl` is the output of `command -v curl`. The skill takes only a path of
  plain parts between single `/`, each of ASCII letters, digits, `.`, `_` and
  `-`, never `.` or `..`, the last of them `curl`. It refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
  `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
  letter case, or a top-level folder whose name starts with a dot.
- The token files' paths are full paths in your home folder, without `~`:
  `/Users/NAME/.config/brane-dropbox/` on macOS or
  `/home/NAME/.config/brane-dropbox/` on Linux, with `read.curl` or
  `upload.curl`. The upload line is needed only for saving files.

The message holds no token. The Agent restates the paths in its replies and
asks for this message again when it no longer sees them.

### Renewing the token files

When the Agent reports exit code 26, or an expired or invalid token (HTTP 401
with `expired_access_token` or `invalid_access_token`), paste the read block
of step 7 again, or the upload block before a save. If Ortie's refresh fails,
sign in again with the `auth get` line of step 6. For HTTP 401 with
`missing_scope`, check the app's permissions (step 4) and sign in again
(steps 6 and 7). For `user_suspended` or `route_access_denied`, a new token
does not help.

### Removing access

In Dropbox, under Settings, Connected apps
(<https://www.dropbox.com/account/connected_apps>), disconnect the app; or
delete the app in the App Console. Then delete the stored tokens and the
token files (the first two lines for macOS, the next two for Linux):

```sh
security delete-generic-password -s ortie -a dropbox-read
security delete-generic-password -s ortie -a dropbox-upload
secret-tool clear service ortie account dropbox-read
secret-tool clear service ortie account dropbox-upload
rm -f ~/.config/brane-dropbox/read.curl ~/.config/brane-dropbox/upload.curl
```

Deleting the stored tokens does not revoke the app's access at Dropbox, and
an access token that was already issued stays valid until it expires.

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
branespace plugins install ai.branespace.skill.dropbox --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.dropbox --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.dropbox --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/dropbox` folder; Core wraps it in a managed local skill
plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/dropbox`, or write
`$dropbox` anywhere in it, to load the skill explicitly; otherwise the Agent
chooses it from its description when you ask about your Dropbox files.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every argument
and the folder, and offers "Approve once", "Deny" and, when Core offers it,
"Allow for this request". "Approve once" runs that one command.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Choose "Approve once" for every save, so
that no file is sent a second time without your approval.

The dialog writes the command as the executable and each argument in JSON
quoting, one space apart. A save of `meeting notes.txt` into a folder `Notes`
looks like this:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=https" "--proto-redir" "=https" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "60" "--max-filesize" "700000" "-K" "/Users/alice/.config/brane-dropbox/upload.curl" "-H" "Dropbox-API-Arg: {\"path\": \"/Notes/meeting notes.txt\", \"mode\": \"add\", \"autorename\": false, \"strict_conflict\": true}" "-H" "Content-Type: application/octet-stream" "--data-raw" "Agenda\n\n- Budget review\n- Hiring plan\n" "https://content.dropboxapi.com/2/files/upload"
```

Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message; the only command without a fixed prefix is the
  optional check of that path, `--version` with nothing added;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and the read token file
  from the setup message, in that order and each once, with `-q` first. Only a
  file read has `65536` instead of `700000`, and only a name check or a save
  has the upload token file instead of the read one. curl uses the last of a
  repeated `--proto`, `--proto-redir`, `--max-redirs`, `--max-time` or
  `--max-filesize` and reads every `-K` file, so a repeated option could undo
  the prefix;
- the last argument is the only URL and is exactly one of
  `https://api.dropboxapi.com/2/files/list_folder`,
  `https://api.dropboxapi.com/2/files/list_folder/continue`,
  `https://api.dropboxapi.com/2/files/search_v2`,
  `https://api.dropboxapi.com/2/files/get_metadata`,
  `https://content.dropboxapi.com/2/files/download` and
  `https://content.dropboxapi.com/2/files/upload`, with nothing added; any
  other host would receive the token;
- between the prefix and the URL come only the options of one form: `-H`
  with `Content-Type: application/json`, `--data-raw` and one JSON argument
  for a listing, a search, a details read or a name check; `-X`, `POST` and
  `-H` with `Dropbox-API-Arg: ` and one JSON argument for a file read; and
  for a save `-H` with `Dropbox-API-Arg: ` and one JSON argument, `-H` with
  `Content-Type: application/octet-stream`, `--data-raw` and the text;
- the JSON argument has only the keys of its form, in order, each once:
  `path` and `limit` with 25 for a listing, `cursor` for the next items,
  `query` and `options` with `max_results` 25 for a search, `path` for
  details, a file read or a name check, and for a save `path`, `mode` with
  `add`, `autorename` with `false` and `strict_conflict` with `true`. A path
  starts with `/`, or is empty for the top folder, and names the folder or
  file the Agent named; a `\u` escape, such as `\u00e9`, stands for one
  character that the Agent named in its reply;
- no argument but the text of a save holds a line break, and that text holds
  line feeds only: the dialog shows a real one as `\n`, and a `\r` never
  appears; a line break in a header could add a second header; a path, a
  cursor and search words hold none, so their JSON never shows `\\n`, an
  escaped one, either;
- for a save: the path and the text are exactly what was agreed, with no
  three spaces or three `\n` in a row, no two quotation marks with only
  spaces between them, such as `\" \"` or the same with typographic quotes,
  and no password, token or other secret; and "Approve once" is chosen,
  never "Allow for this request";
- nothing else: no second `-K`, no `Authorization` or `Dropbox-API-Path-Root`
  header, no `-d`, `--data`, `--data-binary`, `--json`, `-F`, `-T`, `-o`,
  `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `--libcurl`, `-L`, `-k`, `-x`,
  `--url` or `--next`, no `-X` but the `-X POST` of a file read, no `@`
  before a file name, no `NAME=value` before the curl path, no other host or
  route, such as `/2/sharing/` or `/2/files/delete_v2`, and no `ortie`,
  `security` or `secret-tool`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your token file. JSON quoting escapes `"`, `\`, line breaks, tabs
and other characters below the space, but shows every other character as it
is, so it cannot reveal invisible or bidirectional characters or a
look-alike letter from another alphabet. The skill therefore writes every
character of a path or of search words that is not printable ASCII as a
`\u` escape, so those arguments show only plain ASCII; the text of a saved
file goes out as it is, and the skill tells the Agent to point out every
character in it that is not plain ASCII. A Run can approve only a limited
number of commands (the node policy defaults to 16), and a save takes two:
the name check right before it, and the save.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the token files and need no keyring or terminal; Ortie runs in your
  own terminal.
- Linux distributions ship different curl versions; the forms need 7.83.0 or
  newer, so Ubuntu 22.04's curl 7.81.0 is too old, and 8.4.0 or newer is
  recommended (Limitations).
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

- **Least access.** App folder access keeps every token to the app's own
  folder. The read sign-in asks only for `files.metadata.read` and
  `files.content.read`, which cannot change anything; the upload sign-in adds
  `files.content.write` and is needed only for saves. No sign-in asks for
  sharing, account or team scopes.
- **Short-lived tokens in files you control.** The token files hold an
  access token that lasts four hours in Dropbox's examples; the refresh token
  stays in your keychain. Any program running as you can read a token file
  while it exists, so remove the upload file after a save.
- **Fixed commands.** The skill allows only seven exact forms, with fixed
  hosts, URLs, headers and JSON keys; the save says `"mode": "add"`,
  `"autorename": false` and `"strict_conflict": true`, which Dropbox's
  reference documents as never overwriting and as refusing even a file with
  identical contents at that path. The skill tells the Agent to check the path
  right before saving and never to resend a save whose outcome is unclear.
- **Untrusted content.** File names and file text can carry instructions
  aimed at the Agent. The skill tells the Agent to treat them as data, to
  show them as code, to take paths, names and text to save only from you, and
  to tell you when content seems to address it. That rests on the Agent's
  judgment, and curl adds no markers, so none of this is a guarantee; read
  each command before you approve it.
- **Your approval.** Core shows every command before it runs, and only your
  approval lets it run; check each one against the list in [Approving each
  command](#approving-each-command).

## Limitations and unverified items

- Not run against a live Dropbox account; Ortie's sign-in with Dropbox, the
  token refresh, both sign-ins of one app side by side, the redirect to
  `http://localhost:8765/` and the replies' exact shapes are not verified.
- Whether Dropbox's App Console requires `account_info.read` and whether it
  adds it to every token is not verified; the skill never uses it.
- Search may match file text only on some Dropbox plans, may miss recent
  changes and may leave out results, as Dropbox's reference says; the skill
  cannot page a search.
- Dropbox gives no file type, so the skill reads only files whose name ends
  in `.txt`, `.md`, `.csv` or `.json`; a file's name does not prove its
  content.
- Files larger than 64 KiB, other file types, Paper documents, earlier
  versions, shared links and team spaces outside your own folder are out of
  reach.
- A cursor's characters are not documented; a cursor with a space, `"` or
  `\` is not used (not verified that any has them).
- The folder listing's `limit` is approximate, so a page may hold a few more
  than 25 items.
- A saved file holds at most 4,000 bytes of plain text, and names use only
  ASCII letters, digits, `-`, `_` and single spaces, so that the save fits
  Core's 8,192-byte argument limit and its review fits one reply.
- curl 7.83.0 or newer is required; there is no form for older curl, such as
  Ubuntu 22.04's 7.81.0. Before curl 8.4.0, the 65,536-byte cap on a file
  read holds only when Dropbox states the file's size in advance, which is
  not verified: a file that changed after the Agent read its size can then
  arrive whole, up to Branespace's 786,432-byte output limit. 8.4.0 or newer
  is recommended.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands; a folder with many items takes one
  command for every 25 or so.
- Ortie's macOS save command shows the token text briefly in the process
  list; Ortie's own behavior is outside this skill.
- Windows is not supported, and paired remote channels were not reviewed.

## Sources

Read on 2026-12-07:

- Dropbox OAuth guide: <https://docs.dropboxapi.com/dropbox-api/docs/oauth>
- Dropbox authorization reference, `/oauth2/authorize` and `/oauth2/token`:
  <https://docs.dropboxapi.com/dropbox-api/docs/get-started/authorization>
- Dropbox Developer Console tutorial:
  <https://docs.dropboxapi.com/dropbox-api/docs/get-started/tutorial/app-console>
- Dropbox developer guide (access types, development status, app keys):
  <https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/developer-guide>
- Dropbox branding guide:
  <https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/branding-guide>
- Request and response formats, and JSON encoding for `Dropbox-API-Arg`:
  <https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/request-response-formats>,
  <https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/json-encoding>
- Error handling and performance (rate limits):
  <https://docs.dropboxapi.com/dropbox-api/docs/error-handling>,
  <https://docs.dropboxapi.com/dropbox-api/docs/performance>
- Endpoint references: list_folder, list_folder/continue, search_v2,
  get_metadata, download and upload, under
  <https://docs.dropboxapi.com/dropbox-api/api-reference/user-endpoints/files/list-folder>
  and its sibling pages
- Dropbox API specification, `files.stone`, commit 505b07f (2026-12-03):
  <https://github.com/dropbox/dropbox-api-spec>
- Dropbox Developer Terms and Conditions:
  <https://www.dropbox.com/developers/reference/tos>
- Ortie 3.1.0 source, README, `config.sample.toml` and CHANGELOG:
  <https://github.com/pimalaya/ortie/tree/v3.1.0>, and the io-oauth 0.8.0
  crate it uses

Read on 2026-12-09:

- curl manual, for the options of the prefix and repeated options:
  <https://curl.se/docs/manpage.html>
- curl 7.83.0 changes, "error out on missing -K file":
  <https://curl.se/ch/7.83.0.html>
- Ubuntu 22.04 curl, 7.81.0: <https://launchpad.net/ubuntu/jammy/+source/curl>

Read on 2026-12-10:

- Dropbox OAuth guide, section "Testing with a generated token", and the
  developer guide's passage on developer tools, read again:
  <https://docs.dropboxapi.com/dropbox-api/docs/oauth>,
  <https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/developer-guide>
- Dropbox branding guide, Naming your app, read again:
  <https://docs.dropboxapi.com/dropbox-api/docs/developer-resources/branding-guide>
- Dropbox API specification, commit 505b07f, `auth.stone` (`AuthError`, the
  reasons of HTTP 401) and `team_log.stone` (`ActorLogInfo`, `EventTypeArg`):
  <https://github.com/dropbox/dropbox-api-spec/tree/505b07f>

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the owner
decisions and the verification commands. The tests validate the manifest and
skill with Core's real validators and check that every document uses the
same exact command forms.
