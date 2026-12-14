# Setup, done by the user in their own terminal

The Agent never runs any command on this page, never runs, reads or changes
the helper and never reads the files it creates. When the user asks how to
set up the skill, or a command fails with HTTP 401 or exit code 26, walk them
through the relevant steps and let them do everything themselves. The
plugin's README has the same steps.

The skill uses Intuit's QuickBooks Online Accounting API with the user's own
Intuit developer app only: Intuit's hosted and local MCP servers, its
command-line tool, community tools and third-party gateways are not
supported. Menu names in Intuit's developer portal come from Intuit's guides
and may differ.

## Intuit's terms

Intuit's Developer Terms, as read on 2026-10-15, say in section 3.1(j) that
Intuit's APIs may not be used to build an MCP server "or substantially
similar direct-access interface" that lets a third-party AI application,
assistant or agent platform reach User Data through a developer's app
without Intuit's prior written permission, and they name Intuit's own MCP
Server as the way for users to connect AI applications to their company.
This skill lets an agent platform, Branespace with the Agent and its model
provider, read a company's data through the user's own app, which that
clause may cover; that reading is the user's to make, and it is not settled
here. Section 8.2(h) makes the developer, here the user, answer for
breaches by such a platform; section 3.1(e) forbids using the data to train
or develop AI models; section 3.1(i) requires the developer's own
registered app; and section 8.2(f) asks for User Data to be deleted within
30 days after a disconnect, while the conversation history and the model
provider keep copies of what the Agent read. Using this skill with a
production company is the user's decision and responsibility; the skill
makes no claim that any use complies with Intuit's terms, and whether a
sandbox company's sample data counts as User Data is not settled.

## 1. Check curl and python3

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
written against curl 8.7.1. macOS includes curl at `/usr/bin/curl`. Linux
distributions ship different versions: Ubuntu 22.04 ships curl 7.81.0,
which is too old, and the skill has no other form for it. A user whose
curl is older than 7.87.0 installs a newer one, such as Homebrew's, which
Homebrew keeps off the `PATH` (on a Mac with Apple silicon at
`/opt/homebrew/opt/curl/bin/curl`), and names its path in step 8. The
helper needs Python 3.9 or newer, and on Linux also `secret-tool` at
`/usr/bin/secret-tool` (in Debian and Ubuntu, the package
`libsecret-tools`) with an unlocked Secret Service keyring, such as GNOME
Keyring:

```sh
command -v secret-tool
```

Python from python.org on macOS can check Intuit's certificate only after
the user has run its Install Certificates command once; until then the
helper says so and sends nothing.

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there.

## 2. Create the Intuit app

At `developer.intuit.com`, the user signs in or signs up and creates an app
for QuickBooks Online with the Accounting scope,
`com.intuit.quickbooks.accounting`, and no other. Intuit's terms
(section 3.1(i)) require the user's own app: never another person's client
ID, secret or tokens, and never asking anyone for theirs. The app has
Development keys, which reach only sandbox companies, and Production keys,
which reach only real companies; the two are not interchangeable. Getting
Production keys needs Intuit's app assessment questionnaire, also for a
private app, and an annual security assessment.

The Accounting scope is not limited: Intuit offers no read-only scope, so a
token of this app can create, change, void, delete and email transactions
in the company, also through requests that this skill never sends. On this
computer, the skill's fixed requests and the user's approval of every
command are the limits. Only a QuickBooks Online administrator can connect
an app to a company.

For the sign-in through `authorize` (step 6, sandbox only), the user adds
exactly `http://localhost:8765/callback` to the app's Development redirect
URIs; Intuit accepts a `localhost` address without HTTPS only for sandbox
companies. The user never pastes the keys, tokens or the "Copy for AI"
output of Intuit's developer portal into a conversation.

## 3. Choose the company

- A sandbox company is a test company with sample data that Intuit gives
  each developer account (up to 10, each valid for two years). Its realm
  ID is shown in the developer portal's sandbox list. The skill writes
  estimates only in sandbox companies.
- A production company is a real one. The skill only reads it, and only
  after the user has read Intuit's terms above and decided. It needs the
  app's Production keys, and whether Intuit's OAuth 2.0 Playground issues
  tokens for them is not verified. Production reads count against the
  monthly limit of the user's developer workspace (500,000 on Intuit's
  free tier, then refused).

