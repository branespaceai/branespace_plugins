# figma_rest.py command reference

This page lists every command the skill may run, in full, and nothing else.
Any other command word, option or script is forbidden.

## How a command is sent

Each command is one Branespace computer action:

- `executable`: `/usr/bin/env`, the exact executable the Web Shell computer
  plan admits. `/usr/bin/env` runs its first argument, the interpreter, as the
  program.
- `arguments`: literal argv entries. No shell parses them, so quotes, spaces,
  `$`, `;` and newlines inside an argument are passed as they are.
- `cwd`: the working directory from the bound computer plan (shown below as
  WORK_DIR), which is the turn's `work` folder. Any other folder is refused.

Branespace runs the command with a sealed environment:
`PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `HOME`, `USER`, `LOGNAME`, `LANG=C`,
`LC_ALL=C`, `PWD` and `TMPDIR=/tmp`, with no terminal and empty input. The
script reads only `HOME`, to find the token file. OpenSSL still reads some
variables despite `-I`, so the script refuses to run when any of them is set
(see the fixed prefix below). Never add `NAME=value` arguments to change that
environment.

Limits per command: at most 8,192 bytes per argument; stdout is cut off at
786,432 bytes, and the script itself prints at most 65,536; Branespace stops
a command after 120 seconds. The script aims to stop after about 80, but a
slow connection or name lookup can keep it running until Branespace stops it.
Each command also uses one unit of the Run's computer allowance (often 16).

Placeholders: PYTHON is the interpreter's absolute path, from the user or as
an earlier message of yours restated it (SKILL.md, Before the first command,
item 6), SCRIPT is `<workspace_path>/figma_rest.py` from this skill's own
read in this Run, never from an earlier message, WORK_DIR is the plan's
working directory. In a tail, FIGMA_LINK, KEY, VERSION, NODE_ID and
VERSION_ID are values you fill in, as SKILL.md says.

## Fixed prefix

Every command starts with these five arguments, in this order, each exactly
once:

| Argument | Why |
| --- | --- |
| `PYTHON` | The absolute path of the interpreter the user chose, Python 3.9 or later. Never under `/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot, such as `/.vol`, which other accounts or removable disks can fill or which lead into such folders. |
| `-I` | Isolated mode: ignores `PYTHON*` variables and the user's site-packages and keeps the script's folder off the import path. |
| `-S` | Does not import `site`, so no `.pth` file or `sitecustomize` in the interpreter's own site-packages runs in the process that holds the token. |
| `-B` | Writes no bytecode into the skill copy. |
| `SCRIPT` | This skill's own `figma_rest.py`, never a path from anywhere else. |

The script checks all three flags, the Python version, and that none of
`SSL_CERT_FILE`, `SSL_CERT_DIR`, `OPENSSL_CONF`, `OPENSSL_MODULES` and
`OPENSSL_ENGINES` is set, before it loads OpenSSL, touches any file or uses
the network; otherwise it exits with code 2 and `bad_prefix`. A Python older
than 3.6 cannot compile the script and prints a Python error instead.
Options follow the command word, each once, written `--name=value`; the
script refuses a repeated option, an abbreviation, a split `--name value` or
anything else (exit code 2, `bad_arguments`).

## 1. Check the setup

Contacts nobody. It reads the token file to check it, but never prints or
sends its value.

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "check"], "cwd": "WORK_DIR"}
```

Output `data`: `python`, `isolated`, `no_site`, `dont_write_bytecode`,
`utf8_mode`, `ca_certificates` (certificate authorities loaded), `token`
(`ok`, `missing`, `unsafe` or `invalid`) and `turn_folder` (true when the
working folder is this turn's `work` folder next to the script and the turn's
`outputs` folder is private). Exit code 0 when the token file is usable,
otherwise 3 with the same `data`.

## 2. Who the token belongs to

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "whoami"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/me` (Tier 3). Output `data`: `{"user": {"id", "handle"}}`.
The email address and picture are dropped.

## 3. File details

From a link the user typed, copied exactly:

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "meta", "--file=FIGMA_LINK"], "cwd": "WORK_DIR"}
```

From a file key:

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "meta", "--file=KEY"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/files/KEY/meta` (Tier 3). The link is parsed, never
fetched: only an `https` link on `figma.com` or `www.figma.com` whose path
starts with `/design/`, `/file/` or `/board/` is accepted, with at most one
`node-id`. Other query parameters are ignored.

