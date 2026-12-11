# AGENTS.md - Zotero skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/zotero/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skills `skill.trello`, `skill.deepl`
   and `skill.activecampaign` are the patterns for the `-K` key file, the
   setup lines and the tests, and `skill.obsidian` for local data; none of
   them is authority.

## Owner decisions (2026-12-06)

- The owner asked for this skill in the 2026-12-06 batch: search and cite
  the user's Zotero library, find items, read their metadata, list
  collections, and produce citations or bibliographies in a style the user
  names, through the Zotero desktop app's local API, the Zotero Web API with
  the user's own key in a curl `-K` file, or both; writes only if justified.
  Version 0.1.0. Nothing has run against the Zotero app or the live Web
  API: no Zotero library, account or key was used to build it.
- Routes, decided by the builder with the evidence below: both, as separate
  prefixes, and the user names in the setup message which ones they set up.
  With both, the local route comes first, and the skill tells the Agent
  never to switch routes by itself, since the other route sends the request
  somewhere else.
  - The local route keeps everything on the computer and needs no key, but the
    setting that turns it on lets every program on the computer read the
    library without a password (Zotero's local API documentation), and any
    program can listen on the port while Zotero is not running, or keep it
    if it took the port first. Its prefix
    therefore has no `-K`, uses only `http` to `127.0.0.1:23119`, and the
    skill tells the Agent to treat every reply as untrusted. The forms name
    `127.0.0.1`, not `localhost`: every Zotero release from 7.0.0 to 10.0.10
    listens on the IPv4 loopback address only (7.0.0 to 7.0.15 `server.js`
    calls `serv.init(port, !bindAllAddr, -1)` and is started without
    `bindAllAddr`; 7.0.16 and newer call Firefox's
    `HttpServer.start(port)`, which opens `new ServerSocket(port, true)` for
    `localhost`, and `nsServerSocket::InitSpecialConnection` binds
    `PR_IpAddrLoopback` with `PR_AF_INET`), so `localhost`, which can lead to
    `[::1]`, could reach another program. Zotero's Host check accepts
    `127.0.0.1` (`server.js`, line 321 at 10.0.10).
  - The web route reads only what the user syncs, sends each request with
    the key to Zotero's servers, where it is logged with the IP address for
    up to a year (Privacy Policy), and needs a key the user creates. The key
    is sent only as the `Zotero-API-Key` header from a `-K` file, the form
    the documentation recommends; never as `key=`, which would show in the
    approval dialog.
- Scope of 0.1.0: nine read forms per route, GROUPS, SEARCH, ITEM,
  COLLECTIONS, SUBCOLLECTIONS, COLLECTION_ITEMS, CITE, BIB and EXPORT.
  - Every URL names `v=3` and its `format`, and every list its `limit`: the
    local API returns every match without one (its documentation). Items
    come 25 at a time, collections and groups 100 at a time; START steps by
    the page size, up to 9,975 or 9,900.
  - SEARCH and COLLECTION_ITEMS read `items/top` with `itemType=-note`, so
    that standalone notes, the user's own writing, stay out of lists; the
    documentation gives `itemType=-attachment` as the NOT form, and the
    local API's `buildSearchFromSearchSyntax` (8.0 and newer) and
    `evaluateSearchSyntax` (7.0) both read a leading `-` as NOT.
  - CITE uses `format=json&include=citation`, which leaves `data` out;
    BIB uses `format=bib`; both take up to 25 keys (the documentation allows
    50 for `itemKey` and 150 for `format=bib`), a style ID and a locale.
  - EXPORT offers `bibtex`, `biblatex`, `ris` and `csljson`. Zotero's BibTeX
    and RIS translators set `exportNotes` to true (translators repository,
    `BibTeX.js` and `RIS.js`), so the skill tells the Agent to say so first.
    On the local route, `items?itemKey=` also hands the items' child notes,
    attachments and annotations to the translator (`server_localAPI.js` at
    10.0.10, `search.setScope(scope, true)`, line 1129), so CSL JSON can
    carry each note's first line as a `title` and BibTeX and BibLaTeX the
    attachments' local paths in `file`; the skill tells the Agent to say so
    before any local export.
  - Keys are 8 characters of `23456789ABCDEFGHIJKLMNPQRSTUVWXYZ`, the class
    in the server's `Zotero_ID::isValidKey`.
  - QUERY is percent-encoded with only `A-Z`, `a-z`, `0-9`, `-`, `.`, `_`
    and `~` left as they are, so no `&`, `#`, `+`, `[` or `{` reaches the
    URL unencoded, and the search words stay one parameter.
  - STYLE is a repository ID of lower-case letters, digits and single `-`.
    From Zotero 8 the local API resolves the style against
    `https://www.zotero.org/styles/` with `new URL()`, so a full address
    would make Zotero fetch from any host; a plain ID cannot.
- No route of `/keys/`: the server's `KeysController.php` answers
  `/keys/current` with `toJSON()`, which sets `$json['key']` to the key
  (`Key.inc.php`), so the reply would carry the key to the model provider.
  The user ID comes from the user's setup message instead. The setup check
  runs `/keys/current` in the user's own terminal through
  `sed '/"key"/d'`: the server indents its JSON (`formatJSON` uses
  `JSON_PRETTY_PRINT`), so the key sits on a line of its own, and a reply on
  one line would print nothing.
- No writes. The purpose is search and cite. Writes would need methods,
  bodies and headers (`If-Unmodified-Since-Version`, `Zotero-Write-Token`)
  that no form carries, a web key with write access, which can also delete,
  or Zotero 10's local write keys, which are unscoped. The brief's
  "read-only" local API is out of date: Zotero 10.0 (August 17, 2026) added
  local writes behind a dialog; this skill forbids `/api/local/authorize`.
- The local route's style install: when CITE or BIB names a style that is
  not installed, Zotero 7.0 to 10.0.10 download it from zotero.org and
  install it silently (`Zotero.Styles.install(..., true)`, with
  `replace: false` only in 10.0.10; `style.js` replaces a style with the same
  ID, file name or title otherwise). No local endpoint lists styles, and
  Zotero's Cite settings list titles, not IDs (an edited copy can keep a
  title under another ID), so the skill tells the Agent to say what Zotero
  may do and to go on only with the user's agreement, before the first CITE
  or BIB with each style on the local route.
