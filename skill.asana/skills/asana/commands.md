# asana_rest.py command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:
- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits; it runs its first argument, `/usr/bin/python3`.
- `arguments`: literal argv entries; no shell parses them.
- `cwd`: the plan's working directory, the turn's `work` folder (WORK_DIR).

Branespace runs the command with a sealed environment (`PATH`, `HOME`,
`USER`, `LOGNAME`, `LANG=C`, `LC_ALL=C`, `PWD`, `TMPDIR=/tmp`), with no
terminal and empty input. The script reads only `HOME`, to find the credential
and policy files, and checks that it is the account's home folder; it refuses
the variables OpenSSL and the library loader still read despite `-I` (see
the fixed prefix below). Never add `NAME=value` arguments.

Limits per command: at most 8,192 bytes per argument; stdout is cut off at
786,432 bytes, and the script itself prints less than 65,536; Branespace stops
a command after 120 seconds. The script aims to stop after about 80 seconds,
starts no request with less than 20 seconds left, makes at most 5 requests to
Asana's API and at most 7 requests in all, and never retries.

## Fixed prefix

Every command starts with these five arguments, in this order, each once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The system's Python 3.9 or later, by its fixed path. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` runs in the process that holds the credential. |
| `-B` | Writes no bytecode into the skill copy. |
| `SCRIPT` | This skill's own `asana_rest.py`, never a path from anywhere else. It loads its helper modules from its own folder. |

Before it loads OpenSSL, touches any file or uses the network, the script
checks all three flags and the Python version (exit code 2, `bad_prefix`),
that none of `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`,
`OPENSSL_CONF_INCLUDE`, `OPENSSL_MODULES`, `OPENSSL_ENGINES`, `DEVELOPER_DIR`
or any `LD_` or `DYLD_` variable is set (`unexpected_environment`, naming
the variable, never its value), that it runs on a POSIX system, such as
macOS or Linux (`unsupported_platform`), and that `HOME` is the account's
home folder (`unexpected_environment`, `HOME`).

## Values

SCRIPT is `<workspace_path>/asana_rest.py` from this skill's own read. Options
follow the command word, each once, in the order shown, written
`--name=value`. The script refuses a repeated option, an abbreviation, a
split `--name value`, a positional argument or anything else (exit code 2,
`bad_arguments`, naming the option).

- WORKSPACE_GID, PROJECT_GID, TASK_GID, ATTACHMENT_GID: an opaque Asana id
  of 1 to 128 letters, digits, `_` or `-`, copied from a `gid` field.
- `--filter=incomplete` is sent as `completed_since=now`, `--kind=comments`
  as `resource_subtype=comment_added` and `--order=newest` as
  `sort_ascending=false`; no other value is accepted.
- NEXT: the signed `next` of the previous output of the same command word,
  at most 7,700 bytes as a whole `--next=` argument, carrying its options.
- N: one digit from 2 to 4.

Every request is a `GET` to `https://app.asana.com/api/1.0` with fixed
`opt_fields`. A listing reads its parent again first, on every page.

## 1. Check the setup

Contacts nobody. It reads both files to check them, never printing or sending their values.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "check"], "cwd": "WORK_DIR"}
```

Output `data`: `python`, `isolated`, `no_site`, `dont_write_bytecode`,
`utf8_mode`, `ssl_library`, `ca_certificates`, `tls_minimum`, `credential`
and `policy` (each `ok`, `missing`, `unsafe` or `invalid`), `credential_kind`
(`oauth`, `personal_access_token` or null), `policy_counts` and
`project_scope` (`listed`, or `all` for an empty `project_ids`). Exit code 0
when both files are usable, otherwise 3 with the same `data`. It never prints
a GID from the policy or any part of the credential.

## 2. Who am I

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "whoami"], "cwd": "WORK_DIR"}
```

