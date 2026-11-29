# Groq provider

Connects Branespace to Groq's cloud API, which serves open-weight models with
fast inference. This is an independent plugin: it is not made, endorsed or
supported by Groq. Version **0.1.1** is an R&D candidate. It has not been run
against a live Groq account; every check so far uses synthetic responses.

## What it provides

Provider `ai.branespace.provider.groq.default` implements `model.infer` through
Groq's OpenAI-compatible Chat Completions API, without streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results (Memory retention);
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility for
  `llama-3.1-8b-instant`, `llama-3.3-70b-versatile`, `openai/gpt-oss-120b`
  and `openai/gpt-oss-20b`. Other exact models can qualify through Core's check.

## Setup

Select **Groq** during first-run setup when the plugin is present in the
installation sources.

For local development, install, enable and activate it with
`branespace plugins`, passing this repository as an explicit
`--plugin-source-root` alongside Core's `plugins` folder (`enable` takes no
source roots). A new home first needs Core's `ai.branespace.core.models`, the
`model.infer` steward, installed and enabled the same way.

```sh
branespace plugins install --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.groq
branespace plugins enable ai.branespace.provider.groq
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.groq
```

Then create the default connection of type
`ai.branespace.provider.groq.connection.account` (shown as **Groq**) with a
Groq API key as its `api_key` secret. With `--secret-values-json-stdin`, the
command below reads `{"api_key": "..."}` from standard input, so the key never
appears in a command line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.groq.connection.account \
  --display-name Groq --settings-json '{}' --secret-values-json-stdin --set-default
```

The key stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to Groq.
If Core cannot supply the key, nothing is sent. When Core prepares a request
before dispatch (context budgeting), the key is first used for the model-list
check and Core reports a failure there as `unavailable`; a request dispatched
without preparation fails as `access_denied`. A key that Groq rejects, such as
one revoked in Groq's console, has already been sent: it fails as
`unavailable` during preparation, or as `authentication_failed` without it.

The model selector can fetch the models Groq lists for the account. A listing
proves account availability only, not image, tool or JSON support. You can
also enter an exact model ID by hand; it is checked against the account list
when a request is prepared.

## What leaves this computer and where it goes

The plugin talks to exactly two fixed destinations; no other URL, proxy or
endpoint setting exists:

- `POST https://api.groq.com/openai/v1/chat/completions` receives the request
  text, attached images (inline base64), the structured-result schema, tool
  definitions, earlier tool calls and their results, the Engine's instructions
  for the round, and the API key.
- `GET https://api.groq.com/openai/v1/models` receives only the API key. It is
  used for the model list and, before each inference, to read the selected
  model's context window and completion limit.

Each request runs in a separate child process. The key and body travel through
its standard input, never its arguments or environment. Redirects and ambient
proxies are refused. Inference has a 120-second deadline and the model list
10 seconds. Responses are capped (16 MiB for inference, 4 MiB for the list).
This is lifecycle custody, not a sandbox, and a timed-out request may still
have run at Groq.

## How Groq handles this data

From Groq's [Your Data in GroqCloud](https://console.groq.com/docs/your-data)
page, read on 2026-11-27 (Groq's statements, not guarantees by this plugin):

- By default, Groq does not retain customer data for inference requests.
- Groq may temporarily log inputs and outputs, for up to 30 days, while
  troubleshooting errors that affect reliability or investigating suspected
  abuse. Customers can opt out in Groq's Data Controls settings.
- Any customer can enable Zero Data Retention in Data Controls; Groq then
  keeps no customer data for reliability and abuse monitoring.
- Groq says retained customer data is stored in Google Cloud Platform buckets
  in the United States. Usage metadata, which excludes inputs and outputs, is
  always collected.

## Images

Images are sent in their original order as inline data URLs (PNG, JPEG, WebP
or GIF; Groq's vision guide does not list accepted formats). That guide lists
`qwen/qwen3.8-27b` (up to 3 images) and `meta-models/muse-spark-open` (up to 5,
limited preview) as image models. For the four claimed tool models, which are
text models, images are replaced by Core's notice
`[Image input unavailable for this model.]` before anything is sent. Other
models receive the images unchanged. If such a model rejects them, the request
fails as `request_rejected`; the plugin does not resend it without the images,
because Groq documents no error that definitively identifies an image refusal.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. For an object schema, Groq's JSON Object Mode is also
requested; it constrains syntax only. Groq's strict `json_schema` mode is not
used: Groq documents it for some models only and requires every property to be
required, which Core's schema language does not. Core validates every complete
result against the exact schema. One whole-output JSON fence may be removed;
prose search, JSON repair, regeneration and partial results are refused. If
Groq itself refuses the model's invalid JSON (HTTP 400 carrying
`failed_generation`, described under Function tools), the request fails as
`provider_failed`.

## Function tools

For an exact model outside the four static declarations, review Core's synthetic
function check for the selected connection, Profile and contract. A model
listing alone establishes availability. The adapter refuses the two Groq
Compound systems, which used provider-hosted tools. Each round sends
the definitions as functions with `tool_choice: auto` and
`parallel_tool_calls: false`, because Core settles one proposal at a time.
Replayed calls use Core's correlation ID as the call ID. A rejected proposal is
returned to the model as a labelled user-role data message, since a tool
message must answer an earlier call. Groq's built-in tools (web search, code
execution, remote MCP) are never requested, and a response that reports
server-side executed tools fails as `provider_failed`.

