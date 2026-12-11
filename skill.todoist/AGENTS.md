# AGENTS.md - Todoist skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/todoist/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skills `skill.clickup` and
   `skill.notion` are the templates this one follows, `skill.clickup` for
   its task and comment writes and `skill.notion` for its cursor paging and
   `--url-query`; neither is authority here.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27 and, on 2026-11-28,
accepted the scope below, its display name and the defaults that follow it,
all proposed on 2026-11-27. Choices added in the review round of 2026-11-28
are marked "proposed 2026-11-28, awaiting owner confirmation"; they are not
owner decisions until the owner confirms them here.

- The system curl calls the Todoist API v1 at
  `https://api.todoist.com/api/v1/` with the user's personal API token in a
  user-owned curl configuration file of mode 600. Every command is one of a
  closed set of exact requests.
- Reads: projects, a project's sections, the user's personal labels, a
  project's or a section's active tasks, the tasks that match a Todoist
  filter, one task, and a task's comments.
- Opt-in writes after the user agrees to the exact text: create a task in a
  project, with a name and a plain description, or add a plain comment to a
  task. Each ends with a visible marker `[branespace-todoist:` plus 32
  lower-case hexadecimal characters and `]` after a blank line, one write
  per approval, and is never retried after an unclear outcome.
- Never complete, reopen, edit, move or delete tasks, and never change
  projects, sharing or collaborators.
- The token is documented honestly as all-scope: Todoist gives a personal
  API token no scopes, and its narrower OAuth scopes need an OAuth
  application, a sign-in in the browser and, for new applications, a new
  access token every hour. The fixed requests and the user's approval of
  every command are the only limits.
- Not used: Todoist's official command-line tool (`@todoist/cli`, which needs
  Node.js and keeps its token in the system's credential store) and its
  hosted MCP server at `ai.todoist.net` (OAuth, with read, create and update
  access to tasks and projects); the batch asked for a curl skill.
- R&D: nothing has run against a live Todoist account.
- The display name `Todoist (curl)`, accepted by the owner on 2026-11-28,
  although Todoist's brand guidance asks that "Todoist" not be the primary
  name of an app and suggests a form such as "x for Todoist". The
  descriptions carry the disclaimer that the guidance requires: the plugin
  is not created by, affiliated with, or supported by Todoist.

## Decisions ported from the template skills

These owner decisions of `skill.clickup` (2026-10-02) and `skill.notion`
(2026-10-01) apply here unchanged, as the 2026-11-27 batch requires:

- The system curl runs one of a closed set of exact requests, with the token
  in a user-owned curl configuration file of mode 600 that the user writes
  in their own terminal.
- Writes end with a visible marker, run only after the user agrees to the
  exact text, one write per approval, and are never retried after an unclear
  outcome; a refusal with the service's error body counts as not applied.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both. (Corrected 2026-12-05: Core has had a Windows
  computer resource since 2026-10-13; since 2026-12-02 a conversation there
  may run Windows PowerShell commands, each approved on its own, but not the
  `/usr/bin/env` commands this skill uses, so the skill cannot run there.)
- Plugins never change Core.
- 2026-10-16: the hardening of the Runway, Hostinger Email, QuickBooks and
  Superhuman Mail reviews, ported to both templates in R&D, applies here at
  version 0.1.0: an agreed write that no later reply reports is an unknown
  outcome, checked by reading before any repeat, with its facts restated in
  each reply until the check is complete; CURL and CONFIG are restated in
  one short line in every reply that reviews or runs commands, because a
  later turn may see older turns only as a summary that need not keep them
  verbatim (Core replaced its fixed window of earlier turns with compaction
  to the model's budget in commit 305c0dd10, 2026-10-25, so this reason was
  corrected on 2026-11-28 and the rule kept); the Agent takes dates from
  the user, since Core gives it none; texts hold
  no ASCII double quote and no three spaces or line breaks in a row and are
  reviewed in fenced blocks; CURL is refused in folders that other accounts
  or removable disks can fill, and CONFIG is pinned to the user's home
  folder. As in `skill.notion`, the check after an unclear write is not tied
  to a date, so the Agent needs no date for it.

