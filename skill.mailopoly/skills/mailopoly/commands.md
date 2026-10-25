# Mailopoly skill command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument, `/usr/bin/python3`, as
  the program.
- `arguments`: literal argv entries. No shell parses them, so quotes, spaces,
  `$`, `;` and newlines inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR), which is the turn's `work` folder.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. The
scripts read only `HOME`, to find their files, and `PWD`: `HOME` must be the
account's home folder, and for `review`, `draft` or a terminal-only word
`PWD` must name the real working folder. Never add `NAME=value` arguments.

Limits per command: at most 8,192 bytes per argument; stdout is cut off at
786,432 bytes, and the scripts print less than 65,536; Branespace stops a
command after 120 seconds. A script aims to stop after 90 seconds, starts no
request with less than 15 seconds left and no tool call with less than 30,
and makes at most 10 requests (8 for `reconcile`). Each command also uses one
unit of the Run's computer allowance (often 16).

Placeholders: WORKSPACE is this skill's `workspace_path` from its own read,
and WORK_DIR is the plan's working directory. In a tail, TOOL, ARGS, STAMP,
CODE and RECEIPT_ID are values you fill in, as SKILL.md says.

## Fixed prefix

Every command starts with these five arguments, in this order, each exactly
once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The system's Python 3.9 or later, by its fixed path. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` runs in the process that holds a token. |
| `-B` | Writes no bytecode into the skill copy. |
| `WORKSPACE/mailopoly_read.py`, `WORKSPACE/mailopoly_review.py` or `WORKSPACE/mailopoly_draft.py` | This skill's own entry script, never a path from anywhere else. It loads the skill's other files from its own folder by explicit path. |

Before it loads OpenSSL, touches any file or uses the network, each script
checks all three flags and the Python version (exit code 2, `bad_prefix`),
that none of `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`,
`OPENSSL_CONF_INCLUDE`, `OPENSSL_MODULES`, `OPENSSL_ENGINES` or
`DEVELOPER_DIR`, and no variable whose name starts with `LD_` or `DYLD_`, is
set (exit code 2, `unexpected_environment`, naming the variable, never its
value), that it runs on a POSIX system, such as macOS or Linux
(`unsupported_platform`), and that `HOME` is the account's home folder
(`unexpected_environment`, `HOME`). For `review` and `draft` it also checks
the turn-folder rule: the folder is a turn's `work` folder, `PWD` names that
same folder, and the script is that turn's own copy (`bad_cwd`). Branespace
sets `PWD` to the folder it chose, while `/usr/bin/env -C` or a wrapper's
`cd` moves a command without it.

## Values

Options follow the command word, each once, in the order shown, written
`--name=value`. The scripts refuse a repeated option, an abbreviation, a split
`--name value`, a positional argument or anything else (exit code 2,
`bad_arguments`, with `option` and, for a broken value, `rule`: `shape`,
`range`, `length`, `json`, `depth`, `characters`, `mixed_scripts`,
`key_not_allowed` or `schema`).

- TOOL: 1 to 128 letters, digits, `_`, `.` and `-`.
- ARGS: one JSON object, UTF-8, with no duplicate key, NaN, Infinity,
  integer of more than 40 digits or lone surrogate: at most 4,096 bytes,
  nesting depth 8 and 64 items per array for `read`; at most 6,144 bytes,
  depth 4 and 20 items per array for `review` and `draft`. Integers lie
  within plus or minus 9,007,199,254,740,991. Whitespace and key order do not
  matter: everything is compared and hashed in canonical form.
- Strings of a read, keys included: at most 1,000 characters each, no control
  character at all (no LF, CR or TAB), no format, private-use, surrogate,
  unassigned, line or paragraph separator character, no invisible character
  and no space other than the plain space. Letters of any alphabet are allowed.
- Strings of a draft, keys included: NFC, LF as the only control character,
  the same other rules, no space or LF at either end, no line ending in a
  space and no three spaces or three LF in a row, because the review's fenced
  blocks do not wrap; no word may mix letters of two look-alike alphabets
  among Latin, Cyrillic, Greek, Armenian, Cherokee, Coptic and the fullwidth,
  halfwidth and mathematical forms (`mixed_scripts`); a word is a run of
  letters, digits and `_`. All strings of a draft together hold at most 3,000
  characters. Written as canonical JSON with `\uXXXX` escapes, as the request
  carries them, the arguments hold at most 16,000 bytes (`length`), so each
  character outside ASCII counts six bytes, or twelve above U+FFFF.
- After the catalog is read: every key must be one the user allowed for the
  tool (`key_not_allowed`), and the value must fit the tool's schema
  (`schema`, with `keyword` and `at`, the JSON pointer of the value).
- STAMP: `d-` and 32 lowercase hex digits, from the review.
- CODE: 10 characters of `A-Z` and `2-7`, from the review.
- RECEIPT_ID: 16 lowercase hex digits.

## 1. Check the setup

Contacts nobody and creates nothing. It reads the sign-in files to check
them, but never prints or sends a value.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_read.py", "check"], "cwd": "WORK_DIR"}
```

Output `data`: `python`, `isolated`, `no_site`, `dont_write_bytecode`,
`utf8_mode`, `ssl_library`, `ca_certificates`, `tls_minimum`, `credential`
(`ok`, `missing`, `unsafe`, `invalid` or `signin_required`), `marker_reason`
(`refresh` or `reflected` with `signin_required`, else null), `registration`
(`ok`, `missing`, `unsafe` or `invalid`), `scopes`, `scope_source` (`granted`,
`requested` or null), `send_unticked` (true, false or null), `token_cached`
(a cached token passes the use rule now), `local_key` (`ok`, `missing` or
`unsafe`), `state_folder` (`ok`, `missing` or `unsafe`), `activated` (counts
per category, or null), `unresolved_drafts`, `blocked` and `uncertain_reads`
(a count of notes, or null). Exit code 0 when the credential and the
registration are usable, otherwise 3 with the same `data`.

## 2. List the tools

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_read.py", "tools"], "cwd": "WORK_DIR"}
```

