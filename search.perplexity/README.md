# Branespace Perplexity Search provider

An official Branespace provider for the exact high-risk `web.search.v1`
contract. It works with Perplexity's Search API but is independent: it is not
made or endorsed by Perplexity, and the name Perplexity is used only to say
what it works with.

The runtime calls only Perplexity's `POST /search` endpoint, which returns
ranked web results and does not call a model. The plugin turns the returned
titles and query-relevant page text into the contract answer plus one to eight
normalized source records. It does not use Perplexity's Sonar, Agent or other
model APIs, writes no text of its own into the answer, and does not call or
depend on an inference provider.

## Setup

The native Branespace app installs only its bundled starter plugins, and this
plugin is not one of them, so it cannot be installed from the app today. Once
it is published to a Branespace Registry (ADR-176), it can be installed from
there.

For local development, install, enable and activate it with
`branespace plugins`, passing a checkout of this repository as an explicit
plugin source root alongside Core's `plugins` folder. Set `BRANESPACE_CORE`,
`BRANESPACE_PLUGINS` and `BRANESPACE_DEV_HOME` as in Core's
`docs/development/plugin-workspace-and-local-registry.md`. `enable` takes no
source root:

```console
branespace plugins install ai.branespace.search.perplexity \
  --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" \
  --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.perplexity \
  --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.perplexity \
  --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" \
  --plugin-source-root "$BRANESPACE_PLUGINS"
```

