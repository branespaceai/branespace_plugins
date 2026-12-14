# AGENTS.md - Webflow integration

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
- Once chosen, the adapter admits only Webflow's own protected resource,
  exactly `https://mcp.webflow.com/mcp`, discovered from exactly that Server
  URL and read from its RFC 9728 location, naming exactly one issuer,
  `https://mcp.webflow.com`, and that issuer's exact authorization endpoint
  `https://mcp.webflow.com/oauth/authorize`, token endpoint
  `https://mcp.webflow.com/oauth/token` and advertised registration endpoint
  `https://mcp.webflow.com/oauth/register`. Never widen it to other hosts or
  paths, make the resource or issuer configurable, or admit a second issuer.
- The generic type declares no secret, which Core's reviewed client setup
  requires. Never add a `client_secret` requirement or a confidential-client
  path.
- This plugin never reads, stores or transmits tokens, client metadata or
  registration responses. Core's vault, client setup and OAuth ceremony own
  them.
- OAuth only. No site-token path and no REST client: ADR-159 v1 excludes
  them. Webflow's tools arrive only through its MCP server and MCP Gateway.
- `CONNECTION_TYPE_DIGEST` is Core's digest of MCP Connections' MCP with OAuth
  declaration. A test recomputes it from `../integration.mcp/plugin.json` with
  Core's code, so a change there fails loudly; follow it with a new version of
  this plugin. Any changed manifest or runtime-artifact byte requires a new
  plugin version once published.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

Each choice states its status. Change an accepted choice only with the owner.

- Webflow's issuer does not accept client metadata documents, so setup uses
  Core's reviewed dynamic registration of a public native client, with this
  plugin's adapter checking both documents before the registration is sent,
  and again at sign-in. Permissions are chosen on Webflow's page; Webflow's
  metadata names no scope. Proposed 2026-12-05, awaiting owner confirmation.
- Only Webflow's main server is admitted. Its EU server,
  `https://mcp.eu.webflow.com/mcp` with its own issuer, and its beta server,
  `https://mcp.webflow.com/beta/mcp`, are refused; tests pin both refusals,
  the EU one over that server's captured documents. Admitting the EU server as a second
  exact pair is an owner decision. Proposed 2026-12-05, awaiting owner
  decision.
- The adapter also pins the discovered endpoint, the connection's Server URL,
  to exactly `https://mcp.webflow.com/mcp`, and the protected-resource
  document's source URI to exactly
  `https://mcp.webflow.com/.well-known/oauth-protected-resource/mcp`, as
  Linear's does. Core's resource/endpoint fence alone admits the Server URL
  with a trailing slash and every path below it, and a 401 challenge may name
  any document location; tests pin Core's admission and the adapter's refusal.
  Core attaches this discovery evidence at client setup and at sign-in.
  Webflow's recorded 401 challenge names that location. The adapter does not
  pin scopes. Proposed 2026-12-05, awaiting owner confirmation.
- Endpoints are compared exactly. The normalizer checks the connection-type
  declaration digest as well as the type id, as defense in depth; Core already
  enforces it. Proposed 2026-12-05, awaiting owner confirmation.
- Public text says Webflow has no sandbox and tells users to authorize only a
  test site, lists the tools that publish, delete, run custom code, change
  access or deploy, says that one Webflow tool covers many actions, that each
  call needs approval with its exact arguments, tells users to approve such
  calls one at a time with **Allow once**, and says that uncertain outcomes
  are never retried. Proposed 2026-12-05, awaiting owner confirmation.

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

Core's virtual environment has no ruff; use one on `PATH`. Tests use Webflow's
captured public metadata; none may contact Webflow or use real credentials.
Never register a client, sign in or call a tool at Webflow from an automated
check. Live account checks are manual, on the user's own Webflow account and a
test site only. Report exactly what was and was not run.
