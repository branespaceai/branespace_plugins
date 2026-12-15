# Branespace OpenAI provider

Independent first-party Branespace plugin source for OpenAI inference,
embeddings, image generation, and web search. Secrets are supplied through
Branespace connection and secret references; they do not belong in this
repository or ordinary plugin settings.

The inference options catalog recommends a bounded current set, while an
explicitly requested inference model id is accepted as supported by the
pass-through Responses API adapter. That does not claim the configured OpenAI
project is entitled to the model; OpenAI verifies project-level access when the
authorized invocation occurs. Embedding options remain closed because each
model must have a known vector-space contract before binding. Image generation
and web search are separate explicit high-risk capabilities. Their dynamic
options use `agent.tool.provider_options.v2`: enumeration adds no curated model
list, and any valid exact requested model ID is `unverified`. Account visibility
comes from the separately authorized model catalog; it does not prove native
tool compatibility. An authorized invocation sends the exact selected model and
requires a completed hosted tool result. Plain text or HTTP success alone cannot
confirm tool support. Neither tool changes the text-only `model.infer` contract.
Inference recommendations and function-call compatibility remain separate.
This does not add a tool binding or permission to an existing user-edited profile.

Account catalog reads share a process-local, 60-second cache of at most eight
scoped entries, keyed by endpoint, connection, organization, and an in-memory
credential digest. Concurrent reads for the same scope share one bounded fetch.
Every read still requires current bound connection and secret access; errors are
not cached. The catalog GET retains its 10-second/4-MiB limits. It does not run
paid capability probes across models. Changes require a provider runtime reload;
no existing saved permission or native compatibility fact is upgraded by caching.

Source version 0.1.45 combines already received streaming frames within the
existing 64 KiB read bound and adjacent text deltas within the existing 8 KiB
activity bound. It does not wait to fill a batch. Each released batch still
passes Core's current authority and secret checks; terminal and failure events
retain their order. Install and activate this source update through
**System → Settings → Plugins** before testing it. Restarting Core alone does
not replace an immutable installed provider release.

Every Responses API request explicitly disables provider-side response storage.
Source version 0.1.42 adds **Web search action budget** to OpenAI connection
settings: optional `web_search_action_budget`, default **8**, integer range **1–32**.
It requests the maximum total searches, page opens, and find-in-page actions per
invocation. This is a requested cost control, not a guaranteed execution limit;
the configured range is this provider's bounded setting, not an OpenAI capability limit.
Configure it through **System → Settings → Connections → selected OpenAI connection
→ Edit → Web search action budget**. The setting applies to every Web search profile
using that connection. It is independent of the 300-second transport deadline.

Source version 0.1.43 preserves a usable answer when some native search actions
are unsuccessful: it requires a completed response, at least one completed Web
action, and a completed, valid answer with public citations. Known `failed`,
`incomplete`, `in_progress`, and `searching` actions are discarded from action-source
collection; their status is never rewritten. Final answer citations are validated
independently. Unknown or malformed statuses, missing completed actions, invalid
answers or sources, incomplete streams, timeouts, and oversized responses still
fail. A returned action-budget overrun does not invalidate an otherwise valid
result. The public source-result limit remains eight. No overrun, discarded action,
or failure triggers an automatic retry.

After answer validation, discarded actions emit `openai_web_search_discarded_actions`
with the host invocation UUID and closed numeric completion/status counts only.
This reports excluded evidence; it does not claim those actions completed.

Overruns emit content-free `openai_web_search_budget_overrun` diagnostics correlated
with the host invocation UUID: captured requested budget, returned item count,
unique valid native-ID count (or unavailable), closed action/status counts, and
bounded echoed `max_tool_calls` (or unavailable). Counts describe returned items;
they do not establish completion or billing. The diagnostic is also emitted if
later response validation fails. Native IDs, queries, URLs, response bodies, and
credentials are never logged.

Source version 0.1.38 adds content-free `openai_web_search_failure` terminal
diagnostics: a host invocation UUID, a fixed adapter stage, and a fixed reason.
These distinguish transport/stream failures from rejected search responses
without retaining queries, answers, URLs, credentials, provider error messages
or response bodies. Failure results, validation, limits and retry behavior are
unchanged. The new code must be installed and activated before a fresh attempt
can produce these diagnostics; earlier generic failures cannot be reconstructed.

