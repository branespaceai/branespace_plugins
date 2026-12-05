# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with an `auth` issue, with exit code 126 or
127, or with an error about the config file, walk them through the relevant
steps and let them run the commands themselves. The plugin's README has the
same steps in more detail.

## 1. Install mcporter

- macOS: the standalone build from
  <https://github.com/openclaw/mcporter/releases>, which Apple has
  notarized: `mcporter_<version>_darwin_arm64.tar.gz` for Apple silicon or
  `mcporter_<version>_darwin_x86_64.tar.gz` for Intel, together with
  `checksums.txt`. Compare the checksum, unpack the archive and move the
  `mcporter` file into a folder on the terminal's PATH, such as
  `~/.local/bin`:

  ```sh
  shasum -a 256 mcporter_0.14.1_darwin_arm64.tar.gz
  grep darwin_arm64 checksums.txt
  tar -xzf mcporter_0.14.1_darwin_arm64.tar.gz
  ```

  The two checksums must match. The archive's exact contents are not
  verified.
- Homebrew (`brew install steipete/tap/mcporter`) and npm
  (`npm install -g mcporter`, with Node.js 24 or later) install a Node.js
  script instead. Branespace can start it only by naming node and the
  script, as commands.md describes, and that form is not verified.
- Linux: npm with Node.js 24 or later; there is no standalone build for
  Linux. Not verified.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there.

Then check it:

```sh
mcporter --version
```

The skill was written against mcporter 0.14.1.

## 2. Check the terminal's environment

Branespace runs mcporter with only a few environment variables, so mcporter
then reads its sign-in from `~/.mcporter/credentials.json`. The sign-in in
step 4 must land in the same file. Before step 3, the user checks their
terminal:

```sh
env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='
```

This prints only variable names. If `XDG_DATA_HOME` prints, the user runs
steps 4 and 5 in a terminal without it: mcporter would store the sign-in
under `$XDG_DATA_HOME/mcporter`, where mcporter run by Branespace never
looks, and the Agent's commands would fail with an `auth` issue. If an
`MCPORTER_` name prints, the user also uses a terminal without it: those
variables change how mcporter behaves in that terminal only, so the setup
could differ from what the Agent's commands do. Values of these variables
can be secrets: never paste them into a conversation.

mcporter's standalone build for macOS is a Bun executable. Bun also reads any
`.env` or `.env.*` file, such as `.env.local` or `.env.development.local`, and
`bunfig.toml` from the folder mcporter runs in, and such files could move the
vault, change how mcporter behaves or turn off certificate checks during
sign-in. So the user runs steps 4 and 5, the reset under Signing in again and
the line under Removing access from the config folder of step 3,
`~/.config/brane-canva`, which holds only `mcporter.json`:
`ls -A ~/.config/brane-canva` lists nothing else. Those blocks start with
`cd ~/.config/brane-canva`. The folder that the approval dialog shows for the
Agent's commands must hold none of these files either; the user looks once
with `ls -A` and that folder's path. That the released build reads these files
was read from mcporter's build script and Bun's documentation, not verified
live.

## 3. Write the config file

The skill uses a config file of its own, so that mcporter reaches only
Canva and only the tools the skill uses. The same lines make mcporter's own
folder `~/.mcporter`, where step 4 stores the sign-in, readable only by the
user's account:

```sh
mkdir -p -m 700 ~/.config/brane-canva ~/.mcporter
chmod 700 ~/.config/brane-canva ~/.mcporter
```

The user saves this as `~/.config/brane-canva/mcporter.json`:

```json
{
  "mcpServers": {
    "brane-canva-read": {
      "baseUrl": "https://mcp.canva.com/mcp",
      "auth": "oauth",
      "oauthRequestedScope": "profile:read design:meta:read design:content:read folder:read comment:read asset:read",
      "oauthRedirectUrl": "http://127.0.0.1:41733/callback",
      "allowedTools": [
        "search-designs",
        "get-design",
        "get-design-pages",
        "get-design-content",
        "get-presenter-notes",
        "get-export-formats",
        "search-folders",
        "list-folder-items",
        "list-comments",
        "list-replies",
        "get-assets",
        "export-design"
      ]
    }
  },
  "imports": []
}
```

Then the user makes the file readable only by their account and checks the
folders:

```sh
chmod 600 ~/.config/brane-canva/mcporter.json
ls -A ~/.config/brane-canva
ls -ld ~/.config/brane-canva ~/.config/brane-canva/mcporter.json ~/.mcporter
```

`ls -A` must list only `mcporter.json`, and `ls -ld` must show `drwx------`
for both folders and `-rw-------` for the file. In the file:

- `brane-canva-read` is the server's name, one that no general mcporter
  setup uses: mcporter keeps one stored sign-in per server name and address
  (see step 4).
- `baseUrl` is Canva's official hosted MCP server.
- `"auth": "oauth"` makes mcporter sign in with OAuth. With no client of its
  own configured, mcporter registers itself with Canva through dynamic
  client registration (DCR).
- `oauthRequestedScope` asks Canva only for read permissions: the profile,
  design details and content, folders, comments and assets. It asks for no
  write scope. Canva's REST API exports designs with read permission on
  design content, and the export here is assumed to work the same way.
  Without this line, mcporter would ask for every scope Canva offers,
  including six write scopes. Whether Canva grants exactly these scopes, and
  which scope each tool needs, is not verified.
