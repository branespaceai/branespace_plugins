# AGENTS.md - Dropbox skill (curl)

## Read for the task

1. Read `README.md`, `plugin.json`, the files under `skills/dropbox/` and the
   directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. Skills are governed by Core's Accepted ADR-165 and its guide
   `docs/development/skills.md`. Read the Core `.github/SECURITY.md` before
   changing anything about trust, credentials, egress, external effects or
   computer execution.
4. Treat `plugin.json`, the skill files and the executable tests as the
   implementation truth. The sibling skill `skill.onedrive` is the pattern
   this one follows for its sign-in with Ortie, its token files and its one
   save, and `skill.trello` the pattern for its document set, its prefix and
   its tests; none of them is authority, and every difference is recorded
   below.

## Owner decisions (2026-12-06)

- The owner asked for this skill in the 2026-12-06 batch: find, browse and
  read the user's Dropbox files with curl against the Dropbox API v2, run as
  approved computer commands, and save one new small text file only after
  the user agrees to its exact name and text; never delete, move, overwrite,
  share or change sharing; mirror skill.onedrive's sign-in, in which the user
  registers their own public-client app and the open-source Ortie token
  helper runs the PKCE sign-in, keeps the tokens in the system keychain and
  refreshes them, while curl reads only a short-lived access token. No
  Branespace-owned Dropbox app exists, and none may be registered. Version
  0.1.0. Nothing has run against the live API: no Dropbox account, app or
  token was used to build it, and Ortie is not installed here.

## Builder's decisions (2026-12-07), with evidence

Sources were read on 2026-12-07 unless noted; the README lists them.

- **Ortie can run Dropbox's sign-in, so no proposal-only stop.** Ortie 3.1.0
  (released 2026-11-28, CHANGELOG) with io-oauth 0.8.0: without
  `client-secret` it signs in as a public client with PKCE S256, its default
  (`config.sample.toml`: "left out by a PKCE-only public client", `pkce =
  "s256"`); `extras.*` are "an extra authorization request parameter, its
  name sent as written", which carries `token_access_type=offline`, the
  parameter Dropbox's authorization reference requires for a refresh token;
  `scopes` go out space-joined at sign-in and, in io-oauth, again with every
  refresh; a refresh reply without a new refresh token keeps the old one
  (Ortie README, RFC 9700 row), which matches Dropbox, which does not rotate
  it. `endpoints.redirection = "http://localhost:8765/"`: Ortie's
  `Account::redirection()` keeps an http URI that names a port as it is, and
  `auth get` then binds a loopback listener on that host and port
  (`src/account.rs` `bind_loopback`, `src/auth/get.rs`); without a
  redirection Ortie would use `http://127.0.0.1` with a random port, which
  Dropbox's exact redirect URI matching would refuse. If the listener cannot
  bind, Ortie prints a hand-off to finish in the user's terminal. Ortie's
  data-use disclosure applies only to Pimalaya's own Google client
  (`src/auth/disclosure.rs`). `token show` prints the access token alone
  with a newline, `token refresh` prints a receipt with the lifetime, and
  `token inspect` prints the type, dates, whether a refresh token is present
  and the scopes, never a token (`src/token/`). None of this has run against
  Dropbox.
- **One app, two Ortie accounts.** skill.onedrive needs two Entra apps,
  because Microsoft's token carries every permission granted to the app.
  Dropbox's authorization reference says that the `scope` parameter asks for
  a subset of the app's scopes, that without `include_granted_scopes` Dropbox
  returns only the scopes requested, and that a refresh's `scope` may ask
  for a subset of those originally granted. So one app serves two accounts:
  `dropbox-read` asks for `files.metadata.read files.content.read`, and
  `dropbox-upload` for `files.metadata.read files.content.write`. Dropbox's
  developer guide also asks for one app key per distinct app. Not verified:
  that two sign-ins of one app stay valid side by side, and whether the App
  Console forces `account_info.read` on and adds it to every token.
