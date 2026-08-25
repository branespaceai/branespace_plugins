# Branespace Ollama provider

Independent first-party Branespace plugin source for local Ollama inference and
embeddings. This repository was extracted from Core so its runtime,
compatibility, and publication can be versioned independently.

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout has no public release coordinate
until it has an origin, an immutable commit, a license, its own CI, and a
qualified registry publication.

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

Both modes require the exact 67-test provider-owned suite with zero failures,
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
