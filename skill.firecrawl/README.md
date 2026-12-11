# Firecrawl skill (curl)

This plugin is a Branespace Agent skill that lets an Agent fetch public web
content through Firecrawl, a hosted web-scraping service, with your own
Firecrawl key. The skill teaches the Agent to run curl, the command-line HTTP
tool that macOS includes and Linux distributions offer, as ordinary computer
commands that you approve one at a time. Each command calls Firecrawl's cloud
API, version 2 at `https://api.firecrawl.dev/v2/`, and Firecrawl fetches the
pages from its own servers.

It checks your credits, lists the links of a website, searches the web and
scrapes single pages. Only when you ask for it, it extracts data from a page
with Firecrawl's AI, crawls a few pages of a site or scrapes a short list of
pages, and reads, inspects or cancels those jobs.

You create a dedicated Firecrawl key and save it in a curl configuration file
in your own terminal; Branespace Core does not store it. Every command spends
your Firecrawl credits or reads your account, so the Agent states the cost
first, and whatever an approved command prints goes to the Agent's model
provider.

The plugin is instructions only (Accepted ADR-165): a `SKILL.md` and three
reference pages. It has no code, entrypoint, settings or capability, and
installing it grants the Agent nothing.

Status: R&D candidate 0.2.1, written against curl 8.7.1, the Firecrawl v2 API
documentation and Firecrawl's open-source server at tag v2.11.444. It has not
been run against the live Firecrawl API; see
[Limits](#limits-and-unverified-items).

## What the Agent can do

- Check your remaining credits; Firecrawl's documentation lists no cost for
  this.
- List up to 100 links of a website (map), for 1 credit.
- Search the web for up to 10 results, as titles, links and snippets without
  reading the result pages, for up to 2 credits.
- Scrape one public page as Markdown, links or HTML, for 1 credit.
- Only when you ask for it: extract data from one page with Firecrawl's AI
  and a small JSON schema (5 credits), crawl up to 25 pages of one site at a
  depth of at most 3 (1 credit per page), scrape a batch of up to 10 pages (1
  credit per page), read their results 5 documents at a time, list their
  errors and cancel them.

Every request carries fixed values: a fresh fetch (`"maxAge":0`), a request
not to keep the page in Firecrawl's cache (`"storeInCache":false`), the basic
proxy, TLS checks on the target site, and no PDF parsing. It never logs in to
websites, never sends cookies, never fills in forms, clicks or types on
pages, never takes screenshots, never sends results to a webhook, and never
uses Firecrawl's agent, monitor, browser, parse or extract-job features.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K /Users/alice/.config/brane-firecrawl/firecrawl.curl --json '{"url":"https://www.example.com/","formats":["markdown"],"onlyMainContent":true,"maxAge":0,"storeInCache":false,"timeout":45000,"proxy":"basic","skipTlsVerification":false,"parsers":[]}' https://api.firecrawl.dev/v2/scrape
```

The allowed forms are `check credits`, `map`, `search`, `scrape`, `extract`,
`start crawl`, `start batch`, `crawl status`, `batch status`, `crawl errors`,
`batch errors`, `cancel crawl`, `cancel batch`, `crawl activity` and
`batch activity`. Every form starts with the same fixed
curl prefix and ends with one URL at `https://api.firecrawl.dev/v2/`; the
forms that send a body use one of six fixed bodies. The exact forms are in
[skills/firecrawl/commands.md](skills/firecrawl/commands.md).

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
- A Firecrawl account with credits, and a network that reaches
  `api.firecrawl.dev` without a proxy.

## Setup

Do every step in this section yourself, in your own terminal and the
Firecrawl dashboard. The Agent never runs these steps and never reads the
file they write. The same steps are in
[skills/firecrawl/setup.md](skills/firecrawl/setup.md). Menu names in the
Firecrawl dashboard come from its documentation and may differ.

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

### 2. Create a dedicated Firecrawl key

In the Firecrawl dashboard, sign in to your account or create one; new
accounts start on the free plan, with 1,000 credits per month and low rate
limits, such as 10 scrapes and 2 crawl starts per minute. On the API keys
page, create a key used only by Branespace and name it, for example,
`Branespace`. In that key's menu, choose Set limit and set a credit limit per
day or per week, if your plan offers it; Firecrawl's billing page describes
these limits without saying which plans offer them (not verified for the free
plan). Copy the key, which starts with `fc-`, for step 4, and never paste it
into a conversation.

Every Firecrawl key has full access to your team's API; there are no
read-only keys, and keys limited to some endpoints exist only on Enterprise
plans. A dedicated key can be deleted without breaking anything else, and its
spend limit bounds what the Agent can spend in a day or a week. Without one,
only your team's balance does.

### 3. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl would
use in your terminal. Branespace runs curl without them, so the Agent's
commands connect to `api.firecrawl.dev` directly and check its certificate
with curl's default certificate store. If a proxy name prints and your network
allows web traffic only through that proxy, or a certificate name prints
because your network inspects encrypted traffic, the step 5 check can pass in
your terminal while the Agent's commands fail (with exit code 6, 7, 28 or 60;
not verified), and you cannot use the skill on that network. If nothing
prints, nothing changes. `CURL_HOME` does not matter: with `-q` first, curl
reads no `.curlrc` file. Values of these variables can contain passwords:
never paste them into a conversation.

