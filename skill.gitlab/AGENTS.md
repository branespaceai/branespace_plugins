# AGENTS.md - GitLab skill (glab)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/gitlab/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.github` is the template this skill mirrors
   command for command; it is a pattern, not authority for this plugin.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27. The scope below was
proposed on 2026-11-27 and accepted by the owner on 2026-11-28.

- Reads plus exactly two opt-in writes, the counterparts of `skill.github`:
  create an issue, and add a note to an issue or merge request. Setup
  recommends a personal or project access token with the `read_api` scope
  only, so GitLab itself refuses the writes unless the user deliberately
  creates the token with the broader `api` scope, which the README says
  plainly.
- Hosts: gitlab.com plus at most one self-managed GitLab host that the user
  names. Every command pins that host, and links to other hosts are refused.
- Reads: view projects and list a group's or a user's projects; list and
  read issues and merge requests with their notes; read a merge request's
  diff; list and read pipelines, never job logs; list folders and read
  files through strict `glab api` GET forms.
- Never merge, push, close, edit, delete, approve, retry or run pipelines,
  or change settings.
- glab is pinned at 1.133.0, as `skill.github` pins gh.

## Hardening ported from skill.github

The owner decisions recorded in `skill.github`'s AGENTS.md (2026-10-01 and
2026-10-16) apply here as hardening, ported on 2026-11-27 without widening, in
R&D, keeping the version at 0.1.0:

- Repository files are read only through strict `glab api` GET forms.
- Core's computer resource runs on macOS and Linux (Windows has none). The
  skill is supported only on macOS today, because reading glab's saved
  sign-in from Linux has not been verified.
- Plugins never change Core.
- An agreed write that no later reply reports is an unknown outcome,
  checked by reading before any repeat, with its facts restated in each
  reply until the check is complete; GLAB, the self-managed host and the
  project in use are restated in one short line in every reply that reviews
  or runs commands, because in a long conversation Branespace replaces the
  oldest turns with a summary that need not keep exact values; a body holds
  at most 4,000 bytes and a title at most 200 characters, so that the user
  can compare them in the approval dialog, and a reply shows at most 25
  items of a list; titles and bodies hold no three spaces or line breaks in
  a row and are reviewed in fenced blocks. `skill.github` gives Core's old
  fixed window of earlier turns as the reason for these rules; Core removed
  that window on 2026-10-25 (commit `305c0dd10`), and the rules and limits
  stay for the reasons above.
- The narrowest rule against quote look-alikes in a write's arguments: the
  title and the body never hold two quotation marks of any kind, ASCII,
  typographic or another look-alike, with only spaces between them, such as
  `" "`. The approval dialog shows each argument in double quotes, one space
  apart, so such a pair can look like the end of one argument and the start
  of another. Quotes around words and in code stay allowed, so Markdown
  bodies keep `"`. Typographic quotes are not offered as the fix, as the
  JSON-body rule of the curl skills does, because the dialog shows them
  without a backslash.
- Ported from skill.github's owner decision of 2026-10-16, keeping the
  version at 0.1.0: GLAB is never under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, in any letter case, and the
  tests also refuse a path with a `.` or `..` part.

## Judgment calls (accepted by the owner on 2026-11-28)

Proposed on 2026-11-27 together with the scope and accepted with it. Each
changes only what glab or GitLab requires, and none widens the scope above:

- The project is always named as the URL `https://HOST/PROJECT`, because
  glab 1.133.0 reads `HOST/PROJECT` as a group named HOST on gitlab.com
  whenever it has no sign-in for HOST.
- Projects are listed through two `glab api` GET forms with `--hostname=`
  (`groups/GROUP_ID/projects` and `users/USERNAME/projects`), because
  `glab repo list` always asks glab's default host or the working folder's
  host and cannot be pinned.
- Fixed `--jq=` expressions take the place of the field lists that
  `skill.github` passes to gh, because glab prints whole GitLab objects,
  which can hold tokens, email addresses and settings.
- There is no "resolve ref" form: GitLab's REST API has no SHA-only answer
  and `glab api` has no output filter, so resolving a branch would print the
  commit's author and committer email addresses. Files are read at a
  branch, tag or SHA, preferring a SHA that glab output already shows.
- There is no "list changed files" form, because glab cannot list a merge
  request's changed files without printing their changes; the Agent asks
  the user before every "read diff" instead of only when a listed file looks
  secret.
- A note on a merge request uses `glab mr note create` with
  `--resolvable=false`, a plain note like a note on an issue, because the
  default resolvable thread can block merging.
- Stricter than the template: a write stops when the target's
  `discussion_locked` is true, and no line of a title or body may start with
  `/`, even after spaces and even when the user typed it, because GitLab runs
  such a line as a quick action.
- Setup also turns off glab's update check, which asks gitlab.com once a day
  even for a self-managed host, alongside its telemetry.

## Review fixes of 2026-11-28

The owner approved this fix round on 2026-11-28, keeping the version at
0.1.0 because nothing had been committed or published:

