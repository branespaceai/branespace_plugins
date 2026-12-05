# AGENTS.md - Asana skill (REST)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/asana/` and the
   directly affected tests. Read the four scripts and their tests before
   changing any command.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files, the scripts and the executable tests
   as the implementation truth. The sibling `skill.shopify` plugin is the
   structural pattern and `skill.figma` the pattern for fixed download hosts;
   the reviewed R&D design (revision 2), Asana's public API documentation and
   the Asana kick-start 0.1.0 it ported are background, not authority.

## Repository invariants

- **Skill-only plugin with one script and three modules.** No entrypoint,
  capability, setting or migration. `skills/asana/` holds `SKILL.md`, three
  reference pages, `asana_rest.py`, `asana_model.py`, `asana_fetch.py` and
  `asana_signin.py`, side by side. All four are non-executable,
  printable-ASCII files that use the standard library only and run on Python
  3.9 or later. `asana_rest.py` loads `asana_model.py` from its own folder by
  explicit path after its prefix checks, `asana_fetch.py` only for
  `attachment-text` and `asana_signin.py` only for `sign-in`; nothing imports
  them through the import path. `plugin.json` and the `SKILL.md` frontmatter
  carry byte-identical `name` and `description`, and `runtime_artifacts`
  lists exactly the files under `skills/`.
- **Allowed commands.** Exactly twelve: `check`, `whoami`, `workspaces`,
  `projects`, `project`, `sections`, `tasks`, `task`, `subtasks`, `stories`,
  `attachments` and `attachment-text`, run as `/usr/bin/env /usr/bin/python3 -I -S -B SCRIPT COMMAND --name=value ...`.
  The thirteenth word, `sign-in`, is the user's and refuses unless stdin and
  stdout are terminals, which they never are in a command Core starts
  directly; a pty wrapper such as `script` or `expect` fakes them, and the
  approval checklist's fixed prefix is what denies that. The script's
  `FORMS` table is the single statement of the commands and their option
  sequences. Each option appears once, in order, written `--name=value`;
  every listing may end with `--pages=N`. The script refuses anything else,
  and refuses to run without `-I`, `-S` and `-B`, below Python 3.9, with an
  OpenSSL or library-loader variable set, off POSIX, or when `HOME` is not
  the account home, before it loads OpenSSL or touches a file or the network.
- **Network.** Only `GET` requests to `https://app.asana.com/api/1.0` on the
  nine route patterns and the eight query keys of `asana_model.py`, with
  fixed fields and values, at most 5 per command; one form `POST` to
  `https://app.asana.com/-/token_info`, only from `whoami` with a personal
  access token and from every network command with OAuth; and one form
  `POST` to `https://app.asana.com/-/oauth_token` per OAuth command and for
  `sign-in`. At most 7 requests in all. No proxy, no redirect, no retry, no
  sleep, no cookie. The downloader contacts a host only when it is exactly
  one of `DOWNLOAD_HOSTS`, which is empty, without the token, and follows no
  redirect. No script holds a write route.
- **Credential.** The fixed file `~/.config/branespace-asana/token.json`,
  checked on open descriptors: not a link, the user's own, no group or world
  bits, at most 32 KiB, strict JSON with exactly `access_token` or exactly
  `client_id`, `client_secret` and `refresh_token`, each printable ASCII and
  no placeholder. Its values never appear in arguments, the environment,
  stdout, stderr, errors or files; the token goes only to `app.asana.com`.
  With OAuth every network command refreshes a one-hour token and stops with
  `scope_excess` unless every granted scope is one of the seven read scopes;
  a rotated refresh token stops it (`refresh_rotated`). Only `sign-in`
  creates the file, once, mode 600, with `O_EXCL`; the Agent never creates,
  reads or prints it.
- **Policy.** The fixed file `~/.config/branespace-asana/policy.json`, with
  the same descriptor checks, at most 8 KiB, exactly `workspace_ids` (1 to
  50) and `project_ids` (0 to 50, empty meaning every project). Without it,
  only `workspaces` and `projects` run, and only in a terminal.
- **Allowlist.** The kick-start's rules: workspaces checked before and after
  each read, projects before and after, tasks by their workspace and at
  least one direct membership, never an inherited one. Subtask rows outside
  the policy and projects or workspaces outside it are withheld and counted;
  memberships outside it print only as a count. A returned gid other than
  the one asked for, a project of another workspace, a task row without the
  listed project, a subtask of another parent, a section of another project
  and a story or attachment of another task refuse the whole reply.
- **Paging.** `--next=` values are signed with a key derived from the
  credential and carry the command, target, options, page, offset, offset
  digests and the policy digest; they expire after 15 minutes. The window is
  10 pages of 25.
- **Local writes.** Only `sign-in` writes, and only the credential file; no
  command stores state, cache, receipt or artifact, or writes to `outputs/`.
- **Output.** Two lines per command, the script line with all four digests
  and one result object, or only the result line when the prefix or
  environment check refuses; ASCII-escaped, under 65,536 bytes, with a fixed
  message per error code, and nothing on stderr. The README's four digest
  lines match the shipped files (tested), so any script change also changes
  the README and the version.
