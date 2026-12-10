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
which systems.
