# AGENTS.md - Zapier integration

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
   The connection type belongs to MCP Connections: read
   `../integration.mcp/plugin.json` before changing what the adapter names.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs: ADR-159 for Agent tools and ADR-160 with its OAuth
   companion, including the 2026-09-28 response-cookie amendment and the
   2026-09-29 scope-choice amendment. Read the Core `.github/SECURITY.md`
   before changing trust or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Research notes are historical input, not authority.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard library.
  Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
  `register` declares exactly one public-metadata adapter and nothing else.
- The normalizer is pure. It raises `ValueError` on refusal and never raises
  another exception type for bad input. It never alters a document it admits.
- The adapter admits only Zapier's MCP endpoint,
  `https://mcp.zapier.com/api/v1/connect`: the protected resource equals it,
  its document is the one served at
  `https://mcp.zapier.com/.well-known/oauth-protected-resource/api/v1/connect`,
  and it equals the discovered endpoint. Never admit a path above or below it.
- The only issuer is `https://mcp.zapier.com`, read from its RFC 8414 or OpenID
  Connect location. Never widen the issuer, make it configurable or admit
  another Zapier host.
- This plugin never reads, stores or transmits tokens or a client secret.
  Core's vault and OAuth ceremony own them; the plugin declares no connection
  type and names no secret.
- No typed static-bearer tools and no REST client: ADR-159 v1 excludes them.
  Zapier's tools arrive only through its MCP server and MCP Gateway.
- The adapter names MCP Connections' OAuth type by its declaration digest,
  `CONNECTION_TYPE_DIGEST`; a test recomputes it from
  `../integration.mcp/plugin.json`. If that declaration changes, Core stops
  offering this adapter until a new version of this plugin names the new
  digest. Any changed manifest or runtime-artifact byte requires a new plugin
  version.
- Keep the plugin platform-neutral: plain Python and JSON, no OS-specific path,
  process or shell assumption.

## Owner decisions

- **Owner decision 2026-11-29: the plugin attaches its adapter to the generic
  integration.mcp OAuth type and declares no connection type of its own.**
  The adapter names owner `ai.branespace.integration.mcp`, type
  `ai.branespace.integration.mcp.oauth` and that type's 0.1.0 declaration
  digest, and the normalizer refuses a request for any other type or digest.
  MCP Gateway 0.1.7 already serves the generic type. Known consequences,
  stated in the README: the generic type accepts any endpoint; MCP
  Connections' unpinned adapter is always offered beside this one, so the
  pin applies only when the user chooses this adapter; and no adapter checks
  client registration, a Core gap that has been reported, so the user must
  confirm the registration address in the setup review. This decision
  withdraws the "Pinned endpoint setting" proposed on 2026-11-28, since the
  plugin no longer declares the setting.

## Accepted by the owner on 2026-11-28

These choices were proposed on 2026-11-27 while building 0.1.0. The wording
below says what each one controls and what it does not, as corrected after the
2026-11-28 review and the 2026-11-29 move to the generic type.

- **Scope ceiling.** The scopes Zapier's protected resource advertises in
  `scopes_supported` or names in a challenge are always named and never go
  beyond `openid`, `profile` and `email`, exactly what Zapier advertised on
  2026-11-27. An unnamed list or any other scope, `offline_access` included,
  fails sign-in closed until reviewed. The adapter never sees the scopes
  chosen during Web Shell client setup, which Core also requests: **Choose
  permissions on the service's sign-in page** registers and signs in with no
  scope at all (ADR-160's 2026-09-29 amendment), and every scope typed under
  **Requested OAuth scopes** is requested too. Only the README's setup
  instruction covers that choice.
- **Exact endpoints.** The issuer's authorization, token and, when advertised,
  registration endpoints are exactly `/oauth/authorize`,
  `/api/v1/oauth/token` and `/api/v1/oauth/register` on
  `https://mcp.zapier.com`, not any path on that origin as HubSpot's adapter
  allows. A moved endpoint fails sign-in closed until reviewed, when the user
  has chosen this adapter. Core's client setup sends its probe, reads both
  metadata documents and registers before any adapter is chosen, so the
  registration pin cannot stop a registration request; it stops only the
  sign-in that would follow.
- **Public client only.** The generic type names no secret, so Branespace is
  always a public client, and Core's Web Shell dynamic registration (RFC
  7591, `none` client authentication, PKCE S256) is the path the README uses.
  The plugin never asks for a Zapier connection token or a server URL that
  contains one.

## Proposed 2026-11-28, awaiting owner confirmation

These choices were added in the 2026-11-28 review round. They are not owner
decisions.

- **Issuer scopes.** The issuer's `scopes_supported`, when present, names no
  scope beyond `openid`, `profile` and `email`. Core adds `offline_access` to
  a refresh-enabled sign-in when the issuer lists it, so a listed
  `offline_access`, or any other scope, fails sign-in closed until reviewed.
  An absent or empty list is admitted; Core then adds nothing.
- **Named sign-in permissions.** The README tells the user to choose
  **Request specific permissions** with exactly `email openid profile` during
  client setup, and never **Choose permissions on the service's sign-in
  page**, which leaves Zapier alone to decide what it grants.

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

Tests use Zapier's captured public metadata and Core's own manifest code; one
reads `../integration.mcp/plugin.json` and is skipped when that folder is
absent. None may contact Zapier or use real credentials. Never sign in to,
register a client with or create anything at Zapier from an automated check.
Live account checks are manual, on the user's own Zapier account. Report
exactly what was and was not run.
