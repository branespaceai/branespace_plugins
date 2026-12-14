# Vercel

This integration makes Vercel's official remote MCP server an OAuth Agent tool
source. It declares no connection type of its own: you connect Vercel with MCP
Connections' generic **MCP with OAuth** connection type,
`ai.branespace.integration.mcp.oauth`, which MCP Gateway serves. That type
declares no secret. Vercel's sign-in metadata accepts Branespace's public
client metadata document, so no client is registered at Vercel, and Core
keeps the tokens in its own vault.

Enter the Server URL as `https://mcp.vercel.com/`, with the trailing slash.
Vercel's documentation shows `https://mcp.vercel.com`, but its metadata names
`https://mcp.vercel.com/` as the protected resource, and Core refuses a
Server URL that does not match it.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.vercel.oauth.public_metadata`.
Choose it under **Sign-in preferences** (step 4). It pins the protected
resource `https://mcp.vercel.com/`, the issuer `https://vercel.com`, the
authorization endpoint `https://vercel.com/oauth/authorize`, and the token
and advertised registration endpoints on `https://api.vercel.com`. It also
requires the Server URL to be exactly `https://mcp.vercel.com/`: because
the resource ends in a slash, Core alone accepts any path on
`mcp.vercel.com` as a Server URL. It accepts Vercel's resource metadata only
from `https://mcp.vercel.com/.well-known/oauth-protected-resource`. A
mismatch stops sign-in before Vercel's page opens.