`GET /users/me`, then the token check `POST https://app.asana.com/-/token_info`.
Output `data`: `user` (`gid` and `name`, never an email), `credential_kind`,
`policy_counts`, `project_scope`, `token_active`, `token_expires_at` (a
personal access token's expiry as Asana reports it, UTC; null for OAuth,
whose sign-in lasts until the app is deauthorized) and `scopes` (OAuth only;
null for a personal access token).

With OAuth, every network command first sends one refresh request,
`POST https://app.asana.com/-/oauth_token`, then the token check, and stops
with exit code 4, `scope_excess`, on any scope beyond the seven read scopes
of setup.md. With a personal access token, only `whoami` sends the token check.

## 3. Workspaces

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "workspaces"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "workspaces", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /workspaces`. Output `data`: `rows` (each `gid`, `name`, `organization`
and `allowed`), `withheld` (rows outside the policy, counted, never named),
`page` and `pages_fetched`. Without a policy, `workspaces` and `projects`
run only when stdin and stdout are terminals, with `allowed: false`; under
Branespace only a forbidden wrapper such as `script` or `expect` fakes them.

## 4. Projects

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "projects", "--workspace=WORKSPACE_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "projects", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /workspaces/{workspace}/projects` with `archived=false`, for an allowed
workspace only. Output `data`: `workspace` (`gid`), `rows` (each `gid`,
`name`, `archived`, `workspace`, `modified_at`, `view` and `allowed`; with a
project list, only those), `withheld`, `page` and `pages_fetched`. Asana
warns that this listing may time out for large domains. A project of another
workspace refuses the page.

## 5. One project

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "project", "--project=PROJECT_GID"], "cwd": "WORK_DIR"}
```

`GET /projects/{project}`. Output `data`: `project` (the row fields, without
`allowed`, plus `notes` of up to 8,000 characters).

## 6. Sections

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "sections", "--project=PROJECT_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "sections", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /projects/{project}`, then `GET /projects/{project}/sections`. Output
`data`: `project` (`gid` and `name`), `rows` (each `gid` and `name`), `page`
and `pages_fetched`. A section of another project refuses the page.

## 7. Tasks

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "tasks", "--project=PROJECT_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "tasks", "--project=PROJECT_GID", "--filter=incomplete"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "tasks", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /projects/{project}`, then `GET /projects/{project}/tasks`. Output
`data`: `project` (`gid` and `name`), `filter`, `rows` (each `gid`, `name`,
`completed`, `subtype`, `modified_at`, `due_on`, `due_at`, `workspace`,
`assignee`, `parent`, `memberships` in allowed projects and the count
`memberships_outside`), `page` and `pages_fetched`. A row without the listed
project as a direct membership, or in another workspace, refuses the page.

## 8. One task

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "task", "--task=TASK_GID"], "cwd": "WORK_DIR"}
```

`GET /tasks/{task}`. Output `data`: `task` (the row fields plus `notes` of
up to 20,000 characters, `start_on`, `start_at`, `num_subtasks`,
`custom_fields` and `stamp`, a SHA-256 over its fields and memberships). It
needs an allowed workspace and, with a project list, a direct membership in
it; inherited membership through a parent task never counts. Custom fields
can come from projects inherited through parent tasks, outside the allowlist.

## 9. Subtasks

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "subtasks", "--task=TASK_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "subtasks", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /tasks/{task}`, then `GET /tasks/{task}/subtasks`, one level only.
Output `data`: `task` (`gid` and `name`), `rows` (the task row shape),
`withheld` (subtasks outside the policy, never named), `page` and
`pages_fetched`. A subtask of another parent refuses the page.

## 10. Comments and activity

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "stories", "--task=TASK_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "stories", "--task=TASK_GID", "--order=newest"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "stories", "--task=TASK_GID", "--kind=comments"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "stories", "--task=TASK_GID", "--kind=comments", "--order=newest"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "stories", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /tasks/{task}`, then `GET /tasks/{task}/stories`. Output `data`: `task`
(`gid` and `name`), `kind`, `order`, `rows` (each `gid`, `subtype`, `kind`,
`text` of up to 10,000 characters, `created_at` and `author`), `page` and
`pages_fetched`. `kind` is `comment` for the subtype `comment_added`,
otherwise `activity`. A story of another task, or any story but a comment
under `--kind=comments`, refuses the page. With `--order=newest`, Asana may
truncate a very large feed before ordering it. No HTML text is requested.

