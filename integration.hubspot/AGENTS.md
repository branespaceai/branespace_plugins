# AGENTS.md — HubSpot integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-28 response-cookie amendment. Read the Core
   `.github/SECURITY.md` before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. The original demo is historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It admits only HubSpot's own protected resource,
  issuer and endpoints under `https://mcp.hubspot.com`. Never widen it to other
  hosts, make the issuer configurable, or alter a document it admits.
- This plugin never reads, stores or transmits the client secret or tokens.
  Core's vault and OAuth ceremony own them; the manifest names only the
  `client_secret` requirement.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  HubSpot's tools arrive only through its MCP server and MCP Gateway.
- A changed connection-type declaration changes `CONNECTION_TYPE_DIGEST`; the
  test recomputes it. Any changed manifest or runtime-artifact byte requires a
  new plugin version.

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
```

Tests use HubSpot's captured public metadata; none may contact HubSpot or use
real credentials. Live account checks are manual, on the user's own HubSpot
connector. Report exactly what was and was not run.
