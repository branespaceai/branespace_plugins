# AGENTS.md - DeepL skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/deepl/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.firecrawl` is the pattern
   this one follows, and `skill.github` the pattern for its document set and
   tests; none of them is authority.

## Owner decisions (2026-12-06)

- The owner asked for this skill in the 2026-12-06 batch: translate text
  with the DeepL API using the user's own key, kept in a curl `-K` file the
  user creates in their own terminal, as `skill.firecrawl` does, plus a
  language list and a usage check. Version 0.1.0. Nothing has run against
  the live API: no DeepL account or key was used to build it.
- Scope of 0.1.0, decided by the builder with the evidence in the README:
  `check usage` (`/v2/usage`), `list languages`
  (`/v3/languages?resource=translate_text`, which replaced the deprecated
  `/v2/languages`) and `translate` (`/v2/translate` with at most 10 texts
  and 2,000 characters, an optional `source_lang`, an optional `formality`
  of `prefer_more` or `prefer_less`, and `show_billed_characters` true).
- Host pairing: the user's setup line routes the key by its suffix, a key
  ending in `:fx` to `free.curl` and any other key of letters, digits and
  hyphens to `pro.curl`, and writes nothing for other shapes such as admin
  keys (`:adm`). `free.curl` goes only with `https://api-free.deepl.com/` and
  `pro.curl` only with `https://api.deepl.com/`, so the command never sends a
  free key to the paid host or the reverse. The setup lines were run with fake
  keys in an interactive zsh 5.9 and bash 3.2.57 on a pseudo-terminal: an
  earlier `[!...]` pattern failed in zsh with "event not found" (history
  expansion), so the lines use `[^...]` and hold no `!`. They first remove an
  old key file, or a link in its place, with `rm -f`, so the key is never
  written through a link (until 2026-12-10 `>|` alone wrote through one), then
  write the file with `>|`, so a shell with `noclobber` set still writes it
  (also run on the pseudo-terminal), and clear the file name when the removal,
  the write or `chmod 600` fails, so the last line reports that no key was
  saved.
- Data handling is the most important disclosure. Before the first
  translation the Agent states, for the key's kind, what DeepL's terms
  (August 2026) and privacy policy (October 2026) say: free API texts may be
  stored permanently (terms 3.3.2) and are used for training (privacy policy
  sections 13 and 3), and personal data is forbidden there (terms 8.3.11);
  paid API texts are stored only temporarily (3.1.2) apart from encrypted
  copies for at most 72 hours after certain errors (3.1.4), and not used to
  improve DeepL's services (privacy policy section 4); DeepL chooses where
  it processes (3.1.3).
- With a free key the Agent declines texts in which it recognises personal
  data, even when the user insists; it offers placeholders or a paid key.
  This rests on the Agent's judgment, which no check can confirm, so public
  copy never states it as a guarantee. Every translation is its own
  "Approve once" approval.
- Windows: Core's Windows computer resource admits only the reviewed Windows
  PowerShell shell in conversations, each command approved on its own (Core
  `branespace/app/services/computer_executions/approvals/shell_selection.py`,
  `conversation_computer_plan`), so the `/usr/bin/env` forms cannot run there.
  No PowerShell form was built.
