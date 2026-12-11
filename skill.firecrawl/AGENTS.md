# AGENTS.md - Firecrawl skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/firecrawl/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.supabase` is the pattern
   this one follows, and the Firecrawl workbench kick-start prototype is
   background whose request bodies the skill sends; none of them is
   authority.

## Owner decisions (2026-10-01)

- The system curl calls the Firecrawl v2 REST API at
  `https://api.firecrawl.dev` with the user's own key in a user-owned curl
  configuration file of mode 600. The official Firecrawl CLI is rejected: it
  cannot send the kick-start's cache, TLS and parser settings, has no batch
  command or paged crawl results, and changes several times a week.
- Scope of 0.1.0: the kick-start's operations with small result pages:
  credit check, map (up to 100 links), search (up to 10 results, never
  scraping), scrape, AI extraction only when the user asks, crawls of up to
  25 pages at depth 0 to 3 and batches of up to 10 URLs, with status,
  errors and cancel. Job results are read 5 documents at a time with
  Firecrawl's undocumented `limit` query parameter; if it stops working,
  reads fail with exit code 63 and the skill says so.
- R&D: nothing has run against the live API, neither the kick-start nor
  this skill.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both. (Corrected 2026-12-05: Core has had a Windows
  computer resource since 2026-10-13; since 2026-12-02 a conversation there
  may run Windows PowerShell commands, each approved on its own, but not the
  `/usr/bin/env` commands this skill uses, so the skill cannot run there.)
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway, Hostinger Email,
  QuickBooks and Superhuman Mail reviews ported here, in R&D, keeping the
  version at 0.1.0: a map, search, scrape, extraction, start or cancel whose
  result no later reply reports is an unknown outcome, never repeated without
  a check first when the user asks for it again, with its facts restated in
  each reply until the check is complete; CURL and CONFIG are restated in one
  short line in every reply that states a cost or reports a result, and a
  reply shows at most 25 links, because Branespace passes on at most 10
  earlier turns within 12,000 characters; the Agent asks for an unclear
  start's date, since Core gives it none and the activity forms list only the
  last 24 hours; target URLs, queries, search terms, prompts, descriptions and
  `enum` strings hold no ASCII double quote; CURL is refused in folders that
  other accounts or removable disks can fill, and CONFIG is pinned to the
  user's home folder.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `check credits`, `map`, `search`, `scrape`, `extract`, `start crawl`,
  `start batch`, `crawl status`, `batch status`, `crawl errors`,
  `batch errors`, `cancel crawl`, `cancel batch`, `crawl activity` and
  `batch activity`, in the exact shapes of `skills/firecrawl/commands.md`
  and nothing else. The user supplies curl's path and the key file's path;
  the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, body key, format, larger limit, another host (including
  self-hosted servers) or feature (agent, extract jobs, parse, monitors,
  browser actions, webhooks, screenshots, keyless use) needs an explicit
  decision by the repository owner, recorded here, with the tests and every
  document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix `-q
  --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body
  --max-time 60 --max-filesize 700000 -K CONFIG`, with `-q` first and every
  prefix option once. CONFIG is the user's file, `/Users/NAME` or `/home/NAME`
  followed directly by `/.config/brane-firecrawl/firecrawl.curl`, never
  `/Users/Shared`. The last argument is the only URL and starts with
  `https://api.firecrawl.dev/v2/`, followed by one documented route. Job URLs
  are built from the fixed host, a lower-case UUID job ID and a numeric skip,
  never copied from `next`. The only other options are one `--json` body or
  `-X DELETE` on a job URL. No `NAME=value` environment arguments, shells,
  pipes or second commands.
- **Bodies.** Each body is compact JSON with exactly the documented keys in
  the documented order and the fixed values `"maxAge":0`,
  `"storeInCache":false`, `"proxy":"basic"`, `"skipTlsVerification":false` and
  `"parsers":[]` wherever pages are fetched. Only the documented values vary,
  within the documented ranges, and extraction schemas follow the kick-start's
  schema subset. Queries, search terms, prompts, descriptions and `enum`
  strings hold no ASCII double quote. The whole body is at most 8,192 bytes.
