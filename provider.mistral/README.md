# Mistral AI provider

Use your own Mistral AI account for Branespace model inference and text
embeddings. Source version **0.2.0** is an R&D candidate: it has **not been run
against a live Mistral account**, and no paid request has been made.

This is an independent plugin. It is not made, endorsed or supported by
Mistral AI. "Mistral AI" names the service it connects to.

## What it does

- `model.infer` through Mistral's Chat Completions API: text, ordered image
  attachments for models whose account card reports vision support, function
  tool rounds for compatible models, and schema-validated
  structured results (`model.infer.v1`, `model.infer.contextual.v1`,
  `model.infer.structured.v1`, `model.infer.tools.v1`,
  `model.infer.contextual_tools.v1`, `.v3` and `.v4`). Provider ID:
  `ai.branespace.provider.mistral.default`.
- `model.embed` with `mistral-embed` only (`model.embed.v1`). Provider ID:
  `ai.branespace.provider.mistral.embedding`.
- The account's model list in model selectors, plus manual entry of an exact
  model ID.

It does not provide streaming, regional endpoints, reasoning-effort control,
Mistral's Agents or Conversations APIs, fill-in-the-middle, OCR, audio,
document or file inputs, image generation, web search or other built-in
Mistral tools.

## What leaves this computer, and where it goes

Only when Core admits an exact model or embedding call under its connection
authority, the plugin sends that request's prompts and context, attached
images, tool definitions, tool results and Core observations, or the texts to
embed, to `https://api.mistral.ai/v1`, together with your API key. Before each
inference, and when your models are listed, the plugin also makes a
content-free read of `https://api.mistral.ai/v1/models` with the same key. No
other destination is used: the transport admits exactly three URLs, ignores
proxy environment variables and refuses redirects.

Where Mistral processes these requests, according to Mistral's own pages
(read on 2026-11-27):

- Mistral's [regional inference](https://docs.mistral.ai/inference/regional-inference)
  documentation calls `api.mistral.ai` its global endpoint and states that
  Mistral does not commit to a specific inference location for it.
- The same page documents EU (`api.eu.mistral.ai`) and US (`api.us.mistral.ai`)
  endpoints, billed 10% higher and serving only the models hosted in that
  region. Regional inference does not make account, key, billing or usage
  data regional. **This version does not use the regional endpoints.**
