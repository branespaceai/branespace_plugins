# AGENTS.md - Meetings and recordings for Zoom

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/zoom/` and the
   directly affected tests. Read the scripts and their tests before changing
   any command.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files, the scripts and the executable tests
   as the implementation truth. The sibling `skill.shopify` plugin is the
   structural pattern; the reviewed R&D design (revision 2), Zoom's public
   developer documentation and the Zoom kick-start 0.1.0 are background, not
   authority.

## Repository invariants

- **Skill-only plugin with seven scripts.** No entrypoint, capability,
  setting or migration. `skills/zoom/` holds `SKILL.md`, three reference
  pages and seven scripts side by side: the entry scripts `zoom_rest.py`,
  `zoom_review.py` and `zoom_write.py`, and the modules `zoom_model.py` (pure
  rules, no I/O import), `zoom_store.py` (every file, lock and flush),
  `zoom_fetch.py` (the transcript downloader, the only code that resolves
  names) and `zoom_signin.py` (the only code that binds a socket). All are
  non-executable, printable-ASCII files that use the standard library only
  and run on Python 3.9 or later. Modules load by explicit path from the
  entry script's own folder, after its self-check; nothing imports them
  through the import path. `plugin.json` and the `SKILL.md` frontmatter carry
  byte-identical `name` and `description`, and `runtime_artifacts` lists
  exactly the 11 files under `skills/`.
- **Allowed commands.** `zoom_rest.py`: `check`, `whoami`, `meetings`,
  `meeting`, `sessions`, `recordings`, `files` and `transcript`;
  `zoom_review.py`: `review-create`, `review-update`, `receipts` and
  `reconcile`; `zoom_write.py`: `create` and `update`; each run as
  `/usr/bin/env /usr/bin/python3 -I -S -B SCRIPT COMMAND --name=value ...`.
  Each script's `FORMS` table is the single statement of its commands and
  option sequences. The scripts refuse anything else, and refuse to run
  without `-I`, `-S` and `-B`, below Python 3.9, with an OpenSSL or
  library-loader variable set, off POSIX, or when `HOME` is not the account
  home, before they load OpenSSL or touch a file or the network.
- **Terminal-only words.** `zoom_rest.py sign-in`, `zoom_write.py sign-in`,
  `zoom_write.py whoami` and `zoom_write.py resolve` refuse without a
  terminal on stdin and stdout, whenever the script or the folder lies in a
  turn workspace, and when `PWD` is missing or names another folder than the
  real one. A pty wrapper such as `/usr/bin/expect` could still give
  them a terminal, so the approval checklist's fixed prefix and its `script`
  and `expect` denials are the guard. SKILL.md never lists them as allowed.
- **Turn-folder rule.** `review-create`, `review-update`, `create` and
  `update` run only from a turn's `work` folder, which `PWD` must also name,
  with that turn's own script copy; Core sets `PWD` to the folder it chose,
  and `/usr/bin/env -C` or a wrapper's `cd` cannot move it. A write needs a
  review recorded in an earlier turn: another turn, whose folder was made in
  a later second than the review (birth time, else status-change time).
- **Texts and time zones.** New topics and agendas refuse a word that mixes
  look-alike alphabets (`mixed_scripts`), and three spaces or, in an agenda,
  three line breaks in a row (`characters`), because the agreement's fenced
  blocks do not wrap (ported from the sibling reviews on 2026-10-16, keeping
  the version at 0.1.0). A new meeting carries the host's
  profile time zone, or `UTC`, as reviewed; an update never sends one.
- **Network.** Only `https://zoom.us/oauth/token` and
  `https://api.zoom.us/v2`, on the fixed routes and query keys of the route
  tables, through an explicit-phase `http.client` transport with TLS 1.2 or
  later; for `transcript` only, the download hosts of `zoom_fetch.py` with
  explicit public-address checks and a pinned socket. No proxy, no redirect
  on an API reply, no retry, no sleep, no cookie, at most 9 requests per
  command. Only `zoom_write.py` holds the write routes.
