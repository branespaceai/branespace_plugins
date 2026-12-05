# AGENTS.md - Inbox reads and drafts for Mailopoly

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/mailopoly/` and
   the directly affected tests. Read the scripts and their tests before
   changing any command or rule.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files, the scripts and the executable tests
   as the implementation truth. The sibling `skill.zoom` plugin is the
   structural pattern; the reviewed R&D design (revision 2.1), Mailopoly's
   public pages and the Mailopoly kick-start 0.1.0 are background, not
   authority.

## Repository invariants

- **Skill-only plugin with nine scripts.** No entrypoint, capability, setting
  or migration. `skills/mailopoly/` holds `SKILL.md`, three reference pages
  and nine scripts side by side: the entry scripts `mailopoly_read.py`,
  `mailopoly_review.py` and `mailopoly_draft.py`, and the modules
  `mailopoly_model.py` (values, text, the scrub, the reflection check,
  projection, stamps; no I/O import), `mailopoly_admit.py` (tokenization, the
  refusal tables and descriptor parsing; no I/O import), `mailopoly_schema.py`
  (the schema subset; no I/O import), `mailopoly_store.py` (every file, lock
  and flush), `mailopoly_wire.py` (the only code that resolves names or
  connects) and `mailopoly_signin.py` (the terminal dialogs; the only code
  that binds a socket). All are non-executable, printable-ASCII files that use
  the standard library only and run on Python 3.9 or later. Modules load by
  explicit path from the entry script's own folder, after its self-check;
  nothing imports them through the import path. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the 13 files under `skills/`.
- **Allowed commands.** `mailopoly_read.py`: `check`, `tools`, `describe` and
  `read`; `mailopoly_review.py`: `review`, `receipts` and `reconcile`;
  `mailopoly_draft.py`: `draft`; each run as
  `/usr/bin/env /usr/bin/python3 -I -S -B SCRIPT COMMAND --name=value ...`.
  Each script's `FORMS` table is the single statement of its commands and
  option sequences. The scripts refuse anything else, and refuse to run
  without `-I`, `-S` and `-B`, below Python 3.9, with an OpenSSL or
  library-loader variable set, off POSIX, or when `HOME` is not the account
  home, before they load OpenSSL or touch a file or the network.
- **Terminal-only words.** `mailopoly_read.py sign-in`, `activate` and
  `deactivate`, and `mailopoly_draft.py resolve` refuse without a terminal on
  stdin and stdout, whenever the script or the folder lies in a turn
  workspace, and when `PWD` is missing or names another folder than the real
  one. A pty wrapper such as `/usr/bin/expect` could still give them a
  terminal and type their answers, so the approval checklist's fixed prefix
  and its `script` and `expect` denials are the guard. SKILL.md never lists
  them as allowed.
- **Turn-folder rule.** `review` and `draft` run only from a turn's `work`
  folder, which `PWD` must also name, with that turn's own script copy. A
  draft needs a review recorded in an earlier turn: another turn, whose folder
  was made in a later second than the review (birth time, else status-change
  time).
- **Network.** Only `https://fastapi.prod.aws.mailopoly.com`, on seven fixed
  routes (`POST` and `DELETE` on `/mcp-server/`, the token endpoint twice,
  the two metadata documents and the registration endpoint), each script with
  its own route table; every address public by explicit checks, the socket
  pinned to the checked address, TLS 1.2 or later. No proxy, redirect, cookie,
  retry or sleep; at most 10 requests per command (8 for `reconcile`, 12 for
  `sign-in`). Only `mailopoly_draft.py`'s table lets a `tools/call` carry a
  draft tool; `review` and `reconcile` never call a tool.
- **Sessions.** One MCP session per command: `initialize` (2025-11-25
  offered; 2025-11-25 and 2025-06-18 accepted), `initialized`, every catalog
  page, at most one `tools/call`, then `DELETE` when a session ID was
  assigned. JSON or bounded event streams; a tool-list change before the call
  stops the command; no server request is ever answered.
- **Credentials and rotation.** `~/.config/branespace-mailopoly/client.json`
  (the public registration) and `token.json` (refresh token and cached access
  token), checked on open descriptors: not a link, no hard link, the user's
  own, no group or world bits, at most 32 KiB, strict JSON with exact key
  sets. A token is used only while it outlives the command's deadline by 60
  seconds. A refresh writes a durable pending marker first; any doubt ends in
  `signin_required`, never in a second use of the old refresh token; a new
  token is saved by rename before it is used. A reply that holds the command's
  own access token, refresh token or session ID, in any of four views, is
  withheld (`credential_reflected`) and writes the marker with reason
  `reflected`. Values never appear in arguments, stdout, stderr, errors or
  other files.
