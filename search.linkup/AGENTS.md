# AGENTS.md - Linkup Search provider

## Read for the task

1. Read `README.md`, `plugin.json`, `catalog.json`, both runtime modules and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. This provider implements Core's exact `web.search.v1` contract under
   Accepted ADR-148. Read the Core `.github/SECURITY.md` before changing
   anything about credentials, egress, external effects or the HTTP child
   process.
4. Treat `plugin.json`, the runtime modules and the executable tests as the
   implementation truth. `search.tavily` and `search.perplexity` are the
   templates this plugin mirrors; they are patterns, not authority for this
   plugin. Plugins never import each other.

## Scope choices (proposed 2026-12-05, awaiting owner confirmation)

The owner approved building this plugin on 2026-12-05. Each choice below is
proposed 2026-12-05, awaiting owner confirmation, until the owner confirms it
here. Version 0.1.0 has not been run against a live Linkup account.

- One exact service target, `linkup-search-fast-v1`: Linkup's
  `POST /v1/search` with `depth: "fast"` and `outputType: "searchResults"`
  pinned ($0.005 per call). No Fetch, Research, Extract or Tasks endpoint. A
  second target would make Core's standard Agent tool selection ambiguous.
- `fast` rather than `standard`, although both cost the same. Linkup calls
  `fast` the recommended default for most agentic applications. At `fast`
  the query reaches Linkup's index as written: no LLM, no query
  interpretation, no scraping. At `standard` Linkup's agent interprets the
  query, follows instructions inside it literally, can scrape one URL the
  query names, and uses selected third-party LLMs, which would let words in
  an Agent-written query steer what Linkup fetches. Owner decision: keep
  `fast`, or switch to `standard` for multi-topic queries.
- The answer is built from each result's `content` snippet, `name` first, in
  Linkup's rank order. `sourcedAnswer`, `structured`,
  `structuredOutputSchema`, inline citations and images are never requested;
  image results, favicons and `publishedAt` are never read. Results are
  excluded by the `image` type rather than required to be `text`, because
  Linkup's OpenAPI types text results `text` while its Tavily migration guide
  shows `html`.
- `maxResults` equals the contract's requested source limit (1 to 8); Linkup
  says the price per call does not depend on it. A dropped result (an image,
  invalid URL, empty name or content) leaves fewer sources, never a second
  request.
- `maxTokensPerSnippet` is not sent: Linkup calls it a best-effort bound that
  some sources may exceed, so it cannot guarantee the contract answer bound,
  and the plugin cuts the answer to that bound instead. Owner decision: send
  a per-snippet budget (for example 1,000 tokens) to make later sources less
  likely to be cut.
- HTTP 400 stays `request_rejected`, even though Linkup also answers 400 when
  a search yields no result: error bodies are never read, so the two cannot
  be told apart. Linkup charges for neither.
- HTTP 402 stays `rate_or_quota_limited`, with 429 (out of credit, or too
  many concurrent requests), as in `search.perplexity`. Linkup documents 402
  two ways: its Search API reference and OpenAPI document
  (https://api.linkup.so/v1/openapi.json, read 2026-12-05) say "No API key
  provided" and return x402 payment details in a `payment-required` header,
  while its errors page says an x402 payment signature is missing, invalid or
  not settled. The plugin always sends a key (an invalid or missing key is
  documented as 401) and never uses x402, so a 402 is unexpected; it is
  reported as the payment limit its name describes. Owner decision: keep
  this, or report 402 as `authentication_failed` or `provider_failed`.
- HTTP 408 and 504 stay `timeout`: Core reports a timeout as an unknown
  outcome, and Linkup may already have run the search behind a 504.
- Failure codes are definite or uncertain. Only `timeout` and
  `transport_failed` are reported as an unknown outcome. They cover a
  deadline that passes after a claimed child was handed the frame, even when
  the child answered meanwhile; a connection that fails with an error after
  it was established; a child that exits abnormally after it was handed the
  frame; Linkup's 408 and 504; an interim 1xx status; an answer cut short of
  its length or chunked framing; and a 2xx answer that only the connection's
  close ended and that does not decode. Every other code is definite: Linkup
  gave a final answer, or no request byte left the process. Definite does
  not mean that the search did not run: a 5xx, a redirect (such as a 303
  after a POST) or a 200 with no usable result can follow a search that ran.
  - A status outside the map, a non-integer status and any redirect are
    `provider_failed`, through the child's `F` result byte: Linkup gave its
    final answer, so the outcome is not unknown.
  - An interim 1xx status other than 100 is `transport_failed`: http.client
    skips only 100 Continue, so a 102 or 103 ends the read while Linkup may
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
- The key travels as `Authorization: Bearer <key>` and must be 1 to 4,096
  characters of RFC 6750 token syntax (letters, digits, `-._~+/`, then
  optional trailing `=`); otherwise the call fails as `authentication_failed`
  before any request. The key is never trimmed.
- Linkup documents no query length limit, so the plugin adds none beyond the
  contract. A JSON body over 160 KiB, reachable only with escape-heavy
  queries, is refused as `request_rejected` before the key is read, rather
  than failing later as `provider_failed` at the transport's 256 KiB frame
  bound.
- Regional processing and zero data retention are account-level agreements
  with Linkup; the plugin always calls `api.linkup.so` and has no setting for
  them.

## Dated records

- 2026-12-05: an unauthenticated `POST` with an empty JSON object from a
  development machine, with the plugin's default `Python-urllib` user agent
  and no key, was answered by Linkup with HTTP 400 (`VALIDATION_ERROR`
  naming `q`, `depth` and `outputType`), so the endpoint was reachable with
  that user agent and validated the body before the key; nothing
  authenticated was sent.
- 2026-12-05: Linkup's Search API reference
  (https://docs.linkup.so/pages/documentation/endpoints/search/reference.md)
  and OpenAPI document (https://api.linkup.so/v1/openapi.json) describe 402
  as "Payment Required - No API key provided", with x402 payment details in
  the `payment-required` header, and 401 as an invalid or missing key. The
  errors page
  (https://docs.linkup.so/pages/documentation/platform/errors.md) describes
  402 as an x402 payment signature that is missing, invalid or not settled.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard
  library. Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
- One HTTP child per search. The transport pins exactly
  `https://api.linkup.so/v1/search` in the parent and in the child program;
  POST only; no redirects; no ambient proxy; urllib's default TLS
  verification; one 30-second absolute deadline; a 1 MiB response limit;
  error bodies never read; no automatic retry. Only a failure that may have
  sent the request is `timeout` or `transport_failed`.
- The API key comes only from the connection's `api_key` secret through
  Core's vault. It never appears in settings, logs, standard streams, errors,
  process arguments, fixtures or tests;
  `tests/test_secret_custody_logging.py` runs real transport calls with every
  logger at DEBUG and both streams captured to prove it.
- No runtime string carries the plugin version; the tests check that the
  runtime holds no copy of the manifest version.
- Any changed manifest or runtime-artifact byte requires a new plugin version.
- Printable ASCII and LF only, at most 15 entries per directory and 1,000
  lines per file, enforced by `tests/test_repository_contract.py`.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun
the exact scenario and the smallest relevant tests. Before any command
expected to exceed 10 minutes, explain why and obtain explicit approval.
Enter release qualification only with the user's explicit approval of its
scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

Tests use synthetic responses shaped like Linkup's documented ones; none may
contact Linkup or use a real key. Live account checks are manual, on the
user's own Linkup account. Report exactly what was and was not run.
