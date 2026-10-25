# Command reference for the adobe-pdf skill

This page lists every command the skill may run, in full, and nothing else.
Any other command is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument as the program.
- `arguments`: literal argv entries. No shell parses them, so spaces, quotes,
  `$` and `;` inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR). Any other folder is refused. The script writes nothing there.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. Never
add `NAME=value` arguments to change that environment.

Limits per command: at most 128 arguments, 8,192 bytes per argument and
65,536 bytes in total; stdout and stderr are each cut off at 786,432 bytes;
120 seconds. The script keeps its own stdout under 131,072 bytes. Each
command also uses one unit of the Run's computer allowance (often 16).

Placeholders: SCRIPT is this turn's materialized `adobe_pdf.py`, which is
`workspace_path` from the skill read result followed by `/adobe_pdf.py`, and
WORK_DIR is the plan's working directory. Upper-case words in a tail
(CREDENTIALS, REGION, PDF, SHA256, BYTES, PAGE_LEVEL, ELEMENTS, LEVEL, JOB_ID,
INDEX, COUNT) are values you fill in by the rules in SKILL.md. CREDENTIALS
and REGION come from the user or as an earlier message of yours restated
them (SKILL.md, Before the first command, item 7).

## Fixed prefix

Every command starts with these arguments, in this order, each exactly once:

| Argument | Why |
| --- | --- |
| `/usr/bin/python3` | The fixed interpreter, so the approval is plain. The sealed `PATH` would find the same program. |
| `-I` | Isolated mode: Python ignores `PYTHON` variables and the user's site packages. The script refuses to run without it. |
| `-B` | Python writes no bytecode files. The script refuses to run without it. |
| `SCRIPT` | This turn's copy of `adobe_pdf.py`. Its folder is the Working directory with the final `/work` replaced by `/inputs/skill-` and 32 hex characters. |

Every output starts with one line naming the script's `version` and the
`sha256` of its own file, which the README pins, so anyone can see afterwards
which script ran.

## 1. Check the credential

Requests a token from the region's Adobe host. No document is sent and no
Document Transaction is used. It writes no state.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "check", "--credentials=CREDENTIALS", "--region=REGION"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "check", "ok": true, "exit": 0, "region", "credential_key",
 "token_type", "expires_in_seconds"}
```

`credential_key` is 12 hex characters derived from the client ID; the client
ID, the secret and the token are never printed.

## 2. Inspect a PDF

Reads the PDF locally and lists earlier jobs for the same bytes. No network.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "inspect", "--input=PDF"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "inspect", "ok": true, "exit": 0, "realpath", "bytes", "sha256",
 "pdf_header", "previous_jobs": [JOB], "limits"}
```

JOB, here and in `jobs`, has these fields, where `input` is the first 12
characters of the sha256:

```text
{"job", "created", "operation", "options", "region", "state", "stage",
 "input", "input_bytes", "fetched", "cleanup", "cleanup_targets"}
```

Use `bytes` and `sha256` exactly in the submit command.

## 3. Submit a properties job

Uploads the whole PDF to Adobe in REGION and starts one PDF Properties job.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "submit-properties", "--credentials=CREDENTIALS", "--region=REGION", "--input=PDF", "--sha256=SHA256", "--bytes=BYTES", "--page-level=PAGE_LEVEL", "--send-whole-pdf-to-adobe"], "cwd": "WORK_DIR"}
```

Output, one line each, in order:

```text
{"event": "script", "version", "sha256"}
{"event": "claimed", "job"}
{"command": "submit-properties", "ok": true, "exit": 0, "job", "state",
 "stage", "operation", "options", "region", "next": "status",
 "cleanup_targets"}
```

The `claimed` line comes before any request. The script writes a receipt
before every network stage (`token`, `allocate`, `upload`, `submit`), so the
stage of a failure is always known. A job for the same file, operation,
options, region and credential that may already exist is refused with
`duplicate_job`.

## 4. Submit an extraction job

Uploads the whole PDF to Adobe in REGION and starts one Extract job for text,
tables or both. The output is as in section 3.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "submit-extract", "--credentials=CREDENTIALS", "--region=REGION", "--input=PDF", "--sha256=SHA256", "--bytes=BYTES", "--elements=ELEMENTS", "--send-whole-pdf-to-adobe"], "cwd": "WORK_DIR"}
```