Vercel defines the tools, and many of them deploy, change or delete data,
buy domains or spend credits. Read
[Tools that deploy, change data or spend money](#tools-that-deploy-change-data-or-spend-money)
before you sign in. Core Connection Authorization owns the client setup, the
sign-in and the tokens; MCP Gateway reads the catalog and makes each call.
This plugin holds no credential, opens no network connection, and supplies no
connection, source, gateway or permission. Activation grants nothing.

This plugin works with Vercel. It is not made or endorsed by Vercel. This is
version 0.1.0 of the plugin, and it has not been run against a live Vercel
account; its checks use Vercel's captured public metadata. It covers OAuth
sign-in only; Vercel's enterprise managed authentication is not used.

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
- A Vercel account. Vercel says a connection gets the same access as your
  Vercel user account, limited to the teams you grant and your role in them.
  For a first test, grant a team with nothing in production, such as a
  personal Hobby team.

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
  ai.branespace.integration.vercel; do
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
and choose **MCP with OAuth**. Enter a name such as `Vercel`, the Server URL
`https://mcp.vercel.com/` with its trailing slash, and **OAuth**
authentication. Without the slash, Core stops at the first metadata lookup
because the URL does not match Vercel's resource. The first metadata lookup
contacts the entered URL. There is no secret to enter. **Save and set up
sign-in** saves the connection and its MCP source, and then opens **Sign-in
and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Vercel --settings-json '{"endpoint":"https://mcp.vercel.com/"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Vercel --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Set up Branespace's client

Vercel accepts MCP clients that identify with a client metadata document, or
that Vercel has reviewed and approved. Branespace uses its public document at
`https://branespace.ai/oauth/client-metadata.json`, and nothing is registered
at Vercel. Do this in the Web Shell.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names `https://mcp.vercel.com/`.
   Leave **Customize the client or limit account permissions** unticked and
   choose **Read sign-in settings**. Core sends one unauthenticated
   `tools/list` request to `https://mcp.vercel.com/`, then reads Vercel's two
   public metadata documents. No adapter is chosen in this step; Core's own
   checks apply.
2. The Shell selects Branespace's public client and leaves permissions to
   Vercel's consent page. Choose **Cancel setup** unless **Review
   Branespace's client identity** says that Core reads and validates
   Branespace's public client metadata at
   `https://branespace.ai/oauth/client-metadata.json` and sends no client
   registration POST, and unless, under **Client identity**, it shows
   **Sign-in service** `https://vercel.com`, **MCP server**
   `https://mcp.vercel.com/` and **Account permissions** **Choose at
   sign-in**. If all of it matches, choose **Save and use this client**. Core
   then reads Branespace's document and checks that it names Core's callback.

Do not tick **Customize the client or limit account permissions** to choose
**Register a native client**: Vercel accepts dynamic registration only from
clients it has reviewed, and Branespace is not known to be one. Core would
send the registration once and never repeat it.

The callback is Core's fixed loopback address, with the port Core listens on:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

Branespace's published document names ports 8765 and 8774. Core accepts it
for another loopback port too; whether Vercel does was not checked.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.vercel.oauth.public_metadata`. Core also offers
`ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
generic adapter, which accepts any server's metadata and does not pin
Vercel, and the adapters of any other vendor plugins you have installed. Do
not choose those. Leave **Allow automatic credential refresh after sign-in**
unticked, and sign in again when the access token expires. Vercel's
metadata offers refresh tokens and lists `offline_access`, the OpenID
Connect scope that asks for one. Core requests `offline_access` only in a
sign-in that names scopes, and only when refresh is allowed. With the setup
in step 3, the first sign-in names no scope at all, so whether Vercel
issues a refresh token is unverified. Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Vercel's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://vercel.com/oauth/authorize`, the token service
`https://api.vercel.com/login/oauth/token`, **Permission selection** on the
service's page and the refresh choice. Choose **Open sign-in page**. Sign in
to Vercel with the account you mean to use, and grant access only to the
team you are testing with. Vercel then returns your browser to Core on this
computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID`,
without `--allow-refresh`, with the same home and roots, while Core is
running and after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.vercel.oauth.public_metadata`.

If sign-in fails after you approve access at Vercel, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Vercel may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Vercel's response fails such a check,
every sign-in fails the same way.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. If discovery fails with
`catalog_limit_exceeded`, Vercel listed more than 128 tools; see
[What to expect](#what-to-expect). Otherwise select Vercel tools for an Agent
under **Profiles > Tools & connections** and review its permissions. For the
manual test, select only read tools such as `list_teams`, `list_projects`,
`get_project`, `list_deployments` and `get_deployment`.

## Tools that deploy, change data or spend money

Vercel's tool reference documents more than 250 tools in 29 categories. These
act on the teams you granted, as you:

- **Purchases and credits**: `buy_domain` registers a domain at the price
  quoted by `get_purchase_quote`. The AI Gateway tools
  `generate_ai_gateway_text`, `generate_ai_gateway_image`,
  `generate_ai_gateway_decision` and `generate_ai_gateway_extraction` run a
  model billed to the team's AI Gateway credits; Vercel says a call is billed
  in full, a fallback rerun is billed too, and a call should not be retried
  unchanged.
- **Deployments and production traffic**: `create_deployment`,
  `deploy_to_vercel`, `cancel_deployment`, `request_promote`,
  `request_rollback`, `assign_alias`, `start_rolling_release`,
  `approve_rolling_release_stage` and `update_rolling_release_config`.
- **Projects and protection**: `create_project`, `create_git_project`,
  `update_project`, `pause_project`, `unpause_project`,
  `accept_project_transfer_request`,
  `update_project_deployment_protection`,
  `update_project_protection_bypass` and `patch_url_protection_bypass`.
- **Environment variables, keys and tokens**: `create_project_env`,
  `edit_project_env`, `create_sdk_key`, `create_edge_config_token`,
  `create_trace_session`, and the key management tools that create,
  activate or revoke signing keys and issuers.
- **Domains, DNS, firewall and routing**: `create_or_transfer_domain`,
  `add_project_domain`, `create_record`, `update_record`,
  `replace_domain_dns_records`, `put_firewall_config`,
  `update_firewall_config`, `update_attack_challenge_mode`, `add_route`,
  `edit_route`, `update_route_versions` and `update_bulk_redirect_version`.
- **Data and caches**: `delete_drive` permanently deletes a drive and its
  data; `invalidate_by_tags` and `invalidate_by_src_images` invalidate
  caches; the feature flag and Edge Config tools create and update flags,
  segments, configs and items.
- **Sandboxes and other effects**: the sandbox tools create sandboxes, run
  commands and write files (`run_session_command`, `write_session_files`,
  `upload_file`); `create_drain` and `update_drain` send logs elsewhere;
  `retry_vercel_ci_invocation`, `rerequest_check` and `update_connector`
  change CI and integrations; `submit_feedback` sends text to Vercel.

In Branespace:

- Every Vercel tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments.
- Approve calls that deploy, write, delete or spend one at a time, with
  **Allow once**, after reading the arguments. The other choices approve more
  than the call in front of you:
  - **Allow all for this request** allows every Vercel tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Vercel also advises inspecting the
  resource after an uncertain write before retrying.

## What to expect

- Tool arguments go to Vercel at `https://mcp.vercel.com/`, with your access
  token. Results can reach your selected model. Vercel's results are
  untrusted data; deployment logs and fetched pages can carry instructions
  aimed at an AI, which Vercel warns about.
- With the Server URL `https://mcp.vercel.com/`, **Read sign-in settings**
  (step 3) and **Sign in** (step 4) each send one unauthenticated
  `tools/list` request to that URL and read
  `https://mcp.vercel.com/.well-known/oauth-protected-resource` and
  `https://vercel.com/.well-known/oauth-authorization-server`. **Save and use
  this client** reads Branespace's document from `branespace.ai`. Step 4 opens
  Vercel's pages in your browser, and Core sends the token requests to
  `https://api.vercel.com/login/oauth/token`. Vercel reads Branespace's
  document from `branespace.ai` to identify the client.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Vercel's grant.
- Not yet verified against a live Vercel account:
  - Vercel's acceptance of Branespace's client metadata document, its
    loopback callbacks and `application_type` `native`;
  - Vercel's answer to Core's unauthenticated `tools/list` request, which
    was not sent; the tests model it. If the answer names another metadata
    location, the adapter refuses the document read there;
  - the authorization response: Vercel's metadata lists only the
    `web_message.opener` response mode, and Core expects the code in the
    query of its loopback callback;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, the returned scope, and Vercel's handling of the
    RFC 8707 `resource` `https://mcp.vercel.com/`;
  - whether Vercel issues a refresh token to a sign-in that requests no
    `offline_access`, as the first sign-in in this README's setup does;
  - MCP Gateway's compatibility with Vercel's server. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request; Vercel's
    page cites the 2025-06-18 specification;
  - how many tools Vercel lists for a Branespace connection. If one listing
    holds more than 128 tools, MCP Gateway 0.1.8 publishes none and reports
    `catalog_limit_exceeded`. Vercel says some connections expose a smaller
    workflow tool list;
  - which tools MCP Gateway can represent. It leaves out tools whose
    argument schemas it cannot represent. Vercel's reference shows many
    `number` parameters, which it cannot represent, and free-form `object`
    parameters, which it narrows to no keys or leaves out.

  Only Vercel's public metadata and documentation were read. The tests use
  the captured documents, Core's discovery, metadata and client-setup code,
  and model Vercel's probe answers.

## Sources

- Vercel, [Use Vercel](https://vercel.com/docs/agent-resources/vercel-mcp)
  (Vercel MCP), read on 5 December 2026 (page dated 15 September 2026): the
  server URL, client metadata documents and reviewed clients, supported
  clients, enterprise managed authentication and security practices.
- Vercel, [Tools](https://vercel.com/docs/agent-resources/vercel-mcp/tools)
  and its 29 category pages, read on 5 December 2026: tool availability,
  uncertain writes, purchases, AI Gateway billing and each tool listed above.
- Vercel's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.vercel.com/.well-known/oauth-protected-resource> and
  <https://vercel.com/.well-known/oauth-authorization-server>.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Vercel's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