- **Scopes.** From `files.stone` in Dropbox's `dropbox-api-spec` (commit
  505b07f, 2026-12-03): `list_folder`, `list_folder/continue`,
  `get_metadata` and `search_v2` need `files.metadata.read`; `download`
  needs `files.content.read`; `upload` needs `files.content.write`, which
  also authorizes `delete_v2`, `move_v2`, `copy_v2`, `restore`,
  `create_folder_v2`, `lock_file_batch` and `save_url`. So the upload token
  is as powerful as the documents say. `files.content.read` also authorizes
  `get_temporary_link`, `download_zip` and `export`, which the skill
  forbids. `account_info.read` is not requested (next item).
- **No account check.** skill.onedrive reads its drive first; Dropbox's
  equivalent, `users/get_current_account`, returns the user's name and
  e-mail address, which would go to the model provider. The skill has no
  such form. CHECK_NAME reads with the upload token instead, so it checks
  the same account and the same top folder that the save writes to.
- **Access type.** App folder is recommended, from the developer guide
  ("use the least privileged permission it can"; App folder gives read and
  write access to that folder only). Full Dropbox lets the read token read
  everything, including mounted shared folders, and the upload token change
  and delete everything. The access type cannot change: the App Console
  tutorial says to delete the app and create a new one.
- **Paths only, never IDs.** The request formats page: paths are relative
  to the app's root, `""` is the root, other paths start with `/` and never
  end with `/` or whitespace, and paths ignore letter case. IDs (`id:`),
  revisions (`rev:`) and namespace paths (`ns:`) would hide in the approval
  which file a command names. Paths come from `path_display`, which
  Dropbox's spec calls a display path whose last part at least has the right
  case; since paths ignore case, it names the same item.
- **Canonical ASCII JSON.** Every JSON argument is Python's `json.dumps()`
  with its defaults: `", "`, `": "`, `\"`, `\\`, the short escapes `\b`,
  `\t`, `\n`, `\f` and `\r`, and `\u` escapes for every other character that
  is not printable ASCII (checked against `json.dumps()` for every control
  character). Dropbox's JSON encoding page requires such escapes in
  `Dropbox-API-Arg` (non-ASCII and 0x7F); the RPC bodies use the
  same form, so the approval dialog shows only ASCII and a hidden or
  look-alike character becomes a visible escape that the Agent names. This
  differs from skill.trello, whose bodies keep non-ASCII text as it is. TEXT,
  the new file's content, is the one argument that goes out as it is; its
  rules come from skill.onedrive's upload text.
- **The save.** `upload` with `"mode": "add"`, `"autorename": false` and
  `"strict_conflict": true`, in that order, and nothing else. The upload
  reference: `add` does "not overwrite an existing file if there is a
  conflict"; WriteMode's rule (c) says that a file with identical contents
  at the path is no conflict and nothing gets written, and
  `strict_conflict` "also forces a conflict even when the target path refers
  to a file with identical contents", so without it a save could look
  successful while writing nothing. `mute` stays at its default `false`, so
  the user's apps may notify them, as the documents say; no
  `client_modified`, so `server_modified` stays the only date. The body is
  `application/octet-stream`, as the reference requires, sent with
  `--data-raw`, which never reads a file. Right before it, in the same Run,
  CHECK_NAME must report `path/not_found/`; someone could still create the
  path between the two, and then `add` refuses (HTTP 409 `path/conflict/`).
- **Never into a shared folder.** `FolderMetadata.sharing_info` is "Set if
  the folder is contained in a shared folder or is a shared folder mount
  point" (`files.stone`), so the skill saves only into the top folder or a
  folder whose row shows none: a new file in a shared folder would show to
  its members.
- **Reads.** Dropbox's metadata has no MIME type (`FileMetadata` in
  `files.stone`), so text files are chosen by name: `.txt`, `.md`, `.csv`
  and `.json`, at most 65,536 bytes by the row's `size`, and
  `is_downloadable` not `false`; `--max-filesize 65536` enforces the size
  again. READ_FILE is `-X POST` with no body and the `Dropbox-API-Arg`
  header, as in the download reference and its curl example; `-X POST`
  without a body makes curl 8.7.1 send no body and no `Content-Type` (local
  test server). The request formats page also allows GET and `Range`; the
  skill uses neither.
