# Together AI provider

Connects Branespace to Together AI's serverless API, which hosts open models
for chat, vision and function calling. This plugin works with Together AI; it
is not made or endorsed by Together AI. Version **0.1.1** has not been run
against a live Together AI account: every check uses synthetic responses shaped
like Together's documentation, plus unauthenticated requests to the model-list
address, described under Verification.

## What it provides

Provider `ai.branespace.provider.together.default` implements `model.infer`
through Together's OpenAI-compatible Chat Completions API, without streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results;
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility for
  the four models Together's function-calling guidance names:
  `zai-org/GLM-5.3-Flash` (the recommended-models table's function-calling
  pick) and `deepseek-ai/DeepSeek-V4.1-Flash-1017` (its alternative),
  `zai-org/GLM-5.3` (the best-practices page's recommended function-calling
  model) and `Qwen/Qwen3.5-9B` (the single-call guide's example model).
  Together's serverless chat table marks function calling for every chat model
  it lists; those and other exact models can qualify through Core's reviewed
  check.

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
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.together
branespace plugins enable ai.branespace.provider.together
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.together
```

Whichever way you installed it, create the default connection of type
`ai.branespace.provider.together.connection.account` (shown as **Together AI**)
with a Together API key as its `api_key` secret. In the Web Shell, add it under
**System > Settings > Connections** and keep **Use as the default connection for
this service** ticked; after a checkout install, start `branespace serve` with
the same source roots first. For a checkout, the command below also creates it.
With `--secret-values-json-stdin`, the command reads `{"api_key": "..."}` from
standard input, so the key never appears in a command line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.together.connection.account \
  --display-name "Together AI" --settings-json '{}' --secret-values-json-stdin --set-default
```

First-run onboarding does not offer Together AI yet: offering a new model
provider there needs a Core change.

The key stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to
Together. If Core cannot supply the key, nothing is sent. When Core prepares a
request before dispatch (context budgeting), the key is first used for the
model-list check, and Core reports a failure there as `unavailable`; a request
dispatched without preparation fails as `access_denied`. A key that Together
rejects has already been sent: it fails as `unavailable` during preparation, or
as `authentication_failed` without it.

The model selector lists the models Together's list types as `chat` for the
account. A listing proves account availability only, not image, tool or JSON
support. You can also enter an exact model ID by hand; it must appear in the
account's model list when a request is prepared. Only that model's own row is
used, and it is checked strictly: if it is malformed (for example a
`context_length` that is not a non-negative whole number) or the model is listed
twice, preparation fails before anything is sent. A malformed or duplicated row
for another model only leaves that model out of the model selector, as long as
the list as a whole is valid JSON with at most 4,096 rows. Any other list, for
example one where a single row repeats a member name or holds `NaN` or an
integer too long to read, fails every prepared request before anything is
sent, and leaves the model selector unavailable, until Together fixes it. A
request dispatched without preparation does not read the list.

## What leaves this computer and where it goes

The plugin talks to exactly two fixed destinations; no other URL, regional
endpoint, proxy or endpoint setting exists:

- `POST https://api.together.ai/v1/chat/completions` receives the request text,
  attached images (inline base64), the structured-result schema, tool
  definitions, earlier tool calls and their results, the Engine's instructions
  for the round, and the API key.
- `GET https://api.together.ai/v1/models` receives only the API key. It is used
  for the model list and, before each inference, to read the selected model's
  context length.

Both requests carry the fixed header `User-Agent: Branespace-Together-Provider/0.1`.
On 2026-12-05 Together's edge answered Python's default urllib agent with HTTP
403 (Cloudflare error 1010) and this agent with Together's own 401 for a
missing key. Each request runs in a separate child process. The key and body
travel through its standard input, never its arguments or environment.
Redirects and ambient proxies are refused. Inference has a 120-second deadline
and the model list 10 seconds. Responses are capped (16 MiB for inference,
8 MiB for the list). This is lifecycle custody, not a sandbox, and a timed-out
request may still have run at Together.

## How Together handles this data

From Together's privacy and security and zero data retention pages, read on
2026-12-05 (Together's statements, not guarantees by this plugin):

- New organizations start with zero data retention (ZDR): prompts and outputs
  are not stored or used for any secondary purpose. Request metadata (token
  counts, model IDs, timestamps) is still kept for billing.
- If an organization admin turns on **Prompt storage**, Together stores prompts
  and responses and may use them for product improvements. Training on your
  data is a separate opt-in, off by default. When a request uses an
  organization's API key, the organization's settings apply.
- Models such as DeepSeek or Qwen run on Together's own infrastructure; their
  authors receive no requests.
- **Passthrough models** are the exception: Together forwards the prompt and
  response to a third-party provider, whose own data policy applies. They work
  only while prompt storage and the **Passthrough models** toggle are on, and
  only with streaming. This plugin never streams, so a passthrough model fails
  as `request_rejected` (400 `streaming_required`), or as `access_denied` (403)
  while ZDR is on. Turn the toggle off to keep all traffic on Together.
- Together's US-only processing guarantee applies only to `us-api.together.ai`,
  which this plugin does not use.

## Images

Images are sent in their original order as inline data URLs. Together's vision
guide shows JPEG data URLs and PNG image URLs and lists no other format, so only
PNG and JPEG are sent; other image types fail as `request_rejected` before
anything is sent. The vision-model table on Together's serverless models page
lists `moonshotai/Kimi-K3`, `moonshotai/Kimi-K3.1-Pro`,
`nvidia/NVIDIA-Nemotron-3.5-Super-VL`, `Qwen/Qwen3.5-9B`, `Qwen/Qwen4-Max`,
`stepfun-ai/Step-5`, `tencent/Hy4` and `thinkingmachines/Inkling-2-Small`. Three
claimed tool models are not in that table (`zai-org/GLM-5.3`,
`zai-org/GLM-5.3-Flash`, `deepseek-ai/DeepSeek-V4.1-Flash-1017`); for them,
images are replaced by Core's notice `[Image input unavailable for this model.]`
before anything is sent, and a request with nothing but images fails as
`request_rejected` with nothing sent. Other models receive the images unchanged;
if a model rejects them, the request fails as `request_rejected` and is not
resent. Together's 413 page suggests image URLs for large images; this plugin
sends only inline data.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. For an object schema, the request also carries
`response_format` `{"type": "json_schema", "json_schema": {"name":
"branespace_result", "schema": ...}}`, as Together's structured-outputs guide
shows. Strict mode is not requested, because Together says it supports only a
subset of JSON Schema. Other schema roots use the instruction only. Together
lists structured-output support per model; a model without it may answer 400
(`request_rejected`). Core validates every complete result against the exact
schema. One whole-output JSON fence may be removed; prose search, JSON repair,
regeneration and partial results are refused.

## Function tools

For an exact model outside the four static declarations, review Core's
synthetic function check for the selected connection, Profile and contract. A
model listing alone establishes availability. Each round sends the definitions
as functions with `tool_choice: auto`. Together documents
`parallel_tool_calls` only for its Responses API, so it is not sent; if the
model proposes several calls at once, the round returns Core's
`proposal_batch_unsupported` evidence and nothing runs. Replayed calls use
Core's correlation ID as the call ID and carry `index: 0`, which Together's
tool-call schema requires. Tool results go back as tool messages without a
`name`. A rejected proposal is returned as a labelled user-role data message,
since a tool message must answer an earlier call. A round never ends with an
assistant message: the plugin refuses to build one, so the model never
continues text it did not write.

## Reasoning

Together returns some models' chain of thought in a separate `reasoning` or
`reasoning_content` field; it is never returned or stored. The plugin sends no
`reasoning` or `reasoning_effort`, so each model uses its default. Together
recommends passing `reasoning_content` back on later tool rounds for some
models; Core's tool exchange carries no reasoning, so it is not replayed, which
may lower multi-round tool quality. Models that put `<think>` sections inside
the answer text (Together names DeepSeek-R1) have that text returned
unchanged, and a structured request with a non-object schema then fails
validation.

## Context and accounting

The model list's `context_length` becomes the model's context window. Together
says the prompt plus `max_tokens` must fit that length, so there is no separate
output limit; a missing, null or zero value stays unknown for Core's compaction
fallback, and no model revision is claimed. The output budget is sent as
`max_tokens` only when Core sets one, and `context_length_exceeded_behavior`
keeps Together's default (`error`), so nothing is truncated silently. Together
documents no token-counting operation for chat, so each request is estimated as
the UTF-8 size of its native JSON, with image data replaced by a placeholder,
plus a per-image reserve. **Estimated tokens per image** defaults to 6,404,
Together's largest documented image bill (a 2x2 grid of 560-pixel tiles at
1,601 tokens each); **Image token estimates by model** accepts a JSON map of
exact model IDs to other values. These are labelled estimates, not tokenizer
results or capacity guarantees.

## Failures and rate limits

| Together HTTP status | Core failure code |
| --- | --- |
| 400, 413 | `request_rejected` |
| 401 | `authentication_failed` |
| 402 (spend cut-off or credit required), 429 | `rate_or_quota_limited` |
| 403 | `access_denied` |
| 404 | `resource_unavailable` |
| 408, 504, 524 (Cloudflare timeout) | `timeout` |
| 500, 503, 529 (overloaded) and other 5xx | `provider_unavailable` |
| anything else | `provider_failed` |

These codes describe the inference request. When Core prepares a request first,
it reports any failure of the preparation's model-list check as `unavailable`;
inside the plugin, an unanswered model list (timeout or network failure before
anything was sent) is `provider_unavailable`, never `timeout`. A reply that
names a different model, has more than one choice, reports an undocumented
finish reason or carries no answer fails as `provider_failed`. Together
documents silent redirects of some deprecated model IDs to upgraded versions; if
such a reply names the upgraded model, it is refused, and you should select the
new ID. A reply cut short, or one that does not decode when only the
connection's close ended it, is `transport_failed`: the request may have run.

Together may rate-limit serverless traffic during high demand. The plugin reads
no rate-limit or `retry-after` header and passes no status, body, header or
delay to Core. Nothing is retried automatically: a request that may have run at
Together is never sent twice.

## Not provided

Streaming (so passthrough models); embeddings (Together's compatibility page
lists `/v1/embeddings` as dedicated-endpoint only, with no serverless embedding
models); dedicated endpoints, the US-only `us-api.together.ai` endpoint and
Together's Responses, batch, files, fine-tuning, image, audio and video APIs;
regex response formats; safety models; reasoning controls.

## Verification

Focused tests use synthetic responses shaped like Together's documentation and
disposable loopback servers; a guard in each transport child refuses any
non-loopback socket. From this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

On 2026-12-05, unauthenticated GET requests to
`https://api.together.ai/v1/models` returned HTTP 403 (Cloudflare error 1010)
with Python's default urllib agent and HTTP 401 `Missing API key` with the
plugin's agent. No key, account or inference request was involved.

Not yet verified: a live Together account; the model list's real shape (the
API reference page for it was missing on 2026-12-05, so the shape comes from
the legacy Python SDK, which reads a bare JSON array; an `{"object": "list",
"data": [...]}` envelope is accepted too); whether every chat model is typed
`chat`; whether replies echo the requested model ID exactly; the finish reason
reported with a tool call; WebP and GIF support; real model replies and
tool-call behavior; error bodies; creating a connection; and native Windows
execution.

