# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to
set up the skill, or a command fails because DuckDB is missing, too old or
not where the user said, walk them through the relevant steps and let them
run the commands themselves. The plugin's README has the same steps with
their sources.

## 1. Install DuckDB

The skill needs DuckDB 2.0.1 or later. On 2026-12-06, 2.0.1 was the current
release and the one DuckDB's installation page offers by default.

- macOS, and Linux with Homebrew: `brew install duckdb`. Homebrew's
  `duckdb` formula was at 2.0.1, with ready-built packages for Apple
  Silicon Macs and for Linux on x86_64 and arm64; elsewhere Homebrew
  builds DuckDB from source.
- macOS and Linux, from DuckDB itself: DuckDB's installation page,
  <https://duckdb.org/docs/2.0/installation.html>, offers an archive with
  the `duckdb` program for each system, each listed with its SHA-256
  checksum, and an install script. A download is checked before use, as
  shown below.
- A Linux distribution's own package may be older than 2.0.1; step 2 shows
  the version.
- Core's computer resource runs on macOS, Linux and Windows, but on Windows
  a conversation may run only Windows PowerShell commands, each approved on
  its own, not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.

With Homebrew:

```sh
brew install duckdb
```

From DuckDB's archive on macOS (the universal archive runs on Apple Silicon
and Intel Macs):

```sh
mkdir -p ~/duckdb-2.0.1
cd ~/duckdb-2.0.1
curl --proto =https --proto-redir =https -L --fail -O https://install.duckdb.org/v2.0.1/duckdb-cli-osx-universal.tar.gz
shasum -a 256 duckdb-cli-osx-universal.tar.gz
tar -xzf duckdb-cli-osx-universal.tar.gz
```

On Linux, the same with `duckdb-cli-linux-amd64.tar.gz` on x86_64 or
`duckdb-cli-linux-arm64.tar.gz` on arm64, and `sha256sum` instead of
`shasum -a 256`. Compare all 64 characters of the checksum with the one
DuckDB's installation page lists for that archive; if they differ, delete
the archive and do not use it. The page and the archive come from the same
site, so the check finds a damaged or wrong download, not a changed site.

DuckDB's install script, `curl https://install.duckdb.org | bash`, is
DuckDB's own quick route: it downloads the current release into
`~/.duckdb/cli/` followed by the version, links the folder
`~/.duckdb/cli/latest` to that folder, and, if `~/.local/bin` exists and
holds no `duckdb` yet, also links `~/.local/bin/duckdb` to
`~/.duckdb/cli/latest/duckdb`. It runs a script from DuckDB's server
without a checksum; the archive above is the checked alternative.

## 2. Check the version

```sh
duckdb -no-init -version
```

With a downloaded archive, run `~/duckdb-2.0.1/duckdb -no-init -version`
instead. The line starts with the version, such as `v2.0.1`, followed by a
code name and a commit hash. The skill needs 2.0.1 or later: an older
DuckDB does not know the options the skill uses, or has not been checked.

## 3. Try it in the terminal

With `~/Data/sample.csv` replaced by a small CSV file the user made or
trusts:

```sh
duckdb -no-init -no-agent -bail -cmd "CREATE TABLE sample AS SELECT * FROM read_csv('$HOME/Data/sample.csv');" -c "DESCRIBE sample; SELECT * FROM sample LIMIT 5"
```

This prints the file's columns and its first five rows, and shows that
DuckDB reads the file.

## 4. Optional: see the lock refuse a write

The same file, loaded the way the skill loads it, then a query that tries
to write a new file:

```sh
duckdb -no-init -no-agent -bail -cmd "SET temp_directory=''; SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;" -cmd "CREATE TABLE sample AS SELECT * FROM read_csv('$HOME/Data/sample.csv');" -cmd "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';" -cmd ".safe_mode" -c "COPY sample TO '$HOME/duckdb-lock-test.csv'"
ls -l ~/duckdb-lock-test.csv
```

The first command should end with a `Permission Error`, and the second
should report that `duckdb-lock-test.csv` does not exist. If the file exists, the lock did not
work with this DuckDB: delete the file, do not use the skill with it, and
report it to the plugin's maintainers. The plugin's maintainers ran this
check with DuckDB 2.0.1 on macOS and Linux on 2026-12-11: DuckDB refused
with a `Permission Error`, and no file was written.

## 5. Tell the Agent the path

```sh
command -v duckdb
```

This prints the absolute path of DuckDB, such as `/opt/homebrew/bin/duckdb`
on a Mac with Homebrew, `/home/linuxbrew/.linuxbrew/bin/duckdb` on Linux
with Homebrew, or `/Users/alice/.duckdb/cli/latest/duckdb` or
`/Users/alice/.local/bin/duckdb` after DuckDB's install script. For a
downloaded archive, the path is the folder it was unpacked in followed by
`/duckdb`, such as `/Users/alice/duckdb-2.0.1/duckdb`. The user gives it
to the Agent, for example as:

```text
DuckDB: /opt/homebrew/bin/duckdb
```

and names each data file or folder by its absolute path. The skill never
looks a path up itself, and never loads a file from a hidden folder, one
whose name starts with a dot, such as `~/.config`. The Agent restates the paths in its replies, so
that later turns of a long conversation still have them, and asks for them
again when it no longer sees them.

The skill refuses DuckDB, a data file or a folder under `/tmp`, `/private`,
`/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`,
`/media`, `/run/media`, `/run/user`, `/run/lock`, `/run/shm`,
`/Users/Shared`, `/Library/Caches`, `/Library/AppStore`, `/mnt`, `/proc`,
`/sys` or a top-level folder whose name starts with a dot, such as
`/.vol`, which other accounts or removable disks can fill or which lead
into such folders, which hold network shares, or which hold system
files. A data file kept there, for example on an external disk under
`/Volumes` or a network share under `/Network`, is copied into a folder
in the home folder first.

## Updating

`brew upgrade duckdb` updates a Homebrew install; for an archive, download
the new release's archive into a new folder and check it as in step 1.
Run step 2 afterwards. A release after the 2.0 line may change the
settings this skill relies on; the Agent tells the user so and goes on
only when the user agrees.

## Removing

- Disable the plugin in the Branespace Plugins inventory.
- `brew uninstall duckdb`, or delete the archive's folder, or, after
  DuckDB's install script, the `~/.duckdb/cli` folder.
- The skill never wrote a file, so there is nothing else to remove.
