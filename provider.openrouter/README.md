# OpenRouter provider

Connect Branespace to [OpenRouter](https://openrouter.ai), a service that offers
models from many vendors through one API key. Source version **0.3.1** is an R&D
candidate. It implements `model.infer.v1`, `model.infer.contextual.v1` (image
input), structured responses and reviewed function tools with OpenRouter's non-streaming,
OpenAI-compatible Chat Completions API. Provider ID:
`ai.branespace.provider.openrouter.default`.

This plugin is independent: it is not made or endorsed by OpenRouter. It has not
been run against a live OpenRouter account; tests use synthetic responses only.

## Setup

First-run setup offers OpenRouter when the package is installed or its source
folder is available to Core. Signed releases are in the
[Branespace Registry](https://registry.branespace.ai/plugins); install, enable
and activate one in the Web Shell under **System > Settings > Plugins Manager**.
To install from
a checkout in a development home, stop any Core process using that home,
then install, enable and activate the plugin with
`branespace plugins`, passing this repository as an explicit
`--plugin-source-root` alongside Core's `plugins` folder:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/home

"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.provider.openrouter --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.provider.openrouter --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.provider.openrouter --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

After a checkout install, start Core (`branespace serve`) with the same home
and both source roots. Whichever way you installed it, open the Web Shell and
under **System > Settings > Connections > Add connection** add an **OpenRouter**
connection, entering your OpenRouter API key in its separate **API key** field.
The key stays in Core's vault as the
connection's `api_key` secret. It is never a setting, and it is sent only as
`Authorization: Bearer` to `https://openrouter.ai`. A missing, revoked or
unreadable key fails closed; there is no anonymous request.

## What leaves this computer and where it goes

Every request goes to the fixed base URL `https://openrouter.ai/api/v1`. No other
host, custom endpoint, regional endpoint or proxy is accepted.

- **Inference** (`POST /chat/completions`): the prompt text, attached images
  (inline, base64), the selected model ID, approved tool definitions and the
  settled exchange on tool rounds, an optional output limit, an optional
  reasoning effort, the privacy routing limits below, and a switch that turns off
  OpenRouter's prompt compression. **OpenRouter forwards each request to a
  third-party model provider** that hosts the selected model; that provider's
  own data policy applies in addition to OpenRouter's.
- **Model card** (`GET /model/{author}/{slug}`): one content-free read of the
  selected model's public catalogue entry, with your key, before preparation and
  again before dispatch.
- **Account catalogue** (`GET /models/user?limit=256`): one content-free read
  when you browse models.

Not sent: no `user` or `session_id` identifier, no app-attribution headers
(`HTTP-Referer`, `X-OpenRouter-Title`, `X-Title`, `X-OpenRouter-Categories`), no
presets, no web search, no server-side tools, and no OpenRouter plugin other than the
compression switch. Responses are returned to Core transiently; this plugin
stores no prompts, outputs, headers or keys.

## Privacy defaults

OpenRouter lets each request narrow where it may be routed. This plugin sets the
most restrictive documented limits by default; both are connection settings:

| Setting | Default | Sent to OpenRouter |
| --- | --- | --- |
| Provider data collection | `deny` | `provider.data_collection: "deny"`: only providers that do not store request data (OpenRouter's account setting describes the same choice in terms of training) |
| Zero data retention only | on | `provider.zdr: true`: only zero-data-retention endpoints, plus Safety Retention endpoints if your account allows them |

Many models have no endpoint that meets both limits. OpenRouter then refuses the
request, and Branespace reports the provider or the model as unavailable. Choose
`allow` or turn ZDR off to widen routing. Per-request limits can only narrow your
OpenRouter account settings: turning them off here does not lift an account-level
ZDR or training setting. OpenRouter's own retention is described on its ZDR and
privacy pages; check them and your account settings before sending private data.

## Models

The account catalogue offers models from the first 256 entries of
`GET /models/user`, which OpenRouter filters by your account's provider
preferences, privacy settings and guardrails; Core may sort them for display. An
entry means account visibility, not proven compatibility. Routers, models not
served through Chat Completions and IDs this plugin refuses are left out. There
is no bundled list and no default.

You can also enter any exact model ID: `author/slug`, optionally followed by
`:free`, `:nitro`, `:floor`, `:exacto`, `:thinking` or `:extended`. Refused,
because they change the destination or add an effect behind the selected ID:

- `@preset/...` and `model@preset/...`: a server-side preset can change the
  model, provider routing, system prompt and tools;
- `~author/...` rolling aliases, whose target changes over time;
- `:online` (web search, a separate high-risk capability in Branespace), `:batch`
  and any other suffix;
- OpenRouter's own `openrouter/` namespace: routers such as `openrouter/auto`,
  and cloaked models whose upstream provider is not disclosed;
- Perplexity models (`perplexity/...`, such as `perplexity/sonar`): OpenRouter
  documents search as built into their API, so their ordinary inference
  searches the web.

Web search is never requested: no `:online` suffix, `web` plugin,
`web_search_options` or `openrouter:web_search` server tools are
sent. A card that lists `web_search_options` or prices `web_search`, as many
current models do, describes only that optional, separately priced search, so
it is no reason to refuse the model. No card field marks a model that always
searches: the Perplexity rule is by author name, and such a model from another
author would not be detected.

Before content is sent, the model card is read again and the model is refused if
the card shows a router (the documented `Router` tokenizer or `-1` price
sentinel) or no Chat Completions endpoint. The selected ID is always sent
unchanged. A response may name the requested ID, the card's ID, its
`canonical_slug`, or one of these without its suffix; any other model name fails
the call. The canonical slug is reported to Core as the model revision. It does
not block an alias that OpenRouter retargets between preparation and dispatch.

## Images

PNG, JPEG, WebP and GIF attachments are sent inline as data URLs in their
original order; other attachments are rejected before anything is sent. The
model card's `architecture.input_modalities` decides support. When it does not
list `image`, the images are removed before dispatch and one notice, "[Image
input unavailable for this model.]", is added after the remaining text; a request
with no real text besides its images is refused instead. Provider error text is never reinterpreted as an image refusal,
and nothing is retried.

## Context, accounting and reasoning

OpenRouter documents no token counter. Every measurement is therefore an exposed
estimate: the UTF-8 size of the serialized request plus **Estimated tokens per
image** (default 4,096) for each image, or an exact-model value from **Image
token estimates by model**, for example `{"author/model":1500}`. These are
accounting reserves, not tokenizer counts or capacity facts.

The card's `context_length`, the public envelope of the routed model, is
reported as the context window, and `canonical_slug` as the model revision. No
output limit is claimed. The endpoint OpenRouter picks may be smaller; such a
request fails explicitly instead of being shortened. OpenRouter compresses
prompts by default for endpoints of 8,192 tokens or less by removing messages
from the middle; every request turns that off, so input is never truncated
silently.

**Reasoning effort** (connection default, overridable on a saved run profile) is
sent only when the card's `reasoning.supported_efforts` lists that exact level.
Reasoning stays inside the adapter. Core receives the assistant's answer or a
single native proposal on a tool round.
Reasoning tokens are still billed by OpenRouter although this plugin discards them.

## Structured results

For Memory retention and other structured consumers, the exact result schema is
sent as a system instruction ahead of the unchanged consumer text. Only a
complete JSON result that passes Core's closed schema and bounds is returned.
Outer whitespace and one whole-output JSON fence may be removed; prose
extraction, JSON repair, regeneration and partial results are refused.
`response_format` is not sent: OpenRouter treats it as a routing preference
unless every parameter is required, and upstream providers differ in how
strictly they apply a schema.

## Failures

Errors are reduced to Core's closed provider-failure codes; no status, message,
body or header is passed on.

| OpenRouter answer | Code |
| --- | --- |
| 400, 409, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 402 (insufficient credits), 429 | `rate_or_quota_limited` |
| 403 (permissions, guardrail, moderation) | `access_denied` |
| 404 | `resource_unavailable` |
| 408, 504, 524 | `timeout` |
| other 5xx, including 503 (no provider meets the routing limits) | `provider_unavailable` |
| no answer to the model card read, before anything is sent | `provider_unavailable` |

An error reported inside an HTTP 200 body is classified by its numeric code only.
There is no automatic retry. A timed-out request may still have been processed
and billed. Free (`:free`) models have small per-minute and per-day request
limits.

## Function tools

To use tools on a selected Profile, approve Core's one synthetic function call
for the exact model, connection and contract. For each tool request the adapter
checks the model card for `tools` and sets `provider.require_parameters` so
OpenRouter selects an endpoint that supports the request. Your privacy routing
settings also apply. A single native proposal goes back to Core for validation
and any required approval. [OpenRouter tool calling](https://openrouter.ai/docs/guides/features/tool-calling)
and [provider routing](https://openrouter.ai/docs/guides/routing/provider-selection).

Every tool round starts a fresh request. It includes Core's validated prior
exchange as assistant-role data. Some routed endpoints need the original
private reasoning blocks for native continuation. This adapter keeps reasoning
inside the original call. [OpenRouter reasoning tokens](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens).
A fixed user message ends each tool round, because OpenRouter treats a last
assistant message as a prefill, which Claude 4.6 and later models reject.

## Not provided

Embeddings are not provided yet, although
OpenRouter documents `POST /embeddings`: one embedding model can be served by
several upstream providers, so a stable vector-space identity needs a pinned
provider. Also not provided: image generation, web search, PDF, audio and video
input, streaming, the Responses API, bring-your-own-key routing and regional
endpoints.

## Transport

A provider-owned subprocess transport enforces one absolute deadline per request
(300 seconds for inference, 10 for model and catalogue reads), bounded request
and response sizes, an exact destination allowlist with one method per
destination, rejected redirects and ignored ambient proxy settings. Credentials
travel through framed stdin, never argv or the environment. This is lifecycle
custody, not a sandbox, and not a guarantee that a timed-out request had no
effect.

## Verification

Focused tests, with Core's Python 3.14 and checkout on `PYTHONPATH`:

```sh
BRANESPACE_CORE=/path/to/branespace BRANESPACE_CORE_ROOT=/path/to/branespace \
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check --no-cache .
```

The tests use synthetic responses shaped like OpenRouter's documentation, Core's
real invocation membrane for prepared requests, a disposable loopback HTTP server
reached through the real transport child, and an audit hook that refuses any
non-loopback connection. The plugin has made no request to OpenRouter. The card
fields it relies on were compared once, on 2026-11-28, with OpenRouter's public
model list, read by hand without a key. Unverified until a live call with a key:
the account list and single-model lookup themselves, whether the
`context-compression` disable switch is honored, the card lookup for routing
suffixes such as `:nitro`, error bodies and response model names, the privacy
routing outcome per model, whether a model outside Perplexity searches the web
on every request, and Windows execution.

## License

AGPL-3.0-only, through the repository's root `LICENSE`. The transport and its
custody tests derive from the first-party vLLM and Anthropic providers' AGPL
sources and are owned here without cross-plugin runtime imports.

## OpenRouter documentation used (read 2026-11-27 unless dated)

- [API overview](https://openrouter.ai/docs/api-reference/overview),
  [authentication](https://openrouter.ai/docs/api-reference/authentication),
  [chat completion](https://openrouter.ai/docs/api-reference/chat-completion),
  [parameters](https://openrouter.ai/docs/api-reference/parameters)
- [Get a model by its slug](https://openrouter.ai/docs/api/api-reference/models/get-a-model-by-its-slug.md),
  [models filtered by user preferences](https://openrouter.ai/docs/api/api-reference/models/list-models-filtered-by-user-provider-preferences-privacy-settings-and-guardrails.md),
  [list all models](https://openrouter.ai/docs/api/api-reference/models/list-all-models-and-their-properties.md),
  [models overview](https://openrouter.ai/docs/overview/models)
- [Provider routing](https://openrouter.ai/docs/features/provider-routing),
  [zero data retention](https://openrouter.ai/docs/features/zdr),
  [provider logging](https://openrouter.ai/docs/features/privacy-and-logging),
  [presets](https://openrouter.ai/docs/features/presets)
- [Errors and debugging](https://openrouter.ai/docs/api-reference/errors),
  [limits](https://openrouter.ai/docs/api-reference/limits)
- [Images and PDFs](https://openrouter.ai/docs/features/images-and-pdfs),
  [structured outputs](https://openrouter.ai/docs/features/structured-outputs),
  [reasoning tokens](https://openrouter.ai/docs/use-cases/reasoning-tokens),
  [message transforms](https://openrouter.ai/docs/features/message-transforms),
  [tool calling](https://openrouter.ai/docs/features/tool-calling),
  [embeddings](https://openrouter.ai/docs/api/api-reference/embeddings/submit-an-embedding-request.md)
- Read 2026-11-28: [web search](https://openrouter.ai/docs/features/web-search),
  [web search server tool](https://openrouter.ai/docs/guides/features/server-tools/web-search)
  (its native search providers include all Perplexity models), and the public
  [model list](https://openrouter.ai/api/v1/models)
