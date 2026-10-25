# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with exit code 4, 6 or 10, walk them through
the relevant steps and let them run the commands themselves. The plugin's
README has the same steps in more detail.

## 1. Install gog

- macOS, or Linux with Homebrew: `brew install openclaw/tap/gogcli`
- Linux without Homebrew: a release archive from
  <https://github.com/openclaw/gogcli/releases>, or
  `go install github.com/openclaw/gogcli/cmd/gog@latest` (Go 1.26 or later).
- Windows: `gogcli_<version>_windows_amd64.zip` or `_arm64.zip` from the same
  releases page; put the folder containing `gog.exe` on `PATH`.

Then check it with `gog --version`. gog has no official npm package.

## 2. Create a Google Cloud project

1. Create a project for this purpose at
   <https://console.cloud.google.com/projectcreate>.
2. Enable the Gmail API at
   <https://console.cloud.google.com/apis/library/gmail.googleapis.com>.

## 3. Configure the OAuth consent screen

Open <https://console.cloud.google.com/auth/branding>, enter an app name and
the user's own email, then choose the audience:

- **External, Testing**: add the user's address as a test user. Google makes
  the sign-in expire after 7 days, so the user must sign in again each week.
- **External, In production**: on the Audience page choose Publish app and
  confirm; no verification submission is needed. Sign-in then shows a warning
  that Google has not verified the app, which the user accepts for their own
  project. It avoids the weekly expiry and is limited to 100 users.
- **Internal**: only for Google Workspace organizations; only accounts in the
  organization can sign in.

## 4. Create a Desktop OAuth client

At <https://console.cloud.google.com/auth/clients> choose Create client,
application type **Desktop app**, then download the JSON file. It contains
the client secret: keep it private.

## 5. Register the client with gog

Branespace runs gog with only a few environment variables, so gog then uses
its default folders. Setup must write to those same folders. Before this
step, the user checks their terminal (macOS and Linux):

```sh
env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='
```

This prints only variable names. In PowerShell,
`Get-ChildItem Env:GOG_*,Env:XDG_* | Select-Object Name` does the same. If
any `GOG_` name prints, or on macOS or Windows any `XDG_CONFIG_HOME` or
`XDG_DATA_HOME`, the user runs steps 5 to 8 in a terminal without those
variables. On Linux, `XDG_CONFIG_HOME` set to `$HOME/.config` and
`XDG_DATA_HOME` set to `$HOME/.local/share` are the defaults and fine
(`printenv XDG_CONFIG_HOME XDG_DATA_HOME` shows them). Otherwise setup
succeeds in their terminal but gog run by Branespace finds no client (exit
code 10) or no sign-in (exit code 4). Values of `GOG_` variables can be
secrets: never paste them into a conversation.

```sh
gog auth credentials ~/Downloads/client_secret_XXXX.json
```

On Windows, use the file's path, for example
`$HOME\Downloads\client_secret_XXXX.json`. gog stores the client secret in
the operating system's keyring and keeps its own copy of the rest, so the
downloaded file can then be deleted.

## 6. Sign in with the least Gmail access

```sh
gog auth add you@gmail.com --services gmail --readonly --gmail-scope readonly --extra-scopes https://www.googleapis.com/auth/gmail.compose
```

