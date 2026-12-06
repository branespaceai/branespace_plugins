# Cerebras provider

Connects Branespace to Cerebras Inference, Cerebras's cloud API for fast
open-model inference. This plugin works with Cerebras; it is not made or
endorsed by Cerebras. Version **0.1.1** has not been run against a live
Cerebras account: every check uses synthetic responses shaped like Cerebras's
documentation and disposable loopback servers, described under Verification.

## What it provides

Provider `ai.branespace.provider.cerebras.default` implements `model.infer`
through Cerebras's OpenAI-compatible Chat Completions API, without streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results;
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility for
  `gpt-oss-120b` and `qwen-3.8-27b`, the two Shared Inference models in
  Cerebras's tool calling guide. Other exact models can qualify through Core's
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
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.cerebras
branespace plugins enable ai.branespace.provider.cerebras
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.cerebras
```

Whichever way you installed it, create the default connection of type
`ai.branespace.provider.cerebras.connection.account` (shown as **Cerebras**)
with a Cerebras API key as its `api_key` secret. In the Web Shell, add it under
**System > Settings > Connections** and keep **Use as the default connection for
this service** ticked; after a checkout install, start `branespace serve` with
the same source roots first. For a checkout, the command below also creates it.
With `--secret-values-json-stdin`, the command reads `{"api_key": "..."}` from
standard input, so the key never appears in a command line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.cerebras.connection.account \
  --display-name Cerebras --settings-json '{}' --secret-values-json-stdin --set-default
```

First-run onboarding does not offer Cerebras yet: offering a new model
provider there needs a Core change.

The key stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to
Cerebras. If Core cannot supply the key, nothing is sent. When Core prepares a
request before dispatch (context budgeting), the key is first used for the
model-list check, and Core reports a failure there as `unavailable`; a request
dispatched without preparation fails as `access_denied`. A key that Cerebras
rejects has already been sent: it fails as `unavailable` during preparation, or
as `authentication_failed` without it.

The model selector can fetch the models Cerebras lists for the key. A listing
proves availability only, not image, tool or JSON support. You can also enter
an exact model ID by hand; it must appear in the account's model list when a
request is prepared. Dedicated Inference uses an endpoint ID as the model; this
works only if the account list returns that ID, which Cerebras does not
document.

## What leaves this computer and where it goes

The plugin talks to exactly two fixed destinations; no other URL, proxy or
endpoint setting exists:

- `POST https://api.cerebras.ai/v1/chat/completions` receives the request
  text, attached images (inline base64), the structured-result schema, tool
  definitions, earlier tool calls and their results, the Engine's instructions
  for the round, and the API key.
- `GET https://api.cerebras.ai/v1/models` receives only the API key. It is
  read before each prepared inference to confirm that the selected model is
  available, and for the model list.

Each request runs in a separate child process. The key and body travel through
its standard input, never its arguments or environment. Redirects and ambient
proxies are refused. Inference has a 120-second deadline and the model list
10 seconds. Responses are capped (16 MiB for inference, 4 MiB for the list).
This is lifecycle custody, not a sandbox, and a timed-out request may still
have run at Cerebras.

Cerebras also publishes a keyless model list with capabilities and limits
(`https://api.cerebras.ai/public/v1/models`). The plugin does not read it; see
Context and accounting.

## How Cerebras handles this data

