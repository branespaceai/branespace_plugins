# Fireworks AI provider

Connects Branespace to Fireworks AI's serverless API, which hosts open models
for chat, vision and function calling. This plugin works with Fireworks AI; it
is not made or endorsed by Fireworks AI. Version **0.1.1** has not been run
against a live Fireworks AI account: every check uses synthetic responses
shaped like Fireworks' documentation, plus Fireworks' replies to requests made
without a key, described under Verification.

## What it provides

Provider `ai.branespace.provider.fireworks.default` implements `model.infer`
through Fireworks' OpenAI-compatible Chat Completions API, without streaming:

- `model.infer.v1` text and `model.infer.contextual.v1` text with images;
- `model.infer.structured.v1` schema-validated results;
- function tools (`model.infer.tools.v1`, `model.infer.contextual_tools.v3`
  and `model.infer.contextual_tools.v4`). The plugin declares compatibility for
  the four models in the "AI agents with tool use" row of Fireworks'
  recommended-models guide: `accounts/fireworks/models/kimi-k3p1-pro`,
  `accounts/fireworks/models/deepseek-v4p1-flash-1017`,
  `accounts/fireworks/models/glm-5p3` and `accounts/fireworks/models/minimax-m3`.
  Other exact models can qualify through Core's reviewed check. Every tool
  round, claimed or not, also needs the model's own Fireworks record to say
  `supportsTools`.

## Model IDs

The plugin accepts one form only: a model resource name,
`accounts/<account>/models/<model>`, where both IDs follow Fireworks' resource
ID rule (1 to 63 characters of `a-z`, `0-9` and `-`, starting with a letter and
not ending with `-`). Fireworks' own serverless models live under
`accounts/fireworks/models/`. Everything else is refused before anything is
sent:

- Nexus `auto` and closed-model IDs such as `claude-opus-5-5`, which Fireworks
  can forward to Anthropic, OpenAI or Amazon Bedrock under an account's
  Provider Keys;
- routers, including the Fast, Ultra-fast and Flex IDs and the US-only IDs
  (`accounts/fireworks/routers/...`);
- deployments (`accounts/<account>/deployments/<id>`) and `#` deployment
  suffixes;
- short IDs such as `glm-5p3` and every other form.

Before a request is prepared, the plugin reads the selected model's Fireworks
record (Get Model). The model must exist for the key and must not be
uploading, validating or failed; otherwise the request fails as
`resource_unavailable` and no content is sent.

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
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.fireworks
branespace plugins enable ai.branespace.provider.fireworks
branespace plugins activate --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins ai.branespace.provider.fireworks
```

Whichever way you installed it, create the default connection of type
`ai.branespace.provider.fireworks.connection.account` (shown as **Fireworks
AI**) with a Fireworks API key as its `api_key` secret. In the Web Shell, add it
under **System > Settings > Connections** and keep **Use as the default
connection for this service** ticked; after a checkout install, start
`branespace serve` with the same source roots first. For a checkout, the command
below also creates it. With `--secret-values-json-stdin`, the command reads
`{"api_key": "..."}` from standard input, so the key never appears in a command
line:

```sh
branespace connections onboard --plugin-source-root /path/to/branespace/plugins \
  --plugin-source-root /path/to/branespace_plugins \
  --connection-type-id ai.branespace.provider.fireworks.connection.account \
  --display-name "Fireworks AI" --settings-json '{}' --secret-values-json-stdin --set-default
