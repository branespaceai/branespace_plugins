# Zoom skill command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument, `/usr/bin/python3`, as
  the program.
- `arguments`: literal argv entries. No shell parses them, so quotes,
  spaces, `$`, `;` and newlines inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR), which is the turn's `work` folder.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. The
scripts read only `HOME`, to find their files, and `PWD`: `HOME` must be the
account's home folder, and for a review, a write or a terminal-only word
`PWD` must name the real working folder. OpenSSL and the system's library
loader still read some variables despite `-I`, so the scripts refuse to run
when any of them is set (see the fixed prefix below). Never add `NAME=value`
arguments.

Limits per command: at most 8,192 bytes per argument; stdout is cut off at
786,432 bytes, and the scripts print less than 65,536; Branespace stops a
command after 120 seconds. A script aims to stop after about 80 seconds,
starts no request with less than 20 seconds left, and makes at most 9
requests. Each command also uses one unit of the Run's computer allowance
(often 16).

Placeholders: WORKSPACE is this skill's `workspace_path` from its own read,
and WORK_DIR is the plan's working directory. In a tail, MEETING_ID,
SESSION_UUID, FILE_ID, YYYY-MM-DD, N-M, NEXT, N, TEXT, TIME, MINUTES, STAMP,
CODE, ZONE and RECEIPT_ID are values you fill in, as SKILL.md says.

## Fixed prefix

Every command starts with these five arguments, in this order, each exactly
once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The system's Python 3.9 or later, by its fixed path. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` runs in the process that holds a token. |
| `-B` | Writes no bytecode into the skill copy. |
| `WORKSPACE/zoom_rest.py`, `WORKSPACE/zoom_review.py` or `WORKSPACE/zoom_write.py` | This skill's own entry script, never a path from anywhere else. It loads the skill's other files from its own folder by explicit path. |

Before it loads OpenSSL, touches any file or uses the network, each script
checks all three flags and the Python version (exit code 2, `bad_prefix`),
that none of `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`,
`OPENSSL_CONF_INCLUDE`, `OPENSSL_MODULES`, `OPENSSL_ENGINES` or
`DEVELOPER_DIR`, and no variable whose name starts with `LD_` or `DYLD_`, is
set (exit code 2, `unexpected_environment`, naming the variable, never its
value), that it runs on a POSIX system, such as macOS or Linux
(`unsupported_platform`), and that `HOME` is the account's home folder
(`unexpected_environment`, `HOME`). For `review-create`, `review-update`,
`create` and `update` it also checks the turn-folder rule: the folder is a
turn's `work` folder, `PWD` names that same folder, and the script is that
turn's own copy (`bad_cwd`). Branespace sets `PWD` to the folder it chose,
while `/usr/bin/env -C` or a wrapper's `cd` moves a command without it.

## Values

Options follow the command word, each once, in the order shown, written
`--name=value`. The scripts refuse a repeated option, an abbreviation, a
split `--name value`, a positional argument or anything else (exit code 2,
`bad_arguments`, with `option` and, for a broken value, `rule`: `shape`,
`range`, `window`, `future`, `characters`, `mixed_scripts` or `length`).

- MEETING_ID: 8 to 15 digits without a leading zero.
- SESSION_UUID: 8 to 64 letters, digits and `+/=_-`, not only `=`, copied
  exactly; the script encodes it for the request path.
- FILE_ID: 1 to 64 letters, digits, `_` and `-`.
- YYYY-MM-DD: a real date from 2011-01-01 to the script's UTC date plus one;
  `--from=` not after `--to=`; at most 30 inclusive dates; and `--to=` before
  the same day of the next calendar month, that day clamped to the month's
  length: `--from=2026-02-01` allows `--to=` up to 2026-02-28, and
  `--from=2026-01-31` up to 2026-02-27.
- N-M: `N-M` with N <= M <= 20,000, at most 200 cues.
- NEXT: the signed value the previous output printed in `next`, for the same
  command; at most 7,700 bytes as a whole `--next=` argument.
