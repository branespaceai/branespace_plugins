# Anthropic Provider

Source version 0.1.2 passes the runtime-selected CA file and directory explicitly
to its isolated HTTPS client. This prevents Python on Windows from adding
OS-store roots to a prepared runtime's pinned public bundle. Without selected
CA paths, ordinary interpreter defaults remain in effect. This source change
requires normal plugin activation; it does not update active profiles or grants.

Source version **0.1.2** implements `model.infer.v1`,
`model.infer.contextual.v1` and `model.infer.structured.v1` using Anthropic's
nonstreaming Messages API. Provider ID: `ai.branespace.provider.anthropic.default`.

Create an Anthropic account connection and store `api_key` through Core's secret
custody. Requests use the fixed `https://api.anthropic.com/v1` endpoint and
`anthropic-version: 2023-06-01`. The optional historical `base_url` setting accepts
only that endpoint or its origin. Arbitrary proxies and endpoints are rejected.
Prompts and attached content leave the device only through the admitted model
capability and its current connection authority.

The scoped account catalog fetches up to 256 live Models API entries in one
bounded request. Catalog entries mean account availability, not verified tool or
media compatibility. Secretless options accept an explicitly selected model ID;
there is no bundled model list or guessed default. Provider availability and
model-specific limits remain subject to the actual API response.

Text inputs and ordered JPEG, PNG, GIF and WebP image attachments are supported.
Other attachments are rejected before transmission. Output defaults to 4,096
tokens when the caller supplies no limit. Provider thinking defaults are retained;
only final text is returned, and reasoning/signature blocks are not persisted or
replayed. Contextual support does not imply that every account model accepts images.

The structured contract supports Memory retention: the exact result schema is sent
as a provider-local system instruction while consumer text order is preserved.
Only a confirmed complete JSON result that passes Core's closed schema and bounds
is returned. Bounded whole-output JSON fences may be removed; prose extraction,
JSON repair, regeneration and incomplete-result acceptance are forbidden.

This version does **not** provide engine function-tool contracts,
embeddings, image generation, native search, PDF input, streaming, or
provider-side conversation continuation. Core's current function-tool compatibility
registration requires exact static model IDs; a live catalog does not grant that
compatibility. Ordinary text-contract Agent profiles can use this provider.

The provider-owned subprocess transport has bounded input/output and absolute
request deadlines, rejects redirects and ambient proxies, and makes no automatic
retry. Credentials travel through framed stdin, not argv or environment. A private
pipe conveys parent custody; Windows uses an explicit inherited native read handle,
while POSIX retains `pass_fds`. This is lifecycle custody, not a sandbox or a guarantee
that a timed-out external request had no effect.

This is R&D source, not an activated, published or release-qualified bundle. Tests
use synthetic responses and disposable loopback HTTP servers; no paid Anthropic
request has been made. Native Windows execution remains to be verified.

Focused tests (Core Python 3.14 and checkout on `PYTHONPATH`):

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
```

API references: [Messages](https://platform.claude.com/docs/en/api/messages/create),
[Models](https://platform.claude.com/docs/en/api/models/list),
[thinking](https://platform.claude.com/docs/en/build-with-claude/thinking).

Licensed under GNU AGPL v3; see `LICENSE`. The transport and its custody regression
fixtures derive from the first-party OpenAI provider's AGPL source and are owned
here without cross-plugin runtime imports.
