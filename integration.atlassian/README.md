# Atlassian (Jira and Confluence)

This R&D integration adds an Atlassian-only sign-in check for Atlassian's
official remote MCP server, the Atlassian Rovo MCP Server at
`https://mcp.atlassian.com/v2/mcp`, used as an OAuth Agent tool source for
Jira, Confluence and the other Atlassian Cloud apps it serves. It declares no
connection type of its own. You connect through the generic **MCP with
OAuth** connection type, `ai.branespace.integration.mcp.oauth`, which MCP
Connections (`ai.branespace.integration.mcp`) owns; its only setting is the
server `endpoint`, and it has no secret. Core registers Branespace with
Atlassian as a public native client, so there is no client secret to enter or
store.

The plugin's activated runtime publishes one pure public-metadata adapter for
that type, `ai.branespace.integration.atlassian.oauth.public_metadata`. When
you choose it at sign-in, it admits only Atlassian's v2 MCP resource,
`https://mcp.atlassian.com/v2/mcp`, read from that server's own metadata
document for exactly that endpoint, and the one authorization server that
document names, `https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3`,
with its exact authorization, token and registration endpoints. For any other
server, sign-in then stops before an authorization page opens or a token is
requested. It pins no customer site such as `example.atlassian.net`.

Two limits matter:

- **Core offers a second adapter.** MCP Connections' generic adapter,
  `ai.branespace.integration.mcp.oauth.public_metadata`, is offered for the
  same connection type and does not pin Atlassian. Choose Atlassian's adapter
  at sign-in (step 5).
- **No adapter checks client registration.** Core's client setup reads the
  entered server's metadata and registers a client before sign-in, without
  calling any adapter. This Core gap has been reported. Confirm the
  registration address in the setup review before you continue (step 4).

Atlassian defines the tools. Core Connection Authorization owns the client
registration, the sign-in and the tokens; MCP Gateway reads the catalog and
makes each call. This plugin holds no credential, opens no network
connection, and supplies no default connection, source, gateway or
permission. Activation grants nothing.

This plugin is independent: Atlassian did not make, endorse or review it. It
has not been run against a live Atlassian account.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client
  onboarding, which registers a native public client with PKCE from the Web
  Shell.
- `ai.branespace.core.connections` (Core Connection Authorization).
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.7, the version rehearsed
  here. It serves the generic MCP with OAuth connection type.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections) 0.1.0, which declares the
  MCP with OAuth connection type.