- The web key: 24 ASCII letters and digits (`Zotero_Keys::generate()` uses
  `randomString(24, 'mixed')`), so the setup's `case` line lists those
  characters one by one and the length line requires exactly 24.

## Review fixes (2026-12-09)

An adversarial review of 0.1.0 before its first release found no blocker.
These changes followed, each checked against Zotero's source at the cited
tags:

- Only 10.0.10 passes `replace: false` to the style install (10.0.9 does
  not), and the Cite settings list titles, not IDs, so the Agent now says
  what Zotero may do before the first CITE or BIB with each style on the
  local route, instead of asking whether Zotero lists the style.
- Local exports carry child items (above). HTTP 429 names no fixed wait:
  `Retry-After` and `Backoff` are headers, which curl does not print here.
  Zotero 7.0 installs a missing style without catching errors (7.0.32
  `server_localAPI.js`, line 871), so an unknown style may end in HTTP 500.
- The server switch is at 7.0.16 (7.0.15 `server.js`, line 65, still calls
  `serv.init`), and the Host names Zotero accepts differ between releases.
- `tests/test_skill_rules.py` ties SKILL.md's value and path rules to
  `tests/support.py` and `tests/policy.py`, and the tests of public copy pin
  short facts instead of sentences.

## Pasted setup block (2026-12-10)

The key block's second line is now
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, right after
`set +x +a; unset ZOTERO_KEY ZOTERO_FILE`; its last part came from a later
review, below. It acts in the block only. Measured on a pseudo-terminal with
fake keys, first on `skill.deepl`'s block of the same shape and then by this
plugin's tests without the line:

- Control-Z at the hidden prompt stopped the subshell. After `fg` it went on
  waiting in `read -rs`, but with the terminal's echo back on, so a key pasted
  then showed on the screen (and was saved). Seen in macOS's bash 3.2.57, zsh
  5.9 with and without bracketed paste, and bash 5.2.15 on Linux. With
  `trap '' TSTP`, Control-Z does nothing there.
- zsh with `POSIX_JOBS`, which `emulate sh` also sets, leaves job control on
  in the subshell: the block showed its prompt and ended at once with its
  report that nothing was saved, because `read` failed, so a key pasted after
  it would go to the shell. `trap '' TSTP` alone is refused there with "can't
  trap SIGTSTP in interactive shells". `set +m` comes first and turns job
  control off in the block.
