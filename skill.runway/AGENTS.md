# AGENTS.md - Runway skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/runway/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.hostinger_mail` is the
   pattern this one follows for curl, reviewed writes, unclear outcomes and
   the hardening of reviews, `skill.firecrawl` for paid credits, cost
   statements and asynchronous jobs with status and cancel, and the Runway
   Workbench kick-start prototype is background whose models and limits the
   skill keeps unless an owner decision below says otherwise; none of them
   is authority.

## Owner decisions (2026-10-15)

- The system curl calls Runway's developer API at
  `https://api.dev.runwayml.com/v1/` with the user's developer API key,
  sent as `Authorization: Bearer` from a user-owned curl configuration file
  of mode 600, and the fixed, visible header `X-Runway-Version: 2024-11-06`.
  Rejected: Runway's archived local MCP server (the key in an environment
  variable or a `.env` file, unmaintained), the hosted MCP server at
  `mcp.runwayml.com` (it spends the credits of a Runway app plan, runs only
  through mcporter on one platform, and its sign-in is not verified), the
  official SDKs and Runway's own skill scripts (they retry POSTs, which can
  bill a generation twice, and read the key from environment variables),
  and community tools. Runway has no official command-line tool, and
  OpenClaw has no Runway skill.
- Models: Gen-4 images (`gen4_image`, `gen4_image_turbo`), Gen-4 videos
  (`gen4_turbo` from an image, `gen4.5` from text or an image) and Veo 3.1
  videos (`veo3.1`, `veo3.1_fast`, from text or an image).
- Spend: no fixed limit per generation in the skill. Each generation's
  exact credit cost, and its price at $0.01 a credit, is shown in its
  review; one generation per agreement and approval; setup recommends a
  dedicated developer project with a small prepaid balance and auto-billing
  off as the hard stop, because Runway keys have no spend limit of their
  own.
- Cancel: included and guarded. Runway's one request
  `DELETE /v1/tasks/{id}` cancels an active task and deletes a finished one
  with its output. The skill sends it only for a task that a status read in
  the same Run, right before, showed `PENDING`, `THROTTLED` or `RUNNING`,
  after the user agreed to a review that names the deletion risk, and never
  sends it twice.
