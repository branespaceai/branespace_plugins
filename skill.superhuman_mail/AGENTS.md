# AGENTS.md - Superhuman Mail skill (mcporter)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/superhuman-mail/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.canva` is the pattern this
   one follows for mcporter, `skill.clickup` and `skill.monday` for the test
   rigor and the hidden-character model, and the Superhuman Mail workbench
   kick-start prototype is background; none of them is authority.

## Owner decisions (2026-10-08)

- Build a skill that drives mcporter (MIT, 0.14.2 or later) against
  Superhuman Mail's official hosted MCP server
  `https://mcp.mail.superhuman.com/mcp`, signing in through Superhuman's
  sign-in server with dynamic client registration, a public client and
  PKCE. The user signs in once in their own terminal, in Chrome with the
  Superhuman Mail extension; tokens stay in mcporter's own vault file, never
  in commands and never in Branespace. Rejected: community command-line
  tools and scripts that lift Superhuman's cookies or tokens from Chrome,
  the desktop app or a debug port, because they break Superhuman's
  acceptable use policy and terms and need a live full-mailbox credential.
  Superhuman has no public API or personal tokens, and OpenClaw ships no
  Superhuman skill.
- Drafts: exact-text drafts only. The Agent writes the draft with the user;
  after the user agrees to the exact recipients or thread, subject and
  text, it calls `create_or_update_draft` with that text in `body`, never
  with Superhuman's AI writer, never on an existing draft and never with cc,
  bcc, attachments or an answer to everyone. It reads the draft back,
  compares it and reports every difference, never fixing one. The skill
  never sends, updates, discards, schedules or undoes anything.
- Ask AI: `query_email_and_calendar` is allowed, only when the user asks a
  question that needs it; its answer is Superhuman's AI interpretation, run
  on Superhuman's AI subprocessors, and the documents say so.
- The sign-in has no narrow scopes: any token can call every tool,
  including sending. The limits are mcporter's client-side allowed-tools
  list in the user's config file, the exact command forms and the user's
  approval of every command, and every document says so plainly.
- R&D: nothing has run against a live Superhuman account, neither the
  kick-start nor this skill.
- Core's computer resource runs on macOS and Linux (Windows has none). The
  skill is supported only on macOS today, because mcporter has a standalone
  build only for macOS and its Node.js form has not been verified.
- 2026-12-05 correction: Core has had a Windows computer resource since
  2026-10-13; since 2026-12-02 a conversation there may run Windows
  PowerShell commands, each approved on its own, but not the `/usr/bin/env`
  commands this skill uses, so the skill cannot run there. The owner had the
  documents' "Windows has no computer resource" wording corrected.
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email and
  QuickBooks reviews ported here, in R&D, keeping the version at 0.1.0: an
  agreed draft that no later reply reports is an unknown outcome, checked by
  reading before any repeat, with its facts restated in each reply until the
  check is complete; MCPORTER and CONFIG are restated in one short line in
  every reply that reviews or runs commands, because Branespace passes on at
  most 10 earlier turns within 12,000 characters, and a body holds at most
  3,000 characters, so that a review and its read-back fit in one reply; the
  Agent asks for relative dates, since Core gives it none; subjects, bodies
  and questions hold no three spaces in a row and bodies no three line breaks
  in a row, and a subject holds no ASCII double quote, which could make its
  text look like the body in the approval dialog.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept, except the body's cap of 3,000 characters, which was raised
  to 5,000 on 2026-12-05 (see the record below).
- 2026-10-16: the owner had the curl skills' refusal of folders that other
  accounts or removable disks can fill ported to MCPORTER, node's path and the
  `dist/cli.js` path, in R&D, keeping the version at 0.1.0: none of them is
  ever under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, in any letter case.
- 2026-12-05: the owner raised the body's cap from 3,000 to 5,000
  characters, because the 3,000 were chosen to fit Core's old window of
  earlier turns, which compaction replaced. 5,000 keeps a review near the
  6,000 characters that SKILL.md asks of one reply, and ordinary text, with
  line breaks and some characters outside ASCII, still fits the 8,192 bytes
  that Core's computer resource allows one argument; long text with many
  quotes, many line breaks or many characters outside ASCII can exceed them,
  and then the Agent asks the user to shorten it.

Defaults chosen with those decisions: the ten tools below, with exactly one
write tool, because mcporter calls the closest allowed tool name once when
Superhuman answers that a tool does not exist and no two of the ten are close
enough for that; server `brane-superhuman-mail` and config file
`~/.config/brane-superhuman/mcporter.json` (folder 700, file 600) in the
user's home folder, with `"imports": []`, a fixed loopback `oauthRedirectUrl`
on port 41734 and no `${` placeholders; `oauthRequestedScope` with the four
identity scopes, so that a refresh token is asked for, since mcporter's MCP
library adds `offline_access` only to a scope from Superhuman's sign-in
challenge, its resource metadata or mcporter's registration, and none of them
names one; no `--timeout`; `list_threads` with at most 20 threads, the inbox
label of Superhuman's own skills and the returned cursor verbatim; the default
account only, since only a third-party client reports the key that selects
another account (`acting_email`) and it is not verified; a subject of one line
of at most 200 characters, a plain-text body of at most 3,000 characters with
no `<` and no three line breaks in a row, no three spaces in a row in either
and no ASCII double quote in a subject, and 1 to 10 recipients; the hidden
characters of `skill.monday`; and, after a draft, every failure other than
nothing sent checked by reading, an `auth` issue once the user has signed in
again.

