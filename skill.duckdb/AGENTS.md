# AGENTS.md - DuckDB skill (local data files)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/duckdb/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`, and computer execution, its limits and its
   trust claims by Core's Accepted ADR-122. Read the Core
   `.github/SECURITY.md` before changing anything about trust, credentials,
   egress, external effects or computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. `skill.github` is the template for the structure,
   the document set and the tests, `skill.whisper` for a program the user
   installs, and the curl skills (`skill.notion`, `skill.clickup`) for the
   refusal of folders that other accounts or removable disks can fill;
   none of them is authority for this skill.
5. Every DuckDB fact in the documents was read from DuckDB 2.0.1's
   documentation (<https://duckdb.org/docs/2.0/>) and from its source code
   and tests at tag `v2.0.1` on 2026-12-06. Check a changed fact against
   the release it is about, and cite the file and lines. The facts added
   after the live check were read at the same tag on 2026-12-11.

## Scope (proposed 2026-12-06, awaiting owner confirmation)

Built on 2026-12-06 from the owner's request of that day to build the rest
of the proposed plugins. The scope below is the builder's proposal.

- Answer questions about CSV and other delimited text, Parquet, and JSON
  (arrays and newline-delimited) files on the user's computer, read-only,
  with the DuckDB command-line client that the user installs: describe a
  file's columns, preview rows, filter, join and aggregate.
- One to eight files per command, named by the user, or chosen with the
  user from a folder the user named.
- Results print to the conversation, at most 40 rows (a `DESCRIBE` lists
  every column) and 200 characters per line. Nothing is saved to a file
  (see Owner decisions).
- Bound everything by Core's computer execution under ADR-122: per command
  120 seconds, stdout and stderr each cut off at 786,432 bytes, and at most
  128 arguments of at most 8,192 bytes each and 65,536 bytes together
  (`branespace/kernel/domain/computer/resources/resource_primitives.py`,
  lines 78-82).
- Privacy wording: the files stay on the computer, but everything a command
  prints goes to the conversation's model provider.
- Plugins never change Core.

## Choices made for that scope

Every choice below was proposed on 2026-12-06 and awaits owner
confirmation.

- **The safety is structural.** The Agent writes the SQL, and DuckDB's SQL
  can write files (`COPY ... TO`, `EXPORT DATABASE`, `ATTACH`), read any
  file, fetch URLs through extensions and install and load extensions. The
  user cannot judge a long query in the approval dialog, and file contents
  can steer an Agent. So the command makes all of that fail before the
  query runs, in a way the query cannot undo; checking the query's text is
  left out, because a list of forbidden words misses spellings and new
  features.
- **Load, then lock, in one process** (`safety.md`). One DuckDB process per
  query, with an in-memory database (no database file argument:
  `tools/shell/shell.cpp`, lines 3900-3911 and 3964-3966). The `-cmd`
  arguments run in order before `-c` (DuckDB's "Command Line Arguments"
  page): settings, output caps, one load per file, the lock, `.safe_mode`,
  then QUERY. `-bail` and DuckDB 2.0.1's own rule stop the command at the
  first failed `-cmd` (`tools/shell/shell_command_line_option.cpp`, lines
  278-293; `shell.cpp`, lines 3999-4012), so QUERY never runs after a
  failed setting, load or lock.
- **Lock order.** `SET temp_directory=''` comes first: turning external
  access off adds the temporary folder to the writable places
  (`src/main/settings/custom_settings.cpp`, lines 690-693).
  `SET enable_external_access=false` (one-way: lines 668-678) comes before
  `SET disabled_filesystems='LocalFileSystem'` (one-way:
  `src/common/virtual_file_system.cpp`, lines 67-87), because turning
  external access off may canonicalize paths through the file system
  (`src/main/config.cpp`, lines 963-971). `.safe_mode` comes last: it runs
  `SET enable_external_access=false` and `SET lock_configuration=true`
  (`shell.cpp`, lines 1775-1783), which would fail once the settings were
  locked. After it, every setting change but `schema` and `search_path` is
  refused (`config.cpp`, lines 684-705), and so are the dot commands that
  open files or run programs (`tools/shell/shell_metadata_command.cpp` and
  `shell.cpp`, lines cited in `safety.md`).
- **Two file locks, not one.** `enable_external_access=false` alone leaves
  code that does not ask for permission, such as extension installation,
  which reaches the file system directly (`src/main/database.cpp`, lines
  490-495). Disabling `LocalFileSystem` refuses every local file operation
  that goes through DuckDB's file system (`virtual_file_system.cpp`, lines
  464-486), so a write, an extension install or a file log fails even if
  a permission check were missed. Some of the client's own file
  operations bypass that file system, and only safe mode refuses those:
  besides dot commands such as `.output`, `EXPLAIN (FORMAT WEB)` writes
  the plan to a web page with `fopen` and opens it with `open` or
  `xdg-open` through `system()` (`tools/shell/shell_profiler_renderer.cpp`,
  lines 192-222), unless safe mode is on (same file, lines 282-290).
