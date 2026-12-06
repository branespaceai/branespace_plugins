# Branespace Tavily Search provider

An independent Branespace provider for Core's exact high-risk `web.search.v1`
contract, backed by Tavily's Search API. This plugin is not made or endorsed by
Tavily. It is an R&D candidate, version 0.2.0, and it has not been run against a
live Tavily account: its tests use synthetic responses shaped like Tavily's
documented ones and never contact Tavily.

## What it does

The plugin owns one exact service target, `tavily-search-basic-v1`. For each
authorized search it sends one request to Tavily's Search endpoint and returns
the contract answer plus one to eight normalized source records. It does not
call or depend on an inference provider.

- **Sources.** Tavily's ranked `results`, in Tavily's order. A result is used
  only when its URL is a valid HTTP(S) URL without credentials or fragment and
  it has a non-empty title and non-empty `content`. Duplicate URLs (after
  normalization) are dropped, and at most the requested number of sources is
  returned.
- **Answer.** For each returned source, in the same order: its title on one
  line, then Tavily's extracted passages from that page (Tavily's `content`
  field, which separates passages with ` [...] `). The answer is bounded to the
  contract's 65,536 characters and 262,144 UTF-8 bytes; titles to 512
  characters and 2,048 bytes.
- **Not used.** The plugin never requests Tavily's generated answer and never
  requests raw page content. It also requests no images or favicons, and it
  ignores scores, dates, usage figures and request ids. If a response carries
  any of these anyway, they are discarded.

The answer is built from passages, not from Tavily's generated answer, to keep
provenance clear: each passage is text Tavily extracted from the page listed
beside it, so every part of the answer traces to one listed source. Tavily's
generated answer is written by a model at Tavily from several results, and the
response does not say which source supports which statement. This choice, and
the others in `AGENTS.md`, are proposed and await the owner's confirmation.

## What leaves the computer and where it goes

Each search is one HTTPS `POST` to `https://api.tavily.com/search`, carrying:

- the query the Agent wrote for this search, unchanged. It can contain words
  from your conversation, because the Agent composes it;
- your Tavily API key, as `Authorization: Bearer <key>`;
- these fixed options: `search_depth: "basic"`, `chunks_per_source: 3`,
  `max_results` equal to the requested source limit (1 to 8),
  `topic: "general"`, `auto_parameters: false`, `include_answer: false`,
  `include_raw_content: false`, `include_images: false` and
  `include_favicon: false`.

Nothing else from Branespace is sent: no conversation history, Profile, Memory,
files or other connection data. As with any HTTPS request, Tavily also sees the
standard HTTP headers (including a `Python-urllib` user agent) and your network
address. The Tavily pages cited below do not say how long Tavily keeps queries;
Tavily's own terms and privacy policy govern that.

## Cost

Every search spends Tavily API credits from your Tavily account. According to
Tavily's credits page, a basic-depth search costs 1 API credit and an
advanced-depth search 2. The plugin pins `search_depth: "basic"` and
`auto_parameters: false`, because with automatic parameters Tavily may switch a
search to the advanced depth. Failed or uncertain calls are never retried.
Tavily also applies per-plan rate and usage limits.

## Setup

The native Branespace app installs only its bundled starter plugins, so this
plugin cannot be installed from the app today. Once it is published to a
Branespace Registry (ADR-176), it can be installed from that Registry.

For local development, follow Core's
`docs/development/plugin-workspace-and-local-registry.md`. In a clean home,
finish first-run onboarding first: that guide says not to run manual
`plugins` commands before it. Then, with the variables the guide sets, install,
enable and activate this plugin with `branespace plugins`, passing Core's
`plugins` folder and the root of this plugins repository as explicit source
roots:

```console
branespace plugins install ai.branespace.search.tavily --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.tavily --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.tavily --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the source of the
`ai.branespace.core.tools` steward that owns the `web.search.v1` contract;
like Core's other contract stewards, it is never installed. Without that root
Core rejects the provider (`runtime loading unavailable`), and without this
repository's root Core finds no active `web.search` provider.

Then, in Settings, add a **Tavily Search** connection
(`ai.branespace.search.tavily.connection.account`) with the required **API
key** secret, select Tavily Search as the Web-search provider in a compatible
Profile and authorize its exact `web.search` grant. Core retains connection
selection, secret custody, policy, authority, and capability validation; the
plugin resolves the key only inside an authorized operation and never logs,
stores or returns it.

Under ADR-148, the standard Agent profile uses the chat model provider's own
Web-search route when it has one. Otherwise it uses an independent search
provider only when exactly one is ready. When two or more are ready (for
example Brave Search and Tavily Search), onboarding leaves Web search out of
the default Agent profile. To use Tavily Search next to another ready
independent provider, select it explicitly in a custom Profile.

## Limits and failures

- Blank queries, and queries of 1,500 characters or more, are refused before
  the key is read or anything is sent. Tavily's search best practices say to
  keep queries under 1,500 characters; its API reference documents no hard
  limit.
- Core already refuses to save an empty key or one with leading or trailing
  whitespace. A stored key that is otherwise not a valid Bearer token (RFC 6750
  characters; for example one with an embedded space, quote or non-ASCII
  character) fails as `authentication_failed` before anything is sent. The key
  is never trimmed or rewritten.
- HTTP statuses: 400, 409 and 422 are `request_rejected`; 401
  `authentication_failed`; 403 `access_denied`; 404 `resource_unavailable`;
  429 (rate limit), 432 (key or plan limit), 433 (pay-as-you-go limit) and 434
  (flex-tier capacity) `rate_or_quota_limited`; 408 and 504 `timeout`; other
  5xx `provider_unavailable`; an interim 1xx status other than 100
  `transport_failed`; any other status, and any redirect, `provider_failed`.
  Error bodies are never read.
- Only `timeout` and `transport_failed` are reported as an unknown outcome.
  They are used when the 30-second deadline passes after the request was
  handed to the HTTP child, when the connection fails with an error after it
  was established, when the child exits abnormally after it was handed the
  request, when Tavily answers 408 or 504, when it sends an interim 1xx
  status (the child reads no further, so the final answer is never seen),
  when an answer ends before its declared length or last chunk, and when a
  2xx answer that only the connection's close ended does not decode, since a
  cut answer ends the same way. With a declared length or chunked framing,
  an answer that does not decode is `provider_failed`. Every other code is
  definite: Tavily gave a final answer, or the call failed before any request
  byte left the computer. A definite failure after Tavily answered can still
  follow a search that ran and spent API credits, for example a 5xx, a
  redirect (such as a 303 after a POST) or a 200 with no usable result; see
  Cost. A refused or unreachable connection, or a failed TLS handshake, is
  `provider_unavailable`; a local failure before sending is
  `provider_failed`. A connection attempt that stalls until the deadline is
  still reported as `timeout`, because the deadline is enforced from outside
  the HTTP child.
- A response without a `results` array is `provider_failed`; a response with
  no usable result is `resource_unavailable`. The plugin never falls back to
  Tavily's generated answer.

The HTTP child uses POSIX descriptor inheritance or a Windows explicit native
handle list for its parent-custody pipe. Requests and credentials remain on
framed stdin; spawn, transfer, and response share one 30-second deadline.
Responses over 1 MiB and redirects are refused, and ambient proxy settings are
ignored. A late child receives no request, and failed or uncertain calls are
never retried.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death tests
on a Windows host before claiming support. The loopback fixtures send only
synthetic data and never contact Tavily.

## Service facts and sources

Pinned on 2026-11-27 from Tavily's current documentation:

- [Search endpoint](https://docs.tavily.com/documentation/api-reference/endpoint/search):
  `POST https://api.tavily.com/search` with a Bearer API key; the request
  options used above (`max_results` 0 to 20, `chunks_per_source` 1 to 3 and
  available at the basic depth); the response's `results` with `title`, `url`
  and `content`; and error statuses 400, 401, 422, 429, 432, 433, 434 and 500.
- [API credits](https://docs.tavily.com/documentation/api-credits): 1 credit
  per basic search, 2 per advanced search.
- [Rate limits](https://docs.tavily.com/documentation/rate-limits): requests
  per minute per plan, shared by all of an account's keys.
- [Search best practices](https://docs.tavily.com/documentation/best-practices/best-practices-search):
  keep queries under 1,500 characters.

Tavily documents no API version header, so the endpoint's shapes may change
without a version change.

## Local R&D tests

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

Core's virtual environment ships no Ruff binary; use the `ruff` on `PATH`.

Find this search provider in the [Branespace Registry](https://registry.branespace.ai).

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
