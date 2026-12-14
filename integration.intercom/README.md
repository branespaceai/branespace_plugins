# Intercom

This integration makes Intercom's hosted MCP servers OAuth Agent tool sources:
`https://mcp.intercom.com/mcp` for US-hosted workspaces and
`https://mcp.eu.intercom.com/mcp` for EU-hosted workspaces. It declares no
connection type of its own: you connect Intercom with MCP Connections' generic
**MCP with OAuth** connection type, `ai.branespace.integration.mcp.oauth`,
which MCP Gateway serves. That type declares no secret. Intercom does not
accept public client metadata documents, so Core registers Branespace at
Intercom as a public native client, and Core keeps the tokens in its own
vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.intercom.oauth.public_metadata`.
Choose it for the registration (step 3) and again under **Sign-in
preferences** (step 4). It admits exactly two servers, each with its own
issuer: `https://mcp.intercom.com/mcp` with `https://mcp.intercom.com`, and
`https://mcp.eu.intercom.com/mcp` with `https://mcp.eu.intercom.com`, each
issuer with its own exact authorization, token and registration endpoints. It
also requires the Server URL to be exactly that server's URL as listed above:
Core alone also accepts it with a trailing slash or a longer path. It accepts
each server's resource metadata only from that server's own
`/.well-known/oauth-protected-resource/mcp` address. A server naming the
other region's issuer or endpoints is refused, as are Intercom's older `/sse`
endpoints. A mismatch stops the setup before Core sends the registration, and
the sign-in before Intercom's page opens.

Intercom defines the tools. They read conversations and contacts, add
internal notes, create and publish Help Center articles, and, where your
workspace has Fin Operator, apply changes to its live configuration. Read
[Permissions](#permissions) and [Tools that change data](#tools-that-change-data)
before you sign in. Core Connection Authorization owns the client
registration, the sign-in and the tokens; MCP Gateway reads the catalog and
makes each call. This plugin holds no credential, opens no network
connection, and supplies no connection, source, gateway or permission.
Activation grants nothing.

This plugin works with Intercom. It is not made or endorsed by Intercom. This
is version 0.1.0 of the plugin, and it has not been run against a live
Intercom account; its checks use Intercom's captured public metadata. It
covers OAuth sign-in only; Intercom access tokens, which Intercom's servers
also accept as bearer tokens, are not supported.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client setup,
  which step 3 uses.
- `ai.branespace.core.connections` (Core Connection Authorization). It
  performs the client registration, the sign-in and the token requests.
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.8 or later. It offers its
  client to MCP with OAuth connections.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections) 0.1.0, which declares the
  MCP with OAuth connection type. This plugin's adapter is bound to that
  exact declaration; if MCP Connections changes it, Core stops offering this
  adapter until a new version of this plugin follows.
- An Intercom workspace hosted in the US or the EU. Intercom's MCP server does
  not serve AU-hosted workspaces. Intercom's MCP documentation describes no
  sandbox or test mode, so connect a workspace whose conversations and
  contacts you may send to your selected model.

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
  ai.branespace.integration.intercom; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep this order. Core refuses to activate the Remote Tool Catalog Caller
until a plugin providing `mcp.catalog.read` is enabled, and here only MCP
Gateway provides it. Keep `ROOTS` set for the later commands. Then start Core
with the same home and both source roots.

## 2. Add the connection

Use the server for your workspace's region. Intercom's documentation says
you can tell the region from the workspace's address: `app.intercom.com` is
US-hosted, and `app.eu.intercom.com` is EU-hosted.

| Region | Server URL |
| --- | --- |
| US | `https://mcp.intercom.com/mcp` |
| EU | `https://mcp.eu.intercom.com/mcp` |

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Intercom`, the Server URL
for your region and **OAuth** authentication. Type the Server URL exactly.
The first metadata lookup contacts the entered URL. There is no secret to
enter. **Save and set up sign-in** saves the connection and its MCP source,
and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source; this
example uses the US server:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "Intercom" --settings-json '{"endpoint":"https://mcp.intercom.com/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "Intercom" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Register Branespace with Intercom

Intercom's metadata advertises RFC 7591 dynamic client registration for
public clients with PKCE S256, so Core registers the client from the Web
Shell. Intercom's documentation says loopback callbacks on any port are
allowed. The terminal has no equivalent: `connections
oauth-client-registrations register` needs a client ID you already have. Core
checks both public metadata documents with the adapter you select before it
sends the registration.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names your region's Server URL.
   Choose **Read sign-in settings**. Core sends one unauthenticated
   `tools/list` request to the Server URL, then reads Intercom's two public
   metadata documents for that region.
2. Intercom's metadata does not offer public client metadata documents, so
   the Shell asks how Branespace is identified. Keep **Client setup method**
   at **Register a native client** and set **Metadata adapter** to
   `ai.branespace.integration.intercom.oauth.public_metadata`. Do not choose
   `ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
   generic adapter, which accepts any server's metadata, or another vendor's
   adapter. Set **Sign-in permissions** to **Request specific permissions**
   and keep `mcp operator` in **Requested OAuth scopes**, the two scopes
   Intercom names. Choose **Review client setup**.