## Together AI documentation used (read 2026-12-05)

[Chat completions API reference](https://docs.together.ai/reference/chat-completions),
[OpenAI compatibility](https://docs.together.ai/docs/inference/openai-compatibility),
[chat overview](https://docs.together.ai/docs/inference/chat/overview),
[chat parameters](https://docs.together.ai/docs/inference/chat/parameters),
[structured outputs](https://docs.together.ai/docs/inference/chat/structured-outputs),
[reasoning](https://docs.together.ai/docs/inference/chat/reasoning),
[function calling](https://docs.together.ai/docs/inference/function-calling/overview),
[single call](https://docs.together.ai/docs/inference/function-calling/single-call),
[parallel calls](https://docs.together.ai/docs/inference/function-calling/parallel),
[function-calling best practices](https://docs.together.ai/docs/inference/function-calling/best-practices),
[recommended models](https://docs.together.ai/docs/inference/recommended-models),
[serverless models](https://docs.together.ai/docs/serverless/models),
[serverless overview](https://docs.together.ai/docs/serverless/overview),
[rate limits](https://docs.together.ai/docs/serverless/rate-limits),
[vision](https://docs.together.ai/docs/inference/vision/overview),
[vision inputs](https://docs.together.ai/docs/inference/vision/inputs),
[error codes](https://docs.together.ai/docs/error-codes),
[deprecations](https://docs.together.ai/docs/deprecations),
[privacy and security](https://docs.together.ai/docs/privacy-and-security),
[zero data retention](https://docs.together.ai/docs/zero-data-retention),
Together's OpenAPI document (server `https://api.together.ai`), and the legacy
[together-python models resource](https://github.com/togethercomputer/together-python/blob/main/src/together/resources/models.py)
and [model types](https://github.com/togethercomputer/together-python/blob/main/src/together/types/models.py).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source, by way of
the Groq provider, and are owned here without cross-plugin runtime imports.