Defaults accepted by the owner on 2026-11-28 with this scope: no version
header, since version 1 is in the path; `--max-time 90`, like the siblings;
pages of 50, Todoist's default, written into every list URL, a later page by
the previous reply's cursor appended to the same URL, and at most 4 pages of
one list unless the user asks for more; an account check that reads the
projects and takes the Inbox, the one project marked `inbox_project`, because
Todoist's record of the user holds the API token, and that reads the Inbox
again right before each write; a filtered task list through one
`--url-query` whose value is `query=` and the filter, as `skill.notion` pages
with `--url-query`, so that curl encodes the filter and the approval shows it
as written, of at most 200 characters, in English, without a comma or an
ASCII double quote; curl 7.87.0 or newer, for `--url-query`; project,
section and task IDs of 16 letters and digits, the form of every such ID in
Todoist's reference, while user IDs are digits; a task name of one line of
at most 200 characters and texts of at most 1,500 characters before the
marker, a required description, no word starting with `@` and the hidden
characters of `skill.clickup`; bodies that set only a new task's project,
name and description and a comment's task and text, so no section, parent,
labels, priority, due date, deadline, duration, assignee, attachment or
people to notify; no `X-Request-Id` header, which Todoist's reference says
the API ignores; HTTP 429 after a write counted as an unknown outcome, as
in `skill.clickup`; errors read by `error_tag` and the HTTP status; an
unclear write checked by its marker together with the user's ID, a new task
first by the ID in Todoist's reply and otherwise among the project's active
tasks, a comment among the task's comments, at most 4 pages each; no
completed tasks, project comments, single section or label reads, shared
labels, subtask lists, saved filters, reminders, templates, backups,
activity logs, workspaces, collaborators or sharing; and task links only of
the form `https://app.todoist.com/app/task/` with the task's ID, pasted by
the user in their own message.

Proposed 2026-11-28, awaiting owner confirmation, from the review round of
that day:

- The account check runs only when the Agent prepares a write or checks an
  unclear write, never ahead of reads, and again after HTTP 401 or 403 or a
  changed token or key file: its reply sends the name and description of
  every active project to the model provider, and only writes and their
  checks use the Inbox ID and user ID. It was proposed on 2026-11-27 to run
  before the first command of every conversation.