3. **Review Branespace's client identity** shows the exact review as text.
   Choose **Cancel setup** unless it reads exactly as follows for the US
   server, with the port Core listens on in the callback. For the EU server,
   each `mcp.intercom.com` reads `mcp.eu.intercom.com`.

   ```text
   Register Branespace as a public native OAuth client at https://mcp.intercom.com/register.
   Metadata adapter: ai.branespace.integration.intercom.oauth.public_metadata
   Issuer: https://mcp.intercom.com
   Resource: https://mcp.intercom.com/mcp
   Callback: http://127.0.0.1:8765/api/v1/oauth/callback
   Authentication: none (public client); PKCE S256. Application type: native.
   Requested scopes: mcp operator.
   Account sign-in and tool permissions remain separate.
   ```

   If it matches, choose **Register and use this client**.

The registration request carries `client_name` `Branespace`,
`application_type` `native`, `redirect_uris` with that callback,
`token_endpoint_auth_method` `none`, `grant_types` `authorization_code` and
`refresh_token`, `response_types` `code`, and `scope` `mcp operator`.

Core sends the registration once and never repeats it automatically,
including after a restart. If Intercom refuses it, answers with a client
secret, a registration-management token, a different callback or a scope
beyond `mcp operator`, or the answer is lost, Core keeps no client and shows
the registration as unconfirmed, because Intercom may have registered one;
account sign-in does not start, and Core starts no new client setup for that
connection. Stop there: Core's callback cannot be changed for one provider.
To start over, delete the connection under **System > Settings >
Connections** and add it again.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.intercom.oauth.public_metadata` again; do not
choose the generic adapter or another vendor's. You may **Allow automatic
credential refresh after sign-in**; Intercom's metadata offers refresh
tokens. Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Intercom's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.intercom.com/authorize` (or `https://mcp.eu.intercom.com/authorize`),
the token service at `/token` on the same host, the **Fixed permission
limit** `mcp, operator` and the refresh choice. Choose **Open sign-in page**.

Intercom shows two screens in turn:

1. **Intercom's MCP consent page** names the application, lists what it will
   be able to do in your workspace, and shows its client ID and the address
   it redirects to. The name `Branespace` is supplied by Branespace, and
   Intercom does not verify it. Choose **Allow** only if **Redirects to**
   shows Core's callback, `http://127.0.0.1:` followed by Core's port and
   `/api/v1/oauth/callback`, and you started this sign-in in Branespace;
   otherwise choose **Cancel**.
2. **Intercom's authorization screen** asks you to authorize Intercom MCP
   itself. Authorize it, and Intercom returns your browser to Core on this
   computer.

