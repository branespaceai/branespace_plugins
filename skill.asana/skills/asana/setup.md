# Setup, done by the user in their own terminal

The Agent never runs any command on this page. When the user asks how to set
up the skill, or a command fails with exit code 3 or 4, walk them through the
relevant steps and let them do them themselves. The plugin's README has the
same steps in more detail. Replace `/path/to/skill.asana` with the plugin's
folder in every line.

## 1. Choose the account

The user signs in to Asana as a dedicated account that can reach only the
workspaces and projects the skill should read. The credential gets
everything that account can do; a guest account may be enough.

## 2. Create the folder

```sh
mkdir -p ~/.config/branespace-asana && chmod 700 ~/.config/branespace-asana
```

## 3. Save the credential: OAuth (recommended)

In Asana's developer console (profile photo > My Settings > Apps > Manage
Developer Apps, or `https://app.asana.com/0/my-apps`), the user chooses
Create new app, a standard app and not an MCP app, and names it, for example
"Branespace Asana skill (read scopes)". Under OAuth they set the redirect URL
to `urn:ietf:wg:oauth:2.0:oob`, choose exactly these permission scopes, not
Full permissions, and copy the client ID and the client secret, which is a
password:

| Scope | Needed by |
| --- | --- |
| `users:read` | `whoami` |
| `workspaces:read` | `workspaces` |
| `projects:read` | `projects`, `project`, `sections`, `tasks`, `task`, `subtasks`, `stories`, `attachments` and `attachment-text` |
| `tasks:read` | `tasks`, `task`, `subtasks`, `stories`, `attachments` and `attachment-text` |
| `stories:read` | `stories` |
| `attachments:read` | `attachments` and `attachment-text` |
| `custom_fields:read` | `task` and `attachment-text` |

Under Manage distribution, they make the app available in the workspace to
read. Then they run the sign-in in their terminal:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py sign-in
```

It asks for the client ID and the secret (nothing is shown as they paste),
prints an Asana address to open in the browser, and asks for the code Asana
shows after they allow access. It checks that the token holds only the read
scopes, then creates `token.json` once, mode 600. It refuses to run without a
terminal, and refuses when `token.json` already exists.

Three facts are unverified until the owner's first live test: whether
Asana's console accepts the out-of-band redirect `urn:ietf:wg:oauth:2.0:oob`
for a new app and then shows a code; whether the read scopes reach sections
and a task's memberships, since Asana says an endpoint without a scope needs
Full permissions, names no scope for sections, and ties a task's
`memberships` field, which every command that reads a task requests, to
`project_sections:read`, a scope it does not offer; and whether Asana
rotates the refresh token, which the skill cannot keep. If the console refuses
the redirect, or `sections` or a command that reads a task fails with exit
code 4, `forbidden`, for an object the account can open in Asana, the user
takes the personal access token of step 3b instead. On `refresh_rotated`
the saved sign-in no longer works: the user deauthorizes the app (My
Settings > Apps), deletes the file with
`rm ~/.config/branespace-asana/token.json` and signs in again. If the next
command stops the same way, Asana rotates on every refresh: the user
deauthorizes the app again and takes the token of step 3b instead.

## 3b. Save the credential: a personal access token (fallback)

A personal access token reaches the whole account: it can read, write and
delete everything the account can, in every workspace, it lasts about 10
years unless an organization's super admin set 30, 60 or 90 days, and it
cannot be scoped. The skill stays read-only only because the script sends
no write. In the developer console, the user chooses Create new token, names
it "Branespace Asana skill (full access; script reads only)", copies it once
and never pastes it into a conversation. Then:

```sh
(umask 077; IFS= read -rs ASANA_PAT && printf '{"access_token":"%s"}\n' "$ASANA_PAT" > ~/.config/branespace-asana/token.json)
```

This needs zsh, the default shell on macOS, or bash. After the line, the
user pastes the token and presses Return; nothing is shown and nothing
enters the shell history. If the line prints an error or the prompt comes
back at once, the user does not paste anything: in another shell, such as
tcsh or dash, it would land at the prompt. If `check` later reports
`invalid`, the token held a character that JSON needs escaped, and the user
writes the file in an editor instead.

The script refuses either file (exit code 3) when it or its folder is a link,
belongs to someone else, or has any permission for group or others: the
folder must be 700 or 500 and the files 600 or 400. It also refuses a
credential file larger than 32 KiB, a policy file larger than 8 KiB, and
JSON that does not hold exactly the keys shown.

## 4. Check Python

`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them. On Linux it is the distribution's python3 package.

## 5. Check the files

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py check
```

`check` contacts nobody. Before the policy exists it reports
`"credential":"ok"` and `"policy":"missing"`.

## 6. Write the policy

Without a policy, `workspaces` and `projects` list everything, and only in
the user's own terminal, not into a pipe, so the listing stays local:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py workspaces
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py projects --workspace=WORKSPACE_GID
(umask 077; printf '{"workspace_ids":["WORKSPACE_GID"],"project_ids":["PROJECT_GID"]}\n' > ~/.config/branespace-asana/policy.json)
```

The policy holds 1 to 50 workspace GIDs and 0 to 50 project GIDs. An empty
`"project_ids":[]` allows every project in the allowed workspaces; it must
be a deliberate choice, and `check` then reports `project_scope: "all"`. A
project list also hides tasks and subtasks with no direct membership in an
allowed project. If `projects` times out on a large domain, the user takes a
project's GID from its Asana link instead.

## 7. Check it again

Run the `check` line of step 5 again (exit code 0), then:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.asana/skills/asana/asana_rest.py whoami
```

`whoami` shows the account and a personal access token's expiry, or, for
OAuth, the granted scopes; an OAuth sign-in lasts until it is deauthorized.

## 8. A Profile for Asana

The user creates an Agent Profile for `/asana` in the Web Shell with the
local computer resource, no web-search provider, no image-generation
provider, no typed or MCP tools and Memory mode disabled, and leaves Debug
capture off in that Profile's Agent debugger (it is off by default). Nothing
enforces this Profile.

## 9. Removing access

- For OAuth, deauthorize the app in Asana (My Settings > Apps) or delete it
  in the developer console; for a token, revoke it there.
- Delete both files with `rm ~/.config/branespace-asana/token.json ~/.config/branespace-asana/policy.json`.
- Revoking does not remove copies: the Agent's answers in Branespace's
  conversations, and Memory if it was on. Deleting conversations does not
  reach what the model provider, or another recipient in the same Run,
  already received: check its retention terms, or use a local model.
  Memory forgetting is logical and not erasure: keep Memory off for `/asana`.
