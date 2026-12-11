# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or 403 or exit code 26, walk them through the relevant steps and let
them do everything themselves. The plugin's README has the same steps.

The skill uses the Notion API at `https://api.notion.com/v1/` with the token
of a Notion internal connection only: personal access tokens and public
connections are not supported. Menu names in Notion and its Developer portal
come from Notion's documentation and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
and like every curl from 7.83.0 on it stops with exit code 26 when the `-K`
file cannot be opened, where curl 7.82.0 carries on and sends the request
without the token, with no warning under the skill's `-sS`. curl 8.4.0 or
newer stops oversized responses more reliably; the skill was written against
curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux distributions ship
different versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the
skill has no other form for it. Core's computer resource runs on macOS, Linux
and Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this skill
uses, so the skill cannot run there.

## 2. Create an internal connection

Only a Workspace Owner can create an internal connection. In Notion's
Developer portal, under Build, Internal connections, the Workspace Owner
chooses Create a new connection, names it, for example `Branespace`, and
picks the workspace. On the connection's Configuration tab, the owner:

- turns on Read content;
- turns on Insert content only if the Agent should append notes and create
  child pages; without it the connection only reads and Notion refuses
  every insert, which is the safer choice;
- leaves Update content off, so that Notion refuses every edit, move or
  trash of existing content;
- leaves Read comments and Insert comments off, and sets user information to
  No user information;
- copies the token, which starts with `ntn_` (older tokens start with
  `secret_`), for step 5, and never pastes it into a conversation.

Where exactly the portal shows the capability settings is not verified.

A personal access token is no substitute: it acts as the user who made it,
with read, create and update rights on everything that user can reach, and
it cannot be limited to reading. The skill stops when the check in step 6
shows a person instead of a bot.

## 3. Share one page with it

A new connection can see no page. The user shares one dedicated page with
it, for example a page named `Branespace` that holds the pages the Agent may
read: in Notion, through the page's `...` menu, Connections, Add connection
and the connection's name, or in the Developer portal, on the connection's
Content access tab, with Edit access. Sharing a page also shares all its
child pages, so the user shares as little as possible and never the whole
workspace. A database whose relations point to other data sources needs
those shared too, or the relation properties are left out. Newly shared
pages can take a while to appear in search.

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.notion.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 6
check can pass in this terminal while the Agent's commands fail (with exit
code 6, 7, 28 or 60; not verified), and the skill cannot be used on that
network. If nothing prints, nothing changes. `CURL_HOME` does not matter:
with `-q` first, curl reads no `.curlrc` file. Values of these variables can
contain passwords: the user never pastes them into a conversation.

## 5. Save the token in a curl configuration file

```sh
(
set +x +a; unset NT_TOKEN
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-notion
chmod 700 ~/.config/brane-notion
umask 077
NT_TOKEN=; while [ -z "$NT_TOKEN" ]; do printf 'Notion token (hidden), then Return: '; read -rs NT_TOKEN || { NT_TOKEN=; break; }; printf '\n'; case "$NT_TOKEN" in *[[:space:][:cntrl:]\'\"\(\)\;\$\|\&\<\>\\\`]*) NT_TOKEN= ;; ????????????????*) ;; *) NT_TOKEN= ;; esac; done
trap - TSTP
[ -n "$NT_TOKEN" ] || printf '\nNothing was saved.\n'
[ -z "$NT_TOKEN" ] || { command rm -f ~/.config/brane-notion/notion.curl && printf 'header = "Authorization: Bearer %s"\n' "$NT_TOKEN" >| ~/.config/brane-notion/notion.curl && chmod 600 ~/.config/brane-notion/notion.curl; }
)
```