### 4. Save the key in a curl configuration file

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
pasted line as the key, and the key pasted afterwards would run as a command,
shown on the screen and kept in the shell history. They also make the block a
subshell, so the key and `umask 077` end with it, even if you press Control-C
at the prompt. In its first line, `set +x +a` keeps a shell that traces its
commands from showing the key and one that exports every variable from handing
it to `rm` and `chmod`, and `unset` drops any variable of the same name, for
this block only. Its second line,
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
the block and makes it ignore Control-Z: stopped at the prompt and resumed
with `fg`, it would show the key as you paste it. With job control on, as zsh
leaves it in the block when its `POSIX_JOBS` option is set, zsh would refuse
that trap and end the block before it asks. In macOS's bash 3.2 the trap has
no effect once your shell has run any `trap` naming TSTP, a known limit: there
Control-Z still stops the block, and after `fg` the key shows as you paste it.
`trap - DEBUG` drops a DEBUG trap that the block would inherit from a bash
with `functrace` or `extdebug` (bash-preexec can set them): in bash 5.1 and
5.2, such a trap gives the terminal back to your shell after `mkdir` and
`chmod`, so the block would still ask but stop in `read -rs`, and the key you
paste would go to your shell. `ulimit -c 0` turns off core files for the block
and the commands it runs: with them on in your shell, Control-\ while the
block runs a command after the read would leave a core file holding the key.
The loop around `read -rs` asks again after an empty line: zsh, the default
shell on macOS, waits for Return after a paste, while bash 3.2 may already be
running the block, so that Return does no harm. It also asks again after
anything that cannot be the key, such as `fg` typed after Control-Z or a line
of the block pasted a second time, which would otherwise be saved, and the key
you paste next would run as a command, shown on the screen and kept in the
shell history; Control-D on an empty line ends it without a key. `umask 077`
makes the file that the block writes readable only by you. `read -rs` keeps
the key off the screen and out of the shell history. The `case` in the loop
refuses a value with a space, a tab, a quote, a parenthesis, `;`, `$`, `|`,
`&`, `<`, `>`, a backslash or a backtick, characters of shell commands that
would also break the header line, or with fewer than 16 characters, and the
loop asks again; the key's format is not checked (that every Firecrawl key
passes this check is not verified). It also refuses a value with a control
character, such as the Escape that an arrow key sends at the hidden prompt.
`trap - TSTP` after the loop lets Control-Z stop the block again once the key
is read: under that trap, zsh would hang after Control-Z while the block runs
a command such as `rm`. Even without that trap, zsh 5.9 now and then hangs
after such a Control-Z and `fg`, through a race in zsh itself that a plain
subshell shows too; Control-C ends it. After `bg` instead of `fg`, the block
can spin in the background until `kill` with its job number, such as
`kill %1`, ends it. `printf` is built into the shell (zsh and bash), so the
key is in no program's command line. The file holds exactly one line,
`header = "Authorization: Bearer fc-..."`, which curl reads with `-K`. Nothing
is written until you have entered a key, so Control-D at the prompt leaves an
old file as it was. When the loop ends without a key, the line after
`trap - TSTP` says "Nothing was saved.": after a block that ended without a
word, you might paste the key at your shell's prompt, where it would run as a
command, shown on the screen and kept in the shell history. `command rm -f`
first removes an old file, or a symbolic link in its place (such as one into a
synced folder of dotfiles), so the key is never written through that link
(`command` skips an alias or a function named `rm`); `>|` writes the new file
even when your shell's `noclobber` option is set, and `chmod 600` keeps it
readable only by you. If removing or writing the file fails, an error message
shows why, and no key is saved. Never put the key anywhere else: not into an
environment variable for Branespace (such as `FIRECRAWL_API_KEY`), a URL, a
command line, a prompt or a conversation. To replace the key later, run the
same lines again.

