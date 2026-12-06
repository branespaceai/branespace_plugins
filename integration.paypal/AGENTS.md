# AGENTS.md - PayPal integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
   The adapter is bound to the MCP with OAuth connection type in
   `../integration.mcp/plugin.json`; read that declaration too.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools, including its 2026-11-25
   request-scoped and connection-wide consent amendment, and ADR-160 with its
   OAuth companion, including its reviewed public-client setup amendments.
   Read the Core `.github/SECURITY.md` before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes are historical input, not authority.

## Owner decisions

- Owner decision 2026-12-05: the owner approved building Tier 1 and Tier 2
  ("let's start with Tier 1 and Tier 2"), the vendor-hosted MCP integrations
  of which this plugin is one. The scope choices below remain proposals that
  await the owner.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The manifest declares no connection type, capability, brane, event or
  setting. The adapter's `adapter_plugin_id` is this plugin; its connection
  type is `ai.branespace.integration.mcp.oauth`, owned by
  `ai.branespace.integration.mcp`.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- Once chosen, the adapter admits exactly two (resource, issuer) pairs:
  PayPal's sandbox server `https://mcp.sandbox.paypal.com/http` naming only
  `https://mcp.sandbox.paypal.com`, and its production server
  `https://mcp.paypal.com/http` naming only `https://mcp.paypal.com`. Each
  resource must be discovered from exactly its own Server URL. Each issuer
  must name its own exact `/authorize` and `/token` endpoints, and its
  `/register` endpoint when advertised. Never mix the environments, widen the
  adapter to other hosts or paths, make a resource or issuer configurable, or
  admit another issuer.
- The generic type declares no secret, which Core's reviewed client setup
  requires. Never add a `client_secret` requirement or a confidential-client
  path, although PayPal's issuers also list secret-based client
  authentication.
- This plugin never reads, stores or transmits tokens, client metadata or
  registration responses. Core's vault, client setup and OAuth ceremony own
  them.
- OAuth only. No client-credentials or access-token path, no local server and
  no REST client: ADR-159 v1 excludes them. PayPal's tools arrive only
  through its hosted MCP servers and MCP Gateway.
- `CONNECTION_TYPE_DIGEST` is Core's digest of MCP Connections' MCP with OAuth
  declaration. A test recomputes it from `../integration.mcp/plugin.json` with
  Core's code, so a change there fails loudly; follow it with a new version of
  this plugin. Any changed manifest or runtime-artifact byte requires a new
  plugin version once published.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

Each choice states its status. Change an accepted choice only with the owner.

- PayPal's issuers do not accept client metadata documents, so setup uses
  Core's reviewed dynamic registration of a public native client, with this
  plugin's adapter checking both documents before the registration is sent,
  and again at sign-in. PayPal's metadata names no scope, so the registration
  names none and permissions are decided on PayPal's pages. Proposed
  2026-12-05, awaiting owner confirmation.
- One adapter admits both environments, as Intercom's admits both regions,
  because `register` declares exactly one adapter and each environment has
  its own issuer. Each resource is pinned to its own issuer, and tests pin
  the refusal of every cross-environment mix. Each environment is its own
  connection, registration and sign-in. Proposed 2026-12-05, awaiting owner
  confirmation.
- The admitted resource is PayPal's documented Streamable HTTP endpoint,
  `/http`, on each host. PayPal's `/sse` endpoints use server-sent events,
  which MCP Gateway does not use, and `/mcp` answers on both hosts but PayPal
  does not document it; tests pin the refusal of both over their captured
  documents. The Tier 2 probe recorded `/mcp`; switching to it, or admitting
  it as well, is an owner decision. Proposed 2026-12-05, awaiting owner
  decision.
- The README tells users to connect the sandbox server first and to add the
  production server, and its tools to a Profile, only afterwards. Proposed
  2026-12-05, awaiting owner confirmation.
- PayPal's tools move money and change billing, and Branespace provides no
  typed contract for regulated money movement. The README lists all 43 tools
  of PayPal's agent toolkit, which PayPal says its remote server offers, in
  the toolkit's spellings. It flags those that move money, send or schedule
  invoices, record payments or refunds against invoices, delete invoices or
  series, or change billing, and notes that PayPal's reference lists 30 of
  them and spells two differently. Public text tells users to keep
  `pay_order`, `create_refund` and `accept_dispute_claim` out of the Profile,
  says that each call needs approval with its exact arguments, tells users to
  approve calls one at a time with **Allow once**, and says that uncertain
  outcomes are never retried. Proposed 2026-12-05, awaiting owner
  confirmation.
- PayPal's agent tools reference says its remote-only gift-card tools,
  including `checkout_cart`, which completes a purchase, appear only when a
  client sends the request header `x-feature-flags: commerce:true`. MCP
  Gateway does not send it, so the README says they are not expected in the
  catalog, unverified. Proposed 2026-12-05, awaiting owner confirmation.
- The adapter also pins the discovered endpoint, the connection's Server
  URL, to exactly the resource the document names, one of the two `/http`
  endpoints it admits today, as Linear's does. Core's resource/endpoint fence
  alone admits each Server URL with a trailing slash and every path below it;
  tests pin Core's admission and the adapter's refusal, and the refusal of one
  environment's document discovered from the other's Server URL. Core
  attaches this discovery evidence at client setup and at sign-in. The
  adapter does not pin the metadata source URI, because PayPal's answer to
  Core's probe of `/http` was not recorded, or scopes. Proposed 2026-12-05,
  awaiting owner confirmation.
- Endpoints are compared exactly. The normalizer checks the connection-type
  declaration digest as well as the type id, as defense in depth; Core already
  enforces it. Proposed 2026-12-05, awaiting owner confirmation.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no ruff; use one on `PATH`. Tests use PayPal's
captured public metadata; none may contact PayPal or use real credentials.
Never register a client, sign in or call a tool at PayPal from an automated
check. Live checks are manual, on the user's own PayPal sandbox account first,
with read tools only. Report exactly what was and was not run.
