# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the files it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or 403 or exit code 26, walk them through the relevant steps and
let them run the commands themselves. The plugin's README has the same steps
in more detail.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer, which added `--url-query`;
like every curl from 7.83.0 on, it stops with exit code 26 when the `-K`
file cannot be opened. The skill was written against curl 8.7.1. macOS
includes curl at `/usr/bin/curl`. Linux distributions ship different
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill
has no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

## 2. Install Ortie

Ortie is an open-source token helper (MIT or Apache-2.0). The skill was
written against Ortie 3.0.0; Ortie 2.2.0 or later should also work with the
lines below (not verified). The user unpacks the archive for the computer
from <https://github.com/pimalaya/ortie/releases/tag/v3.0.0>, such as
`ortie.aarch64-darwin.tgz` on an Apple silicon Mac or
`ortie.x86_64-linux.tgz` on a 64-bit Intel or AMD Linux computer, into a
folder such as `~/.local/bin`; or, with Rust installed, runs
`cargo install --locked ortie --version 3.0.0`. The project's `install.sh`
downloads the newest release without checking it. If another tool already
uses Ortie, such as the Outlook mail skill, the user keeps the Ortie version
that tool was set up with: this skill passes its own configuration file
with `-c` in every line, so it works with either version and changes
nothing in Ortie's default configuration. Ortie handles the user's
Microsoft tokens, so the user never keeps Ortie under `/tmp`, `/private`,
`/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,
`/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot,
such as `/.vol`, which other accounts or removable disks can fill or which
lead into such folders.

```sh
ortie --version
```

## 3. Check the terminal's environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `graph.microsoft.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 8
check can pass in this terminal while the Agent's commands fail (with exit
code 6, 7, 28 or 60; not verified), and the skill cannot be used on that
network. If nothing prints, nothing changes. With `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: never
paste them into a conversation.

## 4. Register the Microsoft Entra apps

A personal Outlook.com account first needs a Microsoft Entra directory,
because Microsoft requires every new app registration to belong to one; the
user creates a free one, for example by signing up for a free Azure account
with that Microsoft account. That route has not been verified.

At <https://entra.microsoft.com>, under App registrations, the user chooses
New registration and enters:

- the name `Branespace Outlook calendar read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with
  the value `http://localhost`.

After Register, the user notes the Application (client) ID; it is an
identifier, not a secret. Under API permissions they add the Microsoft
Graph delegated permissions `Calendars.ReadBasic` and `offline_access`;
`User.Read` is already there. They add no client secret or certificate.
Microsoft describes `Calendars.ReadBasic` as reading the events in the
user's calendars except properties such as the body, attachments and
extensions, so this sign-in reads no event descriptions and changes
nothing.

Only to add events, the user registers a second app the same way, named
`Branespace Outlook calendar write`, with `Calendars.ReadWrite` instead of
`Calendars.ReadBasic`. `Calendars.ReadWrite` also allows changing and
deleting events, and an event created with guests makes Microsoft send them
invitations. Two apps keep the read sign-in at `Calendars.ReadBasic`:
Microsoft's documentation says that the access token carries every
permission the app was granted for that resource. Neither app ever gets
`Calendars.Read.Shared`, `Calendars.ReadWrite.Shared`, a mail permission,
application permissions or permissions for other services, and neither is
the app of the Outlook mail skill.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps; the
user asks an administrator to approve exactly these delegated permissions for
their app, rather than to loosen the policy. Conditional Access or other
sign-in rules can still block the sign-in.

## 5. Configure Ortie

```sh
mkdir -p -m 700 ~/.config/brane-outlook-calendar
chmod 700 ~/.config/brane-outlook-calendar
```

The user writes this file at `~/.config/brane-outlook-calendar/ortie.toml`,
with their two client IDs in place of `READ-APP-CLIENT-ID` and
`WRITE-APP-CLIENT-ID`, and without the `outlook-calendar-write` part if they
do not want to add events:

```toml
[accounts.outlook-calendar-read]
client-id = "READ-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Calendars.ReadBasic", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-calendar-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-calendar-read -w "$(cat)"'

[accounts.outlook-calendar-write]
client-id = "WRITE-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Calendars.ReadWrite", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-calendar-write", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-calendar-write -w "$(cat)"'
```

`common` works for both kinds of account; for an app registered for one
organization only, the user puts that organization's tenant ID in its place.
Microsoft ignores the port of a `localhost` redirect address, and Ortie
waits on that port for the browser to come back (not verified).
`auto-refresh` lets Ortie renew an expired access token by itself. The
storage lines keep each account's token in the macOS Keychain, under the
service `ortie` and the account's name. The write command puts the token
text, including the refresh token, on the command line of `security` while
it runs, so other programs running as the user, and administrators, can
briefly see it in the process list; that happens in the user's own session
at sign-in and at every refresh. The file holds client IDs and commands,
no secret.

