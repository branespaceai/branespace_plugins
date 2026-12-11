# Command reference for this skill

Written against DuckDB 2.0.1 (its documentation at
<https://duckdb.org/docs/2.0/> and its source code at tag `v2.0.1`) and the
system's `/bin/ls`. This page lists every command the skill may run, in
full, and nothing else. Any other command is forbidden. Their output and
errors are taken from DuckDB's documentation, source code and tests at
2.0.1. The commands were also run with a real DuckDB 2.0.1 on macOS and
Linux on 2026-12-11, outside Branespace; "Exit codes and failures" says
which results that run produced.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument as the program.
- `arguments`: literal argv entries. No shell parses them, so spaces,
  quotes, `;`, `$` and `~` inside an argument are passed as they are, and a
  `~` is not the user's home folder.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR). Every path in the arguments is absolute and the commands write
  nothing, so the working directory does not change what a command does.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input.
Never add `NAME=value` arguments: `/usr/bin/env` would pass them to the
program as settings.

Limits per command: at most 128 arguments, 8,192 bytes per argument and
65,536 bytes for all arguments together; stdout and stderr are each cut
off at 786,432 bytes; 120 seconds. Each command also uses one unit of the
Run's computer allowance (16 unless the Profile sets another).

Placeholders: DUCKDB is the absolute path of the DuckDB program, from the
user. FOLDER and FILE are absolute paths the user named, or files directly
inside a folder the user named. TABLE_NAME, READER, N and QUERY are values
you fill in as described below. WORK_DIR is the plan's working directory.

## Rules for every command

| Argument | Rule |
| --- | --- |
| `DUCKDB` | The program's absolute path from the user, ending in `/duckdb`, with folder names of only ASCII letters, digits, `.`, `_` and `-`. A bare name is not on the sealed `PATH`. |
| `/bin/ls` | Exactly this path, then `-ln` and one to four paths the user named. |
| Every path | DUCKDB, FOLDER and FILE are absolute, with no `.` or `..` part, `//` or trailing `/`; FOLDER and FILE have no part that starts with `.`; no `'`, `"`, `\`, `*`, `?`, `[`, `]`, `{`, `}` or `://`; no two quotation marks of any kind with only spaces between them; and no control, invisible or bidirectional character. Never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`, `/run/media`, `/run/user`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, `/mnt`, `/proc`, `/sys` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders, which hold network shares, or which hold system files. |
| TABLE_NAME | A lower-case ASCII letter, then at most 31 lower-case ASCII letters, digits and `_`; different for each file in a command; not an SQL keyword. |
| READER | `read_csv`, `read_parquet` or `read_json`, matching the file. |
| N | A whole number from 1 to 1000000, without separators. |
| QUERY | DuckDB SQL over the loaded tables. Does not start with `.`; at most 8,000 bytes; no control character but a line break or tab; no invisible or bidirectional character; no quotation mark but `'` and `"`. |

## 1. Check the version

Once per conversation, before the first query, and again whenever the user
gives another DUCKDB:

```json
{"executable": "/usr/bin/env", "arguments": ["DUCKDB", "-no-init", "-version"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/duckdb", "-no-init", "-version"], "cwd": "WORK_DIR"}
```

Output: one line on stdout with the version, such as `v2.0.1`, the
release's code name in parentheses and a short commit hash (format from
`ShowVersionAndExit` in DuckDB's `tools/shell/shell_command_line_option.cpp`
at v2.0.1). `-no-init` matters even here: DuckDB handles `-version` only
after it has opened its database and run the user's `~/.duckdbrc`, and
`-no-init` skips that file.

Go on for 2.0.1 or a later 2.0 release. An older release cannot run the
"query" form safely: before 2.0 it does not know `-no-agent` and stops at
it, and this skill's safety settings were checked only against 2.0.1. For
2.1 or later, follow SKILL.md, Before the first command, item 4.

## 2. List a folder

