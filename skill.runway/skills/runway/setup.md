# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails
with HTTP 401 or exit code 26, walk them through the relevant steps and let
them do everything themselves. The plugin's README has the same steps.

The skill uses Runway's developer API at `https://api.dev.runwayml.com/v1/`
with a developer API key only: Runway's MCP servers, its SDKs, its agent
skills and the credits of a Runway app plan are not supported. Menu names
in the developer portal come from Runway's guides and may differ.

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.83.0 or newer: 7.82.0 added `--json`, and
from 7.83.0 on curl stops with exit code 26 when the `-K` file cannot be
opened, where curl 7.82.0 carries on and sends the request without the key,
with no warning under the skill's `-sS`. curl 8.4.0 or newer stops oversized
responses more reliably; the skill was written against curl 8.7.1. macOS
includes curl at `/usr/bin/curl`. Linux distributions ship different
versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the skill has
no other form for it. Core's computer resource runs on macOS, Linux and
Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

## 2. Create a dedicated developer project

In Runway's developer portal at `dev.runway.com`, as Runway's setup guide
links it, the user signs up or signs in and creates a project used only by
Branespace; Runway's setup guide offers one after sign-up, and whether an
account can hold several projects is not verified. API credits belong to
the project, are separate from the credits of a Runway app plan, and are
spent by every key of the project. In the project's billing tab, the user:

- buys a small prepaid balance: the minimum payment is $10, which buys
  1,000 credits at $0.01 each (sales tax may apply), enough, for example,
  for 125 `gen4_image` images or three 8-second `veo3.1` videos with audio;
- keeps auto-billing off: with auto-billing, Runway checks the balance every
  hour and charges the saved card when it is below a threshold, so the
  balance would no longer stop spending (Runway's guide describes
  auto-billing as something the user sets up; that it starts off is not
  verified);
- never links the project to an AWS Marketplace subscription, which spends
  the credits first and then bills further usage to AWS.

Buying credits needs the Admin or Billing admin role. With auto-billing
off and no Marketplace link, the prepaid balance is the hard stop: a key
has no spend limit of its own, and the review's cost and the user's
approval of each command are the only other limits.

## 3. Create an API key

In the project's API Keys tab, the user creates a key with a name that says
what it is for, such as `branespace-agent`; creating and disabling keys
needs the Admin or Developer role. Runway shows the key once: the user
copies it for step 5 and never pastes it into a conversation. A lost key
cannot be shown again; the user disables it and creates a new one. A key is
`key_` followed by 128 hexadecimal characters (Runway's troubleshooting
guide). Runway documents no expiry date for keys, so a key works until it
is disabled (inferred).

The key is not limited: Runway offers no read-only, scoped or spend-capped
key. It can spend the project's whole balance on any of Runway's models and
delete tasks with their outputs, also through routes this skill never
uses. On this computer, the skill's fixed requests, the cost shown in each
review and the user's approval of every command are the limits; at Runway,
the project's prepaid balance with auto-billing off is the hard stop. Keys
belong to the project, not to a person: removing a member does not disable
the keys they created.

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.dev.runwayml.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and the network allows web traffic only through that proxy, or a
certificate name prints because the network inspects encrypted traffic,
the step 6 check can pass in this terminal while the Agent's commands fail
(with exit code 6, 7, 28 or 60; not verified), and the skill cannot be used
on that network. If nothing prints, nothing changes. `CURL_HOME` does not
matter: with `-q` first, curl reads no `.curlrc` file. Values of these
variables can contain passwords: the user never pastes them into a
conversation.

## 5. Save the key in a curl configuration file