```

First-run onboarding does not offer Fireworks AI yet: offering a new model
provider there needs a Core change.

The key stays in Core's vault. The plugin reads it by requirement name for
each request and sends it only as the `Authorization: Bearer` header to
Fireworks. If Core cannot supply the key, nothing is sent. When Core prepares
a request before dispatch (context budgeting), the key is first used for the
Get Model check, and Core reports a failure there as `unavailable`; a request
dispatched without preparation makes the same check itself and reports its
failure code (for a rejected key, `authentication_failed`).

The model selector lists the first page (up to 200 models) of Fireworks'
serverless models, as its serverless FAQ describes: models in the `fireworks`
account with `supports_serverless=true`, keeping those with a chat
configuration that are not uploading, validating or failed. A listing proves
availability only. You can also enter a model resource name by hand.

A malformed model record in the list (for example a `contextLength` that is not
a non-negative whole number, or a feature flag that is not true or false) or a
model listed twice only leaves that model out of the model selector, as long as
the page as a whole is valid JSON and a well-formed page of at most 200 models.
Any other page, for example one where a single record repeats a member name or
holds `NaN` or an integer too long to read, leaves the model selector
unavailable until Fireworks fixes it. Requests never use the list: each one
reads the selected model's own record (Get Model), which is checked strictly,
so a malformed record there fails the request before anything is sent.

## What leaves this computer and where it goes

The plugin talks only to `api.fireworks.ai`, over three kinds of request; no
other URL, regional endpoint, proxy or endpoint setting exists:

- `POST https://api.fireworks.ai/inference/v1/chat/completions` receives the
  request text, attached images (inline base64), the structured-result schema,
  tool definitions, earlier tool calls and their results, the Engine's
  instructions for the round, and the API key.
- `GET https://api.fireworks.ai/v1/<model resource name>` (Get Model) receives
  the API key and, in its path, the selected model's name. It runs before each
  inference.
- `GET https://api.fireworks.ai/v1/accounts/fireworks/models?filter=supports_serverless%3Dtrue&pageSize=200`
  (List Models) receives only the API key. It fills the model selector.

Both the transport's parent and its child accept exactly these: the chat URL
for POST, the list URL for GET, and for Get Model only a path that is one
resource name. Every request carries the fixed header
`User-Agent: Branespace-Fireworks-Provider/0.1` instead of Python's default.
Each request runs in a separate child process. The key and body travel through
its standard input, never its arguments or environment. Redirects and ambient
proxies are refused. Inference has a 120-second deadline, Get Model 10 seconds
and the list 20 seconds. Responses are capped (16 MiB for inference and the
list, 4 MiB for Get Model). This is lifecycle custody, not a sandbox, and a
timed-out request may still have run at Fireworks.

Fireworks' model records include fields such as the creator's e-mail address.
The plugin reads only the name, state, chat configuration, context length,
image and tool flags, serverless flag and creation time; nothing else is kept,
logged or shown.

## How Fireworks handles this data

From Fireworks' data handling, zero data retention policy and inference
location pages, read on 2026-12-05 (Fireworks' statements, not guarantees by
this plugin):

- Fireworks says it does not log or store prompt or generation data for open
  models without explicit opt-in: the data exists only in volatile memory for
  the request, and with prompt caching some prompt data and KV caches may stay
  in volatile memory for several minutes. Metadata such as token counts is
  logged. The exceptions (Batch API, Responses API with `store`) are not used by
  this plugin.
- Enterprise admins can turn on an account-wide Zero Data Retention policy that
  rejects requests and jobs that would persist content; chat completions stay
  allowed.
- Closed models that Fireworks forwards to Anthropic, OpenAI or Bedrock follow
  those providers' policies; this plugin refuses their IDs.
- An Enterprise account restricted to a region (for example US) must use that
  region's endpoint (`us.api.fireworks.ai`), which this plugin does not use, so
  its requests are rejected there.

## Images

Images go only to a model whose Fireworks record sets `supportsImageInput` to
true; an omitted or false flag counts as no image input. For any other model,
images are replaced by Core's notice `[Image input unavailable for this model.]`
before anything is sent, and a request with nothing but images fails as
`request_rejected` with nothing sent. Images are sent in their original order as
inline data URLs. Fireworks' vision guide lists PNG, JPEG, GIF, BMP, TIFF and
PPM; Core supplies PNG, JPEG and GIF here, and WebP and other types fail as
`request_rejected` before anything is sent. Fireworks allows at most 120 images
per request and under 10 MB of base64 images in total; the plugin does not
pre-check these, and Fireworks' refusal fails as `request_rejected` without a
resend. Fireworks applies its default special-token protection (safe
tokenization) on a best-effort basis, only to text-only requests on models
that support it.

## Structured results