When the user names a folder rather than files:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ln", "FOLDER"], "cwd": "WORK_DIR"}
```

A filled-in example:

```json
{"executable": "/usr/bin/env", "arguments": ["/bin/ls", "-ln", "/Users/alice/Data/exports"], "cwd": "WORK_DIR"}
```

Output: for a folder, a `total` line and one line per entry; for a file,
its own line. Each line starts with the kind of entry: `-` a regular file,
`d` a folder, `l` a link, which ends with `->` and the path it points to.
Then come the permissions, the number of links, the numeric user and group
IDs (from `-n`, so no account name is printed), the size in bytes, the date
and the name. Several paths are listed one after another, each folder under
a line with its path. Files whose names start with `.` are not shown.

A missing path is reported on stderr with `No such file or directory`, on
macOS as `ls: /Users/alice/Data/exports: No such file or directory` and
with GNU `ls` on Linux as
`/bin/ls: cannot access '/home/alice/exports': No such file or directory`;
`ls` then exits with 1 on macOS or 2 with GNU `ls`. The macOS line and
exit code were checked with macOS's `ls` outside Branespace on 2026-12-06,
and the GNU line and exit code with Debian 12's GNU `ls` on 2026-12-11.

## 3. Query

```json
{"executable": "/usr/bin/env", "arguments": ["DUCKDB", "-no-init", "-no-agent", "-bail", "-cmd", "SET temp_directory=''; SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;", "-cmd", ".maxrows 40", "-cmd", ".maxwidth 200", "-cmd", ".highlight off", "-cmd", "CREATE TABLE TABLE_NAME AS SELECT * FROM READER('FILE');", "-cmd", "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';", "-cmd", ".safe_mode", "-c", "QUERY"], "cwd": "WORK_DIR"}
```

The pair `"-cmd", "CREATE TABLE ..."` appears once per file, one to eight
times. A load may end in ` LIMIT N;` instead of `;`.

A filled-in example that describes one CSV file on macOS:

```json
{"executable": "/usr/bin/env", "arguments": ["/opt/homebrew/bin/duckdb", "-no-init", "-no-agent", "-bail", "-cmd", "SET temp_directory=''; SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;", "-cmd", ".maxrows 40", "-cmd", ".maxwidth 200", "-cmd", ".highlight off", "-cmd", "CREATE TABLE sales AS SELECT * FROM read_csv('/Users/alice/Data/sales-2025.csv');", "-cmd", "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';", "-cmd", ".safe_mode", "-c", "DESCRIBE sales; SELECT * FROM sales LIMIT 10"], "cwd": "WORK_DIR"}
```

A filled-in example that joins a Parquet file with the first 100,000 rows
of a newline-delimited JSON file on Linux:

```json
{"executable": "/usr/bin/env", "arguments": ["/home/alice/.duckdb/cli/latest/duckdb", "-no-init", "-no-agent", "-bail", "-cmd", "SET temp_directory=''; SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;", "-cmd", ".maxrows 40", "-cmd", ".maxwidth 200", "-cmd", ".highlight off", "-cmd", "CREATE TABLE orders AS SELECT * FROM read_parquet('/home/alice/exports/orders.parquet');", "-cmd", "CREATE TABLE customers AS SELECT * FROM read_json('/home/alice/exports/customers.ndjson') LIMIT 100000;", "-cmd", "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';", "-cmd", ".safe_mode", "-c", "SELECT c.country, count(*) AS orders FROM orders AS o JOIN customers AS c ON o.customer_id = c.id GROUP BY c.country ORDER BY orders DESC LIMIT 20"], "cwd": "WORK_DIR"}
```

### What each argument does

DuckDB's client runs `-cmd` and `-c` arguments one after another, in the
order given; the init file is the only thing that runs before them
(DuckDB's "Command Line Arguments" page). So the arguments below take
effect in this order, and QUERY runs last.

1. **DUCKDB, and no database file name.** The first argument that does
   not start with `-` would be opened, or created, as a database file;
   without one, DuckDB opens an in-memory database that ends with the
   command (`tools/shell/shell.cpp`, lines 3900-3911 and 3964-3966).
2. **`-no-init`** skips `~/.duckdbrc`, which would otherwise run first and
   could change any setting below (the arguments page).
3. **`-no-agent`** keeps DuckDB 2.0's ordinary table output and plain error
   text even when the environment suggests an AI coding agent, and turns
   off the hint DuckDB otherwise prints after a failed run
   (`shell.cpp`, lines 3618-3652 and 3689-3704).
4. **`-bail`** stops at the first error ("Stop after hitting an error",
   the arguments page). DuckDB 2.0.1 already stops when a `-cmd` or `-c`
   fails (`shell_command_line_option.cpp`, lines 278-293, and `shell.cpp`,
   lines 3999-4012): if a setting, a load or the lock fails, the command
   ends with exit code 1 and QUERY never runs.
5. **The settings.** `SET temp_directory=''` turns off temporary files
   (`src/main/settings/custom_settings.cpp`, lines 1681-1691), so DuckDB
   writes nothing to disk; a statement that needs more memory than allowed
   fails instead. It comes first because turning off external access later
   adds the temporary folder to the places DuckDB may write (same file,
   lines 690-693) and then refuses to change it.
   `SET autoinstall_known_extensions=false` and
   `SET autoload_known_extensions=false` stop DuckDB from downloading or
   loading an extension by itself when SQL uses a feature from one (the
   configuration reference). `SET memory_limit='4GB'` caps memory, and
   `SET max_execution_time=60000` stops each statement after 60 seconds
   with `Query exceeded maximum execution time` (the configuration
   reference, and DuckDB's test `test/sql/settings/max_execution_time.test`).
6. **`.maxrows 40`, `.maxwidth 200` and `.highlight off`** cap what a
   result prints: 40 rows and 200 characters per line (see "Output"
   below for `DESCRIBE` and long values). Without
   `.maxwidth`, DuckDB's width is unlimited when its output is not a
   terminal (`tools/shell/shell_renderer.cpp`, lines 1896-1905).
   `.highlight off` turns the client's colors off
   (`tools/shell/shell_metadata_command.cpp`, lines 655-658). Without
   it, the client colors a `DESCRIBE` result and its warnings even when
   its output is not a terminal: only `NO_COLOR` turns colors off at
   start (`tools/shell/shell_highlight.cpp`, lines 85-98; `shell.cpp`,
   lines 3871-3875), and `.highlight_results off` covers only ordinary
   results (`shell.cpp`, lines 330-335, used only by the result renderer
   at `tools/shell/shell_renderer.cpp`, line 1964). The run of 2026-12-11
   showed both on macOS and Linux.
7. **The loads.** Each `CREATE TABLE ... AS SELECT * FROM READER('FILE')`
   reads one file into a table in memory, while file access is still on.
   Only the file in the quotes is read: the path has no pattern
   characters, and DuckDB reads patterns only from `*`, `**`, `?` and
   `[...]` (DuckDB's "Reading Multiple Files" page).
8. **The lock.** `SET enable_external_access=false` makes DuckDB refuse
   files, attached databases and extension loading through its permission
   checks, and it cannot be turned on again while DuckDB runs
   (`custom_settings.cpp`, lines 668-678; DuckDB's "Securing DuckDB"
   page). `SET disabled_filesystems='LocalFileSystem'` then turns off the
   local file system itself, also for code that does not ask for
   permission, such as extension installation; it cannot be turned back on
   (`src/common/virtual_file_system.cpp`, lines 67-87 and 464-486;
   `src/main/database.cpp`, lines 490-495; DuckDB's test
   `test/sql/settings/test_disabled_file_systems.test`). External access
   goes first, because turning it off may add paths through the file
   system (`src/main/config.cpp`, lines 963-971).
9. **`.safe_mode`** switches the client to safe mode: it sets
   `lock_configuration`, after which no statement can change a setting
   other than `schema` and `search_path`, which only choose where table
   names are looked up (`shell.cpp`, lines 1775-1783; `config.cpp`, lines
   684-705), and it
   refuses the dot commands that open, read or write files or run
   programs: `.cd`, `.excel`, `.import`, `.log`, `.once`, `.open`,
   `.output`, `.pager`, `.read`, `.sh`, `.shell`, `.system` and `.web`.
   It also refuses `EXPLAIN (FORMAT WEB)`, SQL that would make the
   client write the plan to a web page in the temporary folder and open
   it with `open` or `xdg-open`, outside DuckDB's file system and so
   outside the lock (`tools/shell/shell_profiler_renderer.cpp`, lines
   192-222 and 282-290).
   It cannot be turned off again in the same session (DuckDB's "Safe
   Mode" page; DuckDB's test `tools/shell/tests/test_safe_mode.py`). It
   comes after the lock, because once the settings are locked the lock
   statements could not run.
10. **`-c QUERY`** runs QUERY and ends the command. A `-c` argument that
    starts with `.` is run as one dot command instead of SQL
    (`shell.cpp`, lines 493-509), which is why QUERY never starts with
    `.`; in safe mode such a dot command still cannot open, write or run
    anything.

### Output

On success, stdout holds one table per statement of QUERY that returns
rows, drawn with box characters: column names and types at the top, then
the rows. `DESCRIBE` prints a compact box instead: the table's name, then
each column's name and type; with more than 20 columns, and when the
width allows, it puts several columns on each line, in order from left
to right. `.maxrows` does not shorten it, so it lists every column
(`tools/shell/shell_render_table_metadata.cpp`, lines 12-45 and 461-505;
`shell.cpp`, lines 1118-1120). A result with
more than 40 rows shows only its first and last rows, and a result wider
than 200 characters leaves out columns in the middle; the footer then
gives the counts and how many are shown, and it can suggest `.last`,
which a new command cannot use (`tools/shell/shell_renderer.cpp`, lines
1917-1919). A value too long for its column is cut short with an
ellipsis, but when the result has 17 rows or fewer and leaves out no
columns, DuckDB first wraps the value onto more lines and cuts it only
where it still does not fit: each row can take up to 1 + 35 / rows lines
(rounded down), with a separator line between rows, so a table of long
values can run well past 40 lines (`src/common/box_renderer.cpp`, lines
427-445, 1627-1711 and 1960-1969).
A statement DuckDB deprecates can print a `WARNING:`
paragraph on stdout first (`tools/shell/shell_renderer.cpp`, lines
2234-2235). Settings, loads, the lock and `.safe_mode` print nothing when
they succeed; `CREATE TABLE` and other statements that return no rows
print nothing either (`shell.cpp`, lines 1014-1017). Errors go to stderr
as an error type followed by `Error:` and the message, such as
`Binder Error: ...`, and the command exits with 1; the client's own
refusals in safe mode are a plain line instead, such as
`.sh/.system cannot be used in -safe mode`. The run of 2026-12-11 showed
each of these on macOS and Linux.

The caps keep ordinary results short; they do not stop a query from
printing more. An error message, a long value wrapped over many lines,
a `DESCRIBE` of a table with many columns, or a statement whose output
is not a table can still carry any part of a
loaded table, up to Branespace's 786,432 bytes per stream.

## Exit codes and failures

These results come from DuckDB's source code, documentation and tests at
2.0.1. On 2026-12-11, outside Branespace, a real DuckDB 2.0.1 on macOS and
Linux produced the rows for exit code 0, `IO Error` with `No files found`,
`Permission Error`, `the configuration has been locked`, both
`-safe mode` rows, an extension's function (as a `Catalog Error`),
`Parser Error`, `Binder Error`, `Catalog Error` and
`Query exceeded maximum execution time`, and `env` produced the rows for
126 and 127. Not observed: `Cannot open file`, `Missing Extension Error`,
`Invalid Command Error`, the rows for an older DuckDB, for files DuckDB
cannot parse and for running out of memory, `Failed to execute query`,
and the results only Branespace reports.

| Result | Meaning | What to do |
| --- | --- | --- |
| 0 | QUERY ran; stdout holds its tables. | Report it (SKILL.md, One question, step 6), unless stderr has a message from a row below. |
| 1, stderr has `Unrecognized option` or `unknown option` | DuckDB is older than 2.0 and does not know `-no-agent`; nothing ran. | Stop; the user updates DuckDB (setup.md). |
| 1, stderr has `IO Error` with `No files found` or `Cannot open file` | A FILE does not exist or cannot be read; QUERY did not run. | Check the path with the user, or run "list" for its folder. |
| 1, stderr has `Invalid Input Error` and `CSV Error`, or `Conversion Error`, from a load | DuckDB could not parse a file with its detected settings; QUERY did not run. | Tell the user; this skill cannot pass reader options. |
| 1, stderr has `Out of Memory Error` | A load or QUERY needed more than 4 GB. | Load fewer rows with a LIMIT, or ask the user for a smaller file. Never follow the message's hint to set `temp_directory`. |
| 1, stderr has `Invalid Input Error` and `no temporary directory is specified` | A load or QUERY needed more than 4 GB, and DuckDB had nowhere to move data out of memory, because the settings turn off temporary files (`src/storage/standard_buffer_manager.cpp`, lines 517-532). | The same as for `Out of Memory Error`. Never follow the message's hint to set `temp_directory`: the settings argument is fixed, and the lock refuses it in QUERY. |
| 1, stderr has `Query exceeded maximum execution time` | One statement ran longer than 60 seconds. | Suggest a simpler query or a LIMIT. |
| 1, stderr has `Permission Error` | QUERY tried to read or write a file, attach a database, reach the network or load an extension, and the lock refused it. | Rewrite QUERY to use only the loaded tables. |
| 1, stderr has `the configuration has been locked` | QUERY tried to change a setting. | Rewrite QUERY without `SET` or `RESET`. |
| any, stderr has `(FORMAT WEB) cannot be used in -safe mode` | QUERY used `EXPLAIN (FORMAT WEB)`, which would write a web page and open a browser; safe mode refused it before writing anything, and no plan was printed. | Rewrite QUERY with plain `EXPLAIN`. |
| 1, stderr has `cannot be used in -safe mode` without `(FORMAT WEB)`, or `Invalid Command Error` | QUERY started with `.`. | Rewrite QUERY as SQL. |
| 1, stderr has `Missing Extension Error` or names an extension to install, such as a `Catalog Error` saying the function `exists in the sqlite_scanner extension` | QUERY used a function from an extension that is not built in. | Tell the user; this skill cannot load extensions. |
| 1, stderr has `Parser Error`, `Binder Error` or `Catalog Error` | QUERY has a mistake, such as a wrong column name. | Fix QUERY and run a new command. |
| any, stderr has a line that starts with `Failed to execute query` | `.safe_mode` could not set one of its settings, so the settings may not have been locked. | Stop, tell the user and run no further query. |
| 127, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `No such file or directory` | DUCKDB is not the program's path. | Ask the user for the output of `command -v duckdb` from their own terminal. |
| 126, stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with `Permission denied` | DUCKDB is not an executable file, for example a folder. | Ask the user for the output of `command -v duckdb` from their own terminal. |
| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`, so nothing ran. | Stop and tell the user; do not retry. |
| deadline exceeded | Branespace stopped the command after 120 seconds. | Never run it again by yourself; suggest fewer files, a LIMIT or a simpler query. |
| output limit exceeded | Output was cut off at 786,432 bytes. | Never use the partial output as complete; narrow the query. |
| outcome unknown, or no result | Branespace cannot tell how the command ended. | Never run it again by yourself; tell the user. |

Every command of this skill only reads, so none of these results leaves a
changed or partial file behind: DuckDB writes nothing, not even temporary
files, and `ls` only lists.
