# Setup, done by the user in their own terminal

The Agent never runs any command on this page and never reads the file it
creates. When the user asks how to set up the skill, or a command fails with
HTTP 403 or exit code 26, walk them through the relevant steps and let them
run everything themselves. The plugin's README has the same steps.

The skill uses DeepL's API at `https://api-free.deepl.com` for a free key
and `https://api.deepl.com` for any other key; keys bound to DeepL's
regional hosts are not supported. Menu names in the DeepL account come from
DeepL's documentation and may differ.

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

## 2. Create a dedicated DeepL API key

In the DeepL account, the user:

- signs in, or creates an account with an API plan; DeepL's pricing page
  offers a free plan, Developer, and paid plans;
- reads what DeepL keeps (the README's section on it) and decides
  between a free and a paid key: DeepL may store texts sent with a
  free key permanently and use them for training, and its terms forbid
  personal data there;
- on the API Keys & Limits tab (`https://www.deepl.com/your-account/keys`),
  chooses Create key and names the key, for example, `Branespace`, if the
  plan allows another active key;
- chooses Custom permissions and gives the key only `translate:text`,
  `languages:read` and `usage:read`; DeepL's permissions page says that
  permissions are available on the API Pro, API Developer, API Growth and
  API Enterprise plans;
- where the plan offers it, chooses Set limit and sets a monthly character
  limit for the key; DeepL's documentation does not say which plans offer
  key limits (not verified);
- copies the key and never pastes it into a conversation. A free key ends in
  `:fx`; step 4 relies on that.

A key without permissions set has full access to the account's API, not only
to what this skill does. A dedicated key can be deactivated without breaking
anything else, and its limit bounds what the Agent can use in a month.
Without one, only the plan's allowance or the account's cost limit does.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to DeepL directly and check its certificate with curl's
default certificate store. If a proxy name prints and the network allows web
traffic only through that proxy, or a certificate name prints because the
network inspects encrypted traffic, the step 5 check can pass in this
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and the skill cannot be used on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: the user
never pastes them into a conversation.

## 4. Save the key in a curl configuration file

```sh
(
set +x +a; unset DEEPL_KEY DEEPL_FILE
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-deepl
chmod 700 ~/.config/brane-deepl
umask 077
DEEPL_KEY= DEEPL_FILE=
while [ -z "$DEEPL_KEY" ]; do
  printf 'DeepL API key (hidden), then Return: '
  read -rs DEEPL_KEY || { DEEPL_KEY=; break; }
  printf '\n'
  case "${DEEPL_KEY%:fx}" in *[^0123456789abcdefABCDEF-]*|*-*-*-*-*-*) DEEPL_KEY= ;; esac
  case "${DEEPL_KEY%:fx}" in ????????-????-????-????-????????????) ;; *) DEEPL_KEY= ;; esac
done
trap - TSTP
case "$DEEPL_KEY" in *:fx) DEEPL_FILE=free.curl ;; ?*) DEEPL_FILE=pro.curl ;; esac
[ -n "$DEEPL_FILE" ] && command rm -f ~/.config/brane-deepl/"$DEEPL_FILE" && printf 'header = "Authorization: DeepL-Auth-Key %s"\n' "$DEEPL_KEY" >| ~/.config/brane-deepl/"$DEEPL_FILE" && chmod 600 ~/.config/brane-deepl/"$DEEPL_FILE" || DEEPL_FILE=
printf 'DeepL key file: %s\n' "${DEEPL_FILE:-none; this key was not saved}"
)
```

The block is for bash or zsh: in ksh93, for one, `read -s` does not hide the
key: the terminal shows it, and it is saved to the shell history, so in
another shell the user starts bash or zsh first. The user pastes the whole
block and presses Return. When it asks for the key, the user pastes the key
and presses Return; nothing is shown. The user never pastes the key before the
block asks for it. Control-Z does nothing at the prompt; Control-C cancels the
block, and nothing is saved. In these lines:

- `set +x +a` keeps a shell that traces its commands from showing the key and
  one that exports every variable from handing it to `rm` and `chmod`, and
  `unset` drops any variable of the same names, for this block only;
  `umask 077` makes the files it creates readable only by the user;
- the second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in
  the block only: it turns off job control in the block, makes Control-Z do
  nothing while the block waits (stopped there and resumed with `fg`, the
  block would keep waiting while the terminal showed what is pasted, the key
  included), drops a DEBUG trap that the block inherited, and turns off core
  files for the block and the commands it runs. Without it, in zsh with its
  `POSIX_JOBS` option set, the block would show its prompt and end at once,
  saving nothing, because `read` fails there; in bash 5.1 and 5.2 with a DEBUG
  trap and its `set -T` or `extdebug` option, that trap would hand the
  terminal back to the shell after the block's `mkdir` and `chmod`, and the
  block would show its prompt but stop in `read -rs`. Either way, a key pasted
  then would go to the shell, shown on the screen and kept in the shell
  history. And where the user's shell has core files turned on, such as with
  `ulimit -c unlimited`, Control-\ while the block runs would end it and could
  leave a core file, in the current folder or wherever the system keeps them:
  a copy of the block's memory, the key included once it is read;
- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the key even in a shell that runs pasted lines one at a
  time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the key, and the key pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also run
  the block in a subshell, so the key and `umask 077` end with the block, even
  if the user presses Control-C at the prompt;
- the loop around `read -rs` asks again after an empty line: zsh, the default
  shell on macOS, waits for Return after a paste, while bash 3.2 may already
  be running the block, so that Return does no harm. It also asks again after
  anything that is not shaped like a DeepL key, so a `fg` typed at the prompt
  out of habit, or the block pasted a second time, is never taken as the key
  and never runs in the shell. Control-D ends the loop and drops what was
  pasted, so nothing is saved and an old key file stays as it was. When bash's
  `TMOUT`, which some servers set, ends the wait for the key, the loop ends
  the same way, and the block says that this key was not saved: the user
  pastes the block again before the key, which would otherwise go to the
  shell, shown and kept in its history. If bash's `TMOUT` ended the wait after
  the user had pasted the key but before pressing Return, the key is now on
  the shell's command line, shown: the user presses Control-C, not Return, to
  drop it (Control-U would keep it in the shell's kill ring, from which
  Control-Y brings it back), then pastes the block again;
- `read -rs` reads the key without showing it, so it appears neither on the
  screen nor in the shell history;
- the two `case` lines in the loop take only DeepL's key shape: 32 hexadecimal
  digits in groups of 8, 4, 4, 4 and 12 joined by hyphens, alone or followed
  by `:fx`. Anything else, such as a key with any other character or another
  suffix such as the `:adm` of DeepL's admin keys, is asked for again. The
  first `case` line refuses any other character and more than four hyphens,
  and the second any other length or grouping. The digits and letters are
  spelled out one by one because macOS's bash lets a range such as `A-Z` match
  accented letters too;
- `trap - TSTP`, right after the loop, gives Control-Z back once the key is
  read: it then stops the block, and `fg` resumes it. zsh runs `rm` and
  `chmod` with Control-Z at its default, so with Control-Z still ignored in
  the block, Control-Z would stop either of them and leave the block waiting
  for it until Control-C. Apart from that, in zsh 5.9 the block now and then
  does not come back after that `fg`, a fault in zsh itself: Control-C ends it
  then. By then the block has removed the key file it was replacing, if any,
  and may or may not have written the new one, so the user runs the block
  again;
- the `case` line after the loop picks the file from the key itself: a key
  ending in `:fx` goes to `free.curl` and any other key to `pro.curl`;
- `DEEPL_KEY= DEEPL_FILE=`, before the loop, starts both names empty, so the
  lines after the loop also work in a shell with `set -u`, which stops at a
  name that was never set: without `DEEPL_FILE=` there, a block that read no
  key would stop with an error before its last line, and the user's shell, if
  it also has `set -e`, would exit;
- `printf` is built into the shell (zsh and bash), so the key is in no
  program's command line;
- the file holds exactly one line,
  `header = "Authorization: DeepL-Auth-Key ..."`, which curl reads with `-K`;
- `command rm -f` first removes an old key file, or a symbolic link in its
  place, so that the new file is a regular file that `umask 077` creates
  readable only by the user; `>|` writes it even when the shell's `noclobber`
  option is set; and if removing it, writing it or `chmod 600` fails,
  `DEEPL_FILE=` clears the name. `command` runs the `rm` program itself, not
  an alias or function of the same name that the user's shell may have, such
  as one that moves files to a trash folder, which would keep the old key file
  there;
- the last `printf` names the file written, which goes into the setup message
  (step 6), or says that no key was saved.

The lines hold no `!`, which zsh, the default shell on macOS, reads as a
history reference in an interactive terminal. The key goes nowhere else: not
into an environment variable for Branespace (such as `DEEPL_AUTH_KEY`), a
URL, a command line, a prompt or a conversation. To replace the key later,
the user runs the same lines again.

## 5. Check it

```sh
ls -la ~/.config/brane-deepl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-deepl/free.curl https://api-free.deepl.com/v2/usage
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-deepl/pro.curl https://api.deepl.com/v2/usage
```

The folder, shown as `.`, must show `drwx------` and the key file
`-rw-------`. The user runs the curl line for the file that step 4 named: the
first for `free.curl`, the second for `pro.curl`. It prints only usage
figures, as a JSON object with `character_count` and `character_limit` (and
more fields for Pro API accounts), and sends no text. DeepL's documentation
lists no charge for it (not verified). An error ending in `403` means that the
key is wrong or deactivated, or that the file has no key line: the user writes
it again (step 4). The quotes around `=https` are needed because zsh, the
default shell on macOS, reads a word that starts with `=` as a command lookup.
The file holds a live key, so it is never pasted into a conversation.

## 6. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this form,
which they keep in their own notes and send at the start of each
conversation:

```text
DeepL setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-deepl/free.curl
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
  `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
  letter case, or a top-level folder whose name starts with a dot, such as
  `/.vol`, which other accounts or removable disks can fill or which lead into
  such folders.
- `config` is the full path of the key file that step 4 named, in the user's
  home folder, without `~`: `/Users/NAME/.config/brane-deepl/free.curl` or
  `/Users/NAME/.config/brane-deepl/pro.curl` on macOS, or the same under
  `/home/NAME` on Linux, so that the approval dialog shows the real file. The
  skill accepts no other place.

The message holds no key, only the two paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and asks
for this message again when it no longer sees them.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with the usage shown in their DeepL account:

1. a usage check;
2. a list of the languages for text translation;
3. one translation of a short sentence without personal data, checked by
   someone who reads the target language;
4. a usage check again, to see the translation's characters counted.

The user never causes a charge only to test an error, sends no personal or
confidential text in these tests, and keeps the key out of any report.

## Removing access

- In the DeepL account, on the API Keys & Limits tab, the user chooses
  Deactivate key; DeepL's documentation says that this cannot be undone.
  Requests with the key then fail, most likely with HTTP 403 (not verified).
- Then the user deletes the key files:

  ```sh
  rm -f ~/.config/brane-deepl/free.curl ~/.config/brane-deepl/pro.curl
  ```