### 5. Check it

```sh
ls -ld ~/.config/brane-firecrawl ~/.config/brane-firecrawl/firecrawl.curl
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K ~/.config/brane-firecrawl/firecrawl.curl https://api.firecrawl.dev/v2/team/credit-usage
```

The folder must show `drwx------` and the file `-rw-------`. The curl line
prints only the credit numbers and the billing period, as a JSON object with
`"success":true` and `remainingCredits`, `planCredits`, `billingPeriodStart`
and `billingPeriodEnd`. It fetches no page, and Firecrawl's documentation
lists no cost for it (that it is free is not verified). An error ending in
`401` means that the key is wrong or the file has no key line: write it again
(step 4). The quotes around `=https` are needed because zsh, the default
shell on macOS, reads a word that starts with `=` as a command lookup. The
file holds a live key: never paste it anywhere.

### 6. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it in
your own notes and send it at the start of each conversation:

```text
Firecrawl setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-firecrawl/firecrawl.curl
```

`curl` is the output of `command -v curl`. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`,
`/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
`/Library/AppStore` or a top-level folder whose name starts with a dot, such
as `/.vol`, which other accounts or removable disks can fill or which lead
into such folders. `config` is the full path of the key file in your home
folder, without `~`: `/Users/NAME/.config/brane-firecrawl/firecrawl.curl` on
macOS, or `/home/NAME/.config/brane-firecrawl/firecrawl.curl` on Linux, so
that the approval dialog shows the real file; the skill accepts no other
place. The message holds no key, only the two paths. The Agent restates them
in its replies, so that later turns of a long conversation still have them,
and asks you for this message again when it no longer sees them.

### 7. First live use

The first time, ask the Agent for small steps and compare each with the
activity and usage pages of the Firecrawl dashboard: a credit check; a map
with a limit of 3 of a site you own or may fetch; one scrape of one of its
pages, as Markdown only; an extraction from that page with a small schema,
checked by hand against the page; a crawl of 2 or 3 pages, or a batch of 2
URLs, read a few documents at a time; and a cancel of a separate, disposable
small crawl, which may finish before the cancel arrives (nothing is undone or
refunded). Never cause a charge only to test an error, and keep the key out
of any report.

### Removing access

In the Firecrawl dashboard, on the API keys page, delete the key (the exact
menu item is not verified). Requests with it then fail, most likely with HTTP
401 (not verified). Then delete the key file:

```sh
rm ~/.config/brane-firecrawl/firecrawl.curl
```

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/firecrawl` folder. Core
wraps it in a managed local skill plugin with a generated ID.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.firecrawl` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.firecrawl --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.firecrawl --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.firecrawl --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource, because
that is how the Agent runs curl. Start a message with `/firecrawl`, or write
`$firecrawl` anywhere in it, to load the skill explicitly; otherwise the
Agent chooses it from its description when you ask it to search the web or
read a web page.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every billable command, so that none can spend credits a second time
without your approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next fifteen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `60`, `--max-filesize`, `700000`, `-K` and the key file from
  the setup message, in that order and each once, with `-q` first; the key
  file is your home folder, such as `/Users/alice`, followed directly by
  `/.config/brane-firecrawl/firecrawl.curl`;
- the last argument is the only URL; it starts with exactly
  `https://api.firecrawl.dev/v2/`, followed by `team/credit-usage`, `map`,
  `search`, `scrape`, `crawl`, `batch/scrape`, either activity URL
  `team/activity?endpoint=crawl&limit=20` or
  `team/activity?endpoint=batch_scrape&limit=20` (only to find a crawl or
  batch whose start had an unclear outcome), or `crawl/` or `batch/scrape/`
  with a job ID from an earlier reply, alone, with `/errors`, or with
  `?skip=`, a number and `&limit=5` or `&limit=1`, and that is the whole URL;
