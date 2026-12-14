# AGENTS.md - Shopify skill (Admin API)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/shopify/` and the
   directly affected tests. Read `shopify_admin.py`, `shopify_model.py` and
   their tests before changing any command.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress or computer execution.
4. Treat `plugin.json`, the skill files, the scripts and the executable tests
   as the implementation truth. The sibling `skill.figma` plugin is the
   structural pattern; the reviewed R&D design (revision 2), Shopify's public
   Admin API documentation and the Shopify kick-start 0.1.0 it ported are
   background, not authority.

## Repository invariants

- **Skill-only plugin with one script and its model module.** No entrypoint,
  capability, setting or migration. `skills/shopify/` holds `SKILL.md`,
  three reference pages, `shopify_admin.py` and `shopify_model.py`, side by
  side. Both are non-executable, printable-ASCII files that use the standard
  library only and run on Python 3.9 or later. `shopify_admin.py` loads
  `shopify_model.py` from its own folder by explicit path, after its prefix
  checks; nothing imports either through the import path. `plugin.json` and
  the `SKILL.md` frontmatter carry byte-identical `name` and `description`,
  and `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** Exactly nine: `check`, `whoami`, `products`,
  `product`, `collections`, `collection`, `inventory`, `orders` and `order`,
  run as `/usr/bin/env /usr/bin/python3 -I -S -B SCRIPT COMMAND --name=value ...`.
  The script's `FORMS` table is the single statement of the commands and
  their option sequences. Each option appears once, in order, written
  `--name=value`; every command but `check` and `whoami` may end with
  `--pages=N`. The script refuses anything else, and refuses to run without
  `-I`, `-S` and `-B`, below Python 3.9, with an OpenSSL or library-loader
  variable set, off POSIX, or when `HOME` is not the account home, before it
  loads OpenSSL or touches a file or the network.
- **Network.** Only `POST` requests to `https://<shop>.myshopify.com`, on two
  fixed paths: `/admin/oauth/access_token` for one client-credentials token
  per command, and `/admin/api/2026-10/graphql.json` with the fixed queries of
  `shopify_model.py` and their exact variables. No proxy, no redirect, no
  retry, no sleep, at most 7 requests, and no other method, path, host or
  GraphQL. No script holds a write document.
- **Scopes.** Every network command reads the Identity query first, after
  its token request and before any resource query, and stops with
  `scope_excess` when any scope outside `read_products`, `read_inventory`,
  `read_locations` and `read_orders` is granted. The documents say that a
  broader credential is still sent to Shopify first.
- **Credential.** The fixed file `~/.config/branespace-shopify/<shop>.json`,
  checked on open descriptors: not a link, the user's own, no group or world
  bits, at most 16 KiB, strict JSON with exactly the client-credentials or
  the access-token key set, and its `shop` equal to `--shop`. Its values never
  appear in arguments, the environment, stdout, stderr, errors or files; the
  secret goes only to the shop's token path, and the token only to its
  GraphQL path in the `X-Shopify-Access-Token` header. The skill never
  creates, reads or prints the file; setup belongs to the user.
- **Paging.** `--next=` values are signed with a key derived from the
  credential and carry the command, shop, app installation, object, search,
  cutoff, page, cursor and source signature; they expire after 15 minutes.
  The window is 5 pages of 20.
- **Customer data.** No document selects a customer, email, phone, address,
  note, tag, custom attribute, transaction or refund field; the field
  allow-list in the tests is exact. Orders stay within the 60-day cutoff on
  every page, and line items without a variant print no title or SKU.
- **Local writes.** None. It stores no state, cache, receipt or artifact.
- **Output.** Two lines per command, the script line with both digests and
  one result object, or only the result line when the prefix or environment
  check refuses; ASCII-escaped, under 65,536 bytes, with a fixed message per
  error code, and nothing on stderr. The README's `Script SHA-256` and
  `Model SHA-256` lines match the shipped files (tested), so any script
  change also changes the README and the version.
