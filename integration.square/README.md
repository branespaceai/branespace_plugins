# Square

This integration makes Square's hosted MCP server,
`https://mcp.squareup.com/mcp`, an OAuth Agent tool source. It declares no
connection type of its own: you connect Square with MCP Connections' generic
**MCP with OAuth** connection type, `ai.branespace.integration.mcp.oauth`,
which MCP Gateway serves. That type declares no secret. Square does not
accept public client metadata documents, so Core registers Branespace at
Square as a public native client, and Core keeps the tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.square.oauth.public_metadata`.
Choose it for the registration (step 4) and again under **Sign-in
preferences** (step 5). It pins the protected resource
`https://mcp.squareup.com/mcp`, the issuer `https://mcp.squareup.com` and its
exact authorization, token and registration endpoints. It also requires the
Server URL to be exactly `https://mcp.squareup.com/mcp`: Core alone also
accepts it with a trailing slash or a longer path. It accepts Square's
resource metadata only from
`https://mcp.squareup.com/.well-known/oauth-protected-resource/mcp`. A
mismatch stops the setup before Core sends the registration, and the sign-in
before Square's page opens. Square's older `https://mcp.squareup.com/sse`
endpoint is refused.

Square defines the tools, and its hosted server reaches only production:
every call acts on your live Square business. One tool can call any Square
API method, including methods that take payments and refunds. Read
[Before you connect](#1-before-you-connect) and
[Tools that move money](#tools-that-move-money) first. Core Connection
Authorization owns the client registration, the sign-in and the tokens; MCP
Gateway reads the catalog and makes each call. This plugin holds no
credential, opens no network connection, and supplies no connection, source,
gateway or permission. Activation grants nothing.

This plugin works with Square. It is not made or endorsed by Square. This is
version 0.1.0 of the plugin, and it has not been run against a live Square
account; its checks use Square's captured public metadata. It covers OAuth
sign-in only; Square access tokens, which Square's local server uses, are not
supported.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client setup,
  which step 4 uses.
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
- A Square account you may connect to an AI client.

## 1. Before you connect

- **There is no sandbox here.** Square's documentation says its remote
  server accesses only production resources. Square's Sandbox is reachable
  only through Square's local server, which runs with a Square access token;
  this plugin does not support it. Square recommends testing prompts against
  a Sandbox before using its server in production, which this plugin cannot
  do. Plan the manual test with read calls only, and choose a read-only
  access level on Square's authorization page if it offers one (step 5).
- **Square may refuse Branespace's callback.** Square's MCP documentation,
  <https://developer.squareup.com/docs/mcp>, read on 5 December 2026, says:
  "The remote Square MCP server uses an allowlist for dynamic client
  registration." It adds that a client whose OAuth redirect hostname is not
  on the allowlist must ask Square through its allowlist request form. Core's
  callback is `http://127.0.0.1` with Core's port, on this computer, and
  whether `127.0.0.1` is on Square's allowlist is unknown. Square may
  therefore refuse the registration in step 4; step 4 says how to start over.
- Square describes its MCP server as Beta.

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
  ai.branespace.integration.square; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep this order. Core refuses to activate the Remote Tool Catalog Caller
until a plugin providing `mcp.catalog.read` is enabled, and here only MCP
Gateway provides it. Keep `ROOTS` set for the later commands. Then start Core
with the same home and both source roots.

## 3. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Square`, the Server URL
`https://mcp.squareup.com/mcp` and **OAuth** authentication. Type the Server
URL exactly. The first metadata lookup contacts the entered URL. There is no
secret to enter. **Save and set up sign-in** saves the connection and its MCP
source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "Square" --settings-json '{"endpoint":"https://mcp.squareup.com/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "Square" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 4. Register Branespace with Square

Square's metadata advertises RFC 7591 dynamic client registration for public
clients with PKCE S256, so Core registers the client from the Web Shell. The
terminal has no equivalent: `connections oauth-client-registrations register`
needs a client ID you already have. Core checks both public metadata
documents with the adapter you select before it sends the registration.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names
   `https://mcp.squareup.com/mcp`. Choose **Read sign-in settings**. Core
   sends one unauthenticated `tools/list` request to
   `https://mcp.squareup.com/mcp`, then reads Square's two public metadata
   documents.
2. Square's metadata does not offer public client metadata documents, so the
   Shell asks how Branespace is identified. Keep **Client setup method** at
   **Register a native client** and set **Metadata adapter** to
   `ai.branespace.integration.square.oauth.public_metadata`. Do not choose
   `ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
   generic adapter, which accepts any server's metadata, or another vendor's
   adapter. Set **Sign-in permissions** to **Choose permissions on the
   service's sign-in page**; Square's metadata names no scope. Choose
   **Review client setup**.
3. **Review Branespace's client identity** shows the exact review as text.
   Choose **Cancel setup** unless it reads exactly as follows, with the port
   Core listens on in the callback:

   ```text
   Register Branespace as a public native OAuth client at https://mcp.squareup.com/register.
   Metadata adapter: ai.branespace.integration.square.oauth.public_metadata
   Issuer: https://mcp.squareup.com
   Resource: https://mcp.squareup.com/mcp
   Callback: http://127.0.0.1:8765/api/v1/oauth/callback
   Authentication: none (public client); PKCE S256. Application type: native.
   Requested scopes: (none named; review permissions at the provider).
   Account sign-in and tool permissions remain separate.
   ```

   If it matches, choose **Register and use this client**.

The registration request carries `client_name` `Branespace`,
`application_type` `native`, `redirect_uris` with that callback,
`token_endpoint_auth_method` `none`, `grant_types` `authorization_code` and
`refresh_token`, and `response_types` `code`. It names no scope.

Core sends the registration once and never repeats it automatically,
including after a restart. If Square refuses it, answers with a client
secret, a registration-management token or a different callback, or the
answer is lost, Core keeps no client and shows the registration as
unconfirmed, because Square may have registered one; account sign-in does
not start, and Core starts no new client setup for that connection. Stop
there: Core's callback cannot be changed for one provider. To start over,
delete the connection under **System > Settings > Connections** and add it
again. A new registration from the same callback can be refused the same
way.

## 5. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.square.oauth.public_metadata` again; do not choose
the generic adapter or another vendor's. You may **Allow automatic credential
refresh after sign-in**; Square's metadata offers refresh tokens. Choose
**Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Square's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.squareup.com/authorize`, the token service
`https://mcp.squareup.com/token`, **Permission selection** on the service's
page and the refresh choice. Choose **Open sign-in page**.

Sign in to Square. Square's documentation says its authorization page lets
you choose an access level and review the permissions. Choose the most
limited level that lets you read, read-only if Square offers it, and read the
permissions before you authorize. Square then returns your browser to Core on
this computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 4. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.square.oauth.public_metadata`.

If sign-in fails after you approve access at Square, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Square may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Square's response fails such a check,
every sign-in fails the same way.

## 6. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Square tools for an Agent
under **Profiles > Tools & connections** and review its permissions.

For the manual test, select only `get_service_info` and `get_type_info`. In
Square's open-source server they describe Square's API and make no API
request. Add `make_api_request` only with a read-only grant, and only after
reading [Tools that move money](#tools-that-move-money).

## Tools that move money

Square's open-source server defines three tools. The hosted server's list was
not read.

- **`get_service_info`** lists a Square API service's methods.
- **`get_type_info`** describes a method's parameters.
- **`make_api_request`** calls any method of any Square API service, as you,
  on your production business. Its services include `payments` and
  `refunds`, `orders`, `invoices`, `subscriptions`, `checkout`, `terminal`,
  `giftcards` and `giftcardactivities`, `cards`, `disputes`, `loyalty`,
  `customers`, `catalog`, `inventory`, `bookings`, `team`, `labor` and
  `webhooksubscriptions`, which sends your business's events to an address
  you choose. Within your grant, one call can take or refund a payment, pay
  an order, publish or cancel an invoice, change a subscription, load a gift
  card or delete records.

Payments, refunds and gift-card loads move money. Branespace requires a
dedicated typed contract for known regulated financial operations such as
funds transfers. The generic MCP integration provides no such contract, and
`make_api_request` is one tool for reads and money movement alike, so a
Profile cannot hold its reads without its writes. Keep `make_api_request`
out of the Profile unless your Square grant is read-only, and never approve a
call that takes, refunds or moves money through this connection.

In Square's open-source server, `make_api_request` takes its parameters in a
free-form `request` object. If the hosted server's schema is the same, MCP
Gateway 0.1.8 narrows that object to one with no keys, so only methods that
need no parameters, such as listing locations, could be called. That is a
current limitation, not a safety control, and it was not verified.

In Branespace:

- Every Square tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments: for `make_api_request`, the
  `service`, the `method` and the `request`. Read all three.
- Approve `make_api_request` calls one at a time, with **Allow once**. The
  other choices approve more than the call in front of you:
  - **Allow all for this request** allows every Square tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments, which for
    `make_api_request` means any Square API method.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check your Square Dashboard before you
  ask for the call again.

## What to expect

- Tool arguments go to Square at `https://mcp.squareup.com/mcp`, with your
  access token. Results, which can include customer and payment details, can
  reach your selected model. Square's results are untrusted data.
- With the Server URL `https://mcp.squareup.com/mcp`, **Read sign-in
  settings** (step 4) and **Sign in** (step 5) each send one unauthenticated
  `tools/list` request to that URL and read
  `https://mcp.squareup.com/.well-known/oauth-protected-resource/mcp` and
  `https://mcp.squareup.com/.well-known/oauth-authorization-server`.
  **Register and use this client** sends the registration to
  `https://mcp.squareup.com/register`. Step 5 opens Square's pages in your
  browser, and Core sends the token requests to
  `https://mcp.squareup.com/token`.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Square's grant.
- Not yet verified against a live Square account:
  - whether Square's allowlist admits Core's loopback callback, and whether
    Square registers a public client without a secret, as Core requires;
  - Square's answer to Core's unauthenticated `tools/list` request. The tests
    use Square's recorded 401 challenge to an unauthenticated `initialize`
    request instead. If the answer names another metadata location, the
    adapter refuses the document read there;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, Square's handling of the RFC 8707 `resource`
    `https://mcp.squareup.com/mcp`, and refresh;
  - the access levels on Square's authorization page, and how Square refuses
    a write under a read-only grant;
  - which tools the hosted server lists and their argument schemas;
  - MCP Gateway's compatibility with Square's server. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which of Square's tools MCP Gateway can represent. It leaves out tools
    whose argument schemas it cannot represent.

  Only Square's public metadata, documentation and open-source code were
  read. The tests use the captured documents and recorded challenge, and
  Core's discovery, metadata, client-setup and registration code.

## Sources

- Square, [Square MCP Server](https://developer.squareup.com/docs/mcp), read
  on 5 December 2026: the hosted server URL, its Beta status, production-only
  remote access and the local server's Sandbox, the allowlist for dynamic
  client registration, the access level on the authorization page, and the
  local server's read-only setting.
- square/square-mcp-server on GitHub, read on 5 December 2026: `README.md`
  (the tools, the services and the older `/sse` endpoint) and `server.ts`
  (the arguments of `make_api_request`).
- Square's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.squareup.com/.well-known/oauth-protected-resource/mcp> and
  <https://mcp.squareup.com/.well-known/oauth-authorization-server>, with the
  401 challenge from `https://mcp.squareup.com/mcp`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Square's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
