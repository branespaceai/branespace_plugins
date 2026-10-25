# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with `HTTP 401`, an error that mentions the
secret command, or `No configuration found`, walk them through the relevant
steps and let them run the commands themselves. The plugin's README has the
same steps in more detail.

## 1. Install Himalaya and Ortie

Himalaya 2.1.0, on macOS or on Linux with Homebrew:

```sh
brew install himalaya
```

- Without Homebrew, Himalaya comes as a release archive from
  <https://github.com/pimalaya/himalaya/releases/tag/v2.1.0>.
- Ortie 2.2.0 or later is not in Homebrew: the user unpacks the archive for
  the computer from <https://github.com/pimalaya/ortie/releases/tag/v2.2.0>
  into a folder such as `~/.local/bin`, or, with Rust installed, runs
  `cargo install --locked ortie --version 2.2.0`. The projects' `install.sh`
  scripts download the newest release without checking it.
- Windows has no Branespace computer resource, so the skill cannot run there.

Then the user checks both:

```sh
himalaya --version
ortie --version
```

The skill was written against Himalaya 2.1.0 and Ortie 2.2.0. Himalaya's
configuration format changed in 2.0 and again in 2.1, so another Himalaya
version may need other steps.

## 2. Check the terminal's environment

Branespace runs Himalaya with only a few environment variables, so Himalaya
and Ortie then read their configuration from their default places. Setup
must write to the same places. Before step 4, the user checks their
terminal:

```sh
env | grep -oE '^(HIMALAYA_[A-Z_]*|ORTIE_[A-Z_]*|XDG_CONFIG_HOME)='
```

This prints only variable names. If `HIMALAYA_CONFIG` or `ORTIE_CONFIG`
prints, the user runs steps 4 to 7 in a terminal without it; otherwise the
configuration they write is not the one Branespace's commands read. On Linux,
if `XDG_CONFIG_HOME` prints, `printenv XDG_CONFIG_HOME` must show the home
folder followed by `/.config`, the default; with any other value the user
also uses a terminal without it. On macOS, Himalaya and Ortie do not use
`XDG_CONFIG_HOME`. A network that needs a proxy variable such as
`HTTPS_PROXY` does not work either, because the sealed environment drops it.
Values of these variables can be secrets: never paste them into a
conversation.

## 3. Register the Microsoft Entra apps

A personal Outlook.com account first needs a Microsoft Entra directory,
because Microsoft requires every new app registration to belong to one; the
user creates a free one, for example by signing up for a free Azure account
with that Microsoft account. That route has not been verified.

At <https://entra.microsoft.com>, under App registrations, the user chooses
New registration and enters:

- the name `Branespace Outlook read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with
  the value `http://localhost`.

After Register, the user notes the Application (client) ID; it is an
identifier, not a secret. Under API permissions they add Microsoft Graph
delegated permissions `Mail.Read` and `offline_access`; `User.Read` is
already there. They add no client secret or certificate.

Only for drafts, the user registers a second app the same way, named
`Branespace Outlook drafts`, with `Mail.ReadWrite` instead of `Mail.Read`.
`Mail.ReadWrite` also allows moving and deleting mail. Two apps keep the read
sign-in at `Mail.Read`: Microsoft's documentation says that a token carries
every permission the user has granted to the same app for Microsoft Graph.
Neither app ever gets `Mail.Send`, application permissions or permissions
for other services.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps; the
user asks an administrator to approve exactly these delegated permissions for
their app, rather than to loosen the policy. Conditional Access or other
sign-in rules can still block the sign-in.

## 4. Configure Ortie

The user writes this file at `~/Library/Application Support/ortie/config.toml`
on macOS, or `~/.config/ortie/config.toml` on Linux, with their two client IDs
in place of `READ-APP-CLIENT-ID` and `DRAFTS-APP-CLIENT-ID`, and without the
`outlook-drafts` part if they do not want drafts:

```toml
[accounts.outlook-read]
client-id = "READ-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Mail.Read", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-read -w "$(cat)"'

[accounts.outlook-drafts]
client-id = "DRAFTS-APP-CLIENT-ID"
endpoints.authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
endpoints.token = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
endpoints.redirection = "http://localhost:8765"
scopes = ["https://graph.microsoft.com/User.Read", "https://graph.microsoft.com/Mail.ReadWrite", "offline_access"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "outlook-drafts", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a outlook-drafts -w "$(cat)"'
```

`common` works for both kinds of account; for an app registered for one
organization only, the user puts that organization's tenant ID in its place.
Microsoft ignores the port of a `localhost` redirect address, and Ortie waits
on that port for the browser to come back (not verified). The storage lines
keep each account's token in the macOS Keychain, under the service `ortie`
and the account's name. The write command puts the token text, including the
refresh token, on the command line of `security` while it runs, so other
programs running as the user, and administrators, can briefly see it in the
process list; that happens in the user's own session at sign-in and whenever
Ortie refreshes a token, also during commands run by Branespace.