- Since Core commit `73677b440` (2026-11-25) the Web Shell approval offers
  Approve once and Allow for this request; the second lets the identical
  command, with the same arguments and folder, run again without asking
  until the prompt finishes. The documents no longer say that each approval
  is limited to a single run: the README and safety.md tell the user to choose
  Approve once for every write, the Agent says so in every write review,
  and the rule against retrying an unknown write outcome names the reason.
- Core installs signed Registry packages (ADR-176). This plugin has not
  been published to a Registry yet, so it is installed from a local folder.

### Proposed 2026-11-28, awaiting owner confirmation

- The `--jq=` expressions of "read issue with notes", "read merge request
  with notes" and "read pipeline" stop with a `--jq error` when glab prints
  no `Notes`, `Discussions` or `jobs` key, through
  `if del(.KEY) == . then error(null) else [...] end`, instead of printing
  an empty list. glab 1.133.0 always prints these keys, with `null` for an
  empty list, so only a renamed key stops the command; the test, which
  forbids `"` in an expression, rules out `has("Notes")`, and `error(null)`
  prints no other data.
- The Agent never takes a value from a summary of earlier turns or earlier
  command results, and asks again when GLAB, the host or the project is no
  longer visible word for word.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly these glab commands:
  `repo view`, `issue list`, `issue view`, `mr list`, `mr view`, `mr diff`,
  `ci list`, `ci get`, `api`, `issue create`, `issue note` and
  `mr note create`, in the exact forms of `skills/gitlab/commands.md` and
  nothing else. `api` is limited to the four GET forms "list group
  projects", "list user projects", "list folder" and "read file", with
  `--method=GET` and `--hostname=HOST`. The user supplies glab's path; the
  skill never runs a shell.
- **Never widen without an owner decision.** Adding a command, option,
  `--jq=` expression or field, `glab api` endpoint or query parameter,
  another write (closing, editing, labelling, approving, merging, pushing,
  running or retrying pipelines), job logs, CI/CD variables, `glab repo list`,
  `glab search`, aliases, a second self-managed host or another host needs
  an explicit decision by the repository owner, recorded here, with the
  tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with glab's
  absolute path. Options are long and written `--name=value` in one
  argument, apart from the bare `--comments`, `--closed`, `--merged` and
  `--all`; no short options. Every issue, mr and ci command pins the host and
  project with `--repo=https://HOST/PROJECT` (`repo view` takes the same URL
  as its argument), and every `api` command names `--hostname=HOST` and the
  project as its URL-encoded path. HOST is `gitlab.com` or the one
  self-managed host the user named, PROJECT has two or more parts that start
  with a letter, digit or `_`, and a link is used only when its host is
  exactly HOST. NUMBER and PIPELINE_ID are bare decimal numbers, NUMBER of
  at most 10 digits. No `NAME=value` environment arguments, shells, pipes or
  second commands.
- **Writes.** Each write happens only after the user agreed to the exact
  text, one per approval, after reads in the same Run that confirm the
  project and the target type. The review tells the user to choose Approve
  once, never Allow for this request, and shows the title and the body in
  fenced blocks; a title holds at most 200 characters, a body at most 4,000
  bytes, and neither three spaces or three line breaks in a row. No title or
  body holds two quotation marks of any kind with only spaces between them.
  No line of a title or body starts with `/`. The body ends with a fresh
  `<!-- branespace-gitlab:ID -->` marker. Exit code 126 or 127, launch
  failed (no exit code or output), an option error that starts with
  `unknown flag:`, `unknown shorthand flag:`, `flag needs an argument:` or
  `invalid argument`, or the `failed to read the access token` error means
  nothing was sent; every other result except exit 0 with exactly the
  expected URL is an unknown outcome: never retried automatically, checked
  read-only, reported to the user. An agreed write whose result no reply
  reported is an unknown outcome too.
- **Untrusted output.** Everything glab prints is untrusted project content;
  glab adds no markers. The documents never present any glab behaviour as a
  boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run
  `glab auth`, `glab config`, `glab alias` or `glab token`, read glab's
  folders or keyring, pass `GITLAB_TOKEN` or other `GITLAB_` or `GLAB_`
  variables, place any secret in an argument, or act on or relay the sign-in
  or environment hints in glab's error text. Setup belongs to the user, in
  their own terminal.
- **Least privilege.** Setup recommends a personal access token, or a
  project access token with the Reporter role for one project, with the
  `read_api` scope only; the `api` scope only for the opt-in writes, saying
  that `api` allows every API action of the token's account and that a token
  cannot be limited to the two writes. `README.md` and
  `skills/gitlab/setup.md` carry the same numbered steps and the same `glab`
  lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the request shapes, the user's terminal commands,
  the frontmatter, the approval checklist, the safety sentences that must
  stay, and every place a document names a forbidden glab command or option.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS and Linux and that the
  skill is supported only on macOS today.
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

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Core's virtual environment has no
`ruff`, so use one on `PATH`. Also run the suite on real Linux, for example
in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
glab, contacts GitLab or uses credentials. Live checks are manual, by the
user, with their own glab install, token and a disposable project they
control. Report exactly what was and was not run, and on which systems.
