# AGENTS.md - Notion skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/notion/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skills `skill.firecrawl` and
   `skill.supabase` are the pattern this one follows, and the Notion
   workbench kick-start prototype is background whose request bodies and
   limits the skill keeps unless an owner decision below says otherwise;
   none of them is authority.

## Owner decisions (2026-10-01)

- The system curl calls the Notion API at `https://api.notion.com/v1/` with
  the token of a Notion internal connection in a user-owned curl
  configuration file of mode 600. The connection has Read content, plus
  Insert content only if the user wants the two inserts, and never Update
  content, so Notion itself refuses any edit, move or trash. The official
  Notion CLI and the hosted Notion MCP server are rejected: both act as the
  full user with no read-only mode. Personal access tokens are refused,
  because they act as the user with read, create and update rights.
- Writes: the kick-start's two reviewed inserts, a note paragraph appended
  at the end of a page and a child page with a title and one paragraph, each
  ending with a visible marker `[branespace-notion:` plus 32 lower-case
  hexadecimal characters and `]`, only after the user agrees to the exact
  text, one insert per approval, never retried after an unclear outcome. A
  reads-only setup with Read content alone is documented as the safer
  choice.
- The Markdown read of a page, which the kick-start lacks, is the main way
  to read page content and to check an unclear note, with block children,
  50 at a time, as the fallback. Signed file links are never fetched.
