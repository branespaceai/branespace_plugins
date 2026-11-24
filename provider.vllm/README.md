# vLLM provider

Connect Branespace to an **existing vLLM server on the same computer**. This
plugin supports text inference, schema-validated structured responses, image
understanding through vision models, and explicitly configured text embedding
deployments. It uses ordinary scoped connections, capability permissions and
shared model-aware context preparation.

Select **vLLM** during onboarding, enter the server URL (normally
`http://127.0.0.1:8000`), then fetch the exact served models. An optional `/v1`
suffix is accepted. `localhost` is pinned to numeric loopback; only HTTP
`127.0.0.1` and `[::1]` destinations are admitted by this local provider.
Remote and cloud endpoints need a provider with external-egress authority.

If the server requires a bearer key, enable **Authenticate with API key**
and enter the key in its separate secret field. The key remains in vault custody.
Missing, revoked or invalid configured credentials never trigger anonymous
fallback. Authenticated model discovery uses the scoped account-catalog contract;
secretless model options cannot enumerate an authenticated server.

Activation and discovery never install vLLM, download models or start a daemon.
Use vLLM's installation instructions for the appropriate platform. Apple Silicon
is served by the separate vLLM-Metal project and has its own model support matrix.
The adapter sends standard Chat Completions messages; the chosen model needs a
working chat template. Native errors are sanitized. When a model explicitly rejects image
input, the provider retries once with the remaining text on the same model. Image-only
requests and other failures keep their original error.

## Context and compaction

The current server's `/v1/models` `max_model_len` supplies the effective model
capacity. Missing values remain unknown, including LoRA catalogue entries that
omit capacity; the exact per-model override or compaction module fallback can
then apply. This plugin does not infer context limits from model names and does
not silently truncate any input. vLLM does not report an immutable weight
revision here, so the adapter does not claim one.

**Use server tokenizer** is enabled by default: `/tokenize` measures plain chat input.
Counting failures stop preparation; they never silently downgrade to estimates.
For a server without that endpoint, explicitly disable that setting to use
UTF-8 text size and configured image reserves. Structured and image requests
remain explicitly estimated because the tokenizer interface does not prove
complete native-request equivalence; tokenizer mode includes both the observed
count and conservative accounting for the full serialized text/schema and images.

**Estimated tokens per image** defaults to 4,096. **Image token estimates by model**
accepts a JSON map of exact model IDs to larger or smaller reserves. These are
exposed accounting estimates, not model capacities or guaranteed upper bounds.
Admitted image bytes remain unchanged in the actual request; base64 transport
size is not counted as image text. The transport has finite byte/deadline bounds;
exceeding them fails explicitly and never removes request content.

## Embeddings

vLLM's model catalogue does not report task, vector dimensions or immutable
embedding weights. Configure **Embedding deployment identities** explicitly:

```json
{"my-embedding-model":{"revision":"deployment-1","dimensions":768}}
```

Set **Embedding server URL** to the separate pooling/embedding deployment
(default `http://127.0.0.1:8001`). If authentication is required, enable
**Authenticate embedding server** and enter its own **Embedding API key**.
The inference endpoint and key are never reused implicitly. Both roles remain
settings of one scoped connection, so onboarding can select vLLM for both.

Use an exact served model ID from that deployment. The revision
is an operator-managed deployment identity, **not a claim of verified immutable
weights**. Change it whenever weights, tokenizer, pooling or server preprocessing
change. The identity also binds the local endpoint, model ID, dimensions and
adapter preprocessing. Existing vector bindings refuse changed settings; equal
dimensions alone never make two model spaces compatible.

Text is sent without truncation or hidden chunking. The server must accept the
input length or report an error. Returned vectors are validated, restored to
input order and normalized to unit L2 before the Core embedding contract accepts
them. No model invocation is made to guess dimensions or embedding compatibility.

## Capability boundaries and verification

Image understanding uses admitted inline PNG/JPEG/WebP/GIF bytes. Remote image
URLs, audio, video and image generation are not added by this adapter.
vLLM-Omni image generation uses a separate server/API and is not implied by a
vision model. Function-tool contracts are not advertised: Core currently requires
exact per-model/template compatibility evidence which vLLM's catalogue does not
provide. Ordinary Agent inference and structured compaction remain available.

Focused R&D checks use protocol fixtures, disposable loopback HTTP/subprocess
transport and fresh Core onboarding. A live GPU/Metal deployment and model-specific
conformance have not been qualified by those checks.

Primary API references: [vLLM server](https://docs.vllm.ai/en/latest/serving/openai_compatible_server/),
[structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/),
[multimodal inputs](https://docs.vllm.ai/en/latest/features/multimodal_inputs/),
[vLLM-Metal installation](https://docs.vllm.ai/projects/vllm-metal/en/latest/installation/).