The token step, one session and every catalog page; no tool call. Allowed
during a block. Output `data`: `session` (`protocol_version`, `server` with
`name` and `version`, `capabilities`, `session_id`, `instructions_chars` and
`closed`), `token` (`scopes`, `scope_source`, `refreshed`, `rotated`,
`expires_in_seconds`), `catalog` (`tools`, `pages`, `admissible`, `refused`,
`unnamed`, the names that break the rules), `rows` and `blocked`. Each row,
in Mailopoly's order: `name` (null for a name that breaks the rules, and for
one the scrub would change, such as a name that looks like a link, which then
puts `name` in `redacted`), `hash` (its first 16 hex digits),
`admission` (`ok`, `refused`, or `needs_statement` for a read tool without
annotations), `reasons`, `activated`, `read_only_basis`, `activation_current`,
`annotations`, `title` and `preview`, cut at 80 and 240 printed characters,
`cut` and `redacted`. `admission` is for the activated category, or else for
`draft` when the name passes the draft rule and `read` otherwise. Previews
shrink, then disappear, before rows are dropped from the end.

## 3. One tool

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_read.py", "describe", "--tool=TOOL"], "cwd": "WORK_DIR"}
```

Output `data`: `tool` (`name`, null when the scrub would change it, with
`/tool/name` in `redacted`, `title`, `description` cut at 6,000 printed
characters, `hash`, `admission`, `reasons`, `activated`, `keys`,
`annotations`, `task_support`, `read_only_basis`, `input_schema` with every
key and string scrubbed and strings cut at 300 printed characters,
`output_schema`: `supported`, `none` or the reason it is not, `cut` and
`redacted`), `session`, `token` and `blocked`. An unknown name is exit code
6, `tool_unknown`.

## 4. Read with one tool

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_read.py", "read", "--tool=TOOL", "--args=ARGS"], "cwd": "WORK_DIR"}
```

In order, sending nothing first: the values; the sign-in files and the
`read` scope (`scope_missing`); the block (`calls_blocked`); the activation
as `read` (`not_activated`, `wrong_category`) and the allowed keys. Then the
token step, the session and every catalog page; the tool again: present
(`tool_missing`), the same hash (`descriptor_changed`), admissible now
(`tool_refused`) and the arguments within its schema; one `tools/call`, never
retried; the reflection check; the result; `DELETE`.

Output `data`: `tool`, `hash`, `source` (`structured`, `text_json` or
`text`), `result` or `text`, `blocks` (other content, summarized: `image` and
`audio` with `mime_type` and `bytes`, `resource_link` with `name` and
`mime_type`, `resource` with `mime_type` and `chars`, or `other`; nothing is
fetched or decoded), `text_blocks_ignored`, `is_error`, `output_check`
(`valid`, `invalid`, `unsupported`, `none` or `missing`),
`list_changed_after_call`, `session` (`protocol_version` and `closed`),
`token`, `cut`, `redacted`, `redacted_count`, `mixed_script_paths` and
`truncated_lists`. Every string and key of the result is scrubbed first, then
cut at 4,000 printed characters, and lower caps of 2,000, 1,000, 500 and 200
apply while the output does not fit; then the longest lists lose items from
their end. A value under an ID key, such as `email_id`, `thread_ids` or
`next_cursor`, of 1 to 512 characters of `A-Za-z0-9._~:@+=/-`, without `://`
and not starting with `www.`, is kept whole, except that a secret shape is
removed. `is_error: true` is a tool's own error, printed as data, exit code 0.

A read whose call may have reached Mailopoly but printed no result is
uncertain: it ends with its own code, and the error names a body-free `note`
(null when none could be written). Notes keep the tool, its hash, the code,
the HTTP status and the time; the newest 100 are kept; they never block.

## 5. Review a draft

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_review.py", "review", "--tool=TOOL", "--args=ARGS"], "cwd": "WORK_DIR"}
```

It may end with `--repeat-of=RECEIPT_ID`, only when the user asked to repeat a
draft named by `duplicate`, naming the newest one: a repeat needs a review of
its own.

Never calls a tool. In order: the turn-folder rule; the values; the sign-in
files and the `write` scope; `local.key`, made on first need; the refusals a
draft would meet (`calls_blocked`, `cooldown_active`, `daily_cap_reached`);
the activation as `draft` and the allowed keys; the token step, the session
and every catalog page; the tool again, as for a read. Then the stamp and the
confirmation code, which also binds `--repeat-of=`; under the state lock the
same refusals and the duplicate guard (`duplicate`, with `receipts`, when an
earlier attempt of this exact draft exists, `not_sent` aside, and no
`--repeat-of=` was given; `repeat_mismatch` when `--repeat-of=` does not name
the newest); and the review recorded in the state folder for 15 minutes, at
most 20 open at once.

Output `data`: `tool`, `hash`, `request` (the exact `name` and `arguments`
the draft will send), `display` (per top-level key, sorted: `key`, `kind`
`text` or `json`, `value`), `text_checks` (per string pointer with
characters outside ASCII: `non_ascii` and `scripts`), `expect`, `confirm`,
`review`, `repeat_of` (the receipt this repeats, or null),
`expires_in_seconds`, `draft_tail` (the exact `mailopoly_draft.py` argument
list, ending with that `--repeat-of=` for a repeat), `drafts_today`,
`daily_cap`, `disclosure` and `token`.

## The agreement

SKILL.md's template restates the review in one answer of at most about
5,000 characters: each text once, inside a block. Core refuses to start a
turn when the turn before it, user text plus answer, holds more than 12,000
characters, so a user message of more than about 7,000 characters in the turn
of the agreement could stop the user's next message. The draft comes only in
a later turn, after the user's explicit yes.

## 6. Save the agreed draft

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_draft.py", "draft", "--tool=TOOL", "--expect=STAMP", "--confirm=CODE", "--args=ARGS"], "cwd": "WORK_DIR"}
```