- N: one digit from 2 to 5.
- TEXT for `--topic=`: 1 to 200 characters in NFC, on one line, without a
  space at either end, with no control, format, private-use, unassigned, line
  or paragraph separator character, no invisible character, no space other
  than the plain space and no three spaces in a row, because the agreement's
  fenced blocks do not wrap; at most 8,000 UTF-8 bytes. No word may mix
  letters of two look-alike alphabets among Latin, Cyrillic, Greek, Armenian,
  Cherokee, Coptic and the fullwidth, halfwidth and mathematical forms
  (`mixed_scripts`); a word is a run of letters, digits and `_`.
- TEXT for `--agenda=`: 0 to 2,000 characters, the same rules but line breaks
  (LF) allowed, never three in a row, and never stripped; empty only in
  `review-update` and `update`, where it clears the agenda.
- TIME: `YYYY-MM-DDTHH:MM:SS` then `Z` or `+HH:MM` or `-HH:MM`, offset at most
  14:00, at least 300 seconds after the script's clock and at most 730 days
  ahead. The script sends it as UTC.
- MINUTES: 1 to 1440, without a leading zero.
- STAMP: `m-` and 32 hex digits for `update`, `h-` and 32 hex digits for
  `create`, from the review.
- CODE: 10 characters of `A-Z` and `2-7`, from the review.
- ZONE: the time zone the review chose, copied from its `write_tail`: 1 to
  64 characters, a letter first, then letters, digits, `_`, `+` and `-`, in
  at most three parts joined by `/`, such as `UTC` or `Europe/Bratislava`.
- RECEIPT_ID: 16 lowercase hex digits.

## 1. Check the setup

Contacts nobody and creates nothing. It reads the read app's file to check
it, but never prints or sends its values; it checks the write app's file
only by its folder entry.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "check"], "cwd": "WORK_DIR"}
```

Output `data`: `python`, `isolated`, `no_site`, `dont_write_bytecode`,
`utf8_mode`, `ssl_library`, `ca_certificates` (certificate authorities
loaded), `tls_minimum`, `read_credential` (`ok`, `missing`, `unsafe`,
`invalid` or `signin_required`), `read_route` (`user`, `server_to_server` or
null), `write_credential` (`present`, `missing` or `unsafe`), `local_key`
(`ok`, `missing` or `unsafe`), `state_folder` (`ok`, `missing` or `unsafe`)
and `unresolved_writes` (a count or null). Exit code 0 when the read
credential is usable, otherwise 3 with the same `data`.

## 2. Host and access

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "whoami"], "cwd": "WORK_DIR"}
```

One token request (a refresh for a signed-in app, a new token for a
Server-to-Server app), then the identity request. Output `data`: `route`,
`app`, `host` (`id`, `display_name`, `type`, `status`, `timezone`,
`pinned_by`: `sign_in`, `id` or `email`), `account_id`, `scopes`, `commands`
(which commands the scopes allow), `token_lifetime_seconds`,
`refresh_rotated` (true or false for a signed-in app, else null) and
`api_url_kind` (`global`, `regional`, `vanity`, `absent` or `other`; the
scripts always use `api.zoom.us`).

Every network command below sends the same token request and identity
request first. A granted scope outside the app's allow-list stops it with
exit code 4, `scope_excess`, before any API request, naming the scopes to
remove; for a Server-to-Server app the secret has gone to Zoom by then. A
missing scope stops it before its own request (`scope_missing`). The scopes
each command needs are in [setup.md](setup.md).

## 3. Hosted meetings

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "meetings"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "meetings", "--type=upcoming"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "meetings", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Scheduled meetings this host hosts, or with `--type=upcoming` upcoming ones,
live ones included, at most 6 months ahead. Output `data`: `type`, `rows`
(each `id`, `topic`, `type`, `start_time`, `duration`, `timezone`,
`created_at`, `agenda_preview`, `pmi_meeting`, `cut`, `redacted`), `page`
and `pages_fetched`. `agenda_preview` holds at most 300 characters.

