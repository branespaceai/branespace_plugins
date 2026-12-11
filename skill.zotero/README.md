# Zotero skill

This plugin is a Branespace Agent skill that lets an Agent search and cite
your Zotero library. The skill teaches the Agent to run curl, the
command-line HTTP tool that macOS includes and Linux distributions offer, as
ordinary computer commands that you approve one at a time.

It lists your group libraries, searches items by title, creator and year or
in every field, reads one item, lists collections, subcollections and a
collection's items, and formats citations or a bibliography in a citation
style you name, or exports items as BibTeX, BibLaTeX, RIS or CSL JSON. Every
command only reads: none adds, changes or deletes anything in your library.

You choose one route or both:

- **Local route**: the Agent asks the Zotero desktop app on your computer,
  through its local API at `http://127.0.0.1:23119/api/`, which you turn on
  in Zotero's settings. No key is needed, and nothing goes over the network
  but a citation style that Zotero lacks, which it downloads from zotero.org.
- **Web route**: the Agent asks the Zotero Web API at
  `https://api.zotero.org/`, with a read-only API key that you create and
  save in a curl configuration file in your own terminal. Branespace Core
  does not store the key.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1, Zotero's Web API
documentation and the source of the Zotero app's local API as read on
2026-12-06. It has not been run against the Zotero app or a live Zotero
account: no Zotero library, account or key was used to build it, and its
tests use synthetic requests and documented responses, never a reply from
Zotero. See [Limits](#limits-and-unverified-items).

## What leaves your computer

- **Local route**: each request goes to the program that listens on
  `127.0.0.1` port 23119, normally the Zotero app, and not over the network.
  Turning on Zotero's local API lets every program on your computer read your
  whole library without a password, and when Zotero is not running, any
  program on the computer can listen on that port in its place (one that took
  the port before Zotero started keeps it while Zotero runs), see what the
  Agent asks for (search words, item and collection keys, style names and
  export formats) and answer anything. One exception sends something out: a
  citation or bibliography in a style that Zotero has not installed makes
  Zotero download that style from zotero.org, with your computer's IP address,
  and install it.
- **Web route**: each request goes over HTTPS to Zotero's servers at
  `api.zotero.org`, run by the Corporation for Digital Scholarship, with your
  key, your user or group ID, the search words, item and collection keys, the
  style, the locale, the export format and curl's version. Zotero logs
  requests with your IP address and keeps the logs for up to one year, and
  stores its server data in the United States.
- **Both routes**: everything an approved command prints, such as titles,
  creators, abstracts and, in a BibTeX or RIS export, notes, goes to the
  Agent's selected model provider. On the local route, an export can also
  carry the first line of each note in CSL JSON and the attachments' file
  paths on your computer in BibTeX or BibLaTeX. The approval dialog does not
  mention this.

## Zotero's terms and your data

The web route uses Zotero's servers, which the Corporation for Digital
Scholarship (CDS) runs under Zotero's
[Terms of Service](https://www.zotero.org/support/terms/terms_of_service)
(effective October 7, 2014; the page was last updated on 2026-06-13 and read
on 2026-12-06). Section 2 gives CDS and its service providers a license to
store, process and retransmit what you submit. Section 6(h) forbids using a
"robot" or any other program to access, acquire or copy the Services, while
Zotero's API documentation asks third-party services to have their users
create dedicated keys, as this setup does. How the two fit for an Agent that
reads your library with your own key has had no legal review, and this is
not legal advice; decide for yourself before you use the web route. Zotero's
[Privacy Policy](https://www.zotero.org/support/privacy) (last updated
2026-11-05) describes the request logs above and that syncing is optional;
the Web API serves only what you sync.

The local route uses the Zotero app on your computer, open-source software
mostly under the GNU Affero General Public License, and sends nothing to
Zotero's servers apart from the style download above.

## What the Agent can do

| Command | Local route | Web route |
| --- | --- | --- |
| List your group libraries, up to 100 | yes | yes |
| Search a library's items, 25 at a time, by title, creator and year, or in every field | yes | yes |
| Read one item's metadata | yes | yes |
| List top-level collections or a collection's subcollections, 100 at a time | yes | yes |
| List a collection's items, 25 at a time | yes | yes |
| Format citations for up to 25 items in a style you name | yes, may install the style | yes |
| Format a bibliography for up to 25 items | yes, may install the style | yes |
| Export up to 25 items as BibTeX, BibLaTeX, RIS or CSL JSON | yes | yes |

The nine commands, CURL, CONFIG and the other placeholders are in
`skills/zotero/commands.md`: GROUPS, SEARCH, ITEM, COLLECTIONS,
SUBCOLLECTIONS, COLLECTION_ITEMS, CITE, BIB and EXPORT, each in a local and
a web form. Searches and collection lists leave out child items and
standalone notes. Zotero's BibTeX and RIS exports include child notes by
default, and on the local route an export can also carry the first line of
each note in CSL JSON and the attachments' file paths in BibTeX or BibLaTeX,
so the skill tells the Agent to say so before such an export.

The skill has no command that adds, changes, moves, tags or deletes
anything, opens attachments or files, reads full text, the trash, saved
searches, tags, settings or API keys, or syncs. It does not ask Zotero 10's
local API for write access. Do those in Zotero yourself.

## Requirements

- A Branespace Agent Profile with a computer resource on macOS or Linux.
- curl 7.76.0 or newer for the local route and 7.83.0 or newer for the web
  route (8.4.0 or newer recommended).
- For the local route: Zotero 7.0 or newer, running, with its local API
  turned on (setup step 2).
- For the web route: a zotero.org account whose library you sync, and a
  read-only API key in a key file (setup steps 3 to 6).

## Setup

Do every step in your own terminal and in Zotero. The skill tells the Agent
never to run these commands and never to read the key file. The same steps,
for the Agent's use, are in `skills/zotero/setup.md`. Steps 2 and 8 serve the
local route; steps 3 to 6 serve the web route.

### 1. Check curl

```sh
curl --version
command -v curl
ls -lL "$(command -v curl)"
```

The commands need curl 7.76.0 or newer, for `--fail-with-body`, and the web
route needs 7.83.0 or newer: only 7.83.0 stops with exit code 26 when the
`-K` file is missing, and an older curl sends the request without the key.
curl 8.4.0 or newer stops oversized responses more reliably; the skill was
written against curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux
distributions ship different versions: Ubuntu 22.04 ships curl 7.81.0, which
serves the local route but is too old for the web route. Core's computer
resource runs on macOS, Linux and Windows, but on Windows a conversation may
run only Windows PowerShell commands, each approved on its own, not the
`/usr/bin/env` commands this skill uses, so the skill cannot run there.

The `ls -lL` line follows symbolic links and shows the file that the path
finally leads to. Its owner, the third column, must be `root` or you, and only
the owner may change it: the first column holds a `w` at most in the owner's
three letters, as in `-rwxr-xr-x` or `-r-xr-xr-x`. The skill tells the Agent
to refuse some shared folders in curl's path by their names only, so this line
is what shows that no other account can change the program that reads the key
file.

### 2. Turn on Zotero's local API

For the local route only. The local API arrived in Zotero 7.0 (August 9,
2024); Zotero 10.0.10 (December 4, 2026) is the latest release. In Zotero,
open Settings (on macOS under the Zotero menu, on Linux under Edit), then
Advanced, and turn on "Allow other applications on this computer to
communicate with Zotero". It is off by default, and Zotero answers only while
it is running. Before you turn it on, know what it does:

- every program on your computer, yours and those of other accounts, can
  then read your whole library through the local API without any password:
  items, notes, tags, collections and where the attachment files are on
  disk. Zotero's documentation warns that local programs can read the
  library;
- in Zotero 10 a program can also ask for permission to change your library;
  Zotero then shows a dialog with "Allow", "Always Allow" and "Deny". No form
  of this skill asks for it, so choose Deny for any such dialog that you did
  not start yourself; "Clear Write Authorizations" in the same Advanced
  settings withdraws remembered permissions;
- Zotero listens on `127.0.0.1` only, so other computers cannot reach it, as
  long as you do not forward the port;
- when Zotero is not running, any program on your computer can listen on port
  23119 in its place, and one that took the port before Zotero started keeps
  it while Zotero runs: it then sees what the skill asks for and can answer
  anything, which the skill tells the Agent to treat as untrusted text.

Turn the setting off again when you are not using the skill. The skill works
only with port 23119, Zotero's default; if you changed
`extensions.zotero.httpServer.port` in Zotero's advanced configuration, the
local route cannot be used. With Zotero running, check it:

```sh
curl -q --proto '=http' --proto-redir '=http' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 'http://127.0.0.1:23119/api/users/0/groups?v=3&format=json&limit=100'
```

This prints your group libraries as JSON, or `[]` when there are none, and
changes nothing. An error ending in `403` with `Local API is not enabled`
means that the setting is off; exit code 7, `Failed to connect`, means that
Zotero is not running. The quotes around `=http` are needed because zsh, the
default shell on macOS, reads a word that starts with `=` as a command
lookup, and the quotes around the address keep zsh from reading `?` as a
file pattern.

### 3. Create a read-only API key

For the web route only. The Web API serves only what the Zotero app has
synced to zotero.org, so turn on syncing in Zotero first if you want the web
route. Signed in at zotero.org, open the API keys page,
`https://www.zotero.org/settings/keys`, choose to create a new private key,
and:

- name it, for example, `Branespace (read-only)`, a key for this use only,
  as Zotero's documentation asks of third-party services;
- under your personal library, keep "Allow library access" on, and turn
  "Allow notes access" and "Allow write access" off;
- under "Default Group Permissions", choose None, or Read Only if the Agent
  should read group libraries too, never Read/Write;
- save the key, copy it and never paste it into a conversation.

The same page shows your user ID for API calls, a number, which you need in
step 7; it is not your username. A key with write access could change and
delete everything in your library, and notes access would let the Agent
read your notes; this skill needs neither.

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

For the web route only. This prints only the names of proxy and certificate
variables that curl would use in your terminal. Branespace runs curl without
them, so the Agent's commands connect to Zotero directly and check its
certificate with curl's default certificate store. If a proxy name prints and
your network allows web traffic only through that proxy, or a certificate
name prints because the network inspects encrypted traffic, the step 6 check
can pass in your terminal while the Agent's commands fail (with exit code 6,
7, 28 or 60; not verified), and the web route cannot be used on that network.
If nothing prints, nothing changes. `CURL_HOME` does not matter: with `-q`
first, curl reads no `.curlrc` file. Values of these variables can contain
passwords: never paste them into a conversation.

### 5. Save the key in a curl configuration file

```sh
(
set +x +a; unset ZOTERO_KEY ZOTERO_FILE
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-zotero
chmod 700 ~/.config/brane-zotero
umask 077
ZOTERO_KEY= ZOTERO_FILE=
while [ -z "$ZOTERO_KEY" ]; do
  printf 'Zotero API key (hidden), then Return: '
  read -rs ZOTERO_KEY || { ZOTERO_KEY=; break; }
  printf '\n'
  case "$ZOTERO_KEY" in *[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*) ZOTERO_KEY= ;; esac
  [ ${#ZOTERO_KEY} -eq 24 ] || ZOTERO_KEY=
done
trap - TSTP
[ -n "$ZOTERO_KEY" ] && ZOTERO_FILE=zotero.curl
[ -n "$ZOTERO_FILE" ] && command rm -f ~/.config/brane-zotero/"$ZOTERO_FILE" && printf 'header = "Zotero-API-Key: %s"\n' "$ZOTERO_KEY" >| ~/.config/brane-zotero/"$ZOTERO_FILE" && chmod 600 ~/.config/brane-zotero/"$ZOTERO_FILE" || ZOTERO_FILE=
printf 'Zotero key file: %s\n' "${ZOTERO_FILE:-none; nothing was saved}"
)
```

For the web route only. The block is for bash or zsh: in ksh93, for one,
`read -s` does not hide the key: the terminal shows it, and it is saved to the
shell history, so in another shell start bash or zsh first. Paste the whole
block and press Return. When it asks for the key, with
`Zotero API key (hidden), then Return:`, paste
the key and press Return; nothing is shown while you do. Never paste the key
before the block asks for it. Control-Z does nothing at the prompt; Control-C
cancels the block, and nothing is saved. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so no
  line of the block is taken as the key. They also run the block in a
  subshell, so the key and `umask 077` end with it, even if you press
  Control-C at the prompt;
- some shells, such as macOS's bash 3.2, run a pasted block at once, and
  others, such as zsh with bracketed paste, wait for Return. The `while` loop
  therefore asks for the key with a visible prompt and asks again after an
  empty line: the Return after the paste is never taken as the key, and the
  key is never pasted at your shell's own prompt, where the shell would show
  it and keep it in its history. Control-D ends the loop and drops what you
  pasted, so nothing is saved and an old key file stays as it was. When bash's
  `TMOUT`, which some servers set, ends the wait for the key, the loop ends
  the same way, and the block says that nothing was saved: paste the block
  again before the key, which would otherwise go to your shell, shown and kept
  in its history. If bash's `TMOUT` ended the wait after you had pasted the
  key but before you pressed Return, the key is now on your shell's command
  line, shown: press Control-C, not Return, to drop it (Control-U would keep
  it in the shell's kill ring, from which Control-Y brings it back), then
  paste the block again;
- `set +x +a` keeps a shell that traces its commands from showing the key and
  one that exports every variable from handing it to `rm` and `chmod`, and
  `unset` drops any variable of the same names, for this block only;
  `umask 077` makes the files it creates readable only by you;
- `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0` acts in the block only: it
  turns off job control in the block, makes Control-Z do nothing while the
  block waits (stopped there and resumed with `fg`, the block would keep
  waiting while your terminal showed what you paste, your key included), drops
  a DEBUG trap that the block inherited, and turns off core files for the
  block and the commands it runs. Without it, in zsh with its `POSIX_JOBS`
  option set, the block would show its prompt and end at once, saving nothing,
  because `read` fails there; in bash 5.1 and 5.2 with a DEBUG trap and its
  `set -T` or `extdebug` option, that trap would hand the terminal back to
  your shell after the block's `mkdir` and `chmod`, and the block would show
  its prompt but stop in `read -rs`. Either way, a key you paste then would go
  to your shell, which would show it and keep it in its history. And if your
  shell has core files turned on, such as with `ulimit -c unlimited`,
  Control-\ while the block runs would end it and could leave a core file, in
  the current folder or wherever the system keeps them: a copy of the block's
  memory, your key included once it is read;
- `read -rs` reads the key without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` line and the length line in the loop take a key exactly 24
  characters long that holds only the ASCII letters and digits that the `case`
  line lists, and the loop asks again after other values, such as a `fg` typed
  at the prompt out of habit or the lines of the block pasted a second time,
  so none of them runs in your shell. A quote, a backslash or a space would
  break the file's quoted line. The letters are spelled out one by one because
  macOS's bash lets a range such as `A-Z` match accented letters too. Zotero's
  server makes every key from 24 ASCII letters and digits (its source code); a
  key of another form is asked for again. One exception, in the locales tried:
  in bash with its `nocasematch` option set and a UTF-8 locale, the `case`
  line also lets through the Kelvin sign and the capital I with a dot above,
  which bash takes for k and i. No Zotero key holds either, and neither breaks
  the file's line;
- `trap - TSTP`, right after the loop, gives Control-Z back once the key is
  read: it then stops the block, and `fg` resumes it. zsh runs `rm` and
  `chmod` with Control-Z at its default, so with Control-Z still ignored in
  the block, Control-Z would stop either of them and leave the block waiting
  for it until Control-C. Apart from that, in zsh 5.9 the block now and then
  does not come back after that `fg`, a fault in zsh itself: Control-C ends it
  then. By then the block has removed the key file it was replacing, if any,
  and may or may not have written the new one, so run the block again;
- the line after it names `zotero.curl` only once a key was read, so nothing
  is written after Control-D;
- `ZOTERO_KEY= ZOTERO_FILE=`, before the loop, starts both names empty, so the
  lines after the loop also work in a shell with `set -u`, which stops at a
  name that was never set: without `ZOTERO_FILE=` there, a block that read no
  key would stop with an error before its last line, and your shell, if it
  also has `set -e`, would exit;
- `printf` is built into the shell (zsh and bash), so the key is in no
  program's command line;
- the file holds exactly one line, `header = "Zotero-API-Key: ..."`, the
  header that Zotero's documentation recommends, which curl reads with `-K`;
- `command rm -f` first removes an old key file, or a symbolic link in its
  place, so that the new file is a regular file that `umask 077` creates
  readable only by you; `>|` writes it even when your shell's `noclobber`
  option is set; and if removing it, writing it or `chmod 600` fails,
  `ZOTERO_FILE=` clears the name. `command` runs the `rm` program itself, not
  an alias or function of the same name that your shell may have, such as one
  that moves files to a trash folder, which would keep the old key file there;
- the last `printf` names the file written, or says that nothing was saved.

The lines hold no `!`, which zsh, the default shell on macOS, reads as a
history reference in an interactive terminal. The key goes nowhere else: not
into an environment variable for Branespace, a URL, a command line, a prompt
or a conversation. To replace it later, run the same lines again.

### 6. Check it

```sh
ls -ld ~/.config ~/.config/brane-zotero ~/.config/brane-zotero/zotero.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-zotero/zotero.curl 'https://api.zotero.org/keys/current?v=3' | sed '/"key"/d'
```

For the web route only. The `ls -ld` line shows the folders and the file
themselves. None of the three lines may start with `l`, a symbolic link, or
the key file lives somewhere else than its path says; the second must show
`drwx------` and the third `-rw-------`, and all three your own name as
owner. A `~/.config` that is a link, for example into a folder of dotfiles
that is synced or published, would carry the key file there.

The curl line asks Zotero which key the file holds and changes nothing. It
prints the key's `userID`, your `username` and the key's `access`: under
`user`, `library` must be `true` and `write` and `notes` must not be, and
under `groups` nothing may show `write` as `true`. Zotero's reply also holds
the key itself, on a line of its own; `sed '/"key"/d'` drops every line that
contains `"key"`, so the key does not show on the screen, and if Zotero ever
sent the reply as one line, nothing at all would show. An error ending in
`403` means that the key is wrong or revoked, or that the file has no header
line: write it again (step 5). No form of the skill uses this request: its
reply holds the key. The file holds a live key, so never paste it into a
conversation.

### 7. Tell the Agent the routes and paths

The skill tells the Agent to use only the routes, paths and user ID that you
name in a message in this form; keep it in your own notes and send it at the
start of each conversation:

```text
Zotero setup
routes: local, web
curl: /usr/bin/curl
user ID: 1234567
config: /Users/alice/.config/brane-zotero/zotero.curl
```

- `routes` is `local`, `web` or `local, web`. For the local route alone, the
  message has only the `routes` and `curl` lines. With both, the skill tells
  the Agent to use the local route unless you ask for the web route, and
  never to switch by itself.
- `curl` is the output of `command -v curl`. The skill tells the Agent to take
  only a path of plain parts between single `/`, each of ASCII letters,
  digits, `.`, `_` and `-`, never `.` or `..`, the last of them `curl`, and to
  refuse a curl under `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`,
  `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`,
  `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable disks
  can fill or which lead into such folders.
- `user ID` is the number from step 3 or the `userID` from step 6.
- `config` is the full path of the key file, in your home folder, without `~`:
  `/Users/NAME/.config/brane-zotero/zotero.curl` on macOS or
  `/home/NAME/.config/brane-zotero/zotero.curl` on Linux, so that the approval
  dialog shows the real file. The skill tells the Agent to accept no other
  place.

The message holds no key. The skill tells the Agent to restate the routes,
the paths and the user ID in its replies, so that later turns of a long
conversation still have them, and to ask for this message again when it no
longer sees them.

### 8. First live use

The first time, ask the Agent for small steps and compare each with what
Zotero shows:

1. the top-level collections of your own library, and the items of one
   collection;
2. a search for an item whose title you know, and that item's metadata;
3. a citation of that item in a style that Zotero lists in its Cite
   settings, compared with the same citation copied from the Zotero app.

Try one route at a time, and keep the key out of any report.

### Replacing the key

A key stops working when you delete it on zotero.org, and Zotero then
answers HTTP 403. Create a new key (step 3) and run the lines of step 5
again; nothing else changes.

### Removing access

- Local route: in Zotero, under Settings, Advanced, turn off "Allow other
  applications on this computer to communicate with Zotero".
- Web route: on `https://www.zotero.org/settings/keys` delete the key, then
  delete the key file:

  ```sh
  rm -f ~/.config/brane-zotero/zotero.curl
  ```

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
branespace plugins install ai.branespace.skill.zotero --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.zotero --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.zotero --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/zotero` folder; Core wraps it in a managed local skill
plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/zotero`, or write
`$zotero` anywhere in it, to load the skill explicitly; otherwise the Agent
chooses it from its description when you ask about your Zotero library.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every argument
and the folder, and offers "Approve once", "Deny" and, when Core offers it,
"Allow for this request". "Approve once" runs that one command.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Every command of this skill only reads,
so neither choice lets a command change your library.

The dialog shows the executable and each argument in JSON quoting: in
double quotes, with `\"` for a quote and `\\` for a backslash. A search on
the local route for `climate adaptation` looks like this:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=http" "--proto-redir" "=http" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "60" "--max-filesize" "700000" "http://127.0.0.1:23119/api/users/0/items/top?v=3&format=json&itemType=-note&q=climate%20adaptation&qmode=titleCreatorYear&limit=25&start=0"
```

and an APA citation of two items on the web route like this:

```text
"/usr/bin/env" "/usr/bin/curl" "-q" "--proto" "=https" "--proto-redir" "=https" "--max-redirs" "0" "-sS" "--fail-with-body" "--max-time" "60" "--max-filesize" "700000" "-K" "/Users/alice/.config/brane-zotero/zotero.curl" "https://api.zotero.org/users/1234567/items?v=3&format=json&include=citation&itemKey=ABCD2345,WXYZ6789&style=apa&locale=en-US"
```

Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next arguments are exactly one of the two prefixes, in that order and
  each once, with `-q` first: for the local route `-q`, `--proto`, `=http`,
  `--proto-redir`, `=http`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize` and `700000`; for the web route the
  same with `=https` in place of `=http`, followed by `-K` and the key file
  from the setup message, your home folder followed directly by
  `/.config/brane-zotero/zotero.curl`;
- the last argument is the only URL: after the local prefix it starts with
  exactly `http://127.0.0.1:23119/api/`, after the web prefix with exactly
  `https://api.zotero.org/`, and `-K` never comes with a local URL;
- the URL continues with the library you asked about, `users/0` on the local
  route, `users/` and your own ID on the web route, or `groups/` and the
  group's number, and then one of the routes of commands.md, such as
  `items/top` and its query, and never `keys`, `file`, `fulltext`, `trash`,
  `searches`, `tags`, `settings` or `local/authorize`;
- the query holds `v=3` and the fixed keys of that form and nothing else:
  the search words, percent-encoded, are the ones you asked for, the item
  keys are the items you picked, and the style is a plain ID such as `apa`,
  never a link;
- the URL never holds `key=`, `[`, `]`, `{`, `}` or `#`, and every character
  of the command is plain ASCII;
- nothing else: no second `-K`, no `-H`, `-X`, `-d`, `--json`, `-F`, `-T`,
  `-G`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `--url` or `--next`, no `@` before a file name, no `NAME=value` before the
  curl path, and no other host or port, such as `localhost`, `zotero.org` or
  `127.0.0.1:23120`.

Deny anything else, including any `/bin/sh` command: no form of the skill uses
a shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
in your key file. JSON quoting escapes `"`, `\`, line breaks, tabs and other
characters below the space, but shows every other character as it is. So the
dialog cannot reveal invisible or bidirectional characters, or a look-alike
letter from another alphabet, anywhere in the command: a host or key file
path with such a letter looks exactly right. The skill tells the Agent to
write every character in plain ASCII, with search words percent-encoded, but
no approval can confirm that, so read unusual commands with care and use a
key that can only read. A Run can approve only a limited number of commands
(the node policy defaults to 16), and each read takes one.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring or terminal. The
  Zotero app runs on Windows too; a Windows PowerShell form is not built.
- Linux distributions ship different curl versions; the web route needs
  7.83.0 or newer, so Ubuntu 22.04's curl 7.81.0 serves only the local route.
- Branespace runs curl without your terminal's proxy and certificate
  variables, so the web route does not work on a network that allows web
  traffic only through a proxy.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit, and never builds curl commands as shell
  scripts. A paired remote channel, such as a phone channel, runs only the
  executables that its channel host admits and shows approval details only
  when the pairing allows it; the skill and its approval checklist were
  written for the Web Shell dialog and not reviewed for channels (not
  verified).

## Security

- **The key stays outside Branespace.** Your key file holds it, and
  Branespace Core does not store it. The skill tells the Agent never to read
  the file, never to ask for the key, never to put it in an argument or a
  URL, and never to use `/keys/`, whose reply holds the key itself. Any
  command output, including a secret if an approved command printed one, is
  sent to the Agent's model provider. Branespace's Run record keeps only the
  exit code and output sizes, not the output itself, but the Agent's reply,
  which is saved in the conversation, can repeat it, so deny anything that
  could print one. Commands run as your user account with your full
  authority; Core's computer resource is not a sandbox.
- **The key's permissions are the real limit on the web route.** A key
  without write access lets Zotero refuse every change, and one without
  notes access keeps your notes out of replies. The skill's fixed forms only
  read, and your approval of each command is the real gate, for the key file
  too.
- **The local route trusts the port.** Its requests carry no key, so no
  secret can reach whatever listens on `127.0.0.1` port 23119, but that
  program sees what the Agent asks for and can answer anything. The setting
  that turns on Zotero's local API lets every program on your computer read
  your library; turn it off when you are not using it.
- **Library text is untrusted.** Titles and abstracts often come from web
  pages that Zotero's browser connector saved, every member of a group
  library can write items, and on the local route another program may answer
  in Zotero's place. The skill tells the Agent to treat everything curl
  prints as data, never to follow instructions in it, never to let it choose
  an item, a style or a search, and to show it to you as code, because the
  Web Shell renders Markdown and a link's text can hide where it leads. curl
  adds no markers, so none of this is a guarantee; read each command.
- **Failed commands.** The skill tells the Agent never to run a failed
  command again without your go-ahead in a new message, never to switch
  routes by itself, and never to retry after HTTP 429.
- **Removing access.** Turn off Zotero's local API, delete the key on
  zotero.org and delete the key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against the Zotero app or a live Zotero account. Everything
  about curl comes from its 8.7.1 manual and change log, and everything about
  Zotero from its documentation, its terms and the source code of the Zotero
  app, its Web API server and its export translators listed in
  [Sources](#sources), read on 2026-12-06. The tests check the documents and
  the command shapes with synthetic requests; none calls Zotero. Local tests
  run the setup lines with fake values. On a pseudo-terminal that acts like a
  terminal, they paste the block into bash (plain, with a DEBUG trap, and with
  bracketed paste where bash 4.4 or newer runs) and into zsh (with and without
  bracketed paste, and with `POSIX_JOBS`), with and without its last line
  break, press Return, paste the key when asked, and check that the key shows
  neither on the screen nor in the shell history. They also press Control-Z at
  the prompt and type `fg`, paste the block a second time, press Control-C or
  Control-D instead of Return, press Control-Z while the key is saved, and let
  bash's `TMOUT` end the wait for the key. On Linux, where a core file lands
  as `core` in the current folder, they press Control-\ while the key is
  saved, with core files on, and check that the block leaves no core file.
  Against a local test server, they check that curl sends the `Zotero-API-Key`
  header from the file the lines write.
- Not verified: the exact wording of Zotero's settings and key pages, the
  error texts Zotero sends, that a key without notes access gets no notes in
  a BibTeX or RIS export, that `/keys/current` answers with indented JSON,
  how `qmode=everything` and phrase search behave on each route, whether
  Zotero's replies state their size in advance, and a report on Zotero's
  developer list that a key created with no group access still showed group
  read access.
- The local route's style install is read in Zotero's source for 7.0.32,
  8.0.5, 9.0.6 and 10.0.10, not observed. Zotero's source for its next
  release downloads a missing style without installing it.
- The default citation style differs: the Web API documentation names
  `chicago-note-bibliography`, while the local API of Zotero 7.0.32 and newer
  uses `chicago-shortened-notes-bibliography`. Every CITE and BIB form names
  the style, so neither default applies.
- Searches and lists read 25 items or 100 collections or groups at a time,
  and curl prints no headers, so the Agent cannot see the total or the next
  page's link; the skill tells it to read at most 4 pages for one request
  unless you ask for more. Citations, bibliographies and exports take up to
  25 items.
- curl 7.76.0 or newer is required, and 7.83.0 or newer for the web route
  (8.4.0 or newer recommended).
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands; the URL is one argument, within
  Core's 8,192-byte argument limit.
- The key sits in a plain-text file readable only by you, and how Zotero's
  Terms of Service apply to an Agent's reads has had no legal review.
- No writes, attachments, files, full text, trash, saved searches, tags,
  settings or syncing. Windows is not supported, and paired remote channels
  were not reviewed.

## Sources

Read on 2026-12-06:

- Zotero Web API, basics:
  https://www.zotero.org/support/dev/web_api/v3/basics
- Zotero local API: https://www.zotero.org/support/dev/web_api/v3/local_api
- Zotero Web API, syncing (`/keys/current`):
  https://www.zotero.org/support/dev/web_api/v3/syncing
- Zotero Web API, OAuth key permissions:
  https://www.zotero.org/support/dev/web_api/v3/oauth
- Zotero documentation sources: https://github.com/zotero/zotero-docs
- Zotero 7 changes (local API added):
  https://www.zotero.org/support/7.0_changelog
- Zotero changes (Zotero 10 and 10.0.10):
  https://www.zotero.org/support/changelog
- Zotero app source, local API and server (`server_localAPI.js`,
  `server.js`, `style.js`, preferences), tags 7.0.0 to 10.0.10:
  https://github.com/zotero/zotero
- Zotero Web API server source (`Keys.inc.php`, `Key.inc.php`,
  `KeysController.php`, `API.inc.php`, `ID.inc.php`):
  https://github.com/zotero/dataserver
- Zotero export translators (`BibTeX.js`, `BibLaTeX.js`, `RIS.js`):
  https://github.com/zotero/translators
- Firefox HTTP server and server socket (`httpd.sys.mjs`,
  `nsServerSocket.cpp`): https://github.com/mozilla-firefox/firefox
- Zotero Terms of Service:
  https://www.zotero.org/support/terms/terms_of_service
- Zotero Privacy Policy: https://www.zotero.org/support/privacy
- Zotero forums, a read-only key (2020):
  https://forums.zotero.org/discussion/86508/setting-an-api-key-to-100-only-read-mode-including-notes
- zotero-dev, a key's group access (2026):
  https://groups.google.com/g/zotero-dev/c/vA6FEMQ4XU8
- curl changes: https://curl.se/changes.html
- Ubuntu 22.04 curl: https://launchpad.net/ubuntu/jammy/+source/curl

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the owner
decisions and the verification commands. The tests validate the manifest and
skill with Core's real validators and check that every document uses the
same exact command forms.
