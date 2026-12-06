# Branespace Parallel Search provider

An independent Branespace provider for Core's exact high-risk `web.search.v1`
contract, backed by the Search API of Parallel (Parallel Web Systems). This
plugin works with Parallel. It is not made or endorsed by Parallel, and the
name Parallel is used only to say what it works with. Version 0.1.0 has not
been run against a live Parallel account: its tests use synthetic responses
shaped like Parallel's documented ones and never contact Parallel.

## What it does

The plugin owns one exact service target, `parallel-search-fast-v1`. For each
authorized search it sends one request to Parallel's generally available
`/v1/search` endpoint in `fast` mode and returns the contract answer plus one
to eight normalized source records. It does not call or depend on an
inference provider.

- **Sources.** Parallel's ranked `results`, in Parallel's order. A result is
  used only when its URL is one the contract accepts (HTTP or HTTPS, without
  credentials, a fragment, spaces or non-ASCII characters, at most 2,048
  bytes), its `title` is not empty and it has at least one non-empty excerpt.
  Parallel's `title` is optional and may be `null`; such a result is skipped,
  because the contract needs a title and the plugin writes none of its own.
  Duplicate URLs (after normalization) are dropped, and at most the requested
  number of sources is returned.
- **Answer.** For each returned source, in the same order: its title on one
  line, then its excerpts, separated by lines holding `...`. Parallel
  describes an excerpt as a focused portion of page content relevant to the
  search, optimized for LLM consumption. The plugin asks Parallel for at most
  4,000 excerpt characters per requested source (`max_chars_total`); while
  Parallel keeps to that budget, eight sources and their titles fit the
  contract's 65,536 characters and 262,144 UTF-8 bytes. The plugin enforces
  no per-source budget of its own: it cuts the whole answer to those bounds,
  and titles to 512 characters and 2,048 bytes, so a result over budget could
  leave later sources with less text.
- **Not used.** The plugin never sends an `objective`, `session_id`,
  `client_model`, source policy, fetch policy or location, and never uses
  Parallel's other APIs. It ignores `publish_date`, `warnings`, `usage`,
  `search_id` and `session_id`.

The Agent's query becomes the request's one keyword query, unchanged.
Parallel recommends a separate goal-style `objective` with one to three short
keyword queries, and warns against sending the same question as both; the
plugin cannot write an objective without inventing text, so it sends none.
Parallel documents each keyword query as at most 200 characters, so a longer
query is refused before anything is sent (see Limits). Without a fetch
policy, Parallel answers from pages it has already indexed and fetches no
page live during the search, so an excerpt can come from an older version of
a page. These choices, and the others in `AGENTS.md`, are proposed and await
the owner's confirmation.

## What leaves the computer and where it goes

Each search is one HTTPS `POST` to `https://api.parallel.ai/v1/search`,
carrying:

- the query the Agent wrote for this search, unchanged, as the only entry of
  `search_queries`. It can contain words from your conversation, because the
  Agent composes it;
- your Parallel API key, in the `x-api-key` header;
- these fixed options: `mode: "fast"`, `max_chars_total` equal to 4,000
  times the requested source limit, and `advanced_settings` with
  `max_results` equal to that limit (1 to 8).

Nothing else from Branespace is sent: no conversation history, Profile,
Memory, files or other connection data. As with any HTTPS request, Parallel
also sees the standard HTTP headers (including a `Python-urllib` user agent)
and your network address.

Under Parallel's standard Customer Terms, Parallel says it may use inputs and
outputs, not linked to any individual, to train and improve the models behind
its services; enterprise plans with zero data retention exclude that use, and
so does Search traffic sent to its EU endpoint. Parallel says data is stored
encrypted in US-based data centers and traffic is routed to the US by
default. Its EU endpoint, `eu.parallel.ai`, needs an enterprise agreement and
accepts only the `basic` search mode; this plugin does not call it.

## Cost

Every search is charged to your Parallel account. Parallel's pricing page
lists `fast` (and `turbo`) Search at $1 per 1,000 requests including up to 10
results, that is $0.001 per search; this plugin asks for at most 8 results,
so the charge for results beyond the first 10 never applies, and Parallel
says excerpt length does not affect the price. Parallel's pages say failed
Task and Responses runs are not billed but do not say whether a failed or
empty Search request is. Parallel's monthly spend limits only notify
organization admins; they never block requests. Failed or uncertain calls are
never retried.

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
branespace plugins install ai.branespace.search.parallel --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.parallel --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.parallel --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the
`ai.branespace.core.tools` steward that owns the `web.search.v1` contract.

Then, in Settings, add a **Parallel Search** connection
(`ai.branespace.search.parallel.connection.account`) with the required **API
key** secret, a key from Parallel's Platform. Select Parallel Search as the
Web-search provider in a compatible Profile and authorize its exact
`web.search` grant. Core retains connection selection, secret custody,
policy, authority and capability validation; the plugin resolves the key only
inside an authorized operation and never logs, prints, stores or returns it.

Under ADR-148, the standard Agent profile uses the chat model provider's own
Web search when it has one. Otherwise onboarding selects an independent
search provider only when exactly one is ready, and leaves Web search out
when two or more are (Core
`branespace/app/services/onboarding/agent_tool_selection.py`, checked on
2026-12-05). To use Parallel Search next to another ready search provider,
select it explicitly in a custom Profile.