## 4. One meeting

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "meeting", "--meeting=MEETING_ID"], "cwd": "WORK_DIR"}
```

Output `data`: `meeting` (`id`, `uuid`, `topic`, `agenda`, `type`, `status`,
`start_time`, `duration`, `timezone`, `created_at`, `pmi_meeting`,
`recurring`, `has_passcode`, `settings` with `waiting_room`,
`join_before_host`, `auto_recording`, `meeting_authentication`,
`host_video` and `participant_video`, `occurrences` (at most 50),
`occurrences_truncated`, `writable`, `not_writable`, `stamp`, `cut`,
`redacted`). No link, passcode or email is printed; `has_passcode` only says
whether one exists. `not_writable` lists why `review-update` would refuse:
`not_scheduled`, `pmi`, `recurring`, `not_waiting`, `has_alternative_hosts`
or `starts_soon`. A meeting of another host is exit code 6, `outside_host`,
and nothing of it is printed.

## 5. Past sessions of a meeting

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "sessions", "--meeting=MEETING_ID"], "cwd": "WORK_DIR"}
```

Reads the meeting first to check its host, then its ended sessions, which
Zoom keeps for 15 months. Output `data`: `meeting_id`, `sessions` (each
`uuid`, `start_time`; at most 300) and `truncated`.

## 6. Recorded sessions in a window

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "recordings", "--from=YYYY-MM-DD", "--to=YYYY-MM-DD"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "recordings", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Cloud recordings only: the request names `recording_source_type`
`cloud_recording_only`, so My Notes recordings never appear. Output `data`:
`from`, `to` (the dates Zoom returned, inside the asked window, kept for
every later page), `rows` (each `uuid`, `meeting_id`, `topic`,
`start_time`, `duration`, `recording_count`, `total_size`, `file_types`,
`has_transcript`, `cut`, `redacted`), `page` and `pages_fetched`.

## 7. Files of one session

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "files", "--session=SESSION_UUID"], "cwd": "WORK_DIR"}
```

Metadata only; no file is downloaded. Output `data`: `session` (`uuid`,
`meeting_id`, `topic`, `start_time`, `duration`, `recording_count`,
`total_size`, `cut`, `redacted`), `files` (at most 200, each `id` or null,
`file_type`, `file_extension`, `recording_type`, `status`, `file_size`,
`recording_start`, `recording_end`, `readable`, `reason`),
`participant_audio_files` (a count) and `truncated`. Only a completed
`TRANSCRIPT` file in `VTT` of at most 5 MiB is `readable`; otherwise `reason`
is `media_metadata_only`, `type_not_read`, `not_completed`, `no_id`,
`no_download` or `too_large`. `file_size` has no documented unit.

## 8. Transcript of one session

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "transcript", "--session=SESSION_UUID", "--file=FILE_ID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "transcript", "--session=SESSION_UUID", "--file=FILE_ID", "--cues=N-M"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_rest.py", "transcript", "--next=NEXT"], "cwd": "WORK_DIR"}
```

Reads the session's files fresh, downloads the one transcript file with the
command's token from Zoom's recording download host, reads the metadata
again, and prints one window. The bytes are kept nowhere. The first download
goes only to a host of one name plus `.zoom.us` with a `/rec/` path; a
redirect is followed only to the same host, a cluster host such as
`eu01web.zoom.us` or `ssrweb.zoom.us`, at most three times, and every other
host is refused before any connection and named (`download_refused`). Every
address must be public. Output `data`: `session` (`uuid`, `meeting_id`,
`topic`, `cut`, `redacted`), `file` (`id`, `bytes`, `sha256`,
`metadata_size`, `size_matches`), `download` (`hosts`, `redirects`), `cues`
(each `n`, `start`, `end`, `text`, `cut`, `redacted`), `window` (`first`,
`last`), `total_cues`, `skipped_blocks`, `parse_truncated` and `notice`.
Cue text is literal: Zoom links and passcodes are removed first, then the
text is cut at 2,000 characters; no speaker is parsed.

## Paging and cue windows

- A listing has at most 5 pages of 30 rows. `--pages=N` fetches up to N
  pages in one command, but from page P at most 6 - P.
- `next` is printed only when Zoom returned a continuation token, the last
  page fetched is below 5, the token differs from every token already used,
  and the whole `--next=` argument fits in 7,700 bytes. It is signed with a
  key kept in the credential folder and carries the command, route, account,
  host, query, page and Zoom's token, so it works only for the same command,
  account and host, and only for 12 minutes (`next_invalid`,
  `next_expired`).
