# Sentry

This integration makes Sentry's official remote MCP server,
`https://mcp.sentry.dev/mcp`, an OAuth Agent tool source. It declares no
connection type of its own: you connect Sentry with MCP Connections' generic
**MCP with OAuth** connection type, `ai.branespace.integration.mcp.oauth`,
which MCP Gateway serves. That type declares no secret. Sentry's sign-in
metadata accepts Branespace's public client metadata document, so no client
is registered at Sentry, and Core keeps the tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.sentry.oauth.public_metadata`.
Choose it under **Sign-in preferences** (step 4). It pins the protected
resource `https://mcp.sentry.dev/mcp`, the issuer `https://mcp.sentry.dev`
and its exact authorization, token and advertised registration endpoints. It
also requires the Server URL to be exactly `https://mcp.sentry.dev/mcp`: Core
alone also accepts it with a trailing slash or a longer path. It accepts
Sentry's resource metadata only from
`https://mcp.sentry.dev/.well-known/oauth-protected-resource/mcp`. A mismatch
stops sign-in before Sentry's page opens. It refuses Sentry's
organization- and project-scoped server URLs; see
[Scoped server URLs](#scoped-server-urls).

Sentry defines the tools, and some of them change your Sentry data. Read
[Tools that change data](#tools-that-change-data) before you sign in. Core
Connection Authorization owns the client setup, the sign-in and the tokens;
MCP Gateway reads the catalog and makes each call. This plugin holds no
credential, opens no network connection, and supplies no connection, source,
gateway or permission. Activation grants nothing.

This plugin works with Sentry. It is not made or endorsed by Sentry. This is
version 0.1.0 of the plugin, and it has not been run against a live Sentry
account; its checks use Sentry's captured public metadata. It covers OAuth
sign-in to Sentry's hosted server only: not self-hosted Sentry, Sentry's local
`sentry mcp` server, or Sentry API tokens.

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
- A Sentry account on sentry.io in an organization you may connect.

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
  ai.branespace.integration.sentry; do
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
and choose **MCP with OAuth**. Enter a name such as `Sentry`, the Server URL
`https://mcp.sentry.dev/mcp` and **OAuth** authentication. Type the Server
URL exactly, with no organization or project path and no query such as
`?experimental=1`: Core accepts no query in an OAuth Server URL, and this
adapter refuses the scoped paths. The first metadata lookup contacts the
entered URL. There is no secret to enter. **Save and set up sign-in** saves
the connection and its MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Sentry --settings-json '{"endpoint":"https://mcp.sentry.dev/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Sentry --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Set up Branespace's client

Sentry's metadata says it accepts client metadata documents, so Branespace
identifies itself with its public document at
`https://branespace.ai/oauth/client-metadata.json` and nothing is registered
at Sentry. Do this in the Web Shell.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names `https://mcp.sentry.dev/mcp`.
   Leave **Customize the client or limit account permissions** unticked and
   choose **Read sign-in settings**. Core sends one unauthenticated
   `tools/list` request to `https://mcp.sentry.dev/mcp`, then reads Sentry's
   two public metadata documents. No adapter is chosen in this step; Core's
   own checks apply.
2. The Shell selects Branespace's public client and leaves permissions to
   Sentry's approval page. Choose **Cancel setup** unless **Review
   Branespace's client identity** says that Core reads and validates
   Branespace's public client metadata at
   `https://branespace.ai/oauth/client-metadata.json` and sends no client
   registration POST, and unless, under **Client identity**, it shows
   **Sign-in service** `https://mcp.sentry.dev`, **MCP server**
   `https://mcp.sentry.dev/mcp` and **Account permissions** **Choose at
   sign-in**. If all of it matches, choose **Save and use this client**. Core
   then reads Branespace's document and checks that it names Core's callback.

The callback is Core's fixed loopback address, with the port Core listens on:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

Branespace's published document names ports 8765 and 8774. Core accepts it
for another loopback port too; whether Sentry does was not checked.

You do not need the other client setup methods for Sentry. If you tick
**Customize the client or limit account permissions**, keep **Public client
metadata (recommended)** and **Choose permissions on the service's sign-in
page**. Requesting specific permissions would name every scope Sentry's
metadata lists, four of them write scopes, as a fixed limit.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.sentry.oauth.public_metadata`. Core also offers
`ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
generic adapter, which accepts any server's metadata and does not pin
Sentry, and the adapters of any other vendor plugins you have installed. Do
not choose those. Leave **Allow automatic credential refresh after sign-in**
unticked, although Sentry's metadata offers refresh tokens; see
[Token lifetime](#token-lifetime). Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Sentry's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.sentry.dev/oauth/authorize`, the token service
`https://mcp.sentry.dev/oauth/token`, **Permission selection** on the
service's page and the refresh choice. Choose **Open sign-in page**.

Sentry shows its own approval page for the MCP server, then Sentry's sign-in
on sentry.io. On the approval page you choose which skills to grant. For the
first test, keep only the default skills, **Inspect Issues & Events** and
**Seer**, and leave **Triage Issues**, **Manage Projects & Teams** and
**Approve Snapshots** off. Sentry then returns your browser to Core on this
computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID`,
without `--allow-refresh`, with the same home and roots, while Core is
running and after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.sentry.oauth.public_metadata`.

If sign-in fails after you approve access at Sentry, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Sentry may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Sentry's response fails such a check,
every sign-in fails the same way.

### Token lifetime

This was read from the source code of Sentry's MCP server, of Sentry and of
Cloudflare's `workers-oauth-provider` library, which Sentry's server uses;
the library's current code was read, not the version and patch Sentry
deploys. It was not verified against a live Sentry account.

- The access token from sign-in should last one hour. Sentry's server sets
  no access-token lifetime, and its token callback acts only on refresh, so
  the library's default of 3600 seconds applies, within Core's limit of
  86400 seconds.
- A refreshed token would not. Sentry's server gives it the remaining life
  of the Sentry token behind your grant, and Sentry issues that token for 30
  days. Until its last day, a refresh would therefore answer with an
  `expires_in` above 86400 seconds, which Core refuses; Core would then
  record the refresh's outcome as unknown.

So leave automatic refresh off, and sign in again (step 4) when the access
token expires, about an hour after each sign-in.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Sentry tools for an Agent
under **Profiles > Tools & connections** and review its permissions. Select
only the tools you plan to use, and leave `submit_feedback_to_sentry_team`
out unless you mean to send feedback to Sentry.

## Scoped server URLs

Sentry recommends scoping a connection to one organization,
`https://mcp.sentry.dev/mcp/{organizationSlug}`, or one project,
`https://mcp.sentry.dev/mcp/{organizationSlug}/{projectSlug}`. Each scoped URL
is its own protected resource in Sentry's metadata, and this version of the
adapter admits only the unscoped `https://mcp.sentry.dev/mcp`. With a scoped
Server URL, sign-in stops at the adapter's check. The unscoped server reaches
every organization your Sentry account and the granted skills allow.

## Tools that change data

Sentry groups its tools into skills, which you grant on Sentry's approval
page. Sentry's published tool definitions list these tools that change data
or send it somewhere:

- **Triage Issues**: `update_issue` resolves, ignores, reopens or assigns an
  issue or changes its priority; `add_issue_note`, `link_issue` and
  `unlink_issue` add notes and external issue links.
- **Manage Projects & Teams**: `create_project`, `update_project`,
  `create_team`, `add_team_to_project`, `remove_team_from_project`,
  `create_dsn` and `update_dsn` (client keys); `create_alert_rule`,
  `update_alert_rule`, `delete_alert_rule`, `create_metric_monitor`,
  `update_metric_monitor`, `delete_metric_monitor`, `create_monitor`,
  `delete_monitor_environment`, `create_uptime_monitor`,
  `update_uptime_monitor` and `delete_uptime_monitor`.
- **Approve Snapshots**: `approve_snapshot` approves visual changes so a
  status check passes.
- **Seer**: `analyze_issue_with_seer` starts a Seer root-cause analysis in
  Sentry when none exists. Whether that counts against your Sentry plan was
  not checked.
- Every skill: `submit_feedback_to_sentry_team` sends text to the Sentry MCP
  maintainers, outside your organization, and `onboarding_status_update`
  reports progress to Sentry's onboarding.

In Branespace:

- Every Sentry tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments.
- Approve calls that change data one at a time, with **Allow once**, after
  reading the arguments. The other choices approve more than the call in
  front of you:
  - **Allow all for this request** allows every Sentry tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the issue, project or monitor in
  Sentry before you ask for the call again.

## What to expect

- Tool arguments go to Sentry at `https://mcp.sentry.dev/mcp`, with your
  access token. Results can reach your selected model. Sentry's results are
  untrusted data; event payloads, breadcrumbs and issue text come from your
  applications and their users.
- With the Server URL `https://mcp.sentry.dev/mcp`, **Read sign-in settings**
  (step 3) and **Sign in** (step 4) each send one unauthenticated
  `tools/list` request to that URL and read
  `https://mcp.sentry.dev/.well-known/oauth-protected-resource/mcp` and
  `https://mcp.sentry.dev/.well-known/oauth-authorization-server`. **Save and
  use this client** reads Branespace's document from `branespace.ai`. Step 4
  opens Sentry's pages in your browser, and Core sends the token requests to
  `https://mcp.sentry.dev/oauth/token`. Sentry fetches Branespace's document
  during authorization, code exchange and refresh, so a failed fetch there
  can block sign-in or refresh.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Sentry's grant.
- Not yet verified against a live Sentry account:
  - Sentry's acceptance of Branespace's client metadata document, its
    loopback callbacks and `application_type` `native`;
  - Sentry's answer to Core's unauthenticated `tools/list` request, which
    was not sent; the tests model it. If the answer names another metadata
    location, the adapter refuses the document read there;
  - the token response: the one-hour `expires_in` read from source, within
    the 86400 seconds Core allows, the returned scope and Sentry's handling
    of the RFC 8707 `resource` `https://mcp.sentry.dev/mcp`;
  - refresh, which [Token lifetime](#token-lifetime) advises against: from
    source, a refreshed token's `expires_in` exceeds 86400 seconds until
    the Sentry token's last day;
  - MCP Gateway's compatibility with Sentry's server. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which tools Sentry lists for the granted skills. MCP Gateway leaves out
    tools whose argument schemas it cannot represent. Run over Sentry's 82
    published tool definitions on 5 December 2026, Gateway 0.1.8's own
    catalog code kept 5: `whoami`, `get_doc`,
    `get_agent_conversation_details`, `get_ai_conversation_details` and
    `submit_feedback_to_sentry_team`. The others use `anyOf`, `oneOf`,
    patterns, formats, number types or type lists. Expect few usable tools
    until MCP Gateway represents more.
  - how Sentry's skills map to the scopes Core records. If Sentry's token
    response names scopes, Core's next sign-in for this connection requests
    those plus every scope Sentry's metadata lists, as a fixed limit.

  Only Sentry's public metadata, documentation and open-source code, and the
  source of the OAuth library its server uses, were read. The tests use the
  captured documents, Core's discovery, metadata and client-setup code, and
  model Sentry's probe answers.

## Sources

- Sentry, [Sentry MCP Server](https://mcp.sentry.dev), linked from
  <https://docs.sentry.io/product/sentry-mcp/>, read on 5 December 2026: the
  server URL, OAuth-only access, organization and project scoping, and the
  `experimental` query.
- getsentry/sentry-mcp on GitHub, read on 5 December 2026: `README.md`,
  `packages/mcp-core/src/skills.ts` (skills and their defaults),
  `packages/mcp-core/src/toolDefinitions.json` (82 tool definitions, their
  skills and scopes), `docs/cloudflare/oauth-architecture.md` (approval
  page, client metadata document fetches, scoped resources),
  `packages/mcp-cloudflare/src/server/oauth/resource-scope.ts`,
  `packages/mcp-cloudflare/src/server/index.ts` (the OAuth provider's
  settings, with no access-token lifetime),
  `packages/mcp-cloudflare/src/server/oauth/helpers.ts` (a refreshed
  token gets the Sentry token's remaining life) and
  `packages/mcp-cloudflare/src/server/oauth/routes/callback.ts` (the Sentry
  token's expiry kept at sign-in).
- getsentry/sentry on GitHub, read on 5 December 2026:
  `src/sentry/models/apitoken.py` (Sentry's tokens expire after 30 days)
  and `src/sentry/web/frontend/oauth_token.py` (the token response).
- cloudflare/workers-oauth-provider on GitHub, read on 5 December 2026:
  `src/oauth-provider.ts` (the default access-token lifetime of one hour,
  and a refresh callback's lifetime override).
- Sentry's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.sentry.dev/.well-known/oauth-protected-resource/mcp>,
  <https://mcp.sentry.dev/.well-known/oauth-authorization-server>, and the
  scoped documents for the placeholder slugs `example-org` and
  `example-project`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Sentry's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
