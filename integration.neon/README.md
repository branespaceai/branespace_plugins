# Neon

This integration makes Neon's hosted MCP server, `https://mcp.neon.tech/mcp`,
an OAuth Agent tool source. It declares no connection type of its own: you
connect Neon with MCP Connections' generic **MCP with OAuth** connection type,
`ai.branespace.integration.mcp.oauth`, which MCP Gateway serves. That type
declares no secret. Neon's sign-in metadata accepts Branespace's public client
metadata document, so no client is registered at Neon, and Core keeps the
tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.neon.oauth.public_metadata`.
Choose it under **Sign-in preferences** (step 4). It pins the protected
resource `https://mcp.neon.tech/mcp`, the issuer `https://mcp.neon.tech` and
its exact authorization, token and advertised registration endpoints. It also
requires the Server URL to be exactly `https://mcp.neon.tech/mcp`: Core alone
also accepts it with a trailing slash or a longer path. It accepts Neon's
resource metadata only from
`https://mcp.neon.tech/.well-known/oauth-protected-resource/mcp`. A mismatch
stops sign-in before Neon's page opens.

Neon defines the tools. Its SQL tools run statements on your databases, and
with write access other tools create, change and delete projects, branches,
roles, functions and stored files. Read [Permissions](#permissions) and
[Tools that change data](#tools-that-change-data) before you sign in. Core
Connection Authorization owns the client setup, the sign-in and the tokens;
MCP Gateway reads the catalog and makes each call. This plugin holds no
credential, opens no network connection, and supplies no connection, source,
gateway or permission. Activation grants nothing.

Neon recommends its MCP server for development and testing only. Its
security guidance says never to connect it to production databases and to
avoid production or personal data. Connect a Neon project that holds only
test data.

This plugin works with Neon. It is not made or endorsed by Neon. This is
version 0.1.0 of the plugin, and it has not been run against a live Neon
account; its checks use Neon's captured public metadata. It covers OAuth
sign-in only; Neon API keys, which Neon's server also accepts as bearer
tokens, are not supported.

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
- A Neon account with a project that holds only development or test data.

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
  ai.branespace.integration.neon; do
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
and choose **MCP with OAuth**. Enter a name such as `Neon`, the Server URL
`https://mcp.neon.tech/mcp` and **OAuth** authentication. Type the Server URL
exactly. Core accepts no query in an OAuth Server URL, so Neon's URL options,
such as `?readonly=true`, `?projectId=`, `?category=`, `?roleName=` and
`?secrets=`, cannot be used; you make the same choices on Neon's
authorization page in step 4. The first metadata lookup contacts the entered
URL. There is no secret to enter. **Save and set up sign-in** saves the
connection and its MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "Neon" --settings-json '{"endpoint":"https://mcp.neon.tech/mcp"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "Neon" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 3. Set up Branespace's client

Neon's metadata says it accepts client metadata documents, so Branespace
identifies itself with its public document at
`https://branespace.ai/oauth/client-metadata.json` and nothing is registered
at Neon. These steps also set a fixed limit of Neon's `read` scope, so the
sign-in is read-only; [Permissions](#permissions) explains why. Do this in
the Web Shell.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names `https://mcp.neon.tech/mcp`.
   Tick **Customize the client or limit account permissions** and choose
   **Read sign-in settings**. Core sends one unauthenticated `tools/list`
   request to `https://mcp.neon.tech/mcp`, then reads Neon's two public
   metadata documents. No adapter is chosen in this step; Core's own checks
   apply.
2. Under **Client identity**, keep **Client setup method** at **Public client
   metadata (recommended)** and **Public client metadata URL** at
   `https://branespace.ai/oauth/client-metadata.json`. Set **Sign-in
   permissions** to **Request specific permissions**, type `read` in
   **Requested OAuth scopes**, and choose **Review client setup**. Do not
   choose **Register a native client**; it is not needed.
3. Choose **Cancel setup** unless **Review Branespace's client identity**
   says that Core reads and validates Branespace's public client metadata at
   `https://branespace.ai/oauth/client-metadata.json` and sends no client
   registration POST, and unless, under **Client identity**, it shows
   **Sign-in service** `https://mcp.neon.tech`, **MCP server**
   `https://mcp.neon.tech/mcp` and **Account permissions** `read.`, with
   Core's closing period. If all of it matches, choose **Save and use this
   client**. Core then reads Branespace's document and checks that it names
   Core's callback.

The callback is Core's fixed loopback address, with the port Core listens on:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

Branespace's published document names ports 8765 and 8774. Core accepts it
for another loopback port too, and Neon's open-source code matches loopback
callbacks on any port; neither was checked against a live account.

## 4. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.neon.oauth.public_metadata`. Core also offers
`ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
generic adapter, which accepts any server's metadata and does not pin Neon,
and the adapters of any other vendor plugins you have installed. Do not
choose those. You may **Allow automatic credential refresh after sign-in**;
Neon's metadata offers refresh tokens. Choose **Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and Neon's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.neon.tech/api/authorize`, the token service
`https://mcp.neon.tech/api/token`, the **Fixed permission limit** `read` and
the refresh choice. Choose **Open sign-in page**.

Neon shows its authorization page, **Connect Branespace to Neon**, then
Neon's own sign-in. Before you choose **Approve**, check that the page says
the app identity is published at `branespace.ai` and that the sign-in
returns to an app on this computer. Choose **Cancel** if you did not start
this sign-in in Branespace. Under **Permissions** the page shows **Read only**
and offers no write choice, because Branespace asked only for `read`. Under
**Choose access** you can narrow the grant further:

- **Project**: choose **One project** and enter the ID of a project that
  holds only test data. Neon then disables its cross-project search and
  navigation tools.
- **Postgres role**: optional. SQL tools then log in as that role, so its
  grants decide what can be read. Neon's documentation explains which roles
  actually limit access.
- **Tool categories**: leave out the categories you do not need. Neon's page
  counts the tools your choices make available.

Neon then returns your browser to Core on this computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 3. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.neon.oauth.public_metadata`.

If sign-in fails after you approve access at Neon, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends the
token request, because Neon may already have issued a token. Core refuses,
among other things, a token response without an integer `expires_in` of 1 to
86400 seconds; if Neon's response fails such a check, every sign-in fails the
same way.

If IP Allow is enabled on your Neon project, Neon's MCP server reaches your
databases from `34.192.103.46` and `23.22.233.166`, and Neon says to add both
to the allowlist.

## 5. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Neon tools for an Agent under
**Profiles > Tools & connections** and review its permissions. Select only the
tools you plan to use, and leave `send_feedback` out unless you mean to send
feedback to Neon.

## Permissions

Neon's metadata lists two scopes, `read` and `write`. Its protected-resource
document and its challenge name none.

- With the setup in step 3, Core requests only `read`. Neon then shows
  **Read only** with no write choice, and a read grant makes the connection
  read-only: Neon's documentation says SQL then runs in a `READ ONLY`
  transaction, so Postgres rejects writes, and tool results show no secrets.
  Core accepts no grant beyond `read`.
- If you leave **Customize the client or limit account permissions**
  unticked, Core names no scopes. Neon's code then treats the request as
  `read write`, and its page preselects **Read and write**. Choose **Read
  only** there.
- MCP Gateway 0.1.8 publishes no tools at all when a server lists more than
  128, and reports `catalog_limit_exceeded`. On 5 December 2026 Neon's public
  tool listing had 143 tools with writes allowed and every category, and 60
  read-only. With writes, you would have to clear tool categories on Neon's
  page until it counts no more than 128.
- MCP Gateway 0.1.8 has no scope step-up. A call that needs `write` fails on
  a read grant, and Neon's documentation says its server applies these limits
  whichever client sends the request. To change a grant you must set up the
  client and sign in again; once you have signed in with `read`, Core requests
  `read` as a fixed limit at the next sign-in too. Changing a grant was not
  tested.

## Tools that change data

On 5 December 2026, run over Neon's public tool listing, MCP Gateway 0.1.8's
own code represented 15 of the 60 read-only tools: `describe_branch`,
`describe_table_schema`, `explain_sql_statement`, `fetch`,
`get_database_tables`, `get_doc`, `inspect_database`, `list_incidents`,
`list_organizations`, `list_regions`, `run_sql`, `search`, `search_api`,
`search_docs` and `send_feedback`. It leaves out the others, such as
`list_projects` and `list_branches`, because it cannot represent their
argument schemas; most use the JSON Schema keyword `pattern`.

On a read grant:

- **`run_sql`** and **`explain_sql_statement`** run statements on your
  database. On a read grant Neon runs SQL in a `READ ONLY` transaction. The
  results can include any data the role can read. **`inspect_database`**
  runs Neon's read-only diagnostics.
- **`send_feedback`** sends text to Neon.

With writes allowed, MCP Gateway 0.1.8 would also represent
`run_sql_transaction`, `prepare_database_migration`,
`complete_database_migration`, `prepare_query_tuning` and
`complete_query_tuning`, and `run_sql` could change or delete data and
schemas. Neon also lists tools that MCP Gateway 0.1.8 currently leaves out:
creating, resetting, restoring and deleting projects, branches, databases,
computes and snapshots; Postgres roles and their passwords; credentials and
their rotation; Neon Auth settings, users and OAuth clients; the Data API;
Functions and their deployment; object storage; Realtime; and `call_api`,
which sends a request to any Neon API route.

In Branespace:

- Every Neon tool is an unclassified external effect. A call runs only after
  you approve it, or when an earlier, broader choice covers it, and each
  review shows the exact arguments, including the SQL. Read the SQL.
- Approve SQL calls one at a time, with **Allow once**, after reading the
  statement. The other choices approve more than the call in front of you:
  - **Allow all for this request** allows every Neon tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments, which for `run_sql`
    means any statement.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the database in the Neon Console
  before you ask for the call again.

## What to expect

- Tool arguments go to Neon at `https://mcp.neon.tech/mcp`, with your access
  token. Results can reach your selected model. `run_sql` returns up to 100
  rows per statement unless a `max_rows` argument asks for more. Neon's
  results are untrusted data.
- With the Server URL `https://mcp.neon.tech/mcp`, **Read sign-in settings**
  (step 3) and **Sign in** (step 4) each send one unauthenticated `tools/list`
  request to that URL and read
  `https://mcp.neon.tech/.well-known/oauth-protected-resource/mcp` and
  `https://mcp.neon.tech/.well-known/oauth-authorization-server`. **Save and
  use this client** reads Branespace's document from `branespace.ai`. Step 4
  opens Neon's pages in your browser, and Core sends the token requests to
  `https://mcp.neon.tech/api/token`. Neon reads Branespace's document from
  `branespace.ai` to identify the client.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke Neon's grant.
- Not yet verified against a live Neon account:
  - Neon's acceptance of Branespace's client metadata document, its loopback
    callbacks and `application_type` `native`;
  - Neon's answer to Core's unauthenticated `tools/list` request. The tests
    use Neon's recorded 401 challenge to an unauthenticated `initialize`
    request instead. If the answer names another metadata location, the
    adapter refuses the document read there;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, the returned scope, Neon's handling of the RFC 8707
    `resource` `https://mcp.neon.tech/mcp`, and refresh;
  - the authorization page as described here, which was read from Neon's
    documentation and open-source code;
  - MCP Gateway's compatibility with Neon's server. MCP Gateway 0.1.8 speaks
    only MCP 2026-07-28 and sends no `initialize` request;
  - which tools a signed-in connection lists. The counts above come from
    Neon's public listing, not from a grant. MCP Gateway leaves out tools
    whose argument schemas it cannot represent;
  - how a call refused for a missing scope reaches Branespace, and whether a
    later sign-in can change a grant.

  Only Neon's public metadata, documentation, tool listing and open-source
  code were read. The tests use the captured documents and recorded
  challenge, and Core's discovery, metadata and client-setup code.

## Sources

- Neon, [Neon MCP Server overview](https://neon.com/docs/ai/neon-mcp-server),
  read on 5 December 2026 (page updated 27 November 2026): the server URL,
  OAuth and API keys, read-only, project, category, Postgres role and secrets
  options, the security guidance, the authorization page, the static IP
  addresses and the tool categories.
- Neon's public tool listing, fetched without credentials on 5 December 2026:
  <https://mcp.neon.tech/api/list-tools> and
  <https://mcp.neon.tech/api/list-tools?readonly=true>.
- neondatabase/mcp-server-neon on GitHub, read on 5 December 2026:
  `mcp/oauth/issued-scopes.ts` and `mcp/utils/read-only.ts` (scopes and the
  read-and-write default), `mcp/oauth/consent-dialog.ts`,
  `mcp/oauth/consent-mode.ts` and `lib/http/routes/authorize-render.ts` (the
  authorization page), `lib/oauth/client-id-metadata-document.ts` and
  `lib/oauth/redirect-uri.ts` (client metadata documents and loopback
  callbacks), and `lib/http/routes/token-authorization-code.ts` (the token
  response).
- Neon's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.neon.tech/.well-known/oauth-protected-resource/mcp> and
  <https://mcp.neon.tech/.well-known/oauth-authorization-server>, with the 401
  challenge from `https://mcp.neon.tech/mcp`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
Neon's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