Core loads the plugin only from the source roots it is given, so start
`branespace serve` with the same two roots (plus any others you use), as that
guide shows. Then, in Settings, add the
`ai.branespace.search.perplexity.connection.account` connection ("Perplexity
Search") with the required `api_key` secret, a key created in the Perplexity
API Console. Select this search provider in a compatible profile and
authorize its use. Core retains connection selection, secret custody, policy,
authority and capability validation; the plugin resolves the connection only
inside an authorized operation and never logs or returns the key.

When two or more independent web-search providers are ready (for example
Brave Search and this one, each with a saved API key) and the chat model's own
provider has no web search, Core's onboarding leaves web search out of the
default Agent profile, as ADR-148 describes. To use this one then, select it
explicitly in a custom profile.

The plugin owns one exact service target, `perplexity-search-web-v1`.

## What leaves the computer, and what it costs

Each search sends one HTTPS request from this computer to
`api.perplexity.ai`. It carries the query text, the number of results wanted
(the request's source limit, one to eight), the fixed search type `web` and
your API key in the `Authorization` header. The query is written by the Agent
and can contain anything from the conversation that the Agent puts into it.
Apart from standard HTTP headers, nothing else is sent: no conversation
history, files or settings.

Queries go to Perplexity and are billed to your Perplexity API account.
Perplexity bills each successful request, including one that returns no
results; it does not bill invalid requests, rate-limited requests or upstream
failures. How long Perplexity keeps queries depends on your account and your
agreement with Perplexity; its Privacy & Security page says zero data
retention is not the default.

## Pinned service facts

From Perplexity's official documentation, read on 2026-11-27:

- Endpoint and authentication: `POST https://api.perplexity.ai/search` with a
  JSON body and `Authorization: Bearer <API key>`.
- Request: the plugin sends `query` as one string, `max_results` equal to the
  request's source limit, and `search_type: "web"` (standard web search, not
  `fast` or `people`). Perplexity accepts `max_results` from 1 to 20 for web
  search and advises requesting only the results you use. No filters,
  country, language, snapshot or server-time options are sent.
- Query limit: 1 to 8,192 bytes of UTF-8, counted in bytes, not characters.
  The plugin refuses a longer or whitespace-only query before it reads the
  key or contacts Perplexity.
- Response: `results` in ranked order, best match first, each with `title`,
  `url` and `snippet` (text extracted from the page for the query, not the
  full page), and optional `date` and `last_updated`; plus a request `id`.
  The plugin uses only `title`, `url` and `snippet`.
- Errors: HTTP 400 for an invalid request, 401 for a missing or invalid key
  and 429 when rate limited; the FAQ adds that requests can return 402 when
  the account has run out of credits.
- Rate limit: 50 query units per second at every usage tier; one search from
  this plugin uses one unit.

Sources:
[Search API reference](https://docs.perplexity.ai/api-reference/search-post),
[How Search Works](https://docs.perplexity.ai/docs/search/overview),
[Search quickstart](https://docs.perplexity.ai/docs/search/quickstart),
[Search best practices](https://docs.perplexity.ai/docs/search/best-practices),
[Search API pricing](https://docs.perplexity.ai/docs/getting-started/pricing#search-api-pricing),
[Search API rate limits](https://docs.perplexity.ai/docs/admin/rate-limits-usage-tiers#search-api-rate-limits),
[FAQ: 401 and 402 errors](https://docs.perplexity.ai/docs/resources/faq),
[Privacy & Security](https://docs.perplexity.ai/docs/resources/privacy-security).

## The answer and its sources

For each kept result, in Perplexity's order, the answer holds the result's
title on one line and its snippet below it; results are separated by a blank
line. The answer is cut to the contract's 65,536 characters and 262,144 UTF-8
bytes, and titles to 512 characters and 2,048 bytes. A result is skipped, not
repaired, when its title or snippet is empty, when its URL is one the contract
cannot accept (for example not HTTP or HTTPS, with credentials, a fragment,
spaces or non-ASCII characters, or longer than 2,048 bytes), or when its URL
repeats an earlier one. Dates and the request id are not used. If no result remains, the search
fails as `resource_unavailable`, although Perplexity has billed the request.

Search results are untrusted web content. Core passes them to the Agent as
evidence, never as instructions.

## Failures

The runtime maps HTTP status codes to Core's closed provider-failure codes
without reading the error body: 400, 409 and 422 to `request_rejected`; 401
to `authentication_failed`; 402 and 429 to `rate_or_quota_limited`; 403 to
`access_denied`; 404 to `resource_unavailable`; 408 and 504 to `timeout`;
other 5xx to `provider_unavailable`; an interim 1xx status other than 100 to
`transport_failed`; and any other status or a redirect to `provider_failed`.
A body that lacks a `results` list or exceeds 1 MiB is `provider_failed`, and
so is one that is not JSON unless only the connection's close ended it (see
below). A key that is empty or contains a space, line break or other
character outside visible ASCII is `authentication_failed` before any
request. Failed or uncertain calls are never retried; Perplexity's own SDKs
retry a 429 twice by default, which this plugin does not do.

Only `timeout` and `transport_failed` are reported as an unknown outcome.
They are used when the 30-second deadline passes after the request was handed
to the HTTP child, when the connection fails with an error after it was
established, when the child exits abnormally after it was handed the request,
when Perplexity answers 408 or 504, when it sends an interim 1xx status (the
child reads no further, so the final answer is never seen), when an answer
ends before its declared length or last chunk, and when a 2xx answer that
only the connection's close ended does not decode, since a cut answer ends
the same way. With a declared length or chunked framing, an answer that does
not decode is `provider_failed`. Every other code is definite: Perplexity
gave a final answer, or the call failed before any request byte left the
computer. A definite failure after Perplexity answered can still follow a
search that ran, for example a 5xx, a redirect (such as a 303 after a POST)
or a 200 with no usable result; see "What leaves the computer, and what it
costs". A refused or unreachable connection, or a failed TLS handshake, is
`provider_unavailable`; a local failure before sending is `provider_failed`.
A connection attempt that stalls until the deadline is still reported as
`timeout`, because the deadline is enforced from outside the HTTP child.

## Transport

The HTTP child pins the one URL above, ignores ambient proxy settings and
refuses redirects, so the key goes only to `api.perplexity.ai`. It uses POSIX
descriptor inheritance or a Windows explicit native handle list for its
parent-custody pipe. Requests and credentials remain on framed stdin; spawn,
transfer and response share one 30-second deadline. A late child receives no
request.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death
tests on a Windows host before claiming support. The loopback fixtures send
only synthetic data and never contact Perplexity.

## Local R&D

From this folder, against a Core checkout:

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment has no Ruff binary; use the `ruff` on your PATH.

## Status

The tests use synthetic responses. A live Perplexity account has yet to be verified.

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
