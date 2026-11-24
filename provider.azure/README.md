# Azure provider

This plugin implements text inference, image understanding, separate image generation,
and schema-validated text inference through the ordinary
Branespace capability, scoped connection and model-context preparation contracts.

Connection settings: `endpoint`. Credentials are stored in the vault.
Use your Azure resource API key and the exact **deployment name**, not the underlying model name. Deployment discovery requires Azure management authority, which this runtime does not request. Enter the deployment name in the model field.

Context capacity remains unknown when the endpoint does not report it. Configure the exact model limit or the compaction module fallback; the adapter invents no model window. Requests bind their complete native payload to measured or explicitly estimated token evidence.

R&D verification uses synthetic credentials and local transport fixtures. Live cloud-account entitlement and production qualification are separate.

## Images

Image inputs use `model.infer.contextual.v1`. When a model explicitly rejects image input, the
provider retries once with the remaining text on the same model. Image-only requests and other
failures keep their original error.

Text-only structured inference keeps its separate contract. Image generation
uses the separate `ai.branespace.provider.azure.image_generation` provider and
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

Generation targets GPT-image deployments through Azure's `/openai/v1/images/generations`
API; use the deployment name, not the base model name. DALL-E and Responses-native
image-tool protocols are not implemented by this adapter. Vision uses chat messages.

For image token accounting, `image_token_estimate` defaults to 4,096 tokens per image.
This is an exposed estimate, not a capacity fact or a guarantee that a request fits.
Models with higher image costs need a larger value. `image_token_estimates` accepts
an exact-model/deployment JSON mapping, for example `{"my-vision-model": 32768}`.
The estimate ignores base64 transport size and never removes images from dispatch.
Context-window limits remain separate model facts or explicit compaction settings.

Activate version 0.1.1 through the ordinary plugin lifecycle; source edits or a
Core restart alone do not replace an activated release. Focused tests use synthetic
provider replies, actual subprocess/loopback I/O, and disposable Core activation.
Live paid-account/model conformance has not been exercised.

Native API references: [Azure image generation](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/dall-e).
