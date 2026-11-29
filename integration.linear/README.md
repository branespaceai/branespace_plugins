# Linear

This R&D integration adds a Linear-only OAuth metadata check for Linear's official
remote MCP server, `https://mcp.linear.app/mcp`, used as an OAuth Agent tool
source. It declares no connection type of its own. You connect through the
generic **MCP with OAuth** connection type,
`ai.branespace.integration.mcp.oauth`, which MCP Connections
(`ai.branespace.integration.mcp`) owns; its only setting is the server
`endpoint`, and it has no secret. Core registers Branespace with Linear as a
public native client, so there is no client secret to enter or store.

The plugin's activated runtime publishes one pure public-metadata adapter for
that type, `ai.branespace.integration.linear.oauth.public_metadata`. When you
choose it, it admits only Linear's own MCP resource,
`https://mcp.linear.app/mcp`, read from that server's own metadata document
for exactly that endpoint, and the issuer `https://mcp.linear.app`, whose
sign-in endpoints must be on that host. For any other server, sign-in then
stops before an authorization page opens or a token is requested.

Choose `ai.branespace.integration.linear.oauth.public_metadata` under
**Client identity > Metadata adapter** for native client registration (step
3). Core checks both public documents before sending the registration. At
sign-in (step 4), choose the same adapter under **Sign-in preferences** for
the new metadata lookup. MCP Connections also offers a generic adapter for
this type. The vendor-specific checks apply when you select Linear's adapter.

Linear defines the tools. Core Connection Authorization owns the client
registration, the sign-in and the tokens; MCP Gateway reads the catalog and
makes each call. This plugin holds no credential, opens no network
connection, and supplies no default connection, source, gateway or
permission. Activation grants nothing.

This plugin is independent: Linear did not make, endorse or review it. It has
not been run against a live Linear account.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client
  onboarding, which registers a native public client with PKCE from the Web
  Shell.
- `ai.branespace.core.connections` (Core Connection Authorization).
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.8 or later. It serves the generic MCP with OAuth connection type.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections) 0.1.0, which declares the
  MCP with OAuth connection type.
- A Linear account in the workspace you want to reach.

The commands below use a POSIX-style shell such as bash or zsh; adapt the
variable syntax for other shells.

## 1. Install and activate the plugins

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
  ai.branespace.integration.linear; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

The order matters: Core refuses to activate the Remote Tool Catalog Caller
until a plugin that provides `mcp.catalog.read`, such as MCP Gateway, is
enabled, so MCP Gateway comes first. Keep `ROOTS` set for the later
commands. Rerunning these commands also replaces an older installed MCP
Gateway; restarting alone keeps the old saved copy. Then start Core with the
same home and both source roots.

## 2. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Linear`, the Server URL
`https://mcp.linear.app/mcp` and **OAuth** authentication. There is no secret
to enter. **Save and set up sign-in** saves the connection and its MCP
source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Linear --settings-json '{"endpoint":"https://mcp.linear.app/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Linear --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

Use exactly `https://mcp.linear.app/mcp`, without a trailing slash. With
Linear's adapter, sign-in stops for any other URL, including Linear's
read-only server, `https://mcp.linear.app/mcp/readonly`, and its deprecated
SSE endpoint, `https://mcp.linear.app/sse`, which 0.1.0 does not support.
The initial metadata lookup contacts the entered URL before you select the
registration adapter.

## 3. Register the Linear client

Linear supports dynamic client registration, so Core registers Branespace as
a public native client from the Web Shell. Nothing is copied from Linear and
nothing is stored as a secret. The terminal has no equivalent for this step.

1. In **Sign-in and tools**, choose **Sign in**, tick **Customize the client
   or limit account permissions**, then choose **Read sign-in settings**.
2. Under **Client identity**, select `ai.branespace.integration.linear.oauth.public_metadata`
   as the **Metadata adapter** and choose **Register a native client**. For
   sign-in permissions, **Choose permissions on the service's sign-in page**.
   Choose **Review client setup**.
