# AGENTS.md - Google Sheets skill (gog)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/google-sheets/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.google_drive` is the template this plugin
   follows, `skill.gmail` the pattern for agreed writes, and
   `skill.google_calendar` the reference for the shared gog-skill
   convention; they and `skill.google_contacts` are background, not
   authority.

## Scope

Proposed 2026-11-27 and accepted by the owner on 2026-11-28:

- Find a spreadsheet the user names, read its metadata and sheet list, and
  read bounded ranges.
- Opt-in writes only after the user agrees to the exact values: append rows
  to a named sheet, or update one bounded range.
- Write values as raw input so text is never parsed as a formula: a formula
  such as IMPORTXML could send cell contents to any URL.
- Never clear, delete, sort, share, rename or change permissions.
- Setup uses the same user-owned gog OAuth client as the sibling skills,
  adding the narrowest Sheets scope (read-only unless the user wants the
  writes).

Judgment calls made while implementing it, also accepted by the owner on
2026-11-28: gog v0.48.1 is pinned although the siblings pin v0.42.0; finding
spreadsheets by name adds `drive.metadata.readonly` to the sign-in; appends
always use `--insert=INSERT_ROWS`; text that starts with `=`, `+`, `-` or
`@` is never written; and the shared sign-in rule is carried unchanged,
followed by a paragraph of this skill's own that adds Google Sheets to it.
Updating the shared rule itself for every gog skill is a separate owner
decision.

New in the review fixes of 2026-11-28, proposed 2026-11-28, awaiting owner
confirmation:

- An update's RANGE covers only the cells the user asked to change, no cell
  of an update's VALUES comes from a read, and cells that do not form one
  rectangle get one update each, each reviewed and approved on its own.
  Appends keep their rules: everything they write is new and shown in the
  review.
- A write runs in the Run that the user's agreement starts. It reuses the
  review's `id`, TITLE, RANGE and VALUES and its `capabilities.canEdit`
  statement verbatim and does not repeat the listing, the metadata or the
  read; a check after an uncertain update reads the RANGE without the
  metadata.
- The review asks the user to choose Approve once for every write, and the
  approval checklist in `README.md` and `safety.md` gains that item and the
  note that the dialog doubles each backslash of the values. The other gog
  skills' checklists do not have them yet.
- The Earlier turns sentences give Core's current reason: since 2026-10-25
  Core has no fixed window of earlier turns and replaces earlier turns with
  a summary when a conversation outgrows the model's context budget. A
  summary does not count as a message or line that restates GOG or ACCOUNT.
  The other gog skills still give the old 10-turn, 12,000-character reason.
- The quote-pair rule counts the single quotes a range puts around the sheet
  title, so a title of spaces alone, or one whose leading or trailing spaces
  touch a quotation mark, is refused.

Carrying these into the other gog skills is a separate owner decision.

## Owner decisions

The owner made these decisions on 2026-10-16 for the sibling gog skills.
This plugin adopts them unchanged from its first version, 0.1.0:

- GOG and ACCOUNT are restated in one short line in every reply that shows a
  review or reports a command's result, and each reply stays under about
  6,000 characters with at most 25 listed items, so that later turns keep
  the facts they need; an agreed write that no later reply reports is an
  uncertain outcome, checked by reading before any repeat, and restated in
  each reply until the check is complete. The decision gave Core's fixed
  window of 10 earlier turns within 12,000 characters as the reason; Core
  removed that window on 2026-10-25, so this plugin gives the current reason
  (Scope, proposed 2026-11-28) and keeps the limits.
- No value or sheet title holds two quotation marks of any kind, ASCII,
  typographic or another look-alike, with only spaces between them, such as
  `" "`, because the approval dialog shows each argument in double quotes,
  one space apart. Quotes around words stay allowed, and typographic quotes
  are never offered as the fix.
- GOG is never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, in any letter case, and the tests
  also refuse a path with a `.` or `..` part. These sentences are worded the
  same in every gog skill.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly five gog commands:
  `drive ls`, `sheets metadata`, `sheets get`, `sheets append` and
  `sheets update`, plus the optional `gog --version` check. The six fixed
  tails and the listing mask are those in `SKILL.md`. The user supplies
  gog's path; the skill never runs a shell. The allowlist argument is
  exactly
  `--enable-commands-exact=drive.ls,sheets.metadata,sheets.get,sheets.append,sheets.update`.
- **Never widen without an owner decision.** Clearing, deleting, sorting,
  filtering, formatting, inserting or deleting rows and columns, find and
  replace, batch requests, tabs, notes, links, named ranges, tables, charts,
  data sources, creating, copying or exporting spreadsheets, formulas,
  `--input=USER_ENTERED`, other Drive commands, sharing and permissions,
  files on disk or other Google services need an explicit decision by the
  repository owner, recorded here, with the tests and every document updated
  in the same change.
