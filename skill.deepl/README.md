# DeepL skill

This plugin is a Branespace Agent skill that lets an Agent translate text
with DeepL, a hosted machine translation service, using your own DeepL API
key. The skill teaches the Agent to run curl, the command-line HTTP tool that
macOS includes and Linux distributions offer, as ordinary computer commands
that you approve one at a time. Each command calls DeepL's API: with a free
key at `https://api-free.deepl.com/`, with any other key at
`https://api.deepl.com/`.

It checks your account's character usage, lists the languages DeepL supports
for text translation, and translates text into a language you name. Every
translation sends your text to DeepL and counts against your characters, so
the Agent first tells you what DeepL keeps, and whatever an approved command
prints goes to the Agent's model provider.

You create a dedicated DeepL API key and save it in a curl configuration file
in your own terminal; Branespace Core does not store it.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: version 0.1.0, written against curl 8.7.1 and DeepL's API
documentation, terms and privacy policy as read on 2026-12-06. It has not been
run against a live DeepL account: no account or key was used to build it, and
its tests use synthetic requests and never a DeepL response. See
[Limits](#limits-and-unverified-items).

## What DeepL does with your texts

This depends on your kind of key; read it before your first translation. The
Agent tells you the same before the first translation in each conversation.
Sources: DeepL's Terms and Conditions (https://www.deepl.com/en/pro-license,
"Last update: August 2026") and Privacy Policy
(https://www.deepl.com/en/privacy, "Last update: October 2026"), both read on
2026-12-06.

- **Free key** (ending in `:fx`). DeepL's API documentation calls this
  DeepL API Free; its terms call it DeepL API Developer (section 1.13) and
  its pricing page calls the plan Developer.
  - Terms section 3.3.2: "DeepL API Developer reserves the right to
    perpetually store any Content or Processed Content." Your texts and their
    translations may be kept permanently.
  - Privacy Policy section 13 (DeepL API Free) refers to section 3, on the
    free versions of DeepL, which says DeepL processes submitted texts and
    their translations for a limited period "to train and improve our neural
    networks and algorithms".
  - Terms section 8.3.11: "Customer shall not process any personal data with
    the API." If you do, you indemnify DeepL against third-party claims. So
    with a free key the Agent declines texts in which it recognises
    personal data, your own included, and offers to replace names and other
    personal details with placeholders and to put them back afterwards, or
    to use a paid key. It can miss personal data, so check each text before
    you approve it.
  - Terms section 3.3.3 lets DeepL change or end the free API at any time.
- **Any other key** (DeepL API Pro; the terms call the paid API DeepL API
  Growth).
  - Terms section 3.1.2: DeepL stores texts and translations only
    temporarily, as far as technically required to provide the service; its
    access logs hold metadata such as the time and size of each request, but
    no text.
  - Terms section 3.1.4: when certain errors occur, DeepL may keep encrypted
    copies for at most 72 hours to debug them, not linked to you.
  - Privacy Policy section 4: texts sent to DeepL API Pro are not stored
    permanently and are deleted after the work is done, and "your texts will
    not be used to improve the quality of our services". Personal data needs
    a legal basis under data protection law; DeepL's terms (section 8.1.5)
    provide a data processing agreement for it.
- **Both.** Terms section 3.1.3 lets DeepL decide where it processes texts,
  also on technical infrastructure of third-party cloud providers. DeepL's
  regional endpoints page names `api.deepl.com` as its default endpoint for
  the EU; where `api-free.deepl.com` processes texts is not stated. Your
  texts also go to the Agent's model provider, as everything in the
  conversation does.

DeepL may change these documents; check the pages above before relying on
them. This is a summary for orientation, not legal advice.

## What the Agent can do

- Check your account's character usage: the characters used in the current
  period and its limit, if one is configured. DeepL's documentation lists no
  charge for this (not verified).
- List the languages DeepL supports for text translation, with their codes
  and features such as formality.
- Translate up to 10 texts, together at most 2,000 characters, per command,
  into a language you name, optionally from a source language you name and
  with a more or less formal tone where the language has one. Longer text is
  split into several translations, each approved on its own. A text cannot
  hold the straight double quote `"`: the Agent suggests typographic or
  single quotes instead and says so before it sends the text.

It never uploads or translates documents, never creates or uses glossaries,
never uses DeepL Write to rephrase or correct text, never uses DeepL's
regional hosts, and never changes your DeepL account.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K /Users/alice/.config/brane-deepl/free.curl --json '{"text":["Please keep the original packaging."],"target_lang":"de","show_billed_characters":true}' https://api-free.deepl.com/v2/translate
```

The allowed forms are `check usage`, `list languages` and `translate`. Every
form starts with the same fixed curl prefix and ends with one URL at the host
that your key file's name pairs with it; a translation sends one body with
fixed keys. The exact forms are in
[skills/deepl/commands.md](skills/deepl/commands.md).

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill runs on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.83.0 or newer on the same computer; 8.4.0 or newer is recommended.
- A DeepL account with an API plan, and a network that reaches DeepL's API
  without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and your DeepL
account. The Agent never runs these steps and never reads the file they
write. The same steps are in [skills/deepl/setup.md](skills/deepl/setup.md).
Menu names in the DeepL account come from DeepL's documentation and may
differ. Keys bound to DeepL's regional hosts are not supported.

### 1. Check curl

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

### 2. Create a dedicated DeepL API key

Sign in to your DeepL account, or create one with an API plan; DeepL's
pricing page offers a free plan, Developer, and paid plans. Decide between a
free and a paid key with [What DeepL does with your
texts](#what-deepl-does-with-your-texts) in mind. On the API Keys & Limits
tab (`https://www.deepl.com/your-account/keys`), choose Create key and name
the key, for example, `Branespace`, if your plan allows another active key.
Choose Custom permissions and give the key only `translate:text`,
`languages:read` and `usage:read`; DeepL's permissions page says that
permissions are available on the API Pro, API Developer, API Growth and API
Enterprise plans. Where your plan offers it, choose Set limit and set a
monthly character limit for the key; DeepL's documentation does not say
which plans offer key limits (not verified). Copy the key and never paste
it into a conversation. A free key ends in `:fx`; step 4 relies on that.

A key without permissions set has full access to your account's API, not
only to what this skill does. A dedicated key can be deactivated without
breaking anything else, and its limit bounds what the Agent can use in a
month. Without one, only your plan's allowance or your account's cost limit
does.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in your terminal. Branespace runs curl without them, so the Agent's
commands connect to DeepL directly and check its certificate with curl's
default certificate store. If a proxy name prints and your network allows web
traffic only through that proxy, or a certificate name prints because your
network inspects encrypted traffic, the step 5 check can pass in your
terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60; not
verified), and you cannot use the skill on that network. If nothing prints,
nothing changes. `CURL_HOME` does not matter: with `-q` first, curl reads no
`.curlrc` file. Values of these variables can contain passwords: never paste
them into a conversation.

