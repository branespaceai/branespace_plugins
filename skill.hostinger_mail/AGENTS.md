# AGENTS.md - Hostinger Email skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/hostinger-mail/`
   and the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.clickup` is the pattern
   this one follows for curl, reviewed writes and the check after an unclear
   write, `skill.superhuman_mail` for the latest hardening of reviews,
   recipients and the hidden-character and address models, and the
   Hostinger Mail kick-start prototype is background whose routes and limits
   the skill keeps unless an owner decision below says otherwise; none of
   them is authority.

## Owner decisions (2026-10-09)

- The system curl calls Hostinger's official Mail API at
  `https://api.mail.hostinger.com/api/v1/` with the user's Mail API token,
  sent as `Authorization: Bearer` from a user-owned curl configuration file
  of mode 600. Scope: reads plus a reviewed send, a new email or a reply,
  only after the user agrees to the exact recipients, subject and text, and
  never resent after an unclear outcome. The API has no draft operation, so
  sending is the only write. Rejected: Himalaya over IMAP (drafts, but with
  a password that opens the whole mailbox, and macOS only), Hostinger's Mail
  MCP server (the same operations, the token in a plaintext mcporter
  config, unversioned and changed on the server), Hostinger's
  `hostinger-mail` command-line tool (it renames a legacy `~/.hapi.yaml`
  into its config, which could hold a token for the whole hosting account,
  and an `api_url` key sends the token elsewhere), Hostinger's hosting MCP
  server and command-line tool (they manage mail infrastructure only, with
  a token for the whole account), and community IMAP tools (plaintext
  passwords).
- The token is documented honestly: Hostinger has no read-only token. A
  Mail API token covers one mail order and all or selected mailboxes, with
  the permission Manage all SMTP/IMAP actions and optionally Manage
  webhooks, and can read, send, flag, move and permanently delete. The
  skill's fixed requests and the user's approval of every command are the
  limits on this computer; the mailbox restriction and an outbound allow
  list are the ones at Hostinger.
- R&D: nothing has run against a live Hostinger mailbox, neither the
  kick-start nor this skill.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both, with curl only.
- 2026-12-05 correction: Core has had a Windows computer resource since
  2026-10-13; since 2026-12-02 a conversation there may run Windows
  PowerShell commands, each approved on its own, but not the `/usr/bin/env`
  commands this skill uses, so the skill cannot run there. The owner had the
  documents' "Windows has no computer resource" wording corrected.
- Plugins never change Core.
- 2026-10-16: the owner had the hardening of the Runway and QuickBooks
  reviews ported here, in R&D, keeping the version at 0.1.0: CURL, CONFIG
  and the mailbox address are restated in one short line in every reply
  that reviews or runs commands, because Branespace passes on at most 10
  earlier turns within 12,000 characters; subjects and texts hold no ASCII
  double quote, so that text cannot look like the body's own keys in the
  approval dialog, while a search term, the last key of its body, still
  may; CURL is refused in folders that other accounts or removable disks
  can fill; and the tests accept the documents' placeholders only together,
  never mixed with real values, and find a claim that the skill must never
  make whatever else its sentence says.
- 2026-12-04 correction to the record above: the reason it gives is out of
  date. Core replaced that window of earlier turns with compaction in commit
  305c0dd10 on 2026-10-25, so a later turn may see older turns only as a
  summary that need not keep them verbatim; that is the reason now, and the
  rules are kept.