- `oauthRedirectUrl` fixes the local address that receives Canva's answer
  during sign-in. Without it, mcporter picks a new port every time and
  registers a new client with Canva at every sign-in. If port 41733 is in
  use, choose another port above 1024 here and sign in again. That Canva
  accepts this fixed loopback address is not verified.
- `allowedTools` lists the twelve tools the skill uses. mcporter hides every
  other Canva tool and refuses to call it.
- `"imports": []` stops mcporter from also loading the MCP servers that
  other programs, such as Cursor, Claude, Codex, Windsurf, OpenCode or VS
  Code, have configured.

The file holds no secret. The Agent never reads it, but every command
depends on it, so keep it as shown and never point it at another server.

## 4. Sign in to Canva

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json auth brane-canva-read
```

A browser opens Canva's consent page, and mcporter waits for up to about
five minutes. The user checks that the page asks only for read access (what
Canva shows there is not verified) and allows it. mcporter registers itself
with Canva through dynamic client registration (DCR). Canva has deprecated
DCR in favor of client ID metadata documents (CIMD) and keeps it available
only for backward compatibility. If Canva turns DCR off, new sign-ins with
this config stop working. mcporter can also sign in with a client ID
metadata document (its `oauthClientMetadataUrl` setting), but that needs a
JSON document hosted at a public HTTPS address and is not part of this
skill. Whether existing sign-ins keep renewing is not verified.

mcporter keeps one stored sign-in per server name and address, not per
config file, and reuses it whatever scopes it holds. Another setup that
defined a server named `brane-canva-read` at `https://mcp.canva.com/mcp` and
signed in there with every scope would give the skill's commands write
scopes too, and removing the sign-in in either setup removes it for both. So
the user never defines or signs in to a server with this name in any other
config file; if that happened, they sign in again with the reset line under
Signing in again.

mcporter stores the tokens and its registration in
`~/.mcporter/credentials.json`: a plaintext JSON file, not the operating
system's keyring. mcporter creates that file readable only by the user's
account (mode 0600), but it keeps the mode of a file that already exists, such
as one written by mcporter before 0.11 or copied from elsewhere (read from
mcporter's source), which is why step 3 makes the folder private. Any program
running as the user can still read the file, and it is never pasted into a
conversation.

Canva's tools used by this skill are available on every Canva plan. A Canva
team admin can turn off Canva's AI Connector for the whole team; whether
that also blocks mcporter is not verified.

## 5. Check it

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json list brane-canva-read
```

This lists the twelve tools from step 3 and nothing else. If it lists more,
the `allowedTools` list is missing or misspelled: fix the file. Then the user
tells the Agent the output of `command -v mcporter` and the full path of the
config file in their home folder:
`/Users/NAME/.config/brane-canva/mcporter.json` on macOS, or
`/home/NAME/.config/brane-canva/mcporter.json` on Linux (the Agent accepts
only a full path, not `~`, so the approval dialog shows the real file); the
skill accepts no other place. If the user installed mcporter with Homebrew or
npm, they give the Agent instead the outputs of `command -v node` and
`realpath "$(command -v mcporter)"` (the second ends in `dist/cli.js`),
together with the config file's path. This form is not verified. The Agent
restates these paths in its replies, so that later turns of a long
conversation still have them, and asks for them again when it no longer sees
them.

The skill refuses an mcporter, node or `dist/cli.js` path under `/tmp`,
`/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders.

Canva's access tokens expire. mcporter renews them with the stored refresh
token, without a browser (read from its source). Whether Canva gives
mcporter a refresh token at all is not verified; if it does not, the Agent's
commands fail with an `auth` issue once the access token expires, and the
user signs in again.

## Signing in again

When the Agent reports an `auth` issue, the user repeats step 4 exactly,
with the config file. If that fails too, they add `--reset`, which first
removes the stored sign-in and registration:

```sh
cd ~/.config/brane-canva
mcporter --config ~/.config/brane-canva/mcporter.json auth brane-canva-read --reset
```

Ignore any sign-in line in mcporter's error output: without `--config`,
mcporter would use another config file, ask Canva for every scope and load
other programs' MCP servers. If the setup works in the terminal but the
Agent still gets an `auth` issue, `XDG_DATA_HOME` from step 2 is the likely
cause.

## Removing access

- Remove the sign-in from the computer:

  ```sh
  cd ~/.config/brane-canva
  mcporter --config ~/.config/brane-canva/mcporter.json vault clear brane-canva-read
  ```

  This deletes the tokens and the registration from mcporter's vault file
  on this computer only. It sends nothing to Canva (read from mcporter's
  source), so the sign-in stays valid at Canva until Canva ends it. It also
  removes the sign-in for any other setup with the same server name and
  address.
- At Canva: Canva's help pages do not say where a client like mcporter can
  be disconnected; look for connected apps in the Canva account's settings
  (not verified). A team admin can turn off Canva's AI Connector under
  Admin Dashboard, Controls and Permissions, Third-party integrations;
  Canva says existing connections then stop working.
- Delete `~/.config/brane-canva/mcporter.json` when it is no longer needed.
