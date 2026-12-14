# Hugging Face Inference Providers

Connects Branespace to Hugging Face Inference Providers, the router at
`router.huggingface.co` that sends each chat request to a third-party
inference provider serving an open model. This plugin works with Hugging Face;
it is not made or endorsed by Hugging Face. Version **0.1.1** has not been run
against a live Hugging Face account: every check uses synthetic responses
shaped like Hugging Face's documentation, plus an excerpt of the router's
public model list captured on 2026-12-05, described under Verification.

## What it provides

Provider `ai.branespace.provider.huggingface.default` implements `model.infer`
through the router's OpenAI-compatible Chat Completions API, without
streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results;
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility for
  `deepseek-ai/DeepSeek-V4.1-Flash`, the model Hugging Face's function-calling
  guide uses in every example. Other exact model IDs, including suffixed forms
  of that model, can qualify through Core's reviewed check. Every tool round,
  claimed or not, also needs every listed provider that may serve it to report
  tool support in the router's model list.

## Who receives your prompt

From Hugging Face's routing, providers, security and Hub integration pages,
read on 2026-12-05 (Hugging Face's statements, not guarantees by this plugin):

- Every request goes to Hugging Face's router, which handles authentication and
  billing. For chat models, OpenRouter picks a provider serving the model, and
  that provider runs it. Your prompt, images, tool definitions and tool results
  therefore pass through Hugging Face and OpenRouter to the chosen provider.
- OpenRouter is a separate company, neither Hugging Face nor the provider. It
  receives every chat request routed through it, with the same content.
  Hugging Face's pages say nothing about OpenRouter's own retention or terms;
  what OpenRouter keeps, and under which terms, is unverified.
- Each provider's own terms and data handling apply. Hugging Face's providers
  page links privacy policies for the providers it names, and its security
  page refers you to each provider's data security policy.
- Hugging Face says it does not store request bodies or responses when
  routing, keeps logs for debugging for up to 30 days without user data or
  tokens, and does not store user data for training. These statements cover
  Hugging Face only, not OpenRouter or the provider.
- Without a suffix, OpenRouter's default routing weighs each provider's price,
  speed and reliability per request, and if a provider fails it retries the
  request on another provider serving the model. Which provider serves a request
  is not known in advance.
- OpenRouter can also route to providers that Hugging Face's settings page does
  not list; Hugging Face says all of them use Zero Data Retention.

To use **one provider only**, add its ID to the model ID, for example
`deepseek-ai/DeepSeek-V4.1-Flash:together`. A pinned request goes to that
provider or fails; it is never failed over to another one.

To **exclude providers**, turn them off in your Inference Providers settings at
`https://hf.co/settings/inference-providers`. The router never sends your
requests to a provider you turned off, and pinning one returns an error. Turn
off **Other OpenRouter providers** there to skip the providers the page does not
list as well. The plugin cannot read these settings: its model list is the
router's public list, so it may show providers you turned off. Requests are
billed to your own account; the plugin never sends `X-HF-Bill-To`, so an
organization's settings do not apply.

## Model IDs

The plugin accepts four forms:

- `namespace/model`: default routing;
- `namespace/model:fastest` or `namespace/model:cheapest`: Hugging Face's
  routing policies (highest throughput or lowest price);
- `namespace/model:<provider>`: one provider.

Its own shape check (not a Hugging Face rule) allows 1 to 96 ASCII letters,
digits, `_`, `-` and `.` in the namespace and in the model name, each starting
and ending with a letter, digit or `_`, and 1 to 64 lowercase letters, digits
and `-` in a provider ID. Anything else, including a second suffix, is refused
before anything is sent.

Before a request is prepared, the plugin reads the router's model list (one
GET with your token). The model must be listed, and a provider suffix must name
a provider the list shows for that model, spelled the way the list spells it
(for example `fireworks-ai`, `featherless-ai` or `together`); otherwise the
request fails as `resource_unavailable` and no content is sent. Hugging Face's
providers page shows some suffixes in a shorter form (`:fireworks`,
`:featherless`) while its gpt-oss guide uses `:fireworks-ai`; the plugin
accepts only the list's spelling, and other words such as OpenRouter's
`:online` fail the same way. A pinned provider whose list status is not `live`,
or a model with no live provider, fails as `provider_unavailable`.

