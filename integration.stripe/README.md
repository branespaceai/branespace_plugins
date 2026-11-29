# Stripe

This R&D integration makes Stripe's official remote MCP server,
`https://mcp.stripe.com`, an OAuth Agent tool source. It declares no
connection type of its own: you connect Stripe with MCP Connections' generic
**MCP with OAuth** connection type, `ai.branespace.integration.mcp.oauth`,
which MCP Gateway serves. That type declares no secret, and Stripe's sign-in
metadata offers only public clients, so Core registers Branespace with Stripe
as a public native client and keeps the tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.stripe.oauth.public_metadata`.
Core offers it at sign-in (step 5) beside MCP Connections' own adapter,
`ai.branespace.integration.mcp.oauth.public_metadata`, which accepts any
server and does not pin Stripe. Choose this plugin's. It admits only
Stripe's own protected resource, `https://mcp.stripe.com`, and its one
issuer, `https://access.stripe.com/mcp`, with that issuer's exact
authorization and token endpoints; another server's sign-in metadata fails
closed, so no sign-in or token request can reach another server.

No adapter checks client registration (step 4), neither this plugin's nor
the generic one: Core's client setup reads the Server URL's metadata and
sends the registration wherever it points. This is a Core gap, and it has
been reported. Enter the Server URL exactly, and confirm the registration
address in the step 4 review before you continue.

