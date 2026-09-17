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
and web search are separate explicit high-risk capabilities with provider-owned
model compatibility; neither changes the text-only `model.infer` contract.
Every Responses API request explicitly disables provider-side response storage.
Web search permits at most eight built-in search actions per bounded invocation.
Image generation pins the provider request to `1024x1024`; PNG is returned
losslessly, while JPEG and WebP use explicit bounded compression. Core's
`image.generate.v2` contract carries at most 8 MiB as individually canonical,
padded base64 chunks instead of one oversized contract string.

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout is not a publishable registry
release until an origin, immutable commit, CI, and publication
qualification are established.

## Function tools under development

The R&D checkout adds `model.infer.tools.v1` and
`model.infer.contextual_tools.v1`, and `model.infer.contextual_tools.v2` using
[Responses function calling](https://developers.openai.com/api/docs/guides/function-calling).
Core still owns tool selection, execution, approvals, and result disclosure.
The provider translates exact validated definitions and the host-owned ordered
exchange into a fresh request, with response storage and parallel calls disabled.
Optional schema properties remain optional through explicit `strict: false`;
Core independently admits arguments before any tool runs.

The v2 contextual tool contract permits zero or more selected artifacts. A
text-only request sends no synthetic attachment; real artifacts retain the same
bounded validation and image/file formatting. The v1 contextual contract still
requires an artifact, and both versions return the existing tools.v1 response.

Compatibility declarations name only `gpt-5.5`, `gpt-5.6`, `gpt-5.6-sol`,
`gpt-5.6-terra`, and `gpt-5.6-luna`, separately for each new contract.
Account listings and the legacy inference model pass-through do not supply this
compatibility. These models support `reasoning.effort=none`, which the adapter
sets because the closed stateless exchange carries no retained reasoning items.
Response model aliases are checked against literal provider-owned resolutions;
an unknown future snapshot requires a new adapter claim.

Admitted calls are reconstructed with host-derived transport correlation IDs.
Results and paired failures use `function_call_output`. A rejected proposal has
no admitted call: its content-free observation becomes an explicitly untrusted
assistant message, without fabricating a function invocation. Native IDs, hidden
reasoning, and provider diagnostics never cross the closed response. Mixed or
multiple calls reject as a whole, before any tool execution.

Tests use offline fixtures and disposable loopback peers through the actual
transport process. No account or live-model conformance is claimed yet. The
current provider-owned inventory contains 111 tests; release qualification
remains separate from these R&D checks.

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
beneath the selected Python's prefix. Both modes require the exact 111-test
provider-owned suite with zero skips, expected failures, unexpected successes,
failures, or errors; run Ruff without a cache; and recheck repository
currentness after the gate.

The installed command is provider-owned conformance evidence, not a standalone
production-readiness classification. Production classification additionally
requires the Branespace release wrapper to bind the exact provider commit and
installed Core artifact in the compatibility lock and canonical artifact
receipt.

## Structured Memory inference under development

The separate `model.infer.structured.v1` contract uses native strict
[Responses structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
The adapter preserves ordered text and the supplied output-token limit. It accepts
only the five explicit models listed for function tools above, with the same
finite response aliases. Optional object properties or excessive native enum
counts reject before credentials or HTTP; no schema constraints are dropped.
Root unions and scalar schemas use a private wire wrapper that is validated and
removed before Core checks the original exact schema.

Only completed, bounded, validated JSON becomes a result. Token-limited output,
provider stops, and refusals carry a fixed outcome without partial text or refusal
prose. No retry or plain-text fallback occurs. This adds Memory's child contract;
ordinary inference and the Agent's main tool protocol remain unchanged. Tests are
offline R&D evidence, not a claim of live-provider or release conformance.
