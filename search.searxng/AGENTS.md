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
- Failure codes are definite or uncertain. Only `timeout` and
  `transport_failed` are reported as an unknown outcome. They cover a
  deadline that passes after a claimed child was handed the frame, even when
  the child answered meanwhile; a connection that fails with an error after
  it was established; a child that exits abnormally after it was handed the
  frame; the instance's 408 and 504; an interim 1xx status; an answer cut
  short of its length or chunked framing; and a 2xx answer that only the
  connection's close ended and that does not decode. Every other code is
  definite: the instance gave a final answer, or no request byte left the
  process. Definite does not mean that the search did not run on the
  instance's engines: a 5xx, a redirect (such as a 303 after a POST, or
  SearXNG's answer to an external bang) or a 200 that is not usable SearXNG
  output can follow a search that ran.
  - A status outside the map, a non-integer status and any redirect are
    `provider_failed`, through the child's `F` result byte: the instance gave
    its final answer, so the outcome is not unknown.
  - An interim 1xx status other than 100 is `transport_failed`: http.client
    skips only 100 Continue, so a 102 or 103 ends the read while the instance
    may still run the query. So is an answer cut short of its
    `Content-Length`: `read1` returns `b""` at the end of the stream without
    raising, so `read_body` raises `IncompleteRead` while `response.length`
    is still positive, as http.client itself does for a cut chunked body.
  - Only the connection's close ends a 2xx body without a valid
    `Content-Length` or chunked framing (none sent, an invalid value, or
    headers cut before it), and a cut body ends the same way, a ragged TLS
    close included. So the child's success frame carries `P` when the
    declared length (0 included) was reached or the chunked terminator
    arrived, and `C` when only the close ended the body; a failure frame
    carries `-`. The parent refuses any other flag as `provider_failed`, as
    it does a bad status or length, and passes `end_proven` on. A body that
    does not decode as UTF-8 JSON is `transport_failed` when its end was not
    proven and `provider_failed` when it was. A decoded document of the
    wrong shape stays `provider_failed`: a cut cannot leave a whole JSON
    object. One cut stays unseen: http.client reads a lone leading "0" left by
    a cut inside a zero-padded chunk size or Content-Length as a real zero, so
    that cut counts as a proven end. nginx, Go, h11 and Envoy do not pad
    sizes, and the plugin does not override http.client's private parsing for
    this.
  - A destination either check refuses is `provider_failed`: the parent's
    `_require_searxng_url` raises it, and the child's `require_url` failure
    writes `F`. Neither check's rules change.
  - The child sets `ConnectionState.established` only after the TCP connect
    and the TLS handshake return, through `HTTPConnection` and
    `HTTPSConnection` subclasses installed by `HTTPHandler` and
    `HTTPSHandler` subclasses. The HTTPS handler is built without arguments,
    so Python's default verifying context and host name check are unchanged.
    http.client writes no request byte before `connect()` returns, so an
    `OSError` before the flag, timeouts included (a refused or unreachable
    connection, a failed TLS handshake such as an untrusted certificate,
    which urllib raises as `URLError`), is `provider_unavailable`, and any
    other error before it is `provider_failed`. After the flag a timeout is
    `timeout` and anything else `transport_failed`, including a
    `BaseException` that escapes to the child's `main()`.
  - The parent's pre-dispatch failures (an invalid timeout or frame, a failed
    pipe or spawn) are `provider_failed`. So is a spawn that stalls past the
    deadline: the frame is the child's only copy of the request, it is
    written only to a child that `acquire_until` claimed before the deadline,
    and a child that starts later is killed and reaped without being sent it
    (the late-spawn tests check that its only `communicate` call carries no
    input). A deadline that passes between the claim and the write is
    `provider_failed` for the same reason.
  - A connection attempt that stalls until the deadline is still `timeout`.
    The child's socket timeout equals the whole budget but starts later than
    the parent's deadline clock, so the parent kills the child first and
    cannot see whether a connection was established.
- The connection holds only `base_url`. It has no secret; adding one is a scope
  change for the owner.
- The answer is built only from result titles and snippets. Results stay
  untrusted evidence; never fetch result URLs.
- Data egress stays declared as `external_provider`: every query reaches the
  instance's search engines.
- When two or more independent web-search providers are ready and the chat
  model's own provider has no search, Core's onboarding leaves Web search out
  of the default Agent profile, as ADR-148 describes (Core e93ea2777,
  2026-11-30; it used to fail to build that profile). The plugin never works
  around Core's tool selection.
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

2026-12-05 correction to choice 6: the failure mapping no longer follows
`search.brave`. A redirect, including SearXNG's answer to an external bang,
and a status outside the map are `provider_failed`, not `transport_failed`;
a refused or unreachable connection, or a failed TLS handshake, is
`provider_unavailable`. The transport's own destination checks now refuse
with `provider_failed` as well, as the provider's address check already did.
See the failure-code invariant above.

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
- The native app bundles only its starter plugins
  (`branespace/app/runtime/desktop/catalog.py`), so this plugin reaches users
  through the official Registry (ADR-176), installed from the Web Shell's
  Plugins Manager, or through explicit `--plugin-source-root` development
  installs.

## Unverified

- No run against a real SearXNG instance. The JSON field names come from
  SearXNG's source at the commit cited in the README; the documentation does
  not describe them.
- Disposable Core homes (scratch SQLite, no network) ran the README's
  `branespace plugins` and `connections` commands: install, enable and
  activate (also without `ai.branespace.core.tools` installed), then
  `connections create` with only `base_url` and `default-set`. Core's runtime
  loader registered the provider, authority, options resolver and contract
  without errors. No compatibility check, Profile binding or Agent Run went
  through Core. On 2026-12-06 build 9's Web Shell installed it from the
  Registry, saved a connection through its Connections screen and kept that
  connection across the 0.1.0 to 0.2.0 update; no search ran.
- Behavior behind reverse proxies, with HTTP/2-only servers, or with the
  limiter enabled.
- Native Windows execution of the transport.
