# AGENTS.md - Linear integration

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

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- It admits only Linear's own MCP resource, exactly
  `https://mcp.linear.app/mcp`, read from
  `https://mcp.linear.app/.well-known/oauth-protected-resource/mcp` with
  Core's discovery evidence for exactly that endpoint, naming only the issuer
  `https://mcp.linear.app`, whose authorization, token and registration
  endpoints are under `https://mcp.linear.app/`. Never widen it to other
  hosts, make the issuer configurable, or admit another resource without an
  owner decision.
- The adapter binds exactly `ai.branespace.integration.mcp.oauth`, owned by
  `ai.branespace.integration.mcp`, and refuses requests for any other type.
  Core offers MCP Connections' generic adapter for the same type too, and that
  adapter does not pin Linear; the docs must keep telling users to choose
  Linear's adapter at sign-in.
- The adapter guards sign-in only. Core calls it when it normalizes metadata
  for the sign-in ceremony; Core's client setup reads metadata and posts the
  registration before that, without calling any adapter. Never describe the
  adapter as guarding client registration.
- This plugin never reads, stores or transmits tokens or client
  registrations. Core's reviewed client setup, vault and OAuth ceremony own
  them.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  Linear's tools arrive only through its MCP server and MCP Gateway. Linear's
  API-key and direct-token Bearer options are not used.
- `CONNECTION_TYPE_DIGEST` pins MCP Connections' declaration of that type. A
  test recomputes it from `../integration.mcp/plugin.json` with Core's own
  code, so a changed declaration fails loudly; the test is skipped only when
  that folder is absent. Any changed manifest or runtime-artifact byte
  requires a new plugin version.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

- One server, accepted by the owner on 2026-11-28. 0.1.0 admits only
  `https://mcp.linear.app/mcp`. Linear's own read-only server
  `https://mcp.linear.app/mcp/readonly` (its own resource, advertising only
  `read`), the deprecated `https://mcp.linear.app/sse` and the origin-root
  resource `https://mcp.linear.app` are refused. Admitting the read-only
  server would be a separate versioned change.
- A public client without a secret, accepted by the owner on 2026-11-28. The
  generic MCP with OAuth type declares no secret requirement, and this plugin
  adds none. The documented setup is
  Core's reviewed RFC 7591 registration of a native public client ("Register
  and use this client"), because Linear documents dynamic client
  registration. Linear also advertises Client ID Metadata Documents, which
  the Shell uses when the client is not customized; the README calls that
  path untried.
- Permissions, accepted by the owner on 2026-11-28. The adapter adds no scope
  rule of its own. Linear advertises `read` and `write`; the README
  recommends choosing permissions on Linear's consent page, which offers
  read-only access and team scoping, and lists the untried registration risk
  of that choice.
- Exactly one endpoint, proposed 2026-11-28, awaiting owner confirmation. The
  protected-resource document must be the one read from
  `https://mcp.linear.app/.well-known/oauth-protected-resource/mcp`, with
  Core's discovery evidence for the endpoint `https://mcp.linear.app/mcp`.
  A document without that evidence, read from another URI, or reached
  through a descendant endpoint such as `/mcp/`, `/mcp/readonly` or
  `/mcp/anything` is refused, as Salesforce binds its endpoint.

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

Core's virtual environment has no ruff; use one on `PATH`. Tests use Linear's
captured public metadata; none may contact Linear or use real credentials.
Never register a client with, sign in to, or create anything in a Linear
workspace from an automated check. Live account checks are manual, on the
user's own Linear account. Report exactly what was and was not run.