From Cerebras's [policies page](https://www.cerebras.ai/policies), read on
2026-12-05 (Cerebras's statements, not guarantees by this plugin):

- Cerebras says it does not store, leverage or share any inputs or outputs
  from its AI services, deletes data once it is no longer needed to provide the
  inference service, and may process data in the United States or other
  countries.
- Prompt caching is automatic for every request: prompt blocks stay in memory
  for at least 5 minutes and up to 1 hour, are never persisted and are never
  shared between organizations
  ([prompt caching](https://inference-docs.cerebras.ai/capabilities/prompt-caching)).
- Original image payloads are not persisted; image tokens and embeddings may
  be cached the same way ([image inputs](https://inference-docs.cerebras.ai/capabilities/image-inputs)).
- The console's request logs can be filtered by model, API key, date and
  status ([usage monitoring](https://inference-docs.cerebras.ai/console/usage-monitoring)).
  Whether they hold request content is not documented.

Cerebras's terms of service were not reviewed for this version.

## Images

Images are sent in their original order as inline base64 data URIs. Cerebras
accepts PNG and JPEG only, so a WebP, GIF or other image is refused as
`request_rejected` before anything is sent. Cerebras's image input guide (a
public preview) lists `qwen-3.8-27b` as the only Shared Inference image model,
with up to 2 images per request on Free Trial accounts and 10 on Pay as You
Go, a 10 MiB total request payload and 15,000 pixels per side. For
`gpt-oss-120b`, images are replaced by Core's notice `[Image input unavailable
for this model.]` before anything is sent. Other models receive the images unchanged;
if Cerebras rejects them the request fails as `request_rejected` and is not
resent without them.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. For an object schema sent to `gpt-oss-120b` or
`qwen-3.8-27b`, JSON mode (`response_format: json_object`) is also requested;
Cerebras's structured outputs guide documents it for those two models. It
constrains syntax only. Strict `json_schema` mode is not used: it requires
`additionalProperties: false` everywhere and rejects keywords such as
`pattern`, `format`, `minItems` and `oneOf` that Core schemas may use. Core
validates every complete result against the exact schema. One whole-output JSON
fence may be removed; prose search, JSON repair, regeneration and partial
results are refused.

## Function tools

For an exact model outside the two static declarations, review Core's
synthetic function check for the selected connection, Profile and contract.
Each round sends the definitions as functions with `tool_choice: auto` and
`parallel_tool_calls: false`, because Core settles one proposal at a time.
Replayed calls use Core's correlation ID as the call ID, and each replayed call
is followed at once by its tool result, which Cerebras's API version 2 requires.

Every request ends with a user or tool message, never an assistant message: a
rejected proposal has no call to answer, so its observation goes back as a
labelled user-role data message, and Core never sends an unsettled proposal (the
plugin refuses one before sending). A response with more than one call, or a
call mixed with text, becomes Core's closed `malformed_proposal` evidence.
Cerebras documents no special error for a model's own invalid tool call, so an
HTTP 400 is always `request_rejected`. Nothing is retried automatically.
Cerebras notes that `gpt-oss-120b` may call tools that were not specified;
such a call names no declared tool, so Core does not run it.

## Reasoning

Both claimed models reason by default (`gpt-oss-120b` at medium effort,
`qwen-3.8-27b` at high). The plugin sends no `reasoning_effort`,
`reasoning_format` or `clear_thinking`, and the separate `reasoning` field in
Cerebras's reply is never returned or stored. Reasoning tokens count toward
`max_completion_tokens`, so a small output budget can end with no answer text
(`max_output_tokens`). This version has no reasoning-effort setting.

## Context and accounting

The plugin reports no context window and no output limit: Core then uses its
compaction fallback or a per-model override you set. Cerebras's authenticated
model list documents only `id`, `object`, `created` and `owned_by`. The keyless
public list does carry limits, but they do not follow the account's tier: on
2026-12-05 it gave `gpt-oss-120b` a 131,072-token context, which Cerebras's
model pages give for paid tiers (Free Trial: 65k), and `qwen-3.8-27b` 65,536,
its Free Trial value (paid: 131,072). Using it would overstate the window for
some accounts.

Cerebras documents no token-counting operation, so each request is estimated as
the UTF-8 size of its native JSON, with image data replaced by a placeholder,
plus a per-image reserve. **Estimated tokens per image** defaults to 2,304, the
maximum image tokens Cerebras documents for one `qwen-3.8-27b` image; **Image
token estimates by model** accepts a JSON map of exact model IDs to other
values. These are labelled estimates, not tokenizer results or capacity
guarantees. Nothing is truncated.

## Failures and rate limits

| Cerebras HTTP status | Core failure code |
| --- | --- |
| 400, 409, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 402 (payment required), 429 | `rate_or_quota_limited` |
| 403 | `access_denied` |
| 404 | `resource_unavailable` |
| 408, 504 | `timeout` |
| other 500-599 (including 503) | `provider_unavailable` |
| a 2xx other than 200, anything else | `provider_failed` |

These codes describe the inference request. A reply cut short, or one that
does not decode when only the connection's close ended it, is the uncertain
`transport_failed`: the request may have run. The model-list check during
preparation sends no content: if it times out, fails on the network or gets a
list that may have been cut, the plugin reports `provider_unavailable`, never
the uncertain `timeout` or `transport_failed`, and nothing else is sent.

Cerebras applies rate limits per organization and per model, with separate
uncached and total token buckets. The plugin reads no rate-limit header and
passes no status, body, header or delay to Core. A request that may have run at
Cerebras is never sent twice.

## Not provided

Streaming; embeddings (Cerebras documents no embeddings endpoint); service
tiers (private preview); reasoning effort; prompt-caching controls; claims for
Dedicated Inference endpoints; the keyless public model list.

## Verification

Focused tests use synthetic responses shaped like Cerebras's documentation and
disposable loopback servers; a guard in each transport child refuses any
non-loopback socket. From this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

The keyless public list was read once (HTTP 200) and the authenticated list
answered HTTP 403 without a key, both on 2026-12-05; no other request reached
Cerebras.

Not yet verified: a live Cerebras account, real model replies, the shape of
the authenticated model list, whether a live reply names exactly the requested
model (the API reference's 200-response examples show `model` equal to the
requested `qwen-3.8-27b`; the plugin refuses a reply naming another model or
none, so a different spelling would fail every request as `provider_failed`),
tool-call and JSON behavior of each model, Cerebras's
exact error bodies, whether Cerebras accepts Python's default urllib
User-Agent, creating a connection, and native Windows execution.

## Cerebras documentation used (read 2026-12-05)

[OpenAI compatibility](https://inference-docs.cerebras.ai/resources/openai),
[chat completions](https://inference-docs.cerebras.ai/api-reference/chat-completions),
[list models](https://inference-docs.cerebras.ai/api-reference/models/list-models),
[public models](https://inference-docs.cerebras.ai/api-reference/models/public-models),
[API versions](https://inference-docs.cerebras.ai/api-reference/versions),
[models](https://inference-docs.cerebras.ai/models/overview),
[qwen-3.8-27b](https://inference-docs.cerebras.ai/models/qwen-3.8-27b),
[gpt-oss-120b](https://inference-docs.cerebras.ai/models/openai-oss),
[tool calling](https://inference-docs.cerebras.ai/capabilities/tool-use),
[structured outputs](https://inference-docs.cerebras.ai/capabilities/structured-outputs),
[image inputs](https://inference-docs.cerebras.ai/capabilities/image-inputs),
[reasoning](https://inference-docs.cerebras.ai/capabilities/reasoning),
[service tiers](https://inference-docs.cerebras.ai/capabilities/service-tiers),
[errors](https://inference-docs.cerebras.ai/support/error),
[rate limits](https://inference-docs.cerebras.ai/support/rate-limits),
[deprecations](https://inference-docs.cerebras.ai/support/deprecation),
[API keys](https://inference-docs.cerebras.ai/console/api-keys),
[prompt caching](https://inference-docs.cerebras.ai/capabilities/prompt-caching),
[usage monitoring](https://inference-docs.cerebras.ai/console/usage-monitoring),
[policies](https://www.cerebras.ai/policies).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source, by way
of the Groq provider, and are owned here without cross-plugin runtime imports.
