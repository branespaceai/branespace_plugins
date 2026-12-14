# AGENTS.md - Images and videos for Higgsfield

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/higgsfield/` and
   the directly affected tests. Read the scripts and their tests before
   changing any command or rule.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, money or computer
   execution.
4. Treat `plugin.json`, the skill files, the scripts and the executable tests
   as the implementation truth. The sibling `skill.zoom` plugin is the
   structural pattern and `skill.mailopoly` the newest hardening; the
   reviewed R&D design (revision 2), Higgsfield's public developer
   documentation and the Higgsfield kick-start 0.1.0 are background, not
   authority.

## Repository invariants

- **Skill-only plugin with ten scripts.** No entrypoint, capability, setting
  or migration. `skills/higgsfield/` holds `SKILL.md`, three reference pages
  and ten scripts side by side: the entry scripts `hf_rest.py` (the shared
  runtime and the only code that prints the JSON lines; `check`, `status`,
  `save`, `attach`, `receipts`), `hf_review.py` (`estimate`; the only code
  that records reviews), `hf_write.py` (`generate`, `cancel`; the only code
  that sends a final price check, a generation or a cancel) and
  `hf_terminal.py` (`signin`, `signout`, `caps`, `resolve`; the only code
  that reads the terminal and writes the dialog to stderr), and the modules
  `hf_model.py` (pure rules: values, prompt rules, money, digests, codes, the
  scrub, the reflection checks, the status projection and mapping, media,
  the attach rule, fixed texts, the key format and the vault item; no I/O
  import, no clock), `hf_profiles.py` (the six profiles, the placeholder and
  the body builder; pure data), `hf_store.py` (every state file, folder,
  lock and flush, receipts, transitions, settle, guards and counting; the
  Windows Known Folder lookup), `hf_results.py` (`save` and `attach`, the
  results folder and the turn's outputs folder, through `hf_store.py`'s
  primitives), `hf_wire.py` (the only code that resolves names or connects:
  the API exchange and the downloads) and `os_vault.py` (the three
  operating-system credential stores; the only code that spawns a process,
  or loads a native library other than the Known Folder's). All are
  non-executable, printable-ASCII files that use the standard library only,
  run on Python 3.9 or later and hold no `assert` statement. Modules load by
  explicit path from the entry script's own folder, after its self-check;
  nothing imports them through the import path. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the 14 files under `skills/`.
- **The shared vault module.** `os_vault.py` is plugin-neutral: it holds no
  service name, attribute, account, label, value format, limit, error code or
  user text of any plugin, which pass it an `Item`. It is byte-identical in
  every plugin that carries it, with its test folder:
  `skills/<skill>/os_vault.py`, `tests/os_vault_shared/__init__.py`,
  `tests/os_vault_shared/test_script_os_vault.py` (the interface, `Item`, the
  read-back rule and macOS) and
  `tests/os_vault_shared/test_script_os_vault_native.py` (the platform
  choice, Linux and Windows), two modules to stay under 1,000 lines each. The
  carriers today: skill.higgsfield; next, skill.activecampaign. Change every
  copy together and compare their SHA-256 hashes; never let one copy
  diverge. A change of any signature, code or reason is a new
  `OS_VAULT_INTERFACE`.
  `tests/higgsfield_package/test_repository_hygiene.py` pins the four
  digests in `SHARED_FILES`.
- **Allowed commands.** `hf_review.py`: `estimate`; `hf_write.py`:
  `generate` and `cancel`; `hf_rest.py`: `check`, `receipts`, `status`,
  `save` and `attach`; each run as
  `/usr/bin/env /usr/bin/python3 -I -S -B SCRIPT COMMAND --name=value ...`.
  Each script's `FORMS` table is the single statement of its commands and
  option sequences: the terms (`--max-usd`, `--spend`, `--send-prompt-to`,
  `--send-image-to`) first, `--repeat-of` right before `--profile`, and
  `--prompt` last. The scripts refuse anything else, and refuse to run
  without `-I`, `-S` and `-B`, with `-O`, below Python 3.9, with an OpenSSL or
  library-loader variable set, off POSIX (only `hf_terminal.py` also runs on
  Windows), or when `HOME` is not the account home, before they load OpenSSL
  or touch a file or the network.
- **Terminal-only words.** `hf_terminal.py signin`, `signout`, `caps` and
  `resolve` refuse without a terminal on stdin and stdout, whenever the
  script or the folder lies in a turn workspace (on Windows both separators
  and any case), and on POSIX when `PWD` is missing or names another folder.
  A pty wrapper such as `/usr/bin/expect` could still give them a terminal,
  so the approval checklist's fixed prefix and its `script` and `expect`
  denials are the guard. SKILL.md never lists them as allowed.
- **Turn-folder rule.** `estimate`, `generate`, `cancel` and `attach` run
  only from a turn's `work` folder, which `PWD` must also name, with that
  turn's own script copy. A generation needs a review recorded in an earlier
  turn: another turn, whose folder was made in a later second than the review
  (birth time, else status-change time).
- **Profiles.** Owner decisions O1 and O6: exactly six profiles, Recraft
  V4.1, Ideogram 4.0 and Grok Imagine 2.0 for images and Seedance 2.0, Kling
  3.0 Turbo and MiniMax H3 for videos, each with closed option sets and every
  API default sent explicitly; the first value of each choice is the
  suggested one. The parties texts name Higgsfield and the model's company
  (`Higgsfield and Kling`, D24).
- **The placeholder estimate.** Owner decision O5: the first turn prices the
  exact settings with the one fixed placeholder `neutral-v1`, "A plain white
  ceramic cup on a wooden table in soft daylight.", never derived from the
  prompt; the real prompt is first sent by `generate`'s final price check;
  the review and the confirmation code bind the real body's digest, the
  placeholder's ID and digest, the placeholder estimate and the agreed
  amount.
- **Spending.** Owner decision O2: the agreed `--max-usd` (D26: a higher
  amount needs a new estimate and agreement), a typed `--spend` and
  `--send-prompt-to`, the final price check that refuses above `--max-usd`,
  the 5.00 USD ceiling (D6), caps of 10 images and 2 videos counted over the
  last 24 hours, never a calendar day (owner decision 2026-10-16), changed
  only by the terminal `caps`, a durable receipt with a stored UUID4
  Idempotency-Key before the one generation request, never retried.
- **The go-ahead.** Owner decision 2026-10-16: the agreement ends with
  "Reply with the code CODE to go ahead.", and the Agent runs `generate` only
  when the user's latest message contains that code, because Branespace can
  start a later turn without the user answering (a queued message or a
  scheduled prompt). The scripts cannot see the user's messages, so this
  holds only with a well-behaved Agent; the approval dialog stays the final
  gate.
- **Network.** Only `https://api.higgsfield.ai`, on four routes (the
  estimate, the generation, the status read, the cancel), through an
  explicit-phase `http.client` transport with TLS 1.2 or later; for `save`
  only, the output hosts a completed status names, public HTTPS only, every
  address checked, in the system's order with a fallback after a connect
  failure only, at most 3 redirects each checked again, never the key. No
  proxy, cookie or retry; at most 17 requests per command; the only sleeps
  are `status` waits.
