# PayPal

This integration makes PayPal's hosted MCP servers OAuth Agent tool sources:
the sandbox server `https://mcp.sandbox.paypal.com/http`, for testing with
PayPal sandbox accounts, and the production server
`https://mcp.paypal.com/http`, which acts on your live PayPal business. It
declares no connection type of its own: you connect PayPal with MCP
Connections' generic **MCP with OAuth** connection type,
`ai.branespace.integration.mcp.oauth`, which MCP Gateway serves. That type
declares no secret. PayPal does not accept public client metadata documents,
so Core registers Branespace at PayPal as a public native client, once for
each server you connect, and Core keeps the tokens in its own vault.

The plugin's activated runtime publishes one pure public-metadata adapter for
that generic type, `ai.branespace.integration.paypal.oauth.public_metadata`.
Choose it for the registration (step 4) and again under **Sign-in
preferences** (step 5). It admits exactly two servers, each with its own
issuer: `https://mcp.sandbox.paypal.com/http` with
`https://mcp.sandbox.paypal.com`, and `https://mcp.paypal.com/http` with
`https://mcp.paypal.com`, each issuer with its own exact authorization, token
and registration endpoints. It also requires the Server URL to be exactly
that server's `/http` URL as listed above: Core alone also accepts it with a
trailing slash or a longer path. A server naming the other environment's
issuer or endpoints is refused, as are PayPal's `/sse` endpoints and its
`/mcp` path, which PayPal does not document. A mismatch stops the setup
before Core sends the registration, and the sign-in before PayPal's page
opens.