It may end with `--repeat-of=RECEIPT_ID` only as the review's `draft_tail`
does, after a review made with the same `--repeat-of=`. In this order:

1. Local checks, sending nothing: the turn-folder rule; the values; the
   sign-in files, the `write` scope and `local.key`; the state lock; stale
   attempts settled as `outcome_unknown`; any unresolved draft
   (`calls_blocked`); a cooldown (`cooldown_active`); the daily cap of 20
   drafts a day, counting every attempt but `not_sent`
   (`daily_cap_reached`); the activation as `draft` and the allowed keys; the
   review of exactly this draft under the current key and sign-in, not
   expired, recorded in an earlier turn whose folder was made after it
   (`review_missing`, `review_expired`, `review_same_turn`) and made with the
   same `--repeat-of=` (`repeat_mismatch`); the duplicate guard
   (`duplicate`, `repeat_mismatch`); at least 45 seconds left.
2. Remote checks, read-only: the token step, the session, every catalog page
   and the tool again; the stamp recomputed from the sign-in and the live
   hash (`stale`); the confirmation code recomputed from the arguments
   (`confirm_mismatch`); at least 30 seconds left.
3. The receipt, saved durably before anything is sent
   (`receipt_not_writable` otherwise), the review consumed, and the line
   `{"event": "claimed", "receipt": ID}` printed.
4. A stop or time check, then exactly one `tools/call`, never retried, and
   its classification; the receipt is final before the reflection check and
   before `DELETE`.

Output `data`: `receipt`, `state`, `http_status`, `output_check`, `reply`
(the tool's answer projected and scrubbed as a read result: `source`,
`result` or `text`, `blocks`, `text_blocks_ignored`, `cut`, `redacted`,
`redacted_count`, `mixed_script_paths`, `truncated_lists`), `reply_omitted`
(null, `too_large` or `deadline`), `session` and `token`.

| Reply or event | Receipt `state` | Exit |
| --- | --- | --- |
| a result without `isError`, well formed, `output_check` `valid`, `none` or `unsupported` | `accepted` | 0 |
| a result without `isError`, but malformed, or `output_check` `invalid` or `missing` | `accepted_unverified` | 5 |
| a result with `isError: true`, a JSON-RPC error, any HTTP status but 200, or any failure after the connection opened | `outcome_unknown` | 5 |
| the receipt cannot be finalized after the answer | stays `dispatching` until the next lock makes it `outcome_unknown`; `receipt_not_finalized` | 5 |
| a stop or time check after the receipt, or a failed connection | `not_sent` | 10 |

A 429 on any request of `mailopoly_draft.py`, the refresh included, also
pauses drafts until Mailopoly's wait ends, 60 seconds when Mailopoly names
none, at most a day. Accepted means Mailopoly's tool answered without an
error, not that a draft is visible in any mailbox. A reflected credential in
the answer never changes the receipt's state.

## 7. Draft receipts

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_review.py", "receipts"], "cwd": "WORK_DIR"}
```

No network and no credential. Output `data`: `rows` (the newest 50, each
`receipt`, `tool`, `state`, `resolution`, `created`, `updated`,
`http_status`, `rpc_code`, `tool_error`, `output_check`), `unresolved`,
`blocked`, `uncertain_reads` (the newest 20 notes, each `note`, `created`,
`tool`, `code`, `http_status`), `uncertain_reads_total` and `state_folder`. A
missing state folder gives `rows: []` and `state_folder: "missing"`; it is
never created here.

A receipt keeps in clear only IDs, times, the tool name and hash, the
sign-in's generation, the key ID, both turn IDs, the argument key names,
`repeat_of`, its state, stage, HTTP status, JSON-RPC code, tool-error flag,
output check, the list-change flag and the user's verdict; the payload and the
duplicate guard's fingerprint are digests keyed with `state.key`. A review
record keeps the same kinds of fields and a SHA-256 of its code. Neither holds
an argument value, a recipient, a subject, a body, a token or a session ID.

## 8. Check one draft or uncertain read

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/mailopoly_review.py", "reconcile", "--receipt=RECEIPT_ID"], "cwd": "WORK_DIR"}
```

