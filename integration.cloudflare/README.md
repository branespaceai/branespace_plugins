# Cloudflare API

This integration makes the Cloudflare API MCP server,
`https://mcp.cloudflare.com/mcp`, an OAuth Agent tool source. It is not the
Cloudflare Workers AI model provider, `ai.branespace.provider.cloudflare`. It
declares no connection type of its own: you connect Cloudflare with MCP
Connections' generic **MCP with OAuth** connection type,
`ai.branespace.integration.mcp.oauth`, which MCP Gateway serves. That type
declares no secret. Cloudflare's sign-in metadata accepts Branespace's public
client metadata document, so no client is registered at Cloudflare, and Core
keeps the tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.cloudflare.oauth.public_metadata`.
Choose it under **Sign-in preferences** (step 4). It pins the protected
resource `https://mcp.cloudflare.com/mcp`, the issuer
`https://mcp.cloudflare.com` and its exact authorization, token and advertised
registration endpoints. It also requires the Server URL to be exactly
`https://mcp.cloudflare.com/mcp`: Core alone also accepts it with a trailing
slash or a longer path. It accepts Cloudflare's resource metadata only from
`https://mcp.cloudflare.com/.well-known/oauth-protected-resource/mcp`. A
mismatch stops sign-in before Cloudflare's page opens. Cloudflare's
product-specific MCP servers, such as
`https://bindings.mcp.cloudflare.com/mcp`, have their own hosts and issuers,
and this adapter refuses them.