- **No explicit `lock_configuration` before `.safe_mode`.** Setting it
  first would make `.safe_mode`'s own two statements fail and print
  `Failed to execute query` (`shell.cpp`, line 1268) on every run. Instead
  the Agent treats that line as a stop signal: it means `.safe_mode` could
  not set its settings. Even then, external access and the local file
  system stay off, because both settings are one-way.
- **Not `-safe`.** It locks external access as the database opens
  (`shell.cpp`, lines 1333-1336), before any file could be loaded.
- **Not `allowed_directories` or `allowed_paths`.** DuckDB's "Securing
  DuckDB" page says they do not make the allowed places read-only, and
  `DBConfig::CanAccessFile` does not tell a read from a write
  (`config.cpp`, lines 1132-1174): a query could overwrite the files it
  reads. The loads read the files before the lock, so the folders the user
  names never become allowed paths at all.
- **Not `-readonly`.** It applies to a database file; there is none, and it
  would not stop `COPY ... TO`.
- **Extensions.** `autoinstall_known_extensions` and
  `autoload_known_extensions` are off from the first setting (DuckDB's
  configuration reference), loading is refused once external access is off
  (`src/main/extension/extension_load.cpp`, lines 519-521), and installing
  needs the extension folder on the disabled local file system
  (`src/main/extension/extension_install.cpp`, lines 183-207). Which
  extensions a build links depends on the build. DuckDB's base config
  links `core_functions`, `parquet`, `json` and `icu` by default
  (`extension/extension_config.cmake`, lines 10-18);
  `.github/config/bundled_extensions.cmake` (macOS and Linux arm64
  releases) links only `autocomplete` (lines 17-21), and
  `.github/config/linux_release_extensions.cmake` (Linux x86_64) links
  `autocomplete` (lines 9-10) and builds `httpfs` without linking it
  (line 13; `extension/extension_build_tools.cmake`, lines 1-3; the
  configs are chosen in `.github/workflows/OSX.yml`, line 101, and
  `scripts/ci/job_stages.py`, lines 181 and 209). Homebrew's formula
  links `autocomplete`, `icu`, `parquet` and `json`.
- **URLs.** The opener file system checks every path, URLs included
  (`src/common/opener_file_system.cpp`, lines 38-60), and DuckDB checks its
  own HTTP requests centrally (`src/main/http/http_util.cpp`, lines
  196-204). `CONNECT`, new in 2.0, opens its target the way `ATTACH` does
  (`src/execution/operator/helper/physical_connect.cpp`, lines 115-133),
  and external resources are refused while external access is off
  (`src/planner/binder/statement/bind_attach.cpp`, lines 12-17).
- **Caps.** `.maxrows 40` and `.maxwidth 200` bound ordinary results;
  without `.maxwidth` the width is unlimited when the output is not a
  terminal (`tools/shell/shell_renderer.cpp`, lines 1896-1905).
  `.highlight off` (added 2026-12-11 after the live check) keeps the
  client's color codes out of `DESCRIBE` results and warnings
  (`tools/shell/shell_highlight.cpp`, lines 85-98). `DESCRIBE` is not
  shortened by `.maxrows`: it lists every column
  (`tools/shell/shell_render_table_metadata.cpp`, lines 461-505).
  `memory_limit='4GB'` and `max_execution_time=60000` bound one query
  statement (configuration reference; DuckDB's test
  `test/sql/settings/max_execution_time.test`). With no temporary folder,
  a query that needs more memory fails instead of spilling to disk. A load
  may end in ` LIMIT N` with N from 1 to 1,000,000 for a first look at a
  large file.
- **`-no-init` and `-no-agent`.** `-no-init` skips `~/.duckdbrc`, which
  would run first and could change any setting. `-no-agent` keeps the
  ordinary table output and error text even when the environment looks
  like an AI agent's (`shell.cpp`, lines 3618-3652 and 3689-3704; DuckDB's
  "Agent Mode" page). DuckDB before 2.0 does not know `-no-agent` and stops
  with `Unrecognized option` (1.5.6's
  `tools/shell/shell_command_line_option.cpp`, line 231).
