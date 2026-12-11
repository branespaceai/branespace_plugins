# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 401 or exit code 26, walk them through the relevant steps and let them
run everything themselves. The plugin's README has the same steps.

The skill uses Firecrawl's cloud at `https://api.firecrawl.dev` only:
self-hosted Firecrawl servers and use without a key are not supported. Menu
names in the Firecrawl dashboard come from its documentation and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, but
only 7.83.0 stops with exit code 26 when the `-K` file cannot be opened.
curl 7.82.0 carries on instead and sends the request without the key, and
with the skill's `-sS` it prints no warning. curl 8.4.0 or newer stops
oversized responses more reliably; the skill was written against curl 8.7.1.
macOS includes curl at `/usr/bin/curl`. Linux distributions ship different
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill has
no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this skill
uses, so the skill cannot run there.

## 2. Create a dedicated Firecrawl key

In the Firecrawl dashboard, the user:

- signs in to their Firecrawl account, or creates one; new accounts start on
  the free plan, with 1,000 credits per month and low rate limits, such as 10
  scrapes and 2 crawl starts per minute;
- on the API keys page, creates a key used only by Branespace and names it,
  for example, `Branespace`;
- in that key's menu, chooses Set limit and sets a credit limit per day or
  per week, if the plan offers it; Firecrawl's billing page describes these
  limits without saying which plans offer them (not verified for the free
  plan);
- copies the key, which starts with `fc-`, for step 4, and never pastes it
  into a conversation.

Every Firecrawl key has full access to the team's API; there are no read-only
keys, and keys limited to some endpoints exist only on Enterprise plans. A
dedicated key can be deleted without breaking anything else, and its spend
limit bounds what the Agent can spend in a day or a week. Without one, only
the team's balance does.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to `api.firecrawl.dev` directly and check its certificate
with curl's default certificate store. If a proxy name prints and the network
allows web traffic only through that proxy, or a certificate name prints
because the network inspects encrypted traffic, the step 5 check can pass in
this terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60;
not verified), and the skill cannot be used on that network. If nothing
prints, nothing changes. `CURL_HOME` does not matter: with `-q` first, curl
reads no `.curlrc` file. Values of these variables can contain passwords: the
user never pastes them into a conversation.

## 4. Save the key in a curl configuration file

```sh
(
set +x +a; unset FC_KEY
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-firecrawl
chmod 700 ~/.config/brane-firecrawl
umask 077
FC_KEY=; while [ -z "$FC_KEY" ]; do printf 'Firecrawl API key (hidden), then Return: '; read -rs FC_KEY || { FC_KEY=; break; }; printf '\n'; case "$FC_KEY" in *[[:space:][:cntrl:]\'\"\(\)\;\$\|\&\<\>\\\`]*) FC_KEY= ;; ????????????????*) ;; *) FC_KEY= ;; esac; done
trap - TSTP
[ -n "$FC_KEY" ] || printf '\nNothing was saved.\n'
[ -z "$FC_KEY" ] || { command rm -f ~/.config/brane-firecrawl/firecrawl.curl && printf 'header = "Authorization: Bearer %s"\n' "$FC_KEY" >| ~/.config/brane-firecrawl/firecrawl.curl && chmod 600 ~/.config/brane-firecrawl/firecrawl.curl; }
)
```

The block is for bash and zsh: in ksh, `read -rs` would show the key and save
it in the shell history. The user pastes the whole block and presses Return.
When it asks for the key, the user pastes the key and presses Return; nothing
is shown. The user never pastes the key before the block asks for it. At the
prompt, Control-Z does nothing, and Control-C cancels without saving anything.
If the block prints "Nothing was saved.", it has ended without a key, as after
Control-D or once a bash that sets `TMOUT` has waited that many seconds. The
user runs it again before pasting the key. If bash's `TMOUT` ended the wait
after the user had pasted the key but before they pressed Return, the key is
now on the shell's command line, shown: the user presses Control-C, not
Return, to drop it (Control-U would keep it in the shell's kill ring, from
which Control-Y brings it back), then pastes the block again. In these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the key even in a shell that runs pasted lines one at a
  time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the key, and the key pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also make
  the block a subshell, so the key and `umask 077` end with it, even when
  Control-C stops it;
- in the first line, `set +x +a` keeps a shell that traces its commands from
  showing the key and one that exports every variable from handing it to `rm`
  and `chmod`, and `unset` drops any variable of the same name, for this block
  only;
