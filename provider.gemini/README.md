# Branespace Gemini provider

Set reasoning effort on the connection or override it in a saved run profile. The plugin translates documented model-specific levels to Google’s thinking configuration. Unreported levels use the model default.

First-party Gemini text/image inference, image generation, embeddings and authenticated
model discovery, implemented
through Google's REST API and Branespace's existing provider contracts. Version
0.1.1 added the executable runtime to the former connection-only stub. Version
0.1.2 adds embeddings and removes the unsupported GenerateContent `store` field.
Version 0.1.3 adds image inputs and separate Gemini image generation.

The provider ID is `ai.branespace.provider.gemini.default`. It supports the exact
`model.infer.v1` text and `model.infer.contextual.v1` image-input contracts, including sequential Agent
execution. The separate `model.infer.structured.v1` contract supports Memory
retention by sending the exact schema as an instruction and accepting only a
complete, bounded JSON result that passes the exact Core schema validator.
Truncated, blocked or malformed responses release no structured value and cause
no automatic retry. Native constrained-generation support is not assumed. Each request uses the explicitly selected model ID; there is no
hardcoded default or fallback model. A successful account listing establishes
account visibility, not tool compatibility or permission to invoke a model.

The account catalog makes one authenticated `models.list` request, with a
10-second deadline and 4-MiB response ceiling. It inspects at most the first
1,000 native records and returns at most 256 models advertising `generateContent`.
The existing catalog contract is bounded and has no pagination continuation field;
later native pages are not fetched. A failed catalog is unavailable, not an empty
success. Secretless model options accept an explicitly supplied valid model ID and
perform no remote discovery. Catalog membership does not prove later account
entitlement or that every selected model can produce text.

Credentials come only from the invocation-bound or catalog-bound connection's
`api_key` requirement. No environment key is used. The optional `base_url` setting
accepts only `https://generativelanguage.googleapis.com/v1beta`; empty settings use
that endpoint. Requests send the key in `x-goog-api-key`, never in a URL. Redirects
and ambient proxy selection are disabled. Inference requests one text candidate. Google's
service terms
and account settings still govern provider processing; this is not a claim of
provider-side confidentiality or erasure.

The adapter releases visible text and a closed stop reason. Thought text,
thought signatures, native diagnostics, and non-text/tool outputs are not exposed.
Malformed or ambiguous responses fail closed. Optional native token counters are
reported separately from the immutable text response contract.

Native function tools and hosted search are not implemented. Gemini's current native function replay
requires thought signatures that Branespace's existing closed tool exchange does
not carry. This provider declares no function-tool compatibility and does not
work around that boundary using hidden state or a text-emulated tool protocol.
Profiles requiring native function-tool inference remain unavailable for this
provider. The existing text-based sequential engine can use its separately
selected image-generation role.

The separate `ai.branespace.provider.gemini.embedding` provider implements
`model.embed.v1` using `gemini-embedding-001` or `gemini-embedding-2`. Each input
produces its own 3,072-dimensional normalized vector. Retrieval purpose and
preprocessing are part of the sealed vector-space identity. Automatic truncation
is disabled; oversized inputs fail explicitly. This version does not chunk inputs
that exceed the selected model's native embedding limit. It releases no partial
batch after a failed input.

The provider-owned transport derives from Branespace's first-party OpenAI
transport source; it has no cross-plugin runtime import. It uses POSIX pipe
descriptors or an explicit Windows native handle list, preserving the parent-death
pipe, single request, and absolute deadline. Credentials travel to the child only
through framed standard input. Portable Windows adapter tests do not constitute
native Windows verification. Deployment qualification remains separate from
macOS/Linux synthetic loopback evidence.

Focused development checks use an explicit Core source checkout:

```text
PYTHONPATH=/absolute/path/to/branespace:tests /absolute/path/to/python -B -m unittest test_provider test_discovery test_api test_structured test_embedding test_images test_image_transport test_http_transport_parent test_http_transport_child -q
/absolute/path/to/ruff check --no-cache .
/absolute/path/to/ruff format --check --no-cache .
```

Tests use synthetic fixtures and disposable local HTTP peers. They make no Google
API request and establish no live account/model conformance. To use changed source,
activate version 0.1.5 through the normal plugin lifecycle and review current exact
bindings and permissions; editing files or restarting Core alone does not replace
an activated release.

For local development, supply the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout is not a publishable registry release
until origin, immutable commit, license, CI, and publication qualification exist.
No registry artifacts or compatibility locks are generated by this R&D slice.

API references: [models.list](https://ai.google.dev/api/models),
[generateContent](https://ai.google.dev/api/generate-content), and
[thought signatures](https://ai.google.dev/gemini-api/docs/generate-content/thought-signatures).

## Images

Image inputs use `model.infer.contextual.v1`. When a model explicitly rejects image input, the
provider retries once with the remaining text on the same model. Image-only requests and other
failures keep their original error.

Text-only structured inference keeps its separate contract. Image generation
uses the separate `ai.branespace.provider.gemini.image_generation` provider and
`image.generate.v2`; it does not change the inference provider selected in a Profile.

To enable generation, configure the connection, open the Profile's Image generation
choices, and run the explicit compatibility check for the exact model. That check
may be billable. If a target is absent, add its exact ID to the connection's
`image_model_ids` (comma-separated). Configured entries are candidates, not proof of
account access or image compatibility. No image is generated during discovery;
connection settings and activated-release changes invalidate prior check evidence.

Each invocation requests one image and accepts only a complete, bounded result.
The provider converts native PNG/JPEG/WebP output to the requested filename format
when necessary. Core retains artifact custody and publication. URL downloads,
automatic retries, model substitution, image editing, audio and video are not added
by this image slice. Upstream model-specific restrictions still apply.

Vision sends native inline image parts, including the full material in `countTokens`.
Generation uses Gemini `generateContent`. Add exact compatible model IDs to
`image_model_ids` when absent from discovery. The retired Imagen predict protocol
is unavailable and is rejected before credential access or an outbound request.
The adapter does not infer capability from a model name; the explicit check is required.

Native API references: [Gemini image generation](https://ai.google.dev/gemini-api/docs/image-generation), [Imagen retirement](https://ai.google.dev/gemini-api/docs/imagen).