- bash 5.2 with `set -T` or `extdebug` and a DEBUG trap, as bash-preexec can
  set them: the inherited trap handed the terminal back to the user's shell
  after the block's second outside command (`mkdir`, then `chmod`). The block
  still showed its prompt but stopped in `read -rs` (`jobs` showed "Stopped
  (tty output)"), so a key pasted then would go to the shell: on the screen
  and into the history. The block runs both commands before its `read`, so
  `trap - DEBUG`, which drops the trap that the block inherited, is needed
  here and not only a safeguard. macOS's bash 3.2 was not affected; the review
  of this change found bash 5.1 affected as well and bash 5.3.9 not.
- On any bash, `trap - DEBUG` also keeps an inherited DEBUG trap from seeing
  the key: after the save line's `printf`, `$_` holds the key until the next
  command, and a trap passed on with `set -T` that prints `$_` showed it in
  bash 3.2.57 without that part of the line.

A review of the change found three more problems, fixed the same day and
measured the same way:

- In zsh, with or without `POSIX_JOBS`, Control-Z during an outside command
  after the read (`rm`, `chmod`) stopped that command, which zsh starts with
  Control-Z at its default, while the block itself still ignored Control-Z:
  the block then spun, waiting for the stopped command, with no "suspended",
  until Control-C. In bash the command ignored Control-Z as the block did.
  `trap - TSTP`, on its own line right after the loop, gives Control-Z back
  once the key is read: with a stand-in `chmod` that waits 2 seconds,
  Control-Z then stopped the block ("suspended" in zsh, "Stopped" in bash),
  and `fg` resumed it and saved the key.
- With Control-Z silent at the prompt, `fg` and Return, typed out of habit,
  were read as the key: this block refused them with its report that nothing
  was saved and ended, so the key pasted next went to the shell: on the screen
  and into the history. The format check now runs in the loop: a line that
  cannot be a Zotero key (24 ASCII letters and digits) is cleared, and the
  loop asks again.
- Pasting the block a second time at the prompt (the clipboard usually still
  holds it) gave `read` its `(` line, and its other lines then ran in the
  user's own shell: they turned `xtrace` and `allexport` off, unset the names,
  turned job control off, made the shell ignore Control-Z, dropped its DEBUG
  trap and set umask 077, and the loop took the next pasted line as the key,
  so the key pasted after that went to the shell. With the check in the loop,
  each line of a second paste is refused at the prompt, and none of them runs
  in the shell.

Reviews of the same block in other plugins found more, checked here the same
day with fake keys:

- With core files on in the user's shell (`ulimit -c unlimited`),
  Control-\ after the read, while an outside command ran or at the prompt
  again after a refused value, ended the block with a core file, in the
  current folder where the kernel's `core_pattern` is `core` (macOS writes
  core files to `/cores` instead, per `kern.corefile`). In bash 5.2.15 in a
  Linux container whose `core_pattern` is `core`, with Control-\ while a
  stand-in `rm` waited, the block's core file (806,912 bytes) held the fake
  key. `ulimit -c 0`, at the end of the second line, turns core files off for
  the block and the commands it runs; with it, no core file was written. A
  test turns core files on and has a `sh` dump core in a new folder first, as
  a positive control; it then pastes the block there, presses Control-\ while
  that stand-in waits and checks that the control's core file is there, that
  "core dumped" does not show and that no file holds the key. Without
  `ulimit -c 0` it fails on "core dumped". The stand-in runs with core files
  off for itself: it gets Control-\ too, and its own `core`, written at the
  same moment, could make the block's dump fail, so that the test passed
  without `ulimit -c 0` in 3 of 12 runs before that change. The test runs only
  where a core file lands as `core` in the current folder, so it skips on
  macOS.
- bash's `TMOUT`, which hardened servers often set read-only, also ends `read`
  after as many seconds. The loop then ends with no key, and the block's last
  line already says so ("Zotero key file: none; nothing was saved"); a test
  sets `readonly TMOUT=5`, pastes no key and checks for that line. A key
  pasted after that goes to the shell (see the known limits).
