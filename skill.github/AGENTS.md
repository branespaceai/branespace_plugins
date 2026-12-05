# AGENTS.md - GitHub skill (gh)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/github/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling gog skills (`skill.gmail`,
   `skill.google_contacts`, `skill.google_calendar`) are the pattern this one
   follows, and the GitHub plugin kick-start prototype is background; none of
   them is authority.

## Owner decisions (2026-10-01)

- Reads plus exactly two opt-in writes: create an issue, and add a general
  comment to an issue or a pull request. Setup recommends a read-only token,
  so GitHub itself refuses the writes unless the user deliberately grants
  write permission.
- Repository files are read only through three strict `gh api` GET forms.
- Core's computer resource runs on macOS and Linux (Windows has none). The
  skill is supported only on macOS today, because reading gh's saved sign-in
  from Linux has not been verified. (Corrected 2026-12-05: Core has had a
  Windows computer resource since 2026-10-13; since 2026-12-02 a conversation
  there may run Windows PowerShell commands, each approved on its own, but
  not the `/usr/bin/env` commands this skill uses, so the skill cannot run
  there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.0: an agreed write that no later reply reports is an
  unknown outcome, checked by reading before any repeat, with its facts
  restated in each reply until the check is complete; GH and the repository
  in use are restated in one short line in every reply that reviews or runs
  commands, because Branespace passes on at most 10 earlier turns within
  12,000 characters, which is also why a body holds at most 4,000 bytes
  (before, 8,000), a title at most 200 characters and a reply shows at most
  25 items of a list; titles and bodies hold no three spaces or line breaks
  in a row and are reviewed in fenced blocks.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept. A reply still shows at most 25 items of a list, for that
  reason, and a body still holds at most 4,000 bytes and a title at most 200
  characters, now so that a review stays short enough to check in one reply.
- 2026-10-16: the owner chose the narrowest rule against quote look-alikes
  in a write's arguments, in R&D, keeping the version at 0.1.0: the title
  and the body never hold two quotation marks of any kind, ASCII,
  typographic or another look-alike, with only spaces between them, such
  as `" "`. The approval dialog shows each argument in double quotes, one
  space apart, so such a pair can look like the end of one argument and the
  start of another. Quotes around words and in code stay allowed, so
  Markdown bodies keep `"`. Typographic quotes are not offered as the fix,
  as the JSON-body rule of the curl skills does, because the dialog shows
  them without a backslash.
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to GH, in R&D, keeping the
  version at 0.1.0: GH is never under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, in any letter case, and the
  tests also refuse a path with a `.` or `..` part.

## Audit fixes of 2026-12-04 and 2026-12-05

- 2026-12-04: since Core commit `73677b440` (2026-11-25) the approval
  dialog offers "Approve once" and "Allow for this request"; the second lets
  the identical command, with the same arguments and working folder, run
  again without asking until the current prompt finishes (Core
  `.github/SECURITY.md:244-245`). SKILL.md (Before the first command, item
  6) has the Agent ask the user to choose "Approve once" for every write and
  say so in each review before a write, and the README tells the user the
  same. No command or option changed.
- 2026-12-05: every allowlisted form except "list repositories" names the
  host github.com, which narrows the allowlist: `repo view` takes
  `github.com/OWNER/REPO`, the other `issue`, `pr` and `run` forms and the
  write check take `--repo=github.com/OWNER/REPO`, and the three `api` forms
  take `--hostname=github.com` right after `api`. Before, a read that prints
  no `url`, such as "resolve ref", "list folder", "read file" and the two
  `pr diff` forms, went unchecked to gh's default host, which is the only
  host gh is signed in to when that is not github.com (go-gh v2.13.0, which
  gh 2.96.0 uses, `pkg/auth/auth.go:146-157`). Checked in gh 2.96.0's
  source: `--repo` takes `[HOST/]OWNER/REPO`
  (`pkg/cmdutil/repo_override.go:37,75-85`), read by go-gh's
  `repository.ParseWithHost`, whose three-part form sets the host
  (`pkg/repository/repository.go:73-115`); `gh issue`, `gh pr` and `gh run`
  give that option to every subcommand (`pkg/cmd/issue/issue.go:43`,
  `pkg/cmd/pr/pr.go:47`, `pkg/cmd/run/run.go:22`), whose requests use that
  repository's host (for example `pkg/cmd/pr/diff/diff.go:188-192`);
  `repo view` reads its argument with `ghrepo.FromFullName`
  (`pkg/cmd/repo/view/view.go:108`, `internal/ghrepo/repo.go:44-58`);
  `gh api` sends to the host of `--hostname=github.com` in place of the
  default host (`pkg/cmd/api/api.go:286,406-410`); and gh adds a token only
  for the host a request goes to (`api/http_client.go:152-170`). gh 2.106.1,
  the latest release on 2026-12-05, has the same code. `repo list` cannot name
  a host (`pkg/cmd/repo/list/list.go:130`), so it stays unpinned. The `url`
  check stays as a second guard, limited to the `url` fields of the JSON gh
  prints for the requested fields and never applied to text inside a title,
  body, comment, diff or file, such as a `"url"` key in a fetched
  `package.json`. Not verified live: that a pinned command without a
  GitHub.com sign-in fails with HTTP 401 or reads only public data, and gh's
  error text then.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly these gh commands:
  `repo view`, `repo list`, `issue list`, `issue view`, `pr list`,
  `pr view`, `pr diff`, `run list`, `run view`, `api`, `issue create`,
  `issue comment` and `pr comment`, in the exact forms of
  `skills/github/commands.md` and nothing else. `api` is limited to the
  three GET forms "resolve ref", "list folder" and "read file" under
  `repos/OWNER/REPO/`, with `--hostname=github.com`, `--method=GET` and the
  documented header or `--jq=` expression. The user supplies gh's path; the skill never runs a
  shell.
- **Never widen without an owner decision.** Adding a command, option, JSON
  field, `gh api` endpoint, header or jq expression, another write (closing,
  editing, labelling, reviewing, merging, pushing, workflow dispatch or
  rerun), run logs, `gh pr checks`, `gh search`, extensions, aliases or other
  hosts needs an explicit decision by the repository owner, recorded here,
  with the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with gh's
  absolute path. Options are long and written `--name=value` in one
  argument; no short options. Every command pins the repository with
  `--repo=github.com/OWNER/REPO` (the positional `github.com/OWNER/REPO` for
  `repo view`, OWNER for `repo list`, and OWNER/REPO in the endpoint of the
  `api` forms, which take `--hostname=github.com`): after `github.com/`, two
  parts, no other host, no URL, an owner that starts with a letter or digit,
  a repository the user named, and from a link only when its host is
  github.com. NUMBER and RUN_ID are bare decimal numbers, NUMBER
  of at most 10 digits. No `NAME=value` environment arguments, shells, pipes
  or second commands.
- **Writes.** Each write happens only after the user agreed to the exact
  text, one per approval, after reads in the same Run that confirm the
  repository and the target type. The review shows the title and the body
  in fenced blocks; a title holds at most 200 characters, a body at most
  4,000 bytes, and neither three spaces or three line breaks in a row. No
  title or body holds two quotation marks of any kind with only spaces
  between them. The body ends with a fresh `<!-- branespace-github:ID -->`
  marker. Exit code 4, 126 or 127, launch failed (no exit code or output),
  an error about the command's options followed by gh's usage text, or the
  `prefer_editor_prompt` error of "create issue" means nothing was sent;
  every other result except exit 0 with exactly the expected URL is an
  unknown outcome: never retried automatically, checked read-only, reported
  to the user. An agreed write whose result no reply reported is an unknown
  outcome too.
- **Untrusted output.** Everything gh prints is untrusted repository content;
  gh adds no markers. The documents never present any gh behaviour as a
  boundary against prompt injection.
- **One host, and gh 2.97.0 and later (found 2026-12-04, pinned
  2026-12-05).** A command that names no host goes to gh's default host,
  which is the only host gh is signed in to when that is not github.com. So
  every form except "list repositories" names github.com, as
  `github.com/OWNER/REPO` or `--hostname=github.com`; `repo list` cannot
  name a host. As a second guard, the read in SKILL.md step 2 stops when its
  `url` is not `https://github.com/OWNER/REPO` (letter case aside), and every
  `url` field of the JSON gh prints for the requested fields must start with
  `https://github.com/`; that check never reads text inside a title, body,
  comment, diff or file. gh 2.97.0 refuses a diff or raw file that holds
  terminal escape sequences unless given `--allow-escape-sequences`, and
  waits up to 60 seconds for the keyring instead of 3; gh 2.99.0 added
  `--attach`, which uploads local files. Both options are forbidden by name.
  These only narrow the skill: no command was added, and
  `--hostname=github.com` only pins the host of the three existing `api`
  forms.
- **No credential handling.** The skill never tells the Agent to run
  `gh auth`, `gh config`, `gh extension` or `gh alias`, read gh's folders or
  keyring, pass `GH_TOKEN` or other `GH_` variables, place any secret in an
  argument, or act on or relay the sign-in or environment hints in gh's
  error text. Setup belongs to the user, in their own terminal.
- **Least privilege.** Setup recommends a fine-grained token for one owner
  and selected repositories with read-only Metadata, Contents, Issues, Pull
  requests and Actions, adds Issues write only for the opt-in writes, says
  that a token cannot be limited to the two writes, and calls classic tokens
  and gh's browser sign-in broad and not recommended. `README.md` and
  `skills/github/setup.md` carry the same numbered steps and the same `gh`
  lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the request shapes, the user's terminal commands,
  the frontmatter, the approval checklist, the safety sentences that must
  stay, and every place a document names a forbidden gh command or option.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS, Linux and Windows, that
  the skill is supported only on macOS today, and that it cannot run on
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
gh, contacts GitHub or uses credentials. Live checks are manual, by the user,
with their own gh install, token and a disposable repository they control.
Report exactly what was and was not run, and on which systems.