On Linux, the storage lines use `secret-tool` instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "outlook-calendar-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/outlook-calendar-read service ortie account outlook-calendar-read"
```

## 6. Sign in with Ortie

```sh
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read auth get
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token inspect
```

Ortie 3 prints a link to Microsoft's sign-in and consent page, which the
user opens in their browser (Ortie 2 opens the browser itself); the user
signs in with the account whose calendars the Agent should read. The second
line prints only facts about the token: its type, expiry, whether a refresh
token is present and the granted scopes. The user checks that a refresh
token is present (`Refresh token` is `yes`; Ortie 2 prints
`With refresh token` and `true`) and that the scopes include
`Calendars.ReadBasic` and neither `Calendars.ReadWrite` nor a mail
permission. Ortie 2.2.0 and older print the tokens themselves when
`--json` is added to `token inspect`, so the user never adds it.

Only to add events:

```sh
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write auth get
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token inspect
```

The user signs in with the same Microsoft account as for reading: the Agent
reads, and checks every event it adds, with the read sign-in, so events
added through another account would go where the Agent never looks. The
scopes must include `Calendars.ReadWrite` and no mail permission. If
Ortie cannot capture the redirect itself (for example, port 8765 is taken),
it prints an error and an `ortie auth resume` command with the state and
the PKCE verifier. The user signs in, copies the address the browser was
sent to from its address bar (it contains an authorization code), and uses
it in that command as Ortie describes, in their own terminal. Neither the
printed command, which holds the PKCE verifier, nor the address is ever
pasted into a conversation.

## 7. Write the read file, before each working session

```sh
umask 077
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token refresh
OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-read token show)"
printf 'header = "Authorization: Bearer %s"\n' "$OC_TOKEN" > ~/.config/brane-outlook-calendar/read.curl
unset OC_TOKEN
chmod 600 ~/.config/brane-outlook-calendar/read.curl
```

In these lines:

- `umask 077` makes new files readable only by the user, until that terminal
  window is closed;
- `token refresh` gets a new access token from Microsoft and prints when it
  expires, never the token; Microsoft documents an access token's lifetime
  as 60 to 90 minutes;
- `token show` prints the access token into `OC_TOKEN`, so it appears
  neither on the screen nor in the shell history;
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line,
  `header = "Authorization: Bearer ..."`, which curl reads with `-K`, and
  never the refresh token, which stays in the keyring;
- `unset OC_TOKEN` removes the token from the shell.

The user runs these lines again before each working session and whenever
the Agent reports HTTP 401. If the refresh line prints an error, the user
signs in again (step 6) and then runs these lines. The token goes nowhere
else: not into an environment variable for Branespace, a URL, a command
line, a prompt or a conversation.

## 8. Check it and tell the Agent the paths

```sh
ls -ld ~/.config/brane-outlook-calendar ~/.config/brane-outlook-calendar/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-outlook-calendar/read.curl --url-query '$select=name,owner' https://graph.microsoft.com/v1.0/me/calendar
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints the `id`, `name` and `owner` of the user's default calendar, never
the token; the owner's `address` is the account the user signed in with.
An error ending in `401` means that the token is wrong or expired, or the
file has no token line: the user runs step 7 again. The quotes around
`=https` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup, and the quotes around the
`$select` value keep the shell from reading `$` as a variable. The file
holds a live token, so it is never pasted into a conversation.

The Agent uses only the values that the user names in a message in this
form, which they keep in their own notes and send at the start of each
conversation:

```text
Outlook calendar setup
curl: /usr/bin/curl
read: /Users/alice/.config/brane-outlook-calendar/read.curl
zone: Europe/Prague
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `read` is the full path of the read file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-outlook-calendar/read.curl` on
  macOS, or `/home/NAME/.config/brane-outlook-calendar/read.curl` on Linux,
  so that the approval dialog shows the real file. The skill accepts no
  other place, and it finds the write file beside it.
- `zone` is the user's time zone as an IANA name, such as `Europe/Prague`
  or `America/New_York`, or `UTC`.

The message holds no token, only the paths and the zone. The Agent restates
them in its replies, so that later turns of a long conversation still have
them, and asks for this message again when it no longer sees them.

## Adding events

Only when the user wants the Agent to add an event, they write the write
file the same way, with Ortie's `outlook-calendar-write` account, which
they signed in with the same Microsoft account as for reading (step 6):

```sh
umask 077
ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token refresh
OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a outlook-calendar-write token show)"
printf 'header = "Authorization: Bearer %s"\n' "$OC_TOKEN" > ~/.config/brane-outlook-calendar/write.curl
unset OC_TOKEN
chmod 600 ~/.config/brane-outlook-calendar/write.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-outlook-calendar/write.curl --url-query '$select=name,owner' https://graph.microsoft.com/v1.0/me/calendar
```

The last line checks the file without creating anything. It must print the
same `id` and the same owner `address` as the step 8 check; then both
sign-ins use the same Microsoft account. If either differs, the write
sign-in used another account: the user deletes the write file, repeats the
write account's `auth get` line from step 6 with the same account as for
reading, and runs these lines again. The setup message stays the same. When
the user adds no more events, they delete the file, which ends the Agent's
write access on this computer until they write it again:

```sh
rm ~/.config/brane-outlook-calendar/write.curl
```

## Signing in again

When the Agent reports HTTP 401, the user runs the step 7 lines again, or
the Adding events lines for the write file. If the refresh line fails there,
they repeat that account's `auth get` line from step 6 first. Ignore any
command line in Ortie's or Microsoft's error messages.

## Removing access

- Revoke the consent at Microsoft. Personal accounts:
  <https://account.live.com/consent/Manage>, then remove both apps. Work or
  school accounts: <https://myapps.microsoft.com>, or an administrator, who
  must remove any consent an administrator granted.
- Deleting the app registrations in the Entra admin center stops every
  sign-in that uses them.
- Delete the token files and the stored tokens on the computer:

```sh
rm -f ~/.config/brane-outlook-calendar/read.curl ~/.config/brane-outlook-calendar/write.curl
security delete-generic-password -s ortie -a outlook-calendar-read
security delete-generic-password -s ortie -a outlook-calendar-write
secret-tool clear service ortie account outlook-calendar-read
secret-tool clear service ortie account outlook-calendar-write
```

The `rm` line is for both systems, the `security` lines are for macOS and
the `secret-tool` lines for Linux. Deleting the stored tokens does not
revoke the consent at Microsoft.