3. Review Branespace's client identity. It shows the registration endpoint,
   the issuer and resource, the callback
   `http://127.0.0.1:8765/api/v1/oauth/callback` (with your Core port), a
   native public client without a secret, PKCE `S256` and the requested
   scopes. Choose **Register and use this client** only if the review names
   registration at `https://mcp.linear.app/register`, the issuer
   `https://mcp.linear.app` and the resource `https://mcp.linear.app/mcp`.
   Otherwise choose **Cancel setup**. The selected Linear adapter checks that
   the registration endpoint is on Linear's pinned host.

Core sends one registration request and never repeats it automatically. If
its response is lost, the Shell says the result is uncertain. The callback
host and path are fixed. Linear's documentation and metadata do not say that
it refuses a loopback `http://` callback; if it does, stop, because Core's
callback cannot be changed for one provider.

Choosing permissions on Linear's page lets Linear's consent page decide:
read-write or read-only access, and which teams the connection can see.
Branespace records what you approve. With **Request specific permissions**
instead, check the exact scopes in the sign-in review. Core combines named
defaults with the challenge scopes or, if no scopes are challenged, the
resource's advertised scopes. Linear advertises `read` and `write`. Core
uses the actual grant, which can be narrower than the reviewed request.
Either choice has an untried risk at registration,
described under [Not yet verified](#not-yet-verified).

Without the tick, the Shell uses Branespace's public client metadata
document instead, because Linear also advertises that method: Core fetches
it from `https://branespace.ai/oauth/client-metadata.json`. That path needs
the document to be published at that address and has not been tried with
Linear.

## 4. Sign in

After registration, **Sign-in preferences** asks which metadata adapter reads
the sign-in settings. Choose `ai.branespace.integration.linear.oauth.public_metadata`,
not `ai.branespace.integration.mcp.oauth.public_metadata`: the generic
adapter accepts any server's metadata. If you come back later, choose
**Continue to sign-in** first. Decide whether to **Allow automatic
credential refresh after sign-in**, then choose **Review connection**.
Review the metadata lookup, then the sign-in: Linear's authorization page,
the loopback callback, the permissions and the optional background refresh.
Choose **Open sign-in page** and approve access on Linear's consent page. The
terminal alternative, once step 3 is done, is
`connections oauth connect --source SOURCE_ID --allow-refresh`, with the same
home and roots, while Core is running. It lists both adapters and asks for
one `SELECT` phrase; type the one for Linear's adapter.

## 5. Choose tools

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Linear tools for an Agent
under **Profiles > Tools & connections** and review its permissions.

## What to expect

- Branespace treats Linear's tools as unclassified external effects, and each
  call needs your approval. Approve calls one at a time with **Allow once**,
  which covers only the exact arguments shown. The other choices let later
  calls run with arguments you have not seen, including changes: **Allow all
  for this request** covers every selected tool on this connection, with any
  arguments, until the prompt finishes, and **Always allow for this
  conversation** and **Remember for this Profile** cover any future arguments
  to that tool. Uncertain outcomes are never retried.
- Linear's tools find, create and update issues, projects, comments and other
  workspace data as the signed-in user. Changes are real, and Branespace
  cannot undo them.
- Tool arguments go to Linear. Results can reach your selected model.
- What leaves this computer, and where it goes:
  - Client setup sends an unauthenticated probe to the entered endpoint and
    reads that server's public sign-in metadata, from
    `https://mcp.linear.app` for Linear's URL. It then sends one
    registration request to the registration endpoint that server
    advertises, `https://mcp.linear.app/register` for Linear, as the review
    shows. The request carries public client details only: the name
    Branespace, the native application type, the loopback callback and its
    port, the requested grants and any permission names you set.
  - Without the step 3 tick, client setup instead fetches Branespace's
    public client document from
    `https://branespace.ai/oauth/client-metadata.json`.
  - Sign-in reads Linear's public metadata again, opens Linear's
    authorization page in your browser, and exchanges the returned code at
    `https://mcp.linear.app/token`. Core keeps the tokens in its local vault.
  - If you allow automatic credential refresh, Core sends the refresh token
    to `https://mcp.linear.app/token` to renew access.
  - Discovering tools sends a `tools/list` request with the access token to
    `https://mcp.linear.app/mcp`, under the catalog access you allowed and
    without a per-call approval.
  - Each approved tool call sends the tool name, its arguments and the access
    token to `https://mcp.linear.app/mcp`.
  - The plugin itself sends nothing.
- One connection reaches one Linear workspace; Linear says each workspace
  needs its own sign-in.
- Linear says standard MCP OAuth connections start with a 25-day refresh
  window that renews when the client refreshes its credentials.

## Rehearsed without an account

On 29 November 2026, in a disposable home with no account and no sign-in,
Core's own CLI and runtime loader showed:

- The install loop in step 1 installs, enables and activates all five
  plugins in that order.
- The terminal commands in step 2 create an MCP with OAuth connection for
  `https://mcp.linear.app/mcp` and an OAuth source on it.
- Core mounts two metadata adapters for that connection type, Linear's and
  MCP Connections' generic one, and both pass Core's current-adapter check.
- `agent-tools remote-clients list` offers that source the MCP Gateway
  client.
- Linear's two metadata documents, fetched again over HTTP/1.1 with Core's
  request headers, passed the then-current Core response parser. Their bodies were byte-identical to the captured fixtures.

## Not yet verified

Nothing has been tried with a running Core, the Web Shell, a sign-in or a
Linear account:

- Whether Linear accepts Core's loopback callback during registration and
  sign-in.
- Whether Linear's registration response meets Core's rules: no
  `client_secret` or `registration_access_token`; no changed callback,
  application type, grant, response type or authentication method; and no
  permission beyond those requested. With **Choose permissions on the
  service's sign-in page** Core requests none, so a response that names any
  permission makes Core refuse it after Linear has registered the client.
  The setup then stays uncertain, is not retried, and Core starts no new
  client setup for that connection. To start over, delete the connection
  under **System > Settings > Connections** and add it again; choosing
  **Request specific permissions** with `read write` avoids this case if
  Linear echoes those. An initial grant can be narrower than that request.
- Linear's access-token lifetime. Core requires `expires_in` between 1 and
  86400 seconds in every token response; Linear does not document it. If it
  is missing or longer, sign-in cannot complete.
- Linear's 401 challenge, which Core reads first. If it names a metadata
  document other than
  `https://mcp.linear.app/.well-known/oauth-protected-resource/mcp`, Linear's
  adapter refuses and sign-in stops.
- Linear's handling of the RFC 9207 `iss` callback parameter, which it
  advertises and Core therefore requires, and of the RFC 8707 `resource`
  parameter.
- MCP compatibility. MCP Gateway speaks only MCP 2026-07-28 and sends no
  initialization request; Linear's documentation cites the 2025-03-26
  specification. The gateway also leaves out tools whose arguments it cannot
  represent, so some Linear tools may be missing.
- The public client metadata document path.

## Sources

- Linear, [MCP server](https://linear.app/docs/mcp), read on 27 November
  2026: the Streamable HTTP endpoint `https://mcp.linear.app/mcp`, OAuth 2.1
  with dynamic client registration, the read-only options, team scoping, the
  deprecated SSE endpoint, one sign-in per workspace and the 25-day refresh
  window.
- Linear's public metadata, captured without credentials on 27 November 2026
  and kept byte for byte in `test_metadata.py`, then fetched again on
  29 November 2026:
  [protected resource](https://mcp.linear.app/.well-known/oauth-protected-resource/mcp)
  and
  [authorization server](https://mcp.linear.app/.well-known/oauth-authorization-server).
  They name the issuer, the authorization, token and registration endpoints,
  PKCE `S256`, public clients (`none`), the scopes `read` and `write`, and
  support for the `iss` parameter and client metadata documents.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Linear's captured public metadata and need no network, account or
credential. One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
They are R&D evidence, not release qualification.
