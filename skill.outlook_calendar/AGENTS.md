# AGENTS.md - Outlook Calendar skill (curl and Microsoft Graph)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/outlook-calendar/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.outlook_mail` (sign-in through the user's own
   Microsoft Entra apps and Ortie) and `skill.google_calendar` (calendar
   scope, request shapes and limits) are the templates this one follows,
   and the curl skills (`skill.notion`, `skill.quickbooks`) the pattern for
   curl, its configuration file and reviewed writes; none of them is
   authority.

## Scope (accepted by the owner on 2026-11-28)

This scope was proposed on 2026-11-27 for this plugin and accepted by the
owner on 2026-11-28, including the token-file sign-in:

- List calendars, read events in a bounded window (calendar view) and read
  the user's own free and busy times.
- One opt-in write after the user agrees to the exact details: create one
  event on the user's own calendar with no attendees.
- Never send invitations, respond to, update, cancel or delete events, or
  change sharing.

The implementation choices made under that scope, each accepted by the
owner on 2026-11-28:

- Tool: the system curl calls Microsoft Graph v1.0 at
  `https://graph.microsoft.com/v1.0/me/`. Himalaya, the mail template's
  tool, has no calendar commands.
- Token hand-off (the token-file sign-in): the user, in their own terminal,
  has Ortie refresh and print the access token, and the shell's built-in
  `printf` writes it into a curl configuration file of mode 600,
  `read.curl`, or `write.curl` only while the user adds events. The
  Agent's commands name the file with `-K`; the token appears in no
  argument, no printed output and no file the Agent reads, and the Agent
  never runs Ortie. Microsoft documents an access token's lifetime as 60
  to 90 minutes, so the user writes the file before each working session
  and after HTTP 401.
- Ortie: written against 3.0.0, with 2.2.0 or later expected to work,
  through a dedicated configuration file passed with `-c`, so the skill
  touches no other tool's Ortie configuration.
- Permissions: the read app has `User.Read`, `Calendars.ReadBasic` and
  `offline_access`, so Microsoft returns no event bodies; the write app,
  only for adding events, has `User.Read`, `Calendars.ReadWrite` and
  `offline_access`.
- Free and busy: the calendar view with only `start`, `end`, `showAs`,
  `isAllDay` and `isCancelled`, because Microsoft documents `getSchedule`
  as not supported for personal Microsoft accounts.
- Events: only on the default calendar (`me/calendar/events`), with a start
  and an end in the user's zone at most 24 hours apart, a subject, an
  optional place and an optional plain-text note, and a new `transactionId`
  for each review, which the check of an unclear outcome looks for.
- Platforms: Core's computer resource runs on macOS and Linux, and this
  skill works on both, because its commands read only the curl
  configuration files. (Corrected 2026-12-05: Core has had a Windows
  computer resource since 2026-10-13; since 2026-12-02 a conversation there
  may run Windows PowerShell commands, each approved on its own, but not the
  `/usr/bin/env` commands this skill uses, so the skill cannot run there.)

## Changes of the 2026-11-28 fix round

An independent review and the owner-approved fix round of 2026-11-28 led
to these changes:

- "Approve once" for every event: directed by that fix round. Since Core
  commit 73677b440 (2026-11-25) the Web Shell can offer "Allow for this
  request", which lets the identical command run again in the same folder
  without asking until the prompt finishes, so the skill tells the user to
  choose "Approve once" for every "add event".
- Check of an unclear event (proposed 2026-11-28, awaiting owner
  confirmation): it looks for the `transactionId` and also for the agreed
  subject, start and end, because whether `Calendars.ReadBasic` reads
  return `transactionId` is not verified. An event with the agreed subject
  and times but without the `transactionId` leaves the outcome unknown and
  is shown to the user. "Probably not added" needs neither in a list read
  to its end, never in the Run of the add, and the user looks in Outlook
  before any repeat (the Hostinger Email and QuickBooks rules).
