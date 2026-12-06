# Setting up the Zoom skill

The user does every step on this page, in their own terminal and in the Zoom
App Marketplace. The Agent never runs any command on this page, never asks
for a client ID, secret or token, and never reads, lists or changes the
`~/.config/branespace-zoom` folder.

Each user creates their own internal or unpublished Zoom app in their own
Zoom account; Branespace ships no app, client ID, secret or token.
`/usr/bin/python3 --version` must show Python 3.9 or later. On macOS it runs
the Python of Xcode or the Command Line Tools, which may first offer to
install them; on Linux it is the distribution's python3 package.

## 1. The read app (recommended: your own sign-in)

1. In the Zoom App Marketplace, choose Develop > Build App > General App.
   Name it "Branespace Zoom read". Under "Select how the app is managed",
   choose User-managed. To create one you must be the account owner, an
   admin, or hold the Zoom for developers role.
2. Under Basic Information > App Credentials, turn on Use Public Client OAuth
   and note the Development public client ID. It is not a secret, but never
   paste it into a conversation either: the sign-in asks for it in your
   terminal.
3. Set the OAuth Redirect URL and the OAuth Allow List to exactly
   `http://127.0.0.1/callback`, with no port; never use `localhost`. Leave
   Strict Mode off.
4. Add exactly the six read scopes below, none optional. Never add an
   `:admin` scope to this app.
5. Never publish the app and never share its authorization address.
6. Create the private folder, then sign in. Replace `/path/to/skill.zoom`
   with this repository's folder:

```sh
mkdir -p ~/.config/branespace-zoom && chmod 700 ~/.config/branespace-zoom
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py sign-in
```

`sign-in` asks for the public client ID, prints Zoom's authorize address
(open it in your browser yourself; the script opens nothing), and waits up to
10 minutes for Zoom to return to `http://127.0.0.1:<port>/callback` on this
computer. It then checks the granted scopes and your identity, shows your
Zoom user ID, account ID and display name, and saves
`~/.config/branespace-zoom/read.json` only after you type `yes`. It runs only
in your own terminal, outside any Branespace turn folder.

| Scope | Needed by |
| --- | --- |
| `user:read:user` | `whoami`, `meetings`, `meeting`, `sessions`, `recordings`, `files`, `transcript`, `review-create`, `review-update`, `reconcile` |
| `meeting:read:list_meetings` | `meetings`, `reconcile` |
| `meeting:read:meeting` | `meeting`, `sessions`, `review-update`, `reconcile` |
| `meeting:read:list_past_instances` | `sessions` |
| `cloud_recording:read:list_user_recordings` | `recordings` |
| `cloud_recording:read:list_recording_files` | `files`, `transcript` |

Any other scope, such as a write scope, a classic scope like `meeting:read`,
an `:admin` or `:master` form, `meeting:read:list_upcoming_meetings` or a
transcript or summary scope, makes every network command stop with exit code
4, `scope_excess`, naming the scopes to remove.

Zoom shipped public clients and loopback redirects in 2026. Neither has been
tried with a private, unpublished development app, and Zoom documents the
refresh only with a client secret: the script refreshes with the client ID
alone. The sign-in saves only the refresh token, and every command refreshes
it, so if Zoom refuses that, the first command after the sign-in already
fails; then use the Server-to-Server app of section 3 for reads.

## 2. The write app (only for creating or changing meetings)

Repeat steps 1 to 5 for a second General app, "Branespace Zoom write", with
exactly these four scopes, then sign in to it and check it:

| Scope | Needed by |
| --- | --- |
| `user:read:user` | `create`, `update` |
| `meeting:read:meeting` | `update` |
| `meeting:write:meeting` | `create` |
| `meeting:update:meeting` | `update` |

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py sign-in
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py whoami
```

When the read app is a signed-in app, the write app must be the same Zoom
user. A Server-to-Server app is never used for writes; `write.json` must come
from this sign-in.

## 3. The read app as a Server-to-Server app (fallback)

1. Choose Develop > Build App > Server-to-Server OAuth app, named "Branespace
   Zoom read (S2S)", made only for this skill. Admins, or users whose role
   allows it, create these apps.
2. Add the developer contact Zoom requires, then exactly the six read scopes
   above, in `:admin` form or in user-level form where Zoom offers it, and no
   other scope. For transcripts, the role of the app's owner also needs the
   "Recording management" and "View the recording content" permissions;
   without them a `transcript` most likely ends in `download_html` or
   `download_failed`.
3. Activate the app. Create the folder with the `mkdir` line of step 1.6
   if you skipped section 1, then save the app's Account ID (not the account
   number), its Client ID and its Client secret. Set `HOST_USER` to the Zoom
   user ID or email of the one user whose meetings the skill reads, never
   `me`:

```sh
(umask 077; HOST_USER=user@example.com; IFS= read -r ACCOUNT_ID && IFS= read -r CLIENT_ID && IFS= read -rs CLIENT_SECRET && printf '{"account_id":"%s","client_id":"%s","client_secret":"%s","host_user":"%s"}\n' "$ACCOUNT_ID" "$CLIENT_ID" "$CLIENT_SECRET" "$HOST_USER" > ~/.config/branespace-zoom/read.json)
```

This line needs zsh, the default shell on macOS, or bash. Paste the account
ID, then the client ID (both shown), then the secret (not shown), each
followed by Return. If the prompt comes back at once, do not paste anything:
start `zsh` or `bash` and run the line again. The secret is a password: never
paste it into a conversation, and if you ever do, regenerate it in Zoom at
once.

The read scopes of a Server-to-Server app reach every user's meetings,
recordings and transcripts in the account; the host pin is the script's own
mediation, not a narrower token. The secret is sent to Zoom, and mints a
token with all of the app's scopes, before the script can refuse a broader
app, so narrow the app rather than relying on `scope_excess`. Zoom for
Government is not supported.

## 4. Check it

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py check
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_rest.py whoami
```

These run the script with the same sealed environment Branespace uses.
`check` contacts nobody and should end with exit code 0 and
`"read_credential":"ok"`. `whoami` refreshes or mints one token and reads your
identity and scopes. With an email pin, `whoami` prints the host's user ID,
which you may put in `host_user` instead.

The scripts refuse a file (exit code 3) that is a link, has a second name,
belongs to someone else, or has any permission for group or others: the
folder must be 700 and each file 600 or 400. The path is fixed; the scripts
ignore `XDG_CONFIG_HOME`. The files are plain text: any program running as
you, and any backup or sync of your home folder, can read them. A signed-in
file is rewritten whenever Zoom returns a new refresh token.

## 5. Signing in again

Run the `sign-in` line of your app again after `signin_required`,
`refresh_interrupted`, `refresh_refused` or `credential_not_saved`. An
interrupted refresh may have reached Zoom, so the script never sends that
refresh token again; a new sign-in replaces it, removes the leftover marker
and temporary file, and Zoom revokes the earlier token.

## 6. A Profile for Zoom

Create an Agent Profile for `/zoom` in the Web Shell with the local computer
resource, no web-search provider, no image-generation provider, no typed or
MCP tools and Memory mode disabled, and leave Debug capture off in that
Profile's Agent debugger (it is off by default). In a tool-capable Run, web
search and image generation need no per-command approval, nor do typed tools
delegated to the Run as read-only, or typed and MCP tools whose consent you
chose to remember, so meeting text and transcripts could reach them after
one approved read. Nothing enforces this Profile; it is your choice.

## 7. Writes and removing access

`receipts` lists your writes without contacting anyone. After an uncertain
write, `resolve` records your verdict, `applied` or `not_applied`, once you
have checked the meeting in Zoom; take RECEIPT_ID from `receipts` and run
both from a folder outside any Branespace turn folder:

```sh
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_review.py receipts
/usr/bin/env -i HOME="$HOME" USER="$USER" LOGNAME="$LOGNAME" PWD="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin LANG=C LC_ALL=C TMPDIR=/tmp /usr/bin/python3 -I -S -B /path/to/skill.zoom/skills/zoom/zoom_write.py resolve --receipt=RECEIPT_ID
```

To remove access, remove or deauthorize the General apps in the Zoom App
Marketplace, or deactivate the Server-to-Server app. Once `receipts` shows
no unresolved write, delete the files in your own terminal with
`rm ~/.config/branespace-zoom/read.json ~/.config/branespace-zoom/write.json ~/.config/branespace-zoom/local.key`.
Deleting `local.key` ends every outstanding `next`, stamp and code but lifts
no write guard; `reconcile` then answers `cannot_tell` for older receipts.
The state folder keeps the receipts and `state.key`; delete it whole or not
at all, because receipts without their `state.key` stop every review and
write with `state_unsafe`.

## Platforms

Core's computer resource runs on macOS, Linux and Windows, but on Windows a
conversation may run only Windows PowerShell commands, each approved on its
own, not the `/usr/bin/env` commands this skill uses, so the skill cannot run
there. On Linux the skill is untested: Core's Linux computer resource
starts only where Branespace runs on a Python build it has
verified. The `sign-in` and `resolve` steps need a terminal of your own on the
computer running Branespace.
