# Setup, done by the user in their own terminal

The Agent never runs any command on this page, never runs Ortie and never
reads the token files. When the user asks how to set up the skill, or a
command fails with HTTP 401 or exit code 26, walk them through the relevant
steps and let them run the commands themselves. The plugin's README has the
same steps in more detail.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer, for `--url-query`; from
7.83.0 on, curl stops with exit code 26 when the token file cannot be
opened, and from 8.4.0 on, it stops an oversized reply even when its size
was not announced. The skill was written against curl 8.7.1, which macOS
includes at `/usr/bin/curl`. Ubuntu 22.04 ships curl 7.81.0, which is too
old. A user whose curl is older installs a newer one, such as Homebrew's,
which Homebrew keeps off the `PATH` (on a Mac with Apple silicon at
`/opt/homebrew/opt/curl/bin/curl`), and names its path in step 9.

## 2. Install Ortie

Ortie is an open-source (MIT or Apache-2.0) token helper from the Pimalaya
project. The skill was written against Ortie 3.0.0, its latest release on
2026-11-27:

```sh
brew install pimalaya/tap/ortie
ortie --version
```

The first line is the project's Homebrew tap; which version it installs is
not verified. Alternatively, the user downloads the archive for the computer
from <https://github.com/pimalaya/ortie/releases/tag/v3.0.0> and unpacks the
`ortie` program into a folder such as `~/.local/bin`. The project's
`install.sh` script downloads the newest release without checking it, so it
is not recommended here. Ortie runs only in the user's own terminal, so its
path never reaches the skill. Ortie 3.0.0 changed its configuration and
commands from 2.x; with an older Ortie, these steps may not work. Core's
computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
run there.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so it
connects to `graph.microsoft.com` directly and checks its certificate with
the default certificate store. If a proxy name prints and the network allows
web traffic only through that proxy, or a certificate name prints because the
network inspects encrypted traffic, the step 8 check can pass in this
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and the skill cannot be used on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: never paste
them into a conversation.

## 4. Register the Microsoft Entra apps

A personal Microsoft account first needs a Microsoft Entra directory,
because Microsoft requires every new app registration to belong to one; the
user creates a free one, for example by signing up for a free Azure account
with that Microsoft account. That route has not been verified.

At <https://entra.microsoft.com>, under App registrations, the user chooses
New registration and enters:

- the name `Branespace OneDrive read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with
  the value `http://localhost`.

After Register, the user notes the Application (client) ID; it is an
identifier, not a secret. Under API permissions they add Microsoft Graph
delegated permissions `Files.Read.All`, `Sites.Read.All` and
`offline_access`; `User.Read` is already there. They add no client secret or
certificate. `Files.Read.All` reads every file the account can open,
including files others shared with it; `Sites.Read.All` reads documents and
list items in every SharePoint site the account can open, and the skill
needs it only to find a site by its address. Neither can change anything.

Only for saving files, the user registers a second app the same way, named
`Branespace OneDrive upload`, with `Files.ReadWrite` instead of
`Files.Read.All` and `Sites.Read.All`. Microsoft describes `Files.ReadWrite`
as reading, creating, updating and deleting the signed-in user's files: it
also allows changing and deleting every file in the user's OneDrive, and for
a personal account files that others shared with them. Two apps keep the
read sign-in read-only: Microsoft's documentation says that a token carries
every permission the user has granted to the same app for Microsoft Graph.
Neither app ever gets `Files.ReadWrite.All`, `Sites.ReadWrite.All`,
application permissions or permissions for other services.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps; the
user asks an administrator to approve exactly these delegated permissions for
their app, rather than to loosen the policy. Conditional Access or other
sign-in rules can still block the sign-in.

## 5. Configure Ortie

The user writes this file at `~/.config/ortie/config.toml`, with their two
client IDs in place of `READ-APP-CLIENT-ID` and `UPLOAD-APP-CLIENT-ID`, and
without the `onedrive-upload` part if they do not want the Agent to save
files. If the file already holds other Ortie accounts, they add these two
accounts to it.

```toml
[accounts.onedrive-read]
client-id = "READ-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Files.Read.All", "https://graph.microsoft.com/Sites.Read.All", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "onedrive-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a onedrive-read -w "$(cat)"'

[accounts.onedrive-upload]
client-id = "UPLOAD-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Files.ReadWrite", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "onedrive-upload", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a onedrive-upload -w "$(cat)"'
```

Ortie 3.0.0's documentation names `$XDG_CONFIG_HOME/ortie/config.toml`,
`~/.config/ortie/config.toml` and `~/.ortierc` and merges every one that
exists; it names no `~/Library/Application Support` path on macOS. `common`
works for both kinds of account; for an app registered for one organization
only, the user puts that organization's tenant ID in its place. Microsoft
ignores the port of a `localhost` redirect address, and Ortie waits on that
port for the browser to come back (not verified). The storage lines keep
each account's token in the macOS Keychain, under the service `ortie` and
the account's name. The write command puts the token text, including the
refresh token, on the command line of `security` while it runs, so other
programs running as the user, and administrators, can briefly see it in the
process list; that happens in the user's own session at sign-in and whenever
Ortie refreshes a token.