- Same account for both sign-ins (proposed 2026-11-28, awaiting owner
  confirmation): the user signs the write app in with the read sign-in's
  account. Both setup checks in the user's own terminal read the default
  calendar, `me/calendar`, selecting only its name and owner, and the
  write check must print the same `id` and owner `address` as the read
  check.
- Places (proposed 2026-11-28, awaiting owner confirmation): the documents
  say that a place can hold a join link, a dial-in number or a passcode,
  which the Agent sees and sends to the model provider, and the Agent does
  not repeat them unless the user asks, as in `skill.google_calendar`.
- Not adopted, left for the owner: reusing the `transactionId` when the
  user asks for the identical event again after an unknown outcome, so
  that Microsoft's duplicate protection would apply. Each review still gets
  a new `transactionId`.

## Owner decisions ported from the templates

These decisions were made by the owner for the templates and are applied
here unchanged in substance; none was made for this plugin:

- From `skill.outlook_mail` (2026-10-01): each user registers their own
  Microsoft Entra public-client apps with the redirect `http://localhost`, a
  read app and, only for the one write, a separate app, because Microsoft
  documents that a token carries every permission granted to its app; the
  user signs in with Ortie in their own terminal; Microsoft 365 work or
  school accounts and personal Outlook.com accounts are both documented,
  personal users first create a free Microsoft Entra directory, and
  personal-account support is not verified live; plugins never change Core.
- From both templates (2026-10-16): the hardening of the Runway, Hostinger
  Email, QuickBooks and Superhuman Mail reviews: an agreed write that no
  later reply reports is an uncertain outcome, checked by reading before
  any repeat, with its facts restated in each reply until the check is
  complete; the values the user gave, here CURL, READ_CONFIG and ZONE, are
  restated in one short line in every reply that reviews or runs commands;
  a body holds at most 4,000 bytes and a reply shows at most 25 calendars
  or events; texts hold no three spaces or line breaks in a row and are
  reviewed in fenced blocks. The templates gave Branespace's window of at
  most 10 earlier turns within 12,000 characters as the reason. Core
  removed that window on 2026-10-25 (commit 305c0dd10) and now summarizes
  earlier turns to fit the model's context budget
  (`branespace/kernel/domain/agents/sessions/history_contracts.py`). The
  rules stay, because a summary need not keep paths, IDs or times
  character for character, and so do the limits, which keep reviews and
  replies short.
- From `skill.outlook_mail` (2026-10-16): the narrowest rule against quote
  look-alikes in an argument that the user reviews: a body never holds two
  quotation marks of any kind, ASCII, typographic or another look-alike,
  with only spaces between them, such as `' '`, because the approval
  dialog shows each argument in double quotes, one space apart. Quotes
  around words stay allowed, and typographic quotes are not offered as the
  fix. The curl skills' JSON-body rule applies as well: texts hold no ASCII
  double quote.
- From both templates (2026-10-16): the curl skills' refusal of folders
  that other accounts or removable disks can fill, applied to CURL: CURL is
  never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, in any letter case, and the tests
  also refuse a path with a `.` or `..` part.
- From `skill.outlook_mail` (2026-10-22): setup.md and README.md also
  advise keeping Ortie, which handles the user's Microsoft tokens, out of
  the same folders; this is advice only, since the skill never sees Ortie's
  path.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly four forms: `list calendars`,
  `list events`, `busy times` and `add event`, in the exact shapes of
  `skills/outlook-calendar/commands.md`. The user supplies curl's path, the
  read file's path and the zone; the skill never runs a shell and never
  runs Ortie.