Stripe defines the tools, and several of them move money or change billing.
Read [Tools that move money or change billing](#tools-that-move-money-or-change-billing)
before you connect any live mode account. Core Connection Authorization owns
the client registration, the sign-in and the tokens; MCP Gateway reads the
catalog and makes each call. This plugin holds no credential, opens no
network connection, and supplies no connection, source, gateway or
permission. Activation grants nothing.

This plugin works with Stripe. It is not made or endorsed by Stripe. It is an
R&D candidate: it has not been run against a live Stripe account. Stripe also
accepts agent API keys as bearer tokens; this plugin does not, and covers
OAuth sign-in only.

## Requirements

- Current Core source. It includes ADR-160's reviewed public-client
  registration (RFC 7591), which step 4 uses.
- `ai.branespace.core.connections` (Core Connection Authorization). It
  performs the registration, the sign-in and the token requests.
- `ai.branespace.provider.mcp` (MCP Gateway) 0.1.7 or later. It offers its
  client to MCP with OAuth connections.
- `ai.branespace.core.remote_tool_catalog_caller` (Core Remote Tool Catalog
  Caller, in Core's own `plugins` folder). Core loads no MCP tool catalog
  without it.
- `ai.branespace.integration.mcp` (MCP Connections) 0.1.0, which declares the
  MCP with OAuth connection type. This plugin's adapter is bound to that
  exact declaration; if MCP Connections changes it, Core stops offering this
  adapter until a new version of this plugin follows.
- A Stripe account in which you may connect MCP clients. An administrator can
  turn MCP access on or off for the whole team, separately for live mode and
  sandboxes, at <https://dashboard.stripe.com/settings/mcp-and-cli-access>.

## 1. Prepare Stripe

Nothing has to be created in Stripe first: Core registers Branespace as a
client in step 4.

- Use a Stripe sandbox first. On Stripe's consent page in step 5 you choose
  which live mode accounts or sandboxes Branespace may use, with separate
  permissions for each. Grant a sandbox only until you have seen how the
  tools behave with your account.
- If you administer the account, you can keep MCP access off for live mode
  while you try this, at the address above.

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
  ai.branespace.integration.stripe; do
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins install "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins enable "$id" --home "$BRANESPACE_HOME"
  "$BRANESPACE_CORE/.venv/bin/branespace" plugins activate "$id" --home "$BRANESPACE_HOME" "${ROOTS[@]}"
done
```

Keep this order. Core refuses to activate the Remote Tool Catalog Caller
until a plugin providing `mcp.catalog.read` is enabled, and here only MCP
Gateway provides it; on a fresh home, the caller first stops with
`required_capability_unavailable`. Keep `ROOTS` set for the later commands.
Rerunning these commands also replaces an older installed MCP Gateway;
restarting alone keeps the old saved copy. Then start Core with the same home
and both source roots.

## 3. Add the connection

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name such as `Stripe`, the Server URL
`https://mcp.stripe.com` and **OAuth** authentication. Type the Server URL
exactly: step 4 sends a registration to whichever sign-in server that URL's
metadata names. There is no secret to enter. **Save and set up sign-in**
saves the connection and its MCP source, and then opens **Sign-in and
tools**.

The terminal alternative creates the connection, then the source:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name Stripe --settings-json '{"endpoint":"https://mcp.stripe.com"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name Stripe --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 4. Register Branespace with Stripe

Stripe's metadata advertises RFC 7591 dynamic client registration for public
clients with PKCE S256, so Core registers the client from the Web Shell. The
terminal has no equivalent: `connections oauth-client-registrations register`
needs a client ID you already have. No metadata adapter takes part in this
step, so the review below is the only check of where the registration goes.

1. In **Sign-in and tools**, choose **Sign in**. The first review reads
   public OAuth metadata for the Server URL; choose **Cancel setup** unless
   it names `https://mcp.stripe.com`. Otherwise choose **Read sign-in
   settings**. Core first sends one unauthenticated `tools/list` request to
   `https://mcp.stripe.com`, then reads Stripe's two public metadata
   documents.
2. Stripe's metadata does not offer public client metadata documents, so the
   Shell asks how Branespace is identified. Set **Client setup method** to
   **Register a native client**, set **Sign-in permissions** to **Request
   specific permissions**, and enter `mcp`, the one scope Stripe's metadata
   names, in **Requested OAuth scopes**. Choose **Review client setup**.
3. Choose **Cancel setup** unless the review shows exactly this first line:

   ```text
   Register Branespace as a public native OAuth client at https://access.stripe.com/mcp/oauth2/register.
   ```

   and, under **Client identity**, **Sign-in service**
   `https://access.stripe.com/mcp`, **MCP server** `https://mcp.stripe.com`
   and **Account permissions** `mcp`. **Technical details** shows the exact
   signed review, including the callback below, no client authentication
   with PKCE S256, and the native application type. If all of it matches,
   choose **Register and use this client**.

The callback is Core's fixed loopback address, with the port Core listens on:

```text
http://127.0.0.1:8765/api/v1/oauth/callback
```

The registration request carries `client_name` `Branespace`,
`application_type` `native`, `redirect_uris` with that callback,
`token_endpoint_auth_method` `none`, `grant_types` `authorization_code` and
`refresh_token`, `response_types` `code`, and `scope` `mcp`.

Core sends the registration once and never repeats it automatically,
including after a restart. If Stripe refuses it, answers with a client secret,
a registration-management token or a different callback, or the answer is
lost, Core keeps no client and shows the registration as unconfirmed, because
Stripe may have registered one; account sign-in does not start. Stop there:
Core's callback cannot be changed for one provider.

## 5. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.stripe.oauth.public_metadata`. Core also offers
`ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
generic adapter: it accepts any server's metadata and does not pin Stripe,
so do not choose it. You may allow automatic credential refresh; Stripe
still ends each OAuth session 14 days after you authorize it. Choose
**Review connection**. Sign-in repeats the metadata lookup, again starting
with one unauthenticated `tools/list` request, and this time the adapter you
chose checks both documents. Review the metadata lookup, then the sign-in:
Stripe's authorization page at
`https://access.stripe.com/mcp/oauth2/authorize`, the loopback callback, the
scope `mcp` and the optional refresh. Choose **Open sign-in page**. On
Stripe's consent page, grant access to a sandbox, with only the permissions
you need.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 4. It lists both adapters; type the `SELECT` phrase for
`ai.branespace.integration.stripe.oauth.public_metadata`.

If sign-in fails after you approve access at Stripe, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because Stripe may already have issued a token. First
revoke that session under **OAuth sessions** in your Stripe user settings.
Core refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if Stripe's response fails such a check,
every sign-in fails the same way.

## 6. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select Stripe tools for an Agent
under **Profiles > Tools & connections** and review its permissions. Select
only the tools you need: a Profile without `stripe_api_write` and the
Treasury tools cannot call them.

## Tools that move money or change billing

Stripe's documentation lists these tools and API methods among those its
server exposes. Calls act on the accounts and sandboxes you granted, as you.

- **`stripe_api_write`** runs any of Stripe's supported `POST`, `PATCH`, `PUT`
  and `DELETE` API methods, including:
  - creating refunds;
  - creating, updating, finalizing or voiding invoices, marking them
    uncollectible, and creating or updating invoice items;
  - creating, updating or cancelling subscriptions;
  - creating or updating payment links, Checkout Sessions, products and
    prices;
  - creating, updating or deleting coupons, and creating promotion codes;
  - updating disputes, customers, tax settings and tax registrations;
  - creating webhook endpoints and event destinations, which send your
    account's events to an address you choose.
- **Treasury tools** (public preview): `send_money`, `transfer_money` and
  `convert_currency` move funds; `setup_recipient` sets up a recipient for
  them.
- **`atlas_company_formation`** prepares or resumes an Atlas company
  application; you pay and submit it in the Stripe Dashboard.

Stripe also marks some actions **Human confirmation**, among them creating a
refund, `send_money`, `transfer_money` and `convert_currency`: Stripe holds
the request until you approve it in the Stripe Dashboard within 24 hours, and
the Agent must then make the call again. In Branespace that is a new tool
call with its own approval. Stripe's confirmation is separate from
Branespace's, and account rules at Stripe can require it for more actions.

In Branespace:

- Every Stripe tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments.
- Approve Stripe tool calls one at a time, with **Allow once**, after reading
  the arguments. The other choices approve more than the call in front of
  you:
  - **Allow all for this request** allows every Stripe tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read such as `stripe_api_read`.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments.

  This matters most for the tools that move money or change billing:
  `stripe_api_write` is one tool for every write method above, refunds
  included, and the Treasury tools move funds.
- Connect a sandbox first, as steps 1 and 5 describe.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the call in Stripe's Workbench, on
  the **Logs** tab under **MCP tool calls**, which shows each call's status,
  arguments and response, before you ask for it again.

## What to expect

- Tool arguments go to Stripe at `https://mcp.stripe.com`, with your access
  token. Results can reach your selected model. Stripe also keeps each MCP
  call, with its arguments and response, in Workbench.
- Stripe's results are untrusted data. Stripe advises caution when its MCP
  server is used together with other servers, because of prompt injection.
- With the Server URL `https://mcp.stripe.com`, setup and sign-in contact
  only Stripe. **Read sign-in settings** (step 4) and **Sign in** (step 5)
  each send one unauthenticated `tools/list` request to
  `https://mcp.stripe.com` and read its protected-resource document and
  Stripe's issuer document at `https://access.stripe.com`: two probes in
  all, and each document read twice. Step 4 also sends the registration
  request to `https://access.stripe.com/mcp/oauth2/register`. Step 5 opens
  Stripe's authorization page in your browser, and Core sends the token
  requests to `https://access.stripe.com/mcp/oauth2/token`. Stripe's page
  returns your browser directly to Core on this computer.
- Stripe ends each OAuth session 14 days after you authorize it, refresh
  included; sign in again then. You can revoke the session under **OAuth
  sessions** in your Stripe user settings. Disconnecting in Branespace
  removes the local credentials; it does not revoke Stripe's session.
- OAuth cannot act for Connect connected accounts; Stripe allows that only
  with API keys, which this plugin does not support.
- Not yet verified against a live Stripe account:
  - Stripe's acceptance of Core's registration: the loopback callback,
    `application_type` `native`, and a response with neither a client secret
    nor a registration-management token, either of which Core refuses;
  - Stripe's answer to Core's unauthenticated `tools/list` request, which
    was not sent;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, the returned scope, Stripe's handling of the
    RFC 8707 `resource` `https://mcp.stripe.com`, and refresh within the
    14-day session;
  - MCP Gateway's compatibility with Stripe's MCP protocol version; the
    gateway speaks only MCP 2026-07-28, and Stripe's page cites only that
    version's authorization specification;
  - which of Stripe's tools MCP Gateway can represent, and how Human
    confirmation answers arrive through it;
  - cookies or repeated headers on Stripe's `POST` responses.

  Only Stripe's public metadata was read from Stripe. The tests use its two
  captured documents, and Core's own metadata reader accepted the raw `GET`
  responses for both, headers included. On a disposable home, with no
  account and no sign-in, the plugins were installed and activated in the
  order above and an MCP with OAuth connection to `https://mcp.stripe.com`
  and its source were created. Core then offered both metadata adapters for
  that source, each passing its current-adapter check, and MCP Gateway as
  its client. No client was registered and no account was connected.

## Sources

- Stripe, [Model Context Protocol (MCP)](https://docs.stripe.com/mcp), read
  on 27 November 2026: the server URL, OAuth and agent API keys, MCP access
  settings, OAuth sessions and their 14-day limit, the tools and API methods,
  Human confirmation, and connected accounts.
- Stripe, [Workbench](https://docs.stripe.com/workbench/overview), read on
  27 November 2026: MCP tool call logs.
- Stripe's public metadata, fetched without credentials on 27 November 2026
  and again, unchanged, on 29 November 2026:
  <https://mcp.stripe.com/.well-known/oauth-protected-resource> and
  <https://access.stripe.com/.well-known/oauth-authorization-server/mcp>.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

Tests use Stripe's captured public metadata and need no network, account or
credential. One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
They are R&D evidence, not release qualification.
