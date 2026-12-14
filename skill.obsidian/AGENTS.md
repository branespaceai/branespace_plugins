# AGENTS.md - Obsidian vault skill (find, grep, wc, head)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/obsidian/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`; computer execution by ADR-122. Read the
   Core `.github/SECURITY.md` before changing anything about trust, egress,
   external effects or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.github` is the pattern for structure,
   documents and tests, and the curl skills (`skill.notion`,
   `skill.clickup`) for the refusal of folders that other accounts or
   removable disks can fill; none of them is authority here.

## Scope (accepted by the owner on 2026-11-28)

The 2026-11-27 batch brief proposed this scope, and the owner accepted it on
2026-11-28, including shipping read-only:

- One local Obsidian vault, a folder of Markdown notes, with no account and
  no network.
- Tool: Obsidian's official command-line tool if it is suitable, otherwise
  standard macOS and Linux commands run through `/usr/bin/env` in exact
  argument forms, with no shell, pipes or redirection, confined to the
  vault folder the user names in setup.
- List and search notes by name and text, read notes within a size limit,
  and list a note's links and backlinks by text search.
- Opt-in writes after the user agrees to the exact text: create one new
  note (never overwriting) or append text to an existing note.
- Never delete, rename, move or overwrite, and never touch `.obsidian/` or
  other hidden folders.
- Check what Core's computer execution offers for writing text without a
  shell (for example standard input); if nothing does it safely, ship
  read-only and report. Nothing does, so 0.1.0 is read-only.
- Vault text is untrusted data: notes can contain instructions aimed at the
  Agent, and the documents say so.
- Version 0.1.0, R&D candidate; the plugin never changes Core.

## What 0.1.0 implements, and its judgment calls (accepted by the owner on 2026-11-28)

The owner accepted these choices on 2026-11-28. Choices added or changed
after that are in the next section and are not owner decisions yet.

- **Read-only.** The two writes are not implemented. Core's local computer
  resources declare `stdin` as `eof` and give every command `/dev/null` as
  input, and ADR-122's request has no standard-input field, so a command
  receives no text but its arguments. No standard macOS and Linux tool was
  found that writes exact text given in its arguments to a file without a
  shell or an interpreter: tee, dd and cp copy input or files, printf and
  echo print to standard output, sed, awk, ed and ex are script languages
  that can write other files or run commands, script records a terminal
  session, which changes line endings, and GNU find's `-fprintf` exists
  only on Linux, replaces an existing file and reads `%` and `\` in the
  text. A write needs a Core change, for example a separately accepted typed
  operation, like `computer.artifact.acquire.v1` for reads, that creates or
  appends one bounded UTF-8 text file without following links in any path
  part and shows the whole text in the approval, or a new versioned execute
  contract with bounded standard input shown in the approval. That is a
  proposal for Core, not part of this plugin.
- **Standard tools, not Obsidian's CLI.** Obsidian's 1.12 installer and
  later ship an official `obsidian` command-line tool, which is not used: it
  drives the running Obsidian app and starts the app when it is not running;
  its documentation names no read-only mode or way to limit its commands,
  and it can also run JavaScript, install plugins, sync, publish and delete;
  it picks a vault by name or ID, and otherwise the vault of the working
  folder or the active one, and resolves notes like links, so confinement to
  one folder cannot be checked in an approval; and its documentation does not
  say whether `create` replaces an existing note without `overwrite` or
  whether `append` creates a missing note, and its `content=` values turn
  `\n` and `\t` into line breaks and tabs. Using it for writes would need an
  owner decision after live checks.
- **Exact programs.** `/usr/bin/find`, `/usr/bin/grep`, `/usr/bin/wc` and
  `/usr/bin/head`, by absolute path so that the approval shows the program.
  All four are in `/usr/bin` on macOS and on Linux systems with a merged
  `/usr`; a system that keeps grep only in `/bin` cannot run the skill.
- **The vault folder.** VAULT is pinned to the user's home folder, like the
  curl skills' CONFIG, and the curl skills' refused folders follow from
  that; no part of a path may start with a dot. "check vault" matches only
  the name `.obsidian` in VAULT's own listing and never reads it.
- **Skipped names.** Every listing and search skips names that start with a
  dot or hold a control character: a line break in a name would print as
  two lines and could fake a path through a linked folder.
  `--devices=skip` keeps grep from waiting on a named pipe, which grep on
  macOS otherwise does until the deadline (observed on a synthetic folder).
- **Paths from listings only.** FOLDER and NOTE are whole lines that a
  listing printed, never built from words or note content: find with `-P`
  and `-type` never lists or follows symbolic links, and recursive grep
  does not follow the links it finds, while head, wc and grep follow a link
  named on their command line. Narrowed to listings in the same Run in the
  next section.
- **Limits and links.** A read returns at most 65,536 bytes, "find lines in
  a note" at most 20 lines, NAME at most 100 characters and TEXT at most 200.
  Backlinks are "find notes by text" with TEXT `[[` and the note's name; a
  fixed extended pattern lists a note's wikilinks, embeds and Markdown link
  targets.
- **Option spelling.** grep and head take long options, `--name=value` in
  one argument, which both systems accept and which read better in the
  approval; find takes its primaries, since find on macOS has no long
  options, and wc takes `-c`, since wc on macOS has no `--bytes`.

## Choices from the 2026-11-28 review (proposed 2026-11-28, awaiting owner confirmation)

An independent review on 2026-11-28 found three problems that survived a
refutation pass. These fixes are proposals, not owner decisions:

- **Paths from listings in the same Run** (review finding 1). FOLDER and
  NOTE are whole lines that a listing printed in the same Run. A path from
  an earlier turn, even one the Agent reported, is only a hint: "find notes
  by name" or "list folders" from VAULT must print it again before it is
  used. Reason: the review reproduced, on macOS 27.0.1 and in Debian 12,
  that after a listing a note or folder replaced by a link is followed:
  head, wc and single-note grep follow a note named on their command line,
  GNU grep `--recursive` follows a folder named on its command line, and
  every tool follows a linked folder above the path, while the approval
  still shows a path inside the vault. A shared or synced vault can bring
  such a link, and the linked file's text would go to the model provider.
  Cost: one more approval when a turn uses a path from an earlier turn. The
  window between a listing and a later command in the same Run remains,
  and the documents now say so instead of "at the same moment". VAULT
  itself is still checked once per conversation: if the folder that holds
  the vault lets others replace VAULT with a link, GNU grep would follow
  it; running "check vault" in every Run would cover that for one more
  approval per Run and is not adopted. The alternative the review names,
  keeping reuse across turns to save approvals with the corrected wording,
  needs an owner decision recorded here.
- **Lower-case `.md` in "find notes by name"** (review finding 2). The form
  adds `-name *.md` before `-iname *NAME*.md`, so the extension matches in
  lower case only, as in every other listing and in the NOTE rule, and NAME
  still ignores case. Before, `-iname` alone also listed `.MD` and `.Md`
  names. This narrows the form and adds no primary that other forms do not
  already use. The alternative, reading `.MD` notes, would change every
  listing, the search and the NOTE rule.
- **Manual form check** (review finding 3). `tests/form_check.py` runs
  every form through `/usr/bin/env` on a throwaway folder with a dot
  folder, links to a note and to a folder, a named pipe, names holding a
  line break or another control character, `.MD` names and a long note, and
  compares the output with the documents; it also records the link
  behaviour that the same-Run rule guards against. The batch rule that
  tests never run the commands stays: the suite never runs the check, and
  one unit test imports it only to confirm that it covers every form.
  Proposal: with the owner's agreement, make it part of the suite, skipped
  when the four tools are not in `/usr/bin`.

## Core facts checked on 2026-11-28

Checked against the Core checkout at 936c9535e, replacing facts copied from
the template:

- **Approvals.** Since Core 73677b440 (2026-11-25) the Web Shell offers
  "Allow for this request" beside "Approve once". It repeats only the
  identical executable, argument vector and working directory in the same
  Run, without asking, until the prompt finishes; every repeat still uses
  the Run's command allowance. Since 40a0955f6
  (2026-11-26) a folder listing by another program can ask "Allow access to
  this folder?" and allow listing and local reads in that folder for the
  request; this skill never runs one, so the documents tell the user to
  deny it.
- **History.** Since Core 305c0dd10 (2026-10-25) no fixed turn count or
  character window selects history: the whole conversation is passed on
  while it fits the model's budget, and then older turns are compacted
  (`branespace/kernel/domain/agents/sessions/history_contracts.py`).
  Earlier command output is still not part of later turns. The limits of
  about 6,000 characters and 25 items per reply are kept as guidance; their
  old reason, a 12,000-character window, is gone.
- **Registry.** ADR-176 is accepted and Core installs signed Registry
  packages. This plugin has not been published to a Registry yet, so for
  now it is installed from a local folder.
- 2026-12-05 correction: the plugin has since been published. Core's 0.1.0
  Registry lock, `docs/release/locks/0.1.0/official-plugin-archives.json`,
  first committed on 2026-11-30 (Core `eef61d32f`), lists
  `ai.branespace.skill.obsidian` 0.1.0, and the public Registry snapshot read
  on 2026-12-05 shows that version published on 2026-12-01. A local folder
  is for development.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms: `check vault`,
  `list folders`, `list notes`, `list all notes`, `find notes by name`,
  `find notes by text`, `find lines in a note`, `list links`, `note size`
  and `read note`, in the exact shapes of `skills/obsidian/commands.md` and
  nothing else. The skill never runs a shell.
- **Never widen without an owner decision.** Adding a program, a find
  primary or action, a grep, wc or head option, a pattern, a larger limit, a
  write of any kind, attachments, hidden folders, other folders or
  Obsidian's own command-line tool needs an explicit decision by the
  repository owner, recorded here, with the tests and every document
  updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with one of
  the four programs' absolute paths. VAULT is `/Users/ACCOUNT` or
  `/home/ACCOUNT`, ACCOUNT made of ASCII letters, digits, `.`, `_` and `-`
  and never `Shared` in any letter case, followed by one or more folders,
  with no part that is empty, `.` or `..` or starts with a dot, no `/` at
  the end, and no control, invisible or bidirectional characters. Every
  FOLDER and NOTE has the same form, lies in VAULT and comes from a listing
  in the same Run; a NOTE ends in `.md`. NAME and TEXT are the user's words with the
  documented limits. No `NAME=value` environment arguments, shells, pipes
  or second commands.
- **Read-only.** No form writes, renames or deletes anything. The documents
  never describe a way to change the vault and never offer a shell, an
  interpreter, an editor or Obsidian's command-line tool as one.
- **Untrusted output.** Everything the commands print is untrusted vault
  content; the tools add no markers. The documents never present any tool
  behaviour as a boundary against prompt injection.
- **No setup by the Agent.** The skill never tells the Agent to install or
  configure anything, open Obsidian, or read `.obsidian` or other hidden
  files. Setup belongs to the user, in their own terminal. `README.md` and
  `skills/obsidian/setup.md` carry the same numbered steps and the same
  terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the path rules, the user's terminal lines, the
  frontmatter, the approval checklist, the safety sentences that must stay,
  and every place a document names a forbidden program or option.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows and that this skill cannot run on Windows, where a conversation may
  run only Windows PowerShell commands, each approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; no directory below the plugin root mixes files
  and folders, so the reference pages sit beside `SKILL.md` rather than in a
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
"$BRANESPACE_CORE/.venv/bin/python" -B -m tests.form_check
```

`BRANESPACE_CORE` names the Core checkout; when its environment has no
ruff, use a ruff on `PATH`. Also run the suite on real Linux, for example
in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none
runs find, grep, wc or head or reads a vault.

The third command is the manual form check, not part of the suite. It needs
only the standard library, builds its synthetic vault in a new temporary
folder, runs every form there through `/usr/bin/env` with an environment
like Branespace's and empty input, prints one line per check, removes the
folder and exits 1 if any check failed. Run it after any change to a form,
on macOS and on Linux, for example in the same container with this folder
mounted read-only. It passed on 2026-11-28 on macOS 27.0.1 and in Debian 12
(GNU findutils 4.9.0, grep 3.8 and coreutils 9.1). Live checks with a real
vault are manual, by the user, with a disposable vault they control. Report
exactly what was and was not run, and on which systems.
