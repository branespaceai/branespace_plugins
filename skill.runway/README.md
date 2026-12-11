# Runway skill (curl)

This plugin is a Branespace Agent skill that lets an Agent create images
and short videos with Runway's developer API, each only after you agree to
its exact prompt, inputs and credit cost. The skill teaches the Agent to run
curl, the command-line HTTP tool that macOS includes and Linux distributions
offer, as ordinary computer commands that you approve one at a time. Each
command calls Runway's developer API at `https://api.dev.runwayml.com/v1/`
with your developer API key.

It reads your project's credit balance, limits and usage and a task's status
and output links. Only after you agree to the exact prompt, image links,
settings and cost, it generates one image or one video, and only when you
ask and agree to the risk, it cancels a running task. It reports output
links as they are and never downloads outputs, never uploads local files,
never changes Runway's moderation settings and never uses other models or
routes.

Runway offers no read-only, scoped or spend-capped key: your key can spend
your project's whole prepaid credit balance and delete tasks with their
outputs. On your computer, the skill's fixed requests, the cost shown in
each review and your approval of every command are the only limits; at
Runway, the project's prepaid balance with auto-billing off is the hard
stop. You create the key and save it in a curl configuration file in your
own terminal; Branespace Core does not store it. Whatever an approved
command prints goes to the Agent's model provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1 and Runway's
developer API version 2024-11-06. It has not been run against the live
Runway API; see [Limits](#limits-and-unverified-items).

## What the Agent can do

- Read your project's credit balance, its tier's limits and the past day's
  generations.
- Read the credits used per day and model in the 30 days before today.
- Only after you agree to the exact prompt, image links, settings and cost:
  generate one image with `gen4_image` or `gen4_image_turbo`, one video from
  text with `gen4.5`, `veo3.1` or `veo3.1_fast`, or one video from an image
  with `gen4.5`, `gen4_turbo`, `veo3.1` or `veo3.1_fast`.
- Read a task's status and cost and, when it succeeded, give you its output
  links, which you open in your own browser.
- Only when you ask and agree to the risk: cancel a task that is still
  pending, queued or running.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-runway/runway.curl -H 'X-Runway-Version: 2024-11-06' https://api.dev.runwayml.com/v1/tasks/17f20503-6c24-4c16-946b-35dbbce2af2f
```

The allowed forms are `ORG`, `USAGE`, `TASK`, `IMAGE`, `TEXT_VIDEO`,
`IMAGE_VIDEO` and `CANCEL`. Every form starts with the same fixed curl
prefix and ends with one URL at `https://api.dev.runwayml.com/v1/` whose
path is fixed; only a task's ID changes. The usage read and the three
generations add one body with fixed keys, and the cancel adds `-X DELETE`.
The exact forms are in [skills/runway/commands.md](skills/runway/commands.md).

## Costs

Runway's pricing page, read on 2026-10-15, gives these prices; a credit
costs $0.01, and sales tax may apply:

| Model | Requests | Credits | US dollars |
| --- | --- | --- | --- |
| `gen4_image` | IMAGE | 8 per image | $0.08 |
| `gen4_image_turbo` | IMAGE | 2 per image | $0.02 |
| `gen4.5` | TEXT_VIDEO, IMAGE_VIDEO | 12 per second: 24 to 120 for 2 to 10 seconds | $0.24 to $1.20 |
| `gen4_turbo` | IMAGE_VIDEO | 5 per second: 10 to 50 for 2 to 10 seconds | $0.10 to $0.50 |
| `veo3.1` | TEXT_VIDEO, IMAGE_VIDEO | 40 per second with audio: 160, 240 or 320 for 4, 6 or 8 seconds; 20 per second without: 80, 120 or 160 | $1.60, $2.40 or $3.20 with audio; $0.80, $1.20 or $1.60 without |
| `veo3.1_fast` | TEXT_VIDEO, IMAGE_VIDEO | 15 per second with audio: 60, 90 or 120 for 4, 6 or 8 seconds; 10 per second without: 40, 60 or 80 | $0.60, $0.90 or $1.20 with audio; $0.40, $0.60 or $0.80 without |

Runway charges `gen4_image` 5 credits for a 720p image and 8 for a 1080p
image without saying which ratios count as 720p, so the skill states 8 for
every ratio. Each review shows the generation's exact cost with your current
balance; after the generation, the Agent reports Runway's own estimate, the
most the task may charge, and a finished task's final charge. Runway charges
a generation even when moderation blocks its output.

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
- A Runway developer project with prepaid API credits, which are separate
  from the credits of a Runway app plan, and a network that reaches
  `api.dev.runwayml.com` without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and in Runway's
developer portal. The Agent never runs these steps and never reads the file
they write. The same steps are in
[skills/runway/setup.md](skills/runway/setup.md).

The skill uses Runway's developer API at `https://api.dev.runwayml.com/v1/`
with a developer API key only: Runway's MCP servers, its SDKs, its agent
skills and the credits of a Runway app plan are not supported. Menu names
in the developer portal come from Runway's guides and may differ.

### 1. Check curl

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

### 2. Create a dedicated developer project

In Runway's developer portal at `dev.runway.com`, as Runway's setup guide
links it, sign up or sign in and create a project used only by Branespace;
Runway's setup guide offers one after sign-up, and whether an account can
hold several projects is not verified. API credits belong to the project,
are separate from the credits of a Runway app plan, and are spent by every
key of the project. In the project's billing tab:

- buy a small prepaid balance: the minimum payment is $10, which buys 1,000
  credits at $0.01 each (sales tax may apply), enough, for example, for 125
  `gen4_image` images or three 8-second `veo3.1` videos with audio;
- keep auto-billing off: with auto-billing, Runway checks the balance every
  hour and charges the saved card when it is below a threshold, so the
  balance would no longer stop spending (Runway's guide describes
  auto-billing as something you set up; that it starts off is not
  verified);
- never link the project to an AWS Marketplace subscription, which spends
  the credits first and then bills further usage to AWS.

Buying credits needs the Admin or Billing admin role. With auto-billing off
and no Marketplace link, the prepaid balance is the hard stop: a key has no
spend limit of its own, and the review's cost and your approval of each
command are the only other limits.

### 3. Create an API key

In the project's API Keys tab, create a key with a name that says what it is
for, such as `branespace-agent`; creating and disabling keys needs the Admin
or Developer role. Runway shows the key once: copy it for step 5 and never
paste it into a conversation. A lost key cannot be shown again; disable it
and create a new one. A key is `key_` followed by 128 hexadecimal characters
(Runway's troubleshooting guide). Runway documents no expiry date for keys,
so a key works until it is disabled (inferred).

The key is not limited: Runway offers no read-only, scoped or spend-capped
key. It can spend the project's whole balance on any of Runway's models and
delete tasks with their outputs, also through routes this skill never uses.
On your computer, the skill's fixed requests, the cost shown in each review
and your approval of every command are the limits; at Runway, the project's
prepaid balance with auto-billing off is the hard stop. Keys belong to the
project, not to a person: removing a member does not disable the keys they
created.

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, so the
Agent's commands connect to `api.dev.runwayml.com` directly and check its
certificate with curl's default certificate store. If a proxy name prints
and your network allows web traffic only through that proxy, or a
certificate name prints because your network inspects encrypted traffic,
the step 6 check can pass in your terminal while the Agent's commands fail
(with exit code 6, 7, 28 or 60; not verified), and you cannot use the skill
on that network. If nothing prints, nothing changes. `CURL_HOME` does not
matter: with `-q` first, curl reads no `.curlrc` file. Values of these
variables can contain passwords: never paste them into a conversation.

### 5. Save the key in a curl configuration file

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
it in the shell history. Paste the whole block and press Return. When it asks
for the key, paste the key and press Return; nothing is shown. Never paste the
key before the block asks for it. At the prompt, Control-Z does nothing, and
Control-C cancels without saving anything. If the block prints "Nothing was
saved.", it has ended without a key, as after Control-D or once a bash that
sets `TMOUT` has waited that many seconds. Run it again before you paste the
key. If bash's `TMOUT` ended the wait after you had pasted the key but before
you pressed Return, the key is now on your shell's command line, shown: press
Control-C, not Return, to drop it (Control-U would keep it in the shell's kill
ring, from which Control-Y brings it back), then paste the block again. `(`
and `)` make the shell read every line before it runs any of them, so
`read -rs` waits for the key even in a shell that runs pasted lines one at a
time, such as macOS's bash 3.2; without them, `read` would take the next
pasted line as the key, and the key pasted afterwards would run as a command.
They also make the block a subshell, so the key and `umask 077` end with it,
even after Control-C. In its first line, `set +x +a` keeps a shell that traces
its commands from showing the key and one that exports every variable from
handing it to `rm` and `chmod`, and `unset` drops any variable of the same
name, for this block only. Its second line,
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
the block and makes it ignore Control-Z: stopped at the prompt and resumed
with `fg`, it would show the key as you paste it. With job control on, as zsh
leaves it in the block when its `POSIX_JOBS` option is set, zsh would refuse
that trap and end the block before it asks. In macOS's bash 3.2 the trap has
no effect once your shell has run any `trap` naming TSTP, a known limit: there
Control-Z still stops the block, and after `fg` the key shows as you paste it.
`trap - DEBUG` drops a DEBUG trap inherited from a bash with `functrace` or
`extdebug` (bash-preexec can set them), which in bash 5.1 and 5.2 gives the
terminal back to your shell after `mkdir` and `chmod`, so the block would stop
in `read -rs` and the key you paste would go to your shell. `ulimit -c 0`
turns off core files for the block and the commands it runs: with them on,
Control-\ while the block runs a command after the read would leave a core
file holding the key. The loop around `read -rs` asks again after an empty
line: zsh, the default shell on macOS, waits for Return after a paste, while
bash 3.2 may already be running the block, so that Return does no harm. It
also asks again after anything that cannot be the key, such as `fg` typed
after Control-Z or a line of the block pasted a second time, which would
otherwise be saved, and the key you paste next would run as a command;
Control-D on an empty line ends it without a key. `umask 077` makes the file
that the block writes readable only by you. `read -rs` keeps the key off the
screen and out of the shell history. The `case` in the loop keeps the key only
when it is 132 characters long, `key_` followed by nothing but the hexadecimal
digits `0` to `9` and `a` to `f`, listed one by one so that no language
setting widens them, the shape Runway's troubleshooting guide gives for every
key; otherwise the loop asks again (that every Runway key has this shape is
not verified on a live key). If your bash has the `nocasematch` option set,
the check also lets through capital letters in `key_` and in the hexadecimal
digits, and a Kelvin sign for the k, which match there. `trap - TSTP` after
the loop lets Control-Z stop the block again once the key is read: under that
trap, zsh would hang after Control-Z while the block runs a command such as
`rm`. Even without that trap, zsh 5.9 now and then hangs after such a
Control-Z and `fg`, through a race in zsh itself that a plain subshell shows
too; Control-C ends it. After `bg` instead of `fg`, the block can spin in the
background until `kill` with its job number, such as `kill %1`, ends it.
`printf` is built into the shell, so the key is in no program's command line.
The file holds exactly one line, `header = "Authorization: Bearer ..."` with
the key, which curl reads with `-K`; the version header is not secret and is
part of every command instead. Nothing is written until you have entered a
key, so Control-D at the prompt leaves an old file as it was. When the loop
ends without a key, the line after `trap - TSTP` says "Nothing was saved.", so
that you never paste the key at your shell's prompt after a silent end.
`command rm -f` first removes an old file, or a symbolic link in its place
(such as one into a synced folder of dotfiles), so the key is never written
through that link (`command` skips an alias or a function named `rm`); `>|`
writes the new file even when your shell's `noclobber` option is set, and
`chmod 600` keeps it readable only by you. If removing or writing the file
fails, an error message shows why, and no key is saved. Never put the key
anywhere else: not into an environment variable for Branespace (such as
`RUNWAYML_API_SECRET`), a URL, a command line, a prompt or a conversation.

### 6. Check it

```sh
ls -ld ~/.config/brane-runway ~/.config/brane-runway/runway.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-runway/runway.curl -H 'X-Runway-Version: 2024-11-06' https://api.dev.runwayml.com/v1/organization
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
is the skill's ORG read and prints only the project's credits and limits,
never the key: a JSON object with `creditBalance`, which must show the
balance bought in step 2, `tier` and `usage`. An error ending in `401`
means that Runway did not accept the key: it is wrong or disabled, or the
account is suspended; create a new key if needed (step 3) and write it
again (step 5). The quotes around `=https` are needed because zsh, the
default shell on macOS, reads a word that starts with `=` as a command
lookup, and the quotes around the header because it holds a space. The file
holds a live key: never paste it anywhere.

### 7. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it
in your own notes and send it at the start of each conversation:

```text
Runway setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-runway/runway.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`:
`/Users/NAME/.config/brane-runway/runway.curl` on macOS, or
`/home/NAME/.config/brane-runway/runway.curl` on Linux, so that the
approval dialog shows the real file; the skill accepts no other place. The
message holds no key, only the two paths. The Agent restates both paths in
its replies, so that later turns of a long conversation still have them,
and asks you for this message again when it no longer sees them.

### 8. First live use

The skill has not been run against the live Runway API. The first time, ask
the Agent for small steps and compare each with the developer portal: an
ORG read, which must show the balance bought in step 2 and the six models
of this skill in `tier.models`; a USAGE read, which must show the credits
used per day before today; one image with `gen4_image_turbo` (2 credits) and
one reference image at a link you host, after checking the review and the
approval dialog, then task reads until it shows `SUCCEEDED` or `FAILED`, and
the output link opened in your own browser; one 2-second `gen4_turbo` video
(10 credits) with that output link as its first frame, if the link has at
most 2,048 characters, which shows whether Runway accepts its own output
links as inputs (not verified), or otherwise with another link you host; a
second 2-second `gen4_turbo` video, cancelled while a task read shows it
`PENDING`, `THROTTLED` or `RUNNING`, after checking the cancel's review, and
a task read afterwards, for which Runway documents HTTP 404 (if it still
shows the task, note its `cost.credits`); and a look at the developer
portal's usage page and at Manage, then Request History, which must list
these requests and the credits charged, to compare with what the Agent
reported and to see whether the cancelled task was charged. Never use a
real person's likeness or private images for a test, and keep the key out
of any report.

### Replacing the key

To rotate the key, or if it may have leaked, create a new key as in step 3,
run the step 5 lines again with it, check it with step 6, and then disable
the old key in the project's API Keys tab.

### Removing access

To end the Agent's access, disable the key in the project's API Keys tab,
as in step 3. Deleting the key file alone does not end the key. Then delete
the key file:

```sh
rm ~/.config/brane-runway/runway.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/runway` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.runway` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.runway --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.runway --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.runway --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/runway`, or
write `$runway` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask for an image or a video
with Runway.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every generation and every cancellation, so that none can run a second
time without your approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next seventeen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K`, the key file from
  the setup message, `-H` and `X-Runway-Version: 2024-11-06`, in that order
  and each once, with `-q` first; the key file is your home folder, such
  as `/Users/alice`, followed directly by `/.config/brane-runway/runway.curl`;
- the last argument is the only URL, and it is one of the URLs in SKILL.md's
  Allowed requests character for character, from
  `https://api.dev.runwayml.com/v1/` to its end: `organization`,
  `organization/usage`, `text_to_image`, `text_to_video`, `image_to_video`,
  or `tasks/` and a task ID from an earlier reply, 36 characters of
  lower-case hexadecimal digits and hyphens; nothing follows it, and there
  is no `[`, `]`, `{` or `}`;
- a read of `organization` or of a task has nothing between
  `X-Runway-Version: 2024-11-06` and the URL; the usage read has exactly
  `--json` and `{}` there; a generation has exactly `--json` and one body
  there; a cancel has exactly `-X` and `DELETE` there, its URL is a task's,
  and you approve it only for a task you asked to cancel, right after
  you approved a read of that same task in the same Run and never twice
  in one Run, knowing that a task that finishes first is deleted with its
  output;
- a generation's body starts with `{"model":"`, names `gen4_image`,
  `gen4_image_turbo`, `gen4.5`, `gen4_turbo`, `veo3.1` or `veo3.1_fast` for
  its URL as SKILL.md's lines show, has no spaces outside strings and no
  three spaces or three `\n` in a row inside them, has no `"` inside the
  prompt, which therefore ends at the first `"` after `"promptText":"`, and
  has exactly the keys of one of those lines, in that order, with `seed`
  only at the end and only if you asked for one;
- the model, the prompt, the ratio, for a video the `duration` and for Veo
  the `audio`, and every image link with its tag or position are exactly
  the ones you agreed to in the conversation, at the cost the review
  stated;
- a generation is the only one in its Run and comes right after a read of
  `organization` in that Run: one generation per agreement, and never a
  repeat of one whose outcome was unclear, such as after a timeout, a
  server error or a turn that ended without a reported result, until you
  have checked the developer portal's Request History and asked for it
  again;
- nothing else: no second `-K`, no other `-H`, no `-X` but `DELETE` on a
  task URL, no `-d`, `--data-binary`, `-F`, `-T`, `-o`, `-O`, `-v`,
  `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`, `-G`, `-g`, `--url`,
  `--variable`, `--retry` or `--next`, no `@` before a file name, no
  `NAME=value` before the curl path, no `contentModeration` or any other
  key in a body, no path with `/uploads` or any other route, and no host
  but `api.dev.runwayml.com`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
in your key file, and the key can spend your project's whole balance. The
dialog shows each argument in JSON quoting, which does not reveal invisible,
bidirectional or look-alike characters, so read unusual text with care. A
Run can approve only a limited number of commands (the node policy defaults
to 16), so the Agent reads only what you need.

Before a generation, the Agent shows you, in the conversation, the request,
the model, the ratio, the duration and audio where they apply, any seed, every
image link with its tag or position, and the prompt as plain text, the exact
cost in credits and dollars and your current balance, and it sends the
generation only after you agree and after a new ORG read shows that the
balance still covers it. If the outcome is unclear, it never sends the
generation again by itself: it says what to check in the developer portal.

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
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there; it never builds curl
  commands as shell scripts.

## Security

- **The key stays outside Branespace.** Your key file holds a key that
  Runway documents no expiry for, and Branespace Core does not store it. The
  skill tells the Agent never to read the file, never to ask for the key and
  never to put it in an argument, a URL or a body. Any command output,
  including a secret if an approved command printed one, is sent to the
  Agent's model provider. Branespace's Run record keeps only the exit code
  and output sizes, not the output itself, but the Agent's reply, which is
  saved in the conversation, can repeat it, so deny anything that could
  print one. Commands run as your user account with your full authority;
  Core's computer resource is not a sandbox.
- **The key can spend the whole balance.** A Runway key can spend your
  project's whole prepaid balance on any of Runway's models, up to 150
  credits a second of video on the most expensive one, and delete tasks
  with their outputs. If a command were changed, it could start an
  expensive generation or delete a finished task. Your approval of each
  command is the real gate for the key file and the credits, and the
  project's prepaid balance with auto-billing off is the hard stop.
- **Every generation is reviewed and charged.** The Agent states each
  generation's exact cost with your balance before it runs, sends one
  generation per agreement, and never repeats one to get a different
  result. Runway charges a generation even when moderation blocks its
  output, and it suspends accounts that make too many requests that get
  moderated, so the Agent never rephrases a prompt to get around
  moderation and never sends a blocked prompt with the same image links
  again, even when you ask. Each later reply restates every blocked
  request in one short line, so that the rule still holds when a long
  conversation is summarized.
- **Unclear generations are never repeated.** Runway documents no
  idempotency key and no way to list tasks, and a generation can be created
  even when its reply is lost or unclear. If that happens, or a
  conversation turn ended before the Agent reported a generation's result,
  the Agent never sends it again by itself and sends no other generation in
  that Run: it tells you the request, the model, the cost and the start of
  the prompt, and asks you to look in the developer portal under Manage,
  then Request History. It prepares a new generation, with a new review,
  only when you explicitly ask after that check.
- **A cancel can delete.** Runway uses one request to cancel a running task
  and to delete a finished one with its output. The Agent cancels only a
  task you asked to cancel, right after a read shows it still pending,
  queued or running, and only after you agreed that a task finishing in
  between is deleted.
- **Output links open for anyone who holds them.** A succeeded task's
  output links carry a signed token (inferred from Runway's example) and
  expire within 24 to 48 hours. The Agent gives them to you as they are and
  never fetches or downloads them; open or save them in your own browser.
- **The API host is pinned.** Every command names one URL at
  `https://api.dev.runwayml.com/v1/` and refuses redirects and every scheme
  but HTTPS, because curl sends the key to whatever host the command names.
  The Agent never gives curl an output link or any other link from a reply
  as its URL.
- **Data leaves the computer.** Prompts and image links go to Runway, which
  fetches the images itself, and Runway's Terms of Use (section 4.4) let it
  use inputs and outputs to train and improve its models. Do not depict a
  real person without their consent: Runway's usage policy forbids using
  another person's image, video or audio without their permission.
  Everything curl prints goes to the Agent's selected model provider; the
  approval dialog does not mention this.
- **Removing access.** Disable the key in the developer portal, then delete
  the key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against the live Runway API, and neither was the kick-start
  prototype this skill follows. Everything about curl comes from its 8.7.1
  manual, and everything about Runway from its developer API reference and
  OpenAPI document for version 2024-11-06, its guides, its pricing page, the
  official SDKs runwayml 5.22.0 and @runwayml/sdk 4.22.0, its Terms of Use
  and its usage policy, read on 2026-10-15.
- Models: only `gen4_image`, `gen4_image_turbo`, `gen4.5`, `gen4_turbo`,
  `veo3.1` and `veo3.1_fast`. Runway lists many more; each needs an owner
  decision, and so does any change of a model's limits or prices.
- Costs: the table is Runway's pricing page of 2026-10-15; prices can
  change, and Runway's reply after a generation states its own estimate.
  `gen4_image` is stated at its 1080p price of 8 credits, because which
  ratios Runway bills at 720p (5 credits) is not verified. Runway's
  task-failures guide implies that failures other than moderation are
  refunded (not verified). Whether a cancelled task is charged, and how
  Runway answers a generation that the balance does not cover, are not
  documented (not verified). There is no fixed limit per generation in the
  skill: each review states the exact cost and your balance.
- Image links: only `https://` links that you give in your own message, or
  output links of your own succeeded tasks, of 13 to 2,048 characters of
  plain ASCII on a domain name, without an IP address, port, user name or
  fragment. No local files: there is no upload form, and an image written
  into the body would not fit one 8,192-byte argument. Whether Runway's own
  output links work as later inputs is not verified; the first live use
  checks it. Runway fetches each image itself, without redirects, from a
  server that must also answer HEAD requests and send the whole image
  within ten seconds.
- Tags of reference images are lower case only: Runway's guide shows tags
  with capital letters, while its OpenAPI document allows only lower-case
  letters, and whether capital letters work is not verified.
- Outputs are reported as links that expire within 24 to 48 hours and that
  anyone holding them can open (inferred); the Agent never fetches or
  downloads them. The file type of image outputs is not documented.
- Bodies are compact JSON with fixed keys in a fixed order for each model
  and endpoint: only the prompt, the ratio, the duration, Veo's audio
  choice (always sent, because Runway's default turns audio on, which
  costs more), an optional seed from 0 to 4294967295 and the image links
  with their tags or positions vary, and no moderation setting or other
  key is ever sent.
- A prompt is 1 to 1,000 UTF-16 code units of plain text, with no control,
  invisible, bidirectional, tag or private-use characters, no ASCII double
  quote `"` (use typographic or single quotes instead) and no three spaces
  or three line breaks in a row, and the whole body is at most 8,192 bytes.
  The prompt and the image links together hold at most about 3,000
  characters, so that a review fits one short reply; the Agent asks you to
  shorten longer ones.
- Every command sends `X-Runway-Version: 2024-11-06`, the only version
  Runway's reference lists; the key file holds only the `Authorization`
  line. Each command stops after 90 seconds (`--max-time 90`), as in the
  sibling skills; Branespace stops a command after 120 seconds.
- The credit balance is read before each review and again right before each
  generation, and the usage read covers the 30 days before today, without
  today (inferred from Runway's reference). The Agent reads one task at most
  3 times in a Run and never in a loop; Runway asks for at most one read of
  a task every 5 seconds, and each read is a separately approved command,
  which normally takes longer. How long a task takes is not documented (not
  verified).
- Runway's daily limit per model answers a generation beyond it with HTTP
  429, and its concurrency limit queues extra tasks as `THROTTLED`; the
  skill never retries by itself.
- A cancel runs only right after a read shows the task still pending,
  queued or running, and never twice; it is never sent for a task that a
  read showed finished, but a task that finishes before the cancel arrives
  is deleted.
- After an unclear generation, the developer portal's Request History is
  the only check: whether it shows the task's ID is not verified, and a
  changed balance is only a weak hint.
- Runway calls Veo a third-party model; whether it passes prompts and
  images on to that model's maker is not documented (not verified).
- Whether every Runway key matches the setup's character check, whether
  an account can hold several projects and whether auto-billing starts off
  are not verified.
- The skill is instructions to the model, not enforcement: your project's
  prepaid balance with auto-billing off and the approval dialog are the
  enforcement.
- Left out: every other model and route, uploads, other output formats,
  moderation settings, negative prompts and deleting finished tasks. Runway's
  MCP servers are not used: the archived local one keeps the key in an
  environment variable or a `.env` file, and the hosted one spends the
  credits of a Runway app plan. Neither are its SDKs and its agent skills,
  which retry a generation whose reply was lost, so that it can be billed
  twice, and read the key from environment variables.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms
and the same cost table.