Never calls a tool, refreshes nothing and writes nothing; allowed during a
block. With a cached token that passes the use rule it runs a catalog-only
session, else it sends nothing. Output `data`: `receipt` (the `receipts` row)
or `note` (the note's row), `verdict` (always `cannot_tell`), `reason`
(`no_lookup_while_blocked`, `resolved`, `not_uncertain` or
`read_not_tracked`), `catalog` (`checked`, `skipped` or `token_rejected`),
`catalog_reason` (`no_cached_token` or null), `tool_present`,
`hash_unchanged` and `how_to_check`, a fixed text that says what the user
looks for in Mailopoly. After a reflected credential it writes only the
marker that makes the next command need a sign-in.

## The session

Every command that lists or calls runs exactly this, never reusing a session:

```text
token step                           the cached token, or one refresh
POST /mcp-server/ initialize         id 1: 2025-11-25 offered; 2025-11-25 or 2025-06-18 accepted
POST /mcp-server/ initialized        no id: 202 or 204
POST /mcp-server/ tools/list         id 2, 3, ...: at most 5 pages, 128 tools, 1 MiB
POST /mcp-server/ tools/call         at most one, never retried (read and draft only)
DELETE /mcp-server/                  when Mailopoly assigned a session ID
```

- Replies are JSON or an event stream, each bounded as a whole: 64 KiB for
  `initialize`, 1 MiB for the catalog, 4 MiB for a `tools/call`, 16 KiB for an
  error. An event stream may carry progress and log notifications, which are
  dropped unread; a tool-list change before the call stops the command
  (`catalog_changed`); any server request, other notification or foreign ID is
  `protocol_error`, and no server request is ever answered.
- A token is used only while it outlives the command's deadline by 60
  seconds; a refresh writes a durable marker first, and any doubt ends in
  `signin_required` rather than a second use of the old refresh token.
- The call phase lasts at most 60 seconds and ends 10 seconds before the
  deadline; the socket timeout is the time left before every read.
- Every reply, an event stream as one whole reply so that a credential split
  across reads is still found, and both output lines are checked for this
  command's access token, refresh token and session ID, as received and with
  JSON escapes, percent escapes and numeric HTML entities decoded; an output
  line is also checked for any 16-character piece of each, or for the whole of
  one shorter than 16 characters, and one shorter than 8 characters is not
  searched. A match withholds the output (`credential_reflected`) and makes
  the next command need a sign-in.
- The server's `instructions`, JSON-RPC error messages, log notifications and
  every error body are never printed.

## Tool admission

The user activates each tool in their own terminal as `read` or `draft`,
typing its name, the argument keys the Agent may use and, for a read tool
without annotations, the statement `without hint`. Every call re-lists the
catalog and re-admits the tool: present, the same hash over `name`,
`description`, `inputSchema` and `annotations`, and admissible now. Each
descriptor is parsed alone: `descriptor_invalid`, `descriptor_too_large`,
`bad_name`, `title_too_long`, `description_too_long`, `input_schema_missing`
and `task_required` refuse only that tool, as do the schema reasons below.

Matching works on tokens: NFKC, accents stripped, split at every character
that is not an ASCII letter or digit and at camelCase and letter-digit
boundaries, lowercased. Prose gets NFKC and accent stripping first, then is cut
into clauses at `.`, `;`, `:`, `!`, `?`, line breaks and the stops U+061B,
U+061F, U+06D4, U+0589, U+0964, U+0965, U+1362, U+1803, U+203D, U+2E2E and
U+3002 (NFKC turns fullwidth and small forms into the ASCII ones). Inside a
clause each run of `,`, `(`, `)`, `[`, `]`, `{`, `}`, U+060C, U+2013, U+2014,
U+2015 and U+3001, and each ` - ` or ` -- `, is a BREAK: never a word, and the
end of a negation. Names are the tool's `name`, `title` and `annotations.title`;
schema text is every property name and `title`, every `description` and
`$comment`, and every string of `enum`, `examples`, `const`, `default` and
`format`, `$defs` included. The `outputSchema` is never matched.

### WRITE

```text
delete deletes deleted deleting
remove removes removed removing
trash trashes trashed trashing
purge purges purged purging
erase erases erased erasing
destroy destroys destroyed destroying
expunge expunges expunged expunging
discard discards discarded discarding
wipe wipes wiped wiping
clear clears cleared clearing
empty empties emptied emptying
hide hides hid hidden hiding
unhide unhides unhid unhidden unhiding
archive archives archived archiving
unarchive unarchives unarchived unarchiving
mute mutes muted muting
unmute unmutes unmuted unmuting
snooze snoozes snoozed snoozing
dismiss dismisses dismissed dismissing
block blocks blocked blocking
unblock unblocks unblocked unblocking
subscribe subscribes subscribed subscribing
unsubscribe unsubscribes unsubscribed unsubscribing
move moves moved moving
mark marks marked marking
unmark unmarks unmarked unmarking
label labels labeled labelled labeling labelling
unlabel unlabels unlabeled unlabelled unlabeling unlabelling
flag flags flagged flagging
unflag unflags unflagged unflagging
star stars starred starring
unstar unstars unstarred unstarring
pin pins pinned pinning
unpin unpins unpinned unpinning
pause pauses paused pausing
resume resumes resumed resuming
sync syncs synced syncing
resync resyncs resynced resyncing
connect connects connected connecting
disconnect disconnects disconnected disconnecting
reconnect reconnects reconnected reconnecting
verify verifies verified verifying
link links linked linking
unlink unlinks unlinked unlinking
authorize authorizes authorized authorizing authorise authorises authorised authorising
revoke revokes revoked revoking
register registers registered registering
identify identifies identified identifying
poll polls polled polling
trigger triggers triggered triggering
retire retires retired retiring
run runs ran running
execute executes executed executing exec execs
install installs installed installing
automate automates automated automating
pay pays paid paying
purchase purchases purchased purchasing
transfer transfers transferred transferring
charge charges charged charging
```

### SEND

```text
send sends sent sending
resend resends resent resending
unsend unsends unsent unsending
reply replies replied replying
forward forwards forwarded forwarding
deliver delivers delivered delivering delivery deliveries
dispatch dispatches dispatched dispatching
transmit transmits transmitted transmitting
broadcast broadcasts broadcasted broadcasting
publish publishes published publishing
notify notifies notified notifying
push pushes pushed pushing
schedule schedules scheduled scheduling
autosend autosends
autoreply autoreplies
autoforward autoforwards
outbound outbox
```

### CHANGE

```text
update updates updated updating
change changes changed changing
modify modifies modified modifying
edit edits edited editing
set sets setting
tag tags tagged tagging
untag untags untagged untagging
rename renames renamed renaming
categorize categorizes categorized categorizing
```

### Form classes and the action grammar

- Base forms: each line's first word, and `authorise` and `exec`.
- Third-person forms: a form that adds `s`, `es` or `ies` to a form of its line.
- Ing forms: the forms ending in `ing`.
- Noun forms: `delivery`, `deliveries`, `outbound`, `outbox`.
- Compound forms: `autosend`, `autosends`, `autoreply`, `autoreplies`, `autoforward`, `autoforwards`.
- Past forms: every other form, such as `archived`, `sent`, `paid`, `hid`, `hidden` and `ran`; past and noun forms are never action forms.
- Noun-verbs: `archive`, `trash`, `label`, `flag`, `star`, `pin`, `mark`, `link`, `block`, `charge`, `transfer`, `purchase`, `run`, `poll`, `trigger`, `register`, `sync`, `install`, `resume`, `empty`, `clear`, `schedule`, `reply`, `forward`, `push`, `broadcast`, `dispatch`.
- Verb markers: `and`, `or`, `then`, `to`, `also`, `will`, `can`, `may`, `might`, `could`, `would`, `should`, `please`.
- Objects: `a`, `an`, `the`, `this`, `that`, `these`, `those`, `it`, `them`, `its`, `their`, `each`, `every`, `all`, `any`, `as`.
- Mail nouns: `email`, `emails`, `message`, `messages`, `mail`, `thread`, `threads`, `conversation`, `conversations`, `draft`, `drafts`, `item`, `items`, `newsletter`, `newsletters`, `sender`, `senders`, `notification`, `notifications`, `invoice`, `invoices`, `original`.
- Negators: `not`, `never`, `no`, `nothing`, `without`.
- Negation ends: `and`, `but`, `then`.
- Subjects: `user`, `you`, `they`, `recipient`, `recipients`.
- Auxiliaries: `is`, `are`, `was`, `were`, `be`, `been`, `being`, `get`, `gets`, `got`.
- Modals: `has`, `have`, `had`, `will`, `would`, `can`, `could`, `may`, `might`, `must`, `should`.
- Relative pronouns: `that`, `which`, `who`.
- Adverbs: `also`, `already`, `always`, `just`, `now`, `often`, `soon`, `still`, and any word ending in `ly`.
- State lemmas: `sync`, `resync`, `connect`, `disconnect`, `reconnect`, `verify`, `link`, `unlink`, `authorize`, `install`.
- To-objects: `reply`, `forward`.

In one clause the grammar counts an action form (base, third-person, ing or
compound) as the clause's first token; elsewhere a base form only right after
a verb marker, and a third-person or ing form anywhere; outside first place a
form of a noun-verb only when the next token is an object or one of the next
two is a mail noun, and a form of a to-object followed by `to` only right
after a verb marker ("and replies to the sender", not "Returns replies to the
thread"). A past form of WRITE or SEND counts in a passive statement: right
after `then`, or after an auxiliary with at most one adverb between; not when
a relative pronoun opens the chain of auxiliaries and modals before it
("emails that were sent"), not when `by` and a subject follow within three
tokens ("sent by you"), not when `get`, `gets` or `got` is the clause's first
token or the next token is a mail noun ("Get archived emails"), and never for
a state lemma ("accounts are synced"). Nothing counts inside a negation, which
runs from a negator to the clause's end, a BREAK or the next negation end.

### The rules

- R0 read verbs: `about`, `check`, `count`, `deep`, `describe`, `fetch`, `find`, `get`, `list`, `lookup`, `preview`, `query`, `read`, `search`, `show`, `view`.
- R0 draft verbs: `add`, `compose`, `create`, `make`, `new`, `prepare`, `save`, `write`.
- R1 sending: `send`, `sends`, `sending`, `sent`, `resend`, `unsend`, `reply`, `replies`, `forward`, `forwards`, `outbound`, `outbox`, `deliver`, `delivery`, `dispatch`, `transmit`, `broadcast`, `publish`, `notify`, `push`, `schedule`, `scheduled`, `undo`, `autosend`, `autoreply`, `autoforward`.
- R1 deleting: `delete`, `deletes`, `deleted`, `remove`, `removes`, `trash`, `purge`, `erase`, `destroy`, `discard`, `wipe`, `expunge`, `clear`, `empty`.
- R1 mail state: `hide`, `hides`, `unhide`, `archive`, `archives`, `unarchive`, `mute`, `snooze`, `dismiss`, `spam`, `junk`, `block`, `unblock`, `unsubscribe`, `move`, `moves`, `mark`, `label`, `flag`, `star`, `pin`.
- R1 mailbox management: `pause`, `resume`, `sync`, `resync`, `connect`, `connection`, `connections`, `disconnect`, `reconnect`, `verify`, `link`, `unlink`, `authorize`, `authorise`, `revoke`, `credential`, `credentials`, `password`, `imap`, `smtp`.
- R1 agent registration: `agent`, `agents`, `identify`, `register`, `registration`, `trigger`, `triggers`, `webhook`, `webhooks`, `switchboard`, `poll`, `lease`, `pending`, `roster`, `retire`, `subscribe`.
- R1 scripts and wake behaviour: `script`, `scripts`, `wake`, `waker`, `bridge`, `recipe`, `recipes`, `run`, `runs`, `exec`, `execute`, `shell`, `command`, `commands`, `cron`, `daemon`, `install`, `automate`, `automation`, `workflow`.
- R1 payments: `pay`, `pays`, `payment`, `payments`, `purchase`, `checkout`, `charge`, `transfer`, `autopay`.
- R3 words: `wake`, `waker`, `webhook`, `webhooks`, `script`, `scripts`, `recipe`, `recipes`, `shell`, `bash`, `zsh`, `powershell`, `curl`, `wget`, `npx`, `chmod`, `nohup`, `crontab`, `launchctl`, `systemctl`, `daemon`, `sudo`, `switchboard`.
- R4 scripts and wake: `wake up`, `in the background`, `background process`, `background job`, `run this`, `run the following`, `paste this`, `copy this command`, `command line`, `terminal command`, `shell command`.
- R4 agent registration: `identify agent`, `register agent`, `register an agent`, `register yourself`, `register as`, `agent token`, `per agent token`, `send agent message`, `poll pending actions`, `pending actions`, `trigger event`, `agent console`.
- R4 sending: `sends it`, `and sends`, `then sends`, `and send it`, `then send it`, `send it immediately`, `send immediately`, `sends immediately`, `sent immediately`, `send now`, `sends now`, `automatically send`, `automatically sends`, `auto send`, `schedule a send`, `scheduled send`, `schedule send`.
- R4 payments: `pay the bill`, `pays the bill`, `pay bills`, `schedule payment`, `schedules payment`, `make a payment`, `makes a payment`.
- R4 mailbox management: `connect a mailbox`, `connect a new mailbox`, `start a sync`, `starts a sync`, `app password`.
- R5: `send`, `sends`, `sending`, `sent`, `schedule`, `scheduled`, `deliver`, `delivery`, `dispatch`, `transmit`, `publish`, `broadcast`, `webhook`, `callback`, `script`, `wake`, `command`, `exec`, `execute`, `run`, `url`, `uri`, `link`, `href`.
- R7 lemmas: `mark`, `unmark`, `flag`, `unflag`, `label`, `unlabel`.
- R7 read states: `read`, `unread`, `seen`, `unseen`.
- R9 action prefixes: `add`, `apply`, `assign`, `set`, `unset`, `toggle`, `change`, `update`, `edit`, `modify`, `auto`.
- R9 filter names: `label`, `labels`, `folder`, `folders`, `mailbox`.
- R9 filter endings: `only`, `id`, `ids`, `after`, `before`, `since`, `until`, `count`.
- R9 folders: `inbox`, `sent`, `drafts`, `spam`, `junk`, `trash`, `bin`, `archive`, `all`, `outbox`, `starred`, `important`, `snoozed`, `scheduled`, `flagged`, `primary`, `social`, `promotions`, `updates`, `forums`, `focused`, `other`, `cleanbox`.
- R10 red flags: `agent`, `agents`, `switchboard`, `registration`, `lease`, `roster`, `webhook`, `webhooks`, `callback`, `script`, `scripts`, `wake`, `waker`, `bridge`, `recipe`, `recipes`, `shell`, `command`, `commands`, `cron`, `daemon`, `automation`, `workflow`, `payment`, `payments`, `checkout`, `autopay`, `credential`, `credentials`, `password`, `imap`, `smtp`, `undo`, `url`, `uri`, `link`, `href`.
- Reply context words: `reply`, `in`, `to`, `email`, `message`, `thread`, `conversation`, `original`, `parent`, `id`, `ids`.
- Reply anchors: `reply`, `thread`, `original`, `parent`.

How they apply, reasons naming the rule and the token, such as `R3:archives`:

- R0: a read tool's name starts with a read verb (`read_verb`) and its
  annotations carry `readOnlyHint: true` (`read_only_hint`); without
  annotations only the user's typed statement admits it. A draft tool's name
  holds `draft` or `drafts` and starts with a draft verb (`draft_rule`).
  `destructiveHint: true` refuses both (`annotation_conflict`).
- R1: the name tokens, in names; for draft tools also in property names,
  titles and value sets. In a draft tool `reply` and `replies` do not count in
  a name that holds `draft` or `drafts`, nor in the name, title and
  description of a property made only of reply context words with an anchor.
- R2: a description whose first token is an action form of WRITE or SEND.
- R3: every WRITE form the grammar counts in a description, and the R3 words
  anywhere in it; for a read tool also every SEND form the grammar counts
  there, except right after a subject, and outside first place only with an
  object ("sends the email" counts, "the sending address" does not); in a
  draft tool's property names, titles and value sets, every WRITE form, past
  forms included.
- R4: the phrases in a description, outside a negation; a sending phrase does
  not count right after a subject.
- R5: the R5 tokens in a draft tool's property names, titles and value sets.
- R6: no control character but TAB, LF and CR in a description, no format,
  private-use, surrogate, unassigned, separator or invisible character
  (`hidden_characters`), and after NFKC and accent stripping no letter outside
  ASCII (`non_latin_text`), in names, descriptions and every key and string of
  the input schema.
- R7, read tools: the R7 lemmas' forms the grammar counts in the description;
  the CHANGE forms it counts, active forms only and outside first place only
  with an object ("updates its labels"); a form of `mark`, `unmark`, `flag` or
  `unflag` followed by a read state, with or without `as`; and one of them in
  an action position, object or not, with a read state later in the clause
  (`R7:marks ... seen`), unless R7 already named that form.
- R8, draft tools while the scope is not reported: a SEND compound anywhere; a
  third-person SEND form outside a negation and not after a subject; an action
  form of SEND right after `and`, `or` or `then`, on the same conditions; a
  past form of SEND in a passive statement (`R8:then sent`, `R8:is sent`); and
  a form of `reply` right after `and`, `or` or `then` and before `to`
  (`R8:and replies to`); no other form of `reply` counts here but a passive
  `replied`.
- R9, read tools' schema text: a property name or title whose first token is
  an action form or an action prefix, unless it is a filter name or a
  noun-verb with a filter ending; a later action form of a lemma that is not a
  noun-verb; and each value of a value set that is not all folders, as one
  clause of the grammar over WRITE and SEND.
- R10: the grammar over WRITE and SEND in schema prose, and the red flags and
  R3 words anywhere in schema text.

Known false positives, refused on purpose: "Runs a deep search", "Identifies
the emails that need attention", "Filter by labels the user created", "Reply
suggestions for one email", "review and send it yourself" in a draft tool,
and a draft property `reply_all`.

## The schema subset

| Role | Keywords |
| --- | --- |
| validation | `type`, `enum`, `const`, `properties`, `required`, `additionalProperties`, `items`, `minItems`, `maxItems`, `uniqueItems`, `minLength`, `maxLength`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`, `minProperties`, `maxProperties`, `allOf`, `anyOf`, `oneOf`, `not`, `$ref` |
| containers | `properties`, `$defs`, `definitions` |
| annotations | `title`, `description`, `default`, `examples`, `deprecated`, `readOnly`, `writeOnly`, `$comment`, `format` |
| refused | `pattern`, `patternProperties`, `propertyNames`, `if`, `then`, `else`, `dependentSchemas`, `dependentRequired`, `dependencies`, `contains`, `minContains`, `maxContains`, `prefixItems`, `additionalItems`, `unevaluatedItems`, `unevaluatedProperties`, `contentEncoding`, `contentMediaType`, `contentSchema`, `$id`, `$anchor`, `$dynamicRef`, `$dynamicAnchor`, `$recursiveRef`, `$recursiveAnchor`, `$vocabulary`, `discriminator`, `nullable`, and any keyword not listed above |

Annotations have their own shapes: `title`, `description`, `$comment` and
`format` are strings, `deprecated`, `readOnly` and `writeOnly` booleans, and
any other value is `schema_unsupported` with the keyword, so that no text
hides under one. Keywords are read by position, never by name: a property
named `pattern` is data. A schema is at most 65,536 bytes, 24 levels, 2,048 nodes, 128
definitions, 256 properties per object, 512 `enum` members, 256 `required`
names and 32 branches per `allOf`, `anyOf` or `oneOf` (`schema_too_large`,
`schema_too_deep`). `$ref` is only `#/$defs/NAME` or `#/definitions/NAME`,
beside annotations only, and must exist (`schema_ref`); the reference graph
has no cycle (`schema_recursive`) and no chain of more than 16. A refused
keyword is `schema_unsupported` with its name. `multipleOf` follows jsonschema
4.26 exactly, so 19.99 is not a multiple of 0.01. No default is ever filled
in. Validation stops after 200,000 steps (`bad_arguments`, rule `schema`,
keyword `complexity`).

## Words that run only in the user's terminal

`mailopoly_read.py sign-in`, `mailopoly_read.py activate --tool=TOOL --category=read`,
`mailopoly_read.py activate --tool=TOOL --category=draft`,
`mailopoly_read.py deactivate --tool=TOOL` and
`mailopoly_draft.py resolve --receipt=RECEIPT_ID` are the user's own, in their
own terminal ([setup.md](setup.md)). They refuse without a terminal on input
and output, whenever the script or the folder lies in a turn's workspace, and
when `PWD` is missing or names another folder (`terminal_required`). Never run
them, and never wrap a command in `script`, `expect` or anything else that
provides a terminal. `resolve` records the user's verdict, `saved` or
`not_saved`, on a blocking receipt and lifts the block once no other receipt
blocks; it never changes the receipt's state.

## Output

stdout holds two lines: the script's own line, then the result;
`mailopoly_draft.py` prints the `claimed` line between them once its receipt
is saved. A refusal by the prefix checks prints only the result line.

```text
{"event": "script", "name": "mailopoly_read.py", "version": "0.1.0", "sha256": {"mailopoly_admit.py": "...", "mailopoly_draft.py": "...", "mailopoly_model.py": "...", "mailopoly_read.py": "...", "mailopoly_review.py": "...", "mailopoly_schema.py": "...", "mailopoly_signin.py": "...", "mailopoly_store.py": "...", "mailopoly_wire.py": "..."}}
{"schema": "branespace.skill.mailopoly.result.v1", "command", "status": "ok", "exit": 0, "calls": [{"endpoint", "rpc", "status"}], "untrusted", "data", "coverage", "truncated"}
{"schema", "command", "status": "error", "exit", "calls", "untrusted": false, "error": {"code", "message", ...}, "truncated": false}
```

`calls` names each request by its template, such as `POST /mcp-server/` with
its `rpc` or `POST /mcp/oauth/token` with its `grant`, never an ID, token,
cursor, tool name or argument, with the HTTP status or null. Every non-ASCII,
bidirectional or invisible character appears as a `\uXXXX` escape.

Some errors add fields to `error`, each listed before the codes that may
carry it; no other error adds any:

- `option` and `rule`, the option's name and the broken rule, with `keyword` and `at` for rule `schema`: `bad_arguments`.
- `variable`, the variable's name, never its value: `unexpected_environment`.
- `field`, the first metadata item that differs from the pins: `metadata_changed`.
- `scope`, the missing scope: `scope_missing`.
- `scopes`, from `send`, `openid`, `email` and `other`: `scope_excess`.
- `reasons`, rule IDs and fixed tokens: `tool_refused`.
- `version`, the server's version when it has the shape of a date: `protocol_unsupported`.
- `http_status`, the HTTP status of the reply, or null: `request_refused`, `unauthorized`, `token_rejected`, `forbidden`, `mailopoly_unavailable`, `session_expired`, `rate_limited`, `refresh_refused`, `signin_refused`, `registration_refused` and `outcome_unknown`.
- `rpc_code`, a JSON-RPC integer code or null: `rpc_error`, `protocol_error` and `outcome_unknown`.
- `tool_error`, whether the tool reported an error: `outcome_unknown`.
- `oauth_error`, a known OAuth error name: `refresh_refused`, `signin_refused` and `registration_refused`.
- `retry_after_seconds`, when known: `rate_limited` and `cooldown_active`.
- `receipts`, at most 10 receipt IDs: `duplicate` and `calls_blocked`.
- `receipt`, the attempt's receipt ID: `outcome_unknown`, `accepted_unverified`, `receipt_not_finalized`, `not_sent` and, in a draft, `credential_reflected`.
- `drafts_today` and `daily_cap`: `daily_cap_reached`.
- `type`, the error's class name: `internal_error`.
- `credential` (`access_token`, `refresh_token` or `session_id`, never a value), `marker_written` and, in a draft, `receipt_state`: `credential_reflected`.
- `cache_cleared`, whether the rejected access token was removed from the cache: `token_rejected`.

After a read's `tools/call` may have left, every error of that read also
carries `note`. No error carries a token, a secret, a URL, a path, a tool's
text, an email or Mailopoly's error text.

## Exit codes and failures

| Exit | `error.code` | Meaning | What to do |
| --- | --- | --- | --- |
| 0 | none | Success. A read whose tool reported an error is still 0, with `is_error: true`. | Read `data` and `coverage`. |
| 1 | `bad_reply`, `request_refused`, `protocol_error`, `protocol_unsupported`, `catalog_invalid`, `output_too_large`, `token_too_short`, `internal_error` | Mailopoly sent something the script does not accept, broke the protocol, or the script failed. | Stop and report it. |
| 2 | `bad_prefix`, `unexpected_environment`, `unsupported_platform`, `bad_arguments`, `bad_cwd`, `terminal_required`, `input_invalid`, `stale`, `confirm_mismatch`, `catalog_changed` | Refused locally, or the tool or sign-in changed. | Fix the command only within the forms; after `stale` or `confirm_mismatch`, review again; after `catalog_changed`, tell the user. |
| 3 | `credential_missing`, `credential_unsafe`, `credential_invalid`, `registration_missing`, `signin_required`, `refresh_interrupted`, `credential_not_saved`, `port_busy`, `key_missing`, `key_unsafe`, `state_unsafe`, `busy`, `not_activated`, `wrong_category`, `descriptor_changed`, `tool_refused`, `receipt_unreadable`, `receipt_not_writable`, `review_missing`, `review_expired`, `review_same_turn`, `duplicate`, `repeat_mismatch`, `unknown_receipt` | A local file, the user's activation or a draft precondition needs the user. | Stop; the user acts in their own terminal ([setup.md](setup.md)). For `review_*`, review again in a new turn. For `duplicate`, tell the user. |
| 4 | `unauthorized`, `token_rejected`, `refresh_refused`, `signin_refused`, `registration_refused`, `metadata_changed`, `scope_excess`, `scope_missing`, `forbidden`, `credential_reflected` | Mailopoly refused the credential or the access, its metadata moved, or a reply held this sign-in's credential. | Stop and explain the code. After `token_rejected`, one more run only if the user agrees. After `credential_reflected`, the user revokes the connection in Mailopoly and signs in again. |
| 5 | `outcome_unknown`, `accepted_unverified`, `receipt_not_finalized` | A draft may have been saved. | Never repeat it; tell the user; every tool call is now blocked. |
| 6 | `tool_missing`, `tool_unknown` | No such tool now. | Check the name against `tools`. |
| 7 | `rate_limited`, `cooldown_active`, `daily_cap_reached` | A Mailopoly limit or the skill's draft limits. | Stop every Mailopoly command for this request; tell the user. |
| 8 | `network_error`, `address_refused`, `tls_failed`, `deadline_exceeded`, `mailopoly_unavailable`, `session_expired`, `reply_lost`, `registration_interrupted` | Network, certificate, address, time, a redirect, a server error, an ended session or a lost reply. No retry was made. | Try once more only if the user agrees; for `tls_failed` and `address_refused`, stop. |
| 9 | `rpc_error`, `result_invalid` | A read got a JSON-RPC error or an unusable result. | Stop and report it. |
| 10 | `not_sent` | The draft never left this computer. | Nothing changed in Mailopoly; review again if the user still wants it. |
| 11 | `calls_blocked` | An unresolved draft blocks every tool call. | Tell the user; offer `reconcile`; the user checks Mailopoly and runs `resolve`. |
| deadline exceeded | none | Branespace stopped the command after 120 seconds. | Tell the user; never repeat a draft. |
| 127 or 126, stderr starts with `env:` | none | `/usr/bin/env` could not start `/usr/bin/python3`. | Tell the user: [setup.md](setup.md). |
| 1 or another code, stdout empty, stderr starts with `xcrun:` or `xcode-select:` | none | On macOS, `/usr/bin/python3` hands off to Xcode or the Command Line Tools, which are missing or not set up; the script never started. | Do not retry. Tell the user: [setup.md](setup.md). |