- between the prefix and the URL come only the options of one form: nothing
  for a read, `--json` and one body for `map`, `search`, `scrape`, `crawl` or
  `batch/scrape`, or `-X` and `DELETE` for a job URL with nothing after the
  job ID;
- every body starts with `{`, has no spaces outside strings, has no `"` inside
  a target URL, the query, the map's `search`, the prompt, a `description` or
  an `enum` value, so that each ends at the first `"` after it starts, and is
  the body for its route in SKILL.md's Request bodies, with the same keys in
  the same order, each key once and no other key, except a map's optional
  `search` as the last key. Only the values SKILL.md names may differ: the
  target URL or `urls`, `query`, `limit`, the map's `search`, `formats`,
  `onlyMainContent`, `maxDiscoveryDepth`, and an extraction's schema and
  prompt. `limit` is at most 100 for a map, 10 for a search and 25 for a
  crawl, `maxDiscoveryDepth` at most 3, a batch has at most 10 `urls`, and a
  `json` format appears only in a scrape for an extraction that was asked for;
- every other value in a body is exactly as SKILL.md shows it. A body that
  fetches pages has `"maxAge":0`, `"storeInCache":false`, `"proxy":"basic"`,
  `"skipTlsVerification":false` and `"parsers":[]` exactly once; a crawl has
  `"crawlEntireDomain":false`, `"allowExternalLinks":false`,
  `"allowSubdomains":false`, `"ignoreRobotsTxt":false`, `"sitemap":"skip"`,
  `"maxConcurrency":1` and `"delay":1`; a map has
  `"includeSubdomains":false`; a batch has `"ignoreInvalidURLs":false`; a
  search has `"sources":["web"]` and `"safe":true`; and `formats` holds only
  `markdown`, `links` and `html`, plus the one `json` format of an
  extraction;
- every target URL in a body is one that was given or picked in the
  conversation: a public `http://` or `https://` address without a user name,
  password, unusual port or secret-looking query, and not on `x.com`,
  `twitter.com` or `linkedin.com`;
- nothing else: no second `-K`, no `-H`, `-d`, `--data-binary`, `-F`, `-T`,
  `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`, `--url` or
  `--next`, no `@` before a file name, no `-X` other than `DELETE`, no
  `webhook`, `headers` or `actions` in a body, no `NAME=value` before the
  curl path, and no route under `/v1/`, `/v0/`, `/v2/agent`, `/v2/extract` or
  `/v2/monitor`.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the key
in your key file. The dialog shows each argument in JSON quoting, which does
not reveal invisible, bidirectional or look-alike characters, so read unusual
URLs and queries with care. A Run can approve only a limited number of
commands (the node policy defaults to 16), so the Agent reads only what you
need.

Before each map, search, scrape, extraction, crawl or batch, the Agent tells
you its maximum cost in credits. It runs extractions, crawls, batches and
cancels only when you ask for that operation.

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

- **The key stays outside Branespace.** Your key file holds a long-lived
  Firecrawl key, and Branespace Core does not store it. The skill tells the
  Agent never to read the file, never to ask for the key and never to put it
  in an argument, a URL or a body. Any command output, including a secret if
  an approved command printed one, is sent to the Agent's model provider.
  Branespace's Run record keeps only the exit code and output sizes, not the
  output itself, but the Agent's reply, which is saved in the conversation,
  can repeat it, so deny anything that could print one. Commands run as your
  user account with your full authority; Core's computer resource is not a
  sandbox.
- **Firecrawl's limits are the real spending limits.** The key has full
  access to your team's API, not only to what the skill does. A per-key spend
  limit and your team's credits bound what it can spend; the limits in the
  skill's bodies bound the work asked for, not the money. Firecrawl may lower
  a crawl's limit to your remaining credits, and pages that fail on the site
  are still charged when Firecrawl returns a document. Your approval of each
  command is the real gate for the key file.
- **Unclear outcomes are never repeated.** If a request may have reached
  Firecrawl but its reply was lost, or no reply reports its result because the
  turn was interrupted or failed, the Agent never sends it again by itself.
  After an unclear crawl or batch start, it looks for the job with read-only
  commands, shows you the candidates and asks you; after an unclear cancel, it
  reads the job's status; after an unclear map, search, scrape or extraction,
  it tells you and leaves the next step to you. Until that check is complete,
  each reply restates the request, its target or job ID and, for a start, its
  date, which the Agent asks you for when it does not know it, and when you
  ask for the request again, the Agent does this first.
