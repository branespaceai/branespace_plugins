# NVIDIA NIM provider

Connects Branespace to NVIDIA's hosted API catalog (build.nvidia.com), where
NVIDIA runs models as NIM microservices behind an OpenAI-compatible API. This
plugin works with NVIDIA NIM; it is not made or endorsed by NVIDIA. Version
**0.1.1** has not been run against a live NVIDIA account: every check uses
synthetic responses shaped like NVIDIA's API reference and disposable loopback
servers, described under Verification.

Self-hosted NIM is not supported: this version talks only to NVIDIA's hosted
endpoint. See Not provided.

## What it provides

Provider `ai.branespace.provider.nvidia_nim.default` implements `model.infer`
through the hosted Chat Completions API, without streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results;
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility
  only for `nvidia/nemotron-3.5-super-vl-120b-a12b`, the one model whose API
  reference documents tools, `tool_choice`, `parallel_tool_calls`, system and
  tool messages and image input together. Other exact models can qualify
  through Core's check.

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
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.nvidia_nim
branespace plugins enable ai.branespace.provider.nvidia_nim
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.nvidia_nim
```

NVIDIA's quickstart issues an API key from a model page on build.nvidia.com
(**Get API Key**), which enrolls you in the NVIDIA Developer Program; API calls
then draw on trial credits. Create the default connection of type
`ai.branespace.provider.nvidia_nim.connection.account` (shown as **NVIDIA NIM**)
with that key as its `api_key` secret. In the Web Shell, add it under **System >
Settings > Connections** and keep **Use as the default connection for this
service** ticked; after a checkout install, start `branespace serve` with the
same source roots first. For a checkout, the command below also creates it. With
`--secret-values-json-stdin`, the command reads `{"api_key": "..."}` from
standard input, so the key never appears in a command line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.nvidia_nim.connection.account \
  --display-name "NVIDIA NIM" --settings-json '{}' --secret-values-json-stdin --set-default
```

First-run onboarding does not offer NVIDIA NIM yet: offering a new model
provider there needs a Core change.

The key stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to
`integrate.api.nvidia.com`. If Core cannot supply the key, nothing is sent and
the request fails as `access_denied`. Preparing a request (context budgeting)
reads nothing from NVIDIA and does not use the key. A key that NVIDIA rejects
has already been sent; it fails as `authentication_failed` (401) or
`access_denied` (403).

The model selector can fetch the list NVIDIA returns at `GET /v1/models`. That
endpoint is not in NVIDIA's hosted API reference. On 2026-12-05 it answered
without a key with 31 models: chat, embedding, safety, translation and other
models mixed, mostly with only `id`, `object`, `created` and
`owned_by`, and without models the reference documents, such as
`openai/gpt-oss-120b`. A listing therefore proves nothing about chat, image,
tool or JSON support, and it never gates a request: you can enter any exact
model ID by hand. Every row NVIDIA returns is listed, an owner decision for
this version. Choosing an embedding model for chat is expected to fail,
because NVIDIA should refuse the request; that is unverified, since only the
keyless list was read. Guard and translation models, such as
`nvidia/llama-3.1-nemoguard-8b-topic-control` and
`nvidia/riva-translate-4b-instruct-v2`, do answer a chat request, but with a
verdict or a translation, not a general answer.

## What leaves this computer and where it goes

The plugin talks to exactly two fixed destinations; no other URL, proxy or
endpoint setting exists:

- `POST https://integrate.api.nvidia.com/v1/chat/completions` receives the
  request text, attached images (inline base64), the structured-result schema,
  tool definitions, earlier tool calls and their results, the Engine's
  instructions for the round, and the API key.
- `GET https://integrate.api.nvidia.com/v1/models` receives only the API key,
  and only when the model selector asks for the list.

