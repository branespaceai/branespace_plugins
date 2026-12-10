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
ls -lL "$(command -v curl)"
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
7.82.0 `--json`, and only 7.83.0 and newer stop with exit code 26 when the
token file cannot be opened. curl 8.4.0 or newer stops an oversized reply
even when its size was not announced, so it is recommended. The skill was
written against curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux
distributions ship different versions: Ubuntu 22.04 ships curl 7.81.0, which
is too old, and the skill has no other form for it. A user whose curl is
older installs a newer one, such as Homebrew's, which Homebrew keeps off the
`PATH` (on a Mac with Apple silicon at `/opt/homebrew/opt/curl/bin/curl`),
and names its path in step 9. Core's computer resource runs on macOS, Linux
and Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

The last line shows the real file behind curl's path: its owner should be
`root` or the user, and only the owner's letters may hold a `w`, as in
`-rwxr-xr-x`. Otherwise someone else could replace the program that receives
the token.

## 2. Install Ortie

Ortie is an open-source (MIT or Apache-2.0) token helper from the Pimalaya
project. It signs in, keeps the tokens in the system's secret store and
refreshes them. The skill was written against Ortie 3.1.0, its latest
release on 2026-12-06:

```sh
brew install pimalaya/tap/ortie
ortie --version
```

The first line is the project's Homebrew tap; which version it installs is
not verified. Alternatively, the user downloads the archive for the computer
from <https://github.com/pimalaya/ortie/releases/tag/v3.1.0> and unpacks the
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
would use in this terminal. Branespace runs curl without them, so it
connects to `api.airtable.com` directly and checks its certificate with the
default certificate store. If a proxy name prints and the network allows web
traffic only through that proxy, or a certificate name prints because the
network inspects encrypted traffic, the step 8 check can pass in this
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and the skill cannot be used on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: never paste
them into a conversation.

## 4. Register the OAuth integrations

The Airtable Developer Terms forbid an integration to ask for a user's
personal access token, so the skill works only with OAuth integrations that
the user registers for themselves. Registering one makes the user its
developer under those terms.

At <https://airtable.com/create/oauth>, the user chooses "Register new OAuth
integration" and enters:

- the name `Branespace read`;
- the OAuth redirect URL `http://127.0.0.1:8766/callback`, exactly.

After registering, in the integration's settings, the user ticks the scopes
`data.records:read` and `schema.bases:read` and no other, generates no
client secret, saves, and notes the client ID; it is an identifier, not a
secret. The user adds no privacy policy or terms of service address: without
them nobody else can authorize the integration.

Only for writes, the user registers a second integration the same way,
named `Branespace write`, with the scope `data.records:write` alone. That
scope lets the token create, change and delete records in every base granted
to it, so the second integration keeps the read sign-in unable to change
anything, and its token is written to a file only right before a write. No
integration gets `schema.bases:write`, `data.recordComments:write`,
`webhook:manage`, `workspacesAndBases` or other scopes.

## 5. Configure Ortie

The user writes this file at `~/.config/ortie/config.toml`, with their two
client IDs in place of `READ-INTEGRATION-CLIENT-ID` and
`WRITE-INTEGRATION-CLIENT-ID`, and without the `airtable-write` part if they
do not want the Agent to write. If the file already holds other Ortie
accounts, they add these two accounts to it.

```toml
[accounts.airtable-read]
client-id = "READ-INTEGRATION-CLIENT-ID"
endpoints.authorization = "https://airtable.com/oauth2/v1/authorize"
endpoints.token = "https://airtable.com/oauth2/v1/token"
endpoints.redirection = "http://127.0.0.1:8766/callback"
scopes = ["data.records:read", "schema.bases:read"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "airtable-read", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a airtable-read -w "$(cat)"'

[accounts.airtable-write]
client-id = "WRITE-INTEGRATION-CLIENT-ID"
endpoints.authorization = "https://airtable.com/oauth2/v1/authorize"
endpoints.token = "https://airtable.com/oauth2/v1/token"
endpoints.redirection = "http://127.0.0.1:8766/callback"
scopes = ["data.records:write"]
auto-refresh = true
storage.read.command = ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", "airtable-write", "-w"]
storage.write.command = '/usr/bin/security add-generic-password -U -s ortie -a airtable-write -w "$(cat)"'
```

Ortie 3.1.0 reads `$XDG_CONFIG_HOME/ortie/config.toml`,
`~/.config/ortie/config.toml` and `~/.ortierc` and merges every one that
exists. Without a client secret it sends the client ID in the token request
and uses PKCE with S256, which the Airtable OAuth reference requires. The
redirect address must match the registered one exactly, and Ortie waits on
that address for the browser to come back. The storage lines keep each
account's tokens in the macOS Keychain, under the service `ortie` and the
account's name. The write command puts the token text, including the
refresh token, on the command line of `security` while it runs, so other
programs running as the user, and administrators, can briefly see it in the
process list; that happens in the user's own session at sign-in and whenever
Ortie refreshes a token.