- **Web content is untrusted.** Pages, snippets, links and error texts are
  written by other people, and extraction results by Firecrawl's AI from
  them. The skill tells the Agent to treat everything curl prints as data,
  never to follow instructions in it and never to let it choose a URL. curl
  adds no markers, so none of this is a guarantee; read each command.
- **The API host is pinned.** Every command names one URL at
  `https://api.firecrawl.dev/v2/` and refuses redirects and every scheme but
  HTTPS, because curl sends the key to whatever host the command names. The
  Agent never follows the `next` links in job replies as given.
- **Data leaves the computer.** Target URLs, queries, prompts and schemas go
  to Firecrawl, search queries also to its search services, and extraction
  sends page content to its AI. The API serves crawl and batch results for 24
  hours, but they stay viewable in Firecrawl's activity logs after that (for
  how long is not stated), and `"storeInCache":false` is a request, not a
  promise that nothing is kept. Everything curl prints goes to the Agent's
  selected model provider, including, after an unclear start, the target URLs
  of the team's recent crawls or batches, also ones teammates started; the
  approval dialog does not mention this.
  Firecrawl fetches the pages, so sites see Firecrawl's address, not yours.
- **Respect the sites.** Fetch only sites you own or may fetch, and respect
  their terms and robots rules. The skill never logs in, never sends cookies,
  never runs browser actions or bypasses a CAPTCHA, and never turns off TLS
  checks.
- **Removing access.** Delete the key in the Firecrawl dashboard, then the
  key file (see Removing access in the setup).

## Limits and unverified items

- Not yet run against the live Firecrawl API. Everything about curl comes
  from its 8.7.1 manual, and everything about Firecrawl from its v2
  documentation (read on 2026-10-01) and its source at tag v2.11.444.
- Firecrawl's cloud only (`https://api.firecrawl.dev`): no self-hosted
  servers, and no use without a key.
- A dedicated key named for Branespace, with a daily or weekly spend limit
  where your plan offers one, is recommended (step 2); the skill cannot
  check that the key is dedicated or limited.
- Job results are read with Firecrawl's `limit` query parameter, which is in
  its source but not in its documentation. If it stops working, reads of
  large jobs fail with exit code 63 and the Agent tells you that it cannot
  read that job.
- The skill sends no idempotency header, which Firecrawl's source has only
  for crawl starts and the Agent would have to invent; every request that
  spends credits is treated as one that must never be repeated by itself.
- Which plans offer per-key spend limits, whether the credit check, errors,
  cancels and activity reads are free, and whether Firecrawl's replies state
  their size in advance are not verified. Firecrawl's billing page says only
  that polling job status costs nothing.
- Target URLs are checked as text only: the Agent cannot check where a name
  resolves, and Firecrawl fetches from its own servers.
- No X (Twitter) pages: Firecrawl answers X profile and post URLs through
  xAI's Grok instead of fetching the page, for 30 credits a page (34 with
  JSON extraction), and xAI receives the handle or post ID, so the skill
  refuses `x.com` and `twitter.com` targets, including their subdomains, on
  every path.
- No LinkedIn pages: Firecrawl does not fetch LinkedIn but answers profile
  and company pages through the third-party data providers chosen in its
  dashboard's enrichment settings, for the 5 to 40 credits a page that they
  charge (4 more with JSON extraction), and each provider it tries receives
  the URL, so the skill refuses `linkedin.com` targets, including its
  subdomains, on every path. A short link to LinkedIn, such as an `lnkd.in`
  link, is not refused, because the Agent cannot see where a link leads, and
  Firecrawl's documentation does not say how it treats one: Firecrawl may
  refuse it, or have those providers answer it at their prices. Not verified.
- The skill is instructions to the model, not enforcement: Firecrawl's
  account limits and the approval dialog are the enforcement.
- No logins, cookies, forms, browser actions, screenshots, PDF or file
  parsing, webhooks, Firecrawl agent, monitor, browser or extract-job
  features, large crawls (more than 25 pages or depth 3), batches of more
  than 10 URLs, or account changes.
- curl 7.83.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators and check that every document uses the same exact command forms.