The providers that may serve a request (its route) are, with no suffix or a
policy suffix, every provider listed for the model, whatever its status: a
provider in error when a request is prepared may have recovered by the time
OpenRouter picks a provider or fails over. With a provider suffix, the route is
the pinned provider alone. Limits, tool support and structured output are judged
over the route, so a provider's status never changes them.

Only the selected model's own row is used, and it is checked strictly: if it is
malformed (for example a provider ID outside the shape above, a limit that is
not a non-negative whole number, or a feature flag that is not true or false) or
the model is listed twice, the request fails before anything is sent, as
`provider_failed` on a direct call or as Core's `unavailable` during
preparation. A malformed or duplicated row for another model only leaves that
model out of the model selector, as long as the list as a whole is valid JSON
and a well-formed list of at most 4,096 rows. Any other list, for example one
where a single row repeats a member name or holds `NaN` or an integer too long
to read, fails every request before anything is sent, and leaves the model
selector unavailable, until Hugging Face fixes it.

## Setup

Install, enable and activate a signed release from the
[Branespace Registry](https://registry.branespace.ai/plugins) in the Web Shell
under **System > Settings > Plugins Manager**, or install the plugin from a
plugin source root. For a checkout, install, enable and activate it with
`branespace plugins`, passing this repository as an explicit
`--plugin-source-root` alongside Core's `plugins` folder (`enable` takes no
source roots). A new home first needs Core's `ai.branespace.core.models`, the
`model.infer` steward, installed and enabled the same way.

```sh
branespace plugins install --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.huggingface
branespace plugins enable ai.branespace.provider.huggingface
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.huggingface
```

Create a fine-grained Hugging Face access token with the **Make calls to
Inference Providers** permission, as Hugging Face's Inference Providers
overview describes. Hugging Face's pricing page says free accounts must buy
credits to use Inference Providers and PRO accounts include $2.00 of monthly
credits. Then create the default connection of type
`ai.branespace.provider.huggingface.connection.account` (shown as **Hugging Face
Inference Providers**) with the token as its `api_key` secret. In the Web Shell,
add it under **System > Settings > Connections** and keep **Use as the default
connection for this service** ticked; after a checkout install, start
`branespace serve` with the same source roots first. For a checkout, the command
below also creates it. With `--secret-values-json-stdin`, the command reads
`{"api_key": "..."}` from standard input, so the token never appears in a
command line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.huggingface.connection.account \
  --display-name "Hugging Face" --settings-json '{}' --secret-values-json-stdin --set-default
```

First-run onboarding does not offer Hugging Face Inference Providers yet:
offering a new model provider there needs a Core change.

The token stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to the
router. If Core cannot supply the token, nothing is sent. When Core prepares a
request before dispatch (context budgeting), the token is first used for the
model-list read, and Core reports a failure there as `unavailable`; a request
dispatched without preparation reads the list itself and reports its failure
code (for a rejected token, `authentication_failed`).

The model selector lists every well-formed model in the router's list that has
at least one live provider, by its unpinned ID. A listing shows that the router
lists the model, not that your settings allow any of its providers. You can also
enter a model ID, with or without a suffix, by hand.

## What leaves this computer and where it goes

The plugin talks only to `router.huggingface.co`, over two kinds of request; no
other URL, regional endpoint, proxy or endpoint setting exists:

- `POST https://router.huggingface.co/v1/chat/completions` receives the
  request text, attached images (inline base64), the structured-result schema,
  tool definitions, earlier tool calls and their results, the Engine's
  instructions for the round, and the token.
- `GET https://router.huggingface.co/v1/models` receives only the token. It
  runs before each inference and fills the model selector.

Both the transport's parent and its child accept exactly these two URL and
method pairs. Every request carries the fixed header
`User-Agent: Branespace-HuggingFace-Provider/0.1` instead of Python's default.
Each request runs in a separate child process. The token and body travel
through its standard input, never its arguments or environment. Redirects and
ambient proxies are refused. Inference has a 120-second deadline and the list
15 seconds; both responses are capped at 16 MiB. This is lifecycle custody, not
a sandbox, and a timed-out request may still have run at the provider.