The block is for bash and zsh: in ksh, `read -rs` would show the token and
save it in the shell history. The user pastes the whole block and presses
Return. When it asks for the token, the user pastes the token and presses
Return; nothing is shown. The user never pastes the token before the block
asks for it. At the prompt, Control-Z does nothing, and Control-C cancels
without saving anything. If the block prints "Nothing was saved.", it has
ended without a token, as after Control-D or once a bash that sets `TMOUT` has
waited that many seconds. The user runs it again before pasting the token. If
bash's `TMOUT` ended the wait after the user had pasted the token but before
they pressed Return, the token is now on the shell's command line, shown: the
user presses Control-C, not Return, to drop it (Control-U would keep it in the
shell's kill ring, from which Control-Y brings it back), then pastes the block
again. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the token even in a shell that runs pasted lines one at
  a time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the token, and the token pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also make
  the block a subshell, so the token and `umask 077` end with it, even when
  Control-C stops it;
- in the first line, `set +x +a` keeps a shell that traces its commands from
  showing the token and one that exports every variable from handing it to
  `rm` and `chmod`, and `unset` drops any variable of the same name, for this
  block only;
- the second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns
  off job control in the block and makes it ignore Control-Z: stopped at the
  prompt and resumed with `fg`, it would show the token as it is pasted (with
  job control on, as zsh leaves it in the block when its `POSIX_JOBS` option
  is set, zsh would refuse that trap and end the block before it asks; and in
  macOS's bash 3.2 the trap has no effect once the user's shell has run any
  `trap` naming TSTP, a known limit: there Control-Z still stops the block,
  and after `fg` the token shows as it is pasted); `trap - DEBUG` drops a
  DEBUG trap that the block would inherit from a bash with `functrace` or
  `extdebug` (bash-preexec can set them), which in bash 5.1 and 5.2 gives the
  terminal back to the user's shell after `mkdir` and `chmod`, so the block
  would still ask but stop in `read -rs`, and the token pasted would go to the
  user's shell; `ulimit -c 0` turns off core files for the block and the
  commands it runs: with them on in the user's shell, Control-\ while the
  block runs a command after the read would leave a core file holding the
  token;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm. It also asks again after anything that cannot be the token, such as
  `fg` typed after Control-Z or a line of the block pasted a second time,
  which would otherwise be saved, and the token pasted next would run as a
  command, shown on the screen and kept in the shell history; Control-D on an
  empty line ends it without a token;
- `umask 077` makes the file that the block writes readable only by the user;
- `read -rs` reads the token without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` in the loop refuses a value with a space, a tab, a quote, a
  parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a backslash or a backtick,
  characters of shell commands that would also break the header line, or with
  fewer than 16 characters, and the loop asks again; the token's format is not
  checked (that every Notion token passes this check is not verified);
- the `case` also refuses a value with a control character, such as the Escape
  that an arrow key sends at the hidden prompt;
- `trap - TSTP` after the loop lets Control-Z stop the block again once the
  token is read: under that trap, zsh would hang after Control-Z while the
  block runs a command such as `rm` (even without that trap, zsh 5.9 now and
  then hangs after such a Control-Z and `fg`, through a race in zsh itself
  that a plain subshell shows too, and Control-C ends it; after `bg` instead
  of `fg`, the block can spin in the background until `kill` with its job
  number, such as `kill %1`, ends it);
- when the loop ends without a token, the line after `trap - TSTP` says
  "Nothing was saved.": after a block that ended without a word, the user
  might paste the token at the shell's prompt, where it would run as a
  command, shown on the screen and kept in the shell history;
- `printf` is built into the shell (zsh and bash), so the token is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer ntn_..."`,
  which curl reads with `-K`, and no `Notion-Version` line, because the
  Agent's commands send the version themselves;
- nothing is written without a token, so Control-D at the prompt leaves an old
  file as it was, and the block ends with status 0, which keeps a shell with
  `errexit` on open; `command rm -f` first removes an old file, or a symbolic
  link in its place (such as one into a synced folder of dotfiles), so the
  token is never written through that link (`command` skips an alias or a
  function named `rm`); `>|` writes the new file even when the shell's
  `noclobber` option is set, and `chmod 600` keeps it readable only by the
  user. If removing or writing the file fails, an error message shows why, and
  no token is saved.

The token goes nowhere else: not into an environment variable for
Branespace (such as `NOTION_API_KEY`), a URL, a command line, a prompt or a
conversation. To replace the token later, the user runs the same lines
again.

## 6. Check it

```sh
ls -ld ~/.config/brane-notion ~/.config/brane-notion/notion.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-notion/notion.curl -H 'Notion-Version: 2026-03-11' https://api.notion.com/v1/users/me
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints only the connection's identity, never the token: a JSON object with
`"type":"bot"`, a `bot.owner` with `"type":"workspace"`, and the
`workspace_name` the user expects. A reply with `"type":"person"` means
that the token is a personal access token: the user deletes the file and
starts again with step 2. An error ending in `401` means that the token is
wrong or the file has no token line: the user writes it again (step 5). The
quotes around `=https` are needed because zsh, the default shell on macOS,
reads a word that starts with `=` as a command lookup, and the quotes around
`Notion-Version: 2026-03-11` keep it one argument. The file holds a live
token, so it is never pasted into a conversation.

## 7. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
Notion setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-notion/notion.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-notion/notion.curl` on macOS, or
  `/home/NAME/.config/brane-notion/notion.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no token, only the two paths. The Agent restates them in
its replies, so that later turns of a long conversation still have them, and
asks for this message again when it no longer sees them.

## 8. First live use

The first time, the user asks the Agent for small steps and compares each
with what Notion shows:

1. a whoami check, which must name the connection's bot and workspace;
2. a search for the dedicated page by its title;
3. a read of that page as Markdown;
4. a read of a small test database below it, of one of its data sources,
   and a query of its rows;
5. with Insert content on, a note appended to a disposable page below the
   dedicated page, after checking the review and the approval dialog;
6. separately, a child page created under that disposable page, and then a
   check of both inserts by reading, which must find each marker once.

The user never uses an important page for a test, and keeps the token out
of any report.

## Replacing the token

If the token may have leaked, or to rotate it, the Workspace Owner refreshes
it on the connection's Configuration tab, and the user runs the step 5 lines
again with the new token. Whether the old token stops working at once is
not verified.

## Removing access

- To stop the Agent reading a page and its child pages, the user removes
  the connection from that page, through the page's `...` menu and
  Connections.
- To end all access, the Workspace Owner deletes the connection in the
  Developer portal, or disconnects it under Settings, Connections (the
  exact menu items are not verified). Requests with the token then fail,
  most likely with HTTP 401 (not verified).
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-notion/notion.curl
  ```
