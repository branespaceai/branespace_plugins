# AGENTS.md - Neon integration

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
- Once chosen, the adapter admits only Neon's own protected resource, exactly
  `https://mcp.neon.tech/mcp`, discovered from exactly that Server URL and
  read from its RFC 9728 location, naming exactly one issuer,
  `https://mcp.neon.tech`, and that issuer's exact authorization endpoint
  `https://mcp.neon.tech/api/authorize`, token endpoint
  `https://mcp.neon.tech/api/token` and advertised registration endpoint
  `https://mcp.neon.tech/api/register`. Never widen it to other hosts or
  paths, make the resource or issuer configurable, or admit a second issuer.
- The generic type declares no secret, which Core's reviewed client setup
  requires. Never add a `client_secret` requirement or a confidential-client
  path.
- This plugin never reads, stores or transmits tokens, client metadata or
  registration responses. Core's vault, client setup and OAuth ceremony own
  them.
- OAuth only. No API-key path and no REST client: ADR-159 v1 excludes them.
  Neon's tools arrive only through its MCP server and MCP Gateway.
- `CONNECTION_TYPE_DIGEST` is Core's digest of MCP Connections' MCP with OAuth
  declaration. A test recomputes it from `../integration.mcp/plugin.json` with
  Core's code, so a change there fails loudly; follow it with a new version of
  this plugin. Any changed manifest or runtime-artifact byte requires a new
  plugin version once published.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Scope choices

Each choice states its status. Change an accepted choice only with the owner.

- Setup uses Branespace's public client metadata document, which Neon's
  metadata accepts; nothing is registered at Neon. The adapter is chosen
  under **Sign-in preferences**. Proposed 2026-12-05, awaiting owner
  confirmation.
- The README's setup ticks **Customize the client or limit account
  permissions** and requests Neon's `read` scope as a fixed limit. Neon's code
  treats a request naming no scope as `read write` and preselects writes, and
  with writes and every category Neon lists 143 tools, more than MCP Gateway
  0.1.8's limit of 128, so the default setup would publish no tools unless
  the user narrows the grant on Neon's page. A `read` grant lists 60 tools, of
  which MCP Gateway 0.1.8 represents 15. Proposed 2026-12-05, awaiting owner
  decision.
- The Server URL takes no query: Core refuses one in an OAuth Server URL, and
  a test pins that refusal for Neon's URL options. Neon's read-only, project,
  category, Postgres role and secrets choices are made on Neon's authorization
  page instead. Proposed 2026-12-05, awaiting owner confirmation.
- The adapter also pins the discovered endpoint, the connection's Server URL,
  to exactly `https://mcp.neon.tech/mcp`, and the protected-resource
  document's source URI to exactly
  `https://mcp.neon.tech/.well-known/oauth-protected-resource/mcp`, as
  Linear's does. Core's resource/endpoint fence alone admits the Server URL
  with a trailing slash and every path below it, and a 401 challenge may name
  any document location; tests pin Core's admission and the adapter's refusal.
  Core attaches this discovery evidence at client setup and at sign-in. Neon's
  recorded 401 challenge names that location. The adapter does not pin scopes.
  Proposed 2026-12-05, awaiting owner confirmation.
- Endpoints are compared exactly. The normalizer checks the connection-type
  declaration digest as well as the type id, as defense in depth; Core already
  enforces it. Proposed 2026-12-05, awaiting owner confirmation.
- Public text repeats Neon's advice to use its MCP server for development and
  testing only and never with production databases, lists the tools that
  change or delete data, says that each call needs approval with its exact
  arguments, tells users to approve SQL calls one at a time with **Allow
  once**, and says that uncertain outcomes are never retried. Proposed
  2026-12-05, awaiting owner confirmation.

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

Core's virtual environment has no ruff; use one on `PATH`. Tests use Neon's
captured public metadata; none may contact Neon or use real credentials. Never
register a client, sign in or call a tool at Neon from an automated check.
Live account checks are manual, on the user's own Neon account and a project
with test data only. Report exactly what was and was not run.