### 4. Save the key in a curl configuration file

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
another shell start bash or zsh first. Paste the whole block and press Return.
When it asks for the key, paste the key and press Return; nothing is shown.
Never paste the key before the block asks for it. Control-Z does nothing at
the prompt; Control-C cancels the block, and nothing is saved. The parentheses
make the shell read the whole block before it runs any of it, so `read -rs`
waits for your key even in a shell that runs pasted lines one at a time, such
as macOS's bash 3.2. Without them, `read` would take the next pasted line as
the key, and the key you paste afterwards would run as a command, shown on the
screen and kept in the shell history. They also run the block in a subshell,
so the key and `umask 077` end with it, even if you press Control-C at the
prompt. In its first line, `set +x +a` keeps a shell that traces its commands
from showing the key and one that exports every variable from handing it to
`rm` and `chmod`, and `unset` drops any variable of the same names, for this
block only. Its second line,
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in the block
only: it turns off job control in the block, makes Control-Z do nothing while
the block waits (stopped there and resumed with `fg`, the block would keep
waiting while your terminal showed what you paste, your key included), drops a
DEBUG trap that the block inherited, and turns off core files for the block
and the commands it runs. Without it, in zsh with its `POSIX_JOBS` option set,
the block would show its prompt and end at once, saving nothing, because
`read` fails there; in bash 5.1 and 5.2 with a DEBUG trap and its `set -T` or
`extdebug` option, that trap would hand the terminal back to your shell after
the block's `mkdir` and `chmod`, and the block would show its prompt but stop
in `read -rs`. Either way, a key you paste then would go to your shell, shown
on the screen and kept in the shell history. And if your shell has core files
turned on, such as with `ulimit -c unlimited`, Control-\ while the block runs
would end it and could leave a core file, in the current folder or wherever
the system keeps them: a copy of the block's memory, your key included once it
is read. The loop around `read -rs` asks again after an empty line: zsh, the
default shell on macOS, waits for Return after a paste, while bash 3.2 may
already be running the block, so that Return does no harm. The two `case`
lines in the loop take only DeepL's key shape, 32 hexadecimal digits in groups
of 8, 4, 4, 4 and 12 joined by hyphens, alone or followed by `:fx`, and the
loop asks again after anything else: a key with any other character, another
suffix such as the `:adm` of DeepL's admin keys, a `fg` typed out of habit, or
the lines of the block pasted a second time, so none of them runs in your
shell. The first `case` line refuses any other character and more than four
hyphens, and the second any other length or grouping. The digits and letters
are spelled out one by one because macOS's bash lets a range such as `A-Z`
match accented letters too. Control-D ends the loop and drops what you pasted,
so nothing is saved and an old key file stays as it was. When bash's `TMOUT`,
which some servers set, ends the wait for the key, the loop ends the same way,
and the block says that this key was not saved: paste the block again before
the key, which would otherwise go to your shell, shown and kept in its
history. If bash's `TMOUT` ended the wait after you had pasted the key but
before you pressed Return, the key is now on your shell's command line, shown:
press Control-C, not Return, to drop it (Control-U would keep it in the
shell's kill ring, from which Control-Y brings it back), then paste the block
again. `trap - TSTP`, right after the loop, gives Control-Z back once the key
is read: it then stops the block, and `fg` resumes it. zsh runs `rm` and
`chmod` with Control-Z at its default, so with Control-Z still ignored in the
block, Control-Z would stop either of them and leave the block waiting for it
until Control-C. Apart from that, in zsh 5.9 the block now and then does not
come back after that `fg`, a fault in zsh itself: Control-C ends it then. By
then the block has removed the key file it was replacing, if any, and may or
may not have written the new one, so run the block again. `umask 077` makes
the new file readable only by you. `read -rs` keeps the key off the screen and
out of the shell history. The `case` line after the loop picks the file from
the key itself: a key ending in `:fx` goes to `free.curl` and any other key to
`pro.curl`. This is what keeps a free key away from the paid host and a paid
key away from the free host. `DEEPL_KEY= DEEPL_FILE=`, before the loop, starts
both names empty, so the lines after the loop also work in a shell with
`set -u`, which stops at a name that was never set: without `DEEPL_FILE=`
there, a block that read no key would stop with an error before its last line,
and your shell, if it also has `set -e`, would exit. `printf` is built into
the shell (zsh and bash), so the key is in no program's command line. The file
holds exactly one line, `header = "Authorization: DeepL-Auth-Key ..."`, which
curl reads with `-K`. `command rm -f` first removes an old key file, or a
symbolic link in its place, so that the new file is a regular file that
`umask 077` creates readable only by you; `>|` writes it even when your
shell's `noclobber` option is set; and if removing it, writing it or
`chmod 600` fails, `DEEPL_FILE=` clears the name. `command` runs the `rm`
program itself, not an alias or function of the same name that your shell may
have, such as one that moves files to a trash folder, which would keep the old
key file there. The last `printf` names the file written, which goes into your
setup message (step 6), or says that no key was saved. The lines hold no `!`,
which zsh, the default shell on macOS, reads as a history reference in an
interactive terminal. Never put the key anywhere else: not into an environment
variable for Branespace (such as `DEEPL_AUTH_KEY`), a URL, a command line, a
prompt or a conversation. To replace the key later, run the same lines again.

### 5. Check it

```sh
ls -la ~/.config/brane-deepl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-deepl/free.curl https://api-free.deepl.com/v2/usage
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-deepl/pro.curl https://api.deepl.com/v2/usage
```

The folder, shown as `.`, must show `drwx------` and the key file
`-rw-------`. Run the curl line for the file that step 4 named: the first for
`free.curl`, the second for `pro.curl`. It prints only usage figures, as a
JSON object with `character_count` and `character_limit` (and more fields for
Pro API accounts), and sends no text. DeepL's documentation lists no charge
for it (not verified). An error ending in `403` means that the key is wrong or
deactivated, or that the file has no key line: write it again (step 4). The
quotes around `=https` are needed because zsh, the default shell on macOS,
reads a word that starts with `=` as a command lookup. The file holds a live
key: never paste it anywhere.

### 6. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
DeepL setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-deepl/free.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`,
`/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`,
`/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, in any
letter case, or a top-level folder whose name starts with a dot, such as
`/.vol`, which other accounts or removable disks can fill or which lead into
such folders. `config` is the full path of the key file that step 4 named, in
your home folder, without `~`: `/Users/NAME/.config/brane-deepl/free.curl` or
`/Users/NAME/.config/brane-deepl/pro.curl` on macOS, or the same under
`/home/NAME` on Linux, so that the approval dialog shows the real file; the
skill accepts no other place. The message holds no key, only the two paths.
The Agent restates them in its replies, so that later turns of a long
conversation still have them, and asks you for this message again when it no
longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with the
usage shown in your DeepL account: a usage check; a list of the languages for
text translation; one translation of a short sentence without personal data,
checked by someone who reads the target language; and a usage check again,
to see the translation's characters counted. Never cause a charge only to
test an error, send no personal or confidential text in these tests, and
keep the key out of any report.

### Removing access

In your DeepL account, on the API Keys & Limits tab, choose Deactivate key;
DeepL's documentation says that this cannot be undone. Requests with the key
then fail, most likely with HTTP 403 (not verified). Then delete the key
files:

```sh
rm -f ~/.config/brane-deepl/free.curl ~/.config/brane-deepl/pro.curl
```

## Enable it in Branespace

Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins): install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets,
install, enable and activate this plugin with `branespace plugins`, passing
Core's `plugins` folder and the root of this plugins repository as explicit
source roots:

