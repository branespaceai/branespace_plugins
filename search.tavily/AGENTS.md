# AGENTS.md - Tavily Search provider

## Read for the task

1. Read `README.md`, `plugin.json`, `catalog.json`, both runtime modules and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. This provider implements Core's exact `web.search.v1` contract under
   Accepted ADR-148. Read the Core `.github/SECURITY.md` before changing
   anything about credentials, egress, external effects or the HTTP child
   process.
4. Treat `plugin.json`, the runtime modules and the executable tests as the
   implementation truth. `search.brave` is the template this plugin mirrors;
   it is a pattern, not authority for this plugin. Plugins never import each
   other.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27. Each choice below was
proposed on 2026-11-27 and accepted by the owner on 2026-11-28. A later choice
is marked "proposed <date>, awaiting owner confirmation" until the owner
confirms it here. Version 0.1.0 is an R&D candidate and has not been run
against a live Tavily account.

- One exact service target, `tavily-search-basic-v1`: Tavily's Search
  endpoint at the basic depth, 1 API credit per search. No advanced, fast or
  ultra-fast target, and none of Tavily's Extract, Crawl, Map or Research
  endpoints. (Accepted by the owner on 2026-11-28.)
- The contract answer is built from each result's `content` passages, title
  first, in Tavily's rank order (the `search.brave` layout). Tavily's
  generated answer is never requested (`include_answer: false`) and is
  ignored if present. Reason: it is model output with no per-source
  attribution, while every passage belongs to exactly one listed source, and
  the plugin then depends on no second model. (Accepted by the owner on
  2026-11-28.)
- Raw page content is never requested (`include_raw_content: false`) and
  never read. Images and favicons are not requested. (Accepted by the owner
  on 2026-11-28.)
- `search_depth: "basic"` and `auto_parameters: false` are pinned so Tavily
  cannot raise the cost to 2 credits. `chunks_per_source: 3` and
  `topic: "general"` are pinned (both are Tavily's defaults) so a changed
  default cannot change the answer's shape. (Accepted by the owner on
  2026-11-28.)
- `max_results` equals the contract's requested source limit (1 to 8), with
  no over-fetching. A result dropped for an invalid URL (including any URL
  with a fragment, as in `search.brave`), an empty title or an empty passage
  leaves fewer sources, never a second request. (Accepted by the owner on
  2026-11-28.)
- Queries of 1,500 characters or more are refused before the key is read,
  following Tavily's best-practices guidance; Tavily documents no hard limit
  and no word limit, so the plugin sets none. (Accepted by the owner on
  2026-11-28.)
- The stored key must be an RFC 6750 Bearer token (b64token characters).
  Otherwise the call fails as `authentication_failed` before any network
  request; the key is never trimmed. Core already refuses to save an empty or
  padded key, so in practice the check catches interior characters; the
  leading and trailing whitespace cases stay as defensive tests. (Accepted by
  the owner on 2026-11-28.)
- HTTP 432, 433 and 434 (Tavily's key or plan, pay-as-you-go and flex-tier
  limits) map to `rate_or_quota_limited`. The plugin never sends
  `max_age_hours`, the option behind 434, so 434 is not expected. (Accepted
  by the owner on 2026-11-28.)

## Repository invariants

- The runtime imports only Core's public `branespace.plugin_api` web-search
  contract and provider-failure modules: no other plugin and no inference
  provider.
- One HTTP child per search. One allowed URL, pinned in both parent and
  child; POST only; no redirects; no ambient proxy; urllib's default TLS
  verification; one 30-second absolute deadline; a 1 MiB response limit;
  error bodies never read; no automatic retry.
- Failure codes are definite or uncertain. Only `timeout` and
  `transport_failed` are reported as an unknown outcome. They cover a
  deadline that passes after a claimed child was handed the frame, even when
  the child answered meanwhile; a connection that fails with an error after
  it was established; a child that exits abnormally after it was handed the
  frame; Tavily's 408 and 504; an interim 1xx status; an answer cut short of
  its length or chunked framing; and a 2xx answer that only the connection's
  close ended and that does not decode. Every other code is definite: Tavily
  gave a final answer, or no request byte left the process. Definite does
  not mean that the search did not run or spent no credits: a 5xx, a
  redirect (such as a 303 after a POST) or a 200 with no usable result can
  follow a search that ran.
  - A status outside the map, a non-integer status and any redirect are
    `provider_failed`, through the child's `F` result byte: Tavily gave its
    final answer, so the outcome is not unknown. Tavily's own 432 to 434 stay
    `rate_or_quota_limited`.
  - An interim 1xx status other than 100 is `transport_failed`: http.client
    skips only 100 Continue, so a 102 or 103 ends the read while Tavily may
    still run the request. So is an answer cut short of its `Content-Length`:
    `read1` returns `b""` at the end of the stream without raising, so
    `read_body` raises `IncompleteRead` while `response.length` is still
    positive, as http.client itself does for a cut chunked body.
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
  - The child sets `ConnectionState.established` only after the TCP connect
    and the TLS handshake return, through `HTTPConnection` and
    `HTTPSConnection` subclasses installed by `HTTPHandler` and
    `HTTPSHandler` subclasses. The HTTPS handler is built without arguments,
    so urllib's default verifying context and hostname check are unchanged.
    http.client writes no request byte before `connect()` returns, so an
    `OSError` before the flag, timeouts included (a refused or unreachable
    connection, a failed TLS handshake, which urllib raises as `URLError`),
    is `provider_unavailable`, and any other error before it is
    `provider_failed`. After the flag a timeout is `timeout` and anything
    else `transport_failed`, including a `BaseException` that escapes to the
    child's `main()`.
  - The parent's pre-dispatch failures (an invalid timeout or frame, a failed
    pipe or spawn) are `provider_failed`. So is a spawn that stalls past the
    deadline: the frame is the child's only copy of the request and the key,
    it is written only to a child that `acquire_until` claimed before the
    deadline, and a child that starts later is killed and reaped without
    being sent it (the late-spawn tests check that its only `communicate`
    call carries no input). A deadline that passes between the claim and the
    write is `provider_failed` for the same reason.
  - A connection attempt that stalls until the deadline is still `timeout`.
    The child's socket timeout equals the whole budget but starts later than
    the parent's deadline clock, so the parent kills the child first and
    cannot see whether a connection was established.
- Secrets come only through the connection's `api_key` requirement and Core's
  vault, never in settings, logs, errors, fixtures or tests. Tests never
  contact Tavily.
- Printable ASCII and LF only, at most 15 entries per directory and 1,000
  lines per file, enforced by `tests/test_repository_contract.py`.
- When two or more independent Web-search providers are ready and the chat
  model's own provider has no search, Core's onboarding leaves Web search out
  of the default Agent profile, as ADR-148 describes (Core e93ea2777,
  2026-11-30; it used to stop with `runtime_composition_unavailable`). The
  plugin never works around Core's tool selection.
