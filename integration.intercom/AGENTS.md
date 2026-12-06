# AGENTS.md - Intercom integration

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
  Intercom's US server `https://mcp.intercom.com/mcp` naming only
  `https://mcp.intercom.com`, and its EU server
  `https://mcp.eu.intercom.com/mcp` naming only
  `https://mcp.eu.intercom.com`. Each resource must be discovered from
  exactly its own Server URL and read from its own RFC 9728 location. Each
  issuer must name its own exact `/authorize` and `/token` endpoints, and its
  `/register` endpoint when advertised. Never mix the regions, widen the
  adapter to other hosts or paths, make a resource or issuer configurable, or
  admit another issuer.
- The generic type declares no secret, which Core's reviewed client setup
  requires. Never add a `client_secret` requirement or a confidential-client
  path, although Intercom's issuers also list secret-based client
  authentication.
- This plugin never reads, stores or transmits tokens, client metadata or
  registration responses. Core's vault, client setup and OAuth ceremony own
  them.
- OAuth only. No access-token path and no REST client: ADR-159 v1 excludes
  them. Intercom's tools arrive only through its hosted MCP servers and MCP
  Gateway.
- `CONNECTION_TYPE_DIGEST` is Core's digest of MCP Connections' MCP with OAuth
  declaration. A test recomputes it from `../integration.mcp/plugin.json` with
  Core's code, so a change there fails loudly; follow it with a new version of
  this plugin. Any changed manifest or runtime-artifact byte requires a new
  plugin version once published.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

Each choice states its status. Change an accepted choice only with the owner.

- Intercom's issuers do not accept client metadata documents, so setup uses
  Core's reviewed dynamic registration of a public native client, with this
  plugin's adapter checking both documents before the registration is sent,
  and again at sign-in. The README has the user request the two scopes
  Intercom names, `mcp operator`: Core adds the challenge's scopes to every
  named request, and a registration answer naming a scope that was not
  requested would be refused. Proposed 2026-12-05, awaiting owner
  confirmation.
- One adapter admits both regions, because `register` declares exactly one
  adapter and each region has its own issuer. Each resource is pinned to its
  own issuer, and tests pin the refusal of every cross-region mix. Intercom's
  MCP server does not serve AU-hosted workspaces, and its older `/sse`
  endpoints are refused. Proposed 2026-12-05, awaiting owner confirmation.
- Intercom describes no sandbox or test mode, so the README tells users to
  connect a workspace whose conversations and contacts they may send to
  their selected model, and to select read tools only for the manual test.
  Proposed 2026-12-05, awaiting owner confirmation.
- Public text lists the tools that publish articles, write notes, send
  feedback, use Operator credits or apply Fin Operator proposals, says that
  each call needs approval with its exact arguments, tells users to approve
  such calls one at a time with **Allow once**, and says that uncertain
  outcomes are never retried. Proposed 2026-12-05, awaiting owner
  confirmation.
- The adapter also pins the discovered endpoint, the connection's Server
  URL, to exactly the resource the document names, and the document's source
  URI to that resource's own RFC 9728 location,
  `https://mcp.intercom.com/.well-known/oauth-protected-resource/mcp` or
  `https://mcp.eu.intercom.com/.well-known/oauth-protected-resource/mcp`, as
  Linear's does. Core's resource/endpoint fence alone admits each Server URL
  with a trailing slash and every path below it, and a 401 challenge may name
  any document location, the other region's among them; tests pin Core's
  admission and the adapter's refusal. Core attaches this discovery evidence
  at client setup and at sign-in. The 5 December probe read both documents at
  those locations, and the EU server's recorded 401 challenge names its own;
  the US challenge text was not kept. The adapter does not pin scopes.
  Proposed 2026-12-05, awaiting owner confirmation.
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

Core's virtual environment has no ruff; use one on `PATH`. Tests use
Intercom's captured public metadata; none may contact Intercom or use real
credentials. Never register a client, sign in or call a tool at Intercom from
an automated check. Live checks are manual, on the user's own Intercom
workspace, with read tools only. Report exactly what was and was not run.