## 4. Check the environment

```sh
env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='
```

This prints only the names of proxy and certificate variables that curl
would use in this terminal. Branespace runs curl without them, and the
helper ignores proxies as well and refuses to contact Intuit while
`SSL_CERT_FILE`, `SSL_CERT_DIR` or `SSLKEYLOGFILE` is set (the last would
write the keys of its encrypted requests to a file), so both connect to
Intuit's hosts directly and check their certificates with the default
certificate store. If a proxy name prints and the network allows web traffic
only through that proxy, or a certificate name prints because the network
inspects encrypted traffic, the step 7 check can pass in this terminal while
the Agent's commands fail (with exit code 6, 7, 28 or 60; not verified), and
the skill cannot be used on that network. If nothing prints, nothing changes.
`CURL_HOME` does not matter: with `-q` first, curl reads no `.curlrc` file.
Values of these variables can contain passwords: the user never pastes them
into a conversation.

## 5. Save the helper and the app's keys

```sh
mkdir -p -m 700 ~/.config/brane-quickbooks
chmod 700 ~/.config/brane-quickbooks
cp PLUGIN/tools/qbo_session.py ~/.config/brane-quickbooks/qbo_session.py
chmod 600 ~/.config/brane-quickbooks/qbo_session.py
python3 ~/.config/brane-quickbooks/qbo_session.py credentials sandbox
```

PLUGIN is the absolute path of this plugin's folder, `skill.quickbooks`,
in the user's copy of the plugins repository. The user reads the helper
before running it: it uses only Python's standard library, sends requests
only to Intuit's token and revocation addresses, and writes only in
`~/.config/brane-quickbooks`. It refuses to run without a terminal. The
`credentials` line asks for the client ID and secret of the app's
Development keys at hidden prompts and saves them in the keyring; for a
production company, the user runs it again with `production` and the
Production keys. In this helper:

- secrets reach the keyring tools on standard input and Intuit inside
  HTTPS requests that Python sends itself, so they are in no command line
  and no shell history, and the helper never prints them;
- on macOS, it saves each item with `/usr/bin/security` and an empty list
  of trusted apps, so each read shows a Keychain dialog: the user clicks
  Allow, never Always Allow, and denies any `brane-quickbooks` dialog that
  their own run did not just cause (whether `security` accepts that empty
  list on its standard input, and whether the dialog appears, are not
  verified);
- on Linux, it saves each item with `secret-tool`, and any program of the
  user's session can read an item while the keyring is unlocked, so there
  the user's approval of each command is the only guard: the user denies
  any `secret-tool` command (the helper's `secret-tool` calls have run only
  against a stub; not verified).

## 6. Connect the company

Either through Intuit's OAuth 2.0 Playground, for a sandbox or a production
company:

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py connect sandbox
```

For a production company, the user first adds
`https://developer.intuit.com/v2/OAuth2Playground/RedirectUrl` to the app's
Production redirect URIs: third parties report that the Playground then
issues tokens for Production keys (not verified).

At `https://developer.intuit.com/app/developer/playground`, the user
selects the app or sandbox company and the Accounting scope, chooses Get
authorization code, which also shows the Realm ID, and then Get tokens.
They run the `connect` line, paste the realm ID and the refresh token at
its hidden prompts, never the access token, and close the Playground. The
helper saves the refresh token and refreshes once to get its own access
token. From then on only the helper refreshes that company: the user never
presses the Playground's Refresh Access Token for it again, because Intuit
asks for refreshes one at a time, and two holders of one refresh token
break that rule. The user never runs the Playground's Get Curl command,
which puts the token in a command line and the shell history. Each
`connect` takes new tokens: after a failed refresh, the user chooses Get
authorization code and Get tokens again first.

Or, for a sandbox company only, through Intuit's sign-in page:

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py authorize sandbox
```

The helper prints Intuit's sign-in address. The user opens it, signs in,
chooses the sandbox company and allows access. The browser then fails to
open `http://localhost:8765/callback`, where nothing listens, and the user
copies the whole address from its address bar and pastes it at the hidden
prompt (that browsers keep the address there is inferred). The helper
checks that the address answers its own sign-in, then exchanges the code
once.

