# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with an `auth` issue, with exit code 126 or
127, or with an error about the config file, walk them through the relevant
steps and let them run the commands themselves. The plugin's README has the
same steps.

The skill uses Superhuman Mail's official hosted MCP server at
`https://mcp.mail.superhuman.com/mcp` only. Superhuman Mail has no public
API and no personal API tokens, and tools that copy Superhuman's cookies or
tokens out of Chrome or the desktop app are not supported: they go around
Superhuman's sign-in, which its terms forbid.

## 1. Check Superhuman's requirements

Superhuman's help article lists these, and none of them has been tried with
this skill:

- a Superhuman Mail plan of Business or higher; the MCP server is not
  available on Starter;
- Ask AI turned on for the account, which then indexes the mail for up to
  about two days; with Ask AI on, Superhuman stores the mail through a
  third-party vendor and keeps Ask AI questions and answers (its Ask AI help
  article);
- Chrome with the Superhuman Mail extension installed and up to date, which
  Superhuman uses for the sign-in;
- for an Enterprise or managed account, MCP access turned on through the
  account's customer success manager.

The sign-in can do everything the user can do in Superhuman, including
sending: Superhuman offers only identity scopes and no read-only sign-in.
The skill's fixed commands, the config file's tool list and the user's
approval of every command are the only limits.

## 2. Install mcporter

- macOS: the standalone build from
  <https://github.com/openclaw/mcporter/releases>, which Apple has
  notarized: `mcporter_<version>_darwin_arm64.tar.gz` for Apple silicon or
  `mcporter_<version>_darwin_x86_64.tar.gz` for Intel, together with
  `checksums.txt`. The user compares the checksum, unpacks the archive and
  moves the `mcporter` file into a folder on the terminal's PATH, such as
  `~/.local/bin`:

  ```sh
  shasum -a 256 mcporter_0.14.2_darwin_arm64.tar.gz
  grep darwin_arm64 checksums.txt
  tar -xzf mcporter_0.14.2_darwin_arm64.tar.gz
  ```

  The two checksums must match. The archive's exact contents are not
  verified.
- Homebrew (`brew install steipete/tap/mcporter`) and npm
  (`npm install -g mcporter`, with Node.js 24 or later) install a Node.js
  script instead. Branespace can start it only by naming node and the
  script, as commands.md describes, and that form is not verified.
- Linux: npm with Node.js 24 or later; there is no standalone build for
  Linux. Not verified.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.

Then check it:

```sh
mcporter --version
command -v mcporter
```

The skill was written against mcporter 0.14.2; use that version or later.

## 3. Check the terminal's environment

Branespace runs mcporter with only a few environment variables, so mcporter
then reads its sign-in from `~/.mcporter/credentials.json`. The sign-in in
step 5 must land in the same file. Before step 4, the user checks their
terminal:

```sh
env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='
```

This prints only variable names. If `XDG_DATA_HOME` prints, the user runs
steps 5 and 6 in a terminal without it: mcporter would store the sign-in
under `$XDG_DATA_HOME/mcporter`, where mcporter run by Branespace never
looks, and the Agent's commands would fail with an `auth` issue. If an
`MCPORTER_` name prints, the user also uses a terminal without it: those
variables change how mcporter behaves in that terminal only, so the setup
could differ from what the Agent's commands do. Values of these variables
can be secrets, and the user never pastes them into a conversation.

mcporter's standalone build for macOS is a Bun executable. Bun also reads any
`.env` or `.env.*` file, such as `.env.local` or `.env.development.local`, and
`bunfig.toml` from the folder mcporter runs in, and such files could move the
vault, record the traffic, mail included, to files, replace Superhuman's
answers, start a background process or change how mcporter behaves. So the
user runs steps 5 and 6, the reset under Signing in again and the line under
Removing access from the config folder of step 4,
`~/.config/brane-superhuman`, which holds only `mcporter.json`. Those blocks
start with `cd ~/.config/brane-superhuman`. The folder that the approval
dialog shows for the Agent's commands must hold none of these files either;
the user looks once with `ls -A` and that folder's path. That the released
build reads these files was read from mcporter's build script and Bun's
documentation, not verified live.

## 4. Write the config file

The skill uses a config file of its own, so that mcporter reaches only
Superhuman and only the tools the skill uses. The same lines make mcporter's
own folder `~/.mcporter`, where step 5 stores the sign-in, readable only by
the user's account:

```sh
mkdir -p -m 700 ~/.config/brane-superhuman ~/.mcporter
chmod 700 ~/.config/brane-superhuman ~/.mcporter
```

The user saves this as `~/.config/brane-superhuman/mcporter.json`:

```json
{
  "mcpServers": {
    "brane-superhuman-mail": {
      "baseUrl": "https://mcp.mail.superhuman.com/mcp",
      "auth": "oauth",
      "oauthRequestedScope": "openid email profile offline_access",
      "oauthRedirectUrl": "http://127.0.0.1:41734/callback",
      "allowedTools": [
        "list_threads",
        "get_thread",
        "get_message",
        "list_drafts",
        "get_draft",
        "list_labels",
        "list_accounts",
        "get_availability",
        "query_email_and_calendar",
        "create_or_update_draft"
      ]
    }
  },
  "imports": []
}
```

Then the user makes the file readable only by their account and checks the
folders:

```sh
chmod 600 ~/.config/brane-superhuman/mcporter.json
ls -A ~/.config/brane-superhuman
ls -ld ~/.config/brane-superhuman ~/.config/brane-superhuman/mcporter.json ~/.mcporter
```

`ls -A` must list only `mcporter.json`, and `ls -ld` must show `drwx------`
for both folders and `-rw-------` for the file. In the file:

- `brane-superhuman-mail` is the server's name, one that no general
  mcporter setup uses: mcporter keeps one stored sign-in per server name and
  address (see step 5).
- `baseUrl` is Superhuman's official hosted MCP server.
- `"auth": "oauth"` makes mcporter sign in with OAuth. With no client of its
  own configured, mcporter registers itself with Superhuman through dynamic
  client registration, which Superhuman's sign-in server offers.