Image generation requests one new image in a single call. The adapter requires
one completed result in the final response. A separate failed call can accompany
it only with distinct IDs, an explicit null result and no reported error or
refusal. Multiple completed images and unfinished calls fail review. Terminal
diagnostics identify the failure category without logging prompts, provider
messages or image data. The adapter never retries image generation automatically.

Image generation pins the provider request to `1024x1024`; PNG is returned
losslessly, while JPEG and WebP use explicit bounded compression. Core's
`image.generate.v2` contract carries at most 8 MiB as individually canonical,
padded base64 chunks instead of one oversized contract string.

Find this plugin in the [Branespace Registry](https://registry.branespace.ai).
To install from a development checkout, pass the parent `branespace_plugins`
directory and Core’s `plugins` directory as explicit source roots.

## Function tools

The provider supports `model.infer.tools.v1`, `model.infer.contextual_tools.v1`,
`model.infer.contextual_tools.v2`, `model.infer.contextual_tools.v3`, and
`model.infer.contextual_tools.v4` using
[Responses function calling](https://developers.openai.com/api/docs/guides/function-calling).
Core still owns tool selection, execution, approvals, and result disclosure.
The provider translates exact validated definitions and the host-owned ordered
exchange into a fresh request, with response storage and parallel calls disabled.
Source version 0.1.40 uses strict native function schemas for the supported finite
portable schema language. Optional properties become required nullable wire
fields; an adapter-owned null marker restores omission before original schema
validation. An optional property whose actual type is null uses an explicit
presence wrapper, preserving the difference between omission and an explicit
null. Nested objects, arrays and prior admitted calls use the same reversible
encoding. Unsupported native schema limits fail before dispatch rather than
silently dropping constraints. Native arguments have a 2 MiB representation
ceiling and the SDK's fixed 64-depth/65,536-node budget; expanded history is
checked against those same bounds before dispatch. Decoded arguments retain
their original contract bounds. Small representable values remain usable even
when a schema also permits larger values beyond the native transport budget.

The adapter opts into the public SDK's bounded JSON formatting helper for
identifier keys, trailing commas and a single enclosing JSON fence. It rejects
truncation, multiple documents, duplicate keys and non-finite numbers; it does
not invent values or choose among actions. Known tool arguments are decoded
against that request's exact definitions and revalidated. Core independently
admits and authorizes every proposal before any tool runs. Tool selection,
permissions, exchange correlation, response envelopes and retry behavior are
unchanged.

Source version 0.1.36 preserves each tool's public name and description together
in its native function description. The exact Run-local alias remains the native
function name for proposal correlation; display text supplies no routing authority.

The v2 contextual tool contract permits zero or more selected artifacts. A
text-only request sends no synthetic attachment; real artifacts retain the same
bounded validation and image/file formatting. The v1 contextual contract still
requires an artifact, and both versions return the existing tools.v1 response.

Source version 0.1.35 adds the v3 contract's required Engine instruction channel.
Only the separately validated `instructions` field maps to Responses
`instructions`, repeated on every stateless continuation. User text, selected
context, artifacts, tool descriptions, and results retain their existing channels;
the adapter never infers instruction authority from their content. V3 accepts
zero to eight artifacts and returns the unchanged tools.v1 response. Existing
packages and saved bindings remain unchanged; selecting v3 requires explicit
compatible Profile replacement and current permissions.

Source version 0.1.37 adds the v4 unified catalogue: up to 37 generic function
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

The adapter reads OpenAI model-card facts from its activated runtime package.
To refresh them, run `python3 provider.openai/scripts/refresh_model_cards.py`
from the repository root before publishing a new plugin version. The command
reads the public model index and linked cards. Each record includes the SHA-256
of its source at `https://developers.openai.com/api/docs/models/<model-id>.md`.
The runtime reads that captured data locally. An activated version keeps the
evidence it was verified with.

Native image generation and Web search suggest account-visible models that
OpenAI lists as Responses callers for the selected tool. A fixed sample check
can confirm an unchecked model on the selected connection. New account models
are eligible for a check even before their public card is included.

For connected tools the plugin predeclares models with published Responses,
text input and output, function calling, strict structured outputs and, for
contextual contracts, image input. For a model missing from that catalog, use
**Review this model** in the run profile. Review the saved connection and input
mode before approving one potentially billable check. Core sends a fixed sample
and requires a valid tool proposal. Neither a listing nor a successful check
grants permission to run tools.

An unlisted model must return the exact requested ID during the check and in
later runs. Published models can also return their documented canonical target
or current default snapshot. Selecting a snapshot requires that exact identity.

For requests containing text and images, the plugin uses the selected model’s
image-input capability. A model with known image support receives the images.
If the API explicitly rejects image input for the model, the plugin can continue
once with the original text, documents and tools. Invalid image data, access
errors and timeouts end the request.

Set **Reasoning effort** in the OpenAI connection settings. Each saved run
profile can inherit that setting, choose a different level, or choose **Use
model default**. Only effort levels documented for the selected model are sent.
Token measurement and inference use the same request settings.

For reasoning models, each turn after a tool returns starts a fresh Responses
request with the settled exchange quoted as assistant history. Only a new native
function call can propose another action. When the operator explicitly selects
a supported `none`, the adapter uses native function calls and outputs with
host-derived correlation IDs. Private reasoning stays inside the adapter.

The provider tests exercise offline fixtures and disposable loopback peers
through its transport process.

The transport uses an inherited pipe descriptor on POSIX and an explicit native
handle list with CRT descriptor adoption on Windows. Both paths retain the
parent-death pipe, one request, and one deadline; credentials remain in framed
standard input. Windows adapter and failure cases have portable fixture coverage,
but native Windows execution has not been verified. The change does not by itself
qualify this provider or Core for Windows deployment.

## Provider-owned verification

The conformance suite imports Core only through `branespace.plugin_api` and
owns the OpenAI request, response, streaming, embedding, and child-process
transport behavior. During unpinned R&D, use one explicit Core checkout:

```text
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" -B -m unittest discover -s tests -v
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" format --check --no-cache .
```

The standalone provider conformance commands are:

```text
python scripts/verify.py --core-root /absolute/path/to/branespace --core-commit 0123456789abcdef0123456789abcdef01234567
python scripts/verify.py --installed-core
```

Source mode is an R&D lane: it requires the supplied exact Core commit and a
clean provider HEAD, but may ignore only material beneath Core's exact lexical
`.venv/` directory so the selected interpreter can live there. Provider ignored
material and every other ignored Core path remain forbidden. Installed mode
rejects Core source-path environment and requires `branespace` to resolve
beneath the selected Python's prefix. Both modes require the exact 197-test
provider-owned suite with zero skips, expected failures, unexpected successes,
failures, or errors; run Ruff without a cache; and recheck repository
currentness after the gate.

The installed command is provider-owned conformance evidence, not a standalone
production-readiness classification. Production classification additionally
requires the Branespace release wrapper to bind the exact provider commit and
installed Core artifact in the compatibility lock and canonical artifact
receipt.

## Structured inference under development

The provider supports `model.infer.structured.v1` without a structured-model
allowlist or a native JSON-schema API prerequisite. It sends the exact selected
model and ordered consumer text to the Responses endpoint, with the complete
consumer schema in the documented
[`instructions`](https://developers.openai.com/api/docs/guides/text) field.
It does not set native `text.format` constraints. Model names remain opaque;
provider-resolved response aliases are metadata, never replacement selections.
This does not guarantee that every account model supports the Responses endpoint
or can generate a conforming result. Other inference/tool contracts are unchanged.

Only confirmed complete JSON that passes the exact schema becomes a result.
Raw JSON or one whole-output Markdown fence (unlabelled or `json`, case-insensitive,
LF/CRLF) is accepted, with bounded outer framing. Parsing rejects prose, multiple
values, duplicate keys, invalid Unicode, non-integer numbers, excessive size/depth
and schema violations. It never repairs JSON. Token limits, provider stops and
refusals return no partial value; no automatic retry or second fallback call occurs.
Core independently validates canonical JSON before Memory can use it.

Activate source version 0.1.37 through the normal plugin lifecycle and review
current exact bindings/permissions. A source edit or Core restart alone does not
replace an activated plugin release. Tests are disposable R&D evidence, not live
API/model-quality evidence or release qualification.