Either way, the helper saves the refresh token in the keyring first, then
writes `~/.config/brane-quickbooks/sandbox-REALM.curl` with mode 600,
replacing the old file in one step, with exactly one line,
`header = "Authorization: Bearer ..."` with an access token that lasts one
hour. REALM is the company's realm ID; a production company's file starts
with `production-` instead.

## 7. Check it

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
`CompanyName` must be the company chosen in step 6. An error ending in
`401` means that the access token expired or was revoked: the user runs the
refresh of Before each working session. The quotes around `=https` are
needed because zsh, the default shell on macOS, reads a word that starts
with `=` as a command lookup, and the quotes around the header because it
holds a space. The file holds a live token, so it is never pasted into a
conversation.

## 8. Tell the Agent the paths

The Agent uses only the paths that the user names in a message in this
form, which they keep in their own notes and send at the start of each
conversation:

```text
QuickBooks setup
curl: /usr/bin/curl
config: /Users/alice/.config/brane-quickbooks/sandbox-9130355047398462.curl
```

- `curl` is the output of `command -v curl`, or the path of the newer curl
  from step 1. The skill refuses a curl under
  `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`,
  `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,
  `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name
  starts with a dot, such as `/.vol`, which other accounts or removable
  disks can fill or which lead into such folders.
- `config` is the full path of a file from step 6, without `~`:
  `/Users/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on macOS, or
  `/home/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on Linux, so
  that the approval dialog shows the real file. Each company has its own
  `config` line; a production company's starts with `production-`. The
  skill accepts no other place.

The message holds no token, only the paths. The Agent restates them in its
replies, so that later turns of a long conversation still have them, and
asks for this message again when it no longer sees them.

## 9. First live use

The skill has not been run against Intuit. The first time, in a sandbox
company only, the user asks the Agent for small steps and compares each with
QuickBooks:

1. a COMPANY read, which must show the sandbox company's name;
2. a PREFS read, noting `UsingSalesTax`, which decides whether creates can
   pass the gate;
3. the first page of customers and their count, compared with the
   sandbox's customer list;
4. a profit and loss for one month on an accrual basis and a balance sheet
   as of that month's last day, compared with the same reports in
   QuickBooks;
5. an edit of one `Pending` estimate's private note, after checking the
   review and the approval dialog, then a read that must show the new note
   and a newer `SyncToken`;
6. if the gate passes, one estimate with one line, then the date query
   that must find its marker, and a look at the estimate in QuickBooks,
   where the user deletes it afterwards;
7. a `status` in the user's terminal and a refresh before the hour is over.

The user notes how large the replies were and anything that differed, never
uses a production company for the first live use, and keeps tokens out of
any report.

## Before each working session

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py refresh sandbox REALM
```

The access token lasts 60 minutes, so the user runs this before each
working session and again when the Agent reports HTTP 401. Intuit gives a
new refresh token about every 24 hours, after which the old one stops
working; the helper saves the new one in the keyring before it writes the
config file. A refresh token unused for 100 days expires, and every
connection ends at the latest five years after it began; then the user
connects again (step 6). The helper holds a lock, so two refreshes never
run at once: Intuit may end the connection when the same refresh token is
used twice. It never repeats a failed refresh either: after a failure, the
user connects the company again (step 6) instead. When the helper says that
Intuit could not be reached and nothing was sent, the refresh never left the
computer, and the user runs it again later.

## Replacing the keys

If the client secret may have leaked, the user replaces the app's keys in
Intuit's developer portal, runs the `credentials` line of step 5 again with
the new ones, and refreshes.

## Removing access

```sh
python3 ~/.config/brane-quickbooks/qbo_session.py disconnect sandbox REALM
```

This asks Intuit once to revoke the refresh token, which also disconnects
the app from the company, then deletes the saved refresh token and the
config file. If the helper says that Intuit did not confirm it, the user
disconnects the app in QuickBooks. To delete the app's saved keys as well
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
deleted within 30 days after a disconnect, so the user decides what to
delete there; this skill deletes nothing outside its own files.