- `next_status`: `more`, `none`, `window_end`, `repeated`, `too_long`,
  `budget` (the next page would not fit the output, so `next` starts at it),
  `deadline` (no time for the next page, so `next` starts at it), or
  `truncated` (one page alone did not fit, rows were dropped from its end,
  and `next` is null so that no row is skipped).
- A transcript window prints at most 200 cues, fewer when the output limit
  binds; `next` starts at the first cue not printed. The next window
  downloads the file again, and a file with other bytes is
  `source_changed`.
- Any error on any page discards every page of the command.

## 9. Review a new meeting

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_review.py", "review-create", "--topic=TEXT", "--start=TIME", "--duration=MINUTES"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_review.py", "review-create", "--topic=TEXT", "--agenda=TEXT", "--start=TIME", "--duration=MINUTES"], "cwd": "WORK_DIR"}
```

Uses the read app and changes nothing in Zoom. It checks the earlier
refusals a write would meet (an unresolved write, a cooldown, the daily
cap), then records the review in the state folder for 15 minutes.

## 10. Review a change

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_review.py", "review-update", "--meeting=MEETING_ID", "--topic=TEXT", "--agenda=TEXT", "--start=TIME", "--duration=MINUTES"], "cwd": "WORK_DIR"}
```

`--meeting=` and then any non-empty subset of `--topic=`, `--agenda=`,
`--start=` and `--duration=`, in that order. It reads the meeting: another
host's meeting is `outside_host`, a meeting the skill may not change is
`not_writable` with `reasons`, and a change in which every field already
has its value is `no_change`.

Output `data` of both reviews: `action`, `target` (the meeting's `id`,
`topic`, `start_time` and `status`, or the host for a new meeting),
`fields`, `before` (per changed field: the old topic cut at 200 printed
characters, the old agenda only as `chars` and `begins`, at most 120 printed
characters, the old start and duration), `after`, `text_checks` (per new
text: `non_ascii`, `scripts`, `mixed_scripts`), `start_input`, `start_utc`,
`payload` (the exact JSON to be sent), `timezone` and `timezone_source`
(`profile` or `default` for a new meeting, `meeting` for a change),
`settings` (a new meeting's eight fixed settings) or `notifications` (the
meeting's own email-notification setting), `expect`, `confirm`, `review`,
`expires_in_seconds`, `write_tail` (the exact `zoom_write.py` argument
tail), `writes_today`, `daily_cap`, `cut`, `redacted` and `disclosure`.

A new meeting is created with exactly these settings: `waiting_room` true,
and `join_before_host`, `host_video`, `participant_video`, `use_pmi`,
`email_notification` and `alternative_hosts_email_notification` false, and
`auto_recording` `none`. It also gets `timezone`: the host's profile time
zone from the identity request, or `UTC` when the profile names none the
scripts accept. A change sends only the given fields, never a time zone or a
setting: a new start, sent in UTC, keeps the meeting's own time zone, which
the review prints as `timezone`.

## The agreement

SKILL.md's template restates the review in one answer of at most about
5,000 characters: the old agenda only as its length and first characters,
and the new text once. Core refuses to start a turn when the turn before it,
user text plus answer, holds more than 12,000 characters, so a user message
of more than about 7,000 characters in the turn of the agreement could stop
the user's next message. The write comes only in a later turn, after the
user's explicit yes.

## 11. Create the agreed meeting

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_write.py", "create", "--expect=STAMP", "--confirm=CODE", "--topic=TEXT", "--start=TIME", "--duration=MINUTES", "--timezone=ZONE"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_write.py", "create", "--expect=STAMP", "--confirm=CODE", "--topic=TEXT", "--agenda=TEXT", "--start=TIME", "--duration=MINUTES", "--timezone=ZONE"], "cwd": "WORK_DIR"}
```

## 12. Apply the agreed change

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_write.py", "update", "--meeting=MEETING_ID", "--expect=STAMP", "--confirm=CODE", "--topic=TEXT", "--agenda=TEXT", "--start=TIME", "--duration=MINUTES"], "cwd": "WORK_DIR"}
```