- R&D: nothing has run against a live Notion workspace, neither the
  kick-start nor this skill.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both. (Corrected 2026-12-05: Core has had a Windows
  computer resource since 2026-10-13; since 2026-12-02 a conversation there
  may run Windows PowerShell commands, each approved on its own, but not the
  `/usr/bin/env` commands this skill uses, so the skill cannot run there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.0: an agreed insert that no later reply reports is an
  unknown outcome, checked by reading before any repeat, with its facts
  restated in each reply until the check is complete; CURL and CONFIG are
  restated in one short line in every reply that reviews or runs commands,
  because Branespace passes on at most 10 earlier turns within 12,000
  characters, and a note holds at most 3,000 characters, down from 6,000,
  so that its review fits a reply of under about 6,000 characters; texts in
  bodies hold no ASCII double quote, titles and notes no three spaces or
  line breaks in a row, and both are reviewed in fenced blocks; CURL is
  refused in folders that other accounts or removable disks can fill, and
  CONFIG is pinned to the user's home folder. The check after an unclear
  insert is not tied to a date, so the Agent needs no date for it.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.

Defaults chosen with those decisions: `Notion-Version: 2026-03-11` in the
fixed arguments, so that every approval shows it; `--max-time 90`, so that
Notion's reply to a write that was saved can still arrive; search and query
pages of 20, children and property pages of 50, and at most 4 pages of one
list unless the user asks for more; queries sorted by last edit with only a
title-contains filter; no comments, file uploads or user lists; curl 7.87.0
or newer; notes of at most 3,000 characters (the kick-start's 8,000 does
not fit one 8,192-byte argument, and since 2026-10-16 a review must fit one
reply) in text items of at most 1,900 characters;
a refusal of targets with 200 or more immediate children (the kick-start
refused more than 200; one fewer keeps the new block within the 4 reads of
the later check); and page IDs taken from a Notion link only when the user
pastes it in their own message.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `whoami`, `search`, `read page`, `read markdown`, `read database`,
  `read data source`, `read block`, `read children`, `read property`,
  `query rows`, `append note` and `create child page`, in the exact shapes
  of `skills/notion/commands.md` and nothing else. The user supplies curl's
  path and the key file's path; the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, body key, filter, sort, larger limit, another API
  version, another host or a feature (edits, moves, trash, comments, file
  uploads, user lists, Markdown writes, rows in databases, views, personal
  access tokens) needs an explicit decision by the repository owner,
  recorded here, with the tests and every document updated in the same
  change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`,
  `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`,
  `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a
  top-level folder whose name starts with a dot, followed by the byte-exact
  prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG -H Notion-Version: 2026-03-11`,
  with `-q` first and every prefix option once; the version header is one
  argument. CONFIG is the user's file, `/Users/NAME` or `/home/NAME`
  followed directly by `/.config/brane-notion/notion.curl`, never
  `/Users/Shared`. The last argument is the only URL and starts with
  `https://api.notion.com/v1/`, followed by one documented route with no
  query; IDs are lower-case hyphenated UUIDs. The only other options are
  `--url-query page_size=50` with an optional
  `--url-query start_cursor=CURSOR`, one `--json` body, and `-X PATCH` on
  the append form. No `NAME=value` environment arguments, shells, pipes or
  second commands.
- **Bodies.** Each body is compact JSON with exactly the documented keys in
  the documented order and the fixed values: searches and queries with page
  size 20 sorted by last edit, a query filter only on the title, a note at
  the end of the page, and one plain-text paragraph without links,
  mentions or formatting. Search and filter texts, titles and paragraphs
  hold no ASCII double quote, and titles and paragraphs no three spaces or
  three line breaks in a row. The whole body is at most 8,192 bytes.
- **Inserts.** Only when the user asks, after the user agrees to the exact
  target, title and text with a new marker, and right after a whoami that
  shows the reviewed bot and workspace and a read of the target that shows
  a page that is not trashed, archived or locked and has at most 199
  immediate children; one insert per approval. The expected reply is
  success; exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch failed means
  nothing was sent; HTTP 400, 401, 403, 404 or 429 means refused;
  everything else is an unknown outcome: never resent, checked by reading
  only, by the committed IDs of a 503 reply or by the marker, and still
  unknown when that check cannot read every child of the target; an agreed
  insert whose result no reply reported is an unknown outcome too.
- **Untrusted output.** Everything curl prints is untrusted Notion content;
  curl adds no markers. The documents never present any curl or Notion
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the token, put it in an argument, URL or body, use
  `-v`, `--trace` or another way to print request headers, add any header
  but the version, or relay error hints that would weaken the setup, such
  as granting Update content. Setup belongs to the user, in their own
  terminal and in Notion; the token is written with the shell's own
  `read -rs` and `printf`, never echoed, never in shell history and never in
  a command line. `README.md` and `skills/notion/setup.md` carry the same
  numbered steps and the same terminal lines.
- **Pasted setup block.** The token lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the token pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the token and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line,
  `set +x +a; unset NT_TOKEN`, keeps a shell that traces commands from showing
  the token and one that exports every variable or already exports the name
  from handing it to `rm` and `chmod`. Its second line,
  `set +m; trap '' TSTP; trap - DEBUG`, turns off job control in the block and
  makes it ignore Control-Z (added 2026-12-10, after reviews the same day): a
  block stopped at the prompt and resumed with `fg` went on waiting in
  `read -rs` with the terminal's echo back on, so a token pasted then showed
  on the screen. `set +m` comes first because zsh with `POSIX_JOBS` leaves job
  control on in the block, and then refuses the trap and ends the block before
  it asks. `trap - DEBUG` drops a DEBUG trap inherited from a bash with
  `functrace` or `extdebug` (bash-preexec can set them): in bash 5.1 and 5.2
  (not 5.3) such a trap gave the terminal back to the user's shell after
  `mkdir` and `chmod`, so the block still asked but `read -rs` was stopped
  (SIGTTOU), and the token pasted then ran in the user's shell. In any bash,
  the line also keeps such a trap from seeing the token, which `$_` holds once
  the `printf` that saves it has run. The file is written only when a token
  was entered (Control-D at the prompt keeps an old file as it was), with
  `rm -f`, then `>|`, then `chmod 600`: an old file or a link in its place is
  removed rather than written through, and `noclobber` does not stop the
  write. The token is read in a loop that shows a prompt and asks again after
  an empty line, and the user presses Return after pasting the block and
  pastes the token only when asked: zsh with bracketed paste, the macOS
  default, waits for that Return, while bash 3.2 runs a block that ends in a
  line break at once and would otherwise take the Return as an empty token.
  `tests/test_setup.py` runs the lines with fake tokens in bash and zsh, with
  `xtrace` and `allexport` on, under `noclobber` with an old file, a read-only
  file, a link or a folder in the file's place, and pastes them on a
  pseudo-terminal that acts like a terminal (bracketed-paste markers only
  while the shell has turned that mode on, Return as CR) in bash without
  bracketed paste (3.2 on macOS; also with a DEBUG trap under `functrace` or
  `extdebug`), in zsh 5.9 with and without bracketed paste and with
  `POSIX_JOBS`, with LF and CR line breaks and with and without the last one,
  once pressing Control-Z at the prompt before pasting the token, and once
  pressing Control-C after pasting it.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the bodies, the note and title rules, the IDs,
  cursors and property IDs, the user's terminal lines, the frontmatter, the
  approval checklist, the safety sentences that must stay, the limits that
  every document states, and every place a document names a forbidden curl
  option, method, route or body key outside fenced blocks. Fenced blocks are
  limited to the languages each document needs (`sh`, `json` and `text`,
  never untagged), and a test checks each block.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run
  on Windows, where a conversation may run only Windows PowerShell commands,
  each approved on its own.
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
```

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core
on `PYTHONPATH`. That image lacks PyYAML, so the three checks that use
Core's YAML frontmatter parser skip there; the standard-library frontmatter
check still runs. Tests read only this repository and Core's validators;
none runs curl, contacts Notion or uses a token. Live checks are manual, by
the user, with their own connection and a disposable page. Report exactly
what was and was not run, and on which systems.
