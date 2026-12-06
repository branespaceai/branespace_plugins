# QuickBooks Online skill (curl)

This plugin is a Branespace Agent skill that lets an Agent read your
QuickBooks Online company's records and summary reports and, only in a
sandbox company and only after you agree to the exact change, create or edit
estimates. The skill teaches the Agent to run curl, the command-line HTTP
tool that macOS includes and Linux distributions offer, as ordinary computer
commands that you approve one at a time. Each command calls Intuit's
QuickBooks Online Accounting API with a one-hour access token of your own
Intuit app, which you renew with the bundled helper in your own terminal.

It reads the company's details and settings, customers, vendors, items,
accounts, invoices, estimates, bills and payments, and profit and loss,
balance sheet, trial balance and cash flow reports for dates you give. In a
sandbox company only, after you agree to the exact change, it edits an
estimate's message to the customer, private note or expiration date or creates
a simple estimate. It never sends or emails anything, never creates invoices
or payments, never voids or deletes anything, never moves money and never
writes to a production company.

Intuit offers no read-only scope for the Accounting API: the token can do
everything in the company. On your computer, the skill's fixed requests and
your approval of every command are the only limits. You register the Intuit
app, connect the company and renew the sign-in in your own terminal;
Branespace Core does not store your tokens or keys. Whatever an approved
command prints goes to the Agent's model provider. Read
[Intuit's terms](#intuits-terms) before you use a production company.

The plugin is instructions (Accepted ADR-165) plus one helper program for
your own terminal: a `SKILL.md`, three reference pages and
`tools/qbo_session.py`. It has no entrypoint, settings or capability, the
Agent never runs the helper, and installing the plugin grants the Agent
nothing.

Status: R&D candidate 0.2.0, written against curl 8.7.1 and the Accounting
API's minor version 75. It has not been run against Intuit; see
[Limits](#limits-and-unverified-items).

## What the Agent can do

- Read the company's details and settings.
- Read one customer, vendor, item, account, invoice, estimate, bill or
  payment by its ID, or list them 25 at a time: all of them, by name, by
  date, by document number, by customer or vendor, or the open invoices and
  bills.
- Run a profit and loss, balance sheet, trial balance or cash flow report
  for at most 184 days that you give, on an accrual or a cash basis.
- Only in a sandbox company and only after you agree to the exact change: edit
  an estimate's message to the customer, private note or expiration date, or
  create an estimate with 1 to 10 lines of service or non-inventory items.

Every command it runs has this shape, shown here as a plain command line for
display only, not for pasting into a shell (the approval dialog shows each
argument in quotes):

```text
/usr/bin/env /usr/bin/curl -q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K /Users/alice/.config/brane-quickbooks/sandbox-9130355047398462.curl -H 'Accept: application/json' --url-query minorversion=75 https://sandbox-quickbooks.api.intuit.com/v3/company/9130355047398462/estimate/177
```

The allowed forms are `COMPANY`, `PREFS`, `READ`, `QUERY`, `PROFIT_LOSS`,
`BALANCE_SHEET`, `TRIAL_BALANCE`, `CASH_FLOW`, `UPDATE` and `CREATE`. Every
form starts with the same fixed curl prefix, adds `--url-query` pairs with
fixed names and ends with one URL on the QuickBooks host of the config
file's environment; the two writes add one body. The exact forms are in
[skills/quickbooks/commands.md](skills/quickbooks/commands.md).

## Intuit's terms

Intuit's Developer Terms, as read on 2026-10-15, say in section 3.1(j) that
Intuit's APIs may not be used to build an MCP server "or substantially
similar direct-access interface" that lets a third-party AI application,
assistant or agent platform reach User Data through a developer's app
without Intuit's prior written permission, and they name Intuit's own MCP
Server as the way for users to connect AI applications to their company.
This skill lets an agent platform, Branespace with the Agent and its model
provider, read your company's data through your own app, which that clause
may cover; that reading is yours to make, and it is not settled here.
Section 8.2(h) makes the developer, here you, answer for breaches by such a
platform; section 3.1(e) forbids using the data to train or develop AI
models; section 3.1(i) requires your own registered app; and section 8.2(f)
asks for User Data to be deleted within 30 days after a disconnect, while
the conversation history and the model provider keep copies of what the
Agent read. Using this skill with a production company is your decision and
responsibility; the skill makes no claim that any use complies with Intuit's
terms, and whether a sandbox company's sample data counts as User Data is
not settled.

## Requirements

- Branespace Core with plugin skills (ADR-165) and the first-party Agentic
  Engine, used from a Web Shell conversation. Native and function-tool
  conversation Agent Profiles both receive skills.
- A computer resource for the Agent Profile. Core's local computer resource
  plugins run on macOS (`ai.branespace.provider.computer.local_macos`), Linux
  (`ai.branespace.provider.computer.local_linux`) and Windows
  (`ai.branespace.provider.computer.local_windows`); this skill runs on
  macOS and Linux (see [Platforms](#platforms)).
- curl 7.87.0 or newer on the same computer; 8.4.0 or newer is recommended.
- Python 3.9 or newer for the helper, and on Linux `secret-tool` with an
  unlocked Secret Service keyring.
- Your own Intuit developer app and a QuickBooks Online company, a sandbox
  company for any write, and a network that reaches Intuit's hosts without
  a proxy.

## Setup

Do every step in this section yourself, in your own terminal and in Intuit's
developer portal. The Agent never runs these steps, never runs, reads or
changes the helper and never reads the files it writes. The same steps are
in [skills/quickbooks/setup.md](skills/quickbooks/setup.md).

The skill uses Intuit's QuickBooks Online Accounting API with your own
Intuit developer app only: Intuit's hosted and local MCP servers, its
command-line tool, community tools and third-party gateways are not
supported. Menu names in Intuit's developer portal come from Intuit's guides
and may differ.

### 1. Check curl and python3

```sh
curl --version
command -v curl
python3 --version
```

The skill's commands need curl 7.87.0 or newer: 7.87.0 added `--url-query`,
7.82.0 added `--json`, and from 7.83.0 on curl stops with exit code 26 when
the `-K` file cannot be opened, where curl 7.82.0 carries on and sends the
request without the token, with no warning under the skill's `-sS`. curl
8.4.0 or newer stops oversized responses more reliably; the skill was
written against curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Ubuntu
22.04 ships curl 7.81.0, which is too old, and the skill has no other form
for it. If your curl is older than 7.87.0, install a newer one, such as
Homebrew's, which Homebrew keeps off the `PATH` (on a Mac with Apple
silicon at `/opt/homebrew/opt/curl/bin/curl`), and name its path in
step 8. The helper needs Python 3.9 or newer, and on Linux also
`secret-tool` at `/usr/bin/secret-tool` (in Debian and Ubuntu, the package
`libsecret-tools`) with an unlocked Secret Service keyring:

```sh
command -v secret-tool
```

Python from python.org on macOS can check Intuit's certificate only after
you have run its Install Certificates command once; until then the helper
says so and sends nothing.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

### 2. Create the Intuit app

At `developer.intuit.com`, sign in or sign up and create an app for
QuickBooks Online with the Accounting scope,
`com.intuit.quickbooks.accounting`, and no other. Intuit's terms
(section 3.1(i)) require your own app: never use another person's client
ID, secret or tokens, and never ask anyone for theirs. The app has
Development keys, which reach only sandbox companies, and Production keys,
which reach only real companies. Getting Production keys needs Intuit's app
assessment questionnaire, also for a private app, and an annual security
assessment.

The Accounting scope is not limited: Intuit offers no read-only scope, so a
token of this app can create, change, void, delete and email transactions
in the company, also through requests that this skill never sends. Only a
QuickBooks Online administrator can connect an app to a company.

For the sign-in through `authorize` (step 6, sandbox only), add exactly
`http://localhost:8765/callback` to the app's Development redirect URIs.
Never paste the keys, tokens or the "Copy for AI" output of Intuit's
developer portal into a conversation.

### 3. Choose the company

A sandbox company is a test company with sample data that Intuit gives each
developer account (up to 10, each valid for two years); its realm ID is in
the developer portal's sandbox list, and the skill writes estimates only
there. A production company is a real one: the skill only reads it, only
after you have read [Intuit's terms](#intuits-terms) and decided, with the
app's Production keys. Whether Intuit's OAuth 2.0 Playground issues tokens
for Production keys is not verified. Production reads count against the
monthly limit of your developer workspace (500,000 on Intuit's free tier,
then refused).

### 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in your terminal. Branespace runs curl without them, and the
helper ignores proxies as well and refuses to contact Intuit while
`SSL_CERT_FILE`, `SSL_CERT_DIR` or `SSLKEYLOGFILE` is set (the last would
write the keys of its encrypted requests to a file). If a proxy name prints
and your network allows web traffic only through that proxy, or a certificate
name prints because your network inspects encrypted traffic, the step 7 check
can pass in your terminal while the Agent's commands fail (with exit code 6,
7, 28 or 60; not verified), and you cannot use the skill on that network.
Values of these variables can contain passwords: never paste them into a
conversation.

### 5. Save the helper and the app's keys

```sh
mkdir -p -m 700 ~/.config/brane-quickbooks
chmod 700 ~/.config/brane-quickbooks
cp PLUGIN/tools/qbo_session.py ~/.config/brane-quickbooks/qbo_session.py
chmod 600 ~/.config/brane-quickbooks/qbo_session.py
python3 ~/.config/brane-quickbooks/qbo_session.py credentials sandbox
```

PLUGIN is the absolute path of this plugin's folder, `skill.quickbooks`, in
your copy of the plugins repository. Read the helper before you run it: it
uses only Python's standard library, sends requests only to Intuit's token
and revocation addresses, writes only in `~/.config/brane-quickbooks` and
refuses to run without a terminal. The `credentials` line asks for the
client ID and secret of the app's Development keys at hidden prompts and
saves them in the keyring; for a production company, run it again with
`production` and the Production keys. Secrets reach the keyring tools on
standard input and Intuit inside HTTPS requests that Python sends itself, so
they are in no command line and no shell history, and the helper never
prints them. On macOS each saved item trusts no app, so each read shows a
Keychain dialog: click Allow, never Always Allow, and deny any
`brane-quickbooks` dialog that your own run did not just cause (whether
`security` accepts that empty list on its standard input, and whether the
dialog appears, are not verified). On Linux, any program of your session
can read an item while the keyring is unlocked, so there your approval of
each command is the only guard: deny any `secret-tool` command (the
helper's `secret-tool` calls have run only against a stub; not verified).

### 6. Connect the company

Either through Intuit's OAuth 2.0 Playground, for a sandbox or a production
company:

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py connect sandbox
```

For a production company, first add
`https://developer.intuit.com/v2/OAuth2Playground/RedirectUrl` to the app's
Production redirect URIs: third parties report that the Playground then
issues tokens for Production keys (not verified).

At `https://developer.intuit.com/app/developer/playground`, select the app
or sandbox company and the Accounting scope, choose Get authorization code,
which also shows the Realm ID, and then Get tokens. Run the `connect` line,
paste the realm ID and the refresh token at its hidden prompts, never the
access token, and close the Playground: the helper saves the refresh token
and refreshes once to get its own access token. Never press the
Playground's Refresh Access Token for that company again: Intuit asks for
refreshes one at a time, and two holders of one refresh token break that
rule. Never run the Playground's Get Curl command, which puts the token in
a command line and your shell history. Each `connect` takes new tokens:
after a failed refresh, choose Get authorization code and Get tokens again
first.

Or, for a sandbox company only, through Intuit's sign-in page:

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py authorize sandbox
```

Open the address it prints, sign in, choose the sandbox company and allow
access. Your browser then fails to open `http://localhost:8765/callback`,
where nothing listens: copy the whole address from its address bar and
paste it at the hidden prompt (that browsers keep the address there is
inferred). The helper checks that the address answers its own sign-in, then
exchanges the code once.

Either way, the helper saves the refresh token in the keyring first, then
writes `~/.config/brane-quickbooks/sandbox-REALM.curl` with mode 600,
replacing the old file in one step, with exactly one line,
`header = "Authorization: Bearer ..."` with an access token that lasts one
hour. REALM is the company's realm ID; a production company's file starts
with `production-` instead.

### 7. Check it

```sh
ls -ld ~/.config/brane-quickbooks ~/.config/brane-quickbooks/sandbox-REALM.curl
python3 ~/.config/brane-quickbooks/qbo_session.py status sandbox REALM
curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K ~/.config/brane-quickbooks/sandbox-REALM.curl -H 'Accept: application/json' --url-query minorversion=75 https://sandbox-quickbooks.api.intuit.com/v3/company/REALM/companyinfo/REALM
```

With REALM replaced, the folder must show `drwx------` and the file
`-rw-------`. The `status` line prints the file's age and how long the
saved sign-in lasts, without reading the keyring or contacting Intuit. The
curl line is the skill's COMPANY read and prints only the company's
details, never the token: a JSON object with `CompanyInfo`, whose
`CompanyName` must be the company you chose. An error ending in `401` means
that the access token expired or was revoked: run the refresh of
[Before each working session](#before-each-working-session). The quotes
around `=https` are needed because zsh, the default shell on macOS, reads a
word that starts with `=` as a command lookup, and the quotes around the
header because it holds a space. The file holds a live token: never paste
it anywhere.

### 8. Tell the Agent the paths

The Agent uses only the paths you name in a message in this form; keep it
in your own notes and send it at the start of each conversation:

```text
QuickBooks setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-quickbooks/sandbox-9130355047398462.curl
```

`curl` is the output of `command -v curl`, or the path of the newer curl
from step 1. The skill refuses a curl under
`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
`/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
`/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
starts with a dot, such as `/.vol`, which other accounts or removable disks
can fill or which lead into such folders. `config` is the full path of a
file from step 6,
without `~`: `/Users/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on
macOS, or `/home/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on
Linux, so that the approval dialog shows the real file. Each company has its
own `config` line; a production company's starts with `production-`. The
skill accepts no other place. The message holds no token, only the paths.
The Agent restates them in its replies, so that later turns of a long
conversation still have them, and asks you for this message again when it
no longer sees them.

### 9. First live use

The skill has not been run against Intuit. The first time, in a sandbox
company only, ask the Agent for small steps and compare each with
QuickBooks: a COMPANY read, which must show the sandbox company's name; a
PREFS read, noting `UsingSalesTax`, which decides whether creates can pass
the gate; the first page of customers and their count; a profit and loss
for one month on an accrual basis and a balance sheet as of that month's
last day, compared with the same reports in QuickBooks; an edit of one
`Pending` estimate's private note, after checking
the review and the approval dialog, then a read that must show the new note
and a newer `SyncToken`; if the gate passes, one estimate with one line,
then the date query that must find its marker, and a look at the estimate in
QuickBooks, where you delete it afterwards; and a `status` in your terminal
and a refresh before the hour is over. Note how large the replies were and
anything that differed, never use a production company for the first live
use, and keep tokens out of any report.

### Before each working session

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py refresh sandbox REALM
```

The access token lasts 60 minutes, so run this before each working session
and again when the Agent reports HTTP 401. Intuit gives a new refresh token
about every 24 hours, after which the old one stops working; the helper
saves the new one in the keyring before it writes the config file. A
refresh token unused for 100 days expires, and every connection ends at the
latest five years after it began. The helper holds a lock, so two
refreshes never run at once, and it never repeats a failed refresh: after a
failure, connect the company again (step 6). When the helper says that Intuit
could not be reached and nothing was sent, the refresh never left your
computer: run it again later.

### Replacing the keys

If the client secret may have leaked, replace the app's keys in Intuit's
developer portal, run the `credentials` line of step 5 again with the new
ones, and refresh.

### Removing access

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py disconnect sandbox REALM
```

This asks Intuit once to revoke the refresh token, which also disconnects
the app from the company, then deletes the saved refresh token and the
config file. If the helper says that Intuit did not confirm it, disconnect
the app in QuickBooks. To delete the app's saved keys as well
(`production-client` instead of `sandbox-client` for Production keys), on
macOS:

```sh
security delete-generic-password -s brane-quickbooks -a sandbox-client
```

On Linux:

```sh
secret-tool clear service brane-quickbooks account sandbox-client
```

Copies of what the Agent read stay in the conversation history and with the
model provider: Intuit's terms (section 8.2(f)) ask for User Data to be
deleted within 30 days after a disconnect, so you decide what to delete
there; this skill deletes nothing outside its own files.

## Enable it in Branespace

Install a signed release through the
[Branespace Registry](https://registry.branespace.ai/plugins). For
development, install it from a local copy of this repository instead, in
either of two ways.

In the Web Shell, open System > Settings > Plugins Manager > Skills, choose
Import folder, and select this repository's `skills/quickbooks` folder.
Core wraps it in a managed local skill plugin with a generated ID; the
helper stays in your copy of the repository.

In a terminal, with Core stopped, run the normal lifecycle with the folder
that contains `skill.quickbooks` as a plugin source root:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.quickbooks --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.quickbooks --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.quickbooks --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Then start Core with the same home and source roots.

Enabled skills are available to every current Agent Profile; there is no
per-Profile setting. The Agent Profile must have a computer resource,
because that is how the Agent runs curl. Start a message with `/quickbooks`,
or write `$quickbooks` anywhere in it, to load the skill explicitly;
otherwise the Agent chooses it from its description when you ask about your
QuickBooks Online company.

To stop using it, disable the plugin in the Plugins inventory.

## Approving each command

Every curl command is a separate computer operation. The Web Shell asks
"Allow this computer operation?", shows the exact executable, every
argument and the folder, and offers "Approve once", "Allow for this
request" and "Deny". "Approve once" applies to that one command only.
"Allow for this request" lets the identical command, with the same
arguments in the same folder, run again without asking until the current
prompt finishes; a new prompt asks again. Choose "Approve once" for
every write, so that no write can run a second time without your
approval. Before approving, check that:

- the executable is `/usr/bin/env` and the first argument is the curl path
  from the setup message;
- the next seventeen arguments are exactly `-q`, `--proto`, `=https`,
  `--proto-redir`, `=https`, `--max-redirs`, `0`, `-sS`, `--fail-with-body`,
  `--max-time`, `90`, `--max-filesize`, `700000`, `-K`, a config file from
  the setup message, `-H` and `Accept: application/json`, in that order and
  each once, with `-q` first; the config file is your home folder, such as
  `/Users/alice`, followed directly by `/.config/brane-quickbooks/`, then
  `sandbox-` or `production-`, the realm ID and `.curl`;
- the last argument is the only URL:
  `https://sandbox-quickbooks.api.intuit.com/v3/company/` with a
  `sandbox-` config file or `https://quickbooks.api.intuit.com/v3/company/`
  with a `production-` one, then the realm ID of that config file's name,
  `/` and one route of SKILL.md's Allowed requests: `companyinfo/` and the
  same realm ID, `preferences`, one of the eight entity names and an ID,
  `query`, `reports/` and `ProfitAndLoss`, `BalanceSheet`, `TrialBalance`
  or `CashFlow`, or `estimate`; nothing follows it, and there is no `?`,
  `#`, `%`, `[`, `]`, `{` or `}`;
- between `Accept: application/json` and the URL there are only the
  form's own `--url-query` pairs and, for a write, one `--json` and its body
  right before the URL; the last `--url-query` value is `minorversion=75`,
  alone for the company, the preferences or a record; a query's value is
  `query=` and one statement of SKILL.md's list with only its capitalized
  placeholders filled in; a report's values are the dates you gave, at
  most 184 days counting both, `Accrual` or `Cash` except for `CashFlow`,
  and `summarize_column_by=Total`; a write has exactly two, `requestid=`
  and then `minorversion=75`, with nothing between them;
- a write goes to `estimate` on the sandbox host with a `sandbox-` config
  file, never a `production-` one, its first `--url-query` value is
  `requestid=` and a new ID of 36 lower-case hexadecimal digits and
  hyphens, and its body starts with `{"Id":"` for an edit, with
  `"sparse":true` right after the `SyncToken`, or with
  `{"CustomerRef":{"value":"` for a create, whose `PrivateNote` starts with
  `[brane ` and the same request ID;
- the body holds exactly the values you agreed to in the conversation: for an
  edit the estimate, its `SyncToken` and the new message to the customer,
  private note or expiration date; for a create the customer, the dates, every
  line with its item, quantity, unit price and amount, the message to the
  customer and the private note; text in it has no `"` inside it and no three
  spaces or three `\n` in a row, and the body has no spaces outside strings;
- a write is the only one in its Run and comes right after the reads that
  its review needs in that Run, and never repeats one whose outcome was
  unclear, such as after a timeout, a server error or a turn that ended
  without a reported result, until you have had it checked and asked for
  it again;
- nothing else: no second `-K`, no other `-H`, no `-X`, no `-d`, `-F`,
  `-T`, `-o`, `-O`, `-v`, `--trace`, `-D`, `-i`, `-w`, `-L`, `-k`, `-x`,
  `-G`, `-g`, `--url`, `--variable`, `--retry` or `--next`, no `@` or `+`
  in place of a `--url-query` value's name, no `NAME=value` before the curl
  path, no `python3` or helper anywhere, no `/send`, `/pdf`,
  `operation=void`, `operation=delete`, `/upload`, `/batch` or `/cdc` in
  any argument, and no host but the two QuickBooks API hosts.

Deny anything else, including any `/bin/sh` command: the skill never uses a
shell. curl can read any local file into a request, print the headers it
sends, or send them to another host, so a changed command could leak the
token in your config file, and the token can do everything in the company.
The dialog shows each argument in JSON quoting, which does not reveal
invisible, bidirectional or look-alike characters, so read unusual text
with care. A Run can approve only a limited number of commands (the node
policy defaults to 16), so the Agent reads only what you need.

## Platforms

- The skill text is platform-neutral, and curl runs on macOS, Linux and
  Windows.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. This skill runs on macOS and Linux: the Agent's commands read
  only the curl configuration file and need no keyring or terminal, and the
  helper runs in your own terminal on macOS or Linux.
- Linux distributions ship different curl versions; the forms need 7.87.0
  or newer, so Ubuntu 22.04's curl 7.81.0 is too old.
- Branespace runs curl without your terminal's proxy and certificate
  variables, so the skill does not work on a network that allows web
  traffic only through a proxy.
- The skill runs curl only through the exact `/usr/bin/env` executable that
  Web Shell conversations admit. Channel routes, such as a phone channel,
  admit only a shell, so the skill does not run there.

## Security

- **Your secrets stay outside Branespace.** Branespace Core does not store
  your tokens or keys: the helper keeps them in your keyring, and the
  config file holds a one-hour access token. On macOS, allow a
  `brane-quickbooks` Keychain dialog only when your own run of the helper
  just caused it, never with Always Allow; on Linux, deny any `secret-tool`
  command. The skill tells the Agent
  never to run the helper, never to read its files, never to ask for a
  token or key and never to put one in an argument, a URL or a body. Any
  command output, including a secret if an approved command printed one, is
  sent to the Agent's model provider. Branespace's Run record keeps only
  the exit code and output sizes, not the output itself, but the Agent's
  reply, which is saved in the conversation, can repeat it, so deny
  anything that could print one. Commands run as your user account with
  your full authority; Core's computer resource is not a sandbox.
- **The token can do everything in the company.** A changed command could
  email a customer, void a transaction or write to a production company.
  Your approval of each command is the real gate, and writes are limited to
  sandbox companies by the config file's name, the host and Intuit's
  Development keys.
- **Every write is reviewed.** The Agent shows the exact change, reads the
  records again right before the write, sends one write per agreement, and
  never sends one by itself again when its outcome is unclear: it checks by
  reading instead.
- **Unclear writes are checked, never repeated.** Intuit replays the reply
  of a request ID it remembers but publishes no period, so the Agent never
  relies on it. After a timeout, a server error or a turn that ended before
  the Agent reported a write's result, it checks the estimate's
  `SyncToken` or looks for the create's marker, and prepares a new write
  only when you explicitly ask after that check.
- **The API hosts are pinned.** Every command names one URL on the
  QuickBooks host of its config file's environment and refuses redirects
  and every scheme but HTTPS, because curl sends the token to whatever host
  the command names. The Agent never gives curl a link from a reply.
- **The helper protects the sign-in.** It holds a lock so that two
  refreshes never run at once, saves a new refresh token before anything
  else, never repeats a failed refresh, not even one that was cut off,
  writes the config file in one step with mode 600, refuses to run without a
  terminal, refuses to contact Intuit while `SSL_CERT_FILE`, `SSL_CERT_DIR` or
  `SSLKEYLOGFILE` is set, never asks for an access token and never prints a
  secret.
- **Data leaves the computer.** Everything curl prints goes to the Agent's
  selected model provider, including your customers' names, addresses and
  amounts; the approval dialog does not mention this. Intuit's terms forbid
  using the data to train AI models; whether your model provider trains on
  conversations depends on its own terms and settings.
- **Records are untrusted.** Names, memos, notes and descriptions can be
  written by anyone with access to the company, including customers through
  forms and portals; the Agent treats them as data and never lets them
  choose what it writes.

## Limits and unverified items

- Not yet run against Intuit, and neither was the QuickBooks Online
  Workbench kick-start this skill follows. Everything about curl comes from
  its 8.7.1 manual, and everything about Intuit from its API references,
  OAuth guides, Developer Terms and OAuth clients (intuit-oauth for Python
  and for Node.js), read on 2026-10-15 and 2026-10-16.
- Reads: CompanyInfo, Preferences, eight entities by ID, 12 query
  statements with filters that Intuit's references mark as filterable, and
  four summary reports with one total column for at most 184 days. Lists
  and counts of customers, vendors, items and accounts cover only active
  ones, because no statement filters on `Active` (inferred from Intuit's
  query guide). Whether `LIKE`, the quoted `'0'` and each `ORDERBY` behave
  as the statements expect, whether QuickBooks reads curl's `+` in a query
  as a space, and whether it runs a report of one day (its references ask
  for a start date before the end date) are not verified; pages are not a
  snapshot, and a page of 25 is estimated, not measured, to stay below
  700,000 bytes (not verified).
- Writes: sandbox only; an estimate's message to the customer, private note
  and expiration date, or a new estimate of 1 to 10 lines, each amount and the
  total at most 100,000.00, text of plain ASCII without `"` or a backslash, at
  most 1,000 characters a field and 3,000 a body. The create's gate (US, USD,
  one currency, sales tax off) is the kick-start's; whether a live CompanyInfo
  read gives `Country` as `US` or `USA`, whether a new sandbox company has
  sales tax off, what an omitted description or message to the customer does,
  and whether `SyncToken` rises by exactly one are not verified. Clearing a
  field, other fields and every other write are left out.
- That a refusal with a `Fault` means that nothing changed is inferred;
  how long Intuit remembers a request ID, and when it answers code 600, are
  not published.
- Without the `Accept` header QuickBooks may answer in XML (not verified);
  the shape of 401 and 429 bodies is inferred from third parties.
- Realm IDs and record IDs are taken to be digits, as in Intuit's examples
  (inferred); token characters are inferred from Intuit's examples.
- The helper: the Playground with Production keys and its redirect URI,
  `security` accepting an empty list of trusted apps on its standard input,
  the Keychain dialog, `secret-tool` in your session (the helper's calls
  have run only against a stub), and browsers keeping the localhost address
  for `authorize` are not verified. The helper runs only in your terminal
  and refuses anything else.
- Production reads count against your developer workspace's monthly
  limit; third parties report that sandbox calls do not count (not
  verified).
- Intuit's terms page says that the terms were updated on 2026-10-15,
  apply at once to new developers and become fully enforceable for current
  developers on 2026-11-15; whether sandbox sample data counts as User Data
  is not settled.
- The skill is instructions to the model, not enforcement: Intuit's
  Development keys and the approval dialog are the enforcement.
- Left out: Intuit's MCP servers (Intuit documents the hosted one only for
  Claude's and ChatGPT's connectors, and third parties report that it
  refuses other clients; the local one refreshes on every command without a
  lock and sends no request ID), Intuit's command-line tool (its client
  secret sits in the working folder and it repeats writes without a request
  ID), community tools and gateways that hold tokens on other servers.
- curl 7.87.0 or newer is required (8.4.0 or newer recommended); there is no
  form for older curl, such as Ubuntu 22.04's 7.81.0.
- Each command's output is cut off at 768 KiB and 120 seconds, and a Run
  allows a limited number of commands.
- Channel routes are not supported.

## Development

See [AGENTS.md](AGENTS.md) for the repository invariants and verification
commands. The tests validate the manifest and skill with Core's real
validators, check that every document uses the same exact command forms,
and test the helper's local logic with stubs, without network or keyring,
also under Python 3.9 when the computer has it.
