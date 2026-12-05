# AGENTS.md - OneDrive and SharePoint files skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/onedrive/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.outlook_mail` (Microsoft Entra apps and
   Ortie) and `skill.google_drive` (file-reading shapes and limits) are the
   templates this one follows, and the curl skills (`skill.notion`,
   `skill.quickbooks`) the pattern for curl and token files; none of them is
   authority.

## Scope (accepted by the owner on 2026-11-28)

Proposed on 2026-11-27; the owner accepted it on 2026-11-28, including the
token-file sign-in:

- List and search files and folders the user names, in the user's OneDrive
  and in SharePoint document libraries, read their metadata, and read text
  content within a size limit.
- At most one opt-in write after the user agrees to the exact content:
  upload one new small text file into a folder the user names, failing if
  the name already exists (never overwrite).
- Never delete, move, rename, share or change permissions.

## Judgment calls (accepted by the owner on 2026-11-28)

- Token hand-off: Ortie has no way to run another program with a token or
  to write one to a file. The user writes each access token into a curl
  configuration file through a pipe from `ortie token show`, in their own
  terminal; the Agent runs only curl with `-K`, never Ortie. The token is
  never an argument, never printed and never in a file the Agent reads; it
  sits in a mode-600 file for its 60 to 90 minutes, and the user renews it.
- Tool versions: Microsoft Graph v1.0, curl 7.87.0 or newer (written against
  curl 8.7.1) and Ortie 3.0.0, its latest release on 2026-11-27, whose
  configuration paths and commands differ from the Ortie 2.2.0 that
  `skill.outlook_mail` was written against.
- Two Entra apps, ported from the outlook owner decision: the read app with
  `User.Read`, `Files.Read.All`, `Sites.Read.All` and `offline_access`, and
  only for saving, the upload app with `User.Read`, `Files.ReadWrite` and
  `offline_access`, each with its own Ortie account and token file.
- The write is narrower than proposed: saves go only to folders of the
  user's own OneDrive (`/me/drive`), because a SharePoint write needs
  `Files.ReadWrite.All` or `Sites.ReadWrite.All`, which can change every file
  the user can edit in every site.
- No overwrite: Microsoft's simple upload replaces by default, and its PUT
  page does not document `@microsoft.graph.conflictBehavior`; the driveItem
  page documents it for creating items, in the URL. Each save names `fail`
  and runs only after a read-only "check name" reported `itemNotFound` in the
  same Run.
- Left out: recent files and files shared with the user (Microsoft retires
  both routes in November 2026), paging (Microsoft says to fetch its whole
  next-page address, which would put an opaque URL into the approval), the
  drive-wide `/me/drive/search` route, Word, Excel, PowerPoint, PDF and
  OneNote content, and national clouds.
- Search: Microsoft's only drive search matches names, metadata and file
  text. `skill.google_drive` lists full-text search among the things that
  need an owner decision, which the owner gave with the scope.
- Content reads follow exactly one redirect (`-L`, `--max-redirs 1`) to
  Microsoft's download address, relying on curl not passing the
  `Authorization` header to another origin.
- Platform: the skill can run on macOS and Linux, because the Agent's
  commands run only curl and Ortie runs only in the user's terminal.

## Ported from the templates' owner decisions

- 2026-10-16 hardening (outlook and google_drive): CURL, READ_CONFIG and,
  once given, UPLOAD_CONFIG are restated in one short line in every reply
  that shows a review or reports a command's result; a saved text holds at
  most 4,000 bytes, and a reply shows at most 25 items and stays under about
  6,000 characters (the templates' reason, a Core cap of 10 earlier turns
  within 12,000 characters, is gone: see the 2026-11-28 choices below); an
  agreed save that no later reply reports is an uncertain outcome, checked
  by reading before any repeat, with its facts restated in each reply until
  the check is complete; the text is reviewed in a fenced block and holds
  no three spaces or three line breaks in a row.
- 2026-10-16 quote pairs (outlook): the saved text never holds two quotation
  marks of any kind, ASCII, typographic or another look-alike, with only
  spaces between them, such as `" "`, because the approval dialog shows each
  argument in double quotes, one space apart. Quotes around words stay
  allowed, and typographic quotes are not offered as the fix.
- 2026-10-16 tool path (the curl skills, as ported to outlook and
  google_drive): CURL is never under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, in any letter case, and the
  tests also refuse a path with a `.` or `..` part.
- 2026-10-01 two-app split (outlook): consent is per app and a token carries
  every permission granted to its app, so only a separate registration keeps
  the read token read-only.

## Owner instructions from the 2026-11-28 fix round

- Approvals: since Core commit 73677b440 (2026-11-25), the Web Shell offers
  "Approve once" and "Allow for this request"; the second lets an identical
  command, with the same arguments and working directory, run again without
  asking until the prompt finishes. The skill asks the user to choose
  "Approve once" for every save, and both approval checklists say so.
- Registry: Core installs signed Registry packages (ADR-176, accepted). This
  plugin has not been published to a Registry yet, so for now it is
  installed from a local folder.
