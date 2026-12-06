# Branespace Linkup Search provider

An independent Branespace provider for Core's exact high-risk `web.search.v1`
contract, backed by Linkup's Search API. This plugin works with Linkup. It is
not made or endorsed by Linkup, and the name Linkup is used only to say what
it works with. Version 0.1.0 has not been run against a live Linkup account:
its tests use synthetic responses shaped like Linkup's documented ones and
never contact Linkup.

## What it does

The plugin owns one exact service target, `linkup-search-fast-v1`. For each
authorized search it sends one request to Linkup's `/v1/search` endpoint at
the `fast` depth with the `searchResults` output type, and returns the
contract answer plus one to eight normalized source records. It does not call
or depend on an inference provider.

- **Sources.** Linkup's ranked `results`, in Linkup's order. Image results
  are never used. Any other result is used only when its URL is one the
  contract accepts (HTTP or HTTPS, without credentials, a fragment, spaces or
  non-ASCII characters, at most 2,048 bytes) and both `name` and `content`
  are not empty. Duplicate URLs (after normalization) are dropped, and at
  most the requested number of sources is returned.
- **Answer.** For each returned source, in the same order: its `name` on one
  line, then its `content` snippet, which Linkup says its models cut from the
  page to the parts relevant to the query. The answer is cut to the
  contract's 65,536 characters and 262,144 UTF-8 bytes, and titles to 512
  characters and 2,048 bytes; Linkup documents no fixed snippet size, so a
  very long first snippet could leave later sources listed with little or no
  text.
- **Not used.** The plugin never asks for Linkup's `sourcedAnswer` or
  `structured` output, never uses the `standard` or `deep` depths, and asks
  for no images (`includeImages: false`). It ignores image results,
  favicons and `publishedAt` dates.

The plugin pins `depth: "fast"` rather than `standard`. Linkup calls `fast`
the recommended default for most agentic applications: it passes the query to
Linkup's index as written, with no LLM, no query interpretation and no
scraping. At `standard`, Linkup's agent interprets the query, follows
instructions inside it literally, can scrape one URL the query names, and
uses selected third-party LLMs; both depths cost the same. This choice, and
the others in `AGENTS.md`, are proposed and await the owner's confirmation.

## What leaves the computer and where it goes

Each search is one HTTPS `POST` to `https://api.linkup.so/v1/search`,
carrying:

- the query the Agent wrote for this search, unchanged, as `q`. It can
  contain words from your conversation, because the Agent composes it;
- your Linkup API key, as `Authorization: Bearer <key>`;
- these fixed options: `depth: "fast"`, `outputType: "searchResults"`,
  `maxResults` equal to the requested source limit (1 to 8) and
  `includeImages: false`.

Nothing else from Branespace is sent: no conversation history, Profile,
Memory, files or other connection data. As with any HTTPS request, Linkup
also sees the standard HTTP headers (including a `Python-urllib` user agent)
and your network address. For `fast` searches of time-sensitive queries,
Linkup says it adds the current date to the query.

On data residency, Linkup states that it operates infrastructure in the US,
the EU, Canada and APAC; that by default queries may be processed across
these regions based on load allocation and local processing is not
guaranteed; and that an enterprise agreement can guarantee processing in a
chosen geography. Linkup also states that it is GDPR compliant for customer
data, that a Data Processing Agreement aligned with GDPR Article 28 is
available on request, and that zero data retention is available on request
but not enabled by default. The plugin cannot check any of this; it always
calls `api.linkup.so`.

## Cost

Every successful search is charged to your Linkup account. Linkup's pricing
page lists `searchResults` at the `flash`, `fast` and `standard` depths at
$0.005 per call, whatever `maxResults` is. Linkup says no credit is
subtracted when an error occurs or when nothing relevant is found, and that
an account that has run out of credit gets HTTP 429. Failed or uncertain
calls are never retried.

## Setup

The native Branespace app installs only its bundled starter plugins, so this
plugin cannot be installed from the app today. Once it is published to a
Branespace Registry (ADR-176), it can be installed from that Registry.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets,
install, enable and activate this plugin with `branespace plugins`, passing
Core's `plugins` folder and the root of this plugins repository as explicit
source roots:

