# Salesforce

This R&D integration makes one Salesforce Hosted MCP Server an OAuth Agent
tool source. It declares one connection type,
`ai.branespace.integration.salesforce.mcp`, whose only setting is the exact
server `endpoint` and whose only secret is the External Client App's consumer
secret, `client_secret`. Its activated runtime publishes one pure
public-metadata adapter. The adapter admits only a hosted server URL under
`https://api.salesforce.com/platform/mcp/v1/` and only the one Salesforce
login issuer paired with it: a `/v1/sandbox/` URL signs in at
`https://test.salesforce.com`, and every other URL at
`https://login.salesforce.com`. Any other server, issuer or endpoint fails
closed, so this connection type cannot be pointed at a look-alike service.

Salesforce defines the tools. Core Connection Authorization owns the sign-in,
the secret and the tokens; MCP Gateway reads the catalog and makes each call.
This plugin holds no credential, opens no network connection, and supplies no
default connection, source, gateway or permission. Activation grants nothing.

The plugin is plain Python and JSON, written for any platform Core runs on.
Sign-in to a real Salesforce org has not been attempted, and it will likely
need a Core update first: Salesforce reportedly omits a token field that
Core requires. Read
[What to expect and known blockers](#what-to-expect-and-known-blockers)
before you start.

## Choose one server

One connection is exactly one hosted server. Use the exact Server URL:

| Org | Server URL | Sign-in issuer |
| --- | --- | --- |
| Production or Developer Edition | `https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads` | `https://login.salesforce.com` |
| Sandbox or scratch org | `https://api.salesforce.com/platform/mcp/v1/sandbox/platform/sobject-reads` | `https://test.salesforce.com` |

The recommended server is `platform/sobject-reads`. Salesforce lists only
read tools for it: `getObjectSchema`, `soqlQuery`, `find`, `getUserInfo`,
`listRecentSobjectRecords` and `getRelatedRecords`. The other servers use the
same URL rules, and their tools change your org:

- `platform/sobject-mutations` creates and updates records.
- `platform/sobject-deletes` deletes records.
- `platform/sobject-all` reads, creates, updates and deletes records.
- `custom/<Name>` runs whatever APIs, Flows or actions your admin attached to
  it. Branespace cannot know what they do.
- One-segment servers such as `data360` follow the same pairing rule.

Every tool acts as the signed-in user, with that user's permissions. Changes
made in Salesforce are real, and Branespace cannot undo them.

The My Domain forms, `.../v1/d/<my-domain>/...`, are refused. Orgs
that disable login at `login.salesforce.com` or `test.salesforce.com` need
them, so this version cannot connect to those orgs.

## Requirements

- Current Core source. It includes ADR-160's 2026-09-28 response-cookie
  amendment: `login.salesforce.com` sets three cookies on its responses, which
  earlier Core rejected during sign-in.
- `ai.branespace.core.connections` (Core Connection Authorization).
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.6 or later. Version 0.1.5
  and earlier do not offer the gateway to Salesforce connections.
- A Salesforce org with Hosted MCP Servers (Salesforce lists Developer,
  Enterprise, Performance and Unlimited editions), and a System Administrator
  or equivalent to create the External Client App.

The commands below use a POSIX-style shell such as bash or zsh; adapt the
variable syntax for other shells.

## 1. Set up Salesforce

1. Activate the server under **Setup > API Catalog > MCP Servers**. The change
   can take up to 2 minutes to apply.
2. Create an External Client App under **Setup > External Client App Manager >
   New External Client App**. Salesforce does not support Connected Apps for
   MCP.
3. Enable OAuth and set the callback URL to exactly:

   ```text
   http://127.0.0.1:8765/api/v1/oauth/callback
   ```

   Use your own port instead of `8765` if Core listens elsewhere; the host and
   path are fixed. **If the form refuses this URL, stop here.** Core's
   callback host cannot be changed for one provider, and Salesforce is
   reported to accept `http://` callbacks only for `localhost`.
4. Select exactly two OAuth scopes: **Access Salesforce hosted MCP servers
   (mcp_api)** and **Perform requests at any time (refresh_token,
   offline_access)**.
5. Under security, enable **Require Proof Key for Code Exchange (PKCE)
   extension for Supported Authorization Flows** and **Issue JSON Web Token
   (JWT)-based access tokens for named users**. Also enable both **Require
   Secret for Web Server Flow** and **Require Secret for Refresh Token Flow**:
   Core registers this app as a confidential client and always sends the
   secret. Leave every other flow off.
6. Under policies, choose the permitted users. **All users may
   self-authorize** works; **Admin approved users are pre-authorized** with a
   permission set limits the app to chosen users. Salesforce also recommends
   a refresh-token expiry of 30 days or less, with refresh-token rotation.
7. Save, then copy the **Consumer Key** and **Consumer Secret** from the app's
   OAuth settings. Salesforce asks for a verification code first.
8. A new or changed External Client App can take up to 30 minutes to work in
   every region.

Salesforce does not let you create an External Client App in a scratch org
from Setup; its documentation describes a packaging workaround.

## 2. Install and activate the plugins

Stop Core, then run the normal lifecycle with absolute paths:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
ROOTS=(--plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS")

for id in \
  ai.branespace.core.connections \
  ai.branespace.provider.mcp \
  ai.branespace.core.remote_tool_catalog_caller \
  ai.branespace.integration.salesforce; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep `ROOTS` set for the later commands. Rerunning these commands also
replaces an older installed MCP Gateway; restarting alone keeps the old saved
copy. Then start Core with the same home and both source roots.

## 3. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **Salesforce MCP**. Enter a name, the exact Server URL, **OAuth**
authentication, and the consumer secret. **Finish** saves the connection and
its MCP source, and then opens **Sign-in and tools**. Core cannot register a
client for Salesforce from there, so complete step 4 first.

The terminal alternative stores the secret in Core's vault and creates the
connection. For a sandbox or scratch org, use the `/v1/sandbox/...` Server URL
in the block:

```sh
(
set +x +a; unset SALESFORCE_CONSUMER_SECRET
set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0
SALESFORCE_CONSUMER_SECRET=; while [ -z "$SALESFORCE_CONSUMER_SECRET" ]; do printf 'Salesforce consumer secret (hidden), then Return: '; read -rs SALESFORCE_CONSUMER_SECRET || { SALESFORCE_CONSUMER_SECRET=; break; }; printf '\n'; case "$SALESFORCE_CONSUMER_SECRET" in *[[:space:][:cntrl:]\'\"\(\)\;\$\|\&\<\>\\\`]*) SALESFORCE_CONSUMER_SECRET= ;; ????????????????*) ;; *) SALESFORCE_CONSUMER_SECRET= ;; esac; done
trap - TSTP
[ -n "$SALESFORCE_CONSUMER_SECRET" ] || printf '\nNothing was sent.\n'
[ -z "$SALESFORCE_CONSUMER_SECRET" ] || printf '{"client_secret":"%s"}' "$SALESFORCE_CONSUMER_SECRET" | "$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.salesforce.mcp --display-name Salesforce --settings-json '{"endpoint":"https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads"}' --secret-values-json-stdin --home "$BRANESPACE_HOME" "${ROOTS[@]}"
)
```

The block is for bash and zsh: in ksh, `read -rs` would show the secret and
save it in the shell history. Paste the whole block and press Return. When it
asks for the secret, paste the consumer secret and press Return; nothing is
shown. Never paste the secret before the block asks for it. At the prompt,
Control-Z does nothing, and Control-C cancels without sending anything. If the
block prints "Nothing was sent.", it has ended without a secret, as after
Control-D or once a bash that sets `TMOUT` has waited that many seconds. Run
it again before you paste the secret. If bash's `TMOUT` ended the wait after
you had pasted the secret but before you pressed Return, the secret is now on
your shell's command line, shown: press Control-C, not Return, to drop it
(Control-U would keep it in the shell's kill ring, from which Control-Y brings
it back), then paste the block again. `(` and `)` make the shell read every
line before it runs any of them, so `read -rs` waits for the secret even in a
shell that runs pasted lines one at a time, such as macOS's bash 3.2; without
them, `read` would take the next pasted line as the secret, and the secret
pasted afterwards would run as a command, shown on the screen and kept in the
shell history. They also make the block a subshell, so the secret ends with
it, even if you press Control-C at the prompt. In its first line, `set +x +a`
keeps a shell that traces its commands from showing the secret and one that
exports every variable from handing it to `branespace`, and `unset` drops any
variable of the same name, for this block only. Its second line,
`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, turns off job control in
the block and makes it ignore Control-Z: stopped at the prompt and resumed
with `fg`, it would show the secret as you paste it. With job control on, as
zsh leaves it in the block when its `POSIX_JOBS` option is set, zsh would
refuse that trap and end the block before it asks. In macOS's bash 3.2 the
trap has no effect once your shell has run any `trap` naming TSTP, a known
limit: there Control-Z still stops the block, and after `fg` the secret shows
as you paste it. `trap - DEBUG` drops a DEBUG trap that the block would
inherit from a bash with `functrace` or `extdebug` (bash-preexec can set
them): in bash 5.1 and 5.2, such a trap can give the terminal back to your
shell partway through a block, for example after two outside commands. This
block runs none before it asks, so `trap - DEBUG` is a safeguard here: after
the second line, the trap no longer runs in the block. `ulimit -c 0` turns off
core files for the block and the commands it runs: with them on in your shell,
Control-\ while `branespace` runs would leave a core file holding the secret.
The loop around `read -rs` asks again after an empty line: zsh, the default
shell on macOS, waits for Return after a paste, while bash 3.2 may already be
running the block, so that Return does no harm. It also asks again after
anything that cannot be the secret, such as `fg` typed after Control-Z or a
line of the block pasted a second time, which would otherwise be sent, and the
secret you paste next would run as a command, shown on the screen and kept in
the shell history; Control-D on an empty line ends it without a secret. The
`case` in the loop refuses a value with a space, a tab, a quote, a
parenthesis, `;`, `$`, `|`, `&`, `<`, `>`, a backslash or a backtick,
characters of shell commands that would also break the JSON object that hands
the secret over, or with fewer than 16 characters, and the loop asks again;
the secret's format is not checked (that every Salesforce consumer secret
passes this check is not verified). It also refuses a value with a control
character, such as the Escape that an arrow key sends at the hidden prompt.
`trap - TSTP` after the loop lets Control-Z stop the block again once the
secret is read: under that trap, zsh would hang after Control-Z while
`branespace` runs. Even without that trap, zsh 5.9 now and then hangs after
such a Control-Z and `fg`, through a race in zsh itself that a plain subshell
shows too; Control-C ends it. After `bg` instead of `fg`, the block can spin
in the background until `kill` with its job number, such as `kill %1`, ends
it. `read -rs` keeps the secret out of the shell history and off the screen,
and `printf`, built into the shell, hands it to `branespace` on standard
input, never in a command line. `branespace` runs only when you have entered a
secret, so Control-D at the prompt ends the block without calling it, and the
block ends with status 0, which keeps a shell with `errexit` on open. When the
loop ends without a secret, the line after `trap - TSTP` says "Nothing was
sent.": after a block that ended without a word, you might paste the secret at
your shell's prompt, where it would run as a command, shown on the screen and
kept in the shell history.

The block prints the new connection's `connection_id`. Put it in place of
`CONNECTION_ID` to create the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Salesforce --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 4. Register and select the Salesforce client

Salesforce does not support dynamic client registration for MCP, so Core
registers this confidential client only from a controlling terminal. Find the
source ID and revision with `agent-tools remote-sources list`, then:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections oauth-client-registrations register --source SOURCE_ID --expected-source-revision 1 --issuer-constraint https://login.salesforce.com --resource-constraint https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads --client-id CONSUMER_KEY --client-class confidential --client-auth client_secret_post --client-secret-requirement client_secret --default-scope mcp_api --allowed-scope mcp_api --core-port 8765 --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" connections oauth-client-selections select --source SOURCE_ID --expected-source-revision 1 --core-port 8765 --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

`--issuer-constraint` must match the Server URL: `https://login.salesforce.com`
for a production URL, `https://test.salesforce.com` for a `/v1/sandbox/` URL.
`--resource-constraint` must equal the Server URL exactly. Keep
`--default-scope mcp_api --allowed-scope mcp_api`. With a default scope, Core
names the scopes it requests: `mcp_api` and the `refresh_token` that
Salesforce's metadata lists, plus `offline_access` when you allow background
refresh. If Salesforce's token response names any other scope, Core refuses
the grant and sign-in fails. Without a default scope, Core requests no scopes,
and Salesforce grants whatever the External Client App holds. Each command
shows the full record and asks for its confirmation phrase. The command records
only the requirement name; the secret stays in Core's vault.

## 5. Sign in

First sign out of every other Salesforce org in your browser, or use a clean
browser profile. Core cannot send `prompt=select_account`, so Salesforce may
reuse an existing session and grant access for a different org or user.

Back in **Sign-in and tools**, choose **Sign in**. When asked for a metadata
adapter, choose `ai.branespace.integration.salesforce.oauth.public_metadata`
and no other. Review the metadata lookup, then the sign-in: Salesforce's
authorization page at the paired issuer, the loopback callback, the scopes
`mcp_api` and `refresh_token`, plus `offline_access` when you allow background
refresh. Approve access on Salesforce's page. The terminal alternative is
`connections oauth connect --source SOURCE_ID --allow-refresh`, with the same
home and roots, while Core is running.

## 6. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Salesforce tools for an Agent
under **Profiles > Tools & connections** and review its permissions.

## What to expect and known blockers

Known blockers, any of which can stop sign-in or use today:

- **Token lifetime.** Core requires an integer `expires_in` in every token
  response. Salesforce's token responses reportedly omit it. If so, sign-in
  fails after you approve access, and Core records `exchange_outcome_unknown`
  because Salesforce may already have issued a token. Do not retry. Revoke the
  grant in Salesforce (**Setup > Connected Apps OAuth Usage**) and wait for a
  Core update.
- **Callback.** Salesforce may refuse the `http://127.0.0.1` callback in
  step 1. Core's callback host is fixed.
- **MCP version.** MCP Gateway speaks only MCP 2026-07-28. Whether Salesforce's
  hosted servers accept that version is unknown.
- **Resource-server 401.** Other MCP clients report the hosted server
  answering `401` to a newly issued token with valid scopes
  (anthropics/claude-ai-mcp#420). Reports disagree on the cause.

Also expect:

- The access token is an org-wide `mcp_api` credential for the signed-in user,
  not a read-only one. The Server URL limits which tools this connection
  lists, not what the token allows; reported tokens name
  `https://api.salesforce.com` as an audience.
- Every tool call counts against the org's daily API quota.
- Branespace treats Salesforce's tools as unclassified external effects. Each
  call needs your approval, which you may remember for the conversation or
  Profile. The review shows the exact arguments. Uncertain outcomes are never
  retried.
- Tool arguments go to Salesforce. Results can reach your selected model.
- **Setup > Login History** in Salesforce shows Salesforce's own reason for a
  failed sign-in.
- Not yet verified against a real org: everything after the sign-in review.
  Discovery and the sign-in review were rehearsed with Core against
  Salesforce's public metadata for both example Server URLs; no org was
  connected and no credential was used.

## Recommended owner pre-checks

Two checks, both outside Branespace, settle the first blockers early:

1. Type the callback `http://127.0.0.1:8765/api/v1/oauth/callback` into the
   External Client App form (step 1). If Salesforce refuses it, stop.
2. Make one token request with Postman, following Salesforce's Postman guide,
   with a temporary External Client App that has the same settings and
   Postman's callback. Enter its consumer secret in Postman: the guide leaves
   it blank, but these settings require it. Request exactly the scopes
   Branespace will request: `mcp_api offline_access refresh_token` if you will
   allow background refresh, as the terminal sign-in in step 5 does, or
   `mcp_api refresh_token` if you will not. Record key names and codes, never
   token values: whether the token response contains `expires_in`; the
   `scope` string, and whether it names any scope you did not request; any
   response header name that appears more than once, other than `Set-Cookie`;
   and the `error` code of one failed request, such as a reused authorization
   code. Then delete the temporary app.

Core refuses a token response without `expires_in`, with a `scope` that names
anything it did not request, with a repeated header other than `Set-Cookie`,
or with a non-standard error code, so these answers predict whether sign-in
can finish. Salesforce documents the response's `scope` only as the scopes
associated with the access token, not whether it stays within the requested
ones, so only this check shows it.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

Tests use Salesforce's captured public metadata and need no network, org or
credential. They are R&D evidence, not release qualification.
