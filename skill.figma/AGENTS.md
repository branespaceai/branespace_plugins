# AGENTS.md - Figma skill (REST)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/figma/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files, the script and the executable tests
   as the implementation truth. The sibling `skill.google_drive` plugin is the
   structural pattern; the reviewed R&D design (revision 2) and the Figma
   kick-start 0.1.0 it ported are background, not authority.

## Owner decisions

- 2026-10-16: the owner had the sibling reviews' history-window rule ported
  here, in R&D, keeping the version at 0.1.0: PYTHON is restated verbatim in
  one short line in every reply that reports a command's result, because
  Branespace passes on at most 10 earlier turns within 12,000 characters,
  and the Agent asks for it again when it no longer sees it; SCRIPT still
  comes only from this Run's skill read, never from an earlier message. The
  skill never changes anything in Figma, so the sibling reviews' rules for
  reviewed writes do not apply.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to PYTHON, in R&D, keeping the
  version at 0.1.0: PYTHON is never under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, in any letter case, and the
  tests also refuse a path with a `.` or `..` part.

## Repository invariants

- **Skill-only plugin with one bundled script.** No entrypoint, capability,
  setting or migration. `skills/figma/` holds `SKILL.md`, three reference
  pages and `figma_rest.py`, side by side. The script is a non-executable,
  printable-ASCII file that uses the standard library only and runs on
  Python 3.9 or later. `plugin.json` and the `SKILL.md` frontmatter carry
  byte-identical `name` and `description`, and `runtime_artifacts` lists
  exactly the files under `skills/`.
- **Allowed commands.** Exactly eight: `check`, `whoami`, `meta`, `tree`,
  `node`, `versions`, `comments` and `render`, run as
  `/usr/bin/env PYTHON -I -S -B SCRIPT COMMAND --name=value ...`. The
  script's `COMMANDS` table is the single statement of the commands and their
  options. Each option appears once, written `--name=value`; the script
  refuses anything else, and refuses to run without `-I`, `-S` and `-B`, on
  Python 3.6 to 3.8 or with an OpenSSL variable such as `SSL_CERT_FILE` set,
  before it loads OpenSSL or touches a file or the network: the part above
  that check imports only modules that never load OpenSSL, because OpenSSL 3
  reads `OPENSSL_CONF` as soon as `ssl` or `hashlib` loads. Python 3.5 and
  older cannot compile the script; the refusal on 3.6 to 3.8 follows from
  the code (no `__future__` import) and has not been run.
- **Network.** Only `GET` requests to `https://api.figma.com`, on fixed paths
  with fixed query keys, plus one credential-free download of a render from
  the five exact render hosts. No proxy, no redirect, no retry, and no other
  method or endpoint.
- **Token.** The fixed file `~/.config/branespace-figma/read-token`, checked
  on open descriptors: not a link, the user's own, no group or world bits,
  one token of printable ASCII. Its value never appears in arguments, the
  environment, stdout, stderr, errors or files, and it goes only to
  `api.figma.com` in the `X-Figma-Token` header. The skill never creates,
  reads or prints it; setup belongs to the user.
- **Local writes.** Only `render` writes: one PNG into the same turn's
  outputs folder, after the turn-layout, entry-count, size and name checks,
  created exclusively with mode 0600 and a name that carries no file key. The
  script keeps no other state.
- **Output.** One JSON object per command, ASCII-escaped, under 65,536 bytes,
  with a fixed message per error code, and nothing on stderr.
- **Release status.** Owner decision of 2026-10-01 made the skill an R&D
  candidate intended for the Branespace Registry, and it is now in Core's
  0.1.0 Registry lock
  (`docs/release/locks/0.1.0/official-plugin-archives.json`, line 1:
  `ai.branespace.skill.figma` 0.1.0). Since the owner's catalog rewrite of
  2026-11-30, `catalog.json` carries no release status and names no
  Registry, and `README.md`'s one install sentence, which `tests/support.py`
  pins, is the only place that names it. Change them together.
- **Never widen without an owner decision.** Comment or reply publishing,
  any other Figma write, other endpoints (image fills, plugin data,
  variables, teams, projects, webhooks), other render formats or artifacts,
  other hosts, Figma for Government, the Figma MCP or desktop servers, a
  token option, another token path or store, retries or a stored rate-limit
  pause need an explicit decision by the repository owner, recorded here,
  with the tests and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  parse every documented request and option form with the script's own
  parser; compare the exit-code table, SKILL.md's exit-code sentences and
  commands.md's list of error extras with the script; derive the scopes each
  command needs from the endpoints it calls and compare both scope tables
  with them; pin the documented limits to the script's constants; and check
  every fenced block's tag, the approval checklists item for item, the
  safety sentences, the user's terminal lines and the frontmatter. Every
  command a script test runs in-process is checked: stderr stays empty, no
  piece of the fake token is printed, and each error has its fixed message
  and only its documented extras; commands run through the shared `execute`
  helper are also checked to change no file but a successful render's.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS, Linux and Windows, that
  on Linux this skill has so far run only its `check` command, in a test
  container, and that on Windows a conversation may run only Windows
  PowerShell commands, each approved on its own, so the skill cannot run
  there.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file, and the script stays within 900 lines and 64 KiB. No
  directory below the plugin root mixes files and folders, so the script and
  the reference pages sit beside `SKILL.md`.
- **Versioning.** Any changed manifest or runtime-artifact byte, including the
  script, requires a new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change any other plugin
  from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
/usr/bin/python3 -B -m unittest discover -s tests -t . -p 'test_script_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. The second line runs the
script's own tests on Python 3.9, the macOS system interpreter; they need
nothing from Core. Also run the suite on real Linux, for example in a
`python:3.14-slim` container without network and with Core on `PYTHONPATH`.
That image lacks PyYAML, so the three checks that use Core's YAML frontmatter
parser skip there; the standard-library frontmatter check still runs. The
in-process script tests use a fake transport with sockets blocked and an
obviously fake token. Tests that start the script in a child process install
the same socket block before the script runs, except the few that run the
exact command line on paths that refuse before any network module loads.
None contacts Figma or uses a real credential. Live checks are manual,
by the user, with their own token and a harmless file. Report exactly what
was and was not run, and on which systems.