```console
branespace plugins install ai.branespace.search.linkup --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.linkup --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.linkup --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the
`ai.branespace.core.tools` steward that owns the `web.search.v1` contract.

Then, in Settings, add a **Linkup Search** connection
(`ai.branespace.search.linkup.connection.account`) with the required **API
key** secret, a key from the Linkup app. Select Linkup Search as the
Web-search provider in a compatible Profile and authorize its exact
`web.search` grant. Core retains connection selection, secret custody,
policy, authority and capability validation; the plugin resolves the key only
inside an authorized operation and never logs, prints, stores or returns it.

Under ADR-148, the standard Agent profile uses the chat model provider's own
Web search when it has one. Otherwise onboarding selects an independent
search provider only when exactly one is ready, and leaves Web search out
when two or more are (Core
`branespace/app/services/onboarding/agent_tool_selection.py`, checked on
2026-12-05). To use Linkup Search next to another ready search provider,
select it explicitly in a custom Profile.

## Limits and failures

- Blank queries are refused before the key is read or anything is sent.
  Linkup documents no maximum query length, so the plugin adds none beyond
  Core's contract, except that a request body over 160 KiB (only reachable
  with a query full of characters JSON must escape) is refused the same way,
  because it could not fit the transport's 256 KiB input frame.
- A stored key that is empty, longer than 4,096 characters, or otherwise not
  a valid Bearer token (RFC 6750 characters; for example one with a space,
  quote or non-ASCII character) fails as `authentication_failed` before
  anything is sent. The key is never trimmed or rewritten.
- HTTP statuses: 400, 409 and 422 are `request_rejected`; 401
  `authentication_failed`; 402 and 429 `rate_or_quota_limited`; 403
  `access_denied`; 404 `resource_unavailable`; 408 and 504 `timeout`; other
  5xx `provider_unavailable`; an interim 1xx status other than 100
  `transport_failed`; any other status, and any redirect, `provider_failed`.
  Error bodies are never read, and a `Retry-After` header is not honored
  because nothing is retried.
- Only `timeout` and `transport_failed` are reported as an unknown outcome.
  They are used when the 30-second deadline passes after the request was
  handed to the HTTP child, when the connection fails with an error after it
  was established, when the child exits abnormally after it was handed the
  request, when Linkup answers 408 or 504, when it sends an interim 1xx
  status (the child reads no further, so the final answer is never seen),
  when an answer ends before its declared length or last chunk, and when a
  2xx answer that only the connection's close ended does not decode, since a
  cut answer ends the same way. With a declared length or chunked framing,
  an answer that does not decode is `provider_failed`. Every other code is
  definite: Linkup gave a final answer, or the call failed before any request
  byte left the computer. A definite failure after Linkup answered can still
  follow a search that ran, for example a 5xx, a redirect (such as a 303
  after a POST) or a 200 with no usable result; see Cost. A refused or
  unreachable connection, or a failed TLS handshake, is
  `provider_unavailable`; a local failure before sending is
  `provider_failed`. A connection attempt that stalls until the deadline is
  still reported as `timeout`, because the deadline is enforced from outside
  the HTTP child.
- Linkup answers HTTP 400 both for an invalid request and when a search
  yields no result. Without reading error bodies the plugin cannot tell them
  apart, so a search that finds nothing is reported as `request_rejected`.
  Linkup does not charge for either.
- Linkup's 429 covers both an exhausted credit balance and too many
  concurrent requests. Linkup documents its 402 two ways: its API reference
  and OpenAPI document say no API key was provided (the answer carries x402
  pay-per-request details), and its errors page says an x402 payment
  signature is missing, invalid or not settled. This plugin always sends an
  API key and never uses x402, so a 402 is unexpected; it is reported as a
  payment limit.
- A response without a `results` array is `provider_failed`; a response with
  no usable text result is `resource_unavailable`.

The HTTP child uses POSIX descriptor inheritance or a Windows explicit native
handle list for its parent-custody pipe. Requests and credentials remain on
framed stdin; spawn, transfer, and response share one 30-second deadline.
Responses over 1 MiB and redirects are refused, and ambient proxy settings
are ignored. A late child receives no request.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death
tests on a Windows host before claiming support. The loopback fixtures send
only synthetic data and never contact Linkup.

## Service facts and sources

Read on 2026-12-05 from Linkup's documentation. None of it has been checked
against a live Linkup account.

- [Search API reference](https://docs.linkup.so/pages/documentation/endpoints/search/reference.md)
  (the OpenAPI document at https://api.linkup.so/v1/openapi.json): the
  endpoint `https://api.linkup.so/v1/search` takes a Bearer-authenticated
  `POST` with the required `q`, `depth` and `outputType`, plus `maxResults`
  (1 to 20, default 10) and `includeImages` (default false); it calls `fast`
  the recommended default for most agentic applications; a `searchResults`
  response holds `results`, each either a `text` result with `name`, `url`,
  `content`, `favicon` and optional `publishedAt`, or an `image` result; 401
  for an invalid or missing key, 402 "No API key provided" with x402 payment
  details, and 429 for a rate limit or insufficient credits.
  Linkup's
  [Tavily migration guide](https://docs.linkup.so/pages/documentation/tutorials/migrating-from-tavily.md)
  shows a search result typed `html` instead of `text`, so the plugin skips
  only results typed `image` rather than requiring `text`.
- [Search overview](https://docs.linkup.so/pages/documentation/endpoints/search/overview.md):
  the four depths; `flash` and `fast` invoke no LLM and add the current date
  to time-sensitive queries; dynamic snippets; `maxResults` does not change
  the price.
- [Fast depth](https://docs.linkup.so/pages/changelog/fast-depth.md) and
  [FAQ](https://docs.linkup.so/pages/faq/faq.md): `fast` for focused
  queries; third-party LLMs only at `standard` and `deep`.
- [Pricing](https://docs.linkup.so/pages/documentation/platform/pricing.md):
  $0.005 per `searchResults` call at `fast`; no charge on errors or when
  nothing is found; HTTP 429 when the account runs out.
- [Errors](https://docs.linkup.so/pages/documentation/platform/errors.md):
  400, 401, 402 (x402), 403, 409, 429, 500 and 504, including 400 for a
  search that yields no result.
- [Rate limits](https://docs.linkup.so/pages/documentation/platform/rate-limits.md):
  10 queries per second per organization.
- [Data processing and privacy](https://docs.linkup.so/pages/security-and-privacy/data-processing-privacy.md):
  the regional and retention statements summarized above.

Linkup documents no API version header beyond the `/v1` path, so the
endpoint's shapes may change without a version change.

## Local development tests

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment ships no Ruff binary; use the `ruff` on `PATH`.

## Status

Version 0.1.0. The tests use synthetic responses and a loopback server; the
plugin has not yet been run against a live Linkup account.

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