Extract supports at most 400 pages, or 150 for scanned files, and costs one
Document Transaction per 5 pages.

## 5. Submit a compression job

Uploads the whole PDF to Adobe in REGION and starts one Compress job. The
output is as in section 3.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "submit-compress", "--credentials=CREDENTIALS", "--region=REGION", "--input=PDF", "--sha256=SHA256", "--bytes=BYTES", "--level=LEVEL", "--send-whole-pdf-to-adobe"], "cwd": "WORK_DIR"}
```

Only when the user asked to run the same job again, after being told that an
earlier job exists and its state, append `--repeat-of=JOB_ID` with that
newest earlier job. It may be charged twice.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "submit-compress", "--credentials=CREDENTIALS", "--region=REGION", "--input=PDF", "--sha256=SHA256", "--bytes=BYTES", "--level=LEVEL", "--send-whole-pdf-to-adobe", "--repeat-of=JOB_ID"], "cwd": "WORK_DIR"}
```

## 6. Read a job's status

Requests a token and reads the job's status up to 8 times, at least 3
seconds apart and as long as Adobe's `retry-after` asks, within 75 seconds.
It never submits anything.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "status", "--credentials=CREDENTIALS", "--job=JOB_ID"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "status", "ok": true, "exit": 0, "job", "state", "stage",
 "reads", "adobe_error", "retry_after_seconds", "result_supported",
 "properties", "next", "cleanup_targets"}
```

`state` is `running` (ask the user before checking again), `succeeded` (run
`fetch`) or `failed` (explain `adobe_error`, then offer `cleanup`).
`properties` is a short summary for a properties job; signer names, document
info and fonts are never printed. A `succeeded` or `failed` job is reported
from its receipt without any request.

## 7. Fetch the result

Saves the result in the job's results folder. For a properties job it reads
the status once more; for extract and compress it asks Adobe for a fresh
download link for the recorded output and downloads it once. Before any
cleanup, running it again for the same job reads the saved file and sends
nothing; if the user deleted that file, it downloads it again. After cleanup
it is refused with `already_cleaned`, and the file stays at the `path`
printed earlier (use `show` for extractions and properties).

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "fetch", "--credentials=CREDENTIALS", "--job=JOB_ID"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "fetch", "ok": true, "exit": 0, "job", "state", "stage", "path",
 "bytes", "sha256", "input_bytes", "size_ratio" | "properties" |
 "element_count", "page_count", "entries", "next_from", "cleanup_targets"}
```

`entries` is a preview of an extraction: each entry has `index`, `page`
(counted from 1), `path` and `text`, at most 100 entries and 8,000
characters of text per page of output. `next_from` is the INDEX for `show`,
or null at the end.

## 8. Show more of a result

Prints the next page of a saved extraction, or of a properties job's page
list (`page` and `is_scanned`). Local only; it reads only the file this
script saved for the job.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "show", "--job=JOB_ID", "--from=INDEX"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "show", "ok": true, "exit": 0, "job", "path", "from", "count",
 "entries", "next_from"}
```

## 9. Clean up Adobe's copies

Deletes the job's recorded temporary copies at Adobe: the uploaded input
first, then the outputs. COUNT must equal the latest `cleanup_targets`.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "cleanup", "--credentials=CREDENTIALS", "--job=JOB_ID", "--assets=COUNT"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "cleanup", "ok": true, "exit": 0, "job", "assets": [{"asset",
 "result"}], "done": "N of M", "note", "cleanup_targets"}
```

Each `result` is `deleted`, `absent` (Adobe no longer has it), `refused`,
`not_attempted` or `outcome_unknown`. A deletion with an unknown outcome is
never attempted again. Deletion is not erasure, not job cancellation and not
a billing reversal, and the local result files remain.

## 10. List jobs

Lists the 20 newest jobs in this home, newest first. No network.

```json
{"executable": "/usr/bin/env", "arguments": ["/usr/bin/python3", "-I", "-B", "SCRIPT", "jobs"], "cwd": "WORK_DIR"}
```

Output:

```text
{"command": "jobs", "ok": true, "exit": 0, "jobs": [JOB], "total"}
```

## Where results go

The script keeps its state in one private folder (0700) in the account's
home folder, outside every Branespace home:

- macOS: `~/Library/Application Support/Branespace/AdobePDF/`
- Linux: `~/.local/share/branespace/adobepdf/`

It holds `jobs/` with one receipt per job, which records no file name, path
or content, and `results/` with one folder per job holding
`properties.json`, `extracted.json` or `compressed.pdf` (0600). The names
are fixed, so no command chooses where a file is written, and a result file
is never overwritten. Receipts and results stay until the user deletes them.

## Exit codes and failures

| Result | Meaning | What to do |
| --- | --- | --- |
| 0 | Done. | Read the last JSON line. For `status`, act on `state`. |
| 1 | Internal error. | If no `claimed` line was printed, nothing was sent: stop and tell the user, and never retry with changed arguments. If a `claimed` line was printed, or the command was `cleanup`, treat it as exit 5. |
| 2 | Usage or invocation refused; nothing ran. | Fix only the documented value, never by dropping `-I`, `-B` or `--send-whole-pdf-to-adobe`. For `unsupported_platform`, stop. For `unexpected_environment`, stop and tell the user which `variable` it names (never a value): `SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`, `OPENSSL_ENGINES`, `DEVELOPER_DIR`, `LD_PRELOAD`, `DYLD_INSERT_LIBRARIES` or `HOME`. The user's own terminal `check` must also run without them (setup step 5). |
| 3 `credential_*` | The credential file failed a check. | Show the message and point to setup step 3. Never read or list the file. For `credential_in_conversation`, tell the user to rotate the secret at once. |
| 3 `input_*` | The PDF is missing, not a PDF, empty or over 5,242,880 bytes, a link, the credential file, or changed since `inspect`. | For `input_changed`, run `inspect` again and tell the user the file changed. |
| 3 `duplicate_job` | A job for the same file, operation, options, region and credential may exist. | Show the listed jobs and states. Offer `status` or `fetch`. Use `--repeat-of=` only if the user then asks. |
| 3 `busy` | Another script process holds the state lock. | Wait, then run `jobs`. If it persists, tell the user that a process may still be running. |
| 3 `wait` | Adobe asked for a longer wait. | Tell the user how many `seconds`, and ask before checking again. |
| 3 `wrong_state`, `no_job_location`, `already_cleaned`, `targets_changed`, `wrong_credential`, `unknown_job`, `repeat_mismatch`, `result_conflict`, `result_unsupported`, `not_fetched`, `receipt_unreadable`, `receipt_not_writable`, `state_folder` | Not allowed in this state. | Explain, and run `jobs` if unsure. Never work around it. |
| 4 | Adobe refused definitively: `unauthorized`, `bad_request`, `not_found`, `refused`, `rate_limited` or `quota_or_entitlement`. | This command started no job; copies from an earlier stage may exist and can be cleaned up. Tell the user the code. For `quota_or_entitlement`, stop: the quota is used up or this operation is not available on this credential. For `rate_limited`, stop and suggest waiting. For `unauthorized`, point to setup. |
| 5 | Outcome unknown: an upload, a job or a deletion may exist. | Follow "Uncertain outcomes" in SKILL.md: never retry by yourself, and run `jobs` first. |
| 6 | A network read failed, a request was provably never sent, or a stop or time limit came between stages. | The failed request had no Adobe effect. For `status`, `fetch` or `check`, you may run it once more after telling the user. For a submit, the job is `not_submitted` (a copy from an earlier stage may exist and can be cleaned up), so submit again only after the user agrees. For `tls_verification_failed`, stop: certificate inspection by a network filter is not supported. |
| launch failed | `/usr/bin/env` could not start. | Stop and tell the user. |
| 127 with `env:` text saying `/usr/bin/python3` does not exist, or `xcrun: error` text | Python or the developer tools are missing. | Point to setup step 1. |
| deadline exceeded or cancelled on a submit or `cleanup` | Stopped mid-command, so the outcome may be unknown; the partial output may still hold the `claimed` line. | Follow "Uncertain outcomes" in SKILL.md; first run `jobs` or `inspect`. |
| deadline exceeded on another command | The output may be missing. | Tell the user. You may run `jobs`. Do not loop. |
| output limit exceeded | The output was cut off; the script's own cap should prevent this. | Say so, and do not repeat the command. |
| the Run fails with "outcome cannot be proven" | Branespace lost track of a command, and the turn ends. | In the next turn, run `jobs` before anything else. |