- **Credentials.** Owner decision O3: the key lives only in the operating
  system's own store (the login Keychain through `/usr/bin/security`, the
  Secret Service through libsecret on `/run/user/<uid>/bus`, Credential
  Manager through advapi32), never in a file, an argument, the environment or
  the output; no plaintext fallback. Every reply, its correlation ID and every
  output line are searched for it; a hit writes `reflected.json` with the
  key's keyed fingerprint and stops every network command until `signin`
  saves a different key.
- **State, receipts and uncertainty.** The state folder holds `state.lock`,
  `state.key`, `caps.json`, `reflected.json`, reviews, receipts and results,
  outside every Branespace home. A receipt is written as `pricing` before the
  final price check and as `dispatching` before the generation request; its
  state changes only as `hf_store.check_transition` allows. Any uncertain
  receipt blocks every generation until the user's `resolve`: a replay
  priced first and refused above the agreed amount, within 1 hour, at most 3
  times, with the same key (D8), a status check, or the verdict `created` or
  `not_created`. `state.key` is never made again while records exist
  (`state_unsafe`).
- **Cancel.** Owner decision O8: one approval, only for a local receipt, only
  while a fresh read says `queued`, never sent twice.
- **Output.** Two lines per command, the script line with all ten digests and
  one result object, plus the `claimed` line of a generation or a replay, or
  only the result line when the prefix or environment check refuses;
  ASCII-escaped, at most 65,536 bytes (else `output_too_large`), one fixed
  message per error code, nothing on stderr outside the terminal dialogs.
  The README's ten `SHA-256` lines match the shipped files (tested), so any
  script change also changes the README and the version.