- Mistral's help center article
  [Where do you store my data](https://help.mistral.ai/en/articles/347629-where-do-you-store-my-data-or-my-organization-s-data)
  says data is hosted in the European Economic Area by default, that some
  features may transfer data temporarily outside the EU to subprocessors
  listed in Mistral's Trust Center, and that requests sent to the US endpoint
  are processed in the United States.
- Mistral's [cloud inference](https://mistral.ai/cloud/inference/) page states
  that data sent through the API is not used for model training and that zero
  data retention is available on request; the
  [zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)
  page lists the eligible endpoints. The pages read for this plugin give no
  default retention period for API inputs and outputs.

These are Mistral's statements. The plugin cannot verify or enforce them.

## Setup

Select **Mistral AI** during first-run setup when the plugin is present in the
installation sources.

For local development, install, enable and activate it with Core's
`branespace plugins` commands. The CLI has no default plugin source root, so
name this repository explicitly, alongside Core's `plugins` folder, and keep
the same roots for later commands that load plugins, such as
`branespace serve`:

```sh
branespace plugins install ai.branespace.provider.mistral --plugin-source-root /path/to/branespace/plugins --plugin-source-root /path/to/branespace_plugins
branespace plugins enable ai.branespace.provider.mistral
branespace plugins activate ai.branespace.provider.mistral --plugin-source-root /path/to/branespace/plugins --plugin-source-root /path/to/branespace_plugins
```

Then create a **Mistral AI** connection in Settings and enter your Mistral API
key in its secret field. The key stays in Core's vault custody and is read only
by requirement name (`api_key`) for each request. It never appears in settings,
logs, errors or results. A missing, revoked or rejected key fails the call
without fallback.

Settings hold only accounting reserves for images (see below). There is no
endpoint, proxy or region setting.

## Models

The account catalog makes one bounded `GET /v1/models` request (10 seconds,
4 MiB, at most 4,096 cards). It lists the cards that report `completion_chat`
in model-ID order, up to the number the caller asks for (at most 256); cards
past that number are left out without notice. Entries mean "visible to this
account", not verified compatibility. An exact model ID may also be entered by
hand; there is no bundled model list or guessed default.

Before every inference the plugin reads the account's current cards and
resolves the selected ID exactly, or through the one card that lists it as an
alias. It refuses before sending content when the card is missing or does not
report `completion_chat`, or, for a tool round, `function_calling`. A
response must name the selected model, that card's ID or one of its aliases.

## Images

Inline PNG, JPEG, WebP and GIF attachments are sent in input order as base64
data URLs, the form Mistral's [vision guide](https://docs.mistral.ai/inference/conversations/vision)
documents. That guide supports only single-frame GIFs and states a 10 MB
per-image and 8-image request limit; Mistral's
[known limitations](https://docs.mistral.ai/resources/known-limitations) page
states 20 MB. The plugin does not enforce either number; Mistral's answer is
final. Other attachment types are refused before transmission.

When the selected model's card does not report `vision`, image bytes are never
sent: the text is sent with the notice "[Image input unavailable for this
model.]", and a request with no other text is refused. Mistral documents no
image-specific error, so no other failure triggers a text-only retry.

## Function tools

The plugin declares compatibility for six general-purpose aliases in
Mistral's function-calling guide. These are
`mistral-large-latest`, `mistral-medium-latest`, `mistral-small-latest`,
`ministral-14b-latest`, `ministral-8b-latest` and `ministral-3b-latest`. A
`-latest` alias can move to a newer model, so every round also requires the
live card's `function_calling` flag. Other exact IDs, including dated models,
can qualify through Core's reviewed synthetic check for the selected connection,
Profile and contract. Preparation and dispatch both require current account
evidence of chat and function calling. [Mistral's function-calling guide](https://docs.mistral.ai/inference/conversations/function-calling)

Each round is stateless and allows one proposal (`parallel_tool_calls: false`,
`tool_choice: "auto"`). Prior proposals are replayed with fresh 9-character
alphanumeric call IDs derived from Core's correlation IDs, never Mistral's own
IDs; Mistral's open-source request validator,
[mistral-common](https://github.com/mistralai/mistral-common/blob/main/src/mistral_common/protocol/instruct/validator.py),
requires that format for several tokenizer versions. Results go back as
`tool` messages. A rejected proposal has no call to replay, so its closed
observation is sent as a user-role data message, which keeps the user or tool
message last as that validator requires. Batches, mixed text and calls, and
malformed calls become Core's closed malformed-proposal outcomes. Proposals
are untrusted suggestions; Core owns alias admission, consent and execution.

## Structured results

The exact result schema is sent as a provider-local system instruction, and
consumer text order is unchanged. For an object root the request also uses
Mistral's JSON mode (`response_format: {"type": "json_object"}`), which forces
one JSON object; Mistral's native `json_schema` mode is not used because the
pages read do not say which schema keywords it accepts. Only a complete result
that passes Core's closed schema and bounds is returned. One whole-output JSON
fence may be removed; prose extraction, repair and regeneration are not
performed.

## Embeddings

`mistral-embed` returns 1024 dimensions for every input, according to Mistral's
[text embeddings guide](https://docs.mistral.ai/inference/embeddings/text-embeddings).
The vector space is fixed by the provider, the model, those dimensions, a
`provider_managed` revision named for the global endpoint, the preprocessing
recipe and unit-L2 normalization; the sealed space is checked before any
credential or network use. Mistral exposes no immutable weight revision, so
none is claimed. Texts are sent as one batch, unchanged, with no truncation or
chunking; Mistral must accept their length or report an error. Returned
vectors must name the requested model and are restored to input order and
normalized. Other embedding models, including `codestral-embed`, are not
offered.

## Context and accounting

The card's `max_context_length` is reported as the model's total context
window; missing values stay unknown for Core's compaction settings. The Mistral
API pages read document no token-count operation, so measurement is an
explicit estimate:
every UTF-8 byte of the complete serialized request counts as one token, and
each image counts as **Estimated tokens per image** (default 4,096, the largest
per-image cost in the vision guide). **Image token estimates by model** takes a
JSON object of exact model IDs to reserves. These are accounting estimates, not
tokenizer results, capacities or guarantees. Measuring never changes the
request that is sent.

## Failures and transport

HTTP status classes map to Core's closed provider-failure codes: 400, 409, 413
and 422 rejected; 401 authentication; 403 access; 404 unavailable; 408 and
504 timeout; 429 rate or quota limited; other 5xx provider unavailable. Error
bodies are never read. Malformed responses become `provider_failed`. Nothing
is retried automatically, and a timed-out request may still have reached
Mistral. When the model list read that comes before every inference request
gets no answer, nothing has been sent, so the failure is provider unavailable.

Each request runs in an owned child process with one absolute deadline
(300 seconds for inference, 120 for embeddings, 10 for model lists), bounded
input and output, and the credential sent only through a framed stdin pipe,
never argv or environment. A private pipe ties the child to its parent's
lifetime. This is lifecycle custody, not a sandbox. The transport is derived
from the first-party vLLM and Anthropic providers' AGPL source and is owned
here without cross-plugin imports.

## Verification status

Tests use synthetic responses shaped like Mistral's documented API and
disposable loopback HTTP servers; they never contact Mistral. Not verified:
live account behavior, response `model` naming for aliases, model-card fields
for real accounts, the image, tool and JSON-mode paths on real models, Mistral
error and rate-limit behavior, and native Windows execution.

From this folder, with Core's Python 3.14:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
```

Service references (read 2026-11-27):
[chat completions guide](https://docs.mistral.ai/inference/conversations/chat-completion),
[chat API](https://docs.mistral.ai/api/endpoint/chat),
[models API](https://docs.mistral.ai/api/endpoint/models),
[embeddings API](https://docs.mistral.ai/api/endpoint/embeddings),
[JSON mode](https://docs.mistral.ai/inference/conversations/structured-output/json-mode),
[usage and limits](https://docs.mistral.ai/deployment/laplateforme/tier/).

Licensed under the GNU AGPL v3 only; see `LICENSE`.
