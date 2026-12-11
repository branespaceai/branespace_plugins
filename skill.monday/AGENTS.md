# AGENTS.md - monday.com skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/monday/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.notion` is the pattern
   this one follows, with `skill.firecrawl` for comparison, and the
   monday.com workbench kick-start prototype is background whose GraphQL
   documents, value encodings and limits the skill keeps unless an owner
   decision below says otherwise; none of them is authority.

## Owner decisions (2026-10-02)

- The system curl posts fixed GraphQL documents to
  `https://api.monday.com/v2` with the user's personal API token in a
  user-owned curl configuration file of mode 600. Every command is one of a
  closed set of exact query texts, compared byte for byte, with every user
  value in `variables`. Rejected: monday.com's `mcli` (it retries writes by
  itself, runs any query, has no read-only mode, takes its API address from
  settings without a host check, and needs a passphrase variable on Linux),
  the local MCP server in read-only mode (Node, an all-scope token in
  mcporter's vault, no reviewed writes, outputs that cannot be checked byte
  for byte) and the hosted MCP server (no read-only mode on the server, and
  scoped OAuth needs an app that an admin runs). OpenClaw ships no monday.com
  skill.
- Scope: reads plus the kick-start's three reviewed writes: change an
  item's name or its values in text, long text, status, date, numbers and
  checkbox columns; create an item, with or without such values; post a
  plain-text update. Each only after the user agrees to the exact before and
  after values or text, only on active classic boards the user can edit,
  never retried after an unclear outcome, and never deleting, archiving,
  moving or duplicating anything.
- Files: names, types and sizes only. The documents never ask for a file's
  links and the skill never downloads: the public link is a signed one-hour
  link that anyone holding it can open, and it would land in the
  conversation.
- The token is documented honestly as all-scope: monday.com offers no
  narrowly scoped static token for one person (personal tokens have all
  permission scopes, legacy app tokens stopped working on 2026-10-01, and
  OAuth 2.1 tokens expire). The fixed documents and the user's approval of
  every command are the only limits.