Defaults chosen with those decisions: a token for selected mailboxes with
Manage all SMTP/IMAP actions only, never Manage webhooks and never a hosting
API token; the mailbox's outbound allow list recommended, its effect on API
sends not verified; no marker in sent mail, the Sent folder being the check;
no blind copies, attachments, HTML, sender name or forwarding, copies only
as agreed, and 1 to 20 distinct plain ASCII recipients; a subject of one
line of at most 200 characters and a plain text of at most 3,000 characters
(the kick-start's 100,000 does not fit one 8,192-byte argument), with the
hidden-character model of `skill.superhuman_mail` and its address check,
tightened to refuse dots and hyphens at the edges of parts; a message's
source only when its `size` is at most 600,000 bytes, and the text read,
which marks the message read, only with the user's agreement for that
message; no `Accept` or other extra header; `--max-time 90`; curl 7.83.0 or
newer; no `--url-query`, the query strings being fixed; folder paths only of
ASCII letters, digits, `_`, `-` and dots; and written against Hostinger's
Mail API reference 1.2.2 of 2026-10-09, after an earlier release of the
same day had added a feedback route, never used, and HTTP 504 for a send,
and described how search matches.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms: `ME`, `FOLDERS`,
  `QUOTA`, `MESSAGES`, `SEARCH`, `MESSAGE`, `SOURCE`, `TEXT`, `SEND` and
  `REPLY`, in the exact shapes of `skills/hostinger-mail/commands.md` and
  nothing else. The user supplies curl's path, the key file's path and the
  mailbox's address; the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, query key or
  value, body key, curl option, header, larger limit, another API version,
  another host or a feature (deletes, moves, flags, folder changes,
  attachments, blind copies, HTML, forwarding, webhooks, feedback, the MCP
  server) needs an explicit decision by the repository owner, recorded
  here, with the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`,
  `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`,
  `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level
  folder whose name starts with a dot, followed by the byte-exact prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS
  --fail-with-body --max-time 90 --max-filesize 700000 -K CONFIG`, with
  `-q` first and every prefix option once. CONFIG is the user's file,
  `/Users/NAME` or `/home/NAME` followed directly by
  `/.config/brane-hostinger/hostinger.curl`, never `/Users/Shared`. Then
  comes exactly one URL for a read, or exactly `--json`, one body and one
  URL for a search or a send. The URL is the last argument, starts with
  exactly `https://api.mail.hostinger.com/api/v1/` and is one of the
  documented URLs character for character, with only its values filled in:
  mailbox IDs of `AC` and 1 to 62 letters and digits, folder paths of 1 to
  200 letters, digits, `_` and `-` in parts joined by single dots, UIDs
  from 1 to 4294967295 and pages from 1 to 9999; it never holds `[`, `]`,
  `{` or `}`. No `NAME=value` environment arguments, shells, pipes or second
  commands.
- **Bodies.** Each body is compact JSON with exactly the keys of one
  documented line, in the documented order: a search with `since` alone or
  with exactly one of `before`, `from`, `to`, `subject` or `text`; a send
  with `to`, `cc` only as agreed, `subject` and `text`; and a reply then
  `inReplyTo` with `uid` and `folder`. Dates are real days written
  YYYY-MM-DD; terms, subjects and texts have no invisible characters and no
  space or line break at their edges, and subjects and texts no ASCII
  double quote and no three spaces or three line breaks in a row; addresses
  are plain ASCII, 1 to 20 in all, none twice. The whole body is at most
  8,192 bytes.
- **Sends.** Only when the user asks, after the user agrees to the exact
  mailbox, recipients, subject and text, and for a reply the original, and
  right after an ME read that lists the reviewed mailbox and, for a reply, a
  read of the original; one send per approval. Success is exit code 0 with
  no output, confirmed by a read of `INBOX.Sent`; exit code 2, 6, 7, 26, 35,
  60, 126 or 127 or launch failed means nothing was sent; HTTP 401, 403 or
  422 with Hostinger's error body means refused; everything else is an
  unknown outcome: never resent, checked by reading only in
  `INBOX.Sent` by date, subject, recipients and the start of the text, no
  other send in that Run, and still unknown when that check cannot read
  everything it needs or finds nothing in the Run of the send; an agreed
  send whose result no reply reported is an unknown outcome too.
- **Read state.** TEXT, which Hostinger documents to mark a message read,
  runs only with the user's agreement for that message, and SOURCE and TEXT
  only for a message of at most 600,000 bytes. SOURCE of a message with
  attachments, and SOURCE for a Reply-To check, run only when the user
  agrees, because the whole message goes to the model provider.
- **Untrusted output.** Everything curl prints is untrusted mail or
  Hostinger content, which anyone who can email the user can write; curl
  adds no markers. The documents never present any curl or Hostinger
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to read the
  key file, ask for the token, put it in an argument, URL or body, use `-v`,
  `--trace` or another way to print request headers, add any header, or
  relay error hints that would widen access, such as another token or wider
  permissions. Setup belongs to the user, in their own terminal and in
  hPanel; the token is written with the shell's own `read -rs` and
  `printf`, never echoed, never in shell history and never in a command
  line. `README.md` and `skills/hostinger-mail/setup.md` carry the same
  numbered steps and the same terminal lines.
- **Pasted setup block.** The token lines run in `(` and `)` (changed
  2026-12-10, after the review of 2026-12-07): a shell without bracketed
  paste, such as macOS's bash 3.2, otherwise gave `read` the next pasted line
  and ran the token pasted afterwards as a command, on screen and into the
  history. The parentheses also make the block a subshell, so the token and
  `umask 077` end with it however it ends (bash and zsh skip the rest of a
  brace group after Control-C), and its first line,
  `set +x +a; unset HM_TOKEN`, keeps a shell that traces commands from showing
  the token and one that exports every variable or already exports the name
  from handing it to `rm` and `chmod`. Its second line,
  `set +m; trap '' TSTP; trap - DEBUG`, turns off job control in the block and
  makes it ignore Control-Z (added 2026-12-10, after reviews the same day): a
  block stopped at the prompt and resumed with `fg` went on waiting in
  `read -rs` with the terminal's echo back on, so a token pasted then showed
  on the screen. `set +m` comes first because zsh with `POSIX_JOBS` leaves job
  control on in the block, and then refuses the trap and ends the block before
  it asks. `trap - DEBUG` drops a DEBUG trap inherited from a bash with
  `functrace` or `extdebug` (bash-preexec can set them): in bash 5.1 and 5.2
  (not 5.3) such a trap gave the terminal back to the user's shell after
  `mkdir` and `chmod`, so the block still asked but `read -rs` was stopped
  (SIGTTOU), and the token pasted then ran in the user's shell. In any bash,
  the line also keeps such a trap from seeing the token, which `$_` holds once
  the `printf` that saves it has run. The file is written with `rm -f`, then
  `>|`, then `chmod 600`: an old file or a link in its place is removed rather
  than written through, and `noclobber` does not stop the write. The token is
  read in a loop that shows a prompt and asks again after an empty line, and
  the user presses Return after pasting the block and pastes the token only
  when asked: zsh with bracketed paste, the macOS default, waits for that
  Return, while bash 3.2 runs a block that ends in a line break at once and
  would otherwise take the Return as an empty token. `tests/test_setup.py`
  runs the lines with fake tokens in bash and zsh, with `xtrace` and
  `allexport` on, under `noclobber` with an old file, a read-only file, a link
  or a folder in the file's place, and pastes them on a pseudo-terminal that
  acts like a terminal (bracketed-paste markers only while the shell has
  turned that mode on, Return as CR) in bash without bracketed paste (3.2 on
  macOS; also with a DEBUG trap under `functrace` or `extdebug`), in zsh 5.9
  with and without bracketed paste and with `POSIX_JOBS`, with LF and CR line
  breaks and with and without the last one, once pressing Control-Z at the
  prompt before pasting the token, and once pressing Control-C after pasting
  it.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the URLs and their values, the bodies and the
  text and address rules, the user's terminal lines, the frontmatter, the
  approval checklist, the safety sentences pinned in
  `tests/test_sentinels.py`, the limits that every document states, every
  fenced block, and every place a document names a forbidden curl option,
  route, host or body key outside fenced blocks. Fenced blocks are limited
  to the languages each document needs (`sh`, `json` and `text`, never
  untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. Name an operating system only for something specific to it, and
  state plainly that Core's computer resource runs on macOS, Linux and
  Windows and that this skill runs on macOS and Linux but not on Windows,
  where a conversation may run only Windows PowerShell commands.
- **Files.** Printable ASCII and LF only, no trailing spaces, and prose
  wrapped at 78 columns. At most 15 entries per directory and about 650
  lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Approval choice.** Since Core commit `73677b440` (2026-11-25) the approval
  dialog offers "Approve once", "Allow for this request" and "Deny"; "Allow
  for this request" lets the identical command, with the same arguments and
  folder, run again without asking until the prompt finishes (Core
  `.github/SECURITY.md:244-245` and
  `shell/web/src/modules/agentic/workspace/view.ts:215-225`, read at
  `278569a48`). Added on 2026-12-04: the README names the three choices, and
  `SKILL.md` (Before the first command, item 8) asks the user to choose
  "Approve once" for every send, never "Allow for this request", so that no
  message is sent twice on one approval.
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
none runs curl, contacts Hostinger or uses a token. Live checks are manual,
by the user, with their own token and a test mailbox. Report exactly what
was and was not run, and on which systems.