- The review before each write asks the user to choose "Approve once" in
  the approval dialog, never "Allow for this request", which the Web Shell
  offers since Core commit 73677b440 (2026-11-25) and which lets the
  identical command, in the same folder, run again without asking until the
  prompt finishes.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `PROJECTS`, `PROJECT`, `SECTIONS`, `LABELS`, `PROJECT_TASKS`,
  `SECTION_TASKS`, `FILTER_TASKS`, `TASK`, `COMMENTS`, `CREATE_TASK` and
  `ADD_COMMENT`, in the exact shapes of `skills/todoist/commands.md` and
  nothing else. The user supplies curl's path and the key file's path; the
  skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, query key or
  value, body key, curl option, header, larger limit, another API version,
  another host or a feature (completing, reopening, edits, moves, deletes,
  due dates, labels, priorities, assignees, sections or parents for new
  tasks, project comments, attachments, reminders, sharing, collaborators,
  the user's own record, the sync route, OAuth) needs an explicit decision
  by the repository owner, recorded here, with the tests and every document
  updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix `-q
  --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body
  --max-time 90 --max-filesize 700000 -K CONFIG`, with `-q` first and every
  prefix option once. CONFIG is the user's file, `/Users/NAME` or
  `/home/NAME` followed directly by `/.config/brane-todoist/todoist.curl`,
  never `/Users/Shared`. Then comes exactly one URL for a read, exactly
  `--url-query`, one `query=` value and one URL for a filtered list, or
  exactly `--json`, one body and one URL for a write. The URL is the last
  argument, starts with exactly `https://api.todoist.com/api/v1/` and is one
  of the documented URLs character for character, with only its IDs filled
  in and, on a list, optionally `&cursor=` and the previous reply's cursor at
  its end: IDs of 16 ASCII letters and digits, and cursors of at most 2,048
  characters of letters, digits, `_` and `-` on both sides of one `.`; it
  never holds `[`, `]`, `{` or `}`. No `NAME=value` environment arguments,
  shells, pipes or second commands.
- **Filters.** The one `--url-query` value is `query=` and a filter of one
  line of 1 to 200 characters, with no control or invisible characters, no
  space at its edges, no ASCII double quote and no comma.
- **Bodies.** Each body is compact JSON with exactly the documented keys in
  the documented order: a new task with `project_id`, `content` and
  `description`, and a comment with `task_id` and `content`, each ID of 16
  letters and digits. Names and texts have no invisible characters, no ASCII
  double quote, no space or line break at their edges, no three spaces or
  three line breaks in a row and no word starting with `@`, and each
  description or comment ends with a blank line and a new marker. The whole
  body is at most 8,192 bytes.
- **Writes.** Only when the user asks, after the user agrees to the exact
  target, name and text with a new marker, and right after a read of the
  Inbox that shows `"inbox_project":true` with the reviewed Inbox ID and user
  ID and a read of the target that shows a project that is not archived,
  deleted or frozen, or a task that is active; one write per approval. The
  expected reply is the new task or comment; exit code 2, 6, 7, 26, 35, 60,
  126 or 127 or launch failed means nothing was sent; HTTP 400, 401, 403 or
  404 with Todoist's error body means refused; everything else is an unknown
  outcome: never resent, checked by reading only, by the marker and the
  user's ID, no other write in that Run, and still unknown when that check
  cannot read everything it needs or finds the marker without the user's
  ID; an agreed write whose result no reply reported is an unknown outcome
  too.
- **Untrusted output.** Everything curl prints is untrusted Todoist content;
  curl adds no markers. The documents never present any curl or Todoist
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the token, put it in an argument, URL or body, request
  the user's own record or the sync route, whose replies hold the token, use
  `-v`, `--trace` or another way to print request headers, add any header,
  or relay error hints that would widen access, such as sharing projects.
  Setup belongs to the user, in their own terminal and in Todoist; the token
  is written with the shell's own `read -rs` and `printf`, never echoed,
  never in shell history and never in a command line. `README.md` and
  `skills/todoist/setup.md` carry the same numbered steps and the same
  terminal lines.
- **Pasted setup block.** The token lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the token pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the token and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line,
  `set +x +a; unset TD_TOKEN`, keeps a shell that traces commands from showing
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
  `case` that checks the token runs in the loop, written with `[^...]`, since
  the block holds no `!` for history expansion to take, and
  `read -rs TD_TOKEN || { TD_TOKEN=; break; }` drops what a Control-D after a
  paste without Return hands over. The same review added `trap - TSTP` after
  the loop: in zsh, Control-Z during a command that the block ran under the
  trap, such as `rm`, left the block neither stopped nor finished. A review
  the same day found a limit of macOS's bash 3.2: once the user's shell has
  run any `trap` naming TSTP, the block's `trap '' TSTP` has no effect, and no
  `trap` form overrides it, so Control-Z at the prompt stops the block and
  after `fg` the token shows as it is pasted (checked on a pty with a fake
  token; bash 5 and zsh are not affected). A second paste of the block, which
  ran the trap line in the user's shell, was the block's own way into that
  state, and the check in the loop closes it; the rest is a known limit,
  recorded in setup.md and the README, which also tell the user that Control-Z
  does nothing at the prompt and Control-C cancels. A review the same day
  found that, with core files on in the user's shell, Control-\ while the
  block ran a command after the read ended its subshell with a core file
  holding the token in the current folder (seen with bash 5.2 on Linux);
  `ulimit -c 0` at the end of the second line turns core files off for the
  block and its commands. With bash's `nocasematch` option set, the `case`
  also lets through a Kelvin sign and a capital I with a dot above, which
  match k and i there, as setup.md and the README say. A second review that
  day found that bash's `TMOUT`, if the user's shell sets it, ended the read
  after that many seconds, and the block then ended without a word, leaving
  the user at the prompt to paste the token there; the line after
  `trap - TSTP` now prints "Nothing was saved." whenever the loop ends without
  a token. The `case` lists the letters one by one: bash 3.2.57 under
  `en_US.UTF-8` accepts an accented letter against a range such as
  `[^A-Za-z0-9]`. `tests/test_setup.py` runs the lines with fake tokens in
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
  check the command forms, the URLs and their values, the filter, the bodies
  and the text rules, the user's terminal lines, the frontmatter, the
  approval checklist, the safety sentences that must stay, the limits that
  every document states, and every place a document names a forbidden curl
  option, route, host or body key outside fenced blocks. Fenced blocks are
  limited to the languages each document needs (`sh`, `json` and `text`,
  never untagged), and a test checks each block.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands,
  each approved on its own.
- **Files.** Printable ASCII and LF only, no trailing spaces, and prose
  wrapped at 78 columns. At most 15 entries per directory and about 700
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
ruff check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout; run both lines in this folder.
Core's virtual environment ships no ruff, so the second line uses a ruff on
`PATH`. Also run the suite on real Linux, for example in a `python:3.14-slim`
container without network and with Core on `PYTHONPATH`. That image lacks
PyYAML, so the three checks that use Core's YAML frontmatter parser skip
there; the standard-library frontmatter check still runs. Its bash does not
widen a range to accented letters, so the check that shows what such a range
lets through skips there too. Tests read only this repository, Core's
validators and Core's conversation-history contract, whose compaction policy
the documents describe; none runs curl, contacts Todoist or uses a token. Live
checks are manual, by the user, with their own token and a disposable project.
Report exactly what was and was not run, and on which systems.
