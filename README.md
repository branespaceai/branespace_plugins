# HubSpot

This R&D integration makes HubSpot's official remote MCP server,
`https://mcp.hubspot.com`, an OAuth Agent tool source. It declares one
connection type, `ai.branespace.integration.hubspot.mcp`, whose only setting
is the server `endpoint` and whose only secret is the MCP connector's
`client_secret`. Its activated runtime publishes one pure public-metadata
adapter that admits only HubSpot's own protected resource and issuer. Another
server's sign-in metadata fails closed, so this connection type cannot be
pointed at a look-alike service.

HubSpot defines the tools. Core Connection Authorization owns the sign-in, the
secret and the tokens; MCP Gateway reads the catalog and makes each call. This
plugin holds no credential, opens no network connection, and supplies no
default connection, source, gateway or permission. Activation grants nothing.

## Requirements

- Current Core source. It includes ADR-160's 2026-09-28 response-cookie
  amendment: HubSpot's CDN edge sets two cookies on every POST, which earlier
  Core rejected during sign-in.
- `ai.branespace.core.connections` (Core Connection Authorization).
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.6 or later. Version 0.1.4 and
  earlier reject HubSpot's responses for the same reason, and 0.1.5 does not
  offer its gateway to HubSpot connections.
- A HubSpot account allowed to create MCP connectors.

## 1. Create the MCP connector in HubSpot

In HubSpot, open **Development → MCP Connectors → Create MCP connector**. Give
it a name such as `Branespace` and set the redirect URL to exactly:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

Use your own port instead of `8765` if Core listens elsewhere; the host and
path are fixed. Save, then keep the connector's client ID and client secret
for the next steps. HubSpot's documentation does not say whether it accepts a
loopback `http://` redirect. If it refuses this URL, stop: Core's callback
cannot be changed for one provider.

## 2. Install and activate the plugins

Stop Core, then run the normal lifecycle with absolute paths:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home
ROOTS=(--plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS")

for id in \
  ai.branespace.core.connections \
  ai.branespace.core.remote_tool_catalog_caller \
  ai.branespace.provider.mcp \
  ai.branespace.integration.hubspot; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep `ROOTS` set for the later commands. Rerunning these commands also
replaces an older installed MCP Gateway; restarting alone keeps the old saved
copy. Then start Core with the same home and both source roots.

## 3. Add the connection

In the Web Shell, open **System → Settings → Connections → Add connection** and
choose **HubSpot MCP**. Enter a name, the Server URL `https://mcp.hubspot.com`,
**OAuth** authentication, and the connector's client secret. **Finish** saves
the connection and its MCP source, and then opens **Sign-in and tools**. Core
cannot register a client for HubSpot from there, so complete step 4 first.

The terminal alternative stores the secret in Core's vault and creates the
connection, then the source:

```sh
read -rs HUBSPOT_CLIENT_SECRET
printf '{"client_secret":"%s"}' "$HUBSPOT_CLIENT_SECRET" | "$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.hubspot.mcp --display-name HubSpot --settings-json '{"endpoint":"https://mcp.hubspot.com"}' --secret-values-json-stdin --home "$BRANESPACE_HOME" "${ROOTS[@]}"
unset HUBSPOT_CLIENT_SECRET
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name HubSpot --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

`read -rs` keeps the secret out of the shell history and off the screen.

## 4. Register and select the HubSpot client

HubSpot offers no public-client registration, so Core registers this
confidential client only from a controlling terminal. Find the source ID and
revision with `agent-tools remote-sources list`, then:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections oauth-client-registrations register --source SOURCE_ID --expected-source-revision 1 --issuer-constraint https://mcp.hubspot.com --resource-constraint https://mcp.hubspot.com --client-id CLIENT_ID --client-class confidential --client-auth client_secret_post --client-secret-requirement client_secret --core-port 8765 --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" connections oauth-client-selections select --source SOURCE_ID --expected-source-revision 1 --core-port 8765 --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

Each command shows the full record and asks for its confirmation phrase.
Registration names no scopes: HubSpot advertises none, so you choose HubSpot
permissions on its consent page. The command records only the requirement
name; the secret stays in Core's vault.

## 5. Sign in and choose tools

Back in **Sign-in and tools**, choose **Sign in**. Review the metadata lookup,
then the sign-in: HubSpot's authorization page, the loopback callback, no named
scopes and the optional background refresh. Approve access on HubSpot's
consent page. The terminal alternative is `connections oauth connect --source
SOURCE_ID --allow-refresh`, with the same home and roots, while Core is running.

Then choose MCP Gateway under **Connection method**, and allow catalog access
and discover tools under **Tools**. Finally, select HubSpot tools for an Agent
under **Profiles → Tools & connections** and review its permissions.

## What to expect

- Branespace treats HubSpot's tools as unclassified external effects. Each call
  needs your approval, which you may remember for the conversation or Profile.
  The review shows the exact arguments. Uncertain outcomes are never retried.
- Tool arguments go to HubSpot. Results can reach your selected model.
- Not yet verified against a live HubSpot account: acceptance of the loopback
  redirect, HubSpot's handling of the RFC 8707 `resource` parameter, and
  MCP Gateway's compatibility with HubSpot's MCP protocol version. Discovery
  and the sign-in review were rehearsed against HubSpot's public metadata;
  no account was connected.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

Tests use HubSpot's captured public metadata and need no network, account or
credential. They are R&D evidence, not release qualification.