PayPal defines the tools, and many of them move money or change billing:
they capture payments, refund them, accept dispute claims in the buyer's
favor, send and schedule invoices, record payments and refunds against
invoices, permanently delete invoices and change subscriptions. Read
[Before you connect](#1-before-you-connect) and
[Tools that move money or change billing](#tools-that-move-money-or-change-billing)
first. Core Connection Authorization owns the client registration, the
sign-in and the tokens; MCP Gateway reads the catalog and makes each call.
This plugin holds no credential, opens no network connection, and supplies no
connection, source, gateway or permission. Activation grants nothing.

This plugin works with PayPal. It is not made or endorsed by PayPal. This is
version 0.1.0 of the plugin, and it has not been run against a live PayPal
account or a PayPal sandbox account; its checks use PayPal's captured public
metadata. It covers OAuth sign-in only. PayPal's servers also accept access
tokens made from an app's client ID and secret; this plugin does not.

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
- For the sandbox server, a PayPal sandbox account (step 1). For the
  production server, the PayPal account of the business the tools should act
  for.

## 1. Before you connect

- **Connect the sandbox server first.** PayPal's documentation says to use
  the sandbox endpoint when you develop and test, and production for a live
  site. PayPal's sandbox accounts test transactions without moving real
  money. In the PayPal Developer Dashboard, under **Testing Tools > Sandbox
  Accounts**, PayPal creates a default personal and a default business
  sandbox account for you; you sign in to them at `sandbox.paypal.com`.
  Which accounts the sandbox server's sign-in page accepts was not verified.
- **Each server is its own connection.** The sandbox and production servers
  have separate issuers, so each connection has its own client registration,
  sign-in and tokens. A sandbox connection cannot sign in at production, or
  the reverse.
- Add the production connection, and its tools to a Profile, only after you
  have seen how the tools behave on the sandbox.
- PayPal's metadata names no permission scope, so what the grant covers is
  decided on PayPal's pages (step 5).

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
  ai.branespace.integration.paypal; do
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

Use the Server URL for the environment, PayPal's Streamable HTTP endpoint:

| Environment | Server URL |
| --- | --- |
| Sandbox | `https://mcp.sandbox.paypal.com/http` |
| Production | `https://mcp.paypal.com/http` |

PayPal also documents `/sse` endpoints, for server-sent events. MCP Gateway
does not use that transport, and the adapter refuses them.

In the Web Shell, open **System > Settings > Connections > Add connection**
and choose **MCP with OAuth**. Enter a name that says the environment, such
as `PayPal sandbox`, the Server URL and **OAuth** authentication. Type the
Server URL exactly. The first metadata lookup contacts the entered URL. There
is no secret to enter. **Save and set up sign-in** saves the connection and
its MCP source, and then opens **Sign-in and tools**.

The terminal alternative creates the connection, then the source; this
example uses the sandbox server:

```sh
"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard --connection-type-id ai.branespace.integration.mcp.oauth --display-name "PayPal sandbox" --settings-json '{"endpoint":"https://mcp.sandbox.paypal.com/http"}' --home "$BRANESPACE_HOME" "${ROOTS[@]}"
"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create --connection CONNECTION_ID --display-name "PayPal sandbox" --authentication oauth_bearer --home "$BRANESPACE_HOME" "${ROOTS[@]}"
```

## 4. Register Branespace with PayPal

PayPal's metadata advertises RFC 7591 dynamic client registration for public
clients with PKCE S256, so Core registers the client from the Web Shell. The
terminal has no equivalent: `connections oauth-client-registrations register`
needs a client ID you already have. Core checks both public metadata
documents with the adapter you select before it sends the registration.

1. In **Sign-in and tools**, choose **Sign in**. The review **Find this
   server's sign-in settings** reads public OAuth metadata for the Server
   URL; choose **Cancel setup** unless it names the Server URL you entered.
   Choose **Read sign-in settings**. Core sends one unauthenticated
   `tools/list` request to the Server URL, then reads PayPal's two public
   metadata documents for that environment.
2. PayPal's metadata does not offer public client metadata documents, so the
   Shell asks how Branespace is identified. Keep **Client setup method** at
   **Register a native client** and set **Metadata adapter** to
   `ai.branespace.integration.paypal.oauth.public_metadata`. Do not choose
   `ai.branespace.integration.mcp.oauth.public_metadata`, MCP Connections'
   generic adapter, which accepts any server's metadata, or another vendor's
   adapter. Set **Sign-in permissions** to **Choose permissions on the
   service's sign-in page**; PayPal's metadata names no scope. Choose
   **Review client setup**.
3. **Review Branespace's client identity** shows the exact review as text.
   Choose **Cancel setup** unless it reads exactly as follows for the sandbox
   server, with the port Core listens on in the callback. For the production
   server, each `mcp.sandbox.paypal.com` reads `mcp.paypal.com`.

   ```text
   Register Branespace as a public native OAuth client at https://mcp.sandbox.paypal.com/register.
   Metadata adapter: ai.branespace.integration.paypal.oauth.public_metadata
   Issuer: https://mcp.sandbox.paypal.com
   Resource: https://mcp.sandbox.paypal.com/http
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
including after a restart. If PayPal refuses it, answers with a client
secret, a registration-management token, a different callback or any scope,
or the answer is lost, Core keeps no client and shows the registration as
unconfirmed, because PayPal may have registered one; account sign-in does
not start, and Core starts no new client setup for that connection. Stop
there: Core's callback cannot be changed for one provider. To start over,
delete the connection under **System > Settings > Connections** and add it
again.
PayPal's documentation does not say whether it accepts a loopback callback.

## 5. Sign in

Under **Sign-in preferences**, set **Metadata adapter** to
`ai.branespace.integration.paypal.oauth.public_metadata` again; do not choose
the generic adapter or another vendor's. You may **Allow automatic credential
refresh after sign-in**; PayPal's metadata offers refresh tokens. Choose
**Review connection**.

Sign-in repeats the metadata lookup, again starting with one unauthenticated
`tools/list` request, and PayPal's adapter checks both documents. Review
**Check the sign-in addresses** and choose **Allow metadata lookup**. Then
review **Authorize your account**: the sign-in page
`https://mcp.sandbox.paypal.com/authorize` (or
`https://mcp.paypal.com/authorize`), the token service at `/token` on the same
host, **Permission selection** on the service's page and the refresh choice.
Choose **Open sign-in page**.

PayPal's documentation says its MCP server sends you to PayPal's login page,
where you log in and authorize the client. On the sandbox server, use a
sandbox account. Read what PayPal shows before you authorize. PayPal then
returns your browser to Core on this computer.

The terminal alternative is `connections oauth connect --source SOURCE_ID
--allow-refresh`, with the same home and roots, while Core is running and
after step 4. It lists the adapters; type the `SELECT` phrase for
`ai.branespace.integration.paypal.oauth.public_metadata`.

If sign-in fails after you approve access at PayPal, do not start another
sign-in at once. Core records `exchange_outcome_unknown` and never resends
the token request, because PayPal may already have issued a token. Core
refuses, among other things, a token response without an integer
`expires_in` of 1 to 86400 seconds; if PayPal's response fails such a check,
every sign-in fails the same way.

## 6. Choose the gateway, tools and Profile

Choose MCP Gateway under **Connection method**, and allow catalog access and
discover tools under **Tools**. Finally, select PayPal tools for an Agent
under **Profiles > Tools & connections** and review its permissions. For the
manual test, use the sandbox connection and select only read tools, such as
`list_invoices`, `get_invoice` and `list_transactions`. Leave the tools that
move money or change billing out of the Profile.

## Tools that move money or change billing

PayPal says its remote server offers every tool of its agent toolkit, and
shows each token only the tools that token permits. On 5 December 2026, the
toolkit's README listed the 43 tools below, spelled as it spells them.
PayPal's agent tools reference listed 30 of them and spells two differently,
`list_product` and `list_transaction`. Which tools each server lists, and
under which names, was not verified. Calls act on the account you signed in
with, as you.

- **Move money:** `pay_order` captures payment for an authorized order;
  `create_refund` refunds a captured payment; `accept_dispute_claim` accepts
  a dispute claim, resolving it in favor of the buyer.
- **Send or schedule invoices:** `send_invoice` sends an invoice to its
  recipients and `send_invoice_reminder` reminds them;
  `create_recurring_series` creates a recurring invoice series that generates
  and sends invoices on a schedule, and `activate_recurring_series`
  activates a draft series.
- **Record payments or refunds:** `record_payment_for_invoice` records an
  external or manual payment against an invoice, and
  `record_refund_for_invoice` records a refund against one.
- **Delete:** `delete_invoice` permanently deletes a draft or scheduled
  invoice, and `delete_recurring_series` deletes a draft recurring series.
- **Change billing:** `update_invoicing` replaces an invoice or a recurring
  series in full; `create_conditional_rules_for_invoice` adds rules such as
  an early payment discount or an automatic cancellation date;
  `cancel_sent_invoice` cancels a sent invoice,
  `cancel_invoice_auto_reminder` cancels an invoice's scheduled reminders
  and `cancel_recurring_series` cancels an active series;
  `create_subscription`, `update_subscription` and `cancel_subscription`
  create, change or cancel a subscription, and `create_subscription_plan`
  creates a plan.
- **Other changes:** `create_order`, `create_invoice`, `create_product`,
  `create_shipment_tracking` and `update_shipment_tracking` create or change
  records; `generate_invoice_number` generates the next invoice number, and
  `generate_invoice_qr_code` a QR code for an invoice.
- **Reads:** `list_invoices`, `get_invoice`, `search_invoicing`,
  `get_recurring_series`, `list_products`, `show_product_details`,
  `list_disputes`, `get_dispute`, `get_order`, `get_refund`,
  `get_merchant_insights`, `list_transactions`, `get_shipment_tracking`,
  `list_subscription_plans`, `show_subscription_details` and
  `show_subscription_plan_details`.

PayPal's reference also lists three tools for its remote server only, for
gift cards: `search_product`, `create_cart` and `checkout_cart`, which
completes a purchase using PayPal for payment and so moves money. The
reference says a client sees them only when it sends the request header
`x-feature-flags: commerce:true`. MCP Gateway 0.1.8 sends no such header and
the connection has no setting for one, so they are not expected in the
catalog; this was not verified.

Branespace requires a dedicated typed contract for known regulated financial
operations such as funds transfers. The current generic MCP integration
provides no such contract. Keep `pay_order`, `create_refund` and
`accept_dispute_claim` outside the Profile, and `checkout_cart` if the
catalog lists it.

In Branespace:

- Every PayPal tool is an unclassified external effect. A call runs only
  after you approve it, or when an earlier, broader choice covers it, and
  each review shows the exact arguments.
- Approve PayPal tool calls one at a time, with **Allow once**, after reading
  the arguments. The other choices approve more than the call in front of
  you:
  - **Allow all for this request** allows every PayPal tool selected in the
    Profile, on this connection and with any arguments, until the prompt
    finishes, even when you choose it on a read such as `list_invoices`.
  - **Always allow for this conversation** and **Remember for this Profile**
    allow later calls of that tool with any arguments.

  This matters most for the tools that move money or change billing.
- Connect the sandbox first, as steps 1 and 3 describe.
- Uncertain outcomes are never retried. If a call's outcome is unknown,
  Branespace does not send it again. Check the order, refund, invoice or
  subscription in PayPal, at `sandbox.paypal.com` for the sandbox, before
  you ask for the call again.

## What to expect

- Tool arguments go to PayPal at your connection's Server URL, with your
  access token. Results, including invoices, transactions and disputes with
  your customers' details, can reach your selected model. PayPal's results
  are untrusted data.
- With the sandbox Server URL, **Read sign-in settings** (step 4) and
  **Sign in** (step 5) each send one unauthenticated `tools/list` request to
  that URL and read
  `https://mcp.sandbox.paypal.com/.well-known/oauth-protected-resource/http`
  and `https://mcp.sandbox.paypal.com/.well-known/oauth-authorization-server`;
  the production server uses the same paths on `mcp.paypal.com`. **Register
  and use this client** sends the registration to `/register` on that host.
  Step 5 opens PayPal's pages in your browser, and Core sends the token
  requests to `/token` on that host.
- Disconnecting in Branespace removes the local credentials; it does not
  revoke PayPal's grant.
- Not yet verified against a live PayPal account or a PayPal sandbox account:
  - PayPal's answer to the registration: whether it accepts Core's loopback
    callback and `application_type` `native`, and registers a public client
    without a secret, as Core requires;
  - each server's answer to Core's unauthenticated `tools/list` request to
    `/http`. The tests use the 401 challenge PayPal sent on 5 December 2026
    to an unauthenticated `initialize` request to `/mcp`, modeled for
    `/http`, and a 401 without a challenge;
  - the token response: an integer `expires_in` of at most 86400 seconds,
    which Core requires, PayPal's handling of the RFC 8707 `resource`, and
    refresh;
  - PayPal's login and consent pages, and which accounts the sandbox server
    accepts;
  - MCP Gateway's compatibility with PayPal's servers. MCP Gateway 0.1.8
    speaks only MCP 2026-07-28 and sends no `initialize` request;
  - which tools each server lists, and which of them MCP Gateway can
    represent. It leaves out tools whose argument schemas it cannot
    represent; PayPal's tool schemas were not read.

  Only PayPal's public metadata and documentation were read. The tests use
  the captured documents of both servers, the modeled challenge, and Core's
  discovery, metadata, client-setup and registration code.

## Sources

- PayPal, [MCP server quickstart guide](https://developer.paypal.com/ai-tools/mcp-server),
  read on 5 December 2026: the sandbox and production servers and when to use
  each, the Streamable HTTP (`/http`) and server-sent events (`/sse`)
  endpoints, access tokens from client credentials, the login and
  authorization steps, and the complete tool catalog on the remote server.
- PayPal, [Agent tools reference](https://developer.paypal.com/ai-tools/agent-tools),
  read on 5 December 2026: 30 of the toolkit's tools and what they do, its
  spellings `list_product` and `list_transaction`, and the remote server's
  gift-card tools and their extra request header.
- paypal/agent-toolkit on GitHub, `README.md`, read on 5 December 2026: the
  toolkit's 43 tools, their names and what they do.
- PayPal Community Blog,
  [Expanding PayPal's Remote MCP Server Tools](https://developer.paypal.com/community/blog/mcp-server-toolexpansion/),
  dated 2 June 2025 and read on 5 December 2026: the remote server offers
  all the toolkit's tools, and each token sees only the tools it permits.
- PayPal, [Sandbox accounts](https://developer.paypal.com/sandbox-testing/accounts),
  read on 5 December 2026: testing without real money, the default personal
  and business sandbox accounts, and signing in at `sandbox.paypal.com`.
- PayPal's public metadata, fetched without credentials on 5 December 2026:
  <https://mcp.sandbox.paypal.com/.well-known/oauth-protected-resource/http>,
  <https://mcp.sandbox.paypal.com/.well-known/oauth-authorization-server> and
  the same two paths on `mcp.paypal.com`; the protected-resource documents
  for `/mcp` and `/sse` on both hosts; and the 401 challenges from
  `https://mcp.sandbox.paypal.com/mcp` and `https://mcp.paypal.com/mcp`.

## Development checks

Use Python 3.14 and Core's development environment. From this directory:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on your `PATH`. Tests use
PayPal's captured public metadata and need no network, account or credential.
One test recomputes the MCP with OAuth declaration digest from
`../integration.mcp/plugin.json` and is skipped when that folder is absent.