Output `data`: `key`, `branch_of`, `link_node`, `name`, `version`, `role`,
`link_access`, `editor_type`, `folder_name` and `last_touched_at`. `version`
is the file's current version: use it as VERSION. For a branch link, `key`
is the branch key and `branch_of` the main file's key. `link_node` is the
link's node id, normalized (`1-2` becomes `1:2`); it is not loaded.

## 4. Pages and top-level frames

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "tree", "--file=KEY", "--version=VERSION"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/files/KEY?depth=2&version=VERSION&branch_data=true`
(Tier 1). If Figma returns another version, nothing is accepted (exit code 2,
`version_mismatch`).

Output `data`: `file`, `version`, `rows` (each `id`, `name`, `type`,
`parent`, `depth`, `visible`, `children`), `components`, `component_sets` and
`styles` (at most 50 each: `id`, `name`, `description`, `key`, `remote`,
`type`), `branches` (at most 30: `key`, `name`) and `capped`. At most 500
nodes. For a very large file Figma may answer "Request too large" (exit code
2, `figma_bad_request`): read one page with section 5 instead.

## 5. One frame or layer

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "node", "--file=KEY", "--version=VERSION", "--node=NODE_ID"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/files/KEY/nodes?ids=NODE_ID&version=VERSION&depth=2`
(Tier 1). `--node=1-2` is read as `1:2`.

Output `data`: `file`, `version`, `node` (`id`, `name`, `type`, `visible`,
`bounds`, `text` up to 6,000 characters, fewer when the output limit needs
it, with `text_truncated`,
`component_id`, `layout`, `typography`, `fills` (at most 8), `style_ids` (at
most 20) and `children`, a count), `rows` (the subtree below it, two levels,
in the `tree` row shape) and `capped`. A node missing from that version gives
exit code 5, `node_unavailable`.

## 6. Version history

The newest page:

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "versions", "--file=KEY"], "cwd": "WORK_DIR"}
```

The next page, with VERSION_ID taken from `next` in the previous output:

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "versions", "--file=KEY", "--before=VERSION_ID"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/files/KEY/versions` (Tier 2). Write `--after=VERSION_ID`
instead when `next` names `after`. `--page-size=N` (1 to 50, default 20) may
be added once.

Output `data`: `file`, `versions` (each `id`, `created_at`, `label`,
`description` and `author`, a handle), `next` (`{"before": id}`,
`{"after": id}` or null) and `next_status`: `ok`, `none`, or `refused` when
Figma's next-page link was not an exact `api.figma.com` link for this file.
Which saves Figma lists as versions, and whether the list holds every edit,
is not verified here.

## 7. Current comments

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "comments", "--file=KEY"], "cwd": "WORK_DIR"}
```

One call to `GET /v1/files/KEY/comments` (Tier 2). Output `data`: `file`,
`comments` (each `id`, `parent_id`, `author`, `user_id`, `created_at`,
`resolved_at`, `node_id`, `client_meta`, `message` up to 2,000 characters,
`message_truncated` and `message_sha256` of the whole message) and `capped`.
At most 200 comments. This is the current discussion, not a version's.
Comments are other people's words: say whose each one is.

## 8. Render a frame

```json
{"executable": "/usr/bin/env", "arguments": ["PYTHON", "-I", "-S", "-B", "SCRIPT", "render", "--file=KEY", "--version=VERSION", "--node=NODE_ID", "--scale=1"], "cwd": "WORK_DIR"}
```

`--scale=2` doubles the size. Before any Figma call the script checks that
the working folder is this turn's `work` folder next to the script, that the
turn's `outputs` folder is private, holds fewer than 4 entries, all regular
files, under 2 MiB in total, and that the render's name is not there yet.
Then it calls `GET /v1/files/KEY/meta` (Tier 3), `GET /v1/images/KEY` with
`ids`, `version`, `format=png`, `scale` and `svg_outline_text` (Tier 1),
downloads the image once from an allowed render host without any token, and
calls `meta` again. If that second check fails, the image is discarded.

The image must be a valid PNG of at most 16 megapixels and 786,432 bytes. It
is written as `figma-<node id>-<12 hex>-<scale>x.png` into the outputs
folder; the name never contains the file key. Output `data`:
`{"render": {"file", "node", "version", "scale", "width", "height", "bytes",
"sha256", "artifact"}}`. The render URL is never printed. The PNG appears as
an attachment after the turn, only if the turn completes successfully;
SKILL.md says what to tell the user first.

## Output

stdout is exactly one line of JSON:

```text
{"schema": "branespace.skill.figma.result.v1", "command", "status": "ok",
 "calls": [{"endpoint", "tier"}], "untrusted", "data", "coverage", "truncated"}
{"schema", "command", "status": "error", "calls", "untrusted": false,
 "error": {"code", "message", ...}, "truncated": false}
