# AGENTS.md - Parallel Search provider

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
here. Version 0.1.0 has not been run against a live Parallel account.

- One exact service target, `parallel-search-fast-v1`: Parallel's generally
  available `POST /v1/search` with `mode: "fast"` pinned ($1 per 1,000
  requests). Parallel calls `fast` the recommended default for most agents.
  `turbo` costs the same but supports only English and Japanese queries;
  `basic` and `advanced` cost $5 per 1,000. No `/v1beta` endpoint, no beta
  header, and no Extract, Task, Responses or other API. A second target would
  make Core's standard Agent tool selection ambiguous.
- The Agent's query is the only entry of `search_queries`, unchanged. No
  `objective` is sent: Parallel recommends a goal-style objective next to
  short keyword queries and warns against sending the same text as both, and
  the plugin writes no text of its own. Owner decision: keep this, or send
  queries longer than 200 characters as the `objective` with a separate
  keyword query, which would need text the Agent did not write.
- Parallel documents each keyword query as at most 200 characters, so a
  longer query (counted in Unicode code points) stays refused as
  `request_rejected` before the key is read. Parallel does not say how it
  counts characters or what it does with a longer query. With that bound the
  request body stays far below the transport's 256 KiB frame, so no separate
  body bound is needed; a test pins the largest accepted body with the
  longest accepted key.
- `max_chars_total` is 4,000 characters per requested source. While
  Parallel keeps to that budget, eight sources and their titles fit the
  contract answer and no source loses its excerpts to the bound. The plugin
  enforces no per-source budget of its own; it cuts only the whole answer to
  the contract bound, so a result over budget could leave later sources with
  less text. `advanced_settings.max_results` equals the requested source
  limit (1 to 8), so the charge for results beyond the first 10 never
  applies.
- No fetch policy, source policy, location, `session_id` or `client_model` is
  sent: Search answers from Parallel's index without live page fetches, and
  nothing identifies the model or the task.
- The answer is built from each result's `excerpts`, title first, in
  Parallel's rank order, with excerpts joined by lines holding `...`.
  Results whose optional `title` is `null` or empty are still skipped. Owner
  decision: keep this, or use the result's URL as its title.
- `warnings` are still dropped: the plugin writes no text of its own into the
  answer. `publish_date`, `usage`, `search_id` and `session_id` are ignored.
- HTTP 402 (insufficient credit) and 429 (rate limit or quota) map to
  `rate_or_quota_limited`, as in `search.perplexity`.
- HTTP 408 and 504 stay `timeout`: Core reports a timeout as an unknown
  outcome, and Parallel may already have run and billed a search behind a
  504.
- Failure codes are definite or uncertain. Only `timeout` and
  `transport_failed` are reported as an unknown outcome. They cover a
  deadline that passes after a claimed child was handed the frame, even when
  the child answered meanwhile; a connection that fails with an error after
  it was established; a child that exits abnormally after it was handed the
  frame; Parallel's 408 and 504; an interim 1xx status; an answer cut short
  of its length or chunked framing; and a 2xx answer that only the
  connection's close ended and that does not decode. Every other code is
  definite: Parallel gave a final answer, or no request byte left the
  process. Definite does not mean that the search did not run: a 5xx, a
  redirect (such as a 303 after a POST) or a 200 with no usable result can
  follow a search that ran.
  - A status outside the map, a non-integer status and any redirect are
    `provider_failed`, through the child's `F` result byte: Parallel gave its
    final answer, so the outcome is not unknown.
  - An interim 1xx status other than 100 is `transport_failed`: http.client
    skips only 100 Continue, so a 102 or 103 ends the read while Parallel may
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
- The key travels in the `x-api-key` header and must be 1 to 4,096 visible
  ASCII characters; otherwise the call fails as `authentication_failed`
  before any request. The key is never trimmed.
- Parallel's standard terms allow it to train on inputs and outputs not
  linked to an individual. The plugin cannot opt out; the catalog and README
  disclose it. The EU endpoint `eu.parallel.ai`, which excludes training use
  but accepts only `basic` mode under an enterprise agreement, is not
  supported; adding it would need a second pinned URL, a second mode and an
  owner decision.

## Dated records

- 2026-12-05: an unauthenticated `POST` with an empty JSON object from a
  development machine, with the plugin's default `Python-urllib` user agent
  and no key, was answered by Parallel with HTTP 401 (`No API key
  provided`), so the endpoint was reachable with that user agent; nothing
  authenticated was sent.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard
  library. Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
- One HTTP child per search. The transport pins exactly
  `https://api.parallel.ai/v1/search` in the parent and in the child program;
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

Tests use synthetic responses shaped like Parallel's documented ones; none
may contact Parallel or use a real key. Live account checks are manual, on
the user's own Parallel account. Report exactly what was and was not run.
