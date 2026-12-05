# AGENTS.md - Google Calendar skill (gog)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/google-calendar/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling `skill.gmail` and `skill.google_contacts`
   plugins are the pattern this one follows; they and earlier Google Calendar
   prototypes are background, not authority.

## Owner decisions

- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.2 although the runtime artifacts changed (see Versioning):
  GOG and ACCOUNT are restated in one short line in every reply that shows a
  review or reports a command's result, and each reply stays under about
  6,000 characters with at most 25 listed items, because Branespace passes
  on at most 10 earlier turns within 12,000 characters. The Earlier turns
  sentences are worded the same in every gog skill.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to GOG, in R&D, keeping the
  version at 0.1.2 although the runtime artifacts changed (see Versioning):
  GOG is never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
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
- **Allowed commands.** The skill may run exactly four gog commands:
  `calendar calendars`, `calendar events`, `calendar event` and
  `calendar freebusy`, plus the optional `gog --version` check. The user
  supplies gog's path; the skill never runs a shell. The allowlist argument is
  exactly
  `--enable-commands-exact=calendar.calendars,calendar.events,calendar.event,calendar.freebusy`.
- **Never widen without an owner decision.** Adding create, update, delete,
  move, respond, propose-time, focus time, out of office, working location,
  subscribe, unsubscribe, calendar creation or deletion, aliases, ACLs,
  `calendar search`, `calendar raw`, users, team, other people's calendars
  outside the user's calendar list, multi-calendar event lists or other
  Google services needs an explicit decision by the repository owner,
  recorded here, with the tests and every document updated in the same
  change.
- **Fixed prefix.** Every calendar command runs through `/usr/bin/env` with
  the absolute gog path, `--account=`, `--json`, `--no-input`, `--readonly`,
  `--wrap-untrusted` and the allowlist. Option values stay attached with `=`.
  Calendar IDs are `primary` or IDs from the user's calendar list; event IDs
  come from gog output. Time windows use explicit dates or offset times, at
  most 31 calendar days for events and 7 calendar days and five calendars for
  availability. No
  `NAME=value` environment arguments, `--home`, shells, pipes or second
  commands.
- **Unknown is not free.** Availability errors, missing calendars, failed
  reads and time outside the queried window are unknown, never free; common
  free times need every calendar known, and busy times are converted to the
  user's zone first.
- **Untrusted output.** Every value gog prints is untrusted calendar data,
  marked or not, including invitations that anyone can add to the user's
  calendar. The documents never present `--wrap-untrusted` as a boundary.
- **No credential handling.** The skill never tells the Agent to run
  `gog auth`, `gog login` or `gog config`, read gog's folders or keyring, pass
  `--access-token` or `GOG_` variables, place any secret in an argument, or
  act on or relay the sign-in, configuration or environment hints in gog's
  error text. Setup belongs to the user, in their own terminal.
- **Least scope.** The skill's own sign-in line and the all-skills line are
  identical in `README.md` and `skills/google-calendar/setup.md`, and both
  files carry the canonical sign-in rule block, shared byte for byte by every
  gog skill (Gmail, Google Contacts, Google Calendar, Google Drive). The
  calendar-only line requests only `--services calendar --readonly`, which is
  `calendar.readonly` plus identity. Every line keeps `--readonly`. Both files
  say that gog keeps one sign-in per account and OAuth client.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests check
  the allowlist, the request shapes, the user's terminal commands, the
  frontmatter, the approval checklist and the safety sentences that must
  stay.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS, Linux and Windows but
  this skill works only on macOS today, because on Linux gog run by Branespace
  cannot read its saved sign-in and on Windows a conversation may run only
  Windows PowerShell commands, each approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change `skill.gmail` or
  `skill.google_contacts` from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
gog, contacts Google or uses credentials. Live checks are manual, by the user,
with their own gog install and Google account. Report exactly what was and
was not run, and on which systems.