On Linux, the storage lines use `secret-tool` instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "airtable-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/airtable-read service ortie account airtable-read"
```

## 6. Sign in with Ortie

```sh
ortie -a airtable-read auth get
ortie -a airtable-read token inspect
```

Ortie prints a sign-in link instead of opening a browser; the user opens it,
signs in to the Airtable account whose bases the Agent may read, adds only
the bases or workspaces that the Agent may read, and grants access. Ortie
then saves the tokens. The second line prints only facts about the token:
its type, dates, whether a refresh token is present and the granted scopes,
never the token itself. The user checks that a refresh token is present and
that the scopes are `data.records:read` and `schema.bases:read`.

Only for writes:

```sh
ortie -a airtable-write auth get
ortie -a airtable-write token inspect
```

Here the user adds only the bases in which the Agent may change records, and
checks that the scope is `data.records:write` alone.

If the sign-in fails after the user granted access, when Ortie asks Airtable
for the token, the user runs the `auth get` line again: each run makes a new
PKCE verifier. Ortie 3.1.0 draws the verifier from the 66 characters that the
PKCE standard allows, `~` included, while the Airtable OAuth reference lists
only letters, digits, `.`, `-` and `_`, so about half of the verifiers hold a
character outside that list; whether Airtable refuses them is not verified.
If port 8766 is taken, Ortie cannot catch the browser's return; the user
closes the program that uses it and signs in again. The address the browser
returns to holds an authorization code and is never pasted into a
conversation.

## 7. Write the token files

Paste the whole block into bash or zsh and press Return. It asks Airtable,
through Ortie, for a new access token, which lasts 60 minutes, and writes it
into `~/.config/brane-airtable/read.curl` as the one curl configuration line
`header = "Authorization: Bearer ..."`, readable only by the user. The token
passes only through the shell's own variables and `printf`: it is never a
command-line argument of another program, never printed and never in the
history. The last line prints `Airtable token file: read.curl`, or
`Airtable token file: none; nothing was saved` when Ortie failed, the token
looked wrong, or the file could not be written; then no token file is left,
since the block removes the old one first.

```sh
(
set +e +x +a
unset AIRTABLE_TOKEN AIRTABLE_FILE
mkdir -p -m 700 ~/.config/brane-airtable
chmod 700 ~/.config/brane-airtable
umask 077
rm -f ~/.config/brane-airtable/read.curl
AIRTABLE_FILE=read.curl; AIRTABLE_TOKEN=
ortie -a airtable-read token refresh && AIRTABLE_TOKEN=$(ortie -a airtable-read token show) || AIRTABLE_FILE=
case "$AIRTABLE_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) AIRTABLE_FILE= ;; esac
[ ${#AIRTABLE_TOKEN} -ge 20 ] || AIRTABLE_FILE=
[ -n "$AIRTABLE_FILE" ] && rm -f ~/.config/brane-airtable/"$AIRTABLE_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$AIRTABLE_TOKEN" > ~/.config/brane-airtable/"$AIRTABLE_FILE" && chmod 600 ~/.config/brane-airtable/"$AIRTABLE_FILE" || AIRTABLE_FILE=
printf 'Airtable token file: %s\n' "${AIRTABLE_FILE:-none; nothing was saved}"
)
```

Only right before the user wants the Agent to write, the same block for the
write sign-in:

```sh
(
set +e +x +a
unset AIRTABLE_TOKEN AIRTABLE_FILE
mkdir -p -m 700 ~/.config/brane-airtable
chmod 700 ~/.config/brane-airtable
umask 077
rm -f ~/.config/brane-airtable/write.curl
AIRTABLE_FILE=write.curl; AIRTABLE_TOKEN=
ortie -a airtable-write token refresh && AIRTABLE_TOKEN=$(ortie -a airtable-write token show) || AIRTABLE_FILE=
case "$AIRTABLE_TOKEN" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*) AIRTABLE_FILE= ;; esac
[ ${#AIRTABLE_TOKEN} -ge 20 ] || AIRTABLE_FILE=
[ -n "$AIRTABLE_FILE" ] && rm -f ~/.config/brane-airtable/"$AIRTABLE_FILE" && printf 'header = "Authorization: Bearer %s"\n' "$AIRTABLE_TOKEN" > ~/.config/brane-airtable/"$AIRTABLE_FILE" && chmod 600 ~/.config/brane-airtable/"$AIRTABLE_FILE" || AIRTABLE_FILE=
printf 'Airtable token file: %s\n' "${AIRTABLE_FILE:-none; nothing was saved}"
)
```

That file's token can create, change and delete records in every base
granted to the write integration for up to 60 minutes, so the user removes
it once the write is done:

```sh
rm -f ~/.config/brane-airtable/write.curl
```

The parentheses make the shell read the whole block before it runs any of
it, so the Return pressed after pasting does no harm, whether the shell runs
a pasted block at once, as macOS's bash 3.2 does, or waits for Return, as
zsh does. They also run the block in a subshell: the token and the
`umask 077` end with the block however it ends, even after Control-C, which
in zsh would skip the rest of a block in braces. The block starts with
`set +e +x +a`, because `set -e` would end the block at the first failing
command, before its last line, and close a shell that has it on; a shell
that traces commands would print the token; and one that exports every
variable would pass it to other programs. It then runs
`unset AIRTABLE_TOKEN AIRTABLE_FILE`, so that an exported variable of the
same name does not pass the token on either.

The block removes the old token file first, so a run that fails leaves no
token file and the last line's "none" is true. It removes the file, or a
link in its place, again right before it writes, so it never writes through
a link, and it works with the shell's `noclobber` option set. It writes
nothing unless the token is at least 20 characters, each an ASCII letter, a
digit or one of `.`, `_`, `~`, `+`, `/`, `=` and `-`, the characters that a
bearer token may hold; they are listed one by one, because in a UTF-8 locale
macOS's bash 3.2 lets a range such as `A-Z` match accented letters too. Each
refresh also replaces the refresh token, since Airtable invalidates the old
one; if Ortie cannot save the new one, the user signs in again (step 6).

## 8. Check it

```sh
ls -ld ~/.config ~/.config/brane-airtable ~/.config/brane-airtable/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-airtable/read.curl 'https://api.airtable.com/v0/meta/whoami'
```

The first line shows `~/.config` and `~/.config/brane-airtable` as folders
owned by the user, not links (a link starts with `l`), the second as
`drwx------`, and the file as `-rw-------`. The second line is the skill's
WHOAMI read and prints only the user ID and the token's scopes, such as
`{"id":"usrL2PNC5o3H4lBEi","scopes":["data.records:read","schema.bases:read"]}`,
never the token. HTTP 401 means that the token file holds no valid token:
the user repeats step 7. The token file holds a live token, so it is never
pasted into a conversation, attached or shared.

## 9. Tell the Agent the paths

The user sends a message such as:

```text
Airtable setup
curl: /usr/bin/curl
read token file: /Users/alice/.config/brane-airtable/read.curl
write token file: /Users/alice/.config/brane-airtable/write.curl
```

- `curl` is the output of `command -v curl`, or the path of the newer curl
  from step 1.
- The token files' paths are full paths: `/Users/NAME/.config/brane-airtable/`
  on macOS or `/home/NAME/.config/brane-airtable/` on Linux, with `read.curl`
  or `write.curl`; the skill does not accept `~`. The write line is needed
  only for writes.

The message holds no token, only the paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and
asks for them again when it no longer sees them.

The skill refuses a curl under `/tmp`, `/private`, `/var`, `/dev`, `/proc`,
`/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore`, in any letter case, or a top-level folder whose name
starts with a dot, such as `/.vol`, which other accounts, other computers or
removable disks can fill or which lead into such folders.

## 10. First live use

Nothing in this skill has run against a live Airtable account. For a first
try, the user grants the integrations a test base of their own, without
other collaborators, automations, sync or extensions. The user asks the
Agent to list its records, then to find a record by a text with a space in
it: curl sends that space as `+`, and that Airtable reads it as a space is
not verified, so a record that is not found means that neither searches nor
the check of an unclear new record can be relied on. Then the user asks the
Agent to create and change one record, and checks the result in the
Airtable app.

## Renewing the token files

An access token lasts 60 minutes. When the Agent reports HTTP 401 or exit
code 26, the user runs the read block of step 7 again, or the write block
right before a write. If Ortie's refresh fails, for example because the
refresh token was not used for 60 days or access was revoked, the user signs
in again with the `auth get` line of step 6. Ignore any command line in
error messages from Ortie or Airtable.

## Removing access

- In the Airtable app, under Account, Integrations, Third-party
  integrations, the user opens each integration and revokes its access, or
  removes some bases from it.
- Deleting the integrations where they were registered (step 4) stops every
  sign-in that uses them.
- Delete the stored tokens and the token files on the computer:

```sh
security delete-generic-password -s ortie -a airtable-read
security delete-generic-password -s ortie -a airtable-write
secret-tool clear service ortie account airtable-read
secret-tool clear service ortie account airtable-write
rm -f ~/.config/brane-airtable/read.curl ~/.config/brane-airtable/write.curl
```

The first two lines are for macOS and the next two for Linux. Deleting the
stored tokens does not revoke the access at Airtable, and an access token
that was already issued stays valid until it expires, at most 60 minutes.