- **Credentials and rotation.** `~/.config/branespace-zoom/read.json` (a
  signed-in or Server-to-Server read app) and `write.json` (a signed-in write
  app only), checked on open descriptors: not a link, no hard link, the
  user's own, no group or world bits, at most 32 KiB, strict JSON with exactly
  one accepted key set. A refresh writes a durable pending marker first; any
  doubt ends in `signin_required`, never in a second use of the old token; a
  new token is saved by rename before the new access token is used. Values
  never appear in arguments, the environment, stdout, stderr, errors or
  files other than their own. Access tokens are never stored.
- **Scopes.** The allow-lists of six read and four write scopes are checked
  on the token reply, before any API request; `scope_excess` names the scopes
  to remove. The documents say that a broader Server-to-Server app's secret
  still goes to Zoom first.
- **State, receipts and uncertainty.** The state folder holds `state.lock`,
  `state.key`, `cooldown.json`, review records and receipts, outside every
  Branespace home. A receipt is durable before the one write request; it
  keeps in clear only IDs, times, states and field and setting names, each
  value as a digest keyed with `local.key`, and the payload and fingerprint
  digests keyed with `state.key`, which is made before the first record and
  never made again while records exist (`state_unsafe`). Its state changes
  only as `zoom_store.check_transition` allows. An uncertain outcome is never
  converted: `resolve` records the user's verdict and leaves the state.
  Guards match on account and host IDs in clear, so a new `local.key` lifts
  none.
- **Output.** Two lines per command, the script line with all seven digests
  and one result object, plus the `claimed` line of a write, or only the
  result line when the prefix or environment check refuses; ASCII-escaped,
  under 65,536 bytes, one fixed message per error code, nothing on stderr.
  The README's seven `SHA-256` lines match the shipped files (tested), so
  any script change also changes the README and the version.
- **Release status.** Owner decision D4 of 2026-10-02 made the skill an R&D
  candidate intended for the Branespace Registry, and it is now in Core's
  0.1.0 Registry lock
  (`docs/release/locks/0.1.0/official-plugin-archives.json`, line 1:
  `ai.branespace.skill.zoom` 0.1.0). Since the owner's catalog rewrite of
  2026-11-30, `catalog.json` carries no release status and names no
  Registry, and `README.md`'s one install sentence, which `tests/support.py`
  pins, is the only place that names it. Both files also carry the D4
  statements on each user's own app, AI training, copies, consent and no
  affiliation. Change all of them together.
- **Owner decisions.** D1: a skill with bundled standard-library scripts.
  D2: both credential kinds, the user's own sign-in preferred. D3: reviewed
  `create` and `update` of one meeting's topic, agenda, start and duration.
  D4: Registry R&D candidate with the terms statements. Also decided: writes
  use a separate write app (ND2), never a Server-to-Server app (ND3); new
  meetings turn both email-notification settings off and a meeting with
  alternative hosts is not writable (ND19); topics, agendas and cue text are
  scrubbed of Zoom links and passcodes before printing (ND20); every other
  ND at the design's recommended default.
- **Never widen without an owner decision.** Other routes, fields, scopes,
  hosts, redirect hosts or file types; any write beyond the two; writes with
  a Server-to-Server app; token caching or stored read pauses; retries;
  Zoom's MCP servers; Zoom for Government; channel routes; and Windows need
  an explicit decision by the repository owner, recorded here, with the
  tests and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  parse every documented request with the scripts' own parsers; compare the
  exit-code table, SKILL.md's exit sentences, the `next_status` lists, the
  data keys and the error extras with the scripts; derive both scope tables
  from the route table; pin limits to constants; and check the checklists
  item for item, the host list, the digests and the frontmatter.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. On Linux the skill is untested: Core's Linux computer resource
  starts only where Branespace runs on a Python build it
  has verified.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; every script under 64 KiB within its line budget
  (`zoom_rest.py` 900, `zoom_model.py` 950, `zoom_store.py` and
  `zoom_write.py` 700, `zoom_review.py` 600, `zoom_fetch.py` and
  `zoom_signin.py` 250), and the four `.md` files together at most 128 KiB.
  No directory below the plugin root mixes files and folders.
- **Versioning.** Any changed manifest or runtime-artifact byte, including
  any script, requires a new plugin version; every script carries it.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change any other plugin
  from here.

## Evidence for Core claims

Checked read-only against Core commit `cd9cfe78`. Paths are under
`branespace/` unless they start with `shell/`.