```sh
(
set +x +a; unset RW_KEY
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-runway
chmod 700 ~/.config/brane-runway
umask 077
RW_KEY=; while [ -z "$RW_KEY" ]; do printf 'Runway API key (hidden), then Return: '; read -rs RW_KEY || { RW_KEY=; break; }; printf '\n'; case "${#RW_KEY} $RW_KEY" in "132 key_"*[^0123456789abcdef]*) RW_KEY= ;; "132 key_"*) ;; *) RW_KEY= ;; esac; done
trap - TSTP
[ -n "$RW_KEY" ] || printf '\nNothing was saved.\n'
[ -z "$RW_KEY" ] || { command rm -f ~/.config/brane-runway/runway.curl && printf 'header = "Authorization: Bearer %s"\n' "$RW_KEY" >| ~/.config/brane-runway/runway.curl && chmod 600 ~/.config/brane-runway/runway.curl; }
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
- the `case` in the loop keeps the key only when it is 132 characters long,
  `key_` followed by nothing but the hexadecimal digits `0` to `9` and `a` to
  `f`, listed one by one so that no language setting widens them, the shape
  Runway's troubleshooting guide gives for every key; otherwise the loop asks
  again, and the user copies the key again (that every Runway key has this
  shape is not verified on a live key);
- if the user's bash has the `nocasematch` option set, the check also lets
  through capital letters in `key_` and in the hexadecimal digits, and a
  Kelvin sign for the k, which match there;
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
- the file holds exactly one line, `header = "Authorization: Bearer ..."` with
  the key, which curl reads with `-K`; the version header is not secret and is
  part of every command instead;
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
(such as `RUNWAYML_API_SECRET`), a URL, a command line, a prompt or a
conversation. To replace the key later, the user runs the same lines again.

## 6. Check it

```sh
ls -ld ~/.config/brane-runway ~/.config/brane-runway/runway.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-runway/runway.curl -H 'X-Runway-Version: 2024-11-06' https://api.dev.runwayml.com/v1/organization
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
is the skill's ORG read and prints only the project's credits and limits,
never the key: a JSON object with `creditBalance`, which must show the
balance bought in step 2, `tier` and `usage`. An error ending in `401`
means that Runway did not accept the key: it is wrong or disabled, or the
account is suspended; the user creates a new key if needed (step 3) and
writes it again (step 5). The quotes around `=https` are needed because
zsh, the default shell on macOS, reads a word that starts with `=` as a
command lookup, and the quotes around the header because it holds a space.
The file holds a live key, so it is never pasted into a conversation.

## 7. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this
form, which they keep in their own notes and send at the start of each
conversation:

```text
Runway setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-runway/runway.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of the key file in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-runway/runway.curl` on macOS, or
  `/home/NAME/.config/brane-runway/runway.curl` on Linux, so that the
  approval dialog shows the real file. The skill accepts no other place.

The message holds no key, only the two paths. The Agent restates both
paths in its replies, so that later turns of a long conversation still have
them, and asks for this message again when it no longer sees them.

## 8. First live use

The skill has not been run against the live Runway API. The first time, the
user asks the Agent for small steps and compares each with the developer
portal:

1. an ORG read, which must show the balance bought in step 2 and the six
   models of this skill in `tier.models`;
2. a USAGE read, which must show the credits used per day before today;
3. one image with `gen4_image_turbo` (2 credits) and one reference image at
   a link the user hosts, after checking the review and the approval
   dialog, then task reads until it shows `SUCCEEDED` or `FAILED`, and the
   output link opened in the user's own browser;
4. one 2-second `gen4_turbo` video (10 credits) with that output link as its
   first frame, if the link has at most 2,048 characters, which shows
   whether Runway accepts its own output links as inputs (not verified),
   or otherwise with another link the user hosts;
5. a second 2-second `gen4_turbo` video, cancelled while a task read shows
   it `PENDING`, `THROTTLED` or `RUNNING`, after checking the cancel's
   review, and a task read afterwards, for which Runway documents HTTP 404
   (if it still shows the task, its `cost.credits` is noted);
6. a look at the developer portal's usage page and at Manage, then Request
   History, which must list these requests and the credits charged, to
   compare with what the Agent reported and to see whether the cancelled
   task was charged.

The user never uses a real person's likeness or private images for a test,
and keeps the key out of any report.

## Replacing the key

To rotate the key, or if it may have leaked, the user creates a new key as
in step 3, runs the step 5 lines again with it, checks it with step 6, and
then disables the old key in the project's API Keys tab.

## Removing access

- To end the Agent's access, the user disables the key in the project's API
  Keys tab, as in step 3. Deleting the key file alone does not end the key.
- Then the user deletes the key file:

  ```sh
  rm ~/.config/brane-runway/runway.curl
  ```
