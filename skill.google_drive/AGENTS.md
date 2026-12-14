# AGENTS.md - Google Drive skill (gog)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/google-drive/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling `skill.gmail`, `skill.google_contacts`
   and `skill.google_calendar` plugins are the pattern this one follows, and
   `skill.google_calendar` is the reference for the shared gog-skill
   convention; they and the earlier Google Drive kick-start are background,
   not authority.

## Owner decisions

- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.1 although the runtime artifacts changed (see Versioning):
  GOG and ACCOUNT are restated in one short line in every reply that shows a
  review or reports a command's result, and each reply stays under about
  6,000 characters with at most 25 listed items, because Branespace passes
  on at most 10 earlier turns within 12,000 characters; an answer about file
  content now keeps that same, lower limit. The Earlier turns sentences are
  worded the same in every gog skill.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to GOG, in R&D, keeping the
  version at 0.1.1 although the runtime artifacts changed (see Versioning):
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
  `drive ls`, `drive drives`, `drive get` and `drive download`, plus the
  optional `gog --version` check. The ten fixed tails and the two field
  masks are those in `SKILL.md`; `drive download` runs only with `--out=-`.
  The user supplies gog's path; the skill never runs a shell. The allowlist
  argument is exactly
  `--enable-commands-exact=drive.ls,drive.drives,drive.get,drive.download`.
- **Never widen without an owner decision.** Adding uploads or any other
  Drive write, sharing and permissions, comments, labels, revisions,
  changes, activity, full-text search, other export formats, binary files,
  files on disk, artifact acquisition, owner or sharing fields, `docs`,
  `sheets` or `slides` commands or other Google services needs an explicit
  decision by the repository owner, recorded here, with the tests and every
  document updated in the same change.
- **Fixed prefix.** Every Drive command runs through `/usr/bin/env` with the
  absolute gog path, `--account=`, `--json` (except for `drive download`),
  `--no-input`, `--readonly`, `--wrap-untrusted` and the allowlist. Option
  values stay attached with `=`. File and folder IDs come only from gog's
  `id` or `targetId` fields. No `NAME=value` environment arguments,
  `--home`, `--client`, shells, pipes or second commands.
- **No files on disk.** `drive download` always ends with `--out=-`. Never
  `--out=` with a path, a second `--out=`, `--output`, `--overwrite` or
  `--tab`, and the skill never writes to the workspace's work or outputs
  folders. Any other `--out=` lets gog write Drive bytes, including a
  stranger's file, to any path the user can write, which can run code later.
- **One of each prefix flag.** Every prefix flag appears exactly once, before
  `drive`. Never `--acct`, `-a`, `--machine`, `-j`, `--non-interactive`,
  `--noninteractive`, a combined short form such as `-ja`,
  `--enable-commands=` or a repeated prefix flag, because gog keeps the last
  value and accepts root flags after the command words.
- **No credential handling.** The skill never tells the Agent to run
  `gog auth`, `gog login` or `gog config`, read gog's folders or keyring, pass
  `--access-token` or `GOG_` variables, place any secret in an argument, or
  act on or relay the sign-in, configuration or environment hints in gog's
  error text. Setup belongs to the user, in their own terminal.
- **Least scope.** The `gog auth add` lines in `README.md` and
  `skills/google-drive/setup.md` are identical and in the same order: the
  Drive-only line `gog auth add you@gmail.com --services drive --readonly`,
  the all-four line of the canonical block, and the Drive-local,
  untried metadata-only line. Every one has `--readonly`; none has
  `--drive-scope`, `--client` or `--services user`. The Drive-only line
  follows the canonical rule. Both files say that gog keeps one sign-in per
  account and OAuth client.
- **Shared gog-skill convention.** The canonical sign-in block (inserted byte
  for byte after the Drive-only line and its scope explanation in both
  `README.md` and `setup.md`), the names-only `GOG_` and `XDG_` environment
  check in setup step 5, and the structural approval checklist in
  `README.md` and `safety.md` track the convention shared by all gog skills.
  Change them only in an owner-approved change that keeps them in sync with
  the other gog skills; this plugin's tests pin the block, the rule, the
  check and the checklist.
- **Untrusted output.** Every value gog prints is untrusted Drive data,
  whether or not gog wrapped it; never present `--wrap-untrusted` as a
  boundary. File text from `drive download` is never marked.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the allowlist, the prefixes and tails, the request shapes, the
  forbidden-mention inventory (backticked spans and unquoted `gog` or
  `drive` command words, against every top-level gog v0.42.0 command and
  alias), the safety sentences, item-for-item parity of the README and
  `safety.md` checklists, the exit-code guidance, the sign-in lines and
  canonical block, the environment check, every user terminal line, the
  fenced-block tags in `README.md` and `setup.md` and the frontmatter.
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
  docs or `SECURITY.md` for this plugin, and never change `skill.gmail`,
  `skill.google_contacts`, `skill.google_calendar` or any other plugin from
  here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. Also run the suite on real
Linux, for example in a `python:3.14-slim` container without network and with
Core on `PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
gog, contacts Google or uses credentials. Live checks are manual, by the user,
with their own gog install and Google account. Report exactly what was and
was not run, and on which systems.