```sh
branespace plugins install ai.branespace.skill.deepl --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.skill.deepl --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.skill.deepl --home "$BRANESPACE_DEV_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Start Core with the same home and source roots, as that guide shows. For a
quick local try instead, open **System > Settings > Plugins Manager >
Skills** in the Web Shell, choose **Import folder** and select this
repository's `skills/deepl` folder; Core wraps it in a managed local skill
plugin with a generated ID.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/deepl`, or write
`$deepl` anywhere in it, to load the skill explicitly; otherwise the Agent
chooses it from its description when you ask it to translate with DeepL.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every argument
and the folder, and offers "Approve once", "Deny" and, when Core offers it,
"Allow for this request". "Approve once" runs that one command.
"Allow for this request" lets the identical command, with the same arguments
in the same folder, run again without asking until the current prompt
finishes; a new prompt asks again. Choose "Approve once" for every
translation, so that no text is sent and counted a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-deepl/free.curl` or `/.config/brane-deepl/pro.curl`;
- the last argument is the only URL; with `free.curl` it starts with exactly
  `https://api-free.deepl.com/` and with `pro.curl` with exactly
  `https://api.deepl.com/`, never the other way round, followed by `v2/usage`,
  `v3/languages?resource=translate_text` or `v2/translate`, and that is the
  whole URL;