Groq checks a model's tool call before returning it. Groq's local tool-calling
guide says an invalid generated call comes back as HTTP 400 with the failed
output in `failed_generation`. The plugin recognizes only that exact shape:
status 400 on the chat request, `error.type` `invalid_request_error`, a
string `error.failed_generation`, and an `error.code` that is absent,
`tool_use_failed` or `json_validate_failed`. The error body is read only in the
transport child, up to the response size cap, and never passed on. A tool
round then returns Core's `malformed_proposal` evidence
(`proposal_malformed`), so the model can repair its call in the next round; no
tool ran. Nothing is retried automatically.

## Reasoning

A separate `reasoning` field in Groq's reply is never returned or stored. The
plugin sends no `reasoning_format`, `include_reasoning` or `reasoning_effort`:
support differs by model and unsupported values return an error. Some models'
default `raw` format puts `<think>` sections inside the answer text; ordinary
text replies are returned unchanged, and a structured request with a non-object
schema then fails validation. This version has no reasoning-effort setting.

## Context and accounting

The model list's `context_window` and `max_completion_tokens` become the
model's context facts; absent values stay unknown for Core's compaction
fallback, and no model revision is claimed. Groq documents no token-counting
operation, so each request is estimated as the UTF-8 size of its native JSON,
with image data replaced by a placeholder, plus a per-image reserve.
**Estimated tokens per image** defaults to 2,048, the per-image cost Groq
documents for `qwen/qwen3.8-27b`; **Image token estimates by model** accepts a
JSON map of exact model IDs to other values. These are labelled estimates, not
tokenizer results or capacity guarantees. Nothing is truncated.

## Failures and rate limits

| Groq HTTP status | Core failure code |
| --- | --- |
| 400 carrying `failed_generation` (see Function tools) | malformed proposal in a tool round, otherwise `provider_failed` |
| other 400, 409, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 403 | `access_denied` |
| 404 | `resource_unavailable` |
| 429 | `rate_or_quota_limited` |
| 498 (flex tier capacity), 500-599 | `provider_unavailable` |
| 408, 504 | `timeout` |
| anything else | `provider_failed` |

These codes describe the inference request. When Core prepares a request
first, it reports any failure of the preparation's model-list check, including
a 401, as `unavailable`.

Groq applies rate limits per organization (requests and tokens per minute and
per day). The plugin reads none of Groq's `x-ratelimit-*` or `retry-after`
headers and passes no status, body, header or delay to Core. Nothing is retried
automatically: a request that may have run at Groq is never sent twice.

## Not provided

Streaming; embeddings (Groq's API reference documents no embeddings endpoint);
speech-to-text and text-to-speech (Core has no speech contract); the Responses,
batch, files and fine-tuning APIs; Groq built-in tools and remote MCP; service
tiers; reasoning effort.

## Verification

Focused tests use synthetic responses shaped like Groq's documentation and
disposable loopback servers; a guard in each transport child refuses any
non-loopback socket. From this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

A disposable Core home installed, enabled and activated the plugin with Core's
`plugins` folder and this repository as source roots, and selected its
`model.infer` route; no connection, key or Groq request was involved.

Not yet verified: a live Groq account, real model replies, tool-call and JSON
behavior of each model, the exact error body Groq returns for an invalid tool
call or invalid JSON, whether Groq accepts Python's default urllib User-Agent,
creating a connection, and native Windows execution.

## Groq documentation used (read 2026-11-27)

The `failed_generation` behavior is taken from the local tool-calling guide as
read during review on 2026-11-28. The page could not be re-read when this was
written, because console.groq.com returned HTTP 403.

[API reference](https://console.groq.com/docs/api-reference),
[OpenAI compatibility](https://console.groq.com/docs/openai),
[errors](https://console.groq.com/docs/errors),
[rate limits](https://console.groq.com/docs/rate-limits),
[models](https://console.groq.com/docs/models),
[vision](https://console.groq.com/docs/vision),
[tool use](https://console.groq.com/docs/tool-use),
[model deprecations](https://console.groq.com/docs/deprecations),
[local tool calling](https://console.groq.com/docs/tool-use/local-tool-calling),
[built-in tools](https://console.groq.com/docs/tool-use/built-in-tools),
[structured outputs](https://console.groq.com/docs/structured-outputs),
[reasoning](https://console.groq.com/docs/reasoning),
[your data](https://console.groq.com/docs/your-data).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source and are
owned here without cross-plugin runtime imports.
