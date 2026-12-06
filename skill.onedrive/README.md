# OneDrive and SharePoint files skill (curl)

This plugin is a Branespace Agent skill that lets an Agent find and read your
files in OneDrive and in SharePoint document libraries, and save one new
small text file to your own OneDrive when you agree to it. The skill teaches
the Agent to call Microsoft Graph v1.0 with curl, the system's command-line
HTTP tool, as ordinary computer commands that you approve one at a time. The
access tokens come from your own Microsoft Entra apps through
[Ortie](https://github.com/pimalaya/ortie), an open-source (MIT or
Apache-2.0) token helper that you run in your own terminal.

This plugin is independent: it is not made or endorsed by Microsoft or by
the Ortie project.

You register the apps, sign in with Ortie and write short-lived token files
in your own terminal. Ortie keeps the tokens in your operating system's
keyring, and Branespace Core does not store them. Whatever an approved
command prints still goes to the Agent's model provider, including the whole
text of every file it reads, so deny any command that could print a secret.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: 0.2.0, written against Microsoft Graph v1.0, curl 8.7.1 and Ortie
3.0.0. It has not been run against a live Microsoft account or a real Ortie
binary; see [Limitations](#limitations-and-unverified-items).

## What the Agent can do

- Show your OneDrive: its name, type and ID.
- Find a SharePoint site by the address you give, such as
  `https://contoso.sharepoint.com/sites/Marketing`, and list its document
  libraries.
- List the top folder of a drive or one folder, 25 items at most.
- Search one drive for files and folders that match your words.
- Show one file's details: type, size, date and folder.
- Read the text of a small text file (plain text, Markdown, CSV or JSON, up
  to 64 KiB) and summarize it.
- Save one new `.txt` or `.md` file of at most 4,000 bytes to a folder of
  your own OneDrive, after you agree to its exact folder, name and text in
  the conversation. It never replaces an existing file.

The skill tells the Agent never to delete, move, rename, copy, share or
overwrite files, never to change permissions, never to read Word, Excel,
PowerPoint, PDF or other non-text files, and never to save Microsoft files on
this computer: it reads file text from curl's output only. Your approval of
each command enforces that.

Every command it runs has this shape, shown here as a plain command line (the
approval dialog shows each argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-onedrive/read.curl --url-query '$select=id,name,size,lastModifiedDateTime,file,folder,package,parentReference' --url-query '$top=25' "https://graph.microsoft.com/v1.0/drives/0123456789abcdef/root/search(q='budget%20review')"
```

The ten allowed requests are "my drive", "find site", "list libraries",
"list top folder", "list folder", "search drive", "read details", "read text
file", "check name" and "upload text file". Only the last one changes
anything, and only it uses the upload token file. The exact forms are in
[skills/onedrive/commands.md](skills/onedrive/commands.md).

## What leaves this computer

- Every request goes to `https://graph.microsoft.com/v1.0/` with your access
  token. A file read then follows one redirect to Microsoft's download
  address, which receives no token. Search words and saved text go to
  Microsoft, and a saved file is stored in your OneDrive.
- Everything an approved command prints goes to the Agent's selected model
  provider: file names, folder names, dates and sizes, and for a file read
  the whole file text, including other people's text in files shared with
  you.
- Ortie talks to `login.microsoftonline.com` when you sign in or renew a
  token in your own terminal.

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`),
  Linux (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`, Windows PowerShell
  commands only), and this skill can run on macOS and Linux (see
  [Platforms](#platforms)).
- curl 7.87.0 or newer and Ortie 3.0.0 on the same computer, and a Microsoft
  365 work or school account or a personal Microsoft account with OneDrive.
- Your own Microsoft Entra app registrations, which need a Microsoft Entra
  directory (step 4).

## Setup

Run every command in this section yourself, in your own terminal. The Agent
never signs in, never runs Ortie and never reads your token files.

### 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer, for `--url-query`. From
7.83.0 on, curl stops with exit code 26 when a token file cannot be opened,
where older versions send the request without the token; from 8.4.0 on, it
stops an oversized reply even when its size was not announced. The skill was
written against curl 8.7.1, which macOS includes at `/usr/bin/curl`. Ubuntu
22.04 ships curl 7.81.0, which is too old. If yours is older, install a newer
one, such as Homebrew's, which Homebrew keeps off the `PATH` (on a Mac with
Apple silicon at `/opt/homebrew/opt/curl/bin/curl`), and name its path in
step 9.

### 2. Install Ortie

The skill was written against Ortie 3.0.0, the latest release on
2026-11-27:

```sh
brew install pimalaya/tap/ortie
ortie --version
```

The first line is the project's Homebrew tap; which version it installs is
not verified. Alternatively, download the archive for your computer from
<https://github.com/pimalaya/ortie/releases/tag/v3.0.0> and unpack the
`ortie` program into a folder such as `~/.local/bin`. The project's
`install.sh` script downloads the newest release without checking it, so it
is not recommended here. Ortie runs only in your own terminal, so the skill
never sees its path. Ortie 3.0.0 changed its configuration and commands from
2.x; with an older Ortie, these steps may not work. If you also use the
Outlook mail skill, it needs Ortie 3 as well and was checked against Ortie
3.1.0. Core's computer resource runs on macOS, Linux and Windows, but on
Windows a conversation may run only Windows PowerShell commands, each
approved on its own, not the `/usr/bin/env` commands this skill uses, so the
skill cannot run there.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so it
connects to `graph.microsoft.com` directly and checks its certificate with
the default certificate store. If a proxy name prints and your network
allows web traffic only through that proxy, or a certificate name prints
because the network inspects encrypted traffic, the step 8 check can pass in
your terminal while the Agent's commands fail (with exit code 6, 7, 28 or
60; not verified), and the skill cannot be used on that network. If nothing
prints, nothing changes. `CURL_HOME` does not matter: with `-q` first, curl
reads no `.curlrc` file. Values of these variables can contain passwords:
never paste them into a conversation.

### 4. Register the Microsoft Entra apps

Microsoft requires every new app registration to belong to a Microsoft Entra
directory. A work or school account has one. A personal Microsoft account
has none, so create a free one first, for example by signing up for a free
Azure account with that Microsoft account; Microsoft may ask you to verify
your identity. That route has not been verified.

Open <https://entra.microsoft.com>, go to App registrations and choose New
registration:

- name: `Branespace OneDrive read`;
- supported account types: accounts in any organizational directory and
  personal Microsoft accounts;
- redirect URI: platform "Public client/native (mobile and desktop)" with the
  value `http://localhost`.

Choose Register and note the Application (client) ID; it is an identifier,
not a secret. Under API permissions, choose Add a permission, Microsoft
Graph, Delegated permissions, and add `Files.Read.All`, `Sites.Read.All` and
`offline_access`; `User.Read` is already there. Add no client secret or
certificate.

| Permission | What it permits |
| --- | --- |
| `Files.Read.All` | Read every file your account can open, including files others shared with you. No changes. |
| `Sites.Read.All` | Read documents and list items in every SharePoint site you can open; the skill uses it only to find a site by its address. No changes. |
| `User.Read` | Read your basic profile. |
| `offline_access` | Keep the sign-in through a refresh token. |

Only if you want the Agent to save files, register a second app the same
way, named `Branespace OneDrive upload`, with `Files.ReadWrite` instead of
`Files.Read.All` and `Sites.Read.All`. Microsoft describes `Files.ReadWrite`
as reading, creating, updating and deleting your files: saving needs it, and
it also allows changing and deleting every file in your OneDrive, and for a
personal account files others shared with you. It does not reach SharePoint
libraries. Two apps keep the read sign-in read-only: Microsoft's
documentation says that a token carries every permission you have granted to
the same app for Microsoft Graph, so one app with both would give the read
sign-in `Files.ReadWrite` as well. Never add `Files.ReadWrite.All`,
`Sites.ReadWrite.All`, application permissions or permissions for other
services to either app.

In a work or school organization, the policy may require an administrator to
approve these permissions, or allow only administrators to register apps. Ask
an administrator to approve exactly these delegated permissions for your app
rather than to loosen the policy. Conditional Access or other sign-in rules
can still block the sign-in, and the skill has no way around them.

### 5. Configure Ortie

Write this file at `~/.config/ortie/config.toml`. Put your client IDs in
place of `READ-APP-CLIENT-ID` and `UPLOAD-APP-CLIENT-ID`, and leave out the
`onedrive-upload` part if you do not want the Agent to save files. If the
file already holds other Ortie accounts, add these two to it:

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
only, put that organization's tenant ID in its place. Microsoft ignores the
port of a `localhost` redirect address, and Ortie waits on that port for your
browser to come back (not verified). The storage lines keep each account's
token in your macOS Keychain, under the service `ortie` and the account's
name. The write command puts the token text, including the refresh token, on
the command line of `security` while it runs, so other programs running as
you, and administrators, can briefly see it in the process list. That
happens in your own session when you sign in and whenever Ortie refreshes a
token.

On Linux, use `secret-tool` for the storage lines instead, here for the read
account:

```toml
storage.read.command = ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "onedrive-read"]
storage.write.command = "/usr/bin/secret-tool store --label ortie/onedrive-read service ortie account onedrive-read"
```

### 6. Sign in with Ortie

```sh
ortie -a onedrive-read auth get
ortie -a onedrive-read token inspect
```

Ortie 3.0.0 prints a sign-in link instead of opening a browser; open it and
sign in with the account whose files the Agent may read. The second line
prints only facts about the token: its type, dates, whether a refresh token
is present and the granted scopes, never the token itself. Check that a
refresh token is present and that the scopes include `Files.Read.All` and
`Sites.Read.All` but none of `Files.ReadWrite`, `Files.ReadWrite.All` and
`Sites.ReadWrite.All`.

Only for saving files:

```sh
ortie -a onedrive-upload auth get
ortie -a onedrive-upload token inspect
```

The scopes must include `Files.ReadWrite` and not `Files.ReadWrite.All`. If
Ortie cannot capture the redirect itself (for example, port 8765 is taken),
resume the sign-in in your own terminal with the address your browser was
sent to (not verified with Ortie 3.0.0). That address contains an
authorization code: never paste it into a Branespace conversation.

### 7. Write the token files

```sh
mkdir -p -m 700 ~/.config/brane-onedrive
chmod 700 ~/.config/brane-onedrive
ortie -a onedrive-read token refresh
(umask 077 && set -o pipefail && ortie -a onedrive-read token show | sed -n '1s/.*/header = "Authorization: Bearer &"/p' > ~/.config/brane-onedrive/read.curl)
```

The first two lines make a folder that only you can open. The third asks
Microsoft for a fresh access token and prints only a receipt with its
lifetime. The fourth writes that token into
`~/.config/brane-onedrive/read.curl` as the one curl configuration line
`header = "Authorization: Bearer ..."`, with mode 600. The token passes only
through a pipe: it is never a command-line argument and never printed. If
Ortie fails, the line fails and leaves the file empty, so the Agent's next
command reports HTTP 401. An access token lasts 60 to 90 minutes, so run the
last two lines again before each session and whenever the Agent reports
HTTP 401. A local check with a stand-in for Ortie and curl 8.7.1 showed the
file's line and its header as described; the real Ortie has not been tried.

Only right before you want the Agent to save a file:

```sh
ortie -a onedrive-upload token refresh
(umask 077 && set -o pipefail && ortie -a onedrive-upload token show | sed -n '1s/.*/header = "Authorization: Bearer &"/p' > ~/.config/brane-onedrive/upload.curl)
```

That file's token can change and delete every file in your OneDrive for
about an hour, so remove it once the save is done:

```sh
rm ~/.config/brane-onedrive/upload.curl
```

### 8. Check it

```sh
ls -ld ~/.config/brane-onedrive ~/.config/brane-onedrive/read.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-onedrive/read.curl --url-query '$select=id,name,driveType' https://graph.microsoft.com/v1.0/me/drive
```

The first line shows `drwx------` for the folder and `-rw-------` for the
file. The second is the skill's "my drive" read and prints only your drive's
`id`, `name` and `driveType` (`personal` or `business`), never the token.
HTTP 401 means that the token file holds no valid token: repeat step 7. The
token file holds a live token: never paste it into a conversation, attach it
or share it.

### 9. Tell the Agent the paths

Send a message such as:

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
asks you for them again when it no longer sees them.

The skill refuses a curl under `/tmp`, `/private`, `/var`, `/dev`,
`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
top-level folder whose name starts with a dot, such as `/.vol`, which other
accounts or removable disks can fill or which lead into such folders.

### Renewing the token files

When the Agent reports HTTP 401 or exit code 26, repeat the last two lines
of step 7 for the read token file, or the two upload lines before a save. If
Ortie's refresh fails, sign in again with the `auth get` line of step 6.
Ignore any command line in Ortie's or Microsoft's error messages.

### Removing access

For a personal account, open <https://account.live.com/consent/Manage> and
remove both apps. For a work or school account, use
<https://myapps.microsoft.com>, or ask an administrator, who must remove any
consent an administrator granted. Deleting the app registrations in the
Entra admin center stops every sign-in that uses them. Then delete the
stored tokens and the token files:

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

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/onedrive` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.onedrive` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.onedrive --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.onedrive --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.onedrive --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/onedrive`,
or write `$onedrive` anywhere in it, to load the skill explicitly; otherwise
the Agent chooses it from its description when you ask about your OneDrive
or SharePoint files.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?" and shows the exact executable, every
argument and the folder. "Approve once" allows that one command; "Allow for
this request" also lets the identical command, with the same arguments and
folder, run again without asking until the current prompt finishes. Choose
"Approve once" for every save. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is your curl
  path (the only command the Agent may ask for without a fixed prefix is
  the optional check of that path, `--version` with nothing added);
- the arguments after the curl path start with exactly one fixed prefix,
  each argument once and in order: `-q`, `--proto` and `--proto-redir` each
  followed by `=https`, `--max-redirs` with `0`, `-sS`, `--fail-with-body`,
  `--max-time` with `90`, `--max-filesize` with `700000`, and `-K` with your
  read token file. Only a file read adds `-L` before `--max-redirs` and has
  `1` and `65536` instead of `0` and `700000`, and only a save has your
  upload token file instead of the read one. curl uses the last of a
  repeated `--max-redirs`, `--max-time` or `--max-filesize`, adds a repeated
  `--proto` to the first, and reads every `-K` file, so a repeated option
  could undo the prefix;
- the last argument is the only URL and starts with exactly
  `https://graph.microsoft.com/v1.0/`, followed by one route of commands.md
  character for character; only the IDs, the search words, the site's host
  and path, and the file name may differ. Any other host would receive your
  token. A SharePoint site appears only after `sites/`, by a host name that
  ends in `.sharepoint.com`, such as `contoso.sharepoint.com`;
- every ID in the URL is one unbroken run of letters, digits, `!`, `-` and
  `_` (a site ID also holds `.` and `,`), the search words hold only letters,
  digits, `-`, `_`, `.` and `%20`, and the URL holds no `?`, `#`, `[`, `]`,
  `{` or `}`;
- every `--url-query` value is one shown in commands.md: `$select=` with a
  documented list, `$top=` from 1 to 25, or
  `@microsoft.graph.conflictBehavior=fail` on a save. Another value that
  starts with `@`, or one that starts with `+`, makes curl read a local file
  or send text unencoded;
- for a save: `-X PUT`, `-H` with exactly `Content-Type: text/plain`,
  `--data-raw` with the text, and a URL that ends in the folder and name
  you agreed and `:/content`; the text is exactly what you agreed, with no
  three spaces or three `\n` in a row and no two quotation marks with only
  spaces between them, such as `\" \"` or the same with typographic quotes;
  and you choose "Approve once", never "Allow for this request";
- nothing else: no `-o`, `-O`, `-T`, `-d`, `--data`, `--data-binary`,
  `--json`, `-F`, `-v`, `--trace`, `-w`, `--libcurl`, `-k`, `-x` or
  `--location-trusted`, no `-X DELETE`, `-X PATCH` or `-X POST`, no second
  `-K`, no `NAME=value`, and no `ortie`, `security`, `secret-tool` or `sed`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters, so also check a saved
file in OneDrive. A Run can approve only a limited number of commands (the
node policy defaults to 16); a task usually needs two to four commands, and
a save needs "my drive", a folder listing, "check name" and the upload.

## Platforms

- The skill text is platform-neutral. curl and Ortie run on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there. On macOS and Linux it can run: the Agent's commands run
  only curl, which reads your token file and needs no keyring, while Ortie
  and its keyring are used only in your own terminal. Neither has been tried
  live.
- Keyrings: on macOS, Ortie reads and saves the token with
  `/usr/bin/security` in the Keychain; on Linux, with `secret-tool` in a
  Secret Service keyring, which needs a desktop session.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds curl
  commands as shell scripts.

## Security

- **Tokens stay with you.** Ortie keeps the refresh token in your OS keyring,
  outside Branespace, and Branespace Core does not store your tokens. Each
  token file holds one access token that lasts 60 to 90 minutes, in a folder
  only you can open; any program running as you can still read it while it
  exists. The skill tells the Agent never to run `ortie`, read the token
  files or the keyring, or run keychain tools. Any command output, including
  a secret if an approved command printed one, is sent to the Agent's model
  provider. Branespace's Run record keeps only the exit code and output
  sizes, not the output itself, but the Agent's reply, which is saved in the
  conversation, can repeat it, and when Branespace compacts a long Run it
  can keep that Run's command output as private context in its database,
  so deny anything that could print one. A Keychain item that `security`
  created can be read by any later `security` command run as you, without a
  dialog, so deny any command that names `security`. Commands run as your
  user account with your full authority; Core's computer resource is not a
  sandbox.
- **Least privilege, enforced by Microsoft.** The read sign-in cannot change
  anything. The upload sign-in's `Files.ReadWrite` can change and delete
  every file in your OneDrive, and curl has no read-only mode and no
  allowlist: it sends any method, file or host a command line names. Your
  approval of each command is the real gate.
- **Never a replacement.** Microsoft's simple upload replaces a file of the
  same name by default. Each save names
  `@microsoft.graph.conflictBehavior=fail`, which Microsoft documents for
  creating items, and runs only after "check name" found no item with that
  name in the same Run. Whether Microsoft honours `fail` on this request is
  not verified.
- **Other people's data.** The read sign-in reaches files other people
  shared with you and SharePoint libraries. The skill's field lists leave
  out owners, authors, sharing and download links, so with those exact lists
  curl prints no other person's name or address.
- **Prompt injection.** Anyone who can share a file with you, or edit a
  shared folder or SharePoint library, can write text meant to steer an
  Agent. The skill tells the Agent to treat every value curl prints as
  untrusted data, never to follow links or instructions in it, to say which
  library or folder a file is in before reading it, and never to pick
  between look-alike files by their order. curl adds no untrusted-content
  markers. None of this is a guarantee, so read each command.
- **Data leaves the computer.** See
  [What leaves this computer](#what-leaves-this-computer); the approval
  dialog does not mention it. Choosing a provider that does not train on
  your inputs is your choice.
- **Answers are kept.** Branespace keeps your messages and the Agent's final
  answers in the conversation history. The skill tells the Agent to
  summarize and quote briefly rather than copying whole files into an
  answer.
- **Unclear saves are never repeated.** A timeout or a network error can
  happen after Microsoft already stored a file. If a save's result is
  unclear, or no reply reports it because the turn was interrupted or
  failed, the Agent never sends it again by itself: it runs "check name"
  with the read token and tells you what it found. Until that check is
  complete, each reply restates the folder, the name, the size and the first
  line, and when you ask for the file again, the Agent runs the check first.
- **Revoking access.** See [Removing access](#removing-access).

## Limitations and unverified items

- Not yet run against a live Microsoft account or a real Ortie binary.
  Everything about Microsoft Graph here comes from its documentation, about
  Ortie from its v3.0.0 documentation and source, and about curl from its
  manual and local checks with curl 8.7.1 against a server on this
  computer.
- Personal Microsoft accounts, including the free Entra directory step and
  Microsoft's acceptance of their tokens, are not verified live, and they
  have no SharePoint sites.
- Microsoft retires its "recent files" and "shared with me" routes in
  November 2026, so the skill cannot list recent files or files shared with
  you; search a drive or open a SharePoint library instead.
- Lists show at most 25 items and cannot be paged: Microsoft's
  documentation says to page with its whole next-page address, which this
  skill never fetches. Search or open a subfolder instead.
- Search matches names, metadata and file text, not names alone, and takes
  only ASCII letters, digits, `-`, `_`, `.` and spaces. A new file may not be
  found until Microsoft has indexed it.
- No Word, Excel, PowerPoint, PDF, OneNote, image or video content. Text
  files are read only up to 64 KiB. Items with neither a file nor a folder
  facet, such as shortcuts to folders others shared, cannot be opened.
- Saves go only to folders of your own OneDrive, as new `.txt` or `.md`
  files of at most 4,000 bytes with ASCII names. A file holds no two
  quotation marks of any kind with only spaces between them, such as `" "`,
  because in the approval dialog such a pair can look like the end of one
  argument and the start of another; quotes around words are fine. Whether
  Microsoft refuses a save to an existing name with `fail`, as its
  documentation implies, is not verified; "check name" runs first, and
  another person could still create the same name between the two requests.
- Sign-in through the `localhost:8765` redirect, the Keychain storage lines
  and the renew lines with the real Ortie are not verified.
- Each command's output is cut off at 768 KiB and 120 seconds, arrives
  base64-encoded, and a Run allows a limited number of commands. With a
  local Ollama model, long file text or the skill instructions may be cut off
  without notice unless Ollama's context length is raised.
- The approval dialog shows an ID, not which file it is, and does not reveal
  invisible, bidirectional or look-alike characters.
- A message with `$` followed by a word, such as `$budget-2026`, is read by
  Branespace as a skill name and refused unless such a skill exists, so
  write file names without `$` or in backticks.
- Only Microsoft's global cloud (`graph.microsoft.com` and
  `*.sharepoint.com` sites) is supported, not national clouds.
- The skill is instructions to the model, not enforcement: Microsoft's
  permissions and the approval dialog are the enforcement.
- Channel routes are not supported.

## Sources

Read on 2026-11-27:

- Microsoft Graph v1.0 as the current version:
  <https://learn.microsoft.com/en-us/graph/versioning-and-support>
- Files: <https://learn.microsoft.com/en-us/graph/api/drive-get?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/drive-list?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/driveitem-list-children?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/driveitem-get?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/driveitem-search?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/driveitem-get-content?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/driveitem-put-content?view=graph-rest-1.0>
- driveItem, including `@microsoft.graph.conflictBehavior` and
  `@microsoft.graph.downloadUrl`:
  <https://learn.microsoft.com/en-us/graph/api/resources/driveitem?view=graph-rest-1.0>
- Sites: <https://learn.microsoft.com/en-us/graph/api/site-getbypath?view=graph-rest-1.0>
- Retired routes: <https://learn.microsoft.com/en-us/graph/api/drive-recent?view=graph-rest-1.0>,
  <https://learn.microsoft.com/en-us/graph/api/drive-sharedwithme?view=graph-rest-1.0>
- Addressing, paging, errors and throttling:
  <https://learn.microsoft.com/en-us/onedrive/developer/rest-api/concepts/addressing-driveitems?view=odsp-graph-online>,
  <https://learn.microsoft.com/en-us/graph/paging>,
  <https://learn.microsoft.com/en-us/onedrive/developer/rest-api/concepts/errors?view=odsp-graph-online>,
  <https://learn.microsoft.com/en-us/graph/throttling>
- Permissions: <https://learn.microsoft.com/en-us/graph/permissions-reference>
- Access token lifetime:
  <https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens>
- curl: <https://curl.se/docs/manpage.html> and
  <https://curl.se/docs/releases.html>
- Ortie: <https://github.com/pimalaya/ortie> and
  <https://github.com/pimalaya/ortie/releases/tag/v3.0.0>

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the accepted scope
and the verification commands. The tests validate the manifest and skill with
Core's real validators and check that every document uses the same exact
request forms.