- R&D: nothing has run against the live Runway API, neither the kick-start
  nor this skill.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both, with curl only. (Corrected 2026-12-05: Core has
  had a Windows computer resource since 2026-10-13; since 2026-12-02 a
  conversation there may run Windows PowerShell commands, each approved on
  its own, but not the `/usr/bin/env` commands this skill uses, so the skill
  cannot run there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the QuickBooks review ported
  here, in R&D, keeping the version at 0.1.0: CURL is also refused under
  `/run/lock`, `/run/shm`, `/Library/Caches`, `/Library/AppStore` and the
  top-level folders whose names start with a dot, such as `/.vol`, which other
  accounts can fill or which lead into other folders; the tests find a claim
  that the skill must never make, such as one about spending limits, refunds
  or prompt injection, whatever else its sentence says, and accept the
  documents' placeholders only together, never mixed with real values.

Defaults chosen with those decisions: image links only as `https://` links
from the user's own message or from the user's own succeeded tasks, never
local files (no uploads; an image written into the body does not fit one
8,192-byte argument) and never links found in other content, of 13 to 2,048
characters of plain ASCII on a domain name without an IP address, port,
user name or fragment; outputs reported verbatim as links that the user
opens, never fetched or downloaded; the key file holding only the
`Authorization` line; ORG before each review and again right before each
generation, USAGE with `{}` on request, and at most 3 reads of one task in
a Run, never in a loop; compact JSON bodies in a fixed key order per model
and endpoint, in which only the prompt, the ratio, the duration, Veo's
audio (always sent), an optional seed from 0 to 4294967295 and the image
links and tags vary, and never `contentModeration` or any other key; a
prompt of at most 1,000 UTF-16 code units of plain text without hidden
characters, padding or runs of three spaces or line breaks; the whole body
at most 8,192 bytes; lower-case tags only, because Runway's OpenAPI
document allows no capital letters; a dated cost table, with `gen4_image`
at its higher 1080p price because which ratios cost 720p is not verified,
and Runway's own `estimatedCost` reported after a generation; one
generation per agreement and approval, never repeated for a different
result and never rephrased around moderation; curl 7.83.0 or newer and
`--max-time 90`; and CONFIG pinned to the user's home folder, as in
`skill.superhuman_mail`.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms: `ORG`, `USAGE`,
  `TASK`, `IMAGE`, `TEXT_VIDEO`, `IMAGE_VIDEO` and `CANCEL`, in the exact
  shapes of `skills/runway/commands.md` and nothing else. The user supplies
  curl's path and the key file's path; the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, model, body
  key or value, curl option, header, larger limit, another API version,
  another host or a feature (uploads, other output formats, moderation
  settings, negative prompts, deleting finished tasks, fetching outputs, the
  MCP servers, the SDKs) needs an explicit decision by the repository
  owner, recorded here, with the tests and every document updated in the
  same change. So does any change of a price in the cost table.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS
  --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG -H
  X-Runway-Version: 2024-11-06`, with `-q` first and every prefix option
  once. CONFIG is the user's file, `/Users/NAME` or `/home/NAME` followed
  directly by `/.config/brane-runway/runway.curl`, never `/Users/Shared`.
  Then comes exactly one URL for a read, exactly `--json`, one body and one
  URL for the usage read or a generation, or exactly `-X`, `DELETE` and one
  task URL for a cancel. The URL is the last argument, starts with exactly
  `https://api.dev.runwayml.com/v1/` and is one of the documented URLs
  character for character, with only a task ID of 36 lower-case
  hexadecimal digits and hyphens filled in; it never holds `[`, `]`, `{` or
  `}`. No `NAME=value` environment arguments, shells, pipes or second
  commands.
- **Bodies.** The usage read sends exactly `{}`. Each generation's body is
  compact JSON with exactly the keys of one documented line for its
  endpoint and model, in the documented order, and an optional `seed` last:
  ratios, durations and frames per model as documented, `audio` always
  sent for Veo, tags of 3 to 16 lower-case letters, digits and `_` starting
  with a letter, none twice, and image links as above. Prompts have no
  invisible characters, no ASCII double quote, no space or line break at
  their edges and no three spaces or three line breaks in a row. The
  prompt and the image links together hold at most about 3,000 characters,
  and the whole body is at most 8,192 bytes.
- **Generations.** Only when the user asks, after the user agrees to the
  exact request, model, prompt, settings, image links and cost, and right
  after an ORG read that shows the balance still covers the cost; one
  generation per approval. Success is exit code 0 with an `id`; exit
  code 2, 6, 7, 26, 35, 60, 126 or 127 or launch failed means nothing was
  sent; HTTP 400, 401, 403 or 429 with Runway's error body means refused;
  everything else is an unknown outcome: never resent, no other generation
  in that Run, checked by the user in the developer portal's Request
  History, a changed balance being only a weak hint; an agreed generation
  whose result no reply reported is an unknown outcome too.
- **Blocked requests (found 2026-12-04).** Never sending a blocked prompt
  with the same image links again needs the blocked request, which a later
  turn may see only in a summary. So every reply that shows a review or
  reports a result restates each request that moderation blocked in one
  short line (request, model, the prompt's length and first 100
  characters, each image link's host and last path part); without the full
  prompt, the same length and start count as the same prompt; and when a
  summary mentions a block whose request and line are both gone, the Agent
  asks the user to confirm that a new prompt or image links differ before
  any review. This only narrows the skill.
- **Cancels.** Only for a task the user asked to cancel, right after a
  TASK read in the same Run that shows it `PENDING`, `THROTTLED` or
  `RUNNING`, after a review that names the deletion risk; never twice, and
  never for a finished task.
- **Output links.** Reported verbatim with their expiry; never fetched,
  downloaded or given to curl as its URL, which would send the key to their
  host; used only as image links in a generation's body.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or Runway
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the key, put it in an argument, URL or body, use `-v`,
  `--trace` or another way to print request headers, add any other header,
  or relay error hints that would widen access, such as another key. Setup
  belongs to the user, in their own terminal and Runway's developer portal;
  the key is written with the shell's own `read -rs` and `printf` after a
  check of its shape, never echoed, never in shell history and never in a
  command line. `README.md` and `skills/runway/setup.md` carry the same
  numbered steps and the same terminal lines.
- **Pasted setup block.** The key lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the key pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the key and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line, `set +x +a; unset RW_KEY`,
  keeps a shell that traces commands from showing the key and one that exports
  every variable or already exports the name from handing it to `rm` and
  `chmod`. Its second line, `set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`,
  turns off job control in the block and makes it ignore Control-Z (added
  2026-12-10, after reviews the same day): a block stopped at the prompt and
  resumed with `fg` went on waiting in `read -rs` with the terminal's echo
  back on, so a key pasted then showed on the screen. `set +m` comes first
  because zsh with `POSIX_JOBS` leaves job control on in the block, and then
  refuses the trap and ends the block before it asks. `trap - DEBUG` drops a
  DEBUG trap inherited from a bash with `functrace` or `extdebug`
  (bash-preexec can set them): in bash 5.1 and 5.2 (not 5.3) such a trap gave
  the terminal back to the user's shell after `mkdir` and `chmod`, so the
  block still asked but `read -rs` was stopped (SIGTTOU), and the key pasted
  then ran in the user's shell. In any bash, the line also keeps such a trap
  from seeing the key, which `$_` holds once the `printf` that saves it has
  run. The file is written only when a key was entered (Control-D at the
  prompt keeps an old file as it was), with `rm -f`, then `>|`, then
  `chmod 600`: an old file or a link in its place is removed rather than
  written through, and `noclobber` does not stop the write. The key is read in
  a loop that shows a prompt and asks again after an empty line, and the user
  presses Return after pasting the block and pastes the key only when asked:
  zsh with bracketed paste, the macOS default, waits for that Return, while
  bash 3.2 runs a block that ends in a line break at once and would otherwise
  take the Return as an empty key. Since a review of 2026-12-10, the loop also
  asks again after anything that cannot be the key: with Control-Z ignored,
  `fg` and Return typed at the prompt became the key, and a second paste of
  the block gave the loop its own lines one by one, so the key pasted next ran
  as a command. So the `case` that checks the key runs in the loop, written
  with `[^...]`, since the block holds no `!` for history expansion to take,
  and `read -rs RW_KEY || { RW_KEY=; break; }` drops what a Control-D after a
  paste without Return hands over. The same review added `trap - TSTP` after
  the loop: in zsh, Control-Z during a command that the block ran under the
  trap, such as `rm`, left the block neither stopped nor finished. A review
  the same day found a limit of macOS's bash 3.2: once the user's shell has
  run any `trap` naming TSTP, the block's `trap '' TSTP` has no effect, and no
  `trap` form overrides it, so Control-Z at the prompt stops the block and
  after `fg` the key shows as it is pasted (checked on a pty with a fake key;
  bash 5 and zsh are not affected). A second paste of the block, which ran the
  trap line in the user's shell, was the block's own way into that state, and
  the check in the loop closes it; the rest is a known limit, recorded in
  setup.md and the README, which also tell the user that Control-Z does
  nothing at the prompt and Control-C cancels. A review the same day found
  that, with core files on in the user's shell, Control-\ while the block ran
  a command after the read ended its subshell with a core file holding the key
  in the current folder (seen with bash 5.2 on Linux); `ulimit -c 0` at the
  end of the second line turns core files off for the block and its commands.
  With bash's `nocasematch` option set, the `case` also lets through capital
  letters in `key_` and in the hexadecimal digits, and a Kelvin sign for the
  k, which match there, as setup.md and the README say. A second review that
  day found that bash's `TMOUT`, if the user's shell sets it, ended the read
  after that many seconds, and the block then ended without a word, leaving
  the user at the prompt to paste the key there; the line after `trap - TSTP`
  now prints "Nothing was saved." whenever the loop ends without a key.
  `tests/test_setup.py` runs the lines with fake keys in bash and zsh, with
  `xtrace` and `allexport` on, under `noclobber` with an old file, a read-only
  file, a link or a folder in the file's place, in bash with `TMOUT` set while
  no key comes, and pastes them on a pseudo-terminal that acts like a terminal
  (bracketed-paste markers only while the shell has turned that mode on,
  Return as CR) in bash without bracketed paste (3.2 on macOS; also with a
  DEBUG trap under `functrace` or `extdebug`; with it where bash is 4.4 or
  later), in zsh 5.9 with and without bracketed paste and with `POSIX_JOBS`,
  with LF and CR line breaks and with and without the last one, once pressing
  Control-Z at the prompt and typing `fg` before pasting the key, once pasting
  the block a second time before it, once pressing Control-C or Control-D
  after pasting it, once pressing Control-Z while a stand-in for `rm` runs
  after the read and, where core files go to the current folder (in a
  container, that depends on the Docker host's core_pattern, which is `core`
  on Docker Desktop), once pressing Control-\ there. That stand-in ignores
  Control-Z, so only the block's shell stops: when a zsh 5.9 subshell and its
  child both stop, `fg` now and then resumes the subshell first, which then
  spins at full CPU without reaping the child, with or without the block's
  traps (a race in zsh, reproduced every time by resuming the subshell before
  the child; Control-C ends it). The stand-in also leaves no core file:
  Control-\ reaches it too, and of two dumps to `core` at once one can fail,
  which could be the block's. A test keeps the block within 1,024 bytes:
  without bracketed paste, macOS's bash 3.2 now and then garbled a longer
  pasted block. After Control-D the block prints "Nothing was saved." on a
  line of its own, and after Control-C nothing; the test looks for that line,
  since the echo of the pasted block shows the words too. Reviews later that
  day found more. The last line ran its commands after `&&`, so a block that
  ended without a key ended with status 1, which closes a shell that has
  `errexit` on; they now run in a group after `||`, so a block that reaches
  that line without a key ends with status 0 and still fails when the file
  cannot be written (under `errexit`, a failing `mkdir` or `chmod`, as when
  `~/.config` is a file, still ends the block with status 1 before it asks;
  checked with bash 3.2 and zsh 5.9). The group calls `command rm`, which
  skips an alias or a function named `rm` that might leave an old file or a
  link in place. A key pasted without Return before bash's `TMOUT` ended the
  read stays on the shell's command line, shown, where Return would run it and
  keep it in the history (checked on a pty with bash 3.2 and 5.2 and a fake
  key; zsh is not affected), so the README and setup.md tell the user to drop
  it with Control-C, not Return, and to paste the block again: Control-U would
  keep it in bash's kill ring, from which Control-Y brings it back, even
  prompts later, and Return then runs it into the history (checked the same
  way). Giving `read` a timeout of its own would keep `TMOUT` from ending it,
  but `TMOUT` is an idle-logout control that an administrator sets, often
  read-only, and a terminal left at the hidden prompt for that long, where
  Control-C gives a live shell, is what it exists to prevent, so the block
  leaves it alone. In ksh, `read -rs` shows the line and saves it in the
  history (checked with macOS's ksh 93u+ and a fake key), so the README and
  setup.md say that the block is for bash and zsh. After `bg` instead of `fg`,
  the zsh race above can leave the block spinning in the background, where
  `kill` with its job number ends it, as the README and setup.md now say. In
  zsh, `ulimit -c 0` lowers only the soft limit for core files. The tests now
  also run the key lines under `errexit` and `nounset`, and under `noclobber`
  with a function named `rm` that must not run; the DEBUG trap of the bash
  variants appends `$_` to a file, which must exist, and no file but the saved
  one may hold the key, which fails without `trap - DEBUG` in any bash (under
  functrace; with extdebug alone, bash 3.2 does not pass the trap to the
  block); and the stand-in records the soft limit for core files that it
  inherits, which must be 0 although the shell's own is one block where the
  hard limit is unlimited (elsewhere, as on hardened hosts whose hard limit is
  0, the test skips that check): a stand-in that turns its own core files off
  cannot show that the block's `ulimit -c 0` reaches the commands it runs.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the URLs, the bodies and their value rules, the
  cost table, the user's terminal lines, the frontmatter, the approval
  checklist, the safety sentences pinned in `tests/test_sentinels.py`, the
  limits that every document states, every fenced block, and every place a
  document names a forbidden curl option, route, host, model or body key
  outside fenced blocks. Fenced blocks are limited to the languages each
  document needs (`sh`, `json` and `text`, never untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands, each
  approved on its own.
- **Files.** Printable ASCII and LF only, no trailing spaces, and prose
  wrapped at 78 columns. At most 15 entries per directory and about 650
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
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core
on `PYTHONPATH`. That image lacks PyYAML, so the three checks that use
Core's YAML frontmatter parser skip there; the standard-library frontmatter
check still runs. Tests read only this repository and Core's validators;
none runs curl, contacts Runway or uses a key. Live checks are manual, by
the user, with their own key and a small prepaid balance. Report exactly
what was and was not run, and on which systems.
