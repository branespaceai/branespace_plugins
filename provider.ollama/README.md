# Branespace Ollama provider

Set reasoning effort on the connection or override it in a saved run profile. The plugin uses the thinking controls reported for the selected model by the local Ollama server. Models without matching controls use their own default.

Independent first-party Branespace plugin source for local Ollama inference and
embeddings. This repository was extracted from Core so its runtime,
compatibility, and publication can be versioned independently.

Find **Ollama** in the [Branespace Registry](https://registry.branespace.ai).
For local development, pass the parent `branespace_plugins` directory as
an explicit plugin source root.

When Ollama returns an HTTP error before streaming any output, Branespace records the inference as failed. A lost reply after dispatch leaves the outcome uncertain. Inspect the original run before starting a new attempt.

Version 0.1.37 lets compatible hosts request local model sizing advice. Estimates use model metadata, current residency and available memory evidence. They do not predict tool reliability. Model selection and downloads remain separate decisions.

Version 0.1.35 lets Core check other exact local models for connected tools using the existing one-time compatibility review.

Version 0.1.34 runs per-user Windows runtime setup non-interactively, starts the local daemon when the silent installer does not launch it, accepts dotted library model families and bare `:latest` model names during setup, and disables unrequested chain-of-thought during structured JSON schema extraction.

Version 0.1.33 downloads the reviewed Linux runtime archive into a temporary directory under the current user’s home. Setup checks free space on that filesystem, so the download can proceed when `/tmp` is smaller than the archive.

Version 0.1.32 reports `max_output_tokens` for text and contextual responses when Ollama ends generation with its `length` reason.

## Reviewed runtime setup

Version 0.1.25 adds separate `ollama.runtime.inspect.v1` and
`ollama.runtime.setup.v1` capabilities. The onboarding dialog can review the
computer running Core, the exact official release download and SHA-256 digest,
the per-user destination, and the selected inference and embedding models.
Only explicit approval of that review starts installation or model acquisition.
Plugin discovery, activation, ordinary inference and page refresh never install
anything. These capabilities require the direct local-operator setup workflow;
an ordinary plugin permission grant cannot substitute for its reviewed operation.

Existing installations are reused. Missing runtimes use the official macOS app
(macOS 14+), Windows per-user installer (Windows 10 22H2+), or Linux archive, on
supported arm64/amd64 hosts. The Windows installer can change the user's PATH,
register the Ollama URL handler and start the app. macOS and Windows also verify
the native signature; all downloads verify the reviewed digest and size. Linux
uses a per-user directory without sudo or a system service. Setup does not replace
an existing package-manager installation. Model downloads use the running local
daemon's model storage; a CLI daemon started by setup preserves `OLLAMA_MODELS`.
The loopback daemon intentionally remains available after Core exits.

Core records a one-use operation before effects. Progress and cancellation are
available after reopening the dialog. Cancellation does not undo installed files
or downloaded models, and a native installer helper or daemon-side pull can
outlive cancellation. A lost result remains uncertain and is never automatically
replayed. Inspect the computer, then request a fresh review to continue. Setup
reports ready only after the daemon and both selected model capabilities have
been verified. It does not grant inference or embedding permissions.

Focused tests use synthetic installation effects, real Core activation/Jobs/HTTP,
loopback transport peers and POSIX child-custody checks. No native installation or
live model download is claimed by that evidence. Source installation packages and
registry publication remain separate release-qualification work. Activate 0.1.25
through the ordinary plugin lifecycle to use these changes.

## Windows HTTP transport under development

Source version 0.1.19 adds an explicit Windows custody-handle handoff for the
HTTP child. It inherits only the pipe's read handle, adopts it as a binary,
noninheritable child descriptor, and keeps the writer with the parent. POSIX
continues to use its existing descriptor handoff. The same absolute deadline,
parent-loss monitor, late-child cleanup and no-retry behavior remain in place.
Request content stays in framed stdin, never in process arguments.

Portable Windows contract tests and real POSIX process tests cover this change.
Native Windows execution and complete Core installation remain unverified; this
transport change alone does not establish Windows support. Activate 0.1.19 and
review exact current bindings through the ordinary plugin lifecycle; no release
artifact or dependent compatibility pin was produced for this R&D slice.

## Structured output

The provider supports `model.infer.structured.v1` through ordinary Ollama
[`/api/generate`](https://docs.ollama.com/api/generate). It sends the complete
consumer schema in the `system` instruction, without requiring the native
`format` schema option or a model-name allowlist. The exact selected local model,
consumer text order, token limit and configured sampling options are preserved.
Memory still receives only a complete validated structured result.

Requests retain existing local-model and connection checks. Only confirmed
complete JSON that passes the exact consumer schema is returned. Raw JSON or one
whole-output Markdown fence (unlabelled or `json`, case-insensitive, LF/CRLF) may
be normalized with bounded outer framing. Prose, multiple values, duplicate keys,
invalid Unicode, excessive size/depth and schema violations are rejected without
repair. Token limits and other terminal stops expose no partial result. There is
one generation call, no fallback or automatic retry, and no content streaming.
Native token accounting remains available.

The selected model still needs ordinary text-generation support and may fail to
produce a valid result; native schema APIs are not a prerequisite. Ollama Cloud
and image embeddings remain outside this adapter's support. Activate source
version 0.1.26 and review current exact bindings/permissions through the normal
plugin lifecycle; editing source or restarting Core does not update an activated
release. Focused fixtures establish protocol behavior, not model-quality or
release qualification.

## Long text embeddings under development

Version 0.1.18 derives each model's text chunk budget from its own
`model_info[architecture + ".context_length"]` returned by Ollama `/api/show`.
There is no model-name table or universal 512-token limit. Missing or malformed
capacity metadata is rejected rather than guessed.

Ollama exposes no tokenizer API. The adapter therefore uses a conservative
Unicode byte budget with 32 units reserved for framing, accounting for
compatibility-normalization and case-fold expansion without modifying the text.
Every character is sent in order, with native `truncate: false` and the advertised
`num_ctx`. This is conservative sizing, not proof for every possible tokenizer.
An unsupported model or native rejection remains an explicit failure.

Every chunk contributes to a byte-budget-weighted, L2-normalized document vector.
The public contract still returns one vector per original input; this is not
separate passage retrieval and does not guarantee unchanged ranking quality.
Short inputs keep their native vector. Native batches contain at most 64 chunks,
recheck operation authority and connection identity, and share one bounded
deadline. A partial failure returns no partial vector success and does not retry.

The recipe and advertised capacity are part of the exact vector-space identity.
After activating this source version, review the current embedding/profile
bindings and permissions and explicitly rebuild affected indexes. Existing
uncertain jobs stay inspectable and are never silently repeated. Source edits or
a Core restart alone do not replace an activated provider release.

## Function tools

The provider supports `model.infer.tools.v1`, `model.infer.contextual_tools.v1`,
`model.infer.contextual_tools.v3`, and `model.infer.contextual_tools.v4` through Ollama's
[`/api/chat`](https://docs.ollama.com/api/chat) and
[native function calling](https://docs.ollama.com/capabilities/tool-calling).
Each request reconstructs the ordered Core-owned exchange. Results and known
failure observations stay in tool messages. Complete responses yield assistant
text, one untrusted proposal, or a fixed malformed-response reason. The adapter
does not execute tools or retain native call IDs, reasoning, or conversation state.

Source version 0.1.21 preserves each tool's public name and description together
in its native function description. The opaque tool alias still controls routing;
schemas, exchange reconstruction, and instruction channels retain their behavior.
Focused offline fixtures cover the advertised tool contracts, including
empty descriptions and Unicode names. This source change is not an activated or
qualified release.

Source version 0.1.20 adds the v3 contract's required Engine instruction channel.
Only the separately validated `instructions` field becomes an initial system
message, repeated on every stateless continuation. User text, selected context,
artifacts, tool descriptions, and results retain their existing channels. V3
accepts zero to eight artifacts and returns the unchanged tools.v1 response;
the v1 contextual contract still requires an artifact. This does not add a v2
compatibility claim or change saved Profile meanings. Select v3 through explicit
compatible Profile replacement and current permissions.

Source version 0.1.24 accepts a completed single native function call whose
arguments arrive as a string, using Core's bounded public lexical normalizer.
It may quote identifier keys, remove trailing commas, or remove one enclosing
JSON fence. Values and numeric/string lexemes remain unchanged; concatenated
or truncated objects, duplicate keys and surrounding prose are rejected.
Native object arguments are unchanged. Mixed output, batches, incomplete replies
and remote-model responses remain rejected; no request is retried and no
`strict` flag is sent. Core still validates the selected tool schema and authority.

Source version 0.1.23 adds the v4 unified catalogue: up to 37 generic function
definitions, with the same separate Engine instruction channel and correlated
continuation. Saved tools and Run-bound operations share the function encoding;
aliases and public descriptions do not select provider-native actions. V4 returns
response schema 2 and accepts proposal arguments up to 512 KiB. Unknown aliases
remain untrusted proposals for Core to admit or reject. Earlier contracts retain
their existing bounds and response schema.

V4 alone may use a 104 MiB parent transport input frame; earlier requests keep
32 MiB. The allowance retains the existing 32 MiB contextual base and adds
base64 framing for at most threefold JSON escaping of the 16 MiB exchange and
1 MiB catalogue, plus 256 bytes per exchange entry and 128 per definition:
`32 MiB + 4/3 × (3 × 17 MiB + 1024 × 256 + 37 × 128) < 101 MiB`, rounded to
104 MiB. The child must bound its frame before parsing, so its absolute read
ceiling is 104 MiB; the owned parent pipe enforces the selected request budget.
Response limits, subprocess arguments/environment, custody and deadlines are
unchanged. Historical text inputs have no universal byte maximum; this finite
provider frame budget does not promise acceptance of arbitrarily large prompts.

The declared compatibility facets name only `qwen3.8:27b-mxfp8`, separately for
each package. They are explicit adapter support declarations; model discovery
does not grant tool compatibility. For another local model, review and authorize
Core's synthetic check for the exact model, connection and input contract.
Only a confirmed check can make that choice available. Direct calls without
Core's prepared request still require the declared model.
Before disclosing any prompt, definition, or
result, the provider requires the exact model to remain locally available across
`tags`/`show`/`tags`, with completion and tool support (and vision for image input).
This does not make a live model conformance claim: verification currently uses
offline response fixtures and a disposable loopback server through the real
transport process. No installed model is pulled, started, or modified.

Legacy inference and embedding contracts remain available. The frozen verifier's
70-test release inventory below predates this development slice and must be
updated during a separately authorized release-qualification pass.

Source version 0.1.22 removes the redundant second tag read for an immediate
exact-model metadata cache hit. Invocation authority and execution checks remain unchanged.

## Provider-owned conformance

Model discovery reads the live local `/api/tags` catalog on every call. Validated
capabilities and embedding dimensions/context capacity from `/api/show` may be
retained in the current provider process for at most 60 seconds. Entries are
keyed by the exact endpoint, connection-settings digest, model identifier, and
model digest; both completed and in-flight entries are bounded to 256. Concurrent
misses for the same key share one metadata request within each caller's deadline.
Failures and observations whose digest changes before the final tags check are
never cached. This uses the provider's capability metadata, with no discovery
model-name table.

A cold catalog reads tags, the required show responses, then tags once more;
its warm equivalent reads tags twice. An exact-model query whose details are an
immediate cache hit needs only its initial live tags read; misses and concurrent
waiters retain the closing check. Actual inference and embedding keep their
fresh tags/show/tags checks before disclosing inputs. Cached discovery facts do
not grant permissions, skip runtime restrictions, or authorize an invocation.
This is R&D source behavior; it does not activate or qualify a provider release.

The test suite owns Ollama-specific manifest, registration, protocol
translation, local-model custody, option discovery, and HTTP child-process
behavior. It imports Branespace only through `branespace.plugin_api`; Core keeps
the host lifecycle and cross-plugin interoperability tests.

During R&D, run against an explicit Core checkout without claiming immutable
compatibility evidence:

```console
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" format --check --no-cache .
```

For a clean release candidate, use the canonical verifier. Source mode requires
an explicit clean Core checkout and exact 40-hex commit; installed mode rejects
Core source-path environment and requires `branespace` to resolve under the
active interpreter prefix.

Source mode is R&D/conformance only. It permits ignored toolchain files solely
under the exact lexical Core `.venv/` directory required to run that lane; those
toolchain bytes are not qualified evidence. The provider candidate itself and
installed mode remain zero-ignored.

Both modes require the exact 207-test provider-owned suite with zero failures,
errors, skips, expected failures, or unexpected successes. This prevents a
silently reduced suite from qualifying merely because its remaining tests pass.

```console
python scripts/verify.py \
  --core-root /absolute/path/to/branespace \
  --core-commit 0123456789abcdef0123456789abcdef01234567

python scripts/verify.py --installed-core
```

The direct installed verifier is provider-owned conformance evidence; passing
it alone does not classify a candidate as production-qualified. Production
classification additionally requires the exact Core/provider coordinates in
the compatibility lock and the enclosing release-wrapper artifact receipt,
which executes a privately materialized locked checkout. This standalone lane
does not claim continuous custody against a malicious same-user process that
mutates, uses, and restores candidate bytes during execution. There is
deliberately no sibling-checkout fallback or embedded Core pin.

## Image token estimates

Version 0.1.26 corrects image accounting for existing vision and contextual tool
requests. Ollama image base64 is no longer counted as ordinary prompt text.

For image token accounting, `image_token_estimate` defaults to 4,096 tokens per image.
This is an exposed estimate, not a capacity fact or a guarantee that a request fits.
Models with higher image costs need a larger value. `image_token_estimates` accepts
an exact-model/deployment JSON mapping, for example `{"my-vision-model": 32768}`.
The estimate ignores base64 transport size. For inference, the plugin reads the
installed model’s vision capability. When it is absent, a request with text
continues with its original text and other supported inputs. If a model that
advertised vision explicitly refuses image input, the plugin can make one
image-free attempt on the same model revision within the original deadline.
Context-window limits remain separate model facts or explicit compaction settings.

Ollama vision remains model-dependent. This change adds no native image-generation
capability to the Ollama inference API.
