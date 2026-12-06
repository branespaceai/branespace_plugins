# Webflow

This integration makes Webflow's hosted MCP server,
`https://mcp.webflow.com/mcp`, an OAuth Agent tool source. It declares no
connection type of its own: you connect Webflow with MCP Connections' generic
**MCP with OAuth** connection type, `ai.branespace.integration.mcp.oauth`,
which MCP Gateway serves. That type declares no secret. Webflow does not
accept public client metadata documents, so Core registers Branespace at
Webflow as a public native client, and Core keeps the tokens in its own
vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.webflow.oauth.public_metadata`.
Choose it for the registration (step 3) and again under **Sign-in
preferences** (step 4). It pins the protected resource
`https://mcp.webflow.com/mcp`, the issuer `https://mcp.webflow.com` and its
exact authorization, token and registration endpoints. It also requires the
Server URL to be exactly `https://mcp.webflow.com/mcp`: Core alone also
accepts it with a trailing slash or a longer path. It accepts Webflow's
resource metadata only from
`https://mcp.webflow.com/.well-known/oauth-protected-resource/mcp`. A
mismatch stops the setup before Core sends the registration, and the sign-in
before Webflow's page opens.
Webflow's EU server and its beta server are refused; see
[Workspaces, regions and the beta server](#workspaces-regions-and-the-beta-server).

Webflow defines the tools. They edit pages, styles and CMS content, publish
sites, run custom code on your site, manage forms, webhooks, members and
deployments. Read [Tools that change data](#tools-that-change-data) before
you sign in. Core Connection Authorization owns the client setup, the sign-in
and the tokens; MCP Gateway reads the catalog and makes each call. This plugin
holds no credential, opens no network connection, and supplies no connection,
source, gateway or permission. Activation grants nothing.

This plugin works with Webflow. It is not made or endorsed by Webflow. This is
version 0.1.0 of the plugin, and it has not been run against a live Webflow
account; its checks use Webflow's captured public metadata. It covers OAuth
sign-in only.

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
- A Webflow account in a workspace hosted outside the EU, as owner or admin of
  a test site. Webflow offers no sandbox for its MCP server, so use a site
  that holds nothing you need.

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
  ai.branespace.integration.webflow; do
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
and choose **MCP with OAuth**. Enter a name such as `Webflow`, the Server URL
`https://mcp.webflow.com/mcp` and **OAuth** authentication. Type the Server
URL exactly. The first metadata lookup contacts the entered URL. There is no
secret to enter. **Save and set up sign-in** saves the connection and its MCP
source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "Webflow" --settings-json '{"endpoint":"https://mcp.webflow.com/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "Webflow" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Register Branespace with Webflow

Webflow's metadata advertises RFC 7591 dynamic client registration for
public clients with PKCE S256, so Core registers the client from the Web
Shell. The terminal has no equivalent: `connections
oauth-client-registrations register` needs a client ID you already have.
Core checks both public metadata documents with the adapter you select
before it sends the registration.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names
   `https://mcp.webflow.com/mcp`. Choose **Read sign-in settings**. Core
   sends one unauthenticated `tools/list` request to
   `https://mcp.webflow.com/mcp`, then reads Webflow's two public metadata
   documents.
2. Webflow's metadata does not offer public client metadata documents, so
   the Shell asks how Branespace is identified. Keep **Client setup method**
   at **Register a native client** and set **Metadata adapter** to
   `ai.branespace.integration.webflow.oauth.public_metadata`. Do not choose
   `ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
   generic adapter, which accepts any server's metadata, or another vendor's
   adapter. Set **Sign-in permissions** to **Choose permissions on the
   service's sign-in page**; Webflow's metadata names no scope. Choose
   **Review client setup**.
3. **Review Branespace's client identity** shows the exact review as text.
   Choose **Cancel setup** unless it reads exactly as follows, with the port
   Core listens on in the callback:

   ```text
   Register Branespace as a public native OAuth client at https://mcp.webflow.com/oauth/register.
   Metadata adapter: ai.branespace.integration.webflow.oauth.public_metadata
   Issuer: https://mcp.webflow.com
   Resource: https://mcp.webflow.com/mcp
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
including after a restart. If Webflow refuses it, answers with a client
secret, a registration-management token or a different callback, or the
answer is lost, Core keeps no client and shows the registration as
unconfirmed, because Webflow may have registered one; account sign-in does
not start, and Core starts no new client setup for that connection. Stop
there: Core's callback cannot be changed for one provider. To start over,
delete the connection under **System > Settings > Connections** and add it
again.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.webflow.oauth.public_metadata` again; do not
choose the generic adapter or another vendor's. You may **Allow automatic
credential refresh after sign-in**; Webflow's metadata offers refresh tokens.
Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Webflow's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.webflow.com/oauth/authorize`, the token service
`https://mcp.webflow.com/oauth/token`, **Permission selection** on the
service's page and the refresh choice. Choose **Open sign-in page**.

Sign in to Webflow, choose the workspace, and choose the sites the
connection may use. Authorize only your test site. Only site owners and
admins can authorize a site; other sites appear greyed out. Webflow installs
its MCP Bridge App on each site you authorize. Webflow then returns your
browser to Core on this computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.webflow.oauth.public_metadata`.

If sign-in fails after you approve access at Webflow, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Webflow may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Webflow's response fails such a check,
every sign-in fails the same way.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Webflow tools for an Agent
under **Profiles > Tools & connections** and review its permissions. Select
only the tools you plan to use; selecting a Webflow tool allows all of its
actions.

## Workspaces, regions and the beta server

- Webflow's documentation says each authorization covers one workspace, and
  that you authorize again to use another. Whether a later sign-in in
  Branespace lets you choose another workspace was not tested.
- Workspaces hosted in the EU use `https://mcp.eu.webflow.com/mcp`, with the
  issuer `https://mcp.eu.webflow.com`. This version refuses that server:
  with this plugin's adapter, setup stops before Core registers a client.
- Webflow's beta server, `https://mcp.webflow.com/beta/mcp`, is on the same
  host as the main server, and this version refuses it. Its metadata was not
  captured. The refusal holds whatever that metadata names: the adapter
  admits only the resource `https://mcp.webflow.com/mcp`, which Core does not
  accept for the beta server's URL.
- Some capabilities, such as element snapshots and reading or changing the
  Designer's selection, page and breakpoints, need the site open in the
  Webflow Designer with the MCP Bridge App connected. Everything else works
  without the Designer.

## Tools that change data

Webflow groups many actions into one tool, and the action is an argument.
Most tools both read and write: `data_cms_tool`, for example, lists items and
also deletes fields and items. Webflow documented these tools on 5 December
2026:

- **`data_sites_tool`**: `publish_site` makes the latest changes live on the
  site's domains.
- **`data_pages_tool`**: bulk page and schema-markup updates; on Enterprise
  plans, page branches that can be published, merged into the main page or
  deleted.
- **Page building**: `data_element_tool`, `data_element_builder`,
  `data_element_settings_tool`, `data_component_tool`,
  `data_component_builder`, `data_component_props_tool`,
  `data_component_variants_tool`, `data_whtml_builder`, `data_style_tool`,
  `data_variable_tool` and `data_interactions_tool` add, change and remove
  elements, components, styles, variables and interactions.
- **`data_cms_tool`**: creates and changes collections and items, deletes
  fields and items, and publishes and unpublishes items.
- **`data_scripts_tool`**: adds, replaces and removes custom code at site
  and page level. Once published, that code runs in your visitors' browsers.
- **`data_assets_tool`**, **`asset_tool`** and **`data_fonts_tool`**: upload,
  replace and delete assets and fonts. Compression replaces image files in
  place.
- **`data_forms_tool`**: reads form submissions, which can hold your
  visitors' personal data, and updates or deletes them.
- **`data_webhook_tool`**: creates webhooks that send site events to any URL,
  and deletes them.
- **`data_members_tool`** (Enterprise): invites members, which uses a
  workspace seat, grants and revokes site access, changes roles and removes
  members. Webflow notes that bulk removal cannot be undone through the tool.
- **`data_enterprise_tool`** (Enterprise): redirects, `robots.txt`,
  well-known files and firewall (WAF) rules, which change live traffic and
  can block real visitors.
- **`data_apps_tool`** (Webflow Cloud): creates apps, deploys and redeploys,
  and deletes apps, environments and variables. Its build and runtime logs
  can contain secrets.
- **`data_campaigns_tool`** (Early Access): generates, publishes, unpublishes
  and deletes campaigns and page variations.
- `data_agent_instructions_tool`, `data_comments_tool`,
  `data_libraries_tool`, `data_localization_tool`, `data_sitemap_tool` and
  `designer_tool` also write. `ask_webflow_ai` sends your question to Webflow
  AI.

In Branespace:

- Every Webflow tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments, including the action. Read the
  action.
- Approve calls that publish, delete, run code or change access one at a
  time, with **Allow once**. The other choices approve more than the call in
  front of you:
  - **Allow all for this request** allows every Webflow tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments, which for a Webflow
    tool means any of its actions, including deletes.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the site in Webflow, or its
  activity log, before you ask for the call again.
- Webflow says it records agents' changes in the site's activity log and
  enforces your Webflow role.

## What to expect

- Tool arguments go to Webflow at `https://mcp.webflow.com/mcp`, with your
  access token. Results can reach your selected model. Webflow's results,
  including the site's own Agent Instructions, which Webflow passes to
  agents, are untrusted data.
- With the Server URL `https://mcp.webflow.com/mcp`, **Read sign-in
  settings** (step 3) and **Sign in** (step 4) each send one unauthenticated
  `tools/list` request to that URL and read
  `https://mcp.webflow.com/.well-known/oauth-protected-resource/mcp` and
  `https://mcp.webflow.com/.well-known/oauth-authorization-server`. **Register
  and use this client** sends the registration to
  `https://mcp.webflow.com/oauth/register`. Step 4 opens Webflow's pages in
  your browser, and Core sends the token requests to
  `https://mcp.webflow.com/oauth/token`.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Webflow's grant or remove the MCP Bridge App from your sites.
- Not yet verified against a live Webflow account:
  - Webflow's answer to the registration: whether it registers a public
    client without a secret, as Core requires, and accepts Core's loopback
    callback and `application_type` `native`;
  - Webflow's answer to Core's unauthenticated `tools/list` request. The
    tests use Webflow's recorded 401 challenge to an unauthenticated
    `initialize` request instead. If the answer names another metadata
    location, the adapter refuses the document read there;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, Webflow's handling of the RFC 8707 `resource`
    `https://mcp.webflow.com/mcp`, and refresh;
  - the workspace and site choices on Webflow's page, as described here;
  - MCP Gateway's compatibility with Webflow's server. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which of Webflow's tools MCP Gateway can represent. It leaves out tools
    whose argument schemas it cannot represent, and publishes none if no tool
    is representable. Webflow's tool schemas were not read; its open-source
    server repository is archived;
  - actions that ask you to confirm through an MCP form, such as campaign
    publishing, and Webflow's `get_more_tools`, which requests further
    tools; how either behaves through MCP Gateway 0.1.8 is unknown.

  Only Webflow's public metadata and documentation were read. The tests use
  the captured documents and recorded challenge, and Core's discovery,
  metadata, client-setup and registration code.

## Sources

- Webflow developer documentation, read on 5 December 2026:
  [Webflow MCP server](https://developers.webflow.com/mcp/reference/overview)
  (capabilities and limitations),
  [Getting started](https://developers.webflow.com/mcp/reference/getting-started)
  (the server URL and the EU server),
  [How it works](https://developers.webflow.com/mcp/reference/how-it-works)
  (OAuth, the MCP Bridge App, Agent Instructions, the activity log),
  [FAQs](https://developers.webflow.com/mcp/faqs) (one workspace per
  authorization, owners and admins),
  [Beta server](https://developers.webflow.com/mcp/installing/beta), and the
  tool references for
  [data tools](https://developers.webflow.com/mcp/tools/data-tools),
  [Designer tools](https://developers.webflow.com/mcp/tools/designer-tools)
  and [utility tools](https://developers.webflow.com/mcp/tools/utility-tools).
- Webflow's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.webflow.com/.well-known/oauth-protected-resource/mcp> and
  <https://mcp.webflow.com/.well-known/oauth-authorization-server>, with the
  401 challenge from `https://mcp.webflow.com/mcp`, and the EU server's two
  documents at the same paths on `mcp.eu.webflow.com`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Webflow's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
