# AGENTS.md - QuickBooks Online skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/quickbooks/`,
   `tools/qbo_session.py` and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files, the helper and the executable
   tests as the implementation truth. The sibling skills `skill.runway` and
   `skill.hostinger_mail` are the pattern this one follows for curl,
   reviewed writes, unclear outcomes and the hardening of reviews,
   `skill.supabase` for the routine the user runs in their own terminal,
   and the QuickBooks Online Workbench kick-start prototype is background
   whose limits and gates the skill keeps unless an owner decision below
   says otherwise; none of them is authority.

## Owner decisions (2026-10-15)

- Route: the system curl calls the QuickBooks Online Accounting API v3
  with a one-hour OAuth access token in a user-owned curl configuration
  file of mode 600, renewed by a bundled helper that the user runs in their
  own terminal, never the Agent. Each user registers their own Intuit
  developer app, as Intuit's terms (section 3.1(i)) require. Rejected:
  Intuit's hosted MCP server (closed to clients other than Claude's and
  ChatGPT's pre-registered connectors, as third parties report), Intuit's
  local MCP server (it refreshes on every command without a lock, sends no
  request ID, is unreleased, and its errors may echo the `Authorization`
  header), Intuit's command-line tool (the client secret in a `.env` file
  in the working folder, POSTs repeated without a request ID, a refresh
  bug), community tools (keyrings that the sealed environment cannot reach
  on Linux, no request ID) and third-party gateways (tokens on someone
  else's servers).
- Environments: sandbox and production companies for reads, after the
  owner reviewed the OpenClaw community skill, which supports both and does
  not address Intuit's terms; writes only in sandbox companies, never in
  production.
- Writes, sandbox only: the kick-start's estimate edits (memo, private note
  and expiration date of an unlinked `Pending` estimate, with the
  `SyncToken` check and a sparse update) and a simple estimate create (a US
  company in US dollars, a few lines of active service or non-inventory
  items), each after the user agrees to the exact change, with Intuit's
  `requestid`; never invoices, payments, sends, voids, deletes or anything
  else.
- Tokens: the bundled standard-library helper `tools/qbo_session.py` with
  `credentials`, `connect` (the Playground's refresh token and realm ID at
  hidden prompts, then one refresh), `authorize` (sandbox only, through a
  localhost redirect), `refresh`, `status` and `disconnect`; the client
  secret and the refresh tokens in the keyring, secrets on standard input
  only, a lock against concurrent refreshes, a failed refresh never
  repeated, the rotated refresh token stored before anything else, and the
  curl file written in one step with mode 600. The Agent never runs, reads
  or edits it, and the skill refuses any command that names it or
  `python3`.
- Terms honesty: Intuit's Developer Terms, as read on 2026-10-15, say in
  section 3.1(j) that Intuit's APIs may not be used to build an MCP server
  "or substantially similar direct-access interface" that lets a
  third-party AI application, assistant or agent platform reach User Data
  through a developer's app without Intuit's prior written permission, and
  they name Intuit's own MCP Server as the way for users to connect AI
  applications to their company. This skill lets an agent platform,
  Branespace with the Agent and its model provider, read a company's data
  through the user's own app, which that clause may cover; that reading is
  the user's to make, and it is not settled here. Section 8.2(h) makes the
  developer, here the user, answer for breaches by such a platform; section
  3.1(e) forbids using the data to train or develop AI models; section
  3.1(i) requires the developer's own registered app; and section 8.2(f)
  asks for User Data to be deleted within 30 days after a disconnect, while
  the conversation history and the model provider keep copies. Using this
  skill with a production company is the user's decision and
  responsibility; the skill makes no claim that any use complies with
  Intuit's terms, and whether a sandbox company's sample data counts as User
  Data is not settled.
- R&D: nothing has run against Intuit, neither the kick-start nor this
  skill.
- Core's computer resource runs on macOS and Linux (Windows has none); the
  Agent's commands use curl only and work on both, and the helper runs in
  the user's own terminal on macOS or Linux. (Corrected 2026-12-05: Core has
  had a Windows computer resource since 2026-10-13; since 2026-12-02 a
  conversation there may run Windows PowerShell commands, each approved on
  its own, but not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.)
- Plugins never change Core.

Defaults chosen with those decisions: the siblings' curl prefix plus
`-H Accept: application/json`, `--max-time 90`, every query parameter
through `--url-query` with `minorversion=75` last, and curl 7.87.0 or newer;
CONFIG pinned to the user's home folder as
`/.config/brane-quickbooks/ENV-REALM.curl`, whose environment picks the
host and whose realm ID must be the URL's; reads of CompanyInfo,
Preferences, eight entities by ID, 12 byte-exact statements whose filters
and sorts Intuit's references mark as filterable or sortable, 25 rows a
page and 5 after exit code 63, and four summary reports with one total
column, `Accrual` or `Cash`, and dates from the user for at most 184 days;
writes as compact JSON in a fixed key order, amounts as exact decimals
with no fraction of a cent, each amount and the total at most 100,000.00,
1 to 10 lines without a tax code behind the kick-start's US, USD, one
currency and sales tax off gate, a mandatory `TxnDate`, and a create's
`PrivateNote` marker `[brane RID]` with the command's request ID; text of
plain ASCII without `"`, a backslash, padding or runs of three spaces or
line breaks, at most 1,000 characters a field and 3,000 a body; a new
request ID for each write, never resent by the Agent; and the helper as one
standard-library file for Python 3.9 or newer that refuses to run without a
terminal and talks to Intuit through Python itself, without proxies.

## Repository invariants