The exact result schema is sent as a system instruction, and consumer text
keeps its order. Every request also carries `response_format`
`{"type": "json_schema", "json_schema": {"name": "branespace_result", "schema":
...}}`, as Fireworks' structured-outputs guide recommends (schema in both the
prompt and the response format). Fireworks enforces the schema during
generation, treats object schemas with `properties` as closed, and turns
reasoning output off for this format. Core validates every complete result
against the exact schema. One whole-output JSON fence may be removed; prose
search, JSON repair, regeneration and partial results are refused.

## Function tools

For an exact model outside the four static declarations, review Core's
synthetic function check for the selected connection, Profile and contract. A
listing alone establishes availability. Before a tool round, the model's
Fireworks record must set `supportsTools` to true, as Fireworks' tool-calling
guide advises; otherwise the round fails as `request_rejected` with nothing
sent. Each round sends the definitions as functions with `tool_choice: auto`
and `parallel_tool_calls: false`; if the model still proposes several calls,
the round returns Core's `proposal_batch_unsupported` evidence and nothing
runs. Replayed calls use Core's correlation ID as the call ID and `content:
null`, as Fireworks' message schema allows. Tool results go back as tool
messages. A rejected proposal is returned as a labelled user-role data message,
since a tool message must answer an earlier call. A round never ends with an
assistant message: the plugin refuses to build one, so the model never
continues text it did not write.

## Reasoning

Fireworks returns some models' reasoning in a separate `reasoning_content`
field; it is never returned or stored. The plugin sends no `reasoning_effort`
or thinking settings, so each model uses its default. Fireworks says models
with interleaved thinking must receive earlier `reasoning_content` on later
tool rounds; Core's tool exchange carries no reasoning, so it is not replayed,
which may lower multi-round tool quality. Fireworks notes that some models put
reasoning directly in the answer text instead; for plain text requests that
text is returned unchanged.

## Context and accounting

The model record's `contextLength` becomes the model's context window. Fireworks
reports no separate output limit, so none is claimed; an omitted or zero value
stays unknown for Core's compaction fallback, and no model revision is claimed.
The output budget is sent as `max_tokens` only when Core sets one; otherwise
Fireworks applies its default of 2,048 tokens. Fireworks' default
`context_length_exceeded_behavior` is `truncate`: when the prompt plus
`max_tokens` exceeds the window, Fireworks lowers `max_tokens` to fit, and a
reply cut short that way reports `max_output_tokens`. Fireworks documents no
token-counting operation for chat, so each request is estimated as the UTF-8
size of its native JSON, with image data replaced by a placeholder, plus a
per-image reserve. **Estimated tokens per image** defaults to 10,549, the
largest count in Fireworks' tokens-per-image FAQ (one 3840x2160 image on
Qwen2.5 VL; other models count differently); **Image token estimates by model**
accepts a JSON map of exact model resource names to other values. These are
labelled estimates, not tokenizer results or capacity guarantees.

## Failures and rate limits

| Fireworks HTTP status | Core failure code |
| --- | --- |
| 400, 405, 413, 422 | `request_rejected` |
| 401 | `authentication_failed` |
| 402 (no paid plan or usage limit), 429 | `rate_or_quota_limited` |
| 403, 412 (account suspended or LoRA load failure) | `access_denied` |
| 404 | `resource_unavailable` |
| 408, 504, 524 (CDN origin timeout; the request may have run) | `timeout` |
| 500, 502, 503, 520 and other 5xx | `provider_unavailable` |
| anything else | `provider_failed` |

These codes describe the inference request. When Core prepares a request first,
it reports any failure of the preparation's Get Model check as `unavailable`;
inside the plugin, an unanswered Get Model read (timeout or network failure
before anything was sent) is `provider_unavailable`, never `timeout`. A reply
must name the requested model, either its full resource name or, for
`accounts/fireworks/models/<model>`, the short `<model>` that Fireworks' Nexus
docs show in the reply's `model` field. A reply that names another model, has
more than one choice, reports an undocumented finish reason or carries no answer
fails as `provider_failed`. A reply cut short, or one that does not decode when
only the connection's close ended it, is `transport_failed`: the request may
have run.

The plugin reads no rate-limit or `retry-after` header and passes no status,
body, header or delay to Core. Nothing is retried automatically: a request that
may have run at Fireworks is never sent twice.

## Not provided

Streaming; embeddings (Fireworks documents an OpenAI-compatible
`/inference/v1/embeddings`, but its embedding models use other ID forms such as
`fireworks/qwen3-embedding-8b` or Hugging Face IDs, so they are a follow-up);
Nexus, routers, deployments and the US-only endpoint; Priority and Spot service
tiers; Fireworks' Completions, Responses and Anthropic-compatible Messages
APIs; batch, files (`mm_file://`), image URLs, video input, grammar mode and
reasoning controls.

