# AGENTS.md - ActiveCampaign skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/activecampaign/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.todoist` is the pattern
   for its writes, markers and unclear-outcome checks, `skill.deepl` for its
   document set, setup lines and tests, and `skill.github` for the skill
   document set; none of them is authority.

## Owner decisions (2026-12-06)

- The owner asked for this skill in the 2026-12-06 batch: contacts, deals
  and notes in the user's ActiveCampaign account through its API version 3
  with curl and the user's own API key, kept in a curl `-K` file the user
  creates in their own terminal; search and read contacts and deals, create
  or update a contact, create or update a deal (stage, value, owner) and add
  a note to a contact or deal; never delete, never send campaigns, emails or
  automations, and never change lists, tags or consent without an owner
  decision; every write with its own approval and a preview. Version 0.1.0.
  Nothing has run against the live API: no ActiveCampaign account or key was
  used to build it.
- Scope of 0.1.0, decided by the builder with the evidence in the README:
  nine reads (`ME`, `USERS`, `PIPELINES`, `SEARCH_CONTACTS`, `CONTACT`,
  `CONTACT_NOTES`, `SEARCH_DEALS`, `DEAL`, `DEAL_NOTES`) and six writes
  (`CREATE_CONTACT` with an email address and optional first name, last name
  and phone; `UPDATE_CONTACT` of those three fields; `CREATE_DEAL` with every
  key of its body; `UPDATE_DEAL` of title, value, stage and owner;
  `ADD_CONTACT_NOTE`; `ADD_DEAL_NOTE`).