`create` ends with the review's `--timezone=`; `update` takes the same
subset of field options as its review. Either may end with
`--repeat-of=RECEIPT_ID`, only when the user asked to repeat a write named
by `duplicate`, naming the newest one.

The write uses the write app only, never a Server-to-Server app
(`credential_route`), in this order:

1. Local checks, sending nothing: the turn-folder rule; the write app's file
   and `local.key`; the state lock; stale attempts settled as
   `outcome_unknown`; an unresolved write for this host (`writes_blocked`); a
   cooldown (`cooldown_active`); the daily cap of 20 writes a day for this
   host, counting every attempt but `not_sent` (`daily_cap_reached`); the
   review of exactly this change under the current key, not expired, and
   recorded in an earlier turn: another turn, whose folder was made after
   the review (`review_missing`, `review_expired`, `review_same_turn`); the
   duplicate guard (`duplicate`, `repeat_mismatch`).
2. Remote checks, read-only: the token and its scopes, the identity, which
   must be the review's host, and for `update` the meeting again, which must
   still be writable and unchanged since the review (`stale`); the
   confirmation code recomputed from the arguments (`confirm_mismatch`).
3. The receipt, saved durably before anything is sent
   (`receipt_not_writable` otherwise), the review consumed, and the line
   `{"event": "claimed", "receipt": ID}` printed.
4. Exactly one request, never retried, and its classification.

Output `data`: `receipt`, `state`, `meeting_id`, `settings_differ` (for a new
meeting, the fixed settings Zoom returned with another value) and
`http_status`.

| Reply or event | Receipt `state` | Exit |
| --- | --- | --- |
| `create`: 201 with the new meeting of this host | `accepted` | 0 |
| `update`: 204 | `accepted` | 0 |
| `create`: 201 with anything else | `accepted_unverified` | 5 |
| any other status, including 400, 401, 404, 429 and 5xx, or a failure after the connection opened | `outcome_unknown` | 5 |
| the receipt cannot be finalized after Zoom accepted | stays `dispatching` until the next lock makes it `outcome_unknown`; `receipt_not_finalized` | 5 |
| a stop or time check after the receipt, or a failed connection | `not_sent` | 10 |

A 429 on any request of `zoom_write.py`, the refresh included, also pauses
writes for this host until Zoom's wait ends, 60 seconds when Zoom names
none, or the next 00:00 UTC for a daily limit. Accepted means Zoom accepted
the request, not that a calendar shows it.

## 13. Write receipts

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_review.py", "receipts"], "cwd": "WORK_DIR"}
```

No network and no credential. Output `data`: `rows` (the newest 50, each
`receipt`, `kind`, `meeting_id`, `state`, `resolution`, `created`,
`updated`, `http_status`, `zoom_code`), `unresolved` and `state_folder`. A
missing state folder gives `rows: []` and `state_folder: "missing"`; it is
never created here.

A receipt keeps in clear only its ID, times, `kind`, `route`, the Zoom
account and user IDs, `key_id`, the meeting ID, the names of the changed
fields, the review ID, both turn IDs, `repeat_of`, its state, stage, HTTP
status and Zoom error code, the names of settings that came back different,
and the user's verdict. Each old and new value is a digest keyed with
`local.key`; the whole payload and the duplicate guard's fingerprint are
digests keyed with `state.key`, a separate key in the state folder that
lasts as long as the receipts. A review record keeps the same kinds of IDs,
its times and turn, the field names, its keyed digest and stamp, and a
SHA-256 of its code. Neither holds a topic, agenda, start, duration, time
zone, link or passcode.

## 14. Check one write

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "WORKSPACE/zoom_review.py", "reconcile", "--receipt=RECEIPT_ID"], "cwd": "WORK_DIR"}
```

Uses the read app and changes nothing in Zoom or on disk. Output `data`:
`receipt` (the `receipts` row), `verdict`, `reason`, `meeting_ids` and
`note`. For a change: `matches_after`, `matches_before` or `cannot_tell`
(reason `mixed`, `meeting_gone` or `other_host`). For a new meeting it looks
through at most 5 pages of scheduled meetings: `found`, `found_several`,
`not_seen` (the listing ended without one) or `cannot_tell` (reason
`listing_incomplete`). A receipt written under another `local.key` is
`cannot_tell` with reason `key_changed`. A match shows the value is there
now, not who wrote it; a difference or an absence does not prove that the
attempt failed.

