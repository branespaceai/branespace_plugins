# AGENTS.md - Cloudflare API integration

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
- Once chosen, the adapter admits only the Cloudflare API server's protected
  resource, exactly `https://mcp.cloudflare.com/mcp`, discovered from exactly
  that Server URL and read from its RFC 9728 location, naming exactly one
  issuer, `https://mcp.cloudflare.com`, and that issuer's exact `/authorize`,
  `/token` and advertised `/register` endpoints. Never widen it to other
  hosts or paths, make the resource or issuer configurable, or admit a
  second issuer.
- The generic type declares no secret, which Core's reviewed client setup
  requires. Never add a `client_secret` requirement or a confidential-client
  path.
- This plugin never reads, stores or transmits tokens, client metadata or
  registration responses. Core's vault, client setup and OAuth ceremony own
  them.
- OAuth only. No Cloudflare API-token path and no REST client: ADR-159 v1
  excludes them. Cloudflare's tools arrive only through its MCP server and MCP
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

- The display name is **Cloudflare API**, so it is not confused with
  `ai.branespace.provider.cloudflare`, **Cloudflare Workers AI**. Proposed
  2026-12-05, awaiting owner confirmation.
- The adapter admits only the account-wide Cloudflare API server,
  `https://mcp.cloudflare.com/mcp`. Cloudflare's product-specific servers
  have their own hosts and issuers and are refused. Proposed 2026-12-05,
  awaiting owner confirmation.
- Setup uses Branespace's public client metadata document, the Shell's
  default when the issuer advertises `client_id_metadata_document_supported`.
  The adapter is therefore chosen only under **Sign-in preferences**, and it
  checks both documents before the authorization page opens. Proposed
  2026-12-05, awaiting owner confirmation.
- The README leaves permissions to Cloudflare's consent page and recommends
  its **Read only** template for a first test. It explains that the
  challenge's `user:read account:read` only reads the user and lists
  accounts, that a named request becomes a fixed limit Core enforces, and
  that MCP Gateway has no scope step-up. It also says that a named request
  needs automatic refresh allowed: Cloudflare adds `offline_access` to every
  grant, Core adds it to the request only when refresh is allowed, and Core
  accepts no grant beyond its request. Proposed 2026-12-05, awaiting owner
  confirmation.
- The adapter also pins the discovered endpoint, the connection's Server URL,
  to exactly `https://mcp.cloudflare.com/mcp`, and the protected-resource
  document's source URI to exactly
  `https://mcp.cloudflare.com/.well-known/oauth-protected-resource/mcp`, as
  Linear's does. Core's resource/endpoint fence alone admits the Server URL
  with a trailing slash and every path below it, and a 401 challenge may name
  any document location; tests pin Core's admission and the adapter's refusal.
  Core attaches this discovery evidence at client setup and at sign-in.
  Cloudflare's recorded 401 challenge names that location. The adapter does
  not pin scopes. Proposed 2026-12-05, awaiting owner confirmation.
- Endpoints are compared exactly. The normalizer checks the connection-type
  declaration digest as well as the type id, as defense in depth; Core already
  enforces it. Proposed 2026-12-05, awaiting owner confirmation.
- Public text says that `execute` runs code calling any API operation the
  grant allows, says that each call needs approval with its exact arguments,
  tells users to read the code and approve such calls one at a time with
  **Allow once**, and says that uncertain outcomes are never retried. Proposed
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

Core's virtual environment has no ruff; use one on `PATH`. Tests use
Cloudflare's captured public metadata; none may contact Cloudflare or use real
credentials. Never register a client, sign in or call a tool at Cloudflare
from an automated check. Live account checks are manual, on the user's own
Cloudflare account. Report exactly what was and was not run.
