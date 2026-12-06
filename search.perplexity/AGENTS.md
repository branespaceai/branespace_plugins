# AGENTS.md - Perplexity Search provider

## Read for the task

1. Read `README.md`, `plugin.json`, the two runtime modules and the directly
   affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only
   the governing Accepted ADR-148 (`web.search.v1`) and its current
   amendments. Read the Core `.github/SECURITY.md` before changing trust,
   secrets, networking or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. `search.brave` is the template this plugin mirrors; it is a pattern,
   not authority for this plugin.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27 and accepted each
choice below on 2026-11-28. A later choice is marked "proposed <date>,
awaiting owner confirmation" until the owner accepts it here.

- One exact service target, `perplexity-search-web-v1`: Perplexity's Search
  API, `POST https://api.perplexity.ai/search`, with `search_type: "web"`
  pinned. Fast Search and People Search are not offered. A second target
  would make Core's standard Agent tool selection ambiguous. ADR-148 says the
  ambiguous role is then left out, but Core currently stops onboarding with
  `runtime_composition_unavailable` instead, and a second ready independent
  provider, such as Brave Search, causes the same failure (README, known
  limitation). That is a Core issue; do not work around it here.
- 2026-12-05 correction to the record above: since Core e93ea2777
  (2026-11-30), onboarding leaves the ambiguous role out, as ADR-148 says,
  instead of stopping with `runtime_composition_unavailable`. The README's
  known limitation is gone. A second target would still make the selection
  ambiguous, so the plugin keeps one.
- `max_results` equals the request's source limit (one to eight), following
  Perplexity's advice to request only the results you use. There is no
  larger candidate pool, so a skipped result can leave fewer sources.
- One query string per request: no query arrays, filters, country, language,
  snapshot or server-time options.
- The answer holds only returned text: each kept result's title and snippet,
  in Perplexity's order. `date`, `last_updated` and the request `id` are not
  used.
- HTTP 402 (out of credits) maps to `rate_or_quota_limited`, in addition to
  the template's status mapping.
- 2026-12-05 correction to the record above: apart from 402, the mapping no
  longer follows the template's. A status outside the map and a redirect are
  `provider_failed`, not `transport_failed`, and a connection that was never
  established is `provider_unavailable`; see the failure-code invariant
  below.
- A key outside visible ASCII (empty, or with a space, line break or control
  character) is refused as `authentication_failed` before any request.
- Results with a URL the contract cannot accept, including one with a
  fragment, are skipped, not repaired.
- No Sonar or Agent API and no Perplexity SDK (its clients retry 429s by
  default). No retries of any kind.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard
  library. Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
- The transport pins exactly `https://api.perplexity.ai/search` in the parent
  and in the child program. Never make it configurable, follow redirects or
  use ambient proxies, and keep urllib's default TLS verification.
- Failure codes are definite or uncertain. Only `timeout` and
  `transport_failed` are reported as an unknown outcome. They cover a
  deadline that passes after a claimed child was handed the frame, even when
  the child answered meanwhile; a connection that fails with an error after
  it was established; a child that exits abnormally after it was handed the
  frame; Perplexity's 408 and 504; an interim 1xx status; an answer cut
  short of its length or chunked framing; and a 2xx answer that only the
  connection's close ended and that does not decode. Every other code is
  definite: Perplexity gave a final answer, or no request byte left the
  process. Definite does not mean that the search did not run or was not
  billed: a 5xx, a redirect (such as a 303 after a POST) or a 200 with no
  usable result can follow a search that ran.
  - A status outside the map, a non-integer status and any redirect are
    `provider_failed`, through the child's `F` result byte: Perplexity gave
    its final answer, so the outcome is not unknown.
  - An interim 1xx status other than 100 is `transport_failed`: http.client
    skips only 100 Continue, so a 102 or 103 ends the read while Perplexity
    may still run the request. So is an answer cut short of its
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
- The API key comes only from the connection's `api_key` secret through
  Core's vault. It never appears in settings, logs, errors, fixtures or tests.
- Never retry a failed or uncertain call.
- Any changed manifest or runtime-artifact byte requires a new plugin version.
- Files are printable ASCII with LF line endings, at most 1,000 lines each and
  at most 15 entries per directory; `tests/test_repository_contract.py`
  checks this.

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

Tests use synthetic responses shaped like Perplexity's documented ones; none
may contact Perplexity or use a real key. Live account checks are manual, on
the user's own Perplexity account. Report exactly what was and was not run.