- **Release status.** Owner decision O7 made this an R&D candidate intended
  for the Branespace Registry, and it is now in Core's 0.1.0 Registry lock
  (`docs/release/locks/0.1.0/official-plugin-archives.json`, line 1:
  `ai.branespace.skill.higgsfield` 0.1.0). Since the owner's catalog rewrite
  of 2026-11-30, `catalog.json` carries no release status and names no
  Registry: its description is the head and P1 to P7 and P9 that
  `tests/higgsfield_harness/support.py` pins, in that order. `README.md`
  carries those sentences and P8, its one install sentence and the only
  place it names the Registry. Change all of them together.
- **Approval choice.** Since Core commit `73677b440` (2026-11-25) the
  approval dialog offers "Approve once", "Allow for this request" and
  "Deny"; "Allow for this request" lets the identical command, with the
  same arguments and folder, run again without asking until the prompt
  finishes (Core `.github/SECURITY.md:244-245`). Added on 2026-12-04: the
  README names the three choices, and SKILL.md asks the user to choose
  "Approve once" for every `hf_write.py` command, never "Allow for this
  request", so that no generation or cancel runs twice on one approval.
- **Owner decisions.** O1 a wider fixed set of models; O2 estimate and caps;
  O3 every platform's own store; O4 a results folder and attach on request;
  O5 the placeholder estimate; O6 the six profiles; O7 Registry R&D; O8 the
  one-approval cancel. D1 kept, D5 settled by O5, D6 kept, and the
  coordinator's adoption of revision 2's defaults for D8 (a 1-hour replay
  window, no replay after key rotation), D24 (`Higgsfield and Kling`) and D26
  (a higher amount needs a new estimate). Every other D at the design's
  recommended default.
- **Never widen without an owner decision.** Other routes, profiles,
  options, fields or defaults; another placeholder; output host lists or
  redirect rules; other file types; the caps' bounds; the ceiling; the
  replay rules; uploads, image-to-video or references; webhooks; Higgsfield's
  MCP, CLI or SDK; balance or account calls; and Windows Agent commands need
  an explicit decision by the repository owner, recorded here, with the tests
  and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests parse
  every documented request with the scripts' own parsers; compare the error
  table, the extras and SKILL.md's exit sentences with the scripts; pin the
  profiles, prices, placeholder and limits to constants; and check the
  checklists item for item, the descriptions, the digests and the
  frontmatter.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Core's local computer resource runs on macOS. Its Linux and Windows computer
  resources start only on their supported environments: the Linux one,
  which has not yet run this skill's Agent commands, where Branespace
  runs on a Python build it has verified, and the Windows one on Windows 10
  or later or Windows Server 2016 or later, on x86-64 or ARM64 and not on a
  domain controller, tested only on Windows Server 2025. There a conversation
  may run only Windows PowerShell commands, each approved on its own, not the
  /usr/bin/env commands this skill uses. So this skill's Agent commands are
  supported only on macOS today; on Linux and Windows only its terminal steps
  are.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; every script under 64 KiB within its line budget
  (`hf_model.py`, `hf_store.py` 950, `hf_rest.py` 900, `os_vault.py` 850,
  `hf_wire.py` 800, `hf_write.py`, `hf_terminal.py` 700, `hf_review.py` 450,
  `hf_results.py` 400, `hf_profiles.py` 300), and the four `.md` files
  together at most 128 KiB. No directory below the plugin root mixes files
  and folders; `tests/` holds six folders.
- **Versioning.** Any changed manifest or runtime-artifact byte, including
  any script, requires a new plugin version; every `hf_*` script carries it,
  and `os_vault.py` its own `OS_VAULT_INTERFACE`.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change any other plugin
  from here, except a copy of the shared vault files in their carriers.

## Evidence for Core claims

