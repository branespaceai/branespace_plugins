# Branespace Ollama provider

Independent first-party Branespace plugin source for local Ollama inference and
embeddings. This repository was extracted from Core so its runtime,
compatibility, and publication can be versioned independently.

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout has no public release coordinate
until it has an origin, an immutable commit, its own CI, and a
qualified registry publication.

## Function tools under development

The R&D checkout adds `model.infer.tools.v1` and
`model.infer.contextual_tools.v1` through Ollama's
[`/api/chat`](https://docs.ollama.com/api/chat) and
[native function calling](https://docs.ollama.com/capabilities/tool-calling).
Each request reconstructs the ordered Core-owned exchange. Results and known
failure observations stay in tool messages. Complete responses yield assistant
text, one untrusted proposal, or a fixed malformed-response reason. The adapter
does not execute tools or retain native call IDs, reasoning, or conversation state.

The initial compatibility facets name only `qwen3.8:27b-mxfp8`, separately for
each package. They are explicit adapter support declarations; model discovery
does not grant tool compatibility. Before disclosing any prompt, definition, or
result, the provider requires the exact model to remain locally available across
`tags`/`show`/`tags`, with completion and tool support (and vision for image input).
This does not make a live model conformance claim: verification currently uses
offline response fixtures and a disposable loopback server through the real
transport process. No installed model is pulled, started, or modified.

Legacy inference and embedding contracts remain available. The frozen verifier's
70-test release inventory below predates this development slice and must be
updated during a separately authorized release-qualification pass.

## Provider-owned conformance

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

Both modes require the exact 70-test provider-owned suite with zero failures,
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