- **Fixed prefix.** Every command runs through `/usr/bin/env` with the
  absolute gog path, `--account=`, `--json`, `--no-input`, `--wrap-untrusted`
  and the allowlist, and `--readonly` on everything except `sheets append`
  and `sheets update`. Option values stay attached with `=`. Spreadsheet IDs
  come only from gog's `id` or `spreadsheetId` fields and sheet titles only
  from metadata. No `NAME=value` environment arguments, `--home`, `--client`,
  shells, pipes or second commands.
- **Writes.** Opt-in through the writes sign-in; exact review in the
  conversation before each write, with the values in fenced `text` blocks
  and, for an update, the current values read first; `--input=RAW` is always
  the last argument and `--insert=INSERT_ROWS` comes right before it on an
  append; VALUES is compact JSON of 1 to 20 equal rows, at most 100 cells,
  2,000 characters and 8,000 bytes, with text or plain numbers only; text
  never starts with `=`, `+`, `-` or `@`, never holds hidden characters or
  three spaces in a row, and an update never writes empty text; an update's
  RANGE covers only the cells the user asked to change, and no cell of its
  VALUES comes from a read; the write runs after the user's agreement, from
  the review verbatim, and the review asks for Approve once; no automatic
  retry after an uncertain outcome.
- **Bounded reads.** A range names both corners on one sheet, at most 100
  rows and 500 cells per read and 20 rows and 100 cells per update; never a
  named range, whole columns or a sheet title alone, and never formulas,
  notes or links.
- **One of each prefix flag.** Every prefix flag appears exactly once, before
  `drive` or `sheets`. Never `--acct`, `-a`, `--machine`, `-j`,
  `--non-interactive`, `--noninteractive`, a combined short form such as
  `-ja`, `--enable-commands=` or a repeated prefix flag, because gog keeps
  the last value and accepts root flags after the command words.
- **No files on disk.** `--values-json=` always carries the JSON itself,
  never `@` with a path or `-`, and the skill never exports a spreadsheet.
- **No credential handling.** The skill never tells the Agent to run
  `gog auth`, `gog login` or `gog config`, read gog's folders or keyring, pass
  `--access-token` or `GOG_` variables, place any secret in an argument, or
  act on or relay the sign-in, configuration or environment hints in gog's
  error text. Setup belongs to the user, in their own terminal.
- **Least scope.** The `gog auth add` lines in `README.md` and
  `skills/google-sheets/setup.md` are identical and in the same order: the
  read-only line, the writes line, the all-four line of the canonical block
  and the all-five read-only line. Every one has `--readonly`; none has
  `--drive-scope`, `--client`, `--services sheets` or `--services user`. The
  own lines follow the canonical rule with this skill's addition. Both files
  say that gog keeps one sign-in per account and OAuth client.
- **Shared gog-skill convention.** The canonical sign-in block (inserted byte
  for byte after this skill's own two lines and their scope explanation in
  both `README.md` and `setup.md`), the names-only `GOG_` and `XDG_`
  environment check in setup step 5, and the structural approval checklist
  in `README.md` and `safety.md` track the convention shared by all gog
  skills. Change them only in an owner-approved change that keeps them in
  sync with the other gog skills; this plugin's tests pin the block, the
  rule, the check and the checklist. The paragraph that adds Google Sheets
  to the rule follows the block and is this skill's own, and so are the
  checklist's Approve once item and backslash note (Scope, proposed
  2026-11-28).
- **Untrusted output.** Every value gog prints is untrusted spreadsheet data,
  whether or not gog wrapped it; never present `--wrap-untrusted` as a
  boundary.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the allowlist, the prefixes and tails, the request shapes, the
  values and range rules, the forbidden-mention inventory (backticked spans
  and unquoted `gog`, `drive` or `sheets` command words, against every
  top-level gog v0.48.1 command and alias), the safety sentences,
  item-for-item parity of the README and `safety.md` checklists, the
  exit-code guidance, the sign-in lines and canonical block, the environment
  check, every user terminal line, the fenced-block tags in `README.md` and
  `setup.md` and the frontmatter.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS and Linux but this
  skill works only on macOS today, because on Linux gog run by Branespace
  cannot read its saved sign-in.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change `skill.gmail`,
  `skill.google_contacts`, `skill.google_calendar`, `skill.google_drive` or
  any other plugin from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
ruff format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. Core's virtual environment has
no `ruff` binary, so use one on `PATH`. Also run the suite on real Linux, for
example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
gog, contacts Google or uses credentials. Live checks are manual, by the user,
with their own gog install and Google account. Report exactly what was and
was not run, and on which systems.
