# Setting up the Mailopoly skill

The user does every step on this page, in their own terminal and on
Mailopoly's pages. The Agent never runs any command on this page, never asks
for a token, and never reads, lists or changes the
`~/.config/branespace-mailopoly` folder or the skill's state folder.

You need your own Mailopoly account with a mailbox connected; Mailopoly says
its MCP connection is included in every plan, the trial included. You choose
Mailopoly yourself and accept its terms for your own account; this skill works
with Mailopoly and is not made or endorsed by Mailopoly.
`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them; on Linux it is the distribution's python3 package.

Every line below runs a script with the same sealed environment Branespace
uses. Run them from a folder outside any Branespace turn folder, and replace
`/path/to/skill.mailopoly` with this repository's folder.

## 1. The folder and the sign-in

```sh
mkdir -p ~/.config/branespace-mailopoly && chmod 700 ~/.config/branespace-mailopoly
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py sign-in
```

`sign-in` first binds a listener to `127.0.0.1` port 41735 on this computer;
if that port is in use, it stops with `port_busy` before anything is sent.
Then it checks that Mailopoly still publishes the addresses the scripts are
pinned to. On its first run it registers one public client with Mailopoly,
named "Branespace mailopoly skill (local scripts)", and keeps the record in
`client.json`; later sign-ins reuse it. It then prints Mailopoly's authorize
address: open it in your browser yourself, the script opens nothing. It waits
up to 10 minutes for Mailopoly to return to
`http://127.0.0.1:41735/callback`.

On Mailopoly's consent page:

- allow access only if the page names "Branespace mailopoly skill (local
  scripts)" and the redirect `127.0.0.1`;
- leave Read and Write as requested, and leave "Send email as you"
  unticked: the scripts ask only for `read write` and refuse a token that
  Mailopoly reports as holding `send`;
- you may untick Write: reads still work, and drafts then stop with
  `scope_missing`.

Back in the terminal, the script shows the granted scopes, whether
Mailopoly reported them, the access token's lifetime and whether a refresh
token came. When Mailopoly does not report the scopes, it asks you to type
`send unticked`: type it only if "Send email as you" was unticked on the
consent page. Anything else saves nothing, and you then revoke the connection
(section 5) and sign in again. The file is saved only after you type `yes`.
A verification session then lists Mailopoly's tools and prints how many there
are and how many the scripts admit; a failure there does not undo the save.
If it reports `credential_reflected`, a reply held this sign-in's token or
session ID: revoke the connection in Mailopoly's Settings -> Security ->
Connected AI assistants, then sign in again.

The files are plain text: any program running as you, and any backup or
sync of your home folder, can read them. The folder must be 700 and each file
600 or 400; the scripts refuse a link, a second name or another owner. The
path is fixed; the scripts ignore `XDG_CONFIG_HOME`.

## 2. Check it and list the tools

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py tools
```

`check` contacts nobody and should end with exit code 0, `"credential":"ok"`
and `"registration":"ok"`. `tools` lists Mailopoly's catalog: each row's
`admission` says whether the scripts would let you activate the tool, and
`reasons` why not.

## 3. Activate the tools you want

Only the tools you activate can be called, one approved command at a time.
Read a tool's whole description and arguments first: `activate` prints the
whole description, up to 8,192 characters (a longer one is marked as cut), and
for every property its type, `title`, `description`, `enum`, `default` and the
names of its nested properties.

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py activate --tool=TOOL --category=read
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py activate --tool=TOOL --category=draft
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_read.py deactivate --tool=TOOL
```

Use `read` for a tool that only reads, such as a search, and `draft` only for
a tool that saves a draft, such as `save_draft`. The scripts refuse a tool
that meets the refusal list; no answer you type overrides that. Then:

1. Type the tool's name to confirm it.
2. For a read tool without annotations only: the script says that
   Mailopoly does not state that it only reads. Type `without hint` only if
   you have read the tool and accept that Mailopoly's own scope check would
   not stop it from writing.
3. Type the argument keys the Agent may use, separated by spaces, for example
   `query folder limit`. Every key must be one of the tool's properties, and
   every required property must be included. Leave out any key you do not
   want the Agent to set, such as one that would update an existing draft.
4. If your keys leave out properties that have a `default`, the script names
   them, since Mailopoly's defaults then apply, and you type `yes` to accept
   them; anything else saves nothing.

`deactivate` removes a tool after you type its name; for a draft tool it also
ends the open reviews. Activations survive a new sign-in, but Mailopoly
changing a tool makes it `descriptor_changed` until you activate it again.

## 4. Signing in again

Run the `sign-in` line again after `signin_required`, `refresh_interrupted`,
`refresh_refused`, `credential_not_saved`, `unauthorized` or `scope_excess`.
An interrupted refresh may have reached Mailopoly, so the script never sends
that refresh token again; a new sign-in replaces it, removes the leftover
marker and temporary file, and reuses `client.json`. After `scope_excess`,
the grant with too many scopes exists at Mailopoly: revoke it first
(section 5), then sign in without ticking Send. After `credential_reflected`,
revoke the connection, then sign in again. A new sign-in ends open reviews
but lifts no draft block.

## 5. Drafts, removing access

`receipts` lists your drafts and the notes of uncertain reads without
contacting anyone. After an uncertain draft, every tool call stays blocked
until you check Mailopoly, and the mailbox's own Drafts folder, for a draft
saved around the receipt's time and record your verdict, `saved` or
`not_saved`, with `resolve`; take RECEIPT_ID from `receipts`:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_review.py receipts
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.mailopoly/skills/mailopoly/mailopoly_draft.py resolve --receipt=RECEIPT_ID
```

To remove access, revoke the connection in Mailopoly's Settings -> Security
-> Connected AI assistants; Mailopoly says access then ends immediately. The
scripts never revoke anything themselves. Then, once `receipts` shows no
unresolved draft, delete the files in your own terminal with
`rm ~/.config/branespace-mailopoly/token.json ~/.config/branespace-mailopoly/client.json ~/.config/branespace-mailopoly/local.key`.
Deleting `local.key` ends every outstanding stamp and code but lifts no
guard. The state folder keeps the activations, receipts, notes and
`state.key`; delete it whole or not at all, because receipts without their
`state.key` stop every review and draft with `state_unsafe`.

## 6. A Profile for Mailopoly

Create an Agent Profile for `/mailopoly` in the Web Shell with the local
computer resource, no web-search provider, no image-generation provider, no
typed or MCP tools and Memory mode disabled, and leave Debug capture off in
that Profile's Agent debugger (it is off by default). In a tool-capable Run,
web search and image generation need no per-command approval, nor do typed
tools delegated to the Run as read-only, or typed and MCP tools whose consent
you chose to remember, so mail could reach them after one approved read.
Nothing enforces this Profile; it is your choice.

## Platforms

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there. On Linux the skill is untested: Core's Linux computer resource
starts only where Branespace runs on a Python build it has
verified. The scripts keep their state in
`~/Library/Application Support/Branespace/Mailopoly` on macOS and in
`~/.local/share/branespace/mailopoly` on Linux. The `sign-in`, `activate`,
`deactivate` and `resolve` steps need a terminal of your own on the computer
running Branespace.
