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
  already exports these names from handing it to `rm` and `chmod`. The key is
  read in a loop that prompts and asks again after an empty line, and the user
  presses Return after pasting the block: zsh with bracketed paste (the macOS
  default) waits for that Return, while bash 3.2 runs a block that ends in a
  newline at once and would otherwise take the Return as an empty key. A test
  pastes the block on a pseudo-terminal in bash 3.2.57 and zsh 5.9, with and
  without bracketed paste, checks what the shell still holds afterwards, and
  once more presses Control-C after pasting the key; it types and pastes a
  little at a time while it reads the screen, as a terminal does, because one
  write larger than the pty's input queue (about 1 KiB on macOS) deadlocks
  with zsh without bracketed paste. Another runs the lines with the shell's
  `xtrace` and `allexport` options on and these names already exported.
  `README.md` and `skills/deepl/setup.md` carry the same numbered steps and
  the same terminal lines.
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

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real
Linux, for example in a `python:3.14-slim` container without network and
with Core on `PYTHONPATH`. That image lacks PyYAML, so the checks that use
Core's YAML frontmatter parser skip there, and zsh, so the setup-line check
runs in bash only. Tests read only this repository and Core, and run the
setup's key lines with fake keys in a temporary home; none runs curl,
contacts DeepL or uses a real key. Live checks are manual, by the user, with
their own key. Report exactly what was and was not run, and on which
systems.