Intercom's documentation adds that its consent page expires after 15
minutes, that only one connection can be pending per browser, and that
"We're having technical difficulties" after **Allow** usually means the
other region's server. In that case add a new connection with your region's
Server URL.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.intercom.oauth.public_metadata`.

If sign-in fails after you approve access at Intercom, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Intercom may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Intercom's response fails such a
check, every sign-in fails the same way.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Intercom tools for an Agent
under **Profiles > Tools & connections** and review its permissions. For the
manual test, select only read tools, such as `search_articles` and
`get_article`. Leave the Fin Operator tools and `submit_mcp_feedback` out
unless you mean to use them.

## Permissions

Intercom names two scopes, `mcp` and `operator`, in its challenge and in both
metadata documents. Core requests both. Intercom's consent page summarizes
the grant as: view conversations and add internal notes to them, view
contacts and companies, view, create and update articles, view Fin
audiences, and use Fin Operator.

- `operator` is Intercom's **Use Fin Operator** permission. Intercom requests
  it for every connection; its tools work only where the workspace has Fin
  Operator and you may use it in Intercom.
- Core adds the scopes named in Intercom's challenge to every named request,
  so `operator` cannot be left out of the grant. Keep the Fin Operator tools
  out of the Profile instead.
- Choosing **Choose permissions on the service's sign-in page** in step 3
  would register the client with no scope. If Intercom's registration answer
  then names one, Core refuses it, so this README names both scopes. What
  Intercom answers was not checked.

## Tools that change data

Intercom documented 16 tools, and five Fin Operator tools for OAuth
connections, on 5 December 2026:

- **`create_article`** creates a Help Center article. With `state`
  `published` it is public at once, and it can be made available to Fin AI
  Agent, Copilot and the AI Sales Agent, which answer customers with it.
- **`update_article`** changes an article's content, translations, publish
  state, location, AI availability and Fin targeting, and records you as the
  author of what it writes.
- **`add_internal_note`** adds a note that only teammates see. A note on a
  snoozed conversation assigned to someone else reopens it.
- **`submit_mcp_feedback`** sends text to Intercom, which adds your
  workspace, teammate and region.
- **Fin Operator tools**: `send_operator_message` asks Operator to work in
  your workspace and uses Operator credits; `apply_proposals` applies
  Operator's proposals to your workspace's live configuration;
  `reject_proposals` discards them. `get_operator_response` and
  `get_proposal_details` read.

The other tools read: `search`, `fetch`, `search_conversations`,
`get_conversation`, `search_contacts`, `get_contact`, `list_companies`,
`get_company`, `list_articles`, `search_articles`, `get_article` and
`list_audiences`. Conversations and contacts hold your customers' personal
data.

In Branespace:

- Every Intercom tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments.
- Approve calls that publish, change your workspace or use credits one at a
  time, with **Allow once**. The other choices approve more than the call in
  front of you:
  - **Allow all for this request** allows every Intercom tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the article, conversation or
  Operator chat in Intercom before you ask for the call again.

## What to expect

- Tool arguments go to Intercom at your region's Server URL, with your access
  token. Results, including conversations and customer details, can reach
  your selected model. Intercom's results are untrusted data. Intercom says
  requests to the EU server are processed within the EU.
- With the US Server URL, **Read sign-in settings** (step 3) and **Sign in**
  (step 4) each send one unauthenticated `tools/list` request to that URL and
  read `https://mcp.intercom.com/.well-known/oauth-protected-resource/mcp`
  and `https://mcp.intercom.com/.well-known/oauth-authorization-server`; the
  EU server uses the same paths on `mcp.eu.intercom.com`. **Register and use
  this client** sends the registration to `/register` on that host. Step 4
  opens Intercom's pages in your browser, and Core sends the token requests
  to `/token` on that host.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Intercom's grant.
- Not yet verified against a live Intercom account:
  - Intercom's answer to the registration: whether it registers a public
    client without a secret, as Core requires, and echoes no scope beyond
    `mcp operator`;
  - each server's answer to Core's unauthenticated `tools/list` request. The
    tests use the EU server's recorded 401 challenge to an unauthenticated
    `initialize` request, and model the US challenge on it. If an answer
    names another metadata location, the adapter refuses the document read
    there;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, the returned scope, Intercom's handling of the
    RFC 8707 `resource`, and refresh;
  - the consent page and authorization screen as described here;
  - MCP Gateway's compatibility with Intercom's servers. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which of Intercom's tools MCP Gateway can represent. It leaves out tools
    whose argument schemas it cannot represent; Intercom's tool schemas were
    not read.

  Only Intercom's public metadata and documentation were read. The tests use
  the captured documents of both regions and the recorded challenge, and
  Core's discovery, metadata, client-setup and registration code.

## Sources

- Intercom, [Model Context Protocol (MCP)](https://developers.intercom.com/docs/guides/mcp),
  read on 5 December 2026: the regional server URLs and the AU exception, the
  tools and the Fin Operator tools, OAuth and its consent page, dynamic
  client registration with loopback callbacks, the required permissions,
  and troubleshooting.
- Intercom's public metadata, fetched without credentials on 5 December
  2026: <https://mcp.intercom.com/.well-known/oauth-protected-resource/mcp>,
  <https://mcp.intercom.com/.well-known/oauth-authorization-server> and the
  same two paths on `mcp.eu.intercom.com`, with the EU server's 401 challenge
  from `https://mcp.eu.intercom.com/mcp`. `mcp.au.intercom.com` did not
  resolve.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Intercom's captured public metadata and need no network, account or
credential. One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