- Per command: 120 s, 786,432 bytes per stream and 8,192 bytes per argument
  (`kernel/domain/computer/resources/resource_primitives.py:78-82`); 16
  commands per Run by default
  (`kernel/domain/governance/computer_delegation_policy.py:12-13`).
- Web Shell computer plans admit exactly `/usr/bin/env`, per operation, with
  the turn's `work` folder as cwd
  (`app/services/agents/sessions/runtime/sequential_runtime.py:393-402`;
  `app/services/agents/runs/sequential/callbacks/computer/execution/contracts.py:377`).
- Turn folders are `<home>/agent-session-workspaces/<turn uuid>/` with
  `inputs`, `work` and `outputs`
  (`app/services/agents/sessions/context/operation_workspace.py:95-110`),
  and each skill copy is `inputs/skill-<uuid4 hex>`
  (`app/services/extensions/management/skills/workspace.py:16`).
- Skill reads: at most 32 per Run, 64 KiB each, 256 KiB in total
  (`app/services/extensions/management/skills/run_resources.py:56-79`).
- The newest earlier turn, user text plus answer, may hold at most 12,000
  characters, or the next turn does not start
  (`kernel/domain/agents/sessions/history_contracts.py:16`;
  `app/services/agents/sessions/context/history.py:145-153`).
- 2026-12-05 correction to the record above: since Core commit 305c0dd10
  (2026-10-25) earlier turns have no fixed size limit; Core replaces them
  with a summary when a conversation outgrows the model's context budget
  (`kernel/domain/agents/sessions/history_contracts.py:1-5`, `:19-27`).
- Command records keep no command content
  (`kernel/domain/agents/sequential/computer/sequential_computer_execution_attempts.py:275-276`),
  and a turn's outputs folder holds at most 4 files
  (`kernel/domain/agents/runs/agent_run_artifacts.py:24-27`).
- The approval dialog shows the executable and each argument through
  `JSON.stringify`, the folder, resource, fingerprint and expiry, never
  output (`shell/web/src/modules/agentic/sessions/computerApproval.ts:344-366`);
  a phone approval ASCII-quotes each argument, a line break as `\u000A`
  (`app/services/governance/remote_channels/computer_presenter.py:199-211`;
  `app/services/computer_executions/approvals/rendering.py:19-41`).
- "Read this file?" and "Send this file to the model?" prompts exist only in
  the Web Shell
  (`shell/web/src/modules/agentic/functionTools/computerArtifactApproval.ts:157`).
- Typed tools need approval per operation unless delegated to the Run as
  read-only (`kernel/domain/tools/agent/declarations/policy.py:99-104`); MCP
  tool calls need it per operation (`policy.py:185`); consent may be
  remembered for typed and MCP tools
  (`app/services/agents/tools/authority/remembered_consent.py:20-31`).
- A skill's turn copy is made with `os.O_DIRECTORY`, so only on POSIX
  systems (`app/services/extensions/management/skills/workspace.py:18`).
- `$name` matching two installed skills is refused as ambiguous
  (`app/services/extensions/management/skills/invocation.py:45-56`).
- The computer providers set `PWD` to the requested folder:
  `agentic_computer_resource_local` at commit `8643110`,
  `plugins/provider.computer.local_macos/branespace_computer_local_macos/execution.py:841`,
  and the Linux provider's `execution.py:298` in that working tree.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun the
exact scenario and the smallest relevant tests. Before any command expected to
exceed 10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and
duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m unittest discover -s tests -t . -p 'test_script_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. The second line runs the
scripts' own tests on the system Python 3.9 or later, the binding check for
Python 3.9; Ruff checks the scripts and their tests with a `py39` target.
Also run the suite on real Linux, for example in a `python:3.14-slim`
container without network and with Core on `PYTHONPATH`; that image lacks
PyYAML, so the checks that use Core's YAML frontmatter parser skip there. No
test contacts Zoom or uses a real credential: the script tests use a fake
transport, refuse real sockets and use obviously fake placeholders; one
sign-in test lets the real listener bind to 127.0.0.1 only. Live checks are
manual, by the user, with their own apps, a test meeting and a recording
that holds no one else's speech. Report exactly what was and was not run,
and on which systems.