- The address: the reference's base URL page gives
  `https://<your-account>.api-us1.com/api/3/`, calls the Developer tab's URL
  the source of truth and says that `api-us1.com` is explicitly not
  guaranteed for every account. Public RDAP data from Verisign
  (https://rdap.verisign.com/com/v1/domain/ followed by the domain name),
  read on 2026-12-06, shows `api-us1.com` registered in 2012 through
  MarkMonitor with the same Cloudflare name servers as `activecampaign.com`,
  and a TLS handshake with `www.api-us1.com` that sent no credentials showed
  a certificate for `api-us1.com` and `*.api-us1.com`; `api-us2.com` was
  registered by MarkMonitor a second after it and uses MarkMonitor's name
  servers; `api-eu1.com` was registered in July 2026 through another
  registrar with unrelated name servers. So the skill accepts only one
  lower-case account label under `api-us1.com` and refuses every other host;
  each new host needs an owner decision with its own evidence. Random labels
  under `api-us1.com` resolved to Cloudflare addresses (a wildcard), and one
  request without a key to such a label answered HTTP 404 with the plain text
  `404 not found`, so a mistyped account name gives HTTP 404 from ME, not exit
  code 6. No request with a credential was sent.
- Writes follow `skill.todoist`: the user's own request, a preview with the
  exact values in fenced text blocks, "Approve once", the account check
  (`ME`) before the preview and again right before the write, one write per
  approval, a confirming read, and a read-only check of every unclear
  outcome, never a second write. A new deal's description and a note carry
  the marker `[branespace-activecampaign:` + 32 lower-case hexadecimal
  characters + `]`; a new contact is checked by its email address, which
  ActiveCampaign keeps unique, and an update by comparing its fields. Every
  failed update is checked by reading, because the reference says that a
  deal is saved before its custom field values and that 403, 404, 409, 422,
  502, 504 and 520 can follow a saved deal change.
- Limits from the reference: `value` is an int32 number of cents of at least
  0, so at most 2147483647; `currency` is a lower-case ISO code; a deal
  title with an emoji or other 4-byte character fails with 422; contact notes
  lose their emoji and have HTML escaped; `phone` must be a JSON string; a
  description is at most 1,000 characters, so the text before the marker is
  at most 900. The skill's own limits: names 100 characters, titles 200,
  notes 1,500, searches 100, at most 4 pages of a list.
- Text rules: no ASCII double quote, `<` or `>`, control or invisible
  characters, characters above U+FFFF, words that start with `@`, padding
  that the preview cannot show, or the marker prefix; every character
  outside the written and searched texts is plain ASCII.
- Data handling: contact records are personal data of third parties, and
  everything curl prints reaches the model provider; the README, `SKILL.md`
  and `safety.md` say so, and `SKILL.md` tells the Agent to repeat IP
  addresses, browser details, locations and users' phones and signatures only
  on request. That rests on the Agent's judgement, so public copy never states
  it as a guarantee.
- Least privilege: the reference describes no API key scopes and one key per
  user, and answers 403 when the user lacks a group permission, so the
  README advises a dedicated user in a group with only `pgContactAdd`,
  `pgContactEdit`, `pgDeal`, `pgDealNoteAdd` and, if wanted,
  `pgDealListAll` and `pgDealReassign` (inferred, not verified with a live
  account). The reference lists `pgDealListAll` without a description; that
  it means seeing all deals is inferred from its name and from the deals
  reference, which says that a user who may not see all deals gets only
  their own. Without it, the check of an unclear new deal for another owner
  stays incomplete (commands.md section 16).
- The setup line accepts a key of ASCII letters, digits and hyphens, listed
  one by one: on 2026-12-06 bash 3.2.57 under `en_US.UTF-8` accepted a fake
  key with the accented letter U+00E9 against the range pattern
  `[^A-Za-z0-9-]`, while zsh 5.9 and bash in the C locale refused it. The
  block is wrapped in `(` and `)`, because a shell without bracketed paste,
  such as macOS's bash 3.2, otherwise gives `read` the next pasted line and
  runs the key pasted afterwards as a command, on screen and into the history.
  The parentheses also make the block a subshell, so the key and `umask 077`
  end with it however it ends: zsh skips the rest of a brace group after
  Control-C, so with braces and a closing `unset` the umask stayed changed and
  an empty `AC_KEY` stayed set (review 2026-12-09). Its first line,
  `set +x +a; unset AC_KEY AC_FILE`, keeps a shell that traces commands from
  showing the key, and one that exports every variable or already exports
  these names from handing it to `rm` and `chmod`; `rm -f` removes a link in
  the key file's place first. The key is read in a loop that shows a prompt
  and asks again after an empty line, and the user presses Return after
  pasting the block and pastes the key only when asked (added 2026-12-07;
  braces alone are not enough): zsh with bracketed paste, the macOS default,
  waits for that Return, while bash 3.2 runs a block that ends in a line break
  at once and would otherwise take the Return as an empty key. The lines were
  run with fake keys in bash and zsh, also with the shell's `xtrace` and
  `allexport` options on and these names already exported (stand-ins for
  `mkdir`, `rm` and `chmod` log their environment), with `noclobber` set and
  with a read-only file, a link and a folder in the key file's place, and
  pasted on a pseudo-terminal that acts like a terminal (bracketed-paste
  markers only while the shell has turned that mode on, Return as CR) in bash
  3.2.57, in zsh 5.9 with bracketed paste and in zsh 5.9 without it, each with
  and without the block's last line break, checking what the shell still holds
  afterwards, and once more pressing Control-C after pasting the key. The test
  types and pastes a little at a time while it reads the screen, as a terminal
  does: one write larger than the pty's input queue (about 1 KiB on macOS)
  deadlocks with zsh without bracketed paste, which sets the tty between
  pasted lines and waits for its output to be read.
- `--url-query` was run with curl 8.7.1 against a local listener only: it
  appends `&search=...` with a space as `+`, an `@` as `%40` and a `+` as
  `%2b`, and lower-cases the hexadecimal digits of the name
  `filters%5Bsearch%5D`. `-X PUT` with `--json` sent PUT with
  `application/json`.
- Windows: Core's Windows computer resource admits only the reviewed Windows
  PowerShell shell in conversations, each command approved on its own (Core
  `branespace/app/services/computer_executions/approvals/shell_selection.py`,
  `conversation_computer_plan`), so the `/usr/bin/env` forms cannot run there.
  No PowerShell form was built.
- Proposed, not built; each needs an owner decision recorded here before it
  is added:
  - Lists, tags and consent: the reference says that each list named in a
    contact write becomes an active subscription, also for a contact who
    unsubscribed, which is a consent decision, and that tags named in a
    write are created even when the write then fails.
  - Custom fields (`fieldValues`, a deal's `fields`): required custom fields
    make `CREATE_DEAL` fail with 422 today; writing them needs field
    metadata reads and per-type value rules.
  - A deal's status (won or lost), pipeline moves (`group`) and a contact's
    email address: each can start automations and change reporting or
    deliverability.
  - The upsert route `/contact/sync`, which can silently update an existing
    contact, deletes, merges, accounts, tasks, campaigns and automations.
  - Deal lists by stage, owner or status (`filters[stage]` and others), and
    another host than `api-us1.com`.

## Pasted key block: Control-Z, job control, traps and core files (2026-12-10)

- The key block has a second line,
  `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, right after
  `set +x +a; unset AC_KEY AC_FILE` in both copies (`README.md` and
  `skills/activecampaign/setup.md`), and it acts in the block only. Measured
  on a pseudo-terminal with a fake key before the change: Control-Z at the
  hidden prompt stopped the block, and after `fg` it kept waiting in
  `read -rs` while the terminal showed what was typed, so the key pasted then
  appeared on the screen (macOS's bash 3.2.57, zsh 5.9 with and without
  bracketed paste, and bash 5.2.15 in a Linux container). zsh with
  `POSIX_JOBS`, which `emulate sh` also sets, keeps job control on in the
  block, and `read` fails there: the block printed its prompt and "this key
  was not saved" at once, so a key pasted next would go to the shell. Without
  `set +m`, zsh refuses `trap '' TSTP` ("can't trap SIGTSTP in interactive
  shells") and the block ended at once, before its prompt. In bash 5.1 and 5.2
  with `set -T` or `extdebug` and a DEBUG trap (bash-preexec can set them),
  the inherited trap hands the terminal back to the user's shell after the
  block's second outside command (`mkdir`, then `chmod`): the block printed
  its prompt and was then stopped in `read -rs` ("Stopped"), so a key pasted
  next would go to the shell, on the screen and into the history. With only
  one of those two lines before the read, the block was not stopped. bash 5.3,
  bash 3.2 and zsh do not hand the terminal back; measured here were bash
  5.2.15 (stopped), and bash 5.3.9 under util-linux `script` and macOS's bash
  3.2.57 (not stopped). `set +m` turns job control off in the block,
  `trap '' TSTP` makes Control-Z do nothing there, and `trap - DEBUG` drops
  the inherited trap, which this block needs, not just as a safeguard. With
  the line, every one of these shells asked for the key, Control-Z did
  nothing, and the key stayed hidden and was saved.
- On any bash, `trap - DEBUG` also keeps an inherited DEBUG trap from seeing
  the key. The save line's `printf` leaves the key in `$_`, its last argument,
  and a DEBUG trap such as bash-preexec's (`trap '... "$_"' DEBUG`) receives
  it in its run before that line's `chmod`. Measured without `trap - DEBUG`,
  with a trap that appends `$_` to a file: with `set -T`, bash 3.2.57, 5.2.15,
  5.2.37 and 5.3.9 each wrote the key there, and with `extdebug` bash 5.2 and
  5.3 did too, bash 3.2.57 not; zsh 5.9 did not. With the line, none did. A
  test sets such a trap with `set -T` before the block in the bash on `PATH`
  and checks that it ran in the block and never got the key.
- `ulimit -c 0` ends the second line, so that neither the block nor the
  commands it runs, which inherit the limit, write a core file. Found in
  another session's review and measured here in the Linux container (bash
  5.2.15, `/proc/sys/kernel/core_pattern` set to `core`): with
  `ulimit -c unlimited` in the user's shell, Control-\ while the save line's
  `rm` ran (a stand-in that waits) ended the block with "Quit (core dumped)"
  and left an 806,912-byte file `core` in the current folder that held the
  key; with the line, bash printed "Quit" and wrote no file. The other session
  found the same at the prompt after a refused value. A test does this on a
  pseudo-terminal where the kernel writes core files to the current folder
  under a fixed name, that is where `core_pattern` is `core`, in a container
  the Docker host's setting, as on Docker Desktop, and is skipped elsewhere:
  macOS writes them to `/cores`, which the test does not check.
- `trap - TSTP` follows the loop on its own line, so that Control-Z can stop
  the block again once it has the key. While the block ignored Control-Z, zsh
  still let the outside commands after the read, `rm` and `chmod`, stop at
  Control-Z, and the block then spun, with no "suspended", until Control-C;
  bash hands the ignored signal on to them, so Control-Z did nothing there.
  Measured with a stand-in `chmod` that sleeps 2 seconds before it runs the
  real one: without the line zsh 5.9 hung and bash 3.2.57 went on; with it,
  both reported the block stopped ("suspended", "Stopped"), `fg` resumed it,
  and the key was saved.
- The loop checks what it read and asks again unless it is at least 20
  characters, each one of the listed letters, digits and hyphen; the `case`
  line after the loop is gone, and
  `[ -n "$AC_KEY" ] && AC_FILE=activecampaign.curl || AC_FILE=` names the
  file. Before, measured on a pseudo-terminal in bash 3.2.57 and zsh 5.9: a
  user who typed `fg` and Return after a Control-Z that did nothing saved `fg`
  as the key, so the real key pasted next would go to the shell, on the screen
  and into the history; and a second paste of the block at the prompt (the
  clipboard usually still holds the block) gave the block `(` as the key,
  after which its other lines ran in the user's shell, changing its job
  control, traps and umask and leaving `AC_KEY` set there. Now each such line
  is read hidden, turned down and asked again, and the user's shell stays as
  it was. The pattern is written with `[^...]`, never `[!...]`, because the
  block holds no `!`.
- Control-D at the prompt makes `read` fail; `{ AC_KEY=; break; }` then clears
  what it read and ends the loop, so `AC_FILE` stays empty, nothing is removed
  or written, and an old key file stays as it was. zsh's `read` fails at one
  Control-D after text without a line break and keeps that text, and bash's at
  a second: measured, with `|| break` alone, zsh 5.9 and bash 3.2.57 each
  saved a key pasted without Return before Control-D. Tests end the input at
  the prompt and after a key without a line break, and press Control-D after a
  pasted key on a pseudo-terminal. The block never runs `branespace`.
- `tests/test_setup.py` pastes the block on a pseudo-terminal in `/bin/bash`
  (bash 3.2 on macOS even where a newer bash comes first on `PATH`, bash 5.2
  in the container, with bracketed paste turned off), in that bash with
  `set -T` and with `extdebug`, each with a DEBUG trap, in a bash of 4.4 or
  later with bracketed paste on where one is installed (bash 5.2 in the
  container; macOS ships only bash 3.2), and, where zsh is installed, in zsh
  with and without bracketed paste and with `POSIX_JOBS`. In each shell it
  presses Control-Z at the prompt and then types `fg` and Return, as a user
  who takes the block for stopped would, and checks that neither "Stopped" nor
  "suspended" shows, that the block asks again, that the key does not show,
  and that the file is written as without Control-Z; it pastes the block a
  second time at the prompt in a shell with xtrace, allexport and a DEBUG trap
  set; it presses Control-D after a pasted key; and, with a stand-in for `rm`
  that ignores Control-Z and waits for `fg` (at most 10 seconds) before it
  runs the real one, so that only the block stops (see the zsh race in the
  known limits), it presses Control-Z during the save and checks that the
  block stops, resumes with `fg` and saves the key; and, where the kernel
  writes core files to the current folder under a fixed name, it runs
  `ulimit -c unlimited`, goes to an empty folder and lets `sh` dump a core
  file there first, which shows that one can be written there (another
  session's first version of such a test passed without `ulimit -c 0`, because
  a folder named `core` stood where the file would go), presses
  Control-\ while that stand-in waits, and checks that the block ended before
  its report, that the shell reported no "core dumped", that the core file of
  `sh` is still there, and that no file holds the key. There the stand-in runs
  through an `sh` wrapper that sets `ulimit -c 0` for itself only: it gets
  Control-\ too, and another session found that when both dumped into the same
  folder, one dump could fail (the kernel removes an old `core` and creates
  the file only if none is there), and when it was the block's, the shell
  showed only "Quit" and the test passed without the block's `ulimit -c 0` (3
  of 12 runs there). Measured here in the container, 5 runs in each of its
  four shell variants: without the wrapper and without the block's
  `ulimit -c 0`, the test passed in 4 of 20 runs; with the wrapper, it failed
  in 20 of 20 on "core dumped", and with the block's `ulimit -c 0` it passed
  in 20 of 20. Each run records the shell's options, umask, traps and the
  block's names before and after the block, which must match. The pty child
  starts the shell with SIGINT, SIGQUIT and SIGTSTP at their defaults and
  unblocked, as a terminal does, and a failed run ends the terminal's
  foreground process group before the shell, but never group 0 (once the shell
  has gone, `tcgetpgrp` gives 0, which `killpg` takes for the runner's own
  group) or the runner's group. Without a terminal, a test runs the block in
  `/bin/bash` and the bash on `PATH` with `readonly TMOUT=1` and the input
  left open: `read` timed out after a second, and the block reported that no
  key was saved and kept an old key file (bash 3.2.57 and 5.2.15). The refused
  keys include one with an arrow key, which a terminal sends as ESC [ D, and
  which the listed characters turn down. Before, the harness started the first
  bash on `PATH`, so a newer bash there made the bash 3.2 case one with
  bracketed paste on, and the setup-line tests always used en_US.UTF-8, which
  a `python:3.14-slim` container lacks (bash printed a locale warning and the
  test failed there); they now use en_US.UTF-8 where bash accepts it, and
  C.UTF-8 otherwise. The pty harness moved from `tests/test_setup.py` to
  `tests/terminal.py`: these tests took that file past the 900 lines that
  `tests/test_repository_hygiene.py` allows.
- The block is 864 bytes with its last line break, and a test keeps every copy
  at most 1024 bytes: macOS's bash 3.2 reads a paste a line at a time, and in
  the pty tests on a busy Mac Trello's block of 1305 bytes sometimes arrived
  garbled from byte 1026 on, just past macOS's 1024-byte terminal input queue,
  part of its last line replaced by that line's start. This block padded to
  each size was never garbled at 760 to 1040 bytes (0 of 96 runs), and was at
  1064 bytes in 3 of 36 runs and at 1200 bytes in 15 of 36.
- The save line runs `command rm -f`: an `rm` alias or function of the user's
  shell, such as a trash wrapper, would otherwise run in the block and could
  keep the old key file in a trash folder, and `command` passes over both in
  bash and zsh. Measured with a logging function and a logging alias (bash
  with `expand_aliases`), the block read after them from a file, as a shell
  reads a paste: plain `rm -f` ran each in bash 3.2.57 and zsh 5.9, and
  `command rm -f` neither. A test does the same. The later line that removes
  the key file runs plain `rm -f` still (open).
- The pages say that the block is for bash or zsh: ksh93's `read -rs` echoes
  the line it reads and saves it in the history. Measured on a pseudo-terminal
  with macOS's `/bin/ksh` (93u+ 2012-08-01): a fake key showed on the screen
  and was in the history file.
- In the bash variant with `set -T`, the user's DEBUG trap appends `$_` to a
  file in the home, and every pty test checks that no file but the key file
  holds the key: without `trap - DEBUG`, bash 3.2.57 logged the key there, so
  removing it fails behaviour tests on macOS too, besides the `$_` test and
  the pin. The end-of-input test also runs with the `nounset` and the
  `errexit` option and checks that the block exits 0, as it must when nothing
  is saved: with `errexit`, a failed block would close the user's shell. The
  read-timeout test runs with `nounset`. The stand-ins for `mkdir`, `rm` and
  `chmod` record the core-file limit they inherit after the user's shell
  raised it to the hard limit: 0, or `unlimited` without the block's
  `ulimit -c 0`, which therefore fails a behaviour test on macOS too. The pty
  tests look for the not-saved report right after the question and for the
  saved one at the start of a line, so that no check can match the pasted
  block's echo of its own lines.
- Known limits: Control-Y (macOS's delayed suspend) or bash's `TMOUT` at the
  prompt (hardened servers often set `readonly TMOUT=900`) still ends the
  block, which then says that no key was saved, and a key pasted after that
  goes to the shell, on the screen and into the history. So does the key
  pasted at the prompt without Return before `TMOUT` ends the wait: it is
  still in the terminal's input, so it lands on the shell's command line,
  shown there, and Return runs it (`command not found`) and puts it into the
  history; Control-U erases it. Measured with a fake key pasted at the key
  prompt, `TMOUT=4`, in bash 3.2.57 and 5.2.15. The pages now say this after
  the Control-C sentence, with what to do: Control-U, without Return, then
  paste the block again (another session checked that in bash 3.2 and 5.2). In
  `/bin/bash` 3.2, if the user's shell earlier ran any `trap` naming TSTP, the
  block's `trap '' TSTP` has no effect: Control-Z stops the block, and after
  `fg` what is pasted shows. No `trap` form overrides this in 3.2: measured
  here after `trap - TSTP` in the user's shell, `trap '' TSTP`,
  `trap '' SIGTSTP`, `trap '' 18`, `trap : TSTP` and a trap that sets a
  variable each let Control-Z stop the block; zsh refuses such a trap in an
  interactive shell. The in-loop check removes the block's own trigger, a
  second paste, which ran `trap '' TSTP` in the user's shell; a second paste
  no longer runs any line there. In zsh 5.9, Control-Z while the block runs an
  outside command after the read can, rarely, leave it spinning after `fg`;
  Control-C ends it (a race in zsh, not in the block, confirmed by another
  session in 600 side-by-side runs, also with a plain `( ... )`: `fg`
  continues the block and its stopped command with one signal, and a block
  that handles SIGCHLD before the command resumes spins at full CPU, with the
  command defunct). The pages now say so where they say that `fg` resumes the
  block, with what may be left (the old key file removed without a new one, or
  the new one written without the report) and that running the block again
  fixes it. In bash with its `nocasematch` option set, as a `.bashrc` can do,
  `case` compares letters by their lowercase form, so in a UTF-8 locale a few
  letters outside the list pass the check: those whose lowercase form is
  listed, such as U+212A KELVIN SIGN (k) and U+0130 (i). Measured, a fake key
  of listed characters ending in either was saved by bash 3.2.57 (en_US.UTF-8)
  and 5.2.15 (C.UTF-8) with the option and turned down without it; zsh 5.9
  turned both down, also with `NO_CASE_GLOB` and `NO_CASE_MATCH`. Found in
  another session's review; the block is unchanged, and the pages name the
  exception instead of saying that the check takes only the listed characters.
- Found with this change, open: `mkdir` and `chmod` before the prompt also run
  while the block ignores Control-Z, and a Control-Z during the stand-in
  `chmod 700` left zsh's block spinning before its prompt (measured with zsh
  5.9; bash 3.2.57 went on). With `trap '' TSTP` on its own line right before
  the loop and `set +m; trap - DEBUG` as the second line, no outside command
  would run while Control-Z is ignored; every plugin's block has the second
  line as it is, so that is left to the owner. ActiveCampaign does not
  document the key's length either: 20 characters turns down `fg` and other
  short words typed at the prompt, but it is not a documented minimum.

## Pasted key block: Control-C after TMOUT, named cases (2026-12-11)

- The pages said that after `TMOUT` the user should press Control-U to erase a
  key left on the command line. They now say Control-C, not Return, and that
  only a key pasted without Return is left there. In bash, Control-U keeps the
  erased text in the kill ring, from which Control-Y brings it back, also
  prompts later; Control-C drops it. Found in another session's review;
  measured here on a pseudo-terminal with a fake key pasted at the key prompt
  without Return and `TMOUT=4`, in macOS's bash 3.2.57 and in bash 5.2.15 in
  the container: after Control-C, two empty prompts and Control-Y, nothing
  came back (the terminal bell); after Control-U and the same, the key was
  back on the command line. Neither put the key into the history. Outside the
  dated records, which keep their text, no page, test comment or checked fact
  tells the user to press Control-U any more.
- The test with stand-ins for `mkdir`, `rm` and `chmod` raises the shell's
  core-file limit to the hard limit and now records the result. Where that
  reads 0, as on a host whose hard core-file limit is 0, the stand-ins get 0
  whether or not the block runs `ulimit -c 0`, so the core-file check is
  skipped there with its reason instead of passing; elsewhere it still
  requires 0 from each stand-in. Found in another session's review: at a hard
  limit of 0 the check passed without `ulimit -c 0`. Measured with a copy of
  the review's script, which sets the hard limit to 0 before the tests: the
  check was skipped with and without `ulimit -c 0`. On macOS, where the hard
  limit is unlimited, the test still fails without it.
- The pages followed three cases (the block under `POSIX_JOBS`, Control-Z and
  `fg`, and an inherited DEBUG trap) with "In both cases", which was false for
  Control-Z: there the values pasted after `fg` would show on the screen but
  go to the block, not to the shell or its history. They now name the two
  cases, the block ending at once under `POSIX_JOBS` or stopping at its prompt
  under such a DEBUG trap. They also said that with job control on, the block
  would show its prompt and end at once; without `set +m` alone, zsh refuses
  the trap that follows and the block ends before its prompt, as the
  2026-12-10 record says, and the pages now say so. Measured again on a
  pseudo-terminal in zsh 5.9 with `POSIX_JOBS`: without `set +m`, zsh printed
  "can't trap SIGTSTP in interactive shells" and its own prompt came back;
  without the whole second line, the block showed its prompt and its not-saved
  report at once.
- The 2026-12-10 record says that the block exits 0 when nothing is saved, as
  the end-of-input test checks with the `errexit` option. That holds when its
  `mkdir` and `chmod` succeed: with `errexit`, a failing one ends the block
  with status 1 before its prompt, which would close a user's shell that has
  the option, for example when `~/.config` is a file. Measured here in bash
  3.2.57 and zsh 5.9 with `~/.config` a file: with the option, status 1 after
  the error of `mkdir`; without it, the errors of `mkdir` and `chmod`, then
  the prompt, and at the end of the input the not-saved report and status 0.
  The block is unchanged, and the end-of-input test's comment now says the
  same.

## Open owner decisions

- Other API hosts: an account whose Developer tab shows a host other than
  `api-us1.com` cannot use the skill.
- Whether to add custom fields, deal status, pipeline moves or email address
  changes, each with its own preview rules.
- The refusal of `<` and `>` in written text, kept because the reference does
  not say how ActiveCampaign shows HTML in fields other than contact notes.
- A Windows PowerShell form: it would run the `curl.exe` that Windows ships,
  whose version depends on the Windows build (not verified), and Windows
  PowerShell 5.1 passes embedded double quotes to native programs differently
  from PowerShell 7.3 and later, so the JSON bodies need a reviewed quoting
  form.
- ActiveCampaign publishes its own agent skill for its API
  (https://www.activecampaign.com/.well-known/agent-skills/activecampaign-api/SKILL.md,
  read 2026-12-06), which allows deletes and sends after confirmation; this
  plugin is deliberately narrower.
- The display name "ActiveCampaign" is ActiveCampaign's brand; the catalog
  says the plugin is not made or endorsed by ActiveCampaign.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms: `ME`, `USERS`,
  `PIPELINES`, `SEARCH_CONTACTS`, `CONTACT`, `CONTACT_NOTES`, `SEARCH_DEALS`,
  `DEAL`, `DEAL_NOTES`, `CREATE_CONTACT`, `UPDATE_CONTACT`, `CREATE_DEAL`,
  `UPDATE_DEAL`, `ADD_CONTACT_NOTE` and `ADD_DEAL_NOTE`, in the exact shapes
  of `skills/activecampaign/commands.md`, and nothing else. The user supplies
  curl's path, the key file's path and the API address; the skill never runs
  a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, query key, body key, larger limit, another host or feature
  (deletes, lists, tags, consent, custom fields, deal status, pipelines,
  campaigns, automations) needs an explicit decision by the repository owner,
  recorded here, with the tests and every document updated in the same
  change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/proc`,
  `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, followed by the byte-exact prefix `-q --proto =https
  --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 90
  --max-filesize 700000 -K CONFIG`, with `-q` first and every prefix option
  once. CONFIG is the user's file, `/Users/NAME` or `/home/NAME` followed
  directly by `/.config/brane-activecampaign/activecampaign.curl`, never
  `/Users/Shared`. The last argument is the only URL: the API address, exactly
  `https://`, one lower-case account label and `.api-us1.com`, then `/api/3/`
  and one documented route. The only other options are one `--url-query` for a
  search, one `--json` body for a write and `-X PUT` for an update. No
  `NAME=value` environment arguments, shells, pipes or second commands. Every
  character outside the written and searched texts is plain ASCII, since the
  approval dialog shows look-alike letters as they are.
- **Bodies.** Every body is compact JSON with the keys of its form in the
  documented order, each once, characters written as they are, never as `\u`
  escapes, and the text rules above; IDs are strings of digits, `value` is a
  JSON number of cents from 0 to 2147483647.
- **Disclosures.** The README, `SKILL.md` and `safety.md` state what leaves
  the computer, to ActiveCampaign and to the model provider, that contact
  records are personal data of other people, that writes can start the
  account's automations and webhooks and ActiveCampaign's deal
  notifications, which the skill cannot see or stop, that a new contact
  counts toward the plan's contact limit, and what the approval dialog can
  and cannot show about the address. The tests check that each disclosure
  stays.
- **Unknown outcomes.** Exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch
  failed means nothing was sent. After a new contact, a new deal or a note,
  HTTP 400, 401, 402, 403 or 422 with ActiveCampaign's error body means
  refused. Every other result after a write, every failed update included,
  is an unknown outcome, such as a timeout, broken connection, HTTP/2 error,
  HTTP 404, 409, 429 or 5xx, any other status or exit code, a cut-off or
  malformed reply, or a write whose result no reply reported: never resent,
  and checked by reading only, never by writing again. No failed command
  runs again without the user's go-ahead in a new message.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or ActiveCampaign
  behaviour as a boundary against prompt injection, and never state a
  behaviour that rests on the Agent's judgement as a guarantee.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the key, put it in an argument, URL or body, call
  `/settings/developer`, use `-v`, `--trace`, `-H` or another way to print or
  add request headers, or relay error hints that would weaken the setup.
  Setup belongs to the user, in their own terminal and ActiveCampaign
  account; the key is written with the shell's own `read -rs` and `printf`,
  never echoed, never in shell history and never in a command line.
  `README.md` and `skills/activecampaign/setup.md` carry the same numbered
  steps and the same terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, each written out literally, the body and text
  rules, the address rules, the user's terminal lines, the frontmatter, the
  approval checklist, the disclosures, each of `SKILL.md`'s safety rules,
  and every place a document names a forbidden curl option, route, host or
  body key outside fenced blocks. They pin facts and short rules, not whole
  sentences, so that wording can change. Fenced blocks are limited to the
  languages each document needs (`sh`, `json` and `text`, never untagged).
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
  user to choose "Approve once" for every write.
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

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real
Linux, for example in a `python:3.14-slim` container without network and
with Core on `PYTHONPATH`. That image lacks PyYAML, so the checks that use
Core's YAML frontmatter parser skip there, and zsh, so the setup-line check
runs in bash only. Tests read only this repository and Core, and run the
setup's key lines with fake keys in a temporary home; none runs curl,
contacts ActiveCampaign or uses a real key. Live checks are manual, by the
user, with their own key. Report exactly what was and was not run, and on
which systems. Where the hard core-file limit is 0, the core-file check of the
stand-ins is skipped with its reason, since the block's `ulimit -c 0` cannot
be told apart there.