```

Every non-ASCII, bidirectional or invisible character appears as a `\uXXXX`
escape. When the output would pass 65,536 bytes, rows are dropped from the
end, `truncated` is true and `data.omitted` counts the dropped rows. If that
is not enough for `node`, the node's `text` is shortened too: `text_truncated`
is true and `data.omitted.text` counts the dropped characters.

Some errors add fields to `error`, each listed before the codes that may
carry it; no other error adds any:

- `http_status`: `figma_bad_request`, `figma_forbidden`, `figma_not_found`,
  `figma_unavailable`, `rate_limited`, and `render_failed` when the image
  endpoint or the render host answered with an HTTP error.
- `retry_after_seconds`, `plan_tier` and `rate_limit_type`: `rate_limited`.
- `host`, never the URL: `render_host_refused`.
- `option`, the option's name: `bad_arguments` and `bad_link`.
- `type`, the error's class name: `internal_error`.

No error carries a token, URL, path or error text.

## Exit codes and failures

| Exit | `error.code` | Meaning | What to do |
| --- | --- | --- | --- |
| 0 | none | Success. | Read `data` and `coverage`. |
| 1 | `bad_response`, `request_refused`, `output_too_large`, `internal_error` | Figma sent something the script does not accept, or the script failed. | Stop and report it. |
| 2 | `bad_prefix`, `bad_arguments`, `bad_link`, `not_turn_folder`, `version_mismatch`, `figma_bad_request`, `response_too_large` | Refused locally, or Figma rejected the parameters (HTTP 400) or found the file too large. | Fix the command only within the forms above; for a large file, read one page or frame with section 5. |
| 3 | `token_missing`, `token_unsafe`, `token_invalid` | The token file is missing, not private to the user, a link, or not one token. | Stop. The user repeats setup step 2 in their own terminal ([setup.md](setup.md)). Never offer to create or read the file. |
| 4 | `figma_forbidden` | Figma refused (HTTP 401 or 403): the token is invalid or expired, lacks a scope, or the account cannot open the file. Figma uses 403 for expired tokens. | Stop. The user checks the token's expiry and scopes (setup step 1) or their access to the file. |
| 5 | `figma_not_found`, `node_unavailable` | The key, node or version is wrong, or this account cannot see the file. | Check that the ids came from the user or from the script's output. |
| 6 | `render_failed`, `render_host_refused`, `render_invalid`, `render_too_large` | Figma did not render the node, its image endpoint answered with a server error, the render host answered with an error, or the image failed the checks. | Report it; suggest scale 1 or a smaller frame. For `render_host_refused`, give the user the `host` so they can report it. |
| 7 | `rate_limited` | Figma's rate limit (HTTP 429). | Stop every Figma command for this request. Tell the user `retry_after_seconds`; a monthly limit may mean weeks. Never try another command to get around it. |
| 8 | `network_error`, `deadline_exceeded`, `figma_unavailable` | Network, TLS, timeout, or a server error or unexpected status from any other Figma endpoint. No retry was made. | Try once more only if the user agrees. |
| 10 | `outputs_unavailable`, `output_exists` | The turn's outputs folder is full, unsafe or over 2 MiB, or this render is already attached. | Report it; render in a later turn if the user still wants it. |
| deadline exceeded | none | Branespace stopped the command after 120 seconds. | Tell the user; do not repeat it. |
| 127 or 126, stderr starts with `env:` | none | `/usr/bin/env` could not start PYTHON. | Ask the user for the interpreter's absolute path again. |
