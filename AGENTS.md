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
  conversation before creation; plain text only; recipients only as the user
  gave or confirmed them, and for a reply the header address itself, never a
  display name or message text; no hidden characters copied from mail; no
  automatic retry after an uncertain outcome; the user sends from Gmail.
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