## Verification

Focused tests use synthetic responses shaped like Fireworks' documentation and
disposable loopback servers; a guard in each transport child refuses any
non-loopback socket. From this folder, with Core's Python 3.14 checkout:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

On 2026-12-05, GET requests without a key to the List Models URL above and to
`https://api.fireworks.ai/v1/accounts/fireworks/models/glm-5p3` returned HTTP
401 with Fireworks' JSON error (`"code": "UNAUTHORIZED"`), both with Python's
default urllib agent and with the plugin's. The tests reuse that error
envelope. No key, account or inference request was involved.

Not yet verified: a live Fireworks account; the real Get Model and List Models
bodies (the shapes come from the API reference, with fields omitted the way
proto3 JSON omits defaults); whether every chat model carries a
`conversationConfig` and `supportsTools`; whether the list reflects an
Enterprise account's model-access settings; the `model` value in real replies;
whether models in other accounts serve without a deployment ID; whether every
model accepts `parallel_tool_calls: false`; the finish reason reported with a
tool call; non-object structured roots; real model replies and tool-call
behavior; error bodies other than the 401 above; creating a connection; and
native Windows execution.

## Fireworks AI documentation used (read 2026-12-05)

[Create chat completion](https://docs.fireworks.ai/api-reference/post-chatcompletions),
[Get Model](https://docs.fireworks.ai/api-reference/get-model),
[List Models](https://docs.fireworks.ai/api-reference/list-models),
[API introduction](https://docs.fireworks.ai/api-reference/introduction),
[concepts](https://docs.fireworks.ai/getting-started/concepts),
[OpenAI compatibility](https://docs.fireworks.ai/tools-sdks/openai-compatibility),
[querying text models](https://docs.fireworks.ai/guides/querying-text-models),
[tool calling](https://docs.fireworks.ai/guides/function-calling),
[vision models](https://docs.fireworks.ai/guides/querying-vision-language-models),
[tokens per image](https://docs.fireworks.ai/faq-new/billing-pricing/how-many-tokens-per-image),
[structured outputs](https://docs.fireworks.ai/structured-responses/structured-response-formatting),
[reasoning](https://docs.fireworks.ai/guides/reasoning),
[recommended models](https://docs.fireworks.ai/guides/recommended-models),
[serverless availability FAQ](https://docs.fireworks.ai/faq-new/models-inference/how-to-check-if-a-model-is-available-on-serverless),
[serverless modes](https://docs.fireworks.ai/serverless/serverless-modes),
[US-only serverless](https://docs.fireworks.ai/serverless/us-only-serverless),
[rate limits](https://docs.fireworks.ai/serverless/rate-limits),
[inference error codes](https://docs.fireworks.ai/guides/inference-error-codes),
[data handling](https://docs.fireworks.ai/guides/security_compliance/data_handling),
[zero data retention policy](https://docs.fireworks.ai/accounts/zero-data-retention),
[inference location](https://docs.fireworks.ai/accounts/inference-and-dedicated-training-location),
[Nexus Auto](https://docs.fireworks.ai/nexus/auto),
[Nexus open models](https://docs.fireworks.ai/nexus/open-models) and
[embeddings](https://docs.fireworks.ai/guides/querying-embeddings-models).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody tests
derive from the first-party Anthropic and vLLM providers' AGPL source, by way of
the Groq provider, and are owned here without cross-plugin runtime imports.