- An arrow key pressed at the hidden prompt puts an escape sequence such as
  ESC [ D into the line. The check lists the characters it allows, so it
  refuses that; a test value has the Left arrow's sequence.
- Under bash's `nocasematch` option in a UTF-8 locale, the `case` line lets
  through U+212A, the Kelvin sign, and U+0130, a capital I with a dot above,
  which bash folds onto k and i; every character from U+0080 to U+2FFFF was
  tried in the key's last place in bash 3.2.57 (en_US.UTF-8) and 5.2.15
  (C.UTF-8), and only those two passed in the locales tried. Other locales,
  such as Turkish ones, where i and I have other case pairs, were not tried.
  zsh has no such option. The block is unchanged: no Zotero key holds either
  character, and neither breaks the file's line. The setup pages say so, and
  it is a known limit below.

A second review of the block found more the same day, fixed then and checked
with fake keys:

- With `set -u` in the user's shell (zsh's `NO_UNSET`), a loop that ended
  without a key (Control-D, `TMOUT` or the end of the input) left
  `ZOTERO_FILE` unset, so the save line stopped the block before its report,
  with "ZOTERO_FILE: unbound variable" in bash and "ZOTERO_FILE: parameter not
  set" in zsh, and a shell with `set -e` as well exited with it. The line
  before the loop is now `ZOTERO_KEY= ZOTERO_FILE=`, which starts both names
  empty. The end-of-input test also runs each shell with `set -u`, and with
  `set -e` and `set -u`, and checks for the report, status 0 and nothing on
  standard error; with the old line it fails there.
- A key pasted at the block's prompt but not yet entered when `TMOUT` ends
  `read` stays in the terminal's input: it comes up on the shell's command
  line, shown there, and Return runs it as a command and puts it in the
  history (seen with `readonly TMOUT=8` in bash 3.2.57 and 5.2.15). Control-U,
  without Return, erased it, and it stayed out of the history. The setup pages
  now say so. The block sets no timeout of its own on `read`: overriding an
  administrator's `TMOUT` is not its to do.
- Without `trap - DEBUG`, only the line's pin failed on macOS; the DEBUG-trap
  pastes failed only where bash 5.1 or 5.2 runs. The paste variant with
  `set -T` now has its DEBUG trap append `$_` to a file in the temporary home,
  and the pastes that save the key check that no file but the key file holds
  it, and that the trap ran in the block until `trap - DEBUG`: without that
  part of the line, the trap's file held the key in macOS's bash 3.2.57 as
  well. The variant with `extdebug` keeps a trap that only runs `:`.
- Without `ulimit -c 0`, only the line's pin failed on macOS, where the
  Control-\ test skips. The stand-ins of the `xtrace` test now record the
  core-file limit they inherit from a shell that ran `ulimit -c unlimited`,
  and the test requires 0, on every system where that shell may turn core
  files on, macOS and the container included.
- A test keeps each copy of the block at most 1,024 bytes with its last line
  break (it is 880): macOS's bash 3.2 has no bracketed paste, and on a busy
  Mac it at times garbled a pasted block past its 1,024th byte. In this batch
  `skill.activecampaign`'s block, padded, arrived garbled in 3 of 36 pastes at
  1,064 bytes and in 15 of 36 at 1,200, never at 760 to 1,040 bytes (0 of 96),
  as `skill.trello`'s tests record.

A review of the same block in another plugin found more the same day, fixed
then and checked with fake keys:

- A user's `rm` alias or function, such as one that moves files to a trash
  folder, ran in place of `rm` on the save line and could keep the old key
  file in that folder. The save line now runs `command rm -f`, which skips
  aliases and functions in bash and zsh and runs the `rm` program. The
  `xtrace` test's shell defines an `rm` function, and in a second run an `rm`
  alias, each recording its calls: with the old line each recorded one, in
  bash 3.2.57 and 5.2.15 and in zsh 5.9, and with `command` neither does, and
  the stand-in `rm` on `PATH` runs instead. That test now runs the lines from
  a script file: zsh parses all of a command given to it as an argument before
  it runs any of it, so an alias defined there never reached the block. The
  line that deletes the key file when access is removed keeps plain `rm -f`:
  it runs after the key is deleted on zotero.org's key page, so a trash folder
  would keep only a dead key.
- The block is for bash or zsh: in ksh93 (macOS's `/bin/ksh`, 93u+
  2012-08-01), `read -s` saved the line it read, a fake key, to the history
  file. The setup pages now say so and tell the user of another shell to start
  bash or zsh first.
- The Control-D and `TMOUT` pastes now count the not-saved report as printed
  after the block's last question, where the echoed block, which holds the
  report's words too, is already past. Their earlier checks of the whole line
  could not pass on the echo either, which has `%s` where the report has the
  file's name or its "none" text; with a no-op line that holds the whole
  report added to the block and a report cut short, the new checks fail, and
  so did the earlier ones, which also required the terminal's line end right
  after the words, where the no-op line has its closing quote.