- **Never widen without an owner decision.** Adding guests, online meetings,
  repeat rules, reminders, all-day events, events on other calendars,
  updates, moves, cancellations, deletions, answers, forwarding, event
  bodies or attachments in reads, `Calendars.Read` or any wider permission,
  `getSchedule`, `findMeetingTimes`, shared-calendar permissions, another
  route, host, method, curl option, header, query parameter, `$select`
  list, body key or larger limit, other users, groups, mail or contacts
  needs an explicit decision by the repository owner, recorded here, with
  the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under the folders above, followed by the byte-exact
  prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG -H Prefer: outlook.timezone="ZONE"`,
  with `-q` first, every prefix option once and the header one argument.
  CONFIG is `/Users/NAME` or `/home/NAME` followed directly by
  `/.config/brane-outlook-calendar/read.curl`, or `write.curl` only for
  `add event`, never `/Users/Shared`. ZONE is `UTC` or an IANA name. Then
  come exactly the form's `--url-query` pairs, with at most one
  `$skip=N` last, or for `add event` one `--json` body, and then one URL,
  the last argument: `https://graph.microsoft.com/v1.0/me/calendars`,
  `.../me/calendar/calendarView`, `.../me/calendars/CALENDAR_ID/calendarView`
  or `.../me/calendar/events`. Calendar IDs use only letters, digits, `-`,
  `_` and `=`. Windows are times with an offset, at most 31 calendar days
  for events and 7 for busy times. No `NAME=value` environment arguments,
  shells, pipes or second commands.
- **Bodies.** Compact JSON with the keys `subject`, `start`, `end`,
  optional `location` and `body`, and `transactionId`, in that order; start
  and end in ZONE without an offset, at most 24 hours apart; a note as
  `"contentType":"text"`; a lower-case UUID as `transactionId`. Subjects and
  places hold 1 to 200 characters and notes 1 to 1,000; texts hold no ASCII
  double quote, backslash, hidden character, leading or trailing space,
  three spaces or, in notes, three line breaks in a row, and no two
  quotation marks with only spaces between them. The whole body is at most
  4,000 bytes.
- **Writes.** Only when the user asks, after the user agrees to the exact
  review, one event per approval, which the user gives with "Approve once",
  and a new `transactionId` for each review. Success is exit code 0 with
  the agreed `transactionId` and `subject`; exit code 2, 6, 7, 26, 35, 60,
  126 or 127 or launch failed means nothing was sent; HTTP 400, 401, 403 or
  404 means refused; everything else is an unknown outcome: never resent,
  checked by reading the default calendar for the `transactionId` and for
  the agreed subject, start and end; an agreed event whose result no reply
  reported is an unknown outcome too.
- **Untrusted output.** Every value curl prints is untrusted calendar data;
  Microsoft adds no markers. The documents never present any curl or
  Microsoft behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run
  `ortie`, `security`, `secret-tool` or any keychain tool, read the curl
  configuration files, Ortie's configuration or the keyring, ask for a
  token, put one in an argument, URL or body, use `-v`, `--trace` or
  another way to print request headers, add any other header, pass
  environment variables, or act on or relay the sign-in, permission or
  environment hints in error text. Setup belongs to the user, in their own
  terminal; the token is written with the shell's built-in `printf`, never
  echoed, never in shell history and never in a command line.
- **Least privilege.** Two Microsoft Entra app registrations, because
  Microsoft gives a token every permission the app was granted for the
  resource: the read app with `User.Read`, `Calendars.ReadBasic` and
  `offline_access`, and, only for adding events, the write app with
  `User.Read`, `Calendars.ReadWrite` and `offline_access`. No mail
  permission anywhere. The documents say plainly that `Calendars.ReadWrite`
  also allows changing and deleting events and that a guest of a new event
  gets an invitation. `README.md` and `skills/outlook-calendar/setup.md`
  carry the same numbered steps, the same terminal lines and the same
  configuration files.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the request shapes, the bodies and their text
  rules, the user's terminal lines and configuration files, the
  frontmatter, the approval checklist, the safety sentences that must stay,
  and every place a document names an Ortie command, a forbidden curl
  option or a Graph route outside the allowed ones.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill works on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands, each
  approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change another plugin
  from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.
Before release, run one live rehearsal with a Microsoft 365 account and one
with an Outlook.com account.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Core's virtual environment has no
`ruff`, so use a `ruff` on `PATH`. Also run the suite on real Linux, for
example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
curl or Ortie, contacts Microsoft or uses credentials. Live checks are
manual, by the user, with their own curl and Ortie installs, Entra apps and
calendar. Report exactly what was and was not run, and on which systems.