- `oauthRequestedScope` asks for the four scopes Superhuman's sign-in server
  offers, all of them about identity. `offline_access` asks for a refresh
  token, so that mcporter can renew the sign-in without a browser. Without
  this setting, mcporter would most likely ask for no scope at all: its MCP
  library takes a scope only from Superhuman's sign-in challenge, its resource
  metadata or mcporter's registration, and none of them names one
  (Superhuman's checked on 2026-10-08), and it adds `offline_access` only to
  such a scope (read from the source). Whether Superhuman then issues a
  refresh token is not verified.
- `oauthRedirectUrl` fixes the local address that receives Superhuman's
  answer during sign-in. Without it, mcporter picks a new port every time
  and registers a new client with Superhuman at every sign-in. If port 41734
  is in use, the user chooses another port above 1024 here and signs in
  again with the reset line under Signing in again. That Superhuman accepts
  this address is not verified; if its sign-in refuses `127.0.0.1`, the user
  replaces the value with `http://localhost/callback` and signs in again
  with the reset line, and mcporter then registers a new client at every
  sign-in (not verified).
- `allowedTools` lists the ten tools the skill uses, exactly one of which
  writes: `create_or_update_draft`. mcporter hides every other Superhuman
  tool and refuses to call it. The list works only inside mcporter:
  Superhuman would accept the token for every tool.
- `"imports": []` stops mcporter from also loading the MCP servers that
  other programs, such as Cursor, Claude, Codex, Windsurf, OpenCode or VS
  Code, have configured.

The file holds no secret and no `$`: mcporter would fill in a `${NAME}`
from the environment. The Agent never reads it, but every command depends on
it, so the user keeps it as shown and never points it at another server.

## 5. Sign in to Superhuman

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json auth brane-superhuman-mail --no-browser
```

mcporter prints a sign-in address and waits for up to about five minutes.
The user opens that address in Chrome, where the Superhuman Mail extension
is installed and up to date and they are signed in to Superhuman, and allows
the access there. When the sign-in finishes, the command ends without a
message (read from mcporter's source). The address belongs to this sign-in
only and is never pasted into a conversation. If Superhuman keeps returning
to its sign-in page, its help article says to update the Superhuman Mail
extension in Chrome and try again. That this sign-in works with mcporter
has not been verified.

mcporter keeps one stored sign-in per server name and address, not per config
file, and reuses it whatever scopes it holds. Another setup that defined a
server named `brane-superhuman-mail` at `https://mcp.mail.superhuman.com/mcp`
would share this sign-in, and removing the sign-in in either setup removes it
for both. So the user never defines or signs in to a server with this name in
any other config file. If Superhuman's sign-in server rotates refresh tokens
on every use (not verified), only one copy of a stored sign-in can keep
working: the first renewal from one copy ends the other. So the user never
copies, syncs or restores mcporter's vault file for use in two places at once,
such as on two computers; a separate sign-in from another vault is a separate
grant (inferred).

mcporter stores the tokens and its registration in
`~/.mcporter/credentials.json`: a plaintext JSON file, not the operating
system's keyring. mcporter creates that file readable only by the user's
account (mode 0600), but it keeps the mode of a file that already exists, such
as one written by mcporter before 0.11 or copied from elsewhere (read from
mcporter's source), which is why step 4 makes the folder private. Any program
running as the user can still read the file, and it is never pasted into a
conversation.

## 6. Check it

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json list brane-superhuman-mail
```

This lists the ten tools from step 4 and nothing else. If it lists more,
the `allowedTools` list is missing or misspelled, and the user fixes the
file. If a tool is
missing, Superhuman may have renamed it, and the skill cannot use it until
it is updated.

Superhuman's access tokens expire; Superhuman publishes no lifetimes.
mcporter renews them with the stored refresh token, without a browser (read
from its source). Whether Superhuman gives mcporter a refresh token is not
verified; if it does not, the Agent's commands fail with an `auth` issue
once the access token expires, and the user signs in again.

## 7. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
Superhuman Mail setup
mcporter: /Users/you/.local/bin/mcporter
config: /Users/you/.config/brane-superhuman/mcporter.json
```

- The mcporter line holds the output of `command -v mcporter`.
- The config line holds the full path of the config file in the user's home
  folder, without `~`: `/Users/NAME/.config/brane-superhuman/mcporter.json` on
  macOS, or `/home/NAME/.config/brane-superhuman/mcporter.json` on Linux, so
  that the approval dialog shows the real file. The skill accepts no other
  place.
- For a Homebrew or npm install, the user replaces the mcporter line with
  two lines, `node` with the output of `command -v node` and `cli` with the
  output of `realpath "$(command -v mcporter)"`, which ends in
  `mcporter/dist/cli.js`. This form is not verified.
- The skill refuses an mcporter, node or cli path under `/tmp`, `/private`,
  `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,
  `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore` or a top-level folder whose name starts with a dot, such
  as `/.vol`, which other accounts or removable disks can fill or which lead
  into such folders.

The message holds no token, only the paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and asks
for this message again when it no longer sees them.

## 8. First live use

The skill has not been run against a live Superhuman account, and every
argument name in it is unconfirmed until this first use. The first time,
the user asks the Agent for small steps and compares each with what
Superhuman shows:

1. the check, which must list exactly the ten tools, after which the Agent
   compares each tool's argument schema with the keys the skill uses and
   reports every difference, including any key that selects an account, such
   as `acting_email`, or asks for more of a thread, such as `message_limit`,
   which the skill does not use;
2. a list of the linked accounts, which must show the user's account as the
   default;
3. a list of a few inbox threads;
4. a read of one of those threads;
5. free times for a short meeting with one colleague;
6. one Ask AI question about a recent thread;
7. an exact-text draft to the user's own address, after checking the
   review and the approval dialog;
8. a read-back of that draft, which the Agent compares with the agreed
   recipients, subject and body, word for word;
9. deleting that test draft in Superhuman, which the user does there.

The user never uses important correspondence for a test and keeps tokens
and sign-in addresses out of any report.

## Signing in again

When the Agent reports an `auth` issue, the user repeats step 5 exactly,
with the config file. If that fails too, they use the reset line, which
first removes the stored sign-in and registration:

```sh
cd ~/.config/brane-superhuman
mcporter --config ~/.config/brane-superhuman/mcporter.json auth brane-superhuman-mail --reset --no-browser
```

The user ignores any sign-in line in mcporter's error output: without
`--config`,
mcporter would use another config file and load other programs' MCP
servers. If the setup works in the terminal but the Agent still gets an
`auth` issue, `XDG_DATA_HOME` from step 3 is the likely cause. If signing in
again does not help, Superhuman may refuse the account itself: the user
checks the requirements of step 1.

## Removing access

- The user removes the sign-in from the computer:

  ```sh
  cd ~/.config/brane-superhuman
  mcporter --config ~/.config/brane-superhuman/mcporter.json vault clear brane-superhuman-mail
  ```

  This deletes the tokens and the registration from mcporter's vault file
  on this computer only. It sends nothing to Superhuman (read from
  mcporter's source). Superhuman documents no way to revoke the sign-in on
  its side: its sign-in server publishes no revocation endpoint and
  Superhuman has no connected-apps page, so whether the sign-in stays valid
  at Superhuman is not known. It also removes the sign-in for any other
  setup with the same server name and address.
- At Superhuman: an Enterprise admin can turn MCP access off through the
  customer success manager. Withdrawing Superhuman's access to the Google or
  Microsoft account disconnects Superhuman entirely.
- Then the user deletes the config file:

  ```sh
  rm ~/.config/brane-superhuman/mcporter.json
  ```