A review on 2026-12-11 found more, fixed then and checked with fake keys:

- After `TMOUT` ended `read` with a key pasted but not entered, Control-U,
  which the setup pages advised (above), cleared the command line but kept the
  key in readline's kill ring: Control-Y brought it back at the next prompt,
  after another command had run, in bash 3.2.57 and 5.2.15. Control-C dropped
  it, and Control-Y then brought nothing back; in neither case did the key
  reach the history. The setup pages now say to press Control-C, not Return,
  and why not Control-U; the record above is left as it was. Only a key pasted
  without Return is left there: after a refused value pasted with Return, the
  block asked again, and `TMOUT` then left nothing on the command line.
- In ksh93 (macOS's `/bin/ksh`, 93u+ 2012-08-01), `read -s` does not hide the
  key: pasted into an interactive ksh93 on a pseudo-terminal, the block asked
  with the terminal's echo on, and the fake key showed as it was pasted, as
  well as going to the history file. The setup pages now say both.
- The `xtrace` test's check that the stand-ins inherit no core files passed
  without testing anything under a hard core-file limit of 0, as with
  `* hard core 0` in limits.conf or in a container started with that limit:
  bash refuses `ulimit -c unlimited` under any hard limit that is not
  unlimited, and zsh stops at the hard limit, so the stand-ins inherited 0
  with or without `ulimit -c 0`. The check now runs only where the hard limit
  is unlimited, as on macOS and in the container, and first requires the
  shell's own `ulimit -c` to be `unlimited`; elsewhere it reports a skip, and
  the test's other checks still run. The bullet above on `ulimit -c 0` now
  states that condition. Without `ulimit -c 0` the test still fails on macOS
  and in the container; under a hard core-file limit of 0 it reports the skip,
  with that part of the line and without it.
- The second-paste test checked the key file but not the other files; it now
  also checks that no other file holds the key, as the other pastes that save
  it do. With the block changed to also write the key to a file in the home
  folder, the old test passed and the new one fails.
- The comment at the list of shells said that without `set +m` the block shows
  its prompt and ends in zsh with `POSIX_JOBS`. That is what happens without
  the whole second line, as the setup pages say; without `set +m` alone, zsh
  5.9 refuses `trap '' TSTP` ("can't trap SIGTSTP in interactive shells"), and
  the block ends before its first prompt, with no report. The comment now says
  so.

`read -rs ZOTERO_KEY || { ZOTERO_KEY=; break; }` keeps Control-D saving
nothing: before, a key pasted without Return and ended with Control-D was
saved, in zsh at the first Control-D and in bash at the second (the first only
ends the pasted line). Control-D at the prompt, with or without a pasted key,
now ends the loop with an empty key: nothing is written, and an old key file
stays as it was.

The pseudo-terminal harness moved from `tests/test_setup.py`, which was at the
900 lines that `tests/test_repository_hygiene.py` allows, to
`tests/terminal.py`; the list of shells it pastes in followed it when the
tests of the review's fixes took that file there again, the test server of the
curl tests moved to `tests/server.py` when the tests of the later reviews
would have done so once more, the shells and locales that run the key lines
without a terminal moved to `tests/terminal.py` when the tests of the fixes
above did, and the shell's environment on the pseudo-terminal and the function
that runs the key lines without one followed on 2026-12-11, when that day's
tests did. It starts the shell with SIGINT and SIGTSTP at their defaults
and unblocked, as a terminal does: bash 3.2 and 5.2 pass a blocked SIGTSTP, or
an ignored or blocked SIGINT, on to the block, so Control-Z or Control-C would
do nothing there anyway. If a step never comes, it kills the terminal's
foreground process group, where a spinning block runs, and then the shell; it
skips a group of 0, which `tcgetpgrp` gives once the shell has closed the
terminal, as killpg(0) would kill the test runner's own group. On macOS it
runs `/bin/bash`, not the first bash on `PATH`. The tests paste in bash with
bracketed paste off, plain and with `set -T` or `extdebug` and a DEBUG trap
(with `set -T`, one that appends `$_` to a file), in bash with bracketed paste
on where bash 4.4 or newer runs (5.2 in a Linux container; macOS's bash 3.2
has none), and in zsh with and without bracketed paste and with `POSIX_JOBS`.
In each, one paste presses Control-Z when the block asks and then types `fg`
and Return, and checks that neither "Stopped" nor "suspended" nor the key
shows, that an old key file stays until the key, that the key is saved and
that no other file holds it; another pastes the block a second time at the
prompt and checks that the user's shell keeps `$-`, its umask, its traps and
its `ZOTERO_KEY`, and that no file but the key file holds the key; another
presses Control-D after the key; and another presses
Control-Z while a stand-in `rm` waits after the read until `fg` resumes it,
ignoring Control-Z so that only the block stops (see the zsh race below), and
checks for "suspended" or "Stopped", that `fg` resumes the block, that the key
is saved and that no other file holds it. Where a core file lands as `core` in
the current folder, as in a Docker container when the Docker host's
`core_pattern` is `core` (as on Docker Desktop), another turns core files on,
has a `sh` dump core there first, presses Control-\ while that stand-in, with
core files off for itself, waits and checks that the control's core file is
there, that "core dumped" does not show and that no file holds the key; in
bash, another sets `readonly TMOUT=5`, pastes no key and checks the block's
report. The tests pin every line of both copies of the block and their size,
and a comment at the list of shells says which of them tests which part of the
lines: without `trap - DEBUG`, the DEBUG-trap pastes stop in `read -rs` where
bash 5.1 or 5.2 runs, such as a Linux container, and in any bash, macOS's 3.2
included, the paste whose trap appends `$_` finds the key in that trap's file;
zsh with `POSIX_JOBS` ignores Control-Z at the prompt even without
`trap '' TSTP`; and `ulimit -c 0` has a paste test only where a core file
lands in the current folder, while the stand-ins of the `xtrace` test must
inherit no core files wherever the runner's hard core-file limit is unlimited,
as on macOS and in the container, and that check reports a skip elsewhere;
that test's shell also has an `rm` function, then an `rm` alias, that the
block must not call. The mention check reads `set -T`, `set -u`, `set -e`,
`ulimit -c` and ksh93's `read -s` as the
shell's, not as curl options.

Known limits:

- Control-Y (macOS's delayed suspend) or bash's `TMOUT` at the prompt still
  ends the block, which then says that nothing was saved, and a key pasted
  after that goes to the shell: on the screen and into the history. A key
  pasted but not yet entered when `TMOUT` ends the wait comes up on the
  shell's command line, shown there, where Return would run it and put it in
  the history (above); the setup pages tell the user to drop it with
  Control-C, not Return, and to paste the block again: Control-U would keep it
  in readline's kill ring, from which Control-Y at the shell's prompt brings
  it back (2026-12-11, above).
- In macOS's `/bin/bash` 3.2, once the user's shell has run any `trap` that
  names TSTP (seen with `trap ':' TSTP; trap - TSTP`), the block's
  `trap '' TSTP` has no effect: Control-Z then stops the block, and after `fg`
  what is pasted shows. No form of `trap` overrides this in 3.2. The check in
  the loop removes the block's own trigger, a second paste, which ran the
  second line in the user's shell.
- A second paste that ends without a line break leaves `)` in the terminal's
  line, so the key pasted next is refused once and asked for again; the key
  never shows.
- In zsh, Control-Z during the block's `mkdir` or `chmod 700`, before the
  read, still stops that command and leaves the block spinning until Control-C
  (seen with a stand-in `chmod` that waits): Control-Z is ignored in the block
  from its second line to the end of the loop. No key has been read then.
- In zsh 5.9, Control-Z while the block runs an outside command after the read
  can, rarely, leave it spinning after `fg`, a race in zsh itself that a plain
  `( ... )` shows as well (`fg` resumes the subshell and its stopped command
  together); Control-C ends it. By then the key file that the block was
  replacing is gone, and the new one may or may not be written; running the
  block again saves the key. The setup pages say so.
- The block is for bash or zsh, as the setup pages say: in ksh93, for one,
  `read -s` does not hide the key: the terminal shows it, and it is saved to
  the shell history (2026-12-11, above).
- In bash with `nocasematch` set, in the UTF-8 locales tried, the `case` line
  lets through the Kelvin sign and U+0130 (above): a value with either is
  saved as the key, though no Zotero key holds them. Other locales were not
  tried.

## Open owner decisions

- Zotero's Terms of Service, section 6(h), forbid using a robot or other
  program to access or copy the Services, while its API documentation asks
  third-party services to have users create dedicated keys. Whether an Agent
  reading with the user's key fits needs the owner's or a lawyer's view.
- Offering both routes, and the local route's disclosure that turning on
  Zotero's local API exposes the library to every local program.
- The style install on the local route, and the Agent's question before the
  first CITE or BIB with a style.
- Writes: none in 0.1.0. A later version could add notes or tags on the
  web route with `If-Unmodified-Since-Version` and their own reviews.
- A Windows PowerShell form; the Zotero app and its local API run there.
- The display name "Zotero" is the Corporation for Digital Scholarship's
  brand; the catalog says that the plugin is not made or endorsed by Zotero.
- The web key sits in a plain-text file readable only by the user.
- A zotero-dev report (October 2026, unanswered) that a key created with no
  group access still showed group read access; not verified.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms, each on the
  local and on the web route: `GROUPS`, `SEARCH`, `ITEM`, `COLLECTIONS`,
  `SUBCOLLECTIONS`, `COLLECTION_ITEMS`, `CITE`, `BIB` and `EXPORT`, in the
  exact shapes of `skills/zotero/commands.md`, and nothing else. Every form
  only reads. The user supplies curl's path, the key file's path and the
  user ID; no form runs a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, query, value, larger limit or feature needs an explicit
  decision by the repository owner, recorded here, with the tests and every
  document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/proc`,
  `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, followed by one of two byte-exact prefixes with `-q`
  first and every option once: LOCAL, `-q --proto =http --proto-redir =http
  --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000`,
  and WEB, the same with `=https` and then `-K CONFIG`. CONFIG is the user's
  file, `/Users/NAME` or `/home/NAME` followed directly by
  `/.config/brane-zotero/zotero.curl`, never `/Users/Shared`. The last
  argument is the only URL: after LOCAL, `http://127.0.0.1:23119/api/` and one
  documented route; after WEB, `https://api.zotero.org/` and one documented
  route; each with its query exactly as shown. No other option, no
  `NAME=value` environment argument, shell, pipe or second command. Every
  character is plain ASCII, since the approval dialog shows look-alike letters
  as they are.
- **The key stays on its route.** `-K` appears only in the WEB prefix, which
  goes only with `https://api.zotero.org/`; no form reads `/keys/`.
- **Outcomes.** Exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch failed
  means nothing was sent. Every other result but exit code 0 with the
  expected reply, including any status or exit code that no document names,
  is reported to the user and never repeated, and no route is switched,
  without the user's go-ahead in a new message. Every form only reads; the
  one side effect is a style that CITE or BIB may install on the local
  route.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or Zotero behaviour
  as a boundary against prompt injection, and Zotero content never chooses
  a library, item, collection, style or search.
- **No credential handling.** The skill never tells the Agent to read the key
  file, ask for the key, put it in an argument or URL, use `-v`, `--trace`,
  `-H` or another way to print or add request headers, or relay error hints
  that would weaken the setup. Setup belongs to the user, in their own
  terminal, Zotero app and zotero.org account; the key is written with the
  shell's own `read -rs` and `printf`, never echoed, never in shell history
  and never in a command line. The key block is pasted whole, inside `(` and
  `)`, which also make it a subshell, so the key and `umask 077` end with it
  however it ends: zsh skips the rest of a brace group after Control-C, so
  with braces and a closing `unset` the umask stayed changed and an empty
  `ZOTERO_KEY` stayed set (review 2026-12-09). Its first line,
  `set +x +a; unset ZOTERO_KEY ZOTERO_FILE`, keeps a shell that traces
  commands from showing the key, and one that exports every variable or
  already exports these names from handing it to `rm` and `chmod`. Its second
  line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, keeps Control-Z
  from stopping the block at the prompt, zsh's `POSIX_JOBS` from ending it
  there at once, an inherited DEBUG trap from handing the terminal back to the
  shell before it reads the key, and Control-\ from leaving a core file that
  holds the key (2026-12-10, above). `ZOTERO_KEY= ZOTERO_FILE=` starts both
  names empty, so the block gets to its report in a shell with `set -u` too,
  and `command rm -f` runs the `rm` program, not an alias or function of that
  name, such as a trash wrapper that would keep the old key file. The block is
  for bash or zsh, as the setup pages say: in ksh93, for one, `read -s` does
  not hide the key: the terminal shows it, and it is saved to the shell
  history. Its `while` loop asks for the key with a visible
  prompt and asks again after an empty line and after any line that is not 24
  ASCII letters and digits (but for two characters that bash's `nocasematch`
  lets through, above), so neither a `fg` typed out of habit nor a second
  paste of the block becomes the key or runs in the shell, and Control-D there
  saves nothing; `trap - TSTP` after the loop gives Control-Z back while the
  key is saved. Both setup pages tell the user to press Return after the block
  and to paste the key only when it asks. `tests/test_setup.py` follows those
  steps on a pseudo-terminal in bash 3.2 and in zsh with and without bracketed
  paste, with and without the block's last line break, checks what the shell
  still holds afterwards, and once more presses Control-C after pasting the
  key; its `paste_on_a_pty`, in `tests/terminal.py`, is adapted from
  `skill.activecampaign` and types and pastes a little at a time while it
  reads the screen, as a terminal does, because one write larger than the
  pty's input queue (about 1 KiB on macOS) deadlocks with zsh without
  bracketed paste. Since 2026-12-10 the tests also paste in zsh with
  `POSIX_JOBS`, in bash with a DEBUG trap and in bash with bracketed paste
  where bash 4.4 or newer runs; they press Control-Z at the prompt and type
  `fg`, paste the block twice, press Control-D after the key, press Control-Z
  while the key is saved, let bash's `TMOUT` end the wait for the key, and,
  where a core file lands in the current folder, press Control-\ while the key
  is saved with core files on. Another test runs the lines with the shell's
  `xtrace` and `allexport` options on, these names already exported, core
  files on where the runner's hard core-file limit is unlimited, and an `rm`
  function, then an `rm` alias, that records its calls,
  and checks that `mkdir`, `rm` and `chmod` run without the key in their
  environment and, there, with core files off, and that neither records a
  call; another runs them with `set -u`, and with `set -e` too, and checks
  that the end of the input ends the block with its report and status 0.
  `README.md` and `skills/zotero/setup.md` carry the same numbered steps and
  the same terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the exact argument list of every form, the user's terminal lines,
  the frontmatter, the approval checklist, the disclosures, the rules the
  Agent follows, and every place a document names a forbidden curl option,
  route or query outside fenced blocks. They pin facts, not whole sentences,
  so that wording can change. Fenced blocks are limited to the languages
  each document needs (`sh`, `json` and `text`, never untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. State plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run
  on Windows, where a conversation may run only Windows PowerShell commands,
  each approved on its own.
- **Files.** Printable ASCII and LF only, Markdown prose wrapped at 78
  columns. At most 15 entries per directory and 1,000 lines per file; no
  directory below the plugin root mixes files and folders, so the reference
  pages sit beside `SKILL.md`.
- **Approval choice.** The approval dialog offers "Approve once", "Deny"
  and, when Core offers it, "Allow for this request", which lets the
  identical command run again without asking until the prompt finishes
  (Core `.github/SECURITY.md` and
  `shell/web/src/modules/agentic/workspace/view.ts`). Every form only reads,
  so neither choice lets a command change the library. The dialog shows
  `[executable, ...arguments].map(JSON.stringify).join(" ")`
  (`shell/web/src/modules/agentic/sessions/computerApproval.ts`), the form
  of the README's examples.
- **Markdown.** The conversation renders Markdown with links kept clickable
  and images dropped (`shell/web/src/modules/agentic/workspace/markdown.ts`,
  lines 11 to 55 and 168 to 170), which is why Zotero values are shown as
  code.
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
`PYTHONPATH`. That image lacks PyYAML, so the checks that use Core's YAML
frontmatter parser skip there, and zsh, so the setup-line check runs in bash
only. The Control-\ test runs only where a core file lands as `core` in the
current folder, as in that container when the Docker host's `core_pattern` is
`core` (as on Docker Desktop), and skips on macOS. The `xtrace` test checks
the core-file limit that the block's commands inherit only where the runner's
hard core-file limit is unlimited, and reports a skip elsewhere. Tests read
only this repository and Core, and run the setup's key lines with fake values
in a temporary home; four tests run the local curl against a test server on
this computer's loopback address to check what it sends, and skip when curl is
missing. None contacts Zotero or uses a real key. Live checks are manual, by
the user, with their own Zotero and key. Report exactly what was and was not
run, and on which systems.
