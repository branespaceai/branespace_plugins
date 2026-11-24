# Vertex provider

This plugin implements text inference, image understanding, separate image generation,
and schema-validated text inference through the ordinary
Branespace capability, scoped connection and model-context preparation contracts.

Connection settings: `project_id, location`. Credentials are stored in the vault.
Paste a service-account JSON credential with Vertex inference permission for the selected project. The plugin exchanges it for a short-lived OAuth token; it never reads ambient ADC, environment credentials or metadata servers. The host server distribution supplies cryptography for RSA signing. Enter the exact Google publisher model ID; project availability is not inferred from a global catalogue.

Context capacity remains unknown when the endpoint does not report it. Configure the exact model limit or the compaction module fallback; the adapter invents no model window. Requests bind their complete native payload to measured or explicitly estimated token evidence.

R&D verification uses synthetic credentials and local transport fixtures. Live cloud-account entitlement and production qualification are separate.

## Images

Image inputs use `model.infer.contextual.v1`. When a model explicitly rejects image input, the
provider retries once with the remaining text on the same model. Image-only requests and other
failures keep their original error.

Text-only structured inference keeps its separate contract. Image generation
uses the separate `ai.branespace.provider.vertex.image_generation` provider and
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

Vision uses Gemini inline image parts. Generation uses Gemini `generateContent`
through the selected Google publisher model endpoint. Complete image input is
passed to the native token counter. Project/region entitlement still needs the
explicit exact-model check. Retired Imagen prediction targets are unavailable
and reject before credential access or an outbound request.

Activate version 0.1.1 through the ordinary plugin lifecycle; source edits or a
Core restart alone do not replace an activated release. Focused tests use synthetic
provider replies, actual subprocess/loopback I/O, and disposable Core activation.
Live paid-account/model conformance has not been exercised.

Native API references: [Gemini image generation](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal-response-generation), [Imagen endpoint retirement](https://cloud.google.com/vertex-ai/generative-ai/docs/image/generate-images).