## Words that run only in the user's terminal

`zoom_rest.py sign-in`, `zoom_write.py sign-in`, `zoom_write.py whoami` and
`zoom_write.py resolve --receipt=RECEIPT_ID` are the user's own, in their
own terminal ([setup.md](setup.md)). They refuse without a terminal on input
and output, whenever the script or the folder lies in a turn's workspace,
and when `PWD` is missing or names another folder (`terminal_required`).
Never run them, and never wrap a command in `script`, `expect` or anything
else that provides a terminal. `resolve` records the user's verdict on an
unresolved write and lifts the block; it never changes the receipt's state.

## Output

stdout holds two lines: the script's own line, then the result;
`zoom_write.py` prints the `claimed` line between them once its receipt is
saved. A refusal by the prefix checks prints only the result line.

```text
{"event": "script", "name": "zoom_rest.py", "version": "0.1.0", "sha256": {"zoom_fetch.py": "...", "zoom_model.py": "...", "zoom_rest.py": "...", "zoom_review.py": "...", "zoom_signin.py": "...", "zoom_store.py": "...", "zoom_write.py": "..."}}
{"schema": "branespace.skill.zoom.result.v1", "command", "status": "ok", "exit": 0, "calls": [{"endpoint", "status"}], "untrusted", "data", "coverage", "next", "next_status", "truncated"}
{"schema", "command", "status": "error", "exit", "calls", "untrusted": false, "error": {"code", "message", ...}, "truncated": false}
```

`calls` names each request by its template, such as `GET /meetings/{meetingId}`
or `GET download` with its `host`, never an ID, with the HTTP status or null.
Every non-ASCII, bidirectional or invisible character appears as a `\uXXXX`
escape. Topics, agendas and cue text have Zoom links and passcode values
replaced before printing, and `redacted` names each field that changed.
Zoom's topics are cut at 2,000 characters and agendas at 6,000, with the
field named in `cut`; any other value over its limit refuses the reply.

Some errors add fields to `error`, each listed before the codes that may
carry it; no other error adds any:

- `option` and `rule`, the option's name and the broken rule: `bad_arguments`.
- `variable`, the variable's name, never its value: `unexpected_environment`.
- `scope`, the missing scope: `scope_missing`.
- `scopes`, at most 50 scopes to remove: `scope_excess`.
- `reasons`, why the meeting may not change: `not_writable`.
- `http_status`, the HTTP status of the reply, or null: `request_refused`, `unauthorized`, `forbidden`, `hosting_not_allowed`, `user_not_found`, `meeting_not_found`, `recording_not_found`, `transcript_not_found`, `not_found`, `zoom_unavailable`, `rate_limited`, `credentials_refused`, `refresh_refused`, `signin_refused`, `outcome_unknown` and `download_failed`.
- `zoom_code`, Zoom's numeric error code, or null: `request_refused`, `unauthorized`, `forbidden`, `hosting_not_allowed`, `user_not_found`, `meeting_not_found`, `recording_not_found`, `transcript_not_found`, `not_found`, `zoom_unavailable`, `rate_limited`, `credentials_refused`, `refresh_refused`, `signin_refused` and `outcome_unknown`.
- `oauth_error`, a known OAuth error name from the token endpoint: `credentials_refused`, `refresh_refused` and `signin_refused`.
- `retry_after_seconds` and `limit_type` (`QPS` or `Daily-limit`), when known: `rate_limited` and `cooldown_active`.
- `host`, a download host: `download_refused`, `download_failed` and `download_html`.
- `receipts`, at most 10 receipt IDs: `duplicate` and `writes_blocked`.
- `receipt`, the attempt's receipt ID: `outcome_unknown`, `accepted_unverified`, `receipt_not_finalized` and `not_sent`.
- `writes_today` and `daily_cap`: `daily_cap_reached`.
- `type`, the error's class name: `internal_error`.