## 11. Attachments

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "attachments", "--task=TASK_GID"], "cwd": "WORK_DIR"}
```

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "attachments", "--next=NEXT"], "cwd": "WORK_DIR"}
```

`GET /tasks/{task}`, then `GET /attachments` with `parent`. Output `data`:
`task` (`gid` and `name`), `rows` (each `gid`, `name`, `host`, `created_at`,
`size` and `text_readable`), `page` and `pages_fetched`. No download, view
or permanent address is ever printed.

## 12. Text of a native attachment

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-S", "-B", "SCRIPT", "attachment-text", "--task=TASK_GID", "--attachment=ATTACHMENT_GID"], "cwd": "WORK_DIR"}
```

`GET /tasks/{task}`, `GET /attachments/{attachment}` with its download
address, one download without the token, then both reads again. The file
must be stored by Asana, named `.txt`, `.md`, `.csv`, `.json` or `.log`, at
most 5 MiB. Its host must be on the script's fixed list, empty in this
version, so every download stops with `download_refused` naming the host. A
redirect is never followed. Output `data`: `task` (`gid` and `name`),
`attachment` (`gid`, `name`, `created_at`, `bytes` and `sha256`),
`download_host`, `text` (the first 16,000 bytes, as UTF-8 with replacement
characters) and `text_truncated`. A change during the download keeps nothing.

## Paging

- A listing has at most 10 pages of 25 rows. `--pages=N` fetches up to N
  pages in one command, but from page P at most 11 - P.
- `next` is printed only when Asana returned an offset, the window has room
  and the whole `--next=` argument fits in 7,700 bytes. Signed with a key
  derived from the credential and carrying the policy's digest, it works only
  for the same command, credential and policy, and only for 15 minutes.
- `next_status`: `more`, `none`, `window_end`, `repeated` (an offset Asana
  already gave in this window), `too_long` (no `next`: its offset is too
  long), `budget` or `deadline` (the next page would not fit or had no time,
  so `next` starts at it), or `truncated` (one page alone did not fit, rows
  were dropped from its end, and `next` is null so that no row is skipped).
- Any error on any page discards every page of the command. Asana's offsets
  expire too, probably as `request_refused` on a `--next` page (unverified).

## Output

stdout holds two lines: the script's own line, then the result. A refusal
by the prefix checks prints only the result line.

```text
{"event": "script", "version": "0.1.0", "sha256", "model_sha256", "fetch_sha256", "signin_sha256"}
{"schema": "branespace.skill.asana.result.v1", "command", "status": "ok", "exit": 0,
 "calls": [{"endpoint", "status"}], "untrusted", "data", "coverage", "next", "next_status",
 "truncated"}
{"schema", "command", "status": "error", "exit", "calls", "untrusted": false,
 "error": {"code", "message", ...}, "truncated": false}