## Limits and failures

- Blank queries, and queries longer than 200 characters, are refused as
  `request_rejected` before the key is read or anything is sent. The query is
  never shortened or rewritten.
- A stored key that is empty, longer than 4,096 characters, or contains a
  space, line break or any character outside visible ASCII fails as
  `authentication_failed` before anything is sent. The key is never trimmed
  or rewritten.
- HTTP statuses: 400, 409 and 422 are `request_rejected`; 401
  `authentication_failed`; 402 (insufficient credit, which Parallel says can
  happen with a positive balance while other work holds credit) and 429
  (rate limit or quota) `rate_or_quota_limited`; 403 `access_denied`; 404
  `resource_unavailable`; 408 and 504 `timeout`; other 5xx
  `provider_unavailable`; an interim 1xx status other than 100
  `transport_failed`; any other status, and any redirect, `provider_failed`.
  Error bodies are never read, and a `Retry-After` header is not honored
  because nothing is retried.
- Only `timeout` and `transport_failed` are reported as an unknown outcome.
  They are used when the 30-second deadline passes after the request was
  handed to the HTTP child, when the connection fails with an error after it
  was established, when the child exits abnormally after it was handed the
  request, when Parallel answers 408 or 504, when it sends an interim 1xx
  status (the child reads no further, so the final answer is never seen),
  when an answer ends before its declared length or last chunk, and when a
  2xx answer that only the connection's close ended does not decode, since a
  cut answer ends the same way. With a declared length or chunked framing,
  an answer that does not decode is `provider_failed`. Every other code is
  definite: Parallel gave a final answer, or the call failed before any
  request byte left the computer. A definite failure after Parallel answered
  can still follow a search that ran, for example a 5xx, a redirect (such as
  a 303 after a POST) or a 200 with no usable result; see Cost. A refused or
  unreachable connection, or a failed TLS handshake, is
  `provider_unavailable`; a local failure before sending is
  `provider_failed`. A connection attempt that stalls until the deadline is
  still reported as `timeout`, because the deadline is enforced from outside
  the HTTP child.
- A response without a `results` array is `provider_failed`; a response with
  no usable result is `resource_unavailable`.

The HTTP child uses POSIX descriptor inheritance or a Windows explicit native
handle list for its parent-custody pipe. Requests and credentials remain on
framed stdin; spawn, transfer, and response share one 30-second deadline.
Responses over 1 MiB and redirects are refused, and ambient proxy settings
are ignored. A late child receives no request.

Windows handle adoption and cleanup have portable contract tests. Native
Windows execution remains unverified; run the real-child and parent-death
tests on a Windows host before claiming support. The loopback fixtures send
only synthetic data and never contact Parallel.

## Service facts and sources

Read on 2026-12-05 from Parallel's documentation. None of it has been checked
against a live Parallel account.

- [Search API reference](https://docs.parallel.ai/api-reference/search/web.md):
  `POST https://api.parallel.ai/v1/search` authenticated with the `x-api-key`
  header and no beta header; the required `search_queries`, plus `mode`
  (default `advanced`), `max_chars_total` and `advanced_settings`; each
  result's `url`, nullable `title`, `publish_date` and `excerpts`; documented
  401 and 422 responses.
- [Search modes](https://docs.parallel.ai/search/modes.md): `fast` is the
  recommended default for most agents, at $1 per 1,000 requests; `turbo`
  supports only English and Japanese queries; the EU endpoint supports only
  `basic`.
- [Search best practices](https://docs.parallel.ai/search/best-practices.md):
  one to five keyword queries of at most 200 characters each, and an
  `objective` of at most 5,000 characters.
- [Advanced search settings](https://docs.parallel.ai/search/advanced-search-settings.md):
  `max_results` defaults to 10 and is capped at 20; without a fetch policy,
  Search returns excerpts from the index and fetches no page live.
- [Pricing](https://docs.parallel.ai/getting-started/pricing.md): $1 per
  1,000 `fast` requests with 10 results included; $1 per 1,000 further
  results; excerpt length does not affect the price.
- [Rate limits](https://docs.parallel.ai/getting-started/rate-limits.md): 600
  Search requests per minute by default.
- [Warnings and errors](https://docs.parallel.ai/resources/warnings-and-errors.md):
  an error reference, on a page mostly about the Task API, listing 401, 402,
  403, 404, 408, 422, 429, 500, 502 and 503, and the rolling one-minute
  rate-limit window.
- [FAQs](https://docs.parallel.ai/resources/faqs.md): training use under the
  standard terms, US data centers and notify-only spend limits.
- [EU data residency](https://docs.parallel.ai/resources/eu-data-residency.md):
  the enterprise-only `eu.parallel.ai` endpoint.
- [Glossary](https://docs.parallel.ai/getting-started/glossary.md) and
  [Search quickstart](https://docs.parallel.ai/search/search-quickstart.md):
  what an excerpt is, and a sample response.

Parallel versions the endpoint by its `/v1` path; its shapes may still change.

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
plugin has not yet been run against a live Parallel account.

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