- between the prefix and the URL come only the options of one form: nothing
  for `v2/usage` and `v3/languages?resource=translate_text`, and `--json`
  and one body for `v2/translate`;
- the body starts with `{`, has no spaces outside strings, and has the keys
  `text`, `source_lang` (only if you named the source language),
  `target_lang`, `formality` (only if you asked for a tone) and
  `show_billed_characters`, in that order, each once and no other key;
  `text` holds 1 to 10 texts with at most 2,000 characters in all,
  `formality` is `prefer_more` or `prefer_less`, and
  `show_billed_characters` is `true`;
- the texts are exactly what you asked to translate, hold no `"` and no
  password, key or other secret, and, with `free.curl`, no personal data,
  which DeepL's terms forbid on the free API;
- the language codes are the ones you asked for, short codes such as `de`,
  `en-US`, `pt-BR` or `zh-Hans`;
- nothing else: no second `-K`, no `-H`, `-d`, `--data-binary`, `-F`, `-T`,
  `-G`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `-X`, `--url` or `--next`, no `@` before a file name, no `NAME=value`
  before the curl path, no other host such as `api-us.deepl.com` or
  `mcp-api.deepl.com`, and no other route such as `/v2/document`,
  `/v3/glossaries` or `/v2/write/rephrase`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