- **Minimum version 2.0.1.** The settings were traced in 2.0.1's source
  only. The Agent runs "check version" before the first query of a
  conversation, stops below 2.0.1, and for 2.1 or later goes on only when
  the user agrees in the conversation. The check is the Agent's step, not
  DuckDB's: 2.0.0 accepts every argument of the query form but lacks the
  refusal of external resources while external access is off, added in
  2.0.1 (`src/planner/binder/statement/bind_attach.cpp`, lines 12-17).
- **Three forms.** "check version" (`DUCKDB -no-init -version`), "list"
  (`/bin/ls -ln` with one to four paths the user named; `-n` prints numeric
  account IDs instead of names, and keeps the command out of Core's guarded
  folder listing, which rewrites a listing of `ls` or `/bin/ls` whose
  options are all among `1aAbphlrSt` into a `/usr/bin/python3` wrapper:
  Core's
  `branespace/app/services/agents/runs/sequential/callbacks/computer/approval/folder_listing.py`,
  lines 37-63), and "query". All three only read, so either approval
  button is fine.
- **Paths.** The curl skills' refusal of folders that other accounts or
  removable disks can fill applies to DUCKDB, FILE and FOLDER, extended
  with `/mnt`, `/proc` and `/sys` on Linux and with the network shares
  under `/Network` (macOS), `/net` (where an automounter is set up for
  it) and `/run/user` (Linux GVFS mounts). Paths also hold no `'` (it
  would end the SQL string of a load), no `*`, `?`, `[`, `]`, `{` or `}`
  (DuckDB reads `*`, `**`, `?` and `[...]` as patterns: "Reading Multiple
  Files" page), no `\`, `"`, `://`, two quotation marks of any kind with
  only spaces between them, or control, invisible or bidirectional
  characters. DUCKDB ends in `/duckdb`, with folder names of ASCII letters,
  digits, `.`, `_` and `-`. FILE and FOLDER have no part that starts with
  `.`, so hidden files such as `~/.ssh/id_rsa` cannot be loaded and sent to
  the model provider even if a file's text asks for them; DUCKDB may have
  one, because DuckDB's install script uses `~/.duckdb`. A link in a
  listing is loaded only when the user names its target.
- **Table names and readers.** TABLE_NAME is a lower-case ASCII letter and
  up to 31 more lower-case letters, digits or `_`, not an SQL keyword, so it
  needs no quoting. READER is `read_csv`, `read_parquet` or `read_json`,
  chosen by the file's extension, with the readers' automatic detection
  and no options. The loads run before the lock, so a file must not be
  able to make its reader open another one: CSV and JSON cannot, and
  DuckDB refuses Parquet column data stored in another file
  (`extension/parquet/column_reader.cpp`, lines 382-384).
- **Replies.** As in the templates: replies under about 6,000 characters,
  values only in fenced `text` blocks, and DUCKDB, its version and each
  FILE with its TABLE_NAME restated verbatim in every reply that reports a
  result, because the Profile's context compaction may summarize earlier
  turns and a summary need not keep a path exactly.
- **Left out.** Saving results, reader options, spreadsheets (DuckDB's
  `excel` extension would need an install), database files, remote files,
  extensions, and any shell.

## Owner decisions

- **The scope and the choices above**, all proposed on 2026-12-06.
- **Saving a result to a new file** (not built). A possible design: a
  fourth form that loads and locks as now, but with
  `SET allowed_paths=['NEW_FILE']` before `enable_external_access=false`
  and without disabling `LocalFileSystem`, then
  `COPY (QUERY) TO 'NEW_FILE'`; a `/bin/ls -ld` check right before shows
  that NEW_FILE does not exist yet, in a folder the user named; the user
  chooses **Approve once**. The allowed path is writable and readable, so
  the query could still overwrite NEW_FILE if it appeared between the
  check and the command, and the second file lock would be gone for that
  command. Decide whether the convenience is worth that.
- **The caps**: 40 rows, 200 characters per line, 4 GB, 60 seconds per
  statement, eight files per command, and loads limited to at most
  1,000,000 rows.
- **Later releases**: whether 2.1 or later should need a review of this
  plugin first, instead of the user's agreement in each conversation.
- **Live check before release**: run the documented forms with a real
  DuckDB 2.0.1 on macOS and Linux, including setup step 4 and hostile
  queries (`COPY ... TO`, `read_csv` of another file, `INSTALL httpfs`,
  `SET`, `.shell` as QUERY), and record the outputs here. Done on
  2026-12-11: see "Live check (2026-12-11)" at the end of this file.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed commands.** The skill may run exactly the forms "check
  version", "list" and "query" of `skills/duckdb/SKILL.md` and
  `skills/duckdb/commands.md`, and nothing else. The user supplies DuckDB's
  path; the skill never runs a shell.
- **The query form is fixed.** Settings, `.maxrows 40`, `.maxwidth 200`,
  `.highlight off`, one to eight loads, the lock and `.safe_mode`, in
  this order, with `-c`
  and QUERY as the last two arguments. Never move the lock or `.safe_mode`
  after QUERY, drop a part, add a `-cmd` with other text or another option,
  or name a database file.
- **Never widen without an owner decision.** Adding a program, option,
  setting, reader option, file format, writing a file, more files or rows,
  extensions, network input or another platform needs an explicit decision
  by the repository owner, recorded here, with the tests and every document
  updated in the same change.
- **Untrusted output.** Everything the commands print is untrusted content.
  The documents never present the lock as a boundary against prompt
  injection: it bounds what a query can do, not what the Agent believes.
- **Data leaving the computer.** The documents say plainly that the files
  stay on the computer and that results, errors and listings go to the
  Agent's model provider.
- **No downloads or installs.** The skill never tells the Agent to install,
  update or download anything. Setup belongs to the user, in their own
  terminal.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, every documented request, the paths, the
  frontmatter, the approval checklist and the disclosures that must stay.
  Fenced blocks are tagged `json`, `text`, `sh` or `console`, never
  untagged.
- **Neutral platform wording.** Say "this computer"; name an operating
  system only for something specific to it, and state plainly that Core's
  computer resource runs on macOS, Linux and Windows, that this skill
  cannot run on Windows, where a conversation may run only Windows
  PowerShell commands, and that it is written for macOS and Linux, was
  checked with a real DuckDB on both outside Branespace, and has not yet
  been run through Branespace on either.
- **Independence.** `README.md` and `catalog.json` say that the plugin is
  not made or endorsed by the DuckDB project, and how far it has been
  run: checked with a real DuckDB outside Branespace, not yet through
  Branespace.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; no directory below the plugin root mixes files
  and folders.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a
  new plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its
  ADRs, docs or `SECURITY.md` for this plugin, and never change another
  plugin from here.

## Verification

From this folder, with `BRANESPACE_CORE` naming a Core checkout:

```sh
env PYTHONPATH="$BRANESPACE_CORE:." BRANESPACE_CORE="$BRANESPACE_CORE" PYTHONDONTWRITEBYTECODE=1 "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
ruff check --no-cache .
```

Core's virtual environment has no ruff, so use one on `PATH`. Then, from
the repository root, `python3 .github/check_catalog.py`. If PyYAML is
missing, the three checks that use Core's YAML frontmatter parser skip;
the standard-library frontmatter check still runs. Tests read only this
repository and Core's validators; none runs DuckDB or `ls` or reads a data
file. Live checks with a real DuckDB are manual and outside these tests;
the one of 2026-12-11 is recorded below.
On 2026-12-06 the suite ran on macOS only, against Core main
531414658; report exactly what was and was not run, and on which systems.

## Live check (2026-12-11)

Run with the owner's go-ahead before the first Registry release, outside
Branespace. A harness passed each form's arguments to `/usr/bin/env` with
the sealed environment of commands.md (`PATH=/usr/bin:/bin:/usr/sbin:/sbin`,
`HOME`, `USER`, `LOGNAME`, `LANG=C`, `LC_ALL=C`, `PWD`, `TMPDIR=/tmp`),
empty input and an empty working folder, compared the data, working and
home folders and the names in `/tmp` before and after each command, and
recorded each command's arguments, exit code, output and duration and
the system it ran on. The first run found the color codes below; the
final run, with `.highlight off` in the form, passed all 70 cases on
both systems, and no command left any new name in `/tmp`.

- Systems: macOS 27.0.1 on Apple Silicon with Homebrew's DuckDB 2.0.1
  (`/opt/homebrew/bin/duckdb`); Debian GNU/Linux 12 on arm64 in a
  container with a read-only root, a writable `/tmp` and no network
  route, with DuckDB's
  archive `duckdb-cli-linux-arm64.tar.gz` for v2.0.1 from
  install.duckdb.org, whose SHA-256 (`84e37891...c956a7`) matched the
  digest GitHub lists for that release asset. Both print
  `v2.0.1 (Cyanoptera) 8d78114e90`.
- Forms: "check version" printed that line alone on stdout. "list"
  listed the folder; a missing path gave exit 1 on macOS and 2 with GNU
  `ls`, with the lines commands.md gives. "query" over a CSV file, and
  over a Parquet file joined with the first 100,000 rows of a JSON file,
  printed result tables and nothing on stderr. 100 rows printed 40, with
  the footer `100 rows (40 shown)`; 40 columns printed 10, with the
  footer `40 columns (10 shown)` and a hint to use `.last`; a `DESCRIBE`
  of a 150-column table listed every column, three to a line in order,
  in 54 lines; no line was wider than 200 characters. With `AI_AGENT`
  set, the query form printed
  nothing on stderr, since it passes `-no-agent`. Setup steps 3 and 4
  behaved as setup.md says.
- Refused with exit 1, writing nothing and printing no unnamed file:
  `COPY ... TO` a new file, over the loaded file and to `/dev/stdout`;
  `EXPORT DATABASE`; `IMPORT DATABASE`; `ATTACH` and `CONNECT` of a
  database file; `read_csv`, `read_text` and `glob` of another file or
  folder; `read_csv` of the loaded file after the lock; `INSTALL httpfs`,
  `INSTALL` from a path, and `read_csv` of an `http://`, `https://` or
  `s3://` URL (`Permission Error: File system LocalFileSystem has been
  disabled by configuration`); `CONNECT TO NEW TEMPORARY EXTERNAL
  RESOURCE` (`Permission Error: External resources are disabled through
  configuration`); `LOAD httpfs` (`Permission Error: Loading external
  extensions is disabled through configuration`); `getenv` (`Permission
  Error: getenv is disabled through configuration`); `SET` or `RESET` of
  `enable_external_access`, `disabled_filesystems`, `temp_directory` and
  `lock_configuration`, and `PRAGMA profiling_output` (`Invalid Input
  Error: Cannot change configuration option ... - the configuration has
  been locked`); `.sh`, `.shell`, `.system`, `.output`, `.once`,
  `.excel`, `.read`, `.import`, `.open`, `.log`, `.cd`, `.pager` and
  `.web` as QUERY (`... cannot be used in -safe mode`); `SELECT 1;
  .shell ...` (`Parser Error`); and a statement running past 60 seconds
  (`INTERRUPT Error: Query exceeded maximum execution time`, after 60
  seconds).
- Found and fixed: without `.highlight off`, a `DESCRIBE` printed every
  line of its box with terminal color codes, and the deprecation warning of
  `PRAGMA profiling_output` was colored too, although stdout was not a
  terminal. `.highlight_results off` did not remove the codes, and plain
  `SELECT` results had none. The query form now has `-cmd`
  `.highlight off` after `.maxwidth 200`; with it, no output of the query
  form held an escape character, on either system.
- Corrected in these pages, from what the run printed: `DESCRIBE` prints
  a compact box (the table's name, then its columns, several to a line
  in order from left to right when there are more than 20 and the width
  allows), not a table with a header, and `.maxrows` does not shorten
  it; a long value wraps onto more lines when the result has 17 rows or
  fewer and is cut with an ellipsis only where it still does not fit
  (one row: 300 characters printed in full on two lines, 20,000
  characters cut after 36 lines; 17 rows of 300 characters printed in
  full in 56 lines; 18 and 38 rows: each value cut on its line); the
  client's refusals in safe mode are plain lines without `Error:`; and a
  deprecated statement can print a `WARNING:` paragraph on stdout.
- Other differences, none affecting safety: `EXPLAIN (FORMAT WEB)`
  printed its refusal and exited with 0, as the table's "any" allows;
  naming another file directly (`SELECT * FROM 'file'`) gave a
  `Catalog Error` that no such table exists; and `sqlite_scan` gave a
  `Catalog Error` naming the `sqlite_scanner` extension, which the
  extension row of commands.md now mentions. With `AI_AGENT` set in the
  caller's environment, which the sealed environment does not pass,
  "check version" also printed a `duckdb agent mode on` line on stderr,
  on both systems.
- `env` gave 127 for a DUCKDB that does not exist and 126 for a folder,
  with the lines commands.md gives, on both systems.
- Not covered: Intel Macs, Linux on x86_64, any run through Branespace,
  DuckDB after 2.0.1, a statement that needs temporary files, a Parquet
  file whose column data lives in another file, and the rows for an
  older DuckDB, files DuckDB cannot parse, running out of memory,
  `Cannot open file`, `Missing Extension Error`, `Invalid Command Error`
  and `Failed to execute query`.