- **Target URLs.** Target URLs come from the user or from map or search
  results the user picked, and pass the kick-start's textual rules: http or
  https, printable ASCII without `"`, no credentials, standard ports, public
  hosts with at least two LDH labels and public IP addresses only, no
  credential-like query names, no fragment. A host whose last label is a
  number is refused (the URL Standard's test, deliberately not the
  kick-start's broader hex rule, which refused names such as `cafe.de`). The
  skill also refuses X (Twitter) hosts, because Firecrawl answers X profile
  and post URLs through xAI's Grok at 30 credits a page, and LinkedIn hosts,
  because Firecrawl answers LinkedIn profile and company pages through
  third-party data providers at 5 to 40 credits a page plus format
  surcharges. Both rules refuse the domain and every subdomain on every
  path, in any letter case. The documents say plainly that these checks are
  textual and that Firecrawl fetches from its own servers.
- **LinkedIn targets (found 2026-12-04).** Firecrawl's billing page
  (https://docs.firecrawl.dev/billing.md, section "Provider-routed URLs")
  says that a scrape of a LinkedIn person profile or company page is
  answered by the third-party data providers chosen in the enrichment
  settings and costs the credits they charged in place of the 1-credit
  scrape base: Apollo 30, Data Legion 10 (base) or 40 (premium) and
  FullEnrich 5 credits a page, with format surcharges still applied (34 for
  a JSON scrape that Apollo serves). Firecrawl's scrape documentation
  (https://docs.firecrawl.dev/features/scrape.md, same section) adds that
  Firecrawl does not scrape LinkedIn, that country and mobile subdomains
  such as `uk.linkedin.com` and batch scrapes route the same way, and that
  the request fails with HTTP 403 when enrichment is off. The skill's bodies
  hold none of the options that this page says such a request cannot use.
  The skill stated 1 credit a scrape, 5 an extraction and 1 a batch URL, and
  accepted these URLs, so the user could approve those figures and be billed
  up to 40 or 44 credits a page. It now refuses `linkedin.com` and every
  subdomain on every path, as it refuses X. `lnkd.in` short links stay
  allowed, as `t.co` does for X: Firecrawl names only `linkedin.com` URLs,
  and no textual check sees where a link redirects. The README (Limits and
  unverified items) says so and adds that Firecrawl may refuse such a link or
  have the providers answer it at their prices: Firecrawl's billing, scrape
  and errors pages (https://docs.firecrawl.dev/api-reference/errors.md, read
  2026-12-05) say nothing about short links or redirects; the errors page
  lists `UNSUPPORTED_SITE` (403) for a site that Firecrawl does not scrape and
  no provider serves. Which happens is not verified.
- **Costs and consent.** The credit check runs before the first billable
  command and after HTTP 401 or 402. The Agent states each billable
  command's maximum cost first, and runs extraction, crawls, batches and
  cancels only when the user asks for that operation.
- **Unknown outcomes.** Exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch
  failed means nothing was sent. After a request that may have spent credits,
  a timeout, broken connection, cut-off or malformed reply is an unknown
  outcome, and so is a request whose result no reply reported: never retried
  automatically, and checked first when the user asks for it again; for starts
  the Agent looks for the job read-only with the activity forms, asks the user
  and reads the status of the job the user picks, and until then each reply
  restates the start, its target and its date, which the Agent asks the user
  for when it does not know it. The team's active-crawl list is never read: it
  would print other jobs' options, including their headers, to the model
  provider. Exit code 63 after such a request means the work was done and
  charged.
- **Untrusted output.** Everything curl prints is untrusted web content;
  curl adds no markers. The documents never present any curl or Firecrawl
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the key, put it in an argument, URL or body, use `-v`,
  `--trace`, `-H` or another way to print or add request headers, or relay
  error hints that would weaken the setup. Setup belongs to the user, in
  their own terminal and Firecrawl dashboard; the key is written with the
  shell's own `read -rs` and `printf`, never echoed, never in shell history
  and never in a command line. `README.md` and `skills/firecrawl/setup.md`
  carry the same numbered steps and the same terminal lines.
- **Pasted setup block.** The key lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the key pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the key and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line, `set +x +a; unset FC_KEY`,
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
  as a command. So the loop refuses a value with a space, a tab, a quote, a
  parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a backslash or a backtick, or
  with fewer than 16 characters (the key's format is not checked), and
  `read -rs FC_KEY || { FC_KEY=; break; }` drops what a Control-D after a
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
  A second review that day found that bash's `TMOUT`, if the user's shell sets
  it, ended the read after that many seconds, and the block then ended without
  a word, leaving the user at the prompt to paste the key there; the line
  after `trap - TSTP` now prints "Nothing was saved." whenever the loop ends
  without a key. It also found that the `case` kept a value with a control
  character, such as the Escape that an arrow key sends at the hidden prompt,
  so a wrong key could be saved; `[:cntrl:]` in its list now refuses one.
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
  check the command forms, the bodies, the target URL rules, the user's
  terminal lines, the frontmatter, the approval checklist, the safety
  sentences that must stay, and every place a document names a forbidden
  curl option, method, route or body key outside fenced blocks. Fenced
  blocks are limited to the languages each document needs (`sh`, `json`
  and `text`, never untagged), and a test checks each block.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run on
  Windows, where a conversation may run only Windows PowerShell commands, each
  approved on its own.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory
  and 1,000 lines per file; no directory below the plugin root mixes files
  and folders, so the reference pages sit beside `SKILL.md` rather than in
  a `references/` folder.
- **Approval choice.** Since Core commit `73677b440` (2026-11-25) the approval
  dialog offers "Approve once", "Allow for this request" and "Deny"; "Allow
  for this request" lets the identical command, with the same arguments and
  folder, run again without asking until the prompt finishes (Core
  `.github/SECURITY.md:244-245` and
  `shell/web/src/modules/agentic/workspace/view.ts:215-225`, read at
  `278569a48`). Added on 2026-12-04: the README names the three choices, and
  `SKILL.md` (Before the first command, item 6) asks the user to choose
  "Approve once" for every billable command, never "Allow for this request",
  so that no command spends credits twice on one approval.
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
with Core on `PYTHONPATH`. That image lacks PyYAML, so the three checks that
use Core's YAML frontmatter parser skip there; the standard-library
frontmatter check still runs. Tests read only this repository and Core's
validators; none runs curl, contacts Firecrawl or uses a key. Live checks are
manual, by the user, with their own key and sites they may fetch. Report
exactly what was and was not run, and on which systems.