- **Scopes.** Exactly `read write` in one sign-in for every command; a token
  reported to hold `send` or any other scope is refused and never saved. When
  Mailopoly reports no scope, the user's typed `send unticked` statement is
  recorded and draft tools meet the wider send rule R8.
- **Tool admission.** The user activates each tool in their terminal as `read`
  or `draft`, typing its name and the argument keys; a read tool needs
  `readOnlyHint: true`, or the typed `without hint` statement when it has no
  annotations. The descriptor hash covers `name`, `description`, `inputSchema`
  and `annotations`. The refusal tables R0 to R10 with WRITE, SEND and
  CHANGE, their form classes and the action grammar are constants in `mailopoly_admit.py`,
  stated in full in commands.md and compared by the tests; every call re-lists
  the catalog and re-admits the tool. With one read-and-write sign-in, a read
  tool that secretly writes is caught only by its wording and schema: this
  skill refuses tools whose words, as its fixed lists and grammar read them,
  say they hide, archive, delete, move, mark, flag or label mail, manage
  mailboxes, register agents, run wake scripts or send; other wording passes,
  and Mailopoly's own scope check cannot stop the rest.
- **Schema subset and patterns.** A hand-written, fail-closed subset, read by
  position, with charged work (200,000 steps) and `multipleOf` as jsonschema
  4.26 decides it. No regular expression is ever compiled from Mailopoly's
  data; the scripts' own patterns are a fixed list, each with its one use, and
  the scrub calls no pattern function but its one run split.
- **State, receipts and uncertainty.** The state folder holds `state.lock`,
  `state.key`, `activations.json`, `cooldown.json`, review records, receipts
  and notes, outside every Branespace home. A receipt is durable before the
  one draft request and keeps no argument value; its state changes only as
  `mailopoly_store.check_transition` allows. An uncertain draft blocks every
  tool call, reads included, until the user's `resolve`, which records a
  verdict and leaves the state. An uncertain read leaves a body-free note and
  never blocks. `state.key` is never made again while records exist
  (`state_unsafe`).
- **Output.** Two lines per command, the script line with all nine digests
  and one result object, plus the `claimed` line of a draft, or only the
  result line when the prefix or environment check refuses; ASCII-escaped,
  under 65,536 bytes, one fixed message per error code, nothing on stderr.
  Every printed server string and key is scrubbed, then cut. The README's
  nine `SHA-256` lines match the shipped files (tested), so any script change
  also changes the README and the version.
