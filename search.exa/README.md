# Branespace Exa Search provider

An independent Branespace provider for Core's exact high-risk `web.search.v1`
contract, backed by Exa's Search API. This plugin works with Exa. It is not
made or endorsed by Exa, and the name Exa is used only to say what it works
with. Version 0.1.0 has not been run against a live Exa account: its tests use
synthetic responses shaped like Exa's documented ones and never contact Exa.

## What it does

The plugin owns one exact service target, `exa-search-auto-v1`. For each
authorized search it sends one request to Exa's `/search` endpoint with the
`auto` search type and returns the contract answer plus one to eight
normalized source records. It does not call or depend on an inference
provider.

- **Sources.** Exa's ranked `results`, in Exa's order. A result is used only
  when its URL is one the contract accepts (HTTP or HTTPS, without
  credentials, a fragment, spaces or non-ASCII characters, at most 2,048
  bytes), its `title` is not empty and it has at least one non-empty
  highlight. Duplicate URLs (after normalization) are dropped, and at most the
  requested number of sources is returned.
- **Answer.** For each returned source, in the same order: its title on one
  line, then its highlights, separated by lines holding `...`. Exa describes
  highlights as extractive passages from each result that are relevant to the
  query, chosen by its in-house extraction model. The plugin asks Exa for at
  most 4,000 highlight characters per result; while Exa keeps to that budget,
  eight sources and their titles fit the contract's 65,536 characters and
  262,144 UTF-8 bytes. The plugin enforces no per-source budget of its own: it
  cuts the whole answer to those bounds, and titles to 512 characters and
  2,048 bytes, so a result over budget could leave later sources with less
  text.
- **Not used.** The plugin never requests full page text (`text: false`) or
  Exa's AI summaries, and never uses the deep search types, `outputSchema`,
  or Exa's Answer or Agent APIs. It ignores `publishedDate`, `author`,
  `image`, `favicon`, `costDollars`, `warnings`, `notices` and the
  `requestId`.

Exa asks clients to pass its `notices` to the model. The one documented code,
`RESTRICTIONS_RELAXED`, says no result matched the query's `site:` operators
or quoted phrases, so Exa searched without them. The plugin writes no text of
its own into the answer, so such a notice is dropped; the sources' URLs still
show where each result comes from. This choice, and the others in
`AGENTS.md`, are proposed and await the owner's confirmation.

## What leaves the computer and where it goes

Each search is one HTTPS `POST` to `https://api.exa.ai/search`, carrying:

- the query the Agent wrote for this search, unchanged. It can contain words
  from your conversation, because the Agent composes it;
- your Exa API key, in the `x-api-key` header;
- these fixed options: `type: "auto"`, `numResults` equal to the requested
  source limit (1 to 8), and `contents` with `text: false` and
  `highlights: {"maxCharacters": 4000}`.

Nothing else from Branespace is sent: no conversation history, Profile,
Memory, files or other connection data. As with any HTTPS request, Exa also
sees the standard HTTP headers (including a `Python-urllib` user agent) and
your network address. Exa's privacy policy says query data is used to improve
its products, including by training and fine-tuning its models, but it does
not say whether queries sent to the API with your key are covered or fall
under its customer agreements instead. Exa offers Zero Data Retention only on
its Growth and Enterprise plans, enabled per team. EU data residency uses a
separate endpoint, `api.eu.exa.ai`, for EU teams created by Exa's sales team;
this plugin does not call it, and an EU team's key sent to `api.exa.ai` is
refused with HTTP 403 (`access_denied` here).

## Cost

Every search is charged to your Exa account. Exa's pricing page lists the
`auto` search type at $7 per 1,000 requests with up to 10 results, that is
$0.007 per search; this plugin asks for at most 8 results, so the per-result
surcharge above 10 never applies. Highlights cost nothing extra; the AI page
summaries the plugin never requests would. Exa says a request refused with
HTTP 503 (`SERVICE_OVERLOADED`) is not billed; its pages do not say whether
other failed requests, or a search that finds nothing, are billed. Failed or
uncertain calls are never retried.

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
branespace plugins install ai.branespace.search.exa --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
branespace plugins enable ai.branespace.search.exa --home "$BRANESPACE_DEV_HOME"
branespace plugins activate ai.branespace.search.exa --home "$BRANESPACE_DEV_HOME" \
  --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Keep both roots on every `branespace` command that loads plugins, including
`branespace serve`. Core's `plugins` folder supplies the
`ai.branespace.core.tools` steward that owns the `web.search.v1` contract.

Then, in Settings, add an **Exa Search** connection
(`ai.branespace.search.exa.connection.account`) with the required **API key**
secret, a key created in Exa's dashboard. Select Exa Search as the Web-search
provider in a compatible Profile and authorize its exact `web.search` grant.
Core retains connection selection, secret custody, policy, authority and
capability validation; the plugin resolves the key only inside an authorized
operation and never logs, prints, stores or returns it.