- **Search.** `search_v2` with `{"query", "options": {"max_results": 25}}`.
  The reference: "Recent changes may not immediately be reflected", "Some
  results may not be returned", `max_results` defaults to 100. Searching
  file text depends on the plan (not verified). No `search/continue_v2`
  form: an incomplete search says so.
- **Paging.** `list_folder` with `limit` 25, which the reference calls
  approximate, and `list_folder/continue` with the cursor of the last reply
  whose `has_more` is `true`. Cursors are opaque; the skill takes one only if
  it is printable ASCII without a space, `"` or `\` (its characters are not
  documented).
- **Prefix.** skill.trello's: `-q`, `--proto =https`, `--proto-redir =https`,
  `--max-redirs 0`, `-sS`, `--fail-with-body`, `--max-time 60`,
  `--max-filesize 700000`, `-K` with a token file. No form needs a redirect,
  unlike skill.onedrive's file read. curl 7.83.0 or newer: its changes list
  "error out on missing -K file" (read 2026-12-09); Ubuntu 22.04 ships curl
  7.81.0 (Launchpad, read 2026-12-09). curl's manual (read 2026-12-09) says of
  `--proto`, `--proto-redir`, `--max-redirs`, `--max-time` and
  `--max-filesize` that "the last set value is used", and that `--config` "can
  be used several times"; with curl 8.7.1, `--proto =https --proto -ftp`
  allowed `http` again (local test server), because a later `--proto` starts
  again from curl's default protocols. skill.trello's and skill.onedrive's
  checklists say instead that a repeated `--proto` adds to the first; the
  documents here follow the manual. The manual's `--max-filesize` entry says
  that before 8.4.0 the option has no effect when the size is not known
  before the download; whether Dropbox's `files/download` states it is not
  verified, so README, setup.md, commands.md and SKILL.md disclose that on
  older curl a file that changed after its row was read can arrive whole, up
  to Core's 786,432-byte output cut, and 7.83.0 stays the minimum.
- **Errors.** Dropbox's error handling page: 400 means a malformed request
  that a retry does not fix; 401 a bad, expired or under-scoped token or a
  suspension; 403 no access, for example after a plan change or a team's
  monthly upload limit; 409 an endpoint error with `error_summary`, to be
  matched by prefix only; 429 a rate limit, with `reason` and `retry_after`
  in `error` (the references' `RateLimitError`) or plain text (the
  performance page); 5xx a server error. A save that ends in 400, 401, 403,
  409 or 429 changed nothing (inferred from those meanings); every other
  result but the expected file is an unknown outcome. The 401 reasons come
  from `AuthError` in `auth.stone` (commit 505b07f, read 2026-12-10):
  `invalid_access_token` ("revoked by Dropbox or the user"),
  `expired_access_token`, `missing_scope` with `required_scope`,
  `user_suspended`, `route_access_denied` ("not available to public"), and
  `invalid_select_user` and `invalid_select_admin`, which only the team
  member-selection headers cause; the skill sends neither.
  Only the first three are fixed by renewing the token file or signing in
  again, so the skill suggests that only for them; for `user_suspended` and
  `route_access_denied` it says that a new token does not help, and for
  anything else it relays the body, as untrusted content.
- **Team activity log.** `team_log.stone` (commit 505b07f, read 2026-12-10)
  has an `app` member in `ActorLogInfo` ("The application who did the
  action.") and the event types `app_link_user` ("Linked app for member"),
  `file_download` and `file_add`. Whether a team's log records this app's
  reads and saves, and as which actor, is not verified: no team account was
  used. README and safety.md cite these names and keep "not verified".
- **Token files.** One `header` line per file, `Authorization: Bearer` and the
  access token, written in the user's terminal. Unlike skill.onedrive, whose
  lines pipe `ortie token show` through `sed` into the file, the lines here
  run in a subshell, `(` to `)`, as channel.lark's README block does, that
  starts with `set +e +x +a` and `unset DROPBOX_TOKEN DROPBOX_FILE`: a user's
  `set -x`, `set -a` or exported `DROPBOX_TOKEN` then neither shows the token
  nor hands it to another program, a user's `set -e` neither ends the block
  before its report nor closes the shell when `token refresh` fails, and the
  token and `umask 077` end with the block, even after Control-C (checked: in
  zsh, Control-C in a `{` block left the token in the shell). Right after
  `umask 077` they remove the old token file, so a run that fails leaves none
  (the second review found that a failed or refused `token show` left the old
  file in place while the last line said "none"). They put the token in a
  shell variable, write nothing unless it is at least 20 characters of the RFC
  6750 `b64token` characters (letters, digits, `-`, `.`, `_`, `~`, `+`, `/`
  and `=`, listed one by one because macOS's bash 3.2 lets `A-Z` match
  accented letters in a UTF-8 locale), remove the file or a link in its place
  again right before the write, write with `>|` so that `noclobber` does not
  stop them, `chmod 600` the file and print the file written, "nothing was
  saved", or, if `chmod 600` fails after the write, that the file was written
  and the line that removes it. The tests run them in bash and zsh, in the C
  and a UTF-8 locale, with `noclobber`, with an old token file, a link, a
  folder or a read-only file in the target's place, with a failing Ortie and
  with a failing `chmod` under `umask 022`, and paste the read block on a
  pseudo-terminal, at most 256 bytes per write, into an interactive bash 3.2
  and zsh with `set -x`, `set -a`, `set -e`, an exported `DROPBOX_TOKEN` and
  Control-C, SIGINT reset to its default first. With an empty token file or a
  folder in its place, curl 8.7.1 sends the request without the header (local
  test server); Dropbox then refuses it, with HTTP 400 or 401 (not verified).
- **Token lifetime.** Dropbox's examples show `expires_in` 14400, four
  hours; the documents say "in Dropbox's examples".
- **Removing access.** Dropbox's revocation is an RPC route that takes the
  token in the `Authorization` header (`/2/auth/token/revoke`), while
  `ortie token revoke` sends RFC 7009 form data, so the documents point to
  Dropbox's connected apps page (linked from the branding guide) and to
  deleting the app, and configure no `endpoints.revocation`.
- **App name.** The branding guide: no "Dropbox", no product names, not
  starting with "drop" and nothing similar.
- **Development status.** The developer guide: a new app can be connected
  only to its creator's account unless that account enables a limited
  number of others; production review needs 50 linked users. The user's app
  stays in development.
- **Earlier turns.** Core compacts history to the model's budget
  (`CONVERSATION_HISTORY_SELECTION_CONTRACT`), so the skill restates CURL,
  READ_CONFIG, UPLOAD_CONFIG, paths and an unknown save's facts in its
  replies, and asks for the setup message again when none is visible. Command
  output is not conversation history, but Core keeps a long Run's completed
  tool exchanges, command output included, as "immutable private structured
  content in the selected database" for compaction (Core
  `branespace/app/services/models/context/tool_retention.py`), as safety.md
  says.
- **Dropbox values as code.** Core's Web Shell renders the Agent's Markdown
  with clickable links that open in a new tab and without images (Core
  `shell/web/src/modules/agentic/workspace/markdown.ts`, lines 11 to 55 and
  168 to 170, Core main 531414658), so names, paths and file text are shown
  only as code.
- **Windows.** Core's Windows computer resource admits only the reviewed
  Windows PowerShell shell in conversations, each command approved on its
  own (Core `branespace/app/services/computer_executions/approvals/`
  `shell_selection.py`), so the `/usr/bin/env` forms cannot run there. No
  PowerShell form was built.
- **Sealed environment.** The local macOS and Linux computer providers in
  this repository run every command with only `HOME`, `LANG=C`, `LC_ALL=C`,
  `LOGNAME`, `PATH=/usr/bin:/bin:/usr/sbin:/sbin`, `PWD`, `TMPDIR=/tmp` and
  `USER` (`_launch_spec` in `agentic_computer_resource_local/plugins/`
  `provider.computer.local_macos/branespace_computer_local_macos/execution.py`
  and its Linux twin), so curl sees no proxy or certificate variables from
  the user's terminal, reads `~/.curlrc` unless `-q` comes first, and a curl
  outside `/usr/bin` and `/bin` needs its full path.
- **Limits.** 25 rows per reply; search words of 1 to 100 characters; names
  of at most 100 ASCII characters ending in `.txt` or `.md`; TEXT of 1 to
  4,000 bytes, so that the review fits one reply of about 6,000 characters
  and every argument stays below Core's 8,192-byte limit.

## Open owner decisions

- **Who registers the Dropbox app.** Setup step 4 has each user register
  their own app, as the brief requires. That is what Dropbox's OAuth guide,
  section "Testing with a generated token" (read 2026-12-10), asks app
  makers not to do: "Do not instruct your users to register their own
  Dropbox application", since an app is registered once. The developer
  guide's "must still sign up for their own Dropbox app key" (read
  2026-12-10) covers only software that wraps the platform for other
  developers to use, a heading about building a developer tool; Branespace
  users reading their own files are not such developers, so it does not
  support step 4. The README says so. The owner decides: ship as disclosed,
  or the owner registers one Branespace Dropbox app (PKCE with "Allow public
  clients", no secret in any file), so that users need not. The second
  changes the 2026-12-06 decision that none may be registered; the app
  would start in development status, and the developer guide gives two
  weeks, once it links 50 users, to apply for and receive production
  status. Legal or vendor review may be wanted.
- Whether to document a second, App folder-only app for saves when the read
  app has Full Dropbox access, so that the upload token never reaches the
  whole Dropbox. 0.1.0 documents one app with App folder recommended.
- **The display name "Dropbox".** The brief sets it, and the catalog says
  that the plugin is not made or endorsed by Dropbox. Dropbox's branding
  guide (read 2026-12-10) says under Naming your app that the name
  "shouldn't include the word "Dropbox"", "can't begin with "drop"" and
  "may not confuse or mislead users into thinking your app is affiliated";
  under Referencing Dropbox it allows the name "to identify or direct a user
  to a Dropbox integration", and other uses need Dropbox's written approval.
  Those rules name apps; whether a plugin's display name counts as one, or
  as a reference to a Dropbox integration, is the owner's call. 0.1.0 keeps
  "Dropbox". Dropbox's general brand guidelines were not checked beyond the
  developer branding guide.
- Proposed, not built; each needs an owner decision recorded here before it
  is added: paging a search (`search/continue_v2`), reading other file types
  or larger files (ranges), creating folders, shared links, earlier
  versions, team spaces (`Dropbox-API-Path-Root`), saving into shared
  folders, and a Windows PowerShell form. Deleting, moving, overwriting,
  sharing and changing sharing stay out, as the owner asked.

## Repository invariants

- **Skill-only plugin.** Instructions only: no entrypoint, capability,
  setting, migration, script or executable file. `plugin.json` and the
  `SKILL.md` frontmatter carry byte-identical `name` and `description`, and
  `runtime_artifacts` lists exactly the files under `skills/`.
- **Allowed forms.** The skill may run exactly these forms: `LIST_FOLDER`,
  `LIST_MORE`, `SEARCH`, `DETAILS`, `READ_FILE`, `CHECK_NAME` and
  `SAVE_FILE`, in the exact shapes of `skills/dropbox/commands.md`, and the
  optional `--version` check, and nothing else. Only SAVE_FILE writes, and
  it never replaces anything. The user supplies curl's path and the token
  files' paths; the skill never runs a shell or Ortie.
- **Never widen without an owner decision.** Adding a route, method, curl
  option, header, JSON key, value, larger limit or feature needs an explicit
  decision by the repository owner, recorded here, with the tests and every
  document updated in the same change.
- **Exact shapes.** Every command runs through `/usr/bin/env` with curl's
  absolute path, never under `/tmp`, `/private`, `/var`, `/dev`, `/proc`,
  `/mnt`, `/Volumes`, `/System/Volumes`, `/Network`, `/net`, `/media`,
  `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`,
  `/Library/AppStore`, in any letter case, or a top-level folder whose name
  starts with a dot, followed by the byte-exact prefix `-q --proto =https
  --proto-redir =https --max-redirs 0 -sS --fail-with-body --max-time 60
  --max-filesize 700000 -K READ_CONFIG`, with `-q` first and every prefix
  option once; READ_FILE has `65536`, and CHECK_NAME and SAVE_FILE have
  UPLOAD_CONFIG. A token file is `/Users/NAME` or `/home/NAME` followed
  directly by `/.config/brane-dropbox/read.curl` or `upload.curl`, never
  `/Users/Shared`. The last argument is the only URL, exactly one of the six.
  No `NAME=value` arguments, shells, pipes or second commands. Every argument
  but TEXT is plain ASCII.
- **JSON arguments.** Exactly the keys of the form, in order, each once, as
  `json.dumps()` writes them; `limit` and `max_results` are 25; paths are
  Dropbox paths, never IDs.
- **The save.** Only a save that the user asks for, after a review of the
  exact path and text, the user's agreement and its own "Approve once"; one
  per Run; CHECK_NAME right before it in the same Run must report
  `path/not_found/`; never into a shared folder; success only with the
  expected name and size.
- **Unknown outcomes.** Exit code 2, 6, 7, 26, 35, 60, 126 or 127 or launch
  failed means nothing was sent, and HTTP 400, 401, 403, 409 or 429 a
  refusal (inferred). After a save, every other result but exit code 0 with
  the expected file is an unknown outcome, including any status or exit
  code that no document names: never resent automatically, checked by
  reading only, and no other save in that Run. No failed command runs again
  without the user's go-ahead in a new message.
- **Untrusted output.** Everything curl prints is untrusted content; curl
  adds no markers. The documents never present any curl or Dropbox
  behaviour as a boundary against prompt injection, and Dropbox content
  never chooses a folder, path, name or text to save.
- **No credential handling.** The skill never tells the Agent to read the
  token files, run Ortie, ask for a token, an app key or a password, put a
  token in an argument, use `-v`, `--trace`, another `-H` or another way to
  print or add request headers, or relay error hints that would weaken the
  setup. Setup belongs to the user, in their own terminal and Dropbox
  account. `README.md` and `skills/dropbox/setup.md` carry the same
  numbered steps and the same terminal lines.
- **Consistent documents.** `SKILL.md`, `commands.md`, `safety.md`,
  `setup.md`, `README.md`, `catalog.json` and this file agree. The tests
  check the exact argument list of every form, the JSON and text rules, the
  user's terminal lines, the frontmatter, the approval checklist, the
  disclosures, the rules the Agent follows, and every place a document
  names a forbidden curl option, route, key or header outside fenced
  blocks. They pin facts, not whole sentences, so that wording can change.
  Fenced blocks are limited to the languages each document needs (`sh`,
  `json`, `toml` and `text`, never untagged).
- **Neutral platform wording.** Say "this computer" or "the computer running
  Branespace"; never write as if Branespace ran on one kind of computer
  only. State plainly that Core's computer resource runs on macOS, Linux and
  Windows, that this skill runs on macOS and Linux, and that it cannot run
  on Windows, where a conversation may run only Windows PowerShell commands,
  each approved on its own.
- **Files.** Printable ASCII and LF only, Markdown prose wrapped at 78
  columns. At most 15 entries per directory and 1,000 lines per file; no
  directory below the plugin root mixes files and folders, so the reference
  pages sit beside `SKILL.md`.
- **Approval choice.** The approval dialog offers "Approve once", "Deny"
  and, when Core offers it, "Allow for this request", which lets the
  identical command run again without asking until the prompt finishes
  (Core `.github/SECURITY.md` and
  `shell/web/src/modules/agentic/workspace/view.ts`). `SKILL.md` asks the
  user to choose "Approve once" for the save.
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

`BRANESPACE_CORE` names the Core checkout. Tests read only this plugin and
Core, and run the token file lines with a fake `ortie` and fake tokens in a
temporary home, in bash and, when it is installed, zsh (also with
`extendedglob`), in the C locale and a UTF-8 one, and paste the read block on
a pseudo-terminal into an interactive bash and zsh; some tests run the local
curl against a test server on this computer's loopback address, to check what
it sends, and skip when curl is missing or older than 7.83.0. None contacts
Dropbox or uses a real token. Live checks are manual, by the user, with their
own app. Report exactly what was and was not run, and on which systems.
