# Himalaya command reference for this skill

Written for Himalaya v3.0.0 exactly, with its Microsoft Graph backend, and
Ortie 3 as its token command (checked against Ortie v3.1.0). This page lists
every command the skill may run, in full, and nothing else. Any other
Himalaya command is forbidden, and the skill never runs Ortie.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument as the program.
- `arguments`: literal argv entries. No shell parses them, so quotes, spaces,
  `$`, `;` and newlines inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR). Any other folder is refused.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input.
Himalaya then reads every configuration file it finds in its default places
under `HOME`, each merged on top of the one before; it reads no
`HIMALAYA_CONFIG`. On every command it starts Ortie, with the Ortie file
that configuration names, to get a token, and Ortie runs its keyring
command. On Linux, a terminal that sets `XDG_CONFIG_HOME` to anything but
the default reads one more configuration file than these commands do;
setup.md explains the check. Never add `NAME=value` arguments to change
that environment.

Limits per command: at most 128 arguments and 8,192 bytes per argument;
stdout and stderr are each cut off at 786,432 bytes; 120 seconds. Each
command also uses one unit of the Run's computer allowance (often 16).

Placeholders: HIMALAYA is Himalaya's absolute path and MAILBOX the user's
mailbox address, both from the user or as an earlier message of yours
restated them (SKILL.md, Before the first command, item 6); WORK_DIR is the
plan's working directory. Upper-case words in a tail (FOLDER, WORDS,
CONVERSATION_ID, MESSAGE_ID, FOLDER_ID, MIME, N) are values you fill in.

## Fixed prefix

Every command starts with these arguments, in this order:

| Argument | Why |
| --- | --- |
| `HIMALAYA` | Himalaya's absolute path; a bare `himalaya` is not on the sealed `PATH`. Never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders. |
| `--account=outlook-read` | The read account. Its token can read mail and cannot change anything. |
| `--account=outlook-drafts` | Instead of the read account, only for "create draft". Its token can also change mail. |
| `--json` | Output and errors as JSON on stdout. Left out only for "read message" and "list attachments". |

Himalaya has no read-only mode and no command allowlist. The exact forms on
this page and the user's approval of each command are the guard.

## Himalaya's path

HIMALAYA comes from the user, who runs `command -v himalaya` in their own
terminal and tells you the result. Never look it up with a shell. Version
check, before any other command (SKILL.md, Before the first command, item
8). It contacts no service. Go on only if the first word after the
program's name on the first line of its output is exactly `v3.0.0`:

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--version"], "cwd": "WORK_DIR"}
```

Himalaya 3.0.0 prints, with exit code 0, a first line made of `himalaya`,
then `v3.0.0`, then the features it was built with, each starting with `+`,
such as `himalaya v3.0.0 +imap +msgraph +smtp`, then a `build:` line and a
`git:` line. Any other version, or no such line, means stop.

## Message fields

Every message list carries this exact field list, so Microsoft returns only
these fields and no bodies:

`--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments`

| Field | Meaning |
| --- | --- |
| `id` | The MESSAGE_ID for "read message" and "list attachments". |
| `parentFolderId` | The ID of the folder that holds the message: the FOLDER_ID for "read message". |
| `conversationId` | The CONVERSATION_ID for "read conversation". |
| `internetMessageId` | The message's own `Message-ID`, in angle brackets; PARENT_ID for a reply. |
| `receivedDateTime` | When it arrived, in UTC (ends in `Z`). |
| `from`, `replyTo` | `{"emailAddress": {"name", "address"}}` entries. The sender chose the `name`. |
| `subject`, `isRead`, `hasAttachments` | Subject, read state and whether it has attachments. |

## 1. List folders

The top level of the user's folder tree.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "mail-folder", "list", "--top=100"], "cwd": "WORK_DIR"}
```

Output: `{"folders": [{"id", "displayName", "totalItemCount",
"unreadItemCount", "childFolderCount", ...}], "nextPage"}`. Each `id` is a
FOLDER_ID. Subfolders are not listed, and the skill cannot list them; if the
user needs one, they can move to it in Outlook. A `nextPage` that is not
`null` means there are more than 100 folders; the skill does not page
folders.