- **Skill plus one user-run helper.** Instructions and one helper only: no
  entrypoint, capability, setting or migration. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`. The helper,
  `tools/qbo_session.py`, is not a runtime artifact, is not executable and
  is run only by the user in their own terminal; no file is executable.
- **Allowed forms.** The skill may run exactly these forms: `COMPANY`,
  `PREFS`, `READ`, `QUERY`, `PROFIT_LOSS`, `BALANCE_SHEET`,
  `TRIAL_BALANCE`, `CASH_FLOW`, `UPDATE` and `CREATE`, in the exact shapes
  of `skills/quickbooks/commands.md` and nothing else. The user supplies
  curl's path and the config files' paths; the skill never runs a shell,
  `python3` or the helper.
- **Never widen without an owner decision.** Adding a route, entity,
  statement, filter, report, parameter, body key or value, curl option,
  header, larger limit, another minor version, another host or a feature
  (other writes, production writes, sends, PDFs, attachments, detail
  reports, change data capture, batch, the MCP servers, the command-line
  tools) needs an explicit decision by the repository owner, recorded here,
  with the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS
  --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG -H
  Accept: application/json`, with `-q` first and every prefix option once.
  CONFIG is the user's file, `/Users/NAME` or `/home/NAME` followed
  directly by `/.config/brane-quickbooks/`, `sandbox-` or `production-`,
  the realm ID and `.curl`, never `/Users/Shared`. Then come exactly the
  form's `--url-query` pairs, `minorversion=75` last, then for a write
  exactly `--json` and one body, and then one URL. The URL is the last
  argument: `https://`, the host of CONFIG's environment, `/v3/company/`,
  CONFIG's realm ID and one documented route, with only an entity and an ID
  filled in; it never holds `?`, `#`, `%`, `[`, `]`, `{` or `}`. No
  `NAME=value` environment arguments, shells, pipes or second commands.
- **Bodies.** An edit's body is one of seven documented lines and a
  create's one of four, compact JSON in the documented key order, with
  `"sparse":true` in every edit; a create has 1 to 10 documented lines,
  amounts with exactly two decimals equal to quantity times price, each
  amount and the total at most 100,000.00, and a `PrivateNote` that starts
  with the marker of the command's request ID. Text is plain ASCII with no
  ASCII double quote, backslash, padding or runs of three spaces or line
  breaks, at most 1,000 characters a field and 3,000 a body, and never
  holds `[brane` outside the marker. The whole body is at most 8,192 bytes.
- **Writes.** Only in a sandbox company, only when the user asks, after the
  user agrees to the exact change, right after the reads of the review in
  the same Run; one write per approval and a new request ID each time.
  Success is exit code 0 with the expected `Estimate`; exit code 2, 6, 7,
  26, 35, 60, 126 or 127 or launch failed means nothing was sent; HTTP 400
  with a `Fault` whose code is not 600, HTTP 401 or HTTP 403 means refused;
  everything else is an unknown outcome: never resent, no other write in
  that Run, checked by reading the estimate or the create's marker; an
  agreed write whose result no reply reported is an unknown outcome too.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or Intuit
  behaviour as a boundary against prompt injection.
- **No credential handling by the Agent.** The skill never tells the Agent
  to run the helper, read its files or the keyring, ask for a token, client
  ID or secret, put one in an argument, URL or body, use `-v`, `--trace`
  or another way to print request headers, add any other header, or relay
  error hints that would widen access. Setup belongs to the user, in their
  own terminal and Intuit's developer portal. `README.md` and
  `skills/quickbooks/setup.md` carry the same numbered steps and the same
  terminal lines.
- **The helper.** Standard library only, with Python 3.9 syntax and library
  calls; it refuses to run without a terminal, never prints a secret, puts
  no secret in any command line, holds a lock per company and per key set,
  marks a refresh as failed before sending it and never repeats a failed
  or cut-off refresh, saves the refresh token before it rewrites the curl
  file, writes files in one step with mode 600, never asks for an access
  token (a macOS terminal line holds at most 1,023 characters), and talks
  only to Intuit's token and revocation addresses, without proxies, redirects,
  `SSL_CERT_FILE`, `SSL_CERT_DIR` or `SSLKEYLOGFILE`. Its tests use stubs and
  temporary folders, never the network or a real keyring.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the URLs, the statements, the bodies and their
  value rules, the user's terminal lines, the frontmatter, the approval
  checklist, the safety and terms sentences pinned in
  `tests/test_sentinels.py`, the limits that every document states, every
  fenced block, and every place a document names a forbidden curl option,
  route or host outside fenced blocks. Fenced blocks are limited to the
  languages each document needs (`sh`, `json` and `text`, never untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands, each
  approved on its own.
- **Files.** Printable ASCII and LF only, no trailing spaces, and prose
  wrapped at 78 columns. At most 15 entries per directory and about 650
  lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest, runtime-artifact or helper byte
  requires a new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change another plugin
  from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun
the exact scenario and the smallest relevant tests. Before any command
expected to exceed 10 minutes, explain why and obtain explicit approval.
Enter release qualification only with the user's explicit approval of its
scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
/usr/bin/python3 -B -m unittest tests.test_helper_session tests.test_setup.HelperPromiseTests
```

`BRANESPACE_CORE` names the Core checkout. The third line runs the helper's
tests under the macOS system Python 3.9, which needs no Core; the suite also
runs them under Python 3.9 by itself when it finds `python3.9` or the
Command Line Tools' copy, and reports that check as skipped otherwise. Also
run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core
on `PYTHONPATH`. That image lacks PyYAML, so the three checks that use
Core's YAML frontmatter parser skip there; the standard-library frontmatter
check still runs. Tests read only this repository and Core's validators;
none runs curl, contacts Intuit, touches a keyring or uses a token. Live
checks are manual, by the user, in a sandbox company with their own app.
Report exactly what was and was not run, and on which systems.
