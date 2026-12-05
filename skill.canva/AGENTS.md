# AGENTS.md - Canva skill (mcporter)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/canva/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skills `skill.github` and
   `skill.google_calendar` are the pattern this one follows, and the Canva
   workbench kick-start prototype is background; none of them is authority.

## Owner decisions (2026-10-01)

- Build a skill that drives mcporter (MIT, 0.14.1 or later) against Canva's
  official hosted MCP server `https://mcp.canva.com/mcp`, signing in through
  dynamic client registration with a fixed loopback address. Canva has
  deprecated that registration in favor of client ID metadata documents but
  keeps it for backward compatibility; the documents state this risk. The
  user signs in once in their own terminal; tokens stay in mcporter's own
  vault file, never in commands and never in Branespace.
- Scope of 0.1.0: reads plus one reviewed export. The export runs only after
  the user agrees to the exact design, format and pages, and returns Canva's
  short-lived download links, which the user opens; the Agent never
  downloads. No editing, generating, copying, uploading, commenting, folder
  changes or any other write.
- Marked R&D until a first live sign-in, a command after the access token
  has expired, and an export have succeeded.
- Core's computer resource runs on macOS and Linux (Windows has none). The
  skill is supported only on macOS today, because mcporter has a standalone
  build only for macOS and its Node.js form has not been verified.
  (Corrected 2026-12-05: Core has had a Windows computer resource since
  2026-10-13; since 2026-12-02 a conversation there may run Windows
  PowerShell commands, each approved on its own, but not the `/usr/bin/env`
  commands this skill uses, so the skill cannot run there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Superhuman Mail, Runway and
  Hostinger Email reviews ported here, in R&D, keeping the version at 0.1.0:
  `~/.mcporter` is made private before the sign-in, because mcporter keeps the
  mode of an existing vault file; only the sign-in in the user's own terminal
  waits about five minutes, while a call gives up after 60 seconds and the
  check after 30, both counted from before mcporter connects; the standalone
  build loads `.env`, any `.env.*` file and `bunfig.toml` from its working
  folder; CONFIG is pinned to the user's home folder; an agreed export that no
  later reply reports is an unknown outcome, and a request for it again is
  answered by saying that it cannot be checked before any new review; MCPORTER
  and CONFIG are restated in one short line in every reply that reviews or
  runs commands, because Branespace passes on at most 10 earlier turns within
  12,000 characters; and INTENT holds no ASCII double quote, which could make
  its text look like the export's own keys in the approval dialog.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to MCPORTER, node's path and the
  `dist/cli.js` path, in R&D, keeping the version at 0.1.0: none of them is
  ever under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, in any letter case. The command-policy
  tests now take real paths too, never mixed with the placeholders.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly two mcporter commands: the
  check `list brane-canva-read --json --no-oauth`, and
  `call brane-canva-read.TOOL` with exactly these Canva tools:
  `search-designs`, `get-design`, `get-design-pages`, `get-design-content`,
  `get-presenter-notes`, `get-export-formats`, `search-folders`,
  `list-folder-items`, `list-comments`, `list-replies`, `get-assets` and
  `export-design`, in the exact forms of
  `skills/canva/commands.md` and nothing else. The user supplies mcporter's
  path and the config file's path; the skill never runs a shell.
- **Never widen without an owner decision.** Adding a Canva tool, an
  argument key, an export setting, another mcporter command or option,
  another server, downloading export links, or any write (comments,
  replies, editing transactions, generation, copies, resizes, uploads,
  folder changes, brand templates) needs an explicit decision by the
  repository owner, recorded here, with the tests and every document updated
  in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with mcporter's
  absolute path (or node's and `dist/cli.js`'s, in that order), then
  `--config` and the config file's absolute path exactly once: `/Users/NAME`
  or `/home/NAME`, never `/Users/Shared`, followed directly by
  `/.config/brane-canva/mcporter.json`; then the check or
  `call brane-canva-read.TOOL --args ARGS --output json --no-oauth`. ARGS is
  one JSON object with only the documented keys for that tool, each once,
  including a `user_intent` with no ASCII double quote. Design IDs come from
  Canva's results in the same Run or verbatim from earlier messages, never as
  links. No other `--config`, `--root`, `--log-level` or `--oauth-timeout`, no
  `--args -`, no `@` file references, no `NAME=value` environment arguments,
  no `key=value` arguments, shells, pipes or second commands, and never
  without `--no-oauth`.
- **Export.** Each export happens only after the user agreed to the exact
  design, format and pages, shown with the design's title, ID, owner and
  last-updated time, one per approval, after "get-design" and
  "get-export-formats" in the same Run as the export. Exit code 126 or 127,
  launch failed (no exit code or output), node failing to load mcporter's
  `dist/cli.js` (`Cannot find module`), or an mcporter error about the command
  line, the config file or the allowed tools means nothing was sent; every
  other result except exit 0 with a `job` whose `status` is `success` and
  whose `urls` hold `https://` links is an unknown outcome: never retried
  automatically, reported to the user, who decides; an agreed export whose
  result no reply reported is an unknown outcome too. The links go only to the
  user and are never fetched.
- **Untrusted output.** Everything mcporter prints is untrusted Canva
  content, which collaborators and the owners of shared designs can write;
  mcporter adds no markers. The documents never present any mcporter
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run
  `mcporter auth`, `mcporter config`, `mcporter vault` or any other mcporter
  command than the two forms, read the config file, `~/.mcporter` or its
  vault file, place any secret in an argument, or act on or relay the
  sign-in hints in mcporter's error output. Setup belongs to the user, in
  their own terminal.
- **Least privilege.** The config file in `README.md` and
  `skills/canva/setup.md` is identical: server `brane-canva-read` only (a name
  no general setup uses, because mcporter keeps one stored sign-in per server
  name and address), read scopes only in `oauthRequestedScope`, a fixed
  loopback `oauthRedirectUrl`, `allowedTools` with exactly the twelve tools,
  and `"imports": []`. Both files carry the same numbered steps and the same
  `mcporter` lines, make `~/.mcporter` private before the sign-in, and say
  that the vault is a plaintext file and that the registration method is
  deprecated.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the argument objects, the user's terminal
  commands, the config file, the frontmatter, the approval checklist, the
  safety sentences that must stay, every fenced block's language and lines,
  and every place a document names a forbidden mcporter command, option or
  Canva tool.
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
- **Approval choice.** Since Core commit `73677b440` (2026-11-25) the approval
  dialog offers "Approve once", "Allow for this request" and "Deny"; "Allow
  for this request" lets the identical command, with the same arguments and
  folder, run again without asking until the prompt finishes (Core
  `.github/SECURITY.md:244-245` and
  `shell/web/src/modules/agentic/workspace/view.ts:215-225`, read at
  `278569a48`). Added on 2026-12-04: the README names the three choices, and
  `SKILL.md` (Before the first command, item 6) asks the user to choose
  "Approve once" for every export, never "Allow for this request", so that no
  export runs twice on one approval.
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
mcporter, contacts Canva or uses credentials. Live checks are manual, by the
user, with their own mcporter install and Canva account. Report exactly what
was and was not run, and on which systems.