- **Release status.** Owner decision D9 of 2026-10-02: an R&D candidate for
  the Branespace Registry; it is now in Core's 0.1.0 Registry lock. Only the
  README's install sentence, pinned in `tests/support.py`, names the
  Registry; the catalog does not (owner's catalog rewrite of 2026-11-30).
- **Owner decisions of 2026-10-02.** D1 a skill with bundled stdlib scripts;
  D2 both credentials, the user's own OAuth app with read scopes preferred
  and a personal access token as the fallback; D4 read-only 0.1.0; D9 the
  release status; D3, D5 to D8 and D12 to D14 as the design recommends.
- **Never widen without an owner decision.** Any write, other routes,
  fields, scopes or hosts, download hosts, search, My Tasks, portfolios,
  goals, Asana's MCP server, any other OAuth flow, service accounts, token
  caching or stored state, retries or a stored pause, channel routes and
  Windows need an explicit decision by the repository owner, recorded here,
  with the tests and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests parse
  every documented request and option form with the script's own parser;
  compare the exit-code table, SKILL.md's exit-code sentences, both
  `next_status` lists, each command's documented data keys and commands.md's
  list of error extras with the script; derive the scopes each command needs
  from the requests and fields it sends and compare both scope tables with
  them; pin the documented limits to the script's constants; and check every
  fenced block's tag, the approval checklists item for item, the safety and
  other-tools sentences, the user's terminal lines, the host list, the digests
  and the frontmatter. Every in-process script run is checked: stderr stays
  empty, no piece of a fake credential value or of the signing key is printed,
  nothing changes in the temporary home, the working folder or the skill
  folder, every call names a route template, never a GID, `untrusted` is true
  exactly when the result carries Asana data, and each error has its fixed
  message and only its documented extras.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state the
  platform status plainly: Core's computer resource runs on macOS, Linux and
  Windows, but on Windows a conversation may run only Windows PowerShell
  commands, each approved on its own, not the `/usr/bin/env` commands this
  skill uses, so the skill cannot run there. On Linux the skill is untested:
  Core's Linux computer resource starts only where
  Branespace runs on a Python build it has verified.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; `asana_rest.py` stays within 900 lines,
  `asana_model.py` within 450, `asana_fetch.py` within 200 and
  `asana_signin.py` within 150, each under 64 KiB. No directory below the
  plugin root mixes files and folders.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md`, or any other plugin, from here.

## Evidence for Core claims

Checked read-only against Core commit `e4975d2e`. Paths are under
`branespace/` unless they start with `shell/`.

- Web Shell computer plans admit exactly `/usr/bin/env`, per operation, with
  the turn's `work` folder as cwd
  (`app/services/agents/sessions/runtime/sequential_runtime.py:393-402`).
- Later turns see only each earlier turn's submitted and output messages
  (`app/services/agents/sessions/context/history.py:123-133`).
- Each command uses one unit of the Run's computer allowance
  (`kernel/domain/agents/sessions/session_run_limits.py:23,32`).
- The approval dialog's title is always "Allow this computer operation?",
  and it shows the executable, arguments, folder, resource, fingerprint and
  expiry, never command output or a risk label
  (`shell/web/src/modules/agentic/sessions/computerApproval.ts:10,338-366`).
- The Web Shell renders answers as Markdown with links that open in a new
  tab (`shell/web/src/modules/agentic/workspace/markdown.ts:11-69,79-85,172-175`).
- A file read from the computer asks "Read this file?" and then "Send this
  file to the model?"
  (`shell/web/src/modules/agentic/functionTools/computerArtifactApproval.ts:157-164`).
- Conversation content is written as plain 0600 files
  (`bootstrap/adapters/object_store/local/store.py:19-20`).
- The local computer resources start each command with empty input and no
  terminal (`agentic_computer_resource_local`, macOS
  `execution.py:529-535`, Linux `launch.py:307-313`), as the user, with
  `HOME` set to the account's home.

## R&D and release qualification

Default to R&D mode: one narrow observable outcome, the closest real interface,
preserved failure evidence, the smallest change, and the exact scenario and the
smallest relevant tests rerun. Before any command expected to exceed 10 minutes,
explain why and obtain explicit approval. Enter release qualification only with
the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m unittest discover -s tests -t . -p 'test_script_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. The second line runs the
scripts' own tests on the system Python 3.9 or later, the binding runtime
check for Python 3.9; Ruff checks the scripts and their tests with a `py39`
target. Also run the suite on real Linux, for example in a
`python:3.14-slim` container without network and with Core on `PYTHONPATH`.
That image lacks PyYAML, so the checks that use Core's YAML frontmatter
parser skip there. No test contacts Asana or uses a real credential: the
script tests use a fake transport and a fake download host, refuse real
sockets and use obviously fake placeholders. Live checks are manual, by the
user, with their own credential in a harmless test workspace first. Report
exactly what was and was not run, and on which systems.
