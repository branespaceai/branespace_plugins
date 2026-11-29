# AGENTS.md - Atlassian integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-11 reviewed public-client onboarding
   amendment. Read the Core `.github/SECURITY.md` before changing trust or
   egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes are historical input, not authority.
5. The connection type the adapter binds is declared in
   `../integration.mcp/plugin.json` (MCP Connections). Read it, but never
   change it from this plugin.

## Owner decisions

- Owner decision 2026-11-29: the plugin attaches its adapter to the generic
  integration.mcp OAuth type and declares no connection type of its own.

## Repository invariants

- The runtime module imports only public `branespace.plugin_api` contracts and
  the standard library. Never import another plugin or a Core-private module
  from it. Tests may use Core's own code to check conformance.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- It admits only Atlassian's v2 MCP resource, exactly
  `https://mcp.atlassian.com/v2/mcp`, read from
  `https://mcp.atlassian.com/.well-known/oauth-protected-resource/v2/mcp` with
  Core's discovery evidence for exactly that endpoint, naming only the issuer
  `https://auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3`, whose
  authorization, token and registration endpoints are exactly
  `https://auth.atlassian.com/authorize`, `https://auth.atlassian.com/oauth/token`
  and the issuer's `/dcr/register`. Never widen it to other hosts or customer
  sites (`*.atlassian.net`), make the issuer configurable, or admit another
  resource without an owner decision.
- The adapter binds exactly `ai.branespace.integration.mcp.oauth`, owned by
  `ai.branespace.integration.mcp`, and refuses requests for any other type.
  Core offers MCP Connections' generic adapter for the same type too, and that
  adapter does not pin Atlassian; the docs must keep telling users to choose
  Atlassian's adapter in the client-registration review and again for sign-in.
- Under ADR-160, Core checks the two public metadata documents with the
  selected adapter before posting a dynamic registration. Sign-in makes its
  own reviewed adapter selection and repeats the metadata checks.
- This plugin never reads, stores or transmits tokens or client
  registrations. Core's reviewed client setup, vault and OAuth ceremony own
  them.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  Atlassian's tools arrive only through its MCP server and MCP Gateway.
- `CONNECTION_TYPE_DIGEST` pins MCP Connections' declaration of that type. A
  test recomputes it from `../integration.mcp/plugin.json` with Core's own
  code, so a changed declaration fails loudly; the test is skipped only when
  that folder is absent. Any changed manifest or runtime-artifact byte
  requires a new plugin version.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

- The v2 server only, proposed 2026-11-29, awaiting owner confirmation.
  0.1.0 admits only `https://mcp.atlassian.com/v2/mcp`, the URL Atlassian
  documents. The v1 server (`/v1/mcp`, `/v1/sse`) publishes no RFC 9728
  document, so Core cannot discover its sign-in; its own issuer,
  `https://mcp.atlassian.com`, is refused. The flat-list URL
  `/v2/mcp?tools=all` cannot be used because Core admits no query string in
  an OAuth endpoint.
- Exactly one endpoint, proposed 2026-11-29, awaiting owner confirmation. The
  protected-resource document must be the one read from
  `https://mcp.atlassian.com/.well-known/oauth-protected-resource/v2/mcp`,
  with Core's discovery evidence for the endpoint
  `https://mcp.atlassian.com/v2/mcp`. A document without that evidence, read
  from another URI, or reached through a descendant endpoint such as
  `/v2/mcp/` is refused, as Salesforce and Linear bind their endpoints.
- An exact issuer and exact endpoints, proposed 2026-11-29, awaiting owner
  confirmation. The issuer is pinned as Atlassian served it on 27 and 29
  November 2026, and its endpoints are pinned exactly rather than allowed
  anywhere under `https://auth.atlassian.com/`, Atlassian's shared sign-in
  host. If Atlassian changes any of them, sign-in fails closed until a new
  version; Core would need a new client registration for a new issuer anyway.
  The issuer metadata may come from any of Core's three RFC 8414 and OpenID
  Connect candidates for that issuer.
- A public client without a secret, proposed 2026-11-29, awaiting owner
  confirmation. The generic MCP with OAuth type declares no secret
  requirement, and this plugin adds none. The documented setup is Core's
  reviewed RFC 7591 registration of a native public client ("Register and
  use this client"), because Atlassian's metadata advertises dynamic
  registration, public clients (`none`) and PKCE `S256`. Atlassian also
  advertises Client ID Metadata Documents, which the Shell uses when the
  client is not customized; the README calls that path untried.
- Permissions, proposed 2026-11-29, awaiting owner confirmation. The adapter
  adds no scope rule: pinning Atlassian's 40 advertised scopes would refuse
  its real document whenever Atlassian adds an app. The README recommends
  **Request specific permissions** with Atlassian's advertised list kept as
  filled in. The browser review combines named defaults with current challenge
  scopes (or the advertised scopes when none are challenged). The actual
  initial grant can be narrower than this reviewed request.
- OAuth only, proposed 2026-11-29, awaiting owner confirmation. Atlassian's
  admin-enabled API-token sign-in for the MCP server is not used.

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

Core's virtual environment has no ruff; use one on `PATH`. Tests use
Atlassian's captured public metadata; none may contact Atlassian or use real
credentials. Never register a client with, sign in to, or create anything in
an Atlassian site from an automated check. Live account checks are manual, on
the user's own Atlassian account. Report exactly what was and was not run.