- Proposed, not built; each needs an owner decision recorded here before it
  is added:
  - Document translation (`/v2/document`): it uploads a local file with
    `-F file=@PATH`, which this skill forbids because curl can then send any
    file; DeepL charges at least 50,000 characters per document (terms,
    Service Specification section 4); the `document_key` that the download
    needs would pass through the conversation; a result can be downloaded
    only once; and writing it needs `-o NEW_FILE` with `--no-clobber` (curl
    7.83.0 or newer), plus several polling approvals within the Run's
    allowance.
  - Glossaries (`/v3/glossaries`): a read-only list and a `glossary_id` in
    `translate` would be small; creating glossaries stores Customer Training
    Data in the account until deleted (terms 3.1.5) and needs its own
    approval and wording.
  - DeepL Write (`/v2/write/rephrase`, `/v2/write/correct`): paid plans only
    (DeepL's Write quickstart), the same character quota, and a second
    meaning of "translate" for the Agent to keep apart.
  - Regional hosts (`api-us.deepl.com`, `api-jp.deepl.com`) for keys bound
    to them, the `context` parameter (DeepL's translate reference says that
    it is not billed, but it sends more text), and a Windows PowerShell form.

## Pasted setup block (2026-12-10)

The key block's second line is now
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, right after
`set +x +a; unset DEEPL_KEY DEEPL_FILE`; its last part came from a later
review, below. It acts in the block only. Measured on a pseudo-terminal with
fake keys before the change:

- Control-Z at the hidden prompt stopped the subshell. After `fg` it went on
  waiting in `read -rs`, but with the terminal's echo back on, so a key pasted
  then showed on the screen (and was saved). Seen in macOS's bash 3.2.57, zsh
  5.9 with and without bracketed paste, and bash 5.2.15 on Linux. With
  `trap '' TSTP`, Control-Z does nothing there.
- zsh with `POSIX_JOBS`, which `emulate sh` also sets, leaves job control on
  in the subshell: the block showed its prompt and ended at once with its
  report that no key was saved, because `read` failed, so a key pasted after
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
  became the key: this block deleted a working `pro.curl` and saved "fg" in
  its place. The format check now runs in the loop: a line that cannot be a
  DeepL key is cleared, and the loop asks again.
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
  line already says so ("DeepL key file: none; this key was not saved"); a
  test sets `readonly TMOUT=5`, pastes no key and checks for that line. A key
  pasted after that goes to the shell (see the known limits).
- An arrow key pressed at the hidden prompt puts an escape sequence such as
  ESC [ D into the line. The check lists the characters it allows, so it
  refuses that; a test value has the Left arrow's sequence.
- Under bash's `nocasematch` option in a UTF-8 locale, bash matches a `case`
  pattern without regard to case and folds two characters outside ASCII onto
  ASCII letters: U+212A, the Kelvin sign, onto k, and U+0130, a capital I with
  a dot above, onto i. Neither is a hexadecimal digit, and `${DEEPL_KEY%:fx}`
  stays case-sensitive, so the check still takes only DeepL's key shape: no
  character from U+0080 to U+2FFFF passed in bash 3.2.57 (en_US.UTF-8) or
  5.2.15 (C.UTF-8), the locales tried, and `:FX` was still refused. zsh has no
  such option.

A second review of the block found more the same day, fixed then and checked
with fake keys:

- With `set -u` in the user's shell (zsh's `NO_UNSET`), a loop that ended
  without a key (Control-D, `TMOUT` or the end of the input) left `DEEPL_FILE`
  unset, so the save line stopped the block before its report, with
  "DEEPL_FILE: unbound variable" in bash and "DEEPL_FILE: parameter not set"
  in zsh, and a shell with `set -e` as well exited with it. The line before
  the loop is now `DEEPL_KEY= DEEPL_FILE=`, which starts both names empty. The
  end-of-input test also runs each shell with `set -u`, and with `set -e` and
  `set -u`, and checks for the report, status 0 and nothing on standard error;
  with the old line it fails there.
- The first `case` line in the loop took a hyphen in any place, and `?` in the
  second matches a hyphen too, so 36 hyphens were saved as `pro.curl`, 36
  hyphens and `:fx` as `free.curl`, and a key whose last digit was a hyphen as
  `pro.curl`. The first line now also refuses more than four hyphens
  (`|*-*-*-*-*-*`), so the two lines take exactly DeepL's shape; the routing
  test has those three values among the refused ones.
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
  break (it is 939): macOS's bash 3.2 has no bracketed paste, and on a busy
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
  it runs after the key is deactivated at DeepL, so a trash folder would keep
  only a dead key.
- The block is for bash or zsh: in ksh93 (macOS's `/bin/ksh`, 93u+
  2012-08-01), `read -s` saved the line it read, a fake key, to the history
  file. The setup pages now say so and tell the user of another shell to start
  bash or zsh first.
- The Control-D and `TMOUT` pastes now count the not-saved report as printed
  after the block's last question, where the echoed block, which holds the
  report's words too, is already past. Their earlier checks of the whole line
  could not pass on the echo either, which has `%s` where the report has the
  file's name or its "none" text; with a no-op line that holds the whole
  report added to the block and a report cut short, the earlier checks passed
  on the echo, and the new ones fail.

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

`read -rs DEEPL_KEY || { DEEPL_KEY=; break; }` keeps Control-D saving nothing:
before, a key pasted without Return and ended with Control-D was saved, in zsh
at the first Control-D and in bash at the second (the first only ends the
pasted line). Control-D at the prompt, with or without a pasted key, now ends
the loop with an empty key: nothing is written, and an old key file stays as
it was.

The pseudo-terminal harness and the list of shells it pastes in moved from
`tests/test_setup.py`, which the tests of this change took past the 900 lines
that `tests/test_repository_hygiene.py` allows, to `tests/terminal.py`. It
starts the shell with SIGINT and SIGTSTP at their defaults and unblocked, as a
terminal does: bash 3.2 and 5.2 pass a blocked SIGTSTP, or an ignored or
blocked SIGINT, on to the block, so Control-Z or Control-C would do nothing
there anyway. If a step never comes, it kills the terminal's foreground
process group, where a spinning block runs, and then the shell; it skips a
group of 0, which `tcgetpgrp` gives once the shell has closed the terminal, as
killpg(0) would kill the test runner's own group. On macOS it runs
`/bin/bash`, not the first bash on `PATH`. The tests paste in bash with
bracketed paste off, plain and with `set -T` or `extdebug` and a DEBUG trap
(with `set -T`, one that appends `$_` to a file), in bash with bracketed paste
on where bash 4.4 or newer runs (5.2 in a Linux container; macOS's bash 3.2
has none), and in zsh with and without bracketed paste and with `POSIX_JOBS`.
In each, one paste presses Control-Z when the block asks and then types `fg`
and Return, and checks that neither "Stopped" nor "suspended" nor the key
shows, that an old `pro.curl` stays until the key, that the key is saved and
that no other file holds it; another pastes the block a second time at the
prompt and checks that the user's shell keeps `$-`, its umask, its traps and
its `DEEPL_KEY`, and that no file but the key file holds the key; another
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
  ends the block, which then says that no key was saved, and a key pasted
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

## Open owner decisions

- A Windows PowerShell form: it would run the `curl.exe` that Windows ships,
  whose version depends on the Windows build (not verified), and Windows
  PowerShell 5.1 passes embedded double quotes to native programs differently
  from PowerShell 7.3 and later (Microsoft's about_Parsing page,
  https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing,
  read 2026-12-06), so the JSON body needs a reviewed quoting form.
- Terms section 8.3.5 says that, where credentials must be disclosed to
  third parties for the intended use of the API, they may not be stored in
  configuration files in plain text. This skill discloses the key to no
  third party, Branespace included: the key file stays on the user's
  computer, readable only by the user, and curl sends the key only to DeepL.
  The owner may want legal review of that reading.
- Whether the personal-data refusal with a free key should stay a hard rule
  or become a disclosure with the user's choice.
- The 2,000-character cap per command: it keeps every body under Core's
  8,192-byte argument limit even for four-byte characters, but plain Latin
  text could take about four times as much.
- DeepL offers a hosted MCP endpoint, `mcp-api.deepl.com`, that takes the
  same API key (terms, Service Specification); an MCP connection through
  `integration.mcp` may be an alternative to this skill.
- The display name "DeepL" is DeepL's brand; the catalog says the plugin is
  not made or endorsed by DeepL.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `check usage`, `list languages` and `translate`, in the exact shapes of
  `skills/deepl/commands.md`, with the host that the key file's name pairs
  with them, and nothing else. The user supplies curl's path and the key
  file's path; the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, body key, larger limit, another host (including DeepL's
  regional hosts) or feature (documents, glossaries, Write, admin keys)
  needs an explicit decision by the repository owner, recorded here, with the
  tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/proc`,
  `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, followed by the byte-exact prefix `-q --proto =https
  --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60
  --max-filesize 700000 -K CONFIG`, with `-q` first and every prefix option
  once. CONFIG is the user's file, `/Users/NAME` or `/home/NAME` followed
  directly by `/.config/brane-deepl/free.curl` or
  `/.config/brane-deepl/pro.curl`, never `/Users/Shared`. The last argument is
  the only URL: `https://api-free.deepl.com/` for `free.curl` or
  `https://api.deepl.com/` for `pro.curl`, followed by one documented route.
  The only other option is one `--json` body for a translation. No
  `NAME=value` environment arguments, shells, pipes or second commands. Every
  character outside the texts is plain ASCII, since the approval dialog shows
  look-alike letters as they are.
