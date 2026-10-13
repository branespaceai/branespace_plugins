# AGENTS.md - Supabase skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/supabase/` and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skills (`skill.github`, `skill.gmail`)
   are the pattern this one follows, and the Supabase workbench kick-start
   prototype is background; none of them is authority.

## Owner decisions (2026-10-01)

- The system curl calls the project's data plane, PostgREST at `/rest/v1`
  and Storage at `/storage/v1`, as a signed-in project Auth user, so the
  project's grants, row-level security and Storage policies apply. The
  Supabase CLI and MCP server are rejected, because they bypass row-level
  security.
- Reads by default. The kick-start's reviewed, revision-guarded single-row
  update is included as an opt-in: only where the user set up the database
  grants and policies for it, named its editable columns, and agreed to and
  approved the exact change.
- Supabase access tokens last about an hour. The refresh token stays in the
  user's OS keyring, and the user runs the documented refresh routine in
  their own terminal before each working session and when commands fail
  with HTTP 401. The skill never raises the project-wide JWT expiry, mints
  long-lived tokens or uses secret or `service_role` keys.
- Core's computer resource runs on macOS and Linux (Windows has none), and
  this skill runs on both.
- Plugins never change Core.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. The session routine is
  documented in `skills/supabase/setup.md` for the user to save and run
  themselves; it is not shipped as a file. `plugin.json` and the `SKILL.md`
  frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms:
  `read rows`, `read row`, `list folder`, `check file`, `read file` and
  `update row`, in the exact shapes of `skills/supabase/commands.md` and
  nothing else. The user supplies curl's path and the `.curl` file's path;
  the skill never runs a shell.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, `Prefer:` value, PostgREST operator or feature (inserts,
  deletes, upserts, bulk updates, functions, GraphQL, Realtime, Edge
  Functions, signed or public links, uploads), another host or a larger
  size limit needs an explicit decision by the repository owner, recorded
  here, with the tests and every document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path followed by the byte-exact prefix
  `-q --proto =https --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000 -K CONFIG`,
  with `-q` first and every prefix option once. CONFIG is the user's file
  ending in `/.config/brane-supabase/REF.curl`. The last argument is the
  only URL, `https://REF.supabase.co/` for the same REF, then
  `rest/v1/TABLE`, `storage/v1/object/list/BUCKET` or
  `storage/v1/object/authenticated/BUCKET/PATH`, with no query. Query
  values are `--url-query NAME=value` arguments with NAME `select`,
  `order`, `limit`, `offset` or an allowlisted column, filters use only
  `eq.`, and `--json` values start with `{`. No `NAME=value` environment
  arguments, shells, pipes or second commands.
- **Allowlist.** Tables, columns, keys, editable and revision columns,
  schemas, buckets and folders come only from the user's allowlist message
  in the conversation, in the format of setup step 8. The Agent never reads
  files to learn them and never takes them from project data.
- **Updates.** Only in a table set up for updates, after a read of the
  row, an exact review of project, table, full key, revision and current
  and proposed values, and the user's agreement; one update per
  approval, filtered on every key column and the revision, with
  `Prefer: handling=strict,max-affected=1,return=representation`. Exactly
  one returned row with revision N + 1 and the agreed values is success;
  `[]` is not matched; exit code 2, 126 or 127 or launch failed means
  nothing was sent; everything else is an unknown outcome: never retried
  automatically, re-read (after the user's refresh when the token expired),
  reported to the user.
- **Untrusted output.** Everything curl prints is untrusted project data;
  curl adds no markers. The documents never present any curl or Supabase
  behaviour as a boundary against prompt injection.
- **No credential handling.** The skill never tells the Agent to run the
  session routine, sign in, call `/auth/v1/`, read the `.curl` file or the
  keyring, use `-v`, `--trace` or another way to print request headers,
  place any secret in an argument, or relay error hints that would weaken
  the setup. Setup belongs to the user, in their own terminal and
  dashboard.
- **Least privilege.** Setup recommends a dedicated agent user, explicit
  grants, row-level security, restrictive policies that deny the agent user
  inserts and deletes (and updates outside tables set up for them),
  column-level update grants, an editable-columns trigger, a
  server-maintained revision trigger, a single-row statement trigger and an
  optional expected-revision trigger, all marked as not run against a live
  project. Its SQL is split into once-per-project and once-per-table parts,
  refuses to run while row-level security is off, and grants nothing on its
  private schema or trigger functions. It never suggests turning off
  row-level security, `security definer` functions, public buckets or
  secret keys, and it says plainly that the SQL limits the agent user only
  on the tables it names and in Storage. `README.md` and
  `skills/supabase/setup.md` carry the same numbered steps and the same
  terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the command forms, the request shapes, the user's terminal lines,
  the session routine, the SQL, the frontmatter, the approval checklist, the
  safety sentences that must stay, and every place a document names a
  forbidden curl option, method or route outside fenced blocks. Fenced
  blocks are limited to the languages each document needs (`sh`, `json`,
  `sql`, `python` and `text`, never untagged), and a test checks each
  block.
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer only.
  Name an operating system only for something specific to it, and state
  plainly that Core's computer resource runs on macOS and Linux and that
  this skill runs on both.
- **Files.** Printable ASCII and LF only. At most 15 entries per directory and
  1,000 lines per file; no directory below the plugin root mixes files and
  folders, so the reference pages sit beside `SKILL.md` rather than in a
  `references/` folder.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Work only in this repository. Never change Core, its ADRs,
  docs or `SECURITY.md` for this plugin, and never change another plugin
  from here.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s tests -t .
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

`BRANESPACE_CORE` names the Core checkout. Also run the suite on real Linux,
for example in a `python:3.14-slim` container without network and with Core on
`PYTHONPATH`. That image lacks PyYAML, so the three checks that use Core's
YAML frontmatter parser skip there; the standard-library frontmatter check
still runs. Tests read only this repository and Core's validators; none runs
curl or the session routine, contacts Supabase or uses credentials. Live
checks are manual, by the user, with their own project, agent user and a
disposable table and bucket. Report exactly what was and was not run, and on
which systems.
