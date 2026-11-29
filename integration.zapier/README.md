# Zapier

This R&D integration makes Zapier MCP, Zapier's remote MCP server at
`https://mcp.zapier.com/api/v1/connect`, an OAuth Agent tool source. One
connection reaches the apps you have connected in your Zapier account.

The plugin declares no connection type of its own. You add Zapier as an
**MCP with OAuth** connection, the generic type
`ai.branespace.integration.mcp.oauth` from MCP Connections
(`ai.branespace.integration.mcp`), which MCP Gateway serves. This plugin adds
one pure public-metadata adapter for that type,
`ai.branespace.integration.zapier.oauth.public_metadata`, which you choose for client registration and separately for sign-in. It admits only Zapier's own protected resource,
`https://mcp.zapier.com/api/v1/connect`, and only Zapier's own issuer,
`https://mcp.zapier.com`, with its exact authorization, token and registration
endpoints, and neither may advertise a scope beyond `openid`, `profile` and
`email`. Anything else fails closed before the sign-in page opens.

The generic type accepts a server URL before you select an adapter. Choose
Zapier's adapter in both reviews. MCP Connections' generic adapter can accept
standard metadata for other servers. The selected Zapier adapter checks the
public resource and issuer documents before Core sends a registration and
again before the sign-in page opens.

Zapier defines the tools. Core Connection Authorization owns the sign-in and
the tokens; MCP Gateway reads the catalog and makes each call. This plugin
names no secret, holds no credential, opens no network connection, and
supplies no default connection, source, gateway or permission. Activation
grants nothing. Branespace registers itself with Zapier as a public client,
and Core keeps the tokens.

This plugin is independent: it is not made, endorsed or supported by Zapier.
No live Zapier account has been tested. The current Core and MCP Gateway
0.1.8 accept Zapier's captured repeated `Vary` fields under the existing
HTTP limits. Live registration and sign-in still require an account check.

## What leaves your computer

- **To Zapier, during setup and sign-in.** Core sends one unauthenticated MCP
  `tools/list` request to the endpoint, carrying no token or account data,
  when you read sign-in settings and again at the metadata lookup. It reads
  Zapier's two public metadata documents, registers Branespace as a client,
  opens Zapier's sign-in page in your browser, and exchanges and refreshes
  tokens, all at `mcp.zapier.com`. The registration sends the name
  `Branespace`, the loopback callback
  `http://127.0.0.1:<Core port>/api/v1/oauth/callback` and the scopes you
  choose in step 4: `email openid profile`, as recommended there.
- **To Zapier, for every tool call.** MCP Gateway sends the tool name and its
  exact arguments to Zapier with your access token. Zapier sees every argument
  and every result.
- **From Zapier to other apps.** Zapier holds your app connections, the
  credentials for the apps you connected in Zapier, and runs each action
  through them. An action sends its data on to that third-party app, such as
  your mail, chat or CRM service, and can change data there. Branespace never
  sees those app credentials and cannot undo a change made in another app.
- **To your model.** Tool results can reach the model your Profile selects.

Zapier records every tool call in the **History** tab at
[mcp.zapier.com](https://mcp.zapier.com). Successful tool calls count against
your Zapier plan's task allowance; Zapier states that they use no tasks from
23 November 2026 until 5 January 2027. With pay-per-task billing on, Zapier
charges for tasks beyond the allowance.

## Requirements

- Current Core with reviewed adapter selection for native-client registration
  and support for repeated unused response headers.
- `ai.branespace.core.connections` (Core Connection Authorization).
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.8 or later.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections), which declares the
  **MCP with OAuth** connection type. This plugin names that type's 0.1.0
  declaration by its digest; if a later MCP Connections release changes it,
  Core stops offering this adapter until this plugin is updated.
- A Zapier account. Zapier MCP is on by default for every Zapier account, but
  an administrator can turn it off for a workspace.

The commands below use a POSIX-style shell such as bash or zsh; adapt the
variable syntax for other shells.

## 1. Prepare Zapier

There is nothing to create at Zapier first. On your first sign-in, Zapier adds
Branespace to your default MCP server, creating that server if needed. Every
MCP client on the server shares its apps, actions, skills and mode.

Choose the server's mode at [mcp.zapier.com](https://mcp.zapier.com) before
you discover tools:

- **Agentic mode**, the default for new servers, offers a fixed set of
  meta-tools. The Agent searches for and enables Zapier actions itself, runs
  them through `execute_zapier_read_action` and `execute_zapier_write_action`,
  and can manage app connections and saved skills. Some servers also offer
  `write_code_action`, which writes and runs custom code against an app.
- **Managed mode** offers one tool for each action you choose at
  mcp.zapier.com, and the Agent cannot enable new ones.

Do not create a connection token for Branespace. This plugin uses OAuth only,
and never asks for a token or for a server URL that contains one.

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
  ai.branespace.integration.mcp \
  ai.branespace.integration.zapier; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep this order: Remote Tool Catalog Caller activates only after MCP Gateway