If the user lets `ortie configure` write an account instead, Ortie 2.2.0
writes the macOS save command as
`security add-generic-password -U -a outlook-read -w "$(cat)"`, without the
`-s` service that `security` requires, so saving the sign-in fails (fixed in
Ortie's development branch, not in a release yet). The lines above include
`-s ortie` in both commands.

On Linux, the storage lines use `secret-tool` instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "outlook-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/outlook-read service ortie account outlook-read"
```

## 5. Sign in with Ortie

```sh
ortie -a outlook-read auth get
ortie -a outlook-read token inspect
```

A browser opens on Microsoft's sign-in and consent page; the user signs in
with the mailbox they want the Agent to read. The second line prints only
facts about the token: its type, expiry, whether a refresh token is present
and the granted scopes. The user checks that `With refresh token` is `true`
and that the scopes include `Mail.Read` but neither `Mail.ReadWrite` nor
`Mail.Send`. Never add `--json` to `token inspect`: Ortie 2.2.0 then prints
the tokens themselves.

Only for drafts:

```sh
ortie -a outlook-drafts auth get
ortie -a outlook-drafts token inspect
```

The scopes must include `Mail.ReadWrite` and not `Mail.Send`. If Ortie
cannot capture the redirect itself (for example, port 8765 is taken), it
prints an error and an
`ortie auth resume --state=... --pkce=... <REDIRECTED_URI>` template. The
user signs in, copies the address the browser was sent to from its address
bar (it contains an authorization code), and puts it in place of
`<REDIRECTED_URI>` in that command, in their own terminal. Neither the
printed line, which holds the PKCE verifier, nor the address is ever pasted
into a conversation.

## 6. Configure Himalaya

The user writes this file at
`~/Library/Application Support/himalaya/config.toml` on macOS, or
`~/.config/himalaya/config.toml` on Linux, with their mailbox address and the
output of `command -v ortie` in place of `/absolute/path/to/ortie`, and
without the `outlook-drafts` part if they do not want drafts:

```toml
[accounts.outlook-read]
email = "you@example.com"
msgraph.auth.token.command = ["/absolute/path/to/ortie", "-a", "outlook-read", "token", "show"]

[accounts.outlook-drafts]
email = "you@example.com"
msgraph.auth.token.command = ["/absolute/path/to/ortie", "-a", "outlook-drafts", "token", "show"]
```

The path must be absolute, because commands run by Branespace find only
programs in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin`. No account is marked
`default = true`; every command the Agent runs names its account. The
accounts get no other backend, such as IMAP or SMTP. Himalaya runs
the token command of the named account on every command, with the user's
full authority, so the file stays private to the user.
Himalaya runs Ortie with the user's Microsoft tokens, so the user never keeps
Ortie under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
`/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
`/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts
with a dot, such as `/.vol`, which other accounts or removable disks can fill
or which lead into such folders.

## 7. Check it

```sh
himalaya --account=outlook-read msgraph mail-folder list --top=5
himalaya --account=outlook-drafts msgraph mail-folder list --top=1
```

Each line prints a few folders. The second checks the drafts sign-in
without creating anything; it applies only when drafts are set up. Whether a
command started by Branespace can then read the Keychain items without a
dialog has not been verified. Then the user tells the Agent the mailbox
address and the output of `command -v himalaya`. The Agent restates them in
its replies, so that later turns of a long conversation still have them, and
asks for them again when it no longer sees them.

The skill refuses a Himalaya under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

## Signing in again

When the Agent reports `HTTP 401` or an error that mentions the secret
command, the user runs that account's step 7 line
(`himalaya --account=outlook-read msgraph mail-folder list --top=5`, or the
`outlook-drafts` line). If it fails in their terminal, they repeat that
account's `auth get` line from step 5. If it works in their terminal but not
for the Agent, a variable from step 2 is the likely cause. Ignore any command
line in Himalaya's or Ortie's error messages.

## Removing access

- Revoke the consent at Microsoft. Personal accounts:
  <https://account.live.com/consent/Manage>, then remove both apps. Work or
  school accounts: <https://myapps.microsoft.com>, or an administrator, who
  must remove any consent an administrator granted.
- Deleting the app registrations in the Entra admin center stops every
  sign-in that uses them.
- Delete the stored tokens on the computer:

```sh
security delete-generic-password -s ortie -a outlook-read
security delete-generic-password -s ortie -a outlook-drafts
secret-tool clear service ortie account outlook-read
secret-tool clear service ortie account outlook-drafts
```

The first two lines are for macOS and the last two for Linux. Deleting the
stored tokens does not revoke the consent at Microsoft.