Under ADR-148, the standard Agent profile uses the chat model provider's own
Web search when it has one. Otherwise onboarding selects an independent
search provider only when exactly one is ready, and leaves Web search out
when two or more are (Core
`branespace/app/services/onboarding/agent_tool_selection.py`, checked on
2026-12-05). To use Exa Search next to another ready search provider, select
it explicitly in a custom Profile.

## Limits and failures

- Blank queries are refused before the key is read or anything is sent. Exa
  documents no maximum query length, so the plugin adds none beyond Core's
  contract, except that a request body over 160 KiB (only reachable with a
  query full of characters JSON must escape) is refused the same way, because
  it could not fit the transport's 256 KiB input frame.
- A stored key that is empty, longer than 4,096 characters, or contains a
  space, line break or any character outside visible ASCII fails as
  `authentication_failed` before anything is sent. The key is never trimmed
  or rewritten.
- HTTP statuses: 400, 409 and 422 are `request_rejected`; 401
  `authentication_failed`; 402 (out of credits, or over a key or team budget)
  and 429 (rate or concurrency limit) `rate_or_quota_limited`; 403
  `access_denied` (including a query refused by Exa's content policy); 404
  `resource_unavailable`; 408 and 504 `timeout`; other 5xx
  `provider_unavailable`; an interim 1xx status other than 100
  `transport_failed`; any other status, and any redirect, `provider_failed`.
  Error bodies are never read, and a `Retry-After` header is not honored
  because nothing is retried.
- Only `timeout` and `transport_failed` are reported as an unknown outcome.
  They are used when the 30-second deadline passes after the request was
  handed to the HTTP child, when the connection fails with an error after it
  was established, when the child exits abnormally after it was handed the
  request, when Exa answers 408 or 504, when it sends an interim 1xx status
  (the child reads no further, so the final answer is never seen), when an
  answer ends before its declared length or last chunk, and when a 2xx answer
  that only the connection's close ended does not decode, since a cut answer
  ends the same way. With a declared length or chunked framing, an answer
  that does not decode is `provider_failed`. Every other code is definite:
  Exa gave a final answer, or the call failed before any request byte left
  the computer. A definite failure after Exa answered can still follow a
  search that ran, for example a 5xx, a 403 content-policy refusal
  (`CONTENT_FILTER_ERROR`), a redirect (such as a 303 after a POST) or a 200
  with no usable result; see Cost. A refused or unreachable connection, or a
  failed TLS handshake, is `provider_unavailable`; a local failure before
  sending is `provider_failed`. A connection attempt that stalls until the
  deadline is still reported as `timeout`, because the deadline is enforced
  from outside the HTTP child.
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
only synthetic data and never contact Exa.

## Service facts and sources

Read on 2026-12-05 from Exa's documentation. None of it has been checked
against a live Exa account.

- [Search API reference](https://exa.ai/docs/reference/search.md) (the
  OpenAPI document at https://exa.ai/docs/exa-spec.yaml): the endpoint
  `https://api.exa.ai/search` takes a `POST` authenticated with `x-api-key`
  or a Bearer token; `query`, `type` (default `auto`), `numResults` (1 to
  100, default 10) and `contents` with `text` (default false) and
  `highlights` with `maxCharacters` (per URL); each result's `title`, `url`
  and `highlights` (an array of strings).
- [Highlights](https://exa.ai/docs/search/highlights.md): extractive,
  query-relevant passages chosen by Exa's extraction model.
- [Search quickstart](https://exa.ai/docs/search/quickstart.md): `auto` is
  the default type; text and highlights cost nothing extra.
- [Search best practices](https://exa.ai/docs/search/best-practices.md):
  `auto` for ranked pages, and the `RESTRICTIONS_RELAXED` notice.
- [Pricing](https://exa.ai/docs/admin/pricing.md): `auto` at $7 per 1,000
  requests with up to 10 results; `lite` at $4; `deep` at $12.
- [Error codes](https://exa.ai/docs/admin/error-codes.md): the statuses
  above; 503 is not billed.
- [Billing and rate limits](https://exa.ai/docs/admin/billing.md): `/search`
  allows 10 requests per second on the free Starter plan, 25 on Developer and
  50 on Growth.
- [Content policy](https://exa.ai/docs/reference/content-policy.md): a
  refused query returns 403 (`PROHIBITED_CONTENT`), must not be retried, and
  counts toward warnings that can end a team's API access.
- [Zero Data Retention](https://exa.ai/docs/admin/security/zero-data-retention.md)
  and [EU Data Residency](https://exa.ai/docs/admin/security/eu-data-residency.md).
- [Privacy policy](https://exa.ai/privacy-policy) (last updated 2026-06-29):
  query data is used to improve Exa's products, including by training and
  fine-tuning models; information Exa processes on behalf of customers is
  governed by customer agreements instead.

Exa documents no API version header, so the endpoint's shapes may change
without a version change.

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
plugin has not yet been run against a live Exa account.

## License

This plugin is licensed under the GNU Affero General Public License v3.0 only
(`AGPL-3.0-only`). See `LICENSE`.