Cloudflare defines the tools. Its `execute` tool runs code that can call any
Cloudflare API operation your grant allows. Read
[Permissions](#permissions) and
[Tools that change data](#tools-that-change-data) before you sign in. Core
Connection Authorization owns the client setup, the sign-in and the tokens;
MCP Gateway reads the catalog and makes each call. This plugin holds no
credential, opens no network connection, and supplies no connection, source,
gateway or permission. Activation grants nothing.

This plugin works with Cloudflare. It is not made or endorsed by Cloudflare.
This is version 0.1.0 of the plugin, and it has not been run against a live
Cloudflare account; its checks use Cloudflare's captured public metadata. It
covers OAuth sign-in only; Cloudflare API tokens, which Cloudflare also
accepts as bearer tokens, are not supported.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client setup,
  which step 3 uses.
- `ai.branespace.core.connections` (Core Connection Authorization). It
  performs the client setup, the sign-in and the token requests.
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.8 or later. It offers its
  client to MCP with OAuth connections.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections) 0.1.0, which declares the
  MCP with OAuth connection type. This plugin's adapter is bound to that
  exact declaration; if MCP Connections changes it, Core stops offering this
  adapter until a new version of this plugin follows.
- A Cloudflare account. For a first test, use an account with nothing in
  production.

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
  ai.branespace.integration.cloudflare; do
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

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Cloudflare API`, the
Server URL `https://mcp.cloudflare.com/mcp` and **OAuth** authentication.
Type the Server URL exactly. Core accepts no query in an OAuth Server URL, so
Cloudflare's `?codemode=false` variant cannot be used; it would also list
thousands of tools. The first metadata lookup contacts the entered URL.
There is no secret to enter. **Save and set up sign-in** saves the
connection and its MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "Cloudflare API" --settings-json '{"endpoint":"https://mcp.cloudflare.com/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "Cloudflare API" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Set up Branespace's client

Cloudflare's metadata says it accepts client metadata documents, so
Branespace identifies itself with its public document at
`https://branespace.ai/oauth/client-metadata.json` and nothing is registered
at Cloudflare. Do this in the Web Shell.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names
   `https://mcp.cloudflare.com/mcp`. Leave **Customize the client or limit
   account permissions** unticked and choose **Read sign-in settings**. Core
   sends one unauthenticated `tools/list` request to
   `https://mcp.cloudflare.com/mcp`, then reads Cloudflare's two public
   metadata documents. No adapter is chosen in this step; Core's own checks
   apply.
2. The Shell selects Branespace's public client and leaves permissions to
   Cloudflare's consent page. Choose **Cancel setup** unless **Review
   Branespace's client identity** says that Core reads and validates
   Branespace's public client metadata at
   `https://branespace.ai/oauth/client-metadata.json` and sends no client
   registration POST, and unless, under **Client identity**, it shows
   **Sign-in service** `https://mcp.cloudflare.com`, **MCP server**
   `https://mcp.cloudflare.com/mcp` and **Account permissions** **Choose at
   sign-in**. If all of it matches, choose **Save and use this client**. Core
   then reads Branespace's document and checks that it names Core's callback.

The callback is Core's fixed loopback address, with the port Core listens on:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

Branespace's published document names ports 8765 and 8774. Core accepts it
for another loopback port too; whether Cloudflare does was not checked.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.cloudflare.oauth.public_metadata`. Core also
offers `ai.branespace.integration.mcp.oauth.public_metadata`, MCP
Connections' generic adapter, which accepts any server's metadata and does
not pin Cloudflare, and the adapters of any other vendor plugins you have
installed. Do not choose those. You may **Allow automatic credential refresh
after sign-in**; Cloudflare's metadata offers refresh tokens. If you chose
**Request specific permissions** in step 3, you must allow it; see
[Permissions](#permissions). Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Cloudflare's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.cloudflare.com/authorize`, the token service
`https://mcp.cloudflare.com/token`, **Permission selection** on the
service's page and the refresh choice. Choose **Open sign-in page**.

Cloudflare shows its consent page, then Cloudflare's own sign-in. On the
consent page, choose the **Read only** template for a first test, as
[Permissions](#permissions) explains. Cloudflare then returns your browser to
Core on this computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.cloudflare.oauth.public_metadata`.

If sign-in fails after you approve access at Cloudflare, do not start
another sign-in at once. Core records `exchange_outcome_unknown` and never
resends the token request, because Cloudflare may already have issued a
token. Core refuses, among other things, a token response without an
integer `expires_in` of 1 to 86400 seconds; if Cloudflare's response fails
such a check, every sign-in fails the same way.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Cloudflare tools for an Agent
under **Profiles > Tools & connections** and review its permissions. Select
only the tools you plan to use, and leave `submit_feedback` out unless you
mean to send feedback to Cloudflare.

## Permissions

On 5 December 2026, Cloudflare answered an unauthenticated `initialize`
request with a challenge naming two scopes, `user:read account:read`, and
its protected-resource document lists the same two. Core's first request is
`tools/list` instead, and Cloudflare's answer to it was not recorded; when a
challenge names no scope, Core uses the document's list, so a named request
gets the same two either way. They are Cloudflare's baseline: reading your
user profile and the list of accounts you can see. Cloudflare's
documentation says OAuth connections start with them. With only these, plus
`offline_access` for refresh:

- `whoami`, `docs` and `search` work. `search` reads Cloudflare's API
  specification and makes no API call.
- `execute` can list your accounts with `GET /accounts`, but that does not
  confirm access to anything else. Other API calls are refused for a
  missing scope.

Everything else is chosen on Cloudflare's consent page, which offers
**Minimal**, the default and the least access; **Read only**, every read
scope; and **Full access**, every scope its templates include. Cloudflare's
metadata lists 405 scopes in all. Its templates leave out the billing scopes,
which Cloudflare grants only when a client steps up for them.

- With the default setup in step 3, Core names no scopes, so the choice on
  Cloudflare's page decides the grant. Choose **Read only** for a first test.
- If you tick **Customize the client or limit account permissions** and
  choose **Request specific permissions**, you must also allow automatic
  credential refresh in step 4. Core fills in `account:read user:read` and
  adds `offline_access` only when refresh is allowed. Cloudflare adds
  `user:read`, `offline_access` and `account:read` to every grant and names
  the granted scopes in its token response, and Core accepts no grant beyond
  the scopes it requests. Without refresh, the request lacks
  `offline_access`, so the sign-in fails after you approve at Cloudflare. A
  broader template chosen on Cloudflare's page makes the sign-in fail the
  same way.
- MCP Gateway 0.1.8 has no scope step-up. A call that needs a scope you did
  not grant fails; when Cloudflare refuses it with HTTP 403
  `insufficient_scope`, MCP Gateway treats the call's outcome as uncertain
  and does not retry it. Cloudflare's own scope prompt does not appear.
- To widen a grant you must sign in again. If Cloudflare's token response
  names the granted scopes, Core requests those scopes, plus the two
  baseline scopes, as a fixed limit at the next sign-in. Widening a grant
  that way was not tested.

## Tools that change data

The default connection offers `search`, `execute`, `docs` and `whoami`, and,
when Cloudflare enables it, `submit_feedback`.

- **`execute`** runs JavaScript in Cloudflare's sandbox that calls the
  Cloudflare API with your connection's credentials. One call can make
  several API requests. Within your grant it can, among other things,
  create, change or delete DNS records, zones, Workers scripts and routes,
  KV, R2 and D1 data, firewall and WAF rules, Zero Trust settings and load
  balancers; purge caches; and create API tokens. Registrar and payment
  scopes are among the 405 Cloudflare lists.
- **`submit_feedback`** sends text to Cloudflare.

In Branespace:

- Every Cloudflare tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments: for `execute`, the code it will
  run. Read the code; a call that looks like a read can also write.
- Approve `execute` calls one at a time, with **Allow once**, after reading
  the code. The other choices approve more than the call in front of you:
  - **Allow all for this request** allows every Cloudflare tool selected in
    the Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments, which for `execute`
    means any code.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the resource in the Cloudflare
  dashboard before you ask for the call again.

## What to expect

- Tool arguments go to Cloudflare at `https://mcp.cloudflare.com/mcp`, with
  your access token. Results can reach your selected model. Cloudflare caps
  each `search` and `execute` result at about 6,000 tokens. Its results are
  untrusted data.
- With the Server URL `https://mcp.cloudflare.com/mcp`, **Read sign-in
  settings** (step 3) and **Sign in** (step 4) each send one unauthenticated
  `tools/list` request to that URL and read
  `https://mcp.cloudflare.com/.well-known/oauth-protected-resource/mcp` and
  `https://mcp.cloudflare.com/.well-known/oauth-authorization-server`. **Save
  and use this client** reads Branespace's document from `branespace.ai`.
  Step 4 opens Cloudflare's pages in your browser, and Core sends the token
  requests to `https://mcp.cloudflare.com/token`. Cloudflare reads
  Branespace's document from `branespace.ai` to identify the client.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Cloudflare's grant.
- Not yet verified against a live Cloudflare account:
  - Cloudflare's acceptance of Branespace's client metadata document, its
    loopback callbacks and `application_type` `native`;
  - Cloudflare's answer to Core's unauthenticated `tools/list` request. The
    tests use Cloudflare's recorded 401 challenge to an unauthenticated
    `initialize` request instead. If the answer names another metadata
    location, the adapter refuses the document read there;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, the returned scope, Cloudflare's handling of the
    RFC 8707 `resource` `https://mcp.cloudflare.com/mcp`, and refresh;
  - MCP Gateway's compatibility with Cloudflare's server. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which of Cloudflare's tools MCP Gateway can represent. It leaves out
    tools whose argument schemas it cannot represent; Cloudflare's tool
    schemas were not read;
  - how a call refused for a missing scope reaches Branespace, and whether a
    later sign-in can widen a grant.

  Only Cloudflare's public metadata, documentation and open-source code were
  read. The tests use the captured documents and recorded challenge, and
  Core's discovery, metadata and client-setup code.

## Sources

- Cloudflare,
  [Cloudflare's own MCP servers](https://developers.cloudflare.com/agents/model-context-protocol/mcp-servers-for-cloudflare/),
  read on 5 December 2026 (page dated 30 November 2026): the server URL,
  OAuth and API tokens, the Code Mode tools, the baseline scopes,
  `insufficient_scope` and the product-specific servers.
- cloudflare/mcp on GitHub, read on 5 December 2026: `README.md` (Code Mode,
  `?codemode=false`, result caps), `src/auth/scopes.ts` (the consent
  templates, billing scopes and the scopes every grant includes) and
  `src/auth/oauth-handler.ts` (how requested scopes select the consent
  template, and that every grant adds `user:read`, `offline_access` and
  `account:read`).
- cloudflare/workers-oauth-provider on GitHub, which Cloudflare's server
  uses, read on 5 December 2026: `src/oauth-provider.ts` (the token response
  names the granted scopes).
- Cloudflare's public metadata, fetched without credentials on 5 December
  2026: <https://mcp.cloudflare.com/.well-known/oauth-protected-resource/mcp>
  and <https://mcp.cloudflare.com/.well-known/oauth-authorization-server>,
  with the 401 challenge from `https://mcp.cloudflare.com/mcp`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Cloudflare's captured public metadata and need no network, account or
credential. One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