- **Release status.** Owner decision D14 of 2026-10-01 made the skill an R&D
  candidate intended for the Branespace Registry, and it is now in Core's
  0.1.0 Registry lock
  (`docs/release/locks/0.1.0/official-plugin-archives.json`, line 1:
  `ai.branespace.skill.shopify` 0.1.0). Since the owner's catalog rewrite of
  2026-11-30, `catalog.json` carries no release status and names no
  Registry, and `README.md`'s one install sentence, which `tests/support.py`
  pins, is the only place that names it. Change them together.
- **Never widen without an owner decision.** Any write, including the
  reviewed product-note field of the design, other documents,
  fields or GraphQL types, other scopes, customers or `read_all_orders`,
  other hosts or API versions, token caching or stored state, retries or a
  stored pause, the Shopify CLI or Shopify's MCP servers, channel routes and
  Windows need an explicit decision by the repository owner, recorded here,
  with the tests and every document updated in the same change.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests parse
  every documented request and option form with the script's own parser;
  compare the exit-code table, SKILL.md's exit-code sentences, both
  `next_status` lists, each command's documented data keys and commands.md's
  list of error extras with the script; derive the scopes each command needs
  from the documents it sends and compare both scope tables with them; pin the
  documented limits to the script's constants; and check every fenced block's
  tag, the approval checklists item for item, the safety and other-tools
  sentences, the user's terminal lines, the host list, the digests and the
  frontmatter. Every in-process script run is checked: stderr stays empty, no
  piece of a fake credential value or of the signing key is printed, nothing
  changes in the temporary home, the working folder or the skill folder, and
  each error has its fixed message and only its documented extras.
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
  1,000 lines per file; `shopify_admin.py` stays within 900 lines and
  `shopify_model.py` within 400, each under 64 KiB. No directory below the
  plugin root mixes files and folders.
- **Versioning.** Any changed manifest or runtime-artifact byte, including
  either script, requires a new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change any other plugin
  from here.

## Evidence for Core claims

Checked read-only against Core commit `e4975d2e`. Paths are under
`branespace/` unless they start with `shell/`.

- Web Shell computer plans admit exactly `/usr/bin/env`, per operation, with
  the turn's `work` folder as cwd
  (`app/services/agents/sessions/runtime/sequential_runtime.py:393-402`;
  `app/services/agents/sessions/runtime/function_tool_web.py:115-124`).
- Command records keep no command content
  (`kernel/domain/agents/sequential/computer/sequential_computer_execution_attempts.py:275-276`),
  and later turns see only each earlier turn's submitted and output messages
  (`app/services/agents/sessions/context/history.py:123-133`).
- Tool-capable Runs carry web-search and image-generation providers beside
  the computer plan (`sequential_runtime.py:154-161`), and read-only typed or
  MCP tools may run delegated
  (`surfaces/http/features/agents/sequential_presets/function_tool_grant_schemas.py:112-127,148-160`).
- The Web Shell renders Markdown links in answers as clickable links
  (`shell/web/src/modules/agentic/workspace/markdown.ts:11-69,172-174`).
- Conversation content is written as plain 0600 files
  (`bootstrap/adapters/object_store/local/store.py:19-80`), and conversation
  deletion covers the session, turns, messages and their content objects
  (`data_layer/sqlite/agents/conversation_deletions/store.py:82-100`).
- The Agent debugger's Debug capture is off by default per Profile and keeps
  prepared model requests in server memory for at most 15 minutes
  (`app/services/agents/debugging/capture.py:1-20,45-46`).
- The Web Shell shows that switch as Debug capture in the Profile's Agent
  debugger (`shell/web/src/host/system/profiles/debugger/AgentDebuggerDialog.tsx:115-133`),
  and its approval dialog shows the executable, arguments, folder, resource,
  fingerprint and expiry, never command output
  (`shell/web/src/modules/agentic/sessions/computerApproval.ts:338-366`).

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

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
parser skip there. No test contacts Shopify or uses a real credential: the
script tests use a fake transport, refuse real sockets and use obviously fake
placeholders. Live checks are manual, by the user, with their own app on a
development store first. Report exactly what was and was not run, and on
which systems.
