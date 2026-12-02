# Anthropic Provider

The connection’s reasoning effort can be overridden on a saved run profile. The plugin sends a selected effort when the Models API reports support for that level.

Source version **0.1.4** implements `model.infer.v1`,
`model.infer.contextual.v1` and `model.infer.structured.v1` using Anthropic's
nonstreaming Messages API. Provider ID: `ai.branespace.provider.anthropic.default`.

In the Inference step, choose Anthropic, enter a workspace-scoped Developer API
key from the Claude Console, leave **Base URL** at its default and click **Fetch
models**. If editing a saved connection, re-enter the key when changing its
settings. Choose a separate provider for embeddings.

Core stores the key in its credential vault. The plugin uses fixed models and
messages routes under `https://api.anthropic.com/v1` and sends
`anthropic-version: 2023-06-01`. Existing connections can specify the origin,
the versioned base or the official Messages URL, with or without a trailing slash.
Prompts and attached content leave the device only through the admitted model
capability and its current connection authority.

The scoped account catalog fetches up to 256 live Models API entries in one
bounded request. Catalog entries mean account availability, not verified tool or
media compatibility. Secretless options accept an explicitly selected model ID;
there is no bundled model list or guessed default. Provider availability and
model-specific limits remain subject to the actual API response.

Text inputs and ordered JPEG, PNG, GIF and WebP image attachments are supported.
Other attachments are rejected before transmission. Output defaults to 4,096
tokens when the caller supplies no limit. Only final text is returned. Reasoning and signature
blocks stay inside the adapter. The Models API’s `capabilities.image_input.supported` flag
identifies text-only targets before dispatch. When a model explicitly rejects image input, the
provider retries once with the remaining text on the same model. Image-only requests and other
failures keep their original error.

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
request deadlines and rejects redirects and ambient proxies. Credentials travel through framed stdin, not argv or environment. A private
pipe conveys parent custody; Windows uses an explicit inherited native read handle,
while POSIX retains `pass_fds`. This is lifecycle custody, not a sandbox or a guarantee
that a timed-out external request had no effect.

The [official Registry](https://registry.branespace.ai/) lists published versions.
Local tests use synthetic responses and disposable loopback HTTP servers.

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