- **Body.** The translation body is compact JSON with the keys `text`,
  optional `source_lang`, `target_lang`, optional `formality` and
  `show_billed_characters`, in that order, each once. `text` holds 1 to 10
  texts of at most 2,000 characters together, with no ASCII double quote, no
  control characters except line breaks, no invisible characters except
  U+200C and U+200D, and nothing shaped like a DeepL key; non-ASCII
  characters are written as they are, never as `\u` escapes. Language codes
  have the form DeepL's language list uses.
- **Disclosures.** The README, `SKILL.md` and `safety.md` state what DeepL's
  terms and privacy policy say about free and paid keys, with section
  numbers, the documents' dates and their URLs; the README quotes the key
  clauses. The tests check that each disclosure stays.
- **Unknown outcomes.** Exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch
  failed means nothing was sent. After a translation, every result but exit
  code 0 with a complete reply, those that mean nothing was sent, DeepL's
  refusals and exit code 63 is an unknown outcome, such as a timeout, broken
  connection, HTTP/2 error, server error, cut-off or malformed reply, or a
  request whose result no reply reported: never retried automatically, and
  the user is told that the text may have reached DeepL and been counted.
  HTTP 456 is never retried, and no failed command runs again without the
  user's go-ahead in a new message.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or DeepL behaviour
  as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the key
  file, ask for the key, put it in an argument, URL or body, use `-v`,
  `--trace`, `-H` or another way to print or add request headers, or relay
  error hints that would weaken the setup. Setup belongs to the user, in their
  own terminal and DeepL account; the key is written with the shell's own
  `read -rs` and `printf`, never echoed, never in shell history and never in a
  command line. The block is wrapped in `( )`: a shell without bracketed
  paste, such as macOS's bash 3.2, would otherwise give `read -rs` the next
  pasted line, and the key pasted afterwards would run as a command and land
  in the history. The parentheses also make the block a subshell, so the key
  and `umask 077` end with it however it ends: zsh skips the rest of a brace
  group after Control-C, so with braces and a closing `unset` the umask stayed
  changed and an empty `DEEPL_KEY` stayed set (review 2026-12-09). Its first
  line, `set +x +a; unset DEEPL_KEY DEEPL_FILE`, keeps a shell that traces
  commands from showing the key, and one that exports every variable or
  already exports these names from handing it to `rm` and `chmod`. Its second
  line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, keeps Control-Z
  from stopping the block at the prompt, zsh's `POSIX_JOBS` from ending it
  there at once, an inherited DEBUG trap from handing the terminal back to the
  shell before it reads the key, and Control-\ from leaving a core file that
  holds the key (2026-12-10, above). `DEEPL_KEY= DEEPL_FILE=` starts both
  names empty, so the block gets to its report in a shell with `set -u` too,
  and `command rm -f` runs the `rm` program, not an alias or function of that
  name, such as a trash wrapper that would keep the old key file. The block is
  for bash or zsh, as the setup pages say: in ksh93, for one, `read -s` does
  not hide the key: the terminal shows it, and it is saved to the shell
  history. The key is read in a loop that prompts and asks again
  after an empty line and after anything not shaped like a DeepL key, so
  neither a `fg` typed out of habit nor a second paste of the block becomes
  the key or runs in the shell, and Control-D there saves nothing;
  `trap - TSTP` after the loop gives Control-Z back while the key is saved.
  The user presses Return after pasting the block: zsh with bracketed paste
  (the macOS default) waits for that Return, while bash 3.2 runs a block that
  ends in a newline at once and would otherwise take the Return as an empty
  key. A test pastes the block on a pseudo-terminal in bash 3.2.57 and zsh
  5.9, with and without bracketed paste, checks what the shell still holds
  afterwards, and once more presses Control-C after pasting the key; it types
  and pastes a little at a time while it reads the screen, as a terminal does,
  because one write larger than the pty's input queue (about 1 KiB on macOS)
  deadlocks with zsh without bracketed paste. Since 2026-12-10 the tests also
  paste in zsh with `POSIX_JOBS`, in bash with a DEBUG trap and in bash with
  bracketed paste where bash 4.4 or newer runs; they press Control-Z at the
  prompt and type `fg`, paste the block twice, press Control-D after the key,
  press Control-Z while the key is saved, let bash's `TMOUT` end the wait for
  the key, and, where a core file lands in the current folder, press
  Control-\ while the key is saved with core files on. Another runs the lines
  with the shell's `xtrace` and `allexport` options on, these names already
  exported, core files on where the runner's hard core-file limit is
  unlimited, and an `rm` function, then an `rm` alias, that
  records its calls, and checks that `mkdir`, `rm` and `chmod` run without the
  key in their environment and, there, with core files off, and that neither
  records a call; another runs them with `set -u`, and with `set -e` too, and
  checks that the end of the input ends the block with its report and
  status 0. `README.md` and `skills/deepl/setup.md` carry the same numbered
  steps and the same terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the body rules, the user's terminal lines, the
  frontmatter, the approval checklist, the disclosures, and every place a
  document names a forbidden curl option, route, host or body key outside
  fenced blocks. They pin facts, not whole sentences, so that wording can
  change. Fenced blocks are limited to the languages each document needs
  (`sh`, `json` and `text`, never untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. State plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands,
  each approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; no directory below the plugin root mixes files
  and folders, so the reference pages sit beside `SKILL.md`.
- **Approval choice.** The approval dialog offers "Approve once", "Deny"
  and, when Core offers it, "Allow for this request", which lets the
  identical command run again without asking until the prompt finishes
  (Core `.github/SECURITY.md` and
  `shell/web/src/modules/agentic/workspace/view.ts`). `SKILL.md` asks the
  user to choose "Approve once" for every translation.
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
only this repository and Core, and run the setup's key lines with fake keys in
a temporary home; none runs curl, contacts DeepL or uses a real key. Live
checks are manual, by the user, with their own key. Report exactly what was
and was not run, and on which systems.
