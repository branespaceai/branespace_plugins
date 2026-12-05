# AGENTS.md - Gmail skill (gog)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/gmail/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The OpenClaw gog skill and earlier Gmail prototypes
   are background, not authority.

## Owner decisions

- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.2 although the runtime artifacts changed (see Versioning):
  GOG and ACCOUNT are restated in one short line in every reply that shows a
  review or reports a command's result, and each reply stays under about
  6,000 characters with at most 25 listed items, because Branespace passes
  on at most 10 earlier turns within 12,000 characters; an agreed draft that
  no later reply reports is an uncertain outcome, checked by reading before
  any repeat, with its recipients, subject and the opening of its body
  restated in each reply until the check is complete; the subject and body
  hold no three spaces in a row and the body no three line breaks in a row,
  both are reviewed in fenced blocks, and the body is capped at 3,000
  characters so that a review fits in one reply. The Earlier turns
  sentences are worded the same in every gog skill.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.
- 2026-10-16: the owner chose the narrowest rule against quote look-alikes
  in the draft's arguments, in R&D, keeping the version at 0.1.2: TO, CC,
  BCC, SUBJECT and BODY never hold two quotation marks of any kind, ASCII,
  typographic or another look-alike, with only spaces between them, such as
  `" "`. The approval dialog shows each argument in double quotes, one space
  apart, so such a pair can look like the end of one argument and the start
  of another, such as a `--bcc=` in a copied reply subject. Quotes around
  words stay allowed. Typographic quotes are not offered as the fix, as the
  JSON-body rule of the curl skills does, because the dialog shows them
  without a backslash.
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
- **Allowed commands.** The skill may run exactly seven gog commands:
  `gmail search`, `gmail messages search`, `gmail thread get`, `gmail get`,
  `gmail labels list`, `gmail drafts list` and `gmail drafts create`, plus the
  optional `gog --version` check. The user supplies gog's path; the skill
  never runs a shell. The allowlist argument is exactly
  `--enable-commands-exact=gmail.search,gmail.messages.search,gmail.thread.get,gmail.get,gmail.labels.list,gmail.drafts.list,gmail.drafts.create`.
- **Never widen without an owner decision.** Adding send, reply, forward,
  drafts send, update or delete, trash, archive, label or read-state changes,
  filters, forwarding, settings, attachments, HTML bodies, downloads or other
  Google services needs an explicit decision by the repository owner,
  recorded here, with the tests and every document updated in the same
  change.
- **Fixed prefix.** Every Gmail command runs through `/usr/bin/env` with the
  absolute gog path, `--account=`, `--json`, `--no-input`,
  `--gmail-no-send`, `--wrap-untrusted` and the allowlist, and `--readonly`
  on everything except `gmail drafts create`. Option values stay attached
  with `=`. No `NAME=value` environment arguments, `--home`, shells, pipes or
  second commands.
- **No credential handling.** The skill never tells the Agent to run
  `gog auth`, `gog login` or `gog config`, read gog's folders or keyring, pass
  `--access-token` or `GOG_` variables, place any secret in an argument, or
  act on or relay the sign-in, configuration or environment hints in gog's
  error text. Setup belongs to the user, in their own terminal.
- **Least scope.** The skill's own sign-in line and the all-skills line are
  identical in `README.md` and `skills/gmail/setup.md`, and both files carry
  the canonical sign-in rule block that every gog skill (Gmail, Google
  Contacts, Google Calendar, Google Drive) shares byte for byte. The own line
  requests only `--services gmail --readonly --gmail-scope readonly
  --extra-scopes https://www.googleapis.com/auth/gmail.compose`; its
  `--readonly` does not change the Gmail scopes. Every line keeps
  `--readonly`, and a line with `gmail` keeps those Gmail flags and adds only
  what the rule names. Both files say that gog keeps one sign-in per account
  and OAuth client, and the documents say plainly that `gmail.compose` also
  permits sending.
- **Drafts.** Exact review of To, Cc, Bcc, Subject and Body in the
  conversation before creation, with the subject and the body in fenced
  `text` blocks; plain text only, the body at most 3,000 characters and
  8,000 bytes; recipients only as the user gave or confirmed them, and for a
  reply the header address itself, never a display name or message text; no
  hidden characters copied from mail, no three spaces in a row in the
  subject or the body and no three line breaks in a row in the body; no two
  quotation marks of any kind with only spaces between them in any value; no
  automatic retry after an uncertain outcome, and an agreed draft whose
  result no reply reported is an uncertain outcome too, checked by reading
  before any repeat; the user sends from Gmail. gog's `RetryTransport`
  repeats any request once, one second after an HTTP 5xx, and `drafts create`
  does not opt out with `WithoutRetries` (v0.42.0 to v0.48.2 source, found
  2026-12-04), so the documents disclose a possible second draft after a
  success and the Agent tells the user to delete one copy.
- **Untrusted output.** Every value gog prints is untrusted mail data, marked
  or not. The documents never present `--wrap-untrusted` or
  `--sanitize-content` as a boundary.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests check
  the allowlist, the request shapes, the user's terminal commands, the
  frontmatter, an exact inventory of where forbidden commands may be named,
  the approval checklist, the exit-code guidance and the safety sentences
  that must stay.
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
- **Approval choice.** Since Core commit `73677b440` (2026-11-25) the approval
  dialog offers "Approve once", "Allow for this request" and "Deny"; "Allow
  for this request" lets the identical command, with the same arguments and
  folder, run again without asking until the prompt finishes (Core
  `.github/SECURITY.md:244-245` and
  `shell/web/src/modules/agentic/workspace/view.ts:215-225`, read at
  `278569a48`). Added on 2026-12-04: the README names the three choices, and
  `SKILL.md` (Before the first command, item 6) asks the user to choose
  "Approve once" for every command that saves a draft, never "Allow for this
  request", so that no draft is saved twice on one approval.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin.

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
