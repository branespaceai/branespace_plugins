# AGENTS.md - Stripe integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
   The adapter is bound to the MCP with OAuth connection type in
   `../integration.mcp/plugin.json`; read that declaration too.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools, including its 2026-11-25
   request-scoped and connection-wide consent amendment, and ADR-160 with its
   OAuth companion, including its 2026-09-11 reviewed public-client
   registration amendment. Read the Core `.github/SECURITY.md` before changing
   trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes are historical input, not authority.

## Owner decisions

- Owner decision 2026-11-29: the plugin attaches its adapter to the generic
  integration.mcp OAuth type and declares no connection type of its own.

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
- Core consults the adapter at sign-in only, and only when the user chooses it
  over MCP Connections' generic adapter, which Core offers too. Once chosen,
  it admits only Stripe's own protected resource, exactly
  `https://mcp.stripe.com`, naming exactly one issuer,
  `https://access.stripe.com/mcp`, and that issuer's exact
  `/oauth2/authorize` and `/oauth2/token` endpoints. Never widen it to other
  hosts or paths, make the resource or issuer configurable, or admit a second
  issuer.
- No adapter is consulted during Core's client setup (the registration in
  README step 4), and the generic type's endpoint setting is free-form, so
  the registration follows any Server URL's metadata. Public text must not
  claim that any adapter guards registration; the operator's check of the
  step 4 review is the guard there, and the README must say which adapter to
  choose at sign-in.
- Stripe's metadata offers public clients only, and the generic type declares
  no secret, which Core's reviewed client setup requires. Never add a
  `client_secret` requirement or a confidential-client path.
- This plugin never reads, stores or transmits tokens or registration
  responses. Core's vault, client setup and OAuth ceremony own them.
- OAuth only. No typed static-bearer tools, no API-key path and no REST
  client: ADR-159 v1 excludes them. Stripe's tools arrive only through its MCP
  server and MCP Gateway.
- `CONNECTION_TYPE_DIGEST` is Core's digest of MCP Connections' MCP with OAuth
  declaration. A test recomputes it from `../integration.mcp/plugin.json` with
  Core's code, so a change there fails loudly; follow it with a new version of
  this plugin. Any changed manifest or runtime-artifact byte requires a new
  plugin version once published.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

Each choice states its status. Change an accepted choice only with the owner.

- Setup uses Core's Web Shell dynamic registration (**Register and use this
  client**), because Stripe advertises RFC 7591 registration for public
  clients with PKCE S256. HubSpot's terminal registration does not apply.
  Accepted by the owner on 2026-11-28.
- The adapter checks the resource, its issuer and the issuer's endpoints
  only. It does not pin the discovered endpoint, metadata source URIs or
  scopes: both documented Server URL spellings, `https://mcp.stripe.com` and
  `https://mcp.stripe.com/`, are admitted, and Core's own resource/endpoint
  fence applies. Accepted by the owner on 2026-11-28.
- The plugin's own endpoint setting kept a free-form string schema rather
  than an `enum`. Accepted by the owner on 2026-11-28; superseded by the
  owner decision of 2026-11-29, since the plugin now has no endpoint setting
  and MCP Connections owns the generic type's.
- Endpoints are compared exactly, not by HubSpot's prefix rule. Accepted by
  the owner on 2026-11-28.
- The README recommends requesting the scope `mcp` by name and connecting a
  sandbox first. Accepted by the owner on 2026-11-28.
- Public text keeps listing the tools that move money or change billing,
  that each call needs approval with its exact arguments, and that uncertain
  outcomes are never retried. Accepted by the owner on 2026-11-28.
- The README tells users to approve Stripe tool calls one at a time, with
  Allow once, and says that Allow all for this request, and conversation or
  Profile approvals, cover later calls with any arguments, which matters most
  for the tools that move money or change billing. Directed by the owner on
  2026-11-28.
- The README tells users to choose this plugin's adapter at sign-in, says
  that the generic adapter is offered too and does not pin Stripe, and says
  that no adapter checks client registration, a reported Core gap, so the
  user confirms the registration address in the setup review. Directed by
  the owner on 2026-11-29.
- The adapter does not check `registration_endpoint`. Even on the generic
  type, Core's client setup calls no adapter, so the check would guard
  nothing and could only refuse sign-in if Stripe moved that endpoint.
  Proposed 2026-11-29, awaiting owner confirmation (first proposed
  2026-11-28).
- The normalizer checks the connection-type declaration digest as well as
  the type id, so it refuses requests for any other declaration of the
  generic type. Core already enforces this; the check is defense in depth.
  Proposed 2026-11-29, awaiting owner confirmation.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest real
interface, preserve failure evidence, make the smallest change, rerun the exact
scenario and the smallest relevant tests. Before any command expected to exceed
10 minutes, explain why and obtain explicit approval. Enter release
qualification only with the user's explicit approval of its scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE/.venv/bin/ruff" format --check --no-cache .
```

Tests use Stripe's captured public metadata; none may contact Stripe or use
real credentials. Never register a client, sign in or call a tool at Stripe
from an automated check. Live account checks are manual, on the user's own
Stripe sandbox. Report exactly what was and was not run.