- 2026-12-05 correction: the plugin has since been published. Core's 0.1.0
  Registry lock, `docs/release/locks/0.1.0/official-plugin-archives.json`,
  first committed on 2026-11-30 (Core `eef61d32f`), lists
  `ai.branespace.skill.onedrive` 0.1.0, and the public Registry snapshot read
  on 2026-12-05 shows that version published on 2026-12-01. A local folder
  is for development.

## New choices (proposed 2026-11-28, awaiting owner confirmation)

- Earlier turns: Core commit 305c0dd10 (2026-10-25) removed the cap of 10
  earlier turns within 12,000 characters; when a conversation no longer
  fits the model's budget, Core replaces older turns with a summary. The
  restating rules stay, because a summary need not keep a path or an ID
  exactly, and so do about 6,000 characters per reply, 25 items per reply
  and 4,000 bytes per saved text, because a long reply brings the summary
  sooner and a review repeats the whole text. None of these limits is
  forced by Core any more. New rule: a summary of earlier turns is not an
  earlier message, so the Agent takes no path or ID from it.
- Version check: the optional `--version` check stays and is now listed in
  `skills/onedrive/commands.md` and in both approval checklists, as in
  `skill.outlook_mail`, rather than dropped.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed requests.** The skill may run exactly ten requests: "my drive",
  "find site", "list libraries", "list top folder", "list folder", "search
  drive", "read details", "read text file", "check name" and "upload text
  file", in the exact forms of `skills/onedrive/commands.md`, plus the
  optional `--version` check. The user supplies curl's path and the token
  files' paths; the skill never runs a shell and never runs Ortie.
- **Never widen without an owner decision.** Adding deletes, moves, renames,
  copies, sharing, permissions, versions, restores, other methods or routes,
  overwrites or another `@microsoft.graph.conflictBehavior` value, saves to
  SharePoint or other drives, paging through `@odata.nextLink`, recent or
  shared-with-me listings, Office or PDF content, files on disk, other curl
  options, `beta` routes, other hosts, or `Files.ReadWrite.All` and
  `Sites.ReadWrite.All` needs an explicit decision by the repository owner,
  recorded here, with the tests and every document updated in the same
  change.
- **Fixed prefixes.** Every command runs through `/usr/bin/env` with the
  absolute curl path and one of three fixed prefixes: `-q` first, HTTPS only,
  no redirect, `--fail-with-body`, a 90-second limit, a reply-size limit and
  `-K` with the read token file; "read text file" adds `-L` with one redirect
  and a 65,536-byte limit, and "upload text file" uses the upload token file.
  The last argument is the only URL, under `https://graph.microsoft.com/v1.0/`.
  Query parameters go only through the documented `--url-query` values. No
  `NAME=value` environment arguments, other options, shells, pipes or second
  commands.
- **Saves.** Exact review of the folder, the file name and the text in the
  conversation before the save, the text in a fenced block; a new `.txt` or
  `.md` file of 1 to 4,000 bytes in a folder of the user's own OneDrive, sent
  with `--data-raw`, which never reads a file, and
  `@microsoft.graph.conflictBehavior=fail`; "check name" first in the same
  Run; one save per Run; no automatic retry after an uncertain outcome, which
  is checked by reading.
- **Untrusted output.** Every value curl prints is untrusted file data; curl
  adds no markers. The documents never present any curl or Microsoft
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run
  `ortie`, `security`, `secret-tool` or any keychain tool, read a token file,
  Ortie's configuration or the keyring, pass environment variables, place
  any secret in an argument, or act on or relay the sign-in, configuration or
  environment hints in error text. Setup belongs to the user, in their own
  terminal.
- **Least privilege.** The two apps' permissions are exactly those above, and
  the field lists request no download links, owners, authors or sharing
  data. `README.md` and `skills/onedrive/setup.md` carry the same numbered
  steps, the same terminal lines and the same configuration files.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the request forms, the saved text and file name, the user's
  terminal lines and configuration files, the frontmatter, the approval
  checklist, the safety sentences that must stay, and every place a document
  names a forbidden curl option, method, route or Ortie command.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows and that the skill can run on macOS and Linux but not on Windows,
  where a conversation may run only Windows PowerShell commands.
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
Before release, run one live rehearsal with a Microsoft 365 account, including
a SharePoint library, and one with a personal Microsoft account.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
ruff format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read.
Core's virtual environment has no `ruff`, so use one on `PATH`. Also run the
suite on real Linux, for example in a `python:3.14-slim` container without
network and with Core on `PYTHONPATH`. That image lacks PyYAML, so the three
checks that use Core's YAML frontmatter parser skip there; the
standard-library frontmatter check still runs. Tests read only this
repository and Core's validators; none runs curl or Ortie, contacts
Microsoft or uses credentials. Live checks are manual, by the user, with
their own curl and Ortie, Entra apps and account. Report exactly what was
and was not run, and on which systems.