- R&D: nothing has run against a live monday.com account, neither the
  kick-start nor this skill.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both. (Corrected 2026-12-05: Core has had a Windows
  computer resource since 2026-10-13; since 2026-12-02 a conversation there
  may run Windows PowerShell commands, each approved on its own, but not the
  `/usr/bin/env` commands this skill uses, so the skill cannot run there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.0: an agreed change that no later reply reports is an unknown
  outcome, checked by reading before any repeat, with its facts restated in
  each reply until the check is complete; CURL and CONFIG are restated in one
  short line in every reply that reviews or runs commands, because Branespace
  passes on at most 10 earlier turns within 12,000 characters, and the new
  names and texts of one change hold at most 3,000 characters together, with a
  long value before shown by its first 200 characters and its length, so that
  its review fits; names and texts hold no ASCII double quote, those in
  `values` no backslash, and none three spaces or line breaks in a row, and
  they are reviewed in fenced blocks; CURL is refused in folders that other
  accounts or removable disks can fill, and CONFIG is pinned to the user's
  home folder.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.

Defaults chosen with those decisions: `API-Version: 2026-07` in the fixed
arguments, so that every approval shows it, with CHECK reporting the
version and the Agent stopping when it is not 2026-07; `--max-time 90`, like
`skill.notion`; no idempotency key (what monday.com does with the same key
and another body is undocumented, an Agent-made key could repeat an earlier
one, and curl never retries); a board list without the hierarchy filter,
whose argument name the references give in two ways; both CREATE and
CREATE_NAME; curl 7.83.0 or newer; pages of 25 boards, items and updates,
and at most 4 pages of one list unless the user asks for more; update texts
of at most 1,000 characters (the kick-start's 5,000 does not fit one
8,192-byte argument once escaped); `null` to clear any value, also text,
so that `""` is never sent; CHECK again right before each change, as in
`skill.notion`; board and item IDs that the user names or picks from output
in the conversation, with no separate allowlist file; and IDs taken from a
monday.com link only when the user pastes it in their own message.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `CHECK`, `BOARDS`, `BOARD`, `ITEMS`, `NEXT_ITEMS`, `ITEM`, `SUBITEMS`,
  `UPDATES`, `ASSETS`, `CHANGE`, `CREATE`, `CREATE_NAME` and `POST_UPDATE`,
  in the exact shapes of `skills/monday/commands.md` and nothing else. The
  user supplies curl's path and the key file's path; the skill never runs a
  shell.
- **Never widen without an owner decision.** Adding a document, field,
  argument, variable, mutation, curl option, header, column type, larger
  limit, another API version, another host or a feature (deletes, archives,
  moves, duplicates, subitem or multi-level changes, labels, files,
  mentions, webhooks, app or OAuth tokens) needs an explicit decision by the
  repository owner, recorded here, with the tests and every document
  updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG -H API-Version: 2026-07`,
  with `-q` first and every prefix option once; the version header is one
  argument. CONFIG is the user's file, `/Users/NAME` or `/home/NAME`
  followed directly by `/.config/brane-monday/monday.curl`, never
  `/Users/Shared`. Then come exactly `--json`, one body and the URL
  `https://api.monday.com/v2`. No `NAME=value` environment arguments,
  shells, pipes or second commands.
- **Documents.** Each body is compact JSON with `query` and then `variables`.
  The query is one of the thirteen documents byte for byte: named, with every
  value as a variable, and no alias, fragment, directive, introspection or
  second operation. The variables are exactly the declared ones, in order,
  each of its declared type: IDs as strings of 1 to 20 digits (one-element
  lists where the type is a list), pages 1 to 1,000, cursors of printable
  ASCII, group and column IDs of letters, digits, `_` and `-`, and values and
  update bodies in their documented shapes, with no invisible characters and
  no space or line break at the edges of a name or text, no ASCII double quote
  in a name or text, no backslash in one inside `values` and no three spaces
  or three line breaks in a row; the new names and texts of one change hold at
  most 3,000 characters together, and a review shows a value before of more
  than 300 characters by its first 200 characters and its length. The whole
  body is at most 8,192 bytes.
- **Changes.** Only when the user asks, after the user agrees to the exact
  target and before and after values or text, and right after a CHECK that
  shows the reviewed user and account and reads of the board and item that
  show an active classic board of type board with edit access, the reviewed
  columns, labels and group, and an active top-level item; one change per
  approval. The expected reply has no `errors` and the mutation's `id`;
  exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch failed means nothing
  was sent; HTTP 400, 401, 403 or 404, or `errors` without the mutation's
  `id`, means refused; everything else is an unknown outcome: never resent,
  checked by reading only, no other change in that Run, still unknown when
  that check cannot read everything it needs, and never reported as created
  from a match alone, since a match may not come from that change; an
  agreed change whose result no reply reported is an unknown outcome too.
  For an update, the check counts the user's updates that are newer than a
  baseline, the item's newest update, which the review reads and states
  before the user agrees, and no new baseline is taken after that: a turn
  that fails right after the change leaves no reply, and a newest update read
  later could be the one the change posted. With no baseline in view, the
  user's updates with the agreed text are possible matches and the outcome
  stays unknown (found 2026-12-04).
- **Untrusted output.** Everything curl prints is untrusted monday.com
  content; curl adds no markers. The documents never present any curl or
  monday.com behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the token, put it in an argument, URL or body, use
  `-v`, `--trace` or another way to print request headers, add any header
  but the version, or relay error hints that would widen access, such as
  creating labels or changing permissions. Setup belongs to the user, in
  their own terminal and in monday.com; the token is written with the
  shell's own `read -rs` and `printf`, never echoed, never in shell history
  and never in a command line. `README.md` and `skills/monday/setup.md`
  carry the same numbered steps and the same terminal lines.
- **Pasted setup block.** The token lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the token pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the token and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line,
  `set +x +a; unset MD_TOKEN`, keeps a shell that traces commands from showing
  the token and one that exports every variable or already exports the name
  from handing it to `rm` and `chmod`. Its second line,
  `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
  the block and makes it ignore Control-Z (added 2026-12-10, after reviews the
  same day): a block stopped at the prompt and resumed with `fg` went on
  waiting in `read -rs` with the terminal's echo back on, so a token pasted
  then showed on the screen. `set +m` comes first because zsh with
  `POSIX_JOBS` leaves job control on in the block, and then refuses the trap
  and ends the block before it asks. `trap - DEBUG` drops a DEBUG trap
  inherited from a bash with `functrace` or `extdebug` (bash-preexec can set
  them): in bash 5.1 and 5.2 (not 5.3) such a trap gave the terminal back to
  the user's shell after `mkdir` and `chmod`, so the block still asked but
  `read -rs` was stopped (SIGTTOU), and the token pasted then ran in the
  user's shell. In any bash, the line also keeps such a trap from seeing the
  token, which `$_` holds once the `printf` that saves it has run. The file is
  written only when a token was entered (Control-D at the prompt keeps an old
  file as it was), with `rm -f`, then `>|`, then `chmod 600`: an old file or a
  link in its place is removed rather than written through, and `noclobber`
  does not stop the write. The token is read in a loop that shows a prompt and
  asks again after an empty line, and the user presses Return after pasting
  the block and pastes the token only when asked: zsh with bracketed paste,
  the macOS default, waits for that Return, while bash 3.2 runs a block that
  ends in a line break at once and would otherwise take the Return as an empty
  token. Since a review of 2026-12-10, the loop also asks again after anything
  that cannot be the token: with Control-Z ignored, `fg` and Return typed at
  the prompt became the token, and a second paste of the block gave the loop
  its own lines one by one, so the token pasted next ran as a command. So the
  `case` that checks the token runs in the loop, with a minimum of 16
  characters, written with `[^...]`, since the block holds no `!` for history
  expansion to take, and `read -rs MD_TOKEN || { MD_TOKEN=; break; }` drops
  what a Control-D after a paste without Return hands over. The same review
  added `trap - TSTP` after the loop: in zsh, Control-Z during a command that
  the block ran under the trap, such as `rm`, left the block neither stopped
  nor finished. A review the same day found a limit of macOS's bash 3.2: once
  the user's shell has run any `trap` naming TSTP, the block's `trap '' TSTP`
  has no effect, and no `trap` form overrides it, so Control-Z at the prompt
  stops the block and after `fg` the token shows as it is pasted (checked on a
  pty with a fake token; bash 5 and zsh are not affected). A second paste of
  the block, which ran the trap line in the user's shell, was the block's own
  way into that state, and the check in the loop closes it; the rest is a
  known limit, recorded in setup.md and the README, which also tell the user
  that Control-Z does nothing at the prompt and Control-C cancels. A review
  the same day found that, with core files on in the user's shell,
  Control-\ while the block ran a command after the read ended its subshell
  with a core file holding the token in the current folder (seen with bash 5.2
  on Linux); `ulimit -c 0` at the end of the second line turns core files off
  for the block and its commands. With bash's `nocasematch` option set, the
  `case` also lets through a Kelvin sign and a capital I with a dot above,
  which match k and i there, as setup.md and the README say. A second review
  that day found that bash's `TMOUT`, if the user's shell sets it, ended the
  read after that many seconds, and the block then ended without a word,
  leaving the user at the prompt to paste the token there; the line after
  `trap - TSTP` now prints "Nothing was saved." whenever the loop ends without
  a token. The `case` lists the letters one by one: bash 3.2.57 under
  `en_US.UTF-8` accepts an accented letter against a range such as
  `[^A-Za-z0-9._-]`. `tests/test_setup.py` runs the lines with fake tokens in
  bash and zsh, in the C locale and a UTF-8 one, with `xtrace` and `allexport`
  on, under `noclobber` with an old file, a read-only file, a link or a folder
  in the file's place, in bash with `TMOUT` set while no token comes, and
  pastes them on a pseudo-terminal that acts like a terminal (bracketed-paste
  markers only while the shell has turned that mode on, Return as CR) in bash
  without bracketed paste (3.2 on macOS; also with a DEBUG trap under
  `functrace` or `extdebug`; with it where bash is 4.4 or later), in zsh 5.9
  with and without bracketed paste and with `POSIX_JOBS`, with LF and CR line
  breaks and with and without the last one, once pressing Control-Z at the
  prompt and typing `fg` before pasting the token, once pasting the block a
  second time before it, once pressing Control-C or Control-D after pasting
  it, once pressing Control-Z while a stand-in for `rm` runs after the read
  and, where core files go to the current folder (in a container, that depends
  on the Docker host's core_pattern, which is `core` on Docker Desktop), once
  pressing Control-\ there. That stand-in ignores Control-Z, so only the
  block's shell stops: when a zsh 5.9 subshell and its child both stop, `fg`
  now and then resumes the subshell first, which then spins at full CPU
  without reaping the child, with or without the block's traps (a race in zsh,
  reproduced every time by resuming the subshell before the child; Control-C
  ends it). The stand-in also leaves no core file: Control-\ reaches it too,
  and of two dumps to `core` at once one can fail, which could be the block's.
  A test keeps the block within 1,024 bytes: without bracketed paste, macOS's
  bash 3.2 now and then garbled a longer pasted block. After Control-D the
  block prints "Nothing was saved." on a line of its own, and after Control-C
  nothing; the test looks for that line, since the echo of the pasted block
  shows the words too. Reviews later that day found more. The last line ran
  its commands after `&&`, so a block that ended without a token ended with
  status 1, which closes a shell that has `errexit` on; they now run in a
  group after `||`, so a block that reaches that line without a token ends
  with status 0 and still fails when the file cannot be written (under
  `errexit`, a failing `mkdir` or `chmod`, as when `~/.config` is a file,
  still ends the block with status 1 before it asks; checked with bash 3.2 and
  zsh 5.9). The group calls `command rm`, which skips an alias or a function
  named `rm` that might leave an old file or a link in place. A token pasted
  without Return before bash's `TMOUT` ended the read stays on the shell's
  command line, shown, where Return would run it and keep it in the history
  (checked on a pty with bash 3.2 and 5.2 and a fake token; zsh is not
  affected), so the README and setup.md tell the user to drop it with
  Control-C, not Return, and to paste the block again: Control-U would keep it
  in bash's kill ring, from which Control-Y brings it back, even prompts
  later, and Return then runs it into the history (checked the same way).
  Giving `read` a timeout of its own would keep `TMOUT` from ending it, but
  `TMOUT` is an idle-logout control that an administrator sets, often
  read-only, and a terminal left at the hidden prompt for that long, where
  Control-C gives a live shell, is what it exists to prevent, so the block
  leaves it alone. In ksh, `read -rs` shows the line and saves it in the
  history (checked with macOS's ksh 93u+ and a fake token), so the README and
  setup.md say that the block is for bash and zsh. After `bg` instead of `fg`,
  the zsh race above can leave the block spinning in the background, where
  `kill` with its job number ends it, as the README and setup.md now say. In
  zsh, `ulimit -c 0` lowers only the soft limit for core files. The tests now
  also run the token lines under `errexit` and `nounset`, and under
  `noclobber` with a function named `rm` that must not run; the DEBUG trap of
  the bash variants appends `$_` to a file, which must exist, and no file but
  the saved one may hold the token, which fails without `trap - DEBUG` in any
  bash (under functrace; with extdebug alone, bash 3.2 does not pass the trap
  to the block); and the stand-in records the soft limit for core files that
  it inherits, which must be 0 although the shell's own is one block where the
  hard limit is unlimited (elsewhere, as on hardened hosts whose hard limit is
  0, the test skips that check): a stand-in that turns its own core files off
  cannot show that the block's `ulimit -c 0` reaches the commands it runs.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the query texts and their variables, the value
  and update rules, the IDs and cursors, the user's terminal lines, the
  frontmatter, the approval checklist, the safety sentences that must stay,
  the limits that every document states, and every place a document names a
  forbidden curl option, path, host or GraphQL name outside fenced blocks.
  Fenced blocks are limited to the languages each document needs (`sh`,
  `json` and `text`, never untagged), and a test checks each block.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands, each
  approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and about 750 lines per file; no directory below the plugin root mixes
  files and folders, so the reference pages sit beside `SKILL.md` rather
  than in a `references/` folder.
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
for example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Its bash does not widen a range to accented letters, so the check
that shows what such a range lets through skips there too. Tests read only
this repository and Core's validators; none runs curl, contacts monday.com or
uses a token. Live checks are manual, by the user, with their own token and a
disposable board. Report exactly what was and was not run, and on which
systems.