No error carries a secret, token, URL, path, topic or Zoom's error text. A
401 just after a fresh token most likely means the app was removed or its
sign-in revoked.

## Exit codes and failures

| Exit | `error.code` | Meaning | What to do |
| --- | --- | --- | --- |
| 0 | none | Success. | Read `data`, `coverage` and `next`. |
| 1 | `bad_response`, `request_refused`, `output_too_large`, `internal_error` | Zoom sent something the script does not accept, the request was refused, or the script failed. | Stop and report it. |
| 2 | `bad_prefix`, `unexpected_environment`, `unsupported_platform`, `bad_arguments`, `bad_cwd`, `terminal_required`, `input_invalid`, `next_invalid`, `next_expired`, `source_changed`, `not_writable`, `no_change`, `stale`, `confirm_mismatch` | Refused locally, or the object changed. | Fix the command only within the forms. For `next_invalid`, `next_expired` or `source_changed`, start again from the first page or window. For `stale` or `confirm_mismatch`, review again. |
| 3 | `credential_missing`, `credential_unsafe`, `credential_invalid`, `credential_route`, `signin_required`, `refresh_interrupted`, `credential_not_saved`, `key_missing`, `key_unsafe`, `state_unsafe`, `busy`, `receipt_unreadable`, `receipt_not_writable`, `review_missing`, `review_expired`, `review_same_turn`, `duplicate`, `repeat_mismatch`, `unknown_receipt` | A local file or state needs the user, or a write precondition is not met. | Stop. The user fixes credentials in their own terminal ([setup.md](setup.md)); never read or list the folder. For `review_*`, review again in a new turn. For `duplicate`, tell the user. |
| 4 | `credentials_refused`, `refresh_refused`, `signin_refused`, `unauthorized`, `scope_missing`, `scope_excess`, `forbidden`, `host_mismatch`, `account_mismatch`, `hosting_not_allowed` | Zoom refused the credential, a scope or the access, or the identity is not the pinned one. | Stop and explain the code. For `scope_excess`, the user removes the named scopes from the app. |
| 5 | `outcome_unknown`, `accepted_unverified`, `receipt_not_finalized` | A write may have happened, or happened without a reply that can be checked. | Never repeat it. Tell the user and offer `reconcile`; only the user resolves it. |
| 6 | `user_not_found`, `meeting_not_found`, `recording_not_found`, `transcript_not_found`, `not_found`, `file_not_found`, `outside_host` | No such object, or it belongs to another host. | Check that the ID came from the output or the user. |
| 7 | `rate_limited`, `cooldown_active`, `daily_cap_reached` | A Zoom rate limit, or the skill's own write limits. | Stop every Zoom command for this request and tell the user `retry_after_seconds`. Run again only if the user asks. |
| 8 | `network_error`, `tls_failed`, `deadline_exceeded`, `zoom_unavailable` | Network, certificate check, time, a redirect or a server error. No retry was made. | Try once more only if the user agrees; for `tls_failed`, stop. |
| 9 | `file_not_transcript`, `file_not_ready`, `file_too_large`, `file_unavailable`, `download_refused`, `download_failed`, `download_html`, `vtt_invalid` | The transcript cannot be read. | Stop and report it; `download_refused` names the host. With a Server-to-Server app, `download_html` or `download_failed` may mean the app owner's role lacks "View the recording content". |
| 10 | `not_sent` | The write never left this computer. | Nothing changed in Zoom; review again if the user still wants it. |
| 11 | `writes_blocked` | An unresolved write blocks writes for this host. | Tell the user and offer `reconcile`; the user runs `resolve` in their own terminal. |
| deadline exceeded | none | Branespace stopped the command after 120 seconds. | Tell the user; do not repeat it. After a write, run `reconcile`. |
| 127 or 126, stderr starts with `env:` | none | `/usr/bin/env` could not start `/usr/bin/python3`. | Tell the user: [setup.md](setup.md). |
| 1 or another code, stdout empty, stderr starts with `xcrun:` or `xcode-select:` | none | On macOS, `/usr/bin/python3` hands off to Xcode or the Command Line Tools, which are missing or not set up; the script never started. | Do not retry. Tell the user: [setup.md](setup.md). |