is enabled. Keep `ROOTS` set for the later commands. Rerunning these commands
also replaces an older installed MCP Gateway; restarting alone keeps the old
saved copy. Then start Core with the same home and both source roots.

## 3. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth** under **Service**. Enter a name, enter exactly
`https://mcp.zapier.com/api/v1/connect` under **Endpoint**, and choose the
**OAuth** option under **Authentication**. This type accepts any server URL,
so check the address. There is no secret to enter. **Finish** saves the
connection and its MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Zapier --settings-json '{"endpoint":"https://mcp.zapier.com/api/v1/connect"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Zapier --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 4. Register Branespace with Zapier and sign in

In **Sign-in and tools**, check that the first review names
`https://mcp.zapier.com/api/v1/connect`, then choose **Read sign-in
settings**. Core sends its discovery probe and reads Zapier's public metadata,
which advertises dynamic client registration for public clients with PKCE
S256. Zapier offers no public client metadata document, so the **Client
identity** form follows whether or not you tick **Customize the client or
limit account permissions**. In it:

1. Keep **Client setup method** at **Register a native client**. Select
   `ai.branespace.integration.zapier.oauth.public_metadata` under **Metadata adapter**.
2. Under **Sign-in permissions**, choose **Request specific permissions**.
3. Make sure **Requested OAuth scopes** is exactly `email openid profile`,
   which Core fills in from Zapier's metadata, and add nothing.
4. Choose **Review client setup**.

Do not choose **Choose permissions on the service's sign-in page**. That
choice registers Branespace and signs in without naming any scope, so Zapier
alone decides what access it grants, and this plugin cannot limit it. Core
also requests every scope typed into **Requested OAuth scopes**; the adapter
limits only the scopes in Zapier's metadata.