Checked read-only against Core commit `051f5bbd` (re-checked at `f7716749`).
Paths are under `branespace/` unless they start with `shell/` or `docs/`.

2026-12-05: the dated corrections below were checked against Core
`278569a48`. The Windows facts in the invariants come from Core `73695ea44`
(2026-10-13, native Windows computer execution), `2b924ca60` and
`f03817206` (2026-12-02, Windows PowerShell commands reviewed in a
conversation), and the Windows provider in the plugins repository,
`agentic_computer_resource_local/plugins/provider.computer.local_windows`
(added in `a6c374e` on 2026-10-13): `principal.py:209-216` refuses any
Windows but NT 10.0 or later, a workstation or server edition but not a
domain controller (product type 1 or 3), and a native x86-64 or ARM64
process, and `README.md:27-28` names the only test host, Windows Server
2025 Standard, build 26100, x86-64. Windows 10 and Windows Server 2016 are
the first releases that report NT 10.0, an outside fact not checked here.

- Agent turns admit exactly `/usr/bin/env`, per operation, with the turn's
  `work` folder as cwd
  (`app/services/agents/sessions/runtime/sequential_runtime.py:401-410`).
- Per command: 120 s, 786,432 bytes per stream, 8,192 bytes per argument and
  65,536 bytes of arguments in total
  (`kernel/domain/computer/resources/resource_primitives.py:78-82`); an
  approval lives 300 s
  (`kernel/domain/computer/executions/supervision_primitives.py:54`); 16
  commands per Run by default
  (`kernel/domain/governance/computer_delegation_policy.py:12`).
- The newest earlier turn, user text plus answer, may hold at most 12,000
  characters, or the next turn does not start
  (`kernel/domain/agents/sessions/history_contracts.py:16`).
- 2026-12-05 correction to the record above: since Core commit 305c0dd10
  (2026-10-25) earlier turns have no fixed size limit; Core replaces them
  with a summary when a conversation outgrows the model's context budget
  (`kernel/domain/agents/sessions/history_contracts.py:1-5`, `:19-27`).
- Skill reads: at most 32 per Run, 64 KiB each, 256 KiB in total; each skill
  copy is `inputs/skill-<uuid4 hex>`, files 0600, folder 0700
  (`app/services/extensions/management/skills/run_resources.py`,
  `app/services/extensions/management/skills/workspace.py:16-50`).
- A turn's outputs folder holds at most 4 files, 786,432 bytes each and 2 MiB
  in total, regular files with one link, and their media type comes from the
  file name (`kernel/domain/agents/runs/agent_run_artifacts.py:24-27`;
  `app/services/agents/sessions/context/operation_workspace.py`, lines
  193-197 and 483-487).
- The Web Shell sends earlier turns' attachments and outputs as default
  context (`shell/web/src/modules/agentic/artifacts/composition.ts`; ADR-145).
- `$name` followed by letters, or by digits joined to letters or a dash, is a
  skill reference, and an unknown one refuses the whole message
  (`app/services/extensions/management/skills/invocation.py:8,11-52`).
- Core's MCP lane checks replies for a reflected bearer; a skill gets no such
  guard from Core and carries its own (ADR-160).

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
shasum -a 256 ../skill.*/skills/*/os_vault.py ../skill.*/tests/os_vault_shared/*.py
```

`BRANESPACE_CORE` names the Core checkout, which these commands only read:
they write no bytecode or cache there or here. `-t tests` makes `tests`
itself the top-level folder, because it holds only the six test folders. The
second line runs the scripts' own tests on the system Python 3.9 or later,
the binding check for Python 3.9; Ruff checks the scripts and their tests
with a `py39` target. The last line compares every carrier's copies of the
shared vault files. Also run the suite on real Linux, for example in a
`python:3.14-slim` container without network and with Core on `PYTHONPATH`;
that image lacks PyYAML, so the checks that use Core's YAML frontmatter
parser skip there. No test contacts Higgsfield, uses a real key or touches a
real Keychain, Secret Service or Credential Manager: the script tests use a
fake transport and a fake store, refuse real sockets, processes and native
libraries, and use obviously fake placeholders. Live checks are manual, by
the user, with their own account, a dedicated organization and a small
balance. Report exactly what was and was not run, and on which systems.