The model list also carries prices, latency and uptime figures. The plugin
reads only each model's ID, owner, creation time and input modalities and, for
each provider, its ID, status, context length, completion cap and tool and
structured-output flags; nothing else is kept, logged or shown.

## Images

Images go only to a model whose list entry includes `image` in
`architecture.input_modalities`. For any other model, images are replaced by
Core's notice `[Image input unavailable for this model.]` before anything is
sent, and a request with nothing but images fails as `request_rejected` with
nothing sent. Images are sent in their original order as inline data URLs.
Hugging Face's chat-completion specification shows `image_url` parts but lists
no formats or size limits, so only PNG and JPEG are sent; WebP, GIF and other
types fail as `request_rejected` before anything is sent.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. For object schemas the request also carries a non-strict
`response_format` `{"type": "json_schema", "json_schema": {"name":
"branespace_result", "schema": ...}}`, but only when every provider in the
route reports `supports_structured_output: true`; otherwise the instruction
alone is sent. Hugging Face's structured-output guide suggests choosing a
specific provider for structured output, and a pinned provider that reports it
always gets the format. `json_object` mode and `strict` are not used. Core
validates every complete result against the exact schema. One whole-output
JSON fence may be removed; prose search, JSON repair, regeneration and partial
results are refused.

## Function tools

For an exact model outside the static declaration, review Core's synthetic
function check for the selected connection, Profile and contract. Before a tool
round, every provider in the route must report `supports_tools: true`;
otherwise the round fails as `request_rejected` with nothing sent. To use tools
with a model whose providers differ, pin one that reports tool support. Each
round sends the definitions as functions with `tool_choice: auto`. Hugging
Face's specification has no `parallel_tool_calls`, so none is sent; if the
model proposes several calls, the round returns Core's
`proposal_batch_unsupported` evidence and nothing runs. Replayed calls use
Core's correlation ID as the call ID. Tool results go back as tool messages
without the optional `name`. A rejected proposal is returned as a labelled
user-role data message, since a tool message must answer an earlier call. A
round never ends with an assistant message: the plugin refuses to build one, so
the model never continues text it did not write.

## Reasoning

The plugin sends no `reasoning_effort`, so each model uses its default; the list
shows reasoning on by default for many models. Reasoning fields in a reply
(`reasoning`, `reasoning_content`, `reasoning_details`) are never returned,
stored or replayed.

## Context and accounting

The context window is the smallest `context_length`, and the output limit the
smallest `max_completion_tokens`, that any provider in the route reports; a
pinned provider therefore uses its own limits. A provider that reports no value
or 0 is not counted, and a limit stays unknown for Core's compaction fallback
only when no provider in the route reports it. A request therefore fits every
listed provider in the route that reports its limits; a provider that reports
none may accept less, and whether OpenRouter can also pick a provider the list
does not show is unverified. The model selector shows the same figures that
preparation uses. In the captured list every provider is live and reports both
limits; `meta-llama/Llama-3.3-70B-Instruct` has a 24,000-token window and an
8,192-token output limit unpinned, and 131,072 and 128,000 tokens pinned to
`:akashml`. The list is read again for every preparation. A provider's status
never moves the figures, but if they change between Core's model discovery and a
preparation, for example because a provider was added to or dropped from the
model's list or changed what it reports, Core refuses that preparation instead
of using stale limits. No model revision is claimed. The output budget is sent
as `max_tokens` only when Core sets one.

Hugging Face documents no token-counting operation, so each request is estimated
as the UTF-8 size of its native JSON, with image data replaced by a placeholder,
plus a per-image reserve. Hugging Face documents no image token cost either.
**Estimated tokens per image** defaults to 10,549, the largest count in the
tokens-per-image FAQ of Fireworks, one of the router's providers (read
2026-12-05); **Image token estimates by model** accepts a JSON map of exact
model IDs, suffix included, to other values. These are labelled estimates, not
tokenizer results or capacity guarantees.

## Failures and rate limits

Hugging Face documents no error statuses for the router (read 2026-12-05). The
plugin uses the usual OpenAI-compatible reading, which is unverified:

| HTTP status | Core failure code |
| --- | --- |
| 400, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 402, 429 | `rate_or_quota_limited` |
| 403 | `access_denied` |
| 404 | `resource_unavailable` |
| 408, 504, 524 | `timeout` |
| 500, 502, 503 and other 5xx | `provider_unavailable` |
| anything else | `provider_failed` |

These codes describe the inference request. When Core prepares a request
first, it reports any failure of the preparation's list read as `unavailable`;
inside the plugin, an unanswered list read (timeout or network failure before
anything was sent) is `provider_unavailable`, never `timeout`.

A reply's `model` field is not compared with the request, because Hugging Face
documents no rule for how a routed reply names its model; it must be text if
present. Accepted finish reasons are `stop`, `length` and `content_filter`, plus
`tool_calls` in tool rounds; filtered or refused output is withheld and reported
as `provider_stopped`. A reply with another finish reason, more than one choice,
no answer, or non-empty `annotations` or `executed_tools` fails as
`provider_failed`. A reply cut short, or one that does not decode when only the
connection's close ended it, is `transport_failed`: the request may have run.

The plugin reads no rate-limit or `retry-after` header and passes no status,
body, header or delay to Core. Nothing is retried by the plugin: a request that
may have run is never sent twice. OpenRouter's own failover happens inside one
request.

## Not provided

Streaming; embeddings (the router documents an OpenAI-compatible
`POST /v1/embeddings`, but no dimensions or revisions per model, and routing
can pick different providers for one model, so Core's embedding contract does
not carry over; a follow-up); speech, image and video generation; the
Responses and Messages APIs; Hugging Face's MCP server; organization billing
(`X-HF-Bill-To`); reasoning controls, sampling options and prompt-caching
controls.

## Verification

Focused tests use synthetic responses shaped like Hugging Face's documentation,
an excerpt of the router's public model list (8 of the 99 models, values
unchanged, in `tests/router_models_excerpt.json`) and disposable loopback
servers; a guard in each transport child refuses any non-loopback socket. From
this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

On 2026-12-05, a GET without a token to `https://router.huggingface.co/v1/models`
returned HTTP 200 with that list, both with Python's default urllib agent and
with the plugin's, and the single-model form of that URL answered
`{"error":"Chat completion model not found"}` for a missing ID and for a
suffixed one. No token, account or inference request was involved.

Not yet verified: a live account; what OpenRouter keeps from requests and under
which terms; whether the list changes when a token is sent; whether it covers
every provider OpenRouter may route to; which suffix spellings the router
accepts; inline image data URLs; real error statuses and bodies; the `model`
value and finish reasons in real replies; tool-call and structured-output
behavior through the router; creating a connection; and native Windows
execution.

## Hugging Face documentation used (read 2026-12-05)

[Inference Providers overview](https://huggingface.co/docs/inference-providers/index),
[chat completion](https://huggingface.co/docs/inference-providers/tasks/chat-completion),
[image-text-to-text](https://huggingface.co/docs/inference-providers/tasks/image-text-to-text),
[feature extraction](https://huggingface.co/docs/inference-providers/tasks/feature-extraction),
[routing and providers](https://huggingface.co/docs/inference-providers/routing),
[providers](https://huggingface.co/docs/inference-providers/providers),
[Hub API](https://huggingface.co/docs/inference-providers/hub-api),
[Hub integration](https://huggingface.co/docs/inference-providers/hub-integration),
[security](https://huggingface.co/docs/inference-providers/security),
[pricing](https://huggingface.co/docs/inference-providers/pricing),
[first API call](https://huggingface.co/docs/inference-providers/guides/first-api-call),
[function calling](https://huggingface.co/docs/inference-providers/guides/function-calling),
[structured output](https://huggingface.co/docs/inference-providers/guides/structured-output),
[gpt-oss guide](https://huggingface.co/docs/inference-providers/guides/gpt-oss) and the
[documentation index](https://huggingface.co/docs/inference-providers/llms.txt)
with its [full text](https://huggingface.co/docs/inference-providers/llms-full.txt),
where the gpt-oss guide was read; for the image reserve,
[Fireworks' tokens per image](https://docs.fireworks.ai/faq-new/billing-pricing/how-many-tokens-per-image).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source, by way of
the Groq and Together AI providers, and are owned here without cross-plugin
runtime imports.