```

Every non-ASCII, bidirectional or invisible character appears as a
`\uXXXX` escape. `calls` names each request by its route, never by a GID. A
value longer than its limit is never cut silently: names allow 500
characters, attachment names 255, project notes 8,000, task notes 20,000,
story text 10,000 and custom-field values 1,500, and a cut adds the field's
name to its object's `cut` list. More than 100 memberships or custom fields
refuse the reply. A result over the output limit drops rows from the end of
one page, or shortens one object's long text or lists; `truncated` is true
and `data.omitted` says what was dropped.

Some errors add fields to `error`, each listed before the codes that may
carry it; no other error adds any:

- `option`, the option's name: `bad_arguments`.
- `variable`, the variable's name, never its value: `unexpected_environment`.
- `scopes`, at most 20 granted scopes beyond reading: `scope_excess`.
- `http_status`: `request_refused`, `unauthorized`, `forbidden`,
  `premium_required`, `legal_blocked`, `sign_in_refused`, `not_found`,
  `rate_limited`, `asana_unavailable` and `download_failed`.
- `retry_after_seconds`, Asana's `Retry-After` in whole seconds from 1 to
  86,400, rounded up, or null: `rate_limited`.
- `host`, a host name only, or null: `download_refused` and `download_failed`.
- `type`, the error's class name: `internal_error`.

No error carries a token, secret, URL, path or Asana's message text.

## Exit codes and failures

| Exit | `error.code` | Meaning | What to do |
| --- | --- | --- | --- |
| 0 | none | Success. | Read `data`, `coverage` and `next`. |
| 1 | `bad_response`, `request_refused`, `output_too_large`, `internal_error` | Asana sent something the script does not accept, Asana refused the request with status 400 (probably an expired offset on a `--next` page, which is unverified, or a result set too large), or the script failed. | Stop and report it. For `request_refused` on a `--next` page, start again from page 1. |
| 2 | `bad_prefix`, `unexpected_environment`, `unsupported_platform`, `bad_arguments`, `next_invalid`, `next_expired`, `source_changed`, `terminal_required`, `input_invalid` | Refused locally, the listing no longer fits, or the source changed during `attachment-text`. | Fix the command only within the forms above. Restart the listing, or run `attachment-text` once more if the user agrees. `terminal_required` and `input_invalid` come only from the user's own sign-in. |
| 3 | `credential_missing`, `credential_unsafe`, `credential_invalid`, `credential_exists`, `policy_missing`, `policy_unsafe`, `policy_invalid` | The credential or policy file is missing, a link, not private to the user, malformed, or, for sign-in, already there. | Stop. The user repeats setup in their own terminal ([setup.md](setup.md)). Never read or list the folder. |
| 4 | `unauthorized`, `forbidden`, `premium_required`, `legal_blocked`, `scope_excess`, `refresh_rotated`, `sign_in_refused` | Asana refused the credential (401, or an inactive token), the access (403), the plan (402) or the region (451), or the OAuth token holds more than the read scopes. | Stop and explain. For `unauthorized`, the user checks that the credential was not revoked or did not expire, and for OAuth that the app is still authorized; for `scope_excess`, that the app grants only the read scopes; for `forbidden` with OAuth, the read scopes may not reach that data (setup.md step 3); for `refresh_rotated`, the saved sign-in no longer works: setup.md step 3 says what the user does. |
| 5 | `outside_allowlist` | The object is outside the policy file. | Tell the user; only the user edits the policy. |
| 6 | `not_found` | Asana returned 404. | Check that the GID came from the script's output or the user. |
| 7 | `rate_limited` | Asana's rate limit was reached (429). | Stop every Asana command for this request and tell the user `retry_after_seconds`. Run again only if the user asks. |
| 8 | `network_error`, `tls_failed`, `deadline_exceeded`, `asana_unavailable` | Network, certificate check, timeout, a redirect, a server error or any other status. No retry was made. | Try once more only if the user agrees; for `tls_failed`, stop. For a `projects` timeout, do not retry; ask the user for the project's GID or Asana link instead. |
| 9 | `attachment_not_native`, `attachment_not_text`, `attachment_too_large`, `attachment_unavailable`, `download_refused`, `download_failed` | `attachment-text` refused the file or its download. | Explain it. Never fetch the file another way. |
| deadline exceeded | none | Branespace stopped the command after 120 seconds. | Tell the user; do not repeat it. |
| 127 or 126, stderr starts with `env:` | none | `/usr/bin/env` could not start `/usr/bin/python3`. | Tell the user: setup step 4 in setup.md. |
| 1 or another code, stdout empty, stderr starts with `xcrun:` or `xcode-select:` | none | On macOS, `/usr/bin/python3` hands off to Xcode or the Command Line Tools, which are missing or not set up; the script never started. | Do not retry. Tell the user: setup step 4 in setup.md. |
