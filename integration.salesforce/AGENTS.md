# AGENTS.md - Salesforce integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-28 response-cookie amendment. Read the Core
   `.github/SECURITY.md` before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes and rehearsal scripts are historical input, not
   authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- One connection is exactly one hosted server: the protected resource is an
  exact URL under `https://api.salesforce.com/platform/mcp/v1/`, with one or two
  segments after an optional `sandbox/`, and it equals the discovered endpoint.
  Never admit a namespace ancestor.
- Keep the pairing rule: a `/v1/sandbox/` resource names only
  `https://test.salesforce.com`; every other resource names only
  `https://login.salesforce.com`. Never widen the issuers. Never admit My
  Domain, Experience Cloud or a configurable issuer without an owner decision.
- The scopes the protected resource asks for, from `scopes_supported` or a
  challenge, always include `mcp_api` and never go beyond `mcp_api` and
  `refresh_token`. Core itself adds `offline_access` when background refresh
  is allowed. Authorization and token endpoints are exactly the issuer's
  `/services/oauth2/authorize` and `/services/oauth2/token`.
- The README registers the client with `--default-scope mcp_api
  --allowed-scope mcp_api`. Core names and caps the requested scopes only when
  the registration has a default scope; without one it requests no scopes and
  accepts any grant (found 2026-12-04). With one, a token response whose
  `scope` names anything else fails sign-in (`scope_changed`), so the README's
  Postman pre-check requests exactly the scopes Core will request.
- This plugin never reads, stores or transmits the consumer secret or tokens.
  Core's vault and OAuth ceremony own them; the manifest names only the
  `client_secret` requirement.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  Salesforce's tools arrive only through its hosted MCP server and MCP Gateway.
- A changed connection-type declaration changes `CONNECTION_TYPE_DIGEST`; the
  test recomputes it. Any changed manifest or runtime-artifact byte requires a
  new plugin version.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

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

Tests use Salesforce's captured public metadata; none may contact Salesforce or
use real credentials. Never sign in to or create anything in a Salesforce org
from an automated check. Live org checks are manual, on the user's own External
Client App. Report exactly what was and was not run.