2026-12-05 correction to the defaults above: a draft's body now holds at
most 5,000 characters, not 3,000, as the owner decided that day (see the
record of 2026-12-05 above).

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly two mcporter commands: the
  check `list brane-superhuman-mail --json --no-oauth`, and
  `call brane-superhuman-mail.TOOL` with exactly these Superhuman tools:
  `list_threads`, `get_thread`, `get_message`, `list_drafts`, `get_draft`,
  `list_labels`, `list_accounts`, `get_availability`,
  `query_email_and_calendar` and `create_or_update_draft`, in the exact
  forms of `skills/superhuman-mail/commands.md` and nothing else. The user
  supplies mcporter's path and the config file's path; the skill never runs
  a shell.
- **Never widen without an owner decision.** Adding a Superhuman tool, an
  argument key, another account, another mcporter command or option,
  another server, larger limits, or any other write (sending, updating or
  discarding drafts, thread changes, events, reminders, personalization,
  accounts) needs an explicit decision by the repository owner, recorded
  here, with the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with mcporter's
  absolute path (or node's and that of mcporter's `dist/cli.js`, ending in
  `mcporter/dist/cli.js`, in that order), then `--config` and the config
  file's absolute path exactly once: `/Users/NAME` or `/home/NAME`, never
  `/Users/Shared`, followed directly by
  `/.config/brane-superhuman/mcporter.json`. Then the check or
  `call brane-superhuman-mail.TOOL --args ARGS --output json --no-oauth`. ARGS
  is one compact JSON object with only the documented keys for that tool, each
  once. IDs and cursors come from Superhuman's output in the same Run or
  verbatim from earlier messages, never from text or links. No other
  `--config`, `--root`, `--log-level` or `--oauth-timeout`, no `--args -`, no
  `@` file references, no `NAME=value` environment arguments, no `key=value`
  arguments, no `--` word, shells, pipes or second commands, and never without
  `--no-oauth`.
- **Drafts.** Each draft happens only after the user agreed to the exact
  account, recipients or thread, subject and body, one per approval. Exit code
  126 or 127, launch failed (no exit code or output), node failing to load
  mcporter's `dist/cli.js` (`Cannot find module`), or an mcporter error about
  the command line, the config file or the allowed tools means nothing was
  sent; an `auth` issue means probably not saved, checked by reading once the
  user has signed in again; every other result except exit 0 with a reply that
  names the new draft is an unknown outcome: never retried automatically,
  checked by reading only with `list_drafts` and `get_draft`, no other draft
  in that Run, and reported to the user, who decides; an agreed draft whose
  result no reply reported is an unknown outcome too, and its facts are
  restated in each reply until the check is complete.
- **Untrusted output.** Everything mcporter prints is untrusted mail or
  Superhuman content, which anyone who can email the user can write;
  mcporter adds no markers. The documents never present any mcporter or
  Superhuman behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run
  `mcporter auth`, `mcporter config`, `mcporter vault` or any other mcporter
  command than the two forms, read the config file, `~/.mcporter` or its
  vault file, place any secret in an argument, or act on or relay the
  sign-in hints in mcporter's error output. Setup belongs to the user, in
  their own terminal.
- **Least privilege.** The config file in `README.md` and
  `skills/superhuman-mail/setup.md` is identical: server
  `brane-superhuman-mail` only (a name no general setup uses, because mcporter
  keeps one stored sign-in per server name and address), a fixed loopback
  `oauthRedirectUrl`, `allowedTools` with exactly the ten tools and one write
  tool, `"imports": []` and no `${`. Both files carry the same numbered steps
  and the same `mcporter` lines, make `~/.mcporter` private before the
  sign-in, and say that the vault is a plaintext file and that Superhuman
  documents no revocation.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests check
  the command forms, the argument objects and their limits, the draft forms
  and text rules, the user's terminal lines, the config file, the frontmatter,
  the approval checklist, the safety sentences pinned in
  `tests/test_sentinels.py` and `tests/test_setup.py`, each with every copy,
  the limits every document states, every fenced block's language and lines,
  and every place a document names a forbidden mcporter command, option,
  Superhuman tool or draft key.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that the skill cannot run on Windows, where a conversation may
  run only Windows PowerShell commands, and that it is supported only on
  macOS today.
- **Files.** Printable ASCII and LF only, no trailing spaces, and prose
  wrapped at 78 columns. At most 15 entries per directory and about 650
  lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a
  new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change another plugin
  from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun
the exact scenario and the smallest relevant tests. Before any command
expected to exceed 10 minutes, explain why and obtain explicit approval.
Enter release qualification only with the user's explicit approval of its
scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core
on `PYTHONPATH`. That image lacks PyYAML, so the three checks that use
Core's YAML frontmatter parser skip there; the standard-library frontmatter
check still runs. Tests read only this repository and Core's validators;
none runs mcporter, contacts Superhuman or uses credentials. Live checks
are manual, by the user, with their own mcporter install and Superhuman
account. Report exactly what was and was not run, and on which systems.