On Linux, the storage lines use `secret-tool` instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "onedrive-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/onedrive-read service ortie account onedrive-read"
```

## 6. Sign in with Ortie

```sh
ortie -a onedrive-read auth get
ortie -a onedrive-read token inspect
```

Ortie 3.0.0 prints a sign-in link instead of opening a browser; the user
opens it and signs in with the account whose files the Agent may read. The
second line prints only facts about the token: its type, dates, whether a
refresh token is present and the granted scopes, never the token itself. The
user checks that a refresh token is present and that the scopes include
`Files.Read.All` and `Sites.Read.All` but none of `Files.ReadWrite`,
`Files.ReadWrite.All` and `Sites.ReadWrite.All`.

Only for saving files:

```sh
ortie -a onedrive-upload auth get
ortie -a onedrive-upload token inspect
```

The scopes must include `Files.ReadWrite` and not `Files.ReadWrite.All`. If
Ortie cannot capture the redirect itself (for example, port 8765 is taken),
the user resumes the sign-in in their own terminal with the address the
browser was sent to (not verified with Ortie 3.0.0). That address contains
an authorization code and is never pasted into a conversation.

## 7. Write the token files

```sh
mkdir -p -m 700 ~/.config/brane-onedrive
chmod 700 ~/.config/brane-onedrive
ortie -a onedrive-read token refresh
(umask 077 && set -o pipefail && ortie -a onedrive-read token show | sed -n '1s/.*/header = "Authorization: Bearer &"/p' > ~/.config/brane-onedrive/read.curl)
```

The first two lines make a folder that only the user can open. The third
asks Microsoft for a fresh access token and prints only a receipt with its
lifetime. The fourth writes that token into
`~/.config/brane-onedrive/read.curl` as the one curl configuration line
`header = "Authorization: Bearer ..."`, with mode 600. The token passes only
through a pipe: it is never a command-line argument and never printed. If
Ortie fails, the line fails and leaves the file empty, so the Agent's next
command reports HTTP 401. An access token lasts 60 to 90 minutes, so the
user runs the last two lines again before each session and whenever the
Agent reports HTTP 401.

Only right before the user wants the Agent to save a file:

```sh
ortie -a onedrive-upload token refresh
(umask 077 && set -o pipefail && ortie -a onedrive-upload token show | sed -n '1s/.*/header = "Authorization: Bearer &"/p' > ~/.config/brane-onedrive/upload.curl)
```

That file's token can change and delete every file in the user's OneDrive
for about an hour, so the user removes it once the save is done:

```sh
rm ~/.config/brane-onedrive/upload.curl
```

## 8. Check it

```sh
ls -ld ~/.config/brane-onedrive ~/.config/brane-onedrive/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-onedrive/read.curl --url-query '$select=id,name,driveType' https://graph.microsoft.com/v1.0/me/drive
```

The first line shows `drwx------` for the folder and `-rw-------` for the
file. The second is the skill's "my drive" read and prints only the drive's
`id`, `name` and `driveType` (`personal` or `business`), never the token.
HTTP 401 means that the token file holds no valid token: the user repeats
step 7. The token file holds a live token, so it is never pasted into a
conversation, attached or shared.

## 9. Tell the Agent the paths

The user sends a message such as:

```text
curl: /usr/bin/curl
read token file: /Users/alice/.config/brane-onedrive/read.curl
upload token file: /Users/alice/.config/brane-onedrive/upload.curl
```

- `curl` is the output of `command -v curl`, or the path of the newer curl
  from step 1.
- The token files' paths are full paths: `/Users/NAME/.config/brane-onedrive/`
  on macOS or `/home/NAME/.config/brane-onedrive/` on Linux, with `read.curl`
  or `upload.curl`; the skill does not accept `~`. The upload line is needed
  only for saving files.

The message holds no token, only the paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and
asks for them again when it no longer sees them.

The skill refuses a curl under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

## Renewing the token files

When the Agent reports HTTP 401 or exit code 26, the user repeats the last
two lines of step 7 for the read token file, or the two upload lines before
a save. If Ortie's refresh fails, the user signs in again with the
`auth get` line of step 6. Ignore any command line in Ortie's or Microsoft's
error messages.

## Removing access

- Revoke the consent at Microsoft. Personal accounts:
  <https://account.live.com/consent/Manage>, then remove both apps. Work or
  school accounts: <https://myapps.microsoft.com>, or an administrator, who
  must remove any consent an administrator granted.
- Deleting the app registrations in the Entra admin center stops every
  sign-in that uses them.
- Delete the stored tokens and the token files on the computer:

```sh
security delete-generic-password -s ortie -a onedrive-read
security delete-generic-password -s ortie -a onedrive-upload
secret-tool clear service ortie account onedrive-read
secret-tool clear service ortie account onedrive-upload
rm -f ~/.config/brane-onedrive/read.curl ~/.config/brane-onedrive/upload.curl
```

The first two lines are for macOS and the next two for Linux. Deleting the
stored tokens does not revoke the consent at Microsoft, and an access token
that was already issued stays valid until it expires.