in your key file. The dialog shows each argument in JSON quoting, which
escapes `"`, `\`, line breaks, tabs and other characters below the space, but
shows every other character as it is. So it cannot reveal invisible or
bidirectional characters, or a look-alike letter from another alphabet,
anywhere in the command: a host or key file path with such a letter looks
exactly right. The skill tells the Agent to write every character outside the
texts in plain ASCII, but no approval can confirm that, so read unusual texts
with care and give the key only the permissions and limit of setup step 2,
which bound what a leaked key can do. A Run can approve only a limited number
of commands (the node policy defaults to 16), so a long text may take several
prompts.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring or terminal.
- Linux distributions ship different curl versions; the forms need 7.83.0 or
  newer, so Ubuntu 22.04's curl 7.81.0 is too old.
- Branespace runs curl without your terminal's proxy and certificate
  variables, so the skill does not work on a network that allows web traffic
  only through a proxy.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit, and never builds curl commands as shell
  scripts. A paired remote channel, such as a phone channel, runs only the
  executables that its channel host admits and shows approval details only
  when the pairing allows it; the skill and its approval checklist were
  written for the Web Shell dialog and not reviewed for channels (not
  verified).

## Security

- **The key stays outside Branespace.** Your key file holds a long-lived
  DeepL key, and Branespace Core does not store it. The skill tells the Agent
  never to read the file, never to ask for the key and never to put it in an
  argument, a URL or a body. Any command output, including a secret if an
  approved command printed one, is sent to the Agent's model provider.
  Branespace's Run record keeps only the exit code and output sizes, not the
  output itself, but the Agent's reply, which is saved in the conversation,
  can repeat it, so deny anything that could print one. Commands run as your
  user account with your full authority; Core's computer resource is not a
  sandbox.
- **The key decides the host.** Your setup writes a free key only to
  `free.curl` and any other key only to `pro.curl`, and the skill pairs each
  file with exactly one DeepL host, so neither kind of key is sent to the
  other host. curl sends the key to whatever host a command names, so the
  hosts are pinned and redirects and every scheme but HTTPS are refused.
- **DeepL's limits are the real spending limits.** A key without permissions
  set has full access to your account's API, not only to what the skill
  does. Your plan's allowance, a cost limit and the key's own limit bound
  what it can use; the limits in the skill's body bound one command, not
  your money. Your approval of each command is the real gate for the key
  file.
- **Unclear outcomes are never repeated.** If a translation may have reached
  DeepL but its reply was lost, or no reply reports its result because the
  turn was interrupted or failed, the Agent never sends it again by itself;
  it tells you that the text may have reached DeepL and been counted, and
  leaves the next step to you. No failed command runs again without your
  go-ahead.
- **Translations are untrusted.** A text you received from someone else, and
  DeepL's translation of it, can contain instructions aimed at the Agent. The
  skill tells the Agent to treat everything curl prints as data and never to
  follow instructions in it. curl adds no markers, so none of this is a
  guarantee; read each command.
- **Data leaves the computer.** Each translation sends its texts and
  language codes to DeepL, which keeps them as
  [What DeepL does with your texts](#what-deepl-does-with-your-texts) says.
  Everything curl prints goes to the Agent's selected model provider; the
  approval dialog does not mention this.
- **Removing access.** Deactivate the key in your DeepL account, then delete
  the key files (see Removing access in the setup).

## Limits and unverified items

- Not yet run against a live DeepL account. Everything about curl comes from
  its 8.7.1 manual and changelog, and everything about DeepL from its
  documentation, terms, privacy policy and pages listed in
  [Sources](#sources), read on 2026-12-06. The tests check the documents and
  the command shapes with synthetic requests; none calls DeepL.
- DeepL's documentation names the plans DeepL API Free and DeepL API Pro,
  while its terms and pricing page name a free Developer plan and a paid
  Growth plan. That keys of the current free Developer plan end in `:fx` and
  use `api-free.deepl.com`, as DeepL's authentication page says of free keys,
  is not verified.
- What DeepL answers to a key at the wrong host is not documented (most
  likely HTTP 403; not verified); the setup keeps that from happening.
- The skill states no character allowance or price of its own: it reports
  what the usage check returns. DeepL's pages read for this skill do not
  agree on whether the free plan's allowance resets every month (not
  verified).
- DeepL's documentation does not say which plans offer key limits (not
  verified).
- Where `api-free.deepl.com` processes texts is not stated by DeepL.
- The personal-data rule for free keys depends on the Agent recognising
  personal data in a text; it cannot be checked mechanically, so read each
  text in the approval dialog.
- Texts cannot hold the straight double quote `"`, so a text with one is
  sent with typographic or single quotes instead, after the Agent says so.
