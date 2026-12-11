# Setup, done by the user in their own terminal

Never run any command on this page, and never read the file it creates. When
the user asks how to set up the skill, or a command fails with HTTP 403 or
exit code 26, walk them through the relevant steps and let them run everything
themselves. The plugin's README has the same steps.

The skill uses ActiveCampaign's API version 3 at the account's own address
on `api-us1.com`, such as `https://example.api-us1.com`; an account whose
Developer tab shows another host cannot use it. Menu names in ActiveCampaign
come from its API reference and from pages that could not be read for this
skill, and may differ (not verified).

## 1. Check curl

```sh
curl --version
command -v curl
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
and like every curl from 7.83.0 on it stops with exit code 26 when the `-K`
file cannot be opened, where curl 7.82.0 carries on and sends the request
without the key, with no warning under the skill's `-sS`. curl 8.4.0 or
newer stops oversized responses more reliably; the skill was written against
curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux distributions ship
different versions: Ubuntu 22.04 ships curl 7.81.0, which is too old, and the
skill has no other form for it. Core's computer resource runs on macOS, Linux
and Windows, but on Windows a conversation may run only Windows PowerShell
commands, each approved on its own, not the `/usr/bin/env` commands this
skill uses, so the skill cannot run there.

## 2. Create a dedicated user and copy its API address and key

ActiveCampaign's API reference says that each user has their own API key
and describes no scopes: the key can do whatever its user may do. The
reference answers HTTP 403 when the user lacks a permission, so the user's
group permissions also bind the key (inferred). So, where the plan allows
another user, an administrator of the account:

- creates a user group for the Agent, for example `Branespace`, with only
  what the skill needs: adding and editing contacts, deals, adding deal
  notes, the pipelines whose deals the Agent should work with, seeing all
  deals if the Agent should find deals that other users own, and
  reassigning deals only if the Agent should change owners. The reference
  names these group permissions `pgContactAdd`, `pgContactEdit`, `pgDeal`,
  `pgDealNoteAdd`, `pgDealListAll` and `pgDealReassign`; it does not
  describe `pgDealListAll`, so that it means seeing all deals is inferred
  from its name. Without it, the dedicated user finds and reads only the
  deals it owns, so deal searches miss the deals of other users, and a
  check of an unclear new deal for another owner stays incomplete. The
  group gets no permission to delete, merge, import or export contacts,
  delete deals, manage pipelines, lists, tags, automations or messages, or
  send anything, and no administrator rights;
- creates a dedicated user in that group; whether it takes a paid seat
  depends on the plan (not verified);
- signs in as that user, opens the settings and the Developer tab, and
  copies the API URL and the key shown there. The reference says that this
  URL is always the one to use.

The key is never pasted into a conversation. Without a dedicated user, the
key is the user's own and can do everything the user can, including
deleting contacts and sending campaigns, and only the skill's fixed forms
and the user's approval of each command limit it.

## 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in this terminal. Branespace runs curl without them, so the Agent's
commands connect to ActiveCampaign directly and check its certificate with
curl's default certificate store. If a proxy name prints and the network
allows web traffic only through that proxy, or a certificate name prints
because the network inspects encrypted traffic, the step 5 check can pass in
this terminal while the Agent's commands fail (with exit code 6, 7, 28 or
60; not verified), and the skill cannot be used on that network. If nothing
prints, nothing changes. `CURL_HOME` does not matter: with `-q` first, curl
reads no `.curlrc` file. Values of these variables can contain passwords: the
user never pastes them into a conversation.

## 4. Save the key in a curl configuration file

```sh
(
set +x +a; unset AC_KEY AC_FILE
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
mkdir -p -m 700 ~/.config/brane-activecampaign
chmod 700 ~/.config/brane-activecampaign
umask 077
AC_KEY=; while [ -z "$AC_KEY" ]; do printf 'ActiveCampaign API key (hidden), then Return: '; read -rs AC_KEY || { AC_KEY=; break; }; printf '\n'; case "$AC_KEY" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-]*) AC_KEY= ;; esac; [ ${#AC_KEY} -ge 20 ] || AC_KEY=; done
trap - TSTP
[ -n "$AC_KEY" ] && AC_FILE=activecampaign.curl || AC_FILE=
[ -n "$AC_FILE" ] && command rm -f ~/.config/brane-activecampaign/"$AC_FILE" && printf 'header = "Api-Token: %s"\n' "$AC_KEY" >| ~/.config/brane-activecampaign/"$AC_FILE" && chmod 600 ~/.config/brane-activecampaign/"$AC_FILE" || AC_FILE=
printf 'ActiveCampaign key file: %s\n' "${AC_FILE:-none; this key was not saved}"
)
```

The block is for bash or zsh: in ksh93, `read -rs` would show the key as it is
pasted and save it in the shell's history. The user pastes the whole block and
presses Return. When it asks for the key, the user pastes the key and presses
Return; nothing is shown. The user never pastes the key before the block asks
for it. At the prompt, Control-Z does nothing, and Control-C cancels the block
without saving anything. When bash's `TMOUT`, which hardened servers often
set, ends the wait at the prompt, the block saves nothing. If bash's `TMOUT`
ended the wait after the user had pasted the key but before they pressed
Return, the key is now on their shell's command line, shown: they press
Control-C, not Return, to drop it (Control-U would keep it in the shell's kill
ring, from which Control-Y brings it back), then paste the block again. In
these lines:

- `(` and `)` make the shell read every line before it runs any of them, so
  `read -rs` waits for the key even in a shell that runs pasted lines one at a
  time, such as macOS's bash 3.2; without them, `read` would take the next
  pasted line as the key, and the key pasted afterwards would run as a
  command, shown on the screen and kept in the shell history. They also run
  the block in a subshell, so the key and `umask 077` end with the block, even
  if the user presses Control-C at the prompt;
- the loop around `read -rs` shows what it asks for and asks again after an
  empty line: zsh, the default shell on macOS, waits for Return after a paste,
  while bash 3.2 may already be running the block, so that Return does no
  harm;
- `set +x +a` keeps a shell that traces its commands from showing the key and
  one that exports every variable from handing it to `rm` and `chmod`, and
  `unset` drops any variable of the same names, for this block only;
  `umask 077` makes the files it creates readable only by the user;
- the second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in
  the block only. `set +m` turns off job control in the block, which zsh
  leaves on there when its `POSIX_JOBS` option is set: with job control on,
  `read` fails, and zsh would refuse the trap that follows ("can't trap
  SIGTSTP in interactive shells") and end the block at once, before its
  prompt. `trap '' TSTP` makes Control-Z do nothing while the block waits
  (stopped there and resumed with `fg`, the block would keep waiting while the
  terminal showed what is pasted). `trap - DEBUG` drops a DEBUG trap that the
  block inherited: in bash 5.1 and 5.2 with the `set -T` or `extdebug` option,
  that trap would hand the terminal back to the user's shell after the block's
  `mkdir` and `chmod`, and the block would show its prompt and stop there. Had
  the block ended at once under `POSIX_JOBS`, or stopped at its prompt under
  such a DEBUG trap, a key pasted next would go to the user's shell, on the
  screen and into its history. `ulimit -c 0` keeps the block from writing a
  core file, which would hold the key, if the user's shell allows core files
  and Control-\ ends the block;
- `read -rs` reads the key without showing it, so it appears neither on the
  screen nor in the shell history;
- in the loop, `case` and the length check take a key of at least 20
  characters, each an ASCII letter, a digit or a hyphen, and the loop asks
  again for anything else. A space or a quote would break the file's line, and
  `fg`, typed by a user who takes the block for stopped after Control-Z, or a
  line of the block pasted a second time (the clipboard usually still holds
  it) would otherwise be taken as the key: the block would end, and the key
  pasted next, or the rest of the block, would go to the user's shell. Turned
  down, such lines are read hidden and never run. ActiveCampaign does not
  document the key's format or length, so the check is only this broad. The
  letters are listed one by one, because a range such as `A-Z` can match
  accented letters in some shells and locales; even so, bash with its
  `nocasematch` option set lets through a few other letters whose lowercase
  form is listed, such as the Kelvin sign;
- when `read` fails, as after Control-D, `AC_KEY=` clears what it read and the
  loop ends, so the block saves nothing and an old key file stays as it was;
  zsh would otherwise keep a key pasted without Return before Control-D, and
  the block would save it;
- `trap - TSTP` lets Control-Z stop the block again once it has the key: zsh
  lets `rm` and `chmod` stop at Control-Z while the block ignores it, which
  leaves the block spinning until Control-C; stopped instead, the block
  finishes after `fg`;
- rarely, in zsh 5.9, the shell's prompt does not come back after that `fg`: a
  race in zsh itself, with or without the block's traps. Control-C then ends
  the block, which may have removed the old key file without writing the new
  one, or written the new one without reporting it; running the block again
  saves the key;
- `printf` is built into the shell (zsh and bash), so the key is in no
  program's command line;
- the file holds exactly one line, `header = "Api-Token: ..."`, which curl
  reads with `-K`;
- `command rm -f` first removes an old key file, or a symbolic link in its
  place, so that the new file is a regular file that `umask 077` creates
  readable only by the user, and `command` runs the `rm` program itself, not
  an `rm` alias or function of the user's shell, such as a trash wrapper,
  which could keep the old key file in a trash folder; `>|` writes it even
  when the shell's `noclobber` option is set; and if removing it, writing it
  or `chmod 600` fails, `AC_FILE=` clears the name;
- the last `printf` names the file written or says that no key was saved.

The lines hold no `!`, which zsh, the default shell on macOS, reads as a
history reference in an interactive terminal. The key goes nowhere else: not
into an environment variable for Branespace, a URL, a command line, a prompt
or a conversation. To replace the key later, the user runs the same lines
again.

## 5. Check it

```sh
ls -ld ~/.config ~/.config/brane-activecampaign ~/.config/brane-activecampaign/activecampaign.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-activecampaign/activecampaign.curl https://ACCOUNT.api-us1.com/api/3/users/me
```

The `ls -ld` line shows the two folders and the file themselves. None of the
three lines may start with `l`, a symbolic link, or the key file lives
somewhere else than its path says; the second must show `drwx------` and the
third `-rw-------`, and all three the user's own name as owner. A `~/.config`
that is a link, for example into a folder of dotfiles that is synced or
published, would carry the key file there. In the curl line, the user
replaces `https://ACCOUNT.api-us1.com` with the API URL from step 2. It
prints the user record that belongs to the key, with its username and email
address, and changes nothing. An error ending in `403` means that the key is
wrong or was reset, or that the file has no key line: the user writes it
again (step 4). An error ending in `404` most likely means that no account
has the name in the address: the user compares it with the API URL on the
Developer tab (step 2). On 2026-12-06 a request without a key to a name with
no account answered `404 not found`: every name under `api-us1.com` reaches
ActiveCampaign's servers (inferred from its name service and certificate),
so a mistyped name does not fail with exit code 6. The quotes around
`=https` are needed because zsh, the default shell on macOS, reads a word
that starts with `=` as a command lookup. The file holds a live key, so it
is never pasted into a conversation.

## 6. Tell the Agent the paths and the address

Use only the paths and the address that the user names in a message in this
form, which they keep in their own notes and send at the start of each
conversation:

```text
ActiveCampaign setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-activecampaign/activecampaign.curl
api: https://example.api-us1.com
```

- `curl` is the output of `command -v curl`. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
  `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
  letter case, or a top-level folder whose name starts with a dot, such as
  `/.vol`, which other accounts or removable disks can fill or which lead into
  such folders.
- `config` is the full path of the key file, in the user's home folder,
  without `~`: `/Users/NAME/.config/brane-activecampaign/activecampaign.curl`
  on macOS, or the same under `/home/NAME` on Linux, so that the approval
  dialog shows the real file. The skill accepts no other place.
- `api` is the API URL from step 2, exactly `https://`, the account name and
  `.api-us1.com`, in lower case and without a path such as `/api/3`.

The message holds no key, only the two paths and the address. Restate them in
replies, so that later turns of a long conversation still have them, and ask
for this message again when they are no longer visible.

## 7. First live use

The first time, the user asks the Agent for small steps and compares each
with what ActiveCampaign shows:

1. a setup check, which reads the key's user record;
2. a search for one contact that the user knows;
3. one note on a test contact that the user created in ActiveCampaign
   with an email address of their own, after checking that no automation
   of the account reacts to contact notes;
4. a read of that contact's notes, to see the new note and its marker.

The user writes nothing to real contacts or deals in these tests, keeps the
key out of any report, and deletes the test note in ActiveCampaign
afterwards if they wish.

## Removing access

- In ActiveCampaign, the user resets the key on the Developer tab of the
  dedicated user's settings, or deletes that user (menu names not verified).
  The API reference says that a key reset through the API stops the previous
  key at once; that the button on the Developer tab does the same is not
  verified.
- Then the user deletes the key file:

  ```sh
  rm -f ~/.config/brane-activecampaign/activecampaign.curl
  ```