A browser opens for Google's consent page. This requests `gmail.readonly`
and `gmail.compose` plus the basic identity scopes (`openid`, `email`,
`userinfo.email`). `--readonly` follows the shared rule for gog skills and
does not change the Gmail scopes here. `gmail.compose` also permits sending;
no Google permission allows drafts without it. Without these flags gog would
request far more access, including Gmail settings and other Google services.
If this Google account signed in to this OAuth client before with broader
access (for example gog's defaults), first remove the app's access at Google
(see Removing access), so that no older, broader grant remains.

gog keeps one sign-in per account and OAuth client, so a later sign-in for
the same address replaces this one, and this one replaces an earlier one. To
use several gog skills with one account, sign in once with a line built by
this rule instead of each skill's own line:

1. After `--services`, list the service of each gog skill in use, in this
   order and separated by commas: `gmail` for Gmail, `people` for Google
   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.
2. Always add `--readonly`.
3. With `gmail`, add `--gmail-scope readonly`.
4. Add `--extra-scopes` followed by, in this order and separated by commas,
   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and
   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave
   `--extra-scopes` out when neither applies.
5. Before signing in, check the line with `--json --dry-run` right after
   `gog`, as shown below.

For all four skills the line is:

```sh
gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly --gmail-scope readonly --extra-scopes https://www.googleapis.com/auth/gmail.compose,https://www.googleapis.com/auth/contacts.readonly
```

Every skill's own line follows the same rule. `gmail.compose`, which the Gmail
skill needs for drafts, also permits sending, so leave `gmail` out unless the
Gmail skill is in use. The Gmail skill's no-send guards are gog
configuration, not part of the sign-in, so they stay in place.

To see exactly which scopes a line requests before signing in, put
`--json --dry-run` right after `gog`; gog then prints the scopes and signs
nothing in. Read the `scopes` list under `request`. The `drive_scope` and
`gmail_scope` fields only repeat the `--drive-scope` and `--gmail-scope`
flags, or their default `full` when a flag is left out, even with
`--readonly`, so `full` there does not mean full access is requested. For
the Gmail-only line:

```sh
gog --json --dry-run auth add you@gmail.com --services gmail --readonly --gmail-scope readonly --extra-scopes https://www.googleapis.com/auth/gmail.compose
```

If gog reports that no refresh token was received, the user runs the same
line again with `--force-consent` added. On a computer without a browser,
gog's `--manual` flow prints a URL instead; the callback URL it asks for must
never be pasted into a conversation.

## 7. Block sending in gog

```sh
gog config no-send set you@gmail.com
gog config set gmail_no_send true
```

The first line guards this account and the second every account gog holds.
gog then refuses send, reply, forward and drafts send even if a command lacks
`--gmail-no-send`. These guards are gog configuration: a changed command could
still bypass them with an environment assignment, `--home` or
`gog config no-send remove`, so the user's approval of each command is what
protects them.

## 8. Check it

```sh
gog auth doctor --check
gog auth list
gog --account you@gmail.com --readonly --gmail-no-send gmail labels list
```

If gog asks `Re-authorize now? [y/N]`, the user answers N: its
re-authorization can merge older, broader grants back into the sign-in.
Instead the user repeats the sign-in line from step 6 exactly, with
`--force-consent` added.

`gog auth list` shows every account gog holds. An approved command that names
another account reaches it with that account's access, which may be broader.
Remove accounts the Agent should not reach with `gog auth remove <email>` and
revoke them at Google, or check `--account=` in every approval.

Check that the row for the user's address ends with `oauth` and that the
list shows no service account for that address: no row for it may say
`service_account` or `oauth+service_account`. If one does, stop: gog would
use that stored service-account key instead of the sign-in, asking Google
for `gmail.modify` and both Gmail settings scopes, and the skill's limits
would not hold for that address. In a Google Workspace organization,
`gog auth service-account status you@gmail.com` shows whether gog holds a
service-account key for this address. If one is stored and the Agent should
not use it, the user removes it with
`gog auth service-account unset you@gmail.com`.

On macOS, if a Keychain dialog asks whether gog may use its saved item,
choose Always Allow only when the dialog names gog; deny it if it names any
other program. The Gmail check reads both saved items, the client secret and
the sign-in, and may write a refreshed sign-in back, so answer every dialog
it shows. gog also writes its own token entry back to the keyring when it
refreshes the access token, so a dialog can appear on a later command too
(not yet verified). Commands from Branespace cannot answer prompts: if a
dialog is pending, gog gives up after about 30 seconds with
`keyring connection timed out`, and the user runs the Gmail check here
again (answering N if gog asks to re-authorize) and answers the dialog (not
yet verified). `gog auth list` alone is not enough, because it does not read
the saved client secret. Then tell the Agent the account address and the
output of `command -v gog` (in PowerShell, `(Get-Command gog).Source`). The
Agent restates both in its replies, so that later turns of a long
conversation still have them, and asks for them again when it no longer sees
them.

The skill refuses a gog under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
`/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder
whose name starts with a dot, such as `/.vol`, which other accounts or
removable disks can fill or which lead into such folders.

## Signing in again

When gog reports exit code 4, the user checks with `gog auth list --check` and
repeats the sign-in line they used in step 6 exactly, with `--force-consent`
added. Ignore any `gog auth` line in gog's error message. A `gog auth add`
line, bare or with `--services gmail`, leaves out the scope flags and would
request `gmail.modify` and both Gmail settings scopes (the bare form also
every other default Google service with full access), and
`gog auth service-account set` would replace the sign-in with that same
broader Gmail access.

## Removing access

- Revoke at Google: Google Account, Security, Your connections to third-party
  apps and services (<https://myaccount.google.com/connections>), then remove
  the app. Google states that revocation removes all permissions previously
  granted to the Cloud project, for every client registered under it. If
  other gog skills use the same account and OAuth client, this revokes their
  access too.
- Delete gog's stored token on the computer: `gog auth remove you@gmail.com`.
  This does not revoke the grant at Google, and it also removes a combined
  sign-in used by other gog skills.