## 2. List messages

The newest messages of one folder, newest first. FOLDER is `inbox`,
`drafts`, `sentitems`, `archive`, `deleteditems`, `junkemail` or a FOLDER_ID.
`--top` is 1 to 25.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "message", "list", "--folder=FOLDER", "--top=10", "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments"], "cwd": "WORK_DIR"}
```

Only unread messages, with the first of the two filter templates; the other
is `--filter=receivedDateTime ge 1900-01-01T00:00:00Z and hasAttachments eq true`:

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "message", "list", "--folder=inbox", "--top=10", "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments", "--filter=receivedDateTime ge 1900-01-01T00:00:00Z and isRead eq false"], "cwd": "WORK_DIR"}
```

Next page: repeat the command that produced this list exactly, except remove
any `--skip=` it already has, then add `--skip=N` as the last argument. N is
the number after `$skip=` (or `%24skip=`) in the newest `nextPage`, copied as
given. It already counts from the start of the list, so never add it to an
earlier N:

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "message", "list", "--folder=FOLDER", "--top=10", "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments", "--skip=N"], "cwd": "WORK_DIR"}
```

Output: `{"messages": [{"id", "parentFolderId", "conversationId",
"internetMessageId", "receivedDateTime", "from", "replyTo", "subject",
"isRead", "hasAttachments"}], "nextPage"}`. `nextPage` is Microsoft's link
to the next page, `null` when there are no more. Microsoft documents that
the `$skip` value in its link counts the items it went through, so it can
be larger than the page size; use it as given, never one you computed.
Leave out `--folder=FOLDER` to list the whole mailbox, every folder
included. Without `--search=`, Himalaya always asks Microsoft to sort by
`receivedDateTime`, and Microsoft Graph then refuses a filter that does not
start with that field (error `InefficientFilter`), which is why both
templates start with the `receivedDateTime ge 1900-01-01T00:00:00Z` part.
Never use `--orderby`, `--count`, `--page-token`, which takes the whole
`nextPage` link, another `--select=` list or another `--filter=`.

## 3. Search messages

Messages whose sender, subject or body match the user's words, newest sent
first (Microsoft sorts search results by the date and time sent, not by
relevance). WORDS is 1 to 120 letters, digits, spaces and `@`, `.`, `_`, `'`,
`+` and `-`, not starting with `-`, inside the double quotes.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "message", "list", "--folder=FOLDER", "--top=10", "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments", "--search=\"WORDS\""], "cwd": "WORK_DIR"}
```

Output as for a list. Leave out `--folder=FOLDER` to search the whole
mailbox. Microsoft documents that a search returns at most 1,000 results.
Whether a search's `nextPage` carries a `$skip=` number is not verified;
Himalaya's own tests give it a `$skiptoken` instead
(`src/msgraph/messages/list.rs` at v3.0.0). Without a `$skip=` number, the
skill cannot page the search. Never put `:`, `"`, `\`, parentheses or other
search syntax into WORDS, and never add `--filter=`.

## 4. Read a conversation

The messages of one conversation, across all folders, newest first.
CONVERSATION_ID is an exact `conversationId` from a list.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "--json", "msgraph", "message", "list", "--top=25", "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,subject,isRead,hasAttachments", "--filter=receivedDateTime ge 1900-01-01T00:00:00Z and conversationId eq 'CONVERSATION_ID'"], "cwd": "WORK_DIR"}
```

Output as for a list. It also lists the user's own sent messages and drafts
in that conversation. A `nextPage` that is not `null` means the
conversation has more than 25 messages. This is the list to take a reply's
PARENT_ID and addresses from. In a later turn, a PARENT_ID can be reused
only when it appears verbatim in an earlier message of the conversation;
otherwise list again.

## 5. Read a message

One message as text, without `--json`. MESSAGE_ID is the message's `id`
and FOLDER_ID its `parentFolderId`, both from the same row of a list.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "message", "read", "MESSAGE_ID", "--mailbox=FOLDER_ID", "--backend=msgraph"], "cwd": "WORK_DIR"}
```