- the second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns
  off job control in the block and makes it ignore Control-Z: stopped at the
  prompt and resumed with `fg`, it would show the key as it is pasted (with
  job control on, as zsh leaves it in the block when its `POSIX_JOBS` option
  is set, zsh would refuse that trap and end the block before it asks; and in
  macOS's bash 3.2 the trap has no effect once the user's shell has run any
  `trap` naming TSTP, a known limit: there Control-Z still stops the block,
  and after `fg` the key shows as it is pasted); `trap - DEBUG` drops a DEBUG
  trap that the block would inherit from a bash with `functrace` or `extdebug`
  (bash-preexec can set them), which in bash 5.1 and 5.2 gives the terminal
  back to the user's shell after `mkdir` and `chmod`, so the block would still
  ask but stop in `read -rs`, and the key pasted would go to the user's shell;
  `ulimit -c 0` turns off core files for the block and the commands it runs:
  with them on in the user's shell, Control-\ while the block runs a command
  after the read would leave a core file holding the key;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm. It also asks again after anything that cannot be the key, such as `fg`
  typed after Control-Z or a line of the block pasted a second time, which
  would otherwise be saved, and the key pasted next would run as a command,
  shown on the screen and kept in the shell history; Control-D on an empty
  line ends it without a key;
- `umask 077` makes the file that the block writes readable only by the user;
- `read -rs` reads the key without showing it, so it appears neither on the
  screen nor in the shell history;
- the `case` in the loop refuses a value with a space, a tab, a quote, a
  parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a backslash or a backtick,
  characters of shell commands that would also break the header line, or with
  fewer than 16 characters, and the loop asks again; the key's format is not
  checked (that every Firecrawl key passes this check is not verified);
- the `case` also refuses a value with a control character, such as the Escape
  that an arrow key sends at the hidden prompt;
- `trap - TSTP` after the loop lets Control-Z stop the block again once the
  key is read: under that trap, zsh would hang after Control-Z while the block
  runs a command such as `rm` (even without that trap, zsh 5.9 now and then
  hangs after such a Control-Z and `fg`, through a race in zsh itself that a
  plain subshell shows too, and Control-C ends it; after `bg` instead of `fg`,
  the block can spin in the background until `kill` with its job number, such
  as `kill %1`, ends it);
- when the loop ends without a key, the line after `trap - TSTP` says "Nothing
  was saved.": after a block that ended without a word, the user might paste
  the key at the shell's prompt, where it would run as a command, shown on the
  screen and kept in the shell history;
- `printf` is built into the shell (zsh and bash), so the key is in no
  program's command line;
- the file holds exactly one line, `header = "Authorization: Bearer fc-..."`,
  which curl reads with `-K`;
- nothing is written without a key, so Control-D at the prompt leaves an old
  file as it was, and the block ends with status 0, which keeps a shell with
  `errexit` on open; `command rm -f` first removes an old file, or a symbolic
  link in its place (such as one into a synced folder of dotfiles), so the key
  is never written through that link (`command` skips an alias or a function
  named `rm`); `>|` writes the new file even when the shell's `noclobber`
  option is set, and `chmod 600` keeps it readable only by the user. If
  removing or writing the file fails, an error message shows why, and no key
  is saved.

The key goes nowhere else: not into an environment variable for Branespace
(such as `FIRECRAWL_API_KEY`), a URL, a command line, a prompt or a
conversation. To replace the key later, the user runs the same lines again.

## 5. Check it

```sh
ls -ld ~/.config/brane-firecrawl ~/.config/brane-firecrawl/firecrawl.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-firecrawl/firecrawl.curl https://api.firecrawl.dev/v2/team/credit-usage
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints only the credit numbers and the billing period, as a JSON object with
`"success":true` and `remainingCredits`, `planCredits`, `billingPeriodStart`
and `billingPeriodEnd`. It fetches no page, and Firecrawl's documentation
lists no cost for it (that it is free is not verified). An error ending in
`401` means that the key is wrong or the file has no key line: the user
writes it again (step 4). The quotes around `=https` are needed because zsh,
the default shell on macOS, reads a word that starts with `=` as a command
lookup. The file holds a live key, so it is never pasted into a conversation.

## 6. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
Firecrawl setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-firecrawl/firecrawl.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore` or a top-level folder whose name starts with a dot, such
  as `/.vol`, which other accounts or removable disks can fill or which lead
  into such folders.
- `config` is the full path of the key file in the user's home folder, without
  `~`: `/Users/NAME/.config/brane-firecrawl/firecrawl.curl` on macOS, or
  `/home/NAME/.config/brane-firecrawl/firecrawl.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no key, only the two paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and asks
for this message again when it no longer sees them.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with the activity and usage pages of the Firecrawl dashboard:

1. a credit check;
2. a map with a limit of 3 of a site that the user owns or may fetch;
3. one scrape of one of its pages, as Markdown only;
4. an extraction from that page with a small schema, checked by hand against
   the page;
5. a crawl of 2 or 3 pages, or a batch of 2 URLs, read a few documents at a
   time;
6. a cancel of a separate, disposable small crawl, which may finish before
   the cancel arrives; nothing is undone or refunded.

The user never causes a charge only to test an error, and keeps the key out
of any report.

## Removing access

- In the Firecrawl dashboard, on the API keys page, the user deletes the key
  (the exact menu item is not verified). Requests with it then fail, most
  likely with HTTP 401 (not verified).
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-firecrawl/firecrawl.curl
  ```