- An Atlassian Cloud site with Jira, Confluence or Compass, and an Atlassian
  account that can use it. This plugin reaches only Atlassian's cloud server,
  so it cannot reach Jira or Confluence Data Center. See
  [Products and plans](#products-and-plans).

The plugin is not yet published to a Registry, and the native app installs
only its bundled starter plugins, so install it for development with
`branespace plugins` and explicit `--plugin-source-root` folders, as below.
The commands use a POSIX-style shell such as bash or zsh; adapt the variable
syntax for other shells.

## 1. Check your Atlassian organization's settings

These are Atlassian Administration settings; an organization admin changes
them under **Atlassian Administration > Connectors > Atlassian MCP server**,
after selecting the organization if there are several.

- **Allowed domains.** Atlassian allows its supported domains by default, and
  that list includes `127.0.0.1` and `localhost` for plain `http://`. Core's
  fixed callback, `http://127.0.0.1:8765/api/v1/oauth/callback` with your Core
  port, is therefore allowed unless an admin deselected **Allow Atlassian
  supported domains**. In that case the admin must **Add domain**
  `http://127.0.0.1:*/**`, Atlassian's own pattern for any port and path, or
  the exact callback. Atlassian accepts `http://` only for `localhost` and
  `127.0.0.1`. When a callback is not allowed, Atlassian's consent page says
  the organization admin must authorize access from that redirect URL. These
  rules apply only to OAuth connections.
- **IP allowlists.** If your organization uses them, Atlassian applies them to
  MCP requests too, so this computer's network address must be allowed.
- **Delete and admin tools.** Atlassian keeps the Jira delete tools
  (`delete_jira`) and Jira admin tools (`manage_jira`) disabled until an
  organization admin enables them.
- **API tokens.** Atlassian's API-token sign-in for the MCP server is a
  separate admin option. This plugin does not use it.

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
  ai.branespace.integration.atlassian; do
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

## 3. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Atlassian`, the Server
URL `https://mcp.atlassian.com/v2/mcp` and **OAuth** authentication. There is
no secret to enter. **Save and set up sign-in** saves the connection and its
MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Atlassian --settings-json '{"endpoint":"https://mcp.atlassian.com/v2/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Atlassian --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

Use exactly `https://mcp.atlassian.com/v2/mcp`. With Atlassian's adapter,
sign-in stops for any other URL:

- With a trailing slash, as one of Atlassian's own client examples shows.
- Atlassian's v1 server, `https://mcp.atlassian.com/v1/mcp` or `/v1/sse`. It
  publishes no RFC 9728 protected-resource document, so Core cannot discover
  its sign-in. Atlassian says v1 usage starts to use v2 tools on 1 March 2027.
- The flat-list form `https://mcp.atlassian.com/v2/mcp?tools=all`, which
  Atlassian offers to gateways: Core accepts no query string in an OAuth
  server URL.

Client setup in step 4 does not check the URL, so it can still contact
another server first.

## 4. Register the Atlassian client

Atlassian's metadata advertises dynamic client registration for public
clients with PKCE `S256`, so Core registers Branespace as a public native
client from the Web Shell. Nothing is copied from Atlassian and nothing is stored as a secret.
The terminal has no equivalent for this step.

1. In **Sign-in and tools**, choose **Sign in**, tick **Customize the client
   or limit account permissions**, then choose **Read sign-in settings**.
2. Under **Client identity**, choose **Register a native client**. For
   sign-in permissions, choose **Request specific permissions** and keep the
   field as filled in: the 40 permissions Atlassian's metadata advertises.
   Choose **Review client setup**.
3. Review Branespace's client identity. It shows the registration endpoint,
   the issuer and resource, the callback
   `http://127.0.0.1:8765/api/v1/oauth/callback` (with your Core port), a
   native public client without a secret, PKCE `S256` and the requested
   permissions. Choose **Register and use this client** only if the review
   names registration at
   `https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3/dcr/register`,
   the issuer `https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3`
   and the resource `https://mcp.atlassian.com/v2/mcp`. Otherwise choose
   **Cancel setup**: no adapter checks this step, and the request would go to
   whatever registration endpoint the entered server advertises.

Core sends one registration request and never repeats it automatically. If
its response is lost, the Shell says the result is uncertain. The callback
host and path are fixed; Atlassian's default domain list allows them (step
1).