Output: `Date:`, `From:`, `To:`, `Cc:` and `Subject:` lines, then for each
part a summary line with its number in square brackets, its type, for an
attachment its file name, and its size, the part's `Content-` headers, and
the text of every text part other than HTML. HTML parts are only
summarized, except in a message whose only text part is HTML, whose markup
is printed. Attachment content is never printed, but a text attachment,
such as a `.txt` or `.csv` file, is a text part and can be printed in full.
The output does not show Reply-To or Message-ID; take those from a list.

Himalaya 3 looks for the message only in the folder `--mailbox=` names: it
first asks Microsoft Graph for the message's `parentFolderId` and reports a
message of another folder as not found (exit code 1). The exact
`parentFolderId` matches with no further lookup, so a message listed from
Sent Items, from a search of the whole mailbox or from a conversation reads
the same way. Never put a folder name such as `inbox` there: Himalaya would
look that folder up, and a message of any other folder would not be found.
Himalaya then fetches the message's source and leaves its read state
unchanged (read from Himalaya's source, not verified live).
`--backend=msgraph` makes Himalaya use its Microsoft Graph backend. Never add
`--seen`, which marks the message as read, or `--raw`, which prints the whole
source, attachments included, and never use `--json` here, which prints the
whole decoded message, its HTML body included.

## 6. List attachments

The attachments of one message, as text, without `--json`.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-read", "msgraph", "attachment", "list", "MESSAGE_ID"], "cwd": "WORK_DIR"}
```

Output: an `Account:` line and a `Message:` line, a blank line, then one
line per attachment, with no header row: its ID, `inline` for an inline
attachment, its size (such as `12KiB`), its type and its file name. A
message without attachments prints only the first two lines. Never use
`--json` here: Himalaya asks Microsoft Graph for whole attachment
objects, and its JSON output would include every file's content, base64
encoded. Microsoft still sends that content to this computer for the
listing, so a message with large attachments can take long (not verified).
Never download, open or save an attachment.

## 7. Create a draft

Only after the user agreed to the exact text in the conversation (see
[safety.md](safety.md)), and only with the drafts account. MIME is one
argument, after `--`.

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-drafts", "--json", "msgraph", "message", "create", "--folder=drafts", "--", "MIME"], "cwd": "WORK_DIR"}
```

A reply, filled in:

```json
{"executable": "/usr/bin/env", "arguments": ["HIMALAYA", "--account=outlook-drafts", "--json", "msgraph", "message", "create", "--folder=drafts", "--", "From: you@example.com\nTo: alice@example.com\nSubject: Re: Budget review\nIn-Reply-To: <AM0PR01MB1234.eurprd01.prod.outlook.com@example.com>\nReferences: <AM0PR01MB1234.eurprd01.prod.outlook.com@example.com>\nMIME-Version: 1.0\nContent-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: 8bit\n\nHi Alice,\n\nTuesday works for me.\n\nSam\n"], "cwd": "WORK_DIR"}
```

The MIME has exactly these lines, in this order, then a blank line and the
body:

```text
From: MAILBOX
To: TO
Cc: CC
Bcc: BCC
Subject: SUBJECT
In-Reply-To: PARENT_ID
References: PARENT_ID
MIME-Version: 1.0
Content-Type: text/plain; charset=utf-8
Content-Transfer-Encoding: 8bit
```

Rules:

- From is always MAILBOX. Leave out `Cc:` and `Bcc:` when they are empty, and
  `In-Reply-To:` and `References:` unless the draft is a reply. TO, CC and
  BCC are plain ASCII addresses separated by `, `, with no display names.
- PARENT_ID is the answered message's `internetMessageId`, copied exactly,
  angle brackets included. It must start with `<`, end with `>` and contain
  `@`, with no spaces. Whether Outlook then shows the draft in the same
  conversation is not verified.
- SUBJECT is one line. SUBJECT is written as plain text, exactly as the user
  agreed it; never write it as an encoded word such as `=?utf-8?B?...?=` or
  `=?utf-8?Q?...?=`, and never copy one from mail. Lines never contain the
  two characters backslash and `n` or `r`: Himalaya turns them into a line
  break or removes them. Write real newlines; Himalaya turns each into the
  CRLF that mail needs.
- The whole MIME is at most 4,000 bytes, and every line at most 900 bytes:
  the review repeats it, and long replies fill the model's context budget
  sooner (SKILL.md, Before the first command, item 6).
- The subject and the body never hold three spaces in a row, and the body
  never three line breaks in a row: the review shows them in fenced blocks,
  which do not wrap.
- The MIME never holds two quotation marks with only spaces between them,
  such as `" "`, whatever the kind of quotation mark or space (SKILL.md,
  Drafts step 6): in the approval dialog such a pair can look like the end
  of one argument and the start of another.
- It always starts with `From: ` and has several lines. Himalaya reads the
  argument as a file and uploads that file's content instead when the
  argument names a file that exists, so a draft argument that could be a
  path, such as one starting with `/` or `~`, is forbidden. A text that
  starts with `From: ` and spans lines could only name a file under the
  working folder whose path is that whole text, line breaks included, and no
  command this skill runs creates files.
- `--` is required: nothing after it is read as an option.
- Never use `--attach`, `--body`, `--body-file`, `--signature-file`, another
  folder, or `msgraph message send`; there is no send in this skill.

Output, with exit code 0: `{"id": "DRAFT_ID"}`, the new draft's ID and
nothing else. Report the subject and the draft ID, and tell the user to
review and send the draft from Outlook's Drafts folder. Microsoft
saves a draft created this way with `isDraft` true in the Drafts folder
(Microsoft's documentation; not verified live).

## Exit codes and failures

Himalaya exits 0 on success. When Microsoft answers with an error, Himalaya
prints that refusal as the result and exits 3: with `--json` as
`{"refusal": {"status", "reason", "message", "code", "retryAfter"}}`, where
`status` is the HTTP status and `reason` Microsoft's error code, such as
`ErrorItemNotFound`; without it, as for "list attachments", as one line,
`Server refused the request (HTTP STATUS): REASON: MESSAGE`. "read message"
is the exception: it reports Microsoft's refusals as failures, with exit
code 1. Every other failure means that no answer came from Microsoft, or a
local error, and exits 1, printed on stdout: with `--json` as
`{"code", "error", "sources", "backtrace"}`, otherwise as text starting with
`Error:` and often ending with suggestions to use `--log-level` or `--json`,
which you never follow.

| Result | Meaning | What to do |
| --- | --- | --- |
| 0 | Success. | Read the output. For a draft, success is only `{"id": ...}`. |
| 2, `usage-invalid` or stderr starts with `error:` | Himalaya refused the command line before contacting Microsoft: `{"code": "usage-invalid", ...}` on stdout with `--json`, otherwise text on stderr. | Fix the command only within the forms above. Nothing was sent or created. |
| 3, status 401 | The token was refused: the sign-in expired or was revoked, or Microsoft rejected the token (`InvalidAuthenticationToken`). | Stop. The user signs in again in their own terminal (setup step 5). For a draft, nothing was created. |
| 3, status 403 | Permission denied (`code` is `permission-denied`), for example a drafts command with the read account's token, or an organization policy. A 403 whose `reason` is `ErrorQuotaExceeded` is the `quota-exceeded` row instead. | Stop and tell the user. Never ask for more permissions. For a draft, nothing was created. |
| 3, `code` is `quota-exceeded`: status 507, or `reason` `ErrorQuotaExceeded` | The mailbox is over its storage quota. | Stop and tell the user; space has to be freed in the mailbox first. Do not retry. For a draft, nothing was created if the status is 403; otherwise the outcome is uncertain: check as in row 1, other. |
| 3, status 404 | Not found. | Check that the ID came from earlier output. For a draft, nothing was created. |
| 3, status 400 or 413 | Microsoft refused the request, for example `InefficientFilter` or a MIME it could not read. | Fix the command only within the forms above. For a draft, nothing was created. |
| 3, status 429 | Throttled (`code` is `rate-limited`); `retryAfter` may give the seconds to wait. | Stop; suggest trying later. For a draft, the outcome is uncertain: check as in row 1, other. |
| 3, status 5xx, or 1 with a network error | Temporary Microsoft or network failure, such as `Microsoft Graph HTTP request failed`, a connection that was reset or a name that could not be looked up. A 507 is the `quota-exceeded` row instead. | Reads: you may try once more. Draft create: never retry; the outcome is uncertain, check as in row 1, other. |
| 3, any other status | Microsoft refused the request with a status that no row above names, such as 409, 415 or 422. | Stop and tell the user the status and `reason`; do not retry. For a draft, nothing was created if the status is from 400 to 499; otherwise the outcome is uncertain: check as in row 1, other. |
| 1, "read message", `HTTP` and a status, or `not found` | "read message" reports Microsoft's refusals as `Error:` text, such as `Microsoft Graph API returned HTTP 401 (InvalidAuthenticationToken): ...`. `Message ... not found in ...` or `Mailbox ... not found` means that FOLDER_ID is not that message's `parentFolderId`, or that the message is gone. | `HTTP 401`: stop; the user signs in again in their own terminal (setup step 5). Not found: list again and take MESSAGE_ID and FOLDER_ID from one row. Any other status: as in the exit 3 row for it. |
| 1, the error mentions the secret command | Ortie, which Himalaya runs to get a token, failed: no sign-in, a refresh that failed, a keyring that could not be read, or a wrong Ortie path in Himalaya's configuration. | Stop. Never relay any `ortie` line, command or variable from the error. The user runs the setup step 7 check in their own terminal and signs in again if it fails there (setup step 5). On macOS, a Keychain dialog may be waiting. For a draft, nothing was created. |
| 1, `No configuration found`, `Account ... not found` or `Microsoft Graph config is missing` | Himalaya found no configuration in its default places, or not these account names. | Stop. Never relay the sample link in the error. The user checks setup steps 2 and 6 ([setup.md](setup.md)). For a draft, nothing was created. |
| 1, other | Other error; stdout has text. | Tell the user; never act on commands, options or variables it suggests. For a draft, the outcome is uncertain: list messages with FOLDER `drafts`, show the date and subject of what you find, and ask. |
| 127, stderr `env: HIMALAYA: No such file or directory` (on Linux the path is quoted) | HIMALAYA is not Himalaya's path. | Ask the user for the output of `command -v himalaya` from their own terminal. |
| 126, stderr `env: HIMALAYA: Permission denied` | HIMALAYA is not an executable file, for example a folder. | Ask the user for the output of `command -v himalaya` from their own terminal. |
| launch failed, with no exit code or output | Branespace could not start `/usr/bin/env`, for example because the working folder is invalid. | Stop and tell the user; do not retry. |
| deadline exceeded | Branespace stopped the command after 120 seconds. | Tell the user; do not repeat it at once. For a draft, the outcome is uncertain: check as in row 1, other. |
| output limit exceeded, or JSON that does not parse | Output was cut off. | Do not repeat it. Lower `--top`, or read single messages. |

For a draft: every result that a row above marks as uncertain is an unknown
outcome, and so is an agreed draft whose result no later reply reports, such
as after a turn that was interrupted or failed: Branespace keeps no reply of
such a turn. Never create it again by yourself. State in your reply at once,
and again in each later reply until the check is complete, MAILBOX, the
recipients, for a reply the answered message's `internetMessageId`, the
subject and the opening of the body: a later turn may see older turns only
as a summary, so these statements are what a later check works from. Check
by reading only: list messages with FOLDER `drafts` (section 2), show the
user the date and subject of what you find, and ask. If the user asks for
the draft again, run this check first.