- **Release status.** Owner decision D3 of 2026-10-08: an R&D candidate for
  the Branespace Registry; it is now in Core's 0.1.0 Registry lock
  (`docs/release/locks/0.1.0/official-plugin-archives.json`). Only the
  README's install sentence, pinned in
  `tests/mailopoly_harness/fakes_data.py`, names the Registry; the catalog
  does not (owner's catalog rewrite of 2026-11-30). The README and the
  catalog both carry the D3 statements on Mailopoly's AI processing, its
  storage, its age and inconsistent claims, no affiliation and the model
  provider. `README.md`, `safety.md` and `SKILL.md` each carry those five
  statements and D4's residual-risk sentence once, and name Mailopoly's six
  AI providers (owner requirement). Change all of them together.
- **Owner decisions.** D1: a skill with bundled standard-library scripts as a
  minimal MCP client. D2: reads and drafts, the `read write` scopes, never
  `send`, every write tool refused but draft creation. D3: Registry R&D
  candidate. D4: one sign-in with the compensating admission rules. D5:
  uncertain reads never block and leave a body-free note; only an uncertain
  draft blocks every call until `resolve`. D6: the narrower filters, the
  action grammar and reply drafts. Every ND (ND1 to ND34) at the design's
  recommended default. On 2026-10-16 the owner had the sibling reviews'
  padding rule ported here, keeping the version at 0.1.0: draft strings
  refuse three spaces or three line breaks in a row (`characters`), because
  the review's fenced blocks do not wrap.
- **Never widen without an owner decision.** Another host, route, scope,
  category or tool kind, a refusal-list or grammar change, a schema keyword,
  retries, token caching beyond the use rule, API keys or bearer files,
  revocation, a lookup in `reconcile`, MCP 2025-03-26, remote channel routes
  and Windows need an explicit decision by the repository owner, recorded
  here, with the tests and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests parse
  every documented request with the scripts' own parsers; compare the
  exit-code table, SKILL.md's exit sentences, the data keys, the error
  extras, the refusal tables and the schema keyword table with the scripts;
  pin limits to constants; and check the checklists item for item, the host
  list, the digests and the frontmatter.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Core's computer resource runs on macOS, Linux and Windows, but on Windows a
  conversation may run only Windows PowerShell commands, each approved on its
  own, not the `/usr/bin/env` commands this skill uses, so the skill cannot
  run there. On Linux the skill is untested: Core's Linux computer resource
  starts only where Branespace runs on a Python build it
  has verified.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; every script under 64 KiB within its line budget
  (`mailopoly_read.py` and `mailopoly_store.py` 950, `mailopoly_model.py` and
  `mailopoly_wire.py` 900, `mailopoly_schema.py` 800, `mailopoly_draft.py` and
  `mailopoly_admit.py` 750, `mailopoly_review.py` and `mailopoly_signin.py`
  650), and the four `.md` files together at most 128
  KiB. No directory below the plugin root mixes files and folders; `tests/`
  holds four folders.
- **Versioning.** Any changed manifest or runtime-artifact byte, including
  any script, requires a new plugin version; every script carries it.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change any other plugin
  from here.

## Evidence for Core claims

Checked read-only against Core commit `cd9cfe78`. Paths are under
`branespace/` unless they start with `shell/` or `docs/`.

- Per command: 120 s, 786,432 bytes per stream, 8,192 bytes per argument and
  65,536 bytes of arguments in total
  (`kernel/domain/computer/resources/resource_primitives.py:78-82`); 16
  commands per Run by default
  (`kernel/domain/governance/computer_delegation_policy.py:12`).
- Web Shell computer plans admit exactly `/usr/bin/env`, per operation, with
  the turn's `work` folder as cwd
  (`app/services/agents/sessions/runtime/sequential_runtime.py:393-402`).
- Each skill copy is a new folder `skill-<uuid4 hex>` under the turn's
  `inputs` (`app/services/extensions/management/skills/workspace.py:16`).
- Skill reads: at most 32 per Run, 64 KiB each, 256 KiB in total
  (`app/services/extensions/management/skills/run_resources.py`).
- The newest earlier turn, user text plus answer, may hold at most 12,000
  characters, or the next turn does not start
  (`kernel/domain/agents/sessions/history_contracts.py:16`;
  `app/services/agents/sessions/context/history.py:145-153`).
- 2026-12-05 correction to the record above: since Core commit 305c0dd10
  (2026-10-25) earlier turns have no fixed size limit; Core replaces them
  with a summary when a conversation outgrows the model's context budget
  (`kernel/domain/agents/sessions/history_contracts.py:1-5`, `:19-27`).
- The approval dialog shows each argument through `JSON.stringify`
  (`shell/web/src/modules/agentic/sessions/computerApproval.ts:357`); a phone
  approval ASCII-quotes each argument
  (`app/services/governance/remote_channels/computer_presenter.py:199-211`).
- Core's agent-tool argument dialect admits only closed objects, arrays,
  strings, integers, booleans and nulls
  (`kernel/domain/tools/agent/declarations/arguments.py:67-152`), and the MCP
  gateway speaks only MCP 2026-07-28 without `initialize` or a session, which
  is why this skill carries its own client.
- Core's MCP lane checks responses for a reflected bearer before model egress
  (`docs/adr/decisions/governance/ADR-160-oauth-connection-authorization-and-reauthorization-lifecycle-boundary.md`);
  a skill gets no such guard from Core and carries its own.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun the
exact scenario and the smallest relevant tests. Before any command expected
to exceed 10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and
duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t tests
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m unittest discover -s tests -t tests -p 'test_script_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. `-t tests` makes `tests`
itself the top-level folder, because it holds only the four test folders.
The second line runs the scripts' own tests on the system Python 3.9 or
later, the binding check for Python 3.9 and for the timing bounds; Ruff checks
the scripts and their tests with a `py39` target. Also run the suite on real
Linux, for example in a `python:3.14-slim` container without network and with
Core on `PYTHONPATH`; that image lacks PyYAML, so the checks that use Core's
YAML frontmatter parser skip there. No test contacts Mailopoly or uses a real
credential: the script tests use a fake transport, refuse real sockets and use
obviously fake placeholders; one sign-in test lets the real listener bind to
127.0.0.1 only. Live checks are manual, by the user, with their own account
and a mailbox whose mail they may send to a model provider. Report exactly
what was and was not run, and on which systems.