Each request runs in a separate child process. The key and body travel through
its standard input, never its arguments or environment. Redirects and ambient
proxies are refused. Inference has a 120-second deadline and the model list
10 seconds. Responses are capped (16 MiB for inference, 4 MiB for the list).
This is lifecycle custody, not a sandbox, and a timed-out request may still
have run at NVIDIA.

## How NVIDIA handles this data

From the [NVIDIA API Trial Terms of Service](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf),
read on 2026-12-05 (NVIDIA's statements, not guarantees by this plugin). These
trial terms govern use without a paid subscription; subscription terms and
NVIDIA's privacy policy were not reviewed.

- Without a subscription, the API may be used only for internal testing and
  evaluation, not in production, and calls draw on trial credits (section 1).
- You agree not to include confidential information, controlled or sensitive
  data, personal data (unless an API service expressly permits it), payment
  card data or protected health information (section 2.6), nor personal,
  financial, health or governmental information (section 4.3). NVIDIA
  disclaims that its servers are appropriate for such data.
- Except for services such as fine-tuning or as disclosed in the catalog,
  NVIDIA says it will not store or use your content or generated content at
  the end of each API session (section 2.3), but it may log and store them to
  monitor for security or to prevent fraud or abuse (sections 2.4 and 3.3).
- NVIDIA also says it collects user content and generated content, without
  identifying specific users, to improve its products and services, including
  AI models, and logs use for security, fraud or abuse monitoring, shared with
  third-party service providers for that purpose (section 3.3).

Do not send Branespace content to this provider that these terms exclude.

## Request format

Every request sets `stream: false`, because several references stream by
default. Core's output limit is sent as `max_tokens`; without one, NVIDIA's
per-model default applies, which the references give as 512 to 65,536 tokens
(for example 1,024 for `nvidia/nemotron-3.5-bolt-e4b`). The references cap
`max_tokens` at 131,072 for `nvidia/nemotron-3.5-super-vl-120b-a12b` and
65,536 for `nvidia/nemotron-3.5-bolt-e4b`; see Context and accounting.
Text-only content is sent as one string, Core's text blocks joined by a blank
line: every chat reference read accepts string content, and six document only
strings. Content with images keeps ordered content parts. Most request schemas
refuse unknown fields, so the plugin sends only these fields, plus
`response_format` and the tool fields described below.

## Images

Images are sent in their original order as inline base64 data URIs. Some
references document data URIs for `image_url` parts, but none lists accepted
formats, sizes or counts, so the plugin sends PNG and JPEG only: a WebP, GIF
or other image is refused as `request_rejected` before anything is sent. For
`nvidia/nemotron-3.5-bolt-e4b`, whose reference admits only text parts, images
are replaced by Core's notice `[Image input unavailable for this model.]`
before anything is sent. Other models receive the images unchanged; if NVIDIA
rejects them the request fails as `request_rejected` and is not resent without
them. Video and audio input are not sent.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. For an object schema sent to
`nvidia/nemotron-3.5-super-vl-120b-a12b` or `nvidia/nemotron-3.5-bolt-e4b`,
JSON mode (`response_format: json_object`) is also requested; their references
document it. It constrains syntax only. Their `json_schema` mode is not used:
the references do not say which schema keywords it enforces. Core validates
every complete result against the exact schema. One whole-output JSON fence
may be removed; prose search, JSON repair, regeneration and partial results
are refused.

Some references (for example `openai/gpt-oss-120b`) list only user and
assistant roles. A structured request, or a tool round with instructions,
carries a system message, so such a model may refuse it as `request_rejected`.

## Function tools

For an exact model outside the static declaration, review Core's synthetic
function check for the selected connection, Profile and contract. Each round
sends the definitions as functions with `tool_choice: auto` and
`parallel_tool_calls: false`, because Core settles one proposal at a time.
Several references document `tools` but not `parallel_tool_calls` or
`tool_choice` while refusing unknown fields, so a tool round to those models
may be refused as `request_rejected`. Replayed calls use Core's correlation ID
as the call ID, and each replayed call is followed at once by its tool result.

Every request ends with a user or tool message, never an assistant message: a
rejected proposal has no call to answer, so its observation goes back as a
labelled user-role data message, and Core never sends an unsettled proposal (the
plugin refuses one before sending). A response with more than one call, or a
call mixed with text, becomes Core's closed `malformed_proposal` evidence.
NVIDIA documents no special error for a model's own invalid tool call, so an
HTTP 400 is always `request_rejected`. Nothing is retried automatically.

`nvidia/nemotron-3.5-bolt-e4b` documents tools too but is not claimed: its
reference says standalone gateway requests use the model ID
`stg/nvidia/nemotron-3.5-bolt-e4b`, while the model list shows
`nvidia/nemotron-3.5-bolt-e4b`, and it asks for `skip_special_tokens: false`
for tool parsing, which this plugin does not send.

## Reasoning

`nvidia/nemotron-3.5-super-vl-120b-a12b` reasons by default (its reference
gives `reasoning_effort` a default of `high`). The plugin sends no
`reasoning_effort`, `reasoning_budget` or `chat_template_kwargs`, and the
separate `reasoning_content` field in NVIDIA's reply is never returned or
stored. If reasoning uses the output budget, a small budget can end with no
answer text (`max_output_tokens`). This version has no reasoning setting.

## Context and accounting

The plugin reports no context window: Core then uses its compaction fallback
or a per-model override you set. The model list documents no window (one row,
`moonshotai/kimi-k3.1-pro`, carried an undocumented `context_window` on
2026-12-05, which the plugin ignores), and the references read state output
caps, not context windows. For the two models this plugin names, it reports
the documented `max_tokens` cap as the output token limit: 131,072 for
`nvidia/nemotron-3.5-super-vl-120b-a12b` and 65,536 for
`nvidia/nemotron-3.5-bolt-e4b`. Core's prepared requests never ask for more,
and a request that does (Core passes some callers' own `max_output_tokens`
through without preparing the request) fails as `request_rejected` before
anything is sent. Other models report no output limit, even where their
references state a cap.

NVIDIA documents no token-counting operation, so each request is estimated as
the UTF-8 size of its native JSON, with image data replaced by a placeholder,
plus a per-image reserve. **Estimated tokens per image** defaults to 4,096, a
conservative placeholder because NVIDIA documents no per-image token cost;
**Image token estimates by model** accepts a JSON map of exact model IDs to
other values. These are labelled estimates, not tokenizer results or capacity
guarantees. Nothing is truncated.

## Failures and rate limits

| NVIDIA HTTP status | Core failure code |
| --- | --- |
| 400, 409, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 402 (insufficient credits), 429 | `rate_or_quota_limited` |
| 403 | `access_denied` |
| 404 | `resource_unavailable` |
| 202 (result pending), 408, 504 | `timeout` |
| other 500-599 (500: "the invocation ended with an error") | `provider_unavailable` |
| any other 2xx, anything else | `provider_failed` |

The references document 200, 202, 400, 422 and 500 for most models, and some
add 401, 402 and 429. A 202 means NVIDIA accepted the request and is still
running it, to be polled by request ID. This plugin never polls: the outcome is
unknown, so it is reported as `timeout` and never resent. A reply cut short, or
one that does not decode when only the connection's close ended it, is
`transport_failed` for the same reason. The plugin reads no rate-limit header
and passes no status, body, header or delay to Core. A request that may have
run at NVIDIA is never sent twice. A failed model-list read shows only as a
failed list; it never affects inference.

## Not provided

- Self-hosted NIM is not supported. A NIM container answers at an address you
  choose, and NVIDIA's FAQ says NIM does not support API-key authentication
  itself (a service mesh is needed). Supporting it safely needs a separate
  connection type with its own address rules and no NVIDIA key; that is an
  owner decision for a later version.
- Embeddings. NVIDIA's embedding models use a separate `/v1/embeddings`
  request that requires an `input_type` of `query` or `passage`; Core's
  embedding purpose could map to it, but this version does not declare
  embeddings.
- Streaming, polling of pending results, video and audio input, reasoning
  controls, `json_schema` mode, staging (`stg/`) model IDs and claims for
  models other than the one above.

## Verification

Focused tests use synthetic responses shaped like NVIDIA's API reference and
disposable loopback servers; a guard in each transport child refuses any
non-loopback socket. From this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

The keyless model list was read once (HTTP 200) on 2026-12-05; no other
request reached NVIDIA.

Not yet verified: a live NVIDIA account; real model replies; whether a reply
names exactly the requested model (NVIDIA's ChatCompletion schema marks the
reply's `model` optional and says it may differ from a requested alias; the
plugin accepts a reply without `model` but refuses one naming another model,
which then fails as `provider_failed`, an owner decision); whether NVIDIA
enforces the documented request schemas (string-only content, user and
assistant roles only, unknown fields refused); data-URI images for
`nvidia/nemotron-3.5-super-vl-120b-a12b`; tool-call and JSON behavior of each
model; how often NVIDIA answers 202; exact error bodies; whether NVIDIA
accepts Python's default urllib User-Agent; the model list's shape with a key;
creating a connection; and native Windows execution.

## NVIDIA documentation used (read 2026-12-05)

[LLM APIs](https://docs.api.nvidia.com/nim/reference/llm-apis),
[models](https://docs.api.nvidia.com/nim/reference/models-1),
[API catalog quickstart](https://docs.api.nvidia.com/nim/docs/api-quickstart),
[FAQ](https://docs.api.nvidia.com/nim/docs/faq),
[debugging FAQ](https://docs.api.nvidia.com/nim/docs/debugging),
[NIM for LLMs API reference](https://docs.nvidia.com/nim/large-language-models/latest/function-calling.html)
(self-hosted containers),
[API trial terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf),
and the model references for
[nemotron-3.5-super-vl-120b-a12b](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-super-vl-120b-a12b-infer),
[nemotron-3.5-bolt-e4b](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-bolt-e4b-infer),
[nemotron-3.5-embed-1b](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-embed-1b-infer),
[nemotron-3-ultra-550b-a55b](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-ultra-550b-a55b-infer),
[nemotron-3.5-lightning-30b-a3b](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-5-lightning-30b-a3b-infer),
[nemotron-3-nano-omni-30b-a3b-reasoning](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-nano-omni-30b-a3b-reasoning-infer),
[ising-calibration-1.5-31b](https://docs.api.nvidia.com/nim/reference/nvidia-ising-calibration-1-5-31b-infer),
[riva-translate-4b-instruct-v2](https://docs.api.nvidia.com/nim/reference/nvidia-riva-translate-4b-instruct-v2-infer),
[gpt-oss-120b](https://docs.api.nvidia.com/nim/reference/openai-gpt-oss-120b-infer),
[glm-5.3-flash](https://docs.api.nvidia.com/nim/reference/z-ai-glm-5-3-flash-infer),
[kimi-k3.1-pro](https://docs.api.nvidia.com/nim/reference/moonshotai-kimi-k3_1-pro-infer),
[mistral-large-4-1t-a52b](https://docs.api.nvidia.com/nim/reference/mistralai-mistral-large-4-1t-a52b-infer),
[minimax-m3.1-flash](https://docs.api.nvidia.com/nim/reference/minimaxai-minimax-m3-1-flash-infer),
[step-5-preview](https://docs.api.nvidia.com/nim/reference/stepfun-ai-step-5-preview-infer),
[inkling](https://docs.api.nvidia.com/nim/reference/thinkingmachines-inkling-infer)
and [laguna-xs-2.1](https://docs.api.nvidia.com/nim/reference/poolside-laguna-xs-2-1-infer).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source, by way
of the Groq provider, and are owned here without cross-plugin runtime imports.