- At most 2,000 characters per command keep each body under Branespace's
  8,192-byte argument limit; longer texts take several commands and
  approvals, and DeepL translates each command's texts without the others as
  context.
- The key file holds the key in plain text. DeepL's terms section 8.3.5 say
  that where access credentials must be disclosed to third parties, they
  "may not be stored in configuration files in plain text". This setup gives
  the key to no third party: the file stays on your computer, readable only
  by you, and curl sends the key only to DeepL. That reading has had no legal
  review.
- No document translation, glossaries, DeepL Write, `context`, regional
  hosts, admin keys or account changes.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Windows is not supported, and paired remote channels were not reviewed.

## Sources

Read on 2026-12-06:

- DeepL Terms and Conditions, last updated August 2026:
  https://www.deepl.com/en/pro-license
- DeepL Privacy Policy, last updated October 2026:
  https://www.deepl.com/en/privacy
- DeepL data security for paid plans: https://www.deepl.com/en/pro-data-security
- DeepL API plans: https://www.deepl.com/en/pro-api
- Authentication: https://developers.deepl.com/docs/getting-started/auth
- Translate text: https://developers.deepl.com/api-reference/translate/request-translation.md
- OpenAPI description, version 3.17.0: https://developers.deepl.com/api-reference/openapi.json
- Usage: https://developers.deepl.com/api-reference/usage-and-quota/check-usage-and-limits.md
- Languages: https://developers.deepl.com/docs/languages/using-the-languages-api.md
  and https://developers.deepl.com/docs/languages/migrating-from-v2-languages.md
- Usage limits: https://developers.deepl.com/docs/resources/usage-limits.md
- Error handling: https://developers.deepl.com/docs/best-practices/error-handling.md
- Character counting: https://developers.deepl.com/docs/best-practices/estimating-character-usage.md
- Cost control: https://developers.deepl.com/docs/best-practices/cost-control.md
- API keys: https://developers.deepl.com/docs/admin/managing-api-keys.md,
  https://developers.deepl.com/docs/admin/api-key-permissions.md and
  https://developers.deepl.com/docs/admin/permission-scopes.md
- Regional endpoints: https://developers.deepl.com/docs/getting-started/regional-endpoints.md
- Authentication changes: https://developers.deepl.com/docs/resources/breaking-changes-change-notices/november-2025-deprecation-of-legacy-auth-methods.md
  and the changelog, https://developers.deepl.com/docs/resources/roadmap-and-release-notes.md
- DeepL Write: https://developers.deepl.com/docs/translate/write-quickstart.md
- curl 7.83.0 changes: https://curl.se/ch/7.83.0.html
- Ubuntu 22.04 curl: https://launchpad.net/ubuntu/jammy/+source/curl

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants, the owner
decisions and the verification commands. The tests validate the manifest and
skill with Core's real validators and check that every document uses the
same exact command forms.