Why keep all 40 permissions: at sign-in, Core asks for every permission
Atlassian's metadata advertises, whatever shorter list you enter here. A
shorter list therefore does not narrow the sign-in request, and it could
leave the registered client and the sign-in request disagreeing. The 40
permissions span every Atlassian app, including Jira delete and admin
permissions whose tools Atlassian keeps disabled until an admin enables them.
**Choose permissions on the service's sign-in page** instead sends no
permission names at all. Neither choice has been tried with Atlassian; see
[Not yet verified](#not-yet-verified).

Without the tick, the Shell uses Branespace's public client metadata document
instead, because Atlassian also advertises that method: Core fetches it from
`https://branespace.ai/oauth/client-metadata.json` and asks for no named
permissions. That path needs the document to be published at that address,
names only Core ports 8765 and 8774, and has not been tried with Atlassian.

## 5. Sign in

After registration, **Sign-in preferences** asks which metadata adapter reads
the sign-in settings. Choose
`ai.branespace.integration.atlassian.oauth.public_metadata`, not
`ai.branespace.integration.mcp.oauth.public_metadata`: the generic adapter
accepts any server's metadata. If you come back later, choose **Continue to
sign-in** first. Decide whether to **Allow automatic credential refresh after
sign-in**, then choose **Review connection**. Review the metadata lookup,
then the sign-in: Atlassian's authorization page,
`https://auth.atlassian.com/authorize`, the loopback callback, the
permissions and the optional background refresh. Choose **Open sign-in page**
and approve access on Atlassian's consent page. The terminal alternative,
once step 4 is done, is
`connections oauth connect --source SOURCE_ID --allow-refresh`, with the same
home and roots, while Core is running. It lists both adapters and asks for
one `SELECT` phrase; type the one for Atlassian's adapter.

## 6. Choose tools

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Atlassian tools for an Agent
under **Profiles > Tools & connections** and review its permissions. Select
only the tools you need.

## What to expect

- Branespace treats Atlassian's tools as unclassified external effects, and
  each call needs your approval. Approve calls one at a time with **Allow
  once**, which covers only the exact arguments shown. The other choices let
  later calls run with arguments you have not seen, including changes:
  **Allow all for this request** covers every selected tool on this
  connection, with any arguments, until the prompt finishes, and **Always
  allow for this conversation** and **Remember for this Profile** cover any
  future arguments to that tool. Uncertain outcomes are never retried.
- Atlassian lists its primary tools directly, plus `discover`, which finds
  Atlassian's other tools, and `executeRead`, `executeWrite` and
  `executeDestructive`, which run them. The tool an `execute` call runs is
  named in its arguments, so read the arguments in each review. Any approval
  that covers future arguments to an `execute` tool covers every tool it can
  reach.
- Atlassian's tools read, create and change Jira and Confluence content as
  the signed-in user, with that user's permissions, and can delete Jira
  content when an admin has enabled those tools. Changes are real, and
  Branespace cannot undo them.
- Tool arguments go to Atlassian. Results can reach your selected model.
- What leaves this computer, and where it goes:
  - Client setup sends an unauthenticated probe to the entered endpoint and
    reads that server's public sign-in metadata, from
    `https://mcp.atlassian.com` and `https://auth.atlassian.com` for
    Atlassian's URL. It then sends one registration request to the
    registration endpoint that server advertises,
    `https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3/dcr/register`
    for Atlassian, as the review shows. The request carries public client
    details only: the name Branespace, the native application type, the
    loopback callback and its port, the requested grants and the permission
    names.
  - Without the step 4 tick, client setup instead fetches Branespace's
    public client document from
    `https://branespace.ai/oauth/client-metadata.json`.
  - Sign-in reads Atlassian's public metadata again, opens Atlassian's
    authorization page in your browser, and exchanges the returned code at
    `https://auth.atlassian.com/oauth/token`. Core keeps the tokens in its
    local vault.
  - If you allow automatic credential refresh, Core sends the refresh token
    to `https://auth.atlassian.com/oauth/token` to renew access.
  - Discovering tools sends a `tools/list` request with the access token to
    `https://mcp.atlassian.com/v2/mcp`, under the catalog access you allowed
    and without a per-call approval.
  - Each approved tool call sends the tool name, its arguments and the access
    token to `https://mcp.atlassian.com/v2/mcp`.
  - The plugin itself sends nothing.
- Atlassian says some tools consume Rovo credits from your Atlassian
  subscription, including its search and Teamwork Graph context tools.

## Products and plans

- Atlassian names the prerequisite as an Atlassian Cloud site with Jira,
  Compass and/or Confluence.
- Atlassian's tools cover Jira, Jira Service Management, Confluence,
  Bitbucket Cloud, Loom, Goals, Projects, Teams and Atlassian's Teamwork
  Graph and search. Which tools a session gets depends on the granted
  permissions, the tool groups an admin enabled and the apps the user can
  reach. Bitbucket and Loom tools need those workspaces linked to the
  Atlassian organization or site.
- Atlassian's MCP documentation names no plan or edition requirement for
  Jira or Confluence. Its Rovo usage page says Rovo credits are included in
  all paid Jira, Confluence, Service Collection and Teamwork Collection cloud
  subscriptions, with allowances that differ for Standard, Premium and
  Enterprise. Whether a Free plan site can use the server is not documented.
- Jira and Confluence Data Center are self-hosted and not served by
  `mcp.atlassian.com`.

## Rehearsed without an account

On 29 November 2026, in a disposable home with no account and no sign-in,
Core's own CLI and runtime loader showed:

- The install loop in step 2 installs, enables and activates all five
  plugins in that order.
- The terminal commands in step 3 create an MCP with OAuth connection for
  `https://mcp.atlassian.com/v2/mcp` and an OAuth source on it.
- Core mounts two metadata adapters for that connection type, Atlassian's and
  MCP Connections' generic one, and both pass Core's current-adapter check.
  Both admit Atlassian's real v2 document; only Atlassian's refuses it once
  its authorization server is changed to a look-alike.
- `agent-tools remote-clients list` offers that source the MCP Gateway
  client.
- Atlassian's public metadata, fetched again over HTTP/1.1 with Core's
  request headers, and its answer to Core's unauthenticated probe pass Core's
  response parser, which refuses repeated headers. The metadata bodies were
  byte-identical to the captured fixtures.

## Not yet verified

Nothing has been tried with a running Core, the Web Shell, a sign-in or an
Atlassian account:

- Whether Atlassian's registration endpoint accepts Core's request: the
  native application type, the loopback `http://` callback, no client
  authentication and the 40 permission names.
- Whether Atlassian's registration response meets Core's rules: no
  `client_secret` or `registration_access_token`; no changed callback,
  application type, grant, response type or authentication method; and no
  permission beyond those requested. With **Choose permissions on the
  service's sign-in page** Core requests none, so a response that names any
  permission makes Core refuse it after Atlassian has registered the client.
  The setup then stays uncertain, is not retried, and Core starts no new
  client setup for that connection. To start over, delete the connection
  under **System > Settings > Connections** and add it again.
- Whether Atlassian accepts a sign-in request for all 40 permissions,
  including those for apps the site does not have and for tool groups an
  admin has not enabled, and the RFC 8707 `resource` parameter.
- Atlassian's access-token lifetime. Core requires `expires_in` between 1 and
  86400 seconds in every token response; Atlassian does not document it for
  the MCP server. If it is missing or longer, sign-in cannot complete.
- Whether Atlassian's authorization server identifier is the same
  everywhere. It was fetched from Europe on 27 and 29 November 2026. If
  Atlassian changes it, Atlassian's adapter refuses sign-in until a new
  plugin version pins the new one.
- Whether Atlassian's default `127.0.0.1` entry covers every port and path,
  as its own `http://127.0.0.1:*/**` pattern does.
- MCP compatibility. MCP Gateway speaks only MCP 2026-07-28 and sends no
  initialization request; Atlassian's documentation names no protocol
  version. The gateway also leaves out tools whose arguments it cannot
  represent, so some Atlassian tools may be missing.
- Repeated header lines in Atlassian's registration, token and MCP
  responses, which Core and MCP Gateway refuse. Only the public metadata and
  the unauthenticated probe were checked.
- The public client metadata document path.

## Sources

- Atlassian,
  [Get started with the Atlassian MCP server](https://support.atlassian.com/atlassian-ai-gateway/docs/get-started-with-the-atlassian-remote-mcp-server/),
  read on 29 November 2026: the server URL `https://mcp.atlassian.com/v2/mcp`,
  the `?tools=all` variant for gateways, and v1 usage starting to use v2
  tools on 1 March 2027.
- Atlassian, [Set up clients](https://support.atlassian.com/atlassian-ai-gateway/docs/set-up-clients/),
  read on 29 November 2026: the prerequisite cloud site.
- Atlassian Developer,
  [Getting started with the Atlassian Rovo MCP Server](https://developer.atlassian.com/cloud/rovo-mcp/guides/getting-started/),
  last updated 2 September 2026: OAuth 2.1 as the recommended method, API
  tokens as an admin option, and Rovo credit use.
- Atlassian Developer,
  [Supported tools](https://developer.atlassian.com/cloud/rovo-mcp/guides/supported-tools/),
  last updated 23 November 2026: primary tools, `discover` and the `execute`
  tools, tool groups and their scopes, and the delete and admin groups being
  disabled by default.
- Atlassian,
  [Control Atlassian MCP server settings](https://support.atlassian.com/security-and-access-policies/docs/control-atlassian-mcp-server-settings/)
  and
  [Available Atlassian MCP server domains](https://support.atlassian.com/security-and-access-policies/docs/available-atlassian-mcp-server-domains/),
  read on 29 November 2026: the admin path, the default domain list with
  `127.0.0.1` and `localhost`, `http://` only for those hosts, the pattern
  syntax, IP allowlists and the API-token option.
- Atlassian,
  [Fix OAuth consent block for Atlassian Rovo MCP server](https://support.atlassian.com/rovo/kb/fix-oauth-consent-block-for-atlassian-rovo-mcp-server-in-atlassian-cloud/),
  updated 17 June 2026: the message shown when a callback is not allowed.
- Atlassian, [Rovo usage limits](https://support.atlassian.com/rovo/docs/rovo-usage-limits/),
  read on 29 November 2026: Rovo credits included in paid cloud
  subscriptions, with Standard, Premium and Enterprise allowances.
- Atlassian's public metadata, captured without credentials on 27 November
  2026 and kept byte for byte in `test_metadata.py`, then fetched again on
  29 November 2026:
  [protected resource](https://mcp.atlassian.com/.well-known/oauth-protected-resource/v2/mcp)
  and
  [authorization server](https://auth.atlassian.com/.well-known/oauth-authorization-server/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3).
  They name the resource, its one issuer, the authorization, token and
  registration endpoints, PKCE `S256`, public clients (`none`), client
  metadata document support and 40 scopes.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Atlassian's captured public metadata and need no network, account or
credential. One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
They are R&D evidence, not release qualification.