Core checks the public documents with the adapter selected in this review
before posting a registration. Confirm that Branespace registers as a
public native OAuth client at `https://mcp.zapier.com/api/v1/oauth/register`,
with issuer `https://mcp.zapier.com`, resource
`https://mcp.zapier.com/api/v1/connect` and requested scopes
`email openid profile`. If any of these differs, choose **Cancel setup**.
Otherwise choose **Register and use this client**: Core sends one
registration request for a public native client without a client secret. If
Zapier refuses the registration or the `http://127.0.0.1` callback, stop:
Core's callback cannot be changed for one provider. Core records any
registration answer it cannot accept as unconfirmed and does not retry the
registration for this connection; see [Live account checks](#live-account-checks).

Core then selects the new client. Under **Sign-in preferences**, the
**Metadata adapter** list offers two adapters and preselects neither. Choose
`ai.branespace.integration.zapier.oauth.public_metadata`, this plugin's. The
other, `ai.branespace.integration.mcp.oauth.public_metadata`, is MCP
Connections' generic adapter: it accepts any standard server and does not pin
Zapier. Choose whether to **Allow automatic credential refresh after
sign-in**, then choose **Review connection**. Check the sign-in addresses and
choose **Allow metadata lookup**: Core sends its probe again and rereads both
documents through the adapter you chose. Review Zapier's authorization page,
the loopback callback and the scopes `email openid profile`, then choose
**Open sign-in page**, sign in to Zapier and approve access.

Dynamic registration runs only from the Web Shell. Once the client is
selected, the terminal alternative for signing in is `connections oauth
connect --source SOURCE_ID --allow-refresh`, with the same home and roots,
while Core is running. It lists both adapters on the controlling terminal;
type the `SELECT` phrase of the option whose adapter is
`ai.branespace.integration.zapier.oauth.public_metadata`.

## 5. Choose tools and the Profile

After sign-in, choose **Continue to tools**. With MCP Gateway as the only
gateway, **Tool access** names it; choose **Review tool access**. Under
**Tools**, choose **Review catalog access**, check the server, then allow
access and discover tools. Finally, select Zapier tools for an Agent under
**Profiles > Tools & connections** and review its permissions. In managed
mode the tool list follows the actions you choose at mcp.zapier.com; after
changing them there, discover tools again and review the Profile's
selection.

## Live account checks

Zapier's captured metadata contains repeated `Vary` fields. Current Core
and MCP Gateway 0.1.8 accept repeated unused fields within the HTTP parser's
limits. The following vendor behavior still needs live verification.

- **Unlisted client.** Zapier's documentation offers OAuth to the MCP clients
  on its supported list and points other clients to a connection token.
  Branespace is not on that list. Zapier's metadata advertises open dynamic
  registration for public clients, but whether Zapier registers Branespace and
  accepts its `http://127.0.0.1` callback is unverified.
- **Discovery probe.** Core first sends one unauthenticated MCP `tools/list`
  request with `Accept: application/json` and admits only the statuses 200,
  400, 401, 403, 404 and 405. Zapier's answer to that probe is unverified.
- **Registration and token responses.** Core accepts a registration answer
  only with status 200 or 201, a `client_id` of visible ASCII characters, and
  no `client_secret` or `registration_access_token`. Any returned
  `redirect_uris`, `application_type`, `response_types` and
  `token_endpoint_auth_method` must equal what Core sent, `grant_types` must
  keep `authorization_code` and add nothing, and `scope` must stay within the
  requested scopes. Core refuses any other answer after the request has gone,
  records the registration as unconfirmed and does not retry it for this
  connection. A token response needs a Bearer `token_type` and an integer
  `expires_in` from 1 to 86400 seconds. When named permissions were requested, an initial grant may be a subset of
  the reviewed scopes. Later refreshes must preserve that exact grant.
  Errors must use the standard OAuth error codes. Zapier's responses have not been observed.
- **MCP version.** MCP Gateway speaks only MCP 2026-07-28. Whether Zapier MCP
  accepts that version is unknown.

## What to expect

- Branespace treats Zapier's tools as unclassified external effects. Each call
  stops for your approval, and the review shows the destination and the
  complete arguments. **Allow once** approves only that call. Uncertain
  outcomes are never retried.
- The Web Shell also offers broader choices. **Allow all for this request**
  covers every Zapier tool your Profile selected from this connection, with
  any arguments, until the current prompt finishes. **Always allow for this
  conversation** and **Remember for this Profile**, under **Approval
  details**, let later calls to one tool run with any arguments until you
  revoke them in the Profile's permissions.
- Through Zapier one tool can reach many apps. In agentic mode
  `execute_zapier_write_action` runs any write action in any app you
  connected, and `enable_zapier_action` adds new actions, so a broader
  approval can let one prompt send, change or delete data in several apps
  without asking again. Approve Zapier tool calls one at a time with **Allow
  once**, and prefer managed mode with only the actions you need.
- Tool arguments go to Zapier and on to the app each action uses. Results can
  reach your selected model.
- Disconnecting in Branespace withdraws local use and cleans up the saved
  credentials; it does not claim that Zapier revoked access. Revoke the
  connection at mcp.zapier.com as well.
- Not yet verified against a live Zapier account: everything from **Read
  sign-in settings** on, including the items above and Zapier's handling of
  the RFC 8707 `resource` parameter. The original discovery rehearsal used
  a Core parser that rejected repeated `Vary`. In a disposable home with no account,
  Core offered both adapters for a Zapier source and offered MCP Gateway as
  its client; nothing was sent to Zapier. The adapter was tested against
  Zapier's captured public metadata; no account was connected, no client was
  registered and no credential was used.

## Recommended owner pre-checks

The discovery probe needs no credential. The registration check creates a
client at Zapier and requires a separate decision.

1. Send Core's discovery probe without a token:

   ```sh
   curl --http1.1 -sS -D - -o /dev/null -H 'Accept: application/json' -H 'Content-Type: application/json' -H 'MCP-Protocol-Version: 2026-07-28' --data '{"jsonrpc":"2.0","id":"oauth-discovery","method":"tools/list","params":{}}' https://mcp.zapier.com/api/v1/connect
   ```

   Record the status, the `WWW-Authenticate` value and any repeated header
   name other than `Set-Cookie`.
2. To test actual public-client registration, use the reviewed Shell flow in
   step 4. Check the selected Zapier adapter, endpoint, callback and requested
   permissions before choosing **Register and use this client**. This creates
   a remote client. Record the outcome without copying a client ID, token or
   secret. An unconfirmed registration requires inspection before another
   attempt.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

Tests use Zapier's captured public metadata and need no network, account or
credential. One test recomputes the generic type's declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
They are R&D evidence, not release qualification.

## Sources

Zapier facts come from Zapier's official documentation, read on 27 November
2026:

- [How Zapier MCP connections work](https://docs.zapier.com/mcp/overview/how-connections-work):
  the single endpoint, Streamable HTTP only, OAuth for listed clients and
  connection tokens for others.
- [Quickstart](https://docs.zapier.com/mcp/get-started/quickstart): the list
  of supported clients. Zapier's Help Center article "Use Zapier MCP with your
  client" now redirects there.
- [Connect any other MCP client](https://docs.zapier.com/mcp/get-started/connect/other):
  the connection-token path, which this plugin does not use.
- [How Zapier MCP servers work](https://docs.zapier.com/mcp/overview/how-servers-work):
  the default server shared by MCP clients.
- [How Zapier MCP tools work](https://docs.zapier.com/mcp/overview/how-tools-work):
  agentic and managed modes and the meta-tools.
- [Zapier MCP security](https://docs.zapier.com/mcp/manage/security): account
  access, app connections and the History tab.
- [Usage and billing](https://docs.zapier.com/mcp/overview/usage): task use.
- Zapier's public metadata, captured the same day:
  [protected resource](https://mcp.zapier.com/.well-known/oauth-protected-resource/api/v1/connect)
  and [authorization server](https://mcp.zapier.com/.well-known/oauth-authorization-server).
