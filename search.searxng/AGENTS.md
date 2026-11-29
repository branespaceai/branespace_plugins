# AGENTS.md - SearXNG search provider

## Read for the task

1. Read `README.md`, `plugin.json` and the directly affected source and tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For contract or authority changes, read the Core `docs/adr/README.md`, then
   Accepted ADR-148 (`web.search.v1`). Read the Core `.github/SECURITY.md`
   before changing the transport, destinations or egress classification.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. Recheck SearXNG facts against https://docs.searxng.org and the source
   commit cited in the README before changing them.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard
  library. Never import another plugin or a Core-private module.
- Registration and import are inert: no network and no connection access.
- One `POST` per search to the configured instance's `/search` endpoint with
  exactly the form fields `q` and `format=json`. No retry, redirect, proxy or
  second request; error bodies are never read.
- Plain HTTP goes only to literal loopback (`localhost` is pinned to
  `127.0.0.1`); every other host needs HTTPS with Python's default certificate
  and host name verification. The parent and the child check destinations with
  the same rules; keep them identical (`tests/test_http_transport.py`).
- The connection holds only `base_url`. It has no secret; adding one is a scope
  change for the owner.
- The answer is built only from result titles and snippets. Results stay
  untrusted evidence; never fetch result URLs.
- Data egress stays declared as `external_provider`: every query reaches the
  instance's search engines.
- Every file stays printable ASCII with LF, at most 1,000 lines; at most 15
  entries per directory. Any changed manifest or runtime-artifact byte
  requires a new plugin version.

## Scope choices (accepted by the owner on 2026-11-28)

These twelve were proposed on 2026-11-27 and kept unchanged; each is accepted
by the owner on 2026-11-28. The 2026-11-28 fix round corrected text only and
added no new choice.

1. Destinations: plain HTTP only to `localhost`, `127.0.0.1` or `[::1]`, as in
   `provider.vllm`; HTTPS to any other host, so a public or remote self-hosted
   instance is possible. A literal copy of the vLLM rule would refuse every
   remote instance. HTTP to a private network address is refused.
2. The base URL may carry a path prefix (SearXNG's NGINX example uses
   `/searxng`); an optional trailing `/search` is accepted.
3. Default address `http://127.0.0.1:8888`: SearXNG's default port and the
   documentation's container example.
4. `POST` with a form body rather than `GET` (SearXNG documents both), so the
   query is not part of a URL that web servers and proxies commonly log.
5. Authority: `cloud_api` provider class with `external_provider` egress, as
   for Brave, for every configured address, including a local instance.
6. Failure mapping as in `search.brave`; 403 maps only to `access_denied`,
   which with SearXNG most often means `json` is missing from
   `search.formats`. An invalid address fails with `provider_failed` before
   sending, not `transport_failed`, because Core treats that code as an
   uncertain outcome.
7. A source needs a valid URL, a title and a non-empty snippet; the answer is
   `title` and snippet per source. SearXNG's `answers`, `infoboxes`,
   `suggestions` and `corrections` are ignored.
8. Queries are limited to 2,048 characters (this plugin's own bound; SearXNG
   documents none) and must not be blank.
9. Non-ASCII characters in result URLs are percent-encoded as UTF-8 outside the
   host; results with a non-ASCII host are skipped.
10. One service target, `searxng-search-v1`, advertised as `available`.
11. No `language`, `categories`, `engines`, `safesearch` or `pageno` parameter
    is sent; the instance's defaults apply.
12. The request keeps urllib's default `User-Agent` and does not imitate a
    browser, so instances with SearXNG's limiter enabled refuse it.

## Core limitations (stated, not changed)

- `CapabilityProviderFailure` carries only a closed code, and the Shell shows a
  generic message per code, so "JSON output is disabled" cannot be named.
  Proposal: let a provider declare a small closed set of content-free reason
  identifiers per failure code in its manifest, with static help text that the
  Shell shows next to the code.
- The Agent tool authority declares one provider class and egress class per
  provider, so a local and a public instance get the same classification.
  Proposal: allow a connection-bound provider to declare a closed mapping from
  validated connection settings to an egress class that Core evaluates when it
  derives the grant scope.
- With two or more ready independent web-search providers (for example Brave
  Search and this one) and no search from the chat model's own provider, Core's
  onboarding cannot build the default Agent profile
  (`branespace/app/services/onboarding/agent_tool_selection.py`, lines 102-105).
  It has been reported to Core; do not work around it in this plugin.
- The native app installs only its bundled starter plugins
  (`branespace/app/runtime/desktop/catalog.py`), so this plugin reaches users
  only through a Registry (ADR-176) or explicit `--plugin-source-root`
  development installs.

## Unverified

- No run against a real SearXNG instance. The JSON field names come from
  SearXNG's source at the commit cited in the README; the documentation does
  not describe them.
- Disposable Core homes (scratch SQLite, no network) ran the README's
  `branespace plugins` and `connections` commands: install, enable and
  activate (also without `ai.branespace.core.tools` installed), then
  `connections create` with only `base_url` and `default-set`. Core's runtime
  loader registered the provider, authority, options resolver and contract
  without errors. No compatibility check, Profile binding, Web Shell screen or
  Agent Run went through Core.
- Behavior behind reverse proxies, with HTTP/2-only servers, or with the
  limiter enabled.
- Native Windows execution of the transport.
